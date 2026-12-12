"use client";

import { useState } from "react";
import {
  Check,
  Loader2,
  Pencil,
  Trash2,
} from "lucide-react";
import { ActionItem, ActionItemStatus } from "../../types/api";
import {
  formatDueDate,
  formatSourceTimestamp,
  isDueDateOverdue,
  PRIORITY_META,
  STATUS_OPTIONS,
} from "./formatters";

export interface ActionItemRowProps {
  item: ActionItem;
  /** Shows clickable associated meeting title (used on the centralized Tasks dashboard). */
  showMeetingLink?: boolean;
  onNavigateMeeting?: (meetingId: string) => void;
  onStatusChange: (taskId: string, nextStatus: ActionItemStatus) => Promise<void>;
  onEdit: (item: ActionItem) => void;
  onDelete: (taskId: string) => Promise<void>;
}

/**
 * Single clean light-mode task row shared by Meeting Details and the
 * centralized Tasks dashboard.
 *
 * Keeps metadata unboxed with `·` separators (zero pill clutter) and uses
 * inline delete confirmation (never `window.confirm`).
 */
export function ActionItemRow({
  item,
  showMeetingLink = false,
  onNavigateMeeting,
  onStatusChange,
  onEdit,
  onDelete,
}: ActionItemRowProps) {
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const isCompleted = item.status === "completed";
  const overdue = isDueDateOverdue(item.due_date, item.status);
  const priorityMeta = PRIORITY_META[item.priority] ?? PRIORITY_META.medium;
  const timestampLabel = formatSourceTimestamp(item.source_timestamp);

  const handleToggleCheckbox = async () => {
    setUpdatingStatus(true);
    try {
      await onStatusChange(item.id, isCompleted ? "pending" : "completed");
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleStatusSelect = async (nextStatus: ActionItemStatus) => {
    if (nextStatus === item.status) return;
    setUpdatingStatus(true);
    try {
      await onStatusChange(item.id, nextStatus);
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleConfirmDelete = async () => {
    setDeleting(true);
    try {
      await onDelete(item.id);
    } finally {
      setDeleting(false);
      setConfirmingDelete(false);
    }
  };

  return (
    <li className="py-4 first:pt-1 last:pb-1">
      <div className="flex items-start gap-3">
        {/* Completion Checkbox */}
        <button
          type="button"
          role="checkbox"
          aria-checked={isCompleted}
          aria-label={`Mark "${item.title}" as ${isCompleted ? "pending" : "completed"}`}
          disabled={updatingStatus || deleting}
          onClick={() => void handleToggleCheckbox()}
          className={`mt-0.5 flex h-4.5 w-4.5 shrink-0 items-center justify-center rounded border transition-colors cursor-pointer disabled:opacity-50 ${
            isCompleted
              ? "border-[#6346FF] bg-[#6346FF] text-white"
              : "border-[#D1D5DB] bg-white hover:border-[#6346FF]"
          }`}
        >
          {updatingStatus ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : isCompleted ? (
            <Check className="h-3 w-3" />
          ) : null}
        </button>

        {/* Task Content */}
        <div className="min-w-0 flex-1">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0 flex-1">
              <p
                className={`text-[14px] font-medium leading-snug ${
                  isCompleted
                    ? "text-[#9CA3AF] line-through"
                    : "text-[#111827]"
                }`}
              >
                {item.title}
              </p>

              {item.description ? (
                <p className="mt-1 whitespace-pre-wrap text-xs leading-relaxed text-[#4B5563]">
                  {item.description}
                </p>
              ) : null}
            </div>

            {/* Inline Status Control + Edit / Delete */}
            <div className="flex shrink-0 items-center gap-1.5">
              <label htmlFor={`status-select-${item.id}`} className="sr-only">
                Status for {item.title}
              </label>
              <select
                id={`status-select-${item.id}`}
                value={item.status}
                disabled={updatingStatus || deleting}
                onChange={(e) =>
                  void handleStatusSelect(e.target.value as ActionItemStatus)
                }
                className="h-7 rounded-md border border-[#EAECEF] bg-[#FAFAFC] px-2 text-[11px] font-medium text-[#374151] transition-colors hover:bg-white focus:border-[#6346FF] focus:bg-white focus:outline-none disabled:opacity-60 cursor-pointer"
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              <button
                type="button"
                onClick={() => onEdit(item)}
                disabled={deleting}
                aria-label={`Edit "${item.title}"`}
                title="Edit task"
                className="inline-flex h-7 w-7 items-center justify-center rounded-md text-[#6B7280] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] cursor-pointer"
              >
                <Pencil className="h-3.5 w-3.5" />
              </button>

              {confirmingDelete ? (
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    disabled={deleting}
                    onClick={() => void handleConfirmDelete()}
                    className="rounded-md bg-red-600 px-2 py-1 text-[11px] font-medium text-white hover:bg-red-700 disabled:opacity-60 whitespace-nowrap cursor-pointer"
                  >
                    {deleting ? "Deleting..." : "Confirm"}
                  </button>
                  <button
                    type="button"
                    disabled={deleting}
                    onClick={() => setConfirmingDelete(false)}
                    className="rounded-md border border-[#EAECEF] bg-white px-2 py-1 text-[11px] font-medium text-[#4B5563] hover:bg-[#F5F6F8] cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmingDelete(true)}
                  disabled={deleting}
                  aria-label={`Delete "${item.title}"`}
                  title="Delete task"
                  className="inline-flex h-7 w-7 items-center justify-center rounded-md text-[#6B7280] transition-colors hover:bg-red-50 hover:text-red-600 cursor-pointer"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Unboxed Metadata Line */}
          <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#6B7280] tabular-nums">
            <span>
              Owner:{" "}
              <span className="font-medium text-[#374151]">
                {item.assignee || "Unassigned"}
              </span>
            </span>
            <span aria-hidden="true">·</span>
            <span className={overdue ? "font-medium text-[#B91C1C]" : ""}>
              Due: {formatDueDate(item.due_date)}
              {overdue ? " (Overdue)" : ""}
            </span>
            <span aria-hidden="true">·</span>
            <span className={`font-medium ${priorityMeta.tone}`}>
              {priorityMeta.label}
            </span>
            <span aria-hidden="true">·</span>
            <span>
              {item.source_type === "ai_generated" ? "AI extracted" : "Manual"}
            </span>
            {showMeetingLink && item.meeting_id && item.meeting_title ? (
              <>
                <span aria-hidden="true">·</span>
                <button
                  type="button"
                  onClick={() => onNavigateMeeting?.(item.meeting_id!)}
                  className="font-medium text-[#6346FF] hover:underline cursor-pointer"
                >
                  {item.meeting_title}
                </button>
              </>
            ) : null}
          </div>

          {/* Optional AI Transcript Context Snippet */}
          {item.source_type === "ai_generated" && item.source_context ? (
            <p className="mt-2 text-[11px] leading-relaxed text-[#6B7280]">
              {timestampLabel ? (
                <span className="mr-1.5 font-mono text-[#6346FF] tabular-nums">
                  [{timestampLabel}]
                </span>
              ) : null}
              {item.source_speaker ? (
                <span className="mr-1 font-medium text-[#4B5563]">
                  {item.source_speaker}:
                </span>
              ) : null}
              <span>&ldquo;{item.source_context}&rdquo;</span>
            </p>
          ) : null}
        </div>
      </div>
    </li>
  );
}
