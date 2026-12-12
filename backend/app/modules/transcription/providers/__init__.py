"""
Speech-to-text provider package for MeetBuddy (Phase 4).

Exports the common provider contract (`BaseTranscriptionProvider`), standardized
data transfer structures (`TranscriptionInput`, `StandardizedSegment`,
`StandardizedTranscript`), and shared `ProviderError` exception so the
transcription service stays completely decoupled from provider-specific JSON formats.
"""

from app.modules.transcription.providers.assemblyai_provider import AssemblyAIProvider
from app.modules.transcription.providers.base import (
    BaseTranscriptionProvider,
    ProviderError,
    StandardizedSegment,
    StandardizedTranscript,
    TranscriptionInput,
    format_speaker_label,
)
from app.modules.transcription.providers.groq_provider import GroqWhisperProvider

__all__ = [
    "AssemblyAIProvider",
    "BaseTranscriptionProvider",
    "GroqWhisperProvider",
    "ProviderError",
    "StandardizedSegment",
    "StandardizedTranscript",
    "TranscriptionInput",
    "format_speaker_label",
]
