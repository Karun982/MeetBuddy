"""
Compliance test suite for Milestone A:
- Participants persistence, deduplication, updates, and ON DELETE CASCADE cleanup
- Backend meeting search (`q`) by title and participant name (case-insensitive, partial)
- Composable Date (`date_from`, `date_to`), Participant (`participant`), and Status filters
- Recency sorting (`sort_order=desc` default newest-first & `asc`)
- Per-user data isolation on search, participant lists, and filters

Run locally from inside `backend/`:
    pytest tests/test_meetings_compliance.py -v
"""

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
from app.modules.meetings.models import MeetingParticipant


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create an isolated in-memory SQLite schema with foreign keys enabled."""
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
    return auth_headers_for_user(email=email, full_name=full_name, password=password)


def test_participants_create_update_and_cascade_delete(
    client: TestClient,
    db_session: Session,
) -> None:
    headers = _auth_headers(client, "Alex Rivera", "alex@example.com")

    created = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={
            "title": "Q4 Roadmap Alignment",
            "meeting_date": "2026-12-10T10:00:00Z",
            "duration": 1800,
            "participants": ["  Priya Nair ", "priya nair", "Marcus Lee", ""],
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["participants"] == ["Priya Nair", "Marcus Lee"]

    meeting_id = body["id"]

    # Updating participants replaces cleanly without unique-constraint collisions
    updated = client.put(
        f"/api/v1/meetings/{meeting_id}",
        headers=headers,
        json={"participants": ["priya nair", "Elena Gomez"]},
    )
    assert updated.status_code == 200
    assert updated.json()["participants"] == ["priya nair", "Elena Gomez"]

    # Deleting the meeting cascades to `meeting_participants` (no orphan rows)
    deleted = client.delete(f"/api/v1/meetings/{meeting_id}", headers=headers)
    assert deleted.status_code == 200
    remaining = (
        db_session.query(MeetingParticipant)
        .filter(MeetingParticipant.meeting_id == meeting_id)
        .count()
    )
    assert remaining == 0


def test_search_filters_and_recency_sorting(client: TestClient) -> None:
    headers = _auth_headers(client, "Jordan Park", "jordan@example.com")
    other_headers = _auth_headers(client, "Other User", "other@example.com")

    # Seed meetings for Jordan across distinct dates and participants
    m1 = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={
            "title": "Architecture Review",
            "meeting_date": "2026-12-01T09:00:00Z",
            "participants": ["Priya Nair", "Samir Patel"],
        },
    ).json()
    m2 = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={
            "title": "Customer Onboarding Sync",
            "meeting_date": "2026-12-08T15:00:00Z",
            "participants": ["Priya Nair", "Maya Chen"],
        },
    ).json()
    m3 = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={
            "title": "Design Critique",
            "meeting_date": "2026-12-12T11:30:00Z",
            "participants": ["Elena Gomez"],
        },
    ).json()

    # Seed another user's meeting to guarantee strict per-user isolation
    client.post(
        "/api/v1/meetings",
        headers=other_headers,
        json={
            "title": "Secret Architecture Review",
            "meeting_date": "2026-12-12T12:00:00Z",
            "participants": ["Priya Nair", "Hidden Person"],
        },
    )

    # 1. Default sort: newest first by meeting_date
    default_list = client.get("/api/v1/meetings", headers=headers)
    assert default_list.status_code == 200
    payload = default_list.json()
    assert [item["id"] for item in payload["meetings"]] == [m3["id"], m2["id"], m1["id"]]
    assert payload["available_participants"] == [
        "Elena Gomez",
        "Maya Chen",
        "Priya Nair",
        "Samir Patel",
    ]
    assert "Hidden Person" not in payload["available_participants"]

    # 2. Ascending sort
    asc_list = client.get("/api/v1/meetings?sort_order=asc", headers=headers).json()
    assert [item["id"] for item in asc_list["meetings"]] == [m1["id"], m2["id"], m3["id"]]

    # 3. Search by partial case-insensitive title
    by_title = client.get("/api/v1/meetings?q=onboard", headers=headers).json()
    assert [item["id"] for item in by_title["meetings"]] == [m2["id"]]

    # 4. Search by partial case-insensitive participant name
    by_participant_search = client.get("/api/v1/meetings?q=gomez", headers=headers).json()
    assert [item["id"] for item in by_participant_search["meetings"]] == [m3["id"]]

    # 5. Composable participant + date range filter
    combined = client.get(
        "/api/v1/meetings?participant=Priya%20Nair&date_from=2026-12-05&date_to=2026-12-10",
        headers=headers,
    ).json()
    assert [item["id"] for item in combined["meetings"]] == [m2["id"]]

    # 6. No matching results returns clean empty list while preserving available_participants
    empty = client.get("/api/v1/meetings?q=nonexistent-topic", headers=headers).json()
    assert empty["meetings"] == []
    assert empty["total"] == 0
    assert len(empty["available_participants"]) == 4

    # 7. Inverted date range is rejected with HTTP 400
    invalid_range = client.get(
        "/api/v1/meetings?date_from=2026-12-15&date_to=2026-12-01",
        headers=headers,
    )
    assert invalid_range.status_code == 400


def test_media_streaming_range_and_ownership_isolation(client: TestClient) -> None:
    owner_headers = _auth_headers(client, "Owner User", "owner-media@example.com")
    other_headers = _auth_headers(client, "Other User", "other-media@example.com")

    sample_bytes = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    uploaded = client.post(
        "/api/v1/meetings/upload",
        headers=owner_headers,
        data={"title": "Recorded Demo Sync"},
        files={"file": ("demo.mp3", sample_bytes, "audio/mpeg")},
    )
    assert uploaded.status_code == 201
    meeting_id = uploaded.json()["id"]

    # 1. Invalid Bearer token is rejected with 401
    assert (
        client.get(
            f"/api/v1/meetings/{meeting_id}/media",
            headers={"Authorization": "Bearer invalid-token"},
        ).status_code
        == 401
    )

    # 2. Another authenticated user cannot access the media (404 anti-IDOR)
    assert (
        client.get(f"/api/v1/meetings/{meeting_id}/media", headers=other_headers).status_code
        == 404
    )

    # 3. Full stream returns 200 OK with Accept-Ranges and exact bytes
    full_resp = client.get(f"/api/v1/meetings/{meeting_id}/media", headers=owner_headers)
    assert full_resp.status_code == 200
    assert full_resp.headers["accept-ranges"] == "bytes"
    assert full_resp.headers["content-type"].startswith("audio/mpeg")
    assert full_resp.content == sample_bytes

    # 4. Byte-range request returns 206 Partial Content with exact slice
    partial_resp = client.get(
        f"/api/v1/meetings/{meeting_id}/media",
        headers={**owner_headers, "Range": "bytes=10-19"},
    )
    assert partial_resp.status_code == 206
    assert partial_resp.headers["content-range"] == f"bytes 10-19/{len(sample_bytes)}"
    assert partial_resp.content == sample_bytes[10:20]

    # 5. Out-of-bounds range returns 416
    bad_range = client.get(
        f"/api/v1/meetings/{meeting_id}/media",
        headers={**owner_headers, "Range": "bytes=999-1000"},
    )
    assert bad_range.status_code == 416

    # 6. Manual meeting without recording returns 400 NO_RECORDING_ATTACHED
    manual = client.post(
        "/api/v1/meetings",
        headers=owner_headers,
        json={"title": "Notes Only Meeting"},
    ).json()
    no_media = client.get(
        f"/api/v1/meetings/{manual['id']}/media", headers=owner_headers
    )
    assert no_media.status_code == 400

    # Clean up uploaded disk file via DELETE endpoint
    assert client.delete(f"/api/v1/meetings/{meeting_id}", headers=owner_headers).status_code == 200

