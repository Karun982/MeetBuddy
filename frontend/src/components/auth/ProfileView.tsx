"use client";

import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { UserProfile } from "../../types/api";
import { WorkspaceShell } from "../workspace/WorkspaceShell";

export type ProfileUser = UserProfile;

interface ProfileViewProps {
  user: ProfileUser;
  onUpdateFullName: (fullName: string) => Promise<void>;
  onLogout: () => Promise<void>;
  onNavigateHome?: () => void;
  onNavigate?: (path: string) => void;
}

/**
 * Protected user profile screen rendered inside the shared `WorkspaceShell`
 * so users can navigate seamlessly between Dashboard, Profile, and Settings.
 */
export function ProfileView({
  user,
  onUpdateFullName,
  onLogout,
  onNavigateHome,
  onNavigate,
}: ProfileViewProps) {
  const toast = useToast();
  const [fullName, setFullName] = useState(user.full_name);
  const [isSaving, setIsSaving] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    setFullName(user.full_name);
  }, [user.full_name]);

  const initials = user.full_name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");

  const hasChanges = fullName.trim() !== user.full_name;

  const handleSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setValidationError(null);
    setServerError(null);
    setSuccessMessage(null);

    const trimmed = fullName.trim();
    if (trimmed.length < 2) {
      setValidationError("Full name must be at least 2 characters long.");
      return;
    }

    setIsSaving(true);
    try {
      await onUpdateFullName(trimmed);
      setSuccessMessage("Profile updated successfully.");
      toast.success("Profile updated", "Your display name has been saved.");
    } catch (error) {
      const msg =
        error instanceof Error ? error.message : "Could not update profile.";
      setServerError(msg);
      toast.error("Profile update failed", msg);
    } finally {
      setIsSaving(false);
    }
  };

  const handleNavigate = (path: string) => {
    if (onNavigate) {
      onNavigate(path);
      return;
    }
    if (path === "/" && onNavigateHome) {
      onNavigateHome();
      return;
    }
    if (typeof window !== "undefined") {
      window.location.assign(path);
    }
  };

  return (
    <WorkspaceShell
      user={user}
      activeSection="profile"
      breadcrumb="Profile"
      onNavigate={handleNavigate}
      onLogout={onLogout}
    >
      <div className="mx-auto max-w-xl py-2">
        <div className="rounded-xl border border-[#EAECEF] bg-white p-6">
          <div className="flex items-center gap-4 border-b border-[#F1F2F6] pb-5">
            <span className="inline-flex h-12 w-12 items-center justify-center rounded-xl border border-[#E6E1FF] bg-[#F4F1FF] text-base font-semibold text-[#6346FF]">
              {initials || "MB"}
            </span>
            <div className="min-w-0">
              <h1 className="truncate text-lg font-semibold tracking-tight text-[#111827]">
                {user.full_name}
              </h1>
              <p className="truncate text-xs text-[#6B7280]">{user.email}</p>
            </div>
          </div>

          <form onSubmit={handleSave} noValidate className="mt-5 space-y-5">
            {successMessage && (
              <div
                role="status"
                className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                <span>{successMessage}</span>
              </div>
            )}

            {serverError && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-800"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                <span>{serverError}</span>
              </div>
            )}

            <div>
              <label
                htmlFor="profile-email"
                className="block text-xs font-medium text-[#374151]"
              >
                Email address
              </label>
              <input
                id="profile-email"
                type="email"
                value={user.email}
                readOnly
                disabled
                className="mt-1.5 w-full rounded-lg border border-[#EAECEF] bg-[#FAFAFC] px-3.5 py-2 text-sm text-[#6B7280]"
              />
              <p className="mt-1 text-[11px] text-[#9CA3AF]">
                Your email is used to sign in to MeetBuddy.
              </p>
            </div>

            <div>
              <label
                htmlFor="profile-full-name"
                className="block text-xs font-medium text-[#374151]"
              >
                Full name
              </label>
              <input
                id="profile-full-name"
                type="text"
                value={fullName}
                onChange={(event) => {
                  setFullName(event.target.value);
                  setValidationError(null);
                  setSuccessMessage(null);
                }}
                disabled={isSaving}
                className="mt-1.5 w-full rounded-lg border border-[#D1D5DB] bg-white px-3.5 py-2 text-sm text-[#111827] transition-colors focus:border-[#6346FF] focus:outline-none focus:ring-2 focus:ring-[#6346FF]/20 disabled:opacity-60"
              />
              {validationError && (
                <p className="mt-1.5 text-xs text-red-600">{validationError}</p>
              )}
            </div>

            <div className="flex items-center justify-between border-t border-[#F1F2F6] pt-4">
              <span className="text-xs text-[#6B7280]">
                Account status:{" "}
                <strong className="font-medium text-[#15803D]">
                  {user.is_active ? "Active" : "Inactive"}
                </strong>
              </span>

              <button
                type="submit"
                disabled={isSaving || !hasChanges}
                className="inline-flex items-center gap-2 rounded-lg bg-[#6346FF] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#5235F0] disabled:opacity-50 cursor-pointer"
              >
                {isSaving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>{isSaving ? "Saving..." : "Save Changes"}</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </WorkspaceShell>
  );
}
