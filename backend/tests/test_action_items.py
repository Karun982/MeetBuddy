"""
Automated Phase 6 Action Item Detection & Task Management test suite for MeetBuddy.

Runs against an isolated in-memory SQLite database (`PRAGMA foreign_keys=ON`)
using deterministic mocked Gemini responses so automated test runs never touch
`meetbuddy.db` or consume Gemini API quota.

Also includes an opt-in live Gemini integration test
(`test_live_gemini_action_item_extraction`) that runs against the real
Gemini 3.5 Flash-Lite API when BOTH `GEMINI_API_KEY` and
`RUN_LIVE_GEMINI_TESTS=1` are set locally.

Run automated tests locally from inside `backend/`:
    pytest -v tests/test_action_items.py

Run including the real Gemini API integration test:
    RUN_LIVE_GEMINI_TESTS=1 pytest -v tests/test_action_items.py -k live
"""

import json
import os
import uuid
from collections.abc import Generator
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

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
from app.modules.action_items import service as action_items_service
from app.modules.action_items.models import ActionItem
from app.modules.action_items.prompts import (
    ACTION_ITEM_SYSTEM_INSTRUCTION,
    build_action_item_extraction_prompt,
)
from app.modules.action_items.schemas import GeminiActionItemsOutput
from app.modules.action_items.utils import (
    is_duplicate_action_item,
    parse_and_validate_action_items_payload,
    resolve_assignee_user_id,
)
from app.modules.intelligence.gemini_service import (
    GeminiServiceError,
    GeminiSummarizationService,
    build_action_items_response_schema,
)
from app.modules.transcription.models import (
    Transcript,
    TranscriptionProvider,
    TranscriptionStatus,
    TranscriptSegment,
)


class _FakeAPIError(Exception):
    """Lightweight stand-in for `google.genai.errors.APIError` with HTTP status code."""

    def __init__(self, code: int, message: str = "Upstream error") -> None:
        super().__init__(message)
        self.code = code


class _FakeGeminiClient:
    """In-process stand-in for `google.genai.Client` returning scripted responses or errors."""

    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []
        self.models = self

    def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture()
def test_db_factory() -> Generator[sessionmaker, None, None]:
    """Create a fresh in-memory SQLite schema with foreign keys enabled per test."""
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
    """FastAPI TestClient wired to the isolated in-memory SQLite database."""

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


def _create_meeting_with_transcript(
    client: TestClient,
    headers: dict[str, str],
    db_factory: sessionmaker,
    *,
    title: str = "Q4 Product Sync",
    meeting_date: str = "2026-12-12T10:00:00Z",
    transcript_status: str = TranscriptionStatus.COMPLETED.value,
    has_speaker_labels: bool = True,
    full_text: str | None = (
        "Rahul: I'll send the updated proposal by Tuesday. "
        "Maya: Someone should review the database schema before release."
    ),
) -> dict[str, Any]:
    meeting_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={
            "title": title,
            "description": "Weekly engineering alignment",
            "meeting_date": meeting_date,
        },
    )
    assert meeting_res.status_code == 201
    meeting = meeting_res.json()

    db = db_factory()
    try:
        transcript = Transcript(
            meeting_id=meeting["id"],
            user_id=meeting["user_id"],
            provider=(
                TranscriptionProvider.ASSEMBLYAI.value
                if has_speaker_labels
                else TranscriptionProvider.GROQ.value
            ),
            model_name="universal-2" if has_speaker_labels else "whisper-large-v3-turbo",
            language="en",
            full_text=full_text,
            status=transcript_status,
            has_speaker_labels=has_speaker_labels,
            duration=65.0,
        )
        db.add(transcript)
        db.flush()

        db.add_all(
            [
                TranscriptSegment(
                    transcript_id=transcript.id,
                    sequence_number=0,
                    speaker_label="Rahul" if has_speaker_labels else None,
                    text="I'll send the updated proposal by Tuesday.",
                    start_time=15.5,
                    end_time=22.0,
                ),
                TranscriptSegment(
                    transcript_id=transcript.id,
                    sequence_number=1,
                    speaker_label="Maya" if has_speaker_labels else None,
                    text="Someone should review the database schema before release.",
                    start_time=34.0,
                    end_time=41.0,
                ),
            ]
        )
        db.commit()
    finally:
        db.close()

    return meeting


def _sample_extracted_json() -> str:
    return json.dumps(
        {
            "action_items": [
                {
                    "title": "Send updated proposal",
                    "description": "Prepare and share the updated project proposal with the team.",
                    "assignee": "Rahul Sharma",
                    "due_date": "2026-12-15",
                    "priority": "high",
                    "source_speaker": "Rahul",
                    "source_timestamp": 15.5,
                    "source_context": "I'll send the updated proposal by Tuesday.",
                },
                {
                    "title": "Review database schema",
                    "description": "Audit foreign keys and indexes on the new schema before release.",
                    "assignee": None,
                    "due_date": None,
                    "priority": "medium",
                    "source_speaker": "Maya",
                    "source_timestamp": 34.0,
                    "source_context": "Someone should review the database schema before release.",
                },
            ]
        }
    )


def _mock_gemini_factory(
    monkeypatch: pytest.MonkeyPatch,
    outcomes: list[Any],
    *,
    max_retries: int = 0,
) -> _FakeGeminiClient:
    fake_client = _FakeGeminiClient(outcomes)
    monkeypatch.setattr(
        action_items_service,
        "get_gemini_summarization_service",
        lambda: GeminiSummarizationService(
            api_key="mock-key",
            model="gemini-3.5-flash-lite",
            max_retries=max_retries,
            client=fake_client,
        ),
    )
    return fake_client


# -----------------------------------------------------------------------------
# 1. Pydantic Validation, Prompt Grounding, Assignee Matching & Deduplication
# -----------------------------------------------------------------------------


def test_parse_and_validate_action_items_normalizes_optional_fields() -> None:
    raw = {
        "action_items": [
            {
                "title": "  Send updated proposal  ",
                "description": "  Share final PDF with client. ",
                "assignee": "unassigned",
                "due_date": "next Tuesday",  # Ambiguous non-ISO -> safely normalized to None
                "priority": "HIGH",
                "source_speaker": "unknown",
                "source_timestamp": -5.0,  # Invalid negative -> normalized to None
                "source_context": "I'll send the updated proposal soon.",
            },
            {
                "title": "Complete API integration",
                "description": "Finish REST endpoints before Friday.",
                "assignee": "Rahul",
                "due_date": "2026-12-18",
                "priority": "medium",
                "source_speaker": "Speaker A",
                "source_timestamp": 125.5,
                "source_context": "We need to complete the API integration before Friday.",
            },
            {
                "title": "Complete all project work and production",
                "description": "Client moved deadline to Dec 20; finish by Dec 18 or 19.",
                "assignee": "the team",
                "due_date": "December 19, 2026",
                "priority": "high",
                "source_speaker": None,
                "source_timestamp": 12.0,
                "source_context": "All project work and production must be completed by December 18th or 19th.",
            },
        ]
    }

    parsed = parse_and_validate_action_items_payload(raw)
    assert len(parsed.action_items) == 3

    first = parsed.action_items[0]
    assert first.title == "Send updated proposal"
    assert first.assignee is None
    assert first.due_date is None
    assert first.priority.value == "high"
    assert first.source_speaker is None
    assert first.source_timestamp is None

    second = parsed.action_items[1]
    assert second.assignee == "Rahul"
    assert second.due_date == date(2026, 12, 18)
    assert second.source_speaker == "Speaker A"
    assert second.source_timestamp == 125.5

    third = parsed.action_items[2]
    assert third.assignee is None
    assert third.due_date == date(2026, 12, 19)
    assert third.priority.value == "high"


def test_parse_and_validate_action_items_handles_empty_fences_and_malformed_json() -> None:
    empty = parse_and_validate_action_items_payload('```json\n{"action_items": []}\n```')
    assert empty.action_items == []

    with pytest.raises(GeminiServiceError) as bad_json:
        parse_and_validate_action_items_payload("{invalid-json")
    assert bad_json.value.error_code == "GEMINI_INVALID_JSON"

    with pytest.raises(GeminiServiceError) as bad_schema:
        parse_and_validate_action_items_payload({"action_items": [{"title": "   "}]})
    assert bad_schema.value.error_code == "GEMINI_SCHEMA_VALIDATION_FAILED"


def test_prompt_injects_meeting_reference_date_and_speaker_guidance() -> None:
    prompt = build_action_item_extraction_prompt(
        meeting_title="Sprint Planning",
        meeting_date=datetime(2026, 12, 12, 9, 30, tzinfo=timezone.utc),
        meeting_description="Plan Q4 deliverables",
        transcript_text="[00:10] I will send the proposal tomorrow.",
        has_speaker_labels=False,
        owner_name="Rahul Sharma",
    )
    assert "2026-12-12" in prompt
    assert "Saturday" in prompt
    assert "Do NOT invent speaker names" in prompt
    assert "Rahul Sharma" in prompt


def test_duplicate_detection_and_assignee_resolution() -> None:
    existing = [
        SimpleNamespace(
            title="Prepare the Q4 project proposal",
            description="Prepare and share the updated Q4 project proposal with stakeholders.",
        )
    ]

    # Exact / punctuation variant -> duplicate
    assert is_duplicate_action_item(
        candidate_title="prepare the q4 project proposal!",
        candidate_description="Share it soon.",
        existing_items=existing,
    )
    # High semantic token overlap -> duplicate
    assert is_duplicate_action_item(
        candidate_title="Prepare updated Q4 project proposal",
        candidate_description="Prepare and share the Q4 project proposal.",
        existing_items=existing,
    )
    # Distinct task -> NOT duplicate
    assert not is_duplicate_action_item(
        candidate_title="Audit SQLite migration scripts",
        candidate_description="Verify Alembic upgrade and downgrade paths.",
        existing_items=existing,
    )

    user = SimpleNamespace(id="u-1", full_name="Rahul Sharma", email="rahul@meetbuddy.io")
    assert resolve_assignee_user_id("Rahul Sharma", user) == "u-1"
    assert resolve_assignee_user_id("rahul", user) == "u-1"
    assert resolve_assignee_user_id("rahul@meetbuddy.io", user) == "u-1"
    assert resolve_assignee_user_id("Priya Patel", user) is None
    assert resolve_assignee_user_id(None, user) is None


# -----------------------------------------------------------------------------
# 2. Authentication, UUID Validation & Cross-User Isolation (Anti-IDOR)
# -----------------------------------------------------------------------------


def test_action_items_endpoints_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    bad = {"Authorization": "Bearer invalid-token"}
    assert client.post(f"/api/v1/meetings/{fake_id}/action-items/extract", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/action-items", headers=bad).status_code == 401
    assert client.post("/api/v1/action-items", headers=bad, json={"title": "Test"}).status_code == 401
    assert client.get("/api/v1/action-items", headers=bad).status_code == 401
    assert client.patch(f"/api/v1/action-items/{fake_id}", headers=bad, json={"status": "completed"}).status_code == 401
    assert client.delete(f"/api/v1/action-items/{fake_id}", headers=bad).status_code == 401


def test_action_items_enforce_uuid_validation_and_user_isolation(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    alice = _auth_headers(client, "Alice Tasks", "alice-tasks@example.com")
    bob = _auth_headers(client, "Bob Tasks", "bob-tasks@example.com")

    meeting = _create_meeting_with_transcript(client, alice, test_db_factory)
    meeting_id = meeting["id"]

    # Alice creates a manual task linked to her meeting
    created = client.post(
        "/api/v1/action-items",
        headers=alice,
        json={"title": "Alice private task", "meeting_id": meeting_id},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    # Malformed UUIDs -> 400
    assert client.get("/api/v1/meetings/not-a-uuid/action-items", headers=alice).status_code == 400
    assert client.patch("/api/v1/action-items/not-a-uuid", headers=alice, json={"status": "completed"}).status_code == 400
    assert client.delete("/api/v1/action-items/not-a-uuid", headers=alice).status_code == 400
    assert client.get("/api/v1/action-items?meeting_id=not-a-uuid", headers=alice).status_code == 400

    # Bob cannot access, extract, link, edit, or delete Alice's meeting or tasks -> 404
    assert client.post(f"/api/v1/meetings/{meeting_id}/action-items/extract", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{meeting_id}/action-items", headers=bob).status_code == 404
    assert (
        client.post(
            "/api/v1/action-items",
            headers=bob,
            json={"title": "Cross-user link attempt", "meeting_id": meeting_id},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/action-items/{task_id}",
            headers=bob,
            json={"status": "completed"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/action-items/{task_id}", headers=bob).status_code == 404

    # Bob's centralized task list stays isolated
    bob_list = client.get("/api/v1/action-items", headers=bob)
    assert bob_list.status_code == 200
    assert bob_list.json()["total"] == 0


# -----------------------------------------------------------------------------
# 3. Missing Transcript Guard, AI Extraction, Deduplication & Edit Preservation
# -----------------------------------------------------------------------------


def test_extraction_requires_completed_transcript_while_manual_tasks_do_not(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    headers = _auth_headers(client, "Transcript Guard", "guard-tasks@example.com")

    # Meeting without transcript -> 400 TRANSCRIPT_NOT_AVAILABLE
    meeting_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "Untranscribed Notes"},
    )
    meeting_id = meeting_res.json()["id"]

    no_tx = client.post(f"/api/v1/meetings/{meeting_id}/action-items/extract", headers=headers)
    assert no_tx.status_code == 400
    assert no_tx.json()["error"]["code"] == "TRANSCRIPT_NOT_AVAILABLE"

    # Manual task on the SAME untranscribed meeting succeeds!
    manual = client.post(
        "/api/v1/action-items",
        headers=headers,
        json={"title": "Send meeting notes manually", "meeting_id": meeting_id},
    )
    assert manual.status_code == 201
    assert manual.json()["source_type"] == "manual"

    # Processing transcript -> 400 TRANSCRIPT_NOT_READY
    processing = _create_meeting_with_transcript(
        client,
        headers,
        test_db_factory,
        title="Still Processing",
        transcript_status=TranscriptionStatus.PROCESSING.value,
    )
    proc_res = client.post(
        f"/api/v1/meetings/{processing['id']}/action-items/extract",
        headers=headers,
    )
    assert proc_res.status_code == 400
    assert proc_res.json()["error"]["code"] == "TRANSCRIPT_NOT_READY"


def test_extract_deduplicates_and_preserves_manual_and_edited_tasks(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Rahul Sharma", "rahul-extract@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    meeting_id = meeting["id"]

    # Pre-existing manual task on the meeting
    manual_res = client.post(
        "/api/v1/action-items",
        headers=headers,
        json={
            "title": "Book Q4 demo room",
            "description": "Reserve conference room B",
            "meeting_id": meeting_id,
            "priority": "low",
        },
    )
    assert manual_res.status_code == 201
    manual_id = manual_res.json()["id"]

    # 1. First AI extraction creates 2 tasks
    fake_client = _mock_gemini_factory(
        monkeypatch,
        [SimpleNamespace(parsed=None, text=_sample_extracted_json())],
    )
    res_1 = client.post(f"/api/v1/meetings/{meeting_id}/action-items/extract", headers=headers)
    assert res_1.status_code == 200
    body_1 = res_1.json()
    assert body_1["extracted_count"] == 2
    assert body_1["created_count"] == 2
    assert body_1["skipped_duplicates"] == 0
    assert len(body_1["items"]) == 3  # 1 manual + 2 AI
    assert fake_client.calls[0]["model"] == "gemini-3.5-flash-lite"

    proposal_task = next(i for i in body_1["items"] if i["title"] == "Send updated proposal")
    assert proposal_task["source_type"] == "ai_generated"
    assert proposal_task["assignee"] == "Rahul Sharma"
    assert proposal_task["assignee_user_id"] == meeting["user_id"]
    assert proposal_task["due_date"] == "2026-12-15"
    assert proposal_task["source_speaker"] == "Rahul"
    assert proposal_task["source_timestamp"] == 15.5

    schema_task = next(i for i in body_1["items"] if i["title"] == "Review database schema")
    assert schema_task["assignee"] is None
    assert schema_task["due_date"] is None

    # User edits the extracted proposal task (status + custom assignee)
    edit_res = client.patch(
        f"/api/v1/action-items/{proposal_task['id']}",
        headers=headers,
        json={"status": "in_progress", "assignee": "Priya Nair"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["status"] == "in_progress"
    assert edit_res.json()["assignee"] == "Priya Nair"

    # 2. Repeated extraction skips BOTH duplicates, preserves manual task, and does NOT overwrite user edits
    _mock_gemini_factory(
        monkeypatch,
        [SimpleNamespace(parsed=None, text=_sample_extracted_json())],
    )
    res_2 = client.post(f"/api/v1/meetings/{meeting_id}/action-items/extract", headers=headers)
    assert res_2.status_code == 200
    body_2 = res_2.json()
    assert body_2["extracted_count"] == 2
    assert body_2["created_count"] == 0
    assert body_2["skipped_duplicates"] == 2
    assert len(body_2["items"]) == 3

    # Manual task is still intact
    assert any(i["id"] == manual_id for i in body_2["items"])
    # Edited AI task retained user's status and assignee
    reloaded_proposal = next(i for i in body_2["items"] if i["id"] == proposal_task["id"])
    assert reloaded_proposal["status"] == "in_progress"
    assert reloaded_proposal["assignee"] == "Priya Nair"


def test_extraction_handles_empty_list_and_gemini_errors_safely(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Edge Case", "edge-tasks@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    meeting_id = meeting["id"]

    # Empty action_items -> 200 with 0 created
    _mock_gemini_factory(
        monkeypatch,
        [SimpleNamespace(parsed=None, text='{"action_items": []}')],
    )
    empty_res = client.post(f"/api/v1/meetings/{meeting_id}/action-items/extract", headers=headers)
    assert empty_res.status_code == 200
    assert empty_res.json()["extracted_count"] == 0
    assert empty_res.json()["created_count"] == 0

    # Gemini transient 503 failure -> 503 without saving anything
    _mock_gemini_factory(
        monkeypatch,
        [_FakeAPIError(503, "Service unavailable")],
    )
    err_res = client.post(f"/api/v1/meetings/{meeting_id}/action-items/extract", headers=headers)
    assert err_res.status_code == 503
    assert err_res.json()["error"]["code"] == "GEMINI_TEMPORARY_ERROR"


# -----------------------------------------------------------------------------
# 4. Manual CRUD, Multi-Criteria Filtering, Partial PATCH & Cascade Delete
# -----------------------------------------------------------------------------


def test_centralized_task_filtering_updates_deletion_and_cascade(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    headers = _auth_headers(client, "Task Manager", "manager-tasks@example.com")
    meeting_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "Sprint Review"},
    )
    meeting_id = meeting_res.json()["id"]

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    next_week = (date.today() + timedelta(days=5)).isoformat()

    # 1. Overdue high-priority task linked to meeting
    t1 = client.post(
        "/api/v1/action-items",
        headers=headers,
        json={
            "title": "Fix production alert",
            "assignee": "Rahul",
            "due_date": yesterday,
            "priority": "high",
            "meeting_id": meeting_id,
        },
    ).json()

    # 2. Upcoming medium task without meeting (standalone)
    t2 = client.post(
        "/api/v1/action-items",
        headers=headers,
        json={
            "title": "Draft onboarding guide",
            "assignee": "Maya",
            "due_date": next_week,
            "priority": "medium",
        },
    ).json()

    # 3. No-due-date low task
    t3 = client.post(
        "/api/v1/action-items",
        headers=headers,
        json={
            "title": "Clean up staging bucket",
            "priority": "low",
        },
    ).json()

    # Update t2 -> in_progress and t3 -> completed
    assert (
        client.patch(
            f"/api/v1/action-items/{t2['id']}",
            headers=headers,
            json={"status": "in_progress"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/action-items/{t3['id']}",
            headers=headers,
            json={"status": "completed"},
        ).status_code
        == 200
    )

    # Global overview counts always reflect all 3 tasks even when filtered
    high_only = client.get("/api/v1/action-items?priority=high", headers=headers).json()
    assert high_only["total"] == 1
    assert high_only["items"][0]["id"] == t1["id"]
    assert high_only["items"][0]["meeting_title"] == "Sprint Review"
    assert high_only["overview"] == {
        "total": 3,
        "pending": 1,
        "in_progress": 1,
        "completed": 1,
    }

    # Filter by status, assignee, meeting_id, overdue, and no_due_date
    assert client.get("/api/v1/action-items?status=in_progress", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/action-items?assignee=rahul", headers=headers).json()["total"] == 1
    assert client.get(f"/api/v1/action-items?meeting_id={meeting_id}", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/action-items?overdue=true", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/action-items?no_due_date=true", headers=headers).json()["total"] == 1

    # Explicit null clearing via PATCH
    cleared = client.patch(
        f"/api/v1/action-items/{t2['id']}",
        headers=headers,
        json={"assignee": None, "due_date": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["assignee"] is None
    assert cleared.json()["due_date"] is None

    # Delete standalone task t3
    del_res = client.delete(f"/api/v1/action-items/{t3['id']}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["task_id"] == t3["id"]

    # Deleting the meeting cascades t1, while standalone t2 remains persisted!
    assert client.delete(f"/api/v1/meetings/{meeting_id}", headers=headers).status_code == 200

    db = test_db_factory()
    try:
        remaining = db.query(ActionItem).all()
        assert len(remaining) == 1
        assert remaining[0].id == t2["id"]
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 5. Opt-In Real Gemini 3.5 Flash-Lite Live Integration Test
# -----------------------------------------------------------------------------


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEMINI_TESTS") != "1" or not (settings.GEMINI_API_KEY or "").strip(),
    reason="Set RUN_LIVE_GEMINI_TESTS=1 and configure GEMINI_API_KEY in backend/.env to run live Gemini API test.",
)
def test_live_gemini_action_item_extraction() -> None:
    """Real end-to-end integration test against Google Gemini 3.5 Flash-Lite."""
    svc = GeminiSummarizationService(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        timeout_seconds=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=1,
    )
    prompt = build_action_item_extraction_prompt(
        meeting_title="Release Readiness Check-in",
        meeting_date=datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc),
        meeting_description="Final pre-launch checklist",
        transcript_text=(
            "[00:05] Rahul: I'll send the updated deployment checklist tomorrow.\n"
            "[00:18] Maya: Great, and someone should review the database indexes before release."
        ),
        has_speaker_labels=True,
        owner_name="Rahul",
    )
    result = svc.generate_structured_json(
        prompt,
        system_instruction=ACTION_ITEM_SYSTEM_INSTRUCTION,
        response_schema=build_action_items_response_schema(),
        validator=parse_and_validate_action_items_payload,
        operation_name="action_item_extraction_live_test",
    )
    assert isinstance(result, GeminiActionItemsOutput)
    assert len(result.action_items) >= 1
