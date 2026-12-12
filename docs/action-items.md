# MeetBuddy — Phase 6: Action Item Detection & Task Management Documentation

Phase 6 introduces **AI-Powered Action Item Detection** and a centralized **Task Management (To-Do) System** backed by an independent SQLite `action_items` table.

> **Architecture Principle:** Action items are stored as first-class database records in `action_items`—never embedded only inside `meeting_summaries` JSON. Both AI-extracted tasks and manually created tasks share the same lifecycle, filters, and ownership protections.

---

## 1. Action Item Extraction Pipeline

Phase 6 **reuses the existing Phase 5 Gemini 3.5 Flash-Lite client** (`GeminiSummarizationService` in `backend/app/modules/intelligence/gemini_service.py`) without creating a second Gemini client:

```text
Browser (Meeting Details — /meetings/[id])
  │  POST /api/v1/meetings/{id}/action-items/extract
  ▼
FastAPI Router (`backend/app/modules/action_items/router.py`)
  │  • Bearer JWT auth + UUID validation + user ownership (`get_owned_meeting`)
  ▼
Action Items Service (`backend/app/modules/action_items/service.py`)
  │  1. Fetches canonical Phase 4 `Transcript` + ordered `TranscriptSegment` rows
  │  2. Verifies transcript is `completed` and non-empty (`400` otherwise)
  │  3. Builds grounded extraction prompt (`prompts.py`) with meeting date + weekday
  │     so relative deadlines ("tomorrow", "next Monday") resolve accurately
  ▼
Shared Gemini Client (`backend/app/modules/intelligence/gemini_service.py`)
  │  • Calls `generate_structured_json()` with explicit `types.Schema`
  │  • Validates output strictly via `GeminiActionItemsOutput` Pydantic schema
  ▼
Deduplication & Assignee Resolution (`backend/app/modules/action_items/utils.py`)
  │  • Maps extracted assignee to `assignee_user_id` when reliably matched;
  │    preserves raw assignee text otherwise (never invents assignees)
  │  • Skips duplicates against existing tasks on the same meeting and within
  │    the same extraction batch (never deletes manual tasks or overwrites edits)
  ▼
SQLite Persistence (`action_items` table — Alembic `0005_action_items`)
  │  • Persists new AI tasks with `source_type="ai_generated"`, `source_speaker`,
  │    `source_timestamp`, and `source_context`
  ▼
Frontend Integration
  • Meeting Details (`/meetings/[id]`): `MeetingActionItemsPanel`
  • Centralized To-Do Dashboard (`/tasks`): `TasksDashboardView`
```

---

## 2. Structured Gemini Output & Anti-Hallucination Rules

Gemini returns strict JSON validated by `GeminiActionItemsOutput` (`backend/app/modules/action_items/schemas.py`):

```json
{
  "action_items": [
    {
      "title": "Prepare the project proposal",
      "description": "Prepare and share the updated project proposal.",
      "assignee": "Rahul",
      "due_date": "2026-12-15",
      "priority": "medium",
      "source_speaker": "Rahul",
      "source_timestamp": 125.5,
      "source_context": "I will prepare the updated proposal by Tuesday."
    }
  ]
}
```

### Grounding & Validation Safeguards
- **Genuine commitments only:** General discussion points and vague ideas are ignored; if no concrete tasks exist, Gemini returns `{"action_items": []}`.
- **No fabricated assignees:** Placeholder values (`"unknown"`, `"unassigned"`, `"tbd"`, `"n/a"`, blank strings) are normalized to `null`. When a speaker label is unavailable (e.g., Groq Whisper transcripts), Gemini is instructed not to invent speaker names.
- **No fabricated deadlines:** Relative phrases (`"tomorrow"`, `"next Monday"`) are resolved strictly against the meeting's reference date into `YYYY-MM-DD`. Ambiguous or unparsable date strings are normalized to `null`.
- **Safe duplicate handling:** Repeated extractions compare normalized titles and meaningful token overlap against existing tasks for the same meeting—skipping likely duplicates without deleting manual tasks or overwriting user edits.

---

## 3. AI-Generated vs. Manual Tasks

| Capability | AI-Generated (`source_type="ai_generated"`) | Manual (`source_type="manual"`) |
| :--- | :--- | :--- |
| **Created via** | `POST /api/v1/meetings/{meeting_id}/action-items/extract` | `POST /api/v1/action-items` |
| **Transcript required?** | Yes (completed Phase 4 transcript) | No (works on untranscribed meetings or standalone) |
| **Meeting link (`meeting_id`)** | Required (source meeting) | Optional (`null` allowed for standalone tasks) |
| **Transcript attribution** | Stores `source_speaker`, `source_timestamp`, `source_context` | `null` |
| **Editable & deletable?** | Yes (`PATCH` / `DELETE`), edits protected on re-extraction | Yes (`PATCH` / `DELETE`), preserved on re-extraction |

---

## 4. Database Schema (`0005_create_action_items_table.py`)

Table: **`action_items`**

| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique task identifier |
| `meeting_id` | `String(36)` | Nullable, FK → `meetings.id` (`ON DELETE CASCADE`), Indexed | Optional source meeting (null for standalone manual tasks) |
| `user_id` | `String(36)` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`), Indexed | Owning authenticated user |
| `title` | `String(255)` | `NOT NULL` | Concise actionable task title |
| `description` | `Text` | Nullable | Task details and deliverables |
| `assignee` | `String(120)` | Nullable | Extracted or manually entered owner name |
| `assignee_user_id` | `String(36)` | Nullable, FK → `users.id` (`ON DELETE SET NULL`), Indexed | Optional link when assignee matches an existing user |
| `due_date` | `Date` | Nullable, Indexed | Consistent ISO calendar date (`YYYY-MM-DD`) |
| `priority` | `String(16)` | `NOT NULL`, CHECK (`low`/`medium`/`high`), default `medium` | Task urgency level |
| `status` | `String(24)` | `NOT NULL`, CHECK (`pending`/`in_progress`/`completed`), default `pending` | Task lifecycle state |
| `source_type` | `String(24)` | `NOT NULL`, CHECK (`ai_generated`/`manual`) | Origin of the task |
| `source_speaker` | `String(120)` | Nullable | Transcript speaker label (AI tasks) |
| `source_timestamp` | `Float` | Nullable, CHECK (`>= 0`) | Transcript offset in seconds (AI tasks) |
| `source_context` | `Text` | Nullable | Supporting quote from transcript (AI tasks) |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Creation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last edit timestamp |

Composite indexes: `(user_id, status)`, `(user_id, due_date)`, `(meeting_id, user_id)`.

---

## 5. REST API Endpoints

All endpoints live under `/api/v1` and enforce Bearer JWT authentication (`401`), UUID validation (`400`), and per-user ownership isolation (`404` anti-IDOR):

| Method | Endpoint | Success | Query / Body Details | Description |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/meetings/{meeting_id}/action-items/extract` | `200` | No body required | Extract & deduplicate AI action items from a completed transcript |
| `GET` | `/api/v1/meetings/{meeting_id}/action-items` | `200` | — | List all tasks associated with a meeting + status counts |
| `POST` | `/api/v1/action-items` | `201` | `{title, description?, assignee?, due_date?, priority?, meeting_id?}` | Create a manual task (with or without a meeting) |
| `GET` | `/api/v1/action-items` | `200` | `?status=&priority=&assignee=&meeting_id=&due_date=&due_before=&due_after=&overdue=true&no_due_date=true` | List authenticated user's tasks with multi-criteria filtering + global overview counts |
| `PATCH` | `/api/v1/action-items/{task_id}` | `200` | Partial `{title?, description?, assignee?, due_date?, priority?, status?}` (`null` clears optional fields) | Edit task fields or update status |
| `DELETE` | `/api/v1/action-items/{task_id}` | `200` | — | Permanently delete an owned task |

---

## 6. Frontend Integration

- **Meeting Details (`/meetings/[id]`):** `MeetingActionItemsPanel` sits directly below `MeetingSummaryPanel` in the light workspace. Users can trigger **Extract Action Items** once a transcript is ready (disabled with guidance otherwise), click **Add Task** at any time, toggle completion checkboxes, change status (`Pending`, `In Progress`, `Completed`), edit details, or delete tasks with inline confirmation.
- **Centralized To-Do Dashboard (`/tasks`):** Accessible via **Tasks** in the left workspace sidebar. Displays four clickable overview KPI cards (`Total Tasks`, `Pending`, `In Progress`, `Completed`), status/priority/due-date/meeting/assignee filters, clickable links back to each task's source meeting, and manual task creation/editing.

---

## 7. Running Migrations & Automated Tests Locally

1. Apply Alembic migration `0005` inside `backend/`:
   ```bash
   cd backend
   source venv/bin/activate
   alembic upgrade head
   ```
2. Run the automated mocked backend test suite (zero Gemini quota consumed):
   ```bash
   pytest -v tests/test_action_items.py
   ```
3. Run the opt-in live Gemini 3.5 Flash-Lite integration test (requires `GEMINI_API_KEY` in `backend/.env`):
   ```bash
   RUN_LIVE_GEMINI_TESTS=1 pytest -v tests/test_action_items.py -k live
   ```
4. Run the automated frontend test suite from the repository root:
   ```bash
   npx tsx --test frontend/tests/actionItems.test.tsx
   ```
