import { apiRequest } from "../lib/api";
import { MeetingSummaryResponse } from "../types/api";

/**
 * Frontend API service layer for Phase 5 AI Meeting Summarization.
 *
 * Communicates strictly with MeetBuddy's FastAPI backend using the in-memory
 * JWT access token supplied by `AuthContext.withFreshToken()`. All Google
 * Gemini API calls and credentials live exclusively on the backend server.
 */

export function fetchMeetingSummary(
  meetingId: string,
  accessToken: string
): Promise<MeetingSummaryResponse> {
  return apiRequest<MeetingSummaryResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/summary`,
    {
      method: "GET",
      accessToken,
    }
  );
}

const AI_SUMMARY_TIMEOUT_MS = 65000;

export function generateMeetingSummary(
  meetingId: string,
  accessToken: string
): Promise<MeetingSummaryResponse> {
  return apiRequest<MeetingSummaryResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/summary/generate`,
    {
      method: "POST",
      accessToken,
      timeoutMs: AI_SUMMARY_TIMEOUT_MS,
    }
  );
}

export function regenerateMeetingSummary(
  meetingId: string,
  accessToken: string
): Promise<MeetingSummaryResponse> {
  return apiRequest<MeetingSummaryResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/summary/regenerate`,
    {
      method: "POST",
      accessToken,
      timeoutMs: AI_SUMMARY_TIMEOUT_MS,
    }
  );
}
