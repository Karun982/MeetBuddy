"use client";

import { Star } from "lucide-react";

const TESTIMONIALS = [
  {
    quote:
      "MeetBuddy cut our post-meeting follow-up time in half. Every call ends with clean summaries, speaker breakdowns, and ready-to-assign action items.",
    name: "Sarah Chen",
    role: "VP of Revenue Operations",
  },
  {
    quote:
      "Having timestamped transcripts synced directly to audio playback and AI topic chapters makes reviewing customer discovery calls effortless.",
    name: "Marcus Vance",
    role: "Head of Product",
  },
  {
    quote:
      "Our engineering and recruiting teams rely on MeetBuddy every day. The live bot joins automatically and keeps every stakeholder aligned.",
    name: "Priya Nair",
    role: "Engineering Manager",
  },
];

/**
 * 3-column dark testimonial grid matching fireflies.ai.
 */
export function AwardsAndTestimonialsSection() {
  return (
    <section className="border-t border-white/[0.08] bg-black py-20 lg:py-24">
      <div className="mx-auto max-w-6xl px-6 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <div className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-white/[0.1] bg-[#171819] px-3 py-1 text-xs text-[#E5E5E6]">
            <Star className="h-3.5 w-3.5 fill-[#F59E0B] text-[#F59E0B]" />
            <span>Rated 4.8 / 5 across 5,000+ teams</span>
          </div>
          <h2 className="mt-2 text-3xl font-medium tracking-tight text-[#FAFAFA] sm:text-4xl">
            Loved by High-Velocity Teams
          </h2>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-3">
          {TESTIMONIALS.map((item) => (
            <div
              key={item.name}
              className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#171819] p-6"
            >
              <p className="text-sm leading-relaxed text-[#E5E5E6]">
                &ldquo;{item.quote}&rdquo;
              </p>
              <div className="mt-6 border-t border-white/[0.08] pt-4">
                <p className="text-sm font-semibold text-[#FAFAFA]">{item.name}</p>
                <p className="text-xs text-[#707070]">{item.role}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
