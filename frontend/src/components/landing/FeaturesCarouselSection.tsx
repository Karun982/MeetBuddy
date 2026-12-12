"use client";

import { useState } from "react";
import { Briefcase, LineChart, Megaphone, Users } from "lucide-react";

const ROLE_CARDS = [
  {
    id: "sales",
    role: "Sales",
    icon: LineChart,
    accent: "text-[#A78BFA] bg-[#7A5AF8]/15",
    headline: "Close deals faster with zero manual CRM notes",
    points: [
      "Capture objections, pricing questions, and next steps",
      "Track talk-to-listen ratios across every discovery call",
    ],
  },
  {
    id: "recruiting",
    role: "Recruiting",
    icon: Users,
    accent: "text-[#32D583] bg-[#12B76A]/15",
    headline: "Compare candidates fairly with structured notes",
    points: [
      "Auto-summarize technical interviews and role fit",
      "Jump straight to key answers via timestamped transcripts",
    ],
  },
  {
    id: "marketing",
    role: "Marketing",
    icon: Megaphone,
    accent: "text-[#F472B6] bg-[#EC4899]/15",
    headline: "Turn customer calls into campaign messaging",
    points: [
      "Spot recurring customer pain points and feature requests",
      "Extract exact quotes for landing pages and case studies",
    ],
  },
  {
    id: "leadership",
    role: "Leadership",
    icon: Briefcase,
    accent: "text-[#60A5FA] bg-[#3D82FF]/15",
    headline: "Stay aligned across every team without attending every call",
    points: [
      "Read 30-second executive overviews and blockers",
      "Track cross-team action items from one workspace",
    ],
  },
];

/**
 * "One MeetBuddy. Many Roles." dark 4-card role grid matching fireflies.ai.
 */
export function FeaturesCarouselSection() {
  const [selectedId, setSelectedId] = useState("sales");

  return (
    <section id="solutions" className="border-t border-white/[0.08] bg-black py-20 lg:py-24">
      <div className="mx-auto max-w-6xl px-6 sm:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#A78BFA]">
              Built For Every Team
            </p>
            <h2 className="mt-2.5 text-3xl font-medium tracking-tight text-[#FAFAFA] sm:text-4xl">
              One MeetBuddy. Many Roles.
            </h2>
          </div>
          <p className="max-w-md text-sm text-[#E5E5E6]/75">
            From sales calls to engineering standups, MeetBuddy adapts to the exact workflow your
            team relies on.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {ROLE_CARDS.map((card) => {
            const Icon = card.icon;
            const isSelected = card.id === selectedId;
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => setSelectedId(card.id)}
                className={`flex flex-col justify-between rounded-xl border p-6 text-left transition-all cursor-pointer ${
                  isSelected
                    ? "border-[#7A5AF8] bg-[#1B172B]"
                    : "border-white/[0.08] bg-[#171819] hover:border-white/20"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span
                      className={`inline-flex h-10 w-10 items-center justify-center rounded-lg ${card.accent}`}
                    >
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="text-xs font-semibold uppercase tracking-wider text-[#707070]">
                      {card.role}
                    </span>
                  </div>

                  <h3 className="mt-5 text-base font-semibold leading-snug text-[#FAFAFA]">
                    {card.headline}
                  </h3>
                </div>

                <ul className="mt-5 space-y-2 border-t border-white/[0.08] pt-4">
                  {card.points.map((point) => (
                    <li key={point} className="text-xs leading-relaxed text-[#E5E5E6]/75">
                      • {point}
                    </li>
                  ))}
                </ul>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
