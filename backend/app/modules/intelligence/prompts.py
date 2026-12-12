"""
Prompt engineering templates and transcript formatting for MeetBuddy Phase 5.

Why prompts live in a separate module:
- Keeps AI instructions cleanly separated from Gemini SDK transport code
  (`gemini_service.py`) and database orchestration (`service.py`).
- Makes it easy to audit, test, and refine grounding rules without touching
  HTTP error handling or database persistence.
"""

from typing import Optional, Protocol, Sequence

# System instructions enforcing strict transcript grounding and zero hallucination
SUMMARY_SYSTEM_INSTRUCTION = """You are an expert meeting analyst for MeetBuddy, a professional meeting intelligence platform.

Your task is to analyze a meeting transcript and produce an accurate, clear, well-structured JSON summary.

Strict Grounding Rules (MUST follow):
1. Base EVERY statement strictly on the provided meeting transcript. Do NOT fabricate facts, numbers, dates, deadlines, or external context.
2. Do NOT invent speaker names or speaker identities. Use speaker labels/names ONLY when they are explicitly present in the transcript. If speaker labels are unavailable or unclear, do not guess who spoke and set decision `speaker` to null.
3. Condense repetitive small talk, filler words, and circular phrasing while preserving important context, viewpoints, and conclusions.
4. Never present uncertain, speculative, or unresolved remarks as confirmed facts or completed decisions.
5. For `decisions`: include ONLY explicit decisions actually agreed upon in the transcript. If no explicit decision was made, return an empty list `[]`.
6. Follow the required JSON schema strictly:
   - `overview`: A concise paragraph (2-4 sentences) explaining what the meeting was about, its primary purpose, major discussion areas, and overall outcome.
   - `detailed_summary`: An array of meaningful topical sections (`heading` and `content`) explaining important discussions, main viewpoints, shared information, and conclusions reached. Reference speakers by label/name when present in the transcript.
   - `key_points`: A concise array of the most important points discussed (clear, standalone bullet strings).
   - `decisions`: An array of `{ "description", "context", "speaker" }` objects for explicit decisions made (`speaker` is null if not identifiable).
   - `topics`: A concise array of 2 to 8 short key discussion topic labels (2-5 words each) covering the major themes discussed in the transcript.
   - `chapters`: A chronological meeting outline array of `{ "title", "summary", "start_time" }` objects breaking the meeting into logical chapters. Set `start_time` to the approximate starting second (number) grounded in the transcript timestamps (`[MM:SS]` -> seconds), or `null` if timestamps are not present in the transcript. Do NOT invent timestamps.
"""


class TranscriptSegmentLike(Protocol):
    """Minimal structural interface satisfied by both ORM `TranscriptSegment` rows and test doubles."""

    text: str
    speaker_label: Optional[str]
    start_time: Optional[float]
    end_time: Optional[float]


def format_timestamp_mmss(seconds: Optional[float]) -> Optional[str]:
    """Convert a numeric timestamp in seconds to `[MM:SS]` or `[H:MM:SS]` for prompt context."""
    if seconds is None or seconds < 0:
        return None
    total_seconds = int(seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_transcript_for_prompt(
    *,
    full_text: Optional[str],
    segments: Sequence[TranscriptSegmentLike],
    has_speaker_labels: bool,
) -> str:
    """
    Convert the stored canonical transcript into a clean, readable text block
    preserving speaker labels and timestamps whenever available.

    - Supports diarized transcripts (e.g. AssemblyAI: `[00:12] Speaker A: ...`).
    - Supports non-diarized transcripts (e.g. Groq Whisper: `[00:12] ...`).
    - Falls back cleanly to `full_text` if a transcript has no segment rows.
    """
    lines: list[str] = []

    for segment in segments:
        cleaned_text = (segment.text or "").strip()
        if not cleaned_text:
            continue

        timestamp = format_timestamp_mmss(segment.start_time)
        time_prefix = f"[{timestamp}] " if timestamp is not None else ""

        speaker = (segment.speaker_label or "").strip() if has_speaker_labels else ""
        speaker_prefix = f"{speaker}: " if speaker else ""

        lines.append(f"{time_prefix}{speaker_prefix}{cleaned_text}")

    if lines:
        return "\n".join(lines)

    return (full_text or "").strip()


def build_summarization_user_prompt(
    *,
    meeting_title: str,
    meeting_description: Optional[str],
    transcript_text: str,
    has_speaker_labels: bool,
) -> str:
    """Assemble the user prompt sent to Gemini alongside `SUMMARY_SYSTEM_INSTRUCTION`."""
    speaker_note = (
        "Speaker labels ARE available in this transcript; reference them accurately where helpful."
        if has_speaker_labels
        else "Speaker labels are NOT available in this transcript; do NOT invent speaker names and set decision `speaker` to null."
    )

    metadata_lines = [f"Meeting Title: {meeting_title.strip()}"]
    if meeting_description and meeting_description.strip():
        metadata_lines.append(f"Meeting Notes/Description: {meeting_description.strip()}")
    metadata_lines.append(f"Speaker Information: {speaker_note}")

    metadata_block = "\n".join(metadata_lines)

    return (
        f"{metadata_block}\n\n"
        "--- BEGIN MEETING TRANSCRIPT ---\n"
        f"{transcript_text.strip()}\n"
        "--- END MEETING TRANSCRIPT ---\n\n"
        "Generate the structured JSON meeting summary strictly based on the transcript above."
    )
