"use client";

import {
  AlertCircle,
  BookOpen,
  Clock,
  FileText,
  Hash,
  Loader2,
  Play,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { MeetingSummaryResponse, TranscriptionStatus } from "../../types/api";
import { formatSegmentTimestamp } from "../transcription/formatters";
import {
  findActiveChapterIndex,
  resolveTopicsAndChapters,
} from "./topicsChapters";

export interface MeetingTopicsChaptersPanelProps {
  hasRecording: boolean;
  transcriptionStatus: TranscriptionStatus;
  hasCompletedTranscript: boolean;
  summary: MeetingSummaryResponse | null;
  isLoadingSummary: boolean;
  isGenerating: boolean;
  error: string | null;
  onGenerateSummary: () => Promise<void>;
  onRegenerateSummary: () => Promise<void>;
  /** Current playback time in seconds so the active chapter highlights during playback. */
  playbackTime?: number;
  /** True when playable audio/video media is loaded in the docked media player. */
  hasPlayableMedia?: boolean;
  /** Seek the media player & transcript to a chapter's start timestamp. */
  onSeekToTimestamp?: (seconds: number) => void;
  /** Jump into the transcript search box for a clicked discussion topic. */
  onSelectTopic?: (topic: string) => void;
}

/**
 * Clean light-mode Topics & Chapters panel inspired by Fireflies.ai's meeting
 * outline workspace:
 * - Interactive Key Discussion Topics (click any topic to search the transcript)
 * - Chronological Meeting Outline & Chapters with clickable timestamps that
 *   synchronize with the docked media player and transcript stream
 */
export function MeetingTopicsChaptersPanel({
  hasRecording,
  transcriptionStatus,
  hasCompletedTranscript,
  summary,
  isLoadingSummary,
  isGenerating,
  error,
  onGenerateSummary,
  onRegenerateSummary,
  playbackTime = 0,
  hasPlayableMedia = false,
  onSeekToTimestamp,
  onSelectTopic,
}: MeetingTopicsChaptersPanelProps) {
  const isTranscriptionRunning =
    transcriptionStatus === "pending" || transcriptionStatus === "processing";

  const { topics, chapters } = resolveTopicsAndChapters(summary);
  const activeChapterIdx =
    playbackTime > 0 ? findActiveChapterIndex(chapters, playbackTime) : -1;

  return (
    <section
      aria-labelledby="topics-chapters-section-heading"
      className="rounded-xl border border-[#EAECEF] bg-white"
    >
      {/* Header */}
      <div className="border-b border-[#F1F2F6] px-6 py-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <h2
              id="topics-chapters-section-heading"
              className="text-base font-semibold tracking-tight text-[#111827]"
            >
              Topics &amp; Chapters
            </h2>
            {summary ? (
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[#6B7280] tabular-nums">
                <span>
                  {topics.length} {topics.length === 1 ? "topic" : "topics"}
                </span>
                <span aria-hidden="true">·</span>
                <span>
                  {chapters.length}{" "}
                  {chapters.length === 1 ? "chapter" : "chapters"}
                </span>
              </div>
            ) : (
              <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                Key discussion themes and a chronological meeting outline generated
                from your transcript.
              </p>
            )}
          </div>

          {hasCompletedTranscript ? (
            <div className="shrink-0">
              {summary ? (
                <button
                  type="button"
                  disabled={isGenerating}
                  onClick={() => void onRegenerateSummary()}
                  className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Refreshing...</span>
                    </>
                  ) : (
                    <>
                      <RefreshCw className="h-3.5 w-3.5" />
                      <span>Refresh Outline</span>
                    </>
                  )}
                </button>
              ) : (
                <button
                  type="button"
                  disabled={isGenerating}
                  onClick={() => void onGenerateSummary()}
                  className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-[#6346FF] px-4 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Generating...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>Generate Summary &amp; Outline</span>
                    </>
                  )}
                </button>
              )}
            </div>
          ) : null}
        </div>

        {error ? (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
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
                : "Transcript required for topics and chapters"}
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              {isTranscriptionRunning
                ? "Once transcription finishes in the right pane, generate a summary to populate discussion topics and meeting chapters."
                : hasRecording
                  ? "Transcribe the recording in the right pane first, then generate the AI summary to view topics and chapters."
                  : "Paste or upload a transcript file in the right pane first to generate topics and chapters."}
            </p>
          </div>
        ) : isLoadingSummary && !summary ? (
          <div className="animate-pulse space-y-4 py-2">
            <div className="h-4 w-28 rounded bg-[#F1F2F6]" />
            <div className="h-10 rounded-lg bg-[#FAFAFC]" />
            <div className="h-20 rounded-lg bg-[#FAFAFC]" />
            <div className="h-20 rounded-lg bg-[#FAFAFC]" />
          </div>
        ) : isGenerating ? (
          <div className="flex items-start gap-3 rounded-lg border border-[#E6E1FF] bg-[#F8F7FF] p-4">
            <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#6346FF]" />
            <div>
              <p className="text-xs font-semibold text-[#111827]">
                Building key topics and meeting chapters...
              </p>
              <p className="mt-1 text-xs leading-relaxed text-[#4B5563]">
                Organizing the transcript into chronological outline chapters and
                key discussion themes.
              </p>
            </div>
          </div>
        ) : !summary ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-10 text-center">
            <BookOpen className="mx-auto h-6 w-6 text-[#6346FF]" />
            <h3 className="mt-3 text-sm font-semibold text-[#111827]">
              No topics or chapters yet
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              Click{" "}
              <strong className="font-medium text-[#111827]">
                Generate Summary &amp; Outline
              </strong>{" "}
              above to extract key discussion topics and a chronological chapter
              breakdown from your transcript.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-[#F1F2F6]">
            {/* Section 1: Key Discussion Topics */}
            <div className="pb-6">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="text-[13px] font-semibold text-[#111827]">
                  Key Discussion Topics
                </h3>
                {onSelectTopic && topics.length > 0 ? (
                  <span className="text-[11px] text-[#6B7280]">
                    Click a topic to highlight in transcript
                  </span>
                ) : null}
              </div>

              {topics.length > 0 ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  {topics.map((topic, index) =>
                    onSelectTopic ? (
                      <button
                        key={`${index}-${topic}`}
                        type="button"
                        onClick={() => onSelectTopic(topic)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3 py-1.5 text-xs font-medium text-[#1F2937] transition-colors hover:border-[#D4CCFF] hover:bg-[#F4F1FF] hover:text-[#6346FF] cursor-pointer"
                      >
                        <Hash className="h-3 w-3 text-[#6346FF]" />
                        <span>{topic}</span>
                      </button>
                    ) : (
                      <span
                        key={`${index}-${topic}`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3 py-1.5 text-xs font-medium text-[#1F2937]"
                      >
                        <Hash className="h-3 w-3 text-[#6346FF]" />
                        <span>{topic}</span>
                      </span>
                    )
                  )}
                </div>
              ) : (
                <p className="mt-2 text-xs text-[#6B7280]">
                  No key topics were identified for this meeting.
                </p>
              )}
            </div>

            {/* Section 2: Meeting Outline & Chapters */}
            <div className="pt-6">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="text-[13px] font-semibold text-[#111827]">
                  Meeting Outline &amp; Chapters
                </h3>
                <span className="text-xs text-[#6B7280] tabular-nums">
                  {chapters.length}{" "}
                  {chapters.length === 1 ? "chapter" : "chapters"}
                </span>
              </div>

              {chapters.length > 0 ? (
                <ol className="mt-4 divide-y divide-[#F3F4F6]">
                  {chapters.map((chapter, index) => {
                    const hasTimestamp =
                      chapter.start_time !== null &&
                      chapter.start_time !== undefined &&
                      Number.isFinite(chapter.start_time);
                    const isActive = index === activeChapterIdx;

                    return (
                      <li
                        key={`${index}-${chapter.title}`}
                        className={`py-4 first:pt-1 last:pb-0 transition-colors ${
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
                              <h4 className="text-sm font-semibold text-[#111827]">
                                {chapter.title}
                              </h4>
                              {chapter.summary ? (
                                <p className="mt-1 whitespace-pre-wrap text-[13.5px] leading-relaxed text-[#4B5563]">
                                  {chapter.summary}
                                </p>
                              ) : null}
                            </div>
                          </div>

                          {hasTimestamp ? (
                            <button
                              type="button"
                              onClick={() =>
                                onSeekToTimestamp?.(chapter.start_time as number)
                              }
                              title={
                                hasPlayableMedia
                                  ? `Jump player to ${formatSegmentTimestamp(chapter.start_time)}`
                                  : `Jump to ${formatSegmentTimestamp(chapter.start_time)} in transcript`
                              }
                              className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#E6E1FF] bg-[#F8F7FF] px-2 py-1 font-mono text-[11px] font-medium text-[#6346FF] tabular-nums transition-colors hover:bg-[#6346FF] hover:text-white cursor-pointer"
                            >
                              {hasPlayableMedia ? (
                                <Play className="h-2.5 w-2.5 fill-current" />
                              ) : (
                                <Clock className="h-2.5 w-2.5" />
                              )}
                              <span>
                                {formatSegmentTimestamp(chapter.start_time)}
                              </span>
                            </button>
                          ) : null}
                        </div>
                      </li>
                    );
                  })}
                </ol>
              ) : (
                <p className="mt-2.5 text-xs text-[#6B7280]">
                  No chapter outline was generated for this meeting. Click Refresh
                  Outline above to build chronological chapters.
                </p>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
