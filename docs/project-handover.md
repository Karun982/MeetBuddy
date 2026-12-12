# MeetBuddy — Current Project State & AI Handover

_Last updated: 2026-12-12_

## 1. Database & Migration Status
- **Database:** SQLite (`backend/meetbuddy.db`), SQLAlchemy 2.0, Alembic.
- **Current Head:** `0009_notifications` (`backend/alembic/versions/0009_create_notifications_tables.py`).
  - `0007_conversation_intelligence`: Phase 7 Topic & Conversation Intelligence tables.
  - `0008_meeting_notes`: Phase 8 Personal Meeting Notepad (`meeting_notes`, unique `(meeting_id, user_id)`).
  - `0009_notifications`: Phase 9 Notifications (`notifications`, `notification_preferences`).

## 2. Authentication & Session Management (Restored)
- Real JWT + `HttpOnly` refresh cookie authentication is active across `/api/v1/auth/*` (`register`, `login`, `refresh`, `logout`, `me`) and `/api/v1/users/me`.
- `get_current_user` (`backend/app/modules/authentication/dependencies.py`) strictly requires a valid `Authorization: Bearer <token>` JWT (`401` when missing/invalid).
- Frontend includes `/login`, `/register`, `ProtectedRoute`, `GuestOnlyRoute`, `AuthContext` silent session refresh, and a **Log Out** button in `WorkspaceShell.tsx`.
- FastAPI `_lifespan` in `backend/app/main.py` idempotently seeds the demo user (`demo@meetbuddy.ai`) and sample meetings once on startup if empty.

## 3. Speech-to-Text & Seeded Data
- **Real Transcription Retained:** `GroqWhisperProvider` and `AssemblyAIProvider` in `backend/app/modules/transcription/` remain intact for uploaded audio/video recordings.
- **Seeded Demo Data:** `backend/app/seed.py` idempotently seeds 3 sample meetings (`source_type="demo"`) with participants, speaker-labeled timestamped transcripts, summaries, Phase 7 intelligence, and action items.
- **UI Distinction:** `Demo` / `Demo Sample`, `Uploaded` / `Uploaded Recording`, and `Attendee Live Bot` badges in `MeetingList.tsx` and `MeetingDetailView.tsx`. Rest of the app works without STT or Attendee API keys.
- **Attendee Live Meeting Bot (`backend/app/modules/meetings/attendee_service.py`):**
  - `POST /api/v1/meetings/join-bot` dispatches an Attendee bot (`ATTENDEE_API_URL`, `ATTENDEE_API_KEY`) to Google Meet / Zoom / Teams and creates a `source_type="bot"` meeting.
  - `POST /api/v1/meetings/{meeting_id}/sync-bot` downloads Attendee's recorded audio and transcribes it with **AssemblyAI** (`ASSEMBLYAI_API_KEY`) when configured, or falls back to Attendee's `/transcript` endpoint.
  - `POST /api/v1/meetings/{meeting_id}/leave-bot` removes an active Attendee bot from the call (`POST /api/v1/bots/{id}/leave`).
  - Frontend: `JoinLiveMeetingModal.tsx` (accessible from the top-right **Capture ▾** dropdown -> **Add to live meeting** and `/meetings`) plus **Sync Live Transcript** and **Leave Meeting** buttons on `/meetings/[id]`.

## 4. Phase 9: Notifications & Productivity
- **Backend (`backend/app/modules/notifications/`):**
  - Models: `Notification`, `NotificationPreference`, `NotificationType`.
  - Routes (`/api/v1/notifications`): `GET ""`, `POST /sync-reminders`, `POST /read-all`, `GET/PUT /preferences`, `PATCH /{id}/read`, `DELETE /{id}`.
  - Non-blocking `emit_notification_safely` hooks in `transcription/service.py`, `intelligence/service.py`, `intelligence/conversation_service.py`, and `action_items/service.py`.
  - Idempotent due-soon and overdue task reminders via `dedupe_key`.
- **Frontend:** `notificationService.ts`, `NotificationBell.tsx` in `WorkspaceShell.tsx`, and category toggles in `SettingsPlaceholderView.tsx`.

## 5. Frontend Routes & UI Architecture
- `/` (`app/page.tsx`): Landing page (`LandingPage.tsx`), "Get Started" routes to `/dashboard`.
- `/dashboard` (`DashboardView.tsx`, `mode="home"`): Fireflies-inspired centered Home (`How can I help you today?`, command/search box, 4 quick-action tiles).
- `/meetings` (`app/meetings/page.tsx`, `mode="meetings"`): Fireflies-style split layout with `MeetingList` + right `MeetBuddy AI` quick-action rail.
- `/meetings/[id]`: Split-pane workspace (`AI Summary`, `Intelligence`, `Action Items`, `Notepad` tabs + `TranscriptionPanel` + `MeetingMediaPlayer`).
- `/tasks`: Centralized To-Do dashboard + **Extract AI Tasks** by meeting.
- `/integrations`: Coming Soon showcase (Real-time Meeting Bot, Zoom, Google Meet, Calendar, CRM, Team & Collaboration).
- `/profile` & `/settings`: Profile editor, notification preferences, and **Appearance (Light / Dark)** switch (`ThemeContext.tsx`, `#141316` obsidian dark theme in `globals.css`).

## 6. Verification Commands
- **Backend:** `cd backend && ./venv/bin/pytest -v` (last full run: `94 passed, 2 skipped`).
- **Frontend:** `cd frontend && ./node_modules/.bin/tsc --noEmit` (0 errors) and `npm run build` (`10/10` routes).
