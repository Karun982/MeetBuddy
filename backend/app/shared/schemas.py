"""
Shared Pydantic response schemas used across MeetBuddy backend endpoints.

Why this file exists:
- Gives the frontend a predictable JSON error format for every failure
  (404 not found, 422 validation error, 500 unexpected server error, etc.).
- Keeps API conventions consistent as new modules are added in Phases 2–11.
"""

from typing import Any, Optional

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Structured error payload included inside failed API responses."""

    code: str
    message: str
    details: Optional[Any] = None


class ErrorResponse(BaseModel):
    """Standard wrapper returned whenever an API request fails."""

    success: bool = False
    error: ErrorDetail
