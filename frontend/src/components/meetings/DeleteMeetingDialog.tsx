"use client";

import { useState } from "react";
import { AlertCircle, AlertTriangle, Loader2 } from "lucide-react";
import { Meeting } from "../../types/api";

interface DeleteMeetingDialogProps {
  meeting: Meeting | null;
  onClose: () => void;
  onConfirmDelete: (meeting: Meeting) => Promise<void>;
}

/**
 * Confirmation modal shown before permanently deleting a meeting (and its
 * stored audio/video recording file, if one is attached).
 */
export function DeleteMeetingDialog({
  meeting,
  onClose,
  onConfirmDelete,
}: DeleteMeetingDialogProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!meeting) return null;

  const handleConfirm = async () => {
    setError(null);
    setIsDeleting(true);
    try {
      await onConfirmDelete(meeting);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delete this meeting."
      );
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-meeting-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-[#EAECEF] bg-white p-6 shadow-xl">
        <div className="flex items-start gap-3.5">
          <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-50 text-red-600">
            <AlertTriangle className="h-5 w-5" />
          </span>
          <div>
            <h2
              id="delete-meeting-title"
              className="text-base font-semibold text-[#111827]"
            >
              Delete Meeting?
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-[#4B5563]">
              You are about to permanently delete{" "}
              <strong className="font-semibold text-[#111827]">
                {meeting.title}
              </strong>
              , along with its transcript, summary, and linked action items.
              {meeting.has_recording
                ? " Its uploaded audio/video recording will also be removed from server storage."
                : " This action cannot be undone."}
            </p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-6 flex items-center justify-end gap-2.5">
          <button
            type="button"
            onClick={onClose}
            disabled={isDeleting}
            className="rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] disabled:opacity-60 cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={isDeleting}
            className="inline-flex items-center gap-2 rounded-lg bg-[#DC2626] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#B91C1C] disabled:opacity-60 cursor-pointer"
          >
            {isDeleting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>{isDeleting ? "Deleting..." : "Delete Meeting"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
