/// <reference types="node" />
/**
 * Phase 5 automated frontend tests for MeetingSummaryPanel.
 *
 * Verifies:
 * 1. Summary display (overview, key points, detailed sections, decisions with/without speaker).
 * 2. Loading states (initial fetch skeleton, generating spinner, regenerating spinner).
 * 3. Error handling (alert banner rendered when generation/regeneration fails).
 * 4. Missing-transcript and transcription-in-progress states.
 * 5. Generate Summary and Regenerate Summary button actions and disabled state while busy.
 *
 * Run with:
 *   npx tsx --test frontend/tests/meetingSummaryPanel.test.tsx
 */

import assert from "node:assert/strict";
import test from "node:test";
import React, { ReactElement, ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  MeetingSummaryPanel,
  MeetingSummaryPanelContent,
  MeetingSummaryPanelProps,
} from "../src/components/intelligence/MeetingSummaryPanel";
import { MeetingSummaryResponse } from "../src/types/api";

const SAMPLE_SUMMARY: MeetingSummaryResponse = {
  id: "11111111-1111-1111-1111-111111111111",
  meeting_id: "22222222-2222-2222-2222-222222222222",
  user_id: "33333333-3333-3333-3333-333333333333",
  model_name: "gemini-3.5-flash-lite",
  overview:
    "The team reviewed the Q3 launch readiness checklist and agreed to freeze API changes before Friday.",
  detailed_summary: [
    {
      heading: "Launch Readiness",
      content:
        "Maya confirmed that integration tests are passing and staging deployment is stable.",
    },
    {
      heading: "Documentation Handoff",
      content:
        "Devon will finalize customer migration notes before the release candidate is tagged.",
    },
  ],
  key_points: [
    "Staging deployment passed smoke tests.",
    "Migration notes are the final remaining release deliverable.",
  ],
  decisions: [
    {
      description: "Freeze public API changes on Thursday at 5 PM.",
      context: "Gives QA a full day to validate the release candidate.",
      speaker: "Maya",
    },
    {
      description: "Keep weekly release check-ins through July.",
      context: "Ensures quick triage if post-launch issues appear.",
      speaker: null,
    },
  ],
  created_at: "2026-06-15T14:00:00Z",
  updated_at: "2026-06-15T14:05:00Z",
};

function makeProps(
  overrides: Partial<MeetingSummaryPanelProps> = {}
): MeetingSummaryPanelProps {
  return {
    hasRecording: true,
    transcriptionStatus: "completed",
    hasCompletedTranscript: true,
    summary: null,
    isLoadingSummary: false,
    isGenerating: false,
    error: null,
    onGenerateSummary: async () => {},
    onRegenerateSummary: async () => {},
    ...overrides,
  };
}

/**
 * Recursively finds all `<button>` React elements inside a rendered element tree.
 * Used to inspect button disabled flags and trigger `onClick` handlers in tests.
 */
function findButtons(
  node: ReactNode
): ReactElement<{
  disabled?: boolean;
  onClick?: () => void;
  children?: ReactNode;
}>[] {
  const buttons: ReactElement<{
    disabled?: boolean;
    onClick?: () => void;
    children?: ReactNode;
  }>[] = [];

  function walk(current: ReactNode): void {
    if (!current || typeof current !== "object") {
      return;
    }
    if (Array.isArray(current)) {
      current.forEach(walk);
      return;
    }
    if (React.isValidElement(current)) {
      if (current.type === "button") {
        buttons.push(
          current as ReactElement<{
            disabled?: boolean;
            onClick?: () => void;
            children?: ReactNode;
          }>
        );
      }
      const props = current.props as { children?: ReactNode };
      if (props && props.children !== undefined) {
        walk(props.children);
      }
    }
  }

  walk(node);
  return buttons;
}

test("renders full saved summary (overview, key points, detailed sections, decisions)", () => {
  const html = renderToStaticMarkup(
    React.createElement(MeetingSummaryPanel, makeProps({ summary: SAMPLE_SUMMARY }))
  );

  assert.match(html, /AI Meeting Summary/);
  assert.match(html, /gemini-3\.5-flash-lite/);
  assert.match(html, /Summary Overview/);
  assert.match(html, /Q3 launch readiness checklist/);
  assert.match(html, /Key Points/);
  assert.match(html, /Staging deployment passed smoke tests\./);
  assert.match(html, /Detailed Summary/);
  assert.match(html, /Launch Readiness/);
  assert.match(html, /Documentation Handoff/);
  assert.match(html, /Decisions Made/);
  assert.match(html, /Freeze public API changes on Thursday at 5 PM\./);
  assert.match(html, /Maya/);
  assert.match(html, /Keep weekly release check-ins through July\./);
  assert.match(html, /Regenerate Summary/);
});

test("renders empty decisions message when Gemini returns no decisions", () => {
  const summaryWithoutDecisions: MeetingSummaryResponse = {
    ...SAMPLE_SUMMARY,
    decisions: [],
  };

  const html = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({ summary: summaryWithoutDecisions })
    )
  );

  assert.match(
    html,
    /No explicit decisions were identified in this meeting transcript\./
  );
});

test("renders initial loading state and generating/regenerating spinner states", () => {
  const loadingHtml = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({ isLoadingSummary: true, summary: null })
    )
  );
  assert.match(loadingHtml, /animate-pulse/);

  const generatingHtml = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({ isGenerating: true, summary: null })
    )
  );
  assert.match(generatingHtml, /Generating Summary\.\.\./);
  assert.match(generatingHtml, /Generating structured meeting summary\.\.\./);

  const regeneratingHtml = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({ isGenerating: true, summary: SAMPLE_SUMMARY })
    )
  );
  assert.match(regeneratingHtml, /Regenerating\.\.\./);
  assert.match(regeneratingHtml, /Regenerating meeting summary\.\.\./);
});

test("renders accessible error alert when Gemini summary generation fails", () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({
        error: "Gemini API timed out while summarizing the transcript.",
      })
    )
  );

  assert.match(html, /role="alert"/);
  assert.match(
    html,
    /Gemini API timed out while summarizing the transcript\./
  );
});

test("hides action button and shows guidance when transcript is missing or still processing", () => {
  const noTranscriptHtml = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({
        hasRecording: true,
        transcriptionStatus: "none",
        hasCompletedTranscript: false,
      })
    )
  );
  assert.match(noTranscriptHtml, /Transcript required before summarizing/);
  assert.doesNotMatch(noTranscriptHtml, /Generate Summary<\/span>/);

  const inProgressHtml = renderToStaticMarkup(
    React.createElement(
      MeetingSummaryPanel,
      makeProps({
        hasRecording: true,
        transcriptionStatus: "processing",
        hasCompletedTranscript: false,
      })
    )
  );
  assert.match(inProgressHtml, /Waiting for transcript to finish/);
});

test("triggers onGenerateSummary and onRegenerateSummary and disables buttons while generating", async () => {
  let generateCalls = 0;
  let regenerateCalls = 0;

  // 1. No summary yet -> clicking button triggers onGenerateSummary
  const generateTree = MeetingSummaryPanelContent({
    ...makeProps({
      summary: null,
      onGenerateSummary: async () => {
        generateCalls += 1;
      },
    }),
    activeTab: "all",
    onSelectTab: () => {},
  });
  const generateButtons = findButtons(generateTree);
  assert.equal(generateButtons.length, 1);
  assert.equal(generateButtons[0].props.disabled, false);
  generateButtons[0].props.onClick?.();
  assert.equal(generateCalls, 1);

  // 2. Existing summary -> first button is Regenerate Summary (followed by 5 section tabs)
  const regenerateTree = MeetingSummaryPanelContent({
    ...makeProps({
      summary: SAMPLE_SUMMARY,
      onRegenerateSummary: async () => {
        regenerateCalls += 1;
      },
    }),
    activeTab: "all",
    onSelectTab: () => {},
  });
  const regenerateButtons = findButtons(regenerateTree);
  assert.equal(regenerateButtons.length, 6);
  assert.equal(regenerateButtons[0].props.disabled, false);
  regenerateButtons[0].props.onClick?.();
  assert.equal(regenerateCalls, 1);

  // 3. Busy state -> action button is disabled and tabs are hidden while generating
  const busyTree = MeetingSummaryPanelContent({
    ...makeProps({
      summary: SAMPLE_SUMMARY,
      isGenerating: true,
    }),
    activeTab: "all",
    onSelectTab: () => {},
  });
  const busyButtons = findButtons(busyTree);
  assert.equal(busyButtons.length, 1);
  assert.equal(busyButtons[0].props.disabled, true);
});

test("filters displayed sections cleanly when a specific summary tab is active", () => {
  const decisionsOnlyHtml = renderToStaticMarkup(
    React.createElement(MeetingSummaryPanelContent, {
      ...makeProps({ summary: SAMPLE_SUMMARY }),
      activeTab: "decisions",
      onSelectTab: () => {},
    })
  );

  assert.match(decisionsOnlyHtml, /Decisions Made/);
  assert.match(decisionsOnlyHtml, /Freeze public API changes on Thursday at 5 PM\./);
  assert.doesNotMatch(decisionsOnlyHtml, /Summary Overview/);
  assert.doesNotMatch(decisionsOnlyHtml, /Detailed Summary/);
});
