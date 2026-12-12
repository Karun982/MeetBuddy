"use client";

import { useState } from "react";
import { Bot, Loader2, X } from "lucide-react";
import { VexaJoinRequest } from "../../types/api";

interface JoinLiveMeetingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onJoin: (payload: VexaJoinRequest) => Promise<void>;
}

/**
 * Modal for dispatching a Vexa bot to a live Google Meet, Zoom, or Teams call.
 */
export function JoinLiveMeetingModal({
  isOpen,
  onClose,
  onJoin,
}: JoinLiveMeetingModalProps) {
  const [meetingUrl, setMeetingUrl] = useState("");
  const [title, setTitle] = useState("");
  const [botName, setBotName] = useState("MeetBuddy Notetaker");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!meetingUrl.trim()) {
      setError("Please paste a Google Meet, Zoom, or Teams link.");
      return;
    }
    setIsSubmitting(true);
    setError(null);
    try {
      await onJoin({
        meeting_url: meetingUrl.trim(),
        title: title.trim() || null,
        bot_name: botName.trim() || "MeetBuddy Notetaker",
      });
      setMeetingUrl("");
      setTitle("");
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not join meeting with Vexa."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="join-vexa-title"
    >
      <div className="w-full max-w-md rounded-2xl border border-[#EAECEF] bg-white p-5 shadow-xl">
        <div className="flex items-center justify-between border-b border-[#F1F2F6] pb-3">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[#F4F1FF] text-[#6346FF]">
              <Bot className="h-4 w-4" />
            </span>
            <div>
              <h2
                id="join-vexa-title"
                className="text-sm font-semibold text-[#111827]"
              >
                Join Live Meeting (Attendee)
              </h2>
              <p className="text-[11px] text-[#6B7280]">
                Dispatch an Attendee bot to record and transcribe your live call.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close modal"
            className="rounded-md p-1 text-[#6B7280] hover:bg-[#F5F6F8]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-3.5">
          <div>
            <label
              htmlFor="vexa-meeting-url"
              className="block text-xs font-medium text-[#374151]"
            >
              Meeting URL *
            </label>
            <input
              id="vexa-meeting-url"
              type="url"
              required
              value={meetingUrl}
              onChange={(e) => setMeetingUrl(e.target.value)}
              placeholder="https://meet.google.com/abc-defg-hij"
              className="mt-1 w-full rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3 py-2 text-xs text-[#111827] focus:border-[#6346FF] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="vexa-meeting-title"
              className="block text-xs font-medium text-[#374151]"
            >
              Meeting Title (optional)
            </label>
            <input
              id="vexa-meeting-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Weekly Product Sync"
              className="mt-1 w-full rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3 py-2 text-xs text-[#111827] focus:border-[#6346FF] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="vexa-bot-name"
              className="block text-xs font-medium text-[#374151]"
            >
              Bot Display Name
            </label>
            <input
              id="vexa-bot-name"
              type="text"
              value={botName}
              onChange={(e) => setBotName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3 py-2 text-xs text-[#111827] focus:border-[#6346FF] focus:outline-none"
            />
          </div>

          {error ? (
            <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
              {error}
            </p>
          ) : null}

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-lg border border-[#EAECEF] px-3.5 py-2 text-xs font-medium text-[#374151] hover:bg-[#F5F6F8] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#6346FF] px-4 py-2 text-xs font-medium text-white hover:bg-[#5235F0] disabled:opacity-60 cursor-pointer"
            >
              {isSubmitting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Bot className="h-3.5 w-3.5" />
              )}
              <span>{isSubmitting ? "Joining..." : "Send Bot to Meeting"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
