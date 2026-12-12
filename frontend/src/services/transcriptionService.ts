import { apiRequest } from "../lib/api";
import {
  ImportTranscriptTextRequest,
  RetryTranscriptionRequest,
  StartTranscriptionRequest,
  TranscriptionJobAcceptedResponse,
  TranscriptionStatusResponse,
  TranscriptResponse,
} from "../types/api";

/**
 * Frontend API service layer for Phase 4 Transcription Engine & Milestone C
 * transcript paste/file import.
 *
 * Uses the centralized native Fetch helper (`apiRequest`) with the short-lived
 * in-memory JWT access token provided by `AuthContext.withFreshToken()`.
 * Provider API keys (`GROQ_API_KEY`, `ASSEMBLYAI_API_KEY`) stay strictly on the
 * FastAPI server and are never sent to or stored in the browser.
 */

export function startMeetingTranscription(
  meetingId: string,
  payload: StartTranscriptionRequest,
  accessToken: string
): Promise<TranscriptionJobAcceptedResponse> {
  return apiRequest<TranscriptionJobAcceptedResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/transcribe`,
    {
      method: "POST",
      body: JSON.stringify(payload),
      accessToken,
    }
  );
}

export function fetchTranscriptionStatus(
  meetingId: string,
  accessToken: string
): Promise<TranscriptionStatusResponse> {
  return apiRequest<TranscriptionStatusResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/transcription-status`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function fetchMeetingTranscript(
  meetingId: string,
  accessToken: string
): Promise<TranscriptResponse> {
  return apiRequest<TranscriptResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/transcript`,
    {
      method: "GET",
      accessToken,
    }
  );
}

export function retryMeetingTranscription(
  meetingId: string,
  payload: RetryTranscriptionRequest,
  accessToken: string
): Promise<TranscriptionJobAcceptedResponse> {
  return apiRequest<TranscriptionJobAcceptedResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/transcribe/retry`,
    {
      method: "POST",
      body: JSON.stringify(payload),
      accessToken,
    }
  );
}

export function importPastedTranscript(
  meetingId: string,
  payload: ImportTranscriptTextRequest,
  accessToken: string
): Promise<TranscriptResponse> {
  return apiRequest<TranscriptResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/transcript/paste`,
    {
      method: "POST",
      body: JSON.stringify(payload),
      accessToken,
      timeoutMs: 30000,
    }
  );
}

export function uploadTranscriptFile(
  meetingId: string,
  file: File,
  accessToken: string
): Promise<TranscriptResponse> {
  const formData = new FormData();
  formData.append("file", file);

  return apiRequest<TranscriptResponse>(
    `/meetings/${encodeURIComponent(meetingId)}/transcript/upload`,
    {
      method: "POST",
      body: formData,
      accessToken,
      timeoutMs: 30000,
    }
  );
}
