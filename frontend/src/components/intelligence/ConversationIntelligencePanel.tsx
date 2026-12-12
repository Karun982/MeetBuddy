"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock,
  FileText,
  HelpCircle,
  Layers,
  Loader2,
  MessageSquare,
  Play,
  RefreshCw,
  Search,
  Sparkles,
  Users,
} from "lucide-react";
import {
  MeetingIntelligenceResponse,
  TranscriptionStatus,
} from "../../types/api";
import { formatSegmentTimestamp } from "../transcription/formatters";
import {
  clampPercentage,
  filterKeyMomentsByCategory,
  filterQuestionsByStatus,
  findActiveChapterRecordIndex,
  formatSpeakingDuration,
  formatTimestampRange,
  getKeyMomentCategoryMeta,
  getQuestionStatusMeta,
  getTimingPrecisionNote,
  IntelligenceSubTab,
  summarizeQuestionCounts,
} from "./conversationIntelligenceHelpers";

export interface ConversationIntelligencePanelProps {
  hasRecording: boolean;
  transcriptionStatus: TranscriptionStatus;
  hasCompletedTranscript: boolean;
  intelligence: MeetingIntelligenceResponse | null;
  isLoading: boolean;
  isGenerating: boolean;
  error: string | null;
  onGenerate: () => Promise<void>;
  onRegenerate: () => Promise<void>;
  /** Current playback time in seconds so the active chapter highlights during playback. */
  playbackTime?: number;
  /** True while media playback is active or after the user has sought to a cue (enables highlighting at 00:00). */
  isPlaybackActive?: boolean;
  /** True when playable audio/video media is loaded in the docked media player. */
  hasPlayableMedia?: boolean;
  /** Seek the docked media player and transcript to a numeric timestamp (seconds). */
  onSeekToTimestamp?: (seconds: number) => void;
  /** Jump into the transcript search box when timestamps are unavailable or searching a topic/excerpt. */
  onSearchTranscript?: (query: string) => void;
  /** Optional initial sub-tab for tests or deep linking. */
  initialSubTab?: IntelligenceSubTab;
}

const OVERVIEW_SECTIONS: Array<{
  key: keyof MeetingIntelligenceResponse["overview"];
  title: string;
  emptyText: string;
}> = [
  {
    key: "main_themes",
    title: "Main Discussion Themes",
    emptyText: "No main discussion themes extracted.",
  },
  {
    key: "important_decisions",
    title: "Important Decisions",
    emptyText: "No explicit decisions recorded in this transcript.",
  },
  {
    key: "major_blockers",
    title: "Major Problems & Blockers",
    emptyText: "No major problems or blockers were raised.",
  },
  {
    key: "unresolved_questions",
    title: "Unresolved Questions",
    emptyText: "No unresolved questions remain open.",
  },
  {
    key: "important_conclusions",
    title: "Important Conclusions",
    emptyText: "No significant conclusions recorded.",
  },
  {
    key: "further_discussion_topics",
    title: "Topics Requiring Further Discussion",
    emptyText: "No follow-up topics were explicitly deferred.",
  },
];

/**
 * Phase 7 Topic & Conversation Intelligence Workspace Panel.
 *
 * Presents all six conversation intelligence features in a clean, light-mode
 * MeetBuddy surface without nested card clutter or static pill badges:
 * - Overview (Feature F)
 * - Topics (Feature A)
 * - Chapters & Timeline (Feature B)
 * - Key Moments (Feature C)
 * - Questions & Resolutions (Feature D)
 * - Speaker Contributions (Feature E)
 */
export function ConversationIntelligencePanel({
  hasRecording,
  transcriptionStatus,
  hasCompletedTranscript,
  intelligence,
  isLoading,
  isGenerating,
  error,
  onGenerate,
  onRegenerate,
  playbackTime = 0,
  isPlaybackActive = false,
  hasPlayableMedia = false,
  onSeekToTimestamp,
  onSearchTranscript,
  initialSubTab = "overview",
}: ConversationIntelligencePanelProps) {
  const [activeSubTab, setActiveSubTab] =
    useState<IntelligenceSubTab>(initialSubTab);
  const [momentCategoryFilter, setMomentCategoryFilter] =
    useState<string>("all");
  const [questionStatusFilter, setQuestionStatusFilter] =
    useState<string>("all");

  // Reset filters whenever intelligence is regenerated or switched to another meeting
  useEffect(() => {
    setMomentCategoryFilter("all");
    setQuestionStatusFilter("all");
  }, [intelligence?.id, intelligence?.updated_at]);

  useEffect(() => {
    setActiveSubTab(initialSubTab);
  }, [intelligence?.meeting_id, initialSubTab]);

  const isTranscriptionRunning =
    transcriptionStatus === "pending" || transcriptionStatus === "processing";

  const activeChapterIndex = useMemo(() => {
    if (!intelligence || (!isPlaybackActive && playbackTime <= 0)) return -1;
    return findActiveChapterRecordIndex(intelligence.chapters, playbackTime);
  }, [intelligence, isPlaybackActive, playbackTime]);

  const questionCounts = useMemo(
    () => summarizeQuestionCounts(intelligence?.questions ?? []),
    [intelligence?.questions]
  );

  const availableMomentCategories = useMemo(() => {
    if (!intelligence) return [];
    const unique = new Set<string>();
    for (const moment of intelligence.key_moments) {
      if (moment.category) {
        unique.add(moment.category);
      }
    }
    return Array.from(unique);
  }, [intelligence]);

  const filteredMoments = useMemo(
    () =>
      filterKeyMomentsByCategory(
        intelligence?.key_moments ?? [],
        momentCategoryFilter
      ),
    [intelligence?.key_moments, momentCategoryFilter]
  );

  const filteredQuestions = useMemo(
    () =>
      filterQuestionsByStatus(
        intelligence?.questions ?? [],
        questionStatusFilter
      ),
    [intelligence?.questions, questionStatusFilter]
  );

  const subTabs: Array<{
    id: IntelligenceSubTab;
    label: string;
    count?: number;
  }> = intelligence
    ? [
        { id: "overview", label: "Overview" },
        { id: "topics", label: "Topics", count: intelligence.topics.length },
        {
          id: "chapters",
          label: "Chapters",
          count: intelligence.chapters.length,
        },
        {
          id: "moments",
          label: "Key Moments",
          count: intelligence.key_moments.length,
        },
        {
          id: "questions",
          label: "Questions",
          count: intelligence.questions.length,
        },
        {
          id: "speakers",
          label: "Speakers",
          count: intelligence.speaker_insights.length,
        },
      ]
    : [];

  const renderTimestampAction = (
    seconds: number | null | undefined,
    fallbackQuery?: string | null,
    labelOverride?: string | null
  ) => {
    const hasTime =
      seconds !== null &&
      seconds !== undefined &&
      Number.isFinite(seconds) &&
      seconds >= 0;

    if (hasTime && onSeekToTimestamp) {
      const displayLabel = labelOverride || formatSegmentTimestamp(seconds);
      return (
        <button
          type="button"
          onClick={() => onSeekToTimestamp(seconds)}
          title={
            hasPlayableMedia
              ? `Jump player and transcript to ${displayLabel}`
              : `Jump to ${displayLabel} in transcript`
          }
          className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#E6E1FF] bg-[#F8F7FF] px-2 py-1 font-mono text-[11px] font-medium text-[#6346FF] tabular-nums transition-colors hover:bg-[#6346FF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6346FF] whitespace-nowrap cursor-pointer"
        >
          {hasPlayableMedia ? (
            <Play className="h-2.5 w-2.5 fill-current" />
          ) : (
            <Clock className="h-2.5 w-2.5" />
          )}
          <span>{displayLabel}</span>
        </button>
      );
    }

    if (fallbackQuery && onSearchTranscript) {
      return (
        <button
          type="button"
          onClick={() => onSearchTranscript(fallbackQuery)}
          title="Locate in transcript"
          className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#EAECEF] bg-[#FAFAFC] px-2 py-1 text-[11px] font-medium text-[#4B5563] transition-colors hover:border-[#D4CCFF] hover:bg-[#F4F1FF] hover:text-[#6346FF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6346FF] whitespace-nowrap cursor-pointer"
        >
          <Search className="h-2.5 w-2.5" />
          <span>Find in transcript</span>
        </button>
      );
    }

    return null;
  };

  return (
    <section
      aria-labelledby="conversation-intelligence-heading"
      className="rounded-xl border border-[#EAECEF] bg-white"
    >
      {/* Header */}
      <div className="border-b border-[#F1F2F6] px-6 py-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <h2
              id="conversation-intelligence-heading"
              className="text-base font-semibold tracking-tight text-[#111827]"
            >
              Conversation Intelligence
            </h2>
            {intelligence ? (
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[#6B7280] tabular-nums">
                <span>
                  {intelligence.topics.length}{" "}
                  {intelligence.topics.length === 1 ? "topic" : "topics"}
                </span>
                <span aria-hidden="true">·</span>
                <span>
                  {intelligence.chapters.length}{" "}
                  {intelligence.chapters.length === 1 ? "chapter" : "chapters"}
                </span>
                <span aria-hidden="true">·</span>
                <span>
                  {intelligence.key_moments.length}{" "}
                  {intelligence.key_moments.length === 1
                    ? "key moment"
                    : "key moments"}
                </span>
                <span aria-hidden="true">·</span>
                <span>
                  {intelligence.questions.length}{" "}
                  {intelligence.questions.length === 1
                    ? "question"
                    : "questions"}
                </span>
                {intelligence.has_speaker_labels ? (
                  <>
                    <span aria-hidden="true">·</span>
                    <span>
                      {intelligence.speaker_insights.length}{" "}
                      {intelligence.speaker_insights.length === 1
                        ? "speaker"
                        : "speakers"}
                    </span>
                  </>
                ) : null}
              </div>
            ) : (
              <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                Automatic topics, chronological chapters, key moments, question
                tracking, and speaker contribution insights grounded in your
                transcript.
              </p>
            )}
          </div>

          {hasCompletedTranscript ? (
            <div className="shrink-0">
              {intelligence ? (
                <button
                  type="button"
                  disabled={isGenerating}
                  onClick={() => void onRegenerate()}
                  className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6346FF] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Refreshing...</span>
                    </>
                  ) : (
                    <>
                      <RefreshCw className="h-3.5 w-3.5" />
                      <span>Regenerate</span>
                    </>
                  )}
                </button>
              ) : (
                <button
                  type="button"
                  disabled={isGenerating}
                  onClick={() => void onGenerate()}
                  className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-[#6346FF] px-4 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6346FF] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Analyzing...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>Generate Intelligence</span>
                    </>
                  )}
                </button>
              )}
            </div>
          ) : null}
        </div>

        {/* Stale Transcript Notice */}
        {intelligence?.is_stale && !isGenerating ? (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-xs text-[#92400E]">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 text-[#B45309]" />
              <span>
                The transcript has changed since this intelligence was
                generated.
              </span>
            </div>
            <button
              type="button"
              onClick={() => void onRegenerate()}
              className="font-medium text-[#92400E] underline underline-offset-2 hover:text-[#78350F] whitespace-nowrap cursor-pointer"
            >
              Refresh now
            </button>
          </div>
        ) : null}

        {/* Error Alert */}
        {error ? (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        ) : null}

        {/* Sub-navigation bar when intelligence exists */}
        {intelligence && !isGenerating ? (
          <div
            role="tablist"
            aria-label="Conversation intelligence sections"
            className="mt-4 flex items-center gap-1 overflow-x-auto rounded-lg bg-[#F5F6F8] p-1"
          >
            {subTabs.map((tab) => {
              const isSelected = activeSubTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setActiveSubTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6346FF] cursor-pointer ${
                    isSelected
                      ? "bg-white text-[#111827] shadow-xs"
                      : "text-[#4B5563] hover:text-[#111827]"
                  }`}
                >
                  <span>{tab.label}</span>
                  {typeof tab.count === "number" ? (
                    <span className="font-mono text-[11px] text-[#6B7280] tabular-nums">
                      {tab.count}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>
        ) : null}
      </div>

      {/* Body */}
      <div className="px-6 py-5">
        {!hasCompletedTranscript ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-10 text-center">
            <FileText className="mx-auto h-6 w-6 text-[#9CA3AF]" />
            <h3 className="mt-3 text-sm font-semibold text-[#111827]">
              {isTranscriptionRunning
                ? "Waiting for transcript to finish"
                : "Transcript required for conversation intelligence"}
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              {isTranscriptionRunning
                ? "Once transcription finishes in the right pane, generate conversation intelligence to unlock topics, chapters, key moments, questions, and speaker insights."
                : hasRecording
                  ? "Transcribe the recording in the right pane first, then generate conversation intelligence."
                  : "Paste or upload a transcript file in the right pane first to analyze topics, chapters, key moments, and questions."}
            </p>
          </div>
        ) : isLoading && !intelligence ? (
          <div className="animate-pulse space-y-4 py-2">
            <div className="h-4 w-40 rounded bg-[#F1F2F6]" />
            <div className="h-14 rounded-lg bg-[#FAFAFC]" />
            <div className="h-14 rounded-lg bg-[#FAFAFC]" />
            <div className="h-14 rounded-lg bg-[#FAFAFC]" />
          </div>
        ) : isGenerating ? (
          <div className="flex items-start gap-3 rounded-lg border border-[#E6E1FF] bg-[#F8F7FF] p-4">
            <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#6346FF]" />
            <div>
              <p className="text-xs font-semibold text-[#111827]">
                Analyzing meeting transcript...
              </p>
              <p className="mt-1 text-xs leading-relaxed text-[#4B5563]">
                Extracting topics, chronological chapters, key moments,
                questions &amp; resolutions, and speaker participation insights.
              </p>
            </div>
          </div>
        ) : !intelligence ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-10 text-center">
            <Layers className="mx-auto h-6 w-6 text-[#6346FF]" />
            <h3 className="mt-3 text-sm font-semibold text-[#111827]">
              Ready to analyze this conversation
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              Click{" "}
              <strong className="font-medium text-[#111827]">
                Generate Intelligence
              </strong>{" "}
              above to extract topics, chapters, key moments, open questions,
              and speaker contributions from this transcript.
            </p>
          </div>
        ) : (
          <div>
            {/* ----------------------------------------------------------------
                SUB-TAB 1: CONVERSATION OVERVIEW (Feature F)
            ---------------------------------------------------------------- */}
            {activeSubTab === "overview" ? (
              <div className="divide-y divide-[#F1F2F6]">
                {OVERVIEW_SECTIONS.map((section) => {
                  const items = intelligence.overview[section.key] ?? [];
                  return (
                    <div
                      key={section.key}
                      className="py-4 first:pt-0 last:pb-0"
                    >
                      <div className="flex items-baseline justify-between gap-2">
                        <h3 className="text-[13px] font-semibold text-[#111827]">
                          {section.title}
                        </h3>
                        <span className="font-mono text-[11px] text-[#6B7280] tabular-nums">
                          {items.length}
                        </span>
                      </div>
                      {items.length > 0 ? (
                        <ul className="mt-2.5 space-y-2 text-[13.5px] leading-relaxed text-[#374151]">
                          {items.map((item, idx) => (
                            <li
                              key={`${section.key}-${idx}`}
                              className="flex items-start gap-2.5"
                            >
                              <span
                                aria-hidden="true"
                                className="mt-2 h-1 w-1 shrink-0 rounded-full bg-[#9CA3AF]"
                              />
                              <span>{item}</span>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="mt-1.5 text-xs text-[#6B7280]">
                          {section.emptyText}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : null}

            {/* ----------------------------------------------------------------
                SUB-TAB 2: TOPICS (Feature A)
            ---------------------------------------------------------------- */}
            {activeSubTab === "topics" ? (
              intelligence.topics.length > 0 ? (
                <ol className="divide-y divide-[#F1F2F6]">
                  {intelligence.topics.map((topic, index) => {
                    const primaryTime =
                      topic.start_time ??
                      (topic.timestamps.length > 0
                        ? topic.timestamps[0]
                        : null);
                    const timeRangeLabel = formatTimestampRange(
                      topic.start_time,
                      topic.end_time
                    );

                    return (
                      <li
                        key={topic.id}
                        className="py-4 first:pt-0 last:pb-0"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex min-w-0 items-start gap-2.5">
                            <span className="mt-0.5 font-mono text-xs font-semibold text-[#6346FF] tabular-nums">
                              {String(index + 1).padStart(2, "0")}
                            </span>
                            <div className="min-w-0">
                              <h3 className="text-sm font-semibold text-[#111827]">
                                {topic.title}
                              </h3>
                              {topic.description ? (
                                <p className="mt-1 text-[13.5px] leading-relaxed text-[#4B5563]">
                                  {topic.description}
                                </p>
                              ) : null}

                              {/* Clean unboxed metadata row */}
                              <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#6B7280]">
                                {topic.speakers.length > 0 ? (
                                  <span>
                                    Speakers: {topic.speakers.join(", ")}
                                  </span>
                                ) : null}
                                {topic.speakers.length > 0 && timeRangeLabel ? (
                                  <span aria-hidden="true">·</span>
                                ) : null}
                                {timeRangeLabel ? (
                                  <span className="font-mono tabular-nums">
                                    {timeRangeLabel}
                                  </span>
                                ) : null}
                              </div>

                              {/* Subtopics (clickable to locate in transcript) */}
                              {topic.subtopics.length > 0 ? (
                                <div className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#4B5563]">
                                  <span className="font-medium text-[#6B7280]">
                                    Subtopics:
                                  </span>
                                  {topic.subtopics.map((sub, subIdx) => (
                                    <span
                                      key={`${topic.id}-sub-${subIdx}`}
                                      className="inline-flex items-center gap-2"
                                    >
                                      {subIdx > 0 ? (
                                        <span
                                          aria-hidden="true"
                                          className="text-[#9CA3AF]"
                                        >
                                          ·
                                        </span>
                                      ) : null}
                                      {onSearchTranscript ? (
                                        <button
                                          type="button"
                                          onClick={() =>
                                            onSearchTranscript(sub)
                                          }
                                          className="text-[#374151] underline decoration-[#D1D5DB] underline-offset-2 transition-colors hover:text-[#6346FF] hover:decoration-[#6346FF] cursor-pointer"
                                        >
                                          {sub}
                                        </button>
                                      ) : (
                                        <span>{sub}</span>
                                      )}
                                    </span>
                                  ))}
                                </div>
                              ) : null}

                              {/* Multiple clickable timestamps if topic recurs */}
                              {topic.timestamps.length > 1 &&
                              onSeekToTimestamp ? (
                                <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                                  <span className="text-[11px] text-[#6B7280]">
                                    Jump to mentions:
                                  </span>
                                  {topic.timestamps.map((ts, tsIdx) => (
                                    <button
                                      key={`${topic.id}-ts-${tsIdx}`}
                                      type="button"
                                      onClick={() => onSeekToTimestamp(ts)}
                                      className="font-mono text-[11px] font-medium text-[#6346FF] underline decoration-[#D4CCFF] underline-offset-2 hover:text-[#4F32E6] tabular-nums cursor-pointer"
                                    >
                                      {formatSegmentTimestamp(ts)}
                                    </button>
                                  ))}
                                </div>
                              ) : null}
                            </div>
                          </div>

                          {renderTimestampAction(
                            primaryTime,
                            topic.title,
                            primaryTime !== null
                              ? formatSegmentTimestamp(primaryTime)
                              : null
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ol>
              ) : (
                <div className="py-8 text-center">
                  <BookOpen className="mx-auto h-5 w-5 text-[#9CA3AF]" />
                  <p className="mt-2 text-xs text-[#6B7280]">
                    No distinct discussion topics were extracted from this
                    transcript.
                  </p>
                </div>
              )
            ) : null}

            {/* ----------------------------------------------------------------
                SUB-TAB 3: CHRONOLOGICAL CHAPTERS & TIMELINE (Feature B)
            ---------------------------------------------------------------- */}
            {activeSubTab === "chapters" ? (
              intelligence.chapters.length > 0 ? (
                <ol className="divide-y divide-[#F1F2F6]">
                  {intelligence.chapters.map((chapter, index) => {
                    const rangeLabel = formatTimestampRange(
                      chapter.start_time,
                      chapter.end_time
                    );
                    const isActive = index === activeChapterIndex;

                    return (
                      <li
                        key={chapter.id}
                        className={`py-4 first:pt-0 last:pb-0 transition-colors ${
                          isActive
                            ? "-mx-3 rounded-lg bg-[#F4F1FF]/70 px-3"
                            : ""
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex min-w-0 items-start gap-2.5">
                            <span className="mt-0.5 font-mono text-xs font-semibold text-[#6346FF] tabular-nums">
                              {String(index + 1).padStart(2, "0")}
                            </span>
                            <div className="min-w-0">
                              <h3 className="text-sm font-semibold text-[#111827]">
                                {chapter.title}
                              </h3>
                              {chapter.description ? (
                                <p className="mt-1 text-[13.5px] leading-relaxed text-[#4B5563]">
                                  {chapter.description}
                                </p>
                              ) : null}
                              {chapter.related_topics.length > 0 ? (
                                <p className="mt-2 text-xs text-[#6B7280]">
                                  <span className="font-medium text-[#4B5563]">
                                    Related topics:{" "}
                                  </span>
                                  {chapter.related_topics.join(" · ")}
                                </p>
                              ) : null}
                            </div>
                          </div>

                          {renderTimestampAction(
                            chapter.start_time,
                            chapter.title,
                            rangeLabel
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ol>
              ) : (
                <div className="py-8 text-center">
                  <Clock className="mx-auto h-5 w-5 text-[#9CA3AF]" />
                  <p className="mt-2 text-xs text-[#6B7280]">
                    No chronological chapters were generated for this meeting.
                  </p>
                </div>
              )
            ) : null}

            {/* ----------------------------------------------------------------
                SUB-TAB 4: KEY MOMENTS (Feature C)
            ---------------------------------------------------------------- */}
            {activeSubTab === "moments" ? (
              <div>
                {availableMomentCategories.length > 1 ? (
                  <div className="mb-4 flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setMomentCategoryFilter("all")}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                        momentCategoryFilter === "all"
                          ? "bg-[#111827] text-white"
                          : "bg-[#F5F6F8] text-[#4B5563] hover:text-[#111827]"
                      }`}
                    >
                      All ({intelligence.key_moments.length})
                    </button>
                    {availableMomentCategories.map((cat) => {
                      const meta = getKeyMomentCategoryMeta(cat);
                      const isSelected = momentCategoryFilter === cat;
                      return (
                        <button
                          key={cat}
                          type="button"
                          onClick={() => setMomentCategoryFilter(cat)}
                          className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                            isSelected
                              ? "bg-[#111827] text-white"
                              : "bg-[#F5F6F8] text-[#4B5563] hover:text-[#111827]"
                          }`}
                        >
                          {meta.label}
                        </button>
                      );
                    })}
                  </div>
                ) : null}

                {filteredMoments.length > 0 ? (
                  <ol className="divide-y divide-[#F1F2F6]">
                    {filteredMoments.map((moment) => {
                      const catMeta = getKeyMomentCategoryMeta(moment.category);
                      return (
                        <li
                          key={moment.id}
                          className="py-4 first:pt-0 last:pb-0"
                        >
                          <div className="flex items-start justify-between gap-3">
                            <div className="min-w-0 flex-1">
                              {/* Unboxed metadata kicker */}
                              <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
                                <span
                                  className={`font-medium ${catMeta.toneClass}`}
                                >
                                  {catMeta.label}
                                </span>
                                {moment.speaker ? (
                                  <>
                                    <span
                                      aria-hidden="true"
                                      className="text-[#9CA3AF]"
                                    >
                                      ·
                                    </span>
                                    <span className="text-[#4B5563]">
                                      {moment.speaker}
                                    </span>
                                  </>
                                ) : null}
                              </div>

                              <h3 className="mt-1 text-sm font-semibold text-[#111827]">
                                {moment.title}
                              </h3>
                              <p className="mt-1 text-[13.5px] leading-relaxed text-[#4B5563]">
                                {moment.explanation}
                              </p>

                              {moment.transcript_excerpt ? (
                                <blockquote className="mt-2.5 rounded-lg bg-[#FAFAFC] px-3.5 py-2.5 text-xs italic leading-relaxed text-[#4B5563]">
                                  &ldquo;{moment.transcript_excerpt}&rdquo;
                                </blockquote>
                              ) : null}
                            </div>

                            {renderTimestampAction(
                              moment.timestamp,
                              moment.transcript_excerpt || moment.title
                            )}
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                ) : (
                  <div className="py-8 text-center">
                    <MessageSquare className="mx-auto h-5 w-5 text-[#9CA3AF]" />
                    <p className="mt-2 text-xs text-[#6B7280]">
                      No key moments match this filter.
                    </p>
                  </div>
                )}
              </div>
            ) : null}

            {/* ----------------------------------------------------------------
                SUB-TAB 5: QUESTIONS & RESOLUTIONS (Feature D)
            ---------------------------------------------------------------- */}
            {activeSubTab === "questions" ? (
              <div>
                {intelligence.questions.length > 0 ? (
                  <div className="mb-4 flex flex-wrap items-center gap-1.5">
                    {[
                      {
                        id: "all",
                        label: `All (${questionCounts.total})`,
                      },
                      {
                        id: "answered",
                        label: `Answered (${questionCounts.answered})`,
                      },
                      {
                        id: "partially_answered",
                        label: `Partially Answered (${questionCounts.partiallyAnswered})`,
                      },
                      {
                        id: "unresolved",
                        label: `Unresolved (${questionCounts.unresolved})`,
                      },
                    ].map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => setQuestionStatusFilter(opt.id)}
                        className={`rounded-md px-2.5 py-1 text-xs font-medium tabular-nums transition-colors whitespace-nowrap cursor-pointer ${
                          questionStatusFilter === opt.id
                            ? "bg-[#111827] text-white"
                            : "bg-[#F5F6F8] text-[#4B5563] hover:text-[#111827]"
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                ) : null}

                {filteredQuestions.length > 0 ? (
                  <ol className="divide-y divide-[#F1F2F6]">
                    {filteredQuestions.map((question) => {
                      const statusMeta = getQuestionStatusMeta(question.status);
                      return (
                        <li
                          key={question.id}
                          className="py-4 first:pt-0 last:pb-0"
                        >
                          <div className="flex items-start justify-between gap-3">
                            <div className="min-w-0 flex-1">
                              {/* Status with icon + text (never color alone) */}
                              <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
                                <span
                                  className={`inline-flex items-center gap-1 font-medium ${statusMeta.toneClass}`}
                                >
                                  {question.status === "answered" ? (
                                    <CheckCircle2 className="h-3.5 w-3.5" />
                                  ) : (
                                    <HelpCircle className="h-3.5 w-3.5" />
                                  )}
                                  <span>{statusMeta.label}</span>
                                </span>
                                {question.asked_by ? (
                                  <>
                                    <span
                                      aria-hidden="true"
                                      className="text-[#9CA3AF]"
                                    >
                                      ·
                                    </span>
                                    <span className="text-[#4B5563]">
                                      Asked by {question.asked_by}
                                    </span>
                                  </>
                                ) : null}
                              </div>

                              <h3 className="mt-1.5 text-sm font-semibold text-[#111827]">
                                {question.question_text}
                              </h3>

                              {question.answer_text ? (
                                <div className="mt-2 rounded-lg bg-[#FAFAFC] px-3.5 py-2.5 text-[13px] leading-relaxed text-[#374151]">
                                  <p>{question.answer_text}</p>
                                  {question.answered_by ? (
                                    <p className="mt-1 text-xs text-[#6B7280]">
                                      Answered by {question.answered_by}
                                    </p>
                                  ) : null}
                                </div>
                              ) : (
                                <p className="mt-1.5 text-xs text-[#6B7280]">
                                  No resolution recorded in the transcript.
                                </p>
                              )}
                            </div>

                            {renderTimestampAction(
                              question.timestamp,
                              question.question_text
                            )}
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                ) : (
                  <div className="py-8 text-center">
                    <HelpCircle className="mx-auto h-5 w-5 text-[#9CA3AF]" />
                    <p className="mt-2 text-xs text-[#6B7280]">
                      {intelligence.questions.length === 0
                        ? "No important questions were identified in this transcript."
                        : "No questions match this status filter."}
                    </p>
                  </div>
                )}
              </div>
            ) : null}

            {/* ----------------------------------------------------------------
                SUB-TAB 6: SPEAKER CONTRIBUTIONS (Feature E)
            ---------------------------------------------------------------- */}
            {activeSubTab === "speakers" ? (
              !intelligence.has_speaker_labels ||
              intelligence.speaker_insights.length === 0 ? (
                <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-8 text-center">
                  <Users className="mx-auto h-6 w-6 text-[#9CA3AF]" />
                  <h3 className="mt-2.5 text-sm font-semibold text-[#111827]">
                    Speaker labels unavailable
                  </h3>
                  <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
                    This transcript does not contain speaker labels. MeetBuddy
                    does not invent speaker identities or attribute remarks
                    without diarized labels.
                  </p>
                </div>
              ) : (
                <div>
                  <p className="mb-4 text-xs leading-relaxed text-[#6B7280]">
                    {getTimingPrecisionNote(intelligence.timing_precision)}
                  </p>

                  <ol className="divide-y divide-[#F1F2F6]">
                    {intelligence.speaker_insights.map((speaker) => {
                      const pct = clampPercentage(speaker.speaking_percentage);
                      const hasPercentage =
                        speaker.speaking_percentage !== null &&
                        Number.isFinite(speaker.speaking_percentage);

                      return (
                        <li
                          key={speaker.id}
                          className="py-4 first:pt-0 last:pb-0"
                        >
                          <div className="flex flex-wrap items-baseline justify-between gap-2">
                            <h3 className="text-sm font-semibold text-[#111827]">
                              {speaker.speaker_name}
                            </h3>
                            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[#4B5563] tabular-nums">
                              <span>
                                {speaker.segment_count}{" "}
                                {speaker.segment_count === 1
                                  ? "segment"
                                  : "segments"}
                              </span>
                              <span aria-hidden="true" className="text-[#9CA3AF]">
                                ·
                              </span>
                              <span className="font-mono">
                                {formatSpeakingDuration(
                                  speaker.speaking_duration_seconds,
                                  speaker.duration_is_estimated
                                )}
                              </span>
                              {hasPercentage ? (
                                <>
                                  <span
                                    aria-hidden="true"
                                    className="text-[#9CA3AF]"
                                  >
                                    ·
                                  </span>
                                  <span className="font-mono font-medium text-[#111827]">
                                    {speaker.speaking_percentage?.toFixed(1)}%
                                  </span>
                                </>
                              ) : null}
                            </div>
                          </div>

                          {/* Clean proportional bar (SVG — zero inline style attributes) */}
                          {hasPercentage ? (
                            <div
                              className="mt-2"
                              aria-label={`${speaker.speaker_name} speaking share ${speaker.speaking_percentage?.toFixed(1)}%`}
                            >
                              <svg
                                viewBox="0 0 100 4"
                                preserveAspectRatio="none"
                                className="h-1.5 w-full overflow-hidden rounded-full"
                                aria-hidden="true"
                              >
                                <rect
                                  x="0"
                                  y="0"
                                  width="100"
                                  height="4"
                                  className="fill-[#F1F2F6]"
                                />
                                <rect
                                  x="0"
                                  y="0"
                                  width={pct}
                                  height="4"
                                  rx="2"
                                  className="fill-[#6346FF]"
                                />
                              </svg>
                            </div>
                          ) : null}

                          {speaker.main_topics.length > 0 ? (
                            <p className="mt-2.5 text-xs text-[#4B5563]">
                              <span className="font-medium text-[#6B7280]">
                                Main topics:{" "}
                              </span>
                              {speaker.main_topics.join(" · ")}
                            </p>
                          ) : null}

                          {speaker.key_contributions.length > 0 ? (
                            <ul className="mt-2 space-y-1.5 text-[13px] leading-relaxed text-[#374151]">
                              {speaker.key_contributions.map((contrib, idx) => (
                                <li
                                  key={`${speaker.id}-contrib-${idx}`}
                                  className="flex items-start gap-2.5"
                                >
                                  <span
                                    aria-hidden="true"
                                    className="mt-2 h-1 w-1 shrink-0 rounded-full bg-[#9CA3AF]"
                                  />
                                  <span>{contrib}</span>
                                </li>
                              ))}
                            </ul>
                          ) : null}
                        </li>
                      );
                    })}
                  </ol>
                </div>
              )
            ) : null}
          </div>
        )}
      </div>
    </section>
  );
}
