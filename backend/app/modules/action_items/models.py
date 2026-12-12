"""
SQLAlchemy ORM model for MeetBuddy Action Items & Tasks (Phase 6).

Why this file exists:
- Defines the `action_items` table as the single, centralized source of truth
  for both AI-extracted meeting action items (`source_type="ai_generated"`)
  and manually created tasks (`source_type="manual"`).
- Keeps tasks completely independent of `meeting_summaries` JSON so users can
  edit titles, change statuses, set deadlines, filter across meetings, and
  manage tasks cleanly from both Meeting Details and the Tasks dashboard.
"""

from datetime import date, datetime
from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.modules.authentication.models import generate_uuid, utc_now

if TYPE_CHECKING:
    from app.modules.authentication.models import User
    from app.modules.meetings.models import Meeting
    from app.modules.notifications.models import Notification


class ActionItemStatus(str, Enum):
    """Supported workflow statuses for an action item / task."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class ActionItemPriority(str, Enum):
    """Supported urgency levels for an action item / task."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ActionItemSourceType(str, Enum):
    """Distinguishes Gemini-extracted tasks from user-created manual tasks."""

    AI_GENERATED = "ai_generated"
    MANUAL = "manual"


class ActionItem(Base):
    """
    Represents a single actionable task owned by an authenticated user.

    Ownership & Cascade Rules:
    - `user_id` is ALWAYS required and links the task to its owning MeetBuddy user
      (`ON DELETE CASCADE`).
    - `meeting_id` is required for AI-extracted tasks and optional (`NULL`) for
      standalone manual tasks created from the centralized To-Do dashboard.
      When linked to a meeting, deleting that meeting cascades cleanly to its tasks.
    - `assignee` stores the human-readable responsible person name (nullable).
    - `assignee_user_id` optionally links to a known `users.id` when the extracted
      or entered assignee reliably matches an existing MeetBuddy user (`ON DELETE SET NULL`).
    """

    __tablename__ = "action_items"

    __table_args__ = (
        # Composite indexes for the centralized To-Do dashboard and meeting panel queries
        Index("ix_action_items_user_status", "user_id", "status"),
        Index("ix_action_items_user_due_date", "user_id", "due_date"),
        Index("ix_action_items_meeting_created", "meeting_id", "created_at"),
        # Database-level integrity guards for allowed enum strings and timestamps
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed')",
            name="ck_action_items_status",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_action_items_priority",
        ),
        CheckConstraint(
            "source_type IN ('ai_generated', 'manual')",
            name="ck_action_items_source_type",
        ),
        CheckConstraint(
            "source_timestamp IS NULL OR source_timestamp >= 0",
            name="ck_action_items_source_timestamp_non_negative",
        ),
    )

    # UUID primary key matching Phases 2–5 (`users`, `meetings`, `transcripts`, `meeting_summaries`)
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # Optional source meeting FK (populated for AI-extracted tasks and meeting-scoped manual tasks)
    meeting_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=True,
        default=None,
        index=True,
    )

    # Owning authenticated user FK (strict per-user task isolation)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Core task fields
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
    )

    # Assignee text (preserved even when not mapped to a user account) + optional user FK
    assignee: Mapped[Optional[str]] = mapped_column(
        String(120),
        nullable=True,
        default=None,
    )
    assignee_user_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        default=None,
        index=True,
    )

    # Calendar due date (`YYYY-MM-DD`, nullable when no explicit deadline exists)
    due_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        default=None,
        index=True,
    )

    # Priority & lifecycle status
    priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=ActionItemPriority.MEDIUM.value,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ActionItemStatus.PENDING.value,
        index=True,
    )

    # Origin metadata (`ai_generated` vs `manual`) + optional transcript attribution
    source_type: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ActionItemSourceType.MANUAL.value,
    )
    source_speaker: Mapped[Optional[str]] = mapped_column(
        String(120),
        nullable=True,
        default=None,
    )
    source_timestamp: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        default=None,
    )
    source_context: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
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

    # ORM relationships (explicit `foreign_keys` because `action_items` has two FKs to `users`)
    meeting: Mapped[Optional["Meeting"]] = relationship(
        "Meeting",
        back_populates="action_items",
    )
    user: Mapped["User"] = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="action_items",
    )
    assignee_user: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[assignee_user_id],
    )
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification",
        back_populates="action_item",
        cascade="all, delete-orphan",
    )
