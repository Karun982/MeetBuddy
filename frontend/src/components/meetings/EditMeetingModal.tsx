"use client";

import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, Loader2, X } from "lucide-react";
import { Meeting, MeetingUpdateRequest } from "../../types/api";
import { toDateTimeLocalValue } from "./formatters";
import { ParticipantsInput } from "./ParticipantsInput";

interface EditMeetingModalProps {
  meeting: Meeting | null;
  onClose: () => void;
  onSave: (meetingId: string, payload: MeetingUpdateRequest) => Promise<void>;
}

/**
 * Modal for editing an existing meeting's metadata (title, description, date,
 * duration, and participants).
 */
export function EditMeetingModal({
  meeting,
  onClose,
  onSave,
}: EditMeetingModalProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [meetingDate, setMeetingDate] = useState("");
  const [durationMinutes, setDurationMinutes] = useState("");
  const [participants, setParticipants] = useState<string[]>([]);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!meeting) return;
    setTitle(meeting.title);
    setDescription(meeting.description ?? "");
    setMeetingDate(toDateTimeLocalValue(meeting.meeting_date));
    setDurationMinutes(
      meeting.duration !== null && meeting.duration !== undefined
        ? String(Math.round(meeting.duration / 60))
        : ""
    );
    setParticipants(meeting.participants ?? []);
    setError(null);
  }, [meeting]);

  if (!meeting) return null;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    const trimmedTitle = title.trim();
    if (trimmedTitle.length < 2) {
      setError("Meeting title must be at least 2 characters long.");
      return;
    }

    let durationSeconds: number | null = null;
    if (durationMinutes.trim() !== "") {
      const parsedMinutes = Number(durationMinutes);
      if (Number.isNaN(parsedMinutes) || parsedMinutes < 0 || parsedMinutes > 1440) {
        setError("Duration must be between 0 and 1440 minutes.");
        return;
      }
      durationSeconds = Math.round(parsedMinutes * 60);
    }

    setIsSaving(true);
    try {
      await onSave(meeting.id, {
        title: trimmedTitle,
        description: description.trim() || null,
        meeting_date: meetingDate
          ? new Date(meetingDate).toISOString()
          : meeting.meeting_date,
        duration: durationSeconds,
        participants,
      });
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update meeting details."
      );
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-meeting-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-[#EAECEF] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#EAECEF] px-6 py-4">
          <h2
            id="edit-meeting-title"
            className="text-base font-semibold text-[#111827]"
          >
            Edit Meeting Details
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={isSaving}
            aria-label="Close edit meeting dialog"
            className="rounded-lg p-1.5 text-[#6B7280] hover:bg-[#F5F6F8] disabled:opacity-50 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} noValidate className="space-y-4 px-6 py-5">
          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span>{error}</span>
            </div>
          )}

          <div>
            <label
              htmlFor="edit-title"
              className="block text-xs font-medium text-[#374151]"
            >
              Meeting title <span className="text-red-500">*</span>
            </label>
            <input
              id="edit-title"
              type="text"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              disabled={isSaving}
              className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
            />
          </div>

          <div>
            <label
              htmlFor="edit-description"
              className="block text-xs font-medium text-[#374151]"
            >
              Description
            </label>
            <textarea
              id="edit-description"
              rows={3}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              disabled={isSaving}
              className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="edit-date"
                className="block text-xs font-medium text-[#374151]"
              >
                Meeting date &amp; time
              </label>
              <input
                id="edit-date"
                type="datetime-local"
                value={meetingDate}
                onChange={(event) => setMeetingDate(event.target.value)}
                disabled={isSaving}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
            </div>

            <div>
              <label
                htmlFor="edit-duration"
                className="block text-xs font-medium text-[#374151]"
              >
                Duration in minutes
              </label>
              <input
                id="edit-duration"
                type="number"
                min={0}
                max={1440}
                value={durationMinutes}
                onChange={(event) => setDurationMinutes(event.target.value)}
                disabled={isSaving}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
            </div>
          </div>

          <ParticipantsInput
            id="edit-participants"
            label="Participants"
            participants={participants}
            onChange={setParticipants}
            disabled={isSaving}
          />

          <div className="flex items-center justify-end gap-2.5 border-t border-[#EAECEF] pt-4">
            <button
              type="button"
              onClick={onClose}
              disabled={isSaving}
              className="rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-sm font-medium text-[#374151] hover:bg-[#F5F6F8] disabled:opacity-60 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="inline-flex items-center gap-2 rounded-lg bg-[#6346FF] px-4 py-2 text-sm font-medium text-white hover:bg-[#5235F0] disabled:opacity-60 cursor-pointer"
            >
              {isSaving && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{isSaving ? "Saving..." : "Save Changes"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
