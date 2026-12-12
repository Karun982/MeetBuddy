"""
Audio & video media preprocessing for MeetBuddy transcription (Phase 4).

Why this module exists (Interview Concept — Media Preprocessing with FFmpeg):
- Phase 3 stores uploaded audio and video recordings safely on disk without
  modifying the user's original file.
- When transcribing a video recording (`.mp4`, `.mov`, `.mkv`, `.webm`), sending
  megabytes of video frames to a speech-to-text API wastes bandwidth and can
  exceed provider size limits (for example, Groq Free Tier's 25 MB cap).
- Using FFmpeg to strip video (`-vn`) and extract a speech-optimized mono 16 kHz
  MP3 track shrinks a large video dramatically while preserving speech clarity.
- When an uploaded audio file is ALREADY in a directly supported format and within
  the provider's size limit, we skip FFmpeg completely to avoid unnecessary work.

Safety guarantees:
- Original uploaded recordings in `backend/storage/meetings/` are NEVER overwritten
  or deleted by this module.
- Temporary extracted files live in a dedicated temp directory with UUID names,
  verified with `is_relative_to()`, and are always deleted in a `finally:` block.
- FFmpeg is invoked using `subprocess.run([...], shell=False)` with fixed argument
  lists (never shell string interpolation).
"""

import logging
import shutil
import subprocess
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

from app.modules.transcription.providers.base import ProviderError
from app.modules.transcription.providers.groq_provider import GROQ_SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}


@dataclass(frozen=True)
class PreparedAudio:
    """Metadata describing the ready-to-transcribe audio file yielded to a provider."""

    audio_path: Path
    is_temporary: bool
    extracted_from_video: bool
    compressed_for_size: bool


def find_ffmpeg_executable(ffmpeg_binary: str = "ffmpeg") -> Optional[str]:
    """Locate the FFmpeg executable on PATH or at an explicit path."""
    candidate = ffmpeg_binary.strip() or "ffmpeg"
    found = shutil.which(candidate)
    if found:
        return found

    explicit = Path(candidate)
    if explicit.is_file():
        return str(explicit)
    return None


def needs_ffmpeg_preprocessing(
    recording_path: Path,
    *,
    provider_name: str,
    file_type: Optional[str] = None,
    max_file_size_bytes: Optional[int] = None,
) -> tuple[bool, bool, bool]:
    """
    Decide whether FFmpeg extraction/compression is required before uploading.

    Returns `(needs_conversion, is_video, exceeds_size_limit)`.
    """
    ext = recording_path.suffix.lower()
    is_video = (file_type or "").lower() == "video" or ext in VIDEO_EXTENSIONS

    file_size = recording_path.stat().st_size
    exceeds_size = (
        max_file_size_bytes is not None and file_size > max_file_size_bytes
    )

    unsupported_by_provider = (
        provider_name.lower() == "groq" and ext not in GROQ_SUPPORTED_EXTENSIONS
    )

    needs_conversion = is_video or exceeds_size or unsupported_by_provider
    return needs_conversion, is_video, exceeds_size


def extract_speech_audio_with_ffmpeg(
    source_path: Path,
    output_path: Path,
    *,
    ffmpeg_binary: str = "ffmpeg",
    timeout_seconds: int = 300,
) -> Path:
    """
    Extract a mono 16 kHz speech-optimized MP3 audio track from `source_path`
    using FFmpeg without touching `source_path`.

    Why 16 kHz mono MP3 at 64 kbps?
    - Human speech sits well within 8 kHz Nyquist bandwidth (16 kHz sample rate).
    - Both Groq Whisper and AssemblyAI internally resample audio to 16 kHz mono.
    - 64 kbps MP3 uses only ~0.48 MB per minute (~28 MB/hour), dramatically
      reducing upload times and helping large recordings fit Groq's 25 MB limit.
    """
    ffmpeg_exe = find_ffmpeg_executable(ffmpeg_binary)
    if not ffmpeg_exe:
        raise ProviderError(
            "FFmpeg is required to extract or convert audio from this recording, "
            "but FFmpeg was not found on the server. Install it with "
            "`brew install ffmpeg` (macOS), `sudo apt install ffmpeg` (Ubuntu), "
            "or `winget install Gyan.FFmpeg` (Windows).",
            error_code="FFMPEG_NOT_INSTALLED",
            retryable=False,
        )

    command = [
        ffmpeg_exe,
        "-y",  # Overwrite the newly generated UUID temp path if needed
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source_path),
        "-vn",  # Strip video streams
        "-ac",
        "1",  # Downmix to mono for speech recognition
        "-ar",
        "16000",  # 16 kHz speech sample rate
        "-b:a",
        "64k",  # Compact speech bitrate
        "-f",
        "mp3",
        str(output_path),
    ]

    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        output_path.unlink(missing_ok=True)
        logger.warning("FFmpeg extraction timed out after %ss.", timeout_seconds)
        raise ProviderError(
            "Audio extraction timed out for this recording. Please retry or use a shorter file.",
            error_code="FFMPEG_TIMEOUT",
            retryable=True,
        )
    except OSError as exc:
        output_path.unlink(missing_ok=True)
        logger.warning("Failed to launch FFmpeg: %s", exc.__class__.__name__)
        raise ProviderError(
            "Could not execute FFmpeg to prepare the meeting audio.",
            error_code="FFMPEG_EXECUTION_ERROR",
            retryable=False,
        )

    if completed.returncode != 0:
        output_path.unlink(missing_ok=True)
        stderr_hint = (completed.stderr or "").strip().splitlines()
        last_line = stderr_hint[-1] if stderr_hint else "Unknown FFmpeg error"
        logger.warning("FFmpeg exited with code %s: %s", completed.returncode, last_line)

        lower_hint = last_line.lower()
        if "does not contain any stream" in lower_hint or "no audio" in lower_hint:
            message = "This video recording does not contain an audio track to transcribe."
        else:
            message = (
                "Could not extract audio from this recording. "
                "The file may be corrupted or use an unsupported codec."
            )

        raise ProviderError(
            message,
            error_code="FFMPEG_EXTRACTION_FAILED",
            retryable=False,
        )

    if not output_path.exists() or output_path.stat().st_size == 0:
        output_path.unlink(missing_ok=True)
        raise ProviderError(
            "Audio extraction produced an empty file. Confirm the recording contains audible speech.",
            error_code="FFMPEG_EMPTY_OUTPUT",
            retryable=False,
        )

    return output_path


@contextmanager
def prepare_audio_for_provider(
    recording_path: Path,
    *,
    provider_name: str,
    file_type: Optional[str] = None,
    max_file_size_bytes: Optional[int] = None,
    temp_dir: Optional[Path] = None,
    ffmpeg_binary: str = "ffmpeg",
    timeout_seconds: int = 300,
) -> Iterator[PreparedAudio]:
    """
    Context manager that prepares a meeting recording for a transcription provider
    and guarantees automatic cleanup of any temporary FFmpeg output file.

    - Leaves original recordings untouched.
    - Passes directly compatible audio files straight through without FFmpeg.
    - Extracts audio from video recordings or compresses oversized files into
      `temp_dir` and deletes ONLY the temporary file on exit.
    """
    if not recording_path.exists() or not recording_path.is_file():
        raise ProviderError(
            "Meeting recording file could not be found on the server.",
            error_code="RECORDING_NOT_FOUND",
            retryable=False,
        )

    if recording_path.stat().st_size == 0:
        raise ProviderError(
            "Meeting recording file is empty (0 bytes) and cannot be transcribed.",
            error_code="EMPTY_RECORDING",
            retryable=False,
        )

    needs_conversion, is_video, exceeds_size = needs_ffmpeg_preprocessing(
        recording_path,
        provider_name=provider_name,
        file_type=file_type,
        max_file_size_bytes=max_file_size_bytes,
    )

    if not needs_conversion:
        yield PreparedAudio(
            audio_path=recording_path,
            is_temporary=False,
            extracted_from_video=False,
            compressed_for_size=False,
        )
        return

    resolved_temp_dir = (temp_dir or recording_path.parent).resolve()
    resolved_temp_dir.mkdir(parents=True, exist_ok=True)

    temp_output = (resolved_temp_dir / f"{uuid.uuid4()}.mp3").resolve()
    if not temp_output.is_relative_to(resolved_temp_dir):
        raise ProviderError(
            "Invalid temporary processing path.",
            error_code="INVALID_TEMP_PATH",
            retryable=False,
        )

    try:
        extract_speech_audio_with_ffmpeg(
            source_path=recording_path,
            output_path=temp_output,
            ffmpeg_binary=ffmpeg_binary,
            timeout_seconds=timeout_seconds,
        )

        if max_file_size_bytes is not None and temp_output.stat().st_size > max_file_size_bytes:
            limit_mb = round(max_file_size_bytes / (1024 * 1024), 1)
            raise ProviderError(
                f"Even after audio extraction and compression, this recording exceeds "
                f"{provider_name.upper()}'s {limit_mb} MB limit. Switch to AssemblyAI for long recordings.",
                error_code="EXTRACTED_AUDIO_TOO_LARGE",
                retryable=False,
            )

        yield PreparedAudio(
            audio_path=temp_output,
            is_temporary=True,
            extracted_from_video=is_video,
            compressed_for_size=exceeds_size,
        )
    finally:
        # Always remove temporary extracted audio; NEVER delete `recording_path`
        temp_output.unlink(missing_ok=True)
