"""
Groq Whisper Speech-to-Text provider for MeetBuddy (Phase 4).

Official API Reference (verified against https://console.groq.com/docs/speech-to-text):
- Endpoint: `POST https://api.groq.com/openai/v1/audio/transcriptions`
- Authentication: `Authorization: Bearer <GROQ_API_KEY>`
- Supported Models: `whisper-large-v3-turbo` (fast default) or `whisper-large-v3`
- Direct-upload formats: `.flac`, `.mp3`, `.mp4`, `.mpeg`, `.mpga`, `.m4a`,
  `.ogg`, `.wav`, `.webm`
- File size limit: 25 MB on Groq Free Tier (100 MB on Dev Tier)
- Response format: `verbose_json` with `timestamp_granularities[]="segment"`
  returns segment-level `start` and `end` offsets in seconds.

Important Limitation (Truthfulness Rule):
- Standard Groq Whisper does NOT perform speaker diarization.
- Every segment returned by this provider leaves `speaker_label = None` and
  `has_speaker_labels = False`. We never fabricate speaker labels.
"""

import logging
import mimetypes
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.modules.transcription.providers.base import (
    BaseTranscriptionProvider,
    ProviderError,
    StandardizedSegment,
    StandardizedTranscript,
    TranscriptionInput,
)

logger = logging.getLogger(__name__)

GROQ_TRANSCRIPTION_ENDPOINT = "https://api.groq.com/openai/v1/audio/transcriptions"

# Formats accepted directly by Groq's audio transcription endpoint
GROQ_SUPPORTED_EXTENSIONS = {
    ".flac",
    ".mp3",
    ".mp4",
    ".mpeg",
    ".mpga",
    ".m4a",
    ".ogg",
    ".wav",
    ".webm",
}


def _extract_groq_error_message(response: httpx.Response) -> Optional[str]:
    """Safely extract a human-readable error message from a Groq JSON error response."""
    try:
        data = response.json()
    except ValueError:
        return None

    if isinstance(data, dict):
        error_obj = data.get("error")
        if isinstance(error_obj, dict) and isinstance(error_obj.get("message"), str):
            return error_obj["message"].strip()
        if isinstance(error_obj, str):
            return error_obj.strip()
    return None


def parse_groq_verbose_json(
    payload: Dict[str, Any],
    *,
    model_name: str,
) -> StandardizedTranscript:
    """
    Convert Groq's `verbose_json` API response into MeetBuddy's canonical
    `StandardizedTranscript`.

    Why this parser is a standalone function:
    - Makes response mapping crystal-clear to read and verify in unit tests
      without mocking an HTTP socket.
    - Guarantees `speaker_label=None` and `has_speaker_labels=False` because
      standard Whisper transcription does not identify speakers.
    """
    raw_text = str(payload.get("text") or "").strip()
    raw_language = payload.get("language")
    language = str(raw_language).strip() if raw_language else None

    raw_duration = payload.get("duration")
    duration: Optional[float] = None
    if raw_duration is not None:
        try:
            parsed_duration = float(raw_duration)
            if parsed_duration >= 0:
                duration = parsed_duration
        except (TypeError, ValueError):
            duration = None

    segments: List[StandardizedSegment] = []
    raw_segments = payload.get("segments")
    if isinstance(raw_segments, list):
        for raw_seg in raw_segments:
            if not isinstance(raw_seg, dict):
                continue
            seg_text = str(raw_seg.get("text") or "").strip()
            if not seg_text:
                continue

            start_val = raw_seg.get("start")
            end_val = raw_seg.get("end")
            start_time = float(start_val) if start_val is not None else None
            end_time = float(end_val) if end_val is not None else None

            if start_time is not None and start_time < 0:
                start_time = 0.0
            if end_time is not None and end_time < 0:
                end_time = 0.0

            segments.append(
                StandardizedSegment(
                    sequence_number=len(segments),
                    text=seg_text,
                    start_time=start_time,
                    end_time=end_time,
                    speaker_label=None,  # Whisper does not perform speaker diarization
                    confidence=None,
                )
            )

    # Some very short clips return `text` without a `segments` array; keep one segment
    if not segments and raw_text:
        segments.append(
            StandardizedSegment(
                sequence_number=0,
                text=raw_text,
                start_time=0.0,
                end_time=duration,
                speaker_label=None,
                confidence=None,
            )
        )

    return StandardizedTranscript(
        provider="groq",
        model_name=model_name,
        full_text=raw_text,
        segments=segments,
        language=language,
        duration=duration,
        has_speaker_labels=False,
    )


class GroqWhisperProvider(BaseTranscriptionProvider):
    """
    Calls Groq's OpenAI-compatible Whisper endpoint using `httpx`.
    API key is read strictly from backend settings and never logged.
    """

    def __init__(
        self,
        api_key: Optional[str],
        model: str = "whisper-large-v3-turbo",
        max_file_size_mb: int = 25,
        timeout_seconds: int = 180,
        endpoint: str = GROQ_TRANSCRIPTION_ENDPOINT,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._model = model.strip() or "whisper-large-v3-turbo"
        self._max_file_size_mb = max_file_size_mb
        self._timeout_seconds = timeout_seconds
        self._endpoint = endpoint

    @property
    def provider_name(self) -> str:
        return "groq"

    @property
    def supports_speaker_diarization(self) -> bool:
        return False

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def max_file_size_bytes(self) -> int:
        return self._max_file_size_mb * 1024 * 1024

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _validate_audio_file(self, audio_path: Path) -> int:
        """Verify recording existence, extension compatibility, and Groq file-size limits."""
        if not audio_path.exists() or not audio_path.is_file():
            raise ProviderError(
                "Meeting recording file could not be found on the server.",
                error_code="RECORDING_NOT_FOUND",
                retryable=False,
            )

        file_size = audio_path.stat().st_size
        if file_size == 0:
            raise ProviderError(
                "Meeting recording file is empty (0 bytes) and cannot be transcribed.",
                error_code="EMPTY_RECORDING",
                retryable=False,
            )

        ext = audio_path.suffix.lower()
        if ext not in GROQ_SUPPORTED_EXTENSIONS:
            supported_list = ", ".join(sorted(GROQ_SUPPORTED_EXTENSIONS))
            raise ProviderError(
                f"Groq Whisper does not directly accept '{ext or 'unknown'}' files. "
                f"Supported formats: {supported_list}.",
                error_code="UNSUPPORTED_AUDIO_FORMAT",
                retryable=False,
            )

        if file_size > self.max_file_size_bytes:
            size_mb = round(file_size / (1024 * 1024), 2)
            raise ProviderError(
                f"Audio file ({size_mb} MB) exceeds Groq's {self._max_file_size_mb} MB upload limit. "
                f"Try compressing the recording or switching to AssemblyAI for large files.",
                error_code="GROQ_FILE_TOO_LARGE",
                retryable=False,
            )

        return file_size

    def transcribe(self, request: TranscriptionInput) -> StandardizedTranscript:
        """Upload the local audio file to Groq Whisper and normalize the response."""
        self.validate_configuration()
        audio_path = request.audio_file_path
        self._validate_audio_file(audio_path)

        upload_name = audio_path.name
        mime_type = mimetypes.guess_type(upload_name)[0] or "application/octet-stream"

        form_fields: Dict[str, Any] = {
            "model": self._model,
            "response_format": "verbose_json",
            "timestamp_granularities[]": "segment",
        }
        if request.language:
            form_fields["language"] = request.language

        headers = {"Authorization": f"Bearer {self._api_key}"}

        try:
            with audio_path.open("rb") as audio_handle:
                files = {"file": (upload_name, audio_handle, mime_type)}
                with httpx.Client(timeout=self._timeout_seconds) as client:
                    response = client.post(
                        self._endpoint,
                        headers=headers,
                        data=form_fields,
                        files=files,
                    )
        except httpx.TimeoutException:
            logger.warning("Groq Whisper request timed out after %ss.", self._timeout_seconds)
            raise ProviderError(
                "Groq transcription timed out before completing. Please retry.",
                error_code="GROQ_TIMEOUT",
                retryable=True,
            )
        except httpx.RequestError as exc:
            # Never log headers/request objects that could include Authorization tokens
            logger.warning("Network error communicating with Groq API: %s", exc.__class__.__name__)
            raise ProviderError(
                "Could not reach the Groq transcription API. Check your internet connection and retry.",
                error_code="GROQ_NETWORK_ERROR",
                retryable=True,
            )

        if response.status_code in (401, 403):
            raise ProviderError(
                "Groq API authentication failed. Check that GROQ_API_KEY in backend/.env is valid.",
                error_code="GROQ_AUTH_FAILED",
                retryable=False,
                http_status=response.status_code,
            )

        if response.status_code == 413:
            raise ProviderError(
                f"Recording exceeds Groq's maximum file size limit ({self._max_file_size_mb} MB). "
                "Try using AssemblyAI for large recordings.",
                error_code="GROQ_FILE_TOO_LARGE",
                retryable=False,
                http_status=413,
            )

        if response.status_code == 429:
            raise ProviderError(
                "Groq transcription rate limit reached. Wait a moment and retry.",
                error_code="GROQ_RATE_LIMITED",
                retryable=True,
                http_status=429,
            )

        if response.status_code >= 500:
            raise ProviderError(
                "Groq transcription service encountered a temporary server error. Please retry.",
                error_code="GROQ_SERVER_ERROR",
                retryable=True,
                http_status=response.status_code,
            )

        if not response.is_success:
            detail = _extract_groq_error_message(response)
            raise ProviderError(
                detail or f"Groq transcription request failed with HTTP {response.status_code}.",
                error_code="GROQ_REQUEST_FAILED",
                retryable=False,
                http_status=response.status_code,
            )

        try:
            payload = response.json()
        except ValueError:
            raise ProviderError(
                "Groq returned an unreadable response payload.",
                error_code="GROQ_INVALID_RESPONSE",
                retryable=True,
            )

        if not isinstance(payload, dict):
            raise ProviderError(
                "Groq returned an unexpected response structure.",
                error_code="GROQ_INVALID_RESPONSE",
                retryable=True,
            )

        return parse_groq_verbose_json(payload, model_name=self._model)
