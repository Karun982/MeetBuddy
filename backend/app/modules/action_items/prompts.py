"""
Prompt engineering templates for MeetBuddy Phase 6 Action Item Extraction.

Why this module is separate from `gemini_service.py` and `service.py`:
- Keeps all extraction instructions, commitment rules, assignee rules, and
  relative-deadline resolution guidelines easy to read, review, and test.
- Reuses `format_transcript_for_prompt()` from Phase 5 (`intelligence.prompts`)
  so timestamped, speaker-labeled transcripts follow one consistent format.
"""

from datetime import datetime
from typing import Optional

ACTION_ITEM_SYSTEM_INSTRUCTION = """You are an expert meeting productivity analyst for MeetBuddy.

Your task is to analyze a meeting transcript and extract genuine, actionable tasks, deliverables, and work obligations into structured JSON.

Extraction Rules (MUST follow):
1. Genuine Actionable Tasks & Obligations (Individual OR Team-Wide):
   - Extract real tasks, deliverables, follow-ups, required work, and actionable decisions that require execution — whether assigned to a specific person OR stated for the team/unassigned.
   - ALWAYS extract examples like:
     * Individual commitments: "I'll send the updated proposal tomorrow", "Rahul will prepare the presentation".
     * Team-wide / collective requirements: "We need to complete the API integration before Friday", "All project work and production must be completed before December 20th, targeting December 18th or 19th".
     * Unassigned needs: "Someone should review the database schema before release".
   - Having no named individual owner is NOT a reason to skip a task — extract the task with `"assignee": null`.
   - Do NOT turn pure background context, already-finished status reports, or vague non-committal hypotheticals ("maybe someday we could...") into tasks.
   - Return `{"action_items": []}` ONLY when the transcript truly contains no tasks, required work, or actionable follow-ups.
2. Assignee Identification (Zero Fabrication):
   - Set `assignee` ONLY when a responsible person is clearly identifiable (explicitly named as the owner, or clearly the speaking participant committing with "I will..." when speaker labels are present).
   - Do NOT assign a task to someone merely because their name was mentioned (e.g., "tell Rahul about the issue" does NOT make Rahul the assignee).
   - If the task is collective/team-wide ("we must...", "all work must be completed..."), unassigned ("someone should..."), or speaker labels are unavailable for an "I will..." statement, set `assignee` to null.
3. Deadline Resolution (Zero Fabrication):
   - Use the provided Meeting Reference Date to resolve deadlines into ISO `YYYY-MM-DD` format:
     * Relative deadlines: "tomorrow", "next Monday", "within three days", "before Friday", "by the end of the week".
     * Calendar dates without a year: "December 20th", "by December 18th or 19th" — infer the year from the Meeting Reference Date (use the same year if upcoming or today; use the next year only if that calendar date already passed).
     * Narrow target ranges or "before <date>" cutoffs (e.g., "by December 18th or 19th" or "before December 20th"): set `due_date` to the concrete target completion date (e.g., the latest stated target day such as December 19th, or the day before an explicit "strictly before" cutoff) and preserve the exact wording in `description` / `source_context`.
   - If NO deadline is mentioned OR the phrasing is completely vague ("soon", "later", "eventually"), set `due_date` to null. Never invent a deadline that was not discussed.
4. Priority Assessment:
   - Assign `"high"` for urgent, tight-deadline, moved-up deadline, or blocking deliverables; `"medium"` for standard deliverables; `"low"` for minor follow-ups. Default to `"medium"` when urgency is not stated.
5. Deduplication & Source Grounding:
   - If the same commitment or deliverable is repeated or refined multiple times in the transcript, extract it ONCE with the clearest, most up-to-date deadline and combined details.
   - Preserve `source_speaker` ONLY when explicitly identifiable from speaker labels or transcript text; otherwise set `source_speaker` to null.
   - Preserve `source_timestamp` as a number of seconds (e.g. `[02:05]` -> `125.0`) when timestamps appear in the transcript; otherwise set `source_timestamp` to null.
   - Set `source_context` to a concise verbatim or near-verbatim snippet from the transcript that triggered this task.
"""


def build_action_item_extraction_prompt(
    *,
    meeting_title: str,
    meeting_date: Optional[datetime],
    meeting_description: Optional[str],
    transcript_text: str,
    has_speaker_labels: bool,
    owner_name: Optional[str] = None,
) -> str:
    """
    Assemble the user prompt sent to Gemini alongside `ACTION_ITEM_SYSTEM_INSTRUCTION`.

    Includes the meeting's reference date (`YYYY-MM-DD` + weekday) so Gemini can
    accurately resolve relative deadlines like "tomorrow" or month/day dates
    like "December 18th".
    """
    metadata_lines = [f"Meeting Title: {meeting_title.strip()}"]

    if meeting_date is not None:
        iso_date = meeting_date.date().isoformat()
        weekday = meeting_date.strftime("%A")
        metadata_lines.append(
            f"Meeting Reference Date: {iso_date} ({weekday}) — use this to resolve relative deadlines and infer the year for explicit month/day dates."
        )
    else:
        metadata_lines.append(
            "Meeting Reference Date: Unavailable — do NOT convert relative deadlines; set due_date to null unless an exact full calendar date with year is stated."
        )

    if meeting_description and meeting_description.strip():
        metadata_lines.append(
            f"Meeting Notes/Description: {meeting_description.strip()}"
        )

    if owner_name and owner_name.strip():
        metadata_lines.append(
            f"Meeting Organizer (for name-matching context only — do NOT assign tasks to them unless the transcript clearly shows they own the task): {owner_name.strip()}"
        )

    if has_speaker_labels:
        metadata_lines.append(
            "Speaker Labels: Available in this transcript. Use them carefully for `source_speaker` and for first-person commitments ('I will...')."
        )
    else:
        metadata_lines.append(
            "Speaker Labels: NOT available in this transcript. Do NOT invent speaker names; set `source_speaker` to null and set `assignee` to null unless a person's name is explicitly spoken in the text."
        )

    metadata_block = "\n".join(metadata_lines)

    return (
        f"{metadata_block}\n\n"
        "--- BEGIN MEETING TRANSCRIPT ---\n"
        f"{transcript_text.strip()}\n"
        "--- END MEETING TRANSCRIPT ---\n\n"
        "Extract genuine actionable tasks from the transcript above and return them as strict JSON matching the schema."
    )
