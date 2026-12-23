"""
Compliance test suite for Milestone C (Transcript Import: Paste & File Upload):
- Pure-Python parser tests for TXT, VTT, and JSON formats (speakers, timestamps, edge cases)
- Validation of empty files, malformed VTT/JSON, unsupported extensions, non-UTF-8 bytes
- FastAPI API tests for `POST /api/v1/meetings/{id}/transcript/paste` and `/transcript/upload`
- Canonical upsert behavior (re-importing replaces segments cleanly without duplicate transcripts)
- Meeting status transition (`pending` -> `completed`) and duration backfill
- Per-user ownership enforcement (anti-IDOR)

Run locally from inside `backend/`:
    pytest tests/test_transcript_import.py -v
"""

from collections.abc import Generator
import json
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
from app.modules.transcription.models import Transcript, TranscriptSegment
from app.modules.transcription.parsers import (
    TranscriptParseError,
    parse_json_transcript,
    parse_transcript_upload,
    parse_txt_transcript,
    parse_vtt_transcript,
)


# ---------------------------------------------------------------------------
# Pure Parser Unit Tests
# ---------------------------------------------------------------------------


def test_parse_txt_with_speakers_and_timestamps() -> None:
    raw = (
        "[00:00] Alex Rivera: Welcome everyone to Q4 planning.\n"
        "Priya Nair [00:18]: Let's confirm the launch milestones first.\n"
        "[01:02:05] Closing note without speaker label.\n"
        "Plain unlabelled line.\n"
    )
    parsed = parse_txt_transcript(raw)
    assert parsed.source_format == "txt"
    assert parsed.has_speaker_labels is True
    assert len(parsed.segments) == 4

    assert parsed.segments[0].speaker_label == "Alex Rivera"
    assert parsed.segments[0].start_time == 0.0
    assert parsed.segments[0].text == "Welcome everyone to Q4 planning."

    assert parsed.segments[1].speaker_label == "Priya Nair"
    assert parsed.segments[1].start_time == 18.0
    assert parsed.segments[1].text == "Let's confirm the launch milestones first."

    assert parsed.segments[2].speaker_label is None
    assert parsed.segments[2].start_time == 3725.0

    assert parsed.segments[3].speaker_label is None
    assert parsed.segments[3].start_time is None
    assert parsed.duration == 3725.0


def test_parse_vtt_with_voice_tags_and_prefixes() -> None:
    raw = (
        "WEBVTT\n\n"
        "NOTE internal comment should be skipped\n\n"
        "1\n"
        "00:00:01.500 --> 00:00:06.250\n"
        "<v Alex>Good morning team, let's review metrics.</v>\n\n"
        "2\n"
        "00:00:07.000 --> 00:00:12.000\n"
        "Priya: Retention is up 14% month-over-month.\n"
    )
    parsed = parse_vtt_transcript(raw)
    assert parsed.source_format == "vtt"
    assert parsed.has_speaker_labels is True
    assert len(parsed.segments) == 2
    assert parsed.segments[0].speaker_label == "Alex"
    assert parsed.segments[0].start_time == 1.5
    assert parsed.segments[0].end_time == 6.25
    assert parsed.segments[1].speaker_label == "Priya"
    assert parsed.segments[1].start_time == 7.0
    assert parsed.duration == 12.0


def test_parse_vtt_single_newline_after_header() -> None:
    raw = (
        "WEBVTT\n"
        "00:00:53.000 --> 00:01:01.000\n"
        "<v Sam>Yes, I will run the tests and share the report by then.\n\n"
        "00:01:02.000 --> 00:01:10.000\n"
        "<v Alex>Perfect. We will meet again next Monday to check progress.\n"
    )
    parsed = parse_vtt_transcript(raw)
    assert len(parsed.segments) == 2
    assert parsed.segments[0].speaker_label == "Sam"
    assert parsed.segments[0].start_time == 53.0
    assert parsed.segments[1].speaker_label == "Alex"
    assert parsed.segments[1].start_time == 62.0


def test_parse_vtt_rejects_missing_header_and_empty_cues() -> None:
    with pytest.raises(TranscriptParseError) as exc_header:
        parse_vtt_transcript("00:00:01.000 --> 00:00:03.000\nHello")
    assert exc_header.value.error_code == "INVALID_VTT_FORMAT"

    with pytest.raises(TranscriptParseError) as exc_empty:
        parse_vtt_transcript("WEBVTT\n\nNOTE only comments here")
    assert exc_empty.value.error_code == "INVALID_VTT_FORMAT"


def test_parse_json_segments_wrapper_and_text_only() -> None:
    list_payload = json.dumps(
        [
            {
                "speaker": "Elena",
                "start_time": "00:05",
                "end_time": "00:11",
                "text": "Let's finalize the budget.",
                "confidence": 0.96,
            },
            {
                "speaker_label": "Marcus",
                "start": 12.5,
                "end": 18.0,
                "content": "Approved for Q1.",
            },
        ]
    )
    parsed = parse_json_transcript(list_payload)
    assert parsed.source_format == "json"
    assert parsed.has_speaker_labels is True
    assert len(parsed.segments) == 2
    assert parsed.segments[0].start_time == 5.0
    assert parsed.segments[1].speaker_label == "Marcus"
    assert parsed.duration == 18.0

    text_only_payload = json.dumps({"transcript": "Alex: Quick standup update."})
    parsed_text = parse_json_transcript(text_only_payload)
    assert parsed_text.source_format == "json"
    assert parsed_text.segments[0].speaker_label == "Alex"
    assert parsed_text.segments[0].text == "Quick standup update."


def test_parse_upload_validation_errors() -> None:
    with pytest.raises(TranscriptParseError) as exc_ext:
        parse_transcript_upload("notes.pdf", b"hello")
    assert exc_ext.value.error_code == "UNSUPPORTED_TRANSCRIPT_FORMAT"

    with pytest.raises(TranscriptParseError) as exc_empty:
        parse_transcript_upload("notes.txt", b"")
    assert exc_empty.value.error_code == "EMPTY_FILE"

    with pytest.raises(TranscriptParseError) as exc_utf8:
        parse_transcript_upload("notes.txt", b"\xff\xfe\x80\x81")
    assert exc_utf8.value.error_code == "INVALID_FILE_ENCODING"

    with pytest.raises(TranscriptParseError) as exc_json:
        parse_transcript_upload("broken.json", b"{not valid json")
    assert exc_json.value.error_code == "INVALID_JSON_FORMAT"


# ---------------------------------------------------------------------------
# FastAPI Integration Tests
# ---------------------------------------------------------------------------


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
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


def _auth_headers(client: TestClient, full_name: str, email: str) -> dict[str, str]:
    return auth_headers_for_user(email=email, full_name=full_name)


def test_paste_and_upload_transcript_upsert_and_isolation(
    client: TestClient,
    db_session: Session,
) -> None:
    owner_headers = _auth_headers(client, "Samira Khan", "samira@example.com")
    other_headers = _auth_headers(client, "Other User", "other-tx@example.com")

    meeting_resp = client.post(
        "/api/v1/meetings",
        headers=owner_headers,
        json={
            "title": "Design Architecture Sync",
            "participants": ["Samira Khan", "Devon Brooks"],
        },
    )
    assert meeting_resp.status_code == 201
    meeting_id = meeting_resp.json()["id"]
    assert meeting_resp.json()["status"] == "pending"

    # 1. Paste TXT transcript
    paste_resp = client.post(
        f"/api/v1/meetings/{meeting_id}/transcript/paste",
        headers=owner_headers,
        json={
            "format": "txt",
            "text": "[00:05] Samira: Let's ship the new onboarding flow.\n[00:22] Devon: Agreed, QA starts Monday.",
        },
    )
    assert paste_resp.status_code == 201
    pasted = paste_resp.json()
    assert pasted["provider"] == "manual_paste"
    assert pasted["model_name"] == "TXT"
    assert pasted["has_speaker_labels"] is True
    assert pasted["segment_count"] == 2
    assert pasted["segments"][0]["speaker_label"] == "Samira"
    assert pasted["segments"][0]["start_time"] == 5.0

    # Meeting status transitioned from pending -> completed and duration backfilled
    updated_meeting = client.get(
        f"/api/v1/meetings/{meeting_id}", headers=owner_headers
    ).json()
    assert updated_meeting["status"] == "completed"
    assert updated_meeting["duration"] == 22

    # 2. Uploading a VTT file replaces canonical transcript in-place (no duplicate rows)
    vtt_bytes = (
        b"WEBVTT\n\n"
        b"00:00:02.000 --> 00:00:08.000\n"
        b"<v Samira>Updated VTT segment one.</v>\n\n"
        b"00:00:09.000 --> 00:00:15.000\n"
        b"<v Devon>Updated VTT segment two.</v>\n\n"
        b"00:00:16.000 --> 00:00:20.000\n"
        b"<v Samira>Updated VTT segment three.</v>\n"
    )
    upload_resp = client.post(
        f"/api/v1/meetings/{meeting_id}/transcript/upload",
        headers=owner_headers,
        files={"file": ("sync.vtt", vtt_bytes, "text/vtt")},
    )
    assert upload_resp.status_code == 201
    uploaded = upload_resp.json()
    assert uploaded["id"] == pasted["id"]
    assert uploaded["provider"] == "manual_upload"
    assert uploaded["model_name"] == "VTT"
    assert uploaded["segment_count"] == 3

    # Verify DB has exactly 1 Transcript row and 3 TranscriptSegment rows
    assert (
        db_session.query(Transcript)
        .filter(Transcript.meeting_id == meeting_id)
        .count()
        == 1
    )
    assert (
        db_session.query(TranscriptSegment)
        .filter(TranscriptSegment.transcript_id == uploaded["id"])
        .count()
        == 3
    )

    # 3. Invalid extension / empty upload rejected cleanly with HTTP 400
    bad_ext = client.post(
        f"/api/v1/meetings/{meeting_id}/transcript/upload",
        headers=owner_headers,
        files={"file": ("malware.exe", b"nope", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    empty_upload = client.post(
        f"/api/v1/meetings/{meeting_id}/transcript/upload",
        headers=owner_headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_upload.status_code == 400

    # 4. Other user cannot import into Samira's meeting (anti-IDOR 404)
    idor_resp = client.post(
        f"/api/v1/meetings/{meeting_id}/transcript/paste",
        headers=other_headers,
        json={"format": "txt", "text": "Unauthorized overwrite"},
    )
    assert idor_resp.status_code == 404
