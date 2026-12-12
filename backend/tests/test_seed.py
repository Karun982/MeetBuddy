"""
Tests for the MeetBuddy sample database seeder (`app/seed.py`).

Verifies that sample meetings, participants, transcripts, summaries, Phase 7
conversation intelligence, and action items are created cleanly and that
running the seeder twice is idempotent.
"""

from collections.abc import Generator
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.modules.action_items.models import ActionItem
from app.modules.intelligence.models import (
    MeetingIntelligence,
    MeetingSpeakerInsight,
    MeetingSummary,
)
from app.modules.meetings.models import Meeting, MeetingSourceType
from app.modules.transcription.models import Transcript
from app.seed import seed_demo_data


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


def test_seed_demo_data_is_complete_and_idempotent(db_session: Session) -> None:
    first = seed_demo_data(db_session)
    assert first["created_user"] is True
    assert first["created_meetings"] == 3

    assert db_session.query(Meeting).count() == 3
    assert all(
        m.source_type == MeetingSourceType.DEMO.value
        for m in db_session.query(Meeting).all()
    )
    assert db_session.query(Transcript).count() == 3
    assert db_session.query(MeetingSummary).count() == 3
    assert db_session.query(MeetingIntelligence).count() == 2
    assert db_session.query(MeetingSpeakerInsight).count() >= 4
    assert db_session.query(ActionItem).count() >= 4

    # Re-running the seeder must not duplicate records
    second = seed_demo_data(db_session)
    assert second["created_user"] is False
    assert second["created_meetings"] == 0
    assert db_session.query(Meeting).count() == 3
    assert all(
        m.source_type == MeetingSourceType.DEMO.value
        for m in db_session.query(Meeting).all()
    )
