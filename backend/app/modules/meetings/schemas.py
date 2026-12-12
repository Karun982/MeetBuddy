"""
Pydantic request and response schemas for MeetBuddy meetings (Phase 3).

Why this file exists:
- Validates incoming JSON payloads automatically (returning HTTP 422 with clear
  field-level errors when titles, durations, or dates are invalid).
- Strictly controls outgoing response fields so internal server storage paths
  (`file_path` and `stored_filename`) are NEVER leaked to browser clients.
"""

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.modules.meetings.models import MeetingStatus


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Attach UTC timezone to naive datetimes or convert aware datetimes to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_participants(values: Optional[List[str]]) -> List[str]:
    """
    Trim, validate, and case-insensitively deduplicate participant names while
    preserving the original display order.
    """
    if not values:
        return []

    cleaned: List[str] = []
    seen_lower: set[str] = set()
    for raw in values:
        if not isinstance(raw, str):
            raise ValueError("Each participant name must be a string.")
        name = " ".join(raw.split()).strip()
        if not name:
            continue
        if len(name) > 120:
            raise ValueError("Participant names must be 120 characters or fewer.")
        key = name.lower()
        if key not in seen_lower:
            seen_lower.add(key)
            cleaned.append(name)

    if len(cleaned) > 50:
        raise ValueError("A meeting can have at most 50 participants.")

    return cleaned


class MeetingCreateRequest(BaseModel):
    """Request body for `POST /api/v1/meetings` (creating a meeting without a file)."""

    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    meeting_date: Optional[datetime] = None
    duration: Optional[int] = Field(
        default=None,
        ge=0,
        le=86400,
        description="Optional meeting duration in seconds (up to 24 hours).",
    )
    participants: List[str] = Field(
        default_factory=list,
        description="Optional list of participant display names.",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Meeting title must be at least 2 characters long.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("meeting_date")
    @classmethod
    def normalize_meeting_date(cls, value: Optional[datetime]) -> Optional[datetime]:
        return _ensure_utc(value)

    @field_validator("participants")
    @classmethod
    def validate_participants(cls, value: List[str]) -> List[str]:
        return normalize_participants(value)


class MeetingUpdateRequest(BaseModel):
    """
    Request body for `PUT /api/v1/meetings/{meeting_id}`.

    Only safe user-editable metadata fields are accepted here—clients cannot
    overwrite `user_id`, `status`, `source_type`, or file storage columns.
    """

    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    meeting_date: Optional[datetime] = None
    duration: Optional[int] = Field(default=None, ge=0, le=86400)
    participants: Optional[List[str]] = Field(
        default=None,
        description="Optional replacement list of participant names.",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Meeting title must be at least 2 characters long.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("meeting_date")
    @classmethod
    def normalize_meeting_date(cls, value: Optional[datetime]) -> Optional[datetime]:
        return _ensure_utc(value)

    @field_validator("participants")
    @classmethod
    def validate_participants(cls, value: Optional[List[str]]) -> Optional[List[str]]:
        if value is None:
            return None
        return normalize_participants(value)


class MeetingResponse(BaseModel):
    """
    Public meeting representation returned by all meeting endpoints.

    Security Note:
    - `file_path` and `stored_filename` are intentionally omitted so internal
      server filesystem layout is never exposed in API responses.
    """

    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    meeting_date: datetime
    duration: Optional[int] = None
    participants: List[str] = Field(default_factory=list)
    source_type: str
    original_filename: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_recording(self) -> bool:
        """Convenience flag indicating whether an audio/video file is attached."""
        return bool(self.original_filename and self.file_type)


class MeetingListResponse(BaseModel):
    """Response wrapper for `GET /api/v1/meetings`."""

    meetings: List[MeetingResponse]
    total: int
    available_participants: List[str] = Field(default_factory=list)


class MeetingDeleteResponse(BaseModel):
    """Confirmation response returned after deleting a meeting."""

    message: str
    meeting_id: str


class MeetingStatsResponse(BaseModel):
    """
    Dashboard statistics calculated strictly from the authenticated user's
    real SQLite meeting records.
    """

    total_meetings: int
    pending_meetings: int
    uploaded_meetings: int
    processing_meetings: int
    completed_meetings: int
    failed_meetings: int
    audio_meetings: int
    video_meetings: int
    total_storage_bytes: int
    recent_meetings: List[MeetingResponse]


class MeetingStatusFilter(BaseModel):
    """Query parameter helper for validating optional meeting status filters."""

    status: Optional[MeetingStatus] = None
