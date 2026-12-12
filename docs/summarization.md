# MeetBuddy — Phase 5: AI-Powered Meeting Summarization Documentation

Phase 5 integrates **Google Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`) via the official **`google-genai`** Python SDK to generate structured, strictly transcript-grounded meeting summaries from MeetBuddy's stored Phase 4 transcripts.

> **Important Boundary:** Gemini is used strictly for understanding and summarizing stored transcripts. Speech-to-text transcription continues to be handled exclusively by Phase 4's **Groq Whisper** and **AssemblyAI** providers.

---

## 1. Summarization Architecture

```text
Browser (Meeting Details — /meetings/[id])
  │  POST /api/v1/meetings/{id}/summary/generate   (or /regenerate)
  ▼
FastAPI Router (`backend/app/modules/intelligence/router.py`)
  │  • Bearer JWT auth + UUID validation + user ownership (`get_owned_meeting`)
  ▼
Summarization Service (`backend/app/modules/intelligence/service.py`)
  │  1. Fetches canonical Phase 4 `Transcript` + ordered `TranscriptSegment` rows
  │  2. Verifies transcript is `completed` and non-empty (`400` otherwise)
  │  3. Formats transcript preserving speaker labels & `[MM:SS]` timestamps
  │     (`backend/app/modules/intelligence/prompts.py`)
  ▼
Gemini Service (`backend/app/modules/intelligence/gemini_service.py`)
  │  • Initializes official `google.genai.Client` with `GEMINI_API_KEY` & ms timeout
  │  • Calls `client.models.generate_content(model=GEMINI_MODEL, ...)` with
  │    `response_mime_type="application/json"` & `response_schema=GeminiSummaryOutput`
  │  • Retries transient errors (`429`, `5xx`, timeouts) with exponential backoff
  │  • Strictly validates response against `GeminiSummaryOutput` Pydantic schema
  ▼
SQLite Persistence (`meeting_summaries` table — Alembic `0004`)
  │  • One canonical summary row per meeting (`UNIQUE(meeting_id)`)
  │  • Regenerating updates the existing row in place (zero duplicates)
  ▼
MeetingSummaryPanel (`frontend/src/components/intelligence/MeetingSummaryPanel.tsx`)
  • Displays Overview, Key Points, Detailed Summary sections, and Decisions Made
  • Persists across page reloads and supports one-click Regenerate Summary
```

---

## 2. Structured JSON Output Contract

Gemini returns strict JSON validated by `GeminiSummaryOutput` (`backend/app/modules/intelligence/schemas.py`):

```json
{
  "overview": "Concise paragraph explaining purpose, major discussion areas, and outcome.",
  "detailed_summary": [
    {
      "heading": "Discussion Topic Heading",
      "content": "Detailed explanation of viewpoints, shared facts, and conclusions."
    }
  ],
  "key_points": [
    "Clear, concise takeaway 1",
    "Clear, concise takeaway 2"
  ],
  "decisions": [
    {
      "description": "Explicit decision agreed upon in the meeting",
      "context": "Relevant discussion context behind the decision",
      "speaker": "Speaker A"
    }
  ]
}
```

### Anti-Hallucination & Grounding Safeguards (`prompts.py` & `schemas.py`)
- System instructions live in `backend/app/modules/intelligence/prompts.py`, separate from SDK code.
- Summaries are grounded strictly in the supplied transcript; Gemini is instructed never to fabricate facts, dates, speakers, or decisions.
- When a transcript comes from a non-diarized provider (e.g., Groq Whisper), the prompt explicitly informs Gemini that speaker labels are unavailable so `decision.speaker` remains `null`.
- Placeholder strings (`"unknown"`, `"n/a"`, `"none"`, blank strings) are normalized to `null` by Pydantic validators before saving.
- If no explicit decision was made in the meeting, `decisions` is saved as an empty array `[]`.

---

## 3. Database Schema (`0004_create_meeting_summaries_table.py`)

Table: **`meeting_summaries`** (1-to-1 with `meetings` via `UNIQUE(meeting_id)`):

| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique summary identifier |
| `meeting_id` | `String(36)` | `UNIQUE`, FK → `meetings.id` (`ON DELETE CASCADE`), Indexed | One canonical summary per meeting |
| `user_id` | `String(36)` | FK → `users.id` (`ON DELETE CASCADE`), Indexed | Owning user for scoped queries |
| `model_name` | `String(64)` | Nullable | Gemini model used (`gemini-3.5-flash-lite`) |
| `overview` | `Text` | `NOT NULL` | Concise meeting overview |
| `detailed_summary` | `JSON` | `NOT NULL` | List of `{heading, content}` objects |
| `key_points` | `JSON` | `NOT NULL` | List of key takeaway strings |
| `decisions` | `JSON` | `NOT NULL` | List of `{description, context, speaker}` objects |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Initial generation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last regeneration timestamp |

---

## 4. REST API Endpoints

All endpoints live under `/api/v1` and reuse `get_owned_meeting` (`401` unauthenticated, `400` invalid UUID, `404` non-existent or another user's meeting):

| Method | Endpoint | Success | Error Cases | Description |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/meetings/{meeting_id}/summary/generate` | `201` | `400` no/incomplete transcript, `409` already exists, `502`/`503`/`504` Gemini error | Generate and save a new structured AI summary |
| `GET` | `/api/v1/meetings/{meeting_id}/summary` | `200` | `404` summary not generated yet | Retrieve the saved summary for a meeting |
| `POST` | `/api/v1/meetings/{meeting_id}/summary/regenerate` | `200` | `400` no/incomplete transcript, `502`/`503`/`504` Gemini error | Regenerate and update the canonical summary in place |

---

## 5. Configuration & Running Locally

1. Install backend dependencies (includes `google-genai`):
   ```bash
   cd backend
   source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Add your Gemini API key to `backend/.env` (never commit `.env` or keys to Git):
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   GEMINI_TIMEOUT_SECONDS=60
   GEMINI_MAX_RETRIES=2
   ```
3. Run Alembic migration `0004`:
   ```bash
   alembic upgrade head
   ```
4. Run automated unit & API tests (mocked Gemini — zero quota consumed):
   ```bash
   pytest -v
   ```
5. Run the real live Gemini 3.5 Flash-Lite integration test (requires valid `GEMINI_API_KEY` in `backend/.env`):
   ```bash
   RUN_LIVE_GEMINI_TESTS=1 pytest -v tests/test_summaries.py -k live
   ```
6. Run the automated frontend summary panel tests from the repository root:
   ```bash
   npx tsx --test frontend/tests/meetingSummaryPanel.test.tsx
   ```

