# MeetBuddy — AI-Powered Meeting Intelligence Platform

**MeetBuddy** is an AI-powered meeting intelligence platform inspired by Fireflies.ai, built incrementally across a structured 12-phase roadmap.

### Completed Phases
- **Phase 1 — Foundation & Landing Page:** Responsive Fireflies-inspired landing page, FastAPI Modular Monolith (`/api/v1`), centralized Next.js ↔ FastAPI client, `/dev/health` connectivity checker, and SQLite + SQLAlchemy 2.0 + Alembic infrastructure.
- **Phase 2 — Authentication & User Management:** Full end-to-end authentication using **`bcrypt`** password hashing, **short-lived JWT access tokens** (15 minutes, kept in React memory only), **SHA-256-hashed rotating refresh tokens** stored in SQLite (`user_sessions`) and delivered via **`HttpOnly` cookies**, CSRF protection, user profile management (`/profile`), and reusable `<ProtectedRoute>` / `<GuestOnlyRoute>` guards.
- **Phase 3 — Meeting Management & Dashboard:** Protected personal workspace (`/dashboard` and `/meetings/[id]`), Fireflies-inspired sidebar & header shell, real-time per-user dashboard KPIs (`GET /api/v1/meetings/stats`), manual meeting creation, drag-and-drop audio/video recording upload with byte-level progress (`POST /api/v1/meetings/upload`), safe local disk storage (`backend/storage/meetings/{audio,video}/`), metadata editing, transactional deletion with disk cleanup, status filtering, and strict per-user ownership isolation.
- **Phase 4 — Transcription Engine:** Modular Speech-to-Text pipeline supporting **Groq Whisper** (`whisper-large-v3-turbo`) and **AssemblyAI** (`universal-2` with speaker diarization), FFmpeg video-to-audio extraction & size compression with automatic temp cleanup, canonical SQLite transcript + segment storage (`0003_create_transcripts_tables.py`), background job orchestration with live status polling, failure retry with provider switching, and an integrated Meeting Detail transcript viewer with instant **With / Without Speaker Labels** toggling (zero re-transcription).
- **Phase 5 — AI-Powered Meeting Summarization:** Structured meeting summarization powered by **Google Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`) via the official `google-genai` Python SDK. Uses strictly grounded prompts over stored Phase 4 transcripts (preserving speaker labels and timestamps), enforces Pydantic structured JSON validation (`overview`, `detailed_summary`, `key_points`, `decisions`), persists one canonical summary per meeting in SQLite (`0004_create_meeting_summaries_table.py`), supports in-place regeneration without duplicates, and integrates `MeetingSummaryPanel` directly into `/meetings/[id]`.
- **Phase 6 — Action Item Detection & Task Management:** AI-powered action item extraction reusing the Phase 5 Gemini 3.5 Flash-Lite client with dedicated extraction prompts, strict Pydantic validation, relative deadline resolution, assignee mapping, and duplicate detection (protecting manual tasks and user edits). Stores tasks independently in SQLite (`0005_create_action_items_table.py`), supports manual task creation, editing, deletion, status transitions (`pending`, `in_progress`, `completed`), multi-criteria filtering, an Action Items panel in `/meetings/[id]`, and a centralized To-Do dashboard at `/tasks`.
- **Phase 7 — Topic & Conversation Intelligence:** Normalized multi-table conversation intelligence (`0007_create_conversation_intelligence_tables.py`) extending `backend/app/modules/intelligence/` and the `/meetings/[id]` split-pane workspace with **Overview**, **Topics**, **Chapters**, **Key Moments**, **Questions & Resolutions**, and **Speaker Insights**. Includes SHA-256 transcript fingerprinting (smart reuse & staleness detection), chunk-and-merge Gemini 3.5 Flash-Lite processing for long transcripts, strict speaker/timestamp grounding, deterministic speaking-time analytics (`exact` / `estimated` / `unavailable`), atomic regeneration, and interactive transcript/player timestamp synchronization.
- **Phase 8 — Personal Meeting Notepad:** Per-user, per-meeting personal notepad (`0008_create_meeting_notes_table.py`, `meeting_notes` table with `UNIQUE(meeting_id, user_id)` and `ON DELETE CASCADE`) under `backend/app/modules/notepad/`, integrated as a **Notepad** tab in `/meetings/[id]`. Supports plain text and lightweight Markdown formatting (headings, bold, italic, bulleted/numbered lists) with a Write/Preview toggle, `1000ms` debounced autosave with monotonic sequence tracking, manual save (`Ctrl/Cmd + S`), inline-confirmed clearing, and unsaved-change protection.

### Planned Upcoming Phases (Not Yet Implemented)
- **Phases 9–11:** Notifications, full-text & semantic search, and collaboration & sharing. Prepared as modular packages under `backend/app/modules/`.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js (App Router), React, TypeScript, Tailwind CSS, Lucide Icons |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic & Pydantic Settings, `python-multipart`, `httpx` |
| **Speech-to-Text** | Groq Whisper API (`whisper-large-v3-turbo`), AssemblyAI API (`universal-2` + Speaker Diarization), FFmpeg |
| **AI Intelligence** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) via official `google-genai` Python SDK (Summaries, Action Items & Phase 7 Conversation Intelligence) |
| **Authentication** | `bcrypt` (rounds=12), `PyJWT` (HS256), `HttpOnly` Refresh Cookies + SHA-256 Token Rotation |
| **Database** | SQLite (`PRAGMA foreign_keys=ON`), SQLAlchemy 2.0, Alembic |
| **Media Storage** | Local server filesystem (`backend/storage/meetings/audio/` & `video/`) with UUID filenames + `backend/storage/tmp/` |
| **Testing** | `pytest`, `httpx` (FastAPI `TestClient`), Node `tsx --test` |

For detailed architecture, workflow diagrams, and API guides, see [`docs/architecture.md`](docs/architecture.md), [`docs/meeting-management.md`](docs/meeting-management.md), [`docs/transcription.md`](docs/transcription.md), [`docs/summarization.md`](docs/summarization.md), [`docs/action-items.md`](docs/action-items.md), and [`docs/conversation-intelligence.md`](docs/conversation-intelligence.md).

---

## Prerequisites

- **Node.js** `18+` (recommended `22+`) and **npm**
- **Python** `3.11+` with `pip` and `venv`
- **FFmpeg** (required for extracting audio from video recordings or compressing oversized audio):
  - macOS: `brew install ffmpeg`
  - Ubuntu/Debian: `sudo apt install ffmpeg`
  - Windows: `winget install Gyan.FFmpeg`
- **Git**

---

## Installation & Local Setup

### 1. Backend Setup (`backend/`)

```bash
cd backend

# Create and activate a Python virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows (PowerShell): venv\Scripts\Activate.ps1

# Install Python dependencies (includes google-genai)
pip install -r requirements.txt

# Create local environment file from template and set JWT_SECRET_KEY + API keys
cp .env.example .env
python3 -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(32))"
# Paste JWT_SECRET_KEY, GROQ_API_KEY / ASSEMBLYAI_API_KEY, and GEMINI_API_KEY into backend/.env

# Apply Alembic migrations (0001–0008: auth, meetings, transcripts, summaries, action_items, participants/chapters, conversation_intelligence, meeting_notes)
alembic upgrade head

# Optional: seed realistic demo meetings, transcripts, summaries, intelligence & action items
python -m app.seed
```

Default storage, transcription & AI settings in `backend/.env.example`:
- `MEETINGS_STORAGE_DIR=storage/meetings`, `MAX_UPLOAD_SIZE_MB=100`
- `GROQ_API_KEY`, `GROQ_WHISPER_MODEL=whisper-large-v3-turbo`, `GROQ_MAX_FILE_SIZE_MB=25`
- `ASSEMBLYAI_API_KEY`, `ASSEMBLYAI_SPEECH_MODEL=universal-2`, `ASSEMBLYAI_POLL_INTERVAL_SECONDS=3.0`
- `TRANSCRIPTION_TEMP_DIR=storage/tmp`, `FFMPEG_BINARY=ffmpeg`
- `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `GEMINI_TIMEOUT_SECONDS=60`, `GEMINI_MAX_RETRIES=2`

### 2. Frontend Setup (`frontend/`)

```bash
cd frontend

# Install Node dependencies
npm install

# Create local environment file from template
cp .env.local.example .env.local
```

---

## Running the Application Locally

Run the backend and frontend in two separate terminal windows:

### Start the FastAPI Backend (Port `8000`)

```bash
cd backend
source venv/bin/activate        # Windows (PowerShell): venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Health check: `http://localhost:8000/api/v1/health`
- Interactive Swagger docs: `http://localhost:8000/docs`

### Start the Next.js Frontend (Port `3000`)

```bash
cd frontend
npx nodemon
```

- Landing page: `http://localhost:3000`
- Registration: `http://localhost:3000/register`
- Login: `http://localhost:3000/login`
- Protected Meeting Dashboard: `http://localhost:3000/dashboard`
- Protected Meeting Details, AI Summary, Action Items & Transcript Viewer: `http://localhost:3000/meetings/<meeting_id>`
- Protected Centralized To-Do / Tasks Dashboard: `http://localhost:3000/tasks`
- Protected Profile & Settings: `http://localhost:3000/profile`
- Backend Health Check (Dev): `http://localhost:3000/dev/health`

---

## Uploading, Transcribing, Summarizing & Analyzing Conversations (Phases 3–7)

1. Sign in at `/dashboard` (or sign in with the seeded demo account created by `python -m app.seed`: `demo@meetbuddy.ai`) and upload an audio (`.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg`, `.flac`) or video (`.mp4`, `.mov`, `.mkv`, `.webm`) recording (up to `100 MB` by default), or create a meeting by pasting/uploading a `.txt`, `.vtt`, or `.json` transcript.
2. Open `/meetings/<meeting_id>`, choose **Groq Whisper** or **AssemblyAI (Speaker Diarization)**, and click **Start Transcription** (if using an audio/video recording).
3. Once a transcript is ready, click **Generate Summary** in the **AI Summary** tab to generate the **Overview**, **Key Points**, **Detailed Summary**, and **Decisions Made** using Google Gemini 3.5 Flash-Lite.
4. Open the **Intelligence** tab and click **Generate Intelligence** to explore **Overview**, **Topics**, **Chapters**, **Key Moments**, **Questions**, and **Speakers** (with clickable timestamps/excerpts synced to the transcript and media player).
5. Open the **Action Items** tab and click **Extract Action Items** to detect tasks, owners, and deadlines from the transcript (with automatic duplicate protection), or click **Add Task** anytime to create a manual task.
6. Open **Tasks** (`/tasks`) in the sidebar to view your global To-Do overview (`Total`, `Pending`, `In Progress`, `Completed`), filter by status, priority, due date, assignee, or meeting, update task statuses, and jump back to any source meeting.

---

## Running Automated Tests

### Backend Test Suites (`pytest`)

```bash
cd backend
source venv/bin/activate
pytest -v
```

- `backend/tests/test_auth.py` verifies registration (`201`, `409`, `422`), `bcrypt` hashing, login & `HttpOnly` refresh cookies, SHA-256 token rotation & replay rejection, CSRF protection (`403`), logout revocation, and profile updates.
- `backend/tests/test_meetings.py` verifies authentication enforcement (`401`), full meeting CRUD, cross-user ownership isolation (`404` anti-IDOR), invalid UUID handling (`400`), audio/video multipart uploads (`201`), file validation & size rejection (`400`/`413`), transactional deletion disk cleanup, and single-pass per-user dashboard statistics.
- `backend/tests/test_transcription.py` verifies authentication (`401`), UUID & ownership isolation (`400`/`404`), missing recording (`400`) & missing API key (`503`) guards, Groq Whisper & AssemblyAI end-to-end workflows, duplicate-job protection (`409`), failure persistence & retry recovery, cascade deletion, speaker-label truthfulness, and real FFmpeg video-to-audio extraction.
- `backend/tests/test_summaries.py` verifies Gemini structured JSON validation, transient backoff retries, auth/UUID/ownership isolation, missing/incomplete transcript guards (`400`), summary generation (`201`), retrieval (`200`/`404`), in-place canonical regeneration (`200`), Gemini error handling, cascade deletion, plus an opt-in live Gemini integration test (`RUN_LIVE_GEMINI_TESTS=1 pytest -v tests/test_summaries.py -k live`).
- `backend/tests/test_action_items.py` verifies Gemini action-item extraction & Pydantic normalization, prompt deadline grounding, assignee matching, duplicate detection (protecting manual tasks and user edits), manual task CRUD, multi-criteria filtering & global overview counts, partial `PATCH` null clearing, auth/UUID/ownership isolation, cascade behavior, plus an opt-in live Gemini integration test (`RUN_LIVE_GEMINI_TESTS=1 pytest -v tests/test_action_items.py -k live`).
- `backend/tests/test_conversation_intelligence_ai.py` and `backend/tests/test_conversation_intelligence_api.py` verify Phase 7 deterministic speaker metrics (`exact`/`estimated`/`unavailable`), SHA-256 transcript fingerprinting, long-transcript chunk-and-merge, grounding guards, smart reuse on unchanged transcripts, staleness detection, atomic regeneration without duplicates, auth/UUID/ownership isolation, and cascade deletion.
- `backend/tests/test_seed.py` verifies idempotent sample database seeding (`app/seed.py`).
- `backend/tests/test_notepad.py` verifies Phase 8 personal meeting notepad auth (`401`), UUID/ownership isolation (`404` anti-IDOR), empty state, Markdown CRUD, repeated-save deduplication, oversized content validation (`422`), idempotent delete, and meeting-delete cascade.

### Frontend Tests, Type-Check & Build

```bash
# Run automated frontend tests from the repository root
npx --yes tsx --test \
  frontend/src/components/intelligence/conversationIntelligence.test.tsx \
  frontend/src/components/intelligence/topicsChapters.test.tsx \
  frontend/src/components/meetings/meetingFilters.test.tsx \
  frontend/src/components/meetings/transcriptImportHelpers.test.tsx \
  frontend/src/components/notepad/notepad.test.tsx \
  frontend/src/components/transcription/transcriptSync.test.tsx \
  frontend/src/context/toastStore.test.tsx \
  frontend/tests/meetingSummaryPanel.test.tsx \
  frontend/tests/actionItems.test.tsx

cd frontend
./node_modules/.bin/tsc --noEmit
npm run build
```

---

## API Endpoints (Phases 1–8)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Backend health check |
| `POST` | `/api/v1/auth/register` | Public | Register a new user account (`201`, `409`, `422`) |
| `POST` | `/api/v1/auth/login` | Public | Sign in, receive 15-min JWT + `HttpOnly` refresh cookie |
| `POST` | `/api/v1/auth/refresh` | Cookie + CSRF | Rotate refresh cookie and issue a fresh JWT |
| `POST` | `/api/v1/auth/logout` | Cookie + CSRF | Revoke session in SQLite and clear cookie |
| `GET` | `/api/v1/auth/me` | Bearer JWT | Get current authenticated user profile |
| `PUT` | `/api/v1/users/me` | Bearer JWT | Update current user's `full_name` |
| `GET` | `/api/v1/meetings/stats` | Bearer JWT | Per-user meeting counts by status, storage usage, and recent meetings |
| `POST` | `/api/v1/meetings/upload` | Bearer JWT | Upload audio/video recording (`multipart/form-data`) + metadata (`201`) |
| `POST` | `/api/v1/meetings` | Bearer JWT | Create a manual meeting metadata record (`201`) |
| `GET` | `/api/v1/meetings` | Bearer JWT | List current user's meetings (newest first, optional `?status=`) |
| `GET` | `/api/v1/meetings/{meeting_id}` | Bearer JWT | Retrieve details for a single owned meeting |
| `PUT` | `/api/v1/meetings/{meeting_id}` | Bearer JWT | Update editable metadata on an owned meeting |
| `DELETE` | `/api/v1/meetings/{meeting_id}` | Bearer JWT | Delete an owned meeting and unlink its recording from disk |
| `POST` | `/api/v1/meetings/{meeting_id}/transcribe` | Bearer JWT | Queue background transcription with Groq Whisper or AssemblyAI (`202`) |
| `GET` | `/api/v1/meetings/{meeting_id}/transcription-status` | Bearer JWT | Poll live transcription status (`none`/`pending`/`processing`/`completed`/`failed`) |
| `GET` | `/api/v1/meetings/{meeting_id}/transcript` | Bearer JWT | Retrieve stored canonical transcript and ordered segments (`200`, `404`) |
| `POST` | `/api/v1/meetings/{meeting_id}/transcribe/retry` | Bearer JWT | Retry a failed transcription using the existing recording (`202`) |
| `POST` | `/api/v1/meetings/{meeting_id}/summary/generate` | Bearer JWT | Generate and save a structured Gemini AI summary (`201`, `400`, `409`) |
| `GET` | `/api/v1/meetings/{meeting_id}/summary` | Bearer JWT | Retrieve the saved AI summary for an owned meeting (`200`, `404`) |
| `POST` | `/api/v1/meetings/{meeting_id}/summary/regenerate` | Bearer JWT | Regenerate and update the meeting's canonical AI summary in place (`200`) |
| `POST` | `/api/v1/meetings/{meeting_id}/action-items/extract` | Bearer JWT | Extract and deduplicate AI action items from a completed transcript (`200`, `400`) |
| `GET` | `/api/v1/meetings/{meeting_id}/action-items` | Bearer JWT | List all action items associated with an owned meeting (`200`) |
| `POST` | `/api/v1/action-items` | Bearer JWT | Create a manual task (optionally linked to an owned meeting) (`201`) |
| `GET` | `/api/v1/action-items` | Bearer JWT | List current user's tasks with status/priority/assignee/meeting/due-date filters + overview counts (`200`) |
| `PATCH` | `/api/v1/action-items/{task_id}` | Bearer JWT | Partially update task title, description, assignee, due date, priority, or status (`200`) |
| `DELETE` | `/api/v1/action-items/{task_id}` | Bearer JWT | Permanently delete an owned action item (`200`) |
| `POST` | `/api/v1/meetings/{meeting_id}/intelligence/generate` | Bearer JWT | Generate and save Phase 7 conversation intelligence (reuses unchanged transcript) (`200`) |
| `POST` | `/api/v1/meetings/{meeting_id}/intelligence/regenerate` | Bearer JWT | Force fresh Gemini analysis and atomically replace Phase 7 child records (`200`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence` | Bearer JWT | Retrieve consolidated 6-section Phase 7 intelligence with `is_stale` flag (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/topics` | Bearer JWT | Retrieve extracted topics with subtopics, speakers, and timestamps (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/chapters` | Bearer JWT | Retrieve chronological meeting chapters (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/key-moments` | Bearer JWT | Retrieve categorized key moments and transcript excerpts (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/questions` | Bearer JWT | Retrieve tracked questions and resolution counts (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/speakers` | Bearer JWT | Retrieve deterministic speaker participation metrics and contributions (`200`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/notes` | Bearer JWT | Retrieve the authenticated user's personal notepad for an owned meeting (`200`) |
| `PUT` | `/api/v1/meetings/{meeting_id}/notes` | Bearer JWT | Create or update the authenticated user's personal notepad (`200`, `422`) |
| `DELETE` | `/api/v1/meetings/{meeting_id}/notes` | Bearer JWT | Clear/delete the authenticated user's personal notepad (`200`) |

---

## Security Safeguards

- Passwords are hashed with **`bcrypt`** (cost 12); plaintext passwords are never stored and hashes are never returned by any API endpoint.
- Short-lived JWT access tokens live strictly in React memory (`AuthContext`)—never in `localStorage` or `sessionStorage`.
- Refresh tokens are stored in `HttpOnly` cookies (never readable by browser JS) and persisted only as SHA-256 hashes in SQLite with automatic rotation on refresh and server-side revocation on logout.
- Every meeting, transcription, summarization, and action-item endpoint verifies ownership against `current_user.id` (returning `404` for records owned by other users to prevent IDOR enumeration).
- Uploaded media files are validated against strict extension and MIME allowlists, saved under server-generated UUID names inside containment-checked directories, and never expose internal disk paths (`file_path`, `stored_filename`) in API responses.
- All external AI/STT keys (`GROQ_API_KEY`, `ASSEMBLYAI_API_KEY`, `GEMINI_API_KEY`) stay strictly on the backend, are never logged or sent to the browser, and FFmpeg executes via fixed argument lists (`shell=False`) with automatic temp cleanup.
- Never commit `.env`, `backend/.env`, `frontend/.env.local`, `*.db`, or media files under `backend/storage/meetings/` or `backend/storage/tmp/` (all excluded in `.gitignore`).
