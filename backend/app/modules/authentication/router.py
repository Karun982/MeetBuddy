"""
Authentication and current-user profile API endpoints for MeetBuddy.

Auth routes (`/api/v1/auth`):
- POST /api/v1/auth/register — Create account (201, 409, 422)
- POST /api/v1/auth/login    — Authenticate user, issue JWT + HttpOnly refresh cookie
- POST /api/v1/auth/refresh  — Rotate HttpOnly refresh cookie and issue fresh JWT
- POST /api/v1/auth/logout   — Revoke refresh session in SQLite and clear cookie
- GET  /api/v1/auth/me       — Retrieve currently authenticated user profile

User routes (`/api/v1/users`):
- PUT  /api/v1/users/me      — Update currently authenticated user profile
"""

from typing import Union

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.database.connection import get_db
from app.modules.authentication.dependencies import (
    get_current_user,
    verify_csrf_protection,
)
from app.modules.authentication.rate_limit import (
    rate_limit_login,
    rate_limit_register,
)
from app.modules.authentication.models import User
from app.modules.authentication.schemas import (
    MessageResponse,
    RegisterResponse,
    TokenResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.modules.authentication.security import (
    clear_refresh_cookie,
    set_refresh_cookie,
)
from app.modules.authentication.service import (
    login_user,
    logout_session,
    refresh_session,
    register_user,
    update_user_profile,
)
from app.shared.schemas import ErrorDetail, ErrorResponse

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["Users"])


@auth_router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_register)],
)
def register(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    """Register a new MeetBuddy account."""
    user = register_user(db=db, payload=payload)
    return RegisterResponse(
        message="Account created successfully.",
        user=UserResponse.model_validate(user),
    )


@auth_router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_login)],
)
def login(
    payload: UserLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Authenticate an existing user.

    Returns a short-lived JWT access token in the JSON body (kept in React memory)
    and stores the long-lived refresh token securely inside an HttpOnly cookie.
    """
    user, access_token, expires_in, raw_refresh_token = login_user(
        db=db, payload=payload
    )
    set_refresh_cookie(response, raw_refresh_token)

    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@auth_router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_protection)],
)
def refresh_tokens(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> Union[TokenResponse, JSONResponse]:
    """
    Exchange a valid HttpOnly refresh cookie for a fresh JWT access token and a
    brand-new rotated refresh cookie.
    """
    raw_refresh_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    try:
        user, access_token, expires_in, new_raw_refresh_token = refresh_session(
            db=db, raw_refresh_token=raw_refresh_token
        )
    except AppException as exc:
        # Build the error JSONResponse directly so the delete-cookie header is guaranteed to be sent
        error_payload = ErrorResponse(
            success=False,
            error=ErrorDetail(
                code=exc.error_code,
                message=exc.message,
                details=exc.details,
            ),
        )
        error_response = JSONResponse(
            status_code=exc.status_code,
            content=error_payload.model_dump(),
        )
        clear_refresh_cookie(error_response)
        return error_response

    set_refresh_cookie(response, new_raw_refresh_token)

    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@auth_router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_protection)],
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke the active refresh session in SQLite and clear the HttpOnly cookie."""
    raw_refresh_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    logout_session(db=db, raw_refresh_token=raw_refresh_token)
    clear_refresh_cookie(response)
    return MessageResponse(message="Logged out successfully.")


@auth_router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def get_me(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    return UserResponse.model_validate(current_user)


@users_router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def get_current_user_profile(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return the profile of the current (or default logged-in) user."""
    return UserResponse.model_validate(current_user)


@users_router.put(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def update_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update editable profile fields (full name) for the currently authenticated user."""
    updated_user = update_user_profile(
        db=db,
        current_user=current_user,
        payload=payload,
    )
    return UserResponse.model_validate(updated_user)
