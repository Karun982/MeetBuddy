"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import {
  createActionItem,
  deleteActionItem,
  extractMeetingActionItems,
  fetchMeetingActionItems,
  updateActionItem,
} from "../../services/actionItemsService";
import {
  deleteMeetingRecord,
  fetchMeetingById,
  fetchMeetingMediaBlob,
  leaveBotMeeting,
  syncBotTranscript,
  updateMeetingRecord,
} from "../../services/meetingService";
import {
  fetchMeetingIntelligence,
  generateMeetingIntelligence,
  regenerateMeetingIntelligence,
} from "../../services/intelligenceService";
import {
  deleteMeetingNote,
  fetchMeetingNote,
  saveMeetingNote,
} from "../../services/notepadService";
import {
  fetchMeetingSummary,
  generateMeetingSummary,
  regenerateMeetingSummary,
} from "../../services/summaryService";
import {
  fetchMeetingTranscript,
  fetchTranscriptionStatus,
  importPastedTranscript,
  retryMeetingTranscription,
  startMeetingTranscription,
  uploadTranscriptFile,
} from "../../services/transcriptionService";
import {
  ActionItem,
  ActionItemCreateRequest,
  ActionItemUpdateRequest,
  ApiRequestError,
  Meeting,
  MeetingIntelligenceResponse,
  MeetingSummaryResponse,
  MeetingUpdateRequest,
  TranscriptionJobAcceptedResponse,
  TranscriptionProvider,
  TranscriptionStatusResponse,
  TranscriptImportFormat,
  TranscriptResponse,
} from "../../types/api";
import { NoteSaveStatus } from "../notepad/notepadHelpers";
import { MeetingDetailView } from "./MeetingDetailView";

const TRANSCRIPTION_POLL_INTERVAL_MS = 2500;
const NOTEPAD_AUTOSAVE_DEBOUNCE_MS = 1000;

interface MeetingDetailContainerProps {
  meetingId: string;
  onNavigate: (path: string) => void;
  onLoggedOut: () => void;
}

/**
 * Connected Meeting Details controller shared by Next.js (`/meetings/[id]`)
 * and the AI Studio preview router.
 *
 * Manages:
 * - Phase 3 meeting loading, metadata editing, and deletion.
 * - Phase 4 transcription status loading, starting/retrying background STT jobs,
 *   safe non-overlapping status polling, and canonical transcript retrieval.
 * - Phase 5 AI meeting summary loading, generation, and regeneration.
 */
export function MeetingDetailContainer({
  meetingId,
  onNavigate,
  onLoggedOut,
}: MeetingDetailContainerProps) {
  const { user, logout, withFreshToken } = useAuth();
  const toast = useToast();
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSyncingBot, setIsSyncingBot] = useState(false);
  const [isLeavingBot, setIsLeavingBot] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Phase 4 transcription state
  const [transcriptionStatus, setTranscriptionStatus] =
    useState<TranscriptionStatusResponse | null>(null);
  const [transcript, setTranscript] = useState<TranscriptResponse | null>(null);
  const [isLoadingTranscription, setIsLoadingTranscription] = useState(false);
  const [isSubmittingTranscription, setIsSubmittingTranscription] =
    useState(false);
  const [isImportingTranscript, setIsImportingTranscript] = useState(false);
  const [transcriptionError, setTranscriptionError] = useState<string | null>(
    null
  );

  // Phase 5 AI summary state
  const [summary, setSummary] = useState<MeetingSummaryResponse | null>(null);
  const [isLoadingSummary, setIsLoadingSummary] = useState(false);
  const [isGeneratingSummary, setIsGeneratingSummary] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  // Phase 7 Topic & Conversation Intelligence state
  const [intelligence, setIntelligence] =
    useState<MeetingIntelligenceResponse | null>(null);
  const [isLoadingIntelligence, setIsLoadingIntelligence] = useState(false);
  const [isGeneratingIntelligence, setIsGeneratingIntelligence] =
    useState(false);
  const [intelligenceError, setIntelligenceError] = useState<string | null>(
    null
  );

  // Phase 6 action items state
  const [actionItems, setActionItems] = useState<ActionItem[]>([]);
  const [isLoadingActionItems, setIsLoadingActionItems] = useState(false);
  const [isExtractingActionItems, setIsExtractingActionItems] = useState(false);
  const [actionItemsError, setActionItemsError] = useState<string | null>(null);
  const [actionItemsNotice, setActionItemsNotice] = useState<string | null>(
    null
  );

  // Phase 8 personal meeting notepad state
  const [noteContent, setNoteContent] = useState("");
  const [noteUpdatedAt, setNoteUpdatedAt] = useState<string | null>(null);
  const [noteExists, setNoteExists] = useState(false);
  const [isLoadingNote, setIsLoadingNote] = useState(false);
  const [noteSaveStatus, setNoteSaveStatus] = useState<NoteSaveStatus>("idle");
  const [noteError, setNoteError] = useState<string | null>(null);
  const [isClearingNote, setIsClearingNote] = useState(false);
  const noteEditSeqRef = useRef(0);
  const noteMeetingIdRef = useRef(meetingId);
  const noteContentRef = useRef("");
  const noteDirtyRef = useRef(false);
  const noteAutosaveTimerRef = useRef<number | null>(null);

  // Authenticated media playback state (Milestone B)
  const [mediaUrl, setMediaUrl] = useState<string | null>(null);
  const [isLoadingMedia, setIsLoadingMedia] = useState(false);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const [mediaLoadVersion, setMediaLoadVersion] = useState(0);
  const [mediaAudioFallback, setMediaAudioFallback] = useState(false);
  const withFreshTokenRef = useRef(withFreshToken);
  const activeObjectUrlRef = useRef<string | null>(null);

  useEffect(() => {
    withFreshTokenRef.current = withFreshToken;
  }, [withFreshToken]);

  // Reset audio fallback preference whenever switching meetings
  useEffect(() => {
    setMediaAudioFallback(false);
  }, [meetingId]);

  const loadMeetingActionItems = useCallback(async () => {
    setIsLoadingActionItems(true);
    setActionItemsError(null);
    try {
      const response = await withFreshToken((token) =>
        fetchMeetingActionItems(meetingId, token)
      );
      setActionItems(response.items);
    } catch (err) {
      setActionItemsError(
        err instanceof Error
          ? err.message
          : "Could not load meeting action items."
      );
    } finally {
      setIsLoadingActionItems(false);
    }
  }, [meetingId, withFreshToken]);

  const loadSavedSummary = useCallback(async () => {
    setIsLoadingSummary(true);
    setSummaryError(null);
    try {
      const saved = await withFreshToken((token) =>
        fetchMeetingSummary(meetingId, token)
      );
      setSummary(saved);
    } catch (err) {
      // HTTP 404 simply means the user has not generated a summary yet
      if (err instanceof ApiRequestError && err.statusCode === 404) {
        setSummary(null);
      } else {
        setSummaryError(
          err instanceof Error
            ? err.message
            : "Could not load saved meeting summary."
        );
      }
    } finally {
      setIsLoadingSummary(false);
    }
  }, [meetingId, withFreshToken]);

  const loadSavedIntelligence = useCallback(async () => {
    setIsLoadingIntelligence(true);
    setIntelligenceError(null);
    try {
      const saved = await withFreshToken((token) =>
        fetchMeetingIntelligence(meetingId, token)
      );
      setIntelligence(saved);
    } catch (err) {
      // HTTP 404 simply means the user has not generated conversation intelligence yet
      if (err instanceof ApiRequestError && err.statusCode === 404) {
        setIntelligence(null);
      } else {
        setIntelligenceError(
          err instanceof Error
            ? err.message
            : "Could not load saved conversation intelligence."
        );
      }
    } finally {
      setIsLoadingIntelligence(false);
    }
  }, [meetingId, withFreshToken]);

  const loadMeetingNote = useCallback(async () => {
    const targetMeetingId = meetingId;
    setIsLoadingNote(true);
    setNoteError(null);
    try {
      const saved = await withFreshToken((token) =>
        fetchMeetingNote(targetMeetingId, token)
      );
      if (noteMeetingIdRef.current !== targetMeetingId) return;
      // Do not clobber edits typed while the initial note fetch was in flight
      if (!noteDirtyRef.current) {
        setNoteContent(saved.content);
        noteContentRef.current = saved.content;
        setNoteUpdatedAt(saved.updated_at);
        setNoteExists(saved.exists);
        setNoteSaveStatus(saved.exists ? "saved" : "idle");
      }
    } catch (err) {
      if (noteMeetingIdRef.current !== targetMeetingId) return;
      setNoteError(
        err instanceof Error
          ? err.message
          : "Could not load your meeting notes."
      );
    } finally {
      if (noteMeetingIdRef.current === targetMeetingId) {
        setIsLoadingNote(false);
      }
    }
  }, [meetingId, withFreshToken]);

  const loadMeetingAndTranscription = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    setTranscriptionStatus(null);
    setTranscript(null);
    setTranscriptionError(null);
    setSummary(null);
    setSummaryError(null);
    setIntelligence(null);
    setIntelligenceError(null);
    setActionItems([]);
    setActionItemsError(null);
    setActionItemsNotice(null);

    try {
      const record = await withFreshToken((token) =>
        fetchMeetingById(meetingId, token)
      );
      setMeeting(record);

      // Load saved meeting tasks & personal notepad regardless of recording/transcript state
      void loadMeetingActionItems();
      void loadMeetingNote();

      // Load transcript status & saved AI artifacts even for transcript-only meetings
      setIsLoadingTranscription(true);
      try {
        const statusResponse = await withFreshToken((token) =>
          fetchTranscriptionStatus(meetingId, token)
        );
        setTranscriptionStatus(statusResponse);

        if (statusResponse.status === "completed") {
          const fullTranscript = await withFreshToken((token) =>
            fetchMeetingTranscript(meetingId, token)
          );
          setTranscript(fullTranscript);
          await Promise.all([loadSavedSummary(), loadSavedIntelligence()]);
        }
      } catch (txErr) {
        setTranscriptionError(
          txErr instanceof Error
            ? txErr.message
            : "Could not load transcription status."
        );
      } finally {
        setIsLoadingTranscription(false);
      }
    } catch (err) {
      setMeeting(null);
      setError(
        err instanceof Error
          ? err.message
          : "Could not load this meeting record."
      );
    } finally {
      setIsLoading(false);
    }
  }, [
    loadMeetingActionItems,
    loadMeetingNote,
    loadSavedIntelligence,
    loadSavedSummary,
    meetingId,
    withFreshToken,
  ]);

  const persistNoteForMeeting = useCallback(
    async (
      targetMeetingId: string,
      contentToSave: string,
      seqAtDispatch: number
    ) => {
      if (noteMeetingIdRef.current === targetMeetingId) {
        setNoteSaveStatus("saving");
        setNoteError(null);
      }
      try {
        const saved = await withFreshTokenRef.current((token) =>
          saveMeetingNote(targetMeetingId, { content: contentToSave }, token)
        );
        // Ignore stale responses if the user switched meetings
        if (noteMeetingIdRef.current !== targetMeetingId) {
          return;
        }
        setNoteUpdatedAt(saved.updated_at);
        setNoteExists(saved.exists);
        // Only mark Saved if no newer edit happened while this request was in flight
        if (noteEditSeqRef.current === seqAtDispatch) {
          noteDirtyRef.current = false;
          setNoteSaveStatus("saved");
        }
      } catch (err) {
        if (noteMeetingIdRef.current !== targetMeetingId) {
          return;
        }
        const msg =
          err instanceof Error
            ? err.message
            : "Could not save your meeting note.";
        setNoteSaveStatus("error");
        setNoteError(msg);
      }
    },
    []
  );

  // Flush any pending unsaved note when switching meetings or unmounting
  useEffect(() => {
    noteMeetingIdRef.current = meetingId;
    noteEditSeqRef.current = 0;
    noteDirtyRef.current = false;
    noteContentRef.current = "";
    setNoteContent("");
    setNoteUpdatedAt(null);
    setNoteExists(false);
    setNoteSaveStatus("idle");
    setNoteError(null);

    return () => {
      if (noteAutosaveTimerRef.current !== null) {
        window.clearTimeout(noteAutosaveTimerRef.current);
        noteAutosaveTimerRef.current = null;
      }
      if (noteDirtyRef.current) {
        const pendingContent = noteContentRef.current;
        void withFreshTokenRef
          .current((token) =>
            saveMeetingNote(meetingId, { content: pendingContent }, token)
          )
          .catch(() => undefined);
      }
    };
  }, [meetingId]);

  // Warn user before closing/reloading tab if note edits have not finished saving
  useEffect(() => {
    const hasUnsaved =
      noteSaveStatus === "dirty" ||
      noteSaveStatus === "saving" ||
      noteSaveStatus === "error";
    if (!hasUnsaved) return;

    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [noteSaveStatus]);

  const handleChangeNoteContent = useCallback(
    (nextContent: string) => {
      const targetMeetingId = meetingId;
      const nextSeq = noteEditSeqRef.current + 1;
      noteEditSeqRef.current = nextSeq;
      noteDirtyRef.current = true;
      noteContentRef.current = nextContent;
      setNoteContent(nextContent);
      setNoteSaveStatus("dirty");
      setNoteError(null);

      if (noteAutosaveTimerRef.current !== null) {
        window.clearTimeout(noteAutosaveTimerRef.current);
      }
      noteAutosaveTimerRef.current = window.setTimeout(() => {
        noteAutosaveTimerRef.current = null;
        void persistNoteForMeeting(targetMeetingId, nextContent, nextSeq);
      }, NOTEPAD_AUTOSAVE_DEBOUNCE_MS);
    },
    [meetingId, persistNoteForMeeting]
  );

  const handleManualSaveNote = useCallback(async () => {
    if (noteAutosaveTimerRef.current !== null) {
      window.clearTimeout(noteAutosaveTimerRef.current);
      noteAutosaveTimerRef.current = null;
    }
    const seq = noteEditSeqRef.current;
    await persistNoteForMeeting(meetingId, noteContentRef.current, seq);
  }, [meetingId, persistNoteForMeeting]);

  const handleClearNote = useCallback(async () => {
    if (noteAutosaveTimerRef.current !== null) {
      window.clearTimeout(noteAutosaveTimerRef.current);
      noteAutosaveTimerRef.current = null;
    }
    setIsClearingNote(true);
    setNoteError(null);
    const seqAtClear = noteEditSeqRef.current + 1;
    noteEditSeqRef.current = seqAtClear;
    try {
      await withFreshToken((token) => deleteMeetingNote(meetingId, token));
      if (noteMeetingIdRef.current !== meetingId) return;
      noteDirtyRef.current = false;
      noteContentRef.current = "";
      setNoteContent("");
      setNoteUpdatedAt(null);
      setNoteExists(false);
      setNoteSaveStatus("idle");
      toast.success("Note cleared", "Your personal meeting note was cleared.");
    } catch (err) {
      if (noteMeetingIdRef.current !== meetingId) return;
      const msg =
        err instanceof Error ? err.message : "Could not clear meeting note.";
      setNoteError(msg);
      toast.error("Could not clear note", msg);
    } finally {
      if (noteMeetingIdRef.current === meetingId) {
        setIsClearingNote(false);
      }
    }
  }, [meetingId, toast, withFreshToken]);

  useEffect(() => {
    void loadMeetingAndTranscription();
  }, [loadMeetingAndTranscription]);

  // Fetch authenticated audio/video blob into a clean object URL whenever a recording exists.
  // Uses `withFreshTokenRef` so routine 15-minute JWT refreshes NEVER revoke a playing blob URL.
  useEffect(() => {
    if (!meeting?.has_recording) {
      if (activeObjectUrlRef.current) {
        URL.revokeObjectURL(activeObjectUrlRef.current);
        activeObjectUrlRef.current = null;
      }
      setMediaUrl(null);
      setIsLoadingMedia(false);
      setMediaError(null);
      return;
    }

    let cancelled = false;
    setIsLoadingMedia(true);
    setMediaError(null);

    void (async () => {
      try {
        const blob = await withFreshTokenRef.current((token) =>
          fetchMeetingMediaBlob(
            meeting.id,
            token,
            mediaAudioFallback ? { fallback: "mp3" } : undefined
          )
        );
        if (cancelled) return;
        const nextUrl = URL.createObjectURL(blob);
        const previousUrl = activeObjectUrlRef.current;
        activeObjectUrlRef.current = nextUrl;
        setMediaUrl(nextUrl);
        if (previousUrl && previousUrl !== nextUrl) {
          URL.revokeObjectURL(previousUrl);
        }
      } catch (err) {
        if (cancelled) return;
        setMediaUrl(null);
        setMediaError(
          err instanceof Error
            ? err.message
            : "Could not load the meeting recording for playback."
        );
      } finally {
        if (!cancelled) {
          setIsLoadingMedia(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [meeting?.id, meeting?.has_recording, mediaLoadVersion, mediaAudioFallback]);

  // Revoke any active object URL cleanly when leaving the meeting detail view
  useEffect(() => {
    return () => {
      if (activeObjectUrlRef.current) {
        URL.revokeObjectURL(activeObjectUrlRef.current);
        activeObjectUrlRef.current = null;
      }
    };
  }, []);

  // Poll transcription status cleanly ONLY while a job is `pending` or `processing`.
  const activeStatus = transcriptionStatus?.status;
  useEffect(() => {
    if (activeStatus !== "pending" && activeStatus !== "processing") {
      return;
    }

    let cancelled = false;
    let timerId: number | null = null;

    const pollOnce = async () => {
      try {
        const nextStatus = await withFreshToken((token) =>
          fetchTranscriptionStatus(meetingId, token)
        );
        if (cancelled) return;

        if (nextStatus.status === "completed") {
          // Fetch the full transcript BEFORE updating `transcriptionStatus` to
          // `"completed"`, otherwise changing `activeStatus` triggers the effect
          // cleanup (`cancelled = true`) and skips `setTranscript(...)`.
          const fullTranscript = await withFreshToken((token) =>
            fetchMeetingTranscript(meetingId, token)
          );
          if (!cancelled) {
            setTranscriptionStatus(nextStatus);
            setTranscript(fullTranscript);
            setTranscriptionError(null);
            setMeeting((prev) =>
              prev
                ? {
                    ...prev,
                    status: "completed",
                    duration: nextStatus.duration ?? prev.duration,
                  }
                : prev
            );
            await Promise.all([loadSavedSummary(), loadSavedIntelligence()]);
          }
          return;
        }

        setTranscriptionStatus(nextStatus);

        if (nextStatus.status === "failed" || nextStatus.status === "none") {
          return;
        }

        timerId = window.setTimeout(
          () => void pollOnce(),
          TRANSCRIPTION_POLL_INTERVAL_MS
        );
      } catch (pollErr) {
        if (!cancelled) {
          setTranscriptionError(
            pollErr instanceof Error
              ? pollErr.message
              : "Lost connection while checking transcription progress."
          );
        }
      }
    };

    timerId = window.setTimeout(
      () => void pollOnce(),
      TRANSCRIPTION_POLL_INTERVAL_MS
    );

    return () => {
      cancelled = true;
      if (timerId !== null) {
        window.clearTimeout(timerId);
      }
    };
  }, [
    activeStatus,
    loadSavedIntelligence,
    loadSavedSummary,
    meeting?.has_recording,
    meetingId,
    withFreshToken,
  ]);

  const applyAcceptedJob = (accepted: TranscriptionJobAcceptedResponse) => {
    setTranscript(null);
    setTranscriptionError(null);
    setTranscriptionStatus((prev) => ({
      meeting_id: accepted.meeting_id,
      transcript_id: accepted.transcript_id,
      status: accepted.status,
      provider: accepted.provider,
      model_name: accepted.model_name,
      language: prev?.language ?? null,
      has_speaker_labels: false,
      duration: null,
      error_message: null,
      created_at: accepted.created_at,
      updated_at: accepted.updated_at,
      available_providers: prev?.available_providers ?? [],
    }));
  };

  const handleStartTranscription = async (provider: TranscriptionProvider) => {
    setIsSubmittingTranscription(true);
    setTranscriptionError(null);
    try {
      const accepted = await withFreshToken((token) =>
        startMeetingTranscription(meetingId, { provider }, token)
      );
      applyAcceptedJob(accepted);
      toast.info(
        "Transcription started",
        "Your recording is being transcribed in the background."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not start transcription. Please try again.";
      setTranscriptionError(msg);
      toast.error("Transcription failed to start", msg);
    } finally {
      setIsSubmittingTranscription(false);
    }
  };

  const handleRetryTranscription = async (provider: TranscriptionProvider) => {
    setIsSubmittingTranscription(true);
    setTranscriptionError(null);
    try {
      const accepted = await withFreshToken((token) =>
        retryMeetingTranscription(meetingId, { provider }, token)
      );
      applyAcceptedJob(accepted);
      toast.info(
        "Retrying transcription",
        "A new transcription job has been queued."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not retry transcription. Please try again.";
      setTranscriptionError(msg);
      toast.error("Retry failed", msg);
    } finally {
      setIsSubmittingTranscription(false);
    }
  };

  const applyImportedTranscript = async (imported: TranscriptResponse) => {
    setTranscript(imported);
    setTranscriptionError(null);
    setTranscriptionStatus((prev) => ({
      meeting_id: imported.meeting_id,
      transcript_id: imported.id,
      status: imported.status,
      provider: imported.provider,
      model_name: imported.model_name,
      language: imported.language,
      has_speaker_labels: imported.has_speaker_labels,
      duration: imported.duration,
      error_message: null,
      created_at: imported.created_at,
      updated_at: imported.updated_at,
      available_providers: prev?.available_providers ?? [],
    }));

    try {
      const refreshedMeeting = await withFreshToken((token) =>
        fetchMeetingById(meetingId, token)
      );
      setMeeting(refreshedMeeting);
    } catch {
      // Keep current meeting snapshot if background metadata refresh fails
    }

    await Promise.all([loadSavedSummary(), loadSavedIntelligence()]);
  };

  const handleImportPastedTranscript = async (
    text: string,
    format: TranscriptImportFormat
  ) => {
    setIsImportingTranscript(true);
    setTranscriptionError(null);
    try {
      const imported = await withFreshToken((token) =>
        importPastedTranscript(meetingId, { text, format }, token)
      );
      await applyImportedTranscript(imported);
      toast.success(
        "Transcript imported",
        `Saved ${imported.segment_count} transcript ${imported.segment_count === 1 ? "segment" : "segments"}.`
      );
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "Could not import pasted transcript. Please check the format and try again.";
      setTranscriptionError(message);
      toast.error("Transcript import failed", message);
      throw new Error(message);
    } finally {
      setIsImportingTranscript(false);
    }
  };

  const handleUploadTranscriptFile = async (file: File) => {
    setIsImportingTranscript(true);
    setTranscriptionError(null);
    try {
      const imported = await withFreshToken((token) =>
        uploadTranscriptFile(meetingId, file, token)
      );
      await applyImportedTranscript(imported);
      toast.success(
        "Transcript file uploaded",
        `Imported "${file.name}" (${imported.segment_count} ${imported.segment_count === 1 ? "segment" : "segments"}).`
      );
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "Could not upload transcript file. Please check the file and try again.";
      setTranscriptionError(message);
      toast.error("Transcript upload failed", message);
      throw new Error(message);
    } finally {
      setIsImportingTranscript(false);
    }
  };

  const handleGenerateSummary = async () => {
    setIsGeneratingSummary(true);
    setSummaryError(null);
    try {
      const created = await withFreshToken((token) =>
        generateMeetingSummary(meetingId, token)
      );
      setSummary(created);
      toast.success(
        "AI summary generated",
        "Summary, topics, and chapters are now saved."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not generate meeting summary. Please try again.";
      setSummaryError(msg);
      toast.error("Summary generation failed", msg);
    } finally {
      setIsGeneratingSummary(false);
    }
  };

  const handleRegenerateSummary = async () => {
    setIsGeneratingSummary(true);
    setSummaryError(null);
    try {
      const refreshed = await withFreshToken((token) =>
        regenerateMeetingSummary(meetingId, token)
      );
      setSummary(refreshed);
      toast.success(
        "Summary regenerated",
        "Updated notes, topics, and chapters have been saved."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not regenerate meeting summary. Please try again.";
      setSummaryError(msg);
      toast.error("Summary regeneration failed", msg);
    } finally {
      setIsGeneratingSummary(false);
    }
  };

  const handleGenerateIntelligence = async () => {
    setIsGeneratingIntelligence(true);
    setIntelligenceError(null);
    try {
      const result = await withFreshToken((token) =>
        generateMeetingIntelligence(meetingId, token)
      );
      setIntelligence(result);
      if (result.reused_existing) {
        toast.info(
          "Loaded existing intelligence",
          "Transcript has not changed since the last analysis."
        );
      } else {
        toast.success(
          "Conversation intelligence ready",
          "Topics, chapters, key moments, questions, and speaker insights are saved."
        );
      }
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not generate conversation intelligence. Please try again.";
      setIntelligenceError(msg);
      toast.error("Intelligence generation failed", msg);
    } finally {
      setIsGeneratingIntelligence(false);
    }
  };

  const handleRegenerateIntelligence = async () => {
    setIsGeneratingIntelligence(true);
    setIntelligenceError(null);
    try {
      const refreshed = await withFreshToken((token) =>
        regenerateMeetingIntelligence(meetingId, token)
      );
      setIntelligence(refreshed);
      toast.success(
        "Conversation intelligence refreshed",
        "Updated topics, chapters, key moments, questions, and speaker insights have been saved."
      );
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not regenerate conversation intelligence. Please try again.";
      setIntelligenceError(msg);
      toast.error("Intelligence regeneration failed", msg);
    } finally {
      setIsGeneratingIntelligence(false);
    }
  };

  const handleExtractActionItems = async () => {
    setIsExtractingActionItems(true);
    setActionItemsError(null);
    setActionItemsNotice(null);
    try {
      const result = await withFreshToken((token) =>
        extractMeetingActionItems(meetingId, token)
      );
      setActionItems(result.items);

      if (result.created_count > 0) {
        const dupNote =
          result.skipped_duplicates > 0
            ? ` (${result.skipped_duplicates} duplicate${result.skipped_duplicates === 1 ? "" : "s"} skipped)`
            : "";
        const notice = `Added ${result.created_count} new action ${result.created_count === 1 ? "item" : "items"}${dupNote}.`;
        setActionItemsNotice(notice);
        toast.success("Action items extracted", notice);
      } else if (result.skipped_duplicates > 0) {
        const notice = `All ${result.skipped_duplicates} detected action ${result.skipped_duplicates === 1 ? "item already exists" : "items already exist"} for this meeting.`;
        setActionItemsNotice(notice);
        toast.info("No duplicate tasks added", notice);
      } else {
        const notice =
          "No genuine actionable tasks were found in this meeting transcript.";
        setActionItemsNotice(notice);
        toast.info("No action items detected", notice);
      }
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not extract action items. Please try again.";
      setActionItemsError(msg);
      toast.error("Action item extraction failed", msg);
    } finally {
      setIsExtractingActionItems(false);
    }
  };

  const handleCreateActionItem = async (payload: ActionItemCreateRequest) => {
    setActionItemsError(null);
    setActionItemsNotice(null);
    await withFreshToken((token) =>
      createActionItem({ ...payload, meeting_id: meetingId }, token)
    );
    toast.success("Action item added", `"${payload.title}" was saved.`);
    await loadMeetingActionItems();
  };

  const handleUpdateActionItem = async (
    taskId: string,
    payload: ActionItemUpdateRequest
  ) => {
    setActionItemsError(null);
    try {
      const updated = await withFreshToken((token) =>
        updateActionItem(taskId, payload, token)
      );
      setActionItems((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      toast.success("Task updated");
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not update task. Please try again.";
      setActionItemsError(msg);
      toast.error("Could not update task", msg);
      throw err;
    }
  };

  const handleDeleteActionItem = async (taskId: string) => {
    setActionItemsError(null);
    try {
      await withFreshToken((token) => deleteActionItem(taskId, token));
      setActionItems((prev) => prev.filter((item) => item.id !== taskId));
      toast.success("Task deleted");
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Could not delete task. Please try again.";
      setActionItemsError(msg);
      toast.error("Could not delete task", msg);
    }
  };

  const handleUpdateMeeting = async (
    id: string,
    payload: MeetingUpdateRequest
  ) => {
    const updated = await withFreshToken((token) =>
      updateMeetingRecord(id, payload, token)
    );
    setMeeting(updated);
    toast.success("Meeting updated", "Changes saved to your workspace.");
  };

  const handleDeleteMeeting = async (target: Meeting) => {
    await withFreshToken((token) => deleteMeetingRecord(target.id, token));
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("meetbuddy:notifications-changed"));
    }
    toast.success(
      "Meeting deleted",
      `"${target.title}" was permanently removed.`
    );
    onNavigate("/dashboard");
  };

  const handleSyncBot = async () => {
    if (!meeting || isSyncingBot) return;
    setIsSyncingBot(true);
    try {
      const res = await withFreshToken((token) =>
        syncBotTranscript(meeting.id, token)
      );
      await loadMeetingAndTranscription();
      toast.success(
        "Live transcript synced",
        res.segment_count > 0
          ? `Synced ${res.segment_count} segment(s) from live bot.`
          : "Bot is still waiting for speech segments."
      );
    } catch (err) {
      toast.error(
        "Sync failed",
        err instanceof Error ? err.message : "Could not sync live transcript."
      );
    } finally {
      setIsSyncingBot(false);
    }
  };

  const handleLeaveBot = async () => {
    if (!meeting || isLeavingBot) return;
    setIsLeavingBot(true);
    try {
      await withFreshToken((token) => leaveBotMeeting(meeting.id, token));
      await loadMeetingAndTranscription();
      toast.success("Bot removed", "Live bot left the meeting.");
    } catch (err) {
      toast.error(
        "Could not remove bot",
        err instanceof Error ? err.message : "Failed to stop live bot."
      );
    } finally {
      setIsLeavingBot(false);
    }
  };

  if (!user) {
    return null;
  }

  return (
    <MeetingDetailView
      user={user}
      meeting={meeting}
      isLoading={isLoading}
      error={error}
      onBackToDashboard={() => onNavigate("/dashboard")}
      onNavigate={onNavigate}
      onLogout={async () => {
        await logout();
        onLoggedOut();
      }}
      onUpdateMeeting={handleUpdateMeeting}
      onDeleteMeeting={handleDeleteMeeting}
      isSyncingBot={isSyncingBot}
      onSyncBot={handleSyncBot}
      isLeavingBot={isLeavingBot}
      onLeaveBot={handleLeaveBot}
      transcriptionStatus={transcriptionStatus}
      transcript={transcript}
      isLoadingTranscription={isLoadingTranscription}
      isSubmittingTranscription={isSubmittingTranscription}
      isImportingTranscript={isImportingTranscript}
      transcriptionError={transcriptionError}
      onStartTranscription={handleStartTranscription}
      onRetryTranscription={handleRetryTranscription}
      onImportPastedTranscript={handleImportPastedTranscript}
      onUploadTranscriptFile={handleUploadTranscriptFile}
      summary={summary}
      isLoadingSummary={isLoadingSummary}
      isGeneratingSummary={isGeneratingSummary}
      summaryError={summaryError}
      onGenerateSummary={handleGenerateSummary}
      onRegenerateSummary={handleRegenerateSummary}
      intelligence={intelligence}
      isLoadingIntelligence={isLoadingIntelligence}
      isGeneratingIntelligence={isGeneratingIntelligence}
      intelligenceError={intelligenceError}
      onGenerateIntelligence={handleGenerateIntelligence}
      onRegenerateIntelligence={handleRegenerateIntelligence}
      actionItems={actionItems}
      isLoadingActionItems={isLoadingActionItems}
      isExtractingActionItems={isExtractingActionItems}
      actionItemsError={actionItemsError}
      actionItemsNotice={actionItemsNotice}
      onExtractActionItems={handleExtractActionItems}
      onCreateActionItem={handleCreateActionItem}
      onUpdateActionItem={handleUpdateActionItem}
      onDeleteActionItem={handleDeleteActionItem}
      noteContent={noteContent}
      noteUpdatedAt={noteUpdatedAt}
      noteExists={noteExists}
      isLoadingNote={isLoadingNote}
      noteSaveStatus={noteSaveStatus}
      noteError={noteError}
      isClearingNote={isClearingNote}
      onChangeNoteContent={handleChangeNoteContent}
      onManualSaveNote={handleManualSaveNote}
      onClearNote={handleClearNote}
      mediaUrl={mediaUrl}
      isLoadingMedia={isLoadingMedia}
      mediaError={mediaError}
      isAudioFallback={mediaAudioFallback}
      onRequestAudioFallback={() => {
        if (!mediaAudioFallback) {
          setMediaAudioFallback(true);
        }
      }}
      onRetryLoadMedia={() => setMediaLoadVersion((v) => v + 1)}
    />
  );
}
