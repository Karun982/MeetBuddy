"""
Automated Phase 7 Topic & Conversation Intelligence REST API and SQLite
persistence test suite for MeetBuddy (Milestone D).

Runs against an isolated in-memory SQLite database (`PRAGMA foreign_keys=ON`)
with deterministic mocked Gemini responses so tests never touch `meetbuddy.db`
or consume live Gemini API quota.

Run locally from inside `backend/`:
    pytest tests/test_conversation_intelligence_api.py -v
"""

import json
import uuid
from collections.abc import Generator
from types import SimpleNamespace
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
from app.modules.intelligence import conversation_service
from app.modules.intelligence.gemini_service import GeminiSummarizationService
from app.modules.intelligence.models import (
    MeetingChapterRecord,
    MeetingIntelligence,
    MeetingKeyMoment,
    MeetingQuestion,
    MeetingSpeakerInsight,
    MeetingTopic,
)
from app.modules.transcription.models import (
    Transcript,
    TranscriptionProvider,
    TranscriptionStatus,
    TranscriptSegment,
)


class _FakeAPIError(Exception):
    def __init__(self, code: int, message: str = "Upstream error") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class _FakeGeminiClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []
        self.models = self

    def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        if not self._outcomes:
            raise AssertionError("Unexpected extra Gemini call")
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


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


def _create_meeting_with_transcript(
    client: TestClient,
    headers: dict[str, str],
    db_factory: sessionmaker,
    *,
    title: str = "Product Development Discussion",
    transcript_status: str = TranscriptionStatus.COMPLETED.value,
    has_speaker_labels: bool = True,
    full_text: str | None = "John: Let's finalize the frontend architecture. Sarah: Agreed, and we should migrate SQLite via Alembic.",
    segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    meeting_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": title, "description": "Architecture & roadmap review"},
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
            duration=180.0,
        )
        db.add(transcript)
        db.flush()

        seg_rows = (
            segments
            if segments is not None
            else [
                {
                    "speaker_label": "John" if has_speaker_labels else None,
                    "text": "Let's review the frontend architecture and UI navigation polish.",
                    "start_time": 0.0,
                    "end_time": 60.0,
                },
                {
                    "speaker_label": "Sarah" if has_speaker_labels else None,
                    "text": "Agreed. For backend storage we should use normalized Alembic tables. Do we need Redis yet?",
                    "start_time": 60.0,
                    "end_time": 120.0,
                },
                {
                    "speaker_label": "John" if has_speaker_labels else None,
                    "text": "No, SQLite is sufficient for now. One open question is when staging credentials rotate.",
                    "start_time": 120.0,
                    "end_time": 180.0,
                },
            ]
        )
        for idx, seg in enumerate(seg_rows):
            db.add(
                TranscriptSegment(
                    transcript_id=transcript.id,
                    sequence_number=idx,
                    speaker_label=seg.get("speaker_label"),
                    text=seg["text"],
                    start_time=seg.get("start_time"),
                    end_time=seg.get("end_time"),
                )
            )
        db.commit()
    finally:
        db.close()

    return meeting


def _sample_intelligence_payload(version: str = "v1") -> dict[str, Any]:
    return {
        "topics": [
            {
                "title": f"Frontend Architecture ({version})",
                "description": "Discussion about frontend architecture and UI navigation polish.",
                "subtopics": ["Navigation polish"],
                "speakers": ["John"],
                "start_time": 0.0,
                "end_time": 60.0,
                "timestamps": [0.0],
            },
            {
                "title": f"Backend Storage ({version})",
                "description": "Discussion about normalized SQLite tables via Alembic.",
                "subtopics": ["Alembic migrations", "SQLite schema"],
                "speakers": ["Sarah", "John"],
                "start_time": 60.0,
                "end_time": 180.0,
                "timestamps": [60.0, 120.0],
            },
        ],
        "chapters": [
            {
                "title": f"Frontend Review ({version})",
                "description": "Covered UI navigation and architecture polish.",
                "start_time": 0.0,
                "end_time": 60.0,
                "related_topics": [f"Frontend Architecture ({version})"],
            },
            {
                "title": f"Backend Decisions ({version})",
                "description": "Confirmed normalized SQLite tables via Alembic.",
                "start_time": 60.0,
                "end_time": 180.0,
                "related_topics": [f"Backend Storage ({version})"],
            },
        ],
        "key_moments": [
            {
                "title": f"Keep SQLite for backend storage ({version})",
                "explanation": "Team agreed SQLite with normalized Alembic migrations is sufficient.",
                "category": "decision",
                "speaker": "John",
                "timestamp": 120.0,
                "transcript_excerpt": "No, SQLite is sufficient for now.",
            }
        ],
        "questions": [
            {
                "question_text": "Do we need Redis yet?",
                "asked_by": "Sarah",
                "timestamp": 90.0,
                "status": "answered",
                "answer_text": "No, SQLite is sufficient for now.",
                "answered_by": "John",
            },
            {
                "question_text": "When do staging credentials rotate?",
                "asked_by": "John",
                "timestamp": 150.0,
                "status": "unresolved",
                "answer_text": None,
                "answered_by": None,
            },
        ],
        "speaker_contributions": [
            {
                "speaker_name": "John",
                "main_topics": [f"Frontend Architecture ({version})", f"Backend Storage ({version})"],
                "key_contributions": ["Confirmed SQLite is sufficient for current scale."],
            },
            {
                "speaker_name": "Sarah",
                "main_topics": [f"Backend Storage ({version})"],
                "key_contributions": ["Proposed normalized Alembic tables."],
            },
        ],
        "overview": {
            "main_themes": [f"Frontend polish ({version})", f"Normalized SQLite schema ({version})"],
            "important_decisions": ["Use normalized Alembic tables in SQLite without Redis."],
            "major_blockers": [],
            "unresolved_questions": ["When do staging credentials rotate?"],
            "important_conclusions": ["Proceed with SQLite for Phase 7."],
            "further_discussion_topics": ["Staging credential rotation schedule"],
        },
    }


def _mock_gemini(
    monkeypatch: pytest.MonkeyPatch,
    fake_client: _FakeGeminiClient,
    *,
    max_retries: int = 0,
) -> None:
    monkeypatch.setattr(
        conversation_service,
        "get_gemini_conversation_service",
        lambda: GeminiSummarizationService(
            api_key="mock-key",
            model="gemini-3.5-flash-lite",
            max_retries=max_retries,
            client=fake_client,
            sleep_fn=lambda _: None,
        ),
    )


# -----------------------------------------------------------------------------
# 1. Authentication, UUID Validation, and Anti-IDOR Ownership Isolation
# -----------------------------------------------------------------------------


def test_intelligence_endpoints_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    bad = {"Authorization": "Bearer invalid-token"}
    assert client.post(f"/api/v1/meetings/{fake_id}/intelligence/generate", headers=bad).status_code == 401
    assert client.post(f"/api/v1/meetings/{fake_id}/intelligence/regenerate", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/intelligence", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/intelligence/topics", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/intelligence/chapters", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/intelligence/key-moments", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/intelligence/questions", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/intelligence/speakers", headers=bad).status_code == 401


def test_intelligence_enforces_uuid_validation_and_user_ownership(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    alice = _auth_headers(client, "Alice Intel", "alice-intel@example.com")
    bob = _auth_headers(client, "Bob Intel", "bob-intel@example.com")

    meeting = _create_meeting_with_transcript(client, alice, test_db_factory)
    mid = meeting["id"]

    # Invalid UUID -> 400
    assert client.get("/api/v1/meetings/not-a-uuid/intelligence", headers=alice).status_code == 400
    assert (
        client.post("/api/v1/meetings/not-a-uuid/intelligence/generate", headers=alice).status_code
        == 400
    )

    # Bob cannot access or trigger intelligence on Alice's meeting -> 404 (anti-IDOR)
    assert client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=bob).status_code == 404
    assert client.post(f"/api/v1/meetings/{mid}/intelligence/regenerate", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{mid}/intelligence", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{mid}/intelligence/topics", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{mid}/intelligence/chapters", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{mid}/intelligence/key-moments", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{mid}/intelligence/questions", headers=bob).status_code == 404
    assert client.get(f"/api/v1/meetings/{mid}/intelligence/speakers", headers=bob).status_code == 404


# -----------------------------------------------------------------------------
# 2. Missing, Processing, or Empty Transcript Guards
# -----------------------------------------------------------------------------


def test_intelligence_rejects_missing_processing_or_empty_transcript(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    headers = _auth_headers(client, "Transcript Guard", "txguard-intel@example.com")

    # Missing transcript
    no_tx = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "No Transcript"},
    ).json()
    res_missing = client.post(
        f"/api/v1/meetings/{no_tx['id']}/intelligence/generate", headers=headers
    )
    assert res_missing.status_code == 400
    assert res_missing.json()["error"]["code"] == "TRANSCRIPT_NOT_AVAILABLE"

    # Processing transcript
    proc = _create_meeting_with_transcript(
        client,
        headers,
        test_db_factory,
        title="Processing Meeting",
        transcript_status=TranscriptionStatus.PROCESSING.value,
    )
    res_proc = client.post(
        f"/api/v1/meetings/{proc['id']}/intelligence/generate", headers=headers
    )
    assert res_proc.status_code == 400
    assert res_proc.json()["error"]["code"] == "TRANSCRIPT_NOT_READY"

    # Empty transcript
    empty = _create_meeting_with_transcript(
        client,
        headers,
        test_db_factory,
        title="Empty Transcript",
        full_text="   ",
        segments=[],
    )
    res_empty = client.post(
        f"/api/v1/meetings/{empty['id']}/intelligence/generate", headers=headers
    )
    assert res_empty.status_code == 400
    assert res_empty.json()["error"]["code"] == "EMPTY_TRANSCRIPT"


# -----------------------------------------------------------------------------
# 3. Persistence, Smart Reuse, Staleness Detection, Section Endpoints & Regen
# -----------------------------------------------------------------------------


def test_generate_reuse_section_endpoints_and_clean_regeneration(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Intel Owner", "owner-intel@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    mid = meeting["id"]

    # Before generation -> 404 INTELLIGENCE_NOT_FOUND
    initial_get = client.get(f"/api/v1/meetings/{mid}/intelligence", headers=headers)
    assert initial_get.status_code == 404
    assert initial_get.json()["error"]["code"] == "INTELLIGENCE_NOT_FOUND"

    # 1. First generation calls Gemini once and persists normalized rows
    fake_client = _FakeGeminiClient(
        [
            SimpleNamespace(text=json.dumps(_sample_intelligence_payload("v1")), parsed=None),
            SimpleNamespace(text=json.dumps(_sample_intelligence_payload("v2")), parsed=None),
        ]
    )
    _mock_gemini(monkeypatch, fake_client)

    gen_1 = client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers)
    assert gen_1.status_code == 200
    body_1 = gen_1.json()
    assert len(fake_client.calls) == 1
    assert body_1["reused_existing"] is False
    assert body_1["is_stale"] is False
    assert body_1["timing_precision"] == "exact"
    assert len(body_1["topics"]) == 2
    assert len(body_1["chapters"]) == 2
    assert len(body_1["key_moments"]) == 1
    assert len(body_1["questions"]) == 2
    assert len(body_1["speaker_insights"]) == 2

    # Deterministic speaker durations merged with qualitative Gemini topics:
    # John spoke 0..60 + 120..180 = 120s (66.7%), Sarah spoke 60..120 = 60s (33.3%)
    speakers_by_name = {s["speaker_name"]: s for s in body_1["speaker_insights"]}
    assert speakers_by_name["John"]["segment_count"] == 2
    assert speakers_by_name["John"]["speaking_duration_seconds"] == 120.0
    assert speakers_by_name["John"]["speaking_percentage"] == 66.7
    assert speakers_by_name["John"]["duration_is_estimated"] is False
    assert speakers_by_name["John"]["key_contributions"] == [
        "Confirmed SQLite is sufficient for current scale."
    ]
    assert speakers_by_name["Sarah"]["segment_count"] == 1
    assert speakers_by_name["Sarah"]["speaking_duration_seconds"] == 60.0
    assert speakers_by_name["Sarah"]["speaking_percentage"] == 33.3

    # 2. Calling /generate again on unchanged transcript REUSES stored result (0 extra Gemini calls!)
    gen_cached = client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers)
    assert gen_cached.status_code == 200
    assert gen_cached.json()["reused_existing"] is True
    assert gen_cached.json()["id"] == body_1["id"]
    assert len(fake_client.calls) == 1

    # 3. Verify consolidated GET and all 5 dedicated section endpoints
    assert client.get(f"/api/v1/meetings/{mid}/intelligence", headers=headers).status_code == 200

    topics_res = client.get(f"/api/v1/meetings/{mid}/intelligence/topics", headers=headers)
    assert topics_res.status_code == 200
    assert topics_res.json()["total"] == 2

    chapters_res = client.get(f"/api/v1/meetings/{mid}/intelligence/chapters", headers=headers)
    assert chapters_res.status_code == 200
    assert chapters_res.json()["total"] == 2

    moments_res = client.get(f"/api/v1/meetings/{mid}/intelligence/key-moments", headers=headers)
    assert moments_res.status_code == 200
    assert moments_res.json()["total"] == 1

    questions_res = client.get(f"/api/v1/meetings/{mid}/intelligence/questions", headers=headers)
    assert questions_res.status_code == 200
    q_body = questions_res.json()
    assert q_body["total"] == 2
    assert q_body["answered_count"] == 1
    assert q_body["unresolved_count"] == 1
    assert q_body["partially_answered_count"] == 0

    speakers_res = client.get(f"/api/v1/meetings/{mid}/intelligence/speakers", headers=headers)
    assert speakers_res.status_code == 200
    assert speakers_res.json()["timing_precision"] == "exact"
    assert speakers_res.json()["total"] == 2

    # 4. Explicit /regenerate calls Gemini again and atomically replaces child rows with ZERO duplicates
    regen_res = client.post(f"/api/v1/meetings/{mid}/intelligence/regenerate", headers=headers)
    assert regen_res.status_code == 200
    regen_body = regen_res.json()
    assert len(fake_client.calls) == 2
    assert regen_body["id"] == body_1["id"]
    assert regen_body["topics"][0]["title"] == "Frontend Architecture (v2)"

    db = test_db_factory()
    try:
        assert db.query(MeetingIntelligence).filter(MeetingIntelligence.meeting_id == mid).count() == 1
        assert db.query(MeetingTopic).filter(MeetingTopic.meeting_id == mid).count() == 2
        assert db.query(MeetingChapterRecord).filter(MeetingChapterRecord.meeting_id == mid).count() == 2
        assert db.query(MeetingKeyMoment).filter(MeetingKeyMoment.meeting_id == mid).count() == 1
        assert db.query(MeetingQuestion).filter(MeetingQuestion.meeting_id == mid).count() == 2
        assert db.query(MeetingSpeakerInsight).filter(MeetingSpeakerInsight.meeting_id == mid).count() == 2
    finally:
        db.close()


def test_transcript_change_marks_intelligence_stale_and_generate_refreshes(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Stale Check", "stale-intel@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    mid = meeting["id"]

    fake_client = _FakeGeminiClient(
        [
            SimpleNamespace(text=json.dumps(_sample_intelligence_payload("v1")), parsed=None),
            SimpleNamespace(text=json.dumps(_sample_intelligence_payload("v2")), parsed=None),
        ]
    )
    _mock_gemini(monkeypatch, fake_client)

    assert client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers).status_code == 200
    assert len(fake_client.calls) == 1

    # Simulate transcript content change in SQLite
    db = test_db_factory()
    try:
        seg = db.query(TranscriptSegment).first()
        assert seg is not None
        seg.text = "Updated transcript line mentioning new deployment milestone."
        db.commit()
    finally:
        db.close()

    # GET detects staleness
    stale_res = client.get(f"/api/v1/meetings/{mid}/intelligence", headers=headers)
    assert stale_res.status_code == 200
    assert stale_res.json()["is_stale"] is True

    # Calling /generate now refreshes instead of reusing stale data
    refreshed = client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers)
    assert refreshed.status_code == 200
    assert refreshed.json()["reused_existing"] is False
    assert refreshed.json()["is_stale"] is False
    assert refreshed.json()["topics"][0]["title"] == "Frontend Architecture (v2)"
    assert len(fake_client.calls) == 2


# -----------------------------------------------------------------------------
# 4. Gemini API Error Safety & Meeting Deletion Cascade
# -----------------------------------------------------------------------------


def test_gemini_failure_does_not_persist_partial_intelligence(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Failure Guard", "fail-intel@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    mid = meeting["id"]

    failing_client = _FakeGeminiClient([_FakeAPIError(503, "Service temporarily unavailable")])
    _mock_gemini(monkeypatch, failing_client, max_retries=0)

    res = client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers)
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "GEMINI_TEMPORARY_ERROR"

    # Nothing persisted to SQLite
    assert client.get(f"/api/v1/meetings/{mid}/intelligence", headers=headers).status_code == 404


def test_deleting_meeting_cascades_all_phase7_tables(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Cascade Intel", "cascade-intel@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    mid = meeting["id"]

    fake_client = _FakeGeminiClient(
        [SimpleNamespace(text=json.dumps(_sample_intelligence_payload("v1")), parsed=None)]
    )
    _mock_gemini(monkeypatch, fake_client)

    assert client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/meetings/{mid}", headers=headers).status_code == 200

    db = test_db_factory()
    try:
        assert db.query(MeetingIntelligence).count() == 0
        assert db.query(MeetingTopic).count() == 0
        assert db.query(MeetingChapterRecord).count() == 0
        assert db.query(MeetingKeyMoment).count() == 0
        assert db.query(MeetingQuestion).count() == 0
        assert db.query(MeetingSpeakerInsight).count() == 0
    finally:
        db.close()


def test_unlabeled_untimed_transcript_persists_honest_metadata(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Honest Meta", "honest-intel@example.com")
    meeting = _create_meeting_with_transcript(
        client,
        headers,
        test_db_factory,
        has_speaker_labels=False,
        full_text="We discussed deployment readiness and agreed to freeze API schemas.",
        segments=[
            {
                "speaker_label": None,
                "text": "We discussed deployment readiness and agreed to freeze API schemas.",
                "start_time": None,
                "end_time": None,
            }
        ],
    )
    mid = meeting["id"]

    fake_client = _FakeGeminiClient(
        [SimpleNamespace(text=json.dumps(_sample_intelligence_payload("v1")), parsed=None)]
    )
    _mock_gemini(monkeypatch, fake_client)

    res = client.post(f"/api/v1/meetings/{mid}/intelligence/generate", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["has_speaker_labels"] is False
    assert body["has_timestamps"] is False
    assert body["timing_precision"] == "unavailable"
    assert body["speaker_insights"] == []
    assert all(t["speakers"] == [] and t["timestamps"] == [] for t in body["topics"])
    assert all(ch["start_time"] is None and ch["end_time"] is None for ch in body["chapters"])
    assert all(km["speaker"] is None and km["timestamp"] is None for km in body["key_moments"])
    assert all(q["asked_by"] is None and q["answered_by"] is None and q["timestamp"] is None for q in body["questions"])
