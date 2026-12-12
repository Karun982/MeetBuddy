"""
Pydantic schemas for MeetBuddy Phase 6 Action Item Detection & Task Management.

Defines two clean schema layers:
1. **Gemini Structured Output (`ExtractedActionItem`, `GeminiActionItemsOutput`)**:
   - Validates AI-extracted tasks returned by Gemini 3.5 Flash-Lite before any
     database write occurs.
   - Normalizes unknown/placeholder assignees, ambiguous dates, and negative
     timestamps safely to `None` so partial optional fields never break extraction.
2. **Task Management REST API Schemas**:
   - Request validation for manual creation (`ActionItemCreateRequest`) and
     partial updates (`ActionItemUpdateRequest`).
   - Response serialization for single tasks (`ActionItemResponse`), filtered
     dashboard lists with status totals (`ActionItemListResponse`), and AI
     extraction runs (`ActionItemExtractionResponse`).
"""

import uuid
from datetime import date, datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.action_items.models import (
    ActionItemPriority,
    ActionItemSourceType,
    ActionItemStatus,
)

# Values that indicate no real person was identified as the task owner
_UNASSIGNED_PLACEHOLDERS = {
    "",
    "null",
    "none",
    "n/a",
    "na",
    "unknown",
    "unassigned",
    "unidentified",
    "unspecified",
    "not specified",
    "not mentioned",
    "tbd",
    "someone",
    "anyone",
    "somebody",
    "anybody",
    "the team",
    "team",
    "everyone",
    "all",
    "we",
}


def _clean_optional_person(value: Any, *, max_length: int = 120) -> Optional[str]:
    """Normalize an optional assignee or speaker name, converting placeholders to `None`."""
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned or cleaned.lower() in _UNASSIGNED_PLACEHOLDERS:
        return None
    return cleaned[:max_length]


def _clean_optional_text(value: Any) -> Optional[str]:
    """Strip an optional text value and convert blank strings to `None`."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


def _parse_optional_iso_date(value: Any) -> Optional[date]:
    """
    Parse an ISO calendar date (`YYYY-MM-DD`) or explicit full date string
    cleanly, returning `None` when Gemini emits an empty, placeholder, or
    ambiguous non-date string (such as `"next week"` or `"soon"`).
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    cleaned = str(value).strip()
    if not cleaned or cleaned.lower() in {"null", "none", "n/a", "tbd", "unknown"}:
        return None
    # 1. Standard ISO date or ISO datetime prefix (`YYYY-MM-DD` / `YYYY-MM-DDTHH:MM:SSZ`)
    try:
        return date.fromisoformat(cleaned[:10])
    except ValueError:
        pass
    # 2. Common explicit full calendar formats if the model formats with month name or slashes
    for fmt in ("%Y/%m/%d", "%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


# -----------------------------------------------------------------------------
# 1. Gemini Structured Extraction Output Schemas
# -----------------------------------------------------------------------------


class ExtractedActionItem(BaseModel):
    """Single actionable commitment extracted by Gemini from a meeting transcript."""

    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    assignee: Optional[str] = None
    due_date: Optional[date] = None
    priority: ActionItemPriority = ActionItemPriority.MEDIUM
    source_speaker: Optional[str] = None
    source_timestamp: Optional[float] = None
    source_context: Optional[str] = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: Any) -> str:
        cleaned = str(value or "").strip()
        if not cleaned:
            raise ValueError("Extracted action item title cannot be blank.")
        return cleaned[:255]

    @field_validator("description", "source_context", mode="before")
    @classmethod
    def normalize_optional_texts(cls, value: Any) -> Optional[str]:
        return _clean_optional_text(value)

    @field_validator("assignee", "source_speaker", mode="before")
    @classmethod
    def normalize_person_fields(cls, value: Any) -> Optional[str]:
        return _clean_optional_person(value)

    @field_validator("due_date", mode="before")
    @classmethod
    def normalize_due_date(cls, value: Any) -> Optional[date]:
        return _parse_optional_iso_date(value)

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, value: Any) -> ActionItemPriority:
        if isinstance(value, ActionItemPriority):
            return value
        cleaned = str(value or "").strip().lower()
        if cleaned in {"low", "medium", "high"}:
            return ActionItemPriority(cleaned)
        return ActionItemPriority.MEDIUM

    @field_validator("source_timestamp", mode="before")
    @classmethod
    def normalize_timestamp(cls, value: Any) -> Optional[float]:
        if value is None or value == "":
            return None
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        if numeric < 0:
            return None
        return round(numeric, 2)


class GeminiActionItemsOutput(BaseModel):
    """
    Canonical JSON envelope returned by Gemini 3.5 Flash-Lite for action item extraction.

    Expected JSON shape:
    {
      "action_items": [
        {
          "title": "Prepare the project proposal",
          "description": "Prepare and share the updated project proposal.",
          "assignee": "Rahul",
          "due_date": "2026-12-15",
          "priority": "medium",
          "source_speaker": "Rahul",
          "source_timestamp": 125.5,
          "source_context": "I will prepare the updated proposal by Tuesday."
        }
      ]
    }
    """

    action_items: List[ExtractedActionItem] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# 2. Task Management REST API Request & Response Schemas
# -----------------------------------------------------------------------------


class ActionItemCreateRequest(BaseModel):
    """Payload for manually creating a task (`POST /api/v1/action-items`)."""

    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    assignee: Optional[str] = Field(default=None, max_length=120)
    due_date: Optional[date] = None
    priority: ActionItemPriority = ActionItemPriority.MEDIUM
    meeting_id: Optional[str] = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task title cannot be empty.")
        return cleaned

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: Any) -> Optional[str]:
        return _clean_optional_text(value)

    @field_validator("assignee", mode="before")
    @classmethod
    def strip_assignee(cls, value: Any) -> Optional[str]:
        return _clean_optional_person(value)

    @field_validator("meeting_id", mode="before")
    @classmethod
    def validate_meeting_uuid(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        cleaned = str(value).strip()
        if not cleaned:
            return None
        try:
            return str(uuid.UUID(cleaned))
        except ValueError:
            raise ValueError("meeting_id must be a valid UUID.")


class ActionItemUpdateRequest(BaseModel):
    """
    Partial update payload for editing an action item (`PATCH /api/v1/action-items/{task_id}`).

    Only fields explicitly sent in the JSON body are updated (checked via
    `payload.model_fields_set`), so sending `{"due_date": null}` clears the
    deadline while omitting `due_date` leaves it untouched.
    """

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    assignee: Optional[str] = Field(default=None, max_length=120)
    due_date: Optional[date] = None
    priority: Optional[ActionItemPriority] = None
    status: Optional[ActionItemStatus] = None

    @field_validator("title")
    @classmethod
    def strip_optional_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task title cannot be blank.")
        return cleaned

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: Any) -> Optional[str]:
        return _clean_optional_text(value)

    @field_validator("assignee", mode="before")
    @classmethod
    def strip_assignee(cls, value: Any) -> Optional[str]:
        return _clean_optional_person(value)


class ActionItemResponse(BaseModel):
    """Public task record serialized for Meeting Details and the Tasks dashboard."""

    id: str
    meeting_id: Optional[str] = None
    meeting_title: Optional[str] = None
    user_id: str
    title: str
    description: Optional[str] = None
    assignee: Optional[str] = None
    assignee_user_id: Optional[str] = None
    due_date: Optional[date] = None
    priority: ActionItemPriority | str
    status: ActionItemStatus | str
    source_type: ActionItemSourceType | str
    source_speaker: Optional[str] = None
    source_timestamp: Optional[float] = None
    source_context: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ActionItemOverviewCounts(BaseModel):
    """Status summary totals displayed at the top of the centralized To-Do dashboard."""

    total: int = 0
    pending: int = 0
    in_progress: int = 0
    completed: int = 0


class ActionItemListResponse(BaseModel):
    """Response returned by `GET /api/v1/action-items` and `GET /api/v1/meetings/{id}/action-items`."""

    items: List[ActionItemResponse]
    total: int
    overview: ActionItemOverviewCounts


class ActionItemExtractionResponse(BaseModel):
    """Response returned by `POST /api/v1/meetings/{id}/action-items/extract`."""

    meeting_id: str
    extracted_count: int
    created_count: int
    skipped_duplicates: int
    items: List[ActionItemResponse]


class ActionItemDeleteResponse(BaseModel):
    """Response returned by `DELETE /api/v1/action-items/{task_id}`."""

    message: str
    task_id: str
