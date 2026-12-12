import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MeetingNotepadPanel } from "./MeetingNotepadPanel";
import {
  applyMarkdownFormat,
  countNoteStats,
  parseInlineMarkdown,
  parseMarkdownBlocks,
} from "./notepadHelpers";

test("applyMarkdownFormat applies bold, italic, headings, bulleted, and numbered lists", () => {
  const bolded = applyMarkdownFormat("hello world", 6, 11, "bold");
  assert.equal(bolded.nextContent, "hello **world**");

  const italicized = applyMarkdownFormat("hello world", 0, 5, "italic");
  assert.equal(italicized.nextContent, "*hello* world");

  const headed = applyMarkdownFormat("Agenda", 0, 6, "heading");
  assert.equal(headed.nextContent, "## Agenda");

  const bulleted = applyMarkdownFormat("First\nSecond", 0, 12, "bullet");
  assert.equal(bulleted.nextContent, "- First\n- Second");

  const numbered = applyMarkdownFormat("First\nSecond", 0, 12, "numbered");
  assert.equal(numbered.nextContent, "1. First\n2. Second");
});

test("parseMarkdownBlocks and parseInlineMarkdown parse headings, lists, and paragraphs", () => {
  const blocks = parseMarkdownBlocks(
    "## Decisions\n\n- **SQLite** stays\n- Add *tests*\n\n1. Ship v1\n2. Monitor\n\nClosing note."
  );
  assert.equal(blocks.length, 4);
  assert.deepEqual(blocks[0], { type: "heading", level: 2, text: "Decisions" });
  assert.equal(blocks[1].type, "ul");
  assert.equal(blocks[2].type, "ol");
  assert.equal(blocks[3].type, "paragraph");

  const tokens = parseInlineMarkdown("Keep **SQLite** and *tests*");
  assert.deepEqual(tokens, [
    { type: "text", value: "Keep " },
    { type: "bold", value: "SQLite" },
    { type: "text", value: " and " },
    { type: "italic", value: "tests" },
  ]);

  assert.deepEqual(countNoteStats("hello world"), { characters: 11, words: 2 });
});

test("MeetingNotepadPanel renders loading, saving, saved, and save-failed states while preserving text", () => {
  const baseProps = {
    content: "Draft follow-up items",
    isLoading: false,
    saveStatus: "saved" as const,
    error: null,
    updatedAt: "2026-12-12T10:00:00Z",
    hasSavedNote: true,
    onChangeContent: () => undefined,
    onManualSave: async () => undefined,
    onClearNote: async () => undefined,
  };

  const savedHtml = renderToStaticMarkup(
    React.createElement(MeetingNotepadPanel, baseProps)
  );
  assert.match(savedHtml, /Meeting Notepad/);
  assert.match(savedHtml, /Saved/);
  assert.match(savedHtml, /Draft follow-up items/);

  const savingHtml = renderToStaticMarkup(
    React.createElement(MeetingNotepadPanel, {
      ...baseProps,
      saveStatus: "saving",
    })
  );
  assert.match(savingHtml, /Saving\.\.\./);

  const errorHtml = renderToStaticMarkup(
    React.createElement(MeetingNotepadPanel, {
      ...baseProps,
      saveStatus: "error",
      error: "Network error.",
    })
  );
  assert.match(errorHtml, /Save failed/);
  assert.match(errorHtml, /role="alert"/);
  assert.match(errorHtml, /Draft follow-up items/);
  assert.match(errorHtml, /Retry save/);

  const loadingHtml = renderToStaticMarkup(
    React.createElement(MeetingNotepadPanel, {
      ...baseProps,
      isLoading: true,
    })
  );
  assert.match(loadingHtml, /animate-pulse/);
});
