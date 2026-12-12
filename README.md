# MeetBuddy — AI-Powered Meeting Intelligence Platform

**MeetBuddy** is a full-stack AI meeting intelligence platform inspired by **Fireflies.ai**. It captures live calls or uploaded recordings, transcribes audio with speaker diarization, generates structured Gemini AI summaries, extracts action items, analyzes topics/chapters/speaker insights, provides a per-meeting personal notepad, and delivers in-app productivity notifications.

![MeetBuddy Landing Page](docs/screenshots/landing-hero.jpg)

---

## Key Features

### Fireflies-Inspired AI Workspace & Command Center

Navigate your entire meeting workspace from a clean dark-first command center with a single-rail hover-expanding sidebar. Search across meetings and transcripts, dispatch a live meeting bot, upload recordings, or review your Personal Assistant status from one place.

![MeetBuddy Workspace Dashboard](docs/screenshots/image.png)

### Live Meeting Bot & Searchable Meetings Library

Dispatch an **Attendee** bot directly to Google Meet, Zoom, or Microsoft Teams calls, or upload audio/video recordings (`.mp3`, `.wav`, `.mp4`, `.mov`, `.webm`) and transcript files (`.txt`, `.vtt`, `.json`). Filter meetings by status, date range, or participant alongside the MeetBuddy AI quick-action panel.

![MeetBuddy Meetings Library](docs/screenshots/image%20copy%202.png)

### Gemini AI Summaries, Conversation Intelligence & Synced Transcripts

Transcribe recordings with **AssemblyAI** (`universal-2` speaker diarization) or **Groq Whisper** (`whisper-large-v3-turbo`), then generate **Google Gemini 3.5 Flash-Lite** summaries (`Overview`, `Key Points`, `Detailed Summary`, `Decisions Made`) and 6-section Conversation Intelligence (**Overview**, **Topics**, **Chapters**, **Key Moments**, **Questions**, and **Speaker Insights**). Every timestamp and excerpt stays synchronized with the docked media player, paired with a personal Markdown **Notepad** with debounced autosave.

![MeetBuddy Meeting Detail & Intelligence](docs/screenshots/image%20copy%203.png)

### AI Action Item Extraction & Task Manager

Automatically extract action items, assignees, priorities, and deadlines grounded in your meeting transcripts, or create manual tasks. Track `Total`, `Pending`, `In Progress`, and `Completed` commitments across all meetings in the centralized `/tasks` dashboard.

![MeetBuddy Task Manager](docs/screenshots/image%20copy%204.png)

### Real-Time Productivity Notifications

Receive instant in-app alerts for completed or failed transcriptions, newly generated AI summaries and intelligence reports, extracted action items, and idempotent due/overdue task reminders—configurable from `/settings`.

![MeetBuddy Notifications](docs/screenshots/image%20copy.png)

### Secure Split-Screen Authentication & Ownership Isolation

Protect every workspace with **`bcrypt`** password hashing, short-lived in-memory JWT access tokens, SHA-256 rotating `HttpOnly` refresh cookies, CSRF and rate-limit protection, HTTP security headers, and strict per-user ownership isolation across all API routes.

![MeetBuddy Authentication](docs/screenshots/auth-signup.png)

---

## Architecture & End-to-End Flow

MeetBuddy is structured as a **FastAPI Modular Monolith** paired with a **Next.js (App Router) + TypeScript** frontend:

```mermaid
flowchart LR
    U[User / Browser] -->|JWT + HttpOnly Cookie| FE[Next.js Frontend]
    FE -->|REST API /api/v1| BE[FastAPI Modular Monolith]
    BE -->|Join / Sync Bot| ATT[Attendee Bot API]
    BE -->|Extract Audio| FF[FFmpeg]
    FF -->|Audio Stream| STT[AssemblyAI / Groq Whisper]
    STT -->|Transcript Segments| DB[(SQLite + SQLAlchemy)]
    DB -->|Grounded Transcript| GEM[Google Gemini 3.5 Flash-Lite]
    GEM -->|Summary, Intelligence & Tasks| DB
    DB -->|Real-Time UI & Alerts| FE
```

1. **Authenticate:** Users register or sign in via `/register` or `/login`. FastAPI issues a short-lived JWT access token (held in React memory) and a rotating `HttpOnly` refresh cookie stored as a SHA-256 hash in SQLite.
2. **Capture:** From `/dashboard` or `/meetings`, users either upload an audio/video file, paste/import a transcript, or send the **Attendee Live Bot** to a Google Meet / Zoom / Teams link.
3. **Transcribe:** Recordings are preprocessed with FFmpeg (when needed) and transcribed via AssemblyAI or Groq Whisper into timestamped, speaker-labeled `TranscriptSegment` rows.
4. **Analyze with Gemini:** On `/meetings/[id]`, users generate structured AI Summaries, 6-section Conversation Intelligence, and extracted Action Items—all grounded in the stored transcript.
5. **Track & Review:** Playback in the docked media player stays synchronized with transcript segments and chapters, while personal notes autosave in the **Notepad** tab and due-task reminders surface in the **Notification Bell** and `/tasks`.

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

### Docker Deployment (Production / Staging)

```bash
# 1. Configure backend/.env (set ENVIRONMENT=production, COOKIE_SECURE=true, and a strong JWT_SECRET_KEY)
cp backend/.env.example backend/.env

# 2. Build and start both services with persistent SQLite & media volumes
docker compose up --build -d
```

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
