"use client";

import {
  ArrowDownUp,
  Calendar,
  ChevronDown,
  Eye,
  FileAudio,
  FileText,
  FileVideo,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  Upload,
  Users,
  X,
} from "lucide-react";
import { Meeting, MeetingStatus } from "../../types/api";
import { formatDuration, formatFileSize, formatMeetingDate } from "./formatters";
import {
  DateFilterPreset,
  getParticipantInitials,
  hasActiveMeetingFilters,
  MeetingFilterState,
} from "./meetingFilters";
import { MeetingStatusBadge } from "./MeetingStatusBadge";

export type StatusFilterValue = "all" | MeetingStatus;

interface MeetingListProps {
  meetings: Meeting[];
  availableParticipants: string[];
  isLoading: boolean;
  statusFilter: StatusFilterValue;
  filters: MeetingFilterState;
  onStatusFilterChange: (value: StatusFilterValue) => void;
  onFiltersChange: (
    next:
      | MeetingFilterState
      | ((prev: MeetingFilterState) => MeetingFilterState)
  ) => void;
  onClearAllFilters: () => void;
  onViewMeeting: (meeting: Meeting) => void;
  onEditMeeting: (meeting: Meeting) => void;
  onDeleteMeeting: (meeting: Meeting) => void;
  onOpenCreate: () => void;
  onOpenUpload: () => void;
}

const FILTER_OPTIONS: Array<{ value: StatusFilterValue; label: string }> = [
  { value: "all", label: "All" },
  { value: "uploaded", label: "Uploaded" },
  { value: "pending", label: "Pending" },
  { value: "processing", label: "Processing" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
];

const DATE_PRESET_OPTIONS: Array<{ value: DateFilterPreset; label: string }> = [
  { value: "all", label: "Any date" },
  { value: "today", label: "Today" },
  { value: "last_7_days", label: "Last 7 days" },
  { value: "last_30_days", label: "Last 30 days" },
  { value: "custom", label: "Custom range" },
];

/**
 * Clean Fireflies-inspired Meetings Library table featuring:
 * - Search by meeting title or participant name
 * - Composable Date, Participant, and Status filters with one-click reset
 * - Recency sorting (newest first by default)
 * - Participant avatar initials + clean names, duration, recording info, and row actions
 */
export function MeetingList({
  meetings,
  availableParticipants,
  isLoading,
  statusFilter,
  filters,
  onStatusFilterChange,
  onFiltersChange,
  onClearAllFilters,
  onViewMeeting,
  onEditMeeting,
  onDeleteMeeting,
  onOpenCreate,
  onOpenUpload,
}: MeetingListProps) {
  const filtersActive = hasActiveMeetingFilters(filters, statusFilter);

  return (
    <section className="overflow-hidden rounded-xl border border-[#EAECEF] bg-white">
      {/* Header & Status Tabs */}
      <div className="flex flex-col gap-3 border-b border-[#EAECEF] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-baseline gap-2.5">
            <h2 className="text-[15px] font-semibold text-[#111827]">Meetings</h2>
            {!isLoading && (
              <span className="text-xs text-[#6B7280] tabular-nums">
                {meetings.length} {meetings.length === 1 ? "meeting" : "meetings"}
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-[#6B7280]">
            {filters.sortOrder === "desc"
              ? "Sorted newest first by meeting date."
              : "Sorted oldest first by meeting date."}{" "}
            Select any meeting to inspect its transcript, summary, and tasks.
          </p>
        </div>

        <div
          role="tablist"
          aria-label="Filter meetings by status"
          className="flex flex-wrap items-center gap-1 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] p-1"
        >
          {FILTER_OPTIONS.map((option) => {
            const active = statusFilter === option.value;
            return (
              <button
                key={option.value}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onStatusFilterChange(option.value)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  active
                    ? "bg-[#F4F1FF] text-[#6346FF]"
                    : "text-[#6B7280] hover:bg-white hover:text-[#111827]"
                }`}
              >
                {option.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Composable Search, Date, Participant & Recency Filter Toolbar */}
      <div className="flex flex-col gap-2.5 border-b border-[#EAECEF] bg-[#FAFAFC] px-5 py-3">
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Search Input (visible on mobile & desktop inside library) */}
          <label className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9CA3AF]" />
            <input
              type="search"
              value={filters.searchQuery}
              onChange={(event) =>
                onFiltersChange((prev) => ({
                  ...prev,
                  searchQuery: event.target.value,
                }))
              }
              placeholder="Search by title or participant..."
              aria-label="Search meetings by title or participant"
              className="h-8 w-full rounded-lg border border-[#EAECEF] bg-white pl-8 pr-7 text-xs text-[#111827] placeholder:text-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
            />
            {filters.searchQuery && (
              <button
                type="button"
                onClick={() =>
                  onFiltersChange((prev) => ({ ...prev, searchQuery: "" }))
                }
                aria-label="Clear search query"
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#9CA3AF] hover:text-[#374151] cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </label>

          {/* Date Preset Filter */}
          <div className="relative flex items-center">
            <Calendar className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#6B7280]" />
            <select
              aria-label="Filter meetings by date"
              value={filters.datePreset}
              onChange={(event) => {
                const nextPreset = event.target.value as DateFilterPreset;
                onFiltersChange((prev) => ({
                  ...prev,
                  datePreset: nextPreset,
                  dateFrom: nextPreset === "custom" ? prev.dateFrom : "",
                  dateTo: nextPreset === "custom" ? prev.dateTo : "",
                }));
              }}
              className="h-8 appearance-none rounded-lg border border-[#EAECEF] bg-white pl-8 pr-8 text-xs font-medium text-[#374151] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15 cursor-pointer"
            >
              {DATE_PRESET_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-[#6B7280]" />
          </div>

          {/* Participant Filter */}
          <div className="relative flex items-center">
            <Users className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#6B7280]" />
            <select
              aria-label="Filter meetings by participant"
              value={filters.participant}
              onChange={(event) =>
                onFiltersChange((prev) => ({
                  ...prev,
                  participant: event.target.value,
                }))
              }
              className="h-8 max-w-[200px] appearance-none rounded-lg border border-[#EAECEF] bg-white pl-8 pr-8 text-xs font-medium text-[#374151] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15 cursor-pointer"
            >
              <option value="">All participants</option>
              {availableParticipants.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-[#6B7280]" />
          </div>

          {/* Recency Sort Control */}
          <button
            type="button"
            onClick={() =>
              onFiltersChange((prev) => ({
                ...prev,
                sortOrder: prev.sortOrder === "desc" ? "asc" : "desc",
              }))
            }
            aria-label={`Sort meetings by date (${filters.sortOrder === "desc" ? "newest first" : "oldest first"})`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-2.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap shrink-0 cursor-pointer"
          >
            <ArrowDownUp className="h-3.5 w-3.5 text-[#6B7280]" />
            <span>{filters.sortOrder === "desc" ? "Newest first" : "Oldest first"}</span>
          </button>

          {/* Clear All Filters */}
          {filtersActive && (
            <button
              type="button"
              onClick={onClearAllFilters}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-[#6346FF] transition-colors hover:bg-[#F4F1FF] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Clear filters</span>
            </button>
          )}
        </div>

        {/* Custom Date Range Inputs (shown only when Custom range selected) */}
        {filters.datePreset === "custom" && (
          <div className="flex flex-wrap items-center gap-2.5 pt-1 text-xs text-[#4B5563]">
            <label className="flex items-center gap-1.5">
              <span>From</span>
              <input
                type="date"
                value={filters.dateFrom}
                onChange={(event) =>
                  onFiltersChange((prev) => ({
                    ...prev,
                    dateFrom: event.target.value,
                  }))
                }
                aria-label="Filter from date"
                className="rounded-lg border border-[#EAECEF] bg-white px-2.5 py-1 text-xs text-[#111827] tabular-nums focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
              />
            </label>
            <label className="flex items-center gap-1.5">
              <span>To</span>
              <input
                type="date"
                value={filters.dateTo}
                onChange={(event) =>
                  onFiltersChange((prev) => ({
                    ...prev,
                    dateTo: event.target.value,
                  }))
                }
                aria-label="Filter to date"
                className="rounded-lg border border-[#EAECEF] bg-white px-2.5 py-1 text-xs text-[#111827] tabular-nums focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
              />
            </label>
          </div>
        )}
      </div>

      {/* Loading Skeleton */}
      {isLoading ? (
        <div className="divide-y divide-[#F1F2F6]">
          {[0, 1, 2, 3].map((row) => (
            <div
              key={row}
              className="flex animate-pulse items-center justify-between gap-4 px-5 py-4"
            >
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 rounded-lg bg-[#F3F4F6]" />
                <div>
                  <div className="h-4 w-48 rounded bg-[#EAECEF]" />
                  <div className="mt-2 h-3 w-32 rounded bg-[#F3F4F6]" />
                </div>
              </div>
              <div className="h-6 w-20 rounded bg-[#F3F4F6]" />
            </div>
          ))}
        </div>
      ) : meetings.length === 0 ? (
        /* Empty State */
        <div className="px-6 py-14 text-center">
          <div className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-xl bg-[#F4F1FF] text-[#6346FF]">
            <Calendar className="h-5 w-5" />
          </div>
          <h3 className="mt-4 text-base font-semibold text-[#111827]">
            {filtersActive
              ? "No meetings match your current filters"
              : "Looks like you haven't added a meeting yet"}
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-[#6B7280]">
            {filtersActive
              ? "Try broadening your search, changing the date range, or clearing active filters to view all meetings."
              : "Upload an audio or video recording, or create a meeting entry to start organizing your conversations."}
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            {filtersActive ? (
              <button
                type="button"
                onClick={onClearAllFilters}
                className="inline-flex items-center gap-2 rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-sm font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
              >
                <RotateCcw className="h-4 w-4" />
                <span>Clear All Filters</span>
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={onOpenUpload}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#6346FF] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#5235F0] cursor-pointer"
                >
                  <Upload className="h-4 w-4" />
                  <span>Upload Recording</span>
                </button>
                <button
                  type="button"
                  onClick={onOpenCreate}
                  className="inline-flex items-center gap-2 rounded-lg border border-[#EAECEF] bg-white px-4 py-2 text-sm font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
                >
                  <Plus className="h-4 w-4" />
                  <span>Create Meeting</span>
                </button>
              </>
            )}
          </div>
        </div>
      ) : (
        /* Populated Responsive Fireflies-Style Library Table */
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#EAECEF] bg-[#FAFAFC] text-xs font-medium text-[#6B7280]">
                <th className="px-5 py-3">Meeting</th>
                <th className="px-4 py-3">Participants</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F2F6]">
              {meetings.map((meeting) => {
                const participants = meeting.participants ?? [];
                const visibleParticipants = participants.slice(0, 2);
                const overflowCount = Math.max(0, participants.length - 2);

                return (
                  <tr
                    key={meeting.id}
                    className="group transition-colors hover:bg-[#FAFAFC]"
                  >
                    <td className="max-w-[280px] px-5 py-3.5">
                      <button
                        type="button"
                        onClick={() => onViewMeeting(meeting)}
                        className="flex w-full items-start gap-3 text-left cursor-pointer"
                      >
                        <span
                          className={`mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                            meeting.file_type === "video"
                              ? "bg-[#EFF6FF] text-[#2563EB]"
                              : meeting.file_type === "audio"
                                ? "bg-[#F4F1FF] text-[#6346FF]"
                                : "bg-[#F3F4F6] text-[#6B7280]"
                          }`}
                        >
                          {meeting.file_type === "video" ? (
                            <FileVideo className="h-4 w-4" />
                          ) : meeting.file_type === "audio" ? (
                            <FileAudio className="h-4 w-4" />
                          ) : (
                            <FileText className="h-4 w-4" />
                          )}
                        </span>
                        <span className="min-w-0">
                          <span className="flex items-center gap-2">
                            <span className="truncate font-medium text-[#111827] group-hover:text-[#6346FF]">
                              {meeting.title}
                            </span>
                            {meeting.source_type === "demo" ? (
                              <span className="shrink-0 rounded-full bg-[#F4F1FF] px-2 py-0.5 text-[10px] font-medium text-[#6346FF]">
                                Demo
                              </span>
                            ) : meeting.source_type === "upload" ? (
                              <span className="shrink-0 rounded-full bg-[#EFF6FF] px-2 py-0.5 text-[10px] font-medium text-[#1D4ED8]">
                                Uploaded
                              </span>
                            ) : null}
                          </span>
                          <span className="mt-0.5 block truncate text-xs text-[#6B7280] tabular-nums">
                            {meeting.has_recording
                              ? `${meeting.file_type === "video" ? "Video" : "Audio"} · ${formatFileSize(meeting.file_size)}`
                              : meeting.description ||
                                (meeting.source_type === "demo"
                                  ? "Seeded demo meeting"
                                  : "Manual meeting entry")}
                          </span>
                        </span>
                      </button>
                    </td>

                    <td className="max-w-[220px] px-4 py-3.5">
                      {participants.length > 0 ? (
                        <div className="flex items-center gap-2">
                          <div className="flex -space-x-1.5 shrink-0" aria-hidden="true">
                            {visibleParticipants.map((name) => (
                              <span
                                key={name}
                                className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-white bg-[#F4F1FF] text-[10px] font-semibold text-[#6346FF]"
                              >
                                {getParticipantInitials(name)}
                              </span>
                            ))}
                          </div>
                          <span
                            className="truncate text-xs text-[#4B5563]"
                            title={participants.join(", ")}
                          >
                            {visibleParticipants.join(", ")}
                            {overflowCount > 0 ? ` +${overflowCount}` : ""}
                          </span>
                        </div>
                      ) : (
                        <span className="text-xs text-[#9CA3AF]">—</span>
                      )}
                    </td>

                    <td className="whitespace-nowrap px-4 py-3.5 text-xs text-[#4B5563] tabular-nums">
                      {formatMeetingDate(meeting.meeting_date)}
                    </td>

                    <td className="whitespace-nowrap px-4 py-3.5 text-xs text-[#4B5563] tabular-nums">
                      {formatDuration(meeting.duration)}
                    </td>

                    <td className="whitespace-nowrap px-4 py-3.5">
                      <MeetingStatusBadge status={meeting.status} />
                    </td>

                    <td className="whitespace-nowrap px-5 py-3.5 text-right">
                      <div className="inline-flex items-center justify-end gap-1">
                        <button
                          type="button"
                          onClick={() => onViewMeeting(meeting)}
                          title="View meeting details"
                          aria-label={`View ${meeting.title}`}
                          className="rounded-md p-1.5 text-[#6B7280] transition-colors hover:bg-[#F4F1FF] hover:text-[#6346FF] cursor-pointer"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onEditMeeting(meeting)}
                          title="Edit meeting"
                          aria-label={`Edit ${meeting.title}`}
                          className="rounded-md p-1.5 text-[#6B7280] transition-colors hover:bg-[#F3F4F6] hover:text-[#111827] cursor-pointer"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteMeeting(meeting)}
                          title="Delete meeting"
                          aria-label={`Delete ${meeting.title}`}
                          className="rounded-md p-1.5 text-[#6B7280] transition-colors hover:bg-[#FEF2F2] hover:text-[#DC2626] cursor-pointer"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
