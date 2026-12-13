"""
FastAPI application entry point for MeetBuddy.

Architecture Note (Modular Monolith):
- MeetBuddy runs as a single FastAPI application (`app`).
- Business domains live in separate folders under `app/modules/` so the codebase
  stays organized without the operational complexity of microservices.

How to run locally (from inside the `backend/` folder):
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.connection import SessionLocal
from app.modules.action_items import models as _action_items_models  # noqa: F401
from app.modules.intelligence import models as _intelligence_models  # noqa: F401
from app.modules.meetings import models as _meetings_models  # noqa: F401
from app.modules.notepad import models as _notepad_models  # noqa: F401
from app.modules.notifications import models as _notifications_models  # noqa: F401
from app.modules.transcription import models as _transcription_models  # noqa: F401


def _ensure_default_workspace_seeded() -> None:
    """Ensure the default user and demo meetings exist without duplicating records."""
    from app.modules.authentication.models import User
    from app.seed import DEFAULT_DEMO_EMAIL, seed_demo_data

    db = SessionLocal()
    try:
        existing_user = (
            db.query(User).filter(User.email == DEFAULT_DEMO_EMAIL).first()
        )
        if existing_user is None:
            seed_demo_data(db)
    except Exception:  # pragma: no cover - e.g., before initial alembic migration
        pass
    finally:
        db.close()


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # Auto-seed the demo workspace in development, or in any environment when
    # SEED_DEMO_DATA=true is explicitly set together with a chosen
    # SEED_DEMO_PASSWORD (e.g. a deployed demo). Without an explicit password
    # the predictable dev default is never seeded outside development.
    should_seed = settings.ENVIRONMENT.lower() == "development" or (
        settings.SEED_DEMO_DATA and bool(os.getenv("SEED_DEMO_PASSWORD", "").strip())
    )
    if should_seed:
        _ensure_default_workspace_seeded()
    yield


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    # Initialize structured console logging before anything else logs
    configure_logging()
    logger = get_logger(__name__)

    if settings.ENVIRONMENT.lower() != "development" and not settings.has_explicit_jwt_secret:
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured in environment variables when ENVIRONMENT != 'development'."
        )

    if settings.ENVIRONMENT.lower() != "development" and "*" in settings.CORS_ORIGINS:
        raise RuntimeError(
            "Wildcard '*' is not permitted in CORS_ORIGINS when credentials are enabled."
        )

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI-powered meeting intelligence platform API.",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        lifespan=_lifespan,
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response

    # Configure CORS (Cross-Origin Resource Sharing) so our Next.js/Vite frontend
    # running locally is permitted by the browser to call FastAPI on port 8000.
    dev_origin_regex = (
        r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        if settings.ENVIRONMENT.lower() == "development"
        else None
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_origin_regex=dev_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Accept-Ranges",
            "Content-Range",
            "Content-Length",
            "Content-Disposition",
        ],
    )

    # Register consistent global exception handlers (AppException, HTTP, Validation, 500)
    register_exception_handlers(application)

    # Mount root `/health` for Render/Docker health checks and `/api/v1/*` for API routes
    application.include_router(health_router)
    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    logger.info(
        "%s v%s initialized in '%s' mode (API prefix: %s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.ENVIRONMENT,
        settings.API_V1_PREFIX,
    )

    return application


# ASGI application instance discovered by Uvicorn (`uvicorn app.main:app`)
app = create_application()
