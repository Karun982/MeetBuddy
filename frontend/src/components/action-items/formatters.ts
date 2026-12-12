import {
  ActionItemPriority,
  ActionItemStatus,
} from "../../types/api";

/**
 * Format an ISO calendar date (`YYYY-MM-DD`) into a clean, readable date
 * without UTC-to-local off-by-one shifts.
 */
export function formatDueDate(isoDate: string | null): string {
  if (!isoDate) return "No due date";
  const parts = isoDate.slice(0, 10).split("-").map(Number);
  if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) {
    return isoDate;
  }
  const [year, month, day] = parts;
  const localDate = new Date(year, month - 1, day);
  return localDate.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

/**
 * Determine whether an incomplete task's due date is strictly before today.
 */
export function isDueDateOverdue(
  isoDate: string | null,
  status: ActionItemStatus
): boolean {
  if (!isoDate || status === "completed") {
    return false;
  }
  const now = new Date();
  const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(
    2,
    "0"
  )}-${String(now.getDate()).padStart(2, "0")}`;
  return isoDate.slice(0, 10) < todayIso;
}

/** Format a numeric transcript timestamp (in seconds) as `MM:SS` or `H:MM:SS`. */
export function formatSourceTimestamp(seconds: number | null): string | null {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds) || seconds < 0) {
    return null;
  }
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export const STATUS_OPTIONS: Array<{
  value: ActionItemStatus;
  label: string;
  tone: string;
}> = [
  { value: "pending", label: "Pending", tone: "text-[#B45309]" },
  { value: "in_progress", label: "In Progress", tone: "text-[#6346FF]" },
  { value: "completed", label: "Completed", tone: "text-[#15803D]" },
];

export const PRIORITY_META: Record<
  ActionItemPriority,
  { label: string; tone: string }
> = {
  high: { label: "High priority", tone: "text-[#B91C1C]" },
  medium: { label: "Medium priority", tone: "text-[#4B5563]" },
  low: { label: "Low priority", tone: "text-[#6B7280]" },
};
