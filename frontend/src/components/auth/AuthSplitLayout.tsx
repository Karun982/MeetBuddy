"use client";

import { ReactNode } from "react";
import { Calendar, Lock, ShieldCheck, Star } from "lucide-react";
import { MeetBuddyLogo } from "../landing/MeetBuddyLogo";

interface AuthSplitLayoutProps {
  title: string;
  subtitle: string;
  onNavigate?: (path: string) => void;
  children: ReactNode;
}

/**
 * Shared split-screen dark layout for `/login` and `/register`,
 * matching the MeetBuddy onboarding design (dark form left + summary preview right).
 */
export function AuthSplitLayout({
  title,
  subtitle,
  onNavigate,
  children,
}: AuthSplitLayoutProps) {
  return (
    <div className="grid min-h-screen bg-[#060609] text-white lg:grid-cols-2">
      {/* Left: Brand, Form, and Security Trust Strip */}
      <div className="flex flex-col justify-between px-6 py-8 sm:px-12 lg:px-16">
        <div>
          <a
            href="/"
            onClick={(e) => {
              if (onNavigate) {
                e.preventDefault();
                onNavigate("/");
              }
            }}
            className="inline-block"
          >
            <MeetBuddyLogo variant="light" />
          </a>
        </div>

        <div className="mx-auto my-8 w-full max-w-md">
          <h1 className="text-3xl font-bold tracking-tight text-white">
            {title}
          </h1>
          <p className="mt-2 text-sm text-[#9CA3AF]">{subtitle}</p>

          <div className="mt-7">{children}</div>
        </div>

        {/* Bottom Trust Strip */}
        <div className="mx-auto w-full max-w-md space-y-2 border-t border-white/5 pt-4 text-[11px] text-[#9CA3AF]">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1 font-semibold text-white">
              <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-[#EA580C] text-[9px] font-bold text-white">
                G
              </span>
              4.8 / 5
            </span>
            <span className="inline-flex items-center gap-0.5 text-[#F59E0B]">
              {[0, 1, 2, 3, 4].map((i) => (
                <Star key={i} className="h-3 w-3 fill-current" />
              ))}
            </span>
            <span className="text-[#4B5563]">|</span>
            <span className="inline-flex items-center gap-1 tracking-wide text-[#9CA3AF]">
              <Lock className="h-3 w-3" />
              GDPR, SOC2, + MORE
            </span>
          </div>
          <p className="inline-flex items-center gap-1.5 text-[10px] font-medium tracking-wider text-[#10B981]">
            <ShieldCheck className="h-3.5 w-3.5" />
            SECURED BY 256-BIT AES AND 256-BIT SSL/TLS ENCRYPTION
          </p>
        </div>
      </div>

      {/* Right: Subtle Grid + Product Team Sync Preview Card */}
      <div
        className="hidden items-center justify-center border-l border-[#1A1C26] bg-[#0B0C14] p-12 lg:flex"
        style={{
          backgroundImage:
            "linear-gradient(to right, rgba(255,255,255,0.03) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.03) 1px, transparent 1px)",
          backgroundSize: "48px 48px",
        }}
      >
        <div className="w-full max-w-md rounded-2xl border border-[#232634] bg-[#12141E] p-6 shadow-2xl">
          <div className="flex items-start gap-3 border-b border-[#232634] pb-4">
            <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#1F1D36] text-[#8B75FF]">
              <Calendar className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-white">
                Product Team Sync
              </p>
              <p className="mt-0.5 text-xs text-[#9CA3AF]">
                Feb 24 · 09:00 AM – 09:45 AM
              </p>
            </div>
          </div>

          <div className="mt-4 space-y-3">
            <p className="text-xs font-semibold text-white">Meeting Summary</p>
            <div className="flex flex-wrap gap-2 text-[11px] font-medium">
              <span className="text-[#818CF8]">MeetBuddy</span>
              <span className="text-[#34D399]">AI notetaker</span>
              <span className="text-[#FBBF24]">Meetings</span>
              <span className="text-[#F472B6]">Product-led growth</span>
            </div>
            <p className="text-xs leading-relaxed text-[#9CA3AF]">
              In the meeting, Matt and Krish discuss how MeetBuddy helps teams
              capture accurate transcripts and clear next steps automatically...
            </p>
          </div>

          <div className="mt-5 space-y-2">
            <p className="text-xs font-semibold text-white">Outline</p>
            <p className="text-xs text-[#D1D5DB]">
              1. Introduction{" "}
              <span className="font-mono text-[#60A5FA]">04:48 – 10:32</span>
            </p>
            <ul className="space-y-1 pl-3 text-xs text-[#9CA3AF]">
              <li>• Matt highlights MeetBuddy AI adoption across teams</li>
              <li>• Krish outlines Q2 workflow automation priorities</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
