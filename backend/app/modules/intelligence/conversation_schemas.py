"""
Pydantic schemas and strict validation helpers for MeetBuddy Phase 7
(Topic & Conversation Intelligence).

Separates two clean layers:
1. **Gemini Output Validation Schemas (`GeminiConversationIntelligenceOutput`)**:
   - Validates and normalizes structured JSON returned by Gemini 3.5 Flash-Lite.
   - Strips placeholder speaker names (`"unknown"`, `"n/a"`), normalizes timestamp
     strings or floats into non-negative seconds, constrains categories and
     question statuses to allowed enums, and sorts chapters chronologically.
2. **REST API Response Schemas (`MeetingIntelligenceResponse` and per-section
   collection responses)**:
   - Serializes persisted SQLAlchemy records cleanly for the Next.js frontend.
"""

from datetime import datetime
from typing import Any, List, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.intelligence.models import (
    KeyMomentCategory,
    QuestionResolutionStatus,
    TimingPrecision,
)
from app.modules.intelligence.schemas import (
    _NON_SPEAKER_PLACEHOLDERS,
    _clean_string_list,
    _parse_optional_seconds,
)


def _clean_optional_speaker(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(str(value).split()).strip()
    if cleaned.lower() in _NON_SPEAKER_PLACEHOLDERS:
        return None
    return cleaned[:120]


def _clean_speaker_list(values: Optional[Sequence[Any]]) -> List[str]:
    if not values:
        return []
    cleaned: List[str] = []
    seen: set[str] = set()
    for raw in values:
        speaker = _clean_optional_speaker(str(raw) if raw is not None else None)
        if not speaker:
            continue
        key = speaker.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(speaker)
    return cleaned


def _clean_timestamp_list(values: Optional[Sequence[Any]]) -> List[float]:
    if not values:
        return []
    parsed: List[float] = []
    seen: set[float] = set()
    for raw in values:
        sec = _parse_optional_seconds(raw)
        if sec is None:
            continue
        rounded = round(sec, 2)
        if rounded not in seen:
            seen.add(rounded)
            parsed.append(rounded)
    parsed.sort()
    return parsed


def _normalize_key_moment_category(value: Any) -> str:
    """Map free-form or enum category strings safely onto `KeyMomentCategory`."""
    if isinstance(value, KeyMomentCategory):
        return value.value
    raw = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    allowed = {member.value for member in KeyMomentCategory}
    if raw in allowed:
        return raw

    aliases = {
        "decisions": KeyMomentCategory.DECISION.value,
        "important_decision": KeyMomentCategory.DECISION.value,
        "announcements": KeyMomentCategory.ANNOUNCEMENT.value,
        "major_announcement": KeyMomentCategory.ANNOUNCEMENT.value,
        "discussion": KeyMomentCategory.DISCUSSION_POINT.value,
        "important_discussion": KeyMomentCategory.DISCUSSION_POINT.value,
        "key_point": KeyMomentCategory.DISCUSSION_POINT.value,
        "problem": KeyMomentCategory.BLOCKER.value,
        "problems": KeyMomentCategory.BLOCKER.value,
        "issue": KeyMomentCategory.BLOCKER.value,
        "risk": KeyMomentCategory.BLOCKER.value,
        "blockers": KeyMomentCategory.BLOCKER.value,
        "agreements": KeyMomentCategory.AGREEMENT.value,
        "alignment": KeyMomentCategory.AGREEMENT.value,
        "disagreements": KeyMomentCategory.DISAGREEMENT.value,
        "conflict": KeyMomentCategory.DISAGREEMENT.value,
        "concern": KeyMomentCategory.DISAGREEMENT.value,
        "conclusions": KeyMomentCategory.CONCLUSION.value,
        "outcome": KeyMomentCategory.CONCLUSION.value,
    }
    return aliases.get(raw, KeyMomentCategory.DISCUSSION_POINT.value)


def _normalize_question_status(value: Any) -> str:
    """Map question resolution strings safely onto `QuestionResolutionStatus`."""
    if isinstance(value, QuestionResolutionStatus):
        return value.value
    raw = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    allowed = {member.value for member in QuestionResolutionStatus}
    if raw in allowed:
        return raw

    if "partial" in raw:
        return QuestionResolutionStatus.PARTIALLY_ANSWERED.value
    if raw in {"resolved", "yes", "addressed"}:
        return QuestionResolutionStatus.ANSWERED.value
    return QuestionResolutionStatus.UNRESOLVED.value


# -----------------------------------------------------------------------------
# Layer 1: Structured Gemini Output Schemas
# -----------------------------------------------------------------------------


class TopicExtractionItem(BaseModel):
    """Feature A — Single extracted discussion topic."""

    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="")
    subtopics: List[str] = Field(default_factory=list)
    speakers: List[str] = Field(default_factory=list)
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    timestamps: List[float] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Topic title cannot be blank.")
        return cleaned[:200]

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        return " ".join(value.split()).strip()

    @field_validator("subtopics", mode="before")
    @classmethod
    def clean_subtopics(cls, value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return _clean_string_list(value, max_length=140)

    @field_validator("speakers", mode="before")
    @classmethod
    def clean_speakers(cls, value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return _clean_speaker_list(value)

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def parse_time(cls, value: Any) -> Optional[float]:
        return _parse_optional_seconds(value)

    @field_validator("timestamps", mode="before")
    @classmethod
    def parse_timestamps(cls, value: Any) -> List[float]:
        if not isinstance(value, list):
            return []
        return _clean_timestamp_list(value)

    @model_validator(mode="after")
    def harmonize_timestamps(self) -> "TopicExtractionItem":
        if self.start_time is None and self.timestamps:
            self.start_time = self.timestamps[0]
        elif self.start_time is not None and not self.timestamps:
            self.timestamps = [round(self.start_time, 2)]

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time < self.start_time
        ):
            self.end_time = self.start_time
        return self


class ChapterExtractionItem(BaseModel):
    """Feature B — Single chronological meeting chapter."""

    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="")
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    related_topics: List[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Chapter title cannot be blank.")
        return cleaned[:200]

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        return " ".join(value.split()).strip()

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def parse_time(cls, value: Any) -> Optional[float]:
        return _parse_optional_seconds(value)

    @field_validator("related_topics", mode="before")
    @classmethod
    def clean_related_topics(cls, value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return _clean_string_list(value, max_length=120)

    @model_validator(mode="after")
    def ensure_valid_range(self) -> "ChapterExtractionItem":
        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time < self.start_time
        ):
            self.end_time = self.start_time
        return self


class KeyMomentExtractionItem(BaseModel):
    """Feature C — Single categorized key moment grounded in the transcript."""

    title: str = Field(..., min_length=1, max_length=200)
    explanation: str = Field(..., min_length=1)
    category: str = Field(default=KeyMomentCategory.DISCUSSION_POINT.value)
    speaker: Optional[str] = None
    timestamp: Optional[float] = None
    transcript_excerpt: Optional[str] = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Key moment title cannot be blank.")
        return cleaned[:200]

    @field_validator("explanation")
    @classmethod
    def clean_explanation(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Key moment explanation cannot be blank.")
        return cleaned

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: Any) -> str:
        return _normalize_key_moment_category(value)

    @field_validator("speaker", mode="before")
    @classmethod
    def normalize_speaker(cls, value: Any) -> Optional[str]:
        return _clean_optional_speaker(value)

    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, value: Any) -> Optional[float]:
        return _parse_optional_seconds(value)

    @field_validator("transcript_excerpt", mode="before")
    @classmethod
    def clean_excerpt(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(str(value).split()).strip()
        return cleaned[:600] if cleaned else None


class QuestionExtractionItem(BaseModel):
    """Feature D — Single question raised during the meeting and its resolution."""

    question_text: str = Field(..., min_length=1)
    asked_by: Optional[str] = None
    timestamp: Optional[float] = None
    status: str = Field(default=QuestionResolutionStatus.UNRESOLVED.value)
    answer_text: Optional[str] = None
    answered_by: Optional[str] = None

    @field_validator("question_text")
    @classmethod
    def clean_question(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Question text cannot be blank.")
        return cleaned

    @field_validator("asked_by", "answered_by", mode="before")
    @classmethod
    def normalize_speaker(cls, value: Any) -> Optional[str]:
        return _clean_optional_speaker(value)

    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, value: Any) -> Optional[float]:
        return _parse_optional_seconds(value)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Any) -> str:
        return _normalize_question_status(value)

    @field_validator("answer_text", mode="before")
    @classmethod
    def clean_answer(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(str(value).split()).strip()
        return cleaned or None

    @model_validator(mode="after")
    def enforce_evidence_consistency(self) -> "QuestionExtractionItem":
        # Never mark a question as answered if no answer text was extracted
        if (
            self.status == QuestionResolutionStatus.ANSWERED.value
            and not self.answer_text
        ):
            self.status = QuestionResolutionStatus.UNRESOLVED.value
        if self.status == QuestionResolutionStatus.UNRESOLVED.value:
            self.answer_text = None
            self.answered_by = None
        return self


class SpeakerContributionExtractionItem(BaseModel):
    """Feature E (LLM qualitative part) — Main topics and key contributions per speaker."""

    speaker_name: str = Field(..., min_length=1, max_length=120)
    main_topics: List[str] = Field(default_factory=list)
    key_contributions: List[str] = Field(default_factory=list)

    @field_validator("speaker_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = _clean_optional_speaker(value)
        if not cleaned:
            raise ValueError("Speaker name cannot be blank or placeholder.")
        return cleaned

    @field_validator("main_topics", mode="before")
    @classmethod
    def clean_topics(cls, value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return _clean_string_list(value, max_length=120)

    @field_validator("key_contributions", mode="before")
    @classmethod
    def clean_contributions(cls, value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return _clean_string_list(value, max_length=300)


class ConversationOverviewOutput(BaseModel):
    """Feature F — Consolidated Conversation Intelligence Overview lists."""

    main_themes: List[str] = Field(default_factory=list)
    important_decisions: List[str] = Field(default_factory=list)
    major_blockers: List[str] = Field(default_factory=list)
    unresolved_questions: List[str] = Field(default_factory=list)
    important_conclusions: List[str] = Field(default_factory=list)
    further_discussion_topics: List[str] = Field(default_factory=list)

    @field_validator(
        "main_themes",
        "important_decisions",
        "major_blockers",
        "unresolved_questions",
        "important_conclusions",
        "further_discussion_topics",
        mode="before",
    )
    @classmethod
    def clean_lists(cls, value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return _clean_string_list(value, max_length=320)


class GeminiConversationIntelligenceOutput(BaseModel):
    """Complete validated Phase 7 structured JSON payload returned by Gemini."""

    topics: List[TopicExtractionItem] = Field(default_factory=list)
    chapters: List[ChapterExtractionItem] = Field(default_factory=list)
    key_moments: List[KeyMomentExtractionItem] = Field(default_factory=list)
    questions: List[QuestionExtractionItem] = Field(default_factory=list)
    speaker_contributions: List[SpeakerContributionExtractionItem] = Field(
        default_factory=list
    )
    overview: ConversationOverviewOutput = Field(
        default_factory=ConversationOverviewOutput
    )

    @model_validator(mode="after")
    def post_process_chronology_and_grounding(
        self,
    ) -> "GeminiConversationIntelligenceOutput":
        # Sort chapters chronologically whenever timestamps are present
        if any(ch.start_time is not None for ch in self.chapters):
            indexed = list(enumerate(self.chapters))
            indexed.sort(
                key=lambda pair: (
                    pair[1].start_time is None,
                    pair[1].start_time if pair[1].start_time is not None else 0.0,
                    pair[0],
                )
            )
            self.chapters = [pair[1] for pair in indexed]

        # Backfill overview.unresolved_questions from tracked unresolved questions if omitted
        if not self.overview.unresolved_questions:
            unresolved = [
                q.question_text
                for q in self.questions
                if q.status == QuestionResolutionStatus.UNRESOLVED.value
            ]
            if unresolved:
                self.overview.unresolved_questions = _clean_string_list(
                    unresolved, max_length=320
                )

        # Backfill overview.main_themes from extracted topic titles if omitted
        if not self.overview.main_themes and self.topics:
            self.overview.main_themes = _clean_string_list(
                [topic.title for topic in self.topics], max_length=160
            )

        return self


def enforce_transcript_grounding(
    output: GeminiConversationIntelligenceOutput,
    *,
    has_speaker_labels: bool,
    has_timestamps: bool,
    known_speakers: Sequence[str],
) -> GeminiConversationIntelligenceOutput:
    """
    Post-validation grounding guard guaranteeing:
    - When a transcript has NO speaker labels, no invented speaker names survive.
    - When a transcript has speaker labels, speaker references are normalized to
      the real speaker labels present in the transcript.
    - When a transcript has NO timestamps, no invented timestamps survive.
    """
    canonical_by_lower = {name.lower(): name for name in known_speakers if name}

    def _ground_speaker(name: Optional[str]) -> Optional[str]:
        if not has_speaker_labels or not name:
            return None
        if not canonical_by_lower:
            return None
        exact = canonical_by_lower.get(name.lower())
        if exact:
            return exact
        # Allow unambiguous partial match (e.g., "Sarah" matching "Sarah Chen")
        lowered = name.lower()
        partial_matches = [
            canonical
            for key, canonical in canonical_by_lower.items()
            if lowered in key or key in lowered
        ]
        if len(partial_matches) == 1:
            return partial_matches[0]
        return None

    for topic in output.topics:
        if not has_speaker_labels:
            topic.speakers = []
        else:
            grounded = [_ground_speaker(s) for s in topic.speakers]
            topic.speakers = _clean_speaker_list([s for s in grounded if s])

        if not has_timestamps:
            topic.start_time = None
            topic.end_time = None
            topic.timestamps = []

    for chapter in output.chapters:
        if not has_timestamps:
            chapter.start_time = None
            chapter.end_time = None

    for moment in output.key_moments:
        moment.speaker = _ground_speaker(moment.speaker)
        if not has_timestamps:
            moment.timestamp = None

    for question in output.questions:
        question.asked_by = _ground_speaker(question.asked_by)
        question.answered_by = _ground_speaker(question.answered_by)
        if not has_timestamps:
            question.timestamp = None

    if not has_speaker_labels:
        output.speaker_contributions = []
    else:
        grounded_contributions: List[SpeakerContributionExtractionItem] = []
        seen_speakers: set[str] = set()
        for contrib in output.speaker_contributions:
            matched = _ground_speaker(contrib.speaker_name)
            if not matched:
                continue
            key = matched.lower()
            if key in seen_speakers:
                continue
            seen_speakers.add(key)
            contrib.speaker_name = matched
            grounded_contributions.append(contrib)
        output.speaker_contributions = grounded_contributions

    return output


# -----------------------------------------------------------------------------
# Layer 2: REST API Response Schemas (Milestone D & Frontend Contract)
# -----------------------------------------------------------------------------


class MeetingTopicResponse(BaseModel):
    id: str
    sequence_number: int
    title: str
    description: str
    subtopics: List[str] = Field(default_factory=list)
    speakers: List[str] = Field(default_factory=list)
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    timestamps: List[float] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class MeetingChapterDetailResponse(BaseModel):
    id: str
    sequence_number: int
    title: str
    description: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    related_topics: List[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class MeetingKeyMomentResponse(BaseModel):
    id: str
    sequence_number: int
    title: str
    explanation: str
    category: str
    speaker: Optional[str] = None
    timestamp: Optional[float] = None
    transcript_excerpt: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class MeetingQuestionResponse(BaseModel):
    id: str
    sequence_number: int
    question_text: str
    asked_by: Optional[str] = None
    timestamp: Optional[float] = None
    status: str
    answer_text: Optional[str] = None
    answered_by: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class MeetingSpeakerInsightResponse(BaseModel):
    id: str
    sequence_number: int
    speaker_name: str
    segment_count: int
    speaking_duration_seconds: Optional[float] = None
    speaking_percentage: Optional[float] = None
    duration_is_estimated: bool
    main_topics: List[str] = Field(default_factory=list)
    key_contributions: List[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ConversationOverviewResponse(BaseModel):
    main_themes: List[str] = Field(default_factory=list)
    important_decisions: List[str] = Field(default_factory=list)
    major_blockers: List[str] = Field(default_factory=list)
    unresolved_questions: List[str] = Field(default_factory=list)
    important_conclusions: List[str] = Field(default_factory=list)
    further_discussion_topics: List[str] = Field(default_factory=list)


class MeetingIntelligenceResponse(BaseModel):
    """Consolidated Phase 7 Topic & Conversation Intelligence API response."""

    id: str
    meeting_id: str
    user_id: str
    model_name: Optional[str] = None
    has_speaker_labels: bool = False
    has_timestamps: bool = False
    timing_precision: str = TimingPrecision.UNAVAILABLE.value
    is_stale: bool = False
    reused_existing: bool = False
    overview: ConversationOverviewResponse
    topics: List[MeetingTopicResponse] = Field(default_factory=list)
    chapters: List[MeetingChapterDetailResponse] = Field(default_factory=list)
    key_moments: List[MeetingKeyMomentResponse] = Field(default_factory=list)
    questions: List[MeetingQuestionResponse] = Field(default_factory=list)
    speaker_insights: List[MeetingSpeakerInsightResponse] = Field(default_factory=list)
    generated_at: datetime
    created_at: datetime
    updated_at: datetime


class MeetingTopicsListResponse(BaseModel):
    meeting_id: str
    generated_at: datetime
    total: int
    topics: List[MeetingTopicResponse] = Field(default_factory=list)


class MeetingChaptersListResponse(BaseModel):
    meeting_id: str
    generated_at: datetime
    total: int
    chapters: List[MeetingChapterDetailResponse] = Field(default_factory=list)


class MeetingKeyMomentsListResponse(BaseModel):
    meeting_id: str
    generated_at: datetime
    total: int
    key_moments: List[MeetingKeyMomentResponse] = Field(default_factory=list)


class MeetingQuestionsListResponse(BaseModel):
    meeting_id: str
    generated_at: datetime
    total: int
    answered_count: int
    partially_answered_count: int
    unresolved_count: int
    questions: List[MeetingQuestionResponse] = Field(default_factory=list)


class MeetingSpeakerInsightsListResponse(BaseModel):
    meeting_id: str
    generated_at: datetime
    has_speaker_labels: bool
    has_timestamps: bool
    timing_precision: str
    total: int
    speaker_insights: List[MeetingSpeakerInsightResponse] = Field(default_factory=list)
