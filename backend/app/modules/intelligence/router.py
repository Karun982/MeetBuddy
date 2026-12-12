"""
AI Intelligence REST API endpoints for MeetBuddy (Phases 5 & 7).

All endpoints live under `/api/v1/meetings/{meeting_id}/summary*` (Phase 5) and
`/api/v1/meetings/{meeting_id}/intelligence*` (Phase 7), reusing Phase 3's
`get_owned_meeting` dependency for Bearer JWT auth (`401`), UUID validation
(`400`), and strict per-user ownership isolation (`404` anti-IDOR).
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.intelligence.conversation_schemas import (
    MeetingChaptersListResponse,
    MeetingIntelligenceResponse,
    MeetingKeyMomentsListResponse,
    MeetingQuestionsListResponse,
    MeetingSpeakerInsightsListResponse,
    MeetingTopicsListResponse,
)
from app.modules.intelligence.conversation_service import (
    generate_meeting_intelligence,
    get_meeting_chapters,
    get_meeting_intelligence,
    get_meeting_key_moments,
    get_meeting_questions,
    get_meeting_speaker_insights,
    get_meeting_topics,
    regenerate_meeting_intelligence,
)
from app.modules.intelligence.schemas import MeetingSummaryResponse
from app.modules.intelligence.service import (
    generate_meeting_summary,
    get_meeting_summary,
    regenerate_meeting_summary,
)
from app.modules.meetings.dependencies import get_owned_meeting
from app.modules.meetings.models import Meeting

intelligence_router = APIRouter(prefix="/meetings", tags=["AI Intelligence"])


# -----------------------------------------------------------------------------
# Phase 5 — AI Meeting Summarization Endpoints
# -----------------------------------------------------------------------------


@intelligence_router.post(
    "/{meeting_id}/summary/generate",
    response_model=MeetingSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_summary_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingSummaryResponse:
    """
    Generate and save an AI meeting summary from the meeting's completed
    transcript using Google Gemini 3.5 Flash-Lite.
    """
    summary = generate_meeting_summary(
        db=db,
        meeting=meeting,
        current_user=current_user,
    )
    return MeetingSummaryResponse.model_validate(summary)


@intelligence_router.get(
    "/{meeting_id}/summary",
    response_model=MeetingSummaryResponse,
    status_code=status.HTTP_200_OK,
)
def get_summary_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingSummaryResponse:
    """Retrieve the saved AI summary for an owned meeting (`404` if none exists)."""
    summary = get_meeting_summary(db=db, meeting=meeting)
    return MeetingSummaryResponse.model_validate(summary)


@intelligence_router.post(
    "/{meeting_id}/summary/regenerate",
    response_model=MeetingSummaryResponse,
    status_code=status.HTTP_200_OK,
)
def regenerate_summary_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingSummaryResponse:
    """
    Regenerate the AI summary for an owned meeting and update the canonical
    summary record in place without creating duplicate records.
    """
    summary = regenerate_meeting_summary(
        db=db,
        meeting=meeting,
        current_user=current_user,
    )
    return MeetingSummaryResponse.model_validate(summary)


# -----------------------------------------------------------------------------
# Phase 7 — Topic & Conversation Intelligence Endpoints
# -----------------------------------------------------------------------------


@intelligence_router.post(
    "/{meeting_id}/intelligence/generate",
    response_model=MeetingIntelligenceResponse,
    status_code=status.HTTP_200_OK,
)
def generate_intelligence_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingIntelligenceResponse:
    """
    Generate and save Phase 7 Topic & Conversation Intelligence from the
    meeting's completed transcript. Reuses stored intelligence without calling
    Gemini if the transcript has not changed.
    """
    return generate_meeting_intelligence(
        db=db,
        meeting=meeting,
        current_user=current_user,
    )


@intelligence_router.post(
    "/{meeting_id}/intelligence/regenerate",
    response_model=MeetingIntelligenceResponse,
    status_code=status.HTTP_200_OK,
)
def regenerate_intelligence_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingIntelligenceResponse:
    """
    Force a fresh Gemini conversation intelligence run and atomically replace
    stored topics, chapters, key moments, questions, and speaker insights
    without creating duplicate rows.
    """
    return regenerate_meeting_intelligence(
        db=db,
        meeting=meeting,
        current_user=current_user,
    )


@intelligence_router.get(
    "/{meeting_id}/intelligence",
    response_model=MeetingIntelligenceResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingIntelligenceResponse:
    """Retrieve the full saved Phase 7 conversation intelligence for an owned meeting."""
    return get_meeting_intelligence(db=db, meeting=meeting)


@intelligence_router.get(
    "/{meeting_id}/intelligence/topics",
    response_model=MeetingTopicsListResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_topics_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingTopicsListResponse:
    """Retrieve extracted topics for an owned meeting."""
    return get_meeting_topics(db=db, meeting=meeting)


@intelligence_router.get(
    "/{meeting_id}/intelligence/chapters",
    response_model=MeetingChaptersListResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_chapters_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingChaptersListResponse:
    """Retrieve chronological chapters for an owned meeting."""
    return get_meeting_chapters(db=db, meeting=meeting)


@intelligence_router.get(
    "/{meeting_id}/intelligence/key-moments",
    response_model=MeetingKeyMomentsListResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_key_moments_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingKeyMomentsListResponse:
    """Retrieve categorized key moments for an owned meeting."""
    return get_meeting_key_moments(db=db, meeting=meeting)


@intelligence_router.get(
    "/{meeting_id}/intelligence/questions",
    response_model=MeetingQuestionsListResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_questions_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingQuestionsListResponse:
    """Retrieve tracked questions and resolution counts for an owned meeting."""
    return get_meeting_questions(db=db, meeting=meeting)


@intelligence_router.get(
    "/{meeting_id}/intelligence/speakers",
    response_model=MeetingSpeakerInsightsListResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_speakers_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingSpeakerInsightsListResponse:
    """Retrieve deterministic speaker participation insights for an owned meeting."""
    return get_meeting_speaker_insights(db=db, meeting=meeting)

