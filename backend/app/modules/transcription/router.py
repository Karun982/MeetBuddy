"""
Transcription REST API endpoints for MeetBuddy (Phase 4).

All endpoints live under `/api/v1/meetings/{meeting_id}/...` and reuse Phase 3's
`get_owned_meeting` dependency so every request automatically enforces:
1. Valid Bearer JWT authentication (`401 Unauthorized` when missing/invalid).
2. Valid UUID format for `meeting_id` (`400 Bad Request` on malformed IDs).
3. Strict user ownership isolation (`404 Not Found` for other users' meetings,
   preventing IDOR probing).
"""

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.meetings.dependencies import get_owned_meeting
from app.modules.meetings.models import Meeting
from app.modules.transcription.parsers import MAX_TRANSCRIPT_FILE_BYTES
from app.modules.transcription.schemas import (
    ImportTranscriptTextRequest,
    ProviderAvailabilityResponse,
    RetryTranscriptionRequest,
    StartTranscriptionRequest,
    TranscriptionJobAcceptedResponse,
    TranscriptionStatusResponse,
    TranscriptResponse,
)
from app.modules.transcription.service import (
    get_meeting_transcript,
    get_provider_availability,
    get_transcript_for_meeting,
    import_pasted_transcript,
    import_uploaded_transcript_bytes,
    retry_transcription,
    start_transcription,
)

transcription_router = APIRouter(prefix="/meetings", tags=["Transcription"])


@transcription_router.post(
    "/{meeting_id}/transcribe",
    response_model=TranscriptionJobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_meeting_transcription(
    background_tasks: BackgroundTasks,
    payload: StartTranscriptionRequest = Body(default_factory=StartTranscriptionRequest),
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptionJobAcceptedResponse:
    """
    Start asynchronous speech-to-text transcription for an owned meeting recording.

    Returns HTTP `202 Accepted` immediately while FastAPI runs FFmpeg audio
    preparation and the selected STT provider (`groq` or `assemblyai`) in the
    background. Poll `GET /api/v1/meetings/{meeting_id}/transcription-status`
    to track progress.
    """
    transcript = start_transcription(
        db=db,
        meeting=meeting,
        current_user=current_user,
        provider=payload.provider,
        language=payload.language,
        background_tasks=background_tasks,
    )
    return TranscriptionJobAcceptedResponse(
        message="Transcription started successfully.",
        meeting_id=meeting.id,
        transcript_id=transcript.id,
        provider=transcript.provider,
        model_name=transcript.model_name,
        status=transcript.status,
        created_at=transcript.created_at,
        updated_at=transcript.updated_at,
    )


@transcription_router.get(
    "/{meeting_id}/transcription-status",
    response_model=TranscriptionStatusResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_transcription_status(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> TranscriptionStatusResponse:
    """
    Return the current transcription status (`none`, `pending`, `processing`,
    `completed`, or `failed`) plus safe provider availability metadata.
    """
    transcript = get_transcript_for_meeting(db=db, meeting=meeting)
    providers = [
        ProviderAvailabilityResponse(**item) for item in get_provider_availability()
    ]

    if transcript is None:
        return TranscriptionStatusResponse(
            meeting_id=meeting.id,
            status="none",
            has_speaker_labels=False,
            available_providers=providers,
        )

    return TranscriptionStatusResponse(
        meeting_id=meeting.id,
        transcript_id=transcript.id,
        status=transcript.status,  # type: ignore[arg-type]
        provider=transcript.provider,
        model_name=transcript.model_name,
        language=transcript.language,
        has_speaker_labels=transcript.has_speaker_labels,
        duration=transcript.duration,
        error_message=transcript.error_message,
        created_at=transcript.created_at,
        updated_at=transcript.updated_at,
        available_providers=providers,
    )


@transcription_router.get(
    "/{meeting_id}/transcript",
    response_model=TranscriptResponse,
    status_code=status.HTTP_200_OK,
)
def fetch_meeting_transcript(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    """
    Return the canonical stored transcript and ordered speech segments for an
    owned meeting. Returns HTTP `404` if transcription has not been started yet.
    """
    transcript = get_meeting_transcript(db=db, meeting=meeting)
    return TranscriptResponse.model_validate(transcript)


@transcription_router.post(
    "/{meeting_id}/transcribe/retry",
    response_model=TranscriptionJobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_meeting_transcription(
    background_tasks: BackgroundTasks,
    payload: RetryTranscriptionRequest = Body(default_factory=RetryTranscriptionRequest),
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptionJobAcceptedResponse:
    """
    Retry a failed transcription using the meeting's existing recording.

    Omit `provider` to retry with the same provider, or supply `provider` to
    switch providers (e.g., from Groq Whisper to AssemblyAI).
    """
    transcript = retry_transcription(
        db=db,
        meeting=meeting,
        current_user=current_user,
        provider=payload.provider,
        language=payload.language,
        background_tasks=background_tasks,
    )
    return TranscriptionJobAcceptedResponse(
        message="Transcription retry started successfully.",
        meeting_id=meeting.id,
        transcript_id=transcript.id,
        provider=transcript.provider,
        model_name=transcript.model_name,
        status=transcript.status,
        created_at=transcript.created_at,
        updated_at=transcript.updated_at,
    )


@transcription_router.post(
    "/{meeting_id}/transcript/paste",
    response_model=TranscriptResponse,
    status_code=status.HTTP_201_CREATED,
)
def paste_meeting_transcript(
    payload: ImportTranscriptTextRequest,
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    """
    Parse and persist a pasted transcript (plain text, VTT, or JSON) into the
    meeting's single canonical transcript record without creating duplicates.
    """
    transcript = import_pasted_transcript(
        db=db,
        meeting=meeting,
        current_user=current_user,
        raw_text=payload.text,
        format_hint=payload.format,
    )
    return TranscriptResponse.model_validate(transcript)


@transcription_router.post(
    "/{meeting_id}/transcript/upload",
    response_model=TranscriptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_meeting_transcript_file(
    file: UploadFile = File(..., description="Transcript file (.txt, .vtt, or .json)."),
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    """
    Validate, parse, and persist an uploaded `.txt`, `.vtt`, or `.json`
    transcript file into the meeting's canonical transcript storage.
    """
    try:
        # Read up to MAX + 1 bytes so oversized files are rejected cleanly without spiking memory
        raw_bytes = await file.read(MAX_TRANSCRIPT_FILE_BYTES + 1)
    finally:
        await file.close()

    transcript = import_uploaded_transcript_bytes(
        db=db,
        meeting=meeting,
        current_user=current_user,
        filename=file.filename,
        content_bytes=raw_bytes,
    )
    return TranscriptResponse.model_validate(transcript)

