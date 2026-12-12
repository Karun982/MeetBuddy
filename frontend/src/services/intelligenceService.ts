import { apiRequest } from "../lib/api";
import {
  MeetingChaptersListResponse,
  MeetingIntelligenceResponse,
  MeetingKeyMomentsListResponse,
  MeetingQuestionsListResponse,
  MeetingSpeakerInsightsListResponse,
  MeetingTopicsListResponse,
} from "../types/api";

/**
 * Frontend API service layer for Phase 7 Topic & Conversation Intelligence.
 *
 * All Gemini API communication and database persistence happen strictly on
 * MeetBuddy's FastAPI backend using the in-memory Bearer access token.
 */

// Allow extra headroom for very long meetings that require chunk-and-merge Gemini calls.
const AI_INTELLIGENCE_TIMEOUT_MS = 120000;

export function fetchMeetingIntelligence(
  meetingId: string,
  accessToken: string
): Promise<MeetingIntelligenceResponse> {
  return apiRequest<MeetingIntelligenceResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function generateMeetingIntelligence(
  meetingId: string,
  accessToken: string
): Promise<MeetingIntelligenceResponse> {
  return apiRequest<MeetingIntelligenceResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/generate`,
    {
      method: "POST",
      accessToken,
      timeoutMs: AI_INTELLIGENCE_TIMEOUT_MS,
    }
  );
}

export function regenerateMeetingIntelligence(
  meetingId: string,
  accessToken: string
): Promise<MeetingIntelligenceResponse> {
  return apiRequest<MeetingIntelligenceResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/regenerate`,
    {
      method: "POST",
      accessToken,
      timeoutMs: AI_INTELLIGENCE_TIMEOUT_MS,
    }
  );
}

export function fetchMeetingTopics(
  meetingId: string,
  accessToken: string
): Promise<MeetingTopicsListResponse> {
  return apiRequest<MeetingTopicsListResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/topics`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function fetchMeetingChapters(
  meetingId: string,
  accessToken: string
): Promise<MeetingChaptersListResponse> {
  return apiRequest<MeetingChaptersListResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/chapters`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function fetchMeetingKeyMoments(
  meetingId: string,
  accessToken: string
): Promise<MeetingKeyMomentsListResponse> {
  return apiRequest<MeetingKeyMomentsListResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/key-moments`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function fetchMeetingQuestions(
  meetingId: string,
  accessToken: string
): Promise<MeetingQuestionsListResponse> {
  return apiRequest<MeetingQuestionsListResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/questions`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function fetchMeetingSpeakerInsights(
  meetingId: string,
  accessToken: string
): Promise<MeetingSpeakerInsightsListResponse> {
  return apiRequest<MeetingSpeakerInsightsListResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/intelligence/speakers`,
    {
      method: "GET",
      accessToken,
    }
  );
}
