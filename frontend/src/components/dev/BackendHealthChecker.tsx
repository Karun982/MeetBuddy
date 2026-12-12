"use client";

import { ArrowLeft, CheckCircle2, Loader2, RefreshCw, XCircle } from "lucide-react";
import { useBackendHealth } from "../../hooks/useBackendHealth";
import { getApiBaseUrl } from "../../lib/api";
import { MeetBuddyLogo } from "../landing/MeetBuddyLogo";

interface BackendHealthCheckerProps {
  /** Optional navigation handler used by the standalone preview bridge. */
  onBackToLanding?: () => void;
}

/**
 * Isolated development utility component for verifying Next.js <-> FastAPI
 * HTTP connectivity without altering the main MeetBuddy landing page design.
 *
 * Displays all three required states clearly:
 * - Loading state
 * - Backend connected
 * - Backend unavailable (with troubleshooting guidance)
 */
export function BackendHealthChecker({ onBackToLanding }: BackendHealthCheckerProps) {
  const { connectionState, healthData, errorMessage, recheck } = useBackendHealth();
  const healthEndpoint = `${getApiBaseUrl()}/health`;

  return (
    <div className="min-h-screen bg-[#F9FAFB] px-6 py-14 text-[#111827]">
      <div className="mx-auto max-w-xl">
        {/* Header */}
        <div className="flex items-center justify-between">
          <MeetBuddyLogo variant="dark" />
          {onBackToLanding ? (
            <button
              type="button"
              onClick={onBackToLanding}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-[#4B5563] hover:text-[#111827] cursor-pointer"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Landing Page
            </button>
          ) : (
            <a
              href="/"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-[#4B5563] hover:text-[#111827]"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Landing Page
            </a>
          )}
        </div>

        {/* Connectivity Card */}
        <div className="mt-8 rounded-2xl border border-[#E5E7EB] bg-white p-7 shadow-xs">
          <p className="text-xs font-semibold text-[#6346FF]">
            Development Connectivity Check · Phase 1
          </p>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-[#111827]">
            FastAPI Backend Health Status
          </h1>
          <p className="mt-2 text-sm text-[#4B5563]">
            Calls the centralized Fetch API client against{" "}
            <code className="rounded bg-[#F3F4F6] px-1.5 py-0.5 font-mono text-xs text-[#111827]">
              GET {healthEndpoint}
            </code>
          </p>

          {/* Status Panel */}
          <div className="mt-6 rounded-xl border border-[#E5E7EB] bg-[#FAFAFC] p-5">
            {connectionState === "loading" && (
              <div className="flex items-center gap-3 text-sm font-medium text-[#374151]">
                <Loader2 className="h-5 w-5 animate-spin text-[#745BFF]" />
                <span>Checking connection to MeetBuddy backend...</span>
              </div>
            )}

            {connectionState === "connected" && healthData && (
              <div className="space-y-3">
                <div className="flex items-center gap-2.5 text-sm font-semibold text-emerald-700">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  <span>Backend connected</span>
                </div>
                <dl className="grid grid-cols-2 gap-4 border-t border-[#E5E7EB] pt-3 text-sm">
                  <div>
                    <dt className="text-xs text-[#6B7280]">Application</dt>
                    <dd className="mt-0.5 font-semibold text-[#111827]">
                      {healthData.application}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-[#6B7280]">Status</dt>
                    <dd className="mt-0.5 font-semibold text-emerald-700">
                      {healthData.status}
                    </dd>
                  </div>
                </dl>
              </div>
            )}

            {connectionState === "unavailable" && (
              <div className="space-y-3">
                <div className="flex items-center gap-2.5 text-sm font-semibold text-red-700">
                  <XCircle className="h-5 w-5 text-red-600" />
                  <span>Backend unavailable</span>
                </div>
                <p className="text-sm text-[#4B5563]">{errorMessage}</p>
                <div className="rounded-lg border border-[#E5E7EB] bg-white p-3 text-xs text-[#4B5563]">
                  <p className="font-semibold text-[#111827]">
                    Start FastAPI locally to verify:
                  </p>
                  <code className="mt-1.5 block font-mono text-[11px] text-[#374151]">
                    cd backend &amp;&amp; uvicorn app.main:app --reload --port 8000
                  </code>
                </div>
              </div>
            )}
          </div>

          {/* Retry Action */}
          <div className="mt-6 flex items-center justify-end">
            <button
              type="button"
              onClick={recheck}
              disabled={connectionState === "loading"}
              className="inline-flex items-center gap-2 rounded-md bg-[#745BFF] px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#5F45F5] disabled:opacity-60 cursor-pointer"
            >
              <RefreshCw
                className={`h-4 w-4 ${connectionState === "loading" ? "animate-spin" : ""}`}
              />
              <span>Retry Health Check</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
