"""
Automated Phase 5 AI Meeting Summarization test suite for MeetBuddy.

Runs against an isolated in-memory SQLite database (`PRAGMA foreign_keys=ON`)
using deterministic mocked Gemini responses so automated test runs never touch
`meetbuddy.db` or consume Gemini API quota.

Also includes an opt-in live Gemini integration test (`test_live_gemini_summarization`)
that runs against the real Gemini 3.5 Flash-Lite API when BOTH `GEMINI_API_KEY`
and `RUN_LIVE_GEMINI_TESTS=1` are set locally.

Run automated tests locally from inside `backend/`:
    pytest -v

Run including the real Gemini API integration test:
    RUN_LIVE_GEMINI_TESTS=1 pytest -v tests/test_summaries.py -k live
"""

import os
import uuid
from collections.abc import Generator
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
from app.modules.intelligence import service as intelligence_service
from app.modules.intelligence.gemini_service import (
    GeminiServiceError,
    GeminiSummarizationService,
    parse_and_validate_summary_payload,
)
from app.modules.intelligence.models import MeetingSummary
from app.modules.intelligence.prompts import (
    build_summarization_user_prompt,
    format_transcript_for_prompt,
)
from app.modules.intelligence.schemas import GeminiSummaryOutput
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
    title: str = "Q4 Release Planning",
    transcript_status: str = TranscriptionStatus.COMPLETED.value,
    has_speaker_labels: bool = True,
    full_text: str | None = "Speaker A: We should freeze the release branch on Thursday. Speaker B: Agreed, let us deploy on Friday morning.",
    segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    meeting_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": title, "description": "Coordinate release milestones"},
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
            duration=42.0,
        )
        db.add(transcript)
        db.flush()

        seg_rows = (
            segments
            if segments is not None
            else [
                {
                    "speaker_label": "Speaker A" if has_speaker_labels else None,
                    "text": "We should freeze the release branch on Thursday.",
                    "start_time": 0.0,
                    "end_time": 12.0,
                },
                {
                    "speaker_label": "Speaker B" if has_speaker_labels else None,
                    "text": "Agreed, let us deploy on Friday morning.",
                    "start_time": 13.0,
                    "end_time": 24.0,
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


def _sample_summary_dict() -> dict[str, Any]:
    return {
        "overview": "The team aligned on the Q4 release schedule and confirmed branch freeze and deployment timing.",
        "detailed_summary": [
            {
                "heading": "Release Timeline",
                "content": "Speaker A proposed freezing the release branch on Thursday, and Speaker B agreed to proceed with a Friday morning deployment.",
            }
        ],
        "key_points": [
            "Code freeze scheduled for Thursday.",
            "Production deployment scheduled for Friday morning.",
        ],
        "decisions": [
            {
                "description": "Freeze the release branch on Thursday and deploy on Friday morning.",
                "context": "Both speakers aligned on finalizing testing before the Friday rollout.",
                "speaker": "Speaker B",
            }
        ],
    }


# -----------------------------------------------------------------------------
# 1. Gemini Service, Structured Validation, Retry & Prompt Unit Tests
# -----------------------------------------------------------------------------


def test_parse_and_validate_summary_payload_valid_and_normalizes_speakers() -> None:
    raw = {
        "overview": "  Short recap of sync.  ",
        "detailed_summary": [
            {"heading": "  Scope  ", "content": "  Discussed Phase 5 architecture.  "}
        ],
        "key_points": ["Use Gemini 3.5 Flash-Lite", "  ", "use gemini 3.5 flash-lite"],
        "decisions": [
            {"description": "Keep JSON in SQLite", "context": "Simple schema", "speaker": "unknown"},
            {"description": "Ship Friday", "context": "Team agreed", "speaker": "Speaker A"},
        ],
    }

    parsed = parse_and_validate_summary_payload(raw)
    assert parsed.overview == "Short recap of sync."
    assert parsed.detailed_summary[0].heading == "Scope"
    # Duplicate key point (case-insensitive) & blank strings are removed
    assert parsed.key_points == ["Use Gemini 3.5 Flash-Lite"]
    # Placeholder `"unknown"` normalized to None; real speaker preserved
    assert parsed.decisions[0].speaker is None
    assert parsed.decisions[1].speaker == "Speaker A"


def test_parse_and_validate_summary_payload_handles_code_fences_and_rejects_invalid() -> None:
    fenced = '```json\n{"overview": "Valid recap", "detailed_summary": [], "key_points": [], "decisions": []}\n```'
    parsed = parse_and_validate_summary_payload(fenced)
    assert parsed.overview == "Valid recap"
    assert parsed.decisions == []

    with pytest.raises(GeminiServiceError) as bad_json:
        parse_and_validate_summary_payload("{not valid json")
    assert bad_json.value.error_code == "GEMINI_INVALID_JSON"

    with pytest.raises(GeminiServiceError) as missing_overview:
        parse_and_validate_summary_payload({"overview": "   ", "key_points": []})
    assert missing_overview.value.error_code == "GEMINI_SCHEMA_VALIDATION_FAILED"


def test_gemini_service_retries_transient_error_and_succeeds() -> None:
    expected = GeminiSummaryOutput.model_validate(_sample_summary_dict())
    fake_client = _FakeGeminiClient(
        [
            _FakeAPIError(429, "Rate limit"),
            TimeoutError("Request timed out"),
            SimpleNamespace(parsed=expected, text=None),
        ]
    )
    sleeps: list[float] = []
    svc = GeminiSummarizationService(
        api_key="test-key",
        model="gemini-3.5-flash-lite",
        max_retries=2,
        client=fake_client,
        sleep_fn=lambda sec: sleeps.append(sec),
    )

    result = svc.summarize_transcript("Sample prompt")
    assert result.overview == expected.overview
    assert len(fake_client.calls) == 3
    assert fake_client.calls[0]["model"] == "gemini-3.5-flash-lite"
    assert sleeps == [1.0, 2.0]


def test_gemini_service_fails_immediately_on_non_retryable_auth_error() -> None:
    fake_client = _FakeGeminiClient([_FakeAPIError(403, "Invalid API key")])
    sleeps: list[float] = []
    svc = GeminiSummarizationService(
        api_key="bad-key",
        model="gemini-3.5-flash-lite",
        max_retries=2,
        client=fake_client,
        sleep_fn=lambda sec: sleeps.append(sec),
    )

    with pytest.raises(GeminiServiceError) as exc:
        svc.summarize_transcript("Sample prompt")
    assert exc.value.error_code == "GEMINI_AUTH_ERROR"
    assert len(fake_client.calls) == 1
    assert sleeps == []


def test_prompt_formatting_supports_diarized_and_non_diarized_transcripts() -> None:
    diarized = format_transcript_for_prompt(
        full_text=None,
        segments=[
            SimpleNamespace(text="Hello team", speaker_label="Speaker A", start_time=4.0, end_time=6.0),
        ],
        has_speaker_labels=True,
    )
    assert diarized == "[00:04] Speaker A: Hello team"

    non_diarized = format_transcript_for_prompt(
        full_text=None,
        segments=[
            SimpleNamespace(text="Hello team", speaker_label=None, start_time=4.0, end_time=6.0),
        ],
        has_speaker_labels=False,
    )
    assert non_diarized == "[00:04] Hello team"

    prompt = build_summarization_user_prompt(
        meeting_title="Weekly Sync",
        meeting_description=None,
        transcript_text=non_diarized,
        has_speaker_labels=False,
    )
    assert "do NOT invent speaker names" in prompt


# -----------------------------------------------------------------------------
# 2. REST API Auth, Ownership, Validation, Generation, Regeneration & Cascade
# -----------------------------------------------------------------------------


def test_summary_endpoints_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    bad = {"Authorization": "Bearer invalid-token"}
    assert client.post(f"/api/v1/meetings/{fake_id}/summary/generate", headers=bad).status_code == 401
    assert client.get(f"/api/v1/meetings/{fake_id}/summary", headers=bad).status_code == 401
    assert client.post(f"/api/v1/meetings/{fake_id}/summary/regenerate", headers=bad).status_code == 401


def test_summary_rejects_invalid_uuid_and_enforces_user_ownership(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    alice = _auth_headers(client, "Alice Summary", "alice-sum@example.com")
    bob = _auth_headers(client, "Bob Summary", "bob-sum@example.com")

    meeting = _create_meeting_with_transcript(client, alice, test_db_factory)
    meeting_id = meeting["id"]

    # Invalid UUID -> 400
    assert client.get("/api/v1/meetings/bad-uuid/summary", headers=alice).status_code == 400
    assert client.post("/api/v1/meetings/bad-uuid/summary/generate", headers=alice).status_code == 400

    # Bob cannot access or generate summaries for Alice's meeting -> 404 (anti-IDOR)
    assert client.get(f"/api/v1/meetings/{meeting_id}/summary", headers=bob).status_code == 404
    assert client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", headers=bob).status_code == 404
    assert client.post(f"/api/v1/meetings/{meeting_id}/summary/regenerate", headers=bob).status_code == 404


def test_summary_rejects_missing_or_incomplete_transcripts(
    client: TestClient,
    test_db_factory: sessionmaker,
) -> None:
    headers = _auth_headers(client, "No Transcript", "notx-sum@example.com")

    # 1. Meeting with NO transcript at all -> 400 TRANSCRIPT_NOT_AVAILABLE
    meeting_res = client.post(
        "/api/v1/meetings",
        headers=headers,
        json={"title": "Untranscribed Meeting"},
    )
    meeting_id = meeting_res.json()["id"]

    gen_no_tx = client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", headers=headers)
    assert gen_no_tx.status_code == 400
    assert gen_no_tx.json()["error"]["code"] == "TRANSCRIPT_NOT_AVAILABLE"

    # 2. Meeting with still-processing transcript -> 400 TRANSCRIPT_NOT_READY
    processing_meeting = _create_meeting_with_transcript(
        client,
        headers,
        test_db_factory,
        title="Still Transcribing",
        transcript_status=TranscriptionStatus.PROCESSING.value,
    )
    gen_processing = client.post(
        f"/api/v1/meetings/{processing_meeting['id']}/summary/generate",
        headers=headers,
    )
    assert gen_processing.status_code == 400
    assert gen_processing.json()["error"]["code"] == "TRANSCRIPT_NOT_READY"


def test_generate_retrieve_and_regenerate_summary_persists_canonically(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Summary Owner", "owner-sum@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    meeting_id = meeting["id"]

    # Before generation: GET returns 404
    assert client.get(f"/api/v1/meetings/{meeting_id}/summary", headers=headers).status_code == 404

    # 1. Generate summary (mocked Gemini)
    first_output = GeminiSummaryOutput.model_validate(_sample_summary_dict())
    fake_client_1 = _FakeGeminiClient([SimpleNamespace(parsed=first_output, text=None)])
    monkeypatch.setattr(
        intelligence_service,
        "get_gemini_summarization_service",
        lambda: GeminiSummarizationService(
            api_key="mock-key",
            model="gemini-3.5-flash-lite",
            client=fake_client_1,
        ),
    )

    gen_res = client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", headers=headers)
    assert gen_res.status_code == 201
    created = gen_res.json()
    assert created["meeting_id"] == meeting_id
    assert created["model_name"] == "gemini-3.5-flash-lite"
    assert created["overview"] == first_output.overview
    assert len(created["detailed_summary"]) == 1
    assert len(created["key_points"]) == 2
    assert created["decisions"][0]["speaker"] == "Speaker B"

    # Calling /generate a second time returns 409 Conflict
    dup_res = client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", headers=headers)
    assert dup_res.status_code == 409
    assert dup_res.json()["error"]["code"] == "SUMMARY_ALREADY_EXISTS"

    # 2. Retrieve persisted summary
    get_res = client.get(f"/api/v1/meetings/{meeting_id}/summary", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == created["id"]

    # 3. Regenerate updates the EXISTING row in place (zero duplicates)
    second_output = GeminiSummaryOutput.model_validate(
        {
            "overview": "Updated concise overview focusing on release readiness.",
            "detailed_summary": [
                {"heading": "Deployment Plan", "content": "Confirmed Friday morning rollout."}
            ],
            "key_points": ["Friday rollout confirmed."],
            "decisions": [],
        }
    )
    fake_client_2 = _FakeGeminiClient([SimpleNamespace(parsed=second_output, text=None)])
    monkeypatch.setattr(
        intelligence_service,
        "get_gemini_summarization_service",
        lambda: GeminiSummarizationService(
            api_key="mock-key",
            model="gemini-3.5-flash-lite",
            client=fake_client_2,
        ),
    )

    regen_res = client.post(f"/api/v1/meetings/{meeting_id}/summary/regenerate", headers=headers)
    assert regen_res.status_code == 200
    updated = regen_res.json()
    assert updated["id"] == created["id"]
    assert updated["overview"] == "Updated concise overview focusing on release readiness."
    assert updated["decisions"] == []

    # Verify exactly ONE canonical row exists in SQLite
    db = test_db_factory()
    try:
        assert db.query(MeetingSummary).filter(MeetingSummary.meeting_id == meeting_id).count() == 1
    finally:
        db.close()


def test_gemini_api_failure_returns_error_without_saving_corrupt_summary(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Error Case", "err-sum@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    meeting_id = meeting["id"]

    failing_client = _FakeGeminiClient([_FakeAPIError(503, "Service unavailable")])
    monkeypatch.setattr(
        intelligence_service,
        "get_gemini_summarization_service",
        lambda: GeminiSummarizationService(
            api_key="mock-key",
            model="gemini-3.5-flash-lite",
            max_retries=0,
            client=failing_client,
        ),
    )

    res = client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", headers=headers)
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "GEMINI_TEMPORARY_ERROR"

    # Confirm nothing was saved to SQLite
    assert client.get(f"/api/v1/meetings/{meeting_id}/summary", headers=headers).status_code == 404


def test_deleting_meeting_cascades_summary(
    client: TestClient,
    test_db_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _auth_headers(client, "Cascade Summary", "cascade-sum@example.com")
    meeting = _create_meeting_with_transcript(client, headers, test_db_factory)
    meeting_id = meeting["id"]

    output = GeminiSummaryOutput.model_validate(_sample_summary_dict())
    fake_client = _FakeGeminiClient([SimpleNamespace(parsed=output, text=None)])
    monkeypatch.setattr(
        intelligence_service,
        "get_gemini_summarization_service",
        lambda: GeminiSummarizationService(
            api_key="mock-key",
            model="gemini-3.5-flash-lite",
            client=fake_client,
        ),
    )
    assert client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", headers=headers).status_code == 201

    assert client.delete(f"/api/v1/meetings/{meeting_id}", headers=headers).status_code == 200

    db = test_db_factory()
    try:
        assert db.query(MeetingSummary).count() == 0
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 3. Opt-In Real Gemini 3.5 Flash-Lite Integration Test
# -----------------------------------------------------------------------------


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEMINI_TESTS") != "1" or not (settings.GEMINI_API_KEY or "").strip(),
    reason="Set RUN_LIVE_GEMINI_TESTS=1 and configure GEMINI_API_KEY in backend/.env to run live Gemini API test.",
)
def test_live_gemini_summarization() -> None:
    """Real end-to-end integration test against Google Gemini 3.5 Flash-Lite."""
    svc = GeminiSummarizationService(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        timeout_seconds=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=1,
    )
    prompt = build_summarization_user_prompt(
        meeting_title="Backend Deployment Check-in",
        meeting_description="Short sync on database migrations",
        transcript_text=(
            "[00:00] Speaker A: Let's confirm whether we should run Alembic migrations before restarting Uvicorn.\n"
            "[00:08] Speaker B: Yes, we agreed to always run alembic upgrade head first so the schema stays consistent.\n"
            "[00:18] Speaker A: Great, I will update the deployment checklist today."
        ),
        has_speaker_labels=True,
    )
    result = svc.summarize_transcript(prompt)
    assert isinstance(result, GeminiSummaryOutput)
    assert len(result.overview) > 10
    assert len(result.key_points) >= 1
