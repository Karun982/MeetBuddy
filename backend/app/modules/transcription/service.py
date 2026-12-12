"""
Core transcription business logic and background workflow for MeetBuddy (Phase 4).

Why this file exists:
- Keeps provider selection, validation, duplicate-job protection, media extraction,
  background execution, and atomic database persistence cleanly separated from
  HTTP routing (`router.py`) and provider-specific API code (`providers/`).

Key Architectural Guarantees (Interview Talking Points):
1. **Fresh DB session per background job**: FastAPI closes the HTTP request's DB
   session as soon as `202 Accepted` is returned. `run_transcription_job` therefore
   opens its own isolated `SessionLocal()` inside a `try ... finally: db.close()`.
2. **No SQLite lock held during external API calls**: We commit `status="processing"`
   BEFORE launching FFmpeg or calling Groq/AssemblyAI, so concurrent polling requests
   (`GET /transcription-status`) never contend with a long-running transaction.
3. **Atomic transcript + segment persistence**: `status` transitions to `"completed"`
   in the exact same database commit that saves `full_text` and all ordered
   `TranscriptSegment` rows.
4. **Canonical transcript model**: Re-running or retrying updates the meeting's
   single `Transcript` row and atomically replaces its child segments, avoiding
   orphaned duplicates while preserving the original uploaded recording on disk.
5. **Status separation**: `Transcript.status` tracks STT job progress independently
   of Phase 3's `Meeting.status` (which tracks recording upload state).
"""

from typing import Callable, Optional

from fastapi import BackgroundTasks, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.connection import SessionLocal
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import emit_notification_safely
from app.modules.authentication.models import User, utc_now
from app.modules.meetings.models import Meeting, MeetingStatus
from app.modules.meetings.service import resolve_meeting_recording_path
from app.modules.transcription.media import prepare_audio_for_provider
from app.modules.transcription.models import (
    Transcript,
    TranscriptionProvider,
    TranscriptionStatus,
    TranscriptSegment,
)
from app.modules.transcription.parsers import (
    ParsedTranscript,
    TranscriptParseError,
    parse_transcript_text,
    parse_transcript_upload,
)
from app.modules.transcription.providers import (
    AssemblyAIProvider,
    BaseTranscriptionProvider,
    GroqWhisperProvider,
    ProviderError,
    StandardizedTranscript,
    TranscriptionInput,
)

logger = get_logger(__name__)

ACTIVE_TRANSCRIPTION_STATUSES = {
    TranscriptionStatus.PENDING.value,
    TranscriptionStatus.PROCESSING.value,
}


def get_transcription_provider(
    provider: TranscriptionProvider,
) -> BaseTranscriptionProvider:
    """
    Factory that builds the configured STT provider adapter from backend settings.

    Adding a future provider only requires adding one adapter class and one branch
    here—neither the HTTP routes nor the persistence logic need to change.
    """
    if provider == TranscriptionProvider.GROQ:
        return GroqWhisperProvider(
            api_key=settings.GROQ_API_KEY,
            model=settings.GROQ_WHISPER_MODEL,
            max_file_size_mb=settings.GROQ_MAX_FILE_SIZE_MB,
            timeout_seconds=settings.GROQ_TIMEOUT_SECONDS,
        )

    if provider == TranscriptionProvider.ASSEMBLYAI:
        return AssemblyAIProvider(
            api_key=settings.ASSEMBLYAI_API_KEY,
            speech_model=settings.ASSEMBLYAI_SPEECH_MODEL,
            poll_interval_seconds=settings.ASSEMBLYAI_POLL_INTERVAL_SECONDS,
            timeout_seconds=settings.ASSEMBLYAI_TIMEOUT_SECONDS,
            max_file_size_mb=settings.ASSEMBLYAI_MAX_FILE_SIZE_MB,
        )

    raise AppException(
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code="UNSUPPORTED_PROVIDER",
        message=f"Unsupported transcription provider '{provider}'.",
    )


def get_provider_availability() -> list[dict]:
    """
    Return safe capability and configuration metadata for each STT provider.

    Security Note:
    - Exposes ONLY booleans (`is_configured`) and public model identifiers;
      never returns API keys or secret values.
    """
    groq_provider = get_transcription_provider(TranscriptionProvider.GROQ)
    assemblyai_provider = get_transcription_provider(TranscriptionProvider.ASSEMBLYAI)

    return [
        {
            "id": TranscriptionProvider.GROQ,
            "label": "Groq Whisper",
            "model": getattr(groq_provider, "model_name", settings.GROQ_WHISPER_MODEL),
            "supports_speaker_diarization": groq_provider.supports_speaker_diarization,
            "is_configured": groq_provider.is_configured(),
        },
        {
            "id": TranscriptionProvider.ASSEMBLYAI,
            "label": "AssemblyAI (Speaker Diarization)",
            "model": getattr(
                assemblyai_provider, "model_name", settings.ASSEMBLYAI_SPEECH_MODEL
            ),
            "supports_speaker_diarization": assemblyai_provider.supports_speaker_diarization,
            "is_configured": assemblyai_provider.is_configured(),
        },
    ]



def _normalize_language(language: Optional[str]) -> Optional[str]:
    """Normalize an optional ISO language hint (e.g. ' EN ' -> 'en')."""
    if language is None:
        return None
    cleaned = language.strip().lower()
    return cleaned or None


def get_transcript_for_meeting(
    db: Session,
    meeting: Meeting,
    *,
    include_segments: bool = False,
) -> Optional[Transcript]:
    """
    Fetch the canonical `Transcript` belonging to an ownership-verified `Meeting`.

    Always filters by both `meeting_id` and `meeting.user_id` as defense-in-depth.
    """
    query = db.query(Transcript).filter(
        Transcript.meeting_id == meeting.id,
        Transcript.user_id == meeting.user_id,
    )
    if include_segments:
        query = query.options(joinedload(Transcript.segments))
    return query.first()


def get_meeting_transcript(db: Session, meeting: Meeting) -> Transcript:
    """
    Retrieve the stored `Transcript` (including ordered segments) for `meeting`,
    raising HTTP 404 if transcription has never been started for this meeting.
    """
    transcript = get_transcript_for_meeting(db, meeting, include_segments=True)
    if transcript is None:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="TRANSCRIPT_NOT_FOUND",
            message="No transcript has been generated for this meeting yet.",
        )
    return transcript


def _save_imported_transcript(
    db: Session,
    meeting: Meeting,
    current_user: User,
    parsed: ParsedTranscript,
    provider_id: str,
) -> Transcript:
    """
    Atomically upsert a parsed manual/uploaded transcript into the meeting's single
    canonical `Transcript` + ordered `TranscriptSegment` rows without duplicates.
    """
    existing = get_transcript_for_meeting(db, meeting)
    if existing is not None and existing.status in ACTIVE_TRANSCRIPTION_STATUSES:
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            error_code="TRANSCRIPTION_ALREADY_IN_PROGRESS",
            message="A transcription job is currently running for this meeting. Wait for it to finish before importing.",
        )

    now = utc_now()
    if existing is not None:
        transcript = existing
        transcript.provider = provider_id
        transcript.model_name = parsed.source_format.upper()
        transcript.language = None
        transcript.full_text = parsed.full_text
        transcript.duration = parsed.duration
        transcript.has_speaker_labels = parsed.has_speaker_labels
        transcript.error_message = None
        transcript.status = TranscriptionStatus.COMPLETED.value
        transcript.updated_at = now
    else:
        transcript = Transcript(
            meeting_id=meeting.id,
            user_id=current_user.id,
            provider=provider_id,
            model_name=parsed.source_format.upper(),
            language=None,
            full_text=parsed.full_text,
            duration=parsed.duration,
            has_speaker_labels=parsed.has_speaker_labels,
            error_message=None,
            status=TranscriptionStatus.COMPLETED.value,
            created_at=now,
            updated_at=now,
        )
        db.add(transcript)

    try:
        db.flush()
        db.query(TranscriptSegment).filter(
            TranscriptSegment.transcript_id == transcript.id
        ).delete(synchronize_session=False)
        db.flush()

        for idx, seg in enumerate(parsed.segments):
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

        if meeting.status == MeetingStatus.PENDING.value:
            meeting.status = MeetingStatus.COMPLETED.value
            meeting.updated_at = now
        if meeting.duration is None and parsed.duration is not None and parsed.duration > 0:
            meeting.duration = int(round(parsed.duration))
            meeting.updated_at = now

        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Failed to save imported transcript for meeting %s: %s", meeting.id, exc
        )
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save the imported transcript. Please try again.",
        )

    return get_meeting_transcript(db=db, meeting=meeting)


def import_pasted_transcript(
    db: Session,
    meeting: Meeting,
    current_user: User,
    raw_text: str,
    format_hint: str = "txt",
) -> Transcript:
    """Validate, parse, and store a pasted transcript for an owned meeting."""
    try:
        parsed = parse_transcript_text(raw_text, format_hint=format_hint)
    except TranscriptParseError as exc:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code=exc.error_code,
            message=exc.message,
        )

    return _save_imported_transcript(
        db=db,
        meeting=meeting,
        current_user=current_user,
        parsed=parsed,
        provider_id="manual_paste",
    )


def import_uploaded_transcript_bytes(
    db: Session,
    meeting: Meeting,
    current_user: User,
    filename: Optional[str],
    content_bytes: bytes,
) -> Transcript:
    """Validate, parse, and store an uploaded TXT/VTT/JSON transcript file."""
    try:
        parsed = parse_transcript_upload(filename=filename, content_bytes=content_bytes)
    except TranscriptParseError as exc:
        status_code = (
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
            if exc.error_code == "FILE_TOO_LARGE"
            else status.HTTP_400_BAD_REQUEST
        )
        raise AppException(
            status_code=status_code,
            error_code=exc.error_code,
            message=exc.message,
        )

    return _save_imported_transcript(
        db=db,
        meeting=meeting,
        current_user=current_user,
        parsed=parsed,
        provider_id="manual_upload",
    )


def start_transcription(
    db: Session,
    meeting: Meeting,
    current_user: User,
    provider: TranscriptionProvider,
    language: Optional[str],
    background_tasks: BackgroundTasks,
    *,
    provider_factory: Optional[
        Callable[[TranscriptionProvider], BaseTranscriptionProvider]
    ] = None,
    session_factory: Optional[Callable[[], Session]] = None,
) -> Transcript:
    """
    Validate prerequisites, create or reset the meeting's canonical `Transcript`
    row as `pending`, and queue the background transcription job.

    Guards enforced synchronously before returning `202 Accepted`:
    - Meeting must have an existing uploaded recording on disk.
    - Selected provider must have its API key configured in `backend/.env`.
    - Duplicate concurrent jobs (`pending` / `processing`) are rejected with `409`.
    """
    # 1. Confirm the recording exists safely inside local storage
    resolve_meeting_recording_path(meeting)

    # 2. Fail fast if the selected provider's API key is missing
    resolved_provider_factory = provider_factory or get_transcription_provider
    resolved_session_factory = session_factory or SessionLocal
    provider_impl = resolved_provider_factory(provider)
    try:
        provider_impl.validate_configuration()
    except ProviderError as exc:
        raise AppException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code=exc.error_code,
            message=exc.message,
        )

    cleaned_language = _normalize_language(language)
    existing = get_transcript_for_meeting(db, meeting)

    if existing is not None:
        if existing.status in ACTIVE_TRANSCRIPTION_STATUSES:
            raise AppException(
                status_code=status.HTTP_409_CONFLICT,
                error_code="TRANSCRIPTION_ALREADY_IN_PROGRESS",
                message="A transcription job is already in progress for this meeting.",
            )

        # Reset the canonical transcript row so re-transcribing (e.g., switching
        # from Groq to AssemblyAI for speaker labels) never creates duplicates
        existing.provider = provider.value
        existing.model_name = getattr(provider_impl, "model_name", None)
        existing.language = cleaned_language
        existing.full_text = None
        existing.duration = None
        existing.has_speaker_labels = False
        existing.error_message = None
        existing.status = TranscriptionStatus.PENDING.value
        existing.updated_at = utc_now()
        transcript = existing
    else:
        transcript = Transcript(
            meeting_id=meeting.id,
            user_id=current_user.id,
            provider=provider.value,
            model_name=getattr(provider_impl, "model_name", None),
            language=cleaned_language,
            status=TranscriptionStatus.PENDING.value,
            has_speaker_labels=False,
        )
        db.add(transcript)

    try:
        if existing is not None:
            # Clear stale segments from an earlier run atomically alongside the reset
            db.query(TranscriptSegment).filter(
                TranscriptSegment.transcript_id == transcript.id
            ).delete(synchronize_session=False)
        db.commit()
        db.refresh(transcript)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Failed to queue transcription for meeting %s: %s", meeting.id, exc
        )
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not start transcription. Please try again.",
        )

    background_tasks.add_task(
        run_transcription_job,
        transcript_id=transcript.id,
        meeting_id=meeting.id,
        provider_name=provider.value,
        language=cleaned_language,
        session_factory=resolved_session_factory,
        provider_factory=resolved_provider_factory,
    )
    return transcript


def retry_transcription(
    db: Session,
    meeting: Meeting,
    current_user: User,
    provider: Optional[TranscriptionProvider],
    language: Optional[str],
    background_tasks: BackgroundTasks,
    *,
    provider_factory: Optional[
        Callable[[TranscriptionProvider], BaseTranscriptionProvider]
    ] = None,
    session_factory: Optional[Callable[[], Session]] = None,
) -> Transcript:
    """
    Retry a previously failed transcription job using the existing recording.

    - If `provider` is omitted, reuses the provider from the failed attempt.
    - Allows switching providers during retry (for example, falling back from
      Groq to AssemblyAI on a file that exceeds Groq's size cap).
    - Rejects retry when no prior transcription exists (`404`), while a job is
      actively running (`409`), or when the transcript already completed (`409`).
    """
    existing = get_transcript_for_meeting(db, meeting)
    if existing is None:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="TRANSCRIPT_NOT_FOUND",
            message="No previous transcription found to retry. Start a new transcription first.",
        )

    if existing.status in ACTIVE_TRANSCRIPTION_STATUSES:
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            error_code="TRANSCRIPTION_ALREADY_IN_PROGRESS",
            message="A transcription job is already in progress for this meeting.",
        )

    if existing.status != TranscriptionStatus.FAILED.value:
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            error_code="TRANSCRIPTION_NOT_FAILED",
            message="This meeting already has a completed transcript. Start a new transcription if you want to switch providers.",
        )

    selected_provider = provider or TranscriptionProvider(existing.provider)
    selected_language = language if language is not None else existing.language

    return start_transcription(
        db=db,
        meeting=meeting,
        current_user=current_user,
        provider=selected_provider,
        language=selected_language,
        background_tasks=background_tasks,
        provider_factory=provider_factory,
        session_factory=session_factory,
    )


def _persist_completed_transcript(
    db: Session,
    transcript_id: str,
    result: StandardizedTranscript,
) -> None:
    """
    Atomically write the standardized transcript text, metadata, and ordered
    segments into SQLite, marking `status="completed"` in the same commit.
    """
    transcript = db.get(Transcript, transcript_id)
    if transcript is None:
        logger.info(
            "Transcript %s was deleted while STT job was running; skipping save.",
            transcript_id,
        )
        return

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
    transcript.error_message = None
    transcript.status = TranscriptionStatus.COMPLETED.value
    transcript.updated_at = utc_now()

    db.commit()


def _mark_transcript_failed(
    db: Session,
    transcript_id: str,
    error_message: str,
) -> None:
    """Record a safe, readable failure status without touching the original recording."""
    try:
        db.rollback()
        transcript = db.get(Transcript, transcript_id)
        if transcript is None:
            return
        transcript.status = TranscriptionStatus.FAILED.value
        transcript.error_message = error_message.strip()[:1000]
        transcript.updated_at = utc_now()
        db.commit()
    except SQLAlchemyError as db_exc:
        db.rollback()
        logger.exception(
            "Failed to persist failure status for transcript %s: %s",
            transcript_id,
            db_exc,
        )


def run_transcription_job(
    transcript_id: str,
    meeting_id: str,
    provider_name: str,
    language: Optional[str] = None,
    *,
    session_factory: Optional[Callable[[], Session]] = None,
    provider_factory: Optional[
        Callable[[TranscriptionProvider], BaseTranscriptionProvider]
    ] = None,
) -> None:
    """
    Background worker executed by FastAPI `BackgroundTasks` in a worker thread.

    Lifecycle:
    1. Open an isolated DB session and mark the transcript `processing`.
    2. Resolve the stored Phase 3 recording safely on disk.
    3. Prepare audio via FFmpeg only when required (extracting audio from video
       or compressing oversized files) and auto-clean temporary files in `finally`.
    4. Execute real speech-to-text via the selected provider (`groq` or `assemblyai`).
    5. Atomically save `full_text` + ordered `TranscriptSegment` rows and set `completed`.
    6. On any failure, persist `status="failed"` with a safe user-readable `error_message`
       while keeping the original meeting recording intact for retry.
    """
    resolved_session_factory = session_factory or SessionLocal
    resolved_provider_factory = provider_factory or get_transcription_provider
    db = resolved_session_factory()
    try:
        transcript = db.get(Transcript, transcript_id)
        meeting = db.get(Meeting, meeting_id)

        if transcript is None or meeting is None:
            logger.info(
                "Skipping transcription job: transcript=%s or meeting=%s no longer exists.",
                transcript_id,
                meeting_id,
            )
            return

        meeting_user_id = meeting.user_id
        meeting_title = meeting.title

        # Commit `processing` BEFORE calling FFmpeg/external STT APIs so SQLite
        # is never locked during network I/O and polling clients see live progress.
        transcript.status = TranscriptionStatus.PROCESSING.value
        transcript.error_message = None
        transcript.updated_at = utc_now()
        db.commit()

        recording_path = resolve_meeting_recording_path(meeting)
        provider_enum = TranscriptionProvider(provider_name)
        provider_impl = resolved_provider_factory(provider_enum)
        provider_impl.validate_configuration()

        max_file_size_bytes = getattr(provider_impl, "max_file_size_bytes", None)
        original_filename = meeting.original_filename
        meeting_file_type = meeting.file_type

        with prepare_audio_for_provider(
            recording_path=recording_path,
            provider_name=provider_impl.provider_name,
            file_type=meeting_file_type,
            max_file_size_bytes=max_file_size_bytes,
            temp_dir=settings.transcription_temp_path,
            ffmpeg_binary=settings.FFMPEG_BINARY,
            timeout_seconds=settings.FFMPEG_TIMEOUT_SECONDS,
        ) as prepared:
            result = provider_impl.transcribe(
                TranscriptionInput(
                    audio_file_path=prepared.audio_path,
                    original_filename=original_filename,
                    language=language,
                )
            )

        _persist_completed_transcript(db, transcript_id=transcript_id, result=result)
        emit_notification_safely(
            db,
            user_id=meeting_user_id,
            notification_type=NotificationType.TRANSCRIPTION_COMPLETED,
            title=f"Transcription ready: {meeting_title}",
            message=f"Transcript generated for {meeting_title} ({len(result.segments)} segments).",
            meeting_id=meeting_id,
            action_url=f"/meetings/{meeting_id}",
        )
        logger.info(
            "Transcription completed for meeting=%s provider=%s segments=%d speaker_labels=%s",
            meeting_id,
            result.provider,
            len(result.segments),
            result.has_speaker_labels,
        )
    except ProviderError as exc:
        logger.warning(
            "Transcription provider error for meeting=%s provider=%s code=%s",
            meeting_id,
            provider_name,
            exc.error_code,
        )
        _mark_transcript_failed(db, transcript_id, exc.message)
        emit_notification_safely(
            db,
            user_id=meeting_user_id,
            notification_type=NotificationType.TRANSCRIPTION_FAILED,
            title=f"Transcription failed: {meeting_title}",
            message=exc.message,
            meeting_id=meeting_id,
            action_url=f"/meetings/{meeting_id}",
        )
    except AppException as exc:
        logger.warning(
            "Transcription application error for meeting=%s code=%s",
            meeting_id,
            exc.error_code,
        )
        _mark_transcript_failed(db, transcript_id, exc.message)
        emit_notification_safely(
            db,
            user_id=meeting_user_id,
            notification_type=NotificationType.TRANSCRIPTION_FAILED,
            title=f"Transcription failed: {meeting_title}",
            message=exc.message,
            meeting_id=meeting_id,
            action_url=f"/meetings/{meeting_id}",
        )
    except Exception as exc:
        logger.exception(
            "Unexpected error during transcription job for meeting=%s: %s",
            meeting_id,
            exc.__class__.__name__,
        )
        failure_msg = "An unexpected error occurred while transcribing this recording. Please retry or try another provider."
        _mark_transcript_failed(
            db,
            transcript_id,
            failure_msg,
        )
        emit_notification_safely(
            db,
            user_id=meeting_user_id,
            notification_type=NotificationType.TRANSCRIPTION_FAILED,
            title=f"Transcription failed: {meeting_title}",
            message=failure_msg,
            meeting_id=meeting_id,
            action_url=f"/meetings/{meeting_id}",
        )
    finally:
        db.close()
