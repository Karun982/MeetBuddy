"""
Unit tests for MeetBuddy Phase 7 (Topic & Conversation Intelligence) — Milestone C.

Covers:
1. Deterministic speaker metrics, timing precision classification, fingerprinting,
   and chronological transcript chunking (`speaker_metrics.py`).
2. Prompt builders & transcript line formatting (`conversation_prompts.py`).
3. Structured JSON validation, normalization, evidence enforcement, and grounding
   guards (`conversation_schemas.py` & `gemini_service.py`).
4. Single-pass and multi-chunk Gemini execution, retries, and error classification
   (`GeminiSummarizationService.analyze_conversation_with_chunking`).
"""

from dataclasses import dataclass
import json
from typing import Any, List, Optional

import pytest

from app.modules.intelligence.conversation_prompts import (
    CONVERSATION_CHUNK_SYSTEM_INSTRUCTION,
    CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION,
    CONVERSATION_MERGE_SYSTEM_INSTRUCTION,
    build_chunk_extraction_prompt,
    build_chunk_merge_prompt,
    build_conversation_intelligence_prompt,
    format_transcript_lines,
)
from app.modules.intelligence.conversation_schemas import (
    GeminiConversationIntelligenceOutput,
    enforce_transcript_grounding,
)
from app.modules.intelligence.gemini_service import (
    GeminiServiceError,
    GeminiSummarizationService,
    parse_and_validate_conversation_intelligence_payload,
)
from app.modules.intelligence.speaker_metrics import (
    MAX_ESTIMATED_SEGMENT_SECONDS,
    chunk_formatted_transcript,
    compute_speaker_participation,
    compute_transcript_fingerprint,
    inspect_transcript_signals,
)


@dataclass
class _Segment:
    text: str
    speaker_label: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class _FakeResponse:
    def __init__(self, *, text: Optional[str] = None, parsed: Any = None) -> None:
        self.text = text
        self.parsed = parsed


class _FakeModelsAPI:
    def __init__(self, scripted_outcomes: List[Any]) -> None:
        self._outcomes = list(scripted_outcomes)
        self.calls: List[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        if not self._outcomes:
            raise AssertionError("Unexpected extra Gemini call")
        next_outcome = self._outcomes.pop(0)
        if isinstance(next_outcome, Exception):
            raise next_outcome
        return next_outcome


class _FakeGenAIClient:
    def __init__(self, scripted_outcomes: List[Any]) -> None:
        self.models = _FakeModelsAPI(scripted_outcomes)


class _FakeAPIError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _sample_payload() -> dict[str, Any]:
    return {
        "topics": [
            {
                "title": "Frontend Architecture",
                "description": "Reviewed component reuse and responsive layout fixes.",
                "subtopics": ["Navigation bar", "Dropdown icons"],
                "speakers": ["John", "Sarah"],
                "start_time": 155.0,
                "end_time": 340.0,
                "timestamps": [155.0, 240.0],
            }
        ],
        "chapters": [
            {
                "title": "Technical Discussion",
                "description": "Deep dive on frontend and backend integration.",
                "start_time": 155.0,
                "end_time": 420.0,
                "related_topics": ["Frontend Architecture"],
            },
            {
                "title": "Introduction",
                "description": "Kickoff and agenda alignment.",
                "start_time": 0.0,
                "end_time": 155.0,
                "related_topics": [],
            },
        ],
        "key_moments": [
            {
                "title": "Approved SQLite migration path",
                "explanation": "Team agreed to add normalized Phase 7 tables via Alembic.",
                "category": "important_decision",
                "speaker": "Sarah",
                "timestamp": 210.0,
                "transcript_excerpt": "Let's keep all Phase 7 tables normalized in Alembic.",
            }
        ],
        "questions": [
            {
                "question_text": "Do we need a separate AI provider for topics?",
                "asked_by": "John",
                "timestamp": 180.0,
                "status": "answered",
                "answer_text": "No, we will reuse our existing Gemini 3.5 Flash-Lite setup.",
                "answered_by": "Sarah",
            },
            {
                "question_text": "When will staging credentials rotate?",
                "asked_by": "John",
                "timestamp": 300.0,
                "status": "answered",
                "answer_text": None,
                "answered_by": None,
            },
        ],
        "speaker_contributions": [
            {
                "speaker_name": "Sarah",
                "main_topics": ["Frontend Architecture"],
                "key_contributions": ["Proposed normalized SQLite tables via Alembic."],
            },
            {
                "speaker_name": "Hallucinated Speaker",
                "main_topics": ["Other"],
                "key_contributions": ["Should be filtered out by grounding guard."],
            },
        ],
        "overview": {
            "main_themes": [],
            "important_decisions": ["Use normalized Alembic tables for Phase 7."],
            "major_blockers": [],
            "unresolved_questions": [],
            "important_conclusions": ["Reuse Gemini 3.5 Flash-Lite for all extraction."],
            "further_discussion_topics": ["Staging credential rotation timeline"],
        },
    }


# -----------------------------------------------------------------------------
# 1. Deterministic Speaker Metrics, Fingerprinting, and Chunking
# -----------------------------------------------------------------------------


def test_speaker_participation_exact_durations() -> None:
    segments = [
        _Segment(text="Welcome everyone.", speaker_label="Sarah", start_time=0.0, end_time=30.0),
        _Segment(text="Let's review the roadmap.", speaker_label="John", start_time=30.0, end_time=90.0),
        _Segment(text="Agreed, starting with API.", speaker_label="Sarah", start_time=90.0, end_time=120.0),
    ]

    metrics, signals = compute_speaker_participation(segments)

    assert signals.has_speaker_labels is True
    assert signals.has_timestamps is True
    assert signals.timing_precision == "exact"
    assert signals.known_speakers == ("Sarah", "John")
    assert len(metrics) == 2

    by_name = {m.speaker_name: m for m in metrics}
    assert by_name["Sarah"].segment_count == 2
    assert by_name["Sarah"].speaking_duration_seconds == 60.0
    assert by_name["Sarah"].speaking_percentage == 50.0
    assert by_name["Sarah"].duration_is_estimated is False
    assert by_name["John"].segment_count == 1
    assert by_name["John"].speaking_duration_seconds == 60.0
    assert by_name["John"].speaking_percentage == 50.0
    assert by_name["John"].duration_is_estimated is False


def test_speaker_participation_estimated_durations_capped() -> None:
    segments = [
        _Segment(text="First point.", speaker_label="Alex", start_time=0.0, end_time=None),
        # Large 200-second gap should be capped at MAX_ESTIMATED_SEGMENT_SECONDS
        _Segment(text="Second point.", speaker_label="Maya", start_time=200.0, end_time=None),
    ]

    metrics, signals = compute_speaker_participation(segments, transcript_duration=230.0)

    assert signals.timing_precision == "estimated"
    by_name = {m.speaker_name: m for m in metrics}
    assert by_name["Alex"].speaking_duration_seconds == MAX_ESTIMATED_SEGMENT_SECONDS
    assert by_name["Alex"].duration_is_estimated is True
    assert by_name["Maya"].speaking_duration_seconds == 30.0
    assert by_name["Maya"].duration_is_estimated is True


def test_speaker_participation_missing_timestamps_never_claims_duration() -> None:
    segments = [
        _Segment(text="Opening note.", speaker_label="Alex"),
        _Segment(text="Follow-up note.", speaker_label="Alex"),
        _Segment(text="Closing note.", speaker_label="Maya"),
    ]

    metrics, signals = compute_speaker_participation(segments)

    assert signals.has_speaker_labels is True
    assert signals.has_timestamps is False
    assert signals.timing_precision == "unavailable"
    assert metrics[0].speaker_name == "Alex"
    assert metrics[0].segment_count == 2
    assert metrics[0].speaking_duration_seconds is None
    assert metrics[0].speaking_percentage is None
    assert metrics[0].duration_is_estimated is False


def test_speaker_participation_missing_speakers_returns_empty() -> None:
    segments = [
        _Segment(text="No speaker labels here.", start_time=0.0, end_time=12.0),
        _Segment(text="Still unlabeled.", start_time=12.0, end_time=25.0),
    ]

    metrics, signals = compute_speaker_participation(segments)

    assert signals.has_speaker_labels is False
    assert signals.known_speakers == ()
    assert metrics == []


def test_transcript_fingerprint_changes_when_transcript_changes() -> None:
    seg_a = [_Segment(text="Ship on Friday.", speaker_label="Sarah", start_time=5.0, end_time=10.0)]
    seg_b = [_Segment(text="Ship on Monday.", speaker_label="Sarah", start_time=5.0, end_time=10.0)]

    fp_1 = compute_transcript_fingerprint(full_text=None, segments=seg_a)
    fp_2 = compute_transcript_fingerprint(full_text=None, segments=seg_a)
    fp_3 = compute_transcript_fingerprint(full_text=None, segments=seg_b)

    assert fp_1 == fp_2
    assert fp_1 != fp_3


def test_chunk_formatted_transcript_preserves_order_and_all_lines() -> None:
    lines = [
        (f"[{i:02d}:00] Speaker A: Discussion segment number {i} " + ("detail " * 25), float(i * 60), float(i * 60 + 45))
        for i in range(25)
    ]

    chunks = chunk_formatted_transcript(
        formatted_lines=lines,
        max_chars=1200,
        overlap_lines=2,
    )

    assert len(chunks) > 1
    assert chunks[0].chunk_index == 0
    assert chunks[-1].chunk_index == len(chunks) - 1
    assert all(c.total_chunks == len(chunks) for c in chunks)
    # Chronological monotonicity
    for prev_chunk, next_chunk in zip(chunks, chunks[1:]):
        assert prev_chunk.start_time is not None and next_chunk.start_time is not None
        assert prev_chunk.start_time < next_chunk.start_time
    # Every segment appears in at least one chunk (no silent truncation)
    joined_all_chunks = "\n".join(c.text for c in chunks)
    for line, _, _ in lines:
        assert line.strip() in joined_all_chunks


# -----------------------------------------------------------------------------
# 2. Prompt Formatting & Payload Validation / Grounding
# -----------------------------------------------------------------------------


def test_format_transcript_lines_handles_unsegmented_full_text() -> None:
    long_text = " ".join([f"Sentence {i} discusses deployment readiness." for i in range(80)])
    lines = format_transcript_lines(
        full_text=long_text,
        segments=[],
        has_speaker_labels=False,
    )
    assert len(lines) >= 2
    assert all(start is None and end is None for _, start, end in lines)


def test_parse_and_validate_normalizes_categories_statuses_and_chapter_order() -> None:
    fenced = f"```json\n{json.dumps(_sample_payload())}\n```"
    parsed = parse_and_validate_conversation_intelligence_payload(fenced)

    assert isinstance(parsed, GeminiConversationIntelligenceOutput)
    # Chapters sorted chronologically (0.0 before 155.0)
    assert [ch.title for ch in parsed.chapters] == ["Introduction", "Technical Discussion"]
    # Category alias normalized
    assert parsed.key_moments[0].category == "decision"
    # Second question lacked answer_text -> downgraded from answered to unresolved
    assert parsed.questions[0].status == "answered"
    assert parsed.questions[1].status == "unresolved"
    assert parsed.questions[1].answer_text is None
    # Overview backfills unresolved_questions and main_themes automatically
    assert "When will staging credentials rotate?" in parsed.overview.unresolved_questions
    assert "Frontend Architecture" in parsed.overview.main_themes


@pytest.mark.parametrize(
    "bad_payload,expected_code",
    [
        ("   ", "GEMINI_EMPTY_RESPONSE"),
        ("{not valid json", "GEMINI_INVALID_JSON"),
        (["not", "a", "dict"], "GEMINI_INVALID_RESPONSE"),
        ({"topics": [{"title": "   "}]}, "GEMINI_SCHEMA_VALIDATION_FAILED"),
    ],
)
def test_parse_and_validate_rejects_malformed_payloads(
    bad_payload: Any, expected_code: str
) -> None:
    with pytest.raises(GeminiServiceError) as exc_info:
        parse_and_validate_conversation_intelligence_payload(bad_payload)
    assert exc_info.value.error_code == expected_code


def test_enforce_transcript_grounding_strips_invented_speakers_and_timestamps() -> None:
    parsed = parse_and_validate_conversation_intelligence_payload(_sample_payload())

    # Case A: Known speakers only -> removes Hallucinated Speaker, keeps real speakers
    grounded_with_speakers = enforce_transcript_grounding(
        parsed.model_copy(deep=True),
        has_speaker_labels=True,
        has_timestamps=True,
        known_speakers=["John", "Sarah"],
    )
    assert [c.speaker_name for c in grounded_with_speakers.speaker_contributions] == ["Sarah"]
    assert grounded_with_speakers.topics[0].speakers == ["John", "Sarah"]

    # Case B: No speaker labels & no timestamps -> clears all speakers and timestamps
    grounded_unlabeled = enforce_transcript_grounding(
        parsed.model_copy(deep=True),
        has_speaker_labels=False,
        has_timestamps=False,
        known_speakers=[],
    )
    assert grounded_unlabeled.topics[0].speakers == []
    assert grounded_unlabeled.topics[0].start_time is None
    assert grounded_unlabeled.topics[0].timestamps == []
    assert grounded_unlabeled.chapters[0].start_time is None
    assert grounded_unlabeled.key_moments[0].speaker is None
    assert grounded_unlabeled.key_moments[0].timestamp is None
    assert grounded_unlabeled.questions[0].asked_by is None
    assert grounded_unlabeled.questions[0].answered_by is None
    assert grounded_unlabeled.speaker_contributions == []


# -----------------------------------------------------------------------------
# 3. Gemini Service Single-Pass, Multi-Chunk, and Error Handling
# -----------------------------------------------------------------------------


def test_analyze_conversation_with_chunking_single_pass() -> None:
    fake_client = _FakeGenAIClient([_FakeResponse(text=json.dumps(_sample_payload()))])
    service = GeminiSummarizationService(
        api_key="test-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
        sleep_fn=lambda _: None,
    )

    lines = [
        ("[00:00] Sarah: Welcome to the architecture review.", 0.0, 20.0),
        ("[02:35] John: Let's discuss frontend architecture.", 155.0, 210.0),
    ]
    result = service.analyze_conversation_with_chunking(
        meeting_title="Product Development Discussion",
        meeting_description="Weekly sync",
        formatted_lines=lines,
        has_speaker_labels=True,
        has_timestamps=True,
        known_speakers=["Sarah", "John"],
    )

    assert len(fake_client.models.calls) == 1
    assert [c.speaker_name for c in result.speaker_contributions] == ["Sarah"]
    assert result.chapters[0].title == "Introduction"


def test_analyze_conversation_with_chunking_multi_chunk_and_merge() -> None:
    chunk_payload_1 = _sample_payload()
    chunk_payload_2 = _sample_payload()
    merged_payload = _sample_payload()
    merged_payload["overview"]["important_conclusions"] = ["Merged conclusion across chunks."]

    fake_client = _FakeGenAIClient(
        [
            _FakeResponse(text=json.dumps(chunk_payload_1)),
            _FakeResponse(text=json.dumps(chunk_payload_2)),
            _FakeResponse(text=json.dumps(merged_payload)),
        ]
    )
    service = GeminiSummarizationService(
        api_key="test-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
        sleep_fn=lambda _: None,
    )

    # Create enough text to trigger 2 chunks when max_chunk_chars=1000
    long_lines = [
        (f"[{i:02d}:00] Sarah: Detailed architecture segment {i} " + ("word " * 25), float(i * 60), float(i * 60 + 50))
        for i in range(8)
    ]

    result = service.analyze_conversation_with_chunking(
        meeting_title="Long Architecture Review",
        meeting_description=None,
        formatted_lines=long_lines,
        has_speaker_labels=True,
        has_timestamps=True,
        known_speakers=["Sarah", "John"],
        max_chunk_chars=1000,
        overlap_lines=1,
    )

    # 2 chunk calls + 1 merge call
    assert len(fake_client.models.calls) == 3
    assert "Part 1 of 2" in fake_client.models.calls[0]["contents"]
    assert "Part 2 of 2" in fake_client.models.calls[1]["contents"]
    assert "Total Chronological Chunks Combined: 2" in fake_client.models.calls[2]["contents"]
    assert result.overview.important_conclusions == ["Merged conclusion across chunks."]


def test_analyze_conversation_empty_transcript_raises_clean_error() -> None:
    fake_client = _FakeGenAIClient([])
    service = GeminiSummarizationService(
        api_key="test-key",
        client=fake_client,
        sleep_fn=lambda _: None,
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        service.analyze_conversation_with_chunking(
            meeting_title="Empty Meeting",
            meeting_description=None,
            formatted_lines=[],
            has_speaker_labels=False,
            has_timestamps=False,
            known_speakers=[],
        )

    assert exc_info.value.error_code == "EMPTY_TRANSCRIPT"
    assert exc_info.value.http_status == 400
    assert len(fake_client.models.calls) == 0


def test_analyze_conversation_retries_rate_limit_then_succeeds() -> None:
    sleeps: List[float] = []
    fake_client = _FakeGenAIClient(
        [
            _FakeAPIError("Quota exceeded", status_code=429),
            _FakeResponse(text=json.dumps(_sample_payload())),
        ]
    )
    service = GeminiSummarizationService(
        api_key="test-key",
        client=fake_client,
        max_retries=2,
        sleep_fn=sleeps.append,
    )

    result = service.analyze_conversation_with_chunking(
        meeting_title="Rate Limit Retry Test",
        meeting_description=None,
        formatted_lines=[("[00:10] Sarah: Testing retry.", 10.0, 20.0)],
        has_speaker_labels=True,
        has_timestamps=True,
        known_speakers=["Sarah"],
    )

    assert len(fake_client.models.calls) == 2
    assert sleeps == [1.0]
    assert len(result.topics) == 1


def test_analyze_conversation_auth_error_does_not_retry() -> None:
    fake_client = _FakeGenAIClient([_FakeAPIError("Invalid API key", status_code=401)])
    service = GeminiSummarizationService(
        api_key="test-key",
        client=fake_client,
        max_retries=2,
        sleep_fn=lambda _: None,
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        service.analyze_conversation_with_chunking(
            meeting_title="Auth Error Test",
            meeting_description=None,
            formatted_lines=[("[00:10] Sarah: Hello.", 10.0, 20.0)],
            has_speaker_labels=True,
            has_timestamps=True,
            known_speakers=["Sarah"],
        )

    assert exc_info.value.error_code == "GEMINI_AUTH_ERROR"
    assert exc_info.value.retryable is False
    assert len(fake_client.models.calls) == 1


def test_prompt_builders_include_grounding_metadata() -> None:
    single = build_conversation_intelligence_prompt(
        meeting_title="Sync",
        meeting_description="Q3 review",
        transcript_text="[00:05] Sarah: Hello",
        has_speaker_labels=True,
        has_timestamps=True,
        known_speakers=["Sarah"],
    )
    assert "Speaker labels ARE present (Sarah)" in single
    assert "Timestamps ARE present" in single

    chunk_prompt = build_chunk_extraction_prompt(
        meeting_title="Sync",
        meeting_description=None,
        chunk_text="Plain transcript line",
        chunk_index=0,
        total_chunks=3,
        chunk_start_time=None,
        chunk_end_time=None,
        has_speaker_labels=False,
        has_timestamps=False,
        known_speakers=[],
    )
    assert "Part 1 of 3" in chunk_prompt
    assert "Speaker labels are NOT present" in chunk_prompt
    assert "Timestamps are NOT present" in chunk_prompt

    merge_prompt = build_chunk_merge_prompt(
        meeting_title="Sync",
        meeting_description=None,
        chunk_results=[{"topics": []}],
        has_speaker_labels=False,
        has_timestamps=False,
        known_speakers=[],
    )
    assert "Total Chronological Chunks Combined: 1" in merge_prompt
    assert "MeetBuddy" in CONVERSATION_INTELLIGENCE_SYSTEM_INSTRUCTION
    assert "MeetBuddy" in CONVERSATION_CHUNK_SYSTEM_INSTRUCTION
    assert "MeetBuddy" in CONVERSATION_MERGE_SYSTEM_INSTRUCTION
