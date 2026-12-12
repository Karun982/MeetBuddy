import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ToastContainer } from "../components/common/ToastContainer";
import {
  addToastItem,
  DEFAULT_TOAST_DURATION_MS,
  dismissToastItem,
  ERROR_TOAST_DURATION_MS,
  MAX_VISIBLE_TOASTS,
  ToastItem,
} from "./toastStore";

test("addToastItem applies variant defaults, deduplicates active messages, and caps visible stack", () => {
  let list: ToastItem[] = [];

  list = addToastItem(list, { variant: "success", title: "Meeting created" }, "t1");
  assert.equal(list.length, 1);
  assert.equal(list[0].durationMs, DEFAULT_TOAST_DURATION_MS);

  // Duplicate active message replaces previous copy cleanly
  list = addToastItem(list, { variant: "success", title: "meeting created" }, "t2");
  assert.equal(list.length, 1);
  assert.equal(list[0].id, "t2");

  // Error variant uses longer default duration
  list = addToastItem(
    list,
    { variant: "error", title: "Upload failed", description: "File too large" },
    "t3"
  );
  assert.equal(list.length, 2);
  assert.equal(list[1].durationMs, ERROR_TOAST_DURATION_MS);

  // Pushing beyond MAX_VISIBLE_TOASTS evicts oldest entries
  for (let i = 0; i < MAX_VISIBLE_TOASTS + 2; i += 1) {
    list = addToastItem(list, { variant: "info", title: `Notice ${i}` }, `n-${i}`);
  }
  assert.equal(list.length, MAX_VISIBLE_TOASTS);
  assert.equal(list[list.length - 1].title, `Notice ${MAX_VISIBLE_TOASTS + 1}`);
});

test("dismissToastItem removes only the matching toast ID", () => {
  const initial: ToastItem[] = [
    { id: "a", variant: "success", title: "Saved", durationMs: 4000 },
    { id: "b", variant: "error", title: "Failed", durationMs: 6000 },
  ];
  const next = dismissToastItem(initial, "a");
  assert.equal(next.length, 1);
  assert.equal(next[0].id, "b");
});

test("ToastContainer renders accessible status and alert roles for active notifications", () => {
  const html = renderToStaticMarkup(
    React.createElement(ToastContainer, {
      toasts: [
        {
          id: "1",
          variant: "success",
          title: "Transcript imported",
          description: "Saved 12 segments.",
          durationMs: 4000,
        },
        {
          id: "2",
          variant: "error",
          title: "Network error",
          description: "Backend unreachable.",
          durationMs: 6000,
        },
      ],
      onDismiss: () => undefined,
    })
  );

  assert.match(html, /aria-live="polite"/);
  assert.match(html, /role="status"/);
  assert.match(html, /role="alert"/);
  assert.match(html, /Transcript imported/);
  assert.match(html, /Network error/);
});
