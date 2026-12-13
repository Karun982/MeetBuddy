# MeetBuddy Deployment Guide (Vercel + Render)

This guide covers deploying **MeetBuddy** with **Vercel** (Next.js frontend) and **Render** (FastAPI backend + SQLite).

---

## 1. Deploy Backend on Render

You can deploy either via the included [`render.yaml`](../render.yaml) Blueprint or manually as a Docker Web Service.

### Option A — Blueprint (`render.yaml`)
1. In the Render Dashboard, click **New + -> Blueprint** and select `https://github.com/Karun982/MeetBuddy`.
2. Render detects `render.yaml` at the repository root (`meetbuddy-api`, Docker runtime using `./backend/Dockerfile`, which pre-installs **FFmpeg**).
3. Provide values for the `sync: false` environment variables:
   - `CORS_ORIGINS`: Your Vercel frontend URL (set after Step 2, e.g. `https://meetbuddy.vercel.app`)
   - `GEMINI_API_KEY`: Google Gemini API key
   - `GROQ_API_KEY` and/or `ASSEMBLYAI_API_KEY`: Speech-to-text keys (optional if using seeded/manual transcripts)
   - `ATTENDEE_API_KEY`: Attendee live bot key (optional)

### Option B — Manual Render Web Service
- **Repository:** `Karun982/MeetBuddy`
- **Root Directory:** `backend`
- **Runtime:** `Docker` (recommended so `ffmpeg` is installed) — or `Python 3.11` with:
  - **Build Command:** `pip install -r requirements.txt`
  - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health`

### Required Render Environment Variables
| Variable | Value | Notes |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `production` | Disables dev auto-seeding, enforces `JWT_SECRET_KEY`, sets `DEBUG=false` |
| `DEBUG` | `false` | Disables `/docs`, `/redoc`, and SQL query echo |
| `JWT_SECRET_KEY` | *(random 32+ byte secret)* | Required in production (`generateValue: true` in `render.yaml`) |
| `COOKIE_SECURE` | `true` | Required for `SameSite=None` cookies |
| `COOKIE_SAMESITE` | `none` | Required for cross-site Vercel <-> Render `HttpOnly` refresh cookies |
| `CORS_ORIGINS` | `https://<your-app>.vercel.app` | Exact Vercel origin (never `*` with credentials) |
| `DATABASE_URL` | `sqlite:////var/data/meetbuddy.db` | Points to persistent disk mount |
| `MEETINGS_STORAGE_DIR` | `/var/data/meetings` | Persistent directory for uploaded audio/video |
| `TRANSCRIPTION_TEMP_DIR` | `/var/data/tmp` | Temp directory for FFmpeg audio extraction |

### SQLite & Media Persistence on Render
- **Paid Plan (Recommended):** Attach a **Render Persistent Disk** mounted at `/var/data` (`1 GB+`). Both SQLite (`meetbuddy.db`) and uploaded media survive redeploys and restarts.
- **Free Plan Trade-off:** Render Free Web Services do not support Persistent Disks; the filesystem is ephemeral and resets on deploy or spin-down.

---

## 2. Deploy Frontend on Vercel

1. In the Vercel Dashboard, click **Add New... -> Project** and import `https://github.com/Karun982/MeetBuddy`.
2. **Root Directory:** Set to **`frontend`** (critical — the repo root contains legacy Vite scaffolding).
3. **Framework Preset:** `Next.js` (auto-detected).
4. **Build & Output Settings:** Keep defaults (`npm install`, `npm run build`).
5. **Environment Variables:**
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-service>.onrender.com` (do not include private backend API keys in `NEXT_PUBLIC_*`).
6. Deploy, copy your live `https://<your-app>.vercel.app` domain, and set `CORS_ORIGINS` on Render to that exact origin (then redeploy/restart Render if needed).

---

## 3. Post-Deployment Verification Checklist

- [ ] **Frontend Availability:** Visit `https://<your-app>.vercel.app` and confirm the landing page loads without console errors.
- [ ] **Backend Health:** Visit `https://<your-render-service>.onrender.com/health` and confirm `{"status":"healthy","application":"MeetBuddy","database":"connected"}`.
- [ ] **Auth & Session Persistence:** Register a user on `/register`, refresh `/dashboard`, and confirm the `HttpOnly` refresh cookie keeps you signed in.
- [ ] **Meeting CRUD & Persistence:** Create a meeting, edit its title, refresh, and verify it persists in SQLite.
- [ ] **Transcript & Search:** Paste/upload a `.txt` or `.vtt` transcript, verify speaker labels/timestamps, and test search highlighting.
- [ ] **AI Summaries & Intelligence:** Generate an AI summary and Phase 7 Conversation Intelligence (requires `GEMINI_API_KEY`).
- [ ] **Action Items & Notepad:** Create/complete a task on `/tasks` and verify autosave on the **Notepad** tab.
- [ ] **Notifications:** Trigger due-task reminder sync and verify notifications mark read/unread.
- [ ] **File Uploads (if enabled):** Upload a small `.mp3`/`.wav` recording and verify playback + transcription.

---

## 4. Rollback & Troubleshooting

- **Login works, but refreshing `/dashboard` logs you out:** Verify `ENVIRONMENT=production`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`, and `CORS_ORIGINS` matches your exact Vercel URL (`https://...` with no trailing slash).
- **First request times out on Render:** Render free/starter instances sleep when idle; `api.ts` allows `30s` by default—retry once the container wakes up.
- **500 on startup:** Check Render logs for `JWT_SECRET_KEY must be configured` or `Wildcard '*' is not permitted in CORS_ORIGINS`.
- **Rollback:** In Vercel -> **Deployments**, click **Promote to Production** on a prior deployment; in Render -> **Deploys**, click **Rollback to this deploy**.
