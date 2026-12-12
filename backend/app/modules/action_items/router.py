"""
Action Item Detection & Task Management REST API routes (Phase 6).

Mounted under `/api/v1` via `app/api/router.py`, exposing:
- `POST   /api/v1/meetings/{meeting_id}/action-items/extract`
- `GET    /api/v1/meetings/{meeting_id}/action-items`
- `POST   /api/v1/action-items`
- `GET    /api/v1/action-items` (filterable by status, priority, assignee, meeting_id, due date)
- `PATCH  /api/v1/action-items/{task_id}`
- `DELETE /api/v1/action-items/{task_id}`

All endpoints reuse MeetBuddy's JWT authentication (`get_current_user`) and
anti-IDOR ownership dependencies (`get_owned_meeting`, `get_owned_action_item`).
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.action_items.dependencies import get_owned_action_item
from app.modules.action_items.models import (
    ActionItem,
    ActionItemPriority,
    ActionItemStatus,
)
from app.modules.action_items.schemas import (
    ActionItemCreateRequest,
    ActionItemDeleteResponse,
    ActionItemExtractionResponse,
    ActionItemListResponse,
    ActionItemResponse,
    ActionItemUpdateRequest,
)
from app.modules.action_items.service import (
    create_manual_action_item,
    delete_action_item,
    extract_meeting_action_items,
    list_meeting_action_items,
    list_user_action_items,
    update_action_item,
)
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.meetings.dependencies import get_owned_meeting
from app.modules.meetings.models import Meeting

action_items_router = APIRouter(tags=["Action Items & Tasks"])


@action_items_router.post(
    "/meetings/{meeting_id}/action-items/extract",
    response_model=ActionItemExtractionResponse,
    status_code=status.HTTP_200_OK,
)
def extract_action_items_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItemExtractionResponse:
    """Extract actionable tasks from a meeting's completed transcript via Gemini."""
    return extract_meeting_action_items(
        db=db,
        meeting=meeting,
        current_user=current_user,
    )


@action_items_router.get(
    "/meetings/{meeting_id}/action-items",
    response_model=ActionItemListResponse,
    status_code=status.HTTP_200_OK,
)
def list_meeting_action_items_endpoint(
    meeting: Meeting = Depends(get_owned_meeting),
    db: Session = Depends(get_db),
) -> ActionItemListResponse:
    """List all saved action items (AI-generated and manual) for an owned meeting."""
    return list_meeting_action_items(db=db, meeting=meeting)


@action_items_router.post(
    "/action-items",
    response_model=ActionItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_action_item_endpoint(
    payload: ActionItemCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItemResponse:
    """Manually create a task (optionally linked to one of the user's meetings)."""
    return create_manual_action_item(
        db=db,
        current_user=current_user,
        payload=payload,
    )


@action_items_router.get(
    "/action-items",
    response_model=ActionItemListResponse,
    status_code=status.HTTP_200_OK,
)
def list_action_items_endpoint(
    status_filter: Optional[ActionItemStatus] = Query(default=None, alias="status"),
    priority_filter: Optional[ActionItemPriority] = Query(
        default=None, alias="priority"
    ),
    assignee: Optional[str] = Query(default=None),
    meeting_id: Optional[str] = Query(default=None),
    due_date: Optional[date] = Query(default=None),
    due_before: Optional[date] = Query(default=None),
    due_after: Optional[date] = Query(default=None),
    overdue: bool = Query(default=False),
    no_due_date: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItemListResponse:
    """Retrieve the authenticated user's tasks across all meetings with filtering."""
    return list_user_action_items(
        db=db,
        current_user=current_user,
        status_filter=status_filter,
        priority_filter=priority_filter,
        assignee_filter=assignee,
        meeting_id=meeting_id,
        due_date_filter=due_date,
        due_before=due_before,
        due_after=due_after,
        overdue_only=overdue,
        no_due_date=no_due_date,
    )


@action_items_router.patch(
    "/action-items/{task_id}",
    response_model=ActionItemResponse,
    status_code=status.HTTP_200_OK,
)
def update_action_item_endpoint(
    payload: ActionItemUpdateRequest,
    action_item: ActionItem = Depends(get_owned_action_item),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItemResponse:
    """Update an owned action item's title, description, assignee, due date, priority, or status."""
    return update_action_item(
        db=db,
        action_item=action_item,
        current_user=current_user,
        payload=payload,
    )


@action_items_router.delete(
    "/action-items/{task_id}",
    response_model=ActionItemDeleteResponse,
    status_code=status.HTTP_200_OK,
)
def delete_action_item_endpoint(
    action_item: ActionItem = Depends(get_owned_action_item),
    db: Session = Depends(get_db),
) -> ActionItemDeleteResponse:
    """Delete an owned action item permanently."""
    return delete_action_item(db=db, action_item=action_item)
