"use client";

import { DragEvent, FormEvent, useRef, useState } from "react";
import {
  AlertCircle,
  FileCode2,
  FileText,
  Loader2,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { MeetingCreateRequest, TranscriptImportFormat } from "../../types/api";
import { formatFileSize, toDateTimeLocalValue } from "./formatters";
import { ParticipantsInput } from "./ParticipantsInput";

export type CreateTranscriptMode = "none" | "paste" | "file";

export interface CreateMeetingFormSubmission {
  existingMeetingId?: string | null;
  metadata: MeetingCreateRequest;
  transcriptMode: CreateTranscriptMode;
  pastedTranscript?: string;
  pastedFormat?: TranscriptImportFormat;
  transcriptFile?: File | null;
}

interface CreateMeetingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreate: (submission: CreateMeetingFormSubmission) => Promise<void>;
}

const ALLOWED_TRANSCRIPT_EXTENSIONS = [".txt", ".vtt", ".json"] as const;
const MAX_TRANSCRIPT_FILE_BYTES = 10 * 1024 * 1024; // 10 MB

export function validateTranscriptFile(file: File): string | null {
  const lower = file.name.toLowerCase();
  const hasValidExt = ALLOWED_TRANSCRIPT_EXTENSIONS.some((ext) =>
    lower.endsWith(ext)
  );
  if (!hasValidExt) {
    return `Unsupported transcript file format. Supported formats: ${ALLOWED_TRANSCRIPT_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) {
    return "The selected transcript file is empty (0 bytes).";
  }
  if (file.size > MAX_TRANSCRIPT_FILE_BYTES) {
    return `Transcript file is too large (${formatFileSize(file.size)}). Maximum allowed size is 10 MB.`;
  }
  return null;
}

/**
 * Modal for creating a meeting record with full metadata (title, description,
 * date, duration, participants) and optional pasted or uploaded transcript
 * (TXT, VTT, JSON).
 */
export function CreateMeetingModal({
  isOpen,
  onClose,
  onCreate,
}: CreateMeetingModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [meetingDate, setMeetingDate] = useState(() => toDateTimeLocalValue());
  const [durationMinutes, setDurationMinutes] = useState("");
  const [participants, setParticipants] = useState<string[]>([]);
  const [transcriptMode, setTranscriptMode] =
    useState<CreateTranscriptMode>("none");
  const [pastedFormat, setPastedFormat] =
    useState<TranscriptImportFormat>("txt");
  const [pastedTranscript, setPastedTranscript] = useState("");
  const [transcriptFile, setTranscriptFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [createdMeetingId, setCreatedMeetingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const resetForm = () => {
    setTitle("");
    setDescription("");
    setMeetingDate(toDateTimeLocalValue());
    setDurationMinutes("");
    setParticipants([]);
    setTranscriptMode("none");
    setPastedFormat("txt");
    setPastedTranscript("");
    setTranscriptFile(null);
    setCreatedMeetingId(null);
    setError(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const resetAndClose = () => {
    if (isSubmitting) return;
    resetForm();
    onClose();
  };

  const handleSelectTranscriptFile = (file: File) => {
    setError(null);
    const validationError = validateTranscriptFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }
    setTranscriptFile(file);
  };

  const handleFileDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) {
      handleSelectTranscriptFile(dropped);
    }
  };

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
        setError("Duration must be a valid number between 0 and 1440 minutes.");
        return;
      }
      durationSeconds = Math.round(parsedMinutes * 60);
    }

    if (transcriptMode === "paste" && !pastedTranscript.trim()) {
      setError("Please paste transcript content or switch transcript option to None.");
      return;
    }

    if (transcriptMode === "file") {
      if (!transcriptFile) {
        setError("Please select a .txt, .vtt, or .json transcript file to upload.");
        return;
      }
      const fileError = validateTranscriptFile(transcriptFile);
      if (fileError) {
        setError(fileError);
        return;
      }
    }

    const isoDate = meetingDate ? new Date(meetingDate).toISOString() : null;

    setIsSubmitting(true);
    try {
      await onCreate({
        existingMeetingId: createdMeetingId,
        metadata: {
          title: trimmedTitle,
          description: description.trim() || null,
          meeting_date: isoDate,
          duration: durationSeconds,
          participants,
        },
        transcriptMode,
        pastedTranscript:
          transcriptMode === "paste" ? pastedTranscript : undefined,
        pastedFormat: transcriptMode === "paste" ? pastedFormat : undefined,
        transcriptFile: transcriptMode === "file" ? transcriptFile : null,
      });
      resetForm();
      onClose();
    } catch (err) {
      const partialId = (err as { createdMeetingId?: string } | null)?.createdMeetingId;
      if (partialId) {
        setCreatedMeetingId(partialId);
      }
      setError(
        err instanceof Error
          ? err.message
          : "Could not create meeting. Please try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-meeting-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-[#EAECEF] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#EAECEF] px-6 py-4">
          <div>
            <h2
              id="create-meeting-title"
              className="text-base font-semibold text-[#111827]"
            >
              Create New Meeting
            </h2>
            <p className="mt-0.5 text-xs text-[#6B7280]">
              Add meeting details, participants, and an optional pasted or uploaded transcript.
            </p>
          </div>
          <button
            type="button"
            onClick={resetAndClose}
            aria-label="Close create meeting dialog"
            className="rounded-lg p-1.5 text-[#6B7280] hover:bg-[#F5F6F8] cursor-pointer"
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
              htmlFor="create-title"
              className="block text-xs font-medium text-[#374151]"
            >
              Meeting title <span className="text-red-500">*</span>
            </label>
            <input
              id="create-title"
              type="text"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="e.g., Weekly Product Roadmap Sync"
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
            />
          </div>

          <div>
            <label
              htmlFor="create-description"
              className="block text-xs font-medium text-[#374151]"
            >
              Description (optional)
            </label>
            <textarea
              id="create-description"
              rows={2}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Add meeting agenda, topics, or context..."
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="create-date"
                className="block text-xs font-medium text-[#374151]"
              >
                Meeting date &amp; time
              </label>
              <input
                id="create-date"
                type="datetime-local"
                value={meetingDate}
                onChange={(event) => setMeetingDate(event.target.value)}
                disabled={isSubmitting}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
            </div>

            <div>
              <label
                htmlFor="create-duration"
                className="block text-xs font-medium text-[#374151]"
              >
                Duration in minutes (optional)
              </label>
              <input
                id="create-duration"
                type="number"
                min={0}
                max={1440}
                value={durationMinutes}
                onChange={(event) => setDurationMinutes(event.target.value)}
                placeholder="e.g., 45"
                disabled={isSubmitting}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
            </div>
          </div>

          <ParticipantsInput
            id="create-participants"
            participants={participants}
            onChange={setParticipants}
            disabled={isSubmitting}
          />

          {/* Optional Transcript Ingestion Section */}
          <div className="rounded-xl border border-[#EAECEF] bg-[#FAFAFC] p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#111827]">
                Transcript (optional)
              </span>
              <div
                role="tablist"
                aria-label="Transcript input method"
                className="inline-flex rounded-lg border border-[#EAECEF] bg-white p-0.5 text-xs"
              >
                {(
                  [
                    { id: "none", label: "None" },
                    { id: "paste", label: "Paste Text" },
                    { id: "file", label: "Upload File" },
                  ] as const
                ).map((tab) => {
                  const active = transcriptMode === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      disabled={isSubmitting}
                      onClick={() => {
                        setError(null);
                        setTranscriptMode(tab.id);
                      }}
                      className={`rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer ${
                        active
                          ? "bg-[#6346FF] text-white"
                          : "text-[#4B5563] hover:text-[#111827]"
                      }`}
                    >
                      {tab.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {transcriptMode === "none" && (
              <p className="mt-2 text-xs text-[#6B7280]">
                Create the meeting entry now and paste or upload a transcript later from the meeting detail page.
              </p>
            )}

            {transcriptMode === "paste" && (
              <div className="mt-3 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor="create-transcript-text"
                    className="text-xs font-medium text-[#374151]"
                  >
                    Transcript content
                  </label>
                  <select
                    aria-label="Pasted transcript format"
                    value={pastedFormat}
                    onChange={(event) =>
                      setPastedFormat(event.target.value as TranscriptImportFormat)
                    }
                    disabled={isSubmitting}
                    className="rounded-md border border-[#D1D5DB] bg-white px-2 py-1 text-xs font-medium text-[#374151] focus:border-[#6346FF] focus:outline-none"
                  >
                    <option value="txt">Plain Text (.txt)</option>
                    <option value="vtt">WebVTT (.vtt)</option>
                    <option value="json">Structured JSON (.json)</option>
                  </select>
                </div>

                <textarea
                  id="create-transcript-text"
                  rows={5}
                  value={pastedTranscript}
                  onChange={(event) => setPastedTranscript(event.target.value)}
                  disabled={isSubmitting}
                  placeholder={
                    pastedFormat === "vtt"
                      ? "WEBVTT\n\n00:00:01.000 --> 00:00:06.000\n<v Alex>Let's review the launch checklist."
                      : pastedFormat === "json"
                        ? '[{"speaker":"Alex","start_time":0,"end_time":5,"text":"Welcome everyone."}]'
                        : "[00:00] Alex: Welcome everyone to the Q3 roadmap review.\n[00:14] Priya: Let's finalize the release date first."
                  }
                  className="w-full rounded-lg border border-[#D1D5DB] bg-white px-3 py-2 font-mono text-xs text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
                />
                <p className="text-[11px] text-[#6B7280]">
                  Preserves timestamps and speaker labels automatically when present.
                </p>
              </div>
            )}

            {transcriptMode === "file" && (
              <div className="mt-3">
                {!transcriptFile ? (
                  <div
                    onDragOver={(event) => {
                      event.preventDefault();
                      setIsDragging(true);
                    }}
                    onDragLeave={() => setIsDragging(false)}
                    onDrop={handleFileDrop}
                    onClick={() => fileInputRef.current?.click()}
                    className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-5 text-center transition-colors cursor-pointer ${
                      isDragging
                        ? "border-[#6346FF] bg-[#F4F1FF]"
                        : "border-[#D1D5DB] bg-white hover:border-[#6346FF]/70 hover:bg-[#FDFCFF]"
                    }`}
                  >
                    <UploadCloud className="h-5 w-5 text-[#6346FF]" />
                    <p className="mt-2 text-xs font-medium text-[#111827]">
                      Drop a transcript file here, or{" "}
                      <span className="text-[#6346FF] underline">browse</span>
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#6B7280]">
                      Supports .txt, .vtt, and .json files up to 10 MB
                    </p>
                  </div>
                ) : (
                  <div className="flex items-center justify-between gap-3 rounded-lg border border-[#DDD6FE] bg-white p-3">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F1FF] text-[#6346FF]">
                        {transcriptFile.name.toLowerCase().endsWith(".json") ? (
                          <FileCode2 className="h-4 w-4" />
                        ) : (
                          <FileText className="h-4 w-4" />
                        )}
                      </span>
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-[#111827]">
                          {transcriptFile.name}
                        </p>
                        <p className="text-[11px] text-[#6B7280] tabular-nums">
                          {formatFileSize(transcriptFile.size)}
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setTranscriptFile(null);
                        if (fileInputRef.current) fileInputRef.current.value = "";
                      }}
                      disabled={isSubmitting}
                      aria-label="Remove transcript file"
                      className="rounded-md p-1 text-[#6B7280] hover:bg-[#F5F6F8] hover:text-[#DC2626] cursor-pointer"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                )}

                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt,.vtt,.json,text/plain,text/vtt,application/json"
                  onChange={(event) => {
                    const chosen = event.target.files?.[0];
                    if (chosen) handleSelectTranscriptFile(chosen);
                  }}
                  className="hidden"
                />
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-2.5 border-t border-[#EAECEF] pt-4">
            <button
              type="button"
              onClick={resetAndClose}
              disabled={isSubmitting}
              className="rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-sm font-medium text-[#374151] hover:bg-[#F5F6F8] disabled:opacity-60 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-lg bg-[#6346FF] px-4 py-2 text-sm font-medium text-white hover:bg-[#5235F0] disabled:opacity-60 cursor-pointer"
            >
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>
                {isSubmitting
                  ? transcriptMode === "none"
                    ? "Creating..."
                    : "Creating & Importing..."
                  : "Create Meeting"}
              </span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
