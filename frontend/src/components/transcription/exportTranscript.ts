import { Meeting, TranscriptResponse, TranscriptSegment } from "../../types/api";
import { formatProviderName, formatSegmentTimestamp } from "./formatters";

export type TranscriptExportFormat = "txt" | "md" | "pdf";

export interface TranscriptExportInput {
  meeting: Meeting;
  transcript: TranscriptResponse;
  segments: TranscriptSegment[];
  includeSpeakerLabels: boolean;
}

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function getTranscriptExportBaseName(meeting: Meeting): string {
  const slug = meeting.title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60)
    .replace(/-+$/g, "");
  return slug ? `${slug}-transcript` : "transcript";
}

function getExportSegments(input: TranscriptExportInput): TranscriptSegment[] {
  if (input.segments.length > 0) return input.segments;
  const fullText = input.transcript.full_text?.trim() ?? "";
  if (!fullText) return [];
  return [
    {
      id: `${input.transcript.id}-fulltext`,
      sequence_number: 0,
      speaker_label: null,
      text: fullText,
      start_time: null,
      end_time: null,
      confidence: null,
    },
  ];
}

function getMetaLines(input: TranscriptExportInput): string[] {
  const { meeting, transcript } = input;
  const lines: string[] = [];
  if (meeting.meeting_date) lines.push(`Date: ${meeting.meeting_date.slice(0, 10)}`);
  lines.push(`Provider: ${formatProviderName(transcript.provider)}`);
  if (transcript.language) lines.push(`Language: ${transcript.language.toUpperCase()}`);
  if (transcript.duration !== null && transcript.duration > 0) {
    lines.push(`Duration: ${formatSegmentTimestamp(transcript.duration)}`);
  }
  if (meeting.participants.length > 0) {
    lines.push(`Participants: ${meeting.participants.join(", ")}`);
  }
  return lines;
}

export function buildTranscriptTxt(input: TranscriptExportInput): string {
  const header = [input.meeting.title, ...getMetaLines(input)].join("\n");
  const body = getExportSegments(input)
    .map((segment) => {
      const timePrefix =
        segment.start_time !== null
          ? `[${formatSegmentTimestamp(segment.start_time)}] `
          : "";
      const speakerPrefix =
        input.includeSpeakerLabels && segment.speaker_label
          ? `${segment.speaker_label}: `
          : "";
      return `${timePrefix}${speakerPrefix}${segment.text}`;
    })
    .join("\n");
  return body ? `${header}\n\n${body}\n` : `${header}\n`;
}

export function buildTranscriptMarkdown(input: TranscriptExportInput): string {
  const meta = getMetaLines(input)
    .map((line) => `- ${line}`)
    .join("\n");
  const body = getExportSegments(input)
    .map((segment) => {
      const headingParts: string[] = [];
      if (segment.start_time !== null) {
        headingParts.push(`[${formatSegmentTimestamp(segment.start_time)}]`);
      }
      if (input.includeSpeakerLabels && segment.speaker_label) {
        headingParts.push(`**${segment.speaker_label}:**`);
      }
      const heading = headingParts.join(" ");
      return heading ? `${heading}\n${segment.text}` : segment.text;
    })
    .join("\n\n");
  return `# ${input.meeting.title}\n\n${meta}\n\n---\n\n${body}\n`;
}

export function buildTranscriptPdfHtml(input: TranscriptExportInput): string {
  const title = escapeHtml(input.meeting.title);
  const meta = getMetaLines(input)
    .map((line) => `<div>${escapeHtml(line)}</div>`)
    .join("");
  const body = getExportSegments(input)
    .map((segment) => {
      const time =
        segment.start_time !== null
          ? `<span class="time">${formatSegmentTimestamp(segment.start_time)}</span>`
          : "";
      const speaker =
        input.includeSpeakerLabels && segment.speaker_label
          ? `<span class="speaker">${escapeHtml(segment.speaker_label)}</span>`
          : "";
      const heading = [speaker, time].filter(Boolean).join(" ");
      return `<div class="segment">${heading ? `<div class="heading">${heading}</div>` : ""}<p>${escapeHtml(segment.text)}</p></div>`;
    })
    .join("");
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>${escapeHtml(getTranscriptExportBaseName(input.meeting))}</title>
<style>
  @page { margin: 2cm; }
  body { font-family: Arial, Helvetica, sans-serif; color: #111827; font-size: 12pt; line-height: 1.5; }
  h1 { font-size: 20pt; margin: 0 0 8px; }
  .meta { color: #6b7280; font-size: 10pt; margin-bottom: 24px; }
  .segment { margin-bottom: 14px; break-inside: avoid; }
  .heading { margin-bottom: 2px; }
  .speaker { font-weight: bold; }
  .time { color: #6b7280; font-family: monospace; font-size: 10pt; }
  p { margin: 0; white-space: pre-wrap; }
</style>
</head>
<body>
<h1>${title}</h1>
<div class="meta">${meta}</div>
${body}
<script>window.onload = function () { window.print(); };</script>
</body>
</html>`;
}

export function downloadTextExport(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function exportTranscript(format: TranscriptExportFormat, input: TranscriptExportInput): void {
  const baseName = getTranscriptExportBaseName(input.meeting);
  if (format === "txt") {
    downloadTextExport(`${baseName}.txt`, buildTranscriptTxt(input), "text/plain;charset=utf-8");
    return;
  }
  if (format === "md") {
    downloadTextExport(`${baseName}.md`, buildTranscriptMarkdown(input), "text/markdown;charset=utf-8");
    return;
  }
  const printWindow = window.open("", "_blank");
  if (!printWindow) return;
  printWindow.document.write(buildTranscriptPdfHtml(input));
  printWindow.document.close();
  printWindow.focus();
}
