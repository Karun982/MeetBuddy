"""
SQLAlchemy ORM models for MeetBuddy authentication (Phase 2).

Tables defined here:
1. `users` — Stores registered MeetBuddy accounts (never stores plaintext passwords).
2. `user_sessions` — Stores SHA-256 hashes of issued refresh tokens so we can
   support refresh-token rotation, session expiration, and instant revocation on logout.
"""

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.modules.action_items.models import ActionItem
    from app.modules.intelligence.models import MeetingIntelligence, MeetingSummary
    from app.modules.meetings.models import Meeting
    from app.modules.notepad.models import MeetingNote
    from app.modules.notifications.models import Notification, NotificationPreference
    from app.modules.transcription.models import Transcript


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def generate_uuid() -> str:
    """Generate a canonical UUID4 string for primary keys."""
    return str(uuid.uuid4())


class User(Base):
    """Represents a registered MeetBuddy user account."""

    __tablename__ = "users"

    # UUID primary key stored as a 36-character string for clean SQLite compatibility
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # Display name shown in the profile and future meeting workspaces
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)

    # Unique lowercase email used as the login identifier (indexed for fast lookup)
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )

    # bcrypt password hash — NEVER store plaintext passwords or expose this column in API responses
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    # Allows deactivating an account without deleting its historical records
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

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

    # One-to-Many relationship: one user can hold multiple active refresh sessions across devices
    sessions: Mapped[List["UserSession"]] = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: one user owns zero or more meetings (Phase 3)
    meetings: Mapped[List["Meeting"]] = relationship(
        "Meeting",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: one user owns zero or more transcripts (Phase 4)
    transcripts: Mapped[List["Transcript"]] = relationship(
        "Transcript",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: one user owns zero or more AI summaries (Phase 5)
    summaries: Mapped[List["MeetingSummary"]] = relationship(
        "MeetingSummary",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: one user owns zero or more conversation intelligence records (Phase 7)
    intelligence_records: Mapped[List["MeetingIntelligence"]] = relationship(
        "MeetingIntelligence",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: one user owns zero or more action items (Phase 6)
    action_items: Mapped[List["ActionItem"]] = relationship(
        "ActionItem",
        foreign_keys="ActionItem.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # One-to-Many relationship: personal meeting notes owned by this user (Phase 8)
    notes: Mapped[List["MeetingNote"]] = relationship(
        "MeetingNote",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # Phase 9: In-app notifications and per-user preferences
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    notification_preference: Mapped[Optional["NotificationPreference"]] = relationship(
        "NotificationPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class UserSession(Base):
    """
    Stores hashed refresh tokens for active and revoked user login sessions.

    Security Note:
    - We NEVER store raw refresh tokens in SQLite.
    - Only the 64-character SHA-256 hex digest (`token_hash`) is persisted.
    - On logout or refresh-token rotation, `revoked_at` is populated so the
      old refresh token can never be reused.
    """

    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )

    # Links this session to its owning user; deleting a user cascades to their sessions
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # SHA-256 hash of the opaque refresh token sent in the HTTP-only cookie
    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )

    # UTC timestamp after which this refresh session is no longer valid
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    # Non-null once the user logs out or the refresh token is rotated
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    # Back-reference to the owning User record
    user: Mapped["User"] = relationship("User", back_populates="sessions")
