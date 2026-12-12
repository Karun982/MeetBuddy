"""
Pydantic schemas for MeetBuddy Phase 5 AI Meeting Summarization & Basic Topics/Chapters.

Why this file defines TWO layers of schemas:
1. **Structured Gemini Output (`GeminiSummaryOutput`)**:
   - Passed directly to the official `google-genai` SDK via `response_schema`
     so Gemini 3.5 Flash-Lite returns strict, schema-constrained JSON.
   - Re-validated on the backend before saving to SQLite so missing or malformed
     fields are handled safely and empty speaker placeholders (`"unknown"`, `"n/a"`)
     are normalized to `None` instead of polluting the database.
2. **REST API Response (`MeetingSummaryResponse`)**:
   - Serializes the saved `MeetingSummary` ORM row cleanly for the Next.js frontend.
   - Gracefully derives fallback basic topics and chapter outlines from
     `detailed_summary` for legacy rows created before `topics`/`chapters` existed.
"""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_NON_SPEAKER_PLACEHOLDERS = {
    "",
    "null",
    "none",
    "n/a",
    "na",
    "unknown",
    "unidentified",
    "unspecified",
    "not specified",
    "not mentioned",
}


def _parse_optional_seconds(value: Any) -> Optional[float]:
    """Normalize a numeric second offset or `MM:SS`/`HH:MM:SS` string into non-negative float seconds."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value >= 0 else None
    if isinstance(value, str):
        cleaned = value.strip().replace(",", ".")
        if not cleaned:
            return None
        try:
            numeric = float(cleaned)
            return numeric if numeric >= 0 else None
        except ValueError:
            pass
        parts = cleaned.split(":")
        if len(parts) in (2, 3):
            try:
                if len(parts) == 2:
                    minutes, secs = int(parts[0]), float(parts[1])
                    return (minutes * 60.0 + secs) if (minutes >= 0 and secs >= 0) else None
                hours, minutes, secs = int(parts[0]), int(parts[1]), float(parts[2])
                if hours >= 0 and minutes >= 0 and secs >= 0:
                    return hours * 3600.0 + minutes * 60.0 + secs
            except ValueError:
                return None
    return None


def _clean_string_list(values: List[str], *, max_length: int = 160) -> List[str]:
    cleaned_items: List[str] = []
    seen: set[str] = set()
    for item in values:
        text = " ".join(str(item).split()).strip()
        if not text:
            continue
        clipped = text[:max_length]
        dedupe_key = clipped.lower()
        if dedupe_key not in seen:
            seen.add(dedupe_key)
            cleaned_items.append(clipped)
    return cleaned_items


class DetailedSummarySection(BaseModel):
    """Single topical section inside the detailed meeting summary."""

    heading: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Clear heading describing the discussion topic.",
    )
    content: str = Field(
        ...,
        min_length=1,
        description=(
            "Detailed explanation of discussions, main viewpoints, information shared, "
            "and conclusions reached for this topic."
        ),
    )

    @field_validator("heading", "content")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Detailed summary heading and content cannot be blank.")
        return cleaned


class MeetingDecision(BaseModel):
    """Explicit decision agreed upon during the meeting."""

    description: str = Field(
        ...,
        min_length=1,
        description="Clear statement of the decision explicitly made in the meeting.",
    )
    context: str = Field(
        default="",
        description="Relevant discussion context explaining why or how the decision was made.",
    )
    speaker: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Speaker label or name responsible for the decision, or null if not identifiable.",
    )

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Decision description cannot be blank.")
        return cleaned

    @field_validator("context")
    @classmethod
    def clean_context(cls, value: str) -> str:
        return value.strip()

    @field_validator("speaker")
    @classmethod
    def normalize_speaker(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if cleaned.lower() in _NON_SPEAKER_PLACEHOLDERS:
            return None
        return cleaned[:120]


class MeetingChapter(BaseModel):
    """Basic chronological meeting chapter / outline entry with optional start timestamp."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Concise chapter title representing a distinct phase or topic of the meeting.",
    )
    summary: str = Field(
        default="",
        description="Brief 1-2 sentence summary of what was covered in this chapter.",
    )
    start_time: Optional[float] = Field(
        default=None,
        description="Approximate start timestamp in seconds grounded in the transcript, or null if unavailable.",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Chapter title cannot be blank.")
        return cleaned[:200]

    @field_validator("summary")
    @classmethod
    def clean_summary(cls, value: str) -> str:
        return value.strip()

    @field_validator("start_time", mode="before")
    @classmethod
    def normalize_start_time(cls, value: Any) -> Optional[float]:
        return _parse_optional_seconds(value)


def _derive_fallback_topics(
    detailed_summary: List[DetailedSummarySection],
    chapters: List[MeetingChapter],
) -> List[str]:
    candidates = [section.heading for section in detailed_summary]
    if not candidates:
        candidates = [chapter.title for chapter in chapters]
    return _clean_string_list(candidates, max_length=100)


def _derive_fallback_chapters(
    detailed_summary: List[DetailedSummarySection],
) -> List[MeetingChapter]:
    derived: List[MeetingChapter] = []
    for section in detailed_summary:
        # Use first sentence or concise snippet as chapter outline summary
        snippet = section.content.strip()
        if len(snippet) > 220:
            snippet = snippet[:217].rstrip() + "..."
        derived.append(
            MeetingChapter(
                title=section.heading,
                summary=snippet,
                start_time=None,
            )
        )
    return derived


class GeminiSummaryOutput(BaseModel):
    """
    Canonical structured JSON schema returned by Gemini 3.5 Flash-Lite.

    Includes Phase 5 core summary sections plus basic discussion topics and
    meeting outline chapters.
    """

    overview: str = Field(
        ...,
        min_length=1,
        description=(
            "Concise overview explaining what the meeting was about, its primary "
            "purpose, major discussion areas, and overall outcome."
        ),
    )
    detailed_summary: List[DetailedSummarySection] = Field(
        default_factory=list,
        description="Meaningful sections explaining important discussions, viewpoints, and conclusions.",
    )
    key_points: List[str] = Field(
        default_factory=list,
        description="Structured list of the most important points discussed.",
    )
    decisions: List[MeetingDecision] = Field(
        default_factory=list,
        description="Explicit decisions made during the meeting; empty list if none were made.",
    )
    topics: List[str] = Field(
        default_factory=list,
        description="Concise list of key discussion topics covered during the meeting.",
    )
    chapters: List[MeetingChapter] = Field(
        default_factory=list,
        description="Chronological meeting outline chapters with optional start_time in seconds.",
    )

    @field_validator("overview")
    @classmethod
    def validate_overview(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Summary overview cannot be blank.")
        return cleaned

    @field_validator("key_points")
    @classmethod
    def clean_key_points(cls, value: List[str]) -> List[str]:
        return _clean_string_list(value, max_length=500)

    @field_validator("topics")
    @classmethod
    def clean_topics(cls, value: List[str]) -> List[str]:
        return _clean_string_list(value, max_length=100)

    @model_validator(mode="after")
    def ensure_basic_topics_and_chapters(self) -> "GeminiSummaryOutput":
        if not self.chapters and self.detailed_summary:
            self.chapters = _derive_fallback_chapters(self.detailed_summary)
        if not self.topics:
            self.topics = _derive_fallback_topics(self.detailed_summary, self.chapters)
        return self


class MeetingSummaryResponse(BaseModel):
    """Public API response returned by `GET`, `POST /generate`, and `POST /regenerate`."""

    id: str
    meeting_id: str
    user_id: str
    model_name: Optional[str] = None
    overview: str
    detailed_summary: List[DetailedSummarySection] = Field(default_factory=list)
    key_points: List[str] = Field(default_factory=list)
    decisions: List[MeetingDecision] = Field(default_factory=list)
    topics: List[str] = Field(default_factory=list)
    chapters: List[MeetingChapter] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def populate_legacy_topics_and_chapters(self) -> "MeetingSummaryResponse":
        """Ensure pre-existing summaries saved before Milestone D still expose topics & outline."""
        if not self.chapters and self.detailed_summary:
            self.chapters = _derive_fallback_chapters(self.detailed_summary)
        if not self.topics:
            self.topics = _derive_fallback_topics(self.detailed_summary, self.chapters)
        return self
