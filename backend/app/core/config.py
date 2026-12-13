"""
Centralized application configuration for MeetBuddy.

Why this file exists:
- Loads all configuration from environment variables and `backend/.env` in one place.
- Validates setting types on startup using Pydantic Settings.
- Manages JWT signing keys and HTTP-only refresh cookie settings securely without
  hardcoding literal secrets in source code.
"""

import json
import secrets
from pathlib import Path
from typing import Annotated, Any, List, Literal, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Resolve `backend/.env` relative to this file so settings load reliably
# regardless of which working directory starts Python or Alembic.
BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_ROOT / ".env"

# Ephemeral fallback signing key generated in memory if JWT_SECRET_KEY is not set.
# Never hardcode a literal secret string in source code or `.env.example`.
_EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(32)


class Settings(BaseSettings):
    """Stores all backend configuration values loaded from environment variables."""

    # Basic application metadata
    APP_NAME: str = "MeetBuddy"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    SEED_DEMO_DATA: bool = False
    LOG_LEVEL: str = "INFO"

    # API versioning prefix so future breaking changes can live under /api/v2
    API_V1_PREFIX: str = "/api/v1"

    # Centralized database connection string (SQLite for local development)
    DATABASE_URL: str = "sqlite:///./meetbuddy.db"

    # Frontend origins allowed to call this backend from the browser (CORS).
    # `NoDecode` tells pydantic-settings not to force `json.loads()` on `.env`
    # strings so comma-separated origins (e.g. `http://localhost:3000,http://127.0.0.1:3000`)
    # work cleanly alongside JSON lists.
    CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # -------------------------------------------------------------------------
    # Phase 2 Authentication Settings (JWT Access Token + Refresh Cookie)
    # -------------------------------------------------------------------------
    # Set a strong random value in `backend/.env` for persistent signing across restarts.
    JWT_SECRET_KEY: str = Field(default="")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # HTTP-only cookie configuration for the refresh token
    REFRESH_COOKIE_NAME: str = "meetbuddy_refresh_token"
    REFRESH_COOKIE_PATH: str = "/api/v1/auth"
    COOKIE_SECURE: bool = False  # Set to True in production over HTTPS
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # -------------------------------------------------------------------------
    # Phase 3 File Upload & Local Storage Settings
    # -------------------------------------------------------------------------
    # Stored relative to `backend/` unless an absolute path is supplied
    MEETINGS_STORAGE_DIR: str = "storage/meetings"
    MAX_UPLOAD_SIZE_MB: int = 100

    # -------------------------------------------------------------------------
    # Phase 4 Transcription Engine Settings (Groq Whisper & AssemblyAI)
    # -------------------------------------------------------------------------
    GROQ_API_KEY: Optional[str] = None
    GROQ_WHISPER_MODEL: str = "whisper-large-v3-turbo"
    GROQ_MAX_FILE_SIZE_MB: int = 25
    GROQ_TIMEOUT_SECONDS: int = 180

    ASSEMBLYAI_API_KEY: Optional[str] = None
    ASSEMBLYAI_SPEECH_MODEL: str = "universal-2"
    ASSEMBLYAI_POLL_INTERVAL_SECONDS: float = 3.0
    ASSEMBLYAI_TIMEOUT_SECONDS: int = 600
    ASSEMBLYAI_MAX_FILE_SIZE_MB: int = 2000

    # FFmpeg media preprocessing settings (audio extraction & temporary workspace)
    TRANSCRIPTION_TEMP_DIR: str = "storage/tmp"
    FFMPEG_BINARY: str = "ffmpeg"
    FFMPEG_TIMEOUT_SECONDS: int = 300

    # -------------------------------------------------------------------------
    # Phase 5 AI Summarization Settings (Google Gemini 3.5 Flash-Lite)
    # -------------------------------------------------------------------------
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT_SECONDS: int = 60
    GEMINI_MAX_RETRIES: int = 2

    # -------------------------------------------------------------------------
    # Attendee Live Meeting Bot Settings (app.attendee.dev or self-hosted)
    # -------------------------------------------------------------------------
    ATTENDEE_API_URL: str = "https://app.attendee.dev"
    ATTENDEE_API_KEY: Optional[str] = None
    ATTENDEE_TIMEOUT_SECONDS: int = 30

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def resolve_sqlite_database_url(cls, value: str) -> str:
        """
        Resolve relative SQLite paths against `BACKEND_ROOT` and ensure the
        parent directory exists (e.g., `/var/data` on a Render persistent disk).
        """
        cleaned = value.strip()
        if not cleaned.startswith("sqlite:///"):
            return cleaned
        raw_path = cleaned[len("sqlite:///"):]
        if not raw_path or raw_path == ":memory:" or raw_path.startswith("file:"):
            return cleaned
        db_path = Path(raw_path)
        if not db_path.is_absolute():
            db_path = (BACKEND_ROOT / db_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"

    @field_validator("JWT_SECRET_KEY", mode="after")
    @classmethod
    def ensure_jwt_secret(cls, value: str) -> str:
        """Use an in-memory random fallback in dev if JWT_SECRET_KEY is blank."""
        cleaned = value.strip()
        if cleaned:
            return cleaned
        return _EPHEMERAL_DEV_JWT_SECRET

    @property
    def has_explicit_jwt_secret(self) -> bool:
        """True when a persistent JWT signing key was explicitly configured."""
        return self.JWT_SECRET_KEY != _EPHEMERAL_DEV_JWT_SECRET

    @model_validator(mode="after")
    def configure_production_cookie_defaults(self) -> "Settings":
        """
        Ensure cross-origin Vercel <-> Render refresh cookies work in production.

        Browsers block `SameSite=Lax` cookies on cross-site `credentials: include`
        calls, so non-development deployments default to `SameSite=None; Secure`.
        """
        if self.ENVIRONMENT.lower() != "development":
            if self.ENVIRONMENT.lower() == "production":
                self.DEBUG = False
            if not self.COOKIE_SECURE and self.COOKIE_SAMESITE == "lax":
                self.COOKIE_SECURE = True
                self.COOKIE_SAMESITE = "none"
        if self.COOKIE_SAMESITE == "none" and not self.COOKIE_SECURE:
            self.COOKIE_SECURE = True
        return self

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> List[str]:
        """Allow CORS_ORIGINS in `.env` to be either comma-separated text or a JSON list."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return ["http://localhost:3000", "http://127.0.0.1:3000"]
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def meetings_storage_path(self) -> Path:
        """Resolve the absolute local storage root directory for uploaded recordings."""
        configured = Path(self.MEETINGS_STORAGE_DIR)
        if configured.is_absolute():
            return configured
        return (BACKEND_ROOT / configured).resolve()

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum permitted upload size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def transcription_temp_path(self) -> Path:
        """Resolve the local temporary directory used for FFmpeg audio extraction."""
        configured = Path(self.TRANSCRIPTION_TEMP_DIR)
        if configured.is_absolute():
            return configured
        return (BACKEND_ROOT / configured).resolve()

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


# Single shared settings instance imported across the application
settings = Settings()
