import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MeetingSummaryResponse } from "../../types/api";
import { MeetingTopicsChaptersPanel } from "./MeetingTopicsChaptersPanel";
import {
  findActiveChapterIndex,
  resolveTopicsAndChapters,
} from "./topicsChapters";

const BASE_SUMMARY: MeetingSummaryResponse = {
  id: "sum-1",
  meeting_id: "mtg-1",
  user_id: "usr-1",
  model_name: "gemini-3.5-flash-lite",
  overview: "Discussed launch readiness and customer feedback.",
  detailed_summary: [
    {
      heading: "Launch Readiness",
      content: "Engineering confirmed all P0 bugs are resolved.",
    },
    {
      heading: "Customer Feedback",
      content: "Beta testers praised transcript search speed.",
    },
  ],
  key_points: ["Zero P0 bugs remaining"],
  decisions: [],
  topics: ["Launch Readiness", "launch readiness", "Customer Feedback"],
  chapters: [
    {
      title: "Opening & Readiness",
      summary: "Confirmed zero open P0 defects.",
      start_time: 10,
    },
    {
      title: "Beta Feedback Review",
      summary: "Reviewed qualitative beta responses.",
      start_time: 95,
    },
  ],
  created_at: "2026-12-10T10:00:00Z",
  updated_at: "2026-12-10T10:05:00Z",
};

test("resolveTopicsAndChapters deduplicates topics and preserves explicit chapters", () => {
  const resolved = resolveTopicsAndChapters(BASE_SUMMARY);
  assert.deepEqual(resolved.topics, ["Launch Readiness", "Customer Feedback"]);
  assert.equal(resolved.chapters.length, 2);
  assert.equal(resolved.chapters[0].start_time, 10);
});

test("resolveTopicsAndChapters derives fallback topics and chapters from detailed_summary for legacy summaries", () => {
  const legacy: MeetingSummaryResponse = {
    ...BASE_SUMMARY,
    topics: [],
    chapters: [],
  };
  const resolved = resolveTopicsAndChapters(legacy);
  assert.deepEqual(resolved.topics, ["Launch Readiness", "Customer Feedback"]);
  assert.equal(resolved.chapters.length, 2);
  assert.equal(resolved.chapters[0].title, "Launch Readiness");
  assert.equal(resolved.chapters[0].start_time, null);
});

test("findActiveChapterIndex tracks active chapter by playback time and handles missing timestamps", () => {
  const chapters = BASE_SUMMARY.chapters ?? [];
  assert.equal(findActiveChapterIndex(chapters, 4), -1);
  assert.equal(findActiveChapterIndex(chapters, 10), 0);
  assert.equal(findActiveChapterIndex(chapters, 70), 0);
  assert.equal(findActiveChapterIndex(chapters, 95), 1);
  assert.equal(findActiveChapterIndex(chapters, 200), 1);

  assert.equal(
    findActiveChapterIndex(
      [{ title: "Untimed Chapter", summary: "No time", start_time: null }],
      45
    ),
    -1
  );
});

test("MeetingTopicsChaptersPanel renders topics, numbered chapters, and seekable timestamps", () => {
  const html = renderToStaticMarkup(
    React.createElement(MeetingTopicsChaptersPanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      summary: BASE_SUMMARY,
      isLoadingSummary: false,
      isGenerating: false,
      error: null,
      onGenerateSummary: async () => undefined,
      onRegenerateSummary: async () => undefined,
      playbackTime: 100,
      hasPlayableMedia: true,
      onSeekToTimestamp: () => undefined,
      onSelectTopic: () => undefined,
    })
  );

  assert.match(html, /Topics &amp; Chapters/);
  assert.match(html, /Launch Readiness/);
  assert.match(html, /Customer Feedback/);
  assert.match(html, /Opening &amp; Readiness/);
  assert.match(html, /Beta Feedback Review/);
  assert.match(html, /00:10/);
  assert.match(html, /01:35/);
});
