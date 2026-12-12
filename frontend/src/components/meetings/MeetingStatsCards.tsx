"use client";

import { CheckCircle2, Clock, FileAudio, HardDrive } from "lucide-react";
import { MeetingStatsResponse } from "../../types/api";
import { formatFileSize } from "./formatters";

interface MeetingStatsCardsProps {
  stats: MeetingStatsResponse | null;
  isLoading: boolean;
}

/**
 * Flat, single-elevation dashboard KPI strip displaying real per-user meeting
 * metrics calculated by `GET /api/v1/meetings/stats`.
 */
export function MeetingStatsCards({ stats, isLoading }: MeetingStatsCardsProps) {
  if (isLoading && !stats) {
    return (
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((idx) => (
          <div
            key={idx}
            className="h-24 animate-pulse rounded-xl border border-[#EAECEF] bg-white p-4"
          >
            <div className="h-3 w-24 rounded bg-[#F3F4F6]" />
            <div className="mt-4 h-6 w-16 rounded bg-[#E5E7EB]" />
          </div>
        ))}
      </div>
    );
  }

  const totalMeetings = stats?.total_meetings ?? 0;
  const uploadedMeetings = stats?.uploaded_meetings ?? 0;
  const pendingMeetings = stats?.pending_meetings ?? 0;
  const totalStorageBytes = stats?.total_storage_bytes ?? 0;
  const audioCount = stats?.audio_meetings ?? 0;
  const videoCount = stats?.video_meetings ?? 0;

  const cards = [
    {
      label: "Total Meetings",
      value: String(totalMeetings),
      meta: `${stats?.completed_meetings ?? 0} completed · ${stats?.processing_meetings ?? 0} processing`,
      iconBg: "bg-[#F4F1FF]",
      icon: <CheckCircle2 className="h-4 w-4 text-[#6346FF]" />,
    },
    {
      label: "Uploaded Recordings",
      value: String(uploadedMeetings),
      meta: `${audioCount} audio · ${videoCount} video`,
      iconBg: "bg-[#EFF6FF]",
      icon: <FileAudio className="h-4 w-4 text-[#2563EB]" />,
    },
    {
      label: "Pending Recordings",
      value: String(pendingMeetings),
      meta:
        (stats?.failed_meetings ?? 0) > 0
          ? `${stats?.failed_meetings} failed`
          : "Ready for recording upload",
      iconBg: "bg-[#FFFBEB]",
      icon: <Clock className="h-4 w-4 text-[#D97706]" />,
    },
    {
      label: "Storage Used",
      value: formatFileSize(totalStorageBytes),
      meta: "Local recording archive",
      iconBg: "bg-[#F3F4F6]",
      icon: <HardDrive className="h-4 w-4 text-[#4B5563]" />,
    },
  ];

  return (
    <section
      aria-label="Meeting statistics"
      className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4"
    >
      {cards.map((card) => (
        <div
          key={card.label}
          className="rounded-xl border border-[#EAECEF] bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)] transition-all hover:border-[#D9D5EC] hover:shadow-[0_4px_12px_rgba(99,70,255,0.06)]"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#6B7280]">{card.label}</span>
            <span
              className={`inline-flex h-7 w-7 items-center justify-center rounded-lg ${card.iconBg}`}
            >
              {card.icon}
            </span>
          </div>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-[#111827] tabular-nums">
            {card.value}
          </p>
          <p className="mt-1 text-xs text-[#6B7280] tabular-nums">{card.meta}</p>
        </div>
      ))}
    </section>
  );
}
