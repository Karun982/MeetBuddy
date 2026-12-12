"""
SQLAlchemy ORM models for MeetBuddy transcription (Phase 4).

Why this file exists:
- Defines two normalized tables:
  1. `transcripts` — One canonical transcript record per meeting, storing the
     selected provider, processing status, full text, language, duration,
     whether speaker labels are available, and any error message.
  2. `transcript_segments` — Ordered speech segments belonging to a parent
     transcript, storing timestamps (normalized to seconds), optional speaker
     labels (from diarization-capable providers like AssemblyAI), and optional
     confidence scores.

Important Design Decision (One Canonical Transcript):
- MeetBuddy never stores duplicate "with speakers" and "without speakers"
  transcripts. Both frontend display formats are derived from the same ordered
  `transcript_segments` rows without running transcription again.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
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


class TranscriptionProvider(str, Enum):
    """Supported speech-to-text providers in Phase 4."""

    GROQ = "groq"
    ASSEMBLYAI = "assemblyai"


class TranscriptionStatus(str, Enum):
    """
    Transcription job lifecycle kept separate from `Meeting.status` (upload status):

    - `pending`: Transcription has been requested and queued in a background task.
    - `processing`: Audio is actively being extracted and sent to the STT provider.
    - `completed`: Provider finished and both transcript + segments are saved.
    - `failed`: Provider or media processing failed; `error_message` explains why.
    """

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Transcript(Base):
    """
    Canonical transcription record owned by one user and linked 1-to-1 with one meeting.

    On retry of a failed transcription, this single row is updated cleanly and
    its child `segments` are replaced atomically, preventing duplicate orphan
    transcripts for later phases (Summaries, Action Items, Search).
    """

    __tablename__ = "transcripts"

    __table_args__ = (
        CheckConstraint(
            "duration IS NULL OR duration >= 0",
            name="ck_transcripts_duration_non_negative",
        ),
    )

    # UUID primary key matching Phase 2 (`users.id`) and Phase 3 (`meetings.id`)
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # One-to-one foreign key to `meetings.id` (`unique=True`).
    # Deleting a meeting automatically deletes its transcript and segments.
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

    # Selected STT provider (`groq` or `assemblyai`) and exact provider model used
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, default=None
    )

    # Detected or configured language code (e.g., `"en"`), if returned by the provider
    language: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True, default=None
    )

    # Full generated transcript text (NULL while pending/processing or if failed)
    full_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)

    # Current transcription processing status (indexed for status lookups)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=TranscriptionStatus.PENDING.value,
        index=True,
    )

    # True ONLY when the provider actually returned real speaker diarization labels
    has_speaker_labels: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # Audio/transcript duration in seconds reported by the provider, when available
    duration: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, default=None
    )

    # Clear user-readable error explanation when `status == "failed"`
    error_message: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, default=None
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
    meeting: Mapped["Meeting"] = relationship("Meeting", back_populates="transcript")
    user: Mapped["User"] = relationship("User", back_populates="transcripts")
    segments: Mapped[List["TranscriptSegment"]] = relationship(
        "TranscriptSegment",
        back_populates="transcript",
        cascade="all, delete-orphan",
        order_by="TranscriptSegment.sequence_number",
    )


class TranscriptSegment(Base):
    """
    Represents a single ordered speech segment or speaker utterance within a `Transcript`.

    Timestamp Convention:
    - Both `start_time` and `end_time` are always stored in **seconds** (`float`),
      even when a provider returns milliseconds (AssemblyAI) vs seconds (Groq).
    - `speaker_label` is `NULL` when the provider does not support diarization
      (e.g., standard Groq Whisper); we never invent fake speaker names.
    """

    __tablename__ = "transcript_segments"

    __table_args__ = (
        UniqueConstraint(
            "transcript_id",
            "sequence_number",
            name="uq_transcript_segments_transcript_seq",
        ),
        Index(
            "ix_transcript_segments_transcript_id_seq",
            "transcript_id",
            "sequence_number",
        ),
        CheckConstraint(
            "sequence_number >= 0",
            name="ck_transcript_segments_sequence_non_negative",
        ),
        CheckConstraint(
            "start_time IS NULL OR start_time >= 0",
            name="ck_transcript_segments_start_non_negative",
        ),
        CheckConstraint(
            "end_time IS NULL OR end_time >= 0",
            name="ck_transcript_segments_end_non_negative",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="ck_transcript_segments_confidence_range",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # Parent transcript FK; deleting a transcript cascades to all its segments
    transcript_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("transcripts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Zero-based sequential order preserving chronological playback order
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Optional speaker label such as `"Speaker A"` when diarization is available
    speaker_label: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, default=None
    )

    # Spoken text for this segment
    text: Mapped[str] = mapped_column(Text, nullable=False)

    # Optional start/end offsets in seconds
    start_time: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, default=None
    )
    end_time: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, default=None
    )

    # Optional provider confidence score normalized to [0.0, 1.0]
    confidence: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, default=None
    )

    # Back-reference to the parent Transcript
    transcript: Mapped["Transcript"] = relationship(
        "Transcript", back_populates="segments"
    )
