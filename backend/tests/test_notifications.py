"""
Automated Phase 9 Notifications & Productivity Alerts test suite.

Runs against an isolated in-memory SQLite database (`PRAGMA foreign_keys=ON`).
Run from `backend/`:
    pytest tests/test_notifications.py -v
"""

from collections.abc import Generator
from datetime import date, datetime, timedelta, timezone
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
from app.modules.action_items.models import ActionItem, ActionItemStatus
from app.modules.notifications.models import Notification, NotificationType
from app.modules.notifications.service import create_notification
from tests.auth_helpers import create_user_and_token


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


def _register_and_login(
    client: TestClient,
    test_db_factory: sessionmaker,
    email: str,
    full_name: str = "Test User",
) -> tuple[str, str]:
    with test_db_factory() as db:
        return create_user_and_token(db, email=email, full_name=full_name)


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_notifications_require_auth_and_reject_invalid_bearer_token(
    client: TestClient,
) -> None:
    # Unauthenticated requests must be rejected with 401
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/preferences").status_code == 401

    # Invalid Bearer token is also rejected
    bad_headers = {"Authorization": "Bearer invalid-token"}
    assert client.get("/api/v1/notifications", headers=bad_headers).status_code == 401
    assert client.post("/api/v1/notifications/sync-reminders", headers=bad_headers).status_code == 401
    assert client.post("/api/v1/notifications/read-all", headers=bad_headers).status_code == 401


def test_notifications_crud_and_user_isolation(
    client: TestClient, test_db_factory: sessionmaker
) -> None:
    token_a, user_a_id = _register_and_login(
        client, test_db_factory, "notif_a@example.com", "User A"
    )
    token_b, _user_b_id = _register_and_login(
        client, test_db_factory, "notif_b@example.com", "User B"
    )

    with test_db_factory() as db:
        n1 = create_notification(
            db,
            user_id=user_a_id,
            notification_type=NotificationType.SUMMARY_GENERATED,
            title="Summary ready",
            message="AI summary generated for Sprint Sync.",
            action_url="/meetings/123",
        )
        n2 = create_notification(
            db,
            user_id=user_a_id,
            notification_type=NotificationType.TRANSCRIPTION_COMPLETED,
            title="Transcript ready",
            message="Transcription completed.",
        )
        assert n1 is not None and n2 is not None
        n1_id = n1.id
        n2_id = n2.id

    # Invalid UUID returns 400
    bad_resp = client.patch(
        "/api/v1/notifications/not-a-uuid/read", headers=_auth_headers(token_a)
    )
    assert bad_resp.status_code == 400

    # User B cannot access, mark read, or delete User A's notifications (404 anti-IDOR)
    list_b = client.get("/api/v1/notifications", headers=_auth_headers(token_b))
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0
    assert list_b.json()["unread_count"] == 0

    assert (
        client.patch(
            f"/api/v1/notifications/{n1_id}/read", headers=_auth_headers(token_b)
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/notifications/{n1_id}", headers=_auth_headers(token_b)
        ).status_code
        == 404
    )

    # User A lists all notifications
    list_a = client.get("/api/v1/notifications", headers=_auth_headers(token_a))
    assert list_a.status_code == 200
    body = list_a.json()
    assert body["total"] == 2
    assert body["unread_count"] == 2

    # Mark one read
    read_one = client.patch(
        f"/api/v1/notifications/{n1_id}/read", headers=_auth_headers(token_a)
    )
    assert read_one.status_code == 200
    assert read_one.json()["notification"]["is_read"] is True
    assert read_one.json()["unread_count"] == 1

    # Filter unread_only=true
    unread_only = client.get(
        "/api/v1/notifications?unread_only=true", headers=_auth_headers(token_a)
    )
    assert unread_only.status_code == 200
    assert unread_only.json()["total"] == 1
    assert unread_only.json()["items"][0]["id"] == n2_id

    # Mark all read
    read_all = client.post(
        "/api/v1/notifications/read-all", headers=_auth_headers(token_a)
    )
    assert read_all.status_code == 200
    assert read_all.json()["unread_count"] == 0

    # Delete one
    del_resp = client.delete(
        f"/api/v1/notifications/{n1_id}", headers=_auth_headers(token_a)
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["unread_count"] == 0

    after_del = client.get("/api/v1/notifications", headers=_auth_headers(token_a))
    assert after_del.json()["total"] == 1


def test_notification_preferences_suppress_disabled_categories(
    client: TestClient, test_db_factory: sessionmaker
) -> None:
    token, user_id = _register_and_login(client, test_db_factory, "prefs@example.com")

    # Default preferences are all True
    get_resp = client.get(
        "/api/v1/notifications/preferences", headers=_auth_headers(token)
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["in_app_enabled"] is True
    assert get_resp.json()["notify_transcription"] is True

    # Disable transcription notifications
    put_resp = client.put(
        "/api/v1/notifications/preferences",
        headers=_auth_headers(token),
        json={
            "in_app_enabled": True,
            "notify_transcription": False,
            "notify_ai_intelligence": True,
            "notify_action_items": True,
            "notify_due_reminders": True,
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["notify_transcription"] is False

    with test_db_factory() as db:
        suppressed = create_notification(
            db,
            user_id=user_id,
            notification_type=NotificationType.TRANSCRIPTION_COMPLETED,
            title="Should be suppressed",
            message="Suppressed",
        )
        allowed = create_notification(
            db,
            user_id=user_id,
            notification_type=NotificationType.INTELLIGENCE_GENERATED,
            title="Intelligence ready",
            message="Allowed",
        )
        assert suppressed is None
        assert allowed is not None

    list_resp = client.get("/api/v1/notifications", headers=_auth_headers(token))
    assert list_resp.json()["total"] == 1
    assert list_resp.json()["items"][0]["type"] == "intelligence_generated"


def test_sync_due_task_reminders_is_idempotent_and_ignores_completed(
    client: TestClient, test_db_factory: sessionmaker
) -> None:
    token, user_id = _register_and_login(
        client, test_db_factory, "tasks_notif@example.com"
    )
    today = datetime.now(timezone.utc).date()

    with test_db_factory() as db:
        db.add_all(
            [
                ActionItem(
                    user_id=user_id,
                    title="Overdue report",
                    status=ActionItemStatus.PENDING.value,
                    due_date=today - timedelta(days=2),
                ),
                ActionItem(
                    user_id=user_id,
                    title="Due tomorrow deck",
                    status=ActionItemStatus.IN_PROGRESS.value,
                    due_date=today + timedelta(days=1),
                ),
                ActionItem(
                    user_id=user_id,
                    title="Already finished",
                    status=ActionItemStatus.COMPLETED.value,
                    due_date=today - timedelta(days=1),
                ),
                ActionItem(
                    user_id=user_id,
                    title="Far future task",
                    status=ActionItemStatus.PENDING.value,
                    due_date=today + timedelta(days=7),
                ),
            ]
        )
        db.commit()

    # First sync creates 2 notifications (overdue + due soon)
    sync_1 = client.post(
        "/api/v1/notifications/sync-reminders", headers=_auth_headers(token)
    )
    assert sync_1.status_code == 200
    assert sync_1.json()["created_count"] == 2
    assert sync_1.json()["unread_count"] == 2

    # Second sync creates 0 duplicates
    sync_2 = client.post(
        "/api/v1/notifications/sync-reminders", headers=_auth_headers(token)
    )
    assert sync_2.status_code == 200
    assert sync_2.json()["created_count"] == 0
    assert sync_2.json()["unread_count"] == 2

    items = client.get("/api/v1/notifications", headers=_auth_headers(token)).json()[
        "items"
    ]
    types = {item["type"] for item in items}
    assert types == {"task_overdue", "task_due_soon"}


def test_emit_notification_safely_links_meeting_and_cascades_on_delete(
    client: TestClient, test_db_factory: sessionmaker
) -> None:
    token, user_id = _register_and_login(
        client, test_db_factory, "cascade_notif@example.com"
    )

    meeting_resp = client.post(
        "/api/v1/meetings",
        headers=_auth_headers(token),
        json={"title": "Architecture Review"},
    )
    assert meeting_resp.status_code == 201, meeting_resp.text
    meeting_id = meeting_resp.json()["id"]

    with test_db_factory() as db:
        from app.modules.notifications.service import emit_notification_safely

        created = emit_notification_safely(
            db,
            user_id=user_id,
            notification_type=NotificationType.SUMMARY_GENERATED,
            title="AI Summary ready: Architecture Review",
            message="Generated AI summary.",
            meeting_id=meeting_id,
            action_url=f"/meetings/{meeting_id}",
        )
        assert created is not None

    before_del = client.get("/api/v1/notifications", headers=_auth_headers(token))
    assert before_del.json()["total"] == 1
    assert before_del.json()["items"][0]["meeting_id"] == meeting_id

    del_meeting = client.delete(
        f"/api/v1/meetings/{meeting_id}", headers=_auth_headers(token)
    )
    assert del_meeting.status_code == 200

    after_del = client.get("/api/v1/notifications", headers=_auth_headers(token))
    assert after_del.json()["total"] == 0

