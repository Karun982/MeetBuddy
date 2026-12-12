"""
Business logic, database operations, and secure local file storage for
MeetBuddy meetings (Phase 3).

Why routes and services are separated:
- `router.py` handles HTTP concerns (URLs, status codes, multipart parsing, dependencies).
- `service.py` handles ownership-scoped database operations, file validation,
  safe chunked disk writes, and transactional file cleanup on delete.
"""

import json
import mimetypes
import re
import uuid
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from fastapi import UploadFile, status
from sqlalchemy import case, func, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.authentication.models import User, utc_now
from app.modules.meetings.models import (
    Meeting,
    MeetingFileType,
    MeetingParticipant,
    MeetingSourceType,
    MeetingStatus,
)
from app.modules.meetings.schemas import (
    MeetingCreateRequest,
    MeetingUpdateRequest,
    normalize_participants,
)

logger = get_logger(__name__)

# Allowlisted audio and video extensions supported in Phase 3
ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}

# Some browsers report `.mkv` or `.m4a` as generic `application/octet-stream`,
# so we permit `application/octet-stream` ONLY when the extension is allowlisted.
GENERIC_BINARY_MIME_TYPES = {"application/octet-stream", ""}

# Read uploads in 1 MB chunks so large recordings never spike server memory
UPLOAD_CHUNK_SIZE_BYTES = 1024 * 1024


def _sanitize_original_filename(raw_filename: Optional[str]) -> str:
    """
    Strip directory paths and control characters from the user-supplied filename.

    Security Note:
    - Uploaded filenames are untrusted user input and may contain path-traversal
      sequences such as `../../etc/passwd.mp3` or Windows backslashes.
    - We extract ONLY the base filename for display metadata and NEVER use it
      as the actual filename written to disk.
    """
    if not raw_filename:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="MISSING_FILENAME",
            message="Uploaded file must include a filename.",
        )

    normalized = raw_filename.replace("\\", "/")
    base_name = Path(normalized).name
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", base_name).strip()

    if not cleaned or cleaned in {".", ".."}:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_FILENAME",
            message="Uploaded filename is invalid.",
        )

    return cleaned[:255]


def _validate_media_file(upload_file: UploadFile) -> Tuple[str, str, str]:
    """
    Validate the uploaded file extension and MIME type.

    Returns `(safe_original_filename, extension, file_type)` where `file_type`
    is `"audio"` or `"video"`.
    """
    safe_original_name = _sanitize_original_filename(upload_file.filename)
    extension = Path(safe_original_name).suffix.lower()

    if extension in ALLOWED_AUDIO_EXTENSIONS:
        file_type = MeetingFileType.AUDIO.value
    elif extension in ALLOWED_VIDEO_EXTENSIONS:
        file_type = MeetingFileType.VIDEO.value
    else:
        supported = ", ".join(
            sorted(ALLOWED_AUDIO_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS)
        )
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="UNSUPPORTED_FILE_TYPE",
            message=f"Unsupported file format '{extension or 'unknown'}'. Supported formats: {supported}.",
        )

    # Validate MIME type when provided by the client
    content_type = (upload_file.content_type or "").split(";")[0].strip().lower()
    if content_type not in GENERIC_BINARY_MIME_TYPES:
        is_audio_mime = content_type.startswith("audio/")
        is_video_mime = content_type.startswith("video/")

        # Note: containers like `.webm` or `.mp4` can carry audio-only or video streams,
        # so any `audio/*` or `video/*` MIME is acceptable, while `text/html`, `image/*`,
        # or `application/javascript` are strictly rejected.
        if not (is_audio_mime or is_video_mime):
            raise AppException(
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="UNSUPPORTED_MEDIA_TYPE",
                message=f"Invalid content type '{content_type}'. Please upload a valid audio or video file.",
            )

    return safe_original_name, extension, file_type


def _resolve_safe_storage_path(relative_path: str) -> Path:
    """
    Resolve a relative path inside `settings.meetings_storage_path` and verify
    that it cannot escape the storage root (defense-in-depth against path traversal).
    """
    storage_root = settings.meetings_storage_path.resolve()
    candidate = (storage_root / relative_path).resolve()

    if not candidate.is_relative_to(storage_root):
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_STORAGE_PATH",
            message="Invalid recording storage path.",
        )

    return candidate


def resolve_meeting_recording_path(meeting: Meeting) -> Path:
    """
    Return the validated absolute disk path for a `Meeting`'s stored recording.

    Reused by Phase 4's transcription module so recording path containment and
    missing-recording checks are defined in one single place.
    """
    if not meeting.file_path:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="NO_RECORDING_ATTACHED",
            message="This meeting does not have an uploaded audio or video recording.",
        )

    resolved_path = _resolve_safe_storage_path(meeting.file_path)
    if not resolved_path.exists() or not resolved_path.is_file():
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RECORDING_FILE_MISSING",
            message="The recording file for this meeting could not be found on the server.",
        )

    return resolved_path


MEDIA_MIME_BY_EXTENSION = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".mp4": "video/mp4",
    ".mov": "video/mp4",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
}

MEDIA_STREAM_CHUNK_BYTES = 256 * 1024


def resolve_media_content_type(file_path: Path) -> str:
    """Resolve an accurate browser-playable MIME type for a stored recording."""
    ext = file_path.suffix.lower()
    if ext in MEDIA_MIME_BY_EXTENSION:
        return MEDIA_MIME_BY_EXTENSION[ext]
    guessed, _ = mimetypes.guess_type(str(file_path))
    return guessed or "application/octet-stream"


def build_inline_content_disposition(filename: str) -> str:
    """
    Build an HTTP/1.1 + RFC 5987 Content-Disposition header that is strictly
    latin-1/ASCII-safe for Starlette/Uvicorn.

    macOS Screen Recordings and Voice Memos frequently contain non-ASCII characters
    (such as Narrow No-Break Space `\\u202f` before AM/PM). Putting those directly
    into an HTTP header raises `UnicodeEncodeError` in ASGI servers.
    """
    from urllib.parse import quote

    cleaned = re.sub(r"[\r\n\"\\]", "_", filename or "recording").strip() or "recording"
    ascii_fallback = (
        cleaned.encode("ascii", "ignore").decode("ascii").strip() or "recording"
    )
    encoded_utf8 = quote(cleaned, safe="")
    return f"inline; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded_utf8}"


def get_or_create_browser_audio_fallback(
    meeting: Meeting,
    source_path: Path,
) -> Path:
    """
    Transcode a browser-incompatible container (e.g. `.mkv`, HEVC `.mov`, `.flac`)
    into a cached universal MP3 track under `storage/tmp/playback_cache/` so the
    in-browser media player can still play and synchronize with the transcript.

    Original uploaded recordings are never modified.
    """
    from app.modules.transcription.media import extract_speech_audio_with_ffmpeg
    from app.modules.transcription.providers.base import ProviderError

    cache_dir = (settings.transcription_temp_path / "playback_cache").resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)

    cache_key = re.sub(r"[^a-zA-Z0-9_-]", "", meeting.id) or "meeting"
    cached_mp3 = (cache_dir / f"{cache_key}.mp3").resolve()
    if not cached_mp3.is_relative_to(cache_dir):
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_STORAGE_PATH",
            message="Invalid playback cache path.",
        )

    if cached_mp3.exists() and cached_mp3.stat().st_size > 0:
        if cached_mp3.stat().st_mtime >= source_path.stat().st_mtime:
            return cached_mp3

    temp_target = (cache_dir / f"{cache_key}_{uuid.uuid4().hex}.mp3").resolve()
    try:
        extract_speech_audio_with_ffmpeg(
            source_path=source_path,
            output_path=temp_target,
            ffmpeg_binary=settings.FFMPEG_BINARY,
            timeout_seconds=settings.FFMPEG_TIMEOUT_SECONDS,
        )
        temp_target.replace(cached_mp3)
        return cached_mp3
    except ProviderError as exc:
        temp_target.unlink(missing_ok=True)
        raise AppException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code=exc.error_code,
            message=str(exc),
        )
    except OSError as exc:
        temp_target.unlink(missing_ok=True)
        logger.warning("Failed to cache browser audio fallback for %s: %s", meeting.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="MEDIA_FALLBACK_FAILED",
            message="Could not prepare browser-compatible audio playback for this recording.",
        )


def parse_byte_range(
    range_header: Optional[str],
    file_size: int,
) -> Optional[Tuple[int, int]]:
    """
    Parse an HTTP `Range: bytes=start-end` header into inclusive `(start, end)` offsets.

    Returns `None` when no `Range` header was supplied, or raises HTTP 416 when the
    requested range cannot be satisfied.
    """
    if not range_header:
        return None

    match = re.match(r"^bytes=(\d*)-(\d*)$", range_header.strip())
    if not match or file_size <= 0:
        raise AppException(
            status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            error_code="INVALID_MEDIA_RANGE",
            message="Requested byte range is invalid or not satisfiable.",
        )

    start_raw, end_raw = match.groups()
    if not start_raw and not end_raw:
        raise AppException(
            status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            error_code="INVALID_MEDIA_RANGE",
            message="Requested byte range is empty.",
        )

    if start_raw:
        start = int(start_raw)
        end = int(end_raw) if end_raw else file_size - 1
    else:
        suffix_length = int(end_raw)
        if suffix_length <= 0:
            raise AppException(
                status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
                error_code="INVALID_MEDIA_RANGE",
                message="Requested suffix byte range must be positive.",
            )
        start = max(0, file_size - suffix_length)
        end = file_size - 1

    if start >= file_size or end < start:
        raise AppException(
            status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            error_code="INVALID_MEDIA_RANGE",
            message="Requested byte range is outside the file bounds.",
        )

    end = min(end, file_size - 1)
    return start, end


def iter_file_range(
    file_path: Path,
    start: int,
    end: int,
    chunk_size: int = MEDIA_STREAM_CHUNK_BYTES,
) -> Iterator[bytes]:
    """Stream bytes `[start, end]` inclusively from disk without loading full files in memory."""
    remaining = end - start + 1
    with file_path.open("rb") as handle:
        handle.seek(start)
        while remaining > 0:
            chunk = handle.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _parse_optional_iso_datetime(raw_value: Optional[str]) -> datetime:
    """Parse an optional ISO-8601 date string into a UTC datetime (defaults to now)."""
    if raw_value is None or not raw_value.strip():
        return utc_now()

    normalized = raw_value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        raise AppException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="INVALID_MEETING_DATE",
            message="Invalid meeting_date format. Use an ISO-8601 date/time string.",
        )

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_participants_form_field(raw_value: Optional[str]) -> List[str]:
    """
    Parse optional `participants` multipart form field accepting either a JSON
    string list (e.g. `["Alex", "Priya"]`) or a comma/newline-separated string.
    """
    if raw_value is None or not raw_value.strip():
        return []

    stripped = raw_value.strip()
    parsed_list: List[str]
    if stripped.startswith("["):
        try:
            decoded = json.loads(stripped)
        except json.JSONDecodeError:
            raise AppException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                error_code="INVALID_PARTICIPANTS",
                message="Invalid participants JSON format.",
            )
        if not isinstance(decoded, list):
            raise AppException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                error_code="INVALID_PARTICIPANTS",
                message="Participants must be a list of names.",
            )
        parsed_list = [str(item) for item in decoded]
    else:
        parsed_list = re.split(r"[,;\n]+", stripped)

    try:
        return normalize_participants(parsed_list)
    except ValueError as exc:
        raise AppException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="INVALID_PARTICIPANTS",
            message=str(exc),
        )


def _replace_meeting_participants(
    db: Session,
    meeting: Meeting,
    names: List[str],
) -> None:
    """Atomically replace a meeting's participant rows without unique-key conflicts."""
    db.query(MeetingParticipant).filter(
        MeetingParticipant.meeting_id == meeting.id
    ).delete(synchronize_session=False)
    db.flush()

    for name in names:
        db.add(
            MeetingParticipant(
                meeting_id=meeting.id,
                name=name,
            )
        )


def create_meeting(
    db: Session,
    current_user: User,
    payload: MeetingCreateRequest,
) -> Meeting:
    """Create a manual meeting metadata record owned by `current_user`."""
    meeting = Meeting(
        user_id=current_user.id,
        title=payload.title,
        description=payload.description,
        meeting_date=payload.meeting_date or utc_now(),
        duration=payload.duration,
        source_type=MeetingSourceType.MANUAL.value,
        status=MeetingStatus.PENDING.value,
    )
    for participant_name in payload.participants:
        meeting.participant_records.append(MeetingParticipant(name=participant_name))

    try:
        db.add(meeting)
        db.commit()
        db.refresh(meeting)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to create meeting for user %s: %s", current_user.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save the meeting. Please try again.",
        )

    return meeting


async def upload_meeting_recording(
    db: Session,
    current_user: User,
    title: str,
    description: Optional[str],
    meeting_date_raw: Optional[str],
    duration: Optional[int],
    upload_file: UploadFile,
    participants_raw: Optional[str] = None,
) -> Meeting:
    """
    Validate and store an audio/video recording on local disk, then persist
    its metadata in SQLite as a new meeting owned by `current_user`.

    Safety guarantees:
    - Generates a unique UUID filename on disk (`<uuid><ext>`)—never trusts user filenames.
    - Streams chunks to enforce `MAX_UPLOAD_SIZE_MB` without exhausting memory.
    - Rejects empty (0-byte) files and deletes any partial file immediately.
    - Cleans up the written disk file if the SQLite transaction fails so no
      orphaned files are left behind.
    """
    cleaned_title = title.strip()
    if len(cleaned_title) < 2 or len(cleaned_title) > 200:
        raise AppException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message="Meeting title must be between 2 and 200 characters.",
        )

    cleaned_description = description.strip() if description else None
    if cleaned_description == "":
        cleaned_description = None
    if cleaned_description and len(cleaned_description) > 2000:
        raise AppException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message="Meeting description must be 2000 characters or fewer.",
        )

    if duration is not None and (duration < 0 or duration > 86400):
        raise AppException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message="Meeting duration must be between 0 and 86400 seconds.",
        )

    meeting_date = _parse_optional_iso_datetime(meeting_date_raw)
    safe_original_name, extension, file_type = _validate_media_file(upload_file)

    # Generate a non-guessable UUID filename so uploads never collide or traverse directories
    stored_filename = f"{uuid.uuid4()}{extension}"
    relative_file_path = f"{file_type}/{stored_filename}"
    target_path = _resolve_safe_storage_path(relative_file_path)

    # Ensure `storage/meetings/audio/` or `storage/meetings/video/` exists
    target_path.parent.mkdir(parents=True, exist_ok=True)

    max_bytes = settings.max_upload_size_bytes
    total_bytes = 0

    try:
        with target_path.open("wb") as destination:
            while True:
                chunk = await upload_file.read(UPLOAD_CHUNK_SIZE_BYTES)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise AppException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        error_code="FILE_TOO_LARGE",
                        message=f"Recording exceeds the maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
                    )
                destination.write(chunk)

        if total_bytes == 0:
            raise AppException(
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="EMPTY_FILE",
                message="Uploaded recording is empty. Please choose a non-empty audio or video file.",
            )
    except AppException:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        raise
    except OSError as exc:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        logger.exception("Disk write failed during upload for user %s: %s", current_user.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="STORAGE_ERROR",
            message="Could not save the uploaded recording to storage.",
        )
    finally:
        await upload_file.close()

    participants = parse_participants_form_field(participants_raw)

    meeting = Meeting(
        user_id=current_user.id,
        title=cleaned_title,
        description=cleaned_description,
        meeting_date=meeting_date,
        duration=duration,
        source_type=MeetingSourceType.UPLOAD.value,
        original_filename=safe_original_name,
        stored_filename=stored_filename,
        file_path=relative_file_path,
        file_type=file_type,
        file_size=total_bytes,
        status=MeetingStatus.UPLOADED.value,
    )
    for participant_name in participants:
        meeting.participant_records.append(MeetingParticipant(name=participant_name))

    try:
        db.add(meeting)
        db.commit()
        db.refresh(meeting)
    except SQLAlchemyError as exc:
        db.rollback()
        # Clean up the disk file so a failed DB write never leaves an orphaned recording
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        logger.exception("Database insert failed after upload for user %s: %s", current_user.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save the uploaded meeting metadata.",
        )

    return meeting


def list_user_meetings(
    db: Session,
    current_user: User,
    status_filter: Optional[MeetingStatus] = None,
    search_query: Optional[str] = None,
    participant_filter: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    sort_order: str = "desc",
) -> List[Meeting]:
    """
    Return meetings owned by `current_user`, supporting composable search,
    status, participant, date-range filters, and recency sorting.
    """
    if date_from is not None and date_to is not None and date_from > date_to:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_DATE_RANGE",
            message="'date_from' cannot be later than 'date_to'.",
        )

    query = (
        db.query(Meeting)
        .options(selectinload(Meeting.participant_records))
        .filter(Meeting.user_id == current_user.id)
    )

    if status_filter is not None:
        query = query.filter(Meeting.status == status_filter.value)

    cleaned_search = (search_query or "").strip().lower()
    if cleaned_search:
        like_pattern = f"%{cleaned_search}%"
        query = query.filter(
            or_(
                func.lower(Meeting.title).like(like_pattern),
                func.lower(func.coalesce(Meeting.original_filename, "")).like(
                    like_pattern
                ),
                Meeting.participant_records.any(
                    func.lower(MeetingParticipant.name).like(like_pattern)
                ),
            )
        )

    cleaned_participant = (participant_filter or "").strip().lower()
    if cleaned_participant:
        participant_pattern = f"%{cleaned_participant}%"
        query = query.filter(
            Meeting.participant_records.any(
                func.lower(MeetingParticipant.name).like(participant_pattern)
            )
        )

    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        query = query.filter(Meeting.meeting_date >= start_dt)

    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        query = query.filter(Meeting.meeting_date <= end_dt)

    if sort_order == "asc":
        query = query.order_by(Meeting.meeting_date.asc(), Meeting.created_at.asc())
    else:
        query = query.order_by(Meeting.meeting_date.desc(), Meeting.created_at.desc())

    return query.all()


def list_user_participants(db: Session, current_user: User) -> List[str]:
    """
    Return sorted, case-insensitively deduplicated participant names across all
    meetings owned by `current_user` to power dashboard filter controls.
    """
    rows = (
        db.query(MeetingParticipant.name)
        .join(Meeting, MeetingParticipant.meeting_id == Meeting.id)
        .filter(Meeting.user_id == current_user.id)
        .distinct()
        .all()
    )
    seen: dict[str, str] = {}
    for (name,) in rows:
        if not name:
            continue
        key = name.strip().lower()
        if key and key not in seen:
            seen[key] = name.strip()
    return sorted(seen.values(), key=lambda item: item.lower())


def get_user_meeting_stats(
    db: Session,
    current_user: User,
    recent_limit: int = 5,
) -> dict:
    """
    Compute real dashboard statistics strictly for `current_user` using a single
    SQLite conditional aggregation query (avoiding multiple separate COUNT queries),
    plus one small query for the user's most recently added meetings.
    """
    row = (
        db.query(
            func.count(Meeting.id).label("total_meetings"),
            func.coalesce(
                func.sum(case((Meeting.status == MeetingStatus.PENDING.value, 1), else_=0)),
                0,
            ).label("pending_meetings"),
            func.coalesce(
                func.sum(case((Meeting.status == MeetingStatus.UPLOADED.value, 1), else_=0)),
                0,
            ).label("uploaded_meetings"),
            func.coalesce(
                func.sum(case((Meeting.status == MeetingStatus.PROCESSING.value, 1), else_=0)),
                0,
            ).label("processing_meetings"),
            func.coalesce(
                func.sum(case((Meeting.status == MeetingStatus.COMPLETED.value, 1), else_=0)),
                0,
            ).label("completed_meetings"),
            func.coalesce(
                func.sum(case((Meeting.status == MeetingStatus.FAILED.value, 1), else_=0)),
                0,
            ).label("failed_meetings"),
            func.coalesce(
                func.sum(case((Meeting.file_type == MeetingFileType.AUDIO.value, 1), else_=0)),
                0,
            ).label("audio_meetings"),
            func.coalesce(
                func.sum(case((Meeting.file_type == MeetingFileType.VIDEO.value, 1), else_=0)),
                0,
            ).label("video_meetings"),
            func.coalesce(func.sum(Meeting.file_size), 0).label("total_storage_bytes"),
        )
        .filter(Meeting.user_id == current_user.id)
        .one()
    )

    recent_meetings = (
        db.query(Meeting)
        .options(selectinload(Meeting.participant_records))
        .filter(Meeting.user_id == current_user.id)
        .order_by(Meeting.created_at.desc(), Meeting.meeting_date.desc())
        .limit(recent_limit)
        .all()
    )

    return {
        "total_meetings": int(row.total_meetings or 0),
        "pending_meetings": int(row.pending_meetings or 0),
        "uploaded_meetings": int(row.uploaded_meetings or 0),
        "processing_meetings": int(row.processing_meetings or 0),
        "completed_meetings": int(row.completed_meetings or 0),
        "failed_meetings": int(row.failed_meetings or 0),
        "audio_meetings": int(row.audio_meetings or 0),
        "video_meetings": int(row.video_meetings or 0),
        "total_storage_bytes": int(row.total_storage_bytes or 0),
        "recent_meetings": recent_meetings,
    }


def update_meeting(
    db: Session,
    meeting: Meeting,
    payload: MeetingUpdateRequest,
) -> Meeting:
    """
    Update editable metadata fields on an already ownership-verified `Meeting`.

    Uses `payload.model_fields_set` so:
    - Omitted JSON keys keep their existing database values.
    - Explicitly passing `{"description": null}` clears the description cleanly.
    """
    provided_fields = payload.model_fields_set

    if "title" in provided_fields:
        if payload.title is None:
            raise AppException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                error_code="VALIDATION_ERROR",
                message="Meeting title cannot be empty.",
            )
        meeting.title = payload.title

    if "description" in provided_fields:
        meeting.description = payload.description

    if "meeting_date" in provided_fields:
        if payload.meeting_date is None:
            raise AppException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                error_code="VALIDATION_ERROR",
                message="Meeting date cannot be null.",
            )
        meeting.meeting_date = payload.meeting_date

    if "duration" in provided_fields:
        meeting.duration = payload.duration

    meeting.updated_at = utc_now()

    try:
        if "participants" in provided_fields:
            _replace_meeting_participants(
                db=db,
                meeting=meeting,
                names=payload.participants or [],
            )
        db.commit()
        db.refresh(meeting)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to update meeting %s: %s", meeting.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not update the meeting. Please try again.",
        )

    return meeting


def delete_meeting(db: Session, meeting: Meeting) -> None:
    """
    Delete an ownership-verified `Meeting` and remove its recording file from disk.

    Transactional cleanup ordering:
    1. Stage the row deletion with `db.delete(meeting)` + `db.flush()`.
    2. If a recording exists on disk, delete it safely (verifying it lives inside
       the configured storage root). If the OS fails to delete the file, roll back
       the DB transaction and return HTTP 500 instead of silently ignoring it.
    3. Commit the DB transaction once disk cleanup succeeds.
    """
    stored_relative_path = meeting.file_path

    try:
        db.delete(meeting)
        db.flush()

        if stored_relative_path:
            target_path = _resolve_safe_storage_path(stored_relative_path)
            if target_path.exists():
                try:
                    target_path.unlink()
                except OSError as file_exc:
                    db.rollback()
                    logger.exception(
                        "Failed to remove recording file for meeting %s: %s",
                        meeting.id,
                        file_exc,
                    )
                    raise AppException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        error_code="FILE_DELETE_FAILED",
                        message="Could not remove the associated recording file from storage.",
                    )
            else:
                logger.warning(
                    "Recording file already missing on disk for meeting %s (%s); continuing DB delete.",
                    meeting.id,
                    stored_relative_path,
                )

        db.commit()
    except AppException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to delete meeting %s: %s", meeting.id, exc)
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not delete the meeting. Please try again.",
        )
