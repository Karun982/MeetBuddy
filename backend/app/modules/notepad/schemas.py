"""
Pydantic request and response schemas for MeetBuddy Meeting Notepad (Phase 8).
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_NOTE_CONTENT_LENGTH = 100_000


class MeetingNoteUpsertRequest(BaseModel):
    """Request payload for `PUT /api/v1/meetings/{meeting_id}/notes`."""

    content: str = Field(
        ...,
        max_length=MAX_NOTE_CONTENT_LENGTH,
        description="Personal meeting note text (plain text or lightweight Markdown).",
    )

    @field_validator("content")
    @classmethod
    def normalize_line_endings(cls, value: str) -> str:
        # Preserve whitespace, indentation, and blank lines while normalizing CRLF -> LF
        return value.replace("\r\n", "\n").replace("\r", "\n")


class MeetingNoteResponse(BaseModel):
    """Canonical response returned by `GET` and `PUT` `/api/v1/meetings/{meeting_id}/notes`."""

    id: Optional[str] = None
    meeting_id: str
    user_id: str
    content: str = ""
    exists: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class MeetingNoteDeleteResponse(BaseModel):
    """Confirmation returned by `DELETE /api/v1/meetings/{meeting_id}/notes`."""

    message: str
    meeting_id: str
    deleted: bool
