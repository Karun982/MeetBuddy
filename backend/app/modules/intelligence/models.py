"""
SQLAlchemy ORM models for MeetBuddy AI Intelligence (Phases 5 & 7).

Tables defined here:
- `meeting_summaries` (Phase 5): Canonical AI meeting summary linked 1-to-1 with a `Meeting`.
- `meeting_intelligence` (Phase 7): Canonical Conversation Intelligence container and
  consolidated overview linked 1-to-1 with a `Meeting`. Tracks `transcript_fingerprint`
  and `generated_at` so unchanged transcripts reuse stored intelligence without
  unnecessary Gemini calls.
- `meeting_topics` (Phase 7): Extracted discussion topics with subtopics, speakers,
  and transcript timestamps.
- `meeting_chapters` (Phase 7): Chronological meeting chapters with start/end timestamps
  and associated topics.
- `meeting_key_moments` (Phase 7): Categorized key moments grounded in transcript excerpts.
- `meeting_questions` (Phase 7): Questions raised during the meeting and their
  resolution status (`answered`, `unresolved`, `partially_answered`).
- `meeting_speaker_insights` (Phase 7): Per-speaker segment counts, exact/estimated
  speaking durations, speaking percentages, main topics, and key contributions.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.modules.authentication.models import generate_uuid, utc_now

if TYPE_CHECKING:
    from app.modules.authentication.models import User
    from app.modules.meetings.models import Meeting


class KeyMomentCategory(str, Enum):
    """Allowed categories for Phase 7 meeting key moments."""

    DECISION = "decision"
    ANNOUNCEMENT = "announcement"
    DISCUSSION_POINT = "discussion_point"
    BLOCKER = "blocker"
    AGREEMENT = "agreement"
    DISAGREEMENT = "disagreement"
    CONCLUSION = "conclusion"


class QuestionResolutionStatus(str, Enum):
    """Allowed resolution states for Phase 7 question tracking."""

    ANSWERED = "answered"
    UNRESOLVED = "unresolved"
    PARTIALLY_ANSWERED = "partially_answered"


class TimingPrecision(str, Enum):
    """Indicates how accurately speaking durations were computed from transcript timestamps."""

    EXACT = "exact"
    ESTIMATED = "estimated"
    UNAVAILABLE = "unavailable"


class MeetingSummary(Base):
    """Structured AI meeting summary owned by one user and linked 1-to-1 with one meeting."""

    __tablename__ = "meeting_summaries"

    # UUID primary key matching Phases 2–4 (`users.id`, `meetings.id`, `transcripts.id`)
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # One-to-one foreign key to `meetings.id` (`unique=True`).
    # Deleting a meeting automatically deletes its summary via ON DELETE CASCADE.
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # Owner foreign key enabling fast, ownership-scoped queries
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Exact Gemini model identifier used to generate this summary (e.g. `gemini-3.5-flash-lite`)
    model_name: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        default=None,
    )

    # A. Concise high-level overview paragraph explaining purpose, topics, and outcome
    overview: Mapped[str] = mapped_column(Text, nullable=False)

    # B. Detailed structured sections: `[{"heading": "...", "content": "..."}]`
    detailed_summary: Mapped[List[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # C. Concise bullet list of key discussion points: `["Point 1", "Point 2"]`
    key_points: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # D. Explicit decisions made: `[{"description": "...", "context": "...", "speaker": "...|None"}]`
    decisions: Mapped[List[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # E. Concise list of key discussion topics: `["Topic 1", "Topic 2"]`
    topics: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # F. Chronological meeting outline / chapters:
    # `[{"title": "...", "summary": "...", "start_time": 0.0 | None}]`
    chapters: Mapped[List[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # UTC audit timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    # ORM relationships
    meeting: Mapped["Meeting"] = relationship("Meeting", back_populates="summary")
    user: Mapped["User"] = relationship("User", back_populates="summaries")


class MeetingIntelligence(Base):
    """
    Canonical Phase 7 Topic & Conversation Intelligence record linked 1-to-1 with a `Meeting`.

    Stores the consolidated Conversation Intelligence Overview (Feature F) plus metadata
    (`transcript_fingerprint`, `timing_precision`, `generated_at`) and owns child rows for
    topics, chapters, key moments, questions, and speaker insights.
    """

    __tablename__ = "meeting_intelligence"

    __table_args__ = (
        CheckConstraint(
            "timing_precision IN ('exact', 'estimated', 'unavailable')",
            name="ck_meeting_intelligence_timing_precision",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # One-to-one FK to `meetings.id`: guarantees one canonical intelligence snapshot per meeting
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # Owning user FK for strict per-user isolation
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    model_name: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        default=None,
    )

    # SHA-256 fingerprint of the analyzed transcript so unchanged transcripts avoid duplicate AI calls
    transcript_fingerprint: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        default=None,
    )

    # Honest metadata describing what signals were actually present in the transcript
    has_speaker_labels: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    has_timestamps: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    timing_precision: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=TimingPrecision.UNAVAILABLE.value,
    )

    # Feature F — Consolidated Conversation Intelligence Overview lists
    main_themes: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    important_decisions: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    major_blockers: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    unresolved_questions: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    important_conclusions: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    further_discussion_topics: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # Tracks when intelligence was most recently generated/regenerated
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    # Parent ORM relationships
    meeting: Mapped["Meeting"] = relationship("Meeting", back_populates="intelligence")
    user: Mapped["User"] = relationship("User", back_populates="intelligence_records")

    # Ordered child collections with full delete-orphan cascade for clean regeneration
    topics: Mapped[List["MeetingTopic"]] = relationship(
        "MeetingTopic",
        back_populates="intelligence",
        cascade="all, delete-orphan",
        order_by="MeetingTopic.sequence_number",
    )
    chapters: Mapped[List["MeetingChapterRecord"]] = relationship(
        "MeetingChapterRecord",
        back_populates="intelligence",
        cascade="all, delete-orphan",
        order_by="MeetingChapterRecord.sequence_number",
    )
    key_moments: Mapped[List["MeetingKeyMoment"]] = relationship(
        "MeetingKeyMoment",
        back_populates="intelligence",
        cascade="all, delete-orphan",
        order_by="MeetingKeyMoment.sequence_number",
    )
    questions: Mapped[List["MeetingQuestion"]] = relationship(
        "MeetingQuestion",
        back_populates="intelligence",
        cascade="all, delete-orphan",
        order_by="MeetingQuestion.sequence_number",
    )
    speaker_insights: Mapped[List["MeetingSpeakerInsight"]] = relationship(
        "MeetingSpeakerInsight",
        back_populates="intelligence",
        cascade="all, delete-orphan",
        order_by="MeetingSpeakerInsight.sequence_number",
    )


class MeetingTopic(Base):
    """Feature A — Extracted major topic discussed in a meeting with subtopics, speakers, and timestamps."""

    __tablename__ = "meeting_topics"

    __table_args__ = (
        UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_topics_intelligence_seq",
        ),
        Index("ix_meeting_topics_meeting_seq", "meeting_id", "sequence_number"),
        CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_topics_seq_non_negative",
        ),
        CheckConstraint(
            "start_time IS NULL OR start_time >= 0",
            name="ck_meeting_topics_start_non_negative",
        ),
        CheckConstraint(
            "end_time IS NULL OR end_time >= 0",
            name="ck_meeting_topics_end_non_negative",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meeting_intelligence.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subtopics: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    speakers: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    start_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    end_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    # Ordered list of relevant timestamp offsets in seconds where this topic appears
    timestamps: Mapped[List[float]] = mapped_column(JSON, nullable=False, default=list)

    intelligence: Mapped["MeetingIntelligence"] = relationship(
        "MeetingIntelligence",
        back_populates="topics",
    )


class MeetingChapterRecord(Base):
    """Feature B — Chronological meeting chapter with time range and associated topics."""

    __tablename__ = "meeting_chapters"

    __table_args__ = (
        UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_chapters_intelligence_seq",
        ),
        Index("ix_meeting_chapters_meeting_seq", "meeting_id", "sequence_number"),
        CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_chapters_seq_non_negative",
        ),
        CheckConstraint(
            "start_time IS NULL OR start_time >= 0",
            name="ck_meeting_chapters_start_non_negative",
        ),
        CheckConstraint(
            "end_time IS NULL OR end_time >= 0",
            name="ck_meeting_chapters_end_non_negative",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meeting_intelligence.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    start_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    end_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    related_topics: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)

    intelligence: Mapped["MeetingIntelligence"] = relationship(
        "MeetingIntelligence",
        back_populates="chapters",
    )


class MeetingKeyMoment(Base):
    """Feature C — Important discussion moment grounded in transcript context."""

    __tablename__ = "meeting_key_moments"

    __table_args__ = (
        UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_key_moments_intelligence_seq",
        ),
        Index("ix_meeting_key_moments_meeting_seq", "meeting_id", "sequence_number"),
        CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_key_moments_seq_non_negative",
        ),
        CheckConstraint(
            "timestamp IS NULL OR timestamp >= 0",
            name="ck_meeting_key_moments_timestamp_non_negative",
        ),
        CheckConstraint(
            "category IN ('decision', 'announcement', 'discussion_point', 'blocker', "
            "'agreement', 'disagreement', 'conclusion')",
            name="ck_meeting_key_moments_category",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meeting_intelligence.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=KeyMomentCategory.DISCUSSION_POINT.value,
        index=True,
    )
    speaker: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, default=None)
    timestamp: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    transcript_excerpt: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
    )

    intelligence: Mapped["MeetingIntelligence"] = relationship(
        "MeetingIntelligence",
        back_populates="key_moments",
    )


class MeetingQuestion(Base):
    """Feature D — Question raised during the meeting and its tracked resolution status."""

    __tablename__ = "meeting_questions"

    __table_args__ = (
        UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_questions_intelligence_seq",
        ),
        Index("ix_meeting_questions_meeting_seq", "meeting_id", "sequence_number"),
        CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_questions_seq_non_negative",
        ),
        CheckConstraint(
            "timestamp IS NULL OR timestamp >= 0",
            name="ck_meeting_questions_timestamp_non_negative",
        ),
        CheckConstraint(
            "status IN ('answered', 'unresolved', 'partially_answered')",
            name="ck_meeting_questions_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meeting_intelligence.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    asked_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, default=None)
    timestamp: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=QuestionResolutionStatus.UNRESOLVED.value,
        index=True,
    )
    answer_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)
    answered_by: Mapped[Optional[str]] = mapped_column(
        String(120),
        nullable=True,
        default=None,
    )

    intelligence: Mapped["MeetingIntelligence"] = relationship(
        "MeetingIntelligence",
        back_populates="questions",
    )


class MeetingSpeakerInsight(Base):
    """
    Feature E — Per-speaker participation metrics and key contributions.

    Speaking duration and percentages are computed deterministically from real
    transcript segment timestamps (or left `NULL` when timestamps are insufficient),
    with `duration_is_estimated` clearly marking estimated vs exact values.
    """

    __tablename__ = "meeting_speaker_insights"

    __table_args__ = (
        UniqueConstraint(
            "intelligence_id",
            "sequence_number",
            name="uq_meeting_speaker_insights_intelligence_seq",
        ),
        UniqueConstraint(
            "intelligence_id",
            "speaker_name",
            name="uq_meeting_speaker_insights_intelligence_name",
        ),
        Index("ix_meeting_speaker_insights_meeting_seq", "meeting_id", "sequence_number"),
        CheckConstraint(
            "sequence_number >= 0",
            name="ck_meeting_speaker_insights_seq_non_negative",
        ),
        CheckConstraint(
            "segment_count >= 0",
            name="ck_meeting_speaker_insights_segments_non_negative",
        ),
        CheckConstraint(
            "speaking_duration_seconds IS NULL OR speaking_duration_seconds >= 0",
            name="ck_meeting_speaker_insights_duration_non_negative",
        ),
        CheckConstraint(
            "speaking_percentage IS NULL OR (speaking_percentage >= 0.0 AND speaking_percentage <= 100.0)",
            name="ck_meeting_speaker_insights_pct_range",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meeting_intelligence.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker_name: Mapped[str] = mapped_column(String(120), nullable=False)
    segment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    speaking_duration_seconds: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        default=None,
    )
    speaking_percentage: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        default=None,
    )
    duration_is_estimated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    main_topics: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    key_contributions: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    intelligence: Mapped["MeetingIntelligence"] = relationship(
        "MeetingIntelligence",
        back_populates="speaker_insights",
    )
