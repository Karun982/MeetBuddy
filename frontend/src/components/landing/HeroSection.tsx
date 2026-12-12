"use client";

import { ReactNode, useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";

interface HeroSectionProps {
  onPrimaryAction: (featureName: string) => void;
}

interface OrbitAppTile {
  id: string;
  label: string;
  icon: ReactNode;
}

const ROTATING_MODES: Array<{
  word: string;
  tiles: [
    OrbitAppTile,
    OrbitAppTile,
    OrbitAppTile,
    OrbitAppTile,
    OrbitAppTile,
    OrbitAppTile,
  ];
}> = [
  {
    word: "Email",
    tiles: [
      {
        id: "google",
        label: "Google",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <path
              fill="#34D399"
              d="M12 11v3.6h5.1c-.2 1.2-.9 2.3-2 3v2.5h3.2c1.9-1.7 3-4.3 3-7.4 0-.7-.1-1.3-.2-1.9H12z"
            />
            <path
              fill="#60A5FA"
              d="M12 21c2.7 0 5-.9 6.6-2.4l-3.2-2.5c-.9.6-2 1-3.4 1-2.6 0-4.9-1.8-5.7-4.2H3v2.6C4.6 18.8 8 21 12 21z"
            />
            <path
              fill="#FBBF24"
              d="M6.3 12.9c-.2-.6-.3-1.2-.3-1.9s.1-1.3.3-1.9V6.5H3C2.4 7.8 2 9.4 2 11s.4 3.2 1 4.5l3.3-2.6z"
            />
            <path
              fill="#F87171"
              d="M12 5c1.5 0 2.8.5 3.9 1.5l2.9-2.9C17 2 14.7 1 12 1 8 1 4.6 3.2 3 6.5l3.3 2.6C7.1 6.8 9.4 5 12 5z"
            />
          </svg>
        ),
      },
      {
        id: "mail",
        label: "Inbox",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="3" y="5" width="18" height="14" rx="2.5" fill="#7C5CFC" />
            <path
              d="M4.5 7.5 12 13l7.5-5.5"
              stroke="#E9D5FF"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              fill="none"
            />
          </svg>
        ),
      },
      {
        id: "gmail",
        label: "Gmail",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <path fill="#4285F4" d="M3 6.8V18a1.5 1.5 0 0 0 1.5 1.5H7V11l5 3.8L17 11v8.5h2.5A1.5 1.5 0 0 0 21 18V6.8l-9 6.7-9-6.7z" />
            <path fill="#EA4335" d="M3 6.8A1.8 1.8 0 0 1 5.9 5.3L12 9.9l6.1-4.6A1.8 1.8 0 0 1 21 6.8l-9 6.7-9-6.7z" />
            <path fill="#34A853" d="M17 11v8.5h2.5A1.5 1.5 0 0 0 21 18V8.8L17 11z" />
            <path fill="#FBBC05" d="M3 8.8V18a1.5 1.5 0 0 0 1.5 1.5H7V11L3 8.8z" />
          </svg>
        ),
      },
      {
        id: "outlook",
        label: "Outlook",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="9" y="5" width="12" height="14" rx="2" fill="#38BDF8" />
            <rect x="3" y="7" width="10" height="10" rx="1.8" fill="#0284C7" />
            <circle cx="8" cy="12" r="2.6" stroke="#fff" strokeWidth="1.6" fill="none" />
          </svg>
        ),
      },
      {
        id: "microsoft",
        label: "Microsoft",
        icon: (
          <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
            <rect x="3" y="3" width="8.2" height="8.2" fill="#F25022" />
            <rect x="12.8" y="3" width="8.2" height="8.2" fill="#7FBA00" />
            <rect x="3" y="12.8" width="8.2" height="8.2" fill="#00A4EF" />
            <rect x="12.8" y="12.8" width="8.2" height="8.2" fill="#FFB900" />
          </svg>
        ),
      },
      {
        id: "calendar",
        label: "Calendar",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="4" y="4" width="16" height="16" rx="3" fill="#2563EB" />
            <rect x="6.5" y="7" width="11" height="10.5" rx="1.5" fill="#EFF6FF" />
            <text
              x="12"
              y="15"
              textAnchor="middle"
              fontSize="7.5"
              fontWeight="700"
              fill="#1D4ED8"
            >
              31
            </text>
          </svg>
        ),
      },
    ],
  },
  {
    word: "Meetings",
    tiles: [
      {
        id: "teams",
        label: "Teams",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="8" y="6" width="12" height="12" rx="2.5" fill="#5B67CA" />
            <rect x="4" y="8" width="8" height="8" rx="1.5" fill="#7B83EB" />
            <text x="8" y="14.2" textAnchor="middle" fontSize="6.5" fontWeight="700" fill="#fff">
              T
            </text>
          </svg>
        ),
      },
      {
        id: "meet",
        label: "Google Meet",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="3" y="6" width="12" height="12" rx="2.5" fill="#10B981" />
            <path d="M15 10l5-3.2v10.4L15 14v-4z" fill="#34D399" />
          </svg>
        ),
      },
      {
        id: "zoom",
        label: "Zoom",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="2.5" y="5" width="19" height="14" rx="4" fill="#2D8CFF" />
            <rect x="6" y="9" width="7.5" height="6" rx="1.2" fill="#fff" />
            <path d="M14.5 10.6 18 8.7v6.6l-3.5-1.9v-2.8z" fill="#fff" />
          </svg>
        ),
      },
      {
        id: "calendar-m",
        label: "Calendar",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="4" y="4" width="16" height="16" rx="3" fill="#2563EB" />
            <rect x="6.5" y="7" width="11" height="10.5" rx="1.5" fill="#EFF6FF" />
            <text x="12" y="15" textAnchor="middle" fontSize="7.5" fontWeight="700" fill="#1D4ED8">
              31
            </text>
          </svg>
        ),
      },
      {
        id: "slack-m",
        label: "Slack",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="9.5" y="3" width="2.8" height="7.5" rx="1.4" fill="#36C5F0" />
            <rect x="13.5" y="9.5" width="7.5" height="2.8" rx="1.4" fill="#2EB67D" />
            <rect x="11.7" y="13.5" width="2.8" height="7.5" rx="1.4" fill="#ECB22E" />
            <rect x="3" y="11.7" width="7.5" height="2.8" rx="1.4" fill="#E01E5A" />
          </svg>
        ),
      },
      {
        id: "notion-m",
        label: "Notion",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="4" y="4" width="16" height="16" rx="3" fill="#F4F4F5" />
            <text x="12" y="16" textAnchor="middle" fontSize="11" fontWeight="800" fill="#18181B">
              N
            </text>
          </svg>
        ),
      },
    ],
  },
  {
    word: "Tasks",
    tiles: [
      {
        id: "asana",
        label: "Asana",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <circle cx="12" cy="7.5" r="3.2" fill="#F06A6A" />
            <circle cx="7" cy="16" r="3.2" fill="#F06A6A" />
            <circle cx="17" cy="16" r="3.2" fill="#F06A6A" />
          </svg>
        ),
      },
      {
        id: "jira",
        label: "Jira",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <path d="M12 3 20 11l-4 4-8-8 4-4z" fill="#2684FF" />
            <path d="M4 13l4-4 8 8-4 4-8-8z" fill="#60A5FA" />
          </svg>
        ),
      },
      {
        id: "linear",
        label: "Linear",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <circle cx="12" cy="12" r="8" fill="#5E6AD2" />
            <path d="M6.5 14.5 14.5 6.5M9 17.5 17.5 9" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
        ),
      },
      {
        id: "notion-t",
        label: "Notion",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="4" y="4" width="16" height="16" rx="3" fill="#F4F4F5" />
            <text x="12" y="16" textAnchor="middle" fontSize="11" fontWeight="800" fill="#18181B">
              N
            </text>
          </svg>
        ),
      },
      {
        id: "slack-t",
        label: "Slack",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <rect x="9.5" y="3" width="2.8" height="7.5" rx="1.4" fill="#36C5F0" />
            <rect x="13.5" y="9.5" width="7.5" height="2.8" rx="1.4" fill="#2EB67D" />
            <rect x="11.7" y="13.5" width="2.8" height="7.5" rx="1.4" fill="#ECB22E" />
            <rect x="3" y="11.7" width="7.5" height="2.8" rx="1.4" fill="#E01E5A" />
          </svg>
        ),
      },
      {
        id: "gmail-t",
        label: "Gmail",
        icon: (
          <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
            <path fill="#4285F4" d="M3 6.8V18a1.5 1.5 0 0 0 1.5 1.5H7V11l5 3.8L17 11v8.5h2.5A1.5 1.5 0 0 0 21 18V6.8l-9 6.7-9-6.7z" />
            <path fill="#EA4335" d="M3 6.8A1.8 1.8 0 0 1 5.9 5.3L12 9.9l6.1-4.6A1.8 1.8 0 0 1 21 6.8l-9 6.7-9-6.7z" />
          </svg>
        ),
      },
    ],
  },
];

const TRUSTED_COMPANIES = ["DELTA", "NIKE", "Expedia", "COMPASS", "24/7"];

/**
 * 3D-shaded purple Buddy mascot SVG modeled on the Fireflies character
 * with dual antennas, dark reflective visor, vest/jacket torso, and rounded boots.
 */
function BuddyMascotSvg({ className = "h-44 w-44" }: { className?: string }) {
  return (
    <svg viewBox="0 0 140 165" fill="none" className={className} aria-hidden="true">
      <defs>
        <radialGradient id="buddyHead3d" cx="38%" cy="28%" r="68%">
          <stop offset="0%" stopColor="#D6BAFF" />
          <stop offset="48%" stopColor="#8E5CF6" />
          <stop offset="100%" stopColor="#461AA6" />
        </radialGradient>
        <radialGradient id="buddyLimb3d" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#C19CFF" />
          <stop offset="60%" stopColor="#7C46F0" />
          <stop offset="100%" stopColor="#3E1894" />
        </radialGradient>
        <linearGradient id="buddyVest" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#4B3B5E" />
          <stop offset="100%" stopColor="#1E1728" />
        </linearGradient>
        <linearGradient id="visorShine" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#2E2942" />
          <stop offset="55%" stopColor="#120F1B" />
          <stop offset="100%" stopColor="#07050C" />
        </linearGradient>
      </defs>

      {/* Left & Right Antennas */}
      <path d="M56 34 L50 16" stroke="#9E73FF" strokeWidth="4.5" strokeLinecap="round" />
      <circle cx="49" cy="14" r="5.5" fill="url(#buddyHead3d)" />
      <path d="M84 34 L90 16" stroke="#9E73FF" strokeWidth="4.5" strokeLinecap="round" />
      <circle cx="91" cy="14" r="5.5" fill="url(#buddyHead3d)" />

      {/* Boots / Legs */}
      <rect x="52" y="132" width="14" height="20" rx="7" fill="url(#buddyLimb3d)" />
      <rect x="74" y="132" width="14" height="20" rx="7" fill="url(#buddyLimb3d)" />

      {/* Torso + Jacket Vest */}
      <rect x="44" y="88" width="52" height="50" rx="22" fill="url(#buddyVest)" />
      <path d="M70 92 V136" stroke="#625178" strokeWidth="1.5" strokeOpacity="0.65" />

      {/* Arms */}
      <rect x="35" y="96" width="13" height="28" rx="6.5" fill="url(#buddyLimb3d)" />
      <rect x="92" y="96" width="13" height="28" rx="6.5" fill="url(#buddyLimb3d)" />

      {/* Head Sphere */}
      <rect x="34" y="30" width="72" height="62" rx="31" fill="url(#buddyHead3d)" />

      {/* Dark Glass Visor Screen */}
      <rect x="42" y="43" width="52" height="36" rx="16" fill="url(#visorShine)" />
      <path
        d="M50 48 C58 45, 76 45, 84 48"
        stroke="white"
        strokeOpacity="0.16"
        strokeWidth="2"
        strokeLinecap="round"
      />

      {/* Glowing Friendly Eyes */}
      <path
        d="M53 61 C55 56, 59 56, 61 61"
        stroke="#D8B4FE"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path
        d="M73 61 C75 56, 79 56, 81 61"
        stroke="#D8B4FE"
        strokeWidth="3"
        strokeLinecap="round"
      />
    </svg>
  );
}

/**
 * Exact Fireflies.ai Hero Section matching the twilight horizon + purple dome showcase:
 * - Starry twilight sky with mountain ridge silhouette behind the showcase card
 * - Centered rotating headline with blur-fade transition
 * - Single primary CTA ("Get Started For Free →")
 * - Centered 3D Buddy mascot inside a glowing purple starry dome flanked by 6 arcing app tiles
 *   that morph smoothly in sync with the rotating word.
 */
export function HeroSection({ onPrimaryAction }: HeroSectionProps) {
  const [modeIndex, setModeIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setModeIndex((prev) => (prev + 1) % ROTATING_MODES.length);
    }, 3000);
    return () => window.clearInterval(timer);
  }, []);

  const activeMode = ROTATING_MODES[modeIndex];

  // Arc coordinates matching the Fireflies shallow arc flanking the centered mascot
  const tilePositions = [
    "left-[14%] top-[56%] hidden sm:flex md:left-[18%]",
    "left-[21%] top-[48%] hidden sm:flex md:left-[25%]",
    "left-[28%] top-[41%] flex md:left-[33%]",
    "right-[28%] top-[41%] flex md:right-[33%]",
    "right-[21%] top-[48%] hidden sm:flex md:right-[25%]",
    "right-[14%] top-[56%] hidden sm:flex md:right-[18%]",
  ];

  return (
    <section
      id="top"
      className="fireflies-hero-sky relative overflow-hidden pb-16 pt-32 sm:pt-36 lg:pb-24"
    >
      {/* Horizon Mountain / Treeline Silhouette sitting behind the showcase card */}
      <svg
        viewBox="0 0 1440 220"
        preserveAspectRatio="none"
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-[330px] h-[220px] w-full opacity-95 sm:top-[360px]"
      >
        <path
          d="M0 115 L120 92 L240 108 L390 74 L540 98 L720 82 L880 104 L1060 72 L1230 96 L1360 80 L1440 94 L1440 220 L0 220 Z"
          fill="#18123A"
          fillOpacity="0.82"
        />
        <path
          d="M0 148 L180 128 L340 142 L510 118 L690 138 L860 122 L1050 140 L1240 116 L1440 136 L1440 220 L0 220 Z"
          fill="#0C051C"
        />
      </svg>

      <div className="relative z-10 mx-auto max-w-6xl px-6 text-center sm:px-8">
        {/* Line 1: Meet Buddy + Inline Mascot Avatar */}
        <div className="flex items-center justify-center gap-3.5">
          <h1 className="text-4xl font-medium tracking-tight text-white sm:text-5xl lg:text-[54px] lg:leading-[1.12]">
            Meet Buddy
          </h1>
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-full border border-white/15 bg-[#0E1024] p-1.5 shadow-lg sm:h-14 sm:w-14">
            <BuddyMascotSvg className="h-full w-full" />
          </span>
        </div>

        {/* Line 2: Your AI Teammate For [Rotating Word with blur-fade transition] */}
        <p className="mt-2 text-3xl font-medium tracking-tight text-white sm:text-5xl lg:text-[52px] lg:leading-[1.15]">
          Your AI Teammate For{" "}
          <span
            key={activeMode.word}
            className="inline-block text-[#A78BFA] animate-[wordBlurIn_0.45s_ease-out]"
          >
            {activeMode.word}
          </span>
        </p>

        {/* Primary CTA */}
        <div className="mt-8 flex items-center justify-center">
          <button
            type="button"
            onClick={() => onPrimaryAction("Get Started For Free")}
            className="inline-flex items-center gap-2 rounded-[6px] bg-gradient-to-r from-[#6D44FF] to-[#5226E0] px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-[#6D44FF]/30 transition-all hover:brightness-110 cursor-pointer"
          >
            Get Started For Free
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>

        {/* Wide Rounded Purple Dome Showcase Card */}
        <div className="relative mx-auto mt-12 h-[330px] max-w-5xl overflow-hidden rounded-2xl border border-white/15 bg-[radial-gradient(ellipse_78%_75%_at_50%_20%,#5B1EC7_0%,#290C64_52%,#0F0424_100%)] shadow-[0_24px_80px_rgba(0,0,0,0.75)] sm:h-[370px]">
          {/* Subtle stars inside dome */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 opacity-65"
            style={{
              backgroundImage:
                "radial-gradient(1.5px 1.5px at 14% 26%, #fff 50%, transparent 100%), radial-gradient(1px 1px at 32% 18%, #e9d5ff 50%, transparent 100%), radial-gradient(1.5px 1.5px at 74% 22%, #fff 50%, transparent 100%), radial-gradient(1px 1px at 88% 36%, #e9d5ff 50%, transparent 100%), radial-gradient(1px 1px at 45% 84%, #c4b5fd 50%, transparent 100%)",
            }}
          />

          {/* 6 Orbiting App Tiles synced with current word */}
          {activeMode.tiles.map((tile, idx) => (
            <div
              key={`${activeMode.word}-${tile.id}`}
              title={tile.label}
              style={{ animationDelay: `${idx * 0.25}s` }}
              className={`absolute z-10 h-11 w-11 -translate-y-1/2 items-center justify-center rounded-xl border border-white/15 bg-[#1B1136]/85 backdrop-blur-md shadow-[0_10px_24px_rgba(0,0,0,0.45)] animate-[floatSlow_5s_ease-in-out_infinite] sm:h-12 sm:w-12 ${tilePositions[idx]}`}
            >
              <div className="animate-[wordBlurIn_0.4s_ease-out]">{tile.icon}</div>
            </div>
          ))}

          {/* Vertically & Horizontally Centered Buddy Mascot */}
          <div className="relative z-10 flex h-full flex-col items-center justify-center">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute h-44 w-44 rounded-full bg-[#7A5AF8]/35 blur-3xl animate-[pulseGlow_4s_ease-in-out_infinite]"
            />
            <div className="relative flex flex-col items-center animate-[floatSlow_5.5s_ease-in-out_infinite]">
              <BuddyMascotSvg className="h-40 w-40 drop-shadow-[0_14px_30px_rgba(122,90,248,0.5)] sm:h-48 sm:w-48" />
              <div
                aria-hidden="true"
                className="-mt-3 h-3 w-20 rounded-full bg-black/55 blur-sm"
              />
            </div>
          </div>
        </div>

        {/* Monochrome Enterprise Logo Strip */}
        <div className="mt-12">
          <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#E5E5E6]/85">
            USED ACROSS <span className="text-[#A78BFA]">1 MILLION+</span> COMPANIES
          </p>
          <div className="mt-5 flex flex-wrap items-center justify-center gap-x-12 gap-y-4">
            {TRUSTED_COMPANIES.map((company) => (
              <span
                key={company}
                className="text-sm font-semibold tracking-widest text-white/45 transition-colors hover:text-white/75"
              >
                {company}
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
