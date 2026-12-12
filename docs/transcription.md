# MeetBuddy — Phase 4: Transcription Engine Documentation

Phase 4 adds a real, modular Speech-to-Text (STT) transcription pipeline to MeetBuddy, turning uploaded audio and video meeting recordings into timestamped, structured transcripts stored in SQLite.

---

## 1. End-to-End Architecture

```text
Browser (Meeting Details — /meetings/[id])
  │  1. POST /api/v1/meetings/{id}/transcribe { provider: "groq" | "assemblyai" }
  ▼
FastAPI Router (`backend/app/modules/transcription/router.py`)
  │  • JWT auth + UUID validation + user ownership via `get_owned_meeting`
  │  • Returns HTTP 202 Accepted immediately
  ▼
Transcription Service (`backend/app/modules/transcription/service.py`)
  │  • Validates recording exists on disk (`resolve_meeting_recording_path`)
  │  • Validates provider API key is configured (`503` fail-fast if missing)
  │  • Blocks concurrent active jobs (`409 Conflict`)
  │  • Persists `status="pending"` and queues `run_transcription_job`
  ▼
Background Worker (`run_transcription_job` — isolated `SessionLocal()`)
  │  1. Commits `status="processing"` BEFORE network I/O (no SQLite lock held)
  │  2. `media.py` (`prepare_audio_for_provider`):
  │       • Compatible audio within limit -> direct pass-through
  │       • Video or oversized recording -> FFmpeg extracts 16 kHz mono 64k MP3
  │         to `backend/storage/tmp/<uuid>.mp3` (auto-deleted in `finally:`)
  │  3. Provider Adapter (`providers/groq_provider.py` or `assemblyai_provider.py`):
  │       • Calls real external STT API via `httpx`
  │       • Normalizes response into `StandardizedTranscript` + `StandardizedSegment[]`
  │  4. Atomically writes `full_text`, metadata, and ordered `transcript_segments`
  │     and commits `status="completed"` (or `status="failed"` with `error_message`)
  ▼
Frontend Polling (`MeetingDetailContainer.tsx` + `TranscriptionPanel.tsx`)
  • Polls `GET /transcription-status` every 2.5s while `pending` / `processing`
  • Automatically fetches `GET /transcript` once `completed`
  • Switches "With Speaker Labels" <-> "Without Speaker Labels" purely in React state
```

---

## 2. Transcription Providers

Both providers implement `BaseTranscriptionProvider` (`backend/app/modules/transcription/providers/base.py`) and return the same `StandardizedTranscript` dataclass so the service and database layers never depend on provider-specific JSON formats.

| Feature | Groq Whisper (`groq`) | AssemblyAI (`assemblyai`) |
| :--- | :--- | :--- |
| **Default Model** | `whisper-large-v3-turbo` | `universal-2` |
| **API Workflow** | Synchronous `POST /openai/v1/audio/transcriptions` (`response_format=verbose_json`) | Asynchronous 3-step: `POST /v2/upload` (1 MB streaming chunks) → `POST /v2/transcript` (`speaker_labels: true`) → poll `GET /v2/transcript/{id}` |
| **Segment Timestamps** | Yes (seconds) | Yes (milliseconds normalized to seconds) |
| **Speaker Diarization** | **No** (`speaker_label=None`, `has_speaker_labels=False`) | **Yes** (`"Speaker A"`, `"Speaker B"`, ..., `has_speaker_labels=True`) |
| **Confidence Scores** | Not returned (`None`) | Yes (`[0.0, 1.0]` per utterance when returned) |
| **File-Size Handling** | `25 MB` cap (oversized audio/video auto-compressed by FFmpeg) | Up to `2000 MB` local cap via streamed uploads |
| **Backend Env Key** | `GROQ_API_KEY` | `ASSEMBLYAI_API_KEY` |

**Truthfulness Guarantee:** MeetBuddy never fabricates speaker names or generates dummy transcripts. If Groq Whisper is selected, `has_speaker_labels` is stored as `False` and the UI clearly explains why speaker labels are unavailable unless re-transcribed with AssemblyAI.

---

## 3. FFmpeg Audio Extraction (`backend/app/modules/transcription/media.py`)

- Video recordings (`.mp4`, `.mov`, `.mkv`, `.webm`) and audio files exceeding the selected provider's size limit are automatically converted to **16 kHz mono 64 kbps MP3** via `subprocess.run([...], shell=False)`.
- Original Phase 3 recordings in `backend/storage/meetings/` are **never modified or deleted**.
- Temporary extracted files live in `backend/storage/tmp/` with UUID filenames verified by `is_relative_to()` and are always deleted inside a `finally:` block.

### Installing FFmpeg Locally
- **macOS:** `brew install ffmpeg`
- **Ubuntu / Debian:** `sudo apt install ffmpeg`
- **Windows:** `winget install Gyan.FFmpeg`

---

## 4. Database Schema & Canonical Storage

Migration: `backend/alembic/versions/0003_create_transcripts_tables.py`

- **`transcripts`** (1-to-1 with `meetings` via `UNIQUE(meeting_id)`):
  - Stores `provider`, `model_name`, `language`, `full_text`, `status` (`pending` | `processing` | `completed` | `failed`), `has_speaker_labels`, `duration`, `error_message`, `created_at`, `updated_at`.
  - `Transcript.status` is kept independent from `Meeting.status` (Phase 3 upload state).
- **`transcript_segments`** (1-to-many with `transcripts`, `ON DELETE CASCADE`):
  - Stores `sequence_number` (unique per transcript), `speaker_label` (nullable), `text`, `start_time` (seconds), `end_time` (seconds), `confidence` (`[0.0, 1.0]`).

**Why One Canonical Transcript?**
Both frontend display modes (**With Speaker Labels** and **Without Speaker Labels**) render from the exact same `transcript_segments` array. Toggling display modes requires zero API calls and zero re-transcription, and future phases (AI Summaries, Action Items, Search) always have one single source of truth per meeting.

---

## 5. REST API Endpoints

All endpoints require a valid Bearer JWT and verify meeting ownership via `get_owned_meeting` (`401` unauthenticated, `400` invalid UUID, `404` missing or owned by another user).

| Method | Endpoint | Success | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/meetings/{meeting_id}/transcribe` | `202` | Start transcription (`{"provider": "groq" \| "assemblyai", "language": "en"}`) |
| `GET` | `/api/v1/meetings/{meeting_id}/transcription-status` | `200` | Poll status (`none`, `pending`, `processing`, `completed`, `failed`) + provider availability |
| `GET` | `/api/v1/meetings/{meeting_id}/transcript` | `200` | Retrieve stored canonical transcript & ordered segments (`404` if not generated yet) |
| `POST` | `/api/v1/meetings/{meeting_id}/transcribe/retry` | `202` | Retry a `failed` transcription using the existing recording (with optional provider switch) |

---

## 6. Local Configuration & Testing

1. Add at least one provider API key to `backend/.env` (never commit `.env`):
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ASSEMBLYAI_API_KEY=your_assemblyai_api_key_here
   ```
2. Apply Alembic migrations:
   ```bash
   cd backend
   source venv/bin/activate
   alembic upgrade head
   ```
3. Run the automated test suites:
   ```bash
   pytest -v
   ```
4. Live end-to-end verification checklist:
   - Upload a short `.mp3`/`.wav` recording and transcribe with **Groq Whisper** → verify timestamps, text accuracy, and honest non-diarized notice.
   - Transcribe a multi-speaker `.mp3` or `.mp4` video with **AssemblyAI** → verify FFmpeg extraction, `Speaker A` / `Speaker B` badges, timestamps, and instant view-mode toggle without re-transcribing.
   - Reload `/meetings/[id]` → confirm the stored transcript loads immediately from SQLite.
