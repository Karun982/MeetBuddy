# MeetBuddy — AI-Powered Meeting Intelligence Platform

**MeetBuddy** is a full-stack AI meeting intelligence platform inspired by **Fireflies.ai**. It captures live calls or uploaded recordings, transcribes audio with speaker diarization, generates structured Gemini AI summaries, extracts action items, analyzes topics/chapters/speaker insights, provides a per-meeting personal notepad, and delivers in-app productivity notifications.

---

## Product Preview

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/screenshots/landing-hero.jpg" alt="MeetBuddy Landing Page" width="100%" />
      <br />
      <sub><strong>Landing Page</strong> — Fireflies-inspired dark twilight hero &amp; animated app orbit</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/screenshots/auth-signup.png" alt="MeetBuddy Authentication" width="100%" />
      <br />
      <sub><strong>Authentication</strong> — Split-screen sign up / sign in with JWT &amp; HttpOnly cookies</sub>
    </td>
  </tr>
</table>

---

## Key Features & Completed Phases

- **Phase 1 — Foundation & Landing Page:** Dark-first Fireflies-inspired landing page (`DM Sans` + `Inter`), FastAPI Modular Monolith (`/api/v1`), centralized Next.js ↔ FastAPI client, `/dev/health` connectivity checker, and SQLite + SQLAlchemy 2.0 + Alembic infrastructure.
- **Phase 2 — Authentication & User Management:** End-to-end authentication using **`bcrypt`** password hashing (cost 12), **short-lived JWT access tokens** (15 min, kept in React memory only), **SHA-256-hashed rotating refresh tokens** stored in SQLite (`user_sessions`) and delivered via **`HttpOnly` cookies**, CSRF protection, sliding-window rate limiting on `/auth/login` & `/auth/register`, user profile management (`/profile`), and `<ProtectedRoute>` / `<GuestOnlyRoute>` guards.
- **Phase 3 — Meeting Management & Dashboard:** Protected workspace (`/dashboard`, `/meetings`, `/meetings/[id]`) with a single-rail hover-expanding sidebar, real-time per-user KPIs (`GET /api/v1/meetings/stats`), drag-and-drop audio/video recording upload (`POST /api/v1/meetings/upload`), HTTP byte-range media streaming (`GET /api/v1/meetings/{id}/media`), metadata editing, transactional deletion with disk cleanup, and strict per-user ownership isolation.
- **Phase 4 — Transcription & Live Meeting Bot:** Modular Speech-to-Text pipeline supporting **Groq Whisper** (`whisper-large-v3-turbo`), **AssemblyAI** (`universal-2` with speaker diarization), and **Attendee Live Meeting Bot** (`POST /api/v1/meetings/join-bot`, `sync-bot`, `leave-bot` for Google Meet, Zoom, and Microsoft Teams), plus FFmpeg media preprocessing and an interactive transcript viewer synced with the media player.
- **Phase 5 — AI-Powered Meeting Summarization:** Structured summarization powered by **Google Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`) via the official `google-genai` Python SDK (`overview`, `detailed_summary`, `key_points`, `decisions`) with Pydantic validation and in-place regeneration.
- **Phase 6 — Action Item Detection & Task Management:** AI action item extraction with relative deadline resolution, assignee mapping, duplicate protection, manual task CRUD, multi-criteria filtering, and a centralized Task Manager (`/tasks`).
- **Phase 7 — Topic & Conversation Intelligence:** Normalized multi-table conversation intelligence (`0007_create_conversation_intelligence_tables.py`) covering **Overview**, **Topics**, **Chapters**, **Key Moments**, **Questions & Resolutions**, and **Speaker Insights**, with SHA-256 transcript fingerprinting, chunk-and-merge long-transcript processing, deterministic speaking-time analytics, and clickable timestamp navigation.
- **Phase 8 — Personal Meeting Notepad:** Per-user, per-meeting personal notepad (`0008_create_meeting_notes_table.py`, `UNIQUE(meeting_id, user_id)`) with plain text + Markdown formatting, Write/Preview toggle, `1000ms` debounced autosave, `Ctrl/Cmd + S` manual save, and unsaved-change protection.
- **Phase 9 — Notifications & Productivity:** In-app notifications (`0009_create_notifications_tables.py`) for transcription completion/failure, AI summary/intelligence generation, extracted action items, and idempotent due/overdue task reminders (`POST /api/v1/notifications/sync-reminders`), complete with a header notification bell and preference toggles in `/settings`.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React, TypeScript, Tailwind CSS, Lucide Icons |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic & Pydantic Settings, `python-multipart`, `httpx` |
| **Speech-to-Text & Bot** | Groq Whisper (`whisper-large-v3-turbo`), AssemblyAI (`universal-2`), Attendee Bot API, FFmpeg |
| **AI Intelligence** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) via `google-genai` |
| **Authentication** | `bcrypt` (rounds=12), `PyJWT` (HS256), `HttpOnly` Refresh Cookies + SHA-256 Token Rotation |
| **Database** | SQLite (`PRAGMA foreign_keys=ON`), SQLAlchemy 2.0, Alembic (`0001`–`0009`) |
| **Testing** | `pytest`, `httpx` (FastAPI `TestClient`), Node `tsx --test` |

For detailed architecture and handover documentation, see [`docs/project-handover.md`](docs/project-handover.md), [`docs/architecture.md`](docs/architecture.md), [`docs/meeting-management.md`](docs/meeting-management.md), [`docs/transcription.md`](docs/transcription.md), [`docs/summarization.md`](docs/summarization.md), [`docs/action-items.md`](docs/action-items.md), and [`docs/conversation-intelligence.md`](docs/conversation-intelligence.md).

---

## Prerequisites

- **Node.js** `18+` (recommended `22+`) and **npm**
- **Python** `3.11+` with `pip` and `venv`
- **FFmpeg** (required for video-to-audio extraction and audio compression):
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

# Install Python dependencies
pip install -r requirements.txt

# Create local environment file from template and set JWT_SECRET_KEY + API keys
cp .env.example .env
python3 -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(32))"
# Add JWT_SECRET_KEY, GEMINI_API_KEY, GROQ_API_KEY / ASSEMBLYAI_API_KEY, and optional ATTENDEE_API_KEY into backend/.env

# Apply Alembic migrations (0001–0009)
alembic upgrade head

# Optional: seed realistic demo meetings, transcripts, summaries, intelligence & action items
python -m app.seed
```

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
npm run dev
```

- Landing page: `http://localhost:3000`
- Registration: `http://localhost:3000/register`
- Login: `http://localhost:3000/login`
- Workspace Dashboard: `http://localhost:3000/dashboard`
- Meetings Library: `http://localhost:3000/meetings`
- Meeting Details: `http://localhost:3000/meetings/<meeting_id>`
- Task Manager: `http://localhost:3000/tasks`
- Integrations: `http://localhost:3000/integrations`
- Profile & Settings: `http://localhost:3000/profile`, `http://localhost:3000/settings`

---

## Running Automated Tests

### Backend Test Suites (`pytest`)

```bash
cd backend
source venv/bin/activate
pytest -v
```

Includes test coverage across:
- `test_auth.py` & `test_security_hardening.py` (registration, `bcrypt` hashing, JWT + `HttpOnly` refresh rotation, CSRF, rate limiting, and spoofed URL rejection)
- `test_meetings.py` & `test_attendee.py` (meeting CRUD, anti-IDOR isolation, multipart uploads, disk cleanup, Attendee live bot join/sync/leave)
- `test_transcription.py` (Groq Whisper & AssemblyAI pipelines, FFmpeg extraction, retry recovery)
- `test_summaries.py` & `test_action_items.py` (Gemini structured output, deduplication, task CRUD/filtering)
- `test_conversation_intelligence_ai.py` & `test_conversation_intelligence_api.py` (speaker analytics, SHA-256 fingerprinting, chunk-and-merge)
- `test_notepad.py` & `test_notifications.py` (personal notepad CRUD/autosave, notifications & reminder sync)
- `test_seed.py` (idempotent demo workspace seeding)

### Frontend Type-Check, Tests & Build

```bash
cd frontend
./node_modules/.bin/tsc --noEmit
npm run build
```

---

## API Endpoints Overview

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Backend health check |
| `POST` | `/api/v1/auth/register` | Public | Register a new user account (`201`, `409`, `422`, `429`) |
| `POST` | `/api/v1/auth/login` | Public | Sign in, receive 15-min JWT + `HttpOnly` refresh cookie (`200`, `401`, `429`) |
| `POST` | `/api/v1/auth/refresh` | Cookie + CSRF | Rotate refresh cookie and issue a fresh JWT |
| `POST` | `/api/v1/auth/logout` | Cookie + CSRF | Revoke session in SQLite and clear cookie |
| `GET` / `PUT` | `/api/v1/auth/me`, `/api/v1/users/me` | Bearer JWT | Get or update current authenticated user profile |
| `GET` | `/api/v1/meetings/stats` | Bearer JWT | Per-user meeting counts, storage usage, and recent meetings |
| `POST` | `/api/v1/meetings/upload` | Bearer JWT | Upload audio/video recording (`multipart/form-data`) (`201`) |
| `POST` | `/api/v1/meetings/join-bot` | Bearer JWT | Dispatch Attendee bot to Google Meet / Zoom / Teams (`201`) |
| `POST` | `/api/v1/meetings/{id}/sync-bot`, `leave-bot` | Bearer JWT | Sync recording/transcript from Attendee or leave call |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/v1/meetings`, `/api/v1/meetings/{id}` | Bearer JWT | Meeting CRUD with ownership isolation (`404` anti-IDOR) |
| `GET` | `/api/v1/meetings/{id}/media` | Bearer JWT | HTTP byte-range audio/video streaming |
| `POST` / `GET` | `/api/v1/meetings/{id}/transcribe`, `transcript` | Bearer JWT | Queue transcription and retrieve canonical segments |
| `POST` / `GET` | `/api/v1/meetings/{id}/summary/*` | Bearer JWT | Generate, retrieve, or regenerate Gemini AI summary |
| `POST` / `GET` / `PATCH` / `DELETE` | `/api/v1/action-items*`, `/api/v1/meetings/{id}/action-items/*` | Bearer JWT | AI action-item extraction and task management |
| `POST` / `GET` | `/api/v1/meetings/{id}/intelligence*` | Bearer JWT | Generate, regenerate, and query Phase 7 conversation intelligence |
| `GET` / `PUT` / `DELETE` | `/api/v1/meetings/{id}/notes` | Bearer JWT | Personal meeting notepad CRUD |
| `GET` / `POST` / `PATCH` / `PUT` | `/api/v1/notifications*` | Bearer JWT | In-app notifications, due-task reminder sync, and preferences |

---

## Security Safeguards

- Passwords are hashed with **`bcrypt`** (cost 12); plaintext passwords are never stored and hashes are never returned by any API endpoint.
- Short-lived JWT access tokens live strictly in React memory (`AuthContext`)—never in `localStorage` or `sessionStorage`.
- Refresh tokens are stored in `HttpOnly` cookies and persisted only as SHA-256 hashes in SQLite with automatic rotation on refresh and server-side revocation on logout.
- Every meeting, transcription, summarization, intelligence, action-item, notepad, and notification endpoint enforces strict `current_user.id` ownership isolation.
- Uploaded media files use server-generated UUID filenames inside containment-checked directories and never expose internal disk paths.
- All external API keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `ASSEMBLYAI_API_KEY`, `ATTENDEE_API_KEY`) stay strictly on the backend and are excluded from Git via `.gitignore`.
