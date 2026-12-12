"""
Core orchestration and SQLite persistence service for MeetBuddy Phase 7
(Topic & Conversation Intelligence).

Responsibilities:
- Loads and validates the meeting's completed Phase 4 transcript.
- Computes deterministic transcript fingerprints and speaker participation
  metrics (`speaker_metrics.py`).
- Reuses previously generated intelligence whenever the transcript fingerprint
  is unchanged so unnecessary Gemini API calls are avoided.
- Runs chunk-aware Gemini 3.5 Flash-Lite analysis when generating for the first
  time, when the transcript changed, or when the user explicitly regenerates.
- Atomically persists `MeetingIntelligence` and its normalized child tables
  (`topics`, `chapters`, `key_moments`, `questions`, `speaker_insights`) with
  zero duplicate rows on regeneration.
"""

from typing import Callable, Dict, List, Optional, Sequence, Tuple

from fastapi import status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.authentication.models import User, utc_now
from app.modules.intelligence import service as summary_service
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import emit_notification_safely
from app.modules.intelligence.conversation_prompts import format_transcript_lines
from app.modules.intelligence.conversation_schemas import (
    ConversationOverviewResponse,
    GeminiConversationIntelligenceOutput,
    MeetingChapterDetailResponse,
    MeetingChaptersListResponse,
    MeetingIntelligenceResponse,
    MeetingKeyMomentResponse,
    MeetingKeyMomentsListResponse,
    MeetingQuestionResponse,
    MeetingQuestionsListResponse,
    MeetingSpeakerInsightResponse,
    MeetingSpeakerInsightsListResponse,
    MeetingTopicResponse,
    MeetingTopicsListResponse,
    SpeakerContributionExtractionItem,
)
from app.modules.intelligence.gemini_service import (
    GeminiServiceError,
    GeminiSummarizationService,
)
from app.modules.intelligence.models import (
    MeetingChapterRecord,
    MeetingIntelligence,
    MeetingKeyMoment,
    MeetingQuestion,
    MeetingSpeakerInsight,
    MeetingTopic,
    QuestionResolutionStatus,
)
from app.modules.intelligence.speaker_metrics import (
    SpeakerParticipationMetric,
    TranscriptSignals,
    compute_speaker_participation,
    compute_transcript_fingerprint,
)
from app.modules.meetings.models import Meeting
from app.modules.transcription.models import Transcript, TranscriptionStatus
from app.modules.transcription.service import get_transcript_for_meeting

logger = get_logger(__name__)


def get_gemini_conversation_service() -> GeminiSummarizationService:
    """Reuse MeetBuddy's canonical Gemini 3.5 Flash-Lite service factory."""
    return summary_service.get_gemini_summarization_service()


def _load_intelligence_record(
    db: Session,
    meeting: Meeting,
) -> Optional[MeetingIntelligence]:
    """
    Fetch the canonical `MeetingIntelligence` record with all child collections
    eagerly loaded, strictly scoped to `(meeting.id, meeting.user_id)`.
    """
    return (
        db.query(MeetingIntelligence)
        .options(
            selectinload(MeetingIntelligence.topics),
            selectinload(MeetingIntelligence.chapters),
            selectinload(MeetingIntelligence.key_moments),
            selectinload(MeetingIntelligence.questions),
            selectinload(MeetingIntelligence.speaker_insights),
        )
        .filter(
            MeetingIntelligence.meeting_id == meeting.id,
            MeetingIntelligence.user_id == meeting.user_id,
        )
        .first()
    )


def _require_intelligence_record(
    db: Session,
    meeting: Meeting,
) -> MeetingIntelligence:
    """Return the persisted intelligence snapshot or raise HTTP 404."""
    record = _load_intelligence_record(db, meeting)
    if record is None:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="INTELLIGENCE_NOT_FOUND",
            message="Conversation intelligence has not been generated for this meeting yet.",
        )
    return record


def _load_ready_transcript(
    db: Session,
    meeting: Meeting,
) -> Tuple[
    Transcript,
    List[Tuple[str, Optional[float], Optional[float]]],
    List[SpeakerParticipationMetric],
    TranscriptSignals,
    str,
]:
    """
    Load the meeting's completed Phase 4 transcript, calculate deterministic
    speaker metrics and transcript fingerprint, and prepare formatted lines.
    """
    transcript = get_transcript_for_meeting(db, meeting, include_segments=True)

    if transcript is None:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="TRANSCRIPT_NOT_AVAILABLE",
            message="Generate a transcript for this meeting before running conversation intelligence.",
        )

    if transcript.status != TranscriptionStatus.COMPLETED.value:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="TRANSCRIPT_NOT_READY",
            message=(
                f"Cannot analyze conversation intelligence while transcription status is "
                f"'{transcript.status}'. Wait for transcription to complete first."
            ),
        )

    speaker_metrics, signals = compute_speaker_participation(
        transcript.segments,
        transcript_duration=transcript.duration,
    )

    formatted_lines = format_transcript_lines(
        full_text=transcript.full_text,
        segments=transcript.segments,
        has_speaker_labels=signals.has_speaker_labels,
    )

    if not formatted_lines:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_TRANSCRIPT",
            message="This meeting transcript contains no spoken text to analyze.",
        )

    fingerprint = compute_transcript_fingerprint(
        full_text=transcript.full_text,
        segments=transcript.segments,
    )

    return transcript, formatted_lines, speaker_metrics, signals, fingerprint


def _compute_is_stale(
    db: Session,
    meeting: Meeting,
    record: MeetingIntelligence,
) -> bool:
    """Check whether the meeting's transcript changed since intelligence was last generated."""
    if not record.transcript_fingerprint:
        return False

    transcript = get_transcript_for_meeting(db, meeting, include_segments=True)
    if transcript is None or transcript.status != TranscriptionStatus.COMPLETED.value:
        return False

    current_fingerprint = compute_transcript_fingerprint(
        full_text=transcript.full_text,
        segments=transcript.segments,
    )
    return current_fingerprint != record.transcript_fingerprint


def serialize_intelligence_record(
    record: MeetingIntelligence,
    *,
    is_stale: bool = False,
    reused_existing: bool = False,
) -> MeetingIntelligenceResponse:
    """Convert an ORM `MeetingIntelligence` graph into the canonical API response."""
    return MeetingIntelligenceResponse(
        id=record.id,
        meeting_id=record.meeting_id,
        user_id=record.user_id,
        model_name=record.model_name,
        has_speaker_labels=record.has_speaker_labels,
        has_timestamps=record.has_timestamps,
        timing_precision=record.timing_precision,
        is_stale=is_stale,
        reused_existing=reused_existing,
        overview=ConversationOverviewResponse(
            main_themes=list(record.main_themes or []),
            important_decisions=list(record.important_decisions or []),
            major_blockers=list(record.major_blockers or []),
            unresolved_questions=list(record.unresolved_questions or []),
            important_conclusions=list(record.important_conclusions or []),
            further_discussion_topics=list(record.further_discussion_topics or []),
        ),
        topics=[
            MeetingTopicResponse.model_validate(item) for item in record.topics
        ],
        chapters=[
            MeetingChapterDetailResponse.model_validate(item)
            for item in record.chapters
        ],
        key_moments=[
            MeetingKeyMomentResponse.model_validate(item)
            for item in record.key_moments
        ],
        questions=[
            MeetingQuestionResponse.model_validate(item) for item in record.questions
        ],
        speaker_insights=[
            MeetingSpeakerInsightResponse.model_validate(item)
            for item in record.speaker_insights
        ],
        generated_at=record.generated_at,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _merge_speaker_rows(
    *,
    meeting_id: str,
    speaker_metrics: Sequence[SpeakerParticipationMetric],
    llm_contributions: Sequence[SpeakerContributionExtractionItem],
) -> List[MeetingSpeakerInsight]:
    """
    Combine deterministic speaking statistics (`speaker_metrics.py`) with
    Gemini's qualitative topics and contributions per real speaker.
    """
    qualitative_by_lower: Dict[str, SpeakerContributionExtractionItem] = {
        item.speaker_name.lower(): item for item in llm_contributions
    }

    rows: List[MeetingSpeakerInsight] = []
    for seq_idx, metric in enumerate(speaker_metrics):
        qual = qualitative_by_lower.get(metric.speaker_name.lower())
        rows.append(
            MeetingSpeakerInsight(
                meeting_id=meeting_id,
                sequence_number=seq_idx,
                speaker_name=metric.speaker_name,
                segment_count=metric.segment_count,
                speaking_duration_seconds=metric.speaking_duration_seconds,
                speaking_percentage=metric.speaking_percentage,
                duration_is_estimated=metric.duration_is_estimated,
                main_topics=list(qual.main_topics) if qual else [],
                key_contributions=list(qual.key_contributions) if qual else [],
            )
        )
    return rows


def _run_analysis_and_persist(
    db: Session,
    meeting: Meeting,
    current_user: User,
    existing_record: Optional[MeetingIntelligence],
    *,
    formatted_lines: Sequence[Tuple[str, Optional[float], Optional[float]]],
    speaker_metrics: Sequence[SpeakerParticipationMetric],
    signals: TranscriptSignals,
    transcript_fingerprint: str,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> MeetingIntelligence:
    """
    Execute chunk-aware Gemini conversation intelligence analysis and persist
    the parent `MeetingIntelligence` row plus all normalized child rows
    atomically in a single SQLite transaction.
    """
    factory = gemini_service_factory or get_gemini_conversation_service
    gemini_service = factory()

    try:
        structured: GeminiConversationIntelligenceOutput = (
            gemini_service.analyze_conversation_with_chunking(
                meeting_title=meeting.title,
                meeting_description=meeting.description,
                formatted_lines=formatted_lines,
                has_speaker_labels=signals.has_speaker_labels,
                has_timestamps=signals.has_timestamps,
                known_speakers=signals.known_speakers,
            )
        )
    except GeminiServiceError as exc:
        raise AppException(
            status_code=exc.http_status,
            error_code=exc.error_code,
            message=exc.message,
        )

    now = utc_now()
    overview = structured.overview

    if existing_record is not None:
        record = existing_record
        record.model_name = gemini_service.model_name
        record.transcript_fingerprint = transcript_fingerprint
        record.has_speaker_labels = signals.has_speaker_labels
        record.has_timestamps = signals.has_timestamps
        record.timing_precision = signals.timing_precision
        record.main_themes = list(overview.main_themes)
        record.important_decisions = list(overview.important_decisions)
        record.major_blockers = list(overview.major_blockers)
        record.unresolved_questions = list(overview.unresolved_questions)
        record.important_conclusions = list(overview.important_conclusions)
        record.further_discussion_topics = list(overview.further_discussion_topics)
        record.generated_at = now
        record.updated_at = now

        # Clear existing child rows and flush deletes BEFORE inserting replacements
        # so SQLite unique constraints on (intelligence_id, sequence_number) never collide.
        record.topics.clear()
        record.chapters.clear()
        record.key_moments.clear()
        record.questions.clear()
        record.speaker_insights.clear()
        db.flush()
    else:
        record = MeetingIntelligence(
            meeting_id=meeting.id,
            user_id=current_user.id,
            model_name=gemini_service.model_name,
            transcript_fingerprint=transcript_fingerprint,
            has_speaker_labels=signals.has_speaker_labels,
            has_timestamps=signals.has_timestamps,
            timing_precision=signals.timing_precision,
            main_themes=list(overview.main_themes),
            important_decisions=list(overview.important_decisions),
            major_blockers=list(overview.major_blockers),
            unresolved_questions=list(overview.unresolved_questions),
            important_conclusions=list(overview.important_conclusions),
            further_discussion_topics=list(overview.further_discussion_topics),
            generated_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(record)

    record.topics.extend(
        [
            MeetingTopic(
                meeting_id=meeting.id,
                sequence_number=idx,
                title=item.title,
                description=item.description,
                subtopics=list(item.subtopics),
                speakers=list(item.speakers),
                start_time=item.start_time,
                end_time=item.end_time,
                timestamps=list(item.timestamps),
            )
            for idx, item in enumerate(structured.topics)
        ]
    )

    record.chapters.extend(
        [
            MeetingChapterRecord(
                meeting_id=meeting.id,
                sequence_number=idx,
                title=item.title,
                description=item.description,
                start_time=item.start_time,
                end_time=item.end_time,
                related_topics=list(item.related_topics),
            )
            for idx, item in enumerate(structured.chapters)
        ]
    )

    record.key_moments.extend(
        [
            MeetingKeyMoment(
                meeting_id=meeting.id,
                sequence_number=idx,
                title=item.title,
                explanation=item.explanation,
                category=item.category,
                speaker=item.speaker,
                timestamp=item.timestamp,
                transcript_excerpt=item.transcript_excerpt,
            )
            for idx, item in enumerate(structured.key_moments)
        ]
    )

    record.questions.extend(
        [
            MeetingQuestion(
                meeting_id=meeting.id,
                sequence_number=idx,
                question_text=item.question_text,
                asked_by=item.asked_by,
                timestamp=item.timestamp,
                status=item.status,
                answer_text=item.answer_text,
                answered_by=item.answered_by,
            )
            for idx, item in enumerate(structured.questions)
        ]
    )

    record.speaker_insights.extend(
        _merge_speaker_rows(
            meeting_id=meeting.id,
            speaker_metrics=speaker_metrics,
            llm_contributions=structured.speaker_contributions,
        )
    )

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Failed to persist conversation intelligence for meeting %s: %s",
            meeting.id,
            exc,
        )
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save the generated conversation intelligence. Please try again.",
        )

    emit_notification_safely(
        db,
        user_id=current_user.id,
        notification_type=NotificationType.INTELLIGENCE_GENERATED,
        title=f"Intelligence ready: {meeting.title}",
        message=f"Topic & conversation intelligence generated for {meeting.title}.",
        meeting_id=meeting.id,
        action_url=f"/meetings/{meeting.id}",
    )

    persisted = _load_intelligence_record(db, meeting)
    if persisted is None:  # pragma: no cover - defensive guard
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Conversation intelligence was saved but could not be reloaded.",
        )

    logger.info(
        "Saved conversation intelligence for meeting=%s model=%s topics=%d chapters=%d "
        "moments=%d questions=%d speakers=%d",
        meeting.id,
        persisted.model_name,
        len(persisted.topics),
        len(persisted.chapters),
        len(persisted.key_moments),
        len(persisted.questions),
        len(persisted.speaker_insights),
    )
    return persisted


def generate_meeting_intelligence(
    db: Session,
    meeting: Meeting,
    current_user: User,
    *,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> MeetingIntelligenceResponse:
    """
    Generate (or smartly reuse) Phase 7 Topic & Conversation Intelligence for `meeting`.

    - If previously generated intelligence matches the current transcript fingerprint,
      returns the stored result immediately with `reused_existing=True` and ZERO
      Gemini API calls.
    - If no intelligence exists yet OR the transcript changed since the last run,
      calls Gemini and persists the refreshed intelligence atomically.
    """
    _, formatted_lines, speaker_metrics, signals, fingerprint = _load_ready_transcript(
        db, meeting
    )

    existing = _load_intelligence_record(db, meeting)
    if existing is not None and existing.transcript_fingerprint == fingerprint:
        logger.info(
            "Reusing cached conversation intelligence for meeting=%s (transcript unchanged)",
            meeting.id,
        )
        return serialize_intelligence_record(
            existing,
            is_stale=False,
            reused_existing=True,
        )

    persisted = _run_analysis_and_persist(
        db=db,
        meeting=meeting,
        current_user=current_user,
        existing_record=existing,
        formatted_lines=formatted_lines,
        speaker_metrics=speaker_metrics,
        signals=signals,
        transcript_fingerprint=fingerprint,
        gemini_service_factory=gemini_service_factory,
    )
    return serialize_intelligence_record(
        persisted,
        is_stale=False,
        reused_existing=False,
    )


def regenerate_meeting_intelligence(
    db: Session,
    meeting: Meeting,
    current_user: User,
    *,
    gemini_service_factory: Optional[
        Callable[[], GeminiSummarizationService]
    ] = None,
) -> MeetingIntelligenceResponse:
    """
    Explicitly re-run Gemini conversation intelligence analysis on the current
    transcript and replace all stored child rows atomically with zero duplicates.
    """
    _, formatted_lines, speaker_metrics, signals, fingerprint = _load_ready_transcript(
        db, meeting
    )
    existing = _load_intelligence_record(db, meeting)

    persisted = _run_analysis_and_persist(
        db=db,
        meeting=meeting,
        current_user=current_user,
        existing_record=existing,
        formatted_lines=formatted_lines,
        speaker_metrics=speaker_metrics,
        signals=signals,
        transcript_fingerprint=fingerprint,
        gemini_service_factory=gemini_service_factory,
    )
    return serialize_intelligence_record(
        persisted,
        is_stale=False,
        reused_existing=False,
    )


def get_meeting_intelligence(
    db: Session,
    meeting: Meeting,
) -> MeetingIntelligenceResponse:
    """Return the consolidated Phase 7 conversation intelligence for `meeting`."""
    record = _require_intelligence_record(db, meeting)
    is_stale = _compute_is_stale(db, meeting, record)
    return serialize_intelligence_record(
        record,
        is_stale=is_stale,
        reused_existing=False,
    )


def get_meeting_topics(
    db: Session,
    meeting: Meeting,
) -> MeetingTopicsListResponse:
    """Return extracted topics for `meeting`."""
    record = _require_intelligence_record(db, meeting)
    topics = [MeetingTopicResponse.model_validate(item) for item in record.topics]
    return MeetingTopicsListResponse(
        meeting_id=record.meeting_id,
        generated_at=record.generated_at,
        total=len(topics),
        topics=topics,
    )


def get_meeting_chapters(
    db: Session,
    meeting: Meeting,
) -> MeetingChaptersListResponse:
    """Return chronological chapters for `meeting`."""
    record = _require_intelligence_record(db, meeting)
    chapters = [
        MeetingChapterDetailResponse.model_validate(item) for item in record.chapters
    ]
    return MeetingChaptersListResponse(
        meeting_id=record.meeting_id,
        generated_at=record.generated_at,
        total=len(chapters),
        chapters=chapters,
    )


def get_meeting_key_moments(
    db: Session,
    meeting: Meeting,
) -> MeetingKeyMomentsListResponse:
    """Return key moments for `meeting`."""
    record = _require_intelligence_record(db, meeting)
    moments = [
        MeetingKeyMomentResponse.model_validate(item) for item in record.key_moments
    ]
    return MeetingKeyMomentsListResponse(
        meeting_id=record.meeting_id,
        generated_at=record.generated_at,
        total=len(moments),
        key_moments=moments,
    )


def get_meeting_questions(
    db: Session,
    meeting: Meeting,
) -> MeetingQuestionsListResponse:
    """Return tracked questions and resolution counts for `meeting`."""
    record = _require_intelligence_record(db, meeting)
    questions = [
        MeetingQuestionResponse.model_validate(item) for item in record.questions
    ]
    answered_count = sum(
        1 for q in questions if q.status == QuestionResolutionStatus.ANSWERED.value
    )
    partially_answered_count = sum(
        1
        for q in questions
        if q.status == QuestionResolutionStatus.PARTIALLY_ANSWERED.value
    )
    unresolved_count = sum(
        1 for q in questions if q.status == QuestionResolutionStatus.UNRESOLVED.value
    )
    return MeetingQuestionsListResponse(
        meeting_id=record.meeting_id,
        generated_at=record.generated_at,
        total=len(questions),
        answered_count=answered_count,
        partially_answered_count=partially_answered_count,
        unresolved_count=unresolved_count,
        questions=questions,
    )


def get_meeting_speaker_insights(
    db: Session,
    meeting: Meeting,
) -> MeetingSpeakerInsightsListResponse:
    """Return speaker participation insights for `meeting`."""
    record = _require_intelligence_record(db, meeting)
    insights = [
        MeetingSpeakerInsightResponse.model_validate(item)
        for item in record.speaker_insights
    ]
    return MeetingSpeakerInsightsListResponse(
        meeting_id=record.meeting_id,
        generated_at=record.generated_at,
        has_speaker_labels=record.has_speaker_labels,
        has_timestamps=record.has_timestamps,
        timing_precision=record.timing_precision,
        total=len(insights),
        speaker_insights=insights,
    )
