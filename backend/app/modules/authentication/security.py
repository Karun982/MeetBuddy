"""
Core cryptographic and authentication helpers for MeetBuddy (Phase 2).

Responsibilities:
1. Password hashing and verification using bcrypt (`bcrypt`).
2. Short-lived JWT access token creation and verification (`PyJWT`).
3. Cryptographically random refresh token generation and SHA-256 hashing.
4. Setting and clearing the HTTP-only refresh token cookie on FastAPI responses.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple

import bcrypt
import jwt
from fastapi import Response

from app.core.config import settings

# Cost factor of 12 gives strong brute-force resistance while staying fast for normal logins
BCRYPT_ROUNDS = 12


# -----------------------------------------------------------------------------
# 1. Password Hashing & Verification (bcrypt)
# -----------------------------------------------------------------------------


def hash_password(plain_password: str) -> str:
    """
    Hash a plaintext password using bcrypt with a unique random salt.

    Why bcrypt?
    - It is an industry-standard, intentionally slow one-way hashing algorithm.
    - `bcrypt.gensalt(rounds=12)` generates a unique random salt per password, so
      identical passwords always produce different hashes (blocking rainbow tables).
    """
    password_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)
    return hashed_bytes.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plaintext login password against the stored bcrypt hash.

    `bcrypt.checkpw` extracts the original salt embedded inside `hashed_password`,
    hashes `plain_password` with it, and compares both hashes in constant time.
    """
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


# -----------------------------------------------------------------------------
# 2. Short-Lived JWT Access Tokens
# -----------------------------------------------------------------------------


def create_access_token(user_id: str) -> Tuple[str, int]:
    """
    Create a signed, short-lived JWT access token for an authenticated user.

    Returns:
        (encoded_jwt_token, expires_in_seconds)
    """
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now + expires_delta

    payload: Dict[str, Any] = {
        "sub": user_id,          # Subject: identifies which user owns this token
        "type": "access",        # Explicitly distinguish access tokens from other tokens
        "iat": now,              # Issued-at timestamp
        "exp": expires_at,       # Expiration timestamp checked automatically by PyJWT
    }

    encoded_token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_token, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Verify the JWT signature and expiration, then return its decoded payload.

    Raises `jwt.PyJWTError` (or ValueError) if the token is invalid, tampered,
    expired, or not an access token.
    """
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )

    if payload.get("type") != "access" or not payload.get("sub"):
        raise ValueError("Token is not a valid MeetBuddy access token.")

    return payload


# -----------------------------------------------------------------------------
# 3. Opaque Refresh Tokens & SHA-256 Hashing
# -----------------------------------------------------------------------------


def generate_refresh_token() -> Tuple[str, str, datetime]:
    """
    Generate a high-entropy opaque refresh token, its SHA-256 hash, and its expiry.

    Why we hash the refresh token before storing it in SQLite:
    - The raw token is sent ONLY to the browser inside an HttpOnly cookie.
    - SQLite stores ONLY `token_hash` so leaked database rows cannot be replayed.
    """
    raw_token = secrets.token_urlsafe(48)
    token_hash = hash_refresh_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    return raw_token, token_hash, expires_at


def hash_refresh_token(raw_token: str) -> str:
    """Compute a deterministic 64-character SHA-256 hex digest for a refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


# -----------------------------------------------------------------------------
# 4. HTTP-Only Refresh Cookie Helpers
# -----------------------------------------------------------------------------


def set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    """Attach the refresh token as an HttpOnly cookie scoped to `/api/v1/auth`."""
    max_age_seconds = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        max_age=max_age_seconds,
        httponly=True,                       # Blocks JavaScript (`document.cookie`) access
        secure=settings.COOKIE_SECURE,       # True over HTTPS in production
        samesite=settings.COOKIE_SAMESITE,   # Helps prevent cross-site cookie abuse
        path=settings.REFRESH_COOKIE_PATH,   # Cookie sent ONLY to `/api/v1/auth/*` routes
    )


def clear_refresh_cookie(response: Response) -> None:
    """Remove the refresh token cookie from the browser on logout."""
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )
