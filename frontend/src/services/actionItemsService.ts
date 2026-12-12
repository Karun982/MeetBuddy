import { apiRequest } from "../lib/api";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemDeleteResponse,
  ActionItemExtractionResponse,
  ActionItemFilters,
  ActionItemListResponse,
  ActionItemUpdateRequest,
} from "../types/api";

const AI_EXTRACTION_TIMEOUT_MS = 65000;

/**
 * Frontend API service layer for Phase 6 Action Item Detection & Task Management.
 *
 * All Gemini extraction runs strictly on the FastAPI backend; the browser
 * communicates only with MeetBuddy's authenticated `/api/v1` endpoints.
 */

export function extractMeetingActionItems(
  meetingId: string,
  accessToken: string
): Promise<ActionItemExtractionResponse> {
  return apiRequest<ActionItemExtractionResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/action-items/extract`,
    {
      method: "POST",
      accessToken,
      timeoutMs: AI_EXTRACTION_TIMEOUT_MS,
    }
  );
}

export function fetchMeetingActionItems(
  meetingId: string,
  accessToken: string
): Promise<ActionItemListResponse> {
  return apiRequest<ActionItemListResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/action-items`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function fetchActionItems(
  accessToken: string,
  filters: ActionItemFilters = {}
): Promise<ActionItemListResponse> {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.priority) params.set("priority", filters.priority);
  if (filters.assignee && filters.assignee.trim()) {
    params.set("assignee", filters.assignee.trim());
  }
  if (filters.meeting_id) params.set("meeting_id", filters.meeting_id);
  if (filters.due_date) params.set("due_date", filters.due_date);
  if (filters.due_before) params.set("due_before", filters.due_before);
  if (filters.due_after) params.set("due_after", filters.due_after);
  if (filters.overdue) params.set("overdue", "true");
  if (filters.no_due_date) params.set("no_due_date", "true");

  const query = params.toString();
  const path = query ? `/action-items?${query}` : "/action-items";

  return apiRequest<ActionItemListResponse>(path, {
    method: "GET",
    accessToken,
  });
}

export function createActionItem(
  payload: ActionItemCreateRequest,
  accessToken: string
): Promise<ActionItem> {
  return apiRequest<ActionItem>("/action-items", {
    method: "POST",
    body: JSON.stringify(payload),
    accessToken,
  });
}

export function updateActionItem(
  taskId: string,
  payload: ActionItemUpdateRequest,
  accessToken: string
): Promise<ActionItem> {
  return apiRequest<ActionItem>(
    `/action-items/${encodeURIComponent(taskId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
      accessToken,
    }
  );
}

export function deleteActionItem(
  taskId: string,
  accessToken: string
): Promise<ActionItemDeleteResponse> {
  return apiRequest<ActionItemDeleteResponse>(
    `/action-items/${encodeURIComponent(taskId)}`,
    {
      method: "DELETE",
      accessToken,
    }
  );
}
