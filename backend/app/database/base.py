"""
Shared SQLAlchemy Declarative Base for MeetBuddy.

Why this file exists:
- Every database table model we add in future phases (users, meetings, transcripts,
  summaries, action_items, etc.) will inherit from this single `Base` class.
- Because all models share one `Base.metadata`, Alembic can automatically inspect
  `Base.metadata` to detect schema changes and generate migration scripts.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class inherited by all future SQLAlchemy ORM models in MeetBuddy."""

    pass
