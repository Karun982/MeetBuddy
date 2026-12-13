<h1 align="center">MeetBuddy</h1>

<p align="center">
  <b>AI-powered meeting intelligence platform</b><br/>
  Capture calls, transcribe with speaker labels, and turn every meeting into summaries, action items and insights.
</p>

<p align="center">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white" />
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" />
  <img alt="Gemini" src="https://img.shields.io/badge/Gemini-3.5%20Flash--Lite-4285F4?logo=googlegemini&logoColor=white" />
</p>

<p align="center">
  <img src="docs/screenshots/landing-hero.jpg" alt="MeetBuddy landing page" width="100%" />
</p>

MeetBuddy is a full-stack meeting intelligence platform inspired by **Fireflies.ai**. It captures live calls or uploaded recordings, transcribes audio with speaker diarization, generates structured **Gemini** summaries, extracts action items, analyzes topics, chapters and speakers, keeps a personal notepad per meeting, and delivers in-app productivity notifications.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Detailed Setup](#detailed-setup)
- [Running Locally](#running-locally)
- [Database](#database)
- [API Overview](#api-overview)
- [Security](#security)
- [Testing](#testing)
- [Deployment](#deployment)
- [Documentation](#documentation)
- [Assumptions and Notes](#assumptions-and-notes)

---

## Features

| Area | What you get |
| :--- | :--- |
| **Workspace** | Dark-first command center with a hover-expanding sidebar, global search, quick actions |
| **Capture** | Live meeting bot (Google Meet, Zoom, Teams), audio/video uploads, transcript imports |
| **Transcription** | Speaker-labeled, timestamped transcripts via AssemblyAI or Groq Whisper |
| **AI Summaries** | Overview, Key Points, Detailed Summary, Decisions Made |
| **Conversation Intelligence** | Overview, Topics, Chapters, Key Moments, Questions, Speaker Insights |
| **Tasks** | AI-extracted and manual action items with assignees, priorities and deadlines |
| **Notepad** | Personal Markdown notes per meeting with debounced autosave |
| **Notifications** | In-app alerts and due/overdue reminders, configurable in settings |
| **Security** | bcrypt, short-lived JWTs, rotating HttpOnly refresh cookies, strict ownership isolation |

### Workspace Dashboard

Navigate the whole workspace from a clean command center with a single-rail, hover-expanding sidebar. Search across meetings and transcripts, dispatch a live meeting bot, upload recordings, or check your Personal Assistant status from one place.

<p align="center">
  <img src="docs/screenshots/image.png" alt="MeetBuddy workspace dashboard" width="92%" />
  <br/><sub><i>Workspace dashboard and command center</i></sub>
</p>

### Meetings Library and Live Bot

Dispatch an **Attendee** bot to Google Meet, Zoom or Microsoft Teams calls, or upload recordings (`.mp3`, `.wav`, `.mp4`, `.mov`, `.webm`) and transcript files (`.txt`, `.vtt`, `.json`). Filter meetings by status, date range or participant, alongside the MeetBuddy AI quick-action panel.

<p align="center">
  <img src="docs/screenshots/image%20copy%202.png" alt="MeetBuddy meetings library" width="92%" />
  <br/><sub><i>Meetings library with filters and quick actions</i></sub>
</p>

### AI Summaries, Conversation Intelligence and Synced Transcripts

Transcribe with **AssemblyAI** (`universal-2` diarization) or **Groq Whisper** (`whisper-large-v3-turbo`), then generate **Gemini 3.5 Flash-Lite** summaries and a 6-section Conversation Intelligence report. Every timestamp and excerpt stays synchronized with the docked media player, next to a personal Markdown **Notepad**.

<p align="center">
  <img src="docs/screenshots/image%20copy%203.png" alt="MeetBuddy meeting detail and intelligence" width="92%" />
  <br/><sub><i>Meeting detail with synced transcript, intelligence and notepad</i></sub>
</p>

### Action Items and Task Manager

Extract action items, assignees, priorities and deadlines grounded in the transcript, or create tasks manually. Track `Total`, `Pending`, `In Progress` and `Completed` commitments across all meetings in the central `/tasks` dashboard.

<p align="center">
  <img src="docs/screenshots/image%20copy%204.png" alt="MeetBuddy task manager" width="92%" />
  <br/><sub><i>Task manager across all meetings</i></sub>
</p>

### Notifications

Get instant in-app alerts for completed or failed transcriptions, new summaries and intelligence reports, extracted action items, and idempotent due/overdue task reminders. Configure them from `/settings`.

<p align="center">
  <img src="docs/screenshots/image%20copy.png" alt="MeetBuddy notifications" width="92%" />
  <br/><sub><i>Notification bell and reminders</i></sub>
</p>

### Authentication

Every workspace is protected with split-screen sign-in and sign-up, password hashing, CSRF and rate-limit protection, and per-user data isolation. See [Security](#security).

<p align="center">
  <img src="docs/screenshots/auth-signup.png" alt="MeetBuddy authentication" width="92%" />
  <br/><sub><i>Split-screen sign-up</i></sub>
</p>

---

## Architecture

MeetBuddy is a **FastAPI modular monolith** paired with a **Next.js (App Router) + TypeScript** frontend.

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

### End-to-end flow

1. **Authenticate:** register or sign in at `/register` or `/login`. FastAPI issues a short-lived JWT (held in React memory) and a rotating `HttpOnly` refresh cookie, stored as a SHA-256 hash in SQLite.
2. **Capture:** from `/dashboard` or `/meetings`, upload an audio/video file, paste or import a transcript, or send the **Attendee live bot** to a Meet, Zoom or Teams link.
3. **Transcribe:** recordings are preprocessed with FFmpeg when needed and transcribed by AssemblyAI or Groq Whisper into timestamped, speaker-labeled `TranscriptSegment` rows.
4. **Analyze with Gemini:** on `/meetings/[id]`, generate AI summaries, 6-section Conversation Intelligence and action items, all grounded in the stored transcript.
5. **Track and review:** playback in the docked media player stays in sync with transcript segments and chapters. Personal notes autosave in the **Notepad** tab, and due-task reminders surface in the **Notification Bell** and `/tasks`.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React, TypeScript, Tailwind CSS, Lucide Icons |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic and Pydantic Settings, `python-multipart`, `httpx` |
| **Speech-to-Text and Bot** | Groq Whisper (`whisper-large-v3-turbo`), AssemblyAI (`universal-2`), Attendee Bot API, FFmpeg |
| **AI Intelligence** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) via `google-genai` |
| **Authentication** | `bcrypt` (rounds=12), `PyJWT` (HS256), `HttpOnly` refresh cookies with SHA-256 token rotation |
| **Database** | SQLite (`PRAGMA foreign_keys=ON`), SQLAlchemy 2.0, Alembic migrations `0001` to `0009` |
| **Testing** | `pytest`, `httpx` (FastAPI `TestClient`), Node `tsx --test` |

---

## Quick Start

For a full explanation of each step, jump to [Detailed Setup](#detailed-setup).

```bash
# 1. Clone
git clone https://github.com/Karun982/MeetBuddy.git
cd MeetBuddy

# 2. Backend (terminal 1)
cd backend
python3 -m venv venv && source venv/bin/activate   # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m app.seed                                  # optional demo data
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 3. Frontend (terminal 2)
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Then open **http://localhost:3000**.

> [!TIP]
> **Demo account** (auto-seeded in development): `demo@meetbuddy.ai` / `MeetBuddyDemo123`. You can also register your own account at `/register`.

---

## Detailed Setup

### Prerequisites

| Requirement | Version / notes |
| :--- | :--- |
| **Node.js** and **npm** | Node `18+` (recommended `22+`) |
| **Python** | `3.11+` with `pip` and `venv` |
| **FFmpeg** | Needed for video-to-audio extraction and audio compression |
| **Git** | Any recent version |

Install FFmpeg:

```bash
brew install ffmpeg            # macOS
sudo apt install ffmpeg        # Ubuntu / Debian
winget install Gyan.FFmpeg     # Windows
```

### 1. Clone the repository

```bash
git clone https://github.com/Karun982/MeetBuddy.git
cd MeetBuddy
```

### 2. Backend (`backend/`)

```bash
cd backend

# Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows (PowerShell): .\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Create your local .env from the template
cp .env.example .env

# Generate a JWT secret and paste it into backend/.env
python3 -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(32))"
```

Configure `backend/.env`:

| Variable | Required? | Purpose |
| :--- | :--- | :--- |
| `JWT_SECRET_KEY` | Recommended | Persistent JWT signing key across restarts (auto-generated in memory in dev if blank) |
| `GEMINI_API_KEY` | For AI features | Gemini key for summaries, action items and conversation intelligence |
| `ASSEMBLYAI_API_KEY` | Optional | Speaker-diarized transcription (`universal-2`) |
| `GROQ_API_KEY` | Optional | Fast Whisper transcription (`whisper-large-v3-turbo`) |
| `ATTENDEE_API_KEY` | Optional | Live meeting bot for Google Meet, Zoom and Teams |

> [!NOTE]
> You can explore the full app without speech-to-text keys by seeding demo meetings or uploading `.txt`, `.vtt` or `.json` transcripts.

Initialize the database and optional demo data:

```bash
alembic upgrade head      # apply migrations 0001 to 0009
python -m app.seed        # optional: demo meetings, transcripts, summaries, intelligence and action items
```

In development the backend also auto-seeds the demo workspace on first startup.

### 3. Frontend (`frontend/`)

In a new terminal at the repository root:

```bash
cd frontend
npm install
cp .env.example .env.local
```

`frontend/.env.local` defaults to `NEXT_PUBLIC_API_URL=http://localhost:8000`.

---

## Running Locally

Run the backend and frontend in two separate terminals.

**Terminal 1: FastAPI backend (port 8000)**

```bash
cd backend
source venv/bin/activate        # Windows (PowerShell): .\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2: Next.js frontend (port 3000)**

```bash
cd frontend
npm run dev
```

| Page | URL |
| :--- | :--- |
| Landing | http://localhost:3000 |
| Register / Login | http://localhost:3000/register, http://localhost:3000/login |
| Dashboard | http://localhost:3000/dashboard |
| Meetings library | http://localhost:3000/meetings |
| Meeting detail | http://localhost:3000/meetings/`<meeting_id>` |
| Task manager | http://localhost:3000/tasks |
| Integrations, Profile, Settings | `/integrations`, `/profile`, `/settings` |
| API health | http://localhost:8000/health (or `/api/v1/health`) |
| Swagger docs | http://localhost:8000/docs |

<details>
<summary><b>Troubleshooting</b></summary>

- **Video uploads fail audio extraction:** make sure `ffmpeg` is installed and on your `PATH` (`ffmpeg -version`).
- **Blank page at `localhost:3000` after `npm run build`:** clear the dev cache with `rm -rf frontend/.next` and restart `npm run dev`.
- **Login or refresh does not stick locally:** access the frontend and backend consistently through `localhost` (`http://localhost:3000` to `http://localhost:8000`). Do not mix `localhost` and `127.0.0.1`.

</details>

---

## Database

SQLite with SQLAlchemy 2.0, foreign keys enforced (`PRAGMA foreign_keys=ON`), and schema changes managed through Alembic migrations `0001` to `0009`.

Core data areas:

| Entity | Purpose |
| :--- | :--- |
| Users and sessions | Accounts, and refresh tokens stored only as SHA-256 hashes |
| Meetings | Recording/transcript source, status, metadata, owner |
| Transcript segments | Timestamped, speaker-labeled lines per meeting |
| Summaries and intelligence | Gemini summaries and the 6-section intelligence report |
| Action items | Tasks with assignee, priority, status and due date |
| Notes | One personal Markdown notepad per meeting |
| Notifications | In-app alerts, reminders and user preferences |

<!-- TODO: add an ER diagram and per-table columns here (see docs/architecture.md). -->

---

## API Overview

Base path: `/api/v1`. Interactive docs are available at `/docs` when the backend is running.

### Auth and users

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Backend health check |
| `POST` | `/auth/register` | Public | Register a new account (`201`, `409`, `422`, `429`) |
| `POST` | `/auth/login` | Public | Sign in, receive a 15-minute JWT and `HttpOnly` refresh cookie (`200`, `401`, `429`) |
| `POST` | `/auth/refresh` | Cookie + CSRF | Rotate the refresh cookie and issue a fresh JWT |
| `POST` | `/auth/logout` | Cookie + CSRF | Revoke the session and clear the cookie |
| `GET` / `PUT` | `/auth/me`, `/users/me` | Bearer JWT | Get or update the current user profile |

### Meetings and transcription

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/meetings/stats` | Bearer JWT | Per-user meeting counts, storage usage, recent meetings |
| `POST` | `/meetings/upload` | Bearer JWT | Upload an audio/video recording (`multipart/form-data`, `201`) |
| `POST` | `/meetings/join-bot` | Bearer JWT | Dispatch the Attendee bot to Meet, Zoom or Teams (`201`) |
| `POST` | `/meetings/{id}/sync-bot`, `/leave-bot` | Bearer JWT | Sync recording/transcript from Attendee, or leave the call |
| `GET` `POST` `PUT` `DELETE` | `/meetings`, `/meetings/{id}` | Bearer JWT | Meeting CRUD with ownership isolation (`404` anti-IDOR) |
| `GET` | `/meetings/{id}/media` | Bearer JWT | HTTP byte-range audio/video streaming |
| `POST` `GET` | `/meetings/{id}/transcribe`, `/transcript` | Bearer JWT | Queue transcription and fetch canonical segments |

### AI, tasks, notes and notifications

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` `GET` | `/meetings/{id}/summary/*` | Bearer JWT | Generate, retrieve or regenerate the Gemini summary |
| `POST` `GET` `PATCH` `DELETE` | `/action-items*`, `/meetings/{id}/action-items/*` | Bearer JWT | AI action-item extraction and task management |
| `POST` `GET` | `/meetings/{id}/intelligence*` | Bearer JWT | Generate, regenerate and query conversation intelligence |
| `GET` `PUT` `DELETE` | `/meetings/{id}/notes` | Bearer JWT | Personal notepad CRUD |
| `GET` `POST` `PATCH` `PUT` | `/notifications*` | Bearer JWT | Notifications, due-task reminder sync and preferences |

---

## Security

- **Passwords:** hashed with `bcrypt` (cost 12). Plaintext is never stored and hashes are never returned by any endpoint.
- **Access tokens:** short-lived JWTs live only in React memory (`AuthContext`), never in `localStorage` or `sessionStorage`.
- **Refresh tokens:** stored in `HttpOnly` cookies, persisted only as SHA-256 hashes in SQLite, rotated on refresh and revoked server-side on logout.
- **Ownership isolation:** every meeting, transcription, summary, intelligence, action-item, notepad and notification endpoint enforces `current_user.id` ownership.
- **Uploads:** files use server-generated UUID names inside containment-checked directories and never expose internal disk paths.
- **Hardening:** CSRF protection, rate limiting and HTTP security headers.
- **Secrets:** all external API keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `ASSEMBLYAI_API_KEY`, `ATTENDEE_API_KEY`) stay on the backend and are excluded from Git via `.gitignore`.

---

## Testing

**Backend (`pytest`)**

```bash
cd backend
source venv/bin/activate
pytest -v
```

<details>
<summary><b>What the backend suites cover</b></summary>

| Suite | Coverage |
| :--- | :--- |
| `test_auth.py`, `test_security_hardening.py` | Registration, bcrypt hashing, JWT and `HttpOnly` refresh rotation, CSRF, rate limiting, spoofed URL rejection |
| `test_meetings.py`, `test_attendee.py` | Meeting CRUD, anti-IDOR isolation, multipart uploads, disk cleanup, Attendee bot join/sync/leave |
| `test_transcription.py` | Groq Whisper and AssemblyAI pipelines, FFmpeg extraction, retry recovery |
| `test_summaries.py`, `test_action_items.py` | Gemini structured output, deduplication, task CRUD and filtering |
| `test_conversation_intelligence_ai.py`, `test_conversation_intelligence_api.py` | Speaker analytics, SHA-256 fingerprinting, chunk-and-merge |
| `test_notepad.py`, `test_notifications.py` | Notepad CRUD and autosave, notifications and reminder sync |
| `test_seed.py` | Idempotent demo workspace seeding |

</details>

**Frontend type-check and build**

```bash
cd frontend
./node_modules/.bin/tsc --noEmit
npm run build
```

---

## Deployment

### Docker Compose (local or VPS)

```bash
cp backend/.env.example backend/.env
docker compose up --build -d
```

### Vercel (frontend) and Render (backend)

Follow the step-by-step production guide in [`docs/deployment.md`](docs/deployment.md) and the [`render.yaml`](render.yaml) blueprint.

---

## Documentation

| Document | Topic |
| :--- | :--- |
| [`docs/architecture.md`](docs/architecture.md) | System architecture |
| [`docs/deployment.md`](docs/deployment.md) | Production deployment |
| [`docs/project-handover.md`](docs/project-handover.md) | Handover notes |
| [`docs/meeting-management.md`](docs/meeting-management.md) | Meetings and uploads |
| [`docs/transcription.md`](docs/transcription.md) | Speech-to-text pipeline |
| [`docs/summarization.md`](docs/summarization.md) | Gemini summaries |
| [`docs/action-items.md`](docs/action-items.md) | Action-item extraction and tasks |
| [`docs/conversation-intelligence.md`](docs/conversation-intelligence.md) | Conversation intelligence |

---

## Assumptions and Notes

- In development, the backend auto-seeds a demo workspace on first startup.
- AI features require `GEMINI_API_KEY`. Speech-to-text and the live bot are optional and need their own keys, but you can still use the app by seeding demo data or uploading `.txt`, `.vtt` or `.json` transcripts.
- FFmpeg must be installed locally for video uploads and audio compression.
- Frontend and backend must be accessed consistently via `localhost` during local development so cookies behave correctly.