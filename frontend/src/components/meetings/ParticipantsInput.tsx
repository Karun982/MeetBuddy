"use client";

import { KeyboardEvent, useState } from "react";
import { Plus, Users, X } from "lucide-react";

interface ParticipantsInputProps {
  id: string;
  label?: string;
  participants: string[];
  onChange: (next: string[]) => void;
  disabled?: boolean;
  placeholder?: string;
}

const MAX_PARTICIPANTS = 50;
const MAX_PARTICIPANT_NAME_LENGTH = 120;

/**
 * Normalize and merge comma/newline-separated participant names with
 * case-insensitive deduplication matching the FastAPI backend contract.
 */
export function mergeParticipantNames(existing: string[], rawInput: string): string[] {
  const parts = rawInput
    .split(/[,;\n]+/)
    .map((item) => item.trim().replace(/\s+/g, " "))
    .filter((item) => item.length > 0);

  if (parts.length === 0) {
    return existing;
  }

  const seen = new Set(existing.map((name) => name.toLowerCase()));
  const next = [...existing];

  for (const part of parts) {
    if (next.length >= MAX_PARTICIPANTS) {
      break;
    }
    const clipped = part.slice(0, MAX_PARTICIPANT_NAME_LENGTH);
    const key = clipped.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      next.push(clipped);
    }
  }

  return next;
}

/**
 * Reusable interactive participant tag input used across Create, Upload, and
 * Edit meeting dialogs. Supports Enter, Comma, blur commit, and one-click removal.
 */
export function ParticipantsInput({
  id,
  label = "Participants (optional)",
  participants,
  onChange,
  disabled = false,
  placeholder = "Type a name and press Enter (e.g., Alex Chen, Priya Patel)",
}: ParticipantsInputProps) {
  const [draft, setDraft] = useState("");

  const commitDraft = () => {
    if (!draft.trim()) return;
    const merged = mergeParticipantNames(participants, draft);
    onChange(merged);
    setDraft("");
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      commitDraft();
      return;
    }

    if (event.key === "Backspace" && draft.length === 0 && participants.length > 0) {
      onChange(participants.slice(0, -1));
    }
  };

  const handleRemove = (index: number) => {
    onChange(participants.filter((_, itemIndex) => itemIndex !== index));
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <label htmlFor={id} className="block text-xs font-medium text-[#374151]">
          {label}
        </label>
        {participants.length > 0 && (
          <span className="text-[11px] text-[#6B7280] tabular-nums">
            {participants.length} added
          </span>
        )}
      </div>

      <div className="mt-1.5 flex gap-2">
        <div className="relative flex-1">
          <Users
            className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9CA3AF]"
            aria-hidden="true"
          />
          <input
            id={id}
            type="text"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
            onBlur={commitDraft}
            placeholder={placeholder}
            disabled={disabled || participants.length >= MAX_PARTICIPANTS}
            className="w-full rounded-lg border border-[#D1D5DB] bg-white py-2 pl-8 pr-3 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
          />
        </div>
        <button
          type="button"
          onClick={commitDraft}
          disabled={disabled || !draft.trim() || participants.length >= MAX_PARTICIPANTS}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3 py-2 text-xs font-medium text-[#374151] transition-colors hover:border-[#D4CCFF] hover:bg-[#F4F1FF] hover:text-[#6346FF] disabled:opacity-50 cursor-pointer"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Add</span>
        </button>
      </div>

      {participants.length > 0 && (
        <ul
          aria-label="Selected participants"
          className="mt-2 flex flex-wrap gap-1.5"
        >
          {participants.map((name, index) => (
            <li
              key={`${name.toLowerCase()}-${index}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-[#FAFAFC] px-2.5 py-1 text-xs font-medium text-[#1F2937]"
            >
              <span className="max-w-[180px] truncate">{name}</span>
              <button
                type="button"
                onClick={() => handleRemove(index)}
                disabled={disabled}
                aria-label={`Remove ${name}`}
                className="rounded p-0.5 text-[#6B7280] transition-colors hover:bg-white hover:text-[#DC2626] disabled:opacity-50 cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
