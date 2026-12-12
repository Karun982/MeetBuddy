"""Tests for Attendee live meeting bot integration (`join-bot`, `sync-bot`, `leave-bot`)."""

from collections.abc import Generator
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from tests.auth_helpers import auth_headers_for_user


@pytest.fixture()
def test_db_factory() -> Generator[sessionmaker, None, None]:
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
def client(test_db_factory: sessionmaker) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        db = test_db_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_join_bot_requires_attendee_api_key(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ATTENDEE_API_KEY", None)
    headers = auth_headers_for_user("att-key@example.com")
    resp = client.post(
        "/api/v1/meetings/join-bot",
        headers=headers,
        json={"meeting_url": "https://meet.google.com/abc-defg-hij"},
    )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "ATTENDEE_NOT_CONFIGURED"


def test_attendee_join_sync_with_assemblyai_and_leave(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    monkeypatch.setattr(settings, "ATTENDEE_API_KEY", "att-test-key")
    monkeypatch.setattr(settings, "ATTENDEE_API_URL", "https://app.attendee.dev")
    monkeypatch.setattr(settings, "ASSEMBLYAI_API_KEY", "aai-test-key")
    monkeypatch.setattr(settings, "MEETINGS_STORAGE_DIR", str(tmp_path))

    class _FakeResp:
        def __init__(
            self,
            status_code: int,
            payload: Any = None,
            content: bytes = b"",
            headers: dict[str, str] | None = None,
        ) -> None:
            self.status_code = status_code
            self._payload = payload
            self.content = content
            self.headers = headers or {}

        def json(self) -> Any:
            return self._payload

    from app.modules.meetings import attendee_service
    from app.modules.transcription.providers.base import (
        StandardizedSegment,
        StandardizedTranscript,
    )

    def _fake_post(url: str, **_kw: Any) -> _FakeResp:
        if url.endswith("/api/v1/bots"):
            return _FakeResp(201, {"id": "bot_123", "state": "joining"})
        if url.endswith("/api/v1/bots/bot_123/leave"):
            return _FakeResp(200, {"state": "leaving"})
        return _FakeResp(404, {})

    def _fake_get(url: str, **_kw: Any) -> _FakeResp:
        if url.endswith("/api/v1/bots/bot_123/recording"):
            return _FakeResp(200, {"url": "https://cdn.attendee.dev/rec.mp3"})
        if url == "https://cdn.attendee.dev/rec.mp3":
            return _FakeResp(
                200,
                content=b"fake-audio-bytes",
                headers={"content-type": "audio/mpeg"},
            )
        return _FakeResp(404, {})

    monkeypatch.setattr(attendee_service.httpx, "post", _fake_post)
    monkeypatch.setattr(attendee_service.httpx, "get", _fake_get)

    class _FakeAAI:
        def transcribe(self, _req: Any) -> StandardizedTranscript:
            return StandardizedTranscript(
                provider="assemblyai",
                model_name="universal-2",
                language="en",
                full_text="Speaker A: Hello via AssemblyAI.",
                duration=12.0,
                has_speaker_labels=True,
                segments=[
                    StandardizedSegment(
                        sequence_number=0,
                        speaker_label="Speaker A",
                        text="Hello via AssemblyAI.",
                        start_time=0.0,
                        end_time=4.0,
                        confidence=0.97,
                    )
                ],
            )

    monkeypatch.setattr(
        attendee_service, "get_transcription_provider", lambda _p: _FakeAAI()
    )

    headers = auth_headers_for_user("att-e2e@example.com")
    join_resp = client.post(
        "/api/v1/meetings/join-bot",
        headers=headers,
        json={
            "meeting_url": "https://meet.google.com/abc-defg-hij",
            "title": "Attendee Sync",
        },
    )
    assert join_resp.status_code == 201, join_resp.text
    mid = join_resp.json()["id"]
    assert join_resp.json()["source_type"] == "bot"
    assert join_resp.json()["status"] == "processing"

    sync_resp = client.post(f"/api/v1/meetings/{mid}/sync-bot", headers=headers)
    assert sync_resp.status_code == 200, sync_resp.text
    assert sync_resp.json()["segment_count"] == 1
    assert sync_resp.json()["status"] == "completed"

    tx_resp = client.get(f"/api/v1/meetings/{mid}/transcript", headers=headers)
    assert tx_resp.status_code == 200
    assert tx_resp.json()["provider"] == "assemblyai"
    assert tx_resp.json()["segments"][0]["speaker_label"] == "Speaker A"

    leave_resp = client.post(f"/api/v1/meetings/{mid}/leave-bot", headers=headers)
    assert leave_resp.status_code == 200
    assert leave_resp.json()["message"] == "Attendee bot left the meeting."
