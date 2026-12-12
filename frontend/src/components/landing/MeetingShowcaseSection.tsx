"use client";

import { useState } from "react";
import { CheckCircle2, FileText, Search, Sparkles, Users } from "lucide-react";

interface MeetingShowcaseSectionProps {
  onPrimaryAction: (featureName: string) => void;
}

const SHOWCASE_TABS = [
  {
    id: "notetaker",
    label: "AI Notetaker",
    title: "MeetBuddy Remembers Everything",
    description:
      "Capture every meeting with speaker-labeled transcripts, structured summaries, and key moments — automatically.",
    meetingTitle: "Marketing Sync · Q4 Launch",
    badge: "Google Meet",
    summary:
      "Team aligned on Q4 campaign timeline, approved landing page copy, and assigned CRM tracking to Sarah before Friday.",
    bullets: [
      "Final creative assets locked for Tuesday rollout",
      "AssemblyAI live diarization enabled for all customer calls",
      "Follow-up tasks synced to Task Manager",
    ],
  },
  {
    id: "search",
    label: "Knowledge Search",
    title: "MeetBuddy Finds Answers Instantly",
    description:
      "Search across transcripts, topics, questions, and decisions in seconds instead of rewatching hour-long recordings.",
    meetingTitle: "Sales Discovery · Enterprise Plan",
    badge: "Transcript Search",
    summary:
      "Found 4 exact timestamped mentions of \"SOC 2 Type II\" and \"annual billing\" across recent prospect calls.",
    bullets: [
      "04:18 · Alex: \"We require SOC 2 Type II before procurement sign-off.\"",
      "12:44 · Priya: \"Shared our security overview and compliance timeline.\"",
      "18:05 · Next step: Send custom annual quote by Thursday",
    ],
  },
  {
    id: "tasks",
    label: "Tasks & Follow-Ups",
    title: "Turn Conversations Into Action",
    description:
      "Automatically extract action items with assignees, priorities, and due dates directly from your meeting transcript.",
    meetingTitle: "Product Engineering Standup",
    badge: "AI Action Items",
    summary:
      "3 action items extracted with owner attribution and one-click status tracking.",
    bullets: [
      "High · Karun: Deploy Attendee bot sync fix (Due Tomorrow)",
      "Medium · Lee: Finalize dark-mode sidebar hover polish",
      "Low · Priya: Share sprint retrospective notes",
    ],
  },
];

/**
 * Fireflies.ai-inspired "MeetBuddy Remembers / Finds Answers" dark showcase section
 * with indigo-violet gradient backdrop framing a dark-mode product UI preview.
 */
export function MeetingShowcaseSection({ onPrimaryAction }: MeetingShowcaseSectionProps) {
  const [activeTabId, setActiveTabId] = useState(SHOWCASE_TABS[0].id);
  const activeTab =
    SHOWCASE_TABS.find((t) => t.id === activeTabId) ?? SHOWCASE_TABS[0];

  return (
    <section id="product" className="border-t border-white/[0.08] bg-black py-20 lg:py-28">
      <div className="mx-auto max-w-6xl px-6 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#A78BFA]">
            AI Meeting Intelligence
          </p>
          <h2 className="mt-3 text-3xl font-medium tracking-tight text-[#FAFAFA] sm:text-4xl lg:text-[40px]">
            {activeTab.title}
          </h2>
          <p className="mt-4 text-base text-[#E5E5E6]/75">{activeTab.description}</p>
        </div>

        {/* Interactive Feature Switcher Tabs */}
        <div className="mt-8 flex flex-wrap items-center justify-center gap-2">
          {SHOWCASE_TABS.map((tab) => {
            const isActive = tab.id === activeTab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTabId(tab.id)}
                className={`rounded-full px-4 py-2 text-xs font-medium transition-colors cursor-pointer ${
                  isActive
                    ? "bg-[#7A5AF8] text-white"
                    : "border border-white/[0.1] bg-[#171819] text-[#E5E5E6] hover:border-white/25"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* Dark Bordered Showcase Card with Indigo-Violet Backdrop */}
        <div className="mt-10 overflow-hidden rounded-2xl border border-white/[0.1] bg-gradient-to-br from-[#2B176B] via-[#171033] to-[#111114] p-6 sm:p-10">
          <div className="mx-auto max-w-4xl rounded-xl border border-white/[0.1] bg-[#171819] p-6 shadow-2xl">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-4">
              <div className="flex items-center gap-3">
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-[#7A5AF8]/20 text-[#A78BFA]">
                  <FileText className="h-4 w-4" />
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-[#FAFAFA]">
                    {activeTab.meetingTitle}
                  </h3>
                  <p className="text-xs text-[#707070]">Captured by MeetBuddy AI</p>
                </div>
              </div>

              <span className="rounded-full border border-[#7A5AF8]/35 bg-[#7A5AF8]/15 px-3 py-1 text-[11px] font-medium text-[#C4B5FD]">
                {activeTab.badge}
              </span>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="lg:col-span-7">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A78BFA]">
                  <Sparkles className="h-3.5 w-3.5" />
                  AI Overview
                </div>
                <p className="mt-2.5 text-sm leading-relaxed text-[#E5E5E6]">
                  {activeTab.summary}
                </p>

                <ul className="mt-4 space-y-2.5">
                  {activeTab.bullets.map((bullet) => (
                    <li
                      key={bullet}
                      className="flex items-start gap-2.5 text-xs leading-relaxed text-[#E5E5E6]/90"
                    >
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#12B76A]" />
                      <span>{bullet}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#111114] p-4 lg:col-span-5">
                <div>
                  <div className="flex items-center justify-between text-xs text-[#707070]">
                    <span className="inline-flex items-center gap-1.5 font-medium text-[#E5E5E6]">
                      <Users className="h-3.5 w-3.5 text-[#7A5AF8]" />
                      Speaker Analytics
                    </span>
                    <span>100% grounded</span>
                  </div>
                  <div className="mt-4 space-y-3">
                    <div>
                      <div className="flex justify-between text-xs text-[#E5E5E6]">
                        <span>Alex Rivera</span>
                        <span>54%</span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full rounded-full bg-white/10">
                        <div className="h-1.5 w-[54%] rounded-full bg-[#7A5AF8]" />
                      </div>
                    </div>
                    <div>
                      <div className="flex justify-between text-xs text-[#E5E5E6]">
                        <span>Priya Nair</span>
                        <span>46%</span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full rounded-full bg-white/10">
                        <div className="h-1.5 w-[46%] rounded-full bg-[#3D82FF]" />
                      </div>
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => onPrimaryAction("Get Started")}
                  className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-[4px] bg-[#7A5AF8] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#5925DC] cursor-pointer"
                >
                  <Search className="h-3.5 w-3.5" />
                  Try With Your Meetings
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
