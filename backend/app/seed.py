"""
Idempotent database seed utility for MeetBuddy.

Satisfies the baseline usability requirement of having realistic sample meetings
with full speaker-labeled transcripts, AI summaries, action items, and Phase 7
conversation intelligence ready immediately after setup.

Usage (from inside `backend/` after `alembic upgrade head`):
    python -m app.seed
    python -m app.seed --email custom@example.com --name "Alex Rivera"
"""

import app.main
import argparse
from datetime import date, datetime, timedelta, timezone
import os
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.logging import configure_logging, get_logger
from app.database.connection import SessionLocal
from app.modules.action_items.models import (
    ActionItem,
    ActionItemPriority,
    ActionItemSourceType,
    ActionItemStatus,
)
from app.modules.authentication.models import User, utc_now
from app.modules.authentication.security import hash_password
from app.modules.intelligence.models import (
    MeetingChapterRecord,
    MeetingIntelligence,
    MeetingKeyMoment,
    MeetingQuestion,
    MeetingSpeakerInsight,
    MeetingSummary,
    MeetingTopic,
)
from app.modules.intelligence.speaker_metrics import (
    compute_speaker_participation,
    compute_transcript_fingerprint,
)
from app.modules.meetings.models import (
    Meeting,
    MeetingParticipant,
    MeetingSourceType,
    MeetingStatus,
)
from app.modules.transcription.models import (
    Transcript,
    TranscriptionStatus,
    TranscriptSegment,
)

logger = get_logger(__name__)

DEFAULT_DEMO_EMAIL = "demo@meetbuddy.ai"
DEFAULT_DEMO_NAME = "Alex Rivera"
DEFAULT_DEMO_PASSWORD_ENV = "SEED_DEMO_PASSWORD"


def _build_sample_meetings(now: datetime) -> List[Dict[str, Any]]:
    """Return realistic sample meetings with transcripts, summaries, tasks, and intelligence."""
    today = now.date()
    return [
        {
            "title": "Q4 Product Architecture & Roadmap Sync",
            "description": "Weekly engineering alignment covering split-pane workspace performance, SQLite migrations, and release readiness.",
            "meeting_date": now - timedelta(days=1, hours=2),
            "duration": 240,
            "participants": ["Alex Rivera", "Priya Nair", "Marcus Chen"],
            "segments": [
                {
                    "speaker_label": "Alex Rivera",
                    "start_time": 0.0,
                    "end_time": 45.0,
                    "text": "Thanks everyone for joining the Q4 architecture sync. Today we need to lock down our release timeline and confirm our SQLite migration strategy.",
                },
                {
                    "speaker_label": "Priya Nair",
                    "start_time": 45.0,
                    "end_time": 105.0,
                    "text": "On the backend, the normalized Alembic migrations are passing cleanly. Should we introduce a separate vector database before launch, or keep everything in SQLite for now?",
                },
                {
                    "speaker_label": "Marcus Chen",
                    "start_time": 105.0,
                    "end_time": 165.0,
                    "text": "Keeping everything in SQLite for this release avoids operational overhead. I will benchmark the transcript search queries by Friday to confirm latency stays under 50 milliseconds.",
                },
                {
                    "speaker_label": "Alex Rivera",
                    "start_time": 165.0,
                    "end_time": 210.0,
                    "text": "Agreed, let's stick with SQLite for Q4 and revisit semantic indexing in a later phase. One blocker we still have is confirming when the staging OAuth credentials rotate.",
                },
                {
                    "speaker_label": "Priya Nair",
                    "start_time": 210.0,
                    "end_time": 240.0,
                    "text": "I will follow up with DevOps on the credential rotation window and share the updated deployment checklist tomorrow morning.",
                },
            ],
            "summary": {
                "overview": "The team aligned on keeping SQLite with normalized Alembic migrations for the Q4 launch, prioritized latency benchmarking for transcript search, and flagged staging credential rotation as an open blocker.",
                "detailed_summary": [
                    {
                        "heading": "Database & Migration Strategy",
                        "content": "Priya confirmed normalized Alembic migrations are passing. The team agreed not to introduce a separate vector database before the Q4 release.",
                    },
                    {
                        "heading": "Search Performance & Release Readiness",
                        "content": "Marcus committed to benchmarking transcript search latency against a 50ms target by Friday while DevOps confirms staging OAuth rotation timing.",
                    },
                ],
                "key_points": [
                    "Normalized Alembic migrations are ready for Q4 release.",
                    "SQLite remains the single database for Q4 to reduce operational complexity.",
                    "Staging OAuth credential rotation timing requires DevOps confirmation.",
                ],
                "decisions": [
                    {
                        "description": "Keep SQLite as the sole database for the Q4 launch.",
                        "context": "Avoids extra infrastructure complexity ahead of release.",
                        "speaker": "Alex Rivera",
                    }
                ],
                "topics": ["Database Architecture", "Search Latency", "Staging Credentials"],
                "chapters": [
                    {
                        "title": "Agenda & Migration Check-in",
                        "summary": "Reviewed Q4 release goals and Alembic migration readiness.",
                        "start_time": 0.0,
                    },
                    {
                        "title": "SQLite vs Vector DB Decision",
                        "summary": "Confirmed SQLite remains sufficient for Q4 and set 50ms search benchmark.",
                        "start_time": 45.0,
                    },
                    {
                        "title": "Staging Blockers & Next Steps",
                        "summary": "Assigned DevOps follow-up on credential rotation.",
                        "start_time": 165.0,
                    },
                ],
            },
            "intelligence": {
                "overview": {
                    "main_themes": [
                        "SQLite schema and Alembic readiness",
                        "Transcript search performance target",
                        "Staging credential rotation blocker",
                    ],
                    "important_decisions": [
                        "Keep SQLite for Q4 and defer separate vector indexing."
                    ],
                    "major_blockers": [
                        "Staging OAuth credential rotation schedule is unconfirmed."
                    ],
                    "unresolved_questions": [
                        "When will staging OAuth credentials rotate?"
                    ],
                    "important_conclusions": [
                        "Launch Q4 on SQLite with latency validation under 50ms."
                    ],
                    "further_discussion_topics": [
                        "Post-Q4 semantic indexing architecture"
                    ],
                },
                "topics": [
                    {
                        "title": "Database & Migration Strategy",
                        "description": "Evaluated whether to add a vector store or stay on SQLite for Q4.",
                        "subtopics": ["Alembic migrations", "SQLite simplicity"],
                        "speakers": ["Priya Nair", "Marcus Chen", "Alex Rivera"],
                        "start_time": 45.0,
                        "end_time": 185.0,
                        "timestamps": [45.0, 105.0, 165.0],
                    },
                    {
                        "title": "Release Blockers & Checklist",
                        "description": "Reviewed search latency targets and staging credential rotation.",
                        "subtopics": ["50ms search benchmark", "Staging OAuth rotation"],
                        "speakers": ["Marcus Chen", "Alex Rivera", "Priya Nair"],
                        "start_time": 105.0,
                        "end_time": 240.0,
                        "timestamps": [105.0, 165.0, 210.0],
                    },
                ],
                "chapters": [
                    {
                        "title": "Kickoff & Release Scope",
                        "description": "Alex opened the sync and framed Q4 architecture priorities.",
                        "start_time": 0.0,
                        "end_time": 45.0,
                        "related_topics": ["Database & Migration Strategy"],
                    },
                    {
                        "title": "SQLite Decision & Latency Target",
                        "description": "Team agreed to stay on SQLite and benchmark search under 50ms.",
                        "start_time": 45.0,
                        "end_time": 165.0,
                        "related_topics": ["Database & Migration Strategy"],
                    },
                    {
                        "title": "Staging Blocker & Action Plan",
                        "description": "Flagged staging credential rotation and assigned DevOps follow-up.",
                        "start_time": 165.0,
                        "end_time": 240.0,
                        "related_topics": ["Release Blockers & Checklist"],
                    },
                ],
                "key_moments": [
                    {
                        "title": "Decision to retain SQLite for Q4",
                        "explanation": "Team agreed SQLite avoids unnecessary infrastructure complexity for launch.",
                        "category": "decision",
                        "speaker": "Alex Rivera",
                        "timestamp": 165.0,
                        "transcript_excerpt": "Agreed, let's stick with SQLite for Q4 and revisit semantic indexing in a later phase.",
                    },
                    {
                        "title": "Staging OAuth rotation blocker",
                        "explanation": "Release checklist cannot close until DevOps confirms the credential rotation window.",
                        "category": "blocker",
                        "speaker": "Alex Rivera",
                        "timestamp": 185.0,
                        "transcript_excerpt": "One blocker we still have is confirming when the staging OAuth credentials rotate.",
                    },
                ],
                "questions": [
                    {
                        "question_text": "Should we introduce a separate vector database before launch, or keep everything in SQLite?",
                        "asked_by": "Priya Nair",
                        "timestamp": 65.0,
                        "status": "answered",
                        "answer_text": "Keep everything in SQLite for Q4 to avoid operational overhead.",
                        "answered_by": "Marcus Chen",
                    },
                    {
                        "question_text": "When will the staging OAuth credentials rotate?",
                        "asked_by": "Alex Rivera",
                        "timestamp": 185.0,
                        "status": "unresolved",
                        "answer_text": None,
                        "answered_by": None,
                    },
                ],
                "speaker_contributions": {
                    "Alex Rivera": (
                        ["Database & Migration Strategy", "Release Blockers & Checklist"],
                        ["Confirmed Q4 SQLite decision and highlighted staging credential blocker."],
                    ),
                    "Priya Nair": (
                        ["Database & Migration Strategy", "Release Blockers & Checklist"],
                        ["Verified Alembic migrations and took ownership of DevOps follow-up."],
                    ),
                    "Marcus Chen": (
                        ["Database & Migration Strategy", "Release Blockers & Checklist"],
                        ["Recommended staying on SQLite and committed to 50ms search benchmarks."],
                    ),
                },
            },
            "action_items": [
                {
                    "title": "Benchmark transcript search query latency under 50ms",
                    "description": "Run query benchmarks against seeded transcripts and verify sub-50ms p95.",
                    "assignee": "Marcus Chen",
                    "due_date": today + timedelta(days=3),
                    "priority": ActionItemPriority.HIGH.value,
                    "status": ActionItemStatus.IN_PROGRESS.value,
                    "source_type": ActionItemSourceType.AI_GENERATED.value,
                    "source_speaker": "Marcus Chen",
                    "source_timestamp": 120.0,
                    "source_context": "I will benchmark the transcript search queries by Friday to confirm latency stays under 50 milliseconds.",
                },
                {
                    "title": "Confirm staging OAuth credential rotation window with DevOps",
                    "description": "Share updated deployment checklist after DevOps confirms timing.",
                    "assignee": "Priya Nair",
                    "due_date": today + timedelta(days=1),
                    "priority": ActionItemPriority.HIGH.value,
                    "status": ActionItemStatus.PENDING.value,
                    "source_type": ActionItemSourceType.AI_GENERATED.value,
                    "source_speaker": "Priya Nair",
                    "source_timestamp": 210.0,
                    "source_context": "I will follow up with DevOps on the credential rotation window and share the updated deployment checklist tomorrow morning.",
                },
            ],
        },
        {
            "title": "Customer Onboarding & Retention Review",
            "description": "Customer success sync reviewing trial-to-paid onboarding friction and transcript import adoption.",
            "meeting_date": now - timedelta(days=3, hours=4),
            "duration": 150,
            "participants": ["Alex Rivera", "Lee McMahon"],
            "segments": [
                {
                    "speaker_label": "Lee McMahon",
                    "start_time": 0.0,
                    "end_time": 55.0,
                    "text": "Our enterprise pilot users love pasting VTT transcripts directly into meetings, but several asked for clearer empty-state guidance before generating summaries.",
                },
                {
                    "speaker_label": "Alex Rivera",
                    "start_time": 55.0,
                    "end_time": 110.0,
                    "text": "Great catch. We added inline guidance in both the Summary and Intelligence panels. Did pilot teams report any issues exporting action items?",
                },
                {
                    "speaker_label": "Lee McMahon",
                    "start_time": 110.0,
                    "end_time": 150.0,
                    "text": "Not with task tracking—they especially like filtering overdue tasks in the Tasks dashboard. I'll send an updated pilot feedback recap next Tuesday.",
                },
            ],
            "summary": {
                "overview": "Reviewed pilot customer feedback showing strong adoption of direct VTT transcript imports and centralized task filtering, while confirming UI guidance improvements for summary generation.",
                "detailed_summary": [
                    {
                        "heading": "Transcript Import & Empty States",
                        "content": "Pilot teams actively use VTT transcript paste/upload and benefited from clearer guidance before generating AI summaries.",
                    },
                    {
                        "heading": "Task Management Adoption",
                        "content": "Overdue task filtering in the Tasks dashboard is well received; Lee will send a full pilot recap next Tuesday.",
                    },
                ],
                "key_points": [
                    "VTT transcript import has high adoption among pilot customers.",
                    "Overdue filtering in the Tasks dashboard helps teams triage follow-ups.",
                ],
                "decisions": [],
                "topics": ["Pilot Onboarding", "Transcript Import", "Task Filtering"],
                "chapters": [
                    {
                        "title": "Pilot Transcript Feedback",
                        "summary": "Reviewed VTT paste/upload adoption and summary empty states.",
                        "start_time": 0.0,
                    },
                    {
                        "title": "Tasks Dashboard Adoption",
                        "summary": "Confirmed positive reception for overdue task filtering.",
                        "start_time": 55.0,
                    },
                ],
            },
            "intelligence": {
                "overview": {
                    "main_themes": [
                        "VTT transcript import adoption",
                        "Tasks dashboard overdue filtering",
                    ],
                    "important_decisions": [],
                    "major_blockers": [],
                    "unresolved_questions": [],
                    "important_conclusions": [
                        "Inline panel guidance resolves pilot onboarding confusion."
                    ],
                    "further_discussion_topics": ["Full pilot feedback recap next Tuesday"],
                },
                "topics": [
                    {
                        "title": "Pilot Onboarding & VTT Imports",
                        "description": "Reviewed customer feedback on pasting VTT files and empty-state guidance.",
                        "subtopics": ["VTT transcript paste", "Empty-state guidance"],
                        "speakers": ["Lee McMahon", "Alex Rivera"],
                        "start_time": 0.0,
                        "end_time": 110.0,
                        "timestamps": [0.0, 55.0],
                    }
                ],
                "chapters": [
                    {
                        "title": "Onboarding & Empty States",
                        "description": "Discussed VTT adoption and summary empty-state improvements.",
                        "start_time": 0.0,
                        "end_time": 110.0,
                        "related_topics": ["Pilot Onboarding & VTT Imports"],
                    },
                    {
                        "title": "Action Items Feedback",
                        "description": "Reviewed pilot reception of the Tasks dashboard.",
                        "start_time": 110.0,
                        "end_time": 150.0,
                        "related_topics": ["Pilot Onboarding & VTT Imports"],
                    },
                ],
                "key_moments": [
                    {
                        "title": "Strong VTT transcript import adoption",
                        "explanation": "Enterprise pilot users frequently paste VTT transcripts directly into meetings.",
                        "category": "discussion_point",
                        "speaker": "Lee McMahon",
                        "timestamp": 10.0,
                        "transcript_excerpt": "Our enterprise pilot users love pasting VTT transcripts directly into meetings.",
                    }
                ],
                "questions": [
                    {
                        "question_text": "Did pilot teams report any issues exporting or managing action items?",
                        "asked_by": "Alex Rivera",
                        "timestamp": 80.0,
                        "status": "answered",
                        "answer_text": "No issues with task tracking; teams like filtering overdue tasks in the Tasks dashboard.",
                        "answered_by": "Lee McMahon",
                    }
                ],
                "speaker_contributions": {
                    "Lee McMahon": (
                        ["Pilot Onboarding & VTT Imports"],
                        ["Shared enterprise pilot feedback and committed to Tuesday's recap."],
                    ),
                    "Alex Rivera": (
                        ["Pilot Onboarding & VTT Imports"],
                        ["Confirmed inline guidance updates and checked on task tracking feedback."],
                    ),
                },
            },
            "action_items": [
                {
                    "title": "Share updated enterprise pilot feedback recap",
                    "description": "Consolidate customer onboarding notes from week 2 pilot cohorts.",
                    "assignee": "Lee McMahon",
                    "due_date": today + timedelta(days=4),
                    "priority": ActionItemPriority.MEDIUM.value,
                    "status": ActionItemStatus.PENDING.value,
                    "source_type": ActionItemSourceType.AI_GENERATED.value,
                    "source_speaker": "Lee McMahon",
                    "source_timestamp": 125.0,
                    "source_context": "I'll send an updated pilot feedback recap next Tuesday.",
                },
                {
                    "title": "Verify onboarding checklist links in Settings view",
                    "description": "Manual follow-up to double-check workspace navigation links.",
                    "assignee": "Alex Rivera",
                    "due_date": today - timedelta(days=1),
                    "priority": ActionItemPriority.LOW.value,
                    "status": ActionItemStatus.COMPLETED.value,
                    "source_type": ActionItemSourceType.MANUAL.value,
                    "source_speaker": None,
                    "source_timestamp": None,
                    "source_context": None,
                },
            ],
        },
        {
            "title": "Frontend Design System & Accessibility Critique",
            "description": "UI review of the split-pane meeting detail workspace, keyboard focus states, and responsive player layout.",
            "meeting_date": now - timedelta(days=6),
            "duration": 120,
            "participants": ["Alex Rivera", "Priya Nair", "Marcus Chen"],
            "segments": [
                {
                    "speaker_label": "Marcus Chen",
                    "start_time": 0.0,
                    "end_time": 40.0,
                    "text": "The light-mode split-pane layout keeps the transcript sticky while browsing Intelligence sub-tabs. Let's make sure every timestamp chip supports keyboard focus rings.",
                },
                {
                    "speaker_label": "Alex Rivera",
                    "start_time": 40.0,
                    "end_time": 80.0,
                    "text": "Agreed. Also let's verify the bottom media player stays compact on mobile viewports without clipping volume controls.",
                },
                {
                    "speaker_label": "Priya Nair",
                    "start_time": 80.0,
                    "end_time": 120.0,
                    "text": "I tested mobile Safari and Chrome—no horizontal overflow. Let's freeze the color tokens at #6346FF primary and #EAECEF hairlines.",
                },
            ],
            "summary": {
                "overview": "Reviewed the split-pane meeting workspace UI, confirmed responsive mobile layout with zero overflow, and standardized keyboard focus rings and light-mode color tokens.",
                "detailed_summary": [
                    {
                        "heading": "Accessibility & Focus States",
                        "content": "Confirmed keyboard focus rings on interactive timestamp controls and tab navigation.",
                    },
                    {
                        "heading": "Design Tokens & Responsiveness",
                        "content": "Verified mobile Safari and Chrome rendering and locked light-mode tokens (#6346FF, #EAECEF).",
                    },
                ],
                "key_points": [
                    "Sticky transcript panel pairs cleanly with tabbed Intelligence views.",
                    "Mobile viewports verified with zero horizontal overflow.",
                ],
                "decisions": [
                    {
                        "description": "Standardize workspace tokens at #6346FF accent and #EAECEF borders.",
                        "context": "Maintains visual consistency across Dashboard, Tasks, and Meeting Detail.",
                        "speaker": "Priya Nair",
                    }
                ],
                "topics": ["Split-Pane Layout", "Accessibility", "Responsive Mobile UI"],
                "chapters": [
                    {
                        "title": "Split-Pane & Keyboard Navigation",
                        "summary": "Reviewed sticky transcript pairing and focus rings.",
                        "start_time": 0.0,
                    },
                    {
                        "title": "Responsive Verification & Tokens",
                        "summary": "Confirmed mobile layout and froze light-mode design tokens.",
                        "start_time": 80.0,
                    },
                ],
            },
            "intelligence": None,
            "action_items": [
                {
                    "title": "Audit keyboard focus rings across Intelligence sub-tabs",
                    "description": "Confirm Tab/Enter navigation works across Overview, Topics, Chapters, Moments, Questions, and Speakers.",
                    "assignee": "Marcus Chen",
                    "due_date": today + timedelta(days=5),
                    "priority": ActionItemPriority.MEDIUM.value,
                    "status": ActionItemStatus.COMPLETED.value,
                    "source_type": ActionItemSourceType.MANUAL.value,
                    "source_speaker": None,
                    "source_timestamp": None,
                    "source_context": None,
                }
            ],
        },
    ]


def seed_demo_data(
    db: Session,
    *,
    email: str = DEFAULT_DEMO_EMAIL,
    full_name: str = DEFAULT_DEMO_NAME,
    password: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Idempotently seed a demo user and realistic meetings with transcripts,
    summaries, Phase 7 intelligence, and action items.

    Safe to run multiple times: existing meetings with matching titles for the
    target user are skipped rather than duplicated.
    """
    normalized_email = email.strip().lower()
    resolved_password = (
        password
        or os.getenv(DEFAULT_DEMO_PASSWORD_ENV, "").strip()
        or "MeetBuddyDemo123"
    )

    user = db.query(User).filter(User.email == normalized_email).first()
    created_user = False
    if user is None:
        user = User(
            full_name=full_name.strip() or DEFAULT_DEMO_NAME,
            email=normalized_email,
            hashed_password=hash_password(resolved_password),
            is_active=True,
        )
        db.add(user)
        db.flush()
        created_user = True

    existing_titles = {
        row[0]
        for row in db.query(Meeting.title)
        .filter(Meeting.user_id == user.id)
        .all()
    }

    now = utc_now()
    sample_meetings = _build_sample_meetings(now)
    created_meetings = 0

    for spec in sample_meetings:
        if spec["title"] in existing_titles:
            continue

        meeting = Meeting(
            user_id=user.id,
            title=spec["title"],
            description=spec["description"],
            meeting_date=spec["meeting_date"],
            duration=spec["duration"],
            source_type=MeetingSourceType.DEMO.value,
            status=MeetingStatus.COMPLETED.value,
        )
        db.add(meeting)
        db.flush()

        for participant_name in spec["participants"]:
            db.add(
                MeetingParticipant(
                    meeting_id=meeting.id,
                    name=participant_name,
                )
            )

        seg_specs = spec["segments"]
        full_text = "\n".join(
            f"{seg['speaker_label']}: {seg['text']}" for seg in seg_specs
        )
        transcript = Transcript(
            meeting_id=meeting.id,
            user_id=user.id,
            provider="manual_paste",
            model_name="TXT",
            language="en",
            full_text=full_text,
            status=TranscriptionStatus.COMPLETED.value,
            has_speaker_labels=True,
            duration=float(spec["duration"]),
        )
        db.add(transcript)
        db.flush()

        segment_rows: List[TranscriptSegment] = []
        for idx, seg in enumerate(seg_specs):
            seg_row = TranscriptSegment(
                transcript_id=transcript.id,
                sequence_number=idx,
                speaker_label=seg["speaker_label"],
                text=seg["text"],
                start_time=seg["start_time"],
                end_time=seg["end_time"],
                confidence=0.98,
            )
            db.add(seg_row)
            segment_rows.append(seg_row)
        db.flush()

        sum_spec = spec["summary"]
        db.add(
            MeetingSummary(
                meeting_id=meeting.id,
                user_id=user.id,
                model_name="gemini-3.5-flash-lite",
                overview=sum_spec["overview"],
                detailed_summary=sum_spec["detailed_summary"],
                key_points=sum_spec["key_points"],
                decisions=sum_spec["decisions"],
                topics=sum_spec["topics"],
                chapters=sum_spec["chapters"],
            )
        )

        intel_spec = spec.get("intelligence")
        if intel_spec is not None:
            speaker_metrics, signals = compute_speaker_participation(
                segment_rows,
                transcript_duration=transcript.duration,
            )
            fingerprint = compute_transcript_fingerprint(
                full_text=transcript.full_text,
                segments=segment_rows,
            )
            ov = intel_spec["overview"]
            intel = MeetingIntelligence(
                meeting_id=meeting.id,
                user_id=user.id,
                model_name="gemini-3.5-flash-lite",
                transcript_fingerprint=fingerprint,
                has_speaker_labels=signals.has_speaker_labels,
                has_timestamps=signals.has_timestamps,
                timing_precision=signals.timing_precision,
                main_themes=ov["main_themes"],
                important_decisions=ov["important_decisions"],
                major_blockers=ov["major_blockers"],
                unresolved_questions=ov["unresolved_questions"],
                important_conclusions=ov["important_conclusions"],
                further_discussion_topics=ov["further_discussion_topics"],
                generated_at=now,
                created_at=now,
                updated_at=now,
            )
            db.add(intel)
            db.flush()

            for idx, topic in enumerate(intel_spec["topics"]):
                db.add(
                    MeetingTopic(
                        intelligence_id=intel.id,
                        meeting_id=meeting.id,
                        sequence_number=idx,
                        title=topic["title"],
                        description=topic["description"],
                        subtopics=topic["subtopics"],
                        speakers=topic["speakers"],
                        start_time=topic["start_time"],
                        end_time=topic["end_time"],
                        timestamps=topic["timestamps"],
                    )
                )

            for idx, chapter in enumerate(intel_spec["chapters"]):
                db.add(
                    MeetingChapterRecord(
                        intelligence_id=intel.id,
                        meeting_id=meeting.id,
                        sequence_number=idx,
                        title=chapter["title"],
                        description=chapter["description"],
                        start_time=chapter["start_time"],
                        end_time=chapter["end_time"],
                        related_topics=chapter["related_topics"],
                    )
                )

            for idx, moment in enumerate(intel_spec["key_moments"]):
                db.add(
                    MeetingKeyMoment(
                        intelligence_id=intel.id,
                        meeting_id=meeting.id,
                        sequence_number=idx,
                        title=moment["title"],
                        explanation=moment["explanation"],
                        category=moment["category"],
                        speaker=moment["speaker"],
                        timestamp=moment["timestamp"],
                        transcript_excerpt=moment["transcript_excerpt"],
                    )
                )

            for idx, question in enumerate(intel_spec["questions"]):
                db.add(
                    MeetingQuestion(
                        intelligence_id=intel.id,
                        meeting_id=meeting.id,
                        sequence_number=idx,
                        question_text=question["question_text"],
                        asked_by=question["asked_by"],
                        timestamp=question["timestamp"],
                        status=question["status"],
                        answer_text=question["answer_text"],
                        answered_by=question["answered_by"],
                    )
                )

            contrib_map = intel_spec["speaker_contributions"]
            for idx, metric in enumerate(speaker_metrics):
                topics_list, contribs_list = contrib_map.get(
                    metric.speaker_name, ([], [])
                )
                db.add(
                    MeetingSpeakerInsight(
                        intelligence_id=intel.id,
                        meeting_id=meeting.id,
                        sequence_number=idx,
                        speaker_name=metric.speaker_name,
                        segment_count=metric.segment_count,
                        speaking_duration_seconds=metric.speaking_duration_seconds,
                        speaking_percentage=metric.speaking_percentage,
                        duration_is_estimated=metric.duration_is_estimated,
                        main_topics=topics_list,
                        key_contributions=contribs_list,
                    )
                )

        for task in spec["action_items"]:
            assignee_user_id = (
                user.id
                if task["assignee"] and task["assignee"].lower() == user.full_name.lower()
                else None
            )
            db.add(
                ActionItem(
                    meeting_id=meeting.id,
                    user_id=user.id,
                    title=task["title"],
                    description=task["description"],
                    assignee=task["assignee"],
                    assignee_user_id=assignee_user_id,
                    due_date=task["due_date"],
                    priority=task["priority"],
                    status=task["status"],
                    source_type=task["source_type"],
                    source_speaker=task["source_speaker"],
                    source_timestamp=task["source_timestamp"],
                    source_context=task["source_context"],
                )
            )

        created_meetings += 1

    db.commit()
    return {
        "email": normalized_email,
        "user_id": user.id,
        "created_user": created_user,
        "created_meetings": created_meetings,
        "total_sample_meetings": len(sample_meetings),
    }


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(
        description="Seed MeetBuddy SQLite database with sample meetings, transcripts, summaries, intelligence, and action items."
    )
    parser.add_argument(
        "--email",
        default=DEFAULT_DEMO_EMAIL,
        help=f"Target user email (default: {DEFAULT_DEMO_EMAIL})",
    )
    parser.add_argument(
        "--name",
        default=DEFAULT_DEMO_NAME,
        help=f"Display name when creating a new user (default: {DEFAULT_DEMO_NAME})",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        summary = seed_demo_data(db, email=args.email, full_name=args.name)
    finally:
        db.close()

    logger.info(
        "MeetBuddy seed finished: email=%s created_user=%s created_meetings=%d",
        summary["email"],
        summary["created_user"],
        summary["created_meetings"],
    )
    print(
        f"Seeded {summary['created_meetings']} sample meeting(s) for {summary['email']} "
        f"(new user created: {summary['created_user']})."
    )
    if summary["created_user"]:
        print(
            f"Demo login -> email: {summary['email']} | password: "
            f"{os.getenv(DEFAULT_DEMO_PASSWORD_ENV, '').strip() or 'MeetBuddyDemo123'}"
        )


if __name__ == "__main__":
    main()
