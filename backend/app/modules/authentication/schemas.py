"""
Pydantic request and response schemas for MeetBuddy authentication (Phase 2).

Why this file exists:
- Validates incoming JSON payloads automatically (returning HTTP 422 with clear
  field-level errors when required fields, emails, or passwords are invalid).
- Strictly controls outgoing response fields so `hashed_password` is NEVER
  serialized or leaked in any API response.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    """Request body for `POST /api/v1/auth/register`."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank names."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Store and compare emails in lowercase so `John@Example.com` and `john@example.com` match."""
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        """
        Enforce practical password rules and bcrypt's 72-byte UTF-8 ceiling.

        Rules:
        - At least 8 characters
        - At most 72 UTF-8 bytes (required by bcrypt)
        - Must include at least one letter and at least one number
        """
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be 72 bytes or fewer.")

        has_letter = any(char.isalpha() for char in value)
        has_digit = any(char.isdigit() for char in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must contain at least one letter and one number.")

        return value


class UserLoginRequest(BaseModel):
    """Request body for `POST /api/v1/auth/login`."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    """
    Public user profile returned by authentication and profile endpoints.
    Notice `hashed_password` is intentionally omitted so it can never be exposed.
    """

    id: str
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: datetime
    updated_at: datetime

    # Allows Pydantic to read attributes directly from a SQLAlchemy `User` ORM model
    model_config = ConfigDict(from_attributes=True)


class RegisterResponse(BaseModel):
    """Response body returned after a successful user registration (HTTP 201)."""

    message: str
    user: UserResponse


class TokenResponse(BaseModel):
    """
    Response body returned on successful login and token refresh.
    - `access_token` is held ONLY in frontend React memory (never localStorage).
    - The refresh token is delivered separately in an HttpOnly cookie.
    """

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class MessageResponse(BaseModel):
    """Simple confirmation response returned by logout and status actions."""

    message: str


class UserProfileUpdateRequest(BaseModel):
    """
    Request body for `PUT /api/v1/users/me`.

    Only safe, user-editable profile fields (currently `full_name`) are accepted,
    preventing clients from overwriting `email`, `is_active`, or `id`.
    """

    full_name: str = Field(..., min_length=2, max_length=120)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        return cleaned
