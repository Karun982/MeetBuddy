"""
Attendee Meeting Bot integration for MeetBuddy (`attendee-labs/attendee`).

Dispatches an Attendee bot (`POST /api/v1/bots`) to Google Meet, Zoom, or Teams
calls, downloads recorded audio to transcribe via AssemblyAI (when configured),
or falls back to Attendee's transcript endpoint, and supports leaving calls.
"""

import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx
from fastapi import status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.modules.authentication.models import User, utc_now
from app.modules.meetings.models import (
    Meeting,
    MeetingFileType,
    MeetingSourceType,
    MeetingStatus,
)
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import emit_notification_safely
from app.modules.transcription.models import (
    Transcript,
    TranscriptionProvider,
    TranscriptionStatus,
    TranscriptSegment,
)
from app.modules.transcription.providers import TranscriptionInput
from app.modules.transcription.service import get_transcription_provider


class BotJoinRequest(BaseModel):
    """Payload for `POST /api/v1/meetings/join-bot`."""

    meeting_url: str = Field(..., min_length=8, max_length=500)
    title: Optional[str] = Field(default=None, max_length=200)
    bot_name: str = Field(default="MeetBuddy Notetaker", min_length=1, max_length=80)


class BotSyncResponse(BaseModel):
    """Response returned by `POST /api/v1/meetings/{meeting_id}/sync-bot`."""

    meeting_id: str
    status: str
    segment_count: int


def validate_meeting_url(meeting_url: str) -> str:
    """
    Validate a Google Meet, Zoom, or Microsoft Teams URL using strict hostname checks.

    Uses `parsed.hostname` (rejecting embedded userinfo or suffix spoofing like
    `meet.google.com.evil.com`).
    """
    cleaned = meeting_url.strip()
    parsed = urlparse(cleaned)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    allowed_exact = {
        "meet.google.com",
        "zoom.us",
        "teams.microsoft.com",
        "teams.live.com",
    }
    is_allowed_host = (
        hostname in allowed_exact
        or hostname.endswith(".zoom.us")
        or hostname.endswith(".teams.microsoft.com")
    )
    if (
        parsed.scheme in ("http", "https")
        and not parsed.username
        and not parsed.password
        and is_allowed_host
    ):
        return cleaned

    raise AppException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        error_code="INVALID_MEETING_URL",
        message="Enter a valid Google Meet, Zoom, or Microsoft Teams URL.",
    )


def _require_attendee_key() -> str:
    api_key = (settings.ATTENDEE_API_KEY or "").strip()
    if not api_key:
        raise AppException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="ATTENDEE_NOT_CONFIGURED",
            message="Attendee is not configured. Set ATTENDEE_API_KEY and ATTENDEE_API_URL in backend/.env.",
        )
    return api_key


def _extract_attendee_bot_id(meeting: Meeting) -> str:
    """Read `attendee:<bot_id>` stored in `meeting.description`."""
    desc = (meeting.description or "").strip()
    for line in desc.splitlines():
        if line.startswith("attendee:"):
            bot_id = line.split(":", 1)[1].strip()
            if bot_id:
                return bot_id
    raise AppException(
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code="NOT_AN_ATTENDEE_MEETING",
        message="This meeting is not linked to an Attendee bot session.",
    )


def join_attendee_meeting(
    db: Session,
    current_user: User,
    payload: BotJoinRequest,
) -> Meeting:
    """Dispatch an Attendee bot to a live meeting URL and create a Meeting row."""
    api_key = _require_attendee_key()
    meeting_url = validate_meeting_url(payload.meeting_url)
    base_url = settings.ATTENDEE_API_URL.rstrip("/")

    bot_payload: dict = {
        "meeting_url": meeting_url,
        "bot_name": payload.bot_name.strip(),
    }
    if (settings.ASSEMBLYAI_API_KEY or "").strip():
        bot_payload["transcription_settings"] = {"assembly_ai": {}}

    try:
        resp = httpx.post(
            f"{base_url}/api/v1/bots",
            headers={
                "Authorization": f"Token {api_key}",
                "Content-Type": "application/json",
            },
            json=bot_payload,
            timeout=settings.ATTENDEE_TIMEOUT_SECONDS,
        )
        if resp.status_code >= 400:
            raise AppException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="ATTENDEE_BOT_FAILED",
                message=f"Attendee could not join the meeting (HTTP {resp.status_code}).",
            )
        bot_id = str(resp.json().get("id") or "").strip()
        if not bot_id:
            raise AppException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="ATTENDEE_INVALID_RESPONSE",
                message="Attendee did not return a bot ID.",
            )
    except httpx.HTTPError as exc:
        raise AppException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="ATTENDEE_UNREACHABLE",
            message=f"Could not reach Attendee at {base_url}: {exc}",
        ) from exc

    meeting_title = (payload.title or "").strip() or f"Live Meeting ({bot_id})"
    meeting = Meeting(
        user_id=current_user.id,
        title=meeting_title[:200],
        description=f"attendee:{bot_id}",
        meeting_date=utc_now(),
        source_type=MeetingSourceType.BOT.value,
        status=MeetingStatus.PROCESSING.value,
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


def _try_download_attendee_recording(
    base_url: str,
    api_key: str,
    bot_id: str,
    meeting: Meeting,
) -> Optional[Path]:
    """Download recorded media from Attendee `/api/v1/bots/{bot_id}/recording`."""
    headers = {"Authorization": f"Token {api_key}"}
    rec_resp = httpx.get(
        f"{base_url}/api/v1/bots/{bot_id}/recording",
        headers=headers,
        timeout=settings.ATTENDEE_TIMEOUT_SECONDS,
    )
    recording_url = None
    if rec_resp.status_code < 400:
        data = rec_resp.json()
        recording_url = data.get("url") or data.get("recording_url")

    if not recording_url:
        bot_resp = httpx.get(
            f"{base_url}/api/v1/bots/{bot_id}",
            headers=headers,
            timeout=settings.ATTENDEE_TIMEOUT_SECONDS,
        )
        if bot_resp.status_code < 400:
            bot_data = bot_resp.json()
            recording_url = bot_data.get("recording_url") or bot_data.get("url")

    if not recording_url:
        return None

    parsed_rec_url = urlparse(str(recording_url))
    if parsed_rec_url.scheme not in ("http", "https") or not parsed_rec_url.hostname:
        return None

    max_bytes = settings.max_upload_size_bytes
    media_resp = httpx.get(
        str(recording_url),
        timeout=max(settings.ATTENDEE_TIMEOUT_SECONDS, 120),
    )
    if media_resp.status_code >= 400 or not media_resp.content:
        return None

    declared_length = media_resp.headers.get("content-length")
    if declared_length and declared_length.isdigit() and int(declared_length) > max_bytes:
        raise AppException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            error_code="FILE_TOO_LARGE",
            message="Bot recording exceeds the maximum allowed file size.",
        )

    if len(media_resp.content) > max_bytes:
        raise AppException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            error_code="FILE_TOO_LARGE",
            message="Bot recording exceeds the maximum allowed file size.",
        )

    content_type = (media_resp.headers.get("content-type") or "").lower()
    ext = (
        "mp4"
        if "mp4" in content_type
        else "mp3"
        if "mpeg" in content_type or "mp3" in content_type
        else "wav"
        if "wav" in content_type
        else "webm"
    )
    subdir = "video" if ext == "mp4" else "audio"
    target_dir = settings.meetings_storage_path / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4()}.{ext}"
    relative_path = f"{subdir}/{stored_filename}"
    dest = target_dir / stored_filename
    dest.write_bytes(media_resp.content)

    meeting.original_filename = f"attendee-{bot_id}.{ext}"
    meeting.stored_filename = stored_filename
    meeting.file_path = relative_path
    meeting.file_type = (
        MeetingFileType.VIDEO.value if ext == "mp4" else MeetingFileType.AUDIO.value
    )
    meeting.file_size = len(media_resp.content)
    return dest


def sync_attendee_transcript(
    db: Session,
    meeting: Meeting,
    current_user: User,
) -> BotSyncResponse:
    """
    Download Attendee's recording and transcribe via AssemblyAI (when configured),
    or fall back to Attendee's `/transcript` endpoint.
    """
    api_key = _require_attendee_key()
    bot_id = _extract_attendee_bot_id(meeting)
    base_url = settings.ATTENDEE_API_URL.rstrip("/")

    # 1. Preferred path: Attendee recording -> AssemblyAI STT
    if (settings.ASSEMBLYAI_API_KEY or "").strip():
        try:
            audio_path = _try_download_attendee_recording(
                base_url, api_key, bot_id, meeting
            )
            if audio_path is not None:
                aai_provider = get_transcription_provider(
                    TranscriptionProvider.ASSEMBLYAI
                )
                result = aai_provider.transcribe(
                    TranscriptionInput(
                        audio_file_path=audio_path,
                        original_filename=meeting.original_filename,
                    )
                )
                refreshed_meeting = db.get(Meeting, meeting.id)
                if refreshed_meeting is None:
                    return BotSyncResponse(
                        meeting_id=meeting.id,
                        status="deleted",
                        segment_count=0,
                    )
                transcript = (
                    db.query(Transcript)
                    .filter(Transcript.meeting_id == meeting.id)
                    .first()
                )
                if transcript is None:
                    transcript = Transcript(
                        meeting_id=meeting.id,
                        user_id=current_user.id,
                        provider=result.provider,
                        model_name=result.model_name,
                        status=TranscriptionStatus.COMPLETED.value,
                        has_speaker_labels=result.has_speaker_labels,
                    )
                    db.add(transcript)
                    db.flush()
                else:
                    db.query(TranscriptSegment).filter(
                        TranscriptSegment.transcript_id == transcript.id
                    ).delete(synchronize_session=False)
                    db.flush()

                for idx, seg in enumerate(result.segments):
                    db.add(
                        TranscriptSegment(
                            transcript_id=transcript.id,
                            sequence_number=idx,
                            speaker_label=seg.speaker_label,
                            text=seg.text,
                            start_time=seg.start_time,
                            end_time=seg.end_time,
                            confidence=seg.confidence,
                        )
                    )

                transcript.provider = result.provider
                transcript.model_name = result.model_name
                transcript.language = result.language
                transcript.full_text = result.full_text
                transcript.duration = result.duration
                transcript.has_speaker_labels = result.has_speaker_labels
                transcript.status = TranscriptionStatus.COMPLETED.value
                transcript.error_message = None
                transcript.updated_at = utc_now()

                meeting.status = MeetingStatus.COMPLETED.value
                if meeting.duration is None and result.duration:
                    meeting.duration = int(round(result.duration))
                meeting.updated_at = utc_now()
                db.commit()

                emit_notification_safely(
                    db,
                    user_id=current_user.id,
                    notification_type=NotificationType.TRANSCRIPTION_COMPLETED,
                    title=f"AssemblyAI transcript ready: {meeting.title}",
                    message=f"Transcribed {len(result.segments)} speaker-labeled segment(s) from Attendee recording.",
                    meeting_id=meeting.id,
                    action_url=f"/meetings/{meeting.id}",
                )
                return BotSyncResponse(
                    meeting_id=meeting.id,
                    status=meeting.status,
                    segment_count=len(result.segments),
                )
        except httpx.HTTPError:
            pass

    # 2. Fallback: Attendee built-in transcript endpoint
    try:
        resp = httpx.get(
            f"{base_url}/api/v1/bots/{bot_id}/transcript",
            headers={"Authorization": f"Token {api_key}"},
            timeout=settings.ATTENDEE_TIMEOUT_SECONDS,
        )
        if resp.status_code >= 400:
            raise AppException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="ATTENDEE_TRANSCRIPT_FAILED",
                message=f"Attendee transcript not ready yet (HTTP {resp.status_code}).",
            )
        payload = resp.json()
    except httpx.HTTPError as exc:
        raise AppException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="ATTENDEE_UNREACHABLE",
            message=f"Could not reach Attendee at {base_url}: {exc}",
        ) from exc

    utterances = payload if isinstance(payload, list) else payload.get("transcript") or []
    if not utterances:
        return BotSyncResponse(
            meeting_id=meeting.id,
            status=meeting.status,
            segment_count=0,
        )

    transcript = db.query(Transcript).filter(Transcript.meeting_id == meeting.id).first()
    if transcript is None:
        transcript = Transcript(
            meeting_id=meeting.id,
            user_id=current_user.id,
            provider="attendee",
            model_name="attendee-bot",
            status=TranscriptionStatus.COMPLETED.value,
            has_speaker_labels=True,
        )
        db.add(transcript)
        db.flush()
    else:
        db.query(TranscriptSegment).filter(
            TranscriptSegment.transcript_id == transcript.id
        ).delete(synchronize_session=False)
        db.flush()

    lines = []
    max_end = 0.0
    has_speakers = False
    for idx, item in enumerate(utterances):
        tx_obj = item.get("transcription")
        text = str(
            (tx_obj.get("transcript") if isinstance(tx_obj, dict) else None)
            or item.get("text")
            or ""
        ).strip()
        if not text:
            continue
        speaker = item.get("speaker_name") or item.get("speaker")
        speaker_label = str(speaker).strip() if speaker else None
        if speaker_label:
            has_speakers = True

        ts_ms = item.get("timestamp_ms")
        dur_ms = item.get("duration_ms")
        start_t = float(ts_ms) / 1000.0 if ts_ms is not None else None
        end_t = (
            (float(ts_ms) + float(dur_ms)) / 1000.0
            if ts_ms is not None and dur_ms is not None
            else None
        )
        if end_t is not None and end_t > max_end:
            max_end = end_t

        db.add(
            TranscriptSegment(
                transcript_id=transcript.id,
                sequence_number=idx,
                speaker_label=speaker_label,
                text=text,
                start_time=start_t,
                end_time=end_t,
            )
        )
        lines.append(f"{speaker_label}: {text}" if speaker_label else text)

    transcript.provider = "attendee"
    transcript.model_name = "attendee-bot"
    transcript.full_text = "\n".join(lines)
    transcript.has_speaker_labels = has_speakers
    transcript.duration = max_end if max_end > 0 else None
    transcript.status = TranscriptionStatus.COMPLETED.value
    transcript.error_message = None
    transcript.updated_at = utc_now()

    meeting.status = MeetingStatus.COMPLETED.value
    if meeting.duration is None and max_end > 0:
        meeting.duration = int(round(max_end))
    meeting.updated_at = utc_now()
    db.commit()

    emit_notification_safely(
        db,
        user_id=current_user.id,
        notification_type=NotificationType.TRANSCRIPTION_COMPLETED,
        title=f"Live transcript synced: {meeting.title}",
        message=f"Synced {len(lines)} transcript segment(s) from Attendee.",
        meeting_id=meeting.id,
        action_url=f"/meetings/{meeting.id}",
    )

    return BotSyncResponse(
        meeting_id=meeting.id,
        status=meeting.status,
        segment_count=len(lines),
    )


def leave_attendee_meeting(db: Session, meeting: Meeting) -> dict:
    """Ask Attendee to leave an active meeting (`POST /api/v1/bots/{id}/leave`)."""
    api_key = _require_attendee_key()
    bot_id = _extract_attendee_bot_id(meeting)
    base_url = settings.ATTENDEE_API_URL.rstrip("/")

    try:
        resp = httpx.post(
            f"{base_url}/api/v1/bots/{bot_id}/leave",
            headers={"Authorization": f"Token {api_key}"},
            timeout=settings.ATTENDEE_TIMEOUT_SECONDS,
        )
        if resp.status_code >= 400 and resp.status_code != 404:
            raise AppException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="ATTENDEE_LEAVE_FAILED",
                message=f"Attendee could not leave the meeting (HTTP {resp.status_code}).",
            )
    except httpx.HTTPError as exc:
        raise AppException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="ATTENDEE_UNREACHABLE",
            message=f"Could not reach Attendee at {base_url}: {exc}",
        ) from exc

    if meeting.status == MeetingStatus.PROCESSING.value:
        has_tx = (
            db.query(Transcript.id)
            .filter(Transcript.meeting_id == meeting.id)
            .first()
            is not None
        )
        meeting.status = (
            MeetingStatus.COMPLETED.value if has_tx else MeetingStatus.PENDING.value
        )
        meeting.updated_at = utc_now()
        db.commit()

    return {
        "meeting_id": meeting.id,
        "status": meeting.status,
        "message": "Attendee bot left the meeting.",
    }
