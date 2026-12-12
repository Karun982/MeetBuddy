"""
REST API routes for MeetBuddy Notifications & Productivity Alerts (Phase 9).

All endpoints require Bearer JWT authentication and strictly scope queries
to `current_user.id`.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User
from app.modules.notifications.schemas import (
    NotificationActionResponse,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdateRequest,
    NotificationReadResponse,
    NotificationResponse,
    NotificationSyncResponse,
)
from app.modules.notifications.service import (
    delete_notification,
    get_or_create_preferences,
    get_unread_count,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    sync_due_task_notifications,
    update_preferences,
)

notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])


@notifications_router.get(
    "",
    response_model=NotificationListResponse,
    status_code=status.HTTP_200_OK,
)
def list_notifications_endpoint(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    """List notifications for the authenticated user, newest first."""
    items, total, unread_count = list_notifications(
        db,
        current_user.id,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        unread_count=unread_count,
    )


@notifications_router.post(
    "/sync-reminders",
    response_model=NotificationSyncResponse,
    status_code=status.HTTP_200_OK,
)
def sync_reminders_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationSyncResponse:
    """Generate idempotent due-soon and overdue task reminders for the current user."""
    created_count = sync_due_task_notifications(db, current_user.id)
    unread_count = get_unread_count(db, current_user.id)
    return NotificationSyncResponse(
        created_count=created_count,
        unread_count=unread_count,
    )


@notifications_router.post(
    "/read-all",
    response_model=NotificationActionResponse,
    status_code=status.HTTP_200_OK,
)
def mark_all_read_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationActionResponse:
    """Mark all unread notifications for the authenticated user as read."""
    unread_count = mark_all_notifications_read(db, current_user.id)
    return NotificationActionResponse(
        message="All notifications marked as read.",
        unread_count=unread_count,
    )


@notifications_router.get(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    status_code=status.HTTP_200_OK,
)
def get_preferences_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    """Retrieve the authenticated user's notification preferences."""
    prefs = get_or_create_preferences(db, current_user.id)
    return NotificationPreferenceResponse.model_validate(prefs)


@notifications_router.put(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    status_code=status.HTTP_200_OK,
)
def update_preferences_endpoint(
    payload: NotificationPreferenceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    """Update the authenticated user's notification preferences."""
    prefs = update_preferences(db, current_user.id, payload)
    return NotificationPreferenceResponse.model_validate(prefs)


@notifications_router.patch(
    "/{notification_id}/read",
    response_model=NotificationReadResponse,
    status_code=status.HTTP_200_OK,
)
def mark_notification_read_endpoint(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationReadResponse:
    """Mark a single notification as read."""
    notification, unread_count = mark_notification_read(
        db, current_user.id, notification_id
    )
    return NotificationReadResponse(
        notification=NotificationResponse.model_validate(notification),
        unread_count=unread_count,
    )


@notifications_router.delete(
    "/{notification_id}",
    response_model=NotificationActionResponse,
    status_code=status.HTTP_200_OK,
)
def delete_notification_endpoint(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationActionResponse:
    """Delete a single notification."""
    unread_count = delete_notification(db, current_user.id, notification_id)
    return NotificationActionResponse(
        message="Notification deleted.",
        unread_count=unread_count,
    )
