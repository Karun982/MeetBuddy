import {
  MeetingChapterDetail,
  MeetingKeyMoment,
  MeetingQuestion,
  TimingPrecision,
} from "../../types/api";
import { formatSegmentTimestamp } from "../transcription/formatters";

export type IntelligenceSubTab =
  | "overview"
  | "topics"
  | "chapters"
  | "moments"
  | "questions"
  | "speakers";

export interface SemanticLabelMeta {
  label: string;
  toneClass: string;
}

const KEY_MOMENT_CATEGORY_MAP: Record<string, SemanticLabelMeta> = {
  decision: { label: "Decision", toneClass: "text-[#15803D]" },
  announcement: { label: "Announcement", toneClass: "text-[#1D4ED8]" },
  discussion_point: { label: "Discussion Point", toneClass: "text-[#4B5563]" },
  blocker: { label: "Blocker", toneClass: "text-[#B91C1C]" },
  agreement: { label: "Agreement", toneClass: "text-[#0F766E]" },
  disagreement: { label: "Disagreement", toneClass: "text-[#B45309]" },
  conclusion: { label: "Conclusion", toneClass: "text-[#6346FF]" },
};

const QUESTION_STATUS_MAP: Record<string, SemanticLabelMeta> = {
  answered: { label: "Answered", toneClass: "text-[#15803D]" },
  partially_answered: {
    label: "Partially Answered",
    toneClass: "text-[#B45309]",
  },
  unresolved: { label: "Unresolved", toneClass: "text-[#B91C1C]" },
};

export function getKeyMomentCategoryMeta(category: string): SemanticLabelMeta {
  const normalized = category.trim().toLowerCase();
  return (
    KEY_MOMENT_CATEGORY_MAP[normalized] ?? {
      label: "Discussion Point",
      toneClass: "text-[#4B5563]",
    }
  );
}

export function getQuestionStatusMeta(status: string): SemanticLabelMeta {
  const normalized = status.trim().toLowerCase();
  return (
    QUESTION_STATUS_MAP[normalized] ?? {
      label: "Unresolved",
      toneClass: "text-[#B91C1C]",
    }
  );
}

/**
 * Format a chapter or topic time range such as `02:30–10:45`, or a single
 * timestamp `02:30` if `endTime` is absent or matches `startTime`.
 */
export function formatTimestampRange(
  startTime: number | null | undefined,
  endTime: number | null | undefined
): string | null {
  const hasStart =
    startTime !== null &&
    startTime !== undefined &&
    Number.isFinite(startTime) &&
    startTime >= 0;
  const hasEnd =
    endTime !== null &&
    endTime !== undefined &&
    Number.isFinite(endTime) &&
    endTime >= 0;

  if (!hasStart && !hasEnd) {
    return null;
  }
  if (hasStart && hasEnd && Math.floor(endTime) > Math.floor(startTime)) {
    return `${formatSegmentTimestamp(startTime)}–${formatSegmentTimestamp(endTime)}`;
  }
  if (hasStart) {
    return formatSegmentTimestamp(startTime);
  }
  return formatSegmentTimestamp(endTime as number);
}

/**
 * Format deterministic speaker duration cleanly while explicitly distinguishing
 * estimated values from exact values and never claiming duration when unavailable.
 */
export function formatSpeakingDuration(
  seconds: number | null | undefined,
  isEstimated: boolean
): string {
  if (
    seconds === null ||
    seconds === undefined ||
    !Number.isFinite(seconds) ||
    seconds < 0
  ) {
    return "Duration unavailable";
  }

  const rounded = Math.round(seconds);
  const hours = Math.floor(rounded / 3600);
  const minutes = Math.floor((rounded % 3600) / 60);
  const secs = rounded % 60;

  let formatted: string;
  if (hours > 0) {
    formatted = `${hours}h ${minutes}m`;
  } else if (minutes > 0) {
    formatted = secs > 0 ? `${minutes}m ${secs}s` : `${minutes}m`;
  } else {
    formatted = `${secs}s`;
  }

  return isEstimated ? `~${formatted} (estimated)` : formatted;
}

/**
 * Honest explanation shown above Speaker Insights describing whether speaking
 * durations are exact, estimated from timestamp gaps, or unavailable.
 */
export function getTimingPrecisionNote(
  precision: TimingPrecision | string
): string {
  if (precision === "exact") {
    return "Speaking durations are calculated from exact transcript segment start and end timestamps.";
  }
  if (precision === "estimated") {
    return "Speaking durations are estimated from gaps between transcript timestamps because exact segment end times were unavailable.";
  }
  return "Speaking durations are unavailable because this transcript does not contain sufficient timestamp data.";
}

/**
 * Find the currently active chronological chapter for a given playback position.
 */
export function findActiveChapterRecordIndex(
  chapters: MeetingChapterDetail[],
  playbackTime: number
): number {
  if (!Number.isFinite(playbackTime) || playbackTime < 0 || chapters.length === 0) {
    return -1;
  }

  for (let i = 0; i < chapters.length; i += 1) {
    const ch = chapters[i];
    if (
      ch.start_time !== null &&
      ch.end_time !== null &&
      Number.isFinite(ch.start_time) &&
      Number.isFinite(ch.end_time) &&
      playbackTime >= ch.start_time &&
      playbackTime < ch.end_time
    ) {
      return i;
    }
  }

  // Fallback to the latest chapter whose start_time <= playbackTime
  let active = -1;
  for (let i = 0; i < chapters.length; i += 1) {
    const start = chapters[i].start_time;
    if (start !== null && Number.isFinite(start) && playbackTime >= start) {
      active = i;
    }
  }
  return active;
}

export function summarizeQuestionCounts(questions: MeetingQuestion[]): {
  total: number;
  answered: number;
  partiallyAnswered: number;
  unresolved: number;
} {
  let answered = 0;
  let partiallyAnswered = 0;
  let unresolved = 0;

  for (const q of questions) {
    if (q.status === "answered") {
      answered += 1;
    } else if (q.status === "partially_answered") {
      partiallyAnswered += 1;
    } else {
      unresolved += 1;
    }
  }

  return {
    total: questions.length,
    answered,
    partiallyAnswered,
    unresolved,
  };
}

export function filterKeyMomentsByCategory(
  moments: MeetingKeyMoment[],
  selectedCategory: string
): MeetingKeyMoment[] {
  if (selectedCategory === "all") {
    return moments;
  }
  return moments.filter((m) => m.category === selectedCategory);
}

export function filterQuestionsByStatus(
  questions: MeetingQuestion[],
  selectedStatus: string
): MeetingQuestion[] {
  if (selectedStatus === "all") {
    return questions;
  }
  return questions.filter((q) => q.status === selectedStatus);
}

export function clampPercentage(value: number | null | undefined): number {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return 0;
  }
  return Math.max(0, Math.min(100, value));
}
