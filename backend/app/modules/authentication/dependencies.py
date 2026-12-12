"""
Reusable FastAPI authentication and security dependencies for MeetBuddy.

Why this file exists:
- Any protected endpoint in Phase 2 (and future Phases 3–11: meetings, transcripts,
  summaries, action items, notepad) can simply declare:
      current_user: User = Depends(get_current_user)
- FastAPI automatically validates the Bearer JWT, loads the user from SQLite,
  and rejects unauthenticated or inactive requests with HTTP 401 before the
  endpoint function even runs.
"""

from typing import Optional

import jwt
from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.database.connection import get_db
from app.modules.authentication.models import User
from app.modules.authentication.security import decode_access_token

# Extracts `Authorization: Bearer <token>` without auto-returning FastAPI's default 403
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Validate the incoming Bearer JWT access token and return the authenticated `User`.

    Rejects requests when:
    - The Authorization header is missing or malformed (`401`)
    - The JWT signature is invalid or the token has expired (`401`)
    - The user no longer exists or has been deactivated (`403`)
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="AUTHENTICATION_REQUIRED",
            message="Authentication credentials were not provided.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = str(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="TOKEN_EXPIRED",
            message="Your access token has expired. Please refresh your session.",
        )
    except (jwt.PyJWTError, ValueError, KeyError):
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_TOKEN",
            message="Invalid authentication credentials.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="USER_NOT_FOUND",
            message="Invalid authentication credentials.",
        )

    if not user.is_active:
        raise AppException(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="ACCOUNT_INACTIVE",
            message="This user account is inactive.",
        )

    return user


def verify_csrf_protection(request: Request) -> None:
    """
    Lightweight CSRF safeguard for cookie-authenticated endpoints (`/refresh`, `/logout`).

    Why this is needed:
    - Browsers automatically attach the `HttpOnly` refresh cookie on requests to
      `/api/v1/auth/*`.
    - Requiring either a trusted `Origin` header (matching `CORS_ORIGINS`) or the
      custom `X-Requested-With: XMLHttpRequest` header blocks cross-site form forgery
      because cross-origin HTML forms cannot attach custom headers.
    """
    origin = request.headers.get("origin")
    requested_with = request.headers.get("x-requested-with")

    if origin and origin in settings.CORS_ORIGINS:
        return

    if requested_with == "XMLHttpRequest":
        return

    raise AppException(
        status_code=status.HTTP_403_FORBIDDEN,
        error_code="CSRF_VALIDATION_FAILED",
        message="Cross-site request validation failed.",
    )
