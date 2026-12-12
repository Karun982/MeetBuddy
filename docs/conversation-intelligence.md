# MeetBuddy — Phase 7: Topic & Conversation Intelligence

Phase 7 expands MeetBuddy's `intelligence` module (`backend/app/modules/intelligence/`) with normalized, transcript-grounded **Topic & Conversation Intelligence** powered by **Google Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`) via the shared `GeminiSummarizationService`.

> **Boundary Note:** Phase 5 (`MeetingSummary` and `/summary*` endpoints) remains fully intact and backward-compatible. Phase 7 adds normalized intelligence tables, deterministic speaker analytics, long-transcript chunking, and the `/intelligence*` endpoints alongside it.

---

## 1. Architecture Overview

```text
Browser (Meeting Details — /meetings/[id] -> "Intelligence" tab)
  │  POST /api/v1/meetings/{id}/intelligence/generate (or /regenerate)
  │  GET  /api/v1/meetings/{id}/intelligence[/{topics|chapters|key-moments|questions|speakers}]
  ▼
FastAPI Router (`backend/app/modules/intelligence/router.py`)
  │  • Bearer JWT auth + UUID validation + user ownership (`get_owned_meeting`)
  ▼
Conversation Service (`backend/app/modules/intelligence/conversation_service.py`)
  │  1. Loads canonical Phase 4 `Transcript` + ordered `TranscriptSegment` rows (`completed`)
  │  2. Computes deterministic SHA-256 `transcript_fingerprint` & speaker participation
  │     metrics (`backend/app/modules/intelligence/speaker_metrics.py`)
  │  3. On `/generate`: reuses stored `MeetingIntelligence` if `transcript_fingerprint`
  │     matches (`reused_existing=true`, 0 Gemini calls)
  │  4. On miss, stale transcript, or `/regenerate`: runs single-pass or chunk-and-merge
  │     Gemini analysis (`gemini_service.py` + `conversation_prompts.py`)
  │  5. Runs `enforce_transcript_grounding()` (`conversation_schemas.py`)
  ▼
SQLite Persistence (Alembic `0007_create_conversation_intelligence_tables.py`)
  │  • Parent: `meeting_intelligence` (1-to-1 with `meetings`, `UNIQUE(meeting_id)`)
  │  • Children: `meeting_topics`, `meeting_chapters`, `meeting_key_moments`,
  │              `meeting_questions`, `meeting_speaker_insights`
  │  • Regeneration clears child collections and flushes deletes before inserting new
  │    ordered rows in a single atomic transaction (zero duplicates)
  ▼
ConversationIntelligencePanel (`frontend/src/components/intelligence/ConversationIntelligencePanel.tsx`)
  • 6 sub-tabs: Overview, Topics, Chapters, Key Moments, Questions, Speakers
  • Reuses `handleSeekToTimestamp` and `externalSearchRequest` for transcript/player sync
```

---

## 2. Database Models & Migration (`0007`)

Migration: `backend/alembic/versions/0007_create_conversation_intelligence_tables.py` (`revision = "0007_conversation_intelligence"`, `down_revision = "0006_participants_chapters"`).

| Table | ORM Class | Key Columns & Constraints |
|---|---|---|
| `meeting_intelligence` | `MeetingIntelligence` | `id`, `meeting_id` (`UNIQUE`, FK `CASCADE`), `user_id` (FK `CASCADE`), `model_name`, `transcript_fingerprint`, `has_speaker_labels`, `has_timestamps`, `timing_precision` (`exact` \| `estimated` \| `unavailable`), `main_themes`, `important_decisions`, `major_blockers`, `unresolved_questions`, `important_conclusions`, `further_discussion_topics`, `generated_at`, `created_at`, `updated_at` |
| `meeting_topics` | `MeetingTopic` | `intelligence_id` (FK `CASCADE`), `meeting_id` (FK `CASCADE`), `sequence_number` (`UNIQUE(intelligence_id, sequence_number)`), `title`, `description`, `subtopics` (JSON), `speakers` (JSON), `start_time`, `end_time`, `timestamps` (JSON) |
| `meeting_chapters` | `MeetingChapterRecord` | `intelligence_id` (FK `CASCADE`), `meeting_id` (FK `CASCADE`), `sequence_number` (`UNIQUE(intelligence_id, sequence_number)`), `title`, `description`, `start_time`, `end_time`, `related_topics` (JSON) |
| `meeting_key_moments` | `MeetingKeyMoment` | `intelligence_id` (FK `CASCADE`), `meeting_id` (FK `CASCADE`), `sequence_number`, `title`, `explanation`, `category` (`decision`, `announcement`, `discussion_point`, `blocker`, `agreement`, `disagreement`, `conclusion`), `speaker`, `timestamp`, `transcript_excerpt` |
| `meeting_questions` | `MeetingQuestion` | `intelligence_id` (FK `CASCADE`), `meeting_id` (FK `CASCADE`), `sequence_number`, `question_text`, `asked_by`, `timestamp`, `status` (`answered`, `unresolved`, `partially_answered`), `answer_text`, `answered_by` |
| `meeting_speaker_insights` | `MeetingSpeakerInsight` | `intelligence_id` (FK `CASCADE`), `meeting_id` (FK `CASCADE`), `sequence_number`, `speaker_name` (`UNIQUE(intelligence_id, speaker_name)`), `segment_count`, `speaking_duration_seconds`, `speaking_percentage`, `duration_is_estimated`, `main_topics` (JSON), `key_contributions` (JSON) |

---

## 3. Gemini Processing & Long-Transcript Chunking

1. **Structured Schema (`gemini_service.py`):** `build_conversation_intelligence_response_schema()` defines an explicit OpenAPI `types.Schema` for `GeminiConversationIntelligenceOutput` and validates responses via `parse_and_validate_conversation_intelligence_payload()`, reusing `GeminiSummarizationService.generate_structured_json()` (timeout + retry backoff on `408`, `429`, and `5xx`).
2. **Long-Transcript Chunking (`speaker_metrics.py` & `gemini_service.py`):**
   - `format_transcript_lines()` preserves speaker labels and `[MM:SS]` timestamps (or splits unsegmented `full_text` into lines/sentences).
   - `chunk_formatted_transcript()` splits along line/segment boundaries using `DEFAULT_CHUNK_MAX_CHARS = 24000` and `DEFAULT_CHUNK_OVERLAP_LINES = 4` so long transcripts are never silently truncated.
   - Single-chunk transcripts run in one pass (`CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION`). Multi-chunk transcripts extract each chronological slice (`CONVERSATION_CHUNK_SYSTEM_INSTRUCTION`) and synthesize them into one deduplicated, chronologically ordered result (`CONVERSATION_MERGE_SYSTEM_INSTRUCTION`).
3. **Transcript Grounding (`conversation_schemas.py`):**
   - `enforce_transcript_grounding()` strips hallucinated speaker names when `has_speaker_labels=False` (or normalizes to real `known_speakers` when present) and clears fabricated timestamps when `has_timestamps=False`.
   - `QuestionExtractionItem` downgrades `"answered"` questions with empty `answer_text` to `"unresolved"`.
   - `GeminiConversationIntelligenceOutput` sorts chapters chronologically and backfills `overview.main_themes` / `overview.unresolved_questions` if omitted.

---

## 4. Deterministic Speaker Metric Calculations

Implemented purely in `backend/app/modules/intelligence/speaker_metrics.py` (never delegated to the LLM):

- **No speaker labels (`has_speaker_labels=False`):** `compute_speaker_participation()` returns `[]` and never invents speaker identities.
- **Exact (`timing_precision="exact"`):** When every non-empty segment has both `start_time` and `end_time > start_time`, speaking duration is `sum(end_time - start_time)` with `duration_is_estimated=False`.
- **Estimated (`timing_precision="estimated"`):** When `end_time` is partially or fully absent and segments have `start_time` values (or `transcript_duration`), each missing segment duration is estimated from the gap to the next timestamped segment (or `transcript_duration`), capped at `MAX_ESTIMATED_SEGMENT_SECONDS = 60.0` with `duration_is_estimated=True`.
- **Unavailable (`timing_precision="unavailable"`):** When timestamps are insufficient, `segment_count` is still computed deterministically while `speaking_duration_seconds` and `speaking_percentage` remain `null`.
- LLM-extracted qualitative `main_topics` and `key_contributions` are merged onto these deterministic speaker rows by `conversation_service._merge_speaker_rows()`.

---

## 5. Phase 7 REST API Endpoints

All routes require `Authorization: Bearer <token>` and verify meeting ownership via `get_owned_meeting`:

| Method | Endpoint | Behavior |
|---|---|---|
| `POST` | `/api/v1/meetings/{meeting_id}/intelligence/generate` | Generates and persists Phase 7 intelligence (`200`); reuses stored snapshot with `reused_existing=true` if `transcript_fingerprint` is unchanged |
| `POST` | `/api/v1/meetings/{meeting_id}/intelligence/regenerate` | Forces a fresh Gemini run and atomically replaces child records without duplicates (`200`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence` | Returns the consolidated 6-section payload plus `is_stale` detection (`200`, `404` if not yet generated) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/topics` | Returns extracted topics (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/chapters` | Returns chronological chapters (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/key-moments` | Returns categorized key moments (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/questions` | Returns tracked questions plus `answered_count`, `partially_answered_count`, and `unresolved_count` (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/speakers` | Returns deterministic speaker insights plus `has_speaker_labels`, `has_timestamps`, and `timing_precision` (`200`, `404`) |
