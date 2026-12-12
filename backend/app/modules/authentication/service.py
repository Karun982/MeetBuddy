"""
Business logic for MeetBuddy authentication (Phase 2).

Why keep logic in `service.py` instead of directly inside `router.py`?
- `router.py` handles HTTP concerns (paths, status codes, cookies).
- `service.py` handles database operations and domain rules (duplicate checks,
  bcrypt password verification, refresh-token rotation, session revocation).
"""

from datetime import datetime, timezone
from typing import Optional, Tuple

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.authentication.models import User, UserSession, utc_now
from app.modules.authentication.schemas import (
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
)
from app.modules.authentication.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

logger = get_logger(__name__)


def _ensure_utc(dt: datetime) -> datetime:
    """
    Ensure a datetime loaded from SQLite is timezone-aware UTC.

    SQLite stores timestamps without timezone offsets; normalizing to UTC
    avoids naive-vs-aware comparison errors when checking `expires_at`.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _issue_session_and_tokens(db: Session, user: User) -> Tuple[User, str, int, str]:
    """
    Create a new hashed `UserSession` row in SQLite and mint a short-lived JWT.

    Returns:
        (user, access_token, expires_in_seconds, raw_refresh_token)
    """
    raw_refresh_token, token_hash, expires_at = generate_refresh_token()

    session_row = UserSession(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(session_row)
    db.commit()

    access_token, expires_in = create_access_token(user.id)
    return user, access_token, expires_in, raw_refresh_token


def register_user(db: Session, payload: UserRegisterRequest) -> User:
    """Create a new MeetBuddy user account with a bcrypt-hashed password."""
    existing_user = db.query(User).filter(User.email == payload.email).first()
    if existing_user is not None:
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            error_code="EMAIL_ALREADY_REGISTERED",
            message="An account with this email address already exists.",
        )

    new_user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        is_active=True,
    )

    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            error_code="EMAIL_ALREADY_REGISTERED",
            message="An account with this email address already exists.",
        )

    db.refresh(new_user)
    logger.info("Registered new MeetBuddy user account: %s", new_user.id)
    return new_user


def login_user(
    db: Session, payload: UserLoginRequest
) -> Tuple[User, str, int, str]:
    """
    Authenticate an existing user by email and password and open a new session.

    Security Note:
    - Returns the exact same generic error whether the email does not exist
      or the password is incorrect, preventing account enumeration attacks.
    """
    user = db.query(User).filter(User.email == payload.email).first()

    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    if not user.is_active:
        raise AppException(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="ACCOUNT_INACTIVE",
            message="This user account is inactive.",
        )

    logger.info("User logged in: %s", user.id)
    return _issue_session_and_tokens(db=db, user=user)


def refresh_session(
    db: Session, raw_refresh_token: Optional[str]
) -> Tuple[User, str, int, str]:
    """
    Validate an incoming refresh cookie, revoke the old session row, and issue
    a brand-new rotated refresh token + fresh 15-minute JWT access token.

    Why rotate refresh tokens?
    - Each refresh token can only be used once. If an old token is ever replayed,
      the backend immediately rejects it because `revoked_at` is already set.
    """
    if not raw_refresh_token:
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="REFRESH_TOKEN_MISSING",
            message="No active refresh session was found. Please log in.",
        )

    token_hash = hash_refresh_token(raw_refresh_token)
    existing_session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == token_hash)
        .first()
    )

    if existing_session is None:
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_REFRESH_SESSION",
            message="Invalid refresh session. Please log in again.",
        )

    now = utc_now()

    if existing_session.revoked_at is not None:
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="SESSION_REVOKED",
            message="This session has already been revoked. Please log in again.",
        )

    if _ensure_utc(existing_session.expires_at) <= now:
        existing_session.revoked_at = now
        db.commit()
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="SESSION_EXPIRED",
            message="Your session has expired. Please log in again.",
        )

    user = db.query(User).filter(User.id == existing_session.user_id).first()
    if user is None or not user.is_active:
        existing_session.revoked_at = now
        db.commit()
        raise AppException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="ACCOUNT_UNAVAILABLE",
            message="This user account is no longer active.",
        )

    # Rotate: mark the old refresh session as revoked and create a brand-new session atomically
    existing_session.revoked_at = now
    existing_session.last_used_at = now

    new_raw_token, new_token_hash, new_expires_at = generate_refresh_token()
    new_session = UserSession(
        user_id=user.id,
        token_hash=new_token_hash,
        expires_at=new_expires_at,
    )
    db.add(new_session)
    db.commit()

    access_token, expires_in = create_access_token(user.id)
    logger.info("Rotated refresh session for user: %s", user.id)
    return user, access_token, expires_in, new_raw_token


def logout_session(db: Session, raw_refresh_token: Optional[str]) -> None:
    """
    Revoke the active refresh session in SQLite so the token cannot be reused.
    Safe to call even if the cookie is already missing or expired.
    """
    if not raw_refresh_token:
        return

    token_hash = hash_refresh_token(raw_refresh_token)
    existing_session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == token_hash)
        .first()
    )

    if existing_session is not None and existing_session.revoked_at is None:
        now = utc_now()
        existing_session.revoked_at = now
        existing_session.last_used_at = now
        db.commit()
        logger.info("Revoked session for user: %s", existing_session.user_id)


def update_user_profile(
    db: Session,
    current_user: User,
    payload: UserProfileUpdateRequest,
) -> User:
    """
    Update editable profile fields for the currently authenticated user.

    Because `current_user` comes strictly from the verified JWT dependency,
    a user can never modify another user's account.
    """
    current_user.full_name = payload.full_name
    current_user.updated_at = utc_now()
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    logger.info("Updated profile for user: %s", current_user.id)
    return current_user
