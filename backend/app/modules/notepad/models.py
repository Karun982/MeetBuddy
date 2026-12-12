"""
SQLAlchemy ORM model for MeetBuddy Meeting Notepad (Phase 8).

Stores one personal note per authenticated user per meeting (`UNIQUE(meeting_id, user_id)`),
with automatic cascade deletion when either the owning `User` or `Meeting` is deleted.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.modules.authentication.models import generate_uuid, utc_now

if TYPE_CHECKING:
    from app.modules.authentication.models import User
    from app.modules.meetings.models import Meeting


class MeetingNote(Base):
    """Personal meeting notepad owned by one user and linked to one meeting."""

    __tablename__ = "meeting_notes"

    __table_args__ = (
        UniqueConstraint(
            "meeting_id",
            "user_id",
            name="uq_meeting_notes_meeting_user",
        ),
        Index("ix_meeting_notes_meeting_id", "meeting_id"),
        Index("ix_meeting_notes_user_id", "user_id"),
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

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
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

    meeting: Mapped["Meeting"] = relationship("Meeting", back_populates="notes")
    user: Mapped["User"] = relationship("User", back_populates="notes")
