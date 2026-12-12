"use client";

import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, Loader2, X } from "lucide-react";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemPriority,
  ActionItemStatus,
  ActionItemUpdateRequest,
  Meeting,
} from "../../types/api";

export interface ActionItemFormModalProps {
  isOpen: boolean;
  /** When provided, modal runs in Edit mode; otherwise Create Manual Task mode. */
  editingItem?: ActionItem | null;
  /** Fixed meeting ID when opened from Meeting Details. */
  defaultMeetingId?: string | null;
  /** Optional list of meetings for choosing an associated meeting on the Tasks dashboard. */
  meetings?: Meeting[];
  onClose: () => void;
  onCreate?: (payload: ActionItemCreateRequest) => Promise<void>;
  onUpdate?: (
    taskId: string,
    payload: ActionItemUpdateRequest
  ) => Promise<void>;
}

/**
 * Clean light-mode modal shared between Meeting Details and the centralized
 * Tasks dashboard for creating manual tasks or editing existing tasks.
 */
export function ActionItemFormModal({
  isOpen,
  editingItem = null,
  defaultMeetingId = null,
  meetings,
  onClose,
  onCreate,
  onUpdate,
}: ActionItemFormModalProps) {
  const isEditing = Boolean(editingItem);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [assignee, setAssignee] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [priority, setPriority] = useState<ActionItemPriority>("medium");
  const [status, setStatus] = useState<ActionItemStatus>("pending");
  const [selectedMeetingId, setSelectedMeetingId] = useState<string>("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setError(null);
    if (editingItem) {
      setTitle(editingItem.title);
      setDescription(editingItem.description ?? "");
      setAssignee(editingItem.assignee ?? "");
      setDueDate(editingItem.due_date ? editingItem.due_date.slice(0, 10) : "");
      setPriority(editingItem.priority);
      setStatus(editingItem.status);
      setSelectedMeetingId(editingItem.meeting_id ?? "");
    } else {
      setTitle("");
      setDescription("");
      setAssignee("");
      setDueDate("");
      setPriority("medium");
      setStatus("pending");
      setSelectedMeetingId(defaultMeetingId ?? "");
    }
  }, [defaultMeetingId, editingItem, isOpen]);

  if (!isOpen) {
    return null;
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const cleanedTitle = title.trim();
    if (!cleanedTitle) {
      setError("Please enter a task title.");
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      if (isEditing && editingItem && onUpdate) {
        await onUpdate(editingItem.id, {
          title: cleanedTitle,
          description: description.trim() ? description.trim() : null,
          assignee: assignee.trim() ? assignee.trim() : null,
          due_date: dueDate.trim() ? dueDate.trim() : null,
          priority,
          status,
        });
      } else if (onCreate) {
        await onCreate({
          title: cleanedTitle,
          description: description.trim() ? description.trim() : null,
          assignee: assignee.trim() ? assignee.trim() : null,
          due_date: dueDate.trim() ? dueDate.trim() : null,
          priority,
          meeting_id: selectedMeetingId || null,
        });
      }
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not save task. Please try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="action-item-modal-title"
    >
      <div className="w-full max-w-lg rounded-xl border border-[#EAECEF] bg-white shadow-xl">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-[#F1F2F6] px-6 py-4">
          <h2
            id="action-item-modal-title"
            className="text-base font-semibold text-[#111827]"
          >
            {isEditing ? "Edit Task" : "Create New Task"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-[#6B7280] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4 p-6">
          {error ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span>{error}</span>
            </div>
          ) : null}

          <div>
            <label
              htmlFor="task-title-input"
              className="block text-xs font-medium text-[#374151]"
            >
              Task Title <span className="text-red-500">*</span>
            </label>
            <input
              id="task-title-input"
              type="text"
              required
              maxLength={255}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Send updated Q4 proposal to client"
              className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
            />
          </div>

          <div>
            <label
              htmlFor="task-description-input"
              className="block text-xs font-medium text-[#374151]"
            >
              Description
            </label>
            <textarea
              id="task-description-input"
              rows={3}
              maxLength={4000}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Add helpful details, deliverables, or context..."
              className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="task-assignee-input"
                className="block text-xs font-medium text-[#374151]"
              >
                Assignee
              </label>
              <input
                id="task-assignee-input"
                type="text"
                maxLength={120}
                value={assignee}
                onChange={(e) => setAssignee(e.target.value)}
                placeholder="Leave blank if unassigned"
                className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] placeholder:text-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
              />
            </div>

            <div>
              <label
                htmlFor="task-due-date-input"
                className="block text-xs font-medium text-[#374151]"
              >
                Due Date
              </label>
              <input
                id="task-due-date-input"
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] tabular-nums focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="task-priority-select"
                className="block text-xs font-medium text-[#374151]"
              >
                Priority
              </label>
              <select
                id="task-priority-select"
                value={priority}
                onChange={(e) =>
                  setPriority(e.target.value as ActionItemPriority)
                }
                className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>

            {isEditing ? (
              <div>
                <label
                  htmlFor="task-status-select"
                  className="block text-xs font-medium text-[#374151]"
                >
                  Status
                </label>
                <select
                  id="task-status-select"
                  value={status}
                  onChange={(e) =>
                    setStatus(e.target.value as ActionItemStatus)
                  }
                  className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
                >
                  <option value="pending">Pending</option>
                  <option value="in_progress">In Progress</option>
                  <option value="completed">Completed</option>
                </select>
              </div>
            ) : meetings && meetings.length > 0 ? (
              <div>
                <label
                  htmlFor="task-meeting-select"
                  className="block text-xs font-medium text-[#374151]"
                >
                  Associated Meeting (Optional)
                </label>
                <select
                  id="task-meeting-select"
                  value={selectedMeetingId}
                  onChange={(e) => setSelectedMeetingId(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-white px-3 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
                >
                  <option value="">No associated meeting</option>
                  {meetings.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.title}
                    </option>
                  ))}
                </select>
              </div>
            ) : null}
          </div>

          <div className="flex items-center justify-end gap-2.5 border-t border-[#F1F2F6] pt-4">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#6346FF] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:opacity-60 cursor-pointer"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>Saving...</span>
                </>
              ) : (
                <span>{isEditing ? "Save Changes" : "Create Task"}</span>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
