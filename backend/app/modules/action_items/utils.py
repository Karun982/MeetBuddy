"""
Helper utilities for Phase 6 Action Item Detection & Task Management.

Contains three focused, pure, easy-to-test responsibilities:
1. **Payload Parsing (`parse_and_validate_action_items_payload`)**:
   - Validates raw JSON / parsed objects returned by Gemini against
     `GeminiActionItemsOutput`, handling markdown fences and malformed JSON safely.
2. **Assignee Mapping (`resolve_assignee_user_id`)**:
   - Conservatively links an assignee text string to the authenticated meeting
     owner's `user_id` when the name/email reliably matches, while always
     preserving the original `assignee` string when no account matches.
3. **Duplicate Detection (`is_duplicate_action_item`)**:
   - Prevents repeated AI extraction runs from inserting duplicate tasks for
     the same meeting, while never deleting manual tasks or overwriting
     user-edited tasks.
"""

import json
import re
from typing import Any, Optional, Protocol, Sequence

from pydantic import ValidationError

from app.modules.action_items.schemas import GeminiActionItemsOutput
from app.modules.intelligence.gemini_service import GeminiServiceError

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_WHITESPACE_RE = re.compile(r"\s+")

# Common filler words excluded when comparing semantic overlap between two task titles
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "have",
    "i",
    "in",
    "is",
    "it",
    "need",
    "needs",
    "of",
    "on",
    "or",
    "our",
    "please",
    "should",
    "task",
    "that",
    "the",
    "this",
    "to",
    "up",
    "we",
    "will",
    "with",
}


class ExistingTaskLike(Protocol):
    """Minimal structural contract satisfied by ORM `ActionItem` rows and test doubles."""

    title: str
    description: Optional[str]


class UserLike(Protocol):
    """Minimal structural contract satisfied by ORM `User` rows and test doubles."""

    id: str
    full_name: str
    email: str


def parse_and_validate_action_items_payload(
    raw_payload: Any,
) -> GeminiActionItemsOutput:
    """
    Validate a structured Gemini response (parsed object, dict, or raw JSON string)
    against `GeminiActionItemsOutput`.
    """
    if isinstance(raw_payload, GeminiActionItemsOutput):
        return raw_payload

    candidate: Any = raw_payload
    if isinstance(raw_payload, str):
        cleaned = _CODE_FENCE_RE.sub("", raw_payload.strip()).strip()
        if not cleaned:
            raise GeminiServiceError(
                "Gemini returned an empty action items response. Please try again.",
                error_code="GEMINI_EMPTY_RESPONSE",
                http_status=502,
                retryable=True,
            )
        try:
            candidate = json.loads(cleaned)
        except json.JSONDecodeError:
            raise GeminiServiceError(
                "Gemini returned malformed JSON for action items. Please retry.",
                error_code="GEMINI_INVALID_JSON",
                http_status=502,
                retryable=True,
            )

    # Defensively wrap a bare JSON list if a model ever returns `[...]` instead of `{"action_items": [...]}`
    if isinstance(candidate, list):
        candidate = {"action_items": candidate}

    if not isinstance(candidate, dict):
        raise GeminiServiceError(
            "Gemini returned an unexpected action items structure. Please retry.",
            error_code="GEMINI_INVALID_RESPONSE",
            http_status=502,
            retryable=True,
        )

    try:
        return GeminiActionItemsOutput.model_validate(candidate)
    except ValidationError:
        raise GeminiServiceError(
            "Gemini action items output failed schema validation. Please try again.",
            error_code="GEMINI_SCHEMA_VALIDATION_FAILED",
            http_status=502,
            retryable=True,
        )


def resolve_assignee_user_id(
    assignee_text: Optional[str],
    owner: Optional[UserLike],
) -> Optional[str]:
    """
    Conservatively map an extracted or manually entered assignee string to the
    authenticated meeting owner's `user_id` when it clearly refers to them.

    Rules:
    - Exact case-insensitive match against `owner.full_name` or `owner.email` -> match.
    - Exact case-insensitive match against `owner`'s first name (at least 3 chars)
      when the assignee is a single word (e.g. `"Rahul"` matches `"Rahul Sharma"`) -> match.
    - Otherwise returns `None` so the original `assignee` string is preserved untouched.
    """
    if not assignee_text or owner is None:
        return None

    normalized_assignee = _WHITESPACE_RE.sub(" ", assignee_text.strip().lower())
    if not normalized_assignee:
        return None

    owner_full = _WHITESPACE_RE.sub(" ", (owner.full_name or "").strip().lower())
    owner_email = (owner.email or "").strip().lower()

    if normalized_assignee == owner_full or (
        owner_email and normalized_assignee == owner_email
    ):
        return owner.id

    # Single-word first-name match (e.g. "Maya" -> "Maya Patel")
    owner_parts = owner_full.split(" ") if owner_full else []
    if (
        " " not in normalized_assignee
        and len(normalized_assignee) >= 3
        and owner_parts
        and normalized_assignee == owner_parts[0]
    ):
        return owner.id

    return None


def normalize_task_text(text: Optional[str]) -> str:
    """Lowercase, strip punctuation, and collapse whitespace for clean comparison."""
    if not text:
        return ""
    cleaned = _NON_ALNUM_RE.sub(" ", text.lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def extract_meaningful_tokens(text: Optional[str]) -> set[str]:
    """Extract informative lowercase keywords (excluding common filler words)."""
    normalized = normalize_task_text(text)
    if not normalized:
        return set()
    return {
        token
        for token in normalized.split(" ")
        if len(token) >= 2 and token not in _STOP_WORDS
    }


def _jaccard_similarity(tokens_a: set[str], tokens_b: set[str]) -> float:
    """Compute Jaccard similarity (`|A ∩ B| / |A ∪ B|`) safely in `[0.0, 1.0]`."""
    if not tokens_a or not tokens_b:
        return 0.0
    union = tokens_a | tokens_b
    if not union:
        return 0.0
    return len(tokens_a & tokens_b) / len(union)


def is_duplicate_action_item(
    *,
    candidate_title: str,
    candidate_description: Optional[str],
    existing_items: Sequence[ExistingTaskLike],
    title_similarity_threshold: float = 0.65,
    combined_similarity_threshold: float = 0.70,
) -> bool:
    """
    Determine whether an AI-extracted candidate task is likely a duplicate of
    any task already saved for the same meeting.

    Simple, transparent matching rules (easy to explain and audit):
    1. Exact normalized title match -> duplicate.
    2. Strong normalized title containment (at least 10 chars) -> duplicate
       (catches e.g. "Prepare project proposal" vs "Prepare the updated project proposal").
    3. Meaningful title token Jaccard similarity >= `0.65` (with >= 2 shared tokens) -> duplicate.
    4. Combined title + description token Jaccard similarity >= `0.70` (with >= 3 shared tokens) -> duplicate.
    """
    cand_norm_title = normalize_task_text(candidate_title)
    if not cand_norm_title:
        return True

    cand_title_tokens = extract_meaningful_tokens(candidate_title)
    cand_combined_tokens = extract_meaningful_tokens(
        f"{candidate_title} {candidate_description or ''}"
    )

    for existing in existing_items:
        exist_norm_title = normalize_task_text(existing.title)
        if not exist_norm_title:
            continue

        # Rule 1: Exact normalized title match
        if cand_norm_title == exist_norm_title:
            return True

        # Rule 2: Strong substring containment on normalized titles
        shorter, longer = (
            (cand_norm_title, exist_norm_title)
            if len(cand_norm_title) <= len(exist_norm_title)
            else (exist_norm_title, cand_norm_title)
        )
        if len(shorter) >= 10 and shorter in longer:
            return True

        # Rule 3: Title keyword overlap
        exist_title_tokens = extract_meaningful_tokens(existing.title)
        shared_title = cand_title_tokens & exist_title_tokens
        if (
            len(shared_title) >= 2
            and _jaccard_similarity(cand_title_tokens, exist_title_tokens)
            >= title_similarity_threshold
        ):
            return True

        # Rule 4: Combined title + description keyword overlap
        exist_combined_tokens = extract_meaningful_tokens(
            f"{existing.title} {existing.description or ''}"
        )
        shared_combined = cand_combined_tokens & exist_combined_tokens
        if (
            len(shared_combined) >= 3
            and _jaccard_similarity(cand_combined_tokens, exist_combined_tokens)
            >= combined_similarity_threshold
        ):
            return True

    return False
