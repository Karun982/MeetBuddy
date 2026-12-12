import { apiFetchBlob, apiRequest, apiUploadWithProgress } from "../lib/api";
import {
  Meeting,
  MeetingCreateRequest,
  MeetingDeleteResponse,
  MeetingListResponse,
  MeetingStatsResponse,
  MeetingStatus,
  MeetingUpdateRequest,
  VexaJoinRequest,
  VexaSyncResponse,
} from "../types/api";

export type MeetingSortOrder = "desc" | "asc";

export interface ListMeetingsOptions {
  status?: MeetingStatus;
  q?: string;
  participant?: string;
  date_from?: string;
  date_to?: string;
  sort_order?: MeetingSortOrder;
}

export interface UploadMeetingRequestPayload {
  file: File;
  title: string;
  description?: string | null;
  meeting_date?: string | null;
  duration?: number | null;
  participants?: string[];
}

/**
 * Frontend API service layer for Phase 3 Meeting Management.
 * Every function accepts the short-lived in-memory JWT `accessToken` supplied
 * via `AuthContext.withFreshToken()` so expired tokens auto-refresh seamlessly.
 */

export function fetchMeetingStats(accessToken: string): Promise<MeetingStatsResponse> {
  return apiRequest<MeetingStatsResponse>("/meetings/stats", {
    method: "GET",
    accessToken,
  });
}

export function fetchMeetings(
  accessToken: string,
  options: ListMeetingsOptions = {}
): Promise<MeetingListResponse> {
  const params = new URLSearchParams();
  if (options.status) {
    params.set("status", options.status);
  }
  if (options.q && options.q.trim().length > 0) {
    params.set("q", options.q.trim());
  }
  if (options.participant && options.participant.trim().length > 0) {
    params.set("participant", options.participant.trim());
  }
  if (options.date_from) {
    params.set("date_from", options.date_from);
  }
  if (options.date_to) {
    params.set("date_to", options.date_to);
  }
  if (options.sort_order) {
    params.set("sort_order", options.sort_order);
  }

  const query = params.toString();
  const endpoint = query ? `/meetings?${query}` : "/meetings";

  return apiRequest<MeetingListResponse>(endpoint, {
    method: "GET",
    accessToken,
  });
}

export function fetchMeetingById(
  meetingId: string,
  accessToken: string
): Promise<Meeting> {
  return apiRequest<Meeting>(`/meetings/${encodeURIComponent(meetingId)}`, {
    method: "GET",
    accessToken,
  });
}

export function createMeetingRecord(
  payload: MeetingCreateRequest,
  accessToken: string
): Promise<Meeting> {
  return apiRequest<Meeting>("/meetings", {
    method: "POST",
    body: JSON.stringify(payload),
    accessToken,
  });
}

export function uploadMeetingRecording(
  payload: UploadMeetingRequestPayload,
  accessToken: string,
  onProgress?: (percent: number) => void
): Promise<Meeting> {
  const formData = new FormData();
  formData.append("file", payload.file);

  if (payload.title && payload.title.trim().length > 0) {
    formData.append("title", payload.title.trim());
  }
  if (payload.description && payload.description.trim().length > 0) {
    formData.append("description", payload.description.trim());
  }
  if (payload.meeting_date) {
    formData.append("meeting_date", payload.meeting_date);
  }
  if (payload.duration !== undefined && payload.duration !== null) {
    formData.append("duration", String(payload.duration));
  }
  if (payload.participants && payload.participants.length > 0) {
    formData.append("participants", JSON.stringify(payload.participants));
  }

  return apiUploadWithProgress<Meeting>("/meetings/upload", formData, {
    accessToken,
    onProgress,
  });
}

export function updateMeetingRecord(
  meetingId: string,
  payload: MeetingUpdateRequest,
  accessToken: string
): Promise<Meeting> {
  return apiRequest<Meeting>(`/meetings/${encodeURIComponent(meetingId)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
    accessToken,
  });
}

export function deleteMeetingRecord(
  meetingId: string,
  accessToken: string
): Promise<MeetingDeleteResponse> {
  return apiRequest<MeetingDeleteResponse>(
    `/meetings/${encodeURIComponent(meetingId)}`,
    {
      method: "DELETE",
      accessToken,
    }
  );
}

export function fetchMeetingMediaBlob(
  meetingId: string,
  accessToken: string,
  options: { fallback?: "mp3" } = {}
): Promise<Blob> {
  const query = options.fallback
    ? `?fallback=${encodeURIComponent(options.fallback)}`
    : "";
  return apiFetchBlob(
    `/meetings/${encodeURIComponent(meetingId)}/media${query}`,
    {
      accessToken,
    }
  );
}

export function joinVexaMeeting(
  payload: VexaJoinRequest,
  accessToken: string
): Promise<Meeting> {
  return apiRequest<Meeting>("/meetings/join-bot", {
    method: "POST",
    body: JSON.stringify(payload),
    accessToken,
  });
}

export function syncVexaTranscript(
  meetingId: string,
  accessToken: string
): Promise<VexaSyncResponse> {
  return apiRequest<VexaSyncResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/sync-bot`,
    {
      method: "POST",
      accessToken,
      timeoutMs: 120000,
    }
  );
}

export function leaveVexaMeeting(
  meetingId: string,
  accessToken: string
): Promise<{ meeting_id: string; status: string; message: string }> {
  return apiRequest<{ meeting_id: string; status: string; message: string }>(
    `/meetings/${encodeURIComponent(meetingId)}/leave-bot`,
    {
      method: "POST",
      accessToken,
    }
  );
}
