"""
AssemblyAI Speech-to-Text & Speaker Diarization provider for MeetBuddy (Phase 4).

Official REST API Workflow (verified against https://www.assemblyai.com/docs/):
1. Upload local audio bytes (`POST https://api.assemblyai.com/v2/upload`)
   -> streams binary chunks and returns a temporary `upload_url`.
2. Submit transcription job (`POST https://api.assemblyai.com/v2/transcript`)
   -> enables `speaker_labels: true` and `speech_models: ["universal-2"]`
   -> returns `{ "id": "...", "status": "queued" }`.
3. Poll job status (`GET https://api.assemblyai.com/v2/transcript/{id}`)
   -> waits until `status` becomes `"completed"` or `"error"`.

Key Normalization Notes (Interview Ready):
- AssemblyAI returns `utterances[].start` and `end` in **milliseconds**, while
  Groq returns seconds. We divide by `1000.0` so `transcript_segments` always
  stores consistent **seconds** regardless of provider.
- AssemblyAI returns generic speaker labels (`"A"`, `"B"`, ...). We normalize
  these to `"Speaker A"`, `"Speaker B"`, etc. Speaker diarization separates
  distinct voices—it does NOT identify real people, so we never invent names.
"""

import logging
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

import httpx

from app.modules.transcription.providers.base import (
    BaseTranscriptionProvider,
    ProviderError,
    StandardizedSegment,
    StandardizedTranscript,
    TranscriptionInput,
    format_speaker_label,
)

logger = logging.getLogger(__name__)

ASSEMBLYAI_BASE_URL = "https://api.assemblyai.com/v2"
UPLOAD_STREAM_CHUNK_BYTES = 1024 * 1024  # 1 MB streaming chunks


def _iter_file_chunks(file_path: Path) -> Iterator[bytes]:
    """Yield binary chunks from disk so large uploads never exhaust server RAM."""
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(UPLOAD_STREAM_CHUNK_BYTES)
            if not chunk:
                break
            yield chunk


def _extract_assemblyai_error(response: httpx.Response) -> Optional[str]:
    """Safely extract an error description from an AssemblyAI JSON response."""
    try:
        payload = response.json()
    except ValueError:
        return None

    if isinstance(payload, dict) and isinstance(payload.get("error"), str):
        return payload["error"].strip()
    return None


def _ms_to_seconds(raw_ms: Any) -> Optional[float]:
    """Convert an AssemblyAI millisecond timestamp into non-negative seconds."""
    if raw_ms is None:
        return None
    try:
        seconds = float(raw_ms) / 1000.0
    except (TypeError, ValueError):
        return None
    return max(0.0, seconds)


def _parse_confidence(raw_conf: Any) -> Optional[float]:
    """Extract a valid [0.0, 1.0] confidence score when provided by AssemblyAI."""
    if raw_conf is None:
        return None
    try:
        val = float(raw_conf)
    except (TypeError, ValueError):
        return None
    if 0.0 <= val <= 1.0:
        return val
    return None


def parse_assemblyai_transcript(
    payload: Dict[str, Any],
    *,
    model_name: str,
) -> StandardizedTranscript:
    """
    Convert a completed AssemblyAI `/v2/transcript/{id}` JSON payload into
    MeetBuddy's canonical `StandardizedTranscript`.

    - Uses `utterances` (each carrying `speaker`, `text`, `start` ms, `end` ms,
      `confidence`) when speaker diarization returns segments.
    - If `utterances` is empty/missing (for example, a single very brief clip),
      falls back to the top-level `text` with `speaker_label=None` so we NEVER
      fabricate fake speaker labels.
    """
    full_text = str(payload.get("text") or "").strip()
    raw_language = payload.get("language_code")
    language = str(raw_language).strip() if raw_language else None

    duration: Optional[float] = None
    raw_duration = payload.get("audio_duration")
    if raw_duration is not None:
        try:
            parsed_duration = float(raw_duration)
            if parsed_duration >= 0:
                duration = parsed_duration
        except (TypeError, ValueError):
            duration = None

    segments: List[StandardizedSegment] = []
    raw_utterances = payload.get("utterances")

    if isinstance(raw_utterances, list):
        for utt in raw_utterances:
            if not isinstance(utt, dict):
                continue
            utt_text = str(utt.get("text") or "").strip()
            if not utt_text:
                continue

            segments.append(
                StandardizedSegment(
                    sequence_number=len(segments),
                    text=utt_text,
                    start_time=_ms_to_seconds(utt.get("start")),
                    end_time=_ms_to_seconds(utt.get("end")),
                    speaker_label=format_speaker_label(
                        str(utt["speaker"]) if utt.get("speaker") is not None else None
                    ),
                    confidence=_parse_confidence(utt.get("confidence")),
                )
            )

    # Honest fallback when AssemblyAI completes with text but no utterances array
    if not segments and full_text:
        segments.append(
            StandardizedSegment(
                sequence_number=0,
                text=full_text,
                start_time=0.0,
                end_time=duration,
                speaker_label=None,
                confidence=_parse_confidence(payload.get("confidence")),
            )
        )

    return StandardizedTranscript(
        provider="assemblyai",
        model_name=model_name,
        full_text=full_text,
        segments=segments,
        language=language,
        duration=duration,
    )


class AssemblyAIProvider(BaseTranscriptionProvider):
    """
    Calls AssemblyAI's asynchronous REST API with speaker diarization enabled.
    Reads `ASSEMBLYAI_API_KEY` from backend settings and never logs credentials.
    """

    def __init__(
        self,
        api_key: Optional[str],
        speech_model: str = "universal-2",
        poll_interval_seconds: float = 3.0,
        timeout_seconds: int = 600,
        max_file_size_mb: int = 2000,
        base_url: str = ASSEMBLYAI_BASE_URL,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._speech_model = speech_model.strip() or "universal-2"
        self._poll_interval_seconds = max(0.1, float(poll_interval_seconds))
        self._timeout_seconds = max(10, int(timeout_seconds))
        self._max_file_size_mb = max_file_size_mb
        self._base_url = base_url.rstrip("/")
        self._sleep_fn = sleep_fn

    @property
    def provider_name(self) -> str:
        return "assemblyai"

    @property
    def supports_speaker_diarization(self) -> bool:
        return True

    @property
    def model_name(self) -> str:
        return self._speech_model

    @property
    def max_file_size_bytes(self) -> int:
        return self._max_file_size_mb * 1024 * 1024

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _validate_audio_file(self, audio_path: Path) -> int:
        """Verify recording existence, non-empty size, and AssemblyAI upload cap."""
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

        if file_size > self.max_file_size_bytes:
            raise ProviderError(
                f"Recording exceeds AssemblyAI's local upload limit ({self._max_file_size_mb} MB).",
                error_code="ASSEMBLYAI_FILE_TOO_LARGE",
                retryable=False,
            )

        return file_size

    def _raise_for_http_error(self, response: httpx.Response, stage: str) -> None:
        """Translate AssemblyAI HTTP failure codes into clear `ProviderError`s."""
        if response.status_code in (401, 403):
            raise ProviderError(
                "AssemblyAI authentication failed. Check that ASSEMBLYAI_API_KEY in backend/.env is valid.",
                error_code="ASSEMBLYAI_AUTH_FAILED",
                retryable=False,
                http_status=response.status_code,
            )
        if response.status_code == 413:
            raise ProviderError(
                "Recording exceeds AssemblyAI's maximum upload size limit.",
                error_code="ASSEMBLYAI_FILE_TOO_LARGE",
                retryable=False,
                http_status=413,
            )
        if response.status_code == 429:
            raise ProviderError(
                "AssemblyAI rate limit reached. Wait a moment and retry.",
                error_code="ASSEMBLYAI_RATE_LIMITED",
                retryable=True,
                http_status=429,
            )
        if response.status_code >= 500:
            raise ProviderError(
                f"AssemblyAI returned a temporary server error during {stage}. Please retry.",
                error_code="ASSEMBLYAI_SERVER_ERROR",
                retryable=True,
                http_status=response.status_code,
            )

        detail = _extract_assemblyai_error(response)
        raise ProviderError(
            detail or f"AssemblyAI {stage} failed with HTTP {response.status_code}.",
            error_code="ASSEMBLYAI_REQUEST_FAILED",
            retryable=False,
            http_status=response.status_code,
        )

    def _upload_file(self, client: httpx.Client, audio_path: Path) -> str:
        """Step 1: Stream local recording bytes to AssemblyAI `/v2/upload`."""
        headers = {
            "authorization": self._api_key,
            "content-type": "application/octet-stream",
        }
        try:
            response = client.post(
                f"{self._base_url}/upload",
                headers=headers,
                content=_iter_file_chunks(audio_path),
            )
        except httpx.TimeoutException:
            raise ProviderError(
                "Uploading the recording to AssemblyAI timed out. Please retry.",
                error_code="ASSEMBLYAI_UPLOAD_TIMEOUT",
                retryable=True,
            )
        except httpx.RequestError as exc:
            logger.warning("AssemblyAI upload network error: %s", exc.__class__.__name__)
            raise ProviderError(
                "Could not reach AssemblyAI while uploading the recording. Check your connection and retry.",
                error_code="ASSEMBLYAI_NETWORK_ERROR",
                retryable=True,
            )

        if not response.is_success:
            self._raise_for_http_error(response, stage="file upload")

        try:
            payload = response.json()
        except ValueError:
            raise ProviderError(
                "AssemblyAI returned an unreadable upload response.",
                error_code="ASSEMBLYAI_INVALID_RESPONSE",
                retryable=True,
            )

        upload_url = payload.get("upload_url") if isinstance(payload, dict) else None
        if not isinstance(upload_url, str) or not upload_url.strip():
            raise ProviderError(
                "AssemblyAI upload succeeded without returning an upload_url.",
                error_code="ASSEMBLYAI_INVALID_RESPONSE",
                retryable=True,
            )

        return upload_url

    def _submit_transcript_job(
        self,
        client: httpx.Client,
        upload_url: str,
        language: Optional[str],
    ) -> str:
        """Step 2: Submit asynchronous transcription job with speaker diarization enabled."""
        headers = {
            "authorization": self._api_key,
            "content-type": "application/json",
        }
        body: Dict[str, Any] = {
            "audio_url": upload_url,
            "speaker_labels": True,
            "speech_models": [self._speech_model],
        }
        if language:
            body["language_code"] = language
        else:
            body["language_detection"] = True

        try:
            response = client.post(
                f"{self._base_url}/transcript",
                headers=headers,
                json=body,
            )
        except httpx.TimeoutException:
            raise ProviderError(
                "Submitting the transcription job to AssemblyAI timed out. Please retry.",
                error_code="ASSEMBLYAI_SUBMIT_TIMEOUT",
                retryable=True,
            )
        except httpx.RequestError as exc:
            logger.warning("AssemblyAI submit network error: %s", exc.__class__.__name__)
            raise ProviderError(
                "Could not reach AssemblyAI to start transcription. Please retry.",
                error_code="ASSEMBLYAI_NETWORK_ERROR",
                retryable=True,
            )

        if not response.is_success:
            self._raise_for_http_error(response, stage="job submission")

        try:
            payload = response.json()
        except ValueError:
            raise ProviderError(
                "AssemblyAI returned an unreadable job submission response.",
                error_code="ASSEMBLYAI_INVALID_RESPONSE",
                retryable=True,
            )

        job_id = payload.get("id") if isinstance(payload, dict) else None
        if not isinstance(job_id, str) or not job_id.strip():
            raise ProviderError(
                "AssemblyAI did not return a transcription job ID.",
                error_code="ASSEMBLYAI_INVALID_RESPONSE",
                retryable=True,
            )

        return job_id

    def _poll_until_complete(
        self,
        client: httpx.Client,
        job_id: str,
    ) -> Dict[str, Any]:
        """Step 3: Poll `GET /v2/transcript/{id}` until `completed` or `error`."""
        headers = {"authorization": self._api_key}
        poll_url = f"{self._base_url}/transcript/{job_id}"
        deadline = time.monotonic() + self._timeout_seconds

        while True:
            try:
                response = client.get(poll_url, headers=headers)
            except httpx.TimeoutException:
                raise ProviderError(
                    "Timed out while checking AssemblyAI transcription status. Please retry.",
                    error_code="ASSEMBLYAI_POLL_TIMEOUT",
                    retryable=True,
                )
            except httpx.RequestError as exc:
                logger.warning("AssemblyAI poll network error: %s", exc.__class__.__name__)
                raise ProviderError(
                    "Lost network connection while waiting for AssemblyAI transcription. Please retry.",
                    error_code="ASSEMBLYAI_NETWORK_ERROR",
                    retryable=True,
                )

            if not response.is_success:
                self._raise_for_http_error(response, stage="status polling")

            try:
                payload = response.json()
            except ValueError:
                raise ProviderError(
                    "AssemblyAI returned an unreadable polling response.",
                    error_code="ASSEMBLYAI_INVALID_RESPONSE",
                    retryable=True,
                )

            if not isinstance(payload, dict):
                raise ProviderError(
                    "AssemblyAI returned an unexpected polling payload.",
                    error_code="ASSEMBLYAI_INVALID_RESPONSE",
                    retryable=True,
                )

            job_status = str(payload.get("status") or "").lower()
            if job_status == "completed":
                return payload

            if job_status == "error":
                remote_error = str(payload.get("error") or "").strip()
                raise ProviderError(
                    remote_error or "AssemblyAI reported an error while transcribing this recording.",
                    error_code="ASSEMBLYAI_JOB_FAILED",
                    retryable=True,
                )

            if time.monotonic() >= deadline:
                raise ProviderError(
                    "AssemblyAI transcription took longer than the configured timeout. Please retry.",
                    error_code="ASSEMBLYAI_POLL_TIMEOUT",
                    retryable=True,
                )

            self._sleep_fn(self._poll_interval_seconds)

    def transcribe(self, request: TranscriptionInput) -> StandardizedTranscript:
        """Execute AssemblyAI upload -> submit -> poll workflow and normalize utterances."""
        self.validate_configuration()
        audio_path = request.audio_file_path
        self._validate_audio_file(audio_path)

        with httpx.Client(timeout=120.0) as client:
            upload_url = self._upload_file(client, audio_path)
            job_id = self._submit_transcript_job(
                client=client,
                upload_url=upload_url,
                language=request.language,
            )
            completed_payload = self._poll_until_complete(client=client, job_id=job_id)

        return parse_assemblyai_transcript(
            completed_payload,
            model_name=self._speech_model,
        )
