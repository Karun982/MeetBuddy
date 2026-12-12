"""
Centralized exception classes and global FastAPI error handlers.

Why this file exists:
- Prevents unhandled Python exceptions from leaking raw tracebacks to clients.
- Guarantees every error response (404, 422, 500, or custom domain errors)
  uses the same predictable JSON structure (`ErrorResponse`).
"""

import re
from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.logging import get_logger
from app.shared.schemas import ErrorDetail, ErrorResponse

logger = get_logger(__name__)
_DEV_LOCAL_ORIGIN_RE = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")


def _cors_headers_for_request(request: Request) -> dict[str, str]:
    """
    Attach CORS headers manually for unhandled 500 responses because Starlette's
    ServerErrorMiddleware executes outside CORSMiddleware. Without this, browsers
    hide real 500 responses behind a generic CORS / network error.
    """
    origin = request.headers.get("origin")
    if not origin:
        return {}
    allowed = origin in settings.CORS_ORIGINS or (
        settings.ENVIRONMENT.lower() == "development"
        and bool(_DEV_LOCAL_ORIGIN_RE.match(origin))
    )
    if not allowed:
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Vary": "Origin",
    }


class AppException(Exception):
    """
    Base application exception that future modules can raise with a clear
    HTTP status code, machine-readable error code, and user-friendly message.

    Example (future phase):
        raise AppException(
            status_code=404,
            error_code="MEETING_NOT_FOUND",
            message="The requested meeting does not exist.",
        )
    """

    def __init__(
        self,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "APPLICATION_ERROR",
        message: str = "An application error occurred.",
        details: Optional[Any] = None,
    ) -> None:
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.details = details
        super().__init__(message)


def _build_error_response(
    status_code: int,
    error_code: str,
    message: str,
    details: Optional[Any] = None,
    headers: Optional[dict[str, str]] = None,
) -> JSONResponse:
    """Create a JSONResponse matching our shared ErrorResponse schema."""
    payload = ErrorResponse(
        success=False,
        error=ErrorDetail(
            code=error_code,
            message=message,
            details=details,
        ),
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(),
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all global error handlers to the FastAPI application instance."""

    @app.exception_handler(AppException)
    async def handle_app_exception(
        request: Request, exc: AppException
    ) -> JSONResponse:
        logger.warning(
            "AppException on %s %s -> %s (%s): %s",
            request.method,
            request.url.path,
            exc.status_code,
            exc.error_code,
            exc.message,
        )
        return _build_error_response(
            status_code=exc.status_code,
            error_code=exc.error_code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        logger.warning(
            "HTTPException on %s %s -> %s: %s",
            request.method,
            request.url.path,
            exc.status_code,
            exc.detail,
        )
        return _build_error_response(
            status_code=exc.status_code,
            error_code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = jsonable_encoder(exc.errors())
        logger.warning(
            "Validation error on %s %s -> %s",
            request.method,
            request.url.path,
            safe_errors,
        )
        return _build_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message="Request validation failed. Check the submitted parameters.",
            details=safe_errors,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request, exc: Exception
    ) -> JSONResponse:
        # Log the full traceback on the server for debugging, but return a safe
        # generic message to the browser so internal details are never leaked.
        logger.exception(
            "Unhandled server error on %s %s: %s",
            request.method,
            request.url.path,
            exc,
        )
        return _build_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal server error occurred.",
            headers=_cors_headers_for_request(request),
        )
