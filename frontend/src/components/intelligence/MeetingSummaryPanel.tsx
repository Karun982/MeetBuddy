"use client";

import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { MeetingSummaryResponse, TranscriptionStatus } from "../../types/api";
import { formatMeetingDate } from "../meetings/formatters";

export type SummarySectionFilter =
  | "all"
  | "overview"
  | "key_points"
  | "detailed"
  | "decisions";

export interface MeetingSummaryPanelProps {
  hasRecording: boolean;
  transcriptionStatus: TranscriptionStatus;
  hasCompletedTranscript: boolean;
  summary: MeetingSummaryResponse | null;
  isLoadingSummary: boolean;
  isGenerating: boolean;
  error: string | null;
  onGenerateSummary: () => Promise<void>;
  onRegenerateSummary: () => Promise<void>;
}

const SECTION_TABS: Array<{ id: SummarySectionFilter; label: string }> = [
  { id: "all", label: "All Notes" },
  { id: "overview", label: "Overview" },
  { id: "key_points", label: "Key Points" },
  { id: "detailed", label: "Detailed" },
  { id: "decisions", label: "Decisions" },
];

export interface MeetingSummaryPanelContentProps
  extends MeetingSummaryPanelProps {
  activeTab: SummarySectionFilter;
  onSelectTab: (tab: SummarySectionFilter) => void;
}

/**
 * Light-mode editorial AI Meeting Notes & Summary Panel (Phase 5).
 *
 * Uses clean hairline dividers and generous whitespace (zero nested card boxes,
 * zero pill clutter) with interactive section focus tabs and full support for
 * empty, loading, generating, regenerating, and error states.
 */
export function MeetingSummaryPanel(props: MeetingSummaryPanelProps) {
  const [activeTab, setActiveTab] = useState<SummarySectionFilter>("all");
  return (
    <MeetingSummaryPanelContent
      {...props}
      activeTab={activeTab}
      onSelectTab={setActiveTab}
    />
  );
}

export function MeetingSummaryPanelContent({
  hasRecording,
  transcriptionStatus,
  hasCompletedTranscript,
  summary,
  isLoadingSummary,
  isGenerating,
  error,
  onGenerateSummary,
  onRegenerateSummary,
  activeTab,
  onSelectTab,
}: MeetingSummaryPanelContentProps) {
  const isTranscriptionRunning =
    transcriptionStatus === "pending" || transcriptionStatus === "processing";

  const showSection = (section: Exclude<SummarySectionFilter, "all">) =>
    activeTab === "all" || activeTab === section;

  return (
    <section
      aria-labelledby="ai-summary-section-heading"
      className="rounded-xl border border-[#EAECEF] bg-white"
    >
      {/* Header Bar */}
      <div className="border-b border-[#F1F2F6] px-6 py-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <h2
              id="ai-summary-section-heading"
              className="text-base font-semibold tracking-tight text-[#111827]"
            >
              AI Meeting Summary
            </h2>
            {summary ? (
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[#6B7280] tabular-nums">
                {summary.model_name ? (
                  <>
                    <span className="font-medium text-[#4B5563]">
                      {summary.model_name}
                    </span>
                    <span aria-hidden="true">·</span>
                  </>
                ) : null}
                <span>Updated {formatMeetingDate(summary.updated_at)}</span>
                <span aria-hidden="true">·</span>
                <span>
                  {summary.key_points.length} key{" "}
                  {summary.key_points.length === 1 ? "point" : "points"}
                </span>
                <span aria-hidden="true">·</span>
                <span>
                  {summary.decisions.length}{" "}
                  {summary.decisions.length === 1 ? "decision" : "decisions"}
                </span>
              </div>
            ) : (
              <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                Structured overview, key points, detailed discussion notes, and
                decisions grounded strictly in your transcript.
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
                      <span>Regenerating...</span>
                    </>
                  ) : (
                    <>
                      <RefreshCw className="h-3.5 w-3.5" />
                      <span>Regenerate Summary</span>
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
                      <span>Generating Summary...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>Generate Summary</span>
                    </>
                  )}
                </button>
              )}
            </div>
          ) : null}
        </div>

        {/* Interactive Section Focus Tabs (shown when summary is available) */}
        {summary && !isGenerating ? (
          <div
            role="tablist"
            aria-label="Summary sections"
            className="mt-4 inline-flex max-w-full flex-wrap items-center gap-1 rounded-lg bg-[#F5F6F8] p-1"
          >
            {SECTION_TABS.map((tab) => {
              const isSelected = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => onSelectTab(tab.id)}
                  className={`rounded-md px-3 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                    isSelected
                      ? "bg-white text-[#111827] shadow-xs"
                      : "text-[#6B7280] hover:text-[#111827]"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        ) : null}

        {/* Error banner when generation/regeneration fails */}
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

      {/* Main Note Canvas */}
      <div className="px-6 py-5">
        {!hasCompletedTranscript ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-10 text-center">
            <FileText className="mx-auto h-6 w-6 text-[#9CA3AF]" />
            <h3 className="mt-3 text-sm font-semibold text-[#111827]">
              {isTranscriptionRunning
                ? "Waiting for transcript to finish"
                : "Transcript required before summarizing"}
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              {isTranscriptionRunning
                ? "Transcription is currently running in the transcript pane. Once it finishes, you can generate an AI summary in one click."
                : hasRecording
                  ? "Generate a transcript in the Transcript panel first, then click Generate Summary to create your structured meeting notes."
                  : "Paste or upload a transcript file in the Transcript panel, or upload a recording from the dashboard to enable AI summarization."}
            </p>
          </div>
        ) : isLoadingSummary && !summary ? (
          <div className="animate-pulse space-y-5 py-2">
            <div className="space-y-2">
              <div className="h-3.5 w-32 rounded bg-[#F1F2F6]" />
              <div className="h-16 rounded-lg bg-[#FAFAFC]" />
            </div>
            <div className="space-y-2">
              <div className="h-3.5 w-28 rounded bg-[#F1F2F6]" />
              <div className="h-24 rounded-lg bg-[#FAFAFC]" />
            </div>
          </div>
        ) : isGenerating ? (
          <div className="space-y-5 py-1">
            <div className="flex items-start gap-3 rounded-lg border border-[#E6E1FF] bg-[#F8F7FF] p-4">
              <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#6346FF]" />
              <div>
                <p className="text-xs font-semibold text-[#111827]">
                  {summary
                    ? "Regenerating meeting summary..."
                    : "Generating structured meeting summary..."}
                </p>
                <p className="mt-1 text-xs leading-relaxed text-[#4B5563]">
                  Reading the full transcript to extract the executive overview,
                  key points, topical breakdown, and explicit decisions.
                </p>
              </div>
            </div>
            <div className="animate-pulse space-y-3" aria-hidden="true">
              <div className="h-14 rounded-lg bg-[#FAFAFC]" />
              <div className="h-24 rounded-lg bg-[#FAFAFC]" />
              <div className="h-20 rounded-lg bg-[#FAFAFC]" />
            </div>
          </div>
        ) : !summary ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-10 text-center">
            <Sparkles className="mx-auto h-6 w-6 text-[#6346FF]" />
            <h3 className="mt-3 text-sm font-semibold text-[#111827]">
              Ready to summarize this meeting
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              Your transcript is ready on the right. Click{" "}
              <strong className="font-medium text-[#111827]">
                Generate Summary
              </strong>{" "}
              above to create structured meeting notes, key points, and
              decisions.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-[#F1F2F6]">
            {/* A. Summary Overview */}
            {showSection("overview") ? (
              <div className="pb-6 first:pt-0">
                <h3 className="text-[13px] font-semibold text-[#111827]">
                  Summary Overview
                </h3>
                <p className="mt-2.5 whitespace-pre-wrap text-[14.5px] leading-relaxed text-[#374151]">
                  {summary.overview}
                </p>
              </div>
            ) : null}

            {/* B. Key Points */}
            {showSection("key_points") ? (
              <div className="py-6 first:pt-0 last:pb-0">
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-[13px] font-semibold text-[#111827]">
                    Key Points
                  </h3>
                  <span className="text-xs text-[#6B7280] tabular-nums">
                    {summary.key_points.length} items
                  </span>
                </div>

                {summary.key_points.length > 0 ? (
                  <ul className="mt-3 space-y-2.5">
                    {summary.key_points.map((point, index) => (
                      <li
                        key={`${index}-${point.slice(0, 24)}`}
                        className="flex items-start gap-3 text-[14px] leading-relaxed text-[#374151]"
                      >
                        <span
                          className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#6346FF]"
                          aria-hidden="true"
                        />
                        <span>{point}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2 text-xs text-[#6B7280]">
                    No distinct key points were extracted from this transcript.
                  </p>
                )}
              </div>
            ) : null}

            {/* C. Detailed Summary */}
            {showSection("detailed") ? (
              <div className="py-6 first:pt-0 last:pb-0">
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-[13px] font-semibold text-[#111827]">
                    Detailed Summary
                  </h3>
                  <span className="text-xs text-[#6B7280] tabular-nums">
                    {summary.detailed_summary.length}{" "}
                    {summary.detailed_summary.length === 1
                      ? "topic"
                      : "topics"}
                  </span>
                </div>

                {summary.detailed_summary.length > 0 ? (
                  <div className="mt-4 space-y-5">
                    {summary.detailed_summary.map((section, index) => (
                      <article key={`${index}-${section.heading}`}>
                        <h4 className="text-sm font-semibold text-[#111827]">
                          <span className="mr-2 font-mono text-xs font-medium text-[#6346FF] tabular-nums">
                            {String(index + 1).padStart(2, "0")}.
                          </span>
                          {section.heading}
                        </h4>
                        <p className="mt-1.5 whitespace-pre-wrap text-[14px] leading-relaxed text-[#374151]">
                          {section.content}
                        </p>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-[#6B7280]">
                    No additional detailed sections were generated.
                  </p>
                )}
              </div>
            ) : null}

            {/* D. Decisions Made */}
            {showSection("decisions") ? (
              <div className="pt-6 first:pt-0">
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-[13px] font-semibold text-[#111827]">
                    Decisions Made
                  </h3>
                  <span className="text-xs text-[#6B7280] tabular-nums">
                    {summary.decisions.length}{" "}
                    {summary.decisions.length === 1 ? "decision" : "decisions"}
                  </span>
                </div>

                {summary.decisions.length > 0 ? (
                  <ul className="mt-3 divide-y divide-[#F3F4F6]">
                    {summary.decisions.map((decision, index) => (
                      <li
                        key={`${index}-${decision.description.slice(0, 24)}`}
                        className="py-3.5 first:pt-1 last:pb-0"
                      >
                        <div className="flex items-start gap-2.5">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#16A34A]" />
                          <div className="min-w-0 flex-1">
                            <p className="text-[14px] font-medium text-[#111827]">
                              {decision.description}
                            </p>
                            {decision.context ? (
                              <p className="mt-1 text-xs leading-relaxed text-[#4B5563]">
                                {decision.context}
                              </p>
                            ) : null}
                            {decision.speaker ? (
                              <p className="mt-1.5 text-xs text-[#6B7280]">
                                Attributed to{" "}
                                <span className="font-medium text-[#374151]">
                                  {decision.speaker}
                                </span>
                              </p>
                            ) : null}
                          </div>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2.5 text-xs text-[#6B7280]">
                    No explicit decisions were identified in this meeting
                    transcript.
                  </p>
                )}
              </div>
            ) : null}
          </div>
        )}
      </div>
    </section>
  );
}
