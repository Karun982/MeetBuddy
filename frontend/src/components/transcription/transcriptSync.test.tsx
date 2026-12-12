import assert from "node:assert/strict";
import test from "node:test";
import { TranscriptSegment } from "../../types/api";
import {
  findActiveSegmentIndex,
  findTranscriptMatches,
  formatPlaybackTime,
  splitTextWithHighlights,
  stepMatchIndex,
} from "./transcriptSync";

const SAMPLE_SEGMENTS: TranscriptSegment[] = [
  {
    id: "seg-1",
    sequence_number: 0,
    speaker_label: "Alice",
    text: "Welcome everyone to the roadmap review. Roadmap priorities are due Friday.",
    start_time: 0,
    end_time: 12.5,
    confidence: 0.96,
  },
  {
    id: "seg-2",
    sequence_number: 1,
    speaker_label: "Bob",
    text: "Thanks Alice. Let us align on the Q4 roadmap milestones next.",
    start_time: 15,
    end_time: 28,
    confidence: 0.94,
  },
  {
    id: "seg-3",
    sequence_number: 2,
    speaker_label: null,
    text: "Final wrap-up with open questions.",
    start_time: 30,
    end_time: null,
    confidence: null,
  },
];

test("findActiveSegmentIndex tracks playback time accurately and handles gaps & missing timestamps", () => {
  assert.equal(findActiveSegmentIndex(SAMPLE_SEGMENTS, 0), 0);
  assert.equal(findActiveSegmentIndex(SAMPLE_SEGMENTS, 6.2), 0);
  // Gap between seg-1 end (12.5) and seg-2 start (15) holds most recent segment smoothly
  assert.equal(findActiveSegmentIndex(SAMPLE_SEGMENTS, 13.5), 0);
  assert.equal(findActiveSegmentIndex(SAMPLE_SEGMENTS, 15.0), 1);
  assert.equal(findActiveSegmentIndex(SAMPLE_SEGMENTS, 27.9), 1);
  // Open-ended final cue without end_time
  assert.equal(findActiveSegmentIndex(SAMPLE_SEGMENTS, 42.0), 2);

  // Gracefully handles transcripts without any timestamps
  const untimestamped: TranscriptSegment[] = [
    {
      id: "u-1",
      sequence_number: 0,
      speaker_label: "Speaker A",
      text: "Hello world",
      start_time: null,
      end_time: null,
      confidence: null,
    },
  ];
  assert.equal(findActiveSegmentIndex(untimestamped, 10), -1);
});

test("findTranscriptMatches counts case-insensitive occurrences across segments", () => {
  const { matches, firstGlobalIndexBySegmentId } = findTranscriptMatches(
    SAMPLE_SEGMENTS,
    "ROADMAP"
  );
  assert.equal(matches.length, 3);
  assert.equal(matches[0].segmentId, "seg-1");
  assert.equal(matches[0].occurrenceInSegment, 0);
  assert.equal(matches[1].segmentId, "seg-1");
  assert.equal(matches[1].occurrenceInSegment, 1);
  assert.equal(matches[2].segmentId, "seg-2");
  assert.equal(firstGlobalIndexBySegmentId.get("seg-1"), 0);
  assert.equal(firstGlobalIndexBySegmentId.get("seg-2"), 2);

  const empty = findTranscriptMatches(SAMPLE_SEGMENTS, "   ");
  assert.equal(empty.matches.length, 0);
});

test("splitTextWithHighlights preserves original text casing and marks every occurrence", () => {
  const tokens = splitTextWithHighlights(
    "Roadmap check: update roadmap today.",
    "roadmap"
  );
  assert.deepEqual(tokens, [
    { text: "Roadmap", isMatch: true, occurrenceInSegment: 0 },
    { text: " check: update ", isMatch: false, occurrenceInSegment: -1 },
    { text: "roadmap", isMatch: true, occurrenceInSegment: 1 },
    { text: " today.", isMatch: false, occurrenceInSegment: -1 },
  ]);
});

test("stepMatchIndex wraps cleanly forward and backward", () => {
  assert.equal(stepMatchIndex(0, 3, "next"), 1);
  assert.equal(stepMatchIndex(2, 3, "next"), 0);
  assert.equal(stepMatchIndex(0, 3, "prev"), 2);
  assert.equal(stepMatchIndex(-1, 3, "next"), 0);
  assert.equal(stepMatchIndex(0, 0, "next"), -1);
});

test("formatPlaybackTime formats seconds cleanly into MM:SS and H:MM:SS", () => {
  assert.equal(formatPlaybackTime(0), "00:00");
  assert.equal(formatPlaybackTime(65.8), "01:05");
  assert.equal(formatPlaybackTime(3661), "1:01:01");
  assert.equal(formatPlaybackTime(null), "00:00");
  assert.equal(formatPlaybackTime(-5), "00:00");
});
