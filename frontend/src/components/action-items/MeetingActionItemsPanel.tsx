"use client";

import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ListTodo,
  Loader2,
  Plus,
  Sparkles,
} from "lucide-react";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemStatus,
  ActionItemUpdateRequest,
  TranscriptionStatus,
} from "../../types/api";
import { ActionItemFormModal } from "./ActionItemFormModal";
import { ActionItemRow } from "./ActionItemRow";

export interface MeetingActionItemsPanelProps {
  meetingId: string;
  hasRecording: boolean;
  transcriptionStatus: TranscriptionStatus;
  hasCompletedTranscript: boolean;
  items: ActionItem[];
  isLoading: boolean;
  isExtracting: boolean;
  error: string | null;
  extractionNotice: string | null;
  onExtractActionItems: () => Promise<void>;
  onCreateTask: (payload: ActionItemCreateRequest) => Promise<void>;
  onUpdateTask: (
    taskId: string,
    payload: ActionItemUpdateRequest
  ) => Promise<void>;
  onDeleteTask: (taskId: string) => Promise<void>;
}

/**
 * Light-mode Action Items panel embedded inside the Meeting Details workspace
 * directly beneath AI Meeting Summary (Phase 6).
 *
 * Supports:
 * - One-click Gemini extraction from the meeting's completed transcript
 *   (disabled with clear explanation when no transcript is ready)
 * - Manual task creation at any time (even without a transcript)
 * - Inline status updates, editing, and deletion
 */
export function MeetingActionItemsPanel({
  meetingId,
  hasRecording,
  transcriptionStatus,
  hasCompletedTranscript,
  items,
  isLoading,
  isExtracting,
  error,
  extractionNotice,
  onExtractActionItems,
  onCreateTask,
  onUpdateTask,
  onDeleteTask,
}: MeetingActionItemsPanelProps) {
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<ActionItem | null>(null);

  const handleStatusChange = async (
    taskId: string,
    nextStatus: ActionItemStatus
  ) => {
    await onUpdateTask(taskId, { status: nextStatus });
  };

  return (
    <>
      <MeetingActionItemsPanelContent
        hasRecording={hasRecording}
        transcriptionStatus={transcriptionStatus}
        hasCompletedTranscript={hasCompletedTranscript}
        items={items}
        isLoading={isLoading}
        isExtracting={isExtracting}
        error={error}
        extractionNotice={extractionNotice}
        onExtractActionItems={onExtractActionItems}
        onOpenCreate={() => setCreateModalOpen(true)}
        onEditItem={(item) => setEditingItem(item)}
        onStatusChange={handleStatusChange}
        onDeleteTask={onDeleteTask}
      />

      <ActionItemFormModal
        isOpen={createModalOpen || Boolean(editingItem)}
        editingItem={editingItem}
        defaultMeetingId={meetingId}
        onClose={() => {
          setCreateModalOpen(false);
          setEditingItem(null);
        }}
        onCreate={onCreateTask}
        onUpdate={onUpdateTask}
      />
    </>
  );
}

export interface MeetingActionItemsPanelContentProps {
  hasRecording: boolean;
  transcriptionStatus: TranscriptionStatus;
  hasCompletedTranscript: boolean;
  items: ActionItem[];
  isLoading: boolean;
  isExtracting: boolean;
  error: string | null;
  extractionNotice: string | null;
  onExtractActionItems: () => Promise<void>;
  onOpenCreate: () => void;
  onEditItem: (item: ActionItem) => void;
  onStatusChange: (taskId: string, nextStatus: ActionItemStatus) => Promise<void>;
  onDeleteTask: (taskId: string) => Promise<void>;
}

export function MeetingActionItemsPanelContent({
  hasRecording,
  transcriptionStatus,
  hasCompletedTranscript,
  items,
  isLoading,
  isExtracting,
  error,
  extractionNotice,
  onExtractActionItems,
  onOpenCreate,
  onEditItem,
  onStatusChange,
  onDeleteTask,
}: MeetingActionItemsPanelContentProps) {
  const isTranscriptionRunning =
    transcriptionStatus === "pending" || transcriptionStatus === "processing";

  const pendingCount = items.filter((i) => i.status === "pending").length;
  const inProgressCount = items.filter((i) => i.status === "in_progress").length;
  const completedCount = items.filter((i) => i.status === "completed").length;

  return (
    <section
      aria-labelledby="meeting-action-items-heading"
      className="rounded-xl border border-[#EAECEF] bg-white"
    >
      {/* Header Bar */}
      <div className="border-b border-[#F1F2F6] px-6 py-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <h2
              id="meeting-action-items-heading"
              className="text-base font-semibold tracking-tight text-[#111827]"
            >
              Action Items
            </h2>
            {items.length > 0 ? (
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[#6B7280] tabular-nums">
                <span>
                  {items.length} {items.length === 1 ? "task" : "tasks"}
                </span>
                <span aria-hidden="true">·</span>
                <span>{pendingCount} pending</span>
                <span aria-hidden="true">·</span>
                <span>{inProgressCount} in progress</span>
                <span aria-hidden="true">·</span>
                <span>{completedCount} completed</span>
              </div>
            ) : (
              <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                Extract commitments directly from this meeting&apos;s transcript
                or add tasks manually.
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onOpenCreate}
              className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>Add Task</span>
            </button>

            <button
              type="button"
              disabled={!hasCompletedTranscript || isExtracting}
              onClick={() => void onExtractActionItems()}
              title={
                !hasCompletedTranscript
                  ? "Generate a completed transcript first to extract AI action items."
                  : "Extract action items from transcript using Gemini"
              }
              className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-[#6346FF] px-3.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:cursor-not-allowed disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
            >
              {isExtracting ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>Extracting...</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Extract Action Items</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Helpful notice when transcript is not yet available for AI extraction */}
        {!hasCompletedTranscript ? (
          <p className="mt-3 text-xs text-[#6B7280]">
            {isTranscriptionRunning
              ? "AI extraction will unlock as soon as transcription finishes in the right pane. You can still add manual tasks now."
              : hasRecording
                ? "AI extraction requires a completed transcript. Generate a transcript in the right pane, or click Add Task to create tasks manually."
                : "Paste or upload a transcript in the right pane to unlock AI extraction, or track follow-ups manually using Add Task."}
          </p>
        ) : null}

        {/* Extraction result banner */}
        {extractionNotice ? (
          <div className="mt-3.5 flex items-start gap-2 rounded-lg border border-[#E6E1FF] bg-[#F8F7FF] px-3.5 py-2.5 text-xs text-[#374151]">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#6346FF]" />
            <span>{extractionNotice}</span>
          </div>
        ) : null}

        {/* Error banner */}
        {error ? (
          <div
            role="alert"
            className="mt-3.5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        ) : null}
      </div>

      {/* Body */}
      <div className="px-6 py-5">
        {isLoading && items.length === 0 ? (
          <div className="animate-pulse space-y-3 py-1">
            <div className="h-12 rounded-lg bg-[#FAFAFC]" />
            <div className="h-12 rounded-lg bg-[#FAFAFC]" />
          </div>
        ) : isExtracting && items.length === 0 ? (
          <div className="flex items-start gap-3 rounded-lg border border-[#E6E1FF] bg-[#F8F7FF] p-4">
            <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#6346FF]" />
            <div>
              <p className="text-xs font-semibold text-[#111827]">
                Scanning transcript for action items...
              </p>
              <p className="mt-1 text-xs leading-relaxed text-[#4B5563]">
                Identifying genuine commitments, owners, and explicit deadlines
                without duplicating existing tasks.
              </p>
            </div>
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-8 text-center">
            <ListTodo className="mx-auto h-6 w-6 text-[#9CA3AF]" />
            <h3 className="mt-2.5 text-sm font-semibold text-[#111827]">
              No action items yet
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6B7280]">
              {hasCompletedTranscript
                ? "Click Extract Action Items to detect tasks from this transcript, or click Add Task to create one manually."
                : "Click Add Task to record a follow-up manually, or transcribe a recording to enable AI extraction."}
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-[#F1F2F6]">
            {items.map((item) => (
              <ActionItemRow
                key={item.id}
                item={item}
                onStatusChange={onStatusChange}
                onEdit={onEditItem}
                onDelete={onDeleteTask}
              />
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
