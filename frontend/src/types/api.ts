/**
 * Shared TypeScript types for MeetBuddy backend API requests and responses.
 *
 * Keeping API contracts in `src/types/api.ts` ensures every service,
 * context provider, and React component agrees on the exact JSON shapes
 * defined in our FastAPI Pydantic schemas.
 */

export interface HealthCheckResponse {
  status: string;
  application: string;
}

/** Public user profile returned by `/auth/register`, `/auth/login`, `/auth/me`, and `/users/me`. */
export interface UserProfile {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface RegisterRequest {
  full_name: string;
  email: string;
  password: string;
}

export interface RegisterResponse {
  message: string;
  user: UserProfile;
}

export interface LoginRequest {
  email: string;
  password: string;
}

/**
 * Returned by `POST /api/v1/auth/login` and `POST /api/v1/auth/refresh`.
 * Note: `access_token` is kept ONLY in React memory (never localStorage),
 * while the refresh token is managed securely by the browser via an HttpOnly cookie.
 */
export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface ProfileUpdateRequest {
  full_name: string;
}

export interface MessageResponse {
  message: string;
}

// -----------------------------------------------------------------------------
// Phase 3: Meeting Management & Dashboard API Types
// -----------------------------------------------------------------------------

export type MeetingStatus =
  | "pending"
  | "uploaded"
  | "processing"
  | "completed"
  | "failed";

export type MeetingSourceType = "manual" | "upload" | "demo" | "bot";
export type MeetingFileType = "audio" | "video";

export interface Meeting {
  id: string;
  user_id: string;
  title: string;
  description: string | null;
  meeting_date: string;
  duration: number | null;
  participants: string[];
  source_type: MeetingSourceType;
  original_filename: string | null;
  file_type: MeetingFileType | null;
  file_size: number | null;
  status: MeetingStatus;
  has_recording: boolean;
  created_at: string;
  updated_at: string;
}

export interface MeetingCreateRequest {
  title: string;
  description?: string | null;
  meeting_date?: string | null;
  duration?: number | null;
  participants?: string[];
}

export interface MeetingUpdateRequest {
  title?: string;
  description?: string | null;
  meeting_date?: string;
  duration?: number | null;
  participants?: string[];
}

export interface MeetingListResponse {
  meetings: Meeting[];
  total: number;
  available_participants?: string[];
}

export interface MeetingDeleteResponse {
  message: string;
  meeting_id: string;
}

export interface MeetingStatsResponse {
  total_meetings: number;
  pending_meetings: number;
  uploaded_meetings: number;
  processing_meetings: number;
  completed_meetings: number;
  failed_meetings: number;
  audio_meetings: number;
  video_meetings: number;
  total_storage_bytes: number;
  recent_meetings: Meeting[];
}

// -----------------------------------------------------------------------------
// Phase 4: Transcription Engine API Types
// -----------------------------------------------------------------------------

export type TranscriptionProvider = "groq" | "assemblyai";

export type TranscriptionStatus =
  | "none"
  | "pending"
  | "processing"
  | "completed"
  | "failed";

export interface ProviderAvailability {
  id: TranscriptionProvider;
  label: string;
  model: string;
  supports_speaker_diarization: boolean;
  is_configured: boolean;
}

export interface StartTranscriptionRequest {
  provider: TranscriptionProvider;
  language?: string | null;
}

export interface RetryTranscriptionRequest {
  provider?: TranscriptionProvider | null;
  language?: string | null;
}

export type TranscriptImportFormat = "txt" | "vtt" | "json";

export interface ImportTranscriptTextRequest {
  text: string;
  format: TranscriptImportFormat;
}

export interface TranscriptionJobAcceptedResponse {
  message: string;
  meeting_id: string;
  transcript_id: string;
  provider: TranscriptionProvider | string;
  model_name: string | null;
  status: Exclude<TranscriptionStatus, "none">;
  created_at: string;
  updated_at: string;
}

export interface TranscriptionStatusResponse {
  meeting_id: string;
  transcript_id: string | null;
  status: TranscriptionStatus;
  provider: TranscriptionProvider | string | null;
  model_name: string | null;
  language: string | null;
  has_speaker_labels: boolean;
  duration: number | null;
  error_message: string | null;
  created_at: string | null;
  updated_at: string | null;
  available_providers: ProviderAvailability[];
}

export interface TranscriptSegment {
  id: string;
  sequence_number: number;
  speaker_label: string | null;
  text: string;
  start_time: number | null;
  end_time: number | null;
  confidence: number | null;
}

export interface TranscriptResponse {
  id: string;
  meeting_id: string;
  user_id: string;
  provider: TranscriptionProvider | string;
  model_name: string | null;
  language: string | null;
  full_text: string | null;
  status: Exclude<TranscriptionStatus, "none">;
  has_speaker_labels: boolean;
  duration: number | null;
  error_message: string | null;
  segments: TranscriptSegment[];
  segment_count: number;
  created_at: string;
  updated_at: string;
}

// -----------------------------------------------------------------------------
// Phase 5: AI-Powered Meeting Summarization API Types (Gemini 3.5 Flash-Lite)
// -----------------------------------------------------------------------------

export interface DetailedSummarySection {
  heading: string;
  content: string;
}

export interface MeetingDecision {
  description: string;
  context: string;
  speaker: string | null;
}

export interface MeetingChapter {
  title: string;
  summary: string;
  start_time: number | null;
}

export interface MeetingSummaryResponse {
  id: string;
  meeting_id: string;
  user_id: string;
  model_name: string | null;
  overview: string;
  detailed_summary: DetailedSummarySection[];
  key_points: string[];
  decisions: MeetingDecision[];
  topics?: string[];
  chapters?: MeetingChapter[];
  created_at: string;
  updated_at: string;
}

// -----------------------------------------------------------------------------
// Phase 6: Action Item Detection & Task Management API Types
// -----------------------------------------------------------------------------

export type ActionItemStatus = "pending" | "in_progress" | "completed";
export type ActionItemPriority = "low" | "medium" | "high";
export type ActionItemSourceType = "ai_generated" | "manual";

export interface ActionItem {
  id: string;
  meeting_id: string | null;
  meeting_title: string | null;
  user_id: string;
  title: string;
  description: string | null;
  assignee: string | null;
  assignee_user_id: string | null;
  due_date: string | null;
  priority: ActionItemPriority;
  status: ActionItemStatus;
  source_type: ActionItemSourceType;
  source_speaker: string | null;
  source_timestamp: number | null;
  source_context: string | null;
  created_at: string;
  updated_at: string;
}

export interface ActionItemCreateRequest {
  title: string;
  description?: string | null;
  assignee?: string | null;
  due_date?: string | null;
  priority?: ActionItemPriority;
  meeting_id?: string | null;
}

export interface ActionItemUpdateRequest {
  title?: string;
  description?: string | null;
  assignee?: string | null;
  due_date?: string | null;
  priority?: ActionItemPriority;
  status?: ActionItemStatus;
}

export interface ActionItemOverviewCounts {
  total: number;
  pending: number;
  in_progress: number;
  completed: number;
}

export interface ActionItemListResponse {
  items: ActionItem[];
  total: number;
  overview: ActionItemOverviewCounts;
}

export interface ActionItemExtractionResponse {
  meeting_id: string;
  extracted_count: number;
  created_count: number;
  skipped_duplicates: number;
  items: ActionItem[];
}

export interface ActionItemDeleteResponse {
  message: string;
  task_id: string;
}

export interface ActionItemFilters {
  status?: ActionItemStatus;
  priority?: ActionItemPriority;
  assignee?: string;
  meeting_id?: string;
  due_date?: string;
  due_before?: string;
  due_after?: string;
  overdue?: boolean;
  no_due_date?: boolean;
}

// -----------------------------------------------------------------------------
// Phase 7: Topic & Conversation Intelligence API Types
// -----------------------------------------------------------------------------

export type KeyMomentCategory =
  | "decision"
  | "announcement"
  | "discussion_point"
  | "blocker"
  | "agreement"
  | "disagreement"
  | "conclusion";

export type QuestionResolutionStatus =
  | "answered"
  | "unresolved"
  | "partially_answered";

export type TimingPrecision = "exact" | "estimated" | "unavailable";

export interface MeetingTopicItem {
  id: string;
  sequence_number: number;
  title: string;
  description: string;
  subtopics: string[];
  speakers: string[];
  start_time: number | null;
  end_time: number | null;
  timestamps: number[];
}

export interface MeetingChapterDetail {
  id: string;
  sequence_number: number;
  title: string;
  description: string;
  start_time: number | null;
  end_time: number | null;
  related_topics: string[];
}

export interface MeetingKeyMoment {
  id: string;
  sequence_number: number;
  title: string;
  explanation: string;
  category: KeyMomentCategory | string;
  speaker: string | null;
  timestamp: number | null;
  transcript_excerpt: string | null;
}

export interface MeetingQuestion {
  id: string;
  sequence_number: number;
  question_text: string;
  asked_by: string | null;
  timestamp: number | null;
  status: QuestionResolutionStatus | string;
  answer_text: string | null;
  answered_by: string | null;
}

export interface MeetingSpeakerInsight {
  id: string;
  sequence_number: number;
  speaker_name: string;
  segment_count: number;
  speaking_duration_seconds: number | null;
  speaking_percentage: number | null;
  duration_is_estimated: boolean;
  main_topics: string[];
  key_contributions: string[];
}

export interface ConversationOverview {
  main_themes: string[];
  important_decisions: string[];
  major_blockers: string[];
  unresolved_questions: string[];
  important_conclusions: string[];
  further_discussion_topics: string[];
}

export interface MeetingIntelligenceResponse {
  id: string;
  meeting_id: string;
  user_id: string;
  model_name: string | null;
  has_speaker_labels: boolean;
  has_timestamps: boolean;
  timing_precision: TimingPrecision | string;
  is_stale: boolean;
  reused_existing: boolean;
  overview: ConversationOverview;
  topics: MeetingTopicItem[];
  chapters: MeetingChapterDetail[];
  key_moments: MeetingKeyMoment[];
  questions: MeetingQuestion[];
  speaker_insights: MeetingSpeakerInsight[];
  generated_at: string;
  created_at: string;
  updated_at: string;
}

export interface MeetingTopicsListResponse {
  meeting_id: string;
  generated_at: string;
  total: number;
  topics: MeetingTopicItem[];
}

export interface MeetingChaptersListResponse {
  meeting_id: string;
  generated_at: string;
  total: number;
  chapters: MeetingChapterDetail[];
}

export interface MeetingKeyMomentsListResponse {
  meeting_id: string;
  generated_at: string;
  total: number;
  key_moments: MeetingKeyMoment[];
}

export interface MeetingQuestionsListResponse {
  meeting_id: string;
  generated_at: string;
  total: number;
  answered_count: number;
  partially_answered_count: number;
  unresolved_count: number;
  questions: MeetingQuestion[];
}

export interface MeetingSpeakerInsightsListResponse {
  meeting_id: string;
  generated_at: string;
  has_speaker_labels: boolean;
  has_timestamps: boolean;
  timing_precision: TimingPrecision | string;
  total: number;
  speaker_insights: MeetingSpeakerInsight[];
}

// -----------------------------------------------------------------------------
// Phase 8: Personal Meeting Notepad API Types
// -----------------------------------------------------------------------------

export interface MeetingNoteResponse {
  id: string | null;
  meeting_id: string;
  user_id: string;
  content: string;
  exists: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface MeetingNoteUpsertRequest {
  content: string;
}

export interface MeetingNoteDeleteResponse {
  message: string;
  meeting_id: string;
  deleted: boolean;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiErrorResponse {
  success: false;
  error: ApiErrorDetail;
}

/**
 * Custom error type thrown by our centralized Fetch helper when an API call
 * fails due to an HTTP error (4xx/5xx) or a network/connection failure.
 */
export class ApiRequestError extends Error {
  public readonly statusCode?: number;
  public readonly errorCode?: string;
  public readonly details?: unknown;

  constructor(
    message: string,
    statusCode?: number,
    errorCode?: string,
    details?: unknown
  ) {
    super(message);
    this.name = "ApiRequestError";
    this.statusCode = statusCode;
    this.errorCode = errorCode;
    this.details = details;
  }
}

/* -------------------------------------------------------------------------- */
/* Phase 9: Notifications & Productivity Alerts                                */
/* -------------------------------------------------------------------------- */

export type NotificationType =
  | "transcription_completed"
  | "transcription_failed"
  | "summary_generated"
  | "intelligence_generated"
  | "action_items_extracted"
  | "task_due_soon"
  | "task_overdue";

export interface NotificationItem {
  id: string;
  user_id: string;
  type: NotificationType;
  title: string;
  message: string;
  meeting_id?: string | null;
  action_item_id?: string | null;
  action_url?: string | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}

export interface NotificationReadResponse {
  notification: NotificationItem;
  unread_count: number;
}

export interface NotificationActionResponse {
  message: string;
  unread_count: number;
}

export interface NotificationSyncResponse {
  created_count: number;
  unread_count: number;
}

export interface NotificationPreference {
  in_app_enabled: boolean;
  notify_transcription: boolean;
  notify_ai_intelligence: boolean;
  notify_action_items: boolean;
  notify_due_reminders: boolean;
  updated_at: string;
}

export interface VexaJoinRequest {
  meeting_url: string;
  title?: string | null;
  bot_name?: string;
}

export interface VexaSyncResponse {
  meeting_id: string;
  status: string;
  segment_count: number;
}

export interface NotificationPreferenceUpdateRequest {
  in_app_enabled: boolean;
  notify_transcription: boolean;
  notify_ai_intelligence: boolean;
  notify_action_items: boolean;
  notify_due_reminders: boolean;
}
