"""
Compliance test suite for Milestone D (Basic Topics & Chapters):
- Validates `GeminiSummaryOutput` schema parsing for explicit `topics` and `chapters`
- Validates timestamp normalization (`MM:SS`, numeric seconds, `None`)
- Validates graceful fallback derivation from `detailed_summary` for legacy rows
- Validates SQLite persistence and regeneration of `topics` and `chapters`

Run locally from inside `backend/`:
    pytest tests/test_topics_chapters.py -v
"""

from collections.abc import Generator
from datetime import datetime, timezone
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.modules.authentication.models import User
from app.modules.intelligence.gemini_service import (
    GeminiSummarizationService,
    parse_and_validate_summary_payload,
)
from app.modules.intelligence.models import MeetingSummary
from app.modules.intelligence.schemas import MeetingSummaryResponse
from app.modules.intelligence.service import (
    generate_meeting_summary,
    regenerate_meeting_summary,
)
from app.modules.meetings.models import Meeting
from app.modules.transcription.models import (
    Transcript,
    TranscriptSegment,
    TranscriptionStatus,
)


def test_summary_payload_parses_explicit_topics_and_timestamped_chapters() -> None:
    payload = {
        "overview": "Team reviewed Q4 launch timeline and staffing.",
        "detailed_summary": [
            {
                "heading": "Launch Timeline",
                "content": "Confirmed beta rollout on October 10 and GA on October 24.",
            }
        ],
        "key_points": ["Beta launches Oct 10", "GA launches Oct 24"],
        "decisions": [],
        "topics": ["Launch Timeline", "launch timeline", "QA Staffing"],
        "chapters": [
            {
                "title": "Introduction & Goals",
                "summary": "Aligned on launch readiness criteria.",
                "start_time": "00:05",
            },
            {
                "title": "Release Schedule",
                "summary": "Locked beta and GA milestones.",
                "start_time": 125.5,
            },
        ],
    }

    parsed = parse_and_validate_summary_payload(payload)
    assert parsed.topics == ["Launch Timeline", "QA Staffing"]
    assert len(parsed.chapters) == 2
    assert parsed.chapters[0].start_time == 5.0
    assert parsed.chapters[1].start_time == 125.5


def test_legacy_summary_response_derives_fallback_topics_and_chapters() -> None:
    now = datetime.now(timezone.utc)
    response = MeetingSummaryResponse.model_validate(
        {
            "id": "sum-1",
            "meeting_id": "mtg-1",
            "user_id": "usr-1",
            "model_name": "gemini-3.5-flash-lite",
            "overview": "Legacy summary created before Milestone D.",
            "detailed_summary": [
                {
                    "heading": "Budget Approval",
                    "content": "Finance signed off on Q1 cloud spend.",
                },
                {
                    "heading": "Hiring Plan",
                    "content": "Approved two backend engineering roles.",
                },
            ],
            "key_points": ["Budget signed off"],
            "decisions": [],
            "topics": [],
            "chapters": [],
            "created_at": now,
            "updated_at": now,
        }
    )

    assert response.topics == ["Budget Approval", "Hiring Plan"]
    assert len(response.chapters) == 2
    assert response.chapters[0].title == "Budget Approval"
    assert response.chapters[0].start_time is None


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


class _FakeGeminiClient:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = list(responses)
        self.models = self

    def generate_content(self, **_kwargs: Any) -> Any:
        payload = self._responses.pop(0)

        class _Resp:
            parsed = None
            text = __import__("json").dumps(payload)

        return _Resp()


def test_generate_and_regenerate_persists_topics_and_chapters(
    db_session: Session,
) -> None:
    user = User(
        full_name="Taylor Morgan",
        email="taylor-chapters@meetbuddy.test",
        hashed_password="hashed-password",
    )
    db_session.add(user)
    db_session.flush()

    meeting = Meeting(user_id=user.id, title="Sprint Review", status="completed")
    db_session.add(meeting)
    db_session.flush()

    transcript = Transcript(
        meeting_id=meeting.id,
        user_id=user.id,
        provider="manual_paste",
        status=TranscriptionStatus.COMPLETED.value,
        full_text="Taylor: Let's review sprint velocity.",
        has_speaker_labels=True,
    )
    db_session.add(transcript)
    db_session.flush()

    db_session.add(
        TranscriptSegment(
            transcript_id=transcript.id,
            sequence_number=0,
            speaker_label="Taylor",
            text="Let's review sprint velocity.",
            start_time=0.0,
            end_time=6.0,
        )
    )
    db_session.commit()

    fake_client = _FakeGeminiClient(
        [
            {
                "overview": "Initial sprint review summary.",
                "detailed_summary": [
                    {"heading": "Velocity", "content": "Completed 42 story points."}
                ],
                "key_points": ["42 story points completed"],
                "decisions": [],
                "topics": ["Sprint Velocity", "Demo Feedback"],
                "chapters": [
                    {
                        "title": "Velocity Recap",
                        "summary": "Reviewed completed points.",
                        "start_time": 0.0,
                    }
                ],
            },
            {
                "overview": "Regenerated sprint review summary.",
                "detailed_summary": [
                    {"heading": "Next Sprint", "content": "Prioritized onboarding polish."}
                ],
                "key_points": ["Onboarding polish prioritized"],
                "decisions": [],
                "topics": ["Next Sprint Scope"],
                "chapters": [
                    {
                        "title": "Next Sprint Kickoff",
                        "summary": "Aligned on onboarding polish.",
                        "start_time": 12.0,
                    }
                ],
            },
        ]
    )

    def _factory() -> GeminiSummarizationService:
        return GeminiSummarizationService(
            api_key="test-key",
            model="gemini-3.5-flash-lite",
            client=fake_client,
        )

    created = generate_meeting_summary(
        db_session, meeting, user, gemini_service_factory=_factory
    )
    assert created.topics == ["Sprint Velocity", "Demo Feedback"]
    assert len(created.chapters) == 1
    assert created.chapters[0]["start_time"] == 0.0

    regenerated = regenerate_meeting_summary(
        db_session, meeting, user, gemini_service_factory=_factory
    )
    assert regenerated.id == created.id
    assert regenerated.topics == ["Next Sprint Scope"]
    assert regenerated.chapters[0]["title"] == "Next Sprint Kickoff"
    assert regenerated.chapters[0]["start_time"] == 12.0

    assert (
        db_session.query(MeetingSummary)
        .filter(MeetingSummary.meeting_id == meeting.id)
        .count()
        == 1
    )
