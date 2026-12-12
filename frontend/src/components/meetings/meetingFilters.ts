import { Meeting } from "../../types/api";
import { MeetingSortOrder } from "../../services/meetingService";

export type DateFilterPreset = "all" | "today" | "last_7_days" | "last_30_days" | "custom";

export interface MeetingFilterState {
  searchQuery: string;
  participant: string;
  datePreset: DateFilterPreset;
  dateFrom: string;
  dateTo: string;
  sortOrder: MeetingSortOrder;
}

export const DEFAULT_MEETING_FILTERS: MeetingFilterState = {
  searchQuery: "",
  participant: "",
  datePreset: "all",
  dateFrom: "",
  dateTo: "",
  sortOrder: "desc",
};

/** Format a local Date into YYYY-MM-DD for HTML date inputs and backend query params. */
export function toIsoDateString(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/**
 * Resolve a preset (`today`, `last_7_days`, `last_30_days`) or custom dates into
 * explicit `{ dateFrom, dateTo }` ISO date strings (`YYYY-MM-DD`).
 */
export function resolveDateFilterRange(
  preset: DateFilterPreset,
  customFrom: string,
  customTo: string,
  referenceDate: Date = new Date()
): { dateFrom?: string; dateTo?: string } {
  if (preset === "all") {
    return {};
  }

  if (preset === "custom") {
    return {
      dateFrom: customFrom || undefined,
      dateTo: customTo || undefined,
    };
  }

  const end = new Date(
    referenceDate.getFullYear(),
    referenceDate.getMonth(),
    referenceDate.getDate()
  );
  const start = new Date(end);

  if (preset === "last_7_days") {
    start.setDate(start.getDate() - 6);
  } else if (preset === "last_30_days") {
    start.setDate(start.getDate() - 29);
  }

  return {
    dateFrom: toIsoDateString(start),
    dateTo: toIsoDateString(end),
  };
}

/** Check whether any non-default search or filter is active. */
export function hasActiveMeetingFilters(
  filters: MeetingFilterState,
  statusFilter: string
): boolean {
  return (
    statusFilter !== "all" ||
    filters.searchQuery.trim().length > 0 ||
    filters.participant.trim().length > 0 ||
    filters.datePreset !== "all"
  );
}

/** Extract clean 1–2 character initials for participant avatar markers. */
export function getParticipantInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] ?? ""}${parts[parts.length - 1][0] ?? ""}`.toUpperCase();
}

/**
 * Deterministic client-side filter/sort mirror used for instant UI responsiveness
 * and unit testing of search (title + participant), date, participant, and sort rules.
 */
export function filterAndSortMeetings(
  meetings: Meeting[],
  filters: MeetingFilterState,
  referenceDate: Date = new Date()
): Meeting[] {
  const q = filters.searchQuery.trim().toLowerCase();
  const participantNeedle = filters.participant.trim().toLowerCase();
  const { dateFrom, dateTo } = resolveDateFilterRange(
    filters.datePreset,
    filters.dateFrom,
    filters.dateTo,
    referenceDate
  );

  const filtered = meetings.filter((meeting) => {
    const participants = meeting.participants ?? [];

    if (q) {
      const titleHit = meeting.title.toLowerCase().includes(q);
      const filenameHit = (meeting.original_filename ?? "").toLowerCase().includes(q);
      const participantHit = participants.some((name) =>
        name.toLowerCase().includes(q)
      );
      if (!titleHit && !filenameHit && !participantHit) {
        return false;
      }
    }

    if (participantNeedle) {
      const matched = participants.some((name) =>
        name.toLowerCase().includes(participantNeedle)
      );
      if (!matched) {
        return false;
      }
    }

    if (dateFrom || dateTo) {
      const parsed = new Date(meeting.meeting_date);
      if (!Number.isNaN(parsed.getTime())) {
        const meetingDay = toIsoDateString(parsed);
        if (dateFrom && meetingDay < dateFrom) return false;
        if (dateTo && meetingDay > dateTo) return false;
      }
    }

    return true;
  });

  return [...filtered].sort((a, b) => {
    const timeA = new Date(a.meeting_date).getTime();
    const timeB = new Date(b.meeting_date).getTime();
    if (timeA !== timeB) {
      return filters.sortOrder === "asc" ? timeA - timeB : timeB - timeA;
    }
    const createdA = new Date(a.created_at).getTime();
    const createdB = new Date(b.created_at).getTime();
    return filters.sortOrder === "asc" ? createdA - createdB : createdB - createdA;
  });
}
