"use client";

interface MeetBuddyLogoProps {
  /** Controls text color so the same logo works on dark navy and white sections. */
  variant?: "light" | "dark";
}

/**
 * MeetBuddy brand mark and wordmark.
 * Visual style mirrors the geometric pink-to-violet square emblem from the
 * reference screenshots while clearly branding the platform as MeetBuddy.
 */
export function MeetBuddyLogo({ variant = "light" }: MeetBuddyLogoProps) {
  return (
    <span className="inline-flex items-center gap-2.5 whitespace-nowrap shrink-0 select-none">
      {/* Geometric magenta-violet emblem */}
      <span
        aria-hidden="true"
        className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-gradient-to-br from-[#F04393] via-[#C63CE6] to-[#7356FF] shadow-sm"
      >
        <svg
          width="16"
          height="16"
          viewBox="0 0 16 16"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M2.5 12.5V3.5H5.2L8 7.8L10.8 3.5H13.5V12.5H11V7.4L8.6 11H7.4L5 7.4V12.5H2.5Z"
            fill="white"
          />
        </svg>
      </span>
      <span
        className={`text-[18px] font-bold tracking-tight ${
          variant === "light" ? "text-white" : "text-[#111827]"
        }`}
      >
        MeetBuddy
      </span>
    </span>
  );
}
