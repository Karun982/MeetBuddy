"""
Reusable FastAPI dependencies for MeetBuddy meetings (Phase 3).

Why this file exists:
- Centralizes meeting UUID validation and user-ownership enforcement so every
  single-meeting endpoint (`GET`, `PUT`, `DELETE`, and future Phase 4–8 routes)
  automatically verifies that the requested meeting belongs to `current_user`.
"""

import uuid

from fastapi import Depends, status
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppException
from app.database.connection import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.meetings.models import Meeting


def get_owned_meeting(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Meeting:
    """
    Validate `meeting_id` and return the `Meeting` ONLY if it belongs to `current_user`.

    Security Note (Preventing IDOR — Insecure Direct Object Reference):
    - We filter by BOTH `Meeting.id == meeting_id` AND `Meeting.user_id == current_user.id`.
    - If a meeting belongs to someone else (or does not exist), we return HTTP 404
      instead of 403 so unauthorized users cannot probe whether another user's
      meeting ID exists in the database.
    """
    try:
        normalized_id = str(uuid.UUID(meeting_id))
    except ValueError:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_MEETING_ID",
            message="Invalid meeting ID format. Expected a valid UUID.",
        )

    meeting = (
        db.query(Meeting)
        .options(selectinload(Meeting.participant_records))
        .filter(
            Meeting.id == normalized_id,
            Meeting.user_id == current_user.id,
        )
        .first()
    )

    if meeting is None:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="MEETING_NOT_FOUND",
            message="Meeting not found.",
        )

    return meeting
