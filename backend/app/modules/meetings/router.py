"""
Meeting Management REST API endpoints for MeetBuddy (Phase 3).

All endpoints live under `/api/v1/meetings` and require a valid Bearer JWT
access token from Phase 2 (`get_current_user` / `get_owned_meeting`).

Route ordering note:
- Static routes (`/upload`, and `/stats` in Step 5) MUST be defined BEFORE
  parameterized routes (`/{meeting_id}`) so FastAPI never treats `"upload"`
  as a `meeting_id`.
"""

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.meetings.dependencies import get_owned_meeting
from app.modules.meetings.models import Meeting, MeetingStatus
from app.modules.meetings.schemas import (
    MeetingCreateRequest,
    MeetingDeleteResponse,
    MeetingListResponse,
    MeetingResponse,
    MeetingStatsResponse,
    MeetingUpdateRequest,
)
from app.modules.meetings.service import (
    build_inline_content_disposition,
    create_meeting,
    delete_meeting,
    get_or_create_browser_audio_fallback,
    get_user_meeting_stats,
    iter_file_range,
    list_user_meetings,
    list_user_participants,
    parse_byte_range,
    resolve_media_content_type,
    resolve_meeting_recording_path,
    update_meeting,
    upload_meeting_recording,
)
from app.modules.meetings.attendee_service import (
    BotJoinRequest,
    BotSyncResponse,
    join_attendee_meeting,
    leave_attendee_meeting,
    sync_attendee_transcript,
)

meetings_router = APIRouter(prefix="/meetings", tags=["Meetings"])


@meetings_router.post(
    "/join-bot",
    response_model=MeetingResponse,
    status_code=status.HTTP_201_CREATED,
)
def join_meeting_with_bot(
    payload: BotJoinRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingResponse:
    """Dispatch an Attendee bot to a live meeting URL and create a MeetBuddy meeting."""
    meeting = join_attendee_meeting(db=db, current_user=current_user, payload=payload)
    return MeetingResponse.model_validate(meeting)


@meetings_router.post(
    "/{meeting_id}/sync-bot",
    response_model=BotSyncResponse,
    status_code=status.HTTP_200_OK,
)
def sync_meeting_from_bot(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BotSyncResponse:
    """Pull recording/transcript from Attendee (transcribing with AssemblyAI when configured)."""
    return sync_attendee_transcript(db=db, meeting=meeting, current_user=current_user)


@meetings_router.post(
    "/{meeting_id}/leave-bot",
    status_code=status.HTTP_200_OK,
)
def leave_meeting_from_bot(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> dict:
    """Remove the active Attendee bot from a live meeting."""
    return leave_attendee_meeting(db=db, meeting=meeting)


@meetings_router.get(
    "/stats",
    response_model=MeetingStatsResponse,
    status_code=status.HTTP_200_OK,
)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingStatsResponse:
    """
    Return aggregated meeting counts, storage usage, and recently added meetings
    for the currently authenticated user's dashboard.
    """
    stats = get_user_meeting_stats(db=db, current_user=current_user)
    return MeetingStatsResponse(
        total_meetings=stats["total_meetings"],
        pending_meetings=stats["pending_meetings"],
        uploaded_meetings=stats["uploaded_meetings"],
        processing_meetings=stats["processing_meetings"],
        completed_meetings=stats["completed_meetings"],
        failed_meetings=stats["failed_meetings"],
        audio_meetings=stats["audio_meetings"],
        video_meetings=stats["video_meetings"],
        total_storage_bytes=stats["total_storage_bytes"],
        recent_meetings=[
            MeetingResponse.model_validate(item) for item in stats["recent_meetings"]
        ],
    )


@meetings_router.post(
    "/upload",
    response_model=MeetingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_meeting(
    title: str = Form(..., description="Meeting title (2–200 characters)."),
    description: Optional[str] = Form(default=None, description="Optional meeting notes."),
    meeting_date: Optional[str] = Form(
        default=None,
        description="Optional ISO-8601 date/time string (defaults to current UTC time).",
    ),
    duration: Optional[int] = Form(
        default=None,
        description="Optional duration in seconds.",
    ),
    participants: Optional[str] = Form(
        default=None,
        description="Optional comma-separated or JSON array of participant names.",
    ),
    file: UploadFile = File(..., description="Audio or video recording file."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingResponse:
    """
    Upload an audio or video meeting recording using `multipart/form-data`.

    Stores the file safely under `backend/storage/meetings/{audio|video}/` using
    a server-generated UUID filename and saves metadata in SQLite with status `uploaded`.
    """
    meeting = await upload_meeting_recording(
        db=db,
        current_user=current_user,
        title=title,
        description=description,
        meeting_date_raw=meeting_date,
        duration=duration,
        upload_file=file,
        participants_raw=participants,
    )
    return MeetingResponse.model_validate(meeting)


@meetings_router.post(
    "",
    response_model=MeetingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_meeting(
    payload: MeetingCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingResponse:
    """Create a meeting metadata record for the currently authenticated user."""
    meeting = create_meeting(db=db, current_user=current_user, payload=payload)
    return MeetingResponse.model_validate(meeting)


@meetings_router.get(
    "",
    response_model=MeetingListResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_meetings(
    status_filter: Optional[MeetingStatus] = Query(
        default=None,
        alias="status",
        description="Optional filter by meeting processing status.",
    ),
    q: Optional[str] = Query(
        default=None,
        max_length=200,
        description="Optional case-insensitive partial search across meeting title and participant names.",
    ),
    participant: Optional[str] = Query(
        default=None,
        max_length=120,
        description="Optional filter by participant name.",
    ),
    date_from: Optional[date] = Query(
        default=None,
        description="Optional inclusive start date filter (YYYY-MM-DD).",
    ),
    date_to: Optional[date] = Query(
        default=None,
        description="Optional inclusive end date filter (YYYY-MM-DD).",
    ),
    sort_order: Literal["desc", "asc"] = Query(
        default="desc",
        description="Sort by meeting date: 'desc' (newest first, default) or 'asc' (oldest first).",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingListResponse:
    """List meetings owned by the currently authenticated user with search, filters, and sorting."""
    meetings = list_user_meetings(
        db=db,
        current_user=current_user,
        status_filter=status_filter,
        search_query=q,
        participant_filter=participant,
        date_from=date_from,
        date_to=date_to,
        sort_order=sort_order,
    )
    available_participants = list_user_participants(db=db, current_user=current_user)
    items = [MeetingResponse.model_validate(item) for item in meetings]
    return MeetingListResponse(
        meetings=items,
        total=len(items),
        available_participants=available_participants,
    )


@meetings_router.get(
    "/{meeting_id}/media",
    status_code=status.HTTP_200_OK,
)
def stream_meeting_media(
    request: Request,
    fallback: Optional[Literal["mp3"]] = Query(
        default=None,
        description="Optional browser-compatible audio fallback format ('mp3').",
    ),
    meeting: Meeting = Depends(get_owned_meeting),
) -> StreamingResponse:
    """
    Stream an owned meeting's audio/video recording with HTTP byte-range support
    so HTML5 audio/video players can seek accurately while enforcing Bearer JWT
    authentication and strict per-user ownership isolation.
    """
    media_path = resolve_meeting_recording_path(meeting)
    display_name = meeting.original_filename or media_path.name
    if fallback == "mp3":
        media_path = get_or_create_browser_audio_fallback(meeting, media_path)
        display_name = f"{meeting.title}.mp3"

    file_size = media_path.stat().st_size
    content_type = resolve_media_content_type(media_path)
    content_disposition = build_inline_content_disposition(display_name)

    byte_range = parse_byte_range(request.headers.get("range"), file_size)
    if byte_range is not None:
        start, end = byte_range
        content_length = end - start + 1
        headers = {
            "Accept-Ranges": "bytes",
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(content_length),
            "Content-Disposition": content_disposition,
            "Cache-Control": "private, max-age=3600",
        }
        return StreamingResponse(
            iter_file_range(media_path, start, end),
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            media_type=content_type,
            headers=headers,
        )

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(file_size),
        "Content-Disposition": content_disposition,
        "Cache-Control": "private, max-age=3600",
    }
    return StreamingResponse(
        iter_file_range(media_path, 0, max(0, file_size - 1)),
        status_code=status.HTTP_200_OK,
        media_type=content_type,
        headers=headers,
    )


@meetings_router.get(
    "/{meeting_id}",
    response_model=MeetingResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_details(
    meeting: Meeting = Depends(get_owned_meeting),
) -> MeetingResponse:
    """Retrieve details for a single meeting owned by the authenticated user."""
    return MeetingResponse.model_validate(meeting)


@meetings_router.put(
    "/{meeting_id}",
    response_model=MeetingResponse,
    status_code=status.HTTP_200_OK,
)
def update_meeting_details(
    payload: MeetingUpdateRequest,
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingResponse:
    """Update editable metadata fields on an owned meeting."""
    updated = update_meeting(db=db, meeting=meeting, payload=payload)
    return MeetingResponse.model_validate(updated)


@meetings_router.delete(
    "/{meeting_id}",
    response_model=MeetingDeleteResponse,
    status_code=status.HTTP_200_OK,
)
def remove_meeting(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> MeetingDeleteResponse:
    """Delete an owned meeting record and remove any associated recording from disk."""
    meeting_id = meeting.id
    delete_meeting(db=db, meeting=meeting)
    return MeetingDeleteResponse(
        message="Meeting deleted successfully.",
        meeting_id=meeting_id,
    )
