"""
Meeting Notepad REST API routes (Phase 8).

All endpoints live under `/api/v1/meetings/{meeting_id}/notes` and reuse
`get_owned_meeting` for Bearer JWT auth (`401`), UUID validation (`400`),
and strict per-user ownership isolation (`404` anti-IDOR).
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.meetings.dependencies import get_owned_meeting
from app.modules.meetings.models import Meeting
from app.modules.notepad.schemas import (
    MeetingNoteDeleteResponse,
    MeetingNoteResponse,
    MeetingNoteUpsertRequest,
)
from app.modules.notepad.service import (
    delete_meeting_note,
    get_meeting_note,
    upsert_meeting_note,
)

notepad_router = APIRouter(prefix="/meetings", tags=["Meeting Notepad"])


@notepad_router.get(
    "/{meeting_id}/notes",
    response_model=MeetingNoteResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_note_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingNoteResponse:
    """Retrieve the authenticated user's personal notepad for an owned meeting."""
    return get_meeting_note(db=db, meeting=meeting, current_user=current_user)


@notepad_router.put(
    "/{meeting_id}/notes",
    response_model=MeetingNoteResponse,
    status_code=status.HTTP_200_OK,
)
def upsert_meeting_note_endpoint(
    payload: MeetingNoteUpsertRequest,
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingNoteResponse:
    """Create or update the authenticated user's personal notepad for an owned meeting."""
    return upsert_meeting_note(
        db=db,
        meeting=meeting,
        current_user=current_user,
        content=payload.content,
    )


@notepad_router.delete(
    "/{meeting_id}/notes",
    response_model=MeetingNoteDeleteResponse,
    status_code=status.HTTP_200_OK,
)
def delete_meeting_note_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingNoteDeleteResponse:
    """Clear/delete the authenticated user's personal notepad for an owned meeting."""
    return delete_meeting_note(db=db, meeting=meeting, current_user=current_user)
