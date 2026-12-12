"use client";

import { ArrowRight, Calendar, CheckSquare, Mail, MessageSquare, Users, Video } from "lucide-react";

interface MetricsAndIntegrationsSectionProps {
  onPrimaryAction: (featureName: string) => void;
}

const INTEGRATION_CATEGORIES = [
  {
    title: "Meetings",
    description: "Join Google Meet, Zoom, and Microsoft Teams calls or upload recordings.",
    tools: ["Google Meet", "Zoom", "MS Teams"],
    icon: Video,
    color: "text-[#32D583] bg-[#12B76A]/15",
  },
  {
    title: "Email",
    description: "Share recaps, transcripts, and follow-up action items automatically.",
    tools: ["Gmail", "Outlook"],
    icon: Mail,
    color: "text-[#F87171] bg-[#EF4444]/15",
  },
  {
    title: "Collaboration",
    description: "Keep channels updated with meeting summaries and key moments.",
    tools: ["Slack", "Notion"],
    icon: MessageSquare,
    color: "text-[#F472B6] bg-[#EC4899]/15",
  },
  {
    title: "CRM",
    description: "Log call notes, objections, and customer signals to your pipeline.",
    tools: ["Salesforce", "HubSpot"],
    icon: Users,
    color: "text-[#60A5FA] bg-[#3D82FF]/15",
  },
  {
    title: "Project Management",
    description: "Sync extracted action items directly into team sprint boards.",
    tools: ["Asana", "Jira", "Linear"],
    icon: CheckSquare,
    color: "text-[#FBBF24] bg-[#F59E0B]/15",
  },
  {
    title: "Scheduling",
    description: "Automatically detect upcoming calendar meetings for your AI notetaker.",
    tools: ["Google Calendar", "Outlook Calendar"],
    icon: Calendar,
    color: "text-[#A78BFA] bg-[#7A5AF8]/15",
  },
];

/**
 * Fireflies.ai-inspired 2x3 dark integrations grid ("Works With the Tools You Already Use").
 */
export function MetricsAndIntegrationsSection({
  onPrimaryAction,
}: MetricsAndIntegrationsSectionProps) {
  return (
    <section
      id="integrations"
      className="border-t border-white/[0.08] bg-black py-20 lg:py-24"
    >
      <div className="mx-auto max-w-6xl px-6 sm:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#A78BFA]">
              Integrations
            </p>
            <h2 className="mt-2.5 text-3xl font-medium tracking-tight text-[#FAFAFA] sm:text-4xl">
              Works With the Tools You Already Use
            </h2>
          </div>
          <button
            type="button"
            onClick={() => onPrimaryAction("Get Started")}
            className="inline-flex items-center gap-1.5 text-sm font-medium text-[#A78BFA] hover:text-white cursor-pointer"
          >
            Explore all integrations
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {INTEGRATION_CATEGORIES.map((category) => {
            const Icon = category.icon;
            return (
              <div
                key={category.title}
                className="rounded-xl border border-white/[0.08] bg-[#171819] p-6 transition-colors hover:border-white/20"
              >
                <span
                  className={`inline-flex h-10 w-10 items-center justify-center rounded-lg ${category.color}`}
                >
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-base font-semibold text-[#FAFAFA]">
                  {category.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#E5E5E6]/75">
                  {category.description}
                </p>
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {category.tools.map((tool) => (
                    <span
                      key={tool}
                      className="rounded-md border border-white/[0.08] bg-[#111114] px-2.5 py-1 text-[11px] font-medium text-[#E5E5E6]"
                    >
                      {tool}
                    </span>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
