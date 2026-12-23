"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import {
  createMeetingRecord,
  deleteMeetingRecord,
  fetchMeetings,
  fetchMeetingStats,
  joinBotMeeting,
  updateMeetingRecord,
  uploadMeetingRecording,
} from "../../services/meetingService";
import {
  importPastedTranscript,
  uploadTranscriptFile,
} from "../../services/transcriptionService";
import {
  Meeting,
  MeetingStatsResponse,
  MeetingUpdateRequest,
  BotJoinRequest,
} from "../../types/api";
import { CreateMeetingFormSubmission } from "./CreateMeetingModal";
import { DashboardView } from "./DashboardView";
import {
  DEFAULT_MEETING_FILTERS,
  MeetingFilterState,
  resolveDateFilterRange,
} from "./meetingFilters";
import { StatusFilterValue } from "./MeetingList";
import { UploadMeetingFormPayload } from "./UploadMeetingModal";

interface DashboardContainerProps {
  mode?: "home" | "meetings";
  onNavigate: (path: string) => void;
  onLoggedOut: () => void;
}

/**
 * Connected MeetBuddy Dashboard controller shared by both Next.js (`/dashboard`)
 * and the AI Studio preview router.
 *
 * Responsibilities:
 * - Loads real per-user meeting stats and filtered/sorted meeting records from SQLite
 * - Supports composable backend search (`q`), status, participant, date-range, and sort
 * - Uses `withFreshToken()` so expired 15-minute JWTs silently refresh & retry
 * - Refreshes both stats and list after create, upload, edit, or delete mutations
 */
export function DashboardContainer({
  mode = "home",
  onNavigate,
  onLoggedOut,
}: DashboardContainerProps) {
  const { user, logout, withFreshToken } = useAuth();
  const toast = useToast();
  const [stats, setStats] = useState<MeetingStatsResponse | null>(null);
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [availableParticipants, setAvailableParticipants] = useState<string[]>([]);
  const [statusFilter, setStatusFilter] = useState<StatusFilterValue>("all");
  const [filters, setFilters] = useState<MeetingFilterState>(DEFAULT_MEETING_FILTERS);
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  // Debounce search text slightly so rapid typing triggers one clean backend query
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(filters.searchQuery);
    }, 180);
    return () => clearTimeout(timer);
  }, [filters.searchQuery]);

  const loadDashboardData = useCallback(
    async (
      activeStatus: StatusFilterValue,
      activeFilters: MeetingFilterState,
      searchText: string
    ) => {
      const requestId = ++requestSeqRef.current;
      setIsLoading(true);
      setError(null);

      const { dateFrom, dateTo } = resolveDateFilterRange(
        activeFilters.datePreset,
        activeFilters.dateFrom,
        activeFilters.dateTo
      );

      if (dateFrom && dateTo && dateFrom > dateTo) {
        setError("Start date cannot be after end date.");
        setIsLoading(false);
        return;
      }

      try {
        const [statsResponse, meetingsResponse] = await withFreshToken((token) =>
          Promise.all([
            fetchMeetingStats(token),
            fetchMeetings(token, {
              status: activeStatus === "all" ? undefined : activeStatus,
              q: searchText || undefined,
              participant: activeFilters.participant || undefined,
              date_from: dateFrom,
              date_to: dateTo,
              sort_order: activeFilters.sortOrder,
            }),
          ])
        );

        if (requestId !== requestSeqRef.current) {
          return;
        }

        setStats(statsResponse);
        setMeetings(meetingsResponse.meetings);

        if (Array.isArray(meetingsResponse.available_participants)) {
          setAvailableParticipants(meetingsResponse.available_participants);
        } else {
          const derived = new Set<string>();
          for (const item of meetingsResponse.meetings) {
            for (const name of item.participants ?? []) {
              derived.add(name);
            }
          }
          setAvailableParticipants(
            Array.from(derived).sort((a, b) => a.localeCompare(b))
          );
        }
      } catch (err) {
        if (requestId !== requestSeqRef.current) {
          return;
        }
        setError(
          err instanceof Error
            ? err.message
            : "Could not load your meetings. Confirm the FastAPI backend is running."
        );
      } finally {
        if (requestId === requestSeqRef.current) {
          setIsLoading(false);
        }
      }
    },
    [withFreshToken]
  );

  useEffect(() => {
    void loadDashboardData(statusFilter, filters, debouncedSearch);
  }, [
    loadDashboardData,
    statusFilter,
    debouncedSearch,
    filters.participant,
    filters.datePreset,
    filters.dateFrom,
    filters.dateTo,
    filters.sortOrder,
  ]);

  const reloadCurrentView = () =>
    loadDashboardData(statusFilter, filters, debouncedSearch);

  const handleCreateMeeting = async (
    submission: CreateMeetingFormSubmission
  ) => {
    const meetingId = submission.existingMeetingId
      ? submission.existingMeetingId
      : (
          await withFreshToken((token) =>
            createMeetingRecord(submission.metadata, token)
          )
        ).id;
    const meetingTitle = submission.metadata.title;

    if (
      submission.transcriptMode === "paste" &&
      submission.pastedTranscript &&
      submission.pastedTranscript.trim().length > 0
    ) {
      try {
        await withFreshToken((token) =>
          importPastedTranscript(
            meetingId,
            {
              text: submission.pastedTranscript ?? "",
              format: submission.pastedFormat ?? "txt",
            },
            token
          )
        );
      } catch (err) {
        const reason =
          err instanceof Error ? err.message : "Transcript import failed.";
        toast.warning(
          "Meeting created, transcript failed",
          reason
        );
        const partialError = new Error(
          `Meeting "${meetingTitle}" was created, but importing the transcript failed: ${reason}`
        ) as Error & { createdMeetingId?: string };
        partialError.createdMeetingId = meetingId;
        throw partialError;
      }
      toast.success(
        "Meeting & transcript saved",
        `"${meetingTitle}" is ready for AI summary and action items.`
      );
    } else if (
      submission.transcriptMode === "file" &&
      submission.transcriptFile
    ) {
      try {
        await withFreshToken((token) =>
          uploadTranscriptFile(
            meetingId,
            submission.transcriptFile as File,
            token
          )
        );
      } catch (err) {
        const reason =
          err instanceof Error ? err.message : "Transcript upload failed.";
        toast.warning(
          "Meeting created, transcript upload failed",
          reason
        );
        const partialError = new Error(
          `Meeting "${meetingTitle}" was created, but uploading the transcript file failed: ${reason}`
        ) as Error & { createdMeetingId?: string };
        partialError.createdMeetingId = meetingId;
        throw partialError;
      }
      toast.success(
        "Meeting & transcript uploaded",
        `"${meetingTitle}" is ready to review.`
      );
    } else {
      toast.success(
        "Meeting created",
        `"${meetingTitle}" has been added to your library.`
      );
    }

    await reloadCurrentView();
  };

  const handleUploadMeeting = async (
    payload: UploadMeetingFormPayload,
    onProgress: (percent: number) => void
  ) => {
    await withFreshToken((token) =>
      uploadMeetingRecording(
        {
          file: payload.file,
          title: payload.title,
          description: payload.description,
          meeting_date: payload.meetingDate,
          duration: payload.durationSeconds,
          participants: payload.participants,
        },
        token,
        onProgress
      )
    );
    toast.success(
      "Recording uploaded",
      `"${payload.title}" is saved and ready to transcribe.`
    );
    await reloadCurrentView();
  };

  const handleUpdateMeeting = async (
    meetingId: string,
    payload: MeetingUpdateRequest
  ) => {
    await withFreshToken((token) =>
      updateMeetingRecord(meetingId, payload, token)
    );
    toast.success("Meeting updated", "Your meeting details were saved.");
    await reloadCurrentView();
  };

  const handleDeleteMeeting = async (meeting: Meeting) => {
    await withFreshToken((token) => deleteMeetingRecord(meeting.id, token));
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("meetbuddy:notifications-changed"));
    }
    toast.success("Meeting deleted", `"${meeting.title}" was permanently removed.`);
    await reloadCurrentView();
  };

  const handleClearAllFilters = () => {
    setStatusFilter("all");
    setFilters(DEFAULT_MEETING_FILTERS);
    setDebouncedSearch("");
  };

  const handleNavigate = (path: string) => {
    if (path === "/dashboard#meetings") {
      onNavigate("/meetings");
      return;
    }
    onNavigate(path);
  };

  const handleJoinBotMeeting = async (payload: BotJoinRequest) => {
    const created = await withFreshToken((token) =>
      joinBotMeeting(payload, token)
    );
    await reloadCurrentView();
    toast.success("Live bot dispatched", `"${created.title}" created.`);
    onNavigate(`/meetings/${created.id}`);
  };

  if (!user) {
    return null;
  }

  return (
    <DashboardView
      mode={mode}
      user={user}
      stats={stats}
      meetings={meetings}
      availableParticipants={availableParticipants}
      statusFilter={statusFilter}
      filters={filters}
      isLoading={isLoading}
      error={error}
      onStatusFilterChange={(nextFilter) => setStatusFilter(nextFilter)}
      onFiltersChange={(updater) =>
        setFilters((prev) =>
          typeof updater === "function" ? updater(prev) : updater
        )
      }
      onClearAllFilters={handleClearAllFilters}
      onRefresh={reloadCurrentView}
      onCreateMeeting={handleCreateMeeting}
      onUploadMeeting={handleUploadMeeting}
      onJoinBotMeeting={handleJoinBotMeeting}
      onUpdateMeeting={handleUpdateMeeting}
      onDeleteMeeting={handleDeleteMeeting}
      onViewMeeting={(meeting) => onNavigate(`/meetings/${meeting.id}`)}
      onNavigate={handleNavigate}
      onLogout={async () => {
        await logout();
        onLoggedOut();
      }}
    />
  );
}
