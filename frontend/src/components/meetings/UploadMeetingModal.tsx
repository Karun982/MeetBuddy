"use client";

import { DragEvent, FormEvent, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileAudio,
  FileVideo,
  Loader2,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import {
  ALL_ALLOWED_MEDIA_EXTENSIONS,
  classifyMediaFile,
  formatFileSize,
  MAX_UPLOAD_SIZE_BYTES,
  MAX_UPLOAD_SIZE_MB,
  suggestTitleFromFilename,
  toDateTimeLocalValue,
} from "./formatters";
import { ParticipantsInput } from "./ParticipantsInput";

export interface UploadMeetingFormPayload {
  title: string;
  description: string | null;
  meetingDate: string | null;
  durationSeconds: number | null;
  participants: string[];
  file: File;
}

interface UploadMeetingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUpload: (
    payload: UploadMeetingFormPayload,
    onProgress: (percent: number) => void
  ) => Promise<void>;
}

/**
 * Drag-and-drop Audio & Video Upload Modal with client-side extension/size
 * validation, file preview, participant tagging, and live upload progress.
 */
export function UploadMeetingModal({
  isOpen,
  onClose,
  onUpload,
}: UploadMeetingModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [meetingDate, setMeetingDate] = useState(() => toDateTimeLocalValue());
  const [durationMinutes, setDurationMinutes] = useState("");
  const [participants, setParticipants] = useState<string[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  if (!isOpen) return null;

  const resetForm = () => {
    setSelectedFile(null);
    setTitle("");
    setDescription("");
    setMeetingDate(toDateTimeLocalValue());
    setDurationMinutes("");
    setParticipants([]);
    setUploadProgress(0);
    setError(null);
    setSuccessMessage(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleClose = () => {
    if (isUploading) return;
    resetForm();
    onClose();
  };

  const acceptFile = (file: File) => {
    setError(null);
    setSuccessMessage(null);

    const mediaKind = classifyMediaFile(file.name);
    if (!mediaKind) {
      setError(
        `Unsupported file type. Supported audio/video formats: ${ALL_ALLOWED_MEDIA_EXTENSIONS.join(", ")}.`
      );
      return;
    }

    if (file.size === 0) {
      setError("The selected file is empty (0 bytes). Please choose a valid recording.");
      return;
    }

    if (file.size > MAX_UPLOAD_SIZE_BYTES) {
      setError(
        `File is too large (${formatFileSize(file.size)}). Maximum allowed size is ${MAX_UPLOAD_SIZE_MB} MB.`
      );
      return;
    }

    setSelectedFile(file);
    if (!title.trim()) {
      setTitle(suggestTitleFromFilename(file.name));
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) {
      acceptFile(dropped);
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setSuccessMessage(null);

    if (!selectedFile) {
      setError("Please select or drop an audio or video recording to upload.");
      return;
    }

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

    const isoDate = meetingDate ? new Date(meetingDate).toISOString() : null;

    setIsUploading(true);
    setUploadProgress(0);

    try {
      await onUpload(
        {
          title: trimmedTitle,
          description: description.trim() || null,
          meetingDate: isoDate,
          durationSeconds,
          participants,
          file: selectedFile,
        },
        (percent) => setUploadProgress(percent)
      );
      setUploadProgress(100);
      setSuccessMessage("Recording uploaded successfully.");
      setTimeout(() => {
        resetForm();
        onClose();
      }, 450);
    } catch (err) {
      setUploadProgress(0);
      setError(
        err instanceof Error ? err.message : "Upload failed. Please try again."
      );
    } finally {
      setIsUploading(false);
    }
  };

  const detectedKind = selectedFile ? classifyMediaFile(selectedFile.name) : null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="upload-meeting-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div>
            <h2
              id="upload-meeting-title"
              className="text-base font-semibold text-[#111827]"
            >
              Upload Meeting Recording
            </h2>
            <p className="mt-0.5 text-xs text-[#6B7280]">
              Audio (MP3, WAV, M4A, AAC, OGG, FLAC) or Video (MP4, MOV, MKV, WEBM) up to{" "}
              {MAX_UPLOAD_SIZE_MB} MB.
            </p>
          </div>
          <button
            type="button"
            onClick={handleClose}
            disabled={isUploading}
            aria-label="Close upload dialog"
            className="rounded-md p-1.5 text-[#6B7280] hover:bg-[#F3F4F6] disabled:opacity-50 cursor-pointer"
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

          {successMessage && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>{successMessage}</span>
            </div>
          )}

          {/* Drag-and-Drop Dropzone or File Preview */}
          {!selectedFile ? (
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors cursor-pointer ${
                isDragging
                  ? "border-[#6346FF] bg-[#F5F3FF]"
                  : "border-[#D1D5DB] bg-[#F9FAFB] hover:border-[#6346FF]/70 hover:bg-[#F5F3FF]/40"
              }`}
            >
              <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-white text-[#6346FF] shadow-2xs ring-1 ring-[#E5E7EB]">
                <UploadCloud className="h-5 w-5" />
              </span>
              <p className="mt-3 text-sm font-medium text-[#111827]">
                Drop your audio or video file here, or{" "}
                <span className="text-[#6346FF] underline">browse</span>
              </p>
              <p className="mt-1 text-xs text-[#6B7280]">
                Stored securely on server disk · Ready for Phase 4 transcription
              </p>
            </div>
          ) : (
            <div className="flex items-center justify-between gap-3 rounded-xl border border-[#DDD6FE] bg-[#F5F3FF]/60 p-3.5">
              <div className="flex min-w-0 items-center gap-3">
                <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-[#6346FF] ring-1 ring-[#DDD6FE]">
                  {detectedKind === "video" ? (
                    <FileVideo className="h-5 w-5" />
                  ) : (
                    <FileAudio className="h-5 w-5" />
                  )}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-[#111827]">
                    {selectedFile.name}
                  </p>
                  <p className="mt-0.5 text-xs text-[#6B7280] tabular-nums">
                    {detectedKind === "video" ? "Video recording" : "Audio recording"} ·{" "}
                    {formatFileSize(selectedFile.size)}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  setSelectedFile(null);
                  if (fileInputRef.current) fileInputRef.current.value = "";
                }}
                disabled={isUploading}
                aria-label="Remove selected file"
                className="rounded-md p-1.5 text-[#6B7280] hover:bg-white hover:text-[#DC2626] disabled:opacity-50 cursor-pointer"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          )}

          <input
            ref={fileInputRef}
            type="file"
            accept={ALL_ALLOWED_MEDIA_EXTENSIONS.join(",")}
            onChange={(event) => {
              const chosen = event.target.files?.[0];
              if (chosen) acceptFile(chosen);
            }}
            className="hidden"
          />

          {/* Meeting Metadata */}
          <div>
            <label
              htmlFor="upload-title"
              className="block text-xs font-medium text-[#374151]"
            >
              Meeting title <span className="text-red-500">*</span>
            </label>
            <input
              id="upload-title"
              type="text"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="e.g., Customer Discovery Call"
              disabled={isUploading}
              className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
            />
          </div>

          <div>
            <label
              htmlFor="upload-description"
              className="block text-xs font-medium text-[#374151]"
            >
              Description (optional)
            </label>
            <textarea
              id="upload-description"
              rows={2}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Optional notes or agenda for this recording..."
              disabled={isUploading}
              className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="upload-date"
                className="block text-xs font-medium text-[#374151]"
              >
                Meeting date &amp; time
              </label>
              <input
                id="upload-date"
                type="datetime-local"
                value={meetingDate}
                onChange={(event) => setMeetingDate(event.target.value)}
                disabled={isUploading}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3 py-2 text-sm text-[#111827] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
            </div>

            <div>
              <label
                htmlFor="upload-duration"
                className="block text-xs font-medium text-[#374151]"
              >
                Duration in minutes (optional)
              </label>
              <input
                id="upload-duration"
                type="number"
                min={0}
                max={1440}
                value={durationMinutes}
                onChange={(event) => setDurationMinutes(event.target.value)}
                placeholder="e.g., 30"
                disabled={isUploading}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] px-3.5 py-2 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
            </div>
          </div>

          <ParticipantsInput
            id="upload-participants"
            participants={participants}
            onChange={setParticipants}
            disabled={isUploading}
          />

          {/* Live Upload Progress Bar */}
          {isUploading && (
            <div className="space-y-1.5 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] p-3">
              <div className="flex items-center justify-between text-xs font-medium text-[#374151]">
                <span>Uploading recording...</span>
                <span className="tabular-nums">{uploadProgress}%</span>
              </div>
              <progress
                value={uploadProgress}
                max={100}
                className="h-2 w-full overflow-hidden rounded-full accent-[#6346FF] [&::-webkit-progress-bar]:rounded-full [&::-webkit-progress-bar]:bg-[#E5E7EB] [&::-webkit-progress-value]:rounded-full [&::-webkit-progress-value]:bg-[#6346FF]"
              />
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 border-t border-[#EAECEF] pt-4">
            <button
              type="button"
              onClick={handleClose}
              disabled={isUploading}
              className="rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-sm font-medium text-[#374151] hover:bg-[#F5F6F8] disabled:opacity-60 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isUploading || !selectedFile}
              className="inline-flex items-center gap-2 rounded-lg bg-[#6346FF] px-4 py-2 text-sm font-medium text-white hover:bg-[#5235F0] disabled:opacity-50 cursor-pointer"
            >
              {isUploading && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{isUploading ? "Uploading..." : "Upload Recording"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
