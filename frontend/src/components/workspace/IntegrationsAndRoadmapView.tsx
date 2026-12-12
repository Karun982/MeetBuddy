"use client";

import {
  Bot,
  Briefcase,
  Calendar,
  FolderKanban,
  Share2,
  UserPlus,
  Users,
  Video,
} from "lucide-react";
import { UserProfile } from "../../types/api";
import { WorkspaceShell } from "./WorkspaceShell";

interface IntegrationsAndRoadmapViewProps {
  user: UserProfile;
  onNavigate?: (path: string) => void;
}

const EXTERNAL_INTEGRATIONS = [
  {
    name: "Zoom",
    description:
      "Sync scheduled Zoom meetings and automatically import cloud recordings into MeetBuddy.",
    icon: Video,
    iconBg: "bg-[#EFF6FF] text-[#2563EB]",
  },
  {
    name: "Google Meet",
    description:
      "Connect Google Meet calls for automatic meeting capture, summaries, and action item tracking.",
    icon: Video,
    iconBg: "bg-[#ECFDF5] text-[#059669]",
  },
  {
    name: "Calendar",
    description:
      "Connect Google Calendar or Outlook to view upcoming meetings and prepare agendas automatically.",
    icon: Calendar,
    iconBg: "bg-[#F4F1FF] text-[#6346FF]",
  },
  {
    name: "CRM",
    description:
      "Push meeting summaries, customer call notes, and follow-up tasks directly to HubSpot or Salesforce.",
    icon: Briefcase,
    iconBg: "bg-[#FFF7ED] text-[#EA580C]",
  },
] as const;

const COLLABORATION_FEATURES = [
  {
    name: "Team collaboration",
    description:
      "Review transcripts, highlights, and key decisions together with your team.",
    icon: Users,
  },
  {
    name: "Meeting sharing",
    description:
      "Share meeting summaries, transcripts, and action items with teammates via controlled access.",
    icon: Share2,
  },
  {
    name: "Inviting team members",
    description:
      "Invite colleagues by email to collaborate on projects and follow up on action items.",
    icon: UserPlus,
  },
  {
    name: "Shared workspaces",
    description:
      "Organize meetings across dedicated team spaces with shared libraries and permissions.",
    icon: FolderKanban,
  },
] as const;

/**
 * Intentional Coming Soon showcase for out-of-scope roadmap features:
 * - Real-time Meeting Bot
 * - External Integrations (Zoom, Google Meet, Calendar, CRM)
 * - Team & Collaboration
 */
export function IntegrationsAndRoadmapView({
  user,
  onNavigate,
}: IntegrationsAndRoadmapViewProps) {
  return (
    <WorkspaceShell
      user={user}
      activeSection="integrations"
      breadcrumb="Integrations & Upcoming"
      onNavigate={onNavigate}
    >
      <div className="mx-auto max-w-4xl space-y-8">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#111827]">
            Integrations &amp; Upcoming Features
          </h1>
          <p className="mt-1 text-sm text-[#6B7280]">
            Planned automation, calendar, CRM, and team collaboration capabilities for future MeetBuddy releases.
          </p>
        </div>

        {/* 1. Real-time Meeting Bot */}
        <section className="rounded-xl border border-[#EAECEF] bg-white p-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3.5">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F4F1FF] text-[#6346FF]">
                <Bot className="h-5 w-5" />
              </span>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-sm font-semibold text-[#111827]">
                    Real-time Meeting Bot
                  </h2>
                  <span className="rounded-full border border-[#E6E1FF] bg-[#F4F1FF] px-2.5 py-0.5 text-[11px] font-medium text-[#6346FF]">
                    Coming Soon
                  </span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                  Automatic joining of live meetings is planned so MeetBuddy can attend scheduled calls, capture conversation context, and generate notes automatically without manual uploads.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 2. External Integrations */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-[#111827]">
                External Integrations
              </h2>
              <p className="mt-0.5 text-xs text-[#6B7280]">
                Connect your conferencing, calendar, and CRM tools.
              </p>
            </div>
            <span className="rounded-full border border-[#EAECEF] bg-white px-2.5 py-0.5 text-[11px] font-medium text-[#6B7280]">
              Coming Soon
            </span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {EXTERNAL_INTEGRATIONS.map((integration) => {
              const Icon = integration.icon;
              return (
                <div
                  key={integration.name}
                  className="flex flex-col justify-between rounded-xl border border-[#EAECEF] bg-white p-4"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <span
                        className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${integration.iconBg}`}
                      >
                        <Icon className="h-4 w-4" />
                      </span>
                      <div>
                        <h3 className="text-sm font-semibold text-[#111827]">
                          {integration.name}
                        </h3>
                        <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                          {integration.description}
                        </p>
                      </div>
                    </div>
                    <span className="shrink-0 rounded-full border border-[#EAECEF] bg-[#FAFAFC] px-2 py-0.5 text-[10.5px] font-medium text-[#6B7280]">
                      Coming Soon
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* 3. Team & Collaboration */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-[#111827]">
                Team &amp; Collaboration
              </h2>
              <p className="mt-0.5 text-xs text-[#6B7280]">
                Multi-user sharing and workspace collaboration capabilities.
              </p>
            </div>
            <span className="rounded-full border border-[#EAECEF] bg-white px-2.5 py-0.5 text-[11px] font-medium text-[#6B7280]">
              Coming Soon
            </span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {COLLABORATION_FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.name}
                  className="flex items-start justify-between gap-3 rounded-xl border border-[#EAECEF] bg-white p-4"
                >
                  <div className="flex items-start gap-3">
                    <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F5F6F8] text-[#4B5563]">
                      <Icon className="h-4 w-4" />
                    </span>
                    <div>
                      <h3 className="text-sm font-semibold text-[#111827]">
                        {feature.name}
                      </h3>
                      <p className="mt-1 text-xs leading-relaxed text-[#6B7280]">
                        {feature.description}
                      </p>
                    </div>
                  </div>
                  <span className="shrink-0 rounded-full border border-[#EAECEF] bg-[#FAFAFC] px-2 py-0.5 text-[10.5px] font-medium text-[#6B7280]">
                    Coming Soon
                  </span>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </WorkspaceShell>
  );
}
