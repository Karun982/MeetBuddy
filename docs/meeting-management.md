# MeetBuddy — Phase 3: Meeting Management & Dashboard Guide

This document explains how **Phase 3 (Meeting Management & Dashboard)** works end-to-end across the FastAPI backend, SQLite database, local recording storage, and Next.js frontend.

---

## 1. End-to-End User Flow

1. **Sign In & Redirect:** After logging in at `/login`, authenticated users land on `/dashboard` (protected by `<ProtectedRoute>`).
2. **Dashboard Overview:** `DashboardContainer` loads `GET /api/v1/meetings/stats` and `GET /api/v1/meetings` in parallel using `AuthContext.withFreshToken()`. If the 15-minute access token expired, the client silently rotates the `HttpOnly` refresh cookie once and retries automatically.
3. **Create a Manual Meeting:** Clicking **New Meeting** opens `CreateMeetingModal` and sends `POST /api/v1/meetings`. The new record is stored in SQLite with `source_type = "manual"` and `status = "pending"`.
4. **Upload an Audio/Video Recording:** Clicking **Upload Recording** (or **Uploads** in the sidebar) opens `UploadMeetingModal`.
   - Client-side checks validate extension, non-empty size, and `<= 100 MB` immediately for instant UX feedback.
   - `meetingService.uploadMeetingRecording()` builds a `FormData` payload and sends it via `apiUploadWithProgress()` (`XMLHttpRequest`) to `POST /api/v1/meetings/upload`, updating the live `0%–100%` progress bar.
   - The backend re-validates extension, MIME type, non-empty payload, and size limit while streaming in 1 MB chunks, saves the file under `backend/storage/meetings/{audio|video}/<uuid><ext>`, and commits a `Meeting` row with `source_type = "upload"` and `status = "uploaded"`.
5. **Inspect, Filter, Edit & Delete:**
   - Users can filter meetings by processing status (`All`, `Uploaded`, `Pending`, `Processing`, `Completed`, `Failed`) via backend query `?status=...`, and quickly filter loaded items by title from the top header bar.
   - Clicking a meeting navigates to `/meetings/[id]`, displaying full notes, recording metadata (`original_filename`, `file_type`, `file_size`), and current status.
   - Editing sends `PUT /api/v1/meetings/{id}` (partial updates handled cleanly via Pydantic `model_fields_set`).
   - Deleting sends `DELETE /api/v1/meetings/{id}`, removing both the SQLite row and its associated recording file on disk inside a rollback-safe transaction.

---

## 2. Supported Media Formats & Storage Layout

| Category | Allowed Extensions | Storage Subfolder |
| :--- | :--- | :--- |
| **Audio** | `.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg`, `.flac` | `backend/storage/meetings/audio/` |
| **Video** | `.mp4`, `.mov`, `.mkv`, `.webm` | `backend/storage/meetings/video/` |

- **Max Upload Size:** Controlled by `MAX_UPLOAD_SIZE_MB` in `backend/.env` (default `100` MB).
- **Filename Strategy:** The user's original filename (with directory components stripped) is kept solely as display metadata (`original_filename`). The actual file on disk always uses a server-generated UUID (`<uuid><ext>`) so two uploads named `standup.mp3` never overwrite each other and path traversal payloads like `../../etc/passwd` are neutralized.

---

## 3. Key Architectural & Security Decisions

- **Why `404` instead of `403` for other users' meetings?**
  In `get_owned_meeting`, querying with both `Meeting.id == meeting_id` and `Meeting.user_id == current_user.id` returns `404 Not Found` if a meeting belongs to someone else. This prevents attackers from confirming whether another user's meeting UUID exists (anti-IDOR enumeration).
- **Why hide `file_path` and `stored_filename` from API responses?**
  `MeetingResponse` only exposes safe metadata (`original_filename`, `file_type`, `file_size`, `has_recording`). Internal filesystem paths never leak to the browser.
- **Why `XMLHttpRequest` for uploads instead of `fetch()`?**
  Browser `fetch()` still lacks standardized upload progress events for request bodies (`xhr.upload.onprogress`). Keeping JSON requests on native `fetch()` (`apiRequest`) and multipart uploads on `apiUploadWithProgress` gives genuine byte-level progress while keeping zero third-party HTTP libraries.
- **Why single-pass SQLite conditional aggregation for `/meetings/stats`?**
  Instead of firing 8 separate `COUNT` queries or loading every meeting row into Python memory, `get_user_meeting_stats` computes all status counts, media counts, and total bytes in one SQL query using `SUM(CASE WHEN ...)` scoped to `current_user.id`.

---

## 4. Clean Handoff to Phase 4 (Transcription Engine)

Phase 3 intentionally stops at recording storage and status management—no transcripts or AI summaries are mocked. When **Phase 4** begins:
- The `transcription` module will read a `Meeting`'s internal `file_path` on the backend, transition `status` from `uploaded` -> `processing` -> `completed` (or `failed`), and store transcript segments linked via `meeting_id` FK.
- Existing Phase 3 dashboard KPIs, status badges, and `/meetings/[id]` detail routes will automatically reflect those live transitions with zero breaking changes.
