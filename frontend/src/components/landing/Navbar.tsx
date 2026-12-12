"use client";

import { MeetBuddyLogo } from "./MeetBuddyLogo";

interface NavbarProps {
  onPrimaryAction: (featureName: string) => void;
}

/**
 * Minimal 0-opacity transparent overlay navbar with only the MeetBuddy logo
 * on the left and the Get Started button on the right.
 */
export function Navbar({ onPrimaryAction }: NavbarProps) {
  return (
    <header className="fixed inset-x-0 top-0 z-40 bg-transparent">
      <div className="mx-auto flex h-[68px] max-w-6xl items-center justify-between px-6 sm:px-8">
        <a
          href="#top"
          className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A5AF8]"
        >
          <MeetBuddyLogo variant="light" />
        </a>

        <button
          type="button"
          onClick={() => onPrimaryAction("Get Started")}
          className="rounded-[6px] bg-[#7A5AF8] px-4 py-2 text-[13px] font-semibold text-white transition-colors hover:bg-[#5925DC] cursor-pointer"
        >
          Get Started
        </button>
      </div>
    </header>
  );
}
