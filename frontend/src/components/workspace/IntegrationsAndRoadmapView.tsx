"use client";

import {
  ArrowRight,
  Briefcase,
  Calendar,
  Clock,
  FolderKanban,
  MessageSquare,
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

type IntegrationStatus = "available" | "partially_supported" | "coming_soon";

interface ExternalIntegrationItem {
  name: string;
  status: IntegrationStatus;
  description: string;
  icon: typeof Video;
  iconBg: string;
  availableNow: string[];
  comingSoon: string[];
  supportsLiveBotWorkflow?: boolean;
}

// Consistent status badge styles across the entire Integrations page
const STATUS_BADGE_CONFIG: Record<
  IntegrationStatus,
  { label: string; className: string }
> = {
  available: {
    label: "Available",
    className:
      "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/35 dark:bg-emerald-500/15 dark:text-emerald-300",
  },
  partially_supported: {
    label: "Partially Supported",
    className:
      "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-500/35 dark:bg-amber-500/15 dark:text-amber-300",
  },
  coming_soon: {
    label: "Coming Soon",
    className:
      "border-[#EAECEF] bg-[#FAFAFC] text-[#6B7280] dark:border-white/10 dark:bg-white/[0.04] dark:text-[#9CA3AF]",
  },
};

const EXTERNAL_INTEGRATIONS: ExternalIntegrationItem[] = [
  {
    name: "Zoom",
    status: "coming_soon",
    description:
      "Join live Zoom calls via meeting URL using the Attendee Live Bot, with direct Zoom OAuth sync planned next.",
    icon: Video,
    iconBg: "bg-[#EFF6FF] text-[#2563EB]",
    supportsLiveBotWorkflow: true,
    availableNow: [
      "Join a Zoom meeting by providing its meeting URL.",
      "Dispatch the Attendee Live Bot to the meeting.",
      "Capture meeting content through the existing bot workflow.",
      "Sync available recordings/transcripts using sync-bot.",
      "Use the resulting transcript for AI summaries and action items.",
    ],
    comingSoon: [
      "Direct Zoom account connection through OAuth.",
      "Automatic cloud recording import without manually dispatching the bot.",
      "Automatic scheduled meeting synchronization.",
    ],
  },
  {
    name: "Google Meet",
    status: "coming_soon",
    description:
      "Join live Google Meet calls via meeting URL using the Attendee Live Bot, with direct Google OAuth sync planned next.",
    icon: Video,
    iconBg: "bg-[#ECFDF5] text-[#059669]",
    supportsLiveBotWorkflow: true,
    availableNow: [
      "Join a Google Meet meeting using its meeting URL.",
      "Dispatch the Attendee Live Bot through the existing workflow.",
      "Capture meeting content through the bot.",
      "Sync available recordings/transcripts.",
      "Generate AI summaries and action items from the resulting transcript.",
    ],
    comingSoon: [
      "Direct Google account connection through OAuth.",
      "Automatic joining of scheduled meetings without manually providing a meeting URL.",
      "Automatic scheduled meeting synchronization.",
    ],
  },
  {
    name: "Google Calendar",
    status: "coming_soon",
    description:
      "Connect Google Calendar or Outlook to view upcoming meetings and prepare agendas automatically.",
    icon: Calendar,
    iconBg: "bg-[#F4F1FF] text-[#6346FF]",
    availableNow: [],
    comingSoon: [
      "Two-way Google Calendar & Outlook OAuth sync.",
      "Upcoming meeting feed with automatic bot scheduling.",
    ],
  },
  {
    name: "Slack",
    status: "coming_soon",
    description:
      "Send AI meeting summaries, key moments, and extracted action items directly to Slack channels.",
    icon: MessageSquare,
    iconBg: "bg-[#FDF2F8] text-[#DB2777]",
    availableNow: [],
    comingSoon: [
      "OAuth Slack workspace connection.",
      "Automatic channel recap notifications after transcription.",
    ],
  },
  {
    name: "CRM",
    status: "coming_soon",
    description:
      "Push meeting summaries, customer call notes, and follow-up tasks directly to HubSpot or Salesforce.",
    icon: Briefcase,
    iconBg: "bg-[#FFF7ED] text-[#EA580C]",
    availableNow: [],
    comingSoon: [
      "HubSpot & Salesforce OAuth integration.",
      "Automatic contact/deal activity logging from call transcripts.",
    ],
  },
];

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

function StatusBadge({ status }: { status: IntegrationStatus }) {
  const config = STATUS_BADGE_CONFIG[status];
  return (
    <span
      className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[10.5px] font-medium ${config.className}`}
    >
      {config.label}
    </span>
  );
}

/**
 * Integrations page reflecting actual codebase capabilities:
 * - Zoom & Google Meet: Partially Supported (URL-based Attendee Live Bot works today; OAuth/auto-sync is Coming Soon)
 * - Google Calendar, Slack, CRM, and Team & Collaboration: Coming Soon
 */
export function IntegrationsAndRoadmapView({
  user,
  onNavigate,
}: IntegrationsAndRoadmapViewProps) {
  const goToDashboard = () => {
    if (onNavigate) {
      onNavigate("/dashboard");
    } else if (typeof window !== "undefined") {
      window.location.assign("/dashboard");
    }
  };

  return (
    <WorkspaceShell
      user={user}
      activeSection="integrations"
      breadcrumb="Integrations"
      onNavigate={onNavigate}
    >
      <div className="mx-auto max-w-4xl space-y-8">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#111827]">
            Integrations
          </h1>
          <p className="mt-1 text-sm text-[#6B7280]">
            Connect your conferencing, calendar, and CRM tools with MeetBuddy.
          </p>
        </div>

        {/* 1. External Integrations */}
        <section className="space-y-3">
          <div>
            <h2 className="text-sm font-semibold text-[#111827]">
              External Integrations
            </h2>
            <p className="mt-0.5 text-xs text-[#6B7280]">
              Supported meeting platforms and upcoming native integrations.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {EXTERNAL_INTEGRATIONS.map((integration) => {
              const Icon = integration.icon;
              return (
                <div
                  key={integration.name}
                  className="flex flex-col justify-between rounded-xl border border-[#EAECEF] bg-white p-4"
                >
                  <div>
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
                      <StatusBadge status={integration.status} />
                    </div>

                    {integration.comingSoon.length > 0 ? (
                      <div className="mt-4 pt-1">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">
                          Coming Soon
                        </p>
                        <ul className="mt-2 space-y-1.5">
                          {integration.comingSoon.map((item) => (
                            <li
                              key={item}
                              className="flex items-start gap-2 text-xs leading-relaxed text-[#6B7280]"
                            >
                              <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#9CA3AF]" />
                              <span>{item}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                  </div>

                  {integration.supportsLiveBotWorkflow ? (
                    <div className="mt-4 pt-2">
                      <button
                        type="button"
                        onClick={goToDashboard}
                        className="inline-flex items-center gap-1.5 text-xs font-medium text-[#7A5AF8] transition-colors hover:underline cursor-pointer"
                      >
                        <span>Use Live Bot from Dashboard</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        </section>

        {/* 2. Team & Collaboration */}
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
            <StatusBadge status="coming_soon" />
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
                  <StatusBadge status="coming_soon" />
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </WorkspaceShell>
  );
}
