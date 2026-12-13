"""
Health-check endpoints for verifying MeetBuddy backend and database liveness.

Exposed at both:
- `GET /health` (Render / container healthCheckPath)
- `GET /api/v1/health` (frontend connectivity checker)
"""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.database.connection import get_db

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Defines the JSON structure returned by the health endpoint."""

    status: str
    application: str
    database: str


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify FastAPI is alive and SQLite responds to a lightweight query."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise AppException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="DATABASE_UNAVAILABLE",
            message="Database connectivity check failed.",
        ) from exc

    return HealthResponse(
        status="healthy",
        application=settings.APP_NAME,
        database="connected",
    )
