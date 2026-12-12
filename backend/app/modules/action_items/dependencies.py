"""
Reusable FastAPI ownership dependency for MeetBuddy action items (Phase 6).

Mirrors Phase 3's `get_owned_meeting` security pattern:
- Validates `task_id` as a canonical UUID (`400 INVALID_TASK_ID` on malformed IDs).
- Filters by BOTH `ActionItem.id` AND `ActionItem.user_id == current_user.id`.
- Returns HTTP `404` when missing or owned by another user (anti-IDOR protection).
"""

import uuid

from fastapi import Depends, status
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException
from app.database.connection import get_db
from app.modules.action_items.models import ActionItem
from app.modules.authentication.dependencies import get_current_user
from app.modules.authentication.models import User


def get_owned_action_item(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItem:
    """Return the `ActionItem` ONLY if `task_id` is a valid UUID owned by `current_user`."""
    try:
        normalized_id = str(uuid.UUID(task_id))
    except ValueError:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_TASK_ID",
            message="Invalid task ID format. Expected a valid UUID.",
        )

    action_item = (
        db.query(ActionItem)
        .options(joinedload(ActionItem.meeting))
        .filter(
            ActionItem.id == normalized_id,
            ActionItem.user_id == current_user.id,
        )
        .first()
    )

    if action_item is None:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="ACTION_ITEM_NOT_FOUND",
            message="Action item not found.",
        )

    return action_item
