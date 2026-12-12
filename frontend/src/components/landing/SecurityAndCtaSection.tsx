"use client";

import { useState } from "react";
import { ArrowRight, Award, Globe, Lock, Minus, Plus, ShieldCheck } from "lucide-react";

interface SecurityAndCtaSectionProps {
  onPrimaryAction: (featureName: string) => void;
}

const SECURITY_ITEMS = [
  {
    code: "ISO 42001",
    detail: "Certified to the international standard for governing and managing AI responsibly.",
    icon: Award,
  },
  {
    code: "SOC 2 Type II",
    detail: "MeetBuddy follows industry standards for data security, privacy, and confidentiality.",
    icon: ShieldCheck,
  },
  {
    code: "GDPR & Data Privacy",
    detail:
      "MeetBuddy does not use your meetings, transcripts, or conversations to train AI models. Your data stays yours.",
    icon: Globe,
  },
  {
    code: "HIPAA & 256-Bit Encryption",
    detail:
      "End-to-end encrypted storage and strict per-user access isolation protect every transcript and summary.",
    icon: Lock,
  },
];

const FAQS = [
  {
    q: "How does MeetBuddy capture my meetings?",
    a: "You can send the MeetBuddy live bot to Google Meet or Zoom calls with a meeting link, or upload any audio/video recording directly from your workspace.",
  },
  {
    q: "Which AI models power transcription and intelligence?",
    a: "MeetBuddy supports AssemblyAI and Groq Whisper for fast, speaker-diarized transcription, paired with Google Gemini for structured summaries, topics, chapters, key moments, and action items.",
  },
  {
    q: "Is my meeting data private to my account?",
    a: "Yes. Every meeting, transcript, summary, personal notepad, and action item is scoped strictly to your authenticated account.",
  },
  {
    q: "Can I try MeetBuddy without configuring live bots?",
    a: "Yes — MeetBuddy includes seeded demo meetings and instant audio/video upload so you can explore the full intelligence workspace immediately.",
  },
];

/**
 * Fireflies.ai-inspired Emerald Security Card + "+" FAQ Accordion + "Work, Handled." CTA Banner.
 */
export function SecurityAndCtaSection({ onPrimaryAction }: SecurityAndCtaSectionProps) {
  const [openFaqIndex, setOpenFaqIndex] = useState<number | null>(0);

  return (
    <>
      {/* Full-Bleed Grainy Emerald Enterprise-Grade Security Section */}
      <section id="security" className="fireflies-security-card py-24 lg:py-28">
        <div className="relative z-10 mx-auto max-w-5xl px-6 sm:px-8">
          <div className="max-w-2xl">
            <h2 className="text-3xl font-medium tracking-tight text-white sm:text-4xl">
              Enterprise-Grade Security
            </h2>
            <p className="mt-3 text-base leading-relaxed text-[#E5E5E6]/85">
              MeetBuddy is built for security-first teams, offering strict per-user isolation and
              modern privacy controls.
            </p>
          </div>

          <div className="mt-10 space-y-9">
            {SECURITY_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.code} className="max-w-xl">
                  <span className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-white/15 bg-black/75 text-white shadow-[0_4px_14px_rgba(0,0,0,0.5)]">
                    <Icon className="h-4 w-4" />
                  </span>
                  <h3 className="mt-3.5 text-base font-semibold text-white">{item.code}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-[#E5E5E6]/80">
                    {item.detail}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* FAQ Accordion */}
      <section id="faq" className="border-t border-white/[0.08] bg-black py-20">
        <div className="mx-auto max-w-3xl px-6 sm:px-8">
          <h2 className="text-center text-3xl font-medium tracking-tight text-[#FAFAFA] sm:text-4xl">
            Frequently Asked Questions
          </h2>

          <div className="mt-10 divide-y divide-white/[0.08] border-y border-white/[0.08]">
            {FAQS.map((item, idx) => {
              const isOpen = openFaqIndex === idx;
              return (
                <div key={item.q} className="py-5">
                  <button
                    type="button"
                    onClick={() => setOpenFaqIndex(isOpen ? null : idx)}
                    className="flex w-full items-center justify-between gap-4 text-left cursor-pointer"
                  >
                    <span className="text-base font-medium text-[#FAFAFA]">{item.q}</span>
                    {isOpen ? (
                      <Minus className="h-4 w-4 shrink-0 text-[#A78BFA]" />
                    ) : (
                      <Plus className="h-4 w-4 shrink-0 text-[#707070]" />
                    )}
                  </button>
                  {isOpen && (
                    <p className="mt-3 text-sm leading-relaxed text-[#E5E5E6]/75">{item.a}</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Bottom Grainy Dusk Plum-to-Cobalt "Work, Handled." Banner */}
      <section className="bg-black pb-24 pt-6">
        <div className="mx-auto max-w-5xl px-6 sm:px-8">
          <div className="fireflies-dusk-card rounded-2xl border border-white/[0.08] px-8 py-20 text-center shadow-[0_24px_80px_rgba(0,0,0,0.85)] sm:px-14 sm:py-24">
            <div className="relative z-10">
              <h2 className="text-3xl font-medium tracking-tight text-white sm:text-5xl">
                Work, Handled.
              </h2>
              <p className="mx-auto mt-4 max-w-lg text-sm leading-relaxed text-[#E5E5E6]/85 sm:text-base">
                Capture knowledge, find answers, create content, and get things done across your
                apps, all with MeetBuddy.
              </p>
              <div className="mt-8 flex items-center justify-center">
                <button
                  type="button"
                  onClick={() => onPrimaryAction("Get Started")}
                  className="inline-flex items-center gap-2 rounded-[6px] border border-white/15 bg-gradient-to-r from-[#7B5CFA] to-[#5633EB] px-6 py-3 text-sm font-semibold text-white shadow-[0_8px_28px_rgba(122,90,248,0.45)] transition-all hover:brightness-110 cursor-pointer"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
