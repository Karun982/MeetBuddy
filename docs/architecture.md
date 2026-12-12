# MeetBuddy — System Architecture (Phases 1–8)

## 1. Overall Architecture

MeetBuddy is designed as a **full-stack decoupled web application** with a **Next.js (TypeScript)** frontend communicating over HTTP REST-style APIs with a **FastAPI (Python) Modular Monolith** backend backed by **SQLite**, **SQLAlchemy 2.0**, **Alembic**, and **local server media storage**.

```text
+------------------------------------------+
|  Browser (User)                          |
|  http://localhost:3000                   |
+--------------------+---------------------+
                     |
                     v
+------------------------------------------+
|  Frontend (Next.js + React + TypeScript) |
|  - Landing Page UI (/)                   |
|  - Auth Pages (/login, /register)        |
|  - Meeting Dashboard (/dashboard)        |
|  - Meeting Details (/meetings/[id])      |
|  - Centralized Tasks Dashboard (/tasks)  |
|  - Protected Profile (/profile)          |
|  - AuthContext (JWT in React memory)     |
|  - ProtectedRoute & GuestOnlyRoute       |
|  - apiRequest() + apiUploadWithProgress()|
|  - Dev Health Check (/dev/health)        |
+--------------------+---------------------+
                     |  HTTP / JSON & multipart/form-data
                     |  Authorization: Bearer <15m JWT>
                     |  HttpOnly Refresh Cookie + X-Requested-With
                     |  NEXT_PUBLIC_API_BASE_URL = http://localhost:8000/api/v1
                     v
+------------------------------------------+
|  Backend (FastAPI Modular Monolith)      |
|  http://localhost:8000                   |
|  - /api/v1 Versioned Router              |
|  - Core: Config, Logging, Errors         |
|  - Modules:                              |
|    * authentication (Phase 2)            |
|    * meetings (Phase 3)                  |
|    * transcription (Phase 4)             |
|    * intelligence (Phases 5 & 7)        |
|    * action_items (Phase 6)              |
|    * notepad (Phase 8)                   |
|    * 3 prepared domain modules (Ph 9–11) |
+-------------+---------------+------------+
              |               |
              v               v
+---------------------+  +---------------------------------------+
| SQLite Database     |  | Local Media Storage (Dev)             |
| (meetbuddy.db)      |  | backend/storage/meetings/             |
| PRAGMA foreign_keys |  |   audio/<uuid>.<ext>                  |
| Tables:             |  |   video/<uuid>.<ext>                  |
| - users             |  +---------------------------------------+
| - user_sessions     |
| - meetings          |
| - transcripts       |
| - transcript_seg... |
| - meeting_summaries |
| - meeting_intell... |
| - action_items      |
| - meeting_notes     |
+---------------------+
```

**Core Boundary Rule:** The frontend **never** connects directly to SQLite or the server filesystem. All authentication, password hashing, token verification, file validation, disk storage, database operations, and future AI API calls happen exclusively inside the FastAPI backend.

---

## 2. Why Modular Monolith Architecture?

We intentionally chose a **Modular Monolith** over both a tangled monolith and microservices:

- **Single deployable backend process:** One FastAPI application, one database, and one local command (`uvicorn app.main:app --reload`).
- **Clear domain boundaries:** Each business capability lives inside its own dedicated package under `backend/app/modules/` (`models.py`, `schemas.py`, `service.py`, `router.py`, and module-specific helpers like `security.py` and `dependencies.py`).
- **Easy future scaling:** Because boundaries are clean from Day 1, heavy workloads (such as audio transcription in Phase 4) can later move to background workers without rewriting core APIs.

---

## 3. Phase 2 Authentication Architecture (JWT + HttpOnly Refresh Cookie)

MeetBuddy implements **short-lived JWT access tokens paired with server-managed rotating refresh tokens**:

| Component | Implementation | Why This Choice |
| :--- | :--- | :--- |
| **Password Hashing** | `bcrypt` (cost factor 12, unique random salt per user, max 72 UTF-8 bytes) | Slow by design against brute-force attacks; plaintext passwords are never stored and hashes are never returned in API responses. |
| **Access Token** | Short-lived HS256 JWT (15 minutes, `PyJWT`), stored **only in React memory** | Fast stateless verification on protected APIs (`Authorization: Bearer <token>`), and never written to `localStorage`/`sessionStorage` (protecting against XSS token theft). |
| **Refresh Token** | 48-byte cryptographically random token stored in an **`HttpOnly` cookie** (`SameSite=lax`, path `/api/v1/auth`) | Browser JavaScript cannot read the cookie; enables seamless session restoration across page reloads. |
| **Refresh Persistence & Rotation** | Only the **64-character SHA-256 hash** (`token_hash`) is saved in SQLite `user_sessions` | Even if the database is leaked, raw refresh tokens cannot be recovered. Every `POST /api/v1/auth/refresh` revokes the old session and issues a brand-new cookie + JWT; `POST /api/v1/auth/logout` revokes it immediately. |
| **CSRF Protection** | `verify_csrf_protection` on cookie endpoints (`/refresh`, `/logout`) | Requires a trusted `Origin` matching `CORS_ORIGINS` or `X-Requested-With: XMLHttpRequest`, blocking cross-site form forgery. |

### Authentication Module Structure (`backend/app/modules/authentication/`)
- `models.py` — SQLAlchemy `User` and `UserSession` models with cascade delete relationships (`sessions` and `meetings`).
- `schemas.py` — Pydantic request/response schemas (normalizes emails to lowercase, enforces password rules, excludes `hashed_password` from responses).
- `security.py` — `bcrypt` hash/verify helpers, JWT encode/decode, opaque refresh token generator + SHA-256 hasher, and `HttpOnly` cookie helpers.
- `dependencies.py` — Reusable `get_current_user` (validates Bearer JWT & active user for all protected endpoints) and `verify_csrf_protection`.
- `service.py` — Business logic for registration, login, refresh rotation, logout revocation, and profile updates.
- `router.py` — `auth_router` (`/api/v1/auth/*`) and `users_router` (`/api/v1/users/*`).

---

## 4. Phase 3 Meeting Management & Storage Architecture

### Meetings Module Structure (`backend/app/modules/meetings/`)
- `models.py` — `Meeting` ORM model plus `MeetingStatus`, `MeetingSourceType`, and `MeetingFileType` enums with database `CheckConstraint`s (`duration >= 0`, `file_size > 0`) and composite index `(user_id, meeting_date)`.
- `schemas.py` — `MeetingCreateRequest`, `MeetingUpdateRequest`, `MeetingResponse` (with computed `has_recording`, intentionally omitting `file_path` and `stored_filename`), `MeetingListResponse`, `MeetingDeleteResponse`, and `MeetingStatsResponse`.
- `dependencies.py` — `get_owned_meeting`: validates UUID format (`400 Bad Request` on malformed IDs) and enforces `Meeting.user_id == current_user.id` (`404 Not Found` on missing or non-owned meetings to prevent IDOR enumeration).
- `service.py` — CRUD operations (`create_meeting`, `list_user_meetings`, `update_meeting` using `model_fields_set`), secure streaming upload (`upload_meeting_recording`), transactional delete (`delete_meeting`), and single-pass conditional aggregation (`get_user_meeting_stats`).
- `router.py` — `meetings_router` mounted under `/api/v1/meetings`, placing static routes (`/stats`, `/upload`) ahead of parameterized `/{meeting_id}` routes.

### Audio/Video Upload & Local Storage Workflow
1. **Format & MIME Validation:** Validates the uploaded filename against allowlisted audio (`.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg`, `.flac`) and video (`.mp4`, `.mov`, `.mkv`, `.webm`) extensions and checks the declared MIME type when provided.
2. **Safe Filename & Containment:** Strips directory components from `original_filename` (for display metadata only), generates an unpredictable `<uuid><ext>` server filename, places it under `backend/storage/meetings/audio/` or `video/`, and verifies `target_path.resolve().is_relative_to(storage_root.resolve())`.
3. **Chunked Streaming & Limit Enforcement:** Reads uploads in 1 MB chunks rather than loading entire files into RAM. Rejects empty `0`-byte files (`400`) and files exceeding `MAX_UPLOAD_SIZE_MB` (`413`), immediately removing any partial file on disk.
4. **Atomicity & Cleanup:** If the SQLite commit fails after writing the file, the newly written file is unlinked in an exception handler. On `DELETE /api/v1/meetings/{id}`, the service flushes the delete inside a transaction, unlinks the stored file (rolling back with `500` if an `OSError` prevents deletion), and then commits.

### Meeting Processing Status Lifecycle
- `pending` — Manual meeting metadata record created without an attached recording.
- `uploaded` — Audio or video recording successfully validated, stored on disk, and ready for Phase 4 transcription.
- `processing` — Reserved for Phase 4 background transcription jobs.
- `completed` — Reserved for Phase 4+ once transcription finishes.
- `failed` — Reserved for Phase 4+ if transcription fails.

### Dashboard Aggregation (`GET /api/v1/meetings/stats`)
- Computes total meetings, counts per status, audio vs. video totals, and total stored bytes in a **single SQLite `SELECT` pass** using `COUNT(*)` and `SUM(CASE WHEN ...)` filtered strictly by `user_id == current_user.id`, paired with a lightweight query for the 5 most recent meetings.

For a deeper walkthrough of Phase 3 workflows and interview talking points, see [`docs/meeting-management.md`](meeting-management.md).

---

## 5. Database Schema (Alembic Migrations `0001` – `0005`)

### Table 1: `users` (`0001_create_users_and_user_sessions.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique user identifier |
| `full_name` | `String(120)` | `NOT NULL` | Display name shown in workspace |
| `email` | `String(255)` | `NOT NULL`, `UNIQUE`, Indexed | Lowercased login identifier |
| `hashed_password` | `String(255)` | `NOT NULL` | `bcrypt` password hash only |
| `is_active` | `Boolean` | `NOT NULL`, default `True` | Soft deactivation flag |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Account creation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last profile update timestamp |

### Table 2: `user_sessions` (`0001_create_users_and_user_sessions.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique session identifier |
| `user_id` | `String(36)` | FK -> `users.id` (`ON DELETE CASCADE`), Indexed | Owning user |
| `token_hash` | `String(64)` | `NOT NULL`, `UNIQUE`, Indexed | SHA-256 hex digest of refresh token |
| `expires_at` | `DateTime(tz)` | `NOT NULL`, UTC | Refresh session expiration (7 days default) |
| `revoked_at` | `DateTime(tz)` | Nullable, UTC | Timestamp when rotated or logged out |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Session creation time |
| `last_used_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last activity timestamp |

### Table 3: `meetings` (`0002_create_meetings_table.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique meeting identifier (non-guessable) |
| `user_id` | `String(36)` | FK -> `users.id` (`ON DELETE CASCADE`), Indexed | Meeting owner |
| `title` | `String(200)` | `NOT NULL` | Meeting title |
| `description` | `Text` | Nullable | Optional meeting notes/context |
| `meeting_date` | `DateTime(tz)` | `NOT NULL`, UTC, Indexed | Scheduled or recorded date/time |
| `duration` | `Integer` | Nullable, `CHECK (duration >= 0)` | Optional duration in seconds |
| `source_type` | `String(32)` | `NOT NULL`, default `"manual"` | `"manual"` or `"upload"` |
| `original_filename` | `String(255)` | Nullable | Original uploaded filename (metadata only) |
| `stored_filename` | `String(255)` | Nullable, `UNIQUE` | UUID-generated safe filename on disk |
| `file_path` | `String(500)` | Nullable | Internal relative disk path (never exposed in API responses) |
| `file_type` | `String(16)` | Nullable | `"audio"` or `"video"` |
| `file_size` | `BigInteger` | Nullable, `CHECK (file_size > 0)` | File size in bytes |
| `status` | `String(24)` | `NOT NULL`, Indexed | `"pending"`, `"uploaded"`, `"processing"`, `"completed"`, or `"failed"` |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Record creation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last modification timestamp |

- **User–Meeting Relationship:** One `User` owns many `Meeting` records (`User.meetings` <-> `Meeting.user`). Deleting a user cascades to their meetings (`ON DELETE CASCADE`), and a composite index `(user_id, meeting_date)` keeps per-user dashboard queries fast.
- **Why Binary Files Are Not Stored in SQLite:** Storing large audio/video blobs directly in SQLite inflates database size, slows backups/queries, and increases write contention. Instead, recordings live on local disk (`backend/storage/meetings/`) while SQLite stores only fast, queryable metadata.

### Table 4: `transcripts` (`0003_create_transcripts_tables.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique transcript identifier |
| `meeting_id` | `String(36)` | FK -> `meetings.id` (`ON DELETE CASCADE`), `UNIQUE`, Indexed | 1-to-1 link to parent meeting (one canonical transcript per meeting) |
| `user_id` | `String(36)` | FK -> `users.id` (`ON DELETE CASCADE`), Indexed | Owning user |
| `provider` | `String(32)` | `NOT NULL` | `"groq"` or `"assemblyai"` |
| `model_name` | `String(64)` | Nullable | Exact provider model used (e.g., `whisper-large-v3-turbo`, `universal-2`) |
| `language` | `String(32)` | Nullable | Detected or configured language code |
| `full_text` | `Text` | Nullable | Complete generated transcript text |
| `status` | `String(24)` | `NOT NULL`, Indexed | `"pending"`, `"processing"`, `"completed"`, or `"failed"` |
| `has_speaker_labels` | `Boolean` | `NOT NULL`, default `False` | `True` only when real diarization speaker labels exist |
| `duration` | `Float` | Nullable, `CHECK (duration >= 0)` | Audio/transcript duration in seconds |
| `error_message` | `Text` | Nullable | Error explanation when transcription fails |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Record creation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last update timestamp |

### Table 5: `transcript_segments` (`0003_create_transcripts_tables.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique segment identifier |
| `transcript_id` | `String(36)` | FK -> `transcripts.id` (`ON DELETE CASCADE`), Indexed | Parent transcript |
| `sequence_number` | `Integer` | `NOT NULL`, `CHECK (>= 0)`, Unique with `transcript_id` | Chronological playback order |
| `speaker_label` | `String(64)` | Nullable | Diarized label (e.g., `"Speaker A"`), or `NULL` when unavailable |
| `text` | `Text` | `NOT NULL` | Spoken text for this segment |
| `start_time` | `Float` | Nullable, `CHECK (>= 0)` | Segment start offset in **seconds** |
| `end_time` | `Float` | Nullable, `CHECK (>= 0)` | Segment end offset in **seconds** |
| `confidence` | `Float` | Nullable, `CHECK (0.0 <= confidence <= 1.0)` | Optional provider confidence score |

- **Canonical Storage Rule:** Both "with speaker labels" and "without speaker labels" views are derived from the same `transcript_segments` rows—never stored as duplicate transcripts. Deleting a `Meeting` cascades automatically to its `Transcript` and all `TranscriptSegment` rows.

### Table 6: `meeting_summaries` (`0004_create_meeting_summaries_table.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique summary identifier |
| `meeting_id` | `String(36)` | `UNIQUE`, FK -> `meetings.id` (`ON DELETE CASCADE`), Indexed | One canonical AI summary per meeting |
| `user_id` | `String(36)` | FK -> `users.id` (`ON DELETE CASCADE`), Indexed | Owning user for scoped lookups |
| `model_name` | `String(64)` | Nullable | Gemini model used (e.g., `gemini-3.5-flash-lite`) |
| `overview` | `Text` | `NOT NULL` | Concise meeting overview |
| `detailed_summary` | `JSON` | `NOT NULL` | Structured `[{heading, content}]` sections |
| `key_points` | `JSON` | `NOT NULL` | Structured list of key discussion points |
| `decisions` | `JSON` | `NOT NULL` | Structured `[{description, context, speaker}]` list |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Initial generation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last regeneration timestamp |

### Table 7: `action_items` (`0005_create_action_items_table.py`)
| Column | Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` (UUID) | Primary Key | Unique action item identifier |
| `meeting_id` | `String(36)` | Nullable, FK -> `meetings.id` (`ON DELETE CASCADE`), Indexed | Optional source meeting (`NULL` for standalone manual tasks) |
| `user_id` | `String(36)` | `NOT NULL`, FK -> `users.id` (`ON DELETE CASCADE`), Indexed | Owning authenticated user |
| `title` | `String(255)` | `NOT NULL` | Concise task title |
| `description` | `Text` | Nullable | Optional task details |
| `assignee` | `String(120)` | Nullable | Extracted or manually entered responsible person |
| `assignee_user_id` | `String(36)` | Nullable, FK -> `users.id` (`ON DELETE SET NULL`), Indexed | Optional mapped user ID when matched reliably |
| `due_date` | `Date` | Nullable, Indexed | Resolved or manual ISO calendar date (`YYYY-MM-DD`) |
| `priority` | `String(16)` | `NOT NULL`, `CHECK (low/medium/high)` | Task urgency |
| `status` | `String(24)` | `NOT NULL`, `CHECK (pending/in_progress/completed)` | Task completion state |
| `source_type` | `String(24)` | `NOT NULL`, `CHECK (ai_generated/manual)` | Origin (`ai_generated` or `manual`) |
| `source_speaker` | `String(120)` | Nullable | Transcript speaker label (AI tasks) |
| `source_timestamp` | `Float` | Nullable, `CHECK (>= 0)` | Transcript timestamp in seconds (AI tasks) |
| `source_context` | `Text` | Nullable | Supporting transcript snippet (AI tasks) |
| `created_at` | `DateTime(tz)` | `NOT NULL`, UTC | Creation timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, UTC | Last update timestamp |

---

## 6. REST API Endpoints (Phases 1–6)

| Method | Endpoint | Auth Required | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | No | Backend connectivity health check |
| `POST` | `/api/v1/auth/register` | No | Register a new user (`201`, `409`, `422`) |
| `POST` | `/api/v1/auth/login` | No | Verify credentials, return JWT + set `HttpOnly` refresh cookie (`200`, `401`, `403`) |
| `POST` | `/api/v1/auth/refresh` | `HttpOnly` cookie + CSRF | Rotate refresh cookie and issue a fresh 15-min JWT (`200`, `401`, `403`) |
| `POST` | `/api/v1/auth/logout` | `HttpOnly` cookie + CSRF | Revoke session in SQLite and clear cookie (`200`, `403`) |
| `GET` | `/api/v1/auth/me` | Bearer JWT | Return current authenticated user profile (`200`, `401`, `403`) |
| `PUT` | `/api/v1/users/me` | Bearer JWT | Update authenticated user's `full_name` (`200`, `401`, `422`) |
| `GET` | `/api/v1/meetings/stats` | Bearer JWT | Return current user's meeting counts by status, storage bytes, and recent meetings (`200`, `401`) |
| `POST` | `/api/v1/meetings/upload` | Bearer JWT | Upload audio/video recording (`multipart/form-data`), validate & save on disk (`201`, `400`, `401`, `413`, `422`) |
| `POST` | `/api/v1/meetings` | Bearer JWT | Create a meeting metadata record owned by current user (`201`, `401`, `422`) |
| `GET` | `/api/v1/meetings` | Bearer JWT | List current user's meetings sorted newest first (`200`, `401`) |
| `GET` | `/api/v1/meetings/{meeting_id}` | Bearer JWT | Retrieve details of a single owned meeting (`200`, `400`, `401`, `404`) |
| `PUT` | `/api/v1/meetings/{meeting_id}` | Bearer JWT | Update editable metadata on an owned meeting (`200`, `400`, `401`, `404`, `422`) |
| `DELETE` | `/api/v1/meetings/{meeting_id}` | Bearer JWT | Delete an owned meeting and safely unlink its stored recording (`200`, `400`, `401`, `404`, `500`) |
| `POST` | `/api/v1/meetings/{meeting_id}/transcribe` | Bearer JWT | Queue background transcription with Groq Whisper or AssemblyAI (`202`, `400`, `401`, `404`, `409`, `503`) |
| `GET` | `/api/v1/meetings/{meeting_id}/transcription-status` | Bearer JWT | Poll live transcription lifecycle state and provider availability (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/transcript` | Bearer JWT | Retrieve stored canonical transcript and ordered segments (`200`, `400`, `401`, `404`) |
| `POST` | `/api/v1/meetings/{meeting_id}/transcribe/retry` | Bearer JWT | Retry a failed transcription using the existing recording (`202`, `400`, `401`, `404`, `409`, `503`) |
| `POST` | `/api/v1/meetings/{meeting_id}/summary/generate` | Bearer JWT | Generate and save a structured Gemini 3.5 Flash-Lite summary (`201`, `400`, `401`, `404`, `409`, `502`/`503`/`504`) |
| `GET` | `/api/v1/meetings/{meeting_id}/summary` | Bearer JWT | Retrieve saved AI summary for an owned meeting (`200`, `400`, `401`, `404`) |
| `POST` | `/api/v1/meetings/{meeting_id}/summary/regenerate` | Bearer JWT | Regenerate and update the canonical AI summary in place (`200`, `400`, `401`, `404`, `502`/`503`/`504`) |
| `POST` | `/api/v1/meetings/{meeting_id}/action-items/extract` | Bearer JWT | Extract and deduplicate AI action items from an owned meeting's completed transcript (`200`, `400`, `401`, `404`, `502`/`503`/`504`) |
| `GET` | `/api/v1/meetings/{meeting_id}/action-items` | Bearer JWT | Retrieve all action items for an owned meeting (`200`, `400`, `401`, `404`) |
| `POST` | `/api/v1/action-items` | Bearer JWT | Create a manual task optionally linked to an owned meeting (`201`, `401`, `404`, `422`) |
| `GET` | `/api/v1/action-items` | Bearer JWT | List current user's tasks with status, priority, assignee, meeting, and due-date filters + global overview counts (`200`, `400`, `401`) |
| `PATCH` | `/api/v1/action-items/{task_id}` | Bearer JWT | Partially update task title, description, assignee, due date, priority, or status (`200`, `400`, `401`, `404`, `422`) |
| `DELETE` | `/api/v1/action-items/{task_id}` | Bearer JWT | Delete an owned action item (`200`, `400`, `401`, `404`) |
| `POST` | `/api/v1/meetings/{meeting_id}/intelligence/generate` | Bearer JWT | Generate or reuse Phase 7 Topic & Conversation Intelligence (`200`, `400`, `401`, `404`, `502`/`503`/`504`) |
| `POST` | `/api/v1/meetings/{meeting_id}/intelligence/regenerate` | Bearer JWT | Regenerate and atomically replace Phase 7 conversation intelligence (`200`, `400`, `401`, `404`, `502`/`503`/`504`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence` | Bearer JWT | Retrieve consolidated Phase 7 intelligence with `is_stale` check (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/topics` | Bearer JWT | Retrieve extracted topics (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/chapters` | Bearer JWT | Retrieve chronological chapters (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/key-moments` | Bearer JWT | Retrieve categorized key moments (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/questions` | Bearer JWT | Retrieve tracked questions and resolution counts (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/intelligence/speakers` | Bearer JWT | Retrieve deterministic speaker participation insights (`200`, `400`, `401`, `404`) |
| `GET` | `/api/v1/meetings/{meeting_id}/notes` | Bearer JWT | Retrieve personal meeting notepad (`200`, `400`, `401`, `404`) |
| `PUT` | `/api/v1/meetings/{meeting_id}/notes` | Bearer JWT | Create or update personal meeting notepad (`200`, `400`, `401`, `404`, `422`) |
| `DELETE` | `/api/v1/meetings/{meeting_id}/notes` | Bearer JWT | Clear/delete personal meeting notepad (`200`, `400`, `401`, `404`) |

All errors follow one consistent JSON schema (`ErrorResponse`):
`{ "success": false, "error": { "code": "...", "message": "...", "details": ... } }`.

---

## 7. Frontend Responsibilities (`frontend/`)

- **Landing Page (`src/components/landing/`):** Fireflies-inspired marketing page (`/`); **Get Started** buttons navigate to `/register` (or `/dashboard` if already authenticated).
- **Auth UI (`src/components/auth/`):**
  - `AuthSplitLayout.tsx` — Dark split-screen layout matching the Fireflies login reference.
  - `LoginForm.tsx` & `RegisterForm.tsx` — Client-side validation, loading spinners, password visibility toggle, and backend error banners.
  - `ProfileView.tsx` — Protected profile screen rendered inside `WorkspaceShell` with editable full name and Log Out.
  - `ProtectedRoute.tsx` — Exports `<ProtectedRoute>` (redirects guests to `/login`) and `<GuestOnlyRoute>` (redirects signed-in users to `/dashboard`).
- **Workspace, Meeting, Transcription, Summary, & Task UI (`src/components/workspace/`, `src/components/meetings/`, `src/components/transcription/`, `src/components/intelligence/`, `src/components/action-items/`):**
  - `WorkspaceShell.tsx` — Shared Fireflies-inspired light workspace chrome (`220px` white sidebar with `Home`, `Meetings`, `Tasks`, `Profile & Settings`; `56px` white top bar; `#FAFAFC` canvas; `#EAECEF` hairlines).
  - `DashboardContainer.tsx` & `DashboardView.tsx` — Protected `/dashboard` view with Quick Actions row, `MeetingStatsCards`, Recently Uploaded Recordings strip, and `MeetingList` with status filtering + modals (`CreateMeetingModal`, `UploadMeetingModal`, `EditMeetingModal`, `DeleteMeetingDialog`).
  - `MeetingDetailContainer.tsx`, `MeetingDetailView.tsx`, `MeetingSummaryPanel.tsx`, `ConversationIntelligencePanel.tsx`, `MeetingActionItemsPanel.tsx`, & `TranscriptionPanel.tsx` — Protected `/meetings/[id]` view displaying meeting notes, recording metadata, edit/delete actions, Phase 5 AI Summary, Phase 7 Topic & Conversation Intelligence (Overview, Topics, Chapters, Key Moments, Questions, Speakers), Phase 6 Action Items (AI extraction + manual tasks + inline CRUD), and Phase 4 Speech-to-Text transcript viewer.
  - `TasksDashboardContainer.tsx`, `TasksDashboardView.tsx`, `ActionItemRow.tsx`, & `ActionItemFormModal.tsx` — Protected `/tasks` centralized To-Do dashboard with overview metrics, status/priority/due-date/meeting/assignee filters, clickable meeting links, and full task management.
- **Auth State (`src/context/AuthContext.tsx`):** Holds `user` and `accessToken` in memory only, runs silent session restore via `POST /api/v1/auth/refresh` on page load, deduplicates concurrent refresh requests, and exposes `withFreshToken()` so all Phase 2–6 requests automatically refresh & retry once when a 15-minute JWT expires.
- **API & Service Layer (`src/lib/api.ts`, `src/services/authService.ts`, `src/services/meetingService.ts`, `src/services/transcriptionService.ts`, `src/services/summaryService.ts`, `src/services/actionItemsService.ts`):** Uses native `fetch()` for JSON requests (with `65s` timeout on Gemini endpoints) and `apiUploadWithProgress()` (`XMLHttpRequest`) for genuine `0%–100%` multipart upload progress.

---

## 8. Backend Module Roadmap (Phases 2–11)

| Module | Status / Planned Phase | Responsibility |
| :--- | :--- | :--- |
| `authentication` | **Phase 2 (Complete)** | User registration, login, `bcrypt`, JWT + rotating `HttpOnly` refresh sessions, profiles |
| `meetings` | **Phase 3 (Complete)** | Meeting CRUD, audio/video uploads, validation, local storage, metadata, dashboard stats |
| `transcription` | **Phase 4 (Complete)** | Groq Whisper & AssemblyAI transcription, FFmpeg audio extraction, timestamps, speaker diarization (`docs/transcription.md`) |
| `intelligence` | **Phases 5 & 7 Complete** | **Phase 5:** Gemini 3.5 Flash-Lite structured meeting summarization (`docs/summarization.md`). **Phase 7:** Topic & conversation intelligence (`docs/conversation-intelligence.md`) |
| `action_items` | **Phase 6 (Complete)** | Gemini task extraction, assignees, deadlines, duplicate detection, manual CRUD, centralized To-Do dashboard (`docs/action-items.md`) |
| `notepad` | **Phase 8 (Complete)** | Personal per-user meeting notepad (`meeting_notes` table, Markdown toolbar, debounced autosave) |
| `search` | Phase 9 | SQLite FTS5 keyword search, filters, semantic/RAG cross-meeting Q&A |
| `collaboration` | Phase 10 | Workspaces, sharing, permissions, comments, mentions |
| `notifications` | Phase 11 | Reminders, processing alerts, productivity updates |

Any protected endpoint in Phases 7–11 simply injects `current_user: User = Depends(get_current_user)` (and `meeting: Meeting = Depends(get_owned_meeting)` for meeting-scoped routes).

---

## 9. Environment Variable Configuration

- **Backend (`backend/.env` from `backend/.env.example`):**
  - Core: `APP_NAME`, `APP_VERSION`, `ENVIRONMENT`, `DEBUG`, `LOG_LEVEL`, `API_V1_PREFIX`, `CORS_ORIGINS`, `DATABASE_URL`
  - Auth (Phase 2): `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `REFRESH_COOKIE_NAME`, `COOKIE_SECURE`, `COOKIE_SAMESITE`
  - Meeting Storage (Phase 3): `MEETINGS_STORAGE_DIR` (default `storage/meetings`), `MAX_UPLOAD_SIZE_MB` (default `100`)
  - Transcription & FFmpeg (Phase 4): `GROQ_API_KEY`, `GROQ_WHISPER_MODEL`, `GROQ_MAX_FILE_SIZE_MB`, `GROQ_TIMEOUT_SECONDS`, `ASSEMBLYAI_API_KEY`, `ASSEMBLYAI_SPEECH_MODEL`, `ASSEMBLYAI_POLL_INTERVAL_SECONDS`, `ASSEMBLYAI_TIMEOUT_SECONDS`, `ASSEMBLYAI_MAX_FILE_SIZE_MB`, `TRANSCRIPTION_TEMP_DIR`, `FFMPEG_BINARY`, `FFMPEG_TIMEOUT_SECONDS`
  - AI Summarization (Phase 5): `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-3.5-flash-lite`), `GEMINI_TIMEOUT_SECONDS` (default `60`), `GEMINI_MAX_RETRIES` (default `2`)
- **Frontend (`frontend/.env.local` from `frontend/.env.local.example`):**
  - `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`
- **Security Guarantee:** `.env`, `.env.local`, `*.db`, and media files under `backend/storage/meetings/` and `backend/storage/tmp/` are excluded via `.gitignore`. Secrets, Gemini/STT keys, and JWT signing keys never exist in frontend code.
