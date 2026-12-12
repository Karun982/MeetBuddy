"""
Prompt engineering templates for MeetBuddy Phase 7 (Topic & Conversation Intelligence).

Why prompts live in their own file:
- Keeps all grounding rules transparent and easy to audit without mixing them into
  SDK transport (`gemini_service.py`) or database persistence (`conversation_service.py`).
- Provides dedicated templates for:
  1. Single-pass full transcript intelligence analysis.
  2. Chronological chunk extraction for very long transcripts (never truncating).
  3. Final chronological merge/synthesis across chunk extractions.
"""

import json
import re
from typing import Any, List, Optional, Sequence, Tuple

from app.modules.intelligence.prompts import (
    TranscriptSegmentLike,
    format_timestamp_mmss,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def format_transcript_lines(
    *,
    full_text: Optional[str],
    segments: Sequence[TranscriptSegmentLike],
    has_speaker_labels: bool,
) -> List[Tuple[str, Optional[float], Optional[float]]]:
    """
    Convert a stored transcript into `(formatted_line, start_time, end_time)`
    tuples preserving speaker labels and `[MM:SS]` timestamps whenever present.

    - Uses segment rows in order whenever available.
    - When a transcript has only `full_text` (no segments), splits into lines
      and sentences so long unsegmented transcripts can still be chunked
      without truncation.
    """
    formatted: List[Tuple[str, Optional[float], Optional[float]]] = []

    for segment in segments:
        cleaned_text = (segment.text or "").strip()
        if not cleaned_text:
            continue

        timestamp = format_timestamp_mmss(segment.start_time)
        time_prefix = f"[{timestamp}] " if timestamp is not None else ""

        speaker = (segment.speaker_label or "").strip() if has_speaker_labels else ""
        speaker_prefix = f"{speaker}: " if speaker else ""

        formatted.append(
            (
                f"{time_prefix}{speaker_prefix}{cleaned_text}",
                segment.start_time,
                segment.end_time,
            )
        )

    if formatted:
        return formatted

    raw_text = (full_text or "").strip()
    if not raw_text:
        return []

    for paragraph in raw_text.splitlines():
        cleaned_para = paragraph.strip()
        if not cleaned_para:
            continue
        if len(cleaned_para) <= 1800:
            formatted.append((cleaned_para, None, None))
        else:
            for sentence in _SENTENCE_SPLIT_RE.split(cleaned_para):
                cleaned_sentence = sentence.strip()
                if cleaned_sentence:
                    formatted.append((cleaned_sentence, None, None))

    return formatted


CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION = """You are an expert conversation intelligence analyst for MeetBuddy.

Your task is to analyze a meeting transcript and return a strictly grounded, well-structured JSON object containing six intelligence sections:
1. `topics` — Major topics discussed (with subtopics, concise descriptions, involved speakers, and transcript timestamps).
2. `chapters` — Chronological meeting chapters reflecting genuine shifts in conversation context (never arbitrary fixed time buckets).
3. `key_moments` — High-signal moments (decisions, announcements, discussion points, blockers, agreements, disagreements, conclusions) with supporting transcript excerpts.
4. `questions` — Important questions raised during the meeting and whether they were answered, partially answered, or left unresolved.
5. `speaker_contributions` — Main topics discussed and important contributions per real speaker present in the transcript.
6. `overview` — Consolidated Conversation Intelligence Overview (main discussion themes, important decisions, major problems/blockers, unresolved questions, important conclusions, and topics requiring further discussion).

STRICT GROUNDING RULES (MUST FOLLOW):
1. Base EVERY item strictly on the provided transcript. Never invent facts, decisions, blockers, questions, answers, or conclusions that are not supported by the transcript.
2. NEVER invent speaker names or identities. Use speaker labels ONLY when they explicitly appear in the transcript. If speaker labels are absent, leave speaker arrays empty `[]` and nullable speaker fields as `null`.
3. NEVER infer speaker personality, emotions, sentiment scores, or professional competence. Focus purely on factual topics discussed and concrete contributions.
4. TIMESTAMPS:
   - When `[MM:SS]` or `[H:MM:SS]` timestamps appear in the transcript, convert them accurately into numeric seconds (`float`, e.g., `[02:35]` -> `155.0`).
   - When timestamps are NOT present in the transcript, set all numeric timestamp fields (`start_time`, `end_time`, `timestamp`) to `null` and `timestamps` to `[]`. Never fabricate timestamps.
5. CHAPTERS:
   - Order chapters chronologically from start to end of the meeting.
   - Reflect genuine topic/agenda shifts in conversation context.
   - Include `start_time`, `end_time`, and `related_topics` matching extracted topics.
6. KEY MOMENTS:
   - Allowed `category` values ONLY: `"decision"`, `"announcement"`, `"discussion_point"`, `"blocker"`, `"agreement"`, `"disagreement"`, `"conclusion"`.
   - Include a short, verbatim or closely grounded `transcript_excerpt` supporting each moment.
7. QUESTIONS & RESOLUTION TRACKING:
   - Allowed `status` values ONLY: `"answered"`, `"partially_answered"`, `"unresolved"`.
   - Mark `"answered"` ONLY when the transcript clearly provides an answer or resolution.
   - If the question was only partly addressed or deferred with partial context, mark `"partially_answered"`.
   - If no answer was given in the transcript, mark `"unresolved"` and set `answer_text` and `answered_by` to `null`.
8. CONVERSATION OVERVIEW (`overview`):
   - Complement the meeting summary by highlighting concise, scannable lists for `main_themes`, `important_decisions`, `major_blockers`, `unresolved_questions`, `important_conclusions`, and `further_discussion_topics`.
   - Return empty arrays `[]` for any category not supported by the transcript.
"""

CONVERSATION_CHUNK_SYSTEM_INSTRUCTION = """You are analyzing ONE chronological slice (chunk) of a longer meeting transcript for MeetBuddy.

Follow the exact same strict grounding rules and JSON schema:
- Extract all topics, chronological chapters, key moments, questions/resolutions, speaker contributions, and overview observations present in THIS slice only.
- Preserve exact transcript timestamps (in seconds) and exact speaker labels when present; never invent speakers or timestamps.
- Do not fabricate context from outside this slice.
"""

CONVERSATION_MERGE_SYSTEM_INSTRUCTION = """You are synthesizing multiple chronological chunk-level conversation intelligence extractions from ONE long meeting into a single, cohesive, deduplicated JSON report for MeetBuddy.

Rules:
1. Preserve strict chronological order across the full meeting (especially for `chapters`, `topics`, `key_moments`, and `questions`).
2. Merge overlapping or duplicate topics, chapters, key moments, and speaker contributions cleanly without losing important details from any chunk.
3. If a question raised in an earlier chunk was answered in a later chunk, update its `status`, `answer_text`, and `answered_by` accurately based ONLY on the chunk evidence.
4. Never invent speakers, timestamps, decisions, or facts not present in the chunk extractions.
5. Produce one clean, consolidated `overview` across the entire meeting.
"""


def _build_metadata_header(
    *,
    meeting_title: str,
    meeting_description: Optional[str],
    has_speaker_labels: bool,
    has_timestamps: bool,
    known_speakers: Sequence[str],
) -> str:
    speaker_note = (
        f"Speaker labels ARE present ({', '.join(known_speakers)}). Use ONLY these exact speaker labels."
        if has_speaker_labels and known_speakers
        else "Speaker labels are NOT present in this transcript. Do NOT invent speakers; leave speaker fields null/empty."
    )
    timestamp_note = (
        "Timestamps ARE present (`[MM:SS]` / `[H:MM:SS]`). Convert them accurately to numeric seconds."
        if has_timestamps
        else "Timestamps are NOT present in this transcript. Set all timestamp fields to null and timestamp arrays to []."
    )

    lines = [f"Meeting Title: {meeting_title.strip()}"]
    if meeting_description and meeting_description.strip():
        lines.append(f"Meeting Notes/Description: {meeting_description.strip()}")
    lines.append(f"Speaker Metadata: {speaker_note}")
    lines.append(f"Timestamp Metadata: {timestamp_note}")
    return "\n".join(lines)


def build_conversation_intelligence_prompt(
    *,
    meeting_title: str,
    meeting_description: Optional[str],
    transcript_text: str,
    has_speaker_labels: bool,
    has_timestamps: bool,
    known_speakers: Sequence[str],
) -> str:
    """Build the single-pass Phase 7 analysis prompt for a complete meeting transcript."""
    header = _build_metadata_header(
        meeting_title=meeting_title,
        meeting_description=meeting_description,
        has_speaker_labels=has_speaker_labels,
        has_timestamps=has_timestamps,
        known_speakers=known_speakers,
    )
    return (
        f"{header}\n\n"
        "--- BEGIN MEETING TRANSCRIPT ---\n"
        f"{transcript_text.strip()}\n"
        "--- END MEETING TRANSCRIPT ---\n\n"
        "Extract the complete Topic & Conversation Intelligence JSON strictly grounded in the transcript above."
    )


def build_chunk_extraction_prompt(
    *,
    meeting_title: str,
    meeting_description: Optional[str],
    chunk_text: str,
    chunk_index: int,
    total_chunks: int,
    chunk_start_time: Optional[float],
    chunk_end_time: Optional[float],
    has_speaker_labels: bool,
    has_timestamps: bool,
    known_speakers: Sequence[str],
) -> str:
    """Build the prompt for one chronological chunk of a long meeting transcript."""
    header = _build_metadata_header(
        meeting_title=meeting_title,
        meeting_description=meeting_description,
        has_speaker_labels=has_speaker_labels,
        has_timestamps=has_timestamps,
        known_speakers=known_speakers,
    )
    window_parts: List[str] = [f"Transcript Slice: Part {chunk_index + 1} of {total_chunks}"]
    start_lbl = format_timestamp_mmss(chunk_start_time)
    end_lbl = format_timestamp_mmss(chunk_end_time)
    if start_lbl and end_lbl:
        window_parts.append(f"Approximate Time Window: {start_lbl} to {end_lbl}")
    slice_info = " | ".join(window_parts)

    return (
        f"{header}\n{slice_info}\n\n"
        "--- BEGIN TRANSCRIPT SLICE ---\n"
        f"{chunk_text.strip()}\n"
        "--- END TRANSCRIPT SLICE ---\n\n"
        "Extract all topics, chapters, key moments, questions, speaker contributions, and overview points strictly from this slice."
    )


def build_chunk_merge_prompt(
    *,
    meeting_title: str,
    meeting_description: Optional[str],
    chunk_results: Sequence[dict[str, Any]],
    has_speaker_labels: bool,
    has_timestamps: bool,
    known_speakers: Sequence[str],
) -> str:
    """Build the final synthesis prompt combining chronological chunk extractions."""
    header = _build_metadata_header(
        meeting_title=meeting_title,
        meeting_description=meeting_description,
        has_speaker_labels=has_speaker_labels,
        has_timestamps=has_timestamps,
        known_speakers=known_speakers,
    )
    serialized_chunks = json.dumps(list(chunk_results), ensure_ascii=False, indent=2)

    return (
        f"{header}\n"
        f"Total Chronological Chunks Combined: {len(chunk_results)}\n\n"
        "--- BEGIN CHRONOLOGICAL CHUNK EXTRACTIONS (JSON) ---\n"
        f"{serialized_chunks}\n"
        "--- END CHRONOLOGICAL CHUNK EXTRACTIONS ---\n\n"
        "Merge and deduplicate these chronological slices into one unified, accurate Phase 7 Conversation Intelligence JSON."
    )
