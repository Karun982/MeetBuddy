"""
Health-check endpoint for verifying that the MeetBuddy backend is running.

Why this endpoint exists:
- Both developers and deployment platforms use a lightweight `/health` endpoint
  to confirm the server is alive and reachable.
- In Step 4, the Next.js frontend will call `GET /api/v1/health` to verify
  frontend-to-backend connectivity.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Defines the exact JSON structure returned by the health endpoint."""

    status: str
    application: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return a simple JSON response confirming the API server is healthy."""
    return HealthResponse(
        status="healthy",
        application=settings.APP_NAME,
    )
