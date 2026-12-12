"""
Common Speech-to-Text (STT) provider interface and standardized result structures
for MeetBuddy (Phase 4).

Why this file exists (Interview Concept — Adapter / Strategy Pattern):
- Groq Whisper and AssemblyAI have completely different HTTP workflows and JSON shapes:
  * Groq returns synchronous `verbose_json` with timestamps in **seconds** and NO speaker labels.
  * AssemblyAI uses an asynchronous upload -> submit -> poll workflow with `utterances`,
    timestamps in **milliseconds**, confidence scores, and optional speaker labels (`"A"`, `"B"`).
- By defining one common interface (`BaseTranscriptionProvider`) and one canonical
  output dataclass (`StandardizedTranscript`), the main transcription service can save
  transcripts, update statuses, and handle errors identically for every provider without
  duplicating business logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


class ProviderError(Exception):
    """
    Structured exception raised by any transcription provider when configuration,
    file limits, network requests, or remote transcription jobs fail.

    The transcription service catches `ProviderError` uniformly so every provider
    records a clear, safe, user-readable `error_message` on the `Transcript` row
    without ever leaking raw API keys or internal stack traces.
    """

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "PROVIDER_ERROR",
        retryable: bool = True,
        http_status: Optional[int] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.retryable = retryable
        self.http_status = http_status


def format_speaker_label(raw_speaker: Optional[str]) -> Optional[str]:
    """
    Normalize a provider's raw speaker identifier (e.g. `"A"` -> `"Speaker A"`).

    Truthfulness guarantee:
    - If a provider does not supply a speaker identifier (`None` or blank),
      returns `None`. We NEVER fabricate speaker names or artificial labels.
    """
    if raw_speaker is None:
        return None
    cleaned = raw_speaker.strip()
    if not cleaned:
        return None
    if cleaned.lower().startswith("speaker "):
        return cleaned
    return f"Speaker {cleaned}"


@dataclass(frozen=True)
class TranscriptionInput:
    """
    Standardized input passed from the transcription service to any provider.

    `audio_file_path` points to a validated local audio file (either the original
    recording or a temporary extracted audio track produced by FFmpeg).
    """

    audio_file_path: Path
    original_filename: Optional[str] = None
    language: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.audio_file_path, Path):
            object.__setattr__(self, "audio_file_path", Path(self.audio_file_path))

        if self.language is not None:
            cleaned_lang = self.language.strip()
            object.__setattr__(self, "language", cleaned_lang or None)


@dataclass
class StandardizedSegment:
    """
    Provider-agnostic representation of a single ordered speech segment or utterance.

    Conventions:
    - `start_time` and `end_time` are always normalized to **seconds** (`float`).
    - `speaker_label` is `None` when the provider does not support diarization.
    - `confidence` is optional and must fall in `[0.0, 1.0]` when present.
    """

    sequence_number: int
    text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    speaker_label: Optional[str] = None
    confidence: Optional[float] = None

    def __post_init__(self) -> None:
        if self.sequence_number < 0:
            raise ValueError("sequence_number must be non-negative.")

        self.text = self.text.strip()
        if not self.text:
            raise ValueError("Segment text cannot be empty.")

        if self.start_time is not None:
            self.start_time = round(float(self.start_time), 3)
            if self.start_time < 0:
                raise ValueError("start_time must be non-negative.")

        if self.end_time is not None:
            self.end_time = round(float(self.end_time), 3)
            if self.end_time < 0:
                raise ValueError("end_time must be non-negative.")

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time < self.start_time
        ):
            # Guard against tiny provider rounding anomalies where end < start
            self.end_time = self.start_time

        if self.speaker_label is not None:
            self.speaker_label = format_speaker_label(self.speaker_label)

        if self.confidence is not None:
            conf = float(self.confidence)
            if conf < 0.0 or conf > 1.0:
                raise ValueError("confidence must be between 0.0 and 1.0.")
            self.confidence = round(conf, 4)


@dataclass
class StandardizedTranscript:
    """
    Canonical transcription result returned by every STT provider.

    Truthfulness guarantee:
    - `has_speaker_labels` is automatically computed from whether at least one
      segment actually carries a real `speaker_label`. Standard Whisper results
      always yield `has_speaker_labels = False`.
    """

    provider: str
    full_text: str
    segments: List[StandardizedSegment] = field(default_factory=list)
    model_name: Optional[str] = None
    language: Optional[str] = None
    duration: Optional[float] = None
    has_speaker_labels: bool = False

    def __post_init__(self) -> None:
        self.provider = self.provider.strip().lower()
        if not self.provider:
            raise ValueError("provider name cannot be empty.")

        self.full_text = self.full_text.strip()

        if self.language is not None:
            cleaned_lang = self.language.strip()
            self.language = cleaned_lang or None

        if self.duration is not None:
            self.duration = round(float(self.duration), 3)
            if self.duration < 0:
                raise ValueError("duration must be non-negative.")

        # Re-index segments sequentially so database ordering is always deterministic
        for idx, segment in enumerate(self.segments):
            segment.sequence_number = idx

        # Only mark speaker labels available if real labels exist on the segments
        self.has_speaker_labels = any(
            segment.speaker_label is not None for segment in self.segments
        )

        # If a provider returned segments without a top-level text summary, derive it cleanly
        if not self.full_text and self.segments:
            self.full_text = " ".join(segment.text for segment in self.segments)


class BaseTranscriptionProvider(ABC):
    """
    Abstract base contract implemented by every MeetBuddy transcription provider
    (Step 4: `GroqWhisperProvider`, Step 5: `AssemblyAIProvider`).
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Stable lowercase provider identifier (e.g., `'groq'`, `'assemblyai'`)."""

    @property
    @abstractmethod
    def supports_speaker_diarization(self) -> bool:
        """Whether this provider genuinely supports speaker diarization."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when required API credentials are configured in backend env."""

    def validate_configuration(self) -> None:
        """Raise a clear non-retryable `ProviderError` if credentials are missing."""
        if not self.is_configured():
            raise ProviderError(
                f"{self.provider_name.upper()} transcription is not configured. "
                f"Add the required API key to backend/.env and restart the server.",
                error_code="PROVIDER_NOT_CONFIGURED",
                retryable=False,
            )

    @abstractmethod
    def transcribe(self, request: TranscriptionInput) -> StandardizedTranscript:
        """
        Execute speech-to-text transcription on `request.audio_file_path`
        and return a validated `StandardizedTranscript`.
        """
