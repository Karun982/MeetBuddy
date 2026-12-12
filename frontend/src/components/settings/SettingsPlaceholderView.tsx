"use client";

import { useEffect, useState } from "react";
import {
  ArrowRight,
  Bell,
  Blocks,
  HardDrive,
  Loader2,
  Mic,
  Moon,
  ShieldCheck,
  Sun,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import {
  fetchNotificationPreferences,
  updateNotificationPreferences,
} from "../../services/notificationService";
import {
  NotificationPreferenceUpdateRequest,
  UserProfile,
} from "../../types/api";
import { WorkspaceShell } from "../workspace/WorkspaceShell";

interface SettingsPlaceholderViewProps {
  user: UserProfile;
  onNavigate?: (path: string) => void;
  onLogout: () => Promise<void>;
}

/**
 * Clean light-mode Workspace Settings view (A5 requirement).
 * Provides honest workspace configuration overview and working links to real
 * Profile management, Meetings library, and Tasks without decorative dead controls.
 */
export function SettingsPlaceholderView({
  user,
  onNavigate,
  onLogout,
}: SettingsPlaceholderViewProps) {
  const { withFreshToken } = useAuth();
  const { theme, setTheme } = useTheme();
  const [prefs, setPrefs] = useState<NotificationPreferenceUpdateRequest | null>(
    null
  );
  const [prefsLoading, setPrefsLoading] = useState(true);
  const [prefsSaving, setPrefsSaving] = useState(false);
  const [prefsStatus, setPrefsStatus] = useState<string | null>(null);
  const [prefsError, setPrefsError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void withFreshToken((token) => fetchNotificationPreferences(token))
      .then((data) => {
        if (!active) return;
        setPrefs({
          in_app_enabled: data.in_app_enabled,
          notify_transcription: data.notify_transcription,
          notify_ai_intelligence: data.notify_ai_intelligence,
          notify_action_items: data.notify_action_items,
          notify_due_reminders: data.notify_due_reminders,
        });
      })
      .catch(() => {
        if (!active) return;
        setPrefsError("Could not load notification preferences.");
      })
      .finally(() => {
        if (active) setPrefsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [withFreshToken]);

  const handleTogglePreference = async (
    key: keyof NotificationPreferenceUpdateRequest
  ) => {
    if (!prefs || prefsSaving) return;
    const previous = prefs;
    const next: NotificationPreferenceUpdateRequest = {
      ...prefs,
      [key]: !prefs[key],
    };
    setPrefs(next);
    setPrefsSaving(true);
    setPrefsStatus(null);
    setPrefsError(null);
    try {
      const updated = await withFreshToken((token) =>
        updateNotificationPreferences(next, token)
      );
      setPrefs({
        in_app_enabled: updated.in_app_enabled,
        notify_transcription: updated.notify_transcription,
        notify_ai_intelligence: updated.notify_ai_intelligence,
        notify_action_items: updated.notify_action_items,
        notify_due_reminders: updated.notify_due_reminders,
      });
      setPrefsStatus("Saved");
    } catch {
      setPrefs(previous);
      setPrefsError("Could not save preference changes.");
    } finally {
      setPrefsSaving(false);
    }
  };

  const handleGo = (path: string) => {
    if (onNavigate) {
      onNavigate(path);
    } else if (typeof window !== "undefined") {
      window.location.href = path;
    }
  };

  return (
    <WorkspaceShell
      user={user}
      activeSection="settings"
      breadcrumb="Settings"
      onNavigate={onNavigate}
      onLogout={onLogout}
    >
      <div className="mx-auto max-w-3xl space-y-6">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#111827]">
            Workspace Settings
          </h1>
          <p className="mt-1 text-sm text-[#6B7280]">
            Manage your MeetBuddy account preferences, transcription defaults, and storage configuration.
          </p>
        </div>

        {/* Account & Profile Link Card */}
        <section className="rounded-xl border border-[#EAECEF] bg-white p-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F4F1FF] text-[#6346FF]">
                <UserIcon className="h-5 w-5" />
              </span>
              <div>
                <h2 className="text-sm font-semibold text-[#111827]">
                  Account &amp; Profile
                </h2>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Signed in as <span className="font-medium text-[#111827]">{user.full_name}</span> ({user.email})
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => handleGo("/profile")}
              className="inline-flex items-center gap-1.5 self-start rounded-lg border border-[#EAECEF] bg-white px-3.5 py-2 text-xs font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] sm:self-auto whitespace-nowrap shrink-0 cursor-pointer"
            >
              <span>Edit Profile</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </section>

        {/* Honest Workspace Defaults & Upcoming Preferences */}
        <section className="overflow-hidden rounded-xl border border-[#EAECEF] bg-white divide-y divide-[#F1F2F6]">
          <div className="px-5 py-4">
            <h2 className="text-sm font-semibold text-[#111827]">
              Workspace Configuration
            </h2>
            <p className="mt-0.5 text-xs text-[#6B7280]">
              Current platform defaults active for your meetings, transcripts, and AI intelligence.
            </p>
          </div>

          <div className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              {theme === "dark" ? (
                <Moon className="mt-0.5 h-4 w-4 shrink-0 text-[#6346FF]" />
              ) : (
                <Sun className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" />
              )}
              <div>
                <p className="text-sm font-medium text-[#111827]">
                  Appearance
                </p>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Choose between Light and Dark theme for your MeetBuddy workspace.
                </p>
              </div>
            </div>
            <div className="inline-flex rounded-lg border border-[#EAECEF] bg-[#FAFAFC] p-0.5 self-start sm:self-auto shrink-0">
              <button
                type="button"
                onClick={() => setTheme("light")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  theme === "light"
                    ? "bg-white text-[#111827] shadow-xs"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Sun className="h-3.5 w-3.5" />
                <span>Light</span>
              </button>
              <button
                type="button"
                onClick={() => setTheme("dark")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  theme === "dark"
                    ? "bg-white text-[#111827] shadow-xs"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Moon className="h-3.5 w-3.5" />
                <span>Dark</span>
              </button>
            </div>
          </div>

          <div className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <Mic className="mt-0.5 h-4 w-4 shrink-0 text-[#6346FF]" />
              <div>
                <p className="text-sm font-medium text-[#111827]">
                  Transcription Providers
                </p>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Seeded and uploaded transcripts are ready immediately without requiring external speech-to-text API keys.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => handleGo("/dashboard#meetings")}
              className="self-start text-xs font-medium text-[#6346FF] hover:underline sm:self-auto whitespace-nowrap shrink-0 cursor-pointer"
            >
              Open Meetings
            </button>
          </div>

          <div className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <Blocks className="mt-0.5 h-4 w-4 shrink-0 text-[#6346FF]" />
              <div>
                <p className="text-sm font-medium text-[#111827]">
                  Integrations, Meeting Bot &amp; Team Collaboration
                </p>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Zoom, Google Meet, Calendar, CRM, Real-time Meeting Bot, and Shared Workspaces are listed as Coming Soon.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => handleGo("/integrations")}
              className="self-start text-xs font-medium text-[#6346FF] hover:underline sm:self-auto whitespace-nowrap shrink-0 cursor-pointer"
            >
              View Roadmap
            </button>
          </div>

          <div className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <HardDrive className="mt-0.5 h-4 w-4 shrink-0 text-[#4B5563]" />
              <div>
                <p className="text-sm font-medium text-[#111827]">
                  Recording Storage &amp; Upload Limits
                </p>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Audio and video recordings up to 100 MB are stored locally per user and deleted permanently when a meeting is removed.
                </p>
              </div>
            </div>
            <span className="text-xs text-[#6B7280] tabular-nums whitespace-nowrap shrink-0">
              100 MB max / file
            </span>
          </div>

          <div className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#16A34A]" />
              <div>
                <p className="text-sm font-medium text-[#111827]">
                  Session Security &amp; Data Isolation
                </p>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Short-lived JWT access tokens with rotating HttpOnly refresh cookies protect all meetings, transcripts, summaries, and tasks.
                </p>
              </div>
            </div>
            <span className="text-xs font-medium text-[#16A34A] whitespace-nowrap shrink-0">
              Active
            </span>
          </div>

          <div className="px-5 py-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <Bell className="mt-0.5 h-4 w-4 shrink-0 text-[#6346FF]" />
                <div>
                  <p className="text-sm font-medium text-[#111827]">
                    In-App Notifications &amp; Reminders
                  </p>
                  <p className="mt-0.5 text-xs text-[#6B7280]">
                    Control which MeetBuddy alerts appear in your header notification center.
                  </p>
                </div>
              </div>
              <div className="shrink-0 text-xs">
                {prefsSaving ? (
                  <span className="inline-flex items-center gap-1 text-[#6B7280]">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Saving...
                  </span>
                ) : prefsStatus ? (
                  <span className="font-medium text-[#16A34A]">{prefsStatus}</span>
                ) : null}
              </div>
            </div>

            {prefsLoading ? (
              <div className="mt-3 flex items-center gap-2 text-xs text-[#6B7280]">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>Loading preferences...</span>
              </div>
            ) : prefsError && !prefs ? (
              <p className="mt-3 text-xs text-[#DC2626]">{prefsError}</p>
            ) : prefs ? (
              <div className="mt-4 space-y-2.5 pl-7">
                {(
                  [
                    {
                      key: "in_app_enabled",
                      label: "Enable in-app notifications",
                    },
                    {
                      key: "notify_transcription",
                      label: "Transcription completed & failed alerts",
                    },
                    {
                      key: "notify_ai_intelligence",
                      label: "AI summary & conversation intelligence ready",
                    },
                    {
                      key: "notify_action_items",
                      label: "New AI-extracted action items",
                    },
                    {
                      key: "notify_due_reminders",
                      label: "Due & overdue task reminders",
                    },
                  ] as const
                ).map((item) => {
                  const disabled =
                    item.key !== "in_app_enabled" && !prefs.in_app_enabled;
                  return (
                    <label
                      key={item.key}
                      className={`flex items-center justify-between gap-4 rounded-lg border border-[#F1F2F6] px-3 py-2 text-xs ${
                        disabled
                          ? "opacity-50 cursor-not-allowed"
                          : "hover:bg-[#FAFAFC] cursor-pointer"
                      }`}
                    >
                      <span className="font-medium text-[#374151]">
                        {item.label}
                      </span>
                      <input
                        type="checkbox"
                        checked={prefs[item.key]}
                        disabled={disabled || prefsSaving}
                        onChange={() => void handleTogglePreference(item.key)}
                        className="h-4 w-4 rounded border-[#D1D5DB] text-[#6346FF] focus:ring-[#6346FF]"
                      />
                    </label>
                  );
                })}
                {prefsError && (
                  <p className="text-xs text-[#DC2626]">{prefsError}</p>
                )}
              </div>
            ) : null}
          </div>
        </section>
      </div>
    </WorkspaceShell>
  );
}
