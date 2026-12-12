"use client";

import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  CheckSquare,
  Circle,
  Clock,
  FilterX,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemOverviewCounts,
  ActionItemPriority,
  ActionItemStatus,
  ActionItemUpdateRequest,
  Meeting,
  UserProfile,
} from "../../types/api";
import { WorkspaceShell } from "../workspace/WorkspaceShell";
import { ActionItemFormModal } from "./ActionItemFormModal";
import { ActionItemRow } from "./ActionItemRow";

export type DueDatePreset =
  | "all"
  | "overdue"
  | "today"
  | "next_7_days"
  | "no_due_date"
  | "specific";

export interface TasksDashboardFilterState {
  status: ActionItemStatus | "all";
  priority: ActionItemPriority | "all";
  duePreset: DueDatePreset;
  specificDueDate: string;
  assignee: string;
  meetingId: string;
}

export interface TasksDashboardContentProps {
  items: ActionItem[];
  overview: ActionItemOverviewCounts;
  totalMatching: number;
  meetings: Meeting[];
  filters: TasksDashboardFilterState;
  isLoading: boolean;
  isExtracting?: boolean;
  error: string | null;
  onStatusFilterChange: (status: ActionItemStatus | "all") => void;
  onPriorityFilterChange: (priority: ActionItemPriority | "all") => void;
  onDuePresetChange: (preset: DueDatePreset) => void;
  onSpecificDueDateChange: (isoDate: string) => void;
  onAssigneeFilterChange: (value: string) => void;
  onMeetingFilterChange: (meetingId: string) => void;
  onResetFilters: () => void;
  onOpenCreateModal: () => void;
  selectedExtractMeetingId?: string;
  onSelectExtractMeetingId?: (meetingId: string) => void;
  onExtractFromMeeting?: (meetingId: string) => Promise<void>;
  onEditItem: (item: ActionItem) => void;
  onStatusChange: (taskId: string, nextStatus: ActionItemStatus) => Promise<void>;
  onDeleteItem: (taskId: string) => Promise<void>;
  onNavigateMeeting: (meetingId: string) => void;
  onRetry?: () => void;
}

const STATUS_TABS: Array<{ value: ActionItemStatus | "all"; label: string }> = [
  { value: "all", label: "All" },
  { value: "pending", label: "Pending" },
  { value: "in_progress", label: "In Progress" },
  { value: "completed", label: "Completed" },
];

/**
 * Pure presentation component for the centralized To-Do / Tasks dashboard.
 * Exported separately from `TasksDashboardView` so automated tests can verify
 * overview metrics, filters, task rows, empty states, and errors deterministically.
 */
export function TasksDashboardContent({
  items,
  overview,
  totalMatching,
  meetings,
  filters,
  isLoading,
  isExtracting = false,
  error,
  onStatusFilterChange,
  onPriorityFilterChange,
  onDuePresetChange,
  onSpecificDueDateChange,
  onAssigneeFilterChange,
  onMeetingFilterChange,
  onResetFilters,
  onOpenCreateModal,
  selectedExtractMeetingId = "",
  onSelectExtractMeetingId,
  onExtractFromMeeting,
  onEditItem,
  onStatusChange,
  onDeleteItem,
  onNavigateMeeting,
  onRetry,
}: TasksDashboardContentProps) {
  const activeExtractMeetingId =
    selectedExtractMeetingId || filters.meetingId || meetings[0]?.id || "";

  const hasActiveFilters =
    filters.status !== "all" ||
    filters.priority !== "all" ||
    filters.duePreset !== "all" ||
    Boolean(filters.assignee.trim()) ||
    Boolean(filters.meetingId);

  const overviewCards: Array<{
    key: ActionItemStatus | "all";
    label: string;
    value: number;
    meta: string;
    icon: React.ReactNode;
  }> = [
    {
      key: "all",
      label: "Total Tasks",
      value: overview.total,
      meta: "All meetings & manual tasks",
      icon: <CheckSquare className="h-4 w-4 text-[#6346FF]" />,
    },
    {
      key: "pending",
      label: "Pending",
      value: overview.pending,
      meta: "Waiting to start",
      icon: <Circle className="h-4 w-4 text-[#6B7280]" />,
    },
    {
      key: "in_progress",
      label: "In Progress",
      value: overview.in_progress,
      meta: "Currently underway",
      icon: <Clock className="h-4 w-4 text-[#D97706]" />,
    },
    {
      key: "completed",
      label: "Completed",
      value: overview.completed,
      meta: "Finished tasks",
      icon: <CheckCircle2 className="h-4 w-4 text-[#059669]" />,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
            Tasks &amp; Action Items
          </h1>
          <p className="mt-0.5 text-xs text-[#6B7280]">
            Track commitments extracted from your meetings alongside manual tasks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onExtractFromMeeting && meetings.length > 0 ? (
            <div className="flex items-center gap-1.5">
              <select
                aria-label="Select meeting for AI task extraction"
                value={activeExtractMeetingId}
                disabled={isExtracting}
                onChange={(e) => onSelectExtractMeetingId?.(e.target.value)}
                className="h-8 max-w-[200px] rounded-lg border border-[#EAECEF] bg-white px-2.5 text-xs text-[#374151] focus:border-[#6346FF] focus:outline-none disabled:opacity-60"
              >
                {meetings.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={isExtracting || !activeExtractMeetingId}
                onClick={() => void onExtractFromMeeting(activeExtractMeetingId)}
                className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg border border-[#E6E1FF] bg-[#F4F1FF] px-3 text-xs font-medium text-[#6346FF] transition-colors hover:bg-[#EBE5FF] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap cursor-pointer"
              >
                {isExtracting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                <span>{isExtracting ? "Extracting..." : "Extract AI Tasks"}</span>
              </button>
            </div>
          ) : null}

          <button
            type="button"
            onClick={onOpenCreateModal}
            className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg bg-[#6346FF] px-3.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>New Task</span>
          </button>
        </div>
      </div>

      {/* Task Overview KPI Strip */}
      <section
        aria-label="Task overview"
        className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4"
      >
        {overviewCards.map((card) => {
          const isSelected = filters.status === card.key;
          return (
            <button
              key={card.key}
              type="button"
              onClick={() => onStatusFilterChange(card.key)}
              aria-pressed={isSelected}
              className={`rounded-xl border bg-white p-4 text-left transition-colors cursor-pointer ${
                isSelected
                  ? "border-[#6346FF] ring-1 ring-[#6346FF]/15"
                  : "border-[#EAECEF] hover:border-[#D1D5DB]"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-[#6B7280]">
                  {card.label}
                </span>
                {card.icon}
              </div>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-[#111827] tabular-nums">
                {card.value}
              </p>
              <p className="mt-1 text-xs text-[#6B7280]">{card.meta}</p>
            </button>
          );
        })}
      </section>

      {/* Filter Bar */}
      <section
        aria-label="Task filters"
        className="rounded-xl border border-[#EAECEF] bg-white p-4"
      >
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Status Segmented Tabs */}
          <div
            role="tablist"
            aria-label="Filter tasks by status"
            className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] p-1"
          >
            {STATUS_TABS.map((tab) => {
              const active = filters.status === tab.value;
              return (
                <button
                  key={tab.value}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => onStatusFilterChange(tab.value)}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    active
                      ? "bg-white text-[#6346FF] shadow-xs"
                      : "text-[#4B5563] hover:text-[#111827]"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          {/* Dropdown & Text Filters */}
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="tasks-filter-priority" className="sr-only">
              Filter by priority
            </label>
            <select
              id="tasks-filter-priority"
              value={filters.priority}
              onChange={(e) =>
                onPriorityFilterChange(
                  e.target.value as ActionItemPriority | "all"
                )
              }
              className="h-8 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-2.5 text-xs font-medium text-[#374151] focus:border-[#6346FF] focus:bg-white focus:outline-none cursor-pointer"
            >
              <option value="all">All Priorities</option>
              <option value="high">High Priority</option>
              <option value="medium">Medium Priority</option>
              <option value="low">Low Priority</option>
            </select>

            <label htmlFor="tasks-filter-due" className="sr-only">
              Filter by due date
            </label>
            <select
              id="tasks-filter-due"
              value={filters.duePreset}
              onChange={(e) =>
                onDuePresetChange(e.target.value as DueDatePreset)
              }
              className="h-8 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-2.5 text-xs font-medium text-[#374151] focus:border-[#6346FF] focus:bg-white focus:outline-none cursor-pointer"
            >
              <option value="all">All Due Dates</option>
              <option value="overdue">Overdue</option>
              <option value="today">Due Today</option>
              <option value="next_7_days">Next 7 Days</option>
              <option value="no_due_date">No Due Date</option>
              <option value="specific">Specific Date</option>
            </select>

            {filters.duePreset === "specific" ? (
              <>
                <label htmlFor="tasks-filter-specific-date" className="sr-only">
                  Select specific due date
                </label>
                <input
                  id="tasks-filter-specific-date"
                  type="date"
                  value={filters.specificDueDate}
                  onChange={(e) => onSpecificDueDateChange(e.target.value)}
                  className="h-8 rounded-lg border border-[#EAECEF] bg-white px-2.5 text-xs text-[#111827] tabular-nums focus:border-[#6346FF] focus:outline-none"
                />
              </>
            ) : null}

            {meetings.length > 0 ? (
              <>
                <label htmlFor="tasks-filter-meeting" className="sr-only">
                  Filter by meeting
                </label>
                <select
                  id="tasks-filter-meeting"
                  value={filters.meetingId}
                  onChange={(e) => onMeetingFilterChange(e.target.value)}
                  className="h-8 max-w-[180px] rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-2.5 text-xs font-medium text-[#374151] focus:border-[#6346FF] focus:bg-white focus:outline-none cursor-pointer"
                >
                  <option value="">All Meetings</option>
                  {meetings.map((meeting) => (
                    <option key={meeting.id} value={meeting.id}>
                      {meeting.title}
                    </option>
                  ))}
                </select>
              </>
            ) : null}

            <label htmlFor="tasks-filter-assignee" className="sr-only">
              Filter by assignee
            </label>
            <input
              id="tasks-filter-assignee"
              type="search"
              value={filters.assignee}
              onChange={(e) => onAssigneeFilterChange(e.target.value)}
              placeholder="Filter assignee..."
              className="h-8 w-36 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-2.5 text-xs text-[#111827] placeholder:text-[#9CA3AF] focus:border-[#6346FF] focus:bg-white focus:outline-none"
            />

            {hasActiveFilters ? (
              <button
                type="button"
                onClick={onResetFilters}
                className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-xs font-medium text-[#6B7280] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] cursor-pointer"
              >
                <FilterX className="h-3.5 w-3.5" />
                <span>Clear</span>
              </button>
            ) : null}
          </div>
        </div>
      </section>

      {/* Error Alert */}
      {error ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
          {onRetry ? (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-white px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-50 cursor-pointer"
            >
              <RefreshCw className="h-3 w-3" />
              <span>Retry</span>
            </button>
          ) : null}
        </div>
      ) : null}

      {/* Task List Card */}
      <section
        aria-label="Task list"
        className="rounded-xl border border-[#EAECEF] bg-white"
      >
        <div className="flex items-center justify-between border-b border-[#F1F2F6] px-6 py-3.5">
          <h2 className="text-sm font-semibold text-[#111827]">
            {hasActiveFilters ? "Filtered Tasks" : "All Tasks"}
          </h2>
          <span className="text-xs text-[#6B7280] tabular-nums">
            {totalMatching} {totalMatching === 1 ? "task" : "tasks"}
          </span>
        </div>

        <div className="px-6 py-4">
          {isLoading ? (
            <div className="space-y-3 py-2" aria-busy="true">
              {[0, 1, 2, 3].map((idx) => (
                <div
                  key={idx}
                  className="h-16 animate-pulse rounded-lg bg-[#F5F6F8]"
                />
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#E2E5EC] bg-[#FAFAFC] px-6 py-10 text-center">
              <CheckSquare className="mx-auto h-6 w-6 text-[#9CA3AF]" />
              {hasActiveFilters ? (
                <>
                  <p className="mt-2.5 text-sm font-semibold text-[#111827]">
                    No tasks match your current filters
                  </p>
                  <p className="mx-auto mt-1 max-w-md text-xs text-[#6B7280]">
                    Try widening your status, priority, assignee, or due date
                    filters to see more action items.
                  </p>
                  <button
                    type="button"
                    onClick={onResetFilters}
                    className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3.5 py-1.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
                  >
                    <FilterX className="h-3.5 w-3.5" />
                    <span>Clear Filters</span>
                  </button>
                </>
              ) : (
                <>
                  <p className="mt-2.5 text-sm font-semibold text-[#111827]">
                    No tasks yet
                  </p>
                  <p className="mx-auto mt-1 max-w-md text-xs text-[#6B7280]">
                    Extract action items automatically from any transcribed
                    meeting, or create a manual task right here.
                  </p>
                  <button
                    type="button"
                    onClick={onOpenCreateModal}
                    className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-[#6346FF] px-3.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] cursor-pointer"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Create Your First Task</span>
                  </button>
                </>
              )}
            </div>
          ) : (
            <ul className="divide-y divide-[#F1F2F6]">
              {items.map((item) => (
                <ActionItemRow
                  key={item.id}
                  item={item}
                  showMeetingLink
                  onNavigateMeeting={onNavigateMeeting}
                  onStatusChange={onStatusChange}
                  onEdit={onEditItem}
                  onDelete={onDeleteItem}
                />
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}

export interface TasksDashboardViewProps {
  user: UserProfile;
  items: ActionItem[];
  overview: ActionItemOverviewCounts;
  totalMatching: number;
  meetings: Meeting[];
  filters: TasksDashboardFilterState;
  isLoading: boolean;
  isExtracting?: boolean;
  error: string | null;
  onStatusFilterChange: (status: ActionItemStatus | "all") => void;
  onPriorityFilterChange: (priority: ActionItemPriority | "all") => void;
  onDuePresetChange: (preset: DueDatePreset) => void;
  onSpecificDueDateChange: (isoDate: string) => void;
  onAssigneeFilterChange: (value: string) => void;
  onMeetingFilterChange: (meetingId: string) => void;
  onResetFilters: () => void;
  onCreateTask: (payload: ActionItemCreateRequest) => Promise<void>;
  onExtractFromMeeting?: (meetingId: string) => Promise<void>;
  onUpdateTask: (
    taskId: string,
    payload: ActionItemUpdateRequest
  ) => Promise<void>;
  onStatusChange: (taskId: string, nextStatus: ActionItemStatus) => Promise<void>;
  onDeleteTask: (taskId: string) => Promise<void>;
  onRetry: () => void;
  onNavigate?: (path: string) => void;
  onLogout: () => Promise<void>;
}

/**
 * Full authenticated Tasks Dashboard wrapped in MeetBuddy's shared light
 * `WorkspaceShell` with modal support for manual creation and editing.
 */
export function TasksDashboardView({
  user,
  items,
  overview,
  totalMatching,
  meetings,
  filters,
  isLoading,
  isExtracting = false,
  error,
  onStatusFilterChange,
  onPriorityFilterChange,
  onDuePresetChange,
  onSpecificDueDateChange,
  onAssigneeFilterChange,
  onMeetingFilterChange,
  onResetFilters,
  onCreateTask,
  onExtractFromMeeting,
  onUpdateTask,
  onStatusChange,
  onDeleteTask,
  onRetry,
  onNavigate,
  onLogout,
}: TasksDashboardViewProps) {
  const [modalOpen, setModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<ActionItem | null>(null);
  const [selectedExtractMeetingId, setSelectedExtractMeetingId] = useState("");

  const handleOpenCreate = () => {
    setEditingItem(null);
    setModalOpen(true);
  };

  const handleOpenEdit = (item: ActionItem) => {
    setEditingItem(item);
    setModalOpen(true);
  };

  return (
    <WorkspaceShell
      user={user}
      activeSection="tasks"
      breadcrumb="Tasks"
      onNavigate={onNavigate}
      onLogout={onLogout}
      topActions={
        <button
          type="button"
          onClick={handleOpenCreate}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#6346FF] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] cursor-pointer"
        >
          <Plus className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">New Task</span>
        </button>
      }
    >
      <TasksDashboardContent
        items={items}
        overview={overview}
        totalMatching={totalMatching}
        meetings={meetings}
        filters={filters}
        isLoading={isLoading}
        isExtracting={isExtracting}
        error={error}
        onStatusFilterChange={onStatusFilterChange}
        onPriorityFilterChange={onPriorityFilterChange}
        onDuePresetChange={onDuePresetChange}
        onSpecificDueDateChange={onSpecificDueDateChange}
        onAssigneeFilterChange={onAssigneeFilterChange}
        onMeetingFilterChange={onMeetingFilterChange}
        onResetFilters={onResetFilters}
        onOpenCreateModal={handleOpenCreate}
        selectedExtractMeetingId={selectedExtractMeetingId}
        onSelectExtractMeetingId={setSelectedExtractMeetingId}
        onExtractFromMeeting={onExtractFromMeeting}
        onEditItem={handleOpenEdit}
        onStatusChange={onStatusChange}
        onDeleteItem={onDeleteTask}
        onNavigateMeeting={(meetingId) =>
          onNavigate?.(`/meetings/${meetingId}`)
        }
        onRetry={onRetry}
      />

      <ActionItemFormModal
        isOpen={modalOpen}
        editingItem={editingItem}
        meetings={meetings}
        onClose={() => setModalOpen(false)}
        onCreate={onCreateTask}
        onUpdate={onUpdateTask}
      />
    </WorkspaceShell>
  );
}
