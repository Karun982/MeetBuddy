"""
Automated Phase 3 Meeting Management test suite for MeetBuddy.

Runs against an isolated in-memory SQLite database (with `PRAGMA foreign_keys=ON`)
so tests never touch `meetbuddy.db`.

Run locally from inside `backend/`:
    pytest -v
"""

import uuid
from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from tests.auth_helpers import auth_headers_for_user


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create a fresh in-memory SQLite schema for every test case."""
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
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated in-memory SQLite session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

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
    """Create a user in the test DB and return Bearer Authorization headers."""
    return auth_headers_for_user(email=email, full_name=full_name, password=password)


def test_meetings_endpoints_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    bad = {"Authorization": "Bearer invalid-token"}
    assert client.post("/api/v1/meetings", headers=bad, json={"title": "Unauthed"}).status_code == 401
    assert client.get("/api/v1/meetings", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}", headers=bad).status_code == 401
    assert client.put(f"/api/v1/meetings/{fake_id}", headers=bad, json={"title": "X"}).status_code == 401
    assert client.delete(f"/api/v1/meetings/{fake_id}", headers=bad).status_code == 401


def test_create_list_get_update_delete_meeting(client: TestClient) -> None:
    headers = _auth_headers(client, "Alice Owner", "alice@example.com")

    # 1. Create
    create_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={
            "title": "  Q3 Architecture Sync  ",
            "description": "Review Phase 3 meeting APIs",
            "meeting_date": "2026-12-12T10:00:00Z",
            "duration": 1800,
        },
    )
    assert create_res.status_code == 201
    meeting = create_res.json()
    meeting_id = meeting["id"]

    assert meeting["title"] == "Q3 Architecture Sync"
    assert meeting["description"] == "Review Phase 3 meeting APIs"
    assert meeting["duration"] == 1800
    assert meeting["source_type"] == "manual"
    assert meeting["status"] == "pending"
    assert meeting["has_recording"] is False
    # Internal disk columns must never be exposed in API responses
    assert "file_path" not in meeting
    assert "stored_filename" not in meeting

    # 2. List
    list_res = client.get("/api/v1/meetings", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert list_res.json()["meetings"][0]["id"] == meeting_id

    # 3. Get single
    detail_res = client.get(f"/api/v1/meetings/{meeting_id}", headers=headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["title"] == "Q3 Architecture Sync"

    # 4. Update
    update_res = client.put(
        f"/api/v1/meetings/{meeting_id}",
        headers=headers,
        json={"title": "Q3 Architecture Sync (Updated)", "duration": 2400},
    )
    assert update_res.status_code == 200
    assert update_res.json()["title"] == "Q3 Architecture Sync (Updated)"
    assert update_res.json()["duration"] == 2400
    assert update_res.json()["description"] == "Review Phase 3 meeting APIs"

    # 5. Delete
    delete_res = client.delete(f"/api/v1/meetings/{meeting_id}", headers=headers)
    assert delete_res.status_code == 200
    assert delete_res.json()["meeting_id"] == meeting_id

    # Confirm deleted
    after_delete = client.get(f"/api/v1/meetings/{meeting_id}", headers=headers)
    assert after_delete.status_code == 404


def test_user_cannot_access_modify_or_delete_another_users_meeting(
    client: TestClient,
) -> None:
    alice_headers = _auth_headers(client, "Alice", "alice@example.com")
    bob_headers = _auth_headers(client, "Bob", "bob@example.com")

    created = client.post(
        "/api/v1/meetings",
        headers=alice_headers,
        json={"title": "Alice Private Sync"},
    )
    assert created.status_code == 201
    alice_meeting_id = created.json()["id"]

    # Bob's list must be empty
    bob_list = client.get("/api/v1/meetings", headers=bob_headers)
    assert bob_list.status_code == 200
    assert bob_list.json()["total"] == 0

    # Bob gets 404 on GET, PUT, and DELETE for Alice's meeting
    assert client.get(f"/api/v1/meetings/{alice_meeting_id}", headers=bob_headers).status_code == 404
    assert (
        client.put(
            f"/api/v1/meetings/{alice_meeting_id}",
            headers=bob_headers,
            json={"title": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/meetings/{alice_meeting_id}", headers=bob_headers).status_code == 404

    # Alice's meeting remains untouched
    alice_detail = client.get(f"/api/v1/meetings/{alice_meeting_id}", headers=alice_headers)
    assert alice_detail.status_code == 200
    assert alice_detail.json()["title"] == "Alice Private Sync"


def test_invalid_uuid_and_validation_errors(client: TestClient) -> None:
    headers = _auth_headers(client, "Sam", "sam@example.com")

    # Malformed UUID returns 400 INVALID_MEETING_ID
    bad_id_res = client.get("/api/v1/meetings/not-a-valid-uuid", headers=headers)
    assert bad_id_res.status_code == 400
    assert bad_id_res.json()["error"]["code"] == "INVALID_MEETING_ID"

    # Non-existent valid UUID returns 404 MEETING_NOT_FOUND
    missing_res = client.get(f"/api/v1/meetings/{uuid.uuid4()}", headers=headers)
    assert missing_res.status_code == 404
    assert missing_res.json()["error"]["code"] == "MEETING_NOT_FOUND"

    # Short title and negative duration return 422 VALIDATION_ERROR
    assert client.post("/api/v1/meetings", headers=headers, json={"title": "A"}).status_code == 422
    assert (
        client.post(
            "/api/v1/meetings",
            headers=headers,
            json={"title": "Valid Title", "duration": -10},
        ).status_code
        == 422
    )


def test_upload_audio_and_video_and_cleanup_on_delete(
    client: TestClient,
    db_session: Session,
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import settings
    from app.modules.meetings.models import Meeting

    monkeypatch.setattr(settings, "MEETINGS_STORAGE_DIR", str(tmp_path))
    headers = _auth_headers(client, "Uploader", "uploader@example.com")

    # 1. Valid audio upload with path-traversal attempt in original filename
    audio_res = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Weekly Standup", "description": "Audio sync"},
        files={"file": ("../../evil/standup.mp3", b"ID3-sample-audio-bytes", "audio/mpeg")},
    )
    assert audio_res.status_code == 201
    audio_body = audio_res.json()
    assert audio_body["status"] == "uploaded"
    assert audio_body["source_type"] == "upload"
    assert audio_body["file_type"] == "audio"
    assert audio_body["original_filename"] == "standup.mp3"
    assert audio_body["file_size"] == len(b"ID3-sample-audio-bytes")
    assert audio_body["has_recording"] is True
    assert "file_path" not in audio_body
    assert "stored_filename" not in audio_body

    stored_audio = db_session.query(Meeting).filter(Meeting.id == audio_body["id"]).one()
    audio_disk_path = tmp_path / stored_audio.file_path
    assert audio_disk_path.exists()
    assert audio_disk_path.parent.name == "audio"

    # 2. Valid video upload
    video_res = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Product Demo"},
        files={"file": ("demo.mp4", b"\x00\x00\x00\x18ftypmp42", "video/mp4")},
    )
    assert video_res.status_code == 201
    assert video_res.json()["file_type"] == "video"

    # 3. Deleting the meeting removes BOTH the DB row and the physical file
    del_res = client.delete(f"/api/v1/meetings/{audio_body['id']}", headers=headers)
    assert del_res.status_code == 200
    assert not audio_disk_path.exists()


def test_upload_rejects_invalid_extension_mime_empty_and_oversized(
    client: TestClient,
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "MEETINGS_STORAGE_DIR", str(tmp_path))
    headers = _auth_headers(client, "Validator", "validator@example.com")

    # Unsupported extension
    bad_ext = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Bad Script"},
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    # Mismatched MIME type
    bad_mime = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Fake MP3"},
        files={"file": ("fake.mp3", b"<html>nope</html>", "text/html")},
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

    # Empty 0-byte upload
    empty = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Empty Audio"},
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "EMPTY_FILE"

    # Oversized upload (override max limit to 1 MB and send 1.1 MB)
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    too_big = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Huge Recording"},
        files={"file": ("huge.mp3", b"a" * (1024 * 1024 + 1024), "audio/mpeg")},
    )
    assert too_big.status_code == 413
    assert too_big.json()["error"]["code"] == "FILE_TOO_LARGE"

    # Confirm no leftover partial files exist inside tmp_path
    leftover_files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert leftover_files == []


def test_meeting_dashboard_stats_accuracy_and_user_isolation(
    client: TestClient,
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "MEETINGS_STORAGE_DIR", str(tmp_path))

    # Invalid Bearer token must still be rejected
    assert (
        client.get(
            "/api/v1/meetings/stats",
            headers={"Authorization": "Bearer invalid-token"},
        ).status_code
        == 401
    )

    alice_headers = _auth_headers(client, "Alice Stats", "alice.stats@example.com")
    bob_headers = _auth_headers(client, "Bob Stats", "bob.stats@example.com")

    # Initial stats for a brand-new user are all zeros
    empty_stats = client.get("/api/v1/meetings/stats", headers=alice_headers)
    assert empty_stats.status_code == 200
    assert empty_stats.json()["total_meetings"] == 0
    assert empty_stats.json()["recent_meetings"] == []

    # Alice creates 1 manual meeting + 1 audio upload + 1 video upload
    assert (
        client.post(
            "/api/v1/meetings",
            headers=alice_headers,
            json={"title": "Planning Kickoff"},
        ).status_code
        == 201
    )
    audio_bytes = b"audio-content-123456"
    video_bytes = b"video-content-1234567890"
    assert (
        client.post(
            "/api/v1/meetings/upload",
            headers=alice_headers,
            data={"title": "Audio Sync"},
            files={"file": ("sync.mp3", audio_bytes, "audio/mpeg")},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/meetings/upload",
            headers=alice_headers,
            data={"title": "Video Demo"},
            files={"file": ("demo.mp4", video_bytes, "video/mp4")},
        ).status_code
        == 201
    )

    # Bob creates a meeting — must NEVER bleed into Alice's stats
    assert (
        client.post(
            "/api/v1/meetings",
            headers=bob_headers,
            json={"title": "Bob Secret Meeting"},
        ).status_code
        == 201
    )

    stats_res = client.get("/api/v1/meetings/stats", headers=alice_headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()

    assert stats["total_meetings"] == 3
    assert stats["pending_meetings"] == 1
    assert stats["uploaded_meetings"] == 2
    assert stats["processing_meetings"] == 0
    assert stats["completed_meetings"] == 0
    assert stats["failed_meetings"] == 0
    assert stats["audio_meetings"] == 1
    assert stats["video_meetings"] == 1
    assert stats["total_storage_bytes"] == len(audio_bytes) + len(video_bytes)
    assert len(stats["recent_meetings"]) == 3
    assert all(m["title"] != "Bob Secret Meeting" for m in stats["recent_meetings"])


def test_status_filter_and_clearing_optional_fields(
    client: TestClient,
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "MEETINGS_STORAGE_DIR", str(tmp_path))
    headers = _auth_headers(client, "Filter User", "filter@example.com")

    manual_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "Manual Sync", "description": "Initial agenda"},
    )
    assert manual_res.status_code == 201
    manual_id = manual_res.json()["id"]

    upload_res = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        data={"title": "Uploaded Sync"},
        files={"file": ("sync.mp3", b"ID3-audio-bytes", "audio/mpeg")},
    )
    assert upload_res.status_code == 201

    pending_res = client.get("/api/v1/meetings?status=pending", headers=headers)
    assert pending_res.status_code == 200
    assert pending_res.json()["total"] == 1
    assert pending_res.json()["meetings"][0]["id"] == manual_id

    uploaded_res = client.get("/api/v1/meetings?status=uploaded", headers=headers)
    assert uploaded_res.status_code == 200
    assert uploaded_res.json()["total"] == 1
    assert uploaded_res.json()["meetings"][0]["title"] == "Uploaded Sync"

    # Explicit null clears description without erasing title
    cleared = client.put(
        f"/api/v1/meetings/{manual_id}",
        headers=headers,
        json={"description": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["title"] == "Manual Sync"
    assert cleared.json()["description"] is None


def test_deleting_user_cascades_meetings(
    client: TestClient,
    db_session: Session,
) -> None:
    from app.modules.authentication.models import User
    from app.modules.meetings.models import Meeting

    headers = _auth_headers(client, "Cascade User", "cascade@example.com")
    created = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "Ephemeral Meeting"},
    )
    assert created.status_code == 201
    meeting_id = created.json()["id"]

    user = db_session.query(User).filter(User.email == "cascade@example.com").one()
    db_session.delete(user)
    db_session.commit()

    assert db_session.query(Meeting).filter(Meeting.id == meeting_id).first() is None

