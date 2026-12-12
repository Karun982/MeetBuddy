"use client";

import { useEffect } from "react";
import { X } from "lucide-react";

interface ComingSoonModalProps {
  featureName: string | null;
  onClose: () => void;
}

/**
 * Lightweight Phase-1 modal shown when visitors click buttons belonging to
 * future roadmap phases (such as Sign Up, Login, or Workspace Creation).
 * Ensures every button is responsive without faking unimplemented backend features.
 */
export function ComingSoonModal({ featureName, onClose }: ComingSoonModalProps) {
  useEffect(() => {
    if (!featureName) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [featureName, onClose]);

  if (!featureName) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="coming-soon-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl border border-[#E5E7EB] bg-white p-6 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold text-[#6E56CF]">
              MeetBuddy Roadmap · Phase 1 Preview
            </p>
            <h3
              id="coming-soon-title"
              className="mt-1 text-lg font-bold text-[#111827]"
            >
              {featureName}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md text-[#6B7280] hover:bg-[#F3F4F6] hover:text-[#111827] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-3 text-sm leading-relaxed text-[#4B5563]">
          User authentication, meeting uploads, AI transcription, and workspace features
          are scheduled for Phases 2–11. Right now you are viewing the Phase 1 foundation
          and landing page.
        </p>

        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md bg-[#7356FF] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#6243F5] cursor-pointer"
          >
            Back to Landing Page
          </button>
        </div>
      </div>
    </div>
  );
}
