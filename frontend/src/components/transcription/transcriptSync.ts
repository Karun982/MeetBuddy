import { TranscriptSegment } from "../../types/api";

export interface TranscriptSearchMatch {
  globalIndex: number;
  segmentId: string;
  segmentIndex: number;
  occurrenceInSegment: number;
  startChar: number;
  endChar: number;
}

export interface HighlightToken {
  text: string;
  isMatch: boolean;
  /** Zero-based index of this occurrence within the segment, or -1 if plain text. */
  occurrenceInSegment: number;
}

/**
 * Format playback seconds into `MM:SS` or `H:MM:SS` for the media player clock.
 */
export function formatPlaybackTime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds < 0) {
    return "00:00";
  }
  const rounded = Math.floor(seconds);
  const hours = Math.floor(rounded / 3600);
  const minutes = Math.floor((rounded % 3600) / 60);
  const secs = rounded % 60;

  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

/**
 * Determine which transcript segment corresponds to `currentTime` (seconds).
 *
 * Behavior:
 * - Returns `-1` when no segments carry valid numeric `start_time` values.
 * - Matches `[start_time, end_time)` when `end_time` is present and greater than `start_time`.
 * - Falls back to `[start_time, nextTimestampedSegment.start_time)` when `end_time` is absent.
 * - Keeps the closest preceding segment active during brief pauses between cues so
 *   the highlight never flickers off mid-conversation.
 */
export function findActiveSegmentIndex(
  segments: TranscriptSegment[],
  currentTime: number
): number {
  if (!Number.isFinite(currentTime) || currentTime < 0 || segments.length === 0) {
    return -1;
  }

  const timestamped: Array<{ index: number; start: number; end: number | null }> = [];
  for (let i = 0; i < segments.length; i += 1) {
    const seg = segments[i];
    if (typeof seg.start_time === "number" && Number.isFinite(seg.start_time) && seg.start_time >= 0) {
      const validEnd =
        typeof seg.end_time === "number" && Number.isFinite(seg.end_time) && seg.end_time > seg.start_time
          ? seg.end_time
          : null;
      timestamped.push({ index: i, start: seg.start_time, end: validEnd });
    }
  }

  if (timestamped.length === 0) {
    return -1;
  }

  // Direct range match first
  for (let i = 0; i < timestamped.length; i += 1) {
    const entry = timestamped[i];
    const nextStart = i + 1 < timestamped.length ? timestamped[i + 1].start : Infinity;
    const effectiveEnd = entry.end !== null ? Math.max(entry.end, Math.min(entry.end, nextStart)) : nextStart;

    if (currentTime >= entry.start && currentTime < effectiveEnd) {
      return entry.index;
    }
    if (i === timestamped.length - 1 && entry.end !== null && currentTime >= entry.start && currentTime <= entry.end) {
      return entry.index;
    }
  }

  // If currentTime falls in a short silence gap between cues, highlight the most recent started cue
  let fallbackIndex = -1;
  for (const entry of timestamped) {
    if (entry.start <= currentTime) {
      fallbackIndex = entry.index;
    } else {
      break;
    }
  }
  return fallbackIndex;
}

/**
 * Find every case-insensitive match of `query` across all transcript segments.
 */
export function findTranscriptMatches(
  segments: TranscriptSegment[],
  rawQuery: string
): {
  matches: TranscriptSearchMatch[];
  firstGlobalIndexBySegmentId: Map<string, number>;
} {
  const query = rawQuery.trim();
  const firstGlobalIndexBySegmentId = new Map<string, number>();

  if (!query) {
    return { matches: [], firstGlobalIndexBySegmentId };
  }

  const needle = query.toLowerCase();
  const matches: TranscriptSearchMatch[] = [];

  for (let segIdx = 0; segIdx < segments.length; segIdx += 1) {
    const seg = segments[segIdx];
    const haystack = seg.text.toLowerCase();
    let searchFrom = 0;
    let occurrenceInSegment = 0;

    while (searchFrom <= haystack.length - needle.length) {
      const found = haystack.indexOf(needle, searchFrom);
      if (found === -1) break;

      if (!firstGlobalIndexBySegmentId.has(seg.id)) {
        firstGlobalIndexBySegmentId.set(seg.id, matches.length);
      }

      matches.push({
        globalIndex: matches.length,
        segmentId: seg.id,
        segmentIndex: segIdx,
        occurrenceInSegment,
        startChar: found,
        endChar: found + needle.length,
      });

      occurrenceInSegment += 1;
      searchFrom = found + needle.length;
    }
  }

  return { matches, firstGlobalIndexBySegmentId };
}

/**
 * Split a string into plain and matched tokens for safe JSX `<mark>` rendering
 * without HTML string injection.
 */
export function splitTextWithHighlights(
  text: string,
  rawQuery: string
): HighlightToken[] {
  const query = rawQuery.trim();
  if (!query) {
    return [{ text, isMatch: false, occurrenceInSegment: -1 }];
  }

  const lowerText = text.toLowerCase();
  const lowerQuery = query.toLowerCase();
  const tokens: HighlightToken[] = [];

  let cursor = 0;
  let occurrence = 0;

  while (cursor < text.length) {
    const idx = lowerText.indexOf(lowerQuery, cursor);
    if (idx === -1) {
      tokens.push({
        text: text.slice(cursor),
        isMatch: false,
        occurrenceInSegment: -1,
      });
      break;
    }

    if (idx > cursor) {
      tokens.push({
        text: text.slice(cursor, idx),
        isMatch: false,
        occurrenceInSegment: -1,
      });
    }

    tokens.push({
      text: text.slice(idx, idx + query.length),
      isMatch: true,
      occurrenceInSegment: occurrence,
    });

    occurrence += 1;
    cursor = idx + query.length;
  }

  return tokens;
}

/**
 * Wrap a match index cleanly forward or backward around `totalMatches`.
 */
export function stepMatchIndex(
  currentIndex: number,
  totalMatches: number,
  direction: "next" | "prev"
): number {
  if (totalMatches <= 0) return -1;
  if (currentIndex < 0 || currentIndex >= totalMatches) {
    return direction === "next" ? 0 : totalMatches - 1;
  }
  if (direction === "next") {
    return (currentIndex + 1) % totalMatches;
  }
  return (currentIndex - 1 + totalMatches) % totalMatches;
}
