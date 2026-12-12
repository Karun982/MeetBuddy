"""
SQLAlchemy ORM models for MeetBuddy Notifications & Productivity Alerts (Phase 9).

Tables defined here:
1. `notifications` — Stores per-user in-app notifications for transcription
   status updates, AI intelligence generation, extracted action items, and
   due/overdue task reminders.
2. `notification_preferences` — Stores per-user notification category toggles.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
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
    from app.modules.meetings.models import Meeting


class NotificationType(str, Enum):
    """Supported notification event types in MeetBuddy."""

    TRANSCRIPTION_COMPLETED = "transcription_completed"
    TRANSCRIPTION_FAILED = "transcription_failed"
    SUMMARY_GENERATED = "summary_generated"
    INTELLIGENCE_GENERATED = "intelligence_generated"
    ACTION_ITEMS_EXTRACTED = "action_items_extracted"
    TASK_DUE_SOON = "task_due_soon"
    TASK_OVERDUE = "task_overdue"


class Notification(Base):
    """In-app notification belonging to a single MeetBuddy user."""

    __tablename__ = "notifications"

    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
        Index("ix_notifications_meeting_id", "meeting_id"),
        Index("ix_notifications_action_item_id", "action_item_id"),
        # Multiple NULL dedupe_key rows are permitted; non-NULL keys are unique per user
        UniqueConstraint(
            "user_id",
            "dedupe_key",
            name="uq_notifications_user_dedupe_key",
        ),
        CheckConstraint(
            "type IN ('transcription_completed', 'transcription_failed', "
            "'summary_generated', 'intelligence_generated', "
            "'action_items_extracted', 'task_due_soon', 'task_overdue')",
            name="ck_notifications_type",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    meeting_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=True,
        default=None,
    )
    action_item_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("action_items.id", ondelete="CASCADE"),
        nullable=True,
        default=None,
    )
    action_url: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        default=None,
    )

    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )
    dedupe_key: Mapped[Optional[str]] = mapped_column(
        String(120),
        nullable=True,
        default=None,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    user: Mapped["User"] = relationship("User", back_populates="notifications")
    meeting: Mapped[Optional["Meeting"]] = relationship(
        "Meeting", back_populates="notifications"
    )
    action_item: Mapped[Optional["ActionItem"]] = relationship(
        "ActionItem", back_populates="notifications"
    )


class NotificationPreference(Base):
    """Per-user notification category preferences (one row per user)."""

    __tablename__ = "notification_preferences"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_transcription: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    notify_ai_intelligence: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    notify_action_items: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    notify_due_reminders: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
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

    user: Mapped["User"] = relationship(
        "User", back_populates="notification_preference"
    )
