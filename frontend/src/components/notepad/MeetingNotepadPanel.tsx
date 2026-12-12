"use client";

import { KeyboardEvent, useRef, useState } from "react";
import {
  AlertCircle,
  Bold,
  Check,
  Eye,
  Heading2,
  Italic,
  List,
  ListOrdered,
  Loader2,
  NotebookPen,
  Pencil,
  Save,
  Trash2,
} from "lucide-react";
import { formatMeetingDate } from "../meetings/formatters";
import {
  applyMarkdownFormat,
  countNoteStats,
  NotepadFormatAction,
  NoteSaveStatus,
  parseInlineMarkdown,
  parseMarkdownBlocks,
} from "./notepadHelpers";

export interface MeetingNotepadPanelProps {
  content: string;
  isLoading: boolean;
  saveStatus: NoteSaveStatus;
  error: string | null;
  updatedAt: string | null;
  hasSavedNote: boolean;
  isClearing?: boolean;
  onChangeContent: (nextContent: string) => void;
  onManualSave: () => Promise<void>;
  onClearNote: () => Promise<void>;
}

function renderInlineTokens(text: string) {
  return parseInlineMarkdown(text).map((token, idx) => {
    if (token.type === "bold") {
      return (
        <strong key={idx} className="font-semibold text-[#111827]">
          {token.value}
        </strong>
      );
    }
    if (token.type === "italic") {
      return (
        <em key={idx} className="italic text-[#374151]">
          {token.value}
        </em>
      );
    }
    return <span key={idx}>{token.value}</span>;
  });
}

/**
 * Phase 8 Personal Meeting Notepad panel integrated into `/meetings/[id]`.
 *
 * Features:
 * - Plain text + lightweight Markdown toolbar (headings, bold, italic, lists)
 * - Debounced autosave status (`Saving...`, `Saved`, `Save failed`, `Unsaved changes`)
 * - Manual Save (`Cmd/Ctrl + S` or button) and confirmed Clear Note action
 * - Safe Write / Preview toggle without external rich-text dependencies
 */
export function MeetingNotepadPanel({
  content,
  isLoading,
  saveStatus,
  error,
  updatedAt,
  hasSavedNote,
  isClearing = false,
  onChangeContent,
  onManualSave,
  onClearNote,
}: MeetingNotepadPanelProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [mode, setMode] = useState<"write" | "preview">("write");
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);

  const stats = countNoteStats(content);
  const previewBlocks = mode === "preview" ? parseMarkdownBlocks(content) : [];
  const isBusy = saveStatus === "saving" || isClearing;

  const handleFormat = (action: NotepadFormatAction) => {
    const textarea = textareaRef.current;
    const selStart = textarea?.selectionStart ?? content.length;
    const selEnd = textarea?.selectionEnd ?? content.length;

    const result = applyMarkdownFormat(content, selStart, selEnd, action);
    onChangeContent(result.nextContent);

    if (textarea) {
      requestAnimationFrame(() => {
        textarea.focus();
        textarea.setSelectionRange(
          result.nextSelectionStart,
          result.nextSelectionEnd
        );
      });
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      void onManualSave();
    }
  };

  const handleConfirmClear = async () => {
    await onClearNote();
    setConfirmClearOpen(false);
    setMode("write");
  };

  return (
    <section
      aria-labelledby="meeting-notepad-heading"
      className="rounded-xl border border-[#EAECEF] bg-white"
    >
      {/* Header */}
      <div className="border-b border-[#F1F2F6] px-6 py-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2
                id="meeting-notepad-heading"
                className="text-base font-semibold tracking-tight text-[#111827]"
              >
                Meeting Notepad
              </h2>

              {/* Clear Autosave Status Indicator */}
              {saveStatus === "saving" ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-[#6346FF]">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  <span>Saving...</span>
                </span>
              ) : saveStatus === "saved" ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-[#15803D]">
                  <Check className="h-3.5 w-3.5" />
                  <span>Saved</span>
                </span>
              ) : saveStatus === "error" ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-[#B91C1C]">
                  <AlertCircle className="h-3.5 w-3.5" />
                  <span>Save failed</span>
                </span>
              ) : saveStatus === "dirty" ? (
                <span className="text-xs font-medium text-[#B45309]">
                  Unsaved changes
                </span>
              ) : null}
            </div>

            <p className="mt-1 text-xs text-[#6B7280] tabular-nums">
              {updatedAt
                ? `Last updated ${formatMeetingDate(updatedAt)}`
                : "Private personal notes for this meeting. Autosaves after you pause typing."}
            </p>
          </div>

          {/* Actions: Save & Clear */}
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={isLoading || isBusy}
              onClick={() => void onManualSave()}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#6346FF] px-3 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap cursor-pointer"
            >
              {saveStatus === "saving" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              <span>Save</span>
            </button>

            {(content.length > 0 || hasSavedNote) && !confirmClearOpen ? (
              <button
                type="button"
                disabled={isLoading || isBusy}
                onClick={() => setConfirmClearOpen(true)}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3 text-xs font-medium text-[#4B5563] transition-colors hover:border-[#FECACA] hover:bg-[#FEF2F2] hover:text-[#B91C1C] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Clear</span>
              </button>
            ) : null}
          </div>
        </div>

        {/* Inline Clear Confirmation */}
        {confirmClearOpen ? (
          <div
            role="alertdialog"
            aria-label="Confirm clear note"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#991B1B]"
          >
            <span>
              Clear all content from this meeting note? This removes the saved note.
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={isClearing}
                onClick={() => setConfirmClearOpen(false)}
                className="rounded-md border border-[#EAECEF] bg-white px-2.5 py-1 text-xs font-medium text-[#374151] hover:bg-[#F5F6F8] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isClearing}
                onClick={() => void handleConfirmClear()}
                className="inline-flex items-center gap-1 rounded-md bg-[#DC2626] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#B91C1C] disabled:opacity-60 cursor-pointer"
              >
                {isClearing ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : null}
                <span>Confirm Clear</span>
              </button>
            </div>
          </div>
        ) : null}

        {/* Error Banner (preserves unsaved text) */}
        {error ? (
          <div
            role="alert"
            className="mt-4 flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span>{error} Your unsaved edits are still preserved below.</span>
            </div>
            <button
              type="button"
              onClick={() => void onManualSave()}
              className="shrink-0 font-semibold text-red-800 underline hover:text-red-950 cursor-pointer"
            >
              Retry save
            </button>
          </div>
        ) : null}

        {/* Toolbar & Write/Preview Switch */}
        {!isLoading ? (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#F5F6F8] px-2 py-1.5">
            <div className="flex flex-wrap items-center gap-1">
              <button
                type="button"
                disabled={mode !== "write"}
                onClick={() => handleFormat("heading")}
                title="Heading (##)"
                aria-label="Heading"
                className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-xs font-medium text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
              >
                <Heading2 className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Heading</span>
              </button>
              <button
                type="button"
                disabled={mode !== "write"}
                onClick={() => handleFormat("bold")}
                title="Bold (**text**)"
                aria-label="Bold"
                className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-xs font-medium text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
              >
                <Bold className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                disabled={mode !== "write"}
                onClick={() => handleFormat("italic")}
                title="Italic (*text*)"
                aria-label="Italic"
                className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-xs font-medium text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
              >
                <Italic className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                disabled={mode !== "write"}
                onClick={() => handleFormat("bullet")}
                title="Bulleted list (- item)"
                aria-label="Bulleted list"
                className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-xs font-medium text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
              >
                <List className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                disabled={mode !== "write"}
                onClick={() => handleFormat("numbered")}
                title="Numbered list (1. item)"
                aria-label="Numbered list"
                className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-xs font-medium text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
              >
                <ListOrdered className="h-3.5 w-3.5" />
              </button>
            </div>

            <div
              role="tablist"
              aria-label="Notepad mode"
              className="inline-flex items-center gap-1 rounded-md bg-white p-0.5 border border-[#EAECEF]"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mode === "write"}
                onClick={() => setMode("write")}
                className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  mode === "write"
                    ? "bg-[#F4F1FF] text-[#6346FF]"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Pencil className="h-3 w-3" />
                <span>Write</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "preview"}
                onClick={() => setMode("preview")}
                className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  mode === "preview"
                    ? "bg-[#F4F1FF] text-[#6346FF]"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Eye className="h-3 w-3" />
                <span>Preview</span>
              </button>
            </div>
          </div>
        ) : null}
      </div>

      {/* Body */}
      <div className="px-6 py-5">
        {isLoading ? (
          <div className="animate-pulse space-y-3 py-2">
            <div className="h-4 w-32 rounded bg-[#F1F2F6]" />
            <div className="h-44 rounded-lg bg-[#FAFAFC]" />
          </div>
        ) : mode === "write" ? (
          <div>
            <textarea
              ref={textareaRef}
              value={content}
              onChange={(event) => onChangeContent(event.target.value)}
              onKeyDown={handleKeyDown}
              rows={12}
              aria-label="Meeting notes editor"
              placeholder="Write your personal notes, follow-ups, or Markdown lists for this meeting..."
              className="w-full resize-y rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-4 py-3 text-sm leading-relaxed text-[#111827] placeholder:text-[#9CA3AF] transition-colors focus:border-[#6346FF] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#6346FF]/15"
            />
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#6B7280] tabular-nums">
              <span>
                Supports headings (##), **bold**, *italic*, and bullet/numbered lists. Press Ctrl/Cmd+S to save.
              </span>
              <span>
                {stats.words} {stats.words === 1 ? "word" : "words"} ·{" "}
                {stats.characters} chars
              </span>
            </div>
          </div>
        ) : previewBlocks.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-6 py-10 text-center">
            <NotebookPen className="mx-auto h-6 w-6 text-[#9CA3AF]" />
            <h3 className="mt-3 text-sm font-semibold text-[#111827]">
              No notes yet
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-[#6B7280]">
              Switch to Write mode to jot down private notes for this meeting.
            </p>
          </div>
        ) : (
          <div className="min-h-[260px] space-y-3 rounded-lg border border-[#F1F2F6] bg-[#FAFAFC] px-5 py-4 text-sm leading-relaxed text-[#374151]">
            {previewBlocks.map((block, idx) => {
              if (block.type === "heading") {
                return (
                  <h3
                    key={idx}
                    className={`font-semibold text-[#111827] ${
                      block.level === 1
                        ? "text-base"
                        : block.level === 2
                          ? "text-[15px]"
                          : "text-sm"
                    }`}
                  >
                    {renderInlineTokens(block.text)}
                  </h3>
                );
              }
              if (block.type === "ul") {
                return (
                  <ul key={idx} className="list-disc space-y-1 pl-5">
                    {block.items.map((item, itemIdx) => (
                      <li key={itemIdx}>{renderInlineTokens(item)}</li>
                    ))}
                  </ul>
                );
              }
              if (block.type === "ol") {
                return (
                  <ol key={idx} className="list-decimal space-y-1 pl-5">
                    {block.items.map((item, itemIdx) => (
                      <li key={itemIdx}>{renderInlineTokens(item)}</li>
                    ))}
                  </ol>
                );
              }
              return (
                <p key={idx} className="whitespace-pre-wrap">
                  {renderInlineTokens(block.text)}
                </p>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
