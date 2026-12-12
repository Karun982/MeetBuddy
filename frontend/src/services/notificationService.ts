import { apiRequest } from "../lib/api";
import {
  NotificationActionResponse,
  NotificationListResponse,
  NotificationPreference,
  NotificationPreferenceUpdateRequest,
  NotificationReadResponse,
  NotificationSyncResponse,
} from "../types/api";

/**
 * Frontend API service layer for Phase 9 Notifications & Productivity Alerts.
 */

export function fetchNotifications(
  accessToken: string,
  options?: { unreadOnly?: boolean; limit?: number; offset?: number }
): Promise<NotificationListResponse> {
  const params = new URLSearchParams();
  if (options?.unreadOnly) {
    params.set("unread_only", "true");
  }
  if (options?.limit !== undefined) {
    params.set("limit", String(options.limit));
  }
  if (options?.offset !== undefined) {
    params.set("offset", String(options.offset));
  }
  const query = params.toString();
  return apiRequest<NotificationListResponse>(
    `/notifications${query ? `?${query}` : ""}`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function syncNotificationReminders(
  accessToken: string
): Promise<NotificationSyncResponse> {
  return apiRequest<NotificationSyncResponse>("/notifications/sync-reminders", {
    method: "POST",
    accessToken,
  });
}

export function markNotificationRead(
  notificationId: string,
  accessToken: string
): Promise<NotificationReadResponse> {
  return apiRequest<NotificationReadResponse>(
    `/notifications/${encodeURIComponent(notificationId)}/read`,
    {
      method: "PATCH",
      accessToken,
    }
  );
}

export function markAllNotificationsRead(
  accessToken: string
): Promise<NotificationActionResponse> {
  return apiRequest<NotificationActionResponse>("/notifications/read-all", {
    method: "POST",
    accessToken,
  });
}

export function deleteNotification(
  notificationId: string,
  accessToken: string
): Promise<NotificationActionResponse> {
  return apiRequest<NotificationActionResponse>(
    `/notifications/${encodeURIComponent(notificationId)}`,
    {
      method: "DELETE",
      accessToken,
    }
  );
}

export function fetchNotificationPreferences(
  accessToken: string
): Promise<NotificationPreference> {
  return apiRequest<NotificationPreference>("/notifications/preferences", {
    method: "GET",
    accessToken,
  });
}

export function updateNotificationPreferences(
  payload: NotificationPreferenceUpdateRequest,
  accessToken: string
): Promise<NotificationPreference> {
  return apiRequest<NotificationPreference>("/notifications/preferences", {
    method: "PUT",
    body: JSON.stringify(payload),
    accessToken,
  });
}
