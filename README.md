<h1 align="center">MeetBuddy</h1>

<p align="center">
  <b>AI-powered meeting intelligence platform</b><br/>
  Capture calls, transcribe with speaker labels, and turn every meeting into summaries, action items and insights.
</p>

<p align="center">
  <a href="https://meet-buddy-seven.vercel.app"><b>🚀 Live Demo</b></a>
</p>

<p align="center">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white" />
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11--3.13-3776AB?logo=python&logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" />
  <img alt="Gemini" src="https://img.shields.io/badge/Gemini-3.5%20Flash--Lite-4285F4?logo=googlegemini&logoColor=white" />
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/landing-hero.jpg" alt="MeetBuddy landing page" width="100%" />
</p>

MeetBuddy is a full-stack meeting intelligence platform inspired by **Fireflies.ai**. It captures live calls or uploaded recordings, transcribes audio with speaker diarization, generates structured **Gemini** summaries, extracts action items, analyzes topics, chapters and speakers, keeps a personal notepad per meeting, and delivers in-app productivity notifications.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Database Schema](#database-schema)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [API Overview](#api-overview)
- [Security](#security)
- [Privacy and Consent](#privacy-and-consent)
- [Testing](#testing)
- [Deployment](#deployment)
- [Documentation](#documentation)

---

## Features

| Area | What you get |
| :--- | :--- |
| **Workspace** | Dark-first command center with a hover-expanding sidebar, meeting search, quick actions |
| **Capture** | Live meeting bot (Google Meet, Zoom, Teams), audio/video uploads, transcript imports |
| **Transcription** | Speaker-labeled, timestamped transcripts via AssemblyAI or Groq Whisper |
| **AI Summaries** | Overview, Key Points, Detailed Summary, Decisions Made |
| **Conversation Intelligence** | Overview, Topics, Chapters, Key Moments, Questions, Speaker Insights |
| **Tasks** | AI-extracted and manual action items with assignees, priorities and deadlines |
| **Notepad** | Personal Markdown notes per meeting with debounced autosave |
| **Notifications** | In-app alerts and due/overdue reminders, configurable in settings |
| **Security** | bcrypt, short-lived JWTs, rotating HttpOnly refresh cookies, strict ownership isolation |

### Workspace Dashboard

Navigate the whole workspace from a clean command center with a single-rail, hover-expanding sidebar. Search meetings by title, filename, or participant, dispatch a live meeting bot, upload recordings, or check your Personal Assistant status from one place. Transcript text can be searched inside each meeting's transcript panel.

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/image.png" alt="MeetBuddy workspace dashboard" width="92%" />
  <br/><sub><i>Workspace dashboard and command center</i></sub>
</p>

### Meetings Library and Live Bot

Dispatch an **Attendee** bot to Google Meet, Zoom or Microsoft Teams calls, or upload recordings (audio: `.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg`, `.flac`; video: `.mp4`, `.mov`, `.mkv`, `.webm`) and transcript files (`.txt`, `.vtt`, `.json`). Filter meetings by status, date range or participant, alongside the MeetBuddy AI quick-action panel.

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/image%20copy%202.png" alt="MeetBuddy meetings library" width="92%" />
  <br/><sub><i>Meetings library with filters and quick actions</i></sub>
</p>

### AI Summaries, Conversation Intelligence and Synced Transcripts

Transcribe with **AssemblyAI** (`universal-2` diarization) or **Groq Whisper** (`whisper-large-v3-turbo`), then generate **Gemini 3.5 Flash-Lite** summaries and a 6-section Conversation Intelligence report. Every timestamp and excerpt stays synchronized with the docked media player, next to a personal Markdown **Notepad**.

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/image%20copy%203.png" alt="MeetBuddy meeting detail and intelligence" width="92%" />
  <br/><sub><i>Meeting detail with synced transcript, intelligence and notepad</i></sub>
</p>

### Action Items and Task Manager

Extract action items, assignees, priorities and deadlines grounded in the transcript, or create tasks manually. Track `Total`, `Pending`, `In Progress` and `Completed` commitments across all meetings in the central `/tasks` dashboard.

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/image%20copy%204.png" alt="MeetBuddy task manager" width="92%" />
  <br/><sub><i>Task manager across all meetings</i></sub>
</p>

### Notifications

Get instant in-app alerts for completed or failed transcriptions, new summaries and intelligence reports, extracted action items, and idempotent due/overdue task reminders. Configure them from `/settings`.

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/image%20copy.png" alt="MeetBuddy notifications" width="92%" />
  <br/><sub><i>Notification bell and reminders</i></sub>
</p>

### Authentication

Every workspace is protected with split-screen sign-in and sign-up, password hashing, CSRF and rate-limit protection, and per-user data isolation. See [Security](#security).

<p align="center">
  <img src="https://raw.githubusercontent.com/Karun982/MeetBuddy/main/docs/screenshots/auth-signup.png" alt="MeetBuddy authentication" width="92%" />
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
    BE -->|JSON responses| FE
    BE <-->|Read / Write| DB
```

### End-to-end flow

1. **Authenticate:** register or sign in at `/register` or `/login`. FastAPI issues a short-lived JWT (held in React memory) and a rotating `HttpOnly` refresh cookie, stored as a SHA-256 hash in SQLite.
2. **Capture:** from `/dashboard` or `/meetings`, upload an audio/video file, paste or import a transcript, or send the **Attendee live bot** to a Meet, Zoom or Teams link.
3. **Transcribe:** recordings are preprocessed with FFmpeg when needed and transcribed by AssemblyAI or Groq Whisper into timestamped, speaker-labeled `TranscriptSegment` rows.
4. **Analyze with Gemini:** on `/meetings/[id]`, generate AI summaries, 6-section Conversation Intelligence and action items, all grounded in the stored transcript.
5. **Track and review:** playback in the docked media player stays in sync with transcript segments and chapters. Personal notes autosave in the **Notepad** tab, and due-task reminders surface in the **Notification Bell** and `/tasks`.

---

## Database Schema

MeetBuddy uses **SQLite** (WAL mode, `PRAGMA foreign_keys=ON`) with **17 normalized tables** managed by SQLAlchemy 2.0 and Alembic migrations `0001`–`0009`. All primary keys are 36-character UUID4 strings.

```mermaid
erDiagram
    users ||--o{ user_sessions : "has"
    users ||--o{ meetings : "owns"
    users ||--o{ transcripts : "owns"
    users ||--o{ meeting_summaries : "owns"
    users ||--o{ meeting_intelligence : "owns"
    users ||--o{ action_items : "owns"
    users ||--o{ action_items : "assigned_to"
    users ||--o{ meeting_notes : "writes"
    users ||--o{ notifications : "receives"
    users ||--o| notification_preferences : "configures"

    meetings ||--o{ meeting_participants : "has"
    meetings ||--o| transcripts : "has"
    meetings ||--o| meeting_summaries : "has"
    meetings ||--o| meeting_intelligence : "has"
    meetings ||--o{ action_items : "has"
    meetings ||--o{ meeting_notes : "has"
    meetings ||--o{ notifications : "triggers"

    transcripts ||--o{ transcript_segments : "contains"

    meeting_intelligence ||--o{ meeting_topics : "extracts"
    meeting_intelligence ||--o{ meeting_chapters : "segments"
    meeting_intelligence ||--o{ meeting_key_moments : "highlights"
    meeting_intelligence ||--o{ meeting_questions : "tracks"
    meeting_intelligence ||--o{ meeting_speaker_insights : "measures"

    action_items ||--o{ notifications : "reminds"

    users {
        string id PK
        string full_name
        string email UK
        string hashed_password
        boolean is_active
    }
    user_sessions {
        string id PK
        string user_id FK
        string token_hash UK
        datetime expires_at
        datetime revoked_at
    }
    meetings {
        string id PK
        string user_id FK
        string title
        datetime meeting_date
        int duration
        string source_type
        string stored_filename UK
        string file_path
        string status
    }
    transcripts {
        string id PK
        string meeting_id FK
        string user_id FK
        string provider
        string status
        boolean has_speaker_labels
    }
    transcript_segments {
        string id PK
        string transcript_id FK
        int sequence_number
        string speaker_label
        text text
        float start_time
        float end_time
    }
    meeting_summaries {
        string id PK
        string meeting_id FK
        text overview
        json detailed_summary
        json key_points
        json decisions
    }
    meeting_intelligence {
        string id PK
        string meeting_id FK
        string transcript_fingerprint
        string timing_precision
    }
    action_items {
        string id PK
        string meeting_id FK
        string user_id FK
        string assignee_user_id FK
        string title
        date due_date
        string priority
        string status
    }
    meeting_notes {
        string id PK
        string meeting_id FK
        string user_id FK
        text content
    }
    notifications {
        string id PK
        string user_id FK
        string type
        boolean is_read
        string dedupe_key
    }
```

| Table | Purpose | Key Constraints & Relationships |
| :--- | :--- | :--- |
| `users` | Registered user accounts | `email` (`UNIQUE`), cascades on delete to all user-owned records |
| `user_sessions` | Rotating refresh token sessions | `user_id` → `users.id` (`CASCADE`), `token_hash` (`UNIQUE`, SHA-256) |
| `meetings` | Meeting & recording metadata | `user_id` → `users.id` (`CASCADE`), `stored_filename` (`UNIQUE`), `duration >= 0`, `file_size > 0` |
| `meeting_participants` | Normalized meeting attendees | `meeting_id` → `meetings.id` (`CASCADE`), `UNIQUE(meeting_id, name)` |
| `transcripts` | Canonical transcript per meeting | `meeting_id` → `meetings.id` (`UNIQUE`, `CASCADE`), `user_id` → `users.id` (`CASCADE`) |
| `transcript_segments` | Ordered speech utterances | `transcript_id` → `transcripts.id` (`CASCADE`), `UNIQUE(transcript_id, sequence_number)` |
| `meeting_summaries` | Gemini structured summaries | `meeting_id` → `meetings.id` (`UNIQUE`, `CASCADE`), JSON `detailed_summary`, `key_points`, `decisions`, `topics`, `chapters` |
| `meeting_intelligence` | Conversation intelligence container | `meeting_id` → `meetings.id` (`UNIQUE`, `CASCADE`), `transcript_fingerprint`, `timing_precision` |
| `meeting_topics` | Extracted discussion topics | `intelligence_id` → `meeting_intelligence.id` (`CASCADE`), `UNIQUE(intelligence_id, sequence_number)` |
| `meeting_chapters` | Chronological meeting chapters | `intelligence_id` → `meeting_intelligence.id` (`CASCADE`), `UNIQUE(intelligence_id, sequence_number)` |
| `meeting_key_moments` | Categorized key moments | `intelligence_id` → `meeting_intelligence.id` (`CASCADE`), `category` check constraint |
| `meeting_questions` | Tracked questions & resolutions | `intelligence_id` → `meeting_intelligence.id` (`CASCADE`), `status` (`answered`, `unresolved`, `partially_answered`) |
| `meeting_speaker_insights` | Deterministic speaker metrics | `intelligence_id` → `meeting_intelligence.id` (`CASCADE`), `UNIQUE(intelligence_id, speaker_name)` |
| `action_items` | AI-extracted & manual tasks | `meeting_id` → `meetings.id` (`CASCADE`, nullable), `user_id` (`CASCADE`), `assignee_user_id` (`SET NULL`) |
| `meeting_notes` | Personal Markdown notes | `UNIQUE(meeting_id, user_id)`, cascades from `meetings.id` and `users.id` |
| `notifications` | In-app alerts & task reminders | `UNIQUE(user_id, dedupe_key)`, cascades from `users.id`, `meetings.id`, `action_items.id` |
| `notification_preferences` | Per-user alert toggles | `user_id` → `users.id` (`UNIQUE`, `CASCADE`) |

For full column-by-column definitions, indexes, and Alembic migration history, see [`docs/architecture/06-database-architecture.md`](docs/architecture/06-database-architecture.md).

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React, TypeScript, Tailwind CSS, Lucide Icons |
| **Backend** | Python 3.11–3.13, FastAPI, Uvicorn, Pydantic and Pydantic Settings, `python-multipart`, `httpx` |
| **Speech-to-Text and Bot** | Groq Whisper (`whisper-large-v3-turbo`), AssemblyAI (`universal-2`), Attendee Bot API, FFmpeg |
| **AI Intelligence** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) via `google-genai` |
| **Authentication** | `bcrypt` (rounds=12), `PyJWT` (HS256), `HttpOnly` refresh cookies with SHA-256 token rotation |
| **Database** | SQLite (`PRAGMA foreign_keys=ON`), SQLAlchemy 2.0, Alembic migrations `0001` to `0009` |
| **Testing** | `pytest`, `httpx` (FastAPI `TestClient`), Node `tsx --test` |

---

## Getting Started

### Prerequisites

- **Node.js** `22+` and npm
- **Python** `3.11–3.13` with `pip` and `venv`
- **FFmpeg** (`brew install ffmpeg`, `sudo apt install ffmpeg` or `winget install Gyan.FFmpeg`)
- **Git**

### Backend (terminal 1)

```bash
git clone https://github.com/Karun982/MeetBuddy.git
cd MeetBuddy/backend
python3.11 -m venv venv
source venv/bin/activate        # Windows (PowerShell): .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m app.seed              # optional demo data
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend (terminal 2, from the repository root)

```bash
cd frontend
npm install
cp .env.example .env.local      # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open **http://localhost:3000**. API docs are at http://localhost:8000/docs and the health check at http://localhost:8000/health.

### Environment variables (`backend/.env`)

| Variable | Required? | Purpose |
| :--- | :--- | :--- |
| `JWT_SECRET_KEY` | Recommended | Persistent JWT signing key across restarts (auto-generated in memory in dev if blank) |
| `GEMINI_API_KEY` | For AI features | Gemini key for summaries, action items and conversation intelligence |
| `ASSEMBLYAI_API_KEY` | Optional | Speaker-diarized transcription (`universal-2`) |
| `GROQ_API_KEY` | Optional | Fast Whisper transcription (`whisper-large-v3-turbo`) |
| `ATTENDEE_API_KEY` | Optional | Live meeting bot for Google Meet, Zoom and Teams |

You can try the app without speech-to-text keys by using demo data or uploading `.txt`, `.vtt` or `.json` transcripts.

### Demo account (local development)

`demo@meetbuddy.ai` / `MeetBuddyDemo123`

> [!WARNING]
> The backend creates this account on startup when `ENVIRONMENT=development`, which is the template default. Set `ENVIRONMENT=production` on any server others can reach. To enable the demo account on a deployed site, set `SEED_DEMO_DATA=true` **and** `SEED_DEMO_PASSWORD=<your-chosen-password>` in the backend environment (e.g. Render env vars) and restart the service; without an explicit password it is never seeded outside development. Changing these does not remove an account that already exists.

<details>
<summary><b>Troubleshooting</b></summary>

- **Video uploads fail audio extraction:** make sure `ffmpeg` is installed and on your `PATH` (`ffmpeg -version`).
- **Blank page at `localhost:3000` after `npm run build`:** clear the dev cache with `rm -rf frontend/.next` and restart `npm run dev`.
- **Login or refresh does not stick locally:** access the frontend and backend consistently through `localhost` (`http://localhost:3000` to `http://localhost:8000`). Do not mix `localhost` and `127.0.0.1`.

</details>

---

## API Overview

Base path: `/api/v1`. With the backend running locally, the full reference is at `/docs` (disabled when `DEBUG=false`).

| Area | Routes |
| :--- | :--- |
| Auth and users | `/auth/*`, `/users/me` |
| Meetings, uploads and live bot | `/meetings*` |
| Summaries, intelligence and notes | `/meetings/{id}/summary`, `/intelligence`, `/notes` |
| Tasks | `/action-items*` |
| Notifications | `/notifications*` |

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

## Privacy and Consent

- **Get consent before recording.** Tell participants when a bot or recording is in use, and follow the laws that apply to them.
- **Data leaves your server** when these features are used: audio goes to AssemblyAI or Groq, transcripts go to Google Gemini, and live calls are handled by Attendee. Check each provider's retention terms.
- **Storage:** meeting data is kept in SQLite and recordings on the server's disk.

---

## Testing

```bash
# Backend (from backend/, with the virtual environment active)
# Backend tests use isolated in-memory SQLite — no alembic/local DB needed
pytest -v

# Frontend (from frontend/)
TSX_TSCONFIG_PATH=tsconfig.test.json npx tsx --test "tests/**/*.test.tsx" "src/**/*.test.tsx"   # PowerShell: set $env:TSX_TSCONFIG_PATH first
./node_modules/.bin/tsc --noEmit
npm run build
```

---

## Deployment

**Live app:** https://meet-buddy-seven.vercel.app

> [!IMPORTANT]
> SQLite and uploaded recordings need persistent storage. On Render, attach a persistent disk at `/var/data` (paid plan); without it, data is lost on redeploy or restart.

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