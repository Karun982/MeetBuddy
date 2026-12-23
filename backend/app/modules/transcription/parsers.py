"""
Pure-Python transcript file and text parsers for MeetBuddy (TXT, VTT, JSON).

Supports:
- Plain text transcripts (with or without timestamps and speaker labels)
- WebVTT (`.vtt`) captions/transcripts (including `<v Speaker>` tags & `Speaker:` prefixes)
- Structured JSON transcripts (arrays or wrapper objects with speaker/timestamp aliases)

Every parser normalizes output into `ParsedTranscript` + ordered `ParsedTranscriptSegment`
records compatible with MeetBuddy's canonical `transcripts` and `transcript_segments`
tables, preserving speaker labels and timestamps wherever available.
"""

from dataclasses import dataclass
import json
import re
from pathlib import Path
from typing import Any, List, Optional


MAX_TRANSCRIPT_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_TRANSCRIPT_EXTENSIONS = {".txt", ".vtt", ".json"}

# Matches `[00:15]`, `[01:02:03]`, `(00:15)`, or `00:15 -` at start of a line
LEADING_TIMESTAMP_RE = re.compile(
    r"^(?:[\[(]\s*(\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?)\s*[\])]\s*(?:[-–—:]\s*)?"
    r"|(\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?)\s*[-–—]\s+)"
)

# Matches `Speaker Name [00:15]: text` or `Speaker Name (00:15): text`
SPEAKER_WITH_TIMESTAMP_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9 .,'_-]{0,48}?)\s*[\[(]\s*(\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?)\s*[\])]\s*:\s*(.+)$"
)

# Matches `Speaker Name: text` (avoids URLs like `https://` and overly long non-speaker prefixes)
SPEAKER_PREFIX_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9 .,'_-]{0,48}):\s+(?!//)(.+)$"
)

# Matches VTT cue timing line: `00:00:05.000 --> 00:00:12.500` or `00:05.000 --> 00:12.500`
VTT_CUE_TIMING_RE = re.compile(
    r"^\s*(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3})(?:\s+.*)?$"
)

# Matches WebVTT `<v Speaker Name>spoken text</v>` voice spans
VTT_VOICE_TAG_RE = re.compile(r"^\s*<v(?:\.[^>\s]+)*\s+([^>]+)>(.*?)(?:</v>)?\s*$", re.DOTALL)
HTML_TAG_RE = re.compile(r"<[^>]+>")


class TranscriptParseError(ValueError):
    """Raised when an uploaded or pasted transcript is empty, unsupported, or malformed."""

    def __init__(self, error_code: str, message: str) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message


@dataclass
class ParsedTranscriptSegment:
    text: str
    speaker_label: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    confidence: Optional[float] = None


@dataclass
class ParsedTranscript:
    full_text: str
    segments: List[ParsedTranscriptSegment]
    has_speaker_labels: bool
    duration: Optional[float]
    source_format: str


def parse_timestamp_to_seconds(value: Any) -> Optional[float]:
    """
    Parse a numeric second offset or formatted timestamp (`MM:SS`, `HH:MM:SS.mmm`)
    into non-negative float seconds.
    """
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        if value < 0:
            return None
        return float(value)

    if not isinstance(value, str):
        return None

    cleaned = value.strip().replace(",", ".")
    if not cleaned:
        return None

    # Direct numeric string (e.g. "42.5")
    try:
        numeric = float(cleaned)
        return numeric if numeric >= 0 else None
    except ValueError:
        pass

    parts = cleaned.split(":")
    if len(parts) not in {2, 3}:
        return None

    try:
        if len(parts) == 2:
            minutes = int(parts[0])
            seconds = float(parts[1])
            if minutes < 0 or seconds < 0:
                return None
            return minutes * 60.0 + seconds
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = float(parts[2])
        if hours < 0 or minutes < 0 or seconds < 0:
            return None
        return hours * 3600.0 + minutes * 60.0 + seconds
    except ValueError:
        return None


def _clean_speaker(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = " ".join(str(raw).split()).strip()
    if not cleaned:
        return None
    return cleaned[:64]


def _finalize_parsed_transcript(
    segments: List[ParsedTranscriptSegment],
    source_format: str,
) -> ParsedTranscript:
    normalized_segments: List[ParsedTranscriptSegment] = []
    for seg in segments:
        cleaned_text = " ".join(seg.text.split()).strip()
        if not cleaned_text:
            continue
        start_time = seg.start_time if (seg.start_time is not None and seg.start_time >= 0) else None
        end_time = seg.end_time if (seg.end_time is not None and seg.end_time >= 0) else None
        if start_time is not None and end_time is not None and end_time < start_time:
            end_time = None
        confidence = seg.confidence
        if confidence is not None and (confidence < 0.0 or confidence > 1.0):
            confidence = None

        normalized_segments.append(
            ParsedTranscriptSegment(
                text=cleaned_text,
                speaker_label=_clean_speaker(seg.speaker_label),
                start_time=start_time,
                end_time=end_time,
                confidence=confidence,
            )
        )

    if not normalized_segments:
        raise TranscriptParseError(
            "EMPTY_TRANSCRIPT",
            "Transcript contains no readable spoken text.",
        )

    has_speakers = any(seg.speaker_label is not None for seg in normalized_segments)

    max_time: Optional[float] = None
    for seg in normalized_segments:
        candidate = seg.end_time if seg.end_time is not None else seg.start_time
        if candidate is not None:
            max_time = candidate if max_time is None else max(max_time, candidate)

    full_text = "\n".join(
        f"{seg.speaker_label}: {seg.text}" if seg.speaker_label else seg.text
        for seg in normalized_segments
    )

    return ParsedTranscript(
        full_text=full_text,
        segments=normalized_segments,
        has_speaker_labels=has_speakers,
        duration=max_time,
        source_format=source_format,
    )


def parse_txt_transcript(raw_text: str) -> ParsedTranscript:
    """
    Parse a plain-text transcript supporting optional timestamps and speaker labels:
    - `[00:15] Alice: Let's start.`
    - `Alice [00:15]: Let's start.`
    - `[00:15] Let's start.`
    - `Alice: Let's start.`
    - Plain lines / paragraphs without speakers or timestamps
    """
    normalized_text = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in normalized_text.split("\n") if line.strip()]
    if not lines:
        raise TranscriptParseError(
            "EMPTY_TRANSCRIPT",
            "Transcript text is empty. Please provide non-empty transcript content.",
        )

    segments: List[ParsedTranscriptSegment] = []

    for line in lines:
        start_time: Optional[float] = None
        speaker_label: Optional[str] = None
        body = line

        # Pattern 1: `Speaker [00:15]: text`
        speaker_ts_match = SPEAKER_WITH_TIMESTAMP_RE.match(body)
        if speaker_ts_match:
            speaker_label = speaker_ts_match.group(1)
            start_time = parse_timestamp_to_seconds(speaker_ts_match.group(2))
            body = speaker_ts_match.group(3)
        else:
            # Pattern 2: `[00:15] ...` or `00:15 - ...`
            ts_match = LEADING_TIMESTAMP_RE.match(body)
            if ts_match:
                raw_ts = ts_match.group(1) or ts_match.group(2)
                start_time = parse_timestamp_to_seconds(raw_ts)
                body = body[ts_match.end() :].strip()

            # Pattern 3: `Speaker: text`
            speaker_match = SPEAKER_PREFIX_RE.match(body)
            if speaker_match:
                candidate_speaker = speaker_match.group(1).strip()
                # Avoid treating common non-speaker sentence prefixes as speakers
                if candidate_speaker.lower() not in {"note", "summary", "action", "todo", "http", "https"}:
                    speaker_label = candidate_speaker
                    body = speaker_match.group(2).strip()

        if body:
            segments.append(
                ParsedTranscriptSegment(
                    text=body,
                    speaker_label=speaker_label,
                    start_time=start_time,
                )
            )

    return _finalize_parsed_transcript(segments, source_format="txt")


def parse_vtt_transcript(raw_text: str) -> ParsedTranscript:
    """
    Parse a WebVTT (`.vtt`) transcript preserving cue timestamps and speaker labels
    from `<v Speaker Name>` tags or `Speaker: text` lines.
    """
    normalized_text = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized_text:
        raise TranscriptParseError(
            "EMPTY_TRANSCRIPT",
            "Uploaded VTT file is empty.",
        )

    if not normalized_text.upper().startswith("WEBVTT"):
        raise TranscriptParseError(
            "INVALID_VTT_FORMAT",
            "Invalid VTT file: missing required 'WEBVTT' header.",
        )

    blocks = re.split(r"\n{2,}", normalized_text)
    # Strip the `WEBVTT` header line from the first block instead of discarding
    # the entire first block (which loses cues when only one newline follows `WEBVTT`).
    first_block_lines = blocks[0].split("\n")
    if first_block_lines and first_block_lines[0].strip().upper().startswith("WEBVTT"):
        remaining = "\n".join(first_block_lines[1:]).strip()
        if remaining:
            blocks[0] = remaining
        else:
            blocks = blocks[1:]

    segments: List[ParsedTranscriptSegment] = []

    for block in blocks:
        block_lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not block_lines:
            continue

        # Skip WebVTT metadata blocks
        upper_first = block_lines[0].upper()
        if upper_first.startswith(("NOTE", "STYLE", "REGION")):
            continue

        # Support one or more cues in a block (even if blank lines between cues are missing)
        timing_indices = [
            idx for idx, line in enumerate(block_lines) if VTT_CUE_TIMING_RE.match(line)
        ]
        if not timing_indices:
            continue

        for pos, timing_idx in enumerate(timing_indices):
            timing_match = VTT_CUE_TIMING_RE.match(block_lines[timing_idx])
            assert timing_match is not None
            next_timing_idx = (
                timing_indices[pos + 1] if pos + 1 < len(timing_indices) else len(block_lines)
            )
            start_time = parse_timestamp_to_seconds(timing_match.group(1))
            end_time = parse_timestamp_to_seconds(timing_match.group(2))
            cue_text_lines = block_lines[timing_idx + 1 : next_timing_idx]
            if not cue_text_lines:
                continue

            raw_cue_text = " ".join(cue_text_lines).strip()
            speaker_label: Optional[str] = None

            voice_match = VTT_VOICE_TAG_RE.match(raw_cue_text)
            if voice_match:
                speaker_label = voice_match.group(1)
                raw_cue_text = voice_match.group(2)

            cleaned_text = HTML_TAG_RE.sub("", raw_cue_text).strip()
            if speaker_label is None:
                speaker_match = SPEAKER_PREFIX_RE.match(cleaned_text)
                if speaker_match:
                    speaker_label = speaker_match.group(1)
                    cleaned_text = speaker_match.group(2)

            if cleaned_text:
                segments.append(
                    ParsedTranscriptSegment(
                        text=cleaned_text,
                        speaker_label=speaker_label,
                        start_time=start_time,
                        end_time=end_time,
                    )
                )

    if not segments:
        raise TranscriptParseError(
            "INVALID_VTT_FORMAT",
            "No valid timed transcript cues were found in the VTT file.",
        )

    return _finalize_parsed_transcript(segments, source_format="vtt")


def _extract_json_segment(item: Any) -> Optional[ParsedTranscriptSegment]:
    if isinstance(item, str):
        cleaned = item.strip()
        return ParsedTranscriptSegment(text=cleaned) if cleaned else None

    if not isinstance(item, dict):
        return None

    raw_text = (
        item.get("text")
        or item.get("content")
        or item.get("utterance")
        or item.get("transcript")
    )
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None

    speaker = (
        item.get("speaker_label")
        or item.get("speaker")
        or item.get("speaker_name")
        or item.get("name")
    )
    start_raw = (
        item.get("start_time")
        if "start_time" in item
        else item.get("start")
        if "start" in item
        else item.get("timestamp")
    )
    end_raw = item.get("end_time") if "end_time" in item else item.get("end")

    confidence_raw = item.get("confidence")
    confidence: Optional[float] = None
    if isinstance(confidence_raw, (int, float)) and not isinstance(confidence_raw, bool):
        confidence = float(confidence_raw)

    return ParsedTranscriptSegment(
        text=raw_text.strip(),
        speaker_label=str(speaker) if speaker is not None else None,
        start_time=parse_timestamp_to_seconds(start_raw),
        end_time=parse_timestamp_to_seconds(end_raw),
        confidence=confidence,
    )


def parse_json_transcript(raw_text: str) -> ParsedTranscript:
    """
    Parse a structured JSON transcript supporting:
    - Top-level list of segment objects (`[{"speaker": ..., "start": ..., "text": ...}]`)
    - Object containing `segments` / `utterances` / `entries` / `items`
    - Object containing `transcript` / `full_text` / `text` string
    """
    stripped = raw_text.lstrip("\ufeff").strip()
    if not stripped:
        raise TranscriptParseError(
            "EMPTY_TRANSCRIPT",
            "Uploaded JSON transcript file is empty.",
        )

    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise TranscriptParseError(
            "INVALID_JSON_FORMAT",
            f"Invalid JSON transcript: {exc.msg}.",
        )

    raw_items: Optional[list] = None
    if isinstance(payload, list):
        raw_items = payload
    elif isinstance(payload, dict):
        for list_key in ("segments", "utterances", "entries", "items", "results", "cues", "messages"):
            if isinstance(payload.get(list_key), list):
                raw_items = payload[list_key]
                break

        if raw_items is None:
            for text_key in ("full_text", "transcript", "text"):
                val = payload.get(text_key)
                if isinstance(val, str) and val.strip():
                    parsed_from_text = parse_txt_transcript(val)
                    parsed_from_text.source_format = "json"
                    return parsed_from_text
    else:
        raise TranscriptParseError(
            "INVALID_JSON_FORMAT",
            "JSON transcript must be an object or an array of segments.",
        )

    if raw_items is None:
        raise TranscriptParseError(
            "INVALID_JSON_FORMAT",
            "JSON transcript must contain a 'segments' array or a non-empty 'text' field.",
        )

    segments: List[ParsedTranscriptSegment] = []
    for item in raw_items:
        seg = _extract_json_segment(item)
        if seg is not None:
            segments.append(seg)

    if not segments:
        raise TranscriptParseError(
            "EMPTY_TRANSCRIPT",
            "JSON transcript contains no valid segment entries with text.",
        )

    return _finalize_parsed_transcript(segments, source_format="json")


def parse_transcript_text(raw_text: str, format_hint: str = "txt") -> ParsedTranscript:
    """Parse pasted transcript text using the requested format (`txt`, `vtt`, or `json`)."""
    fmt = format_hint.strip().lower().lstrip(".")
    if fmt == "vtt":
        return parse_vtt_transcript(raw_text)
    if fmt == "json":
        return parse_json_transcript(raw_text)
    return parse_txt_transcript(raw_text)


def parse_transcript_upload(filename: Optional[str], content_bytes: bytes) -> ParsedTranscript:
    """
    Validate and parse an uploaded `.txt`, `.vtt`, or `.json` transcript file.
    """
    if not filename or not filename.strip():
        raise TranscriptParseError(
            "MISSING_FILENAME",
            "Uploaded transcript must include a filename.",
        )

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_TRANSCRIPT_EXTENSIONS:
        supported = ", ".join(sorted(ALLOWED_TRANSCRIPT_EXTENSIONS))
        raise TranscriptParseError(
            "UNSUPPORTED_TRANSCRIPT_FORMAT",
            f"Unsupported transcript format '{ext or 'unknown'}'. Supported formats: {supported}.",
        )

    if not content_bytes:
        raise TranscriptParseError(
            "EMPTY_FILE",
            "Uploaded transcript file is empty (0 bytes).",
        )

    if len(content_bytes) > MAX_TRANSCRIPT_FILE_BYTES:
        raise TranscriptParseError(
            "FILE_TOO_LARGE",
            "Transcript file exceeds the maximum allowed size of 10 MB.",
        )

    try:
        decoded = content_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise TranscriptParseError(
            "INVALID_FILE_ENCODING",
            "Transcript file must be valid UTF-8 text.",
        )

    return parse_transcript_text(decoded, format_hint=ext)
