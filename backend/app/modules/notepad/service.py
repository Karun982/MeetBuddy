"""
Service layer for MeetBuddy Meeting Notepad (Phase 8).

Enforces one personal note per `(meeting_id, user_id)` with atomic upserts,
concurrent first-save race protection, and idempotent deletion.
"""

from fastapi import status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.authentication.models import User, utc_now
from app.modules.meetings.models import Meeting
from app.modules.notepad.models import MeetingNote
from app.modules.notepad.schemas import (
    MeetingNoteDeleteResponse,
    MeetingNoteResponse,
)

logger = get_logger(__name__)


def _serialize_note(note: MeetingNote) -> MeetingNoteResponse:
    return MeetingNoteResponse(
        id=note.id,
        meeting_id=note.meeting_id,
        user_id=note.user_id,
        content=note.content,
        exists=True,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def _find_user_meeting_note(
    db: Session,
    *,
    meeting_id: str,
    user_id: str,
) -> MeetingNote | None:
    return (
        db.query(MeetingNote)
        .filter(
            MeetingNote.meeting_id == meeting_id,
            MeetingNote.user_id == user_id,
        )
        .first()
    )


def get_meeting_note(
    db: Session,
    *,
    meeting: Meeting,
    current_user: User,
) -> MeetingNoteResponse:
    """Return the user's personal note for `meeting`, or an empty placeholder if not saved yet."""
    note = _find_user_meeting_note(
        db,
        meeting_id=meeting.id,
        user_id=current_user.id,
    )
    if note is None:
        return MeetingNoteResponse(
            id=None,
            meeting_id=meeting.id,
            user_id=current_user.id,
            content="",
            exists=False,
            created_at=None,
            updated_at=None,
        )
    return _serialize_note(note)


def upsert_meeting_note(
    db: Session,
    *,
    meeting: Meeting,
    current_user: User,
    content: str,
) -> MeetingNoteResponse:
    """
    Create or update the user's personal note for `meeting`.

    Handles concurrent first-save races cleanly: if another request inserts the
    `(meeting_id, user_id)` row first, `IntegrityError` is caught, rolled back,
    and the existing row is updated in place.
    """
    now = utc_now()
    note = _find_user_meeting_note(
        db,
        meeting_id=meeting.id,
        user_id=current_user.id,
    )

    if note is not None:
        note.content = content
        note.updated_at = now
        try:
            db.commit()
            db.refresh(note)
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception(
                "Failed to update note for meeting=%s user=%s: %s",
                meeting.id,
                current_user.id,
                exc,
            )
            raise AppException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="DATABASE_ERROR",
                message="Could not save your meeting note. Please try again.",
            )
        return _serialize_note(note)

    note = MeetingNote(
        meeting_id=meeting.id,
        user_id=current_user.id,
        content=content,
        created_at=now,
        updated_at=now,
    )
    db.add(note)
    try:
        db.commit()
        db.refresh(note)
        return _serialize_note(note)
    except IntegrityError:
        # Concurrent first-save race: row was just created by another request
        db.rollback()
        existing = _find_user_meeting_note(
            db,
            meeting_id=meeting.id,
            user_id=current_user.id,
        )
        if existing is None:
            raise AppException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="DATABASE_ERROR",
                message="Could not save your meeting note. Please try again.",
            )
        existing.content = content
        existing.updated_at = utc_now()
        try:
            db.commit()
            db.refresh(existing)
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception(
                "Failed to recover concurrent note save for meeting=%s: %s",
                meeting.id,
                exc,
            )
            raise AppException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="DATABASE_ERROR",
                message="Could not save your meeting note. Please try again.",
            )
        return _serialize_note(existing)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Failed to create note for meeting=%s user=%s: %s",
            meeting.id,
            current_user.id,
            exc,
        )
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not save your meeting note. Please try again.",
        )


def delete_meeting_note(
    db: Session,
    *,
    meeting: Meeting,
    current_user: User,
) -> MeetingNoteDeleteResponse:
    """Clear/delete the user's personal note for `meeting` (idempotent if already absent)."""
    note = _find_user_meeting_note(
        db,
        meeting_id=meeting.id,
        user_id=current_user.id,
    )
    if note is None:
        return MeetingNoteDeleteResponse(
            message="Meeting note is already empty.",
            meeting_id=meeting.id,
            deleted=False,
        )

    try:
        db.delete(note)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Failed to delete note for meeting=%s user=%s: %s",
            meeting.id,
            current_user.id,
            exc,
        )
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="Could not clear your meeting note. Please try again.",
        )

    return MeetingNoteDeleteResponse(
        message="Meeting note cleared.",
        meeting_id=meeting.id,
        deleted=True,
    )
