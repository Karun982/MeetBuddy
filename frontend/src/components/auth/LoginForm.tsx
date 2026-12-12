"use client";

import { useState } from "react";
import { ArrowRight, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { AuthSplitLayout } from "./AuthSplitLayout";

interface LoginFormProps {
  registeredSuccess?: boolean;
  onSuccess?: () => void;
  onNavigate?: (path: string) => void;
}

/**
 * MeetBuddy Sign-In form (`/login`) matching the split-screen dark onboarding UI.
 */
export function LoginForm({
  registeredSuccess = false,
  onSuccess,
  onNavigate,
}: LoginFormProps) {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await login({ email: email.trim(), password });
      if (onSuccess) {
        onSuccess();
      } else if (typeof window !== "undefined") {
        window.location.replace("/dashboard");
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Invalid email or password. Please try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Welcome back to MeetBuddy"
      subtitle="Sign in to access your meetings, transcripts, AI summaries, and tasks."
      onNavigate={onNavigate}
    >
      {registeredSuccess ? (
        <div className="mb-4 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
          Account created successfully. Sign in with your credentials below.
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300"
        >
          {error}
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div>
          <label
            htmlFor="login-email"
            className="block text-xs font-medium text-[#D1D5DB]"
          >
            Work or personal email
          </label>
          <input
            id="login-email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="john@example.com"
            className="mt-1.5 w-full rounded-lg border border-[#262835] bg-[#12131A] px-3.5 py-2.5 text-sm text-white placeholder:text-[#6B7280] focus:border-[#7356FF] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="login-password"
            className="block text-xs font-medium text-[#D1D5DB]"
          >
            Password
          </label>
          <div className="relative mt-1.5">
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              className="w-full rounded-lg border border-[#262835] bg-[#12131A] py-2.5 pl-3.5 pr-10 text-sm text-white placeholder:text-[#6B7280] focus:border-[#7356FF] focus:outline-none"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-[#9CA3AF] hover:text-white cursor-pointer"
            >
              {showPassword ? (
                <EyeOff className="h-4 w-4" />
              ) : (
                <Eye className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#7356FF] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#5E42E8] disabled:opacity-60 cursor-pointer"
        >
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          <span>{isSubmitting ? "Signing in..." : "Sign In"}</span>
          {!isSubmitting ? <ArrowRight className="h-4 w-4" /> : null}
        </button>
      </form>

      <p className="mt-5 text-center text-xs text-[#9CA3AF]">
        Don&apos;t have an account?{" "}
        <a
          href="/register"
          onClick={(e) => {
            if (onNavigate) {
              e.preventDefault();
              onNavigate("/register");
            }
          }}
          className="font-medium text-[#8B75FF] hover:underline"
        >
          Create Account
        </a>
      </p>
    </AuthSplitLayout>
  );
}
