"""
Business logic for MeetBuddy Notifications & Productivity Alerts (Phase 9).

Handles:
- Preference-aware notification creation with optional idempotent `dedupe_key`
- Productivity reminder sync for due-soon and overdue `ActionItem` tasks
- Listing, marking read (single/all), deleting, and updating preferences
"""

import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.action_items.models import ActionItem, ActionItemStatus
from app.modules.authentication.models import utc_now
from app.modules.notifications.models import (
    Notification,
    NotificationPreference,
    NotificationType,
)
from app.modules.notifications.schemas import NotificationPreferenceUpdateRequest

logger = logging.getLogger(__name__)


def _validate_uuid(raw_id: str, error_code: str, label: str) -> str:
    """Validate and normalize a UUID string."""
    try:
        return str(uuid.UUID(raw_id))
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": error_code,
                "message": f"Invalid {label} format. Expected a valid UUID.",
            },
        ) from exc


def get_or_create_preferences(db: Session, user_id: str) -> NotificationPreference:
    """Return the user's notification preferences, creating defaults if absent."""
    prefs = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user_id)
    )
    if prefs is not None:
        return prefs

    prefs = NotificationPreference(user_id=user_id)
    db.add(prefs)
    try:
        db.commit()
        db.refresh(prefs)
        return prefs
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id
            )
        )
        if existing is not None:
            return existing
        raise


def update_preferences(
    db: Session,
    user_id: str,
    payload: NotificationPreferenceUpdateRequest,
) -> NotificationPreference:
    """Update and persist notification category preferences for `user_id`."""
    prefs = get_or_create_preferences(db, user_id)
    prefs.in_app_enabled = payload.in_app_enabled
    prefs.notify_transcription = payload.notify_transcription
    prefs.notify_ai_intelligence = payload.notify_ai_intelligence
    prefs.notify_action_items = payload.notify_action_items
    prefs.notify_due_reminders = payload.notify_due_reminders
    db.commit()
    db.refresh(prefs)
    return prefs


def _is_type_enabled(
    prefs: NotificationPreference, notification_type: NotificationType
) -> bool:
    """Check whether `notification_type` is enabled in the user's preferences."""
    if not prefs.in_app_enabled:
        return False

    if notification_type in (
        NotificationType.TRANSCRIPTION_COMPLETED,
        NotificationType.TRANSCRIPTION_FAILED,
    ):
        return prefs.notify_transcription

    if notification_type in (
        NotificationType.SUMMARY_GENERATED,
        NotificationType.INTELLIGENCE_GENERATED,
    ):
        return prefs.notify_ai_intelligence

    if notification_type == NotificationType.ACTION_ITEMS_EXTRACTED:
        return prefs.notify_action_items

    if notification_type in (
        NotificationType.TASK_DUE_SOON,
        NotificationType.TASK_OVERDUE,
    ):
        return prefs.notify_due_reminders

    return True


def create_notification(
    db: Session,
    *,
    user_id: str,
    notification_type: NotificationType,
    title: str,
    message: str,
    meeting_id: Optional[str] = None,
    action_item_id: Optional[str] = None,
    action_url: Optional[str] = None,
    dedupe_key: Optional[str] = None,
) -> Optional[Notification]:
    """
    Create an in-app notification if allowed by user preferences and not duplicated.

    Returns the created `Notification` or `None` if suppressed by preferences or `dedupe_key`.
    """
    prefs = get_or_create_preferences(db, user_id)
    if not _is_type_enabled(prefs, notification_type):
        return None

    if dedupe_key:
        existing_id = db.scalar(
            select(Notification.id).where(
                Notification.user_id == user_id,
                Notification.dedupe_key == dedupe_key,
            )
        )
        if existing_id is not None:
            return None

    notification = Notification(
        user_id=user_id,
        type=notification_type.value,
        title=title[:200],
        message=message,
        meeting_id=meeting_id,
        action_item_id=action_item_id,
        action_url=action_url,
        dedupe_key=dedupe_key,
    )
    db.add(notification)
    try:
        db.commit()
        db.refresh(notification)
        return notification
    except IntegrityError:
        db.rollback()
        return None


def emit_notification_safely(
    db: Session,
    *,
    user_id: str,
    notification_type: NotificationType,
    title: str,
    message: str,
    meeting_id: Optional[str] = None,
    action_item_id: Optional[str] = None,
    action_url: Optional[str] = None,
    dedupe_key: Optional[str] = None,
) -> Optional[Notification]:
    """
    Best-effort wrapper around `create_notification` for background/service hooks.

    Never raises so primary workflows (transcription, summaries, action items)
    cannot fail due to a secondary notification error.
    """
    try:
        return create_notification(
            db,
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            meeting_id=meeting_id,
            action_item_id=action_item_id,
            action_url=action_url,
            dedupe_key=dedupe_key,
        )
    except Exception as exc:  # pragma: no cover - defensive non-blocking guard
        logger.warning(
            "Failed to emit notification type=%s for user=%s: %s",
            notification_type.value,
            user_id,
            exc,
        )
        return None


def get_unread_count(db: Session, user_id: str) -> int:
    """Return total unread notification count for `user_id`."""
    count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    )
    return int(count or 0)


def sync_due_task_notifications(
    db: Session,
    user_id: str,
    *,
    today: Optional[date] = None,
) -> int:
    """
    Create idempotent productivity reminders for overdue and due-soon action items.

    - Overdue: `due_date < today` -> one reminder per task per day (`overdue:{id}:{today}`)
    - Due soon: `today <= due_date <= today + 1 day` -> one reminder per task due date
    """
    prefs = get_or_create_preferences(db, user_id)
    if not prefs.in_app_enabled or not prefs.notify_due_reminders:
        return 0

    reference_date = today or datetime.now(timezone.utc).date()
    due_soon_cutoff = reference_date + timedelta(days=1)

    open_tasks = db.scalars(
        select(ActionItem).where(
            ActionItem.user_id == user_id,
            ActionItem.status != ActionItemStatus.COMPLETED.value,
            ActionItem.due_date.is_not(None),
            ActionItem.due_date <= due_soon_cutoff,
        )
    ).all()

    created_count = 0
    for task in open_tasks:
        assert task.due_date is not None
        target_url = f"/meetings/{task.meeting_id}" if task.meeting_id else "/tasks"
        if task.due_date < reference_date:
            days_overdue = (reference_date - task.due_date).days
            created = create_notification(
                db,
                user_id=user_id,
                notification_type=NotificationType.TASK_OVERDUE,
                title=f"Overdue task: {task.title}",
                message=(
                    f'"{task.title}" was due on {task.due_date.isoformat()} '
                    f"({days_overdue} day{'s' if days_overdue != 1 else ''} ago)."
                ),
                meeting_id=task.meeting_id,
                action_item_id=task.id,
                action_url=target_url,
                dedupe_key=f"overdue:{task.id}:{reference_date.isoformat()}",
            )
        else:
            when_label = "today" if task.due_date == reference_date else "tomorrow"
            created = create_notification(
                db,
                user_id=user_id,
                notification_type=NotificationType.TASK_DUE_SOON,
                title=f"Task due {when_label}: {task.title}",
                message=(
                    f'"{task.title}" is due {when_label} ({task.due_date.isoformat()}).'
                ),
                meeting_id=task.meeting_id,
                action_item_id=task.id,
                action_url=target_url,
                dedupe_key=f"due_soon:{task.id}:{task.due_date.isoformat()}",
            )

        if created is not None:
            created_count += 1

    return created_count


def list_notifications(
    db: Session,
    user_id: str,
    *,
    unread_only: bool = False,
    limit: int = 30,
    offset: int = 0,
) -> Tuple[List[Notification], int, int]:
    """Return `(items, total, unread_count)` for `user_id` ordered newest first."""
    base_filter = [Notification.user_id == user_id]
    if unread_only:
        base_filter.append(Notification.is_read.is_(False))

    total = int(
        db.scalar(select(func.count(Notification.id)).where(*base_filter)) or 0
    )
    items = list(
        db.scalars(
            select(Notification)
            .where(*base_filter)
            .order_by(Notification.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    unread_count = get_unread_count(db, user_id)
    return items, total, unread_count


def mark_notification_read(
    db: Session, user_id: str, notification_id: str
) -> Tuple[Notification, int]:
    """Mark a single owned notification as read (`404` anti-IDOR if not owned)."""
    normalized_id = _validate_uuid(
        notification_id, "INVALID_NOTIFICATION_ID", "notification ID"
    )
    notification = db.scalar(
        select(Notification).where(
            Notification.id == normalized_id,
            Notification.user_id == user_id,
        )
    )
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "NOTIFICATION_NOT_FOUND",
                "message": "Notification not found.",
            },
        )

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = utc_now()
        db.commit()
        db.refresh(notification)

    return notification, get_unread_count(db, user_id)


def mark_all_notifications_read(db: Session, user_id: str) -> int:
    """Mark all unread notifications for `user_id` as read and return remaining unread count."""
    now = utc_now()
    unread_items = db.scalars(
        select(Notification).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    ).all()

    if unread_items:
        for item in unread_items:
            item.is_read = True
            item.read_at = now
        db.commit()

    return get_unread_count(db, user_id)


def delete_notification(db: Session, user_id: str, notification_id: str) -> int:
    """Delete an owned notification (`404` anti-IDOR if not owned) and return unread count."""
    normalized_id = _validate_uuid(
        notification_id, "INVALID_NOTIFICATION_ID", "notification ID"
    )
    notification = db.scalar(
        select(Notification).where(
            Notification.id == normalized_id,
            Notification.user_id == user_id,
        )
    )
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "NOTIFICATION_NOT_FOUND",
                "message": "Notification not found.",
            },
        )

    db.delete(notification)
    db.commit()
    return get_unread_count(db, user_id)
