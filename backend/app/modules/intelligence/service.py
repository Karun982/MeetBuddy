"""
Core AI summarization orchestration service for MeetBuddy (Phase 5).

Why routes, orchestration, and Gemini SDK calls are separated:
- `router.py` handles HTTP concerns (status codes, path params, JWT dependencies).
- `service.py` (this file) loads the meeting's Phase 4 transcript, validates
  readiness, builds the grounded prompt, invokes `GeminiSummarizationService`,
  and persists one canonical `MeetingSummary` row per meeting in SQLite.
- `gemini_service.py` encapsulates the official `google-genai` SDK, retries,
  timeouts, and Pydantic validation.
"""

from typing import Callable, Optional

from fastapi import status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.authentication.models import User, utc_now
from app.modules.intelligence.gemini_service import (
    GeminiServiceError,
    GeminiSummarizationService,
)
from app.modules.intelligence.models import MeetingSummary
from app.modules.intelligence.prompts import (
    build_summarization_user_prompt,
    format_transcript_for_prompt,
)
from app.modules.meetings.models import Meeting
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import emit_notification_safely
from app.modules.transcription.models import TranscriptionStatus
from app.modules.transcription.service import get_transcript_for_meeting

logger = get_logger(__name__)


def get_gemini_summarization_service() -> GeminiSummarizationService:
    """Factory that builds the Gemini 3.5 Flash-Lite service from backend settings."""
    return GeminiSummarizationService(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        timeout_seconds=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=settings.GEMINI_MAX_RETRIES,
    )


def get_summary_for_meeting(
    db: Session,
    meeting: Meeting,
) -> Optional[MeetingSummary]:
    """
    Fetch the canonical `MeetingSummary` belonging to an ownership-verified `Meeting`.
    Filters by both `meeting_id` and `meeting.user_id` as defense-in-depth.
    """
    return (
        db.query(MeetingSummary)
        .filter(
            MeetingSummary.meeting_id == meeting.id,
            MeetingSummary.user_id == meeting.user_id,
        )
        .first()
    )


def get_meeting_summary(db: Session, meeting: Meeting) -> MeetingSummary:
    """Return the saved summary for `meeting`, or raise HTTP 404 if not generated yet."""
    summary = get_summary_for_meeting(db, meeting)
    if summary is None:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="SUMMARY_NOT_FOUND",
            message="No AI summary has been generated for this meeting yet.",
        )
    return summary


def _load_ready_transcript_for_summary(
    db: Session,
    meeting: Meeting,
) -> tuple[str, bool]:
    """
    Retrieve the meeting's canonical Phase 4 transcript (with ordered segments),
    confirm it completed with non-empty spoken text, and format it for Gemini.
    """
    transcript = get_transcript_for_meeting(db, meeting, include_segments=True)

    if transcript is None:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="TRANSCRIPT_NOT_AVAILABLE",
            message="Generate a transcript for this meeting before creating an AI summary.",
        )

    if transcript.status != TranscriptionStatus.COMPLETED.value:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="TRANSCRIPT_NOT_READY",
            message=(
                f"Cannot summarize while transcription status is '{transcript.status}'. "
                "Wait for transcription to complete first."
            ),
        )

    formatted_text = format_transcript_for_prompt(
        full_text=transcript.full_text,
        segments=transcript.segments,
        has_speaker_labels=transcript.has_speaker_labels,
    )

    if not formatted_text:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_TRANSCRIPT",
            message="This meeting transcript contains no spoken text to summarize.",
        )

    return formatted_text, transcript.has_speaker_labels


def _run_gemini_and_persist(
    db: Session,
    meeting: Meeting,
    current_user: User,
    existing_summary: Optional[MeetingSummary],
    *,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> MeetingSummary:
    """
    Shared pipeline for generate & regenerate:
    1. Load and validate the stored Phase 4 transcript.
    2. Build the grounded summarization prompt (preserving speakers & timestamps).
    3. Call Gemini 3.5 Flash-Lite and validate its structured JSON output.
    4. Insert or update the single canonical `meeting_summaries` row atomically.
    """
    transcript_text, has_speaker_labels = _load_ready_transcript_for_summary(
        db, meeting
    )

    factory = gemini_service_factory or get_gemini_summarization_service
    gemini_service = factory()
    user_prompt = build_summarization_user_prompt(
        meeting_title=meeting.title,
        meeting_description=meeting.description,
        transcript_text=transcript_text,
        has_speaker_labels=has_speaker_labels,
    )

    try:
        structured = gemini_service.summarize_transcript(user_prompt)
    except GeminiServiceError as exc:
        raise AppException(
            status_code=exc.http_status,
            error_code=exc.error_code,
            message=exc.message,
        )

    detailed_payload = [section.model_dump() for section in structured.detailed_summary]
    key_points_payload = list(structured.key_points)
    decisions_payload = [decision.model_dump() for decision in structured.decisions]
    topics_payload = list(structured.topics)
    chapters_payload = [chapter.model_dump() for chapter in structured.chapters]

    if existing_summary is not None:
        existing_summary.model_name = gemini_service.model_name
        existing_summary.overview = structured.overview
        existing_summary.detailed_summary = detailed_payload
        existing_summary.key_points = key_points_payload
        existing_summary.decisions = decisions_payload
        existing_summary.topics = topics_payload
        existing_summary.chapters = chapters_payload
        existing_summary.updated_at = utc_now()
        summary = existing_summary
    else:
        summary = MeetingSummary(
            meeting_id=meeting.id,
            user_id=current_user.id,
            model_name=gemini_service.model_name,
            overview=structured.overview,
            detailed_summary=detailed_payload,
            key_points=key_points_payload,
            decisions=decisions_payload,
            topics=topics_payload,
            chapters=chapters_payload,
        )
        db.add(summary)

    try:
        db.commit()
        db.refresh(summary)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Failed to save AI summary for meeting %s: %s", meeting.id, exc
        )
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save the generated meeting summary. Please try again.",
        )

    emit_notification_safely(
        db,
        user_id=current_user.id,
        notification_type=NotificationType.SUMMARY_GENERATED,
        title=f"AI Summary ready: {meeting.title}",
        message=f"Generated AI summary with {len(key_points_payload)} key points for {meeting.title}.",
        meeting_id=meeting.id,
        action_url=f"/meetings/{meeting.id}",
    )

    logger.info(
        "Saved AI summary for meeting=%s model=%s sections=%d key_points=%d decisions=%d topics=%d chapters=%d",
        meeting.id,
        summary.model_name,
        len(detailed_payload),
        len(key_points_payload),
        len(decisions_payload),
        len(topics_payload),
        len(chapters_payload),
    )
    return summary


def generate_meeting_summary(
    db: Session,
    meeting: Meeting,
    current_user: User,
    *,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> MeetingSummary:
    """
    Generate and persist a new AI summary for `meeting`.
    Rejects with HTTP 409 if a summary already exists (call regenerate to refresh).
    """
    existing = get_summary_for_meeting(db, meeting)
    if existing is not None:
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            error_code="SUMMARY_ALREADY_EXISTS",
            message="An AI summary already exists for this meeting. Use regenerate to refresh it.",
        )

    return _run_gemini_and_persist(
        db=db,
        meeting=meeting,
        current_user=current_user,
        existing_summary=None,
        gemini_service_factory=gemini_service_factory,
    )


def regenerate_meeting_summary(
    db: Session,
    meeting: Meeting,
    current_user: User,
    *,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> MeetingSummary:
    """
    Re-run Gemini summarization on the meeting's stored transcript and update
    the canonical `MeetingSummary` row in place (or create it if missing).
    """
    existing = get_summary_for_meeting(db, meeting)
    return _run_gemini_and_persist(
        db=db,
        meeting=meeting,
        current_user=current_user,
        existing_summary=existing,
        gemini_service_factory=gemini_service_factory,
    )
