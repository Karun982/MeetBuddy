/// <reference types="node" />
/**
 * Phase 6 automated frontend tests for Action Items & Centralized Tasks Dashboard.
 *
 * Verifies:
 * 1. MeetingActionItemsPanelContent rendering (AI & manual tasks, metadata, quotes).
 * 2. Loading, extracting, notice banner, and accessible error alert states.
 * 3. Disabled AI extraction with guidance when transcript is missing, while Add Task stays active.
 * 4. Extract Action Items & Add Task callback triggers and disabled state while extracting.
 * 5. TasksDashboardContent overview counts, filter controls, clickable meeting links, and callbacks.
 * 6. Filtered empty state vs. global empty state.
 * 7. Due date & transcript timestamp formatter helpers.
 *
 * Run with:
 *   npx tsx --test frontend/tests/actionItems.test.tsx
 */

import assert from "node:assert/strict";
import test from "node:test";
import React, { ReactElement, ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  formatDueDate,
  formatSourceTimestamp,
  isDueDateOverdue,
} from "../src/components/action-items/formatters";
import {
  MeetingActionItemsPanelContent,
  MeetingActionItemsPanelContentProps,
} from "../src/components/action-items/MeetingActionItemsPanel";
import {
  TasksDashboardContent,
  TasksDashboardContentProps,
} from "../src/components/action-items/TasksDashboardView";
import { ActionItem, Meeting } from "../src/types/api";

const SAMPLE_AI_TASK: ActionItem = {
  id: "aaaa1111-1111-1111-1111-111111111111",
  meeting_id: "mmmm1111-1111-1111-1111-111111111111",
  meeting_title: "Q4 Release Planning",
  user_id: "uuuu1111-1111-1111-1111-111111111111",
  title: "Prepare the project proposal",
  description: "Share the revised Q4 proposal deck with engineering leads.",
  assignee: "Rahul",
  assignee_user_id: null,
  due_date: "2026-12-15",
  priority: "high",
  status: "pending",
  source_type: "ai_generated",
  source_speaker: "Rahul",
  source_timestamp: 125.5,
  source_context: "I will prepare the updated proposal by Tuesday.",
  created_at: "2026-12-12T10:00:00Z",
  updated_at: "2026-12-12T10:00:00Z",
};

const SAMPLE_MANUAL_TASK: ActionItem = {
  id: "bbbb2222-2222-2222-2222-222222222222",
  meeting_id: null,
  meeting_title: null,
  user_id: "uuuu1111-1111-1111-1111-111111111111",
  title: "Review database migration checklist",
  description: null,
  assignee: null,
  assignee_user_id: null,
  due_date: null,
  priority: "low",
  status: "completed",
  source_type: "manual",
  source_speaker: null,
  source_timestamp: null,
  source_context: null,
  created_at: "2026-12-12T11:00:00Z",
  updated_at: "2026-12-12T11:00:00Z",
};

const SAMPLE_MEETING: Meeting = {
  id: "mmmm1111-1111-1111-1111-111111111111",
  user_id: "uuuu1111-1111-1111-1111-111111111111",
  title: "Q4 Release Planning",
  description: "Quarterly alignment",
  meeting_date: "2026-12-12T10:00:00Z",
  duration: 1800,
  participants: [],
  source_type: "upload",
  original_filename: "release.mp3",
  file_type: "audio",
  file_size: 2048000,
  status: "completed",
  has_recording: true,
  created_at: "2026-12-12T10:00:00Z",
  updated_at: "2026-12-12T10:00:00Z",
};

function makePanelProps(
  overrides: Partial<MeetingActionItemsPanelContentProps> = {}
): MeetingActionItemsPanelContentProps {
  return {
    hasRecording: true,
    transcriptionStatus: "completed",
    hasCompletedTranscript: true,
    items: [],
    isLoading: false,
    isExtracting: false,
    error: null,
    extractionNotice: null,
    onExtractActionItems: async () => {},
    onOpenCreate: () => {},
    onEditItem: () => {},
    onStatusChange: async () => {},
    onDeleteTask: async () => {},
    ...overrides,
  };
}

function makeDashboardProps(
  overrides: Partial<TasksDashboardContentProps> = {}
): TasksDashboardContentProps {
  return {
    items: [SAMPLE_AI_TASK, SAMPLE_MANUAL_TASK],
    overview: {
      total: 4,
      pending: 2,
      in_progress: 1,
      completed: 1,
    },
    totalMatching: 2,
    meetings: [SAMPLE_MEETING],
    filters: {
      status: "all",
      priority: "all",
      duePreset: "all",
      specificDueDate: "",
      assignee: "",
      meetingId: "",
    },
    isLoading: false,
    error: null,
    onStatusFilterChange: () => {},
    onPriorityFilterChange: () => {},
    onDuePresetChange: () => {},
    onSpecificDueDateChange: () => {},
    onAssigneeFilterChange: () => {},
    onMeetingFilterChange: () => {},
    onResetFilters: () => {},
    onOpenCreateModal: () => {},
    onEditItem: () => {},
    onStatusChange: async () => {},
    onDeleteItem: async () => {},
    onNavigateMeeting: () => {},
    onRetry: () => {},
    ...overrides,
  };
}

function findElementsByTag<P = Record<string, unknown>>(
  node: ReactNode,
  tag: string
): ReactElement<P>[] {
  const results: ReactElement<P>[] = [];

  function walk(current: ReactNode): void {
    if (!current || typeof current !== "object") return;
    if (Array.isArray(current)) {
      current.forEach(walk);
      return;
    }
    if (React.isValidElement(current)) {
      if (current.type === tag) {
        results.push(current as ReactElement<P>);
      }
      const props = current.props as { children?: ReactNode };
      if (props && props.children !== undefined) {
        walk(props.children);
      }
    }
  }

  walk(node);
  return results;
}

test("MeetingActionItemsPanelContent renders AI and manual tasks with metadata and transcript context", () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MeetingActionItemsPanelContent,
      makePanelProps({ items: [SAMPLE_AI_TASK, SAMPLE_MANUAL_TASK] })
    )
  );

  assert.match(html, /Action Items/);
  assert.match(html, /2 tasks/);
  assert.match(html, /1 pending/);
  assert.match(html, /1 completed/);
  assert.match(html, /Prepare the project proposal/);
  assert.match(html, /Rahul/);
  assert.match(html, /High priority/);
  assert.match(html, /AI extracted/);
  assert.match(html, /\[02:05\]/);
  assert.match(html, /I will prepare the updated proposal by Tuesday\./);
  assert.match(html, /Review database migration checklist/);
  assert.match(html, /Unassigned/);
  assert.match(html, /No due date/);
  assert.match(html, /Manual/);
});

test("MeetingActionItemsPanelContent renders loading, extracting, notice, and error states", () => {
  const loadingHtml = renderToStaticMarkup(
    React.createElement(
      MeetingActionItemsPanelContent,
      makePanelProps({ isLoading: true, items: [] })
    )
  );
  assert.match(loadingHtml, /animate-pulse/);

  const extractingHtml = renderToStaticMarkup(
    React.createElement(
      MeetingActionItemsPanelContent,
      makePanelProps({ isExtracting: true, items: [] })
    )
  );
  assert.match(extractingHtml, /Extracting\.\.\./);
  assert.match(extractingHtml, /Scanning transcript for action items\.\.\./);

  const feedbackHtml = renderToStaticMarkup(
    React.createElement(
      MeetingActionItemsPanelContent,
      makePanelProps({
        extractionNotice: "Added 2 new action items (1 duplicate skipped).",
        error: "Gemini temporarily unavailable.",
      })
    )
  );
  assert.match(feedbackHtml, /Added 2 new action items \(1 duplicate skipped\)\./);
  assert.match(feedbackHtml, /role="alert"/);
  assert.match(feedbackHtml, /Gemini temporarily unavailable\./);
});

test("MeetingActionItemsPanelContent disables AI extraction when transcript is missing but keeps Add Task active", () => {
  let addCalls = 0;
  let extractCalls = 0;

  const tree = MeetingActionItemsPanelContent(
    makePanelProps({
      hasRecording: true,
      transcriptionStatus: "none",
      hasCompletedTranscript: false,
      onOpenCreate: () => {
        addCalls += 1;
      },
      onExtractActionItems: async () => {
        extractCalls += 1;
      },
    })
  );

  const html = renderToStaticMarkup(tree);
  assert.match(html, /AI extraction requires a completed transcript/);

  const buttons = findElementsByTag<{
    disabled?: boolean;
    onClick?: () => void;
  }>(tree, "button");
  // First button: Add Task (enabled); Second button: Extract Action Items (disabled)
  assert.equal(buttons.length, 2);
  assert.notEqual(buttons[0].props.disabled, true);
  assert.equal(buttons[1].props.disabled, true);

  buttons[0].props.onClick?.();
  assert.equal(addCalls, 1);
  assert.equal(extractCalls, 0);
});

test("MeetingActionItemsPanelContent triggers extraction when transcript is ready and disables while busy", () => {
  let extractCalls = 0;

  const readyTree = MeetingActionItemsPanelContent(
    makePanelProps({
      hasCompletedTranscript: true,
      onExtractActionItems: async () => {
        extractCalls += 1;
      },
    })
  );
  const readyButtons = findElementsByTag<{
    disabled?: boolean;
    onClick?: () => void;
  }>(readyTree, "button");
  assert.equal(readyButtons[1].props.disabled, false);
  readyButtons[1].props.onClick?.();
  assert.equal(extractCalls, 1);

  const busyTree = MeetingActionItemsPanelContent(
    makePanelProps({
      hasCompletedTranscript: true,
      isExtracting: true,
    })
  );
  const busyButtons = findElementsByTag<{ disabled?: boolean }>(busyTree, "button");
  assert.equal(busyButtons[1].props.disabled, true);
});

test("TasksDashboardContent renders overview counts, meeting links, filters, and invokes callbacks", () => {
  let selectedStatus: string | null = null;
  let selectedPriority: string | null = null;
  let selectedDuePreset: string | null = null;
  let createOpened = 0;

  const tree = TasksDashboardContent(
    makeDashboardProps({
      onStatusFilterChange: (s) => {
        selectedStatus = s;
      },
      onPriorityFilterChange: (p) => {
        selectedPriority = p;
      },
      onDuePresetChange: (d) => {
        selectedDuePreset = d;
      },
      onOpenCreateModal: () => {
        createOpened += 1;
      },
    })
  );

  const html = renderToStaticMarkup(tree);
  assert.match(html, /Tasks &amp; Action Items/);
  assert.match(html, /Total Tasks/);
  assert.match(html, /In Progress/);
  assert.match(html, /Q4 Release Planning/);
  assert.match(html, /Prepare the project proposal/);
  assert.match(html, /2 tasks/);

  // Click New Task header button + Pending overview card
  const buttons = findElementsByTag<{ onClick?: () => void; role?: string }>(
    tree,
    "button"
  );
  buttons[0].props.onClick?.(); // New Task button
  assert.equal(createOpened, 1);

  buttons[2].props.onClick?.(); // Pending overview card
  assert.equal(selectedStatus, "pending");

  // Trigger priority and due-date filter dropdowns
  const selects = findElementsByTag<{
    id?: string;
    onChange?: (e: { target: { value: string } }) => void;
  }>(tree, "select");
  const prioritySelect = selects.find((s) => s.props.id === "tasks-filter-priority");
  const dueSelect = selects.find((s) => s.props.id === "tasks-filter-due");
  assert.ok(prioritySelect);
  assert.ok(dueSelect);

  prioritySelect.props.onChange?.({ target: { value: "high" } });
  dueSelect.props.onChange?.({ target: { value: "overdue" } });
  assert.equal(selectedPriority, "high");
  assert.equal(selectedDuePreset, "overdue");
});

test("TasksDashboardContent renders distinct filtered empty state vs. global empty state", () => {
  let resetCalls = 0;
  const filteredTree = TasksDashboardContent(
    makeDashboardProps({
      items: [],
      totalMatching: 0,
      filters: {
        status: "in_progress",
        priority: "high",
        duePreset: "all",
        specificDueDate: "",
        assignee: "",
        meetingId: "",
      },
      onResetFilters: () => {
        resetCalls += 1;
      },
    })
  );
  const filteredHtml = renderToStaticMarkup(filteredTree);
  assert.match(filteredHtml, /No tasks match your current filters/);
  assert.match(filteredHtml, /Clear Filters/);

  const clearButtons = findElementsByTag<{ onClick?: () => void }>(
    filteredTree,
    "button"
  );
  clearButtons[clearButtons.length - 1].props.onClick?.();
  assert.equal(resetCalls, 1);

  const emptyHtml = renderToStaticMarkup(
    React.createElement(
      TasksDashboardContent,
      makeDashboardProps({
        items: [],
        totalMatching: 0,
        overview: { total: 0, pending: 0, in_progress: 0, completed: 0 },
      })
    )
  );
  assert.match(emptyHtml, /No tasks yet/);
  assert.match(emptyHtml, /Create Your First Task/);
});

test("action item date and timestamp formatters handle edge cases cleanly", () => {
  assert.equal(formatDueDate(null), "No due date");
  assert.equal(formatSourceTimestamp(null), null);
  assert.equal(formatSourceTimestamp(-1), null);
  assert.equal(formatSourceTimestamp(125.5), "02:05");
  assert.equal(isDueDateOverdue("2000-01-01", "pending"), true);
  assert.equal(isDueDateOverdue("2000-01-01", "completed"), false);
  assert.equal(isDueDateOverdue(null, "pending"), false);
});
