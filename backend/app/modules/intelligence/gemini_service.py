"""
Dedicated Google Gemini API service for MeetBuddy Phase 5 AI Summarization.

Uses the official Google Gen AI Python SDK (`google-genai`) with
`gemini-3.5-flash-lite` and native Pydantic structured JSON output.

Security & Reliability Guarantees:
- Reads `GEMINI_API_KEY` and `GEMINI_MODEL` exclusively from backend configuration.
- Never hardcodes, returns, prints, or logs API keys.
- Configures client timeout via `types.HttpOptions(timeout=timeout_seconds * 1000)`
  (milliseconds) and retries transient failures with short exponential backoff.
- Validates every Gemini payload against `GeminiSummaryOutput` before returning
  so malformed responses never reach SQLite.
"""

import json
import re
import time
from typing import Any, Callable, List, Optional, Sequence, Tuple

from pydantic import ValidationError

from app.core.logging import get_logger
from app.modules.intelligence.conversation_prompts import (
    CONVERSATION_CHUNK_SYSTEM_INSTRUCTION,
    CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION,
    CONVERSATION_MERGE_SYSTEM_INSTRUCTION,
    build_chunk_extraction_prompt,
    build_chunk_merge_prompt,
    build_conversation_intelligence_prompt,
)
from app.modules.intelligence.conversation_schemas import (
    GeminiConversationIntelligenceOutput,
    enforce_transcript_grounding,
)
from app.modules.intelligence.prompts import SUMMARY_SYSTEM_INSTRUCTION
from app.modules.intelligence.schemas import GeminiSummaryOutput
from app.modules.intelligence.speaker_metrics import (
    DEFAULT_CHUNK_MAX_CHARS,
    DEFAULT_CHUNK_OVERLAP_LINES,
    chunk_formatted_transcript,
)

try:
    from google import genai
    from google.genai import errors as genai_errors
    from google.genai import types as genai_types
except ImportError:  # pragma: no cover - handled cleanly if SDK not yet installed
    genai = None  # type: ignore[assignment]
    genai_errors = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]

logger = get_logger(__name__)

# HTTP status codes considered transient and safe to retry with backoff
_RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}
_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class GeminiServiceError(Exception):
    """
    Structured error raised by `GeminiSummarizationService` when configuration,
    network communication, rate limits, timeouts, or JSON validation fail.
    """

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "GEMINI_API_ERROR",
        http_status: int = 502,
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.http_status = http_status
        self.retryable = retryable


def parse_and_validate_summary_payload(raw_payload: Any) -> GeminiSummaryOutput:
    """
    Validate a structured response from Gemini (already-parsed object, dict,
    or raw JSON string) against `GeminiSummaryOutput`.

    Why this is a standalone pure function:
    - Guarantees strict Pydantic validation regardless of whether `response.parsed`
      or `response.text` was populated by the SDK.
    - Easy to unit-test independently without network calls.
    """
    if isinstance(raw_payload, GeminiSummaryOutput):
        return raw_payload

    candidate: Any = raw_payload
    if isinstance(raw_payload, str):
        cleaned = _CODE_FENCE_RE.sub("", raw_payload.strip()).strip()
        if not cleaned:
            raise GeminiServiceError(
                "Gemini returned an empty summary response. Please try regenerating.",
                error_code="GEMINI_EMPTY_RESPONSE",
                http_status=502,
                retryable=True,
            )
        try:
            candidate = json.loads(cleaned)
        except json.JSONDecodeError:
            raise GeminiServiceError(
                "Gemini returned malformed JSON that could not be parsed. Please retry.",
                error_code="GEMINI_INVALID_JSON",
                http_status=502,
                retryable=True,
            )

    if not isinstance(candidate, dict):
        raise GeminiServiceError(
            "Gemini returned an unexpected response structure. Please retry.",
            error_code="GEMINI_INVALID_RESPONSE",
            http_status=502,
            retryable=True,
        )

    try:
        return GeminiSummaryOutput.model_validate(candidate)
    except ValidationError:
        raise GeminiServiceError(
            "Gemini summary output failed schema validation. Please try regenerating.",
            error_code="GEMINI_SCHEMA_VALIDATION_FAILED",
            http_status=502,
            retryable=True,
        )


def parse_and_validate_conversation_intelligence_payload(
    raw_payload: Any,
) -> GeminiConversationIntelligenceOutput:
    """
    Validate a structured Phase 7 conversation intelligence response from Gemini
    (parsed object, dict, or raw JSON string) against `GeminiConversationIntelligenceOutput`.
    """
    if isinstance(raw_payload, GeminiConversationIntelligenceOutput):
        return raw_payload

    candidate: Any = raw_payload
    if isinstance(raw_payload, str):
        cleaned = _CODE_FENCE_RE.sub("", raw_payload.strip()).strip()
        if not cleaned:
            raise GeminiServiceError(
                "Gemini returned an empty conversation intelligence response. Please try regenerating.",
                error_code="GEMINI_EMPTY_RESPONSE",
                http_status=502,
                retryable=True,
            )
        try:
            candidate = json.loads(cleaned)
        except json.JSONDecodeError:
            raise GeminiServiceError(
                "Gemini returned malformed JSON for conversation intelligence. Please retry.",
                error_code="GEMINI_INVALID_JSON",
                http_status=502,
                retryable=True,
            )

    if not isinstance(candidate, dict):
        raise GeminiServiceError(
            "Gemini returned an unexpected conversation intelligence structure. Please retry.",
            error_code="GEMINI_INVALID_RESPONSE",
            http_status=502,
            retryable=True,
        )

    try:
        return GeminiConversationIntelligenceOutput.model_validate(candidate)
    except ValidationError:
        raise GeminiServiceError(
            "Gemini conversation intelligence output failed schema validation. Please try regenerating.",
            error_code="GEMINI_SCHEMA_VALIDATION_FAILED",
            http_status=502,
            retryable=True,
        )


_KEY_PATTERN_RE = re.compile(r"AIza[0-9A-Za-z_\-]{10,}")


def _extract_status_code(exc: Exception) -> Optional[int]:
    """Safely extract an HTTP status code from a `google.genai.errors.APIError` or similar."""
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    return None


def _extract_safe_error_detail(exc: Exception) -> str:
    """
    Extract a short, sanitized upstream error message for diagnostics.
    Always strips anything resembling a Google API key so secrets can never leak.
    """
    raw = getattr(exc, "message", None) or str(exc) or ""
    sanitized = _KEY_PATTERN_RE.sub("[REDACTED_KEY]", str(raw))
    sanitized = " ".join(sanitized.split()).strip()
    return sanitized[:220]


def _classify_gemini_exception(exc: Exception) -> GeminiServiceError:
    """Map SDK/network/timeout exceptions into safe, user-readable `GeminiServiceError`s."""
    if isinstance(exc, GeminiServiceError):
        return exc

    if isinstance(exc, TimeoutError) or "timeout" in exc.__class__.__name__.lower():
        return GeminiServiceError(
            "The Gemini summarization request timed out. Please try again shortly.",
            error_code="GEMINI_TIMEOUT",
            http_status=504,
            retryable=True,
        )

    status_code = _extract_status_code(exc)
    detail = _extract_safe_error_detail(exc)
    detail_lower = detail.lower()

    # Google Gemini returns HTTP 400 (`API_KEY_INVALID`) as well as 401/403 for bad keys
    if status_code in (401, 403) or (
        status_code == 400
        and any(
            token in detail_lower
            for token in ("api_key_invalid", "api key not valid", "invalid api key")
        )
    ):
        return GeminiServiceError(
            "Gemini API authentication failed. Verify GEMINI_API_KEY in backend/.env and restart the backend.",
            error_code="GEMINI_AUTH_ERROR",
            http_status=502,
            retryable=False,
        )

    if status_code == 404:
        return GeminiServiceError(
            "The configured Gemini model could not be found. Verify GEMINI_MODEL in backend/.env.",
            error_code="GEMINI_MODEL_NOT_FOUND",
            http_status=502,
            retryable=False,
        )

    if status_code == 429:
        return GeminiServiceError(
            "Gemini API rate limit or quota was exceeded. Please wait a moment and try again.",
            error_code="GEMINI_RATE_LIMITED",
            http_status=503,
            retryable=True,
        )

    if status_code == 400:
        reason_suffix = f" ({detail})" if detail else ""
        return GeminiServiceError(
            f"Gemini rejected the summarization request{reason_suffix}. Please verify the transcript and configuration.",
            error_code="GEMINI_BAD_REQUEST",
            http_status=502,
            retryable=False,
        )

    if status_code in _RETRYABLE_STATUS_CODES:
        return GeminiServiceError(
            "Gemini service is temporarily unavailable. Please try again shortly.",
            error_code="GEMINI_TEMPORARY_ERROR",
            http_status=503,
            retryable=True,
        )

    # Connection / transport errors are typically transient
    exc_name = exc.__class__.__name__.lower()
    if any(token in exc_name for token in ("connection", "network", "transport", "remote")):
        return GeminiServiceError(
            "Could not reach the Gemini API due to a temporary network error. Please retry.",
            error_code="GEMINI_NETWORK_ERROR",
            http_status=503,
            retryable=True,
        )

    return GeminiServiceError(
        "Gemini summarization failed unexpectedly. Please try again.",
        error_code="GEMINI_API_ERROR",
        http_status=502,
        retryable=False,
    )


def _build_gemini_response_schema() -> Any:
    """
    Build an explicit Gemini OpenAPI `Schema` matching `GeminiSummaryOutput`.

    Why we use an explicit `types.Schema` instead of passing the Pydantic class
    directly:
    - Pydantic emits JSON Schema fields like `default`, `minLength`, `maxLength`,
      and nested `$defs`/`$ref` that strict Gemini structured-output endpoints can
      reject with HTTP 400 `INVALID_ARGUMENT`.
    - Using explicit `types.Schema` keeps the wire schema 100% compatible with
      Gemini while `parse_and_validate_summary_payload()` still enforces full
      Pydantic validation (`GeminiSummaryOutput`) on every response.
    """
    if genai_types is None:
        return GeminiSummaryOutput

    return genai_types.Schema(
        type=genai_types.Type.OBJECT,
        properties={
            "overview": genai_types.Schema(
                type=genai_types.Type.STRING,
                description=(
                    "Concise overview explaining what the meeting was about, its primary "
                    "purpose, major discussion areas, and overall outcome."
                ),
            ),
            "detailed_summary": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Meaningful topical sections explaining discussions, viewpoints, and conclusions.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "heading": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Clear heading describing the discussion topic.",
                        ),
                        "content": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Detailed explanation of discussions, viewpoints, shared facts, and conclusions.",
                        ),
                    },
                    required=["heading", "content"],
                ),
            ),
            "key_points": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Structured list of the most important points discussed.",
                items=genai_types.Schema(type=genai_types.Type.STRING),
            ),
            "decisions": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Explicit decisions made during the meeting; empty array if none were made.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "description": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Clear statement of the decision explicitly made in the meeting.",
                        ),
                        "context": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Relevant discussion context explaining why or how the decision was made.",
                        ),
                        "speaker": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Speaker label or name responsible for the decision, or null if not identifiable.",
                        ),
                    },
                    required=["description", "context", "speaker"],
                ),
            ),
            "topics": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Concise list of key discussion topics covered during the meeting.",
                items=genai_types.Schema(type=genai_types.Type.STRING),
            ),
            "chapters": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Chronological meeting outline chapters grounded in the transcript.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "title": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Concise title for this meeting chapter.",
                        ),
                        "summary": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Brief 1-2 sentence summary of what was discussed in this chapter.",
                        ),
                        "start_time": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Starting timestamp in seconds from the transcript, or null if timestamps are absent.",
                        ),
                    },
                    required=["title", "summary", "start_time"],
                ),
            ),
        },
        required=[
            "overview",
            "detailed_summary",
            "key_points",
            "decisions",
            "topics",
            "chapters",
        ],
    )


def build_action_items_response_schema() -> Any:
    """
    Build an explicit Gemini OpenAPI `Schema` for Phase 6 Action Item Extraction.

    Uses only Gemini-supported OpenAPI fields (no `default`, `minLength`,
    `maxLength`, or `$defs`) so `gemini-3.5-flash-lite` always accepts the
    structured schema cleanly.
    """
    if genai_types is None:
        return None

    return genai_types.Schema(
        type=genai_types.Type.OBJECT,
        properties={
            "action_items": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="List of genuine actionable tasks extracted from the transcript; empty array if none.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "title": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Short, clear action-oriented task title.",
                        ),
                        "description": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Concise explanation of what needs to be done.",
                        ),
                        "assignee": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Responsible person's name or speaker label if clearly identifiable; otherwise null.",
                        ),
                        "due_date": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Resolved ISO date (YYYY-MM-DD) if an explicit or clearly resolvable deadline was stated; otherwise null.",
                        ),
                        "priority": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Task urgency: 'low', 'medium', or 'high'.",
                        ),
                        "source_speaker": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Speaker label/name who stated the commitment, or null if unavailable.",
                        ),
                        "source_timestamp": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Approximate timestamp in seconds from the transcript, or null if unavailable.",
                        ),
                        "source_context": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Brief relevant quote or context from the transcript.",
                        ),
                    },
                    required=[
                        "title",
                        "description",
                        "assignee",
                        "due_date",
                        "priority",
                        "source_speaker",
                        "source_timestamp",
                        "source_context",
                    ],
                ),
            ),
        },
        required=["action_items"],
    )


def build_conversation_intelligence_response_schema() -> Any:
    """
    Build an explicit Gemini OpenAPI `Schema` for Phase 7 Topic & Conversation
    Intelligence (`GeminiConversationIntelligenceOutput`).

    Uses only Gemini-supported OpenAPI fields (no `default`, `minLength`,
    `maxLength`, or `$defs`) so `gemini-3.5-flash-lite` always accepts the
    structured schema cleanly.
    """
    if genai_types is None:
        return None

    return genai_types.Schema(
        type=genai_types.Type.OBJECT,
        properties={
            "topics": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Major topics discussed in the meeting with subtopics, speakers, and timestamps.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "title": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Concise title of the major topic discussed.",
                        ),
                        "description": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Short description of what was discussed under this topic.",
                        ),
                        "subtopics": genai_types.Schema(
                            type=genai_types.Type.ARRAY,
                            description="Relevant subtopics covered under this major topic.",
                            items=genai_types.Schema(type=genai_types.Type.STRING),
                        ),
                        "speakers": genai_types.Schema(
                            type=genai_types.Type.ARRAY,
                            description="Exact speaker labels involved in this topic; empty array if speaker labels are unavailable.",
                            items=genai_types.Schema(type=genai_types.Type.STRING),
                        ),
                        "start_time": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="First relevant timestamp in seconds, or null if timestamps are absent.",
                        ),
                        "end_time": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Last relevant timestamp in seconds, or null if timestamps are absent.",
                        ),
                        "timestamps": genai_types.Schema(
                            type=genai_types.Type.ARRAY,
                            description="Relevant transcript timestamps in seconds for this topic; empty if timestamps are absent.",
                            items=genai_types.Schema(type=genai_types.Type.NUMBER),
                        ),
                    },
                    required=[
                        "title",
                        "description",
                        "subtopics",
                        "speakers",
                        "start_time",
                        "end_time",
                        "timestamps",
                    ],
                ),
            ),
            "chapters": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Chronological meeting chapters reflecting genuine shifts in conversation context.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "title": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Short chapter title.",
                        ),
                        "description": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Concise description of the chapter discussion.",
                        ),
                        "start_time": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Chapter starting timestamp in seconds, or null if timestamps are absent.",
                        ),
                        "end_time": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Chapter ending timestamp in seconds, or null if timestamps are absent.",
                        ),
                        "related_topics": genai_types.Schema(
                            type=genai_types.Type.ARRAY,
                            description="Topic titles associated with this chapter.",
                            items=genai_types.Schema(type=genai_types.Type.STRING),
                        ),
                    },
                    required=[
                        "title",
                        "description",
                        "start_time",
                        "end_time",
                        "related_topics",
                    ],
                ),
            ),
            "key_moments": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="High-signal key moments supported directly by the transcript.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "title": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Short title summarizing the key moment.",
                        ),
                        "explanation": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Brief explanation grounded in the transcript.",
                        ),
                        "category": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="One of: decision, announcement, discussion_point, blocker, agreement, disagreement, conclusion.",
                        ),
                        "speaker": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Exact speaker label involved, or null if unavailable.",
                        ),
                        "timestamp": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Transcript timestamp in seconds, or null if timestamps are absent.",
                        ),
                        "transcript_excerpt": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Short supporting excerpt from the transcript.",
                        ),
                    },
                    required=[
                        "title",
                        "explanation",
                        "category",
                        "speaker",
                        "timestamp",
                        "transcript_excerpt",
                    ],
                ),
            ),
            "questions": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Important questions raised during the meeting and their resolution status.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "question_text": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Clear statement of the question raised.",
                        ),
                        "asked_by": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Exact speaker label who asked the question, or null if unavailable.",
                        ),
                        "timestamp": genai_types.Schema(
                            type=genai_types.Type.NUMBER,
                            nullable=True,
                            description="Transcript timestamp in seconds when the question was raised, or null if unavailable.",
                        ),
                        "status": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="One of: answered, partially_answered, unresolved.",
                        ),
                        "answer_text": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Answer or resolution supported by the transcript, or null if unresolved.",
                        ),
                        "answered_by": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            nullable=True,
                            description="Exact speaker label who provided the answer, or null if unavailable or unresolved.",
                        ),
                    },
                    required=[
                        "question_text",
                        "asked_by",
                        "timestamp",
                        "status",
                        "answer_text",
                        "answered_by",
                    ],
                ),
            ),
            "speaker_contributions": genai_types.Schema(
                type=genai_types.Type.ARRAY,
                description="Qualitative main topics and key contributions per real speaker; empty if speaker labels are absent.",
                items=genai_types.Schema(
                    type=genai_types.Type.OBJECT,
                    properties={
                        "speaker_name": genai_types.Schema(
                            type=genai_types.Type.STRING,
                            description="Exact speaker label present in the transcript.",
                        ),
                        "main_topics": genai_types.Schema(
                            type=genai_types.Type.ARRAY,
                            description="Main topics discussed by this speaker.",
                            items=genai_types.Schema(type=genai_types.Type.STRING),
                        ),
                        "key_contributions": genai_types.Schema(
                            type=genai_types.Type.ARRAY,
                            description="Factual, important contributions made by this speaker.",
                            items=genai_types.Schema(type=genai_types.Type.STRING),
                        ),
                    },
                    required=["speaker_name", "main_topics", "key_contributions"],
                ),
            ),
            "overview": genai_types.Schema(
                type=genai_types.Type.OBJECT,
                description="Consolidated Conversation Intelligence Overview complementing the meeting summary.",
                properties={
                    "main_themes": genai_types.Schema(
                        type=genai_types.Type.ARRAY,
                        description="Main discussion themes across the meeting.",
                        items=genai_types.Schema(type=genai_types.Type.STRING),
                    ),
                    "important_decisions": genai_types.Schema(
                        type=genai_types.Type.ARRAY,
                        description="Important decisions explicitly made during the meeting.",
                        items=genai_types.Schema(type=genai_types.Type.STRING),
                    ),
                    "major_blockers": genai_types.Schema(
                        type=genai_types.Type.ARRAY,
                        description="Major problems, risks, or blockers raised.",
                        items=genai_types.Schema(type=genai_types.Type.STRING),
                    ),
                    "unresolved_questions": genai_types.Schema(
                        type=genai_types.Type.ARRAY,
                        description="Questions left open or unresolved at the end of the meeting.",
                        items=genai_types.Schema(type=genai_types.Type.STRING),
                    ),
                    "important_conclusions": genai_types.Schema(
                        type=genai_types.Type.ARRAY,
                        description="Significant conclusions reached during the meeting.",
                        items=genai_types.Schema(type=genai_types.Type.STRING),
                    ),
                    "further_discussion_topics": genai_types.Schema(
                        type=genai_types.Type.ARRAY,
                        description="Topics explicitly deferred or needing follow-up discussion.",
                        items=genai_types.Schema(type=genai_types.Type.STRING),
                    ),
                },
                required=[
                    "main_themes",
                    "important_decisions",
                    "major_blockers",
                    "unresolved_questions",
                    "important_conclusions",
                    "further_discussion_topics",
                ],
            ),
        },
        required=[
            "topics",
            "chapters",
            "key_moments",
            "questions",
            "speaker_contributions",
            "overview",
        ],
    )


class GeminiSummarizationService:
    """
    Thin, reusable client around the official `google-genai` SDK for MeetBuddy's
    Gemini 3.5 Flash-Lite intelligence features (Phase 5 summarization & Phase 6
    action item extraction).
    """

    def __init__(
        self,
        *,
        api_key: Optional[str],
        model: str = "gemini-3.5-flash-lite",
        timeout_seconds: int = 60,
        max_retries: int = 2,
        client: Any = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._model = model.strip() or "gemini-3.5-flash-lite"
        self._timeout_seconds = max(5, int(timeout_seconds))
        self._max_retries = max(0, int(max_retries))
        self._injected_client = client
        self._sleep_fn = sleep_fn

    @property
    def model_name(self) -> str:
        return self._model

    def is_configured(self) -> bool:
        return bool(self._api_key) or self._injected_client is not None

    def validate_configuration(self) -> None:
        """Fail fast before calling Gemini if the API key or SDK is missing."""
        if not self.is_configured():
            raise GeminiServiceError(
                "Gemini API is not configured. Add GEMINI_API_KEY to backend/.env and restart the server.",
                error_code="GEMINI_NOT_CONFIGURED",
                http_status=503,
                retryable=False,
            )

        if self._injected_client is None and genai is None:
            raise GeminiServiceError(
                "The official `google-genai` Python SDK is not installed. Run `pip install -r requirements.txt` inside backend/.",
                error_code="GEMINI_SDK_NOT_INSTALLED",
                http_status=503,
                retryable=False,
            )

    def _get_client(self) -> Any:
        if self._injected_client is not None:
            return self._injected_client

        # `HttpOptions.timeout` uses milliseconds in the official `google-genai` SDK
        http_options = genai_types.HttpOptions(
            timeout=self._timeout_seconds * 1000,
            headers={"User-Agent": "aistudio-build"},
        )
        return genai.Client(api_key=self._api_key, http_options=http_options)

    def _build_generate_config(
        self,
        system_instruction: str,
        response_schema: Any = None,
    ) -> Any:
        """Build structured JSON generation config using explicit Gemini `Schema`."""
        effective_schema = (
            response_schema
            if response_schema is not None
            else _build_gemini_response_schema()
        )
        if genai_types is not None:
            return genai_types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=effective_schema,
            )
        return {
            "system_instruction": system_instruction,
            "response_mime_type": "application/json",
            "response_schema": effective_schema,
        }

    def generate_structured_json(
        self,
        user_prompt: str,
        *,
        system_instruction: str,
        response_schema: Any,
        validator: Callable[[Any], Any],
        operation_name: str = "structured_generation",
    ) -> Any:
        """
        Shared structured-JSON execution pipeline reused across Phase 5 & Phase 6.

        Handles configuration validation, client reuse, timeout & retry backoff,
        safe error classification, and strict Pydantic validation of `.parsed` / `.text`.
        """
        self.validate_configuration()
        client = self._get_client()
        config = self._build_generate_config(
            system_instruction,
            response_schema=response_schema,
        )

        total_attempts = 1 + self._max_retries
        last_error: Optional[GeminiServiceError] = None

        for attempt in range(1, total_attempts + 1):
            try:
                response = client.models.generate_content(
                    model=self._model,
                    contents=user_prompt,
                    config=config,
                )

                # Prefer SDK-parsed structured object; fall back to parsing `.text`
                parsed = getattr(response, "parsed", None)
                if parsed is not None:
                    return validator(parsed)

                raw_text = getattr(response, "text", None)
                return validator(raw_text)
            except Exception as exc:
                mapped = _classify_gemini_exception(exc)
                last_error = mapped
                logger.warning(
                    "Gemini %s attempt %d/%d failed (model=%s, code=%s, retryable=%s, detail=%s)",
                    operation_name,
                    attempt,
                    total_attempts,
                    self._model,
                    mapped.error_code,
                    mapped.retryable,
                    _extract_safe_error_detail(exc),
                )

                if not mapped.retryable or attempt >= total_attempts:
                    raise mapped

                backoff_seconds = float(2 ** (attempt - 1))
                self._sleep_fn(backoff_seconds)

        # Defensive fallback (loop always returns or raises above)
        raise last_error or GeminiServiceError(
            f"Gemini {operation_name} failed after retries.",
            error_code="GEMINI_API_ERROR",
            http_status=502,
            retryable=False,
        )

    def summarize_transcript(
        self,
        user_prompt: str,
        *,
        system_instruction: str = SUMMARY_SYSTEM_INSTRUCTION,
    ) -> GeminiSummaryOutput:
        """
        Send a formatted meeting transcript prompt to Gemini and return a
        strictly validated `GeminiSummaryOutput` (Phase 5).
        """
        return self.generate_structured_json(
            user_prompt,
            system_instruction=system_instruction,
            response_schema=_build_gemini_response_schema(),
            validator=parse_and_validate_summary_payload,
            operation_name="summarization",
        )

    def analyze_conversation_intelligence(
        self,
        user_prompt: str,
        *,
        system_instruction: str = CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION,
        operation_name: str = "conversation_intelligence",
    ) -> GeminiConversationIntelligenceOutput:
        """
        Send a formatted Phase 7 conversation intelligence prompt to Gemini and
        return a strictly validated `GeminiConversationIntelligenceOutput`.
        """
        return self.generate_structured_json(
            user_prompt,
            system_instruction=system_instruction,
            response_schema=build_conversation_intelligence_response_schema(),
            validator=parse_and_validate_conversation_intelligence_payload,
            operation_name=operation_name,
        )

    def analyze_conversation_with_chunking(
        self,
        *,
        meeting_title: str,
        meeting_description: Optional[str],
        formatted_lines: Sequence[Tuple[str, Optional[float], Optional[float]]],
        has_speaker_labels: bool,
        has_timestamps: bool,
        known_speakers: Sequence[str],
        max_chunk_chars: int = DEFAULT_CHUNK_MAX_CHARS,
        overlap_lines: int = DEFAULT_CHUNK_OVERLAP_LINES,
    ) -> GeminiConversationIntelligenceOutput:
        """
        Analyze a meeting transcript of arbitrary length for Phase 7 Topic &
        Conversation Intelligence without ever truncating content.

        - Short/medium transcripts run in a single structured Gemini call.
        - Long transcripts are split cleanly along segment boundaries with small
          overlap, analyzed chronologically per chunk, and merged into one
          cohesive, deduplicated output.
        - Post-processes the final output through `enforce_transcript_grounding`
          so invented speakers or timestamps can never leak through.
        """
        chunks = chunk_formatted_transcript(
            formatted_lines=formatted_lines,
            max_chars=max_chunk_chars,
            overlap_lines=overlap_lines,
        )
        if not chunks:
            raise GeminiServiceError(
                "Cannot analyze conversation intelligence because the transcript is empty.",
                error_code="EMPTY_TRANSCRIPT",
                http_status=400,
                retryable=False,
            )

        if len(chunks) == 1:
            prompt = build_conversation_intelligence_prompt(
                meeting_title=meeting_title,
                meeting_description=meeting_description,
                transcript_text=chunks[0].text,
                has_speaker_labels=has_speaker_labels,
                has_timestamps=has_timestamps,
                known_speakers=known_speakers,
            )
            result = self.analyze_conversation_intelligence(
                prompt,
                system_instruction=CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION,
                operation_name="conversation_intelligence",
            )
        else:
            logger.info(
                "Running chunked Phase 7 conversation intelligence analysis across %d chronological chunks",
                len(chunks),
            )
            chunk_outputs: List[dict[str, Any]] = []
            for chunk in chunks:
                chunk_prompt = build_chunk_extraction_prompt(
                    meeting_title=meeting_title,
                    meeting_description=meeting_description,
                    chunk_text=chunk.text,
                    chunk_index=chunk.chunk_index,
                    total_chunks=chunk.total_chunks,
                    chunk_start_time=chunk.start_time,
                    chunk_end_time=chunk.end_time,
                    has_speaker_labels=has_speaker_labels,
                    has_timestamps=has_timestamps,
                    known_speakers=known_speakers,
                )
                chunk_result = self.analyze_conversation_intelligence(
                    chunk_prompt,
                    system_instruction=CONVERSATION_CHUNK_SYSTEM_INSTRUCTION,
                    operation_name=f"conversation_intelligence_chunk_{chunk.chunk_index + 1}",
                )
                chunk_outputs.append(chunk_result.model_dump(mode="json"))

            merge_prompt = build_chunk_merge_prompt(
                meeting_title=meeting_title,
                meeting_description=meeting_description,
                chunk_results=chunk_outputs,
                has_speaker_labels=has_speaker_labels,
                has_timestamps=has_timestamps,
                known_speakers=known_speakers,
            )
            result = self.analyze_conversation_intelligence(
                merge_prompt,
                system_instruction=CONVERSATION_MERGE_SYSTEM_INSTRUCTION,
                operation_name="conversation_intelligence_merge",
            )

        return enforce_transcript_grounding(
            result,
            has_speaker_labels=has_speaker_labels,
            has_timestamps=has_timestamps,
            known_speakers=known_speakers,
        )
