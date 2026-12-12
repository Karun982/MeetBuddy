"""
Pydantic request and response schemas for MeetBuddy transcription (Phase 4).

Why this file exists:
- Validates incoming transcription requests (provider choice, optional language hint).
- Shapes outgoing status and transcript responses cleanly with explicit fields so
  internal file paths (`file_path`, `stored_filename`) and server secrets
  (`GROQ_API_KEY`, `ASSEMBLYAI_API_KEY`) are never exposed in API payloads.
"""

import re
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.modules.transcription.models import TranscriptionProvider

LANGUAGE_CODE_PATTERN = re.compile(r"^[a-z]{2,8}(-[a-z0-9]{2,8})?$")


def _validate_optional_language(value: Optional[str]) -> Optional[str]:
    """Validate and normalize an optional ISO language hint such as `'en'`."""
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if not LANGUAGE_CODE_PATTERN.match(cleaned):
        raise ValueError(
            "Invalid language code. Use a short ISO code such as 'en', 'es', or 'en-us'."
        )
    return cleaned


class StartTranscriptionRequest(BaseModel):
    """Request body for `POST /api/v1/meetings/{meeting_id}/transcribe`."""

    provider: TranscriptionProvider = Field(
        default=TranscriptionProvider.GROQ,
        description="Speech-to-text provider to run ('groq' or 'assemblyai').",
    )
    language: Optional[str] = Field(
        default=None,
        max_length=16,
        description="Optional ISO-639-1 language code hint (e.g., 'en').",
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: Optional[str]) -> Optional[str]:
        return _validate_optional_language(value)


class RetryTranscriptionRequest(BaseModel):
    """
    Request body for `POST /api/v1/meetings/{meeting_id}/transcribe/retry`.

    Both fields are optional: omitting `provider` automatically retries using
    the same provider as the failed attempt, while supplying `provider` lets
    the user switch providers without re-uploading the recording.
    """

    provider: Optional[TranscriptionProvider] = Field(
        default=None,
        description="Optional provider override ('groq' or 'assemblyai').",
    )
    language: Optional[str] = Field(
        default=None,
        max_length=16,
        description="Optional ISO language code override.",
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: Optional[str]) -> Optional[str]:
        return _validate_optional_language(value)


class ImportTranscriptTextRequest(BaseModel):
    """Request body for `POST /api/v1/meetings/{meeting_id}/transcript/paste`."""

    text: str = Field(
        ...,
        min_length=1,
        max_length=2_000_000,
        description="Pasted meeting transcript text (plain text, VTT, or JSON).",
    )
    format: Literal["txt", "vtt", "json"] = Field(
        default="txt",
        description="Format hint for pasted transcript content.",
    )

    @field_validator("text")
    @classmethod
    def validate_text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Transcript text cannot be blank.")
        return value


class ProviderAvailabilityResponse(BaseModel):
    """Safe, non-secret capability and configuration summary for a transcription provider."""

    id: TranscriptionProvider
    label: str
    model: str
    supports_speaker_diarization: bool
    is_configured: bool


class TranscriptionJobAcceptedResponse(BaseModel):
    """Returned with HTTP 202 Accepted when a transcription job is queued."""

    message: str
    meeting_id: str
    transcript_id: str
    provider: str
    model_name: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


class TranscriptionStatusResponse(BaseModel):
    """
    Polling response for `GET /api/v1/meetings/{meeting_id}/transcription-status`.

    Returns `status="none"` when transcription has not been requested for this
    meeting yet, or the live lifecycle state (`pending`, `processing`, `completed`, `failed`).
    """

    meeting_id: str
    transcript_id: Optional[str] = None
    status: Literal["none", "pending", "processing", "completed", "failed"]
    provider: Optional[str] = None
    model_name: Optional[str] = None
    language: Optional[str] = None
    has_speaker_labels: bool = False
    duration: Optional[float] = None
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    available_providers: List[ProviderAvailabilityResponse] = Field(
        default_factory=list
    )


class TranscriptSegmentResponse(BaseModel):
    """Single ordered speech segment or speaker utterance returned in a transcript."""

    id: str
    sequence_number: int
    speaker_label: Optional[str] = None
    text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    confidence: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class TranscriptResponse(BaseModel):
    """
    Canonical transcript payload for `GET /api/v1/meetings/{meeting_id}/transcript`.

    The frontend renders both "With Speaker Labels" and "Without Speaker Labels"
    views directly from `segments` without re-transcribing the recording.
    """

    id: str
    meeting_id: str
    user_id: str
    provider: str
    model_name: Optional[str] = None
    language: Optional[str] = None
    full_text: Optional[str] = None
    status: str
    has_speaker_labels: bool
    duration: Optional[float] = None
    error_message: Optional[str] = None
    segments: List[TranscriptSegmentResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def segment_count(self) -> int:
        return len(self.segments)

    model_config = ConfigDict(from_attributes=True)
