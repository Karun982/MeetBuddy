"""
Automated Phase 8 Meeting Notepad REST API and SQLite persistence test suite.

Runs against an isolated in-memory SQLite database (`PRAGMA foreign_keys=ON`).
Run from `backend/`:
    pytest tests/test_notepad.py -v
"""

from collections.abc import Generator
from typing import Any
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from app.modules.notepad.models import MeetingNote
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


def _create_meeting(client: TestClient, headers: dict[str, str], title: str) -> dict[str, Any]:
    res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": title, "description": "Notes test meeting"},
    )
    assert res.status_code == 201
    return res.json()


def test_notepad_endpoints_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    bad = {"Authorization": "Bearer invalid-token"}
    assert client.get(f"/api/v1/meetings/{fake_id}/notes", headers=bad).status_code == 401
    assert client.put(f"/api/v1/meetings/{fake_id}/notes", headers=bad, json={"content": "hi"}).status_code == 401
    assert client.delete(f"/api/v1/meetings/{fake_id}/notes", headers=bad).status_code == 401


def test_notepad_enforces_uuid_validation_and_user_ownership(client: TestClient) -> None:
    alice = _auth_headers(client, "Alice Notes", "alice-notes@example.com")
    bob = _auth_headers(client, "Bob Notes", "bob-notes@example.com")
    meeting = _create_meeting(client, alice, "Alice Private Meeting")
    mid = meeting["id"]

    # Invalid UUID -> 400
    assert client.get("/api/v1/meetings/not-a-uuid/notes", headers=alice).status_code == 400
    assert (
        client.put("/api/v1/meetings/not-a-uuid/notes", headers=alice, json={"content": "x"}).status_code
        == 400
    )

    # Alice saves a private note
    save_res = client.put(
        f"/api/v1/meetings/{mid}/notes",
        headers=alice,
        json={"content": "Confidential roadmap notes"},
    )
    assert save_res.status_code == 200

    # Bob cannot read, overwrite, or delete Alice's note -> 404 anti-IDOR
    assert client.get(f"/api/v1/meetings/{mid}/notes", headers=bob).status_code == 404
    assert (
        client.put(f"/api/v1/meetings/{mid}/notes", headers=bob, json={"content": "hacked"}).status_code
        == 404
    )
    assert client.delete(f"/api/v1/meetings/{mid}/notes", headers=bob).status_code == 404

    # Alice's note remains intact
    alice_get = client.get(f"/api/v1/meetings/{mid}/notes", headers=alice)
    assert alice_get.status_code == 200
    assert alice_get.json()["content"] == "Confidential roadmap notes"


def test_notepad_crud_isolation_repeated_saves_and_cascade(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    headers = _auth_headers(client, "Notes Owner", "owner-notes@example.com")
    meeting_a = _create_meeting(client, headers, "Meeting Alpha")
    meeting_b = _create_meeting(client, headers, "Meeting Beta")
    mid_a = meeting_a["id"]
    mid_b = meeting_b["id"]

    # 1. Empty initial state
    initial = client.get(f"/api/v1/meetings/{mid_a}/notes", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["exists"] is False
    assert initial.json()["content"] == ""
    assert initial.json()["id"] is None

    # 2. Create note with multiline markdown & CRLF normalization
    markdown_content = "# Key Takeaways\r\n\r\n- **API freeze** on Friday\r\n1. Follow up with QA"
    created = client.put(
        f"/api/v1/meetings/{mid_a}/notes",
        headers=headers,
        json={"content": markdown_content},
    )
    assert created.status_code == 200
    created_body = created.json()
    assert created_body["exists"] is True
    assert created_body["id"] is not None
    assert created_body["content"] == "# Key Takeaways\n\n- **API freeze** on Friday\n1. Follow up with QA"
    assert created_body["created_at"] is not None
    assert created_body["updated_at"] is not None

    # 3. Meeting B remains unaffected
    b_get = client.get(f"/api/v1/meetings/{mid_b}/notes", headers=headers)
    assert b_get.status_code == 200
    assert b_get.json()["exists"] is False
    assert b_get.json()["content"] == ""

    # 4. Repeated PUT updates the same canonical row (zero duplicates)
    updated = client.put(
        f"/api/v1/meetings/{mid_a}/notes",
        headers=headers,
        json={"content": "Updated note content"},
    )
    assert updated.status_code == 200
    assert updated.json()["id"] == created_body["id"]
    assert updated.json()["content"] == "Updated note content"

    db = test_db_factory()
    try:
        assert db.query(MeetingNote).filter(MeetingNote.meeting_id == mid_a).count() == 1
    finally:
        db.close()

    # 5. Empty string save is allowed cleanly
    empty_save = client.put(
        f"/api/v1/meetings/{mid_a}/notes",
        headers=headers,
        json={"content": ""},
    )
    assert empty_save.status_code == 200
    assert empty_save.json()["content"] == ""

    # 6. Delete clears the note and is idempotent
    del_1 = client.delete(f"/api/v1/meetings/{mid_a}/notes", headers=headers)
    assert del_1.status_code == 200
    assert del_1.json()["deleted"] is True

    del_2 = client.delete(f"/api/v1/meetings/{mid_a}/notes", headers=headers)
    assert del_2.status_code == 200
    assert del_2.json()["deleted"] is False

    after_del = client.get(f"/api/v1/meetings/{mid_a}/notes", headers=headers)
    assert after_del.status_code == 200
    assert after_del.json()["exists"] is False

    # 7. Deleting a meeting cascades to `meeting_notes`
    assert (
        client.put(
            f"/api/v1/meetings/{mid_b}/notes",
            headers=headers,
            json={"content": "Will cascade on meeting delete"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/meetings/{mid_b}", headers=headers).status_code == 200

    db = test_db_factory()
    try:
        assert db.query(MeetingNote).count() == 0
    finally:
        db.close()


def test_notepad_rejects_oversized_content(client: TestClient) -> None:
    headers = _auth_headers(client, "Limit User", "limit-notes@example.com")
    meeting = _create_meeting(client, headers, "Limit Meeting")
    res = client.put(
        f"/api/v1/meetings/{meeting['id']}/notes",
        headers=headers,
        json={"content": "a" * 100_001},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"
