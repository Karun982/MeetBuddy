/**
 * Pure helpers for resolving basic meeting topics, chapter outlines, and
 * playback-active chapter tracking from a `MeetingSummaryResponse`.
 */

import { MeetingChapter, MeetingSummaryResponse } from "../../types/api";

export interface ResolvedTopicsAndChapters {
  topics: string[];
  chapters: MeetingChapter[];
}

/**
 * Resolve `topics` and `chapters` from a saved summary, deriving clean basic
 * fallbacks from `detailed_summary` if an older summary record has empty arrays.
 */
export function resolveTopicsAndChapters(
  summary: MeetingSummaryResponse | null | undefined
): ResolvedTopicsAndChapters {
  if (!summary) {
    return { topics: [], chapters: [] };
  }

  const rawChapters = Array.isArray(summary.chapters) ? summary.chapters : [];
  const chapters: MeetingChapter[] =
    rawChapters.length > 0
      ? rawChapters.filter((ch) => ch && typeof ch.title === "string" && ch.title.trim().length > 0)
      : (summary.detailed_summary ?? [])
          .filter((sec) => sec && sec.heading.trim().length > 0)
          .map((sec) => ({
            title: sec.heading.trim(),
            summary:
              sec.content.trim().length > 220
                ? `${sec.content.trim().slice(0, 217).trimEnd()}...`
                : sec.content.trim(),
            start_time: null,
          }));

  const rawTopics = Array.isArray(summary.topics) ? summary.topics : [];
  const candidateTopics =
    rawTopics.length > 0
      ? rawTopics
      : chapters.length > 0
        ? chapters.map((ch) => ch.title)
        : (summary.detailed_summary ?? []).map((sec) => sec.heading);

  const seen = new Set<string>();
  const topics: string[] = [];
  for (const item of candidateTopics) {
    const cleaned = String(item).trim();
    if (!cleaned) continue;
    const key = cleaned.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      topics.push(cleaned);
    }
  }

  return { topics, chapters };
}

/**
 * Find the active chapter index for a given playback time (in seconds).
 * Returns `-1` when no chapters have timestamps or playback is before the first timestamp.
 */
export function findActiveChapterIndex(
  chapters: MeetingChapter[],
  currentTimeSeconds: number
): number {
  if (!Number.isFinite(currentTimeSeconds) || currentTimeSeconds < 0) {
    return -1;
  }

  let activeIdx = -1;
  let activeStart = -1;

  for (let i = 0; i < chapters.length; i += 1) {
    const start = chapters[i].start_time;
    if (start === null || start === undefined || !Number.isFinite(start)) {
      continue;
    }
    if (start <= currentTimeSeconds + 0.25 && start >= activeStart) {
      activeIdx = i;
      activeStart = start;
    }
  }

  return activeIdx;
}
