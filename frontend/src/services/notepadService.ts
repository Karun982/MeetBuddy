import { apiRequest } from "../lib/api";
import {
  MeetingNoteDeleteResponse,
  MeetingNoteResponse,
  MeetingNoteUpsertRequest,
} from "../types/api";

/**
 * Frontend API service layer for Phase 8 Personal Meeting Notepad.
 */

export function fetchMeetingNote(
  meetingId: string,
  accessToken: string
): Promise<MeetingNoteResponse> {
  return apiRequest<MeetingNoteResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/notes`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function saveMeetingNote(
  meetingId: string,
  payload: MeetingNoteUpsertRequest,
  accessToken: string
): Promise<MeetingNoteResponse> {
  return apiRequest<MeetingNoteResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/notes`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
      accessToken,
    }
  );
}

export function deleteMeetingNote(
  meetingId: string,
  accessToken: string
): Promise<MeetingNoteDeleteResponse> {
  return apiRequest<MeetingNoteDeleteResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/notes`,
    {
      method: "DELETE",
      accessToken,
    }
  );
}
