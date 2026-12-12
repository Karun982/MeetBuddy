"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import {
  createActionItem,
  deleteActionItem,
  extractMeetingActionItems,
  fetchActionItems,
  updateActionItem,
} from "../../services/actionItemsService";
import { fetchMeetings } from "../../services/meetingService";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemFilters,
  ActionItemOverviewCounts,
  ActionItemPriority,
  ActionItemStatus,
  ActionItemUpdateRequest,
  Meeting,
} from "../../types/api";
import {
  DueDatePreset,
  TasksDashboardFilterState,
  TasksDashboardView,
} from "./TasksDashboardView";

interface TasksDashboardContainerProps {
  onNavigate?: (path: string) => void;
  onLoggedOut: () => void;
}

const DEFAULT_OVERVIEW: ActionItemOverviewCounts = {
  total: 0,
  pending: 0,
  in_progress: 0,
  completed: 0,
};

const DEFAULT_FILTERS: TasksDashboardFilterState = {
  status: "all",
  priority: "all",
  duePreset: "all",
  specificDueDate: "",
  assignee: "",
  meetingId: "",
};

/** Formats a local Date into YYYY-MM-DD for due-date query filters. */
function toLocalIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/** Converts UI filter controls into Phase 6 `/api/v1/action-items` query parameters. */
function buildApiFilters(
  filters: TasksDashboardFilterState,
  debouncedAssignee: string
): ActionItemFilters {
  const query: ActionItemFilters = {};

  if (filters.status !== "all") {
    query.status = filters.status;
  }
  if (filters.priority !== "all") {
    query.priority = filters.priority;
  }
  if (debouncedAssignee.trim()) {
    query.assignee = debouncedAssignee.trim();
  }
  if (filters.meetingId) {
    query.meeting_id = filters.meetingId;
  }

  const today = new Date();
  const todayIso = toLocalIsoDate(today);

  if (filters.duePreset === "overdue") {
    query.overdue = true;
  } else if (filters.duePreset === "today") {
    query.due_date = todayIso;
  } else if (filters.duePreset === "next_7_days") {
    const plus7 = new Date(today);
    plus7.setDate(plus7.getDate() + 7);
    query.due_after = todayIso;
    query.due_before = toLocalIsoDate(plus7);
  } else if (filters.duePreset === "no_due_date") {
    query.no_due_date = true;
  } else if (filters.duePreset === "specific" && filters.specificDueDate) {
    query.due_date = filters.specificDueDate;
  }

  return query;
}

/**
 * Stateful container for the centralized `/tasks` To-Do dashboard.
 * Synchronizes filters, overview metrics, meeting associations, and task CRUD
 * with MeetBuddy's `/api/v1/action-items` endpoints.
 */
export function TasksDashboardContainer({
  onNavigate,
  onLoggedOut,
}: TasksDashboardContainerProps) {
  const { user, withFreshToken, logout } = useAuth();
  const toast = useToast();

  const [items, setItems] = useState<ActionItem[]>([]);
  const [overview, setOverview] =
    useState<ActionItemOverviewCounts>(DEFAULT_OVERVIEW);
  const [totalMatching, setTotalMatching] = useState(0);
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [filters, setFilters] =
    useState<TasksDashboardFilterState>(DEFAULT_FILTERS);
  const [debouncedAssignee, setDebouncedAssignee] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isExtracting, setIsExtracting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Debounce assignee text input to avoid redundant requests while typing.
  useEffect(() => {
    const handle = window.setTimeout(() => {
      setDebouncedAssignee(filters.assignee);
    }, 250);
    return () => window.clearTimeout(handle);
  }, [filters.assignee]);

  // Load user's meetings once so users can filter or link manual tasks to a meeting.
  useEffect(() => {
    if (!user) return;
    let active = true;
    void withFreshToken((token) => fetchMeetings(token))
      .then((res) => {
        if (active) {
          setMeetings(res.meetings);
        }
      })
      .catch(() => {
        // Meeting list is supplementary; tasks dashboard still works without it.
      });
    return () => {
      active = false;
    };
  }, [user, withFreshToken]);

  const loadTasks = useCallback(async () => {
    if (!user) return;
    setIsLoading(true);
    setError(null);
    try {
      const apiFilters = buildApiFilters(filters, debouncedAssignee);
      const response = await withFreshToken((token) =>
        fetchActionItems(token, apiFilters)
      );
      setItems(response.items);
      setTotalMatching(response.total);
      setOverview(response.overview);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load your tasks. Please try again."
      );
    } finally {
      setIsLoading(false);
    }
  }, [user, filters, debouncedAssignee, withFreshToken]);

  useEffect(() => {
    void loadTasks();
  }, [loadTasks]);

  const handleCreateTask = async (payload: ActionItemCreateRequest) => {
    await withFreshToken((token) => createActionItem(payload, token));
    toast.success("Task created", `"${payload.title}" was added to your tasks.`);
    await loadTasks();
  };

  const handleUpdateTask = async (
    taskId: string,
    payload: ActionItemUpdateRequest
  ) => {
    await withFreshToken((token) => updateActionItem(taskId, payload, token));
    toast.success("Task updated");
    await loadTasks();
  };

  const handleStatusChange = async (
    taskId: string,
    nextStatus: ActionItemStatus
  ) => {
    setError(null);
    try {
      await withFreshToken((token) =>
        updateActionItem(taskId, { status: nextStatus }, token)
      );
      toast.success(
        nextStatus === "completed" ? "Task completed" : "Task status updated"
      );
      await loadTasks();
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not update task status. Please try again.";
      setError(msg);
      toast.error("Could not update status", msg);
    }
  };

  const handleDeleteTask = async (taskId: string) => {
    setError(null);
    try {
      await withFreshToken((token) => deleteActionItem(taskId, token));
      toast.success("Task deleted");
      await loadTasks();
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not delete task. Please try again.";
      setError(msg);
      toast.error("Could not delete task", msg);
    }
  };

  const handleExtractFromMeeting = async (meetingId: string) => {
    if (!meetingId || isExtracting) return;
    setIsExtracting(true);
    setError(null);
    try {
      const result = await withFreshToken((token) =>
        extractMeetingActionItems(meetingId, token)
      );
      await loadTasks();
      toast.success(
        "AI action items extracted",
        result.created_count > 0
          ? `Added ${result.created_count} new task(s).`
          : "No new tasks found (duplicates skipped)."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not extract action items from this meeting.";
      toast.error("AI extraction failed", msg);
    } finally {
      setIsExtracting(false);
    }
  };

  if (!user) {
    return null;
  }

  return (
    <TasksDashboardView
      user={user}
      items={items}
      overview={overview}
      totalMatching={totalMatching}
      meetings={meetings}
      filters={filters}
      isLoading={isLoading}
      isExtracting={isExtracting}
      error={error}
      onStatusFilterChange={(status) =>
        setFilters((prev) => ({ ...prev, status }))
      }
      onPriorityFilterChange={(priority: ActionItemPriority | "all") =>
        setFilters((prev) => ({ ...prev, priority }))
      }
      onDuePresetChange={(duePreset: DueDatePreset) =>
        setFilters((prev) => ({
          ...prev,
          duePreset,
          specificDueDate:
            duePreset === "specific" ? prev.specificDueDate : "",
        }))
      }
      onSpecificDueDateChange={(specificDueDate) =>
        setFilters((prev) => ({ ...prev, specificDueDate }))
      }
      onAssigneeFilterChange={(assignee) =>
        setFilters((prev) => ({ ...prev, assignee }))
      }
      onMeetingFilterChange={(meetingId) =>
        setFilters((prev) => ({ ...prev, meetingId }))
      }
      onResetFilters={() => {
        setFilters(DEFAULT_FILTERS);
        setDebouncedAssignee("");
      }}
      onCreateTask={handleCreateTask}
      onExtractFromMeeting={handleExtractFromMeeting}
      onUpdateTask={handleUpdateTask}
      onStatusChange={handleStatusChange}
      onDeleteTask={handleDeleteTask}
      onRetry={() => void loadTasks()}
      onNavigate={onNavigate}
      onLogout={async () => {
        await logout();
        onLoggedOut();
      }}
    />
  );
}
