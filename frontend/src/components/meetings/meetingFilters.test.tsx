import assert from "node:assert/strict";
import test from "node:test";
import { Meeting } from "../../types/api";
import {
  DEFAULT_MEETING_FILTERS,
  filterAndSortMeetings,
  getParticipantInitials,
  hasActiveMeetingFilters,
  resolveDateFilterRange,
} from "./meetingFilters";

const SAMPLE_MEETINGS: Meeting[] = [
  {
    id: "m-1",
    user_id: "u-1",
    title: "Q4 Architecture Review",
    description: "Database scaling plan",
    meeting_date: "2026-12-01T10:00:00Z",
    duration: 2400,
    participants: ["Priya Nair", "Samir Patel"],
    source_type: "manual",
    original_filename: null,
    file_type: null,
    file_size: null,
    status: "pending",
    has_recording: false,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  },
  {
    id: "m-2",
    user_id: "u-1",
    title: "Customer Onboarding Sync",
    description: null,
    meeting_date: "2026-12-09T14:30:00Z",
    duration: 1800,
    participants: ["Priya Nair", "Maya Chen"],
    source_type: "upload",
    original_filename: "onboarding-call.mp3",
    file_type: "audio",
    file_size: 4096000,
    status: "uploaded",
    has_recording: true,
    created_at: "2026-12-09T14:30:00Z",
    updated_at: "2026-12-09T14:30:00Z",
  },
  {
    id: "m-3",
    user_id: "u-1",
    title: "Design Critique",
    description: "Homepage polish",
    meeting_date: "2026-12-12T09:00:00Z",
    duration: 1500,
    participants: ["Elena Gomez"],
    source_type: "upload",
    original_filename: "design-critique.mp4",
    file_type: "video",
    file_size: 12000000,
    status: "completed",
    has_recording: true,
    created_at: "2026-12-12T09:00:00Z",
    updated_at: "2026-12-12T09:00:00Z",
  },
];

const REF_DATE = new Date("2026-12-12T12:00:00Z");

test("sorts meetings newest first by default and oldest first when ascending", () => {
  const newestFirst = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    DEFAULT_MEETING_FILTERS,
    REF_DATE
  );
  assert.deepEqual(
    newestFirst.map((m) => m.id),
    ["m-3", "m-2", "m-1"]
  );

  const oldestFirst = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    { ...DEFAULT_MEETING_FILTERS, sortOrder: "asc" },
    REF_DATE
  );
  assert.deepEqual(
    oldestFirst.map((m) => m.id),
    ["m-1", "m-2", "m-3"]
  );
});

test("searches meetings case-insensitively by partial title and participant name", () => {
  const byTitle = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    { ...DEFAULT_MEETING_FILTERS, searchQuery: "architec" },
    REF_DATE
  );
  assert.deepEqual(
    byTitle.map((m) => m.id),
    ["m-1"]
  );

  const byParticipant = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    { ...DEFAULT_MEETING_FILTERS, searchQuery: "MAYA" },
    REF_DATE
  );
  assert.deepEqual(
    byParticipant.map((m) => m.id),
    ["m-2"]
  );

  const noMatches = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    { ...DEFAULT_MEETING_FILTERS, searchQuery: "zzz-not-found" },
    REF_DATE
  );
  assert.equal(noMatches.length, 0);
});

test("combines Date preset/custom range and Participant filters accurately", () => {
  const range = resolveDateFilterRange("last_7_days", "", "", REF_DATE);
  assert.equal(range.dateFrom, "2026-12-06");
  assert.equal(range.dateTo, "2026-12-12");

  const combined = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    {
      ...DEFAULT_MEETING_FILTERS,
      participant: "Priya Nair",
      datePreset: "last_7_days",
    },
    REF_DATE
  );
  assert.deepEqual(
    combined.map((m) => m.id),
    ["m-2"]
  );

  const customRange = filterAndSortMeetings(
    SAMPLE_MEETINGS,
    {
      ...DEFAULT_MEETING_FILTERS,
      datePreset: "custom",
      dateFrom: "2026-12-01",
      dateTo: "2026-12-05",
    },
    REF_DATE
  );
  assert.deepEqual(
    customRange.map((m) => m.id),
    ["m-1"]
  );
});

test("detects active filters and formats participant initials", () => {
  assert.equal(hasActiveMeetingFilters(DEFAULT_MEETING_FILTERS, "all"), false);
  assert.equal(hasActiveMeetingFilters(DEFAULT_MEETING_FILTERS, "uploaded"), true);
  assert.equal(
    hasActiveMeetingFilters(
      { ...DEFAULT_MEETING_FILTERS, participant: "Priya Nair" },
      "all"
    ),
    true
  );

  assert.equal(getParticipantInitials("Priya Nair"), "PN");
  assert.equal(getParticipantInitials("Alex"), "AL");
  assert.equal(getParticipantInitials("  "), "?");
});
