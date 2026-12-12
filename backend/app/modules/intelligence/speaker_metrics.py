"""
Deterministic speaker analytics, transcript fingerprinting, and long-transcript
chunking utilities for MeetBuddy Phase 7 (Topic & Conversation Intelligence).

Why this module is pure Python (zero LLM calls, zero DB imports):
- Speaking duration, segment counts, and speaking percentages MUST come from
  real transcript timestamps and speaker labels—never guessed by an LLM.
- Keeping this logic pure makes it easy to read, explain, and unit-test cleanly.
- Clearly distinguishes exact durations (both `start_time` and `end_time` present)
  from estimated durations (inferred from gaps between segment `start_time` values)
  and unavailable durations (transcripts without usable timestamps).
"""

from dataclasses import dataclass, field
import hashlib
from typing import Dict, List, Optional, Protocol, Sequence, Tuple


# Maximum duration (seconds) we will infer for a single segment when `end_time`
# is missing and we estimate from the gap to the next segment. Prevents long
# silences or pauses from inflating a speaker's estimated talk time.
MAX_ESTIMATED_SEGMENT_SECONDS = 60.0

# Default per-chunk character budget for long transcripts (~6,000 tokens per chunk,
# well within Gemini 3.5 Flash-Lite's context window while keeping JSON output rich).
DEFAULT_CHUNK_MAX_CHARS = 24000
DEFAULT_CHUNK_OVERLAP_LINES = 4


class SegmentLike(Protocol):
    """Minimal structural interface satisfied by ORM `TranscriptSegment` rows and test doubles."""

    text: str
    speaker_label: Optional[str]
    start_time: Optional[float]
    end_time: Optional[float]


@dataclass(frozen=True)
class TranscriptSignals:
    """Honest summary of what metadata signals actually exist in a meeting transcript."""

    has_speaker_labels: bool
    has_timestamps: bool
    timing_precision: str  # "exact" | "estimated" | "unavailable"
    known_speakers: Tuple[str, ...] = field(default_factory=tuple)
    total_duration_seconds: Optional[float] = None


@dataclass(frozen=True)
class SpeakerParticipationMetric:
    """Deterministic speaking statistics calculated strictly from transcript segments."""

    speaker_name: str
    segment_count: int
    speaking_duration_seconds: Optional[float]
    speaking_percentage: Optional[float]
    duration_is_estimated: bool


@dataclass(frozen=True)
class TranscriptChunk:
    """One chronological slice of a long transcript for chunk-and-merge Gemini analysis."""

    chunk_index: int
    total_chunks: int
    text: str
    start_time: Optional[float]
    end_time: Optional[float]


def compute_transcript_fingerprint(
    *,
    full_text: Optional[str],
    segments: Sequence[SegmentLike],
) -> str:
    """
    Compute a deterministic SHA-256 fingerprint of a transcript's spoken content,
    speaker labels, and timestamps.

    Used to detect whether a transcript has changed since Phase 7 intelligence was
    last generated so unchanged transcripts reuse stored intelligence instead of
    triggering unnecessary Gemini API calls.
    """
    hasher = hashlib.sha256()
    if segments:
        for seg in segments:
            text = (seg.text or "").strip()
            if not text:
                continue
            speaker = (seg.speaker_label or "").strip()
            start = "" if seg.start_time is None else f"{float(seg.start_time):.2f}"
            end = "" if seg.end_time is None else f"{float(seg.end_time):.2f}"
            hasher.update(f"{start}|{end}|{speaker}|{text}\n".encode("utf-8"))
    else:
        hasher.update((full_text or "").strip().encode("utf-8"))
    return hasher.hexdigest()


def _normalize_speaker_label(raw: Optional[str]) -> Optional[str]:
    """Return a clean speaker label or `None` if empty/whitespace."""
    if raw is None:
        return None
    cleaned = " ".join(str(raw).split()).strip()
    return cleaned or None


def _is_valid_non_negative(value: Optional[float]) -> bool:
    return value is not None and isinstance(value, (int, float)) and value >= 0.0


def inspect_transcript_signals(
    segments: Sequence[SegmentLike],
    *,
    transcript_duration: Optional[float] = None,
) -> TranscriptSignals:
    """
    Inspect transcript segments to determine whether real speaker labels and
    usable timestamps are present, and classify timing precision honestly.
    """
    non_empty = [seg for seg in segments if (seg.text or "").strip()]
    known_map: Dict[str, str] = {}
    segments_with_start = 0
    segments_with_exact_bounds = 0
    max_timestamp: Optional[float] = None

    for seg in non_empty:
        speaker = _normalize_speaker_label(seg.speaker_label)
        if speaker:
            key = speaker.lower()
            if key not in known_map:
                known_map[key] = speaker

        has_start = _is_valid_non_negative(seg.start_time)
        has_end = _is_valid_non_negative(seg.end_time)
        if has_start:
            segments_with_start += 1
            max_timestamp = (
                float(seg.start_time)
                if max_timestamp is None
                else max(max_timestamp, float(seg.start_time))
            )
        if has_end:
            max_timestamp = (
                float(seg.end_time)
                if max_timestamp is None
                else max(max_timestamp, float(seg.end_time))
            )
        if has_start and has_end and float(seg.end_time) > float(seg.start_time):
            segments_with_exact_bounds += 1

    has_speaker_labels = len(known_map) > 0
    has_timestamps = segments_with_start > 0

    if not non_empty or not has_timestamps:
        timing_precision = "unavailable"
    elif segments_with_exact_bounds == len(non_empty):
        timing_precision = "exact"
    elif segments_with_exact_bounds > 0 or segments_with_start >= 2:
        timing_precision = "estimated"
    elif segments_with_start == 1 and _is_valid_non_negative(transcript_duration):
        timing_precision = "estimated"
    else:
        timing_precision = "unavailable"

    total_duration: Optional[float] = None
    if _is_valid_non_negative(transcript_duration) and float(transcript_duration) > 0:
        total_duration = float(transcript_duration)
    elif max_timestamp is not None and max_timestamp > 0:
        total_duration = max_timestamp

    return TranscriptSignals(
        has_speaker_labels=has_speaker_labels,
        has_timestamps=has_timestamps,
        timing_precision=timing_precision,
        known_speakers=tuple(known_map.values()),
        total_duration_seconds=total_duration,
    )


def compute_speaker_participation(
    segments: Sequence[SegmentLike],
    *,
    transcript_duration: Optional[float] = None,
) -> Tuple[List[SpeakerParticipationMetric], TranscriptSignals]:
    """
    Calculate deterministic speaker participation insights strictly from real
    transcript segments.

    Rules enforced:
    - Never invents speaker identities. Returns `[]` when no speaker labels exist.
    - Counts exact `segment_count` per speaker.
    - Uses exact `end_time - start_time` when every labeled segment has both bounds.
    - Falls back to clearly-flagged estimated durations (`duration_is_estimated=True`)
      using gaps to the next timestamped segment when `end_time` is partially or
      fully absent.
    - Leaves `speaking_duration_seconds` and `speaking_percentage` as `None` when
      timestamps do not support reliable calculation.
    """
    non_empty = [seg for seg in segments if (seg.text or "").strip()]
    signals = inspect_transcript_signals(
        non_empty,
        transcript_duration=transcript_duration,
    )

    if not signals.has_speaker_labels:
        return [], signals

    display_names: Dict[str, str] = {}
    segment_counts: Dict[str, int] = {}
    durations: Dict[str, float] = {}
    has_any_duration: Dict[str, bool] = {}
    speaker_has_estimated: Dict[str, bool] = {}

    for index, seg in enumerate(non_empty):
        speaker = _normalize_speaker_label(seg.speaker_label)
        if not speaker:
            continue
        key = speaker.lower()
        if key not in display_names:
            display_names[key] = speaker
            segment_counts[key] = 0
            durations[key] = 0.0
            has_any_duration[key] = False
            speaker_has_estimated[key] = False

        segment_counts[key] += 1

        start = seg.start_time if _is_valid_non_negative(seg.start_time) else None
        end = seg.end_time if _is_valid_non_negative(seg.end_time) else None

        if start is not None and end is not None and end > start:
            durations[key] += float(end) - float(start)
            has_any_duration[key] = True
            continue

        if start is not None:
            # Estimate duration using the next available start_time (capped cleanly)
            next_start: Optional[float] = None
            for future_seg in non_empty[index + 1 :]:
                if _is_valid_non_negative(future_seg.start_time):
                    next_start = float(future_seg.start_time)
                    break

            estimated_span: Optional[float] = None
            if next_start is not None and next_start > float(start):
                estimated_span = min(
                    next_start - float(start),
                    MAX_ESTIMATED_SEGMENT_SECONDS,
                )
            elif (
                _is_valid_non_negative(transcript_duration)
                and float(transcript_duration) > float(start)
            ):
                estimated_span = min(
                    float(transcript_duration) - float(start),
                    MAX_ESTIMATED_SEGMENT_SECONDS,
                )

            if estimated_span is not None and estimated_span > 0:
                durations[key] += estimated_span
                has_any_duration[key] = True
                speaker_has_estimated[key] = True

    total_speaking_seconds = sum(
        durations[key] for key in display_names if has_any_duration[key]
    )
    can_compute_timing = total_speaking_seconds > 0.0 and signals.timing_precision != "unavailable"

    metrics: List[SpeakerParticipationMetric] = []
    for key, name in display_names.items():
        if can_compute_timing and has_any_duration[key]:
            rounded_duration = round(durations[key], 1)
            pct = round((durations[key] / total_speaking_seconds) * 100.0, 1)
            pct = max(0.0, min(100.0, pct))
            is_estimated = (
                speaker_has_estimated[key]
                or signals.timing_precision == "estimated"
            )
        else:
            rounded_duration = None
            pct = None
            is_estimated = False

        metrics.append(
            SpeakerParticipationMetric(
                speaker_name=name,
                segment_count=segment_counts[key],
                speaking_duration_seconds=rounded_duration,
                speaking_percentage=pct,
                duration_is_estimated=is_estimated,
            )
        )

    # Order speakers by highest speaking time (when available), then highest segment count
    metrics.sort(
        key=lambda item: (
            -(item.speaking_duration_seconds or -1.0),
            -item.segment_count,
            item.speaker_name.lower(),
        )
    )
    return metrics, signals


def chunk_formatted_transcript(
    *,
    formatted_lines: Sequence[Tuple[str, Optional[float], Optional[float]]],
    max_chars: int = DEFAULT_CHUNK_MAX_CHARS,
    overlap_lines: int = DEFAULT_CHUNK_OVERLAP_LINES,
) -> List[TranscriptChunk]:
    """
    Split a long transcript into chronological chunks along segment boundaries
    without silently dropping any content.

    Each input tuple is `(formatted_line, start_time, end_time)`.
    When the entire transcript fits within `max_chars`, returns a single chunk.
    """
    cleaned = [
        (line.strip(), start, end)
        for line, start, end in formatted_lines
        if line and line.strip()
    ]
    if not cleaned:
        return []

    effective_max = max(1000, int(max_chars))
    effective_overlap = max(0, int(overlap_lines))

    # Fast path: single chunk when transcript fits comfortably
    joined_all = "\n".join(item[0] for item in cleaned)
    if len(joined_all) <= effective_max:
        starts = [s for _, s, _ in cleaned if _is_valid_non_negative(s)]
        ends = [e for _, _, e in cleaned if _is_valid_non_negative(e)]
        return [
            TranscriptChunk(
                chunk_index=0,
                total_chunks=1,
                text=joined_all,
                start_time=min(starts) if starts else None,
                end_time=max(ends) if ends else (max(starts) if starts else None),
            )
        ]

    raw_slices: List[List[Tuple[str, Optional[float], Optional[float]]]] = []
    cursor = 0
    total_lines = len(cleaned)

    while cursor < total_lines:
        current_slice: List[Tuple[str, Optional[float], Optional[float]]] = []
        current_chars = 0
        idx = cursor

        while idx < total_lines:
            line_text = cleaned[idx][0]
            added_len = len(line_text) + (1 if current_slice else 0)
            if current_slice and (current_chars + added_len) > effective_max:
                break
            current_slice.append(cleaned[idx])
            current_chars += added_len
            idx += 1

        raw_slices.append(current_slice)

        if idx >= total_lines:
            break

        # Advance cursor while keeping a small overlap for topic/question continuity
        next_cursor = idx - min(effective_overlap, max(0, len(current_slice) - 1))
        cursor = max(cursor + 1, next_cursor)

    total_chunks = len(raw_slices)
    chunks: List[TranscriptChunk] = []
    for chunk_idx, slc in enumerate(raw_slices):
        starts = [s for _, s, _ in slc if _is_valid_non_negative(s)]
        ends = [e for _, _, e in slc if _is_valid_non_negative(e)]
        chunks.append(
            TranscriptChunk(
                chunk_index=chunk_idx,
                total_chunks=total_chunks,
                text="\n".join(item[0] for item in slc),
                start_time=min(starts) if starts else None,
                end_time=max(ends) if ends else (max(starts) if starts else None),
            )
        )

    return chunks
