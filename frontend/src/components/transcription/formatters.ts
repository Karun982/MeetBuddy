/**
 * Pure presentation formatters for MeetBuddy Phase 4 transcript viewing.
 *
 * Keeps timestamp formatting, speaker badge color assignment, and clipboard
 * text generation deterministic and independent of React rendering state.
 */

import { TranscriptResponse } from "../../types/api";

export interface SpeakerStyle {
  badge: string;
  dot: string;
}

const SPEAKER_PALETTE: SpeakerStyle[] = [
  {
    badge: "border-[#DDD6FE] bg-[#F5F3FF] text-[#5B21B6]",
    dot: "bg-[#6346FF]",
  },
  {
    badge: "border-[#BFDBFE] bg-[#EFF6FF] text-[#1D4ED8]",
    dot: "bg-[#2563EB]",
  },
  {
    badge: "border-[#A7F3D0] bg-[#ECFDF5] text-[#065F46]",
    dot: "bg-[#059669]",
  },
  {
    badge: "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]",
    dot: "bg-[#D97706]",
  },
  {
    badge: "border-[#FBCFE8] bg-[#FDF2F8] text-[#9D174D]",
    dot: "bg-[#DB2777]",
  },
  {
    badge: "border-[#C7D2FE] bg-[#EEF2FF] text-[#3730A3]",
    dot: "bg-[#4F46E5]",
  },
];

/**
 * Format a numeric offset in seconds as `MM:SS` (or `H:MM:SS` when >= 1 hour).
 */
export function formatSegmentTimestamp(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds) || seconds < 0) {
    return "--:--";
  }

  const totalSeconds = Math.floor(seconds);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const secs = totalSeconds % 60;

  const pad = (n: number) => String(n).padStart(2, "0");
  if (hours > 0) {
    return `${hours}:${pad(minutes)}:${pad(secs)}`;
  }
  return `${pad(minutes)}:${pad(secs)}`;
}

/**
 * Format a human-friendly provider display name from its canonical backend ID.
 */
export function formatProviderName(provider: string | null | undefined): string {
  if (!provider) return "—";
  const normalized = provider.toLowerCase();
  if (normalized === "groq") return "Groq Whisper";
  if (normalized === "assemblyai") return "AssemblyAI";
  if (normalized === "manual_paste") return "Pasted Transcript";
  if (normalized === "manual_upload") return "Uploaded Transcript";
  return provider;
}

/**
 * Assign a consistent, readable badge color for each distinct speaker label
 * (e.g., `"Speaker A"`, `"Speaker B"`).
 */
export function getSpeakerStyle(
  speakerLabel: string,
  orderedSpeakers: string[]
): SpeakerStyle {
  const index = orderedSpeakers.indexOf(speakerLabel);
  const safeIndex = index >= 0 ? index : 0;
  return SPEAKER_PALETTE[safeIndex % SPEAKER_PALETTE.length];
}

/**
 * Format the stored transcript for clipboard copy according to the active
 * display view (`with_speakers` vs `without_speakers`) without touching the API.
 */
export function buildCopyableTranscript(
  transcript: TranscriptResponse,
  includeSpeakerLabels: boolean
): string {
  if (!transcript.segments.length) {
    return transcript.full_text?.trim() ?? "";
  }

  return transcript.segments
    .map((segment) => {
      const timePrefix =
        segment.start_time !== null
          ? `[${formatSegmentTimestamp(segment.start_time)}] `
          : "";
      const speakerPrefix =
        includeSpeakerLabels && segment.speaker_label
          ? `${segment.speaker_label}: `
          : "";
      return `${timePrefix}${speakerPrefix}${segment.text}`;
    })
    .join("\n");
}
