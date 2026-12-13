"use client";

import { DragEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  FileCode2,
  FileDown,
  FileText,
  Info,
  Loader2,
  Mic,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  UploadCloud,
  Users,
  X,
} from "lucide-react";
import {
  Meeting,
  ProviderAvailability,
  TranscriptionProvider,
  TranscriptionStatus,
  TranscriptionStatusResponse,
  TranscriptImportFormat,
  TranscriptResponse,
  TranscriptSegment,
} from "../../types/api";
import { validateTranscriptFile } from "../meetings/CreateMeetingModal";
import { formatDuration, formatFileSize } from "../meetings/formatters";
import {
  buildCopyableTranscript,
  formatProviderName,
  formatSegmentTimestamp,
  getSpeakerStyle,
} from "./formatters";
import {
  findTranscriptMatches,
  splitTextWithHighlights,
  stepMatchIndex,
} from "./transcriptSync";
import {
  exportTranscript,
  TranscriptExportFormat,
} from "./exportTranscript";

export type TranscriptDisplayMode = "with_speakers" | "without_speakers";

export interface TranscriptionPanelProps {
  meeting: Meeting;
  statusData: TranscriptionStatusResponse | null;
  transcript: TranscriptResponse | null;
  isLoadingStatus: boolean;
  isSubmitting: boolean;
  isImporting?: boolean;
  actionError: string | null;
  onStartTranscription: (provider: TranscriptionProvider) => Promise<void>;
  onRetryTranscription: (provider: TranscriptionProvider) => Promise<void>;
  onImportPastedTranscript?: (
    text: string,
    format: TranscriptImportFormat
  ) => Promise<void>;
  onUploadTranscriptFile?: (file: File) => Promise<void>;
  /** Currently active segment ID synced from the Media Player or segment click. */
  activeSegmentId?: string | null;
  /** True while the docked media player is actively playing (auto-scrolls active cue). */
  isPlaying?: boolean;
  /** True when the meeting has playable audio/video media ready to seek. */
  hasPlayableMedia?: boolean;
  /** Callback fired when the user clicks a transcript segment to seek & highlight. */
  onSelectSegment?: (segment: TranscriptSegment) => void;
  /** Optional external search trigger (e.g., clicking a discussion topic). */
  externalSearchRequest?: { query: string; seq: number } | null;
}

const DEFAULT_PROVIDERS: ProviderAvailability[] = [
  {
    id: "groq",
    label: "Groq Whisper",
    model: "whisper-large-v3-turbo",
    supports_speaker_diarization: false,
    is_configured: true,
  },
  {
    id: "assemblyai",
    label: "AssemblyAI (Speaker Labels)",
    model: "universal-2",
    supports_speaker_diarization: true,
    is_configured: true,
  },
];

const STATUS_META_MAP: Record<
  TranscriptionStatus,
  { label: string; tone: string }
> = {
  none: { label: "Not transcribed", tone: "text-[#6B7280]" },
  pending: { label: "Queued", tone: "text-[#B45309]" },
  processing: { label: "Transcribing...", tone: "text-[#6346FF]" },
  completed: { label: "Completed", tone: "text-[#15803D]" },
  failed: { label: "Failed", tone: "text-[#B91C1C]" },
};

/**
 * Companion light-mode Transcript Workspace panel.
 *
 * Features:
 * - Bidirectional sync with the docked Media Player (click segment → seek & highlight;
 *   player time update → highlight & keep active segment in view)
 * - In-place case-insensitive transcript search with `<mark>` highlighting, match
 *   counter (`X / Y`), Previous/Next navigation, and scroll-to-selected match
 * - Graceful support for transcripts without speaker labels, without timestamps,
 *   or without an attached audio/video recording
 */
export function TranscriptionPanel({
  meeting,
  statusData,
  transcript,
  isLoadingStatus,
  isSubmitting,
  isImporting = false,
  actionError,
  onStartTranscription,
  onRetryTranscription,
  onImportPastedTranscript,
  onUploadTranscriptFile,
  activeSegmentId = null,
  isPlaying = false,
  hasPlayableMedia = false,
  onSelectSegment,
  externalSearchRequest = null,
}: TranscriptionPanelProps) {
  const providers =
    statusData?.available_providers && statusData.available_providers.length > 0
      ? statusData.available_providers
      : DEFAULT_PROVIDERS;

  const currentStatus: TranscriptionStatus = statusData?.status ?? "none";

  const [selectedProvider, setSelectedProvider] =
    useState<TranscriptionProvider>("groq");
  const [displayMode, setDisplayMode] =
    useState<TranscriptDisplayMode>("with_speakers");
  const [searchQuery, setSearchQuery] = useState("");
  const [activeMatchIdx, setActiveMatchIdx] = useState<number>(-1);
  const [copied, setCopied] = useState(false);
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const exportMenuRef = useRef<HTMLDivElement | null>(null);

  // Direct transcript paste / upload state (Milestone C)
  const [importDrawerOpen, setImportDrawerOpen] = useState(false);
  const [importTab, setImportTab] = useState<"paste" | "file">("paste");
  const [pasteFormat, setPasteFormat] = useState<TranscriptImportFormat>("txt");
  const [pasteText, setPasteText] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [isDraggingFile, setIsDraggingFile] = useState(false);
  const [localImportError, setLocalImportError] = useState<string | null>(null);

  const importFileInputRef = useRef<HTMLInputElement | null>(null);
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const segmentElementsRef = useRef<Map<string, HTMLElement>>(new Map());
  const matchElementsRef = useRef<Map<number, HTMLElement>>(new Map());

  // Apply external topic search requests cleanly
  useEffect(() => {
    if (externalSearchRequest && externalSearchRequest.query.trim()) {
      setSearchQuery(externalSearchRequest.query.trim());
    }
  }, [externalSearchRequest]);

  useEffect(() => {
    if (!exportMenuOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (
        exportMenuRef.current &&
        !exportMenuRef.current.contains(event.target as Node)
      ) {
        setExportMenuOpen(false);
      }
    };
    const handleEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") setExportMenuOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [exportMenuOpen]);

  // Sync default provider selector with the meeting's existing STT provider
  useEffect(() => {
    if (
      statusData?.provider === "groq" ||
      statusData?.provider === "assemblyai"
    ) {
      setSelectedProvider(statusData.provider);
    }
  }, [statusData?.provider]);

  // Default to "with_speakers" when speaker labels exist, otherwise "without_speakers"
  useEffect(() => {
    if (transcript) {
      setDisplayMode(
        transcript.has_speaker_labels ? "with_speakers" : "without_speakers"
      );
    }
  }, [transcript?.id, transcript?.has_speaker_labels]);

  const orderedSpeakers = useMemo(() => {
    if (!transcript) return [];
    const seen: string[] = [];
    for (const seg of transcript.segments) {
      if (seg.speaker_label && !seen.includes(seg.speaker_label)) {
        seen.push(seg.speaker_label);
      }
    }
    return seen;
  }, [transcript]);

  // Full-text fallback search matches when segments are empty
  const syntheticSegments = useMemo<TranscriptSegment[]>(() => {
    if (!transcript) return [];
    if (transcript.segments.length > 0) return transcript.segments;
    if (transcript.full_text && transcript.full_text.trim().length > 0) {
      return [
        {
          id: `${transcript.id}-fulltext`,
          sequence_number: 0,
          speaker_label: null,
          text: transcript.full_text,
          start_time: null,
          end_time: null,
          confidence: null,
        },
      ];
    }
    return [];
  }, [transcript]);

  const { matches, firstGlobalIndexBySegmentId } = useMemo(
    () => findTranscriptMatches(syntheticSegments, searchQuery),
    [syntheticSegments, searchQuery]
  );

  // Reset active match pointer whenever query or match list changes
  useEffect(() => {
    if (matches.length === 0) {
      setActiveMatchIdx(-1);
    } else {
      setActiveMatchIdx(0);
    }
  }, [searchQuery, matches.length]);

  // Scroll the selected search match `<mark>` smoothly into view inside the transcript pane
  useEffect(() => {
    if (activeMatchIdx < 0) return;
    const node = matchElementsRef.current.get(activeMatchIdx);
    if (node && typeof node.scrollIntoView === "function") {
      node.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [activeMatchIdx]);

  // Auto-scroll active segment inside the transcript container during media playback
  useEffect(() => {
    if (!activeSegmentId || !isPlaying || searchQuery.trim().length > 0) {
      return;
    }
    const container = scrollContainerRef.current;
    const segmentEl = segmentElementsRef.current.get(activeSegmentId);
    if (!container || !segmentEl) return;

    const containerRect = container.getBoundingClientRect();
    const segRect = segmentEl.getBoundingClientRect();
    const isAbove = segRect.top < containerRect.top + 24;
    const isBelow = segRect.bottom > containerRect.bottom - 24;

    if (isAbove || isBelow) {
      const targetTop =
        segmentEl.offsetTop - container.offsetTop - container.clientHeight / 3;
      container.scrollTo({
        top: Math.max(0, targetTop),
        behavior: "smooth",
      });
    }
  }, [activeSegmentId, isPlaying, searchQuery]);

  const selectedProviderMeta = providers.find((p) => p.id === selectedProvider);
  const statusMeta = STATUS_META_MAP[currentStatus] ?? STATUS_META_MAP.none;
  const isBusy =
    isSubmitting ||
    isImporting ||
    currentStatus === "pending" ||
    currentStatus === "processing";

  const canImportTranscript = Boolean(
    onImportPastedTranscript || onUploadTranscriptFile
  );

  const hasTranscriptContent =
    currentStatus === "completed" && Boolean(transcript);

  const handleSelectImportFile = (file: File) => {
    setLocalImportError(null);
    const validationError = validateTranscriptFile(file);
    if (validationError) {
      setLocalImportError(validationError);
      return;
    }
    setUploadFile(file);
  };

  const handleImportFileDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDraggingFile(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) {
      handleSelectImportFile(dropped);
    }
  };

  const handleSubmitImport = async () => {
    setLocalImportError(null);

    if (importTab === "paste") {
      if (!onImportPastedTranscript) return;
      if (!pasteText.trim()) {
        setLocalImportError("Please paste transcript text before importing.");
        return;
      }
      try {
        await onImportPastedTranscript(pasteText, pasteFormat);
        setPasteText("");
        setImportDrawerOpen(false);
      } catch (err) {
        setLocalImportError(
          err instanceof Error ? err.message : "Could not import transcript."
        );
      }
      return;
    }

    if (!onUploadTranscriptFile) return;
    if (!uploadFile) {
      setLocalImportError("Please choose a .txt, .vtt, or .json transcript file.");
      return;
    }
    const validationError = validateTranscriptFile(uploadFile);
    if (validationError) {
      setLocalImportError(validationError);
      return;
    }
    try {
      await onUploadTranscriptFile(uploadFile);
      setUploadFile(null);
      if (importFileInputRef.current) {
        importFileInputRef.current.value = "";
      }
      setImportDrawerOpen(false);
    } catch (err) {
      setLocalImportError(
        err instanceof Error ? err.message : "Could not upload transcript file."
      );
    }
  };

  const renderImportPanel = (compactHeading: string) => (
    <div className="rounded-xl border border-[#EAECEF] bg-[#FAFAFC] p-3.5 text-left">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#111827]">
          {compactHeading}
        </span>
        <div
          role="tablist"
          aria-label="Transcript import method"
          className="inline-flex rounded-lg border border-[#EAECEF] bg-white p-0.5 text-[11px]"
        >
          <button
            type="button"
            role="tab"
            aria-selected={importTab === "paste"}
            disabled={isImporting}
            onClick={() => {
              setLocalImportError(null);
              setImportTab("paste");
            }}
            className={`rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer ${
              importTab === "paste"
                ? "bg-[#6346FF] text-white"
                : "text-[#4B5563] hover:text-[#111827]"
            }`}
          >
            Paste Text
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={importTab === "file"}
            disabled={isImporting}
            onClick={() => {
              setLocalImportError(null);
              setImportTab("file");
            }}
            className={`rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer ${
              importTab === "file"
                ? "bg-[#6346FF] text-white"
                : "text-[#4B5563] hover:text-[#111827]"
            }`}
          >
            Upload File
          </button>
        </div>
      </div>

      {localImportError ? (
        <div
          role="alert"
          className="mt-2.5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
          <span>{localImportError}</span>
        </div>
      ) : null}

      {importTab === "paste" ? (
        <div className="mt-3 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <label
              htmlFor="panel-import-paste-text"
              className="text-[11px] font-medium text-[#4B5563]"
            >
              Paste TXT, VTT, or JSON transcript
            </label>
            <select
              aria-label="Transcript paste format"
              value={pasteFormat}
              disabled={isImporting}
              onChange={(event) =>
                setPasteFormat(event.target.value as TranscriptImportFormat)
              }
              className="rounded-md border border-[#D1D5DB] bg-white px-2 py-0.5 text-[11px] font-medium text-[#374151] focus:border-[#6346FF] focus:outline-none"
            >
              <option value="txt">TXT</option>
              <option value="vtt">VTT</option>
              <option value="json">JSON</option>
            </select>
          </div>
          <textarea
            id="panel-import-paste-text"
            rows={5}
            value={pasteText}
            disabled={isImporting}
            onChange={(event) => setPasteText(event.target.value)}
            placeholder={
              pasteFormat === "vtt"
                ? "WEBVTT\n\n00:00:01.000 --> 00:00:05.000\n<v Alex>Let's get started."
                : pasteFormat === "json"
                  ? '[{"speaker":"Alex","start_time":0,"end_time":5,"text":"Welcome everyone."}]'
                  : "[00:00] Alex: Welcome everyone.\n[00:12] Priya: Let's review the roadmap."
            }
            className="w-full rounded-lg border border-[#D1D5DB] bg-white px-3 py-2 font-mono text-xs text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
          />
        </div>
      ) : (
        <div className="mt-3">
          {!uploadFile ? (
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setIsDraggingFile(true);
              }}
              onDragLeave={() => setIsDraggingFile(false)}
              onDrop={handleImportFileDrop}
              onClick={() => importFileInputRef.current?.click()}
              className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-5 text-center transition-colors cursor-pointer ${
                isDraggingFile
                  ? "border-[#6346FF] bg-[#F4F1FF]"
                  : "border-[#D1D5DB] bg-white hover:border-[#6346FF]/70"
              }`}
            >
              <UploadCloud className="h-5 w-5 text-[#6346FF]" />
              <p className="mt-1.5 text-xs font-medium text-[#111827]">
                Drop transcript file or{" "}
                <span className="text-[#6346FF] underline">browse</span>
              </p>
              <p className="mt-0.5 text-[11px] text-[#6B7280]">
                Supports .txt, .vtt, and .json (up to 10 MB)
              </p>
            </div>
          ) : (
            <div className="flex items-center justify-between gap-2.5 rounded-lg border border-[#DDD6FE] bg-white p-2.5">
              <div className="flex min-w-0 items-center gap-2">
                <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#F4F1FF] text-[#6346FF]">
                  {uploadFile.name.toLowerCase().endsWith(".json") ? (
                    <FileCode2 className="h-3.5 w-3.5" />
                  ) : (
                    <FileText className="h-3.5 w-3.5" />
                  )}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-[#111827]">
                    {uploadFile.name}
                  </p>
                  <p className="text-[11px] text-[#6B7280] tabular-nums">
                    {formatFileSize(uploadFile.size)}
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={isImporting}
                onClick={() => {
                  setUploadFile(null);
                  if (importFileInputRef.current) {
                    importFileInputRef.current.value = "";
                  }
                }}
                aria-label="Remove selected transcript file"
                className="rounded p-1 text-[#6B7280] hover:bg-[#F5F6F8] hover:text-[#DC2626] cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <input
            ref={importFileInputRef}
            type="file"
            accept=".txt,.vtt,.json,text/plain,text/vtt,application/json"
            onChange={(event) => {
              const chosen = event.target.files?.[0];
              if (chosen) handleSelectImportFile(chosen);
            }}
            className="hidden"
          />
        </div>
      )}

      <div className="mt-3 flex items-center justify-end gap-2">
        {importDrawerOpen ? (
          <button
            type="button"
            disabled={isImporting}
            onClick={() => {
              setImportDrawerOpen(false);
              setLocalImportError(null);
            }}
            className="rounded-lg border border-[#EAECEF] bg-white px-3 py-1.5 text-xs font-medium text-[#4B5563] hover:bg-[#F5F6F8] disabled:opacity-50 cursor-pointer"
          >
            Cancel
          </button>
        ) : null}
        <button
          type="button"
          disabled={
            isImporting ||
            (importTab === "paste" ? !pasteText.trim() : !uploadFile)
          }
          onClick={() => void handleSubmitImport()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#6346FF] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:opacity-50 cursor-pointer"
        >
          {isImporting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Upload className="h-3.5 w-3.5" />
          )}
          <span>
            {isImporting
              ? "Importing..."
              : hasTranscriptContent
                ? "Replace Transcript"
                : "Import Transcript"}
          </span>
        </button>
      </div>
    </div>
  );

  const handleStepMatch = (direction: "next" | "prev") => {
    if (matches.length === 0) return;
    setActiveMatchIdx((prev) => stepMatchIndex(prev, matches.length, direction));
  };

  const handleSearchKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" && matches.length > 0) {
      event.preventDefault();
      handleStepMatch(event.shiftKey ? "prev" : "next");
    } else if (event.key === "Escape" && searchQuery) {
      event.preventDefault();
      setSearchQuery("");
    }
  };

  const handleCopyTranscript = async () => {
    if (!transcript) return;
    const includeSpeakers =
      displayMode === "with_speakers" && transcript.has_speaker_labels;
    const textToCopy = buildCopyableTranscript(transcript, includeSpeakers);
    if (!textToCopy) return;

    try {
      await navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard permissions may be restricted in some embedded contexts
    }
  };

  const handleExportTranscript = (format: TranscriptExportFormat) => {
    if (!transcript) return;
    setExportMenuOpen(false);
    exportTranscript(format, {
      meeting,
      transcript,
      segments: syntheticSegments,
      includeSpeakerLabels:
        displayMode === "with_speakers" && transcript.has_speaker_labels,
    });
  };

  const renderHighlightedText = (segment: TranscriptSegment) => {
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      return segment.text;
    }

    const tokens = splitTextWithHighlights(segment.text, trimmed);
    const baseGlobalIndex = firstGlobalIndexBySegmentId.get(segment.id) ?? -1;

    return tokens.map((token, idx) => {
      if (!token.isMatch) {
        return <span key={idx}>{token.text}</span>;
      }

      const globalMatchIndex =
        baseGlobalIndex >= 0 ? baseGlobalIndex + token.occurrenceInSegment : -1;
      const isSelectedMatch =
        globalMatchIndex >= 0 && globalMatchIndex === activeMatchIdx;

      return (
        <mark
          key={idx}
          ref={(el) => {
            if (globalMatchIndex < 0) return;
            if (el) {
              matchElementsRef.current.set(globalMatchIndex, el);
            } else {
              matchElementsRef.current.delete(globalMatchIndex);
            }
          }}
          className={`rounded-xs px-0.5 transition-colors ${
            isSelectedMatch
              ? "bg-[#6346FF] text-white"
              : "bg-amber-200/80 text-[#111827]"
          }`}
        >
          {token.text}
        </mark>
      );
    });
  };

  matchElementsRef.current.clear();

  return (
    <section
      aria-labelledby="transcription-section-heading"
      className="flex flex-col rounded-xl border border-[#EAECEF] bg-white"
    >
      {/* Top Header & Provider Controls */}
      <div className="border-b border-[#F1F2F6] px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2
                id="transcription-section-heading"
                className="text-base font-semibold tracking-tight text-[#111827]"
              >
                Transcript
              </h2>
              <span aria-hidden="true" className="text-[#D1D5DB]">
                ·
              </span>
              <span className={`text-xs font-medium ${statusMeta.tone}`}>
                {statusMeta.label}
              </span>
            </div>

            {hasTranscriptContent && transcript ? (
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[#6B7280] tabular-nums">
                <span>{formatProviderName(transcript.provider)}</span>
                {transcript.language ? (
                  <>
                    <span aria-hidden="true">·</span>
                    <span className="uppercase">{transcript.language}</span>
                  </>
                ) : null}
                {transcript.duration !== null ? (
                  <>
                    <span aria-hidden="true">·</span>
                    <span>
                      {formatDuration(Math.round(transcript.duration))}
                    </span>
                  </>
                ) : null}
              </div>
            ) : meeting.has_recording && selectedProviderMeta ? (
              <p className="mt-1 text-xs text-[#6B7280]">
                {selectedProviderMeta.model} ·{" "}
                {selectedProviderMeta.supports_speaker_diarization
                  ? "Speaker labels enabled"
                  : "Timestamps only"}
              </p>
            ) : null}
          </div>

          <div className="flex items-center gap-1.5">
            {canImportTranscript &&
            currentStatus !== "pending" &&
            currentStatus !== "processing" &&
            (hasTranscriptContent || meeting.has_recording) ? (
              <button
                type="button"
                onClick={() => {
                  setLocalImportError(null);
                  setImportDrawerOpen((prev) => !prev);
                }}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-2.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Upload className="h-3.5 w-3.5 text-[#6B7280]" />
                <span>{hasTranscriptContent ? "Replace" : "Import"}</span>
              </button>
            ) : null}

            {hasTranscriptContent && transcript ? (
              <button
                type="button"
                onClick={() => void handleCopyTranscript()}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-2.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap shrink-0 cursor-pointer"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[#16A34A]" />
                    <span className="text-[#15803D]">Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5 text-[#6B7280]" />
                    <span>Copy</span>
                  </>
                )}
              </button>
            ) : null}

            {hasTranscriptContent && transcript ? (
              <div ref={exportMenuRef} className="relative shrink-0">
                <button
                  type="button"
                  aria-haspopup="menu"
                  aria-expanded={exportMenuOpen}
                  onClick={() => setExportMenuOpen((prev) => !prev)}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-2.5 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap cursor-pointer"
                >
                  <Download className="h-3.5 w-3.5 text-[#6B7280]" />
                  <span>Export</span>
                  <ChevronDown className="h-3.5 w-3.5 text-[#6B7280]" />
                </button>
                {exportMenuOpen ? (
                  <div
                    role="menu"
                    aria-label="Export transcript"
                    className="absolute right-0 top-full z-20 mt-1.5 w-44 rounded-lg border border-[#EAECEF] bg-white p-1 shadow-lg"
                  >
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => handleExportTranscript("pdf")}
                      className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
                    >
                      <FileDown className="h-3.5 w-3.5 text-[#6B7280]" />
                      <span>Export as PDF</span>
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => handleExportTranscript("md")}
                      className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
                    >
                      <FileCode2 className="h-3.5 w-3.5 text-[#6B7280]" />
                      <span>Export as Markdown</span>
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => handleExportTranscript("txt")}
                      className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] cursor-pointer"
                    >
                      <FileText className="h-3.5 w-3.5 text-[#6B7280]" />
                      <span>Export as TXT</span>
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        </div>

        {/* Provider Selector & Action Bar (shown when recording is attached) */}
        {meeting.has_recording ? (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <label
              htmlFor="transcription-provider-select"
              className="sr-only"
            >
              Transcription provider
            </label>
            <select
              id="transcription-provider-select"
              value={selectedProvider}
              disabled={isBusy}
              onChange={(e) =>
                setSelectedProvider(e.target.value as TranscriptionProvider)
              }
              className="h-8 min-w-0 flex-1 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-2.5 text-xs font-medium text-[#111827] transition-colors focus:border-[#6346FF] focus:bg-white focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
            >
              {providers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                  {!item.is_configured ? " (Not configured)" : ""}
                </option>
              ))}
            </select>

            {currentStatus === "failed" ? (
              <button
                type="button"
                disabled={isBusy}
                onClick={() => void onRetryTranscription(selectedProvider)}
                className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg bg-[#6346FF] px-3 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
              >
                {isSubmitting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5" />
                )}
                <span>Retry</span>
              </button>
            ) : currentStatus === "completed" ? (
              <button
                type="button"
                disabled={isBusy}
                onClick={() => void onStartTranscription(selectedProvider)}
                className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
              >
                {isSubmitting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5" />
                )}
                <span>Re-transcribe</span>
              </button>
            ) : (
              <button
                type="button"
                disabled={isBusy}
                onClick={() => void onStartTranscription(selectedProvider)}
                className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg bg-[#6346FF] px-3.5 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap shrink-0 cursor-pointer"
              >
                {isBusy ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>
                      {currentStatus === "processing"
                        ? "Transcribing..."
                        : "Starting..."}
                    </span>
                  </>
                ) : (
                  <>
                    <Mic className="h-3.5 w-3.5" />
                    <span>Start Transcription</span>
                  </>
                )}
              </button>
            )}
          </div>
        ) : null}

        {meeting.has_recording &&
        selectedProviderMeta &&
        !selectedProviderMeta.is_configured ? (
          <p className="mt-2 text-[11px] font-medium text-[#B45309]">
            Add this provider&apos;s API key to backend/.env before starting, or paste/upload a transcript above.
          </p>
        ) : null}

        {actionError ? (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <span>{actionError}</span>
          </div>
        ) : null}
      </div>

      {/* Transcript Body */}
      <div className="space-y-4 p-5">
        {importDrawerOpen &&
        canImportTranscript &&
        currentStatus !== "pending" &&
        currentStatus !== "processing"
          ? renderImportPanel(
              hasTranscriptContent
                ? "Replace transcript (TXT, VTT, JSON)"
                : "Import transcript (TXT, VTT, JSON)"
            )
          : null}

        {isLoadingStatus && !statusData && !transcript ? (
          <div className="animate-pulse space-y-3 py-2">
            <div className="h-4 w-36 rounded bg-[#F1F2F6]" />
            <div className="h-14 rounded-lg bg-[#FAFAFC]" />
            <div className="h-14 rounded-lg bg-[#FAFAFC]" />
          </div>
        ) : currentStatus === "pending" || currentStatus === "processing" ? (
          <div className="space-y-4">
            <div className="flex items-start gap-3 rounded-lg border border-[#E6E1FF] bg-[#F8F7FF] p-3.5">
              <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#6346FF]" />
              <div>
                <p className="text-xs font-semibold text-[#111827]">
                  {currentStatus === "pending"
                    ? `Queued with ${formatProviderName(statusData?.provider ?? selectedProvider)}`
                    : `Transcribing with ${formatProviderName(statusData?.provider ?? selectedProvider)}...`}
                </p>
                <p className="mt-1 text-xs leading-relaxed text-[#4B5563]">
                  {meeting.file_type === "video"
                    ? "Extracting audio and running speech-to-text. This panel refreshes automatically."
                    : "Processing your recording. This panel refreshes automatically when complete."}
                </p>
              </div>
            </div>
            <div className="animate-pulse space-y-2.5" aria-hidden="true">
              <div className="h-12 rounded-lg bg-[#FAFAFC]" />
              <div className="h-12 rounded-lg bg-[#FAFAFC]" />
              <div className="h-12 rounded-lg bg-[#FAFAFC]" />
            </div>
          </div>
        ) : currentStatus === "failed" ? (
          <div className="rounded-lg border border-red-200 bg-red-50/70 p-4">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <div className="min-w-0 flex-1">
                <h3 className="text-xs font-semibold text-red-900">
                  Transcription failed
                  {statusData?.provider
                    ? ` (${formatProviderName(statusData.provider)})`
                    : ""}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-red-800">
                  {statusData?.error_message ||
                    "The transcription provider returned an error. Your recording is still safely stored and ready to retry."}
                </p>
                {meeting.has_recording ? (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void onRetryTranscription(selectedProvider)}
                    className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-60 cursor-pointer"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    <span>Retry with {formatProviderName(selectedProvider)}</span>
                  </button>
                ) : null}
              </div>
            </div>
          </div>
        ) : hasTranscriptContent && transcript ? (
          <div className="space-y-3.5">
            {/* In-Place Transcript Search Bar with Match Counter & Prev/Next Controls */}
            <div className="space-y-2.5">
              {syntheticSegments.length > 0 ? (
                <div className="space-y-1.5">
                  <div className="flex items-center gap-1.5">
                    <label className="relative block flex-1">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9CA3AF]" />
                      <input
                        type="search"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        onKeyDown={handleSearchKeyDown}
                        placeholder="Search transcript..."
                        aria-label="Search transcript"
                        className="w-full rounded-lg border border-[#EAECEF] bg-[#FAFAFC] py-1.5 pl-8 pr-7 text-xs text-[#111827] placeholder:text-[#9CA3AF] transition-colors focus:border-[#6346FF] focus:bg-white focus:outline-none"
                      />
                      {searchQuery ? (
                        <button
                          type="button"
                          onClick={() => setSearchQuery("")}
                          aria-label="Clear transcript search"
                          className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#9CA3AF] hover:text-[#374151] cursor-pointer"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      ) : null}
                    </label>

                    {searchQuery.trim().length > 0 ? (
                      <div className="flex shrink-0 items-center gap-1 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-2 py-1">
                        <span
                          aria-live="polite"
                          className="min-w-[44px] text-center font-mono text-[11px] font-medium text-[#4B5563] tabular-nums"
                        >
                          {matches.length > 0
                            ? `${activeMatchIdx + 1}/${matches.length}`
                            : "0/0"}
                        </span>
                        <button
                          type="button"
                          disabled={matches.length === 0}
                          onClick={() => handleStepMatch("prev")}
                          aria-label="Previous match"
                          title="Previous match (Shift+Enter)"
                          className="rounded p-0.5 text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
                        >
                          <ChevronUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={matches.length === 0}
                          onClick={() => handleStepMatch("next")}
                          aria-label="Next match"
                          title="Next match (Enter)"
                          className="rounded p-0.5 text-[#4B5563] transition-colors hover:bg-white hover:text-[#111827] disabled:opacity-40 cursor-pointer"
                        >
                          <ChevronDown className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ) : null}
                  </div>

                  {searchQuery.trim().length > 0 && matches.length === 0 ? (
                    <p className="text-[11px] text-[#6B7280]">
                      No matches found for &ldquo;{searchQuery.trim()}&rdquo;.
                    </p>
                  ) : null}
                </div>
              ) : null}

              <div
                role="tablist"
                aria-label="Transcript display format"
                className="inline-flex w-full rounded-lg bg-[#F5F6F8] p-1"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={displayMode === "with_speakers"}
                  onClick={() => setDisplayMode("with_speakers")}
                  className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                    displayMode === "with_speakers"
                      ? "bg-white text-[#111827] shadow-xs"
                      : "text-[#6B7280] hover:text-[#111827]"
                  }`}
                >
                  <Users className="h-3.5 w-3.5" />
                  <span>With Speakers</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={displayMode === "without_speakers"}
                  onClick={() => setDisplayMode("without_speakers")}
                  className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                    displayMode === "without_speakers"
                      ? "bg-white text-[#111827] shadow-xs"
                      : "text-[#6B7280] hover:text-[#111827]"
                  }`}
                >
                  <FileText className="h-3.5 w-3.5" />
                  <span>Plain Text</span>
                </button>
              </div>
            </div>

            {displayMode === "with_speakers" &&
            !transcript.has_speaker_labels ? (
              <div className="flex items-start gap-2 rounded-lg bg-[#FAFAFC] px-3 py-2.5 text-xs text-[#4B5563]">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#6346FF]" />
                <span>
                  {meeting.has_recording ? (
                    <>
                      Speaker labels require{" "}
                      <strong className="font-medium text-[#111827]">
                        AssemblyAI
                      </strong>
                      . Switch providers above and click Re-transcribe to detect
                      speakers.
                    </>
                  ) : (
                    "This transcript does not include speaker labels."
                  )}
                </span>
              </div>
            ) : null}

            {/* Scrollable Interactive Utterance List */}
            {syntheticSegments.length > 0 ? (
              <div
                ref={scrollContainerRef}
                className="max-h-[calc(100vh-24rem)] min-h-[260px] space-y-1 overflow-y-auto pr-1"
              >
                {syntheticSegments.map((segment) => {
                  const showSpeaker =
                    displayMode === "with_speakers" &&
                    Boolean(segment.speaker_label);
                  const speakerStyle = segment.speaker_label
                    ? getSpeakerStyle(segment.speaker_label, orderedSpeakers)
                    : null;
                  const isActive = activeSegmentId === segment.id;
                  const hasTimestamp = segment.start_time !== null;
                  const formattedTime = formatSegmentTimestamp(
                    segment.start_time
                  );

                  return (
                    <article
                      key={segment.id}
                      ref={(el) => {
                        if (el) {
                          segmentElementsRef.current.set(segment.id, el);
                        } else {
                          segmentElementsRef.current.delete(segment.id);
                        }
                      }}
                      data-active={isActive ? "true" : "false"}
                      onClick={() => onSelectSegment?.(segment)}
                      role={onSelectSegment ? "button" : undefined}
                      tabIndex={onSelectSegment ? 0 : undefined}
                      onKeyDown={(event) => {
                        if (
                          onSelectSegment &&
                          (event.key === "Enter" || event.key === " ")
                        ) {
                          event.preventDefault();
                          onSelectSegment(segment);
                        }
                      }}
                      title={
                        hasTimestamp && hasPlayableMedia
                          ? `Seek player to ${formattedTime}`
                          : hasTimestamp
                            ? `Timestamp ${formattedTime}`
                            : undefined
                      }
                      className={`rounded-lg px-3 py-2.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6346FF]/40 ${
                        onSelectSegment ? "cursor-pointer" : ""
                      } ${
                        isActive
                          ? "bg-[#F4F1FF] ring-1 ring-[#D9D1FF]"
                          : "hover:bg-[#FAFAFC]"
                      }`}
                    >
                      {showSpeaker && segment.speaker_label && speakerStyle ? (
                        <div className="space-y-1">
                          <div className="flex items-center gap-2 text-xs">
                            <span
                              className={`font-semibold ${
                                isActive ? "text-[#6346FF]" : "text-[#111827]"
                              }`}
                            >
                              {segment.speaker_label}
                            </span>
                            {hasTimestamp ? (
                              <span
                                className={`font-mono text-[11px] tabular-nums ${
                                  isActive
                                    ? "font-medium text-[#6346FF]"
                                    : "text-[#6B7280]"
                                }`}
                              >
                                {formattedTime}
                              </span>
                            ) : null}
                          </div>
                          <p className="text-[13.5px] leading-relaxed text-[#374151]">
                            {renderHighlightedText(segment)}
                          </p>
                        </div>
                      ) : (
                        <div className="flex items-start gap-3">
                          {hasTimestamp ? (
                            <span
                              className={`mt-0.5 w-11 shrink-0 font-mono text-[11px] tabular-nums ${
                                isActive
                                  ? "font-semibold text-[#6346FF]"
                                  : "text-[#6B7280]"
                              }`}
                            >
                              {formattedTime}
                            </span>
                          ) : null}
                          <p className="min-w-0 flex-1 text-[13.5px] leading-relaxed text-[#374151]">
                            {renderHighlightedText(segment)}
                          </p>
                        </div>
                      )}
                    </article>
                  );
                })}
              </div>
            ) : (
              <p className="py-6 text-center text-xs text-[#6B7280]">
                Transcription completed, but no spoken text was detected.
              </p>
            )}
          </div>
        ) : !meeting.has_recording ? (
          canImportTranscript ? (
            <div className="space-y-3">
              <p className="text-xs leading-relaxed text-[#6B7280]">
                No audio/video recording is attached. Paste transcript text or upload a{" "}
                <strong className="font-medium text-[#111827]">.txt</strong>,{" "}
                <strong className="font-medium text-[#111827]">.vtt</strong>, or{" "}
                <strong className="font-medium text-[#111827]">.json</strong> file to unlock AI summaries and action item extraction.
              </p>
              {renderImportPanel("Import Transcript")}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-5 py-9 text-center">
              <FileText className="mx-auto h-6 w-6 text-[#9CA3AF]" />
              <h3 className="mt-2.5 text-sm font-semibold text-[#111827]">
                No recording or transcript attached
              </h3>
              <p className="mx-auto mt-1 max-w-xs text-xs leading-relaxed text-[#6B7280]">
                Upload a recording or import a transcript file to view segments here.
              </p>
            </div>
          )
        ) : (
          <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#FAFAFC] px-5 py-9 text-center">
            <Mic className="mx-auto h-6 w-6 text-[#6346FF]" />
            <h3 className="mt-2.5 text-sm font-semibold text-[#111827]">
              Ready to transcribe
            </h3>
            <p className="mx-auto mt-1 max-w-xs text-xs leading-relaxed text-[#6B7280]">
              Choose Groq Whisper or AssemblyAI above and click{" "}
              <strong className="font-medium text-[#111827]">
                Start Transcription
              </strong>
              , or paste/upload a transcript file above.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
