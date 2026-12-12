"use client";

import { useState } from "react";
import { ArrowRight, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { AuthSplitLayout } from "./AuthSplitLayout";

interface RegisterFormProps {
  onSuccess?: () => void;
  onNavigate?: (path: string) => void;
}

/**
 * MeetBuddy Sign-Up form (`/register`) matching the split-screen dark onboarding UI.
 */
export function RegisterForm({ onSuccess, onNavigate }: RegisterFormProps) {
  const { register } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
      });
      if (onSuccess) {
        onSuccess();
      } else if (typeof window !== "undefined") {
        window.location.replace("/login?registered=1");
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not create account. Please check your details."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthSplitLayout
      title="Create your MeetBuddy account"
      subtitle="Start turning meetings into searchable notes and action items."
      onNavigate={onNavigate}
    >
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
            htmlFor="register-name"
            className="block text-xs font-medium text-[#D1D5DB]"
          >
            Full name
          </label>
          <input
            id="register-name"
            type="text"
            required
            minLength={2}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="John Doe"
            className="mt-1.5 w-full rounded-lg border border-[#262835] bg-[#12131A] px-3.5 py-2.5 text-sm text-white placeholder:text-[#6B7280] focus:border-[#7356FF] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="register-email"
            className="block text-xs font-medium text-[#D1D5DB]"
          >
            Work or personal email
          </label>
          <input
            id="register-email"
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
            htmlFor="register-password"
            className="block text-xs font-medium text-[#D1D5DB]"
          >
            Password
          </label>
          <div className="relative mt-1.5">
            <input
              id="register-password"
              type={showPassword ? "text" : "password"}
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters (letters & numbers)"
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

        <div>
          <label
            htmlFor="register-confirm-password"
            className="block text-xs font-medium text-[#D1D5DB]"
          >
            Confirm password
          </label>
          <input
            id="register-confirm-password"
            type={showPassword ? "text" : "password"}
            required
            minLength={8}
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="Re-enter your password"
            className="mt-1.5 w-full rounded-lg border border-[#262835] bg-[#12131A] px-3.5 py-2.5 text-sm text-white placeholder:text-[#6B7280] focus:border-[#7356FF] focus:outline-none"
          />
        </div>

        <p className="text-[11px] text-[#6B7280]">
          By creating an account, you agree to MeetBuddy&apos;s Terms of Service and Privacy Policy.
        </p>

        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#7356FF] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#5E42E8] disabled:opacity-60 cursor-pointer"
        >
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          <span>{isSubmitting ? "Creating account..." : "Create Account"}</span>
          {!isSubmitting ? <ArrowRight className="h-4 w-4" /> : null}
        </button>
      </form>

      <p className="mt-5 text-center text-xs text-[#9CA3AF]">
        Already have an account?{" "}
        <a
          href="/login"
          onClick={(e) => {
            if (onNavigate) {
              e.preventDefault();
              onNavigate("/login");
            }
          }}
          className="font-medium text-[#8B75FF] hover:underline"
        >
          Sign in
        </a>
      </p>
    </AuthSplitLayout>
  );
}
