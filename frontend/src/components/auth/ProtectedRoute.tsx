"use client";

import { ReactNode, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

interface RouteGuardProps {
  children: ReactNode;
  redirectTo?: string;
  onRedirect?: (path: string) => void;
}

function performRedirect(path: string, onRedirect?: (target: string) => void) {
  if (onRedirect) {
    onRedirect(path);
    return;
  }
  if (typeof window !== "undefined") {
    window.location.replace(path);
  }
}

/**
 * Guard for authenticated MeetBuddy pages (`/dashboard`, `/meetings`, `/tasks`, etc.).
 * Waits for silent session restore (`isLoading`), then redirects guests to `/login`.
 */
export function ProtectedRoute({
  children,
  redirectTo = "/login",
  onRedirect,
}: RouteGuardProps) {
  const { isAuthenticated, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      performRedirect(redirectTo, onRedirect);
    }
  }, [isLoading, isAuthenticated, redirectTo, onRedirect]);

  if (isLoading || !isAuthenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAFAFC] text-sm text-[#6B7280]">
        <div className="flex items-center gap-2.5">
          <Loader2 className="h-4 w-4 animate-spin text-[#6346FF]" />
          <span>
            {isLoading
              ? "Checking your MeetBuddy session..."
              : "Redirecting to sign in..."}
          </span>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

/**
 * Guard for guest-only pages (`/login`, `/register`).
 * Redirects already-authenticated users straight to `/dashboard`.
 */
export function GuestOnlyRoute({
  children,
  redirectTo = "/dashboard",
  onRedirect,
}: RouteGuardProps) {
  const { isAuthenticated, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      performRedirect(redirectTo, onRedirect);
    }
  }, [isLoading, isAuthenticated, redirectTo, onRedirect]);

  if (isLoading || isAuthenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAFAFC] text-sm text-[#6B7280]">
        <div className="flex items-center gap-2.5">
          <Loader2 className="h-4 w-4 animate-spin text-[#6346FF]" />
          <span>Loading MeetBuddy...</span>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
