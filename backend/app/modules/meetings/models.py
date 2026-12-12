"""
SQLAlchemy ORM model for MeetBuddy meeting records (Phase 3).

Why this file exists:
- Defines the `meetings` table storing meeting metadata, recording file metadata,
  and processing status for each authenticated user.
- Keeps binary audio/video files OUT of SQLite: only lightweight metadata
  (`original_filename`, `stored_filename`, `file_path`, `file_type`, `file_size`)
  lives in SQLite while the actual media bytes live safely on disk under `backend/storage/`.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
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
    from app.modules.action_items.models import ActionItem
    from app.modules.authentication.models import User
    from app.modules.intelligence.models import MeetingIntelligence, MeetingSummary
    from app.modules.notepad.models import MeetingNote
    from app.modules.notifications.models import Notification
    from app.modules.transcription.models import Transcript


class MeetingStatus(str, Enum):
    """
    Extensible processing status lifecycle for MeetBuddy meetings.

    - `pending`: Meeting metadata was created manually and has no recording yet.
    - `uploaded`: Audio or video recording is safely stored on disk and ready
      for Phase 4 transcription.
    - `processing`: Reserved for Phase 4+ while transcription/AI jobs are running.
    - `completed`: Reserved for Phase 4+ once transcription/AI processing succeeds.
    - `failed`: Reserved for Phase 4+ if an upload or processing job fails.
    """

    PENDING = "pending"
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class MeetingSourceType(str, Enum):
    """How the meeting record entered MeetBuddy."""

    MANUAL = "manual"
    UPLOAD = "upload"
    DEMO = "demo"
    BOT = "bot"


class MeetingFileType(str, Enum):
    """Category of the uploaded meeting media file."""

    AUDIO = "audio"
    VIDEO = "video"


class Meeting(Base):
    """Represents a single user-owned meeting and its optional uploaded recording."""

    __tablename__ = "meetings"

    __table_args__ = (
        # Composite index speeds up the most common dashboard query:
        # "fetch all meetings belonging to user X, sorted by newest meeting_date".
        Index("ix_meetings_user_id_meeting_date", "user_id", "meeting_date"),
        # Database-level integrity guards against invalid negative numbers
        CheckConstraint(
            "duration IS NULL OR duration >= 0",
            name="ck_meetings_duration_non_negative",
        ),
        CheckConstraint(
            "file_size IS NULL OR file_size > 0",
            name="ck_meetings_file_size_positive",
        ),
    )

    # UUID primary key (36-char string) matching Phase 2's `users.id` convention.
    # UUIDs prevent attackers from guessing sequential IDs like `/meetings/1`, `/meetings/2`.
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # Owner foreign key: every meeting belongs to exactly one user.
    # `ondelete="CASCADE"` ensures deleting a user removes their meeting records cleanly.
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Core meeting metadata
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)

    # Scheduled or recorded meeting timestamp stored in UTC
    meeting_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )

    # Optional meeting duration in seconds (populated manually or in later phases)
    duration: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=None)

    # Indicates whether the meeting was created manually or via media file upload
    source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=MeetingSourceType.MANUAL.value,
    )

    # Uploaded recording metadata (all nullable for manual meetings without a file)
    original_filename: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, default=None
    )
    # Unique server-generated filename (e.g. `<uuid>.mp3`) so user filenames are never trusted on disk
    stored_filename: Mapped[Optional[str]] = mapped_column(
        String(255), unique=True, nullable=True, default=None
    )
    # Internal relative storage path (e.g. `audio/<uuid>.mp3`) — kept server-side, never returned in API JSON
    file_path: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True, default=None
    )
    file_type: Mapped[Optional[str]] = mapped_column(
        String(16), nullable=True, default=None
    )
    file_size: Mapped[Optional[int]] = mapped_column(
        BigInteger, nullable=True, default=None
    )

    # Processing lifecycle status (indexed for fast dashboard status count queries)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=MeetingStatus.PENDING.value,
        index=True,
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

    # ORM back-reference linking each Meeting to its owning User (`meeting.user`)
    user: Mapped["User"] = relationship("User", back_populates="meetings")

    # One-to-One relationship: one meeting has at most one canonical transcript (Phase 4)
    transcript: Mapped[Optional["Transcript"]] = relationship(
        "Transcript",
        back_populates="meeting",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # One-to-One relationship: one meeting has at most one canonical AI summary (Phase 5)
    summary: Mapped[Optional["MeetingSummary"]] = relationship(
        "MeetingSummary",
        back_populates="meeting",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # One-to-One relationship: one meeting has at most one canonical intelligence snapshot (Phase 7)
    intelligence: Mapped[Optional["MeetingIntelligence"]] = relationship(
        "MeetingIntelligence",
        back_populates="meeting",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: one meeting can have zero or more action items (Phase 6)
    action_items: Mapped[List["ActionItem"]] = relationship(
        "ActionItem",
        back_populates="meeting",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: personal meeting notes per user (Phase 8)
    notes: Mapped[List["MeetingNote"]] = relationship(
        "MeetingNote",
        back_populates="meeting",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: notifications linked to this meeting (Phase 9)
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification",
        back_populates="meeting",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: normalized participants attending this meeting
    participant_records: Mapped[List["MeetingParticipant"]] = relationship(
        "MeetingParticipant",
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="MeetingParticipant.created_at.asc()",
    )

    @property
    def participants(self) -> List[str]:
        """Expose ordered participant display names cleanly for Pydantic serialization."""
        return [record.name for record in self.participant_records]


class MeetingParticipant(Base):
    """Normalized participant associated with a MeetBuddy meeting."""

    __tablename__ = "meeting_participants"

    __table_args__ = (
        Index("ix_meeting_participants_meeting_id", "meeting_id"),
        Index("ix_meeting_participants_name", "name"),
        UniqueConstraint(
            "meeting_id",
            "name",
            name="uq_meeting_participants_meeting_name",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    meeting: Mapped["Meeting"] = relationship(
        "Meeting", back_populates="participant_records"
    )

