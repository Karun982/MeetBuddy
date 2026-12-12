"use client";

import { useCallback, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Layers,
  ListTodo,
  Loader2,
  NotebookPen,
  Pencil,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemUpdateRequest,
  Meeting,
  MeetingIntelligenceResponse,
  MeetingSummaryResponse,
  MeetingUpdateRequest,
  TranscriptionProvider,
  TranscriptionStatusResponse,
  TranscriptImportFormat,
  TranscriptResponse,
  TranscriptSegment,
  UserProfile,
} from "../../types/api";
import { MeetingActionItemsPanel } from "../action-items/MeetingActionItemsPanel";
import { ConversationIntelligencePanel } from "../intelligence/ConversationIntelligencePanel";
import { MeetingSummaryPanel } from "../intelligence/MeetingSummaryPanel";
import { MeetingNotepadPanel } from "../notepad/MeetingNotepadPanel";
import { NoteSaveStatus } from "../notepad/notepadHelpers";
import { TranscriptionPanel } from "../transcription/TranscriptionPanel";
import { findActiveSegmentIndex } from "../transcription/transcriptSync";
import { WorkspaceShell } from "../workspace/WorkspaceShell";
import { DeleteMeetingDialog } from "./DeleteMeetingDialog";
import { EditMeetingModal } from "./EditMeetingModal";
import {
  formatDuration,
  formatFileSize,
  formatMeetingDate,
} from "./formatters";
import { MediaSeekRequest, MeetingMediaPlayer } from "./MeetingMediaPlayer";

interface MeetingDetailViewProps {
  user: UserProfile;
  meeting: Meeting | null;
  isLoading: boolean;
  error: string | null;
  onBackToDashboard: () => void;
  onNavigate?: (path: string) => void;
  onLogout: () => Promise<void>;
  onUpdateMeeting: (
    meetingId: string,
    payload: MeetingUpdateRequest
  ) => Promise<void>;
  onDeleteMeeting: (meeting: Meeting) => Promise<void>;
  isSyncingVexa?: boolean;
  onSyncVexa?: () => Promise<void>;
  isLeavingVexa?: boolean;
  onLeaveVexa?: () => Promise<void>;
  transcriptionStatus?: TranscriptionStatusResponse | null;
  transcript?: TranscriptResponse | null;
  isLoadingTranscription?: boolean;
  isSubmittingTranscription?: boolean;
  isImportingTranscript?: boolean;
  transcriptionError?: string | null;
  onStartTranscription?: (provider: TranscriptionProvider) => Promise<void>;
  onRetryTranscription?: (provider: TranscriptionProvider) => Promise<void>;
  onImportPastedTranscript?: (
    text: string,
    format: TranscriptImportFormat
  ) => Promise<void>;
  onUploadTranscriptFile?: (file: File) => Promise<void>;
  summary?: MeetingSummaryResponse | null;
  isLoadingSummary?: boolean;
  isGeneratingSummary?: boolean;
  summaryError?: string | null;
  onGenerateSummary?: () => Promise<void>;
  onRegenerateSummary?: () => Promise<void>;
  intelligence?: MeetingIntelligenceResponse | null;
  isLoadingIntelligence?: boolean;
  isGeneratingIntelligence?: boolean;
  intelligenceError?: string | null;
  onGenerateIntelligence?: () => Promise<void>;
  onRegenerateIntelligence?: () => Promise<void>;
  actionItems?: ActionItem[];
  isLoadingActionItems?: boolean;
  isExtractingActionItems?: boolean;
  actionItemsError?: string | null;
  actionItemsNotice?: string | null;
  onExtractActionItems?: () => Promise<void>;
  onCreateActionItem?: (payload: ActionItemCreateRequest) => Promise<void>;
  onUpdateActionItem?: (
    taskId: string,
    payload: ActionItemUpdateRequest
  ) => Promise<void>;
  onDeleteActionItem?: (taskId: string) => Promise<void>;
  noteContent?: string;
  noteUpdatedAt?: string | null;
  noteExists?: boolean;
  isLoadingNote?: boolean;
  noteSaveStatus?: NoteSaveStatus;
  noteError?: string | null;
  isClearingNote?: boolean;
  onChangeNoteContent?: (nextContent: string) => void;
  onManualSaveNote?: () => Promise<void>;
  onClearNote?: () => Promise<void>;
  mediaUrl?: string | null;
  isLoadingMedia?: boolean;
  mediaError?: string | null;
  isAudioFallback?: boolean;
  onRequestAudioFallback?: () => void;
  onRetryLoadMedia?: () => void;
}

const STATUS_LABEL_MAP: Record<Meeting["status"], { label: string; tone: string }> = {
  pending: { label: "Pending", tone: "text-[#B45309]" },
  uploaded: { label: "Uploaded", tone: "text-[#1D4ED8]" },
  processing: { label: "Processing", tone: "text-[#6346FF]" },
  completed: { label: "Completed", tone: "text-[#15803D]" },
  failed: { label: "Failed", tone: "text-[#B91C1C]" },
};

/**
 * Light-mode split-pane Meeting Intelligence Workspace.
 *
 * Layout inspired by modern meeting notepads while maintaining MeetBuddy's
 * clean `#FAFAFC` / `#FFFFFF` / `#EAECEF` / `#6346FF` design language:
 * - Compact single-surface meeting header with inline unboxed metadata
 *   and expandable recording/audit details
 * - Side-by-side 2-pane workspace on desktop (7 cols AI Summary Notes on the
 *   left, 5 cols sticky searchable Transcript stream on the right)
 */
export function MeetingDetailView({
  user,
  meeting,
  isLoading,
  error,
  onBackToDashboard,
  onNavigate,
  onLogout,
  onUpdateMeeting,
  onDeleteMeeting,
  isSyncingVexa = false,
  onSyncVexa,
  isLeavingVexa = false,
  onLeaveVexa,
  transcriptionStatus = null,
  transcript = null,
  isLoadingTranscription = false,
  isSubmittingTranscription = false,
  isImportingTranscript = false,
  transcriptionError = null,
  onStartTranscription,
  onRetryTranscription,
  onImportPastedTranscript,
  onUploadTranscriptFile,
  summary = null,
  isLoadingSummary = false,
  isGeneratingSummary = false,
  summaryError = null,
  onGenerateSummary,
  onRegenerateSummary,
  intelligence = null,
  isLoadingIntelligence = false,
  isGeneratingIntelligence = false,
  intelligenceError = null,
  onGenerateIntelligence,
  onRegenerateIntelligence,
  actionItems = [],
  isLoadingActionItems = false,
  isExtractingActionItems = false,
  actionItemsError = null,
  actionItemsNotice = null,
  onExtractActionItems,
  onCreateActionItem,
  onUpdateActionItem,
  onDeleteActionItem,
  noteContent = "",
  noteUpdatedAt = null,
  noteExists = false,
  isLoadingNote = false,
  noteSaveStatus = "idle",
  noteError = null,
  isClearingNote = false,
  onChangeNoteContent,
  onManualSaveNote,
  onClearNote,
  mediaUrl = null,
  isLoadingMedia = false,
  mediaError = null,
  isAudioFallback = false,
  onRequestAudioFallback,
  onRetryLoadMedia,
}: MeetingDetailViewProps) {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [activeIntelligenceTab, setActiveIntelligenceTab] = useState<
    "summary" | "intelligence" | "tasks" | "notes"
  >("summary");
  const [externalSearchRequest, setExternalSearchRequest] = useState<{
    query: string;
    seq: number;
  } | null>(null);

  // Bidirectional media player ↔ transcript synchronization state
  const [playbackTime, setPlaybackTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(
    null
  );
  const [seekRequest, setSeekRequest] = useState<MediaSeekRequest | null>(null);

  const intelligenceCount = intelligence
    ? intelligence.topics.length +
      intelligence.chapters.length +
      intelligence.key_moments.length +
      intelligence.questions.length
    : 0;

  const hasCompletedTranscript =
    transcriptionStatus?.status === "completed" &&
    Boolean(
      transcript &&
        ((transcript.full_text && transcript.full_text.trim().length > 0) ||
          transcript.segments.length > 0)
    );

  const syncedSegmentId = useMemo(() => {
    const segments = transcript?.segments ?? [];
    if (segments.length === 0) return null;
    if (playbackTime > 0 || isPlaying) {
      const idx = findActiveSegmentIndex(segments, playbackTime);
      if (idx >= 0) {
        return segments[idx].id;
      }
    }
    return selectedSegmentId;
  }, [transcript?.segments, playbackTime, isPlaying, selectedSegmentId]);

  const handlePlayerTimeUpdate = useCallback((nextTime: number) => {
    setPlaybackTime(nextTime);
  }, []);

  const handleSeekToTimestamp = useCallback(
    (seconds: number) => {
      if (!Number.isFinite(seconds) || seconds < 0) return;
      setPlaybackTime(seconds);
      const segments = transcript?.segments ?? [];
      if (segments.length > 0) {
        const idx = findActiveSegmentIndex(segments, seconds);
        if (idx >= 0) {
          setSelectedSegmentId(segments[idx].id);
        }
      }
      setSeekRequest((prev) => ({
        time: seconds,
        seq: (prev?.seq ?? 0) + 1,
        autoPlay: Boolean(mediaUrl),
      }));
    },
    [mediaUrl, transcript?.segments]
  );

  const handleSelectTopic = useCallback((topic: string) => {
    const trimmed = topic.trim();
    if (!trimmed) return;
    setExternalSearchRequest((prev) => ({
      query: trimmed,
      seq: (prev?.seq ?? 0) + 1,
    }));
  }, []);

  const handleSelectTranscriptSegment = useCallback(
    (segment: TranscriptSegment) => {
      setSelectedSegmentId(segment.id);
      if (segment.start_time !== null && Number.isFinite(segment.start_time)) {
        setPlaybackTime(segment.start_time);
        setSeekRequest((prev) => ({
          time: segment.start_time as number,
          seq: (prev?.seq ?? 0) + 1,
          autoPlay: Boolean(mediaUrl),
        }));
      }
    },
    [mediaUrl]
  );

  const statusMeta = meeting
    ? STATUS_LABEL_MAP[meeting.status] ?? {
        label: meeting.status,
        tone: "text-[#4B5563]",
      }
    : null;

  return (
    <WorkspaceShell
      user={user}
      activeSection="meetings"
      breadcrumb={meeting ? meeting.title : "Meeting Details"}
      wide
      onNavigate={onNavigate}
      onLogout={onLogout}
      topActions={
        meeting ? (
          <>
            {meeting.source_type === "bot" &&
            meeting.status === "processing" &&
            onLeaveVexa ? (
              <button
                type="button"
                disabled={isLeavingVexa}
                onClick={() => void onLeaveVexa()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#FECACA] bg-white px-3 py-1.5 text-xs font-medium text-[#B91C1C] transition-colors hover:bg-[#FEF2F2] disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
              >
                {isLeavingVexa ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : null}
                <span>
                  {isLeavingVexa ? "Leaving..." : "Leave Meeting"}
                </span>
              </button>
            ) : null}
            {meeting.source_type === "bot" && onSyncVexa ? (
              <button
                type="button"
                disabled={isSyncingVexa}
                onClick={() => void onSyncVexa()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#6346FF] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
              >
                {isSyncingVexa ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : null}
                <span>
                  {isSyncingVexa ? "Syncing Vexa..." : "Sync Live Transcript"}
                </span>
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => setEditing(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3 py-1.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Pencil className="h-3.5 w-3.5" />
              <span>Edit</span>
            </button>
            <button
              type="button"
              onClick={() => setDeleting(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#FECACA] bg-white px-3 py-1.5 text-xs font-medium text-[#B91C1C] transition-colors hover:bg-[#FEF2F2] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>Delete</span>
            </button>
          </>
        ) : null
      }
    >
      {isLoading ? (
        <div className="animate-pulse space-y-5">
          <div className="h-24 rounded-xl border border-[#EAECEF] bg-white p-6" />
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            <div className="h-96 rounded-xl border border-[#EAECEF] bg-white p-6 xl:col-span-7" />
            <div className="h-96 rounded-xl border border-[#EAECEF] bg-white p-6 xl:col-span-5" />
          </div>
        </div>
      ) : error || !meeting ? (
        <div className="rounded-xl border border-red-200 bg-white p-8 text-center">
          <AlertCircle className="mx-auto h-8 w-8 text-red-500" />
          <h1 className="mt-3 text-base font-semibold text-[#111827]">
            Unable to load meeting
          </h1>
          <p className="mt-1 text-sm text-[#6B7280]">
            {error ||
              "This meeting could not be found or you do not have access to it."}
          </p>
          <button
            type="button"
            onClick={onBackToDashboard}
            className="mt-5 inline-flex items-center gap-2 rounded-lg bg-[#6346FF] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#5235F0] cursor-pointer"
          >
            Return to Dashboard
          </button>
        </div>
      ) : (
        <div className="space-y-5">
          {/* Compact Single-Surface Meeting Header */}
          <section className="rounded-xl border border-[#EAECEF] bg-white px-6 py-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={onBackToDashboard}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#6B7280] transition-colors hover:text-[#111827] cursor-pointer"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back to Meetings</span>
              </button>

              <button
                type="button"
                onClick={() => setDetailsOpen((prev) => !prev)}
                aria-expanded={detailsOpen}
                className="inline-flex items-center gap-1 text-xs font-medium text-[#4B5563] transition-colors hover:text-[#111827] cursor-pointer"
              >
                <span>{detailsOpen ? "Hide file details" : "Recording & details"}</span>
                {detailsOpen ? (
                  <ChevronUp className="h-3.5 w-3.5" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" />
                )}
              </button>
            </div>

            <div className="mt-3 flex flex-col gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-semibold tracking-tight text-[#111827] sm:text-[22px]">
                  {meeting.title}
                </h1>
                {meeting.source_type === "demo" ? (
                  <span className="rounded-full bg-[#F4F1FF] px-2.5 py-0.5 text-[11px] font-medium text-[#6346FF]">
                    Demo Sample
                  </span>
                ) : meeting.source_type === "upload" ? (
                  <span className="rounded-full bg-[#EFF6FF] px-2.5 py-0.5 text-[11px] font-medium text-[#1D4ED8]">
                    Uploaded Recording
                  </span>
                ) : meeting.source_type === "bot" ? (
                  <span className="rounded-full bg-[#FFFBEB] px-2.5 py-0.5 text-[11px] font-medium text-[#D97706]">
                    Attendee Live Bot
                  </span>
                ) : null}
              </div>

              {/* Clean unboxed inline metadata strip */}
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#6B7280] tabular-nums">
                <span>{formatMeetingDate(meeting.meeting_date)}</span>
                <span aria-hidden="true">·</span>
                <span>{formatDuration(meeting.duration)}</span>
                <span aria-hidden="true">·</span>
                <span>
                  {meeting.has_recording && meeting.original_filename
                    ? `${meeting.original_filename} (${formatFileSize(meeting.file_size)})`
                    : meeting.source_type === "demo"
                      ? "Seeded demo transcript"
                      : "Manual entry"}
                </span>
                {statusMeta ? (
                  <>
                    <span aria-hidden="true">·</span>
                    <span className={`font-medium ${statusMeta.tone}`}>
                      {statusMeta.label}
                    </span>
                  </>
                ) : null}
              </div>

              {meeting.participants && meeting.participants.length > 0 ? (
                <p className="text-xs text-[#4B5563]">
                  <span className="font-medium text-[#6B7280]">Participants: </span>
                  {meeting.participants.join(", ")}
                </p>
              ) : null}

              {meeting.description ? (
                <p className="mt-1 max-w-4xl whitespace-pre-wrap text-sm leading-relaxed text-[#4B5563]">
                  {meeting.description}
                </p>
              ) : null}
            </div>

            {/* Expandable Recording & Audit Details (kept tucked away to prioritize notes + transcript) */}
            {detailsOpen ? (
              <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-[#F1F2F6] pt-4 text-xs sm:grid-cols-4">
                <div>
                  <dt className="text-[#6B7280]">Source</dt>
                  <dd className="mt-0.5 font-medium text-[#111827]">
                    {meeting.source_type === "upload"
                      ? `Uploaded ${meeting.file_type ?? "recording"}`
                      : meeting.source_type === "demo"
                        ? "Seeded demo meeting"
                        : "Manual record"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#6B7280]">Recording file</dt>
                  <dd className="mt-0.5 truncate font-medium text-[#111827]">
                    {meeting.original_filename || "None attached"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#6B7280]">Created</dt>
                  <dd className="mt-0.5 font-medium text-[#111827] tabular-nums">
                    {formatMeetingDate(meeting.created_at)}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#6B7280]">Last updated</dt>
                  <dd className="mt-0.5 font-medium text-[#111827] tabular-nums">
                    {formatMeetingDate(meeting.updated_at)}
                  </dd>
                </div>
              </dl>
            ) : null}
          </section>

          {/* Split-Pane Meeting Intelligence Workspace: Tabbed AI Notes / Topics & Chapters / Action Items (Left) + Transcript (Right) */}
          <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-12">
            <div className="min-w-0 space-y-4 xl:col-span-7">
              {/* Fireflies-Style Workspace Tab Bar */}
              <div
                role="tablist"
                aria-label="Meeting intelligence views"
                className="flex flex-wrap items-center gap-1 rounded-xl border border-[#EAECEF] bg-white p-1.5"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeIntelligenceTab === "summary"}
                  onClick={() => setActiveIntelligenceTab("summary")}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                    activeIntelligenceTab === "summary"
                      ? "bg-[#F4F1FF] text-[#6346FF]"
                      : "text-[#4B5563] hover:bg-[#FAFAFC] hover:text-[#111827]"
                  }`}
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>AI Summary</span>
                </button>

                <button
                  type="button"
                  role="tab"
                  aria-selected={activeIntelligenceTab === "intelligence"}
                  onClick={() => setActiveIntelligenceTab("intelligence")}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                    activeIntelligenceTab === "intelligence"
                      ? "bg-[#F4F1FF] text-[#6346FF]"
                      : "text-[#4B5563] hover:bg-[#FAFAFC] hover:text-[#111827]"
                  }`}
                >
                  <Layers className="h-3.5 w-3.5" />
                  <span>Intelligence</span>
                  {intelligenceCount > 0 ? (
                    <span className="font-mono text-[11px] opacity-80 tabular-nums">
                      ({intelligenceCount})
                    </span>
                  ) : null}
                </button>

                <button
                  type="button"
                  role="tab"
                  aria-selected={activeIntelligenceTab === "tasks"}
                  onClick={() => setActiveIntelligenceTab("tasks")}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                    activeIntelligenceTab === "tasks"
                      ? "bg-[#F4F1FF] text-[#6346FF]"
                      : "text-[#4B5563] hover:bg-[#FAFAFC] hover:text-[#111827]"
                  }`}
                >
                  <ListTodo className="h-3.5 w-3.5" />
                  <span>Action Items</span>
                  <span className="font-mono text-[11px] opacity-80 tabular-nums">
                    ({actionItems.length})
                  </span>
                </button>

                <button
                  type="button"
                  role="tab"
                  aria-selected={activeIntelligenceTab === "notes"}
                  onClick={() => setActiveIntelligenceTab("notes")}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                    activeIntelligenceTab === "notes"
                      ? "bg-[#F4F1FF] text-[#6346FF]"
                      : "text-[#4B5563] hover:bg-[#FAFAFC] hover:text-[#111827]"
                  }`}
                >
                  <NotebookPen className="h-3.5 w-3.5" />
                  <span>Notepad</span>
                </button>
              </div>

              {activeIntelligenceTab === "summary" ? (
                <MeetingSummaryPanel
                  hasRecording={meeting.has_recording}
                  transcriptionStatus={transcriptionStatus?.status ?? "none"}
                  hasCompletedTranscript={hasCompletedTranscript}
                  summary={summary}
                  isLoadingSummary={isLoadingSummary}
                  isGenerating={isGeneratingSummary}
                  error={summaryError}
                  onGenerateSummary={onGenerateSummary ?? (async () => undefined)}
                  onRegenerateSummary={
                    onRegenerateSummary ?? (async () => undefined)
                  }
                />
              ) : activeIntelligenceTab === "intelligence" ? (
                <ConversationIntelligencePanel
                  hasRecording={meeting.has_recording}
                  transcriptionStatus={transcriptionStatus?.status ?? "none"}
                  hasCompletedTranscript={hasCompletedTranscript}
                  intelligence={intelligence}
                  isLoading={isLoadingIntelligence}
                  isGenerating={isGeneratingIntelligence}
                  error={intelligenceError}
                  onGenerate={onGenerateIntelligence ?? (async () => undefined)}
                  onRegenerate={
                    onRegenerateIntelligence ?? (async () => undefined)
                  }
                  playbackTime={playbackTime}
                  isPlaybackActive={isPlaying || seekRequest !== null}
                  hasPlayableMedia={Boolean(mediaUrl)}
                  onSeekToTimestamp={handleSeekToTimestamp}
                  onSearchTranscript={handleSelectTopic}
                />
              ) : activeIntelligenceTab === "tasks" ? (
                <MeetingActionItemsPanel
                  meetingId={meeting.id}
                  hasRecording={meeting.has_recording}
                  transcriptionStatus={transcriptionStatus?.status ?? "none"}
                  hasCompletedTranscript={hasCompletedTranscript}
                  items={actionItems}
                  isLoading={isLoadingActionItems}
                  isExtracting={isExtractingActionItems}
                  error={actionItemsError}
                  extractionNotice={actionItemsNotice}
                  onExtractActionItems={
                    onExtractActionItems ?? (async () => undefined)
                  }
                  onCreateTask={onCreateActionItem ?? (async () => undefined)}
                  onUpdateTask={onUpdateActionItem ?? (async () => undefined)}
                  onDeleteTask={onDeleteActionItem ?? (async () => undefined)}
                />
              ) : (
                <MeetingNotepadPanel
                  content={noteContent}
                  isLoading={isLoadingNote}
                  saveStatus={noteSaveStatus}
                  error={noteError}
                  updatedAt={noteUpdatedAt}
                  hasSavedNote={noteExists}
                  isClearing={isClearingNote}
                  onChangeContent={onChangeNoteContent ?? (() => undefined)}
                  onManualSave={onManualSaveNote ?? (async () => undefined)}
                  onClearNote={onClearNote ?? (async () => undefined)}
                />
              )}
            </div>

            <div className="min-w-0 xl:sticky xl:top-20 xl:col-span-5">
              <TranscriptionPanel
                meeting={meeting}
                statusData={transcriptionStatus}
                transcript={transcript}
                isLoadingStatus={isLoadingTranscription}
                isSubmitting={isSubmittingTranscription}
                isImporting={isImportingTranscript}
                actionError={transcriptionError}
                onStartTranscription={
                  onStartTranscription ?? (async () => undefined)
                }
                onRetryTranscription={
                  onRetryTranscription ?? (async () => undefined)
                }
                onImportPastedTranscript={onImportPastedTranscript}
                onUploadTranscriptFile={onUploadTranscriptFile}
                activeSegmentId={syncedSegmentId}
                isPlaying={isPlaying}
                hasPlayableMedia={Boolean(mediaUrl)}
                onSelectSegment={handleSelectTranscriptSegment}
                externalSearchRequest={externalSearchRequest}
              />
            </div>
          </div>

          {/* Docked Fireflies-Style Media Player */}
          <MeetingMediaPlayer
            meeting={meeting}
            mediaUrl={mediaUrl}
            isLoadingMedia={isLoadingMedia}
            mediaError={mediaError}
            isAudioFallback={isAudioFallback}
            onRequestAudioFallback={onRequestAudioFallback}
            onRetryLoadMedia={onRetryLoadMedia ?? (() => undefined)}
            fallbackDurationSeconds={transcript?.duration ?? meeting.duration}
            seekRequest={seekRequest}
            onTimeUpdate={handlePlayerTimeUpdate}
            onPlayingChange={setIsPlaying}
          />
        </div>
      )}

      <EditMeetingModal
        meeting={editing ? meeting : null}
        onClose={() => setEditing(false)}
        onSave={onUpdateMeeting}
      />

      <DeleteMeetingDialog
        meeting={deleting ? meeting : null}
        onClose={() => setDeleting(false)}
        onConfirmDelete={onDeleteMeeting}
      />
    </WorkspaceShell>
  );
}
