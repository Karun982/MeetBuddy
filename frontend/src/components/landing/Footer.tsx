"use client";

import { MeetBuddyLogo } from "./MeetBuddyLogo";

interface FooterProps {
  onFooterAction: (label: string) => void;
  onOpenDevHealth?: () => void;
}

const FOOTER_COLUMNS = [
  {
    title: "Product",
    links: ["AI Notetaker", "Conversation Intelligence", "Action Items", "Meeting Notepad"],
  },
  {
    title: "Solutions",
    links: ["Sales", "Recruiting", "Marketing", "Engineering"],
  },
  {
    title: "Integrations",
    links: ["Google Meet", "Zoom", "Slack", "HubSpot"],
  },
  {
    title: "Resources",
    links: ["Documentation", "API Reference", "Security", "FAQ"],
  },
  {
    title: "Company",
    links: ["About", "Privacy Policy", "Terms of Service", "Contact"],
  },
];

/**
 * Dense 5-column pure black footer matching fireflies.ai.
 */
export function Footer({ onFooterAction, onOpenDevHealth }: FooterProps) {
  return (
    <footer className="border-t border-white/[0.08] bg-black py-16 text-[#E5E5E6]">
      <div className="mx-auto max-w-6xl px-6 sm:px-8">
        <div className="grid grid-cols-2 gap-10 md:grid-cols-6">
          <div className="col-span-2 md:col-span-1">
            <MeetBuddyLogo variant="light" />
            <p className="mt-4 text-xs leading-relaxed text-[#707070]">
              Your AI teammate for meetings, transcripts, and action items.
            </p>
          </div>

          {FOOTER_COLUMNS.map((col) => (
            <div key={col.title}>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#FAFAFA]">
                {col.title}
              </h3>
              <ul className="mt-4 space-y-2.5">
                {col.links.map((label) => (
                  <li key={label}>
                    <button
                      type="button"
                      onClick={() => onFooterAction(label)}
                      className="text-xs text-[#707070] transition-colors hover:text-[#FAFAFA] cursor-pointer"
                    >
                      {label}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-white/[0.08] pt-6 text-xs text-[#707070]">
          <span>© {new Date().getFullYear()} MeetBuddy AI. All rights reserved.</span>
          {onOpenDevHealth ? (
            <button
              type="button"
              onClick={onOpenDevHealth}
              className="text-xs text-[#707070] hover:text-[#FAFAFA] cursor-pointer"
            >
              System Health
            </button>
          ) : null}
        </div>
      </div>
    </footer>
  );
}
