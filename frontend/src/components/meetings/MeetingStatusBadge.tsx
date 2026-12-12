"use client";

import { MeetingStatus } from "../../types/api";

interface MeetingStatusBadgeProps {
  status: MeetingStatus | string;
}

const STATUS_STYLES: Record<
  MeetingStatus,
  { label: string; dot: string; container: string }
> = {
  uploaded: {
    label: "Uploaded",
    dot: "bg-[#6346FF]",
    container: "border-[#DDD6FE] bg-[#F5F3FF] text-[#5B21B6]",
  },
  pending: {
    label: "Pending",
    dot: "bg-[#D97706]",
    container: "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]",
  },
  processing: {
    label: "Processing",
    dot: "bg-[#2563EB]",
    container: "border-[#BFDBFE] bg-[#EFF6FF] text-[#1D4ED8]",
  },
  completed: {
    label: "Completed",
    dot: "bg-[#16A34A]",
    container: "border-[#BBF7D0] bg-[#F0FDF4] text-[#166534]",
  },
  failed: {
    label: "Failed",
    dot: "bg-[#DC2626]",
    container: "border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]",
  },
};

/**
 * Compact semantic status indicator for meeting processing lifecycle states.
 */
export function MeetingStatusBadge({ status }: MeetingStatusBadgeProps) {
  const config =
    STATUS_STYLES[status as MeetingStatus] ?? STATUS_STYLES.pending;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${config.container}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${config.dot}`} aria-hidden="true" />
      <span>{config.label}</span>
    </span>
  );
}
