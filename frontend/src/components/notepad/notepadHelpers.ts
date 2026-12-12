export type NotepadFormatAction =
  | "heading"
  | "bold"
  | "italic"
  | "bullet"
  | "numbered";

export type NoteSaveStatus = "idle" | "dirty" | "saving" | "saved" | "error";

export interface MarkdownFormatResult {
  nextContent: string;
  nextSelectionStart: number;
  nextSelectionEnd: number;
}

/**
 * Apply lightweight Markdown formatting around the active selection or current line.
 * Keeps editing predictable in a plain `<textarea>` without heavy rich-text libraries.
 */
export function applyMarkdownFormat(
  content: string,
  selectionStart: number,
  selectionEnd: number,
  action: NotepadFormatAction
): MarkdownFormatResult {
  const start = Math.max(0, Math.min(selectionStart, content.length));
  const end = Math.max(start, Math.min(selectionEnd, content.length));

  if (action === "bold" || action === "italic") {
    const marker = action === "bold" ? "**" : "*";
    const selected = content.slice(start, end);
    if (selected.length > 0) {
      const wrapped = `${marker}${selected}${marker}`;
      return {
        nextContent: content.slice(0, start) + wrapped + content.slice(end),
        nextSelectionStart: start + marker.length,
        nextSelectionEnd: start + marker.length + selected.length,
      };
    }
    const placeholder = action === "bold" ? "bold text" : "italic text";
    const inserted = `${marker}${placeholder}${marker}`;
    return {
      nextContent: content.slice(0, start) + inserted + content.slice(end),
      nextSelectionStart: start + marker.length,
      nextSelectionEnd: start + marker.length + placeholder.length,
    };
  }

  // Line-based prefixes (heading, bullet, numbered)
  const lineStart = content.lastIndexOf("\n", Math.max(0, start - 1)) + 1;
  const rawLineEnd = content.indexOf("\n", end);
  const lineEnd = rawLineEnd === -1 ? content.length : rawLineEnd;
  const block = content.slice(lineStart, lineEnd);
  const lines = block.split("\n");

  const formattedLines = lines.map((line, index) => {
    if (action === "heading") {
      return line.startsWith("## ") ? line.slice(3) : `## ${line}`;
    }
    if (action === "bullet") {
      return line.startsWith("- ") ? line.slice(2) : `- ${line}`;
    }
    const numPrefix = `${index + 1}. `;
    return /^\d+\.\s/.test(line) ? line.replace(/^\d+\.\s/, "") : `${numPrefix}${line}`;
  });

  const replacement = formattedLines.join("\n");
  const nextContent =
    content.slice(0, lineStart) + replacement + content.slice(lineEnd);

  return {
    nextContent,
    nextSelectionStart: lineStart,
    nextSelectionEnd: lineStart + replacement.length,
  };
}

export interface InlineToken {
  type: "text" | "bold" | "italic";
  value: string;
}

/**
 * Parse `**bold**` and `*italic*` spans safely into React-renderable tokens.
 */
export function parseInlineMarkdown(text: string): InlineToken[] {
  const tokens: InlineToken[] = [];
  const regex = /(\*\*[^*\n]+\*\*|\*[^*\n]+\*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push({ type: "text", value: text.slice(lastIndex, match.index) });
    }
    const raw = match[0];
    if (raw.startsWith("**") && raw.endsWith("**")) {
      tokens.push({ type: "bold", value: raw.slice(2, -2) });
    } else if (raw.startsWith("*") && raw.endsWith("*")) {
      tokens.push({ type: "italic", value: raw.slice(1, -1) });
    }
    lastIndex = regex.lastIndex;
  }

  if (lastIndex < text.length) {
    tokens.push({ type: "text", value: text.slice(lastIndex) });
  }

  return tokens;
}

export type MarkdownBlock =
  | { type: "heading"; level: 1 | 2 | 3; text: string }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] }
  | { type: "paragraph"; text: string };

/**
 * Convert plain text + lightweight Markdown into structured blocks for safe preview.
 */
export function parseMarkdownBlocks(content: string): MarkdownBlock[] {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: MarkdownBlock[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    const headingMatch = /^(#{1,3})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      const level = Math.min(3, headingMatch[1].length) as 1 | 2 | 3;
      blocks.push({ type: "heading", level, text: headingMatch[2] });
      i += 1;
      continue;
    }

    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ""));
        i += 1;
      }
      blocks.push({ type: "ul", items });
      continue;
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push({ type: "ol", items });
      continue;
    }

    const paragraphLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,3})\s+/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paragraphLines.push(lines[i]);
      i += 1;
    }
    blocks.push({ type: "paragraph", text: paragraphLines.join("\n") });
  }

  return blocks;
}

export function countNoteStats(content: string): {
  characters: number;
  words: number;
} {
  const trimmed = content.trim();
  return {
    characters: content.length,
    words: trimmed ? trimmed.split(/\s+/).length : 0,
  };
}
