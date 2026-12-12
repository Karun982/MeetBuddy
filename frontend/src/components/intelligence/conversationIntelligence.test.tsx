import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MeetingIntelligenceResponse } from "../../types/api";
import { ConversationIntelligencePanel } from "./ConversationIntelligencePanel";
import {
  filterKeyMomentsByCategory,
  filterQuestionsByStatus,
  findActiveChapterRecordIndex,
  formatSpeakingDuration,
  formatTimestampRange,
  getKeyMomentCategoryMeta,
  getQuestionStatusMeta,
  getTimingPrecisionNote,
  summarizeQuestionCounts,
} from "./conversationIntelligenceHelpers";

const SAMPLE_INTELLIGENCE: MeetingIntelligenceResponse = {
  id: "intel-1",
  meeting_id: "mtg-1",
  user_id: "usr-1",
  model_name: "gemini-3.5-flash-lite",
  has_speaker_labels: true,
  has_timestamps: true,
  timing_precision: "exact",
  is_stale: false,
  reused_existing: false,
  overview: {
    main_themes: ["Frontend Architecture", "Backend Storage"],
    important_decisions: ["Keep SQLite with normalized Alembic migrations."],
    major_blockers: ["Staging credentials rotation date is unconfirmed."],
    unresolved_questions: ["When will staging credentials rotate?"],
    important_conclusions: ["Reuse Gemini 3.5 Flash-Lite for Phase 7."],
    further_discussion_topics: ["Staging rollout checklist"],
  },
  topics: [
    {
      id: "top-1",
      sequence_number: 0,
      title: "Frontend Development",
      description: "Discussion about frontend architecture and UI polish.",
      subtopics: ["Navigation bar", "Workspace tabs"],
      speakers: ["John", "Sarah"],
      start_time: 155,
      end_time: 310,
      timestamps: [155, 240],
    },
  ],
  chapters: [
    {
      id: "ch-1",
      sequence_number: 0,
      title: "Introduction",
      description: "Agenda alignment and kickoff.",
      start_time: 0,
      end_time: 150,
      related_topics: [],
    },
    {
      id: "ch-2",
      sequence_number: 1,
      title: "Technical Discussion",
      description: "Frontend and backend architecture alignment.",
      start_time: 150,
      end_time: 420,
      related_topics: ["Frontend Development"],
    },
  ],
  key_moments: [
    {
      id: "km-1",
      sequence_number: 0,
      title: "Confirmed SQLite Alembic strategy",
      explanation: "Team aligned on normalized Phase 7 tables in SQLite.",
      category: "decision",
      speaker: "Sarah",
      timestamp: 210,
      transcript_excerpt: "Let us keep Phase 7 tables normalized in Alembic.",
    },
    {
      id: "km-2",
      sequence_number: 1,
      title: "Credential rotation blocker",
      explanation: "DevOps has not confirmed the staging rotation window.",
      category: "blocker",
      speaker: "John",
      timestamp: 300,
      transcript_excerpt: "We still need a date for staging credential rotation.",
    },
  ],
  questions: [
    {
      id: "q-1",
      sequence_number: 0,
      question_text: "Should we add another AI provider?",
      asked_by: "John",
      timestamp: 180,
      status: "answered",
      answer_text: "No, reuse our existing Gemini 3.5 Flash-Lite integration.",
      answered_by: "Sarah",
    },
    {
      id: "q-2",
      sequence_number: 1,
      question_text: "When will staging credentials rotate?",
      asked_by: "John",
      timestamp: 305,
      status: "unresolved",
      answer_text: null,
      answered_by: null,
    },
  ],
  speaker_insights: [
    {
      id: "sp-1",
      sequence_number: 0,
      speaker_name: "Sarah",
      segment_count: 14,
      speaking_duration_seconds: 185,
      speaking_percentage: 61.7,
      duration_is_estimated: false,
      main_topics: ["Frontend Development", "Backend Storage"],
      key_contributions: ["Proposed normalized SQLite tables via Alembic."],
    },
    {
      id: "sp-2",
      sequence_number: 1,
      speaker_name: "John",
      segment_count: 9,
      speaking_duration_seconds: 115,
      speaking_percentage: 38.3,
      duration_is_estimated: false,
      main_topics: ["Frontend Development"],
      key_contributions: ["Flagged staging credential rotation blocker."],
    },
  ],
  generated_at: "2026-12-12T10:00:00Z",
  created_at: "2026-12-12T10:00:00Z",
  updated_at: "2026-12-12T10:00:00Z",
};

// -----------------------------------------------------------------------------
// 1. Pure Helper Tests
// -----------------------------------------------------------------------------

test("formatTimestampRange formats ranges, single timestamps, and missing bounds", () => {
  assert.equal(formatTimestampRange(0, 150), "00:00–02:30");
  assert.equal(formatTimestampRange(155, 155), "02:35");
  assert.equal(formatTimestampRange(155, null), "02:35");
  assert.equal(formatTimestampRange(null, null), null);
});

test("formatSpeakingDuration clearly distinguishes exact, estimated, and unavailable durations", () => {
  assert.equal(formatSpeakingDuration(185, false), "3m 5s");
  assert.equal(formatSpeakingDuration(185, true), "~3m 5s (estimated)");
  assert.equal(formatSpeakingDuration(45, false), "45s");
  assert.equal(formatSpeakingDuration(null, false), "Duration unavailable");
});

test("findActiveChapterRecordIndex matches playback position accurately", () => {
  assert.equal(findActiveChapterRecordIndex(SAMPLE_INTELLIGENCE.chapters, 30), 0);
  assert.equal(findActiveChapterRecordIndex(SAMPLE_INTELLIGENCE.chapters, 150), 1);
  assert.equal(findActiveChapterRecordIndex(SAMPLE_INTELLIGENCE.chapters, 390), 1);
  assert.equal(findActiveChapterRecordIndex([], 50), -1);
});

test("category, status, timing note, and filter helpers work deterministically", () => {
  assert.equal(getKeyMomentCategoryMeta("decision").label, "Decision");
  assert.equal(getKeyMomentCategoryMeta("blocker").label, "Blocker");
  assert.equal(getQuestionStatusMeta("partially_answered").label, "Partially Answered");
  assert.match(getTimingPrecisionNote("estimated"), /estimated/i);
  assert.match(getTimingPrecisionNote("unavailable"), /unavailable/i);

  const counts = summarizeQuestionCounts(SAMPLE_INTELLIGENCE.questions);
  assert.deepEqual(counts, {
    total: 2,
    answered: 1,
    partiallyAnswered: 0,
    unresolved: 1,
  });

  assert.equal(
    filterKeyMomentsByCategory(SAMPLE_INTELLIGENCE.key_moments, "blocker").length,
    1
  );
  assert.equal(
    filterQuestionsByStatus(SAMPLE_INTELLIGENCE.questions, "unresolved").length,
    1
  );
});

// -----------------------------------------------------------------------------
// 2. ConversationIntelligencePanel SSR Rendering Tests
// -----------------------------------------------------------------------------

test("ConversationIntelligencePanel renders transcript-required and ready states cleanly", () => {
  const noTxHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "none",
      hasCompletedTranscript: false,
      intelligence: null,
      isLoading: false,
      isGenerating: false,
      error: null,
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
    })
  );
  assert.match(noTxHtml, /Transcript required for conversation intelligence/);

  const readyHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      intelligence: null,
      isLoading: false,
      isGenerating: false,
      error: null,
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
    })
  );
  assert.match(readyHtml, /Generate Intelligence/);
  assert.match(readyHtml, /Ready to analyze this conversation/);
});

test("ConversationIntelligencePanel renders all 6 intelligence sub-tabs without inline styles", () => {
  const baseProps = {
    hasRecording: true,
    transcriptionStatus: "completed" as const,
    hasCompletedTranscript: true,
    intelligence: { ...SAMPLE_INTELLIGENCE, is_stale: true },
    isLoading: false,
    isGenerating: false,
    error: null,
    onGenerate: async () => undefined,
    onRegenerate: async () => undefined,
    playbackTime: 180,
    hasPlayableMedia: true,
    onSeekToTimestamp: () => undefined,
    onSearchTranscript: () => undefined,
  };

  // Overview (Feature F) + stale banner
  const overviewHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      ...baseProps,
      initialSubTab: "overview",
    })
  );
  assert.match(overviewHtml, /Main Discussion Themes/);
  assert.match(overviewHtml, /Keep SQLite with normalized Alembic migrations/);
  assert.match(overviewHtml, /The transcript has changed/);
  assert.doesNotMatch(overviewHtml, /style="/);

  // Topics (Feature A)
  const topicsHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      ...baseProps,
      initialSubTab: "topics",
    })
  );
  assert.match(topicsHtml, /Frontend Development/);
  assert.match(topicsHtml, /Navigation bar/);
  assert.match(topicsHtml, /John, Sarah/);
  assert.match(topicsHtml, /02:35/);

  // Chapters (Feature B)
  const chaptersHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      ...baseProps,
      initialSubTab: "chapters",
    })
  );
  assert.match(chaptersHtml, /Introduction/);
  assert.match(chaptersHtml, /00:00–02:30/);
  assert.match(chaptersHtml, /Technical Discussion/);
  assert.match(chaptersHtml, /02:30–07:00/);

  // Key Moments (Feature C)
  const momentsHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      ...baseProps,
      initialSubTab: "moments",
    })
  );
  assert.match(momentsHtml, /Confirmed SQLite Alembic strategy/);
  assert.match(momentsHtml, /Decision/);
  assert.match(momentsHtml, /Let us keep Phase 7 tables normalized in Alembic/);

  // Questions (Feature D)
  const questionsHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      ...baseProps,
      initialSubTab: "questions",
    })
  );
  assert.match(questionsHtml, /Should we add another AI provider\?/);
  assert.match(questionsHtml, /Answered by Sarah/);
  assert.match(questionsHtml, /When will staging credentials rotate\?/);
  assert.match(questionsHtml, /No resolution recorded in the transcript/);

  // Speakers (Feature E)
  const speakersHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      ...baseProps,
      initialSubTab: "speakers",
    })
  );
  assert.match(speakersHtml, /Sarah/);
  assert.match(speakersHtml, /14 segments/);
  assert.match(speakersHtml, /3m 5s/);
  assert.match(speakersHtml, /61\.7%/);
  assert.doesNotMatch(speakersHtml, /style="/);
});

test("ConversationIntelligencePanel honestly communicates missing speaker labels", () => {
  const unlabeledHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      intelligence: {
        ...SAMPLE_INTELLIGENCE,
        has_speaker_labels: false,
        speaker_insights: [],
      },
      isLoading: false,
      isGenerating: false,
      error: null,
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
      initialSubTab: "speakers",
    })
  );
  assert.match(unlabeledHtml, /Speaker labels unavailable/);
  assert.match(unlabeledHtml, /does not invent speaker identities/);
});

test("ConversationIntelligencePanel highlights chapter 0 at t=0 when playback is active and renders loading/generating/error states", () => {
  const activeZeroHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      intelligence: SAMPLE_INTELLIGENCE,
      isLoading: false,
      isGenerating: false,
      error: null,
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
      playbackTime: 0,
      isPlaybackActive: true,
      initialSubTab: "chapters",
    })
  );
  assert.match(activeZeroHtml, /bg-\[#F4F1FF\]\/70/);

  const idleZeroHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      intelligence: SAMPLE_INTELLIGENCE,
      isLoading: false,
      isGenerating: false,
      error: null,
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
      playbackTime: 0,
      isPlaybackActive: false,
      initialSubTab: "chapters",
    })
  );
  assert.doesNotMatch(idleZeroHtml, /bg-\[#F4F1FF\]\/70/);

  const loadingHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      intelligence: null,
      isLoading: true,
      isGenerating: false,
      error: null,
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
    })
  );
  assert.match(loadingHtml, /animate-pulse/);

  const generatingHtml = renderToStaticMarkup(
    React.createElement(ConversationIntelligencePanel, {
      hasRecording: true,
      transcriptionStatus: "completed",
      hasCompletedTranscript: true,
      intelligence: null,
      isLoading: false,
      isGenerating: true,
      error: "Previous error",
      onGenerate: async () => undefined,
      onRegenerate: async () => undefined,
    })
  );
  assert.match(generatingHtml, /Analyzing meeting transcript/);
  assert.match(generatingHtml, /role="alert"/);
  assert.match(generatingHtml, /Previous error/);
});
