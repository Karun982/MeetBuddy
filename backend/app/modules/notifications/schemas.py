"""
Pydantic request and response schemas for MeetBuddy Notifications (Phase 9).
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    """Canonical representation of a single in-app notification."""

    id: str
    user_id: str
    type: str
    title: str
    message: str
    meeting_id: Optional[str] = None
    action_item_id: Optional[str] = None
    action_url: Optional[str] = None
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationListResponse(BaseModel):
    """Paginated notification list with total and unread counts."""

    items: List[NotificationResponse]
    total: int
    unread_count: int


class NotificationReadResponse(BaseModel):
    """Response returned when marking a single notification as read."""

    notification: NotificationResponse
    unread_count: int


class NotificationActionResponse(BaseModel):
    """Response returned by bulk read or delete notification actions."""

    message: str
    unread_count: int


class NotificationSyncResponse(BaseModel):
    """Response returned when syncing due/overdue task reminders."""

    created_count: int
    unread_count: int


class NotificationPreferenceResponse(BaseModel):
    """Per-user notification preferences."""

    in_app_enabled: bool
    notify_transcription: bool
    notify_ai_intelligence: bool
    notify_action_items: bool
    notify_due_reminders: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationPreferenceUpdateRequest(BaseModel):
    """Payload for updating per-user notification preferences."""

    in_app_enabled: bool = Field(default=True)
    notify_transcription: bool = Field(default=True)
    notify_ai_intelligence: bool = Field(default=True)
    notify_action_items: bool = Field(default=True)
    notify_due_reminders: bool = Field(default=True)
