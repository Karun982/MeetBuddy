"""
Automated Phase 4 Transcription Engine test suite for MeetBuddy.

Runs against an isolated in-memory SQLite database (`PRAGMA foreign_keys=ON`)
and temporary local storage directories so tests never touch `meetbuddy.db` or
real user recordings.

Run locally from inside `backend/`:
    pytest -v
"""

import shutil
import subprocess
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from tests.auth_helpers import auth_headers_for_user
from app.modules.transcription import service as transcription_service
from app.modules.transcription.media import (
    find_ffmpeg_executable,
    prepare_audio_for_provider,
)
from app.modules.transcription.models import (
    Transcript,
    TranscriptionProvider,
    TranscriptionStatus,
    TranscriptSegment,
)
from app.modules.transcription.providers.assemblyai_provider import (
    parse_assemblyai_transcript,
)
from app.modules.transcription.providers.base import (
    BaseTranscriptionProvider,
    ProviderError,
    StandardizedTranscript,
    TranscriptionInput,
    format_speaker_label,
)
from app.modules.transcription.providers.groq_provider import parse_groq_verbose_json


class _StubProvider(BaseTranscriptionProvider):
    """Deterministic in-process provider adapter used to test the full HTTP + DB workflow offline."""

    def __init__(
        self,
        *,
        name: str,
        model: str,
        diarization: bool,
        configured: bool = True,
        handler: Callable[[TranscriptionInput], StandardizedTranscript] | None = None,
    ) -> None:
        self._name = name
        self._model = model
        self._diarization = diarization
        self._configured = configured
        self._handler = handler

    @property
    def provider_name(self) -> str:
        return self._name

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def supports_speaker_diarization(self) -> bool:
        return self._diarization

    def is_configured(self) -> bool:
        return self._configured

    def transcribe(self, request: TranscriptionInput) -> StandardizedTranscript:
        assert request.audio_file_path.exists()
        assert self._handler is not None
        return self._handler(request)


@pytest.fixture()
def test_db_factory() -> Generator[sessionmaker, None, None]:
    """Create a fresh in-memory SQLite engine & session factory per test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def isolated_storage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path]:
    """Redirect meeting uploads and FFmpeg temp files into pytest's temporary folder."""
    meetings_dir = tmp_path / "meetings"
    temp_dir = tmp_path / "tmp"
    meetings_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "MEETINGS_STORAGE_DIR", str(meetings_dir))
    monkeypatch.setattr(settings, "TRANSCRIPTION_TEMP_DIR", str(temp_dir))
    return meetings_dir, temp_dir


@pytest.fixture()
def client(
    test_db_factory: sessionmaker,
    isolated_storage: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    """FastAPI TestClient with isolated SQLite DB, isolated storage, and background session override."""

    def _override_get_db() -> Generator[Session, None, None]:
        db = test_db_factory()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(transcription_service, "SessionLocal", test_db_factory)
    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _auth_headers(
    client: TestClient,
    full_name: str,
    email: str,
    password: str = "MeetBuddy2026",
) -> dict[str, str]:
    return auth_headers_for_user(email=email, full_name=full_name, password=password)


def _upload_sample_audio_meeting(
    client: TestClient,
    headers: dict[str, str],
    title: str = "Sprint Planning Sync",
    filename: str = "sprint_sync.mp3",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": title, "description": "Weekly sprint planning"},
        files={"file": (filename, b"ID3\x03\x00\x00\x00\x00\x00\x10sample-audio-bytes", "audio/mpeg")},
    )
    assert response.status_code == 201
    return response.json()


# -----------------------------------------------------------------------------
# 1. Authentication, Validation, & Cross-User Isolation
# -----------------------------------------------------------------------------


def test_transcription_endpoints_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    bad = {"Authorization": "Bearer invalid-token"}
    assert client.post(f"/api/v1/meetings/{fake_id}/transcribe", headers=bad, json={"provider": "groq"}).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/transcription-status", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/transcript", headers=bad).status_code == 401
    assert client.post(f"/api/v1/meetings/{fake_id}/transcribe/retry", headers=bad, json={}).status_code == 401


def test_transcription_rejects_invalid_uuid_and_enforces_ownership(
    client: TestClient,
) -> None:
    alice = _auth_headers(client, "Alice Owner", "alice-tx@example.com")
    bob = _auth_headers(client, "Bob Other", "bob-tx@example.com")

    meeting = _upload_sample_audio_meeting(client, alice)
    meeting_id = meeting["id"]

    # Invalid UUID -> 400
    assert client.get("/api/v1/meetings/not-a-uuid/transcription-status", headers=alice).status_code == 400
    assert client.get("/api/v1/meetings/not-a-uuid/transcript", headers=alice).status_code == 400

    # Bob cannot inspect, trigger, or retry Alice's meeting -> 404 (anti-IDOR)
    assert client.get(f"/api/v1/meetings/{meeting_id}/transcription-status", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=bob).status_code == 404
    assert (
        client.post(
            f"/api/v1/meetings/{meeting_id}/transcribe",
            headers=bob,
            json={"provider": "groq"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/meetings/{meeting_id}/transcribe/retry",
            headers=bob,
            json={},
        ).status_code
        == 404
    )


def test_initial_status_is_none_and_transcript_is_404(client: TestClient) -> None:
    headers = _auth_headers(client, "Alice Initial", "alice-init@example.com")
    meeting = _upload_sample_audio_meeting(client, headers)

    status_res = client.get(
        f"/api/v1/meetings/{meeting['id']}/transcription-status",
        headers=headers,
    )
    assert status_res.status_code == 200
    payload = status_res.json()
    assert payload["status"] == "none"
    assert payload["transcript_id"] is None
    assert payload["has_speaker_labels"] is False
    assert len(payload["available_providers"]) == 2
    # Never leak API keys or internal file paths
    assert "api_key" not in str(payload).lower()

    tx_res = client.get(
        f"/api/v1/meetings/{meeting['id']}/transcript",
        headers=headers,
    )
    assert tx_res.status_code == 404


def test_manual_meeting_without_recording_cannot_be_transcribed(
    client: TestClient,
) -> None:
    headers = _auth_headers(client, "Manual User", "manual-tx@example.com")
    create_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "Manual Notes Meeting"},
    )
    assert create_res.status_code == 201
    meeting_id = create_res.json()["id"]

    res = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe",
        headers=headers,
        json={"provider": "groq"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "NO_RECORDING_ATTACHED"


def test_missing_provider_key_returns_503_before_queuing(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Key Check", "keycheck@example.com")
    meeting = _upload_sample_audio_meeting(client, headers)

    monkeypatch.setattr(settings, "GROQ_API_KEY", None)
    res = client.post(
        f"/api/v1/meetings/{meeting['id']}/transcribe",
        headers=headers,
        json={"provider": "groq"},
    )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "PROVIDER_NOT_CONFIGURED"

    # Confirm no stuck `pending` transcript row was created
    status_res = client.get(
        f"/api/v1/meetings/{meeting['id']}/transcription-status",
        headers=headers,
    )
    assert status_res.json()["status"] == "none"


# -----------------------------------------------------------------------------
# 2. Full Groq Whisper & AssemblyAI End-to-End Workflows
# -----------------------------------------------------------------------------


def test_groq_whisper_transcription_end_to_end(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Groq User", "groq-e2e@example.com")
    meeting = _upload_sample_audio_meeting(client, headers)
    meeting_id = meeting["id"]

    groq_payload = {
        "text": "Welcome everyone. Let us review the Q4 release checklist.",
        "language": "english",
        "duration": 14.5,
        "segments": [
            {"id": 0, "start": 0.0, "end": 4.2, "text": " Welcome everyone."},
            {
                "id": 1,
                "start": 4.2,
                "end": 14.5,
                "text": " Let us review the Q4 release checklist.",
            },
        ],
    }

    stub = _StubProvider(
        name="groq",
        model="whisper-large-v3-turbo",
        diarization=False,
        handler=lambda _req: parse_groq_verbose_json(
            groq_payload, model_name="whisper-large-v3-turbo"
        ),
    )
    monkeypatch.setattr(
        transcription_service, "get_transcription_provider", lambda _provider: stub
    )

    start_res = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe",
        headers=headers,
        json={"provider": "groq"},
    )
    assert start_res.status_code == 202
    assert start_res.json()["provider"] == "groq"

    # TestClient runs FastAPI BackgroundTasks synchronously before returning
    status_res = client.get(
        f"/api/v1/meetings/{meeting_id}/transcription-status",
        headers=headers,
    )
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["status"] == "completed"
    assert status_body["has_speaker_labels"] is False

    tx_res = client.get(
        f"/api/v1/meetings/{meeting_id}/transcript",
        headers=headers,
    )
    assert tx_res.status_code == 200
    tx = tx_res.json()
    assert tx["provider"] == "groq"
    assert tx["has_speaker_labels"] is False
    assert tx["segment_count"] == 2
    assert tx["segments"][0]["sequence_number"] == 0
    assert tx["segments"][0]["speaker_label"] is None
    assert tx["segments"][0]["start_time"] == 0.0
    assert tx["segments"][1]["text"] == "Let us review the Q4 release checklist."
    assert "file_path" not in tx


def test_assemblyai_diarization_transcription_end_to_end(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Assembly User", "aai-e2e@example.com")
    meeting = _upload_sample_audio_meeting(client, headers, title="Design Review")
    meeting_id = meeting["id"]

    assemblyai_payload = {
        "status": "completed",
        "text": "Hi Priya, how is the API migration going? Everything passed staging checks.",
        "language_code": "en_us",
        "audio_duration": 18,
        "utterances": [
            {
                "speaker": "A",
                "text": "Hi Priya, how is the API migration going?",
                "start": 500,
                "end": 6200,
                "confidence": 0.96,
            },
            {
                "speaker": "B",
                "text": "Everything passed staging checks.",
                "start": 6500,
                "end": 12400,
                "confidence": 0.94,
            },
        ],
    }

    stub = _StubProvider(
        name="assemblyai",
        model="universal-2",
        diarization=True,
        handler=lambda _req: parse_assemblyai_transcript(
            assemblyai_payload, model_name="universal-2"
        ),
    )
    monkeypatch.setattr(
        transcription_service, "get_transcription_provider", lambda _provider: stub
    )

    start_res = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe",
        headers=headers,
        json={"provider": "assemblyai"},
    )
    assert start_res.status_code == 202

    tx_res = client.get(
        f"/api/v1/meetings/{meeting_id}/transcript",
        headers=headers,
    )
    assert tx_res.status_code == 200
    tx = tx_res.json()
    assert tx["status"] == "completed"
    assert tx["provider"] == "assemblyai"
    assert tx["has_speaker_labels"] is True
    assert tx["segment_count"] == 2
    assert tx["segments"][0]["speaker_label"] == "Speaker A"
    assert tx["segments"][0]["start_time"] == 0.5
    assert tx["segments"][0]["end_time"] == 6.2
    assert tx["segments"][0]["confidence"] == 0.96
    assert tx["segments"][1]["speaker_label"] == "Speaker B"
    assert tx["segments"][1]["start_time"] == 6.5


# -----------------------------------------------------------------------------
# 3. Duplicate Job Protection, Failure Recovery, Retry, & Cascade Delete
# -----------------------------------------------------------------------------


def test_duplicate_active_transcription_returns_409(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Dup Guard", "dup-guard@example.com")
    meeting = _upload_sample_audio_meeting(client, headers)
    meeting_id = meeting["id"]

    # Insert an active `processing` transcript directly to simulate a running job
    db = test_db_factory()
    try:
        db.add(
            Transcript(
                meeting_id=meeting_id,
                user_id=meeting["user_id"],
                provider=TranscriptionProvider.GROQ.value,
                status=TranscriptionStatus.PROCESSING.value,
                has_speaker_labels=False,
            )
        )
        db.commit()
    finally:
        db.close()

    stub = _StubProvider(name="groq", model="whisper-large-v3-turbo", diarization=False)
    monkeypatch.setattr(
        transcription_service, "get_transcription_provider", lambda _p: stub
    )

    dup_start = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe",
        headers=headers,
        json={"provider": "groq"},
    )
    assert dup_start.status_code == 409
    assert dup_start.json()["error"]["code"] == "TRANSCRIPTION_ALREADY_IN_PROGRESS"

    dup_retry = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe/retry",
        headers=headers,
        json={},
    )
    assert dup_retry.status_code == 409


def test_failed_transcription_preserves_recording_and_succeeds_on_retry(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Retry User", "retry-tx@example.com")
    meeting = _upload_sample_audio_meeting(client, headers)
    meeting_id = meeting["id"]

    # Attempt 1: Provider fails transiently
    def _fail_handler(_req: TranscriptionInput) -> StandardizedTranscript:
        raise ProviderError(
            "Groq rate limit reached. Please retry shortly.",
            error_code="GROQ_RATE_LIMITED",
            retryable=True,
        )

    failing_stub = _StubProvider(
        name="groq",
        model="whisper-large-v3-turbo",
        diarization=False,
        handler=_fail_handler,
    )
    monkeypatch.setattr(
        transcription_service, "get_transcription_provider", lambda _p: failing_stub
    )

    res1 = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe",
        headers=headers,
        json={"provider": "groq"},
    )
    assert res1.status_code == 202

    status1 = client.get(
        f"/api/v1/meetings/{meeting_id}/transcription-status",
        headers=headers,
    ).json()
    assert status1["status"] == "failed"
    assert "rate limit" in (status1["error_message"] or "").lower()

    # Attempt 2: Retry using the exact same stored recording (switching to AssemblyAI)
    succeeding_stub = _StubProvider(
        name="assemblyai",
        model="universal-2",
        diarization=True,
        handler=lambda _req: parse_assemblyai_transcript(
            {
                "text": "Retry succeeded cleanly.",
                "language_code": "en",
                "audio_duration": 5,
                "utterances": [
                    {
                        "speaker": "A",
                        "text": "Retry succeeded cleanly.",
                        "start": 0,
                        "end": 5000,
                        "confidence": 0.98,
                    }
                ],
            },
            model_name="universal-2",
        ),
    )
    monkeypatch.setattr(
        transcription_service, "get_transcription_provider", lambda _p: succeeding_stub
    )

    retry_res = client.post(
        f"/api/v1/meetings/{meeting_id}/transcribe/retry",
        headers=headers,
        json={"provider": "assemblyai"},
    )
    assert retry_res.status_code == 202

    tx = client.get(
        f"/api/v1/meetings/{meeting_id}/transcript",
        headers=headers,
    ).json()
    assert tx["status"] == "completed"
    assert tx["provider"] == "assemblyai"
    assert tx["has_speaker_labels"] is True
    assert tx["full_text"] == "Retry succeeded cleanly."

    # Verify only ONE canonical transcript row exists for the meeting
    db = test_db_factory()
    try:
        assert db.query(Transcript).filter(Transcript.meeting_id == meeting_id).count() == 1
    finally:
        db.close()


def test_deleting_meeting_cascades_transcript_and_segments(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Cascade User", "cascade-tx@example.com")
    meeting = _upload_sample_audio_meeting(client, headers)
    meeting_id = meeting["id"]

    stub = _StubProvider(
        name="groq",
        model="whisper-large-v3-turbo",
        diarization=False,
        handler=lambda _req: parse_groq_verbose_json(
            {
                "text": "Short test recording.",
                "language": "en",
                "duration": 2.0,
                "segments": [{"start": 0.0, "end": 2.0, "text": "Short test recording."}],
            },
            model_name="whisper-large-v3-turbo",
        ),
    )
    monkeypatch.setattr(
        transcription_service, "get_transcription_provider", lambda _p: stub
    )

    assert (
        client.post(
            f"/api/v1/meetings/{meeting_id}/transcribe",
            headers=headers,
            json={"provider": "groq"},
        ).status_code
        == 202
    )

    del_res = client.delete(f"/api/v1/meetings/{meeting_id}", headers=headers)
    assert del_res.status_code == 200

    db = test_db_factory()
    try:
        assert db.query(Transcript).count() == 0
        assert db.query(TranscriptSegment).count() == 0
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 4. Unit Checks: Speaker Label Normalization & Real FFmpeg Video Extraction
# -----------------------------------------------------------------------------


def test_speaker_label_normalization_never_fabricates() -> None:
    assert format_speaker_label("A") == "Speaker A"
    assert format_speaker_label("Speaker B") == "Speaker B"
    assert format_speaker_label(None) is None
    assert format_speaker_label("   ") is None


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None,
    reason="FFmpeg binary not installed on this machine",
)
def test_ffmpeg_extracts_audio_from_mp4_and_cleans_temp_file(tmp_path: Path) -> None:
    ffmpeg_exe = find_ffmpeg_executable("ffmpeg")
    assert ffmpeg_exe is not None

    sample_mp4 = tmp_path / "meeting.mp4"
    temp_dir = tmp_path / "tmp"
    temp_dir.mkdir()

    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=160x120:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-shortest",
            str(sample_mp4),
        ],
        check=True,
    )

    original_bytes = sample_mp4.read_bytes()
    with prepare_audio_for_provider(
        sample_mp4,
        provider_name="groq",
        file_type="video",
        max_file_size_bytes=25 * 1024 * 1024,
        temp_dir=temp_dir,
    ) as prepared:
        extracted_path = prepared.audio_path
        assert prepared.is_temporary is True
        assert prepared.extracted_from_video is True
        assert extracted_path.exists()
        assert extracted_path.stat().st_size > 0

    assert not extracted_path.exists()
    assert sample_mp4.read_bytes() == original_bytes
    assert list(temp_dir.iterdir()) == []
