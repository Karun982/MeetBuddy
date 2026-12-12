"use client";

import { ReactNode, useState } from "react";
import {
  Blocks,
  CheckSquare,
  FileText,
  Home,
  Loader2,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Search,
  Settings,
  Upload,
  User as UserIcon,
  X,
} from "lucide-react";
import { UserProfile } from "../../types/api";
import { NotificationBell } from "../notifications/NotificationBell";

export type WorkspaceSection =
  | "dashboard"
  | "meetings"
  | "tasks"
  | "integrations"
  | "profile"
  | "settings";

interface WorkspaceShellProps {
  user: UserProfile;
  activeSection: WorkspaceSection;
  breadcrumb?: string;
  searchQuery?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
  onOpenUpload?: () => void;
  topActions?: ReactNode;
  wide?: boolean;
  onNavigate?: (path: string) => void;
  onLogout?: () => Promise<void>;
  children: ReactNode;
}

/**
 * Fireflies.ai-matched 2-tier Workspace Shell:
 * - Far-left icon rail (`52px`) with brand emblem and quick section icons
 * - Clean secondary sidebar (`210px`) starting with `+ New Meeting` and nav links
 * - Borderless top bar with right-aligned search, theme toggle, notifications, Capture CTA, and avatar
 */
export function WorkspaceShell({
  user,
  activeSection,
  searchQuery,
  onSearchChange,
  searchPlaceholder = "Search meetings...",
  onOpenUpload,
  topActions,
  wide = false,
  onNavigate,
  onLogout,
  children,
}: WorkspaceShellProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  // Secondary sidebar is collapsed by default, slides out on left-rail hover, and can be pinned open.
  const [sidebarPinned, setSidebarPinned] = useState(false);
  const [sidebarHovered, setSidebarHovered] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogoutClick = async () => {
    if (!onLogout || isLoggingOut) return;
    setIsLoggingOut(true);
    try {
      await onLogout();
    } finally {
      setIsLoggingOut(false);
    }
  };

  const initials = user.full_name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");

  const handleLinkClick = (
    event: React.MouseEvent<HTMLAnchorElement>,
    path: string
  ) => {
    setMobileMenuOpen(false);
    if (onNavigate) {
      event.preventDefault();
      onNavigate(path);
    }
  };

  const primaryNavItems: Array<{
    key: WorkspaceSection;
    label: string;
    href: string;
    icon: ReactNode;
  }> = [
    {
      key: "dashboard",
      label: "Home",
      href: "/dashboard",
      icon: <Home className="h-4 w-4 shrink-0" />,
    },
    {
      key: "meetings",
      label: "Meetings",
      href: "/meetings",
      icon: <FileText className="h-4 w-4 shrink-0" />,
    },
    {
      key: "tasks",
      label: "Task Manager",
      href: "/tasks",
      icon: <CheckSquare className="h-4 w-4 shrink-0" />,
    },
    {
      key: "integrations",
      label: "Integrations",
      href: "/integrations",
      icon: <Blocks className="h-4 w-4 shrink-0" />,
    },
  ];

  const accountNavItems: Array<{
    key: WorkspaceSection;
    label: string;
    href: string;
    icon: ReactNode;
  }> = [
    {
      key: "profile",
      label: "Profile",
      href: "/profile",
      icon: <UserIcon className="h-4 w-4 shrink-0" />,
    },
    {
      key: "settings",
      label: "Settings",
      href: "/settings",
      icon: <Settings className="h-4 w-4 shrink-0" />,
    },
  ];

  const renderSecondarySidebar = () => (
    <div className="flex flex-1 flex-col justify-between overflow-y-auto px-3 py-3">
      <div className="space-y-3">
        {onOpenUpload ? (
          <button
            type="button"
            onClick={() => {
              setMobileMenuOpen(false);
              onOpenUpload();
            }}
            className="flex w-full items-center gap-2 rounded-lg border border-[#EAECEF] bg-[#F5F6F8] px-3 py-2 text-xs font-medium text-[#111827] transition-colors hover:bg-[#EAECEF] cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5 text-[#6B7280]" />
            <span>New Upload</span>
          </button>
        ) : (
          <a
            href="/dashboard"
            onClick={(event) => handleLinkClick(event, "/dashboard")}
            className="flex w-full items-center gap-2 rounded-lg border border-[#EAECEF] bg-[#F5F6F8] px-3 py-2 text-xs font-medium text-[#111827] transition-colors hover:bg-[#EAECEF]"
          >
            <Plus className="h-3.5 w-3.5 text-[#6B7280]" />
            <span>Home</span>
          </a>
        )}

        <nav aria-label="Primary navigation" className="space-y-0.5">
          {primaryNavItems.map((item) => {
            const isActive = activeSection === item.key;
            return (
              <a
                key={item.key}
                href={item.href}
                onClick={(event) => handleLinkClick(event, item.href)}
                className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors ${
                  isActive
                    ? "bg-[#F5F6F8] text-[#111827]"
                    : "text-[#4B5563] hover:bg-[#F5F6F8] hover:text-[#111827]"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </a>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-[#EAECEF] pt-3">
        <nav aria-label="Account navigation" className="space-y-0.5">
          {accountNavItems.map((item) => {
            const isActive = activeSection === item.key;
            return (
              <a
                key={item.key}
                href={item.href}
                onClick={(event) => handleLinkClick(event, item.href)}
                className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors ${
                  isActive
                    ? "bg-[#F5F6F8] text-[#111827]"
                    : "text-[#4B5563] hover:bg-[#F5F6F8] hover:text-[#111827]"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </a>
            );
          })}
        </nav>
        {onLogout ? (
          <button
            type="button"
            onClick={() => void handleLogoutClick()}
            disabled={isLoggingOut}
            className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#EAECEF] bg-white px-3 py-1.5 text-xs font-medium text-[#4B5563] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] disabled:opacity-60 cursor-pointer"
          >
            {isLoggingOut ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <LogOut className="h-3.5 w-3.5" />
            )}
            <span>{isLoggingOut ? "Signing out..." : "Log Out"}</span>
          </button>
        ) : null}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#FAFAFC] text-[#111827]">
      {/* Desktop Single-Rail Expandable Sidebar:
          Stays 56px wide (icons only) by default and smoothly widens to 220px on hover
          to reveal each icon's label without duplicating the icon column or shifting content. */}
      <div
        onMouseEnter={() => setSidebarHovered(true)}
        onMouseLeave={() => setSidebarHovered(false)}
        className={`relative z-30 hidden shrink-0 transition-all duration-200 ease-in-out lg:sticky lg:top-0 lg:flex lg:h-screen ${
          sidebarPinned ? "w-[220px]" : "w-[56px]"
        }`}
      >
        <aside
          className={`flex h-full flex-col justify-between overflow-hidden border-r border-[#EAECEF] bg-white py-3 transition-all duration-200 ease-in-out dark:border-white/[0.08] dark:bg-[#19111C] ${
            sidebarPinned
              ? "w-[220px]"
              : sidebarHovered
                ? "absolute left-0 top-0 z-40 w-[220px] shadow-xl"
                : "w-[56px]"
          }`}
        >
          <div className="flex flex-col gap-3 px-2.5">
            {/* Brand Logo + Title */}
            <a
              href="/dashboard"
              onClick={(event) => handleLinkClick(event, "/dashboard")}
              title="MeetBuddy Home"
              className="flex h-9 items-center gap-2.5 rounded-lg px-0.5"
            >
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-[#F04393] via-[#C63CE6] to-[#7356FF] shadow-xs">
                <svg width="15" height="15" viewBox="0 0 16 16" fill="none">
                  <path
                    d="M2.5 12.5V3.5H5.2L8 7.8L10.8 3.5H13.5V12.5H11V7.4L8.6 11H7.4L5 7.4V12.5H2.5Z"
                    fill="white"
                  />
                </svg>
              </span>
              <span
                className={`whitespace-nowrap text-sm font-semibold text-[#111827] transition-opacity duration-150 ${
                  sidebarPinned || sidebarHovered ? "opacity-100" : "opacity-0"
                }`}
              >
                MeetBuddy
              </span>
            </a>

            {/* Primary Navigation */}
            <nav aria-label="Primary navigation" className="mt-1 flex flex-col gap-1">
              {primaryNavItems.map((item) => {
                const isActive = activeSection === item.key;
                const showLabel = sidebarPinned || sidebarHovered;
                return (
                  <a
                    key={item.key}
                    href={item.href}
                    title={showLabel ? undefined : item.label}
                    onClick={(event) => handleLinkClick(event, item.href)}
                    className={`flex h-9 items-center gap-3 rounded-lg px-2.5 text-[13px] font-medium transition-colors ${
                      isActive
                        ? "bg-[#F5F6F8] text-[#111827]"
                        : "text-[#6B7280] hover:bg-[#F5F6F8] hover:text-[#111827]"
                    }`}
                  >
                    {item.icon}
                    <span
                      className={`whitespace-nowrap transition-opacity duration-150 ${
                        showLabel ? "opacity-100" : "opacity-0"
                      }`}
                    >
                      {item.label}
                    </span>
                  </a>
                );
              })}
            </nav>
          </div>

          {/* Bottom Account Navigation & Logout */}
          <div className="flex flex-col gap-1 border-t border-[#EAECEF] px-2.5 pt-3">
            {accountNavItems.map((item) => {
              const isActive = activeSection === item.key;
              const showLabel = sidebarPinned || sidebarHovered;
              return (
                <a
                  key={item.key}
                  href={item.href}
                  title={showLabel ? undefined : item.label}
                  onClick={(event) => handleLinkClick(event, item.href)}
                  className={`flex h-9 items-center gap-3 rounded-lg px-2.5 text-[13px] font-medium transition-colors ${
                    isActive
                      ? "bg-[#F5F6F8] text-[#111827]"
                      : "text-[#6B7280] hover:bg-[#F5F6F8] hover:text-[#111827]"
                  }`}
                >
                  {item.icon}
                  <span
                    className={`whitespace-nowrap transition-opacity duration-150 ${
                      showLabel ? "opacity-100" : "opacity-0"
                    }`}
                  >
                    {item.label}
                  </span>
                </a>
              );
            })}

            {onLogout ? (
              <button
                type="button"
                onClick={() => void handleLogoutClick()}
                disabled={isLoggingOut}
                title={sidebarPinned || sidebarHovered ? undefined : "Log Out"}
                className="mt-1 flex h-9 items-center gap-3 rounded-lg px-2.5 text-[13px] font-medium text-[#6B7280] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] disabled:opacity-60 cursor-pointer"
              >
                {isLoggingOut ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                ) : (
                  <LogOut className="h-4 w-4 shrink-0" />
                )}
                <span
                  className={`whitespace-nowrap transition-opacity duration-150 ${
                    sidebarPinned || sidebarHovered ? "opacity-100" : "opacity-0"
                  }`}
                >
                  {isLoggingOut ? "Signing out..." : "Log Out"}
                </span>
              </button>
            ) : null}
          </div>
        </aside>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="relative flex w-64 flex-col bg-white shadow-xl">
            <div className="flex h-13 items-center justify-between border-b border-[#EAECEF] px-4">
              <span className="text-sm font-semibold text-[#111827]">
                MeetBuddy
              </span>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="rounded-md p-1.5 text-[#6B7280] hover:bg-[#F5F6F8]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderSecondarySidebar()}
          </div>
        </div>
      )}

      {/* Right Main Viewport */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Seamless Fireflies Header */}
        <header className="sticky top-0 z-20 flex h-13 items-center justify-between gap-4 bg-[#FAFAFC] px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-md p-1.5 text-[#4B5563] hover:bg-[#F5F6F8] lg:hidden cursor-pointer"
            >
              <Menu className="h-5 w-5" />
            </button>
            <button
              type="button"
              onClick={() => setSidebarPinned((prev) => !prev)}
              aria-label={sidebarPinned ? "Unpin sidebar" : "Pin sidebar open"}
              title={sidebarPinned ? "Unpin sidebar" : "Pin sidebar open"}
              className="hidden rounded-md p-1.5 text-[#4B5563] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] lg:inline-flex cursor-pointer"
            >
              {sidebarPinned ? (
                <PanelLeftClose className="h-4 w-4" />
              ) : (
                <PanelLeftOpen className="h-4 w-4" />
              )}
            </button>
          </div>

          {onSearchChange && (
            <div className="hidden max-w-xs flex-1 md:block">
              <label className="relative block">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9CA3AF]" />
                <input
                  type="search"
                  value={searchQuery ?? ""}
                  onChange={(event) => onSearchChange(event.target.value)}
                  placeholder={searchPlaceholder}
                  aria-label={searchPlaceholder}
                  className="w-full rounded-lg border border-[#EAECEF] bg-white py-1.5 pl-8 pr-3 text-xs text-[#111827] placeholder:text-[#9CA3AF] transition-colors focus:border-[#6346FF] focus:outline-none"
                />
              </label>
            </div>
          )}

          <div className="flex shrink-0 items-center gap-2">
            <NotificationBell onNavigate={onNavigate} />
            {topActions}
            {onOpenUpload && !topActions ? (
              <button
                type="button"
                onClick={onOpenUpload}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#7A5AF8] px-3 text-xs font-medium text-white transition-colors hover:bg-[#5925DC] cursor-pointer"
              >
                <Upload className="h-3.5 w-3.5" />
                <span>Capture</span>
              </button>
            ) : null}
            <a
              href="/profile"
              onClick={(event) => handleLinkClick(event, "/profile")}
              title={`${user.full_name} — Profile & Settings`}
              aria-label="Open profile and settings"
              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#E6E1FF] bg-[#F4F1FF] text-xs font-semibold text-[#6346FF] transition-colors hover:bg-[#EBE5FF]"
            >
              {initials || "MB"}
            </a>
          </div>
        </header>

        {/* Main Content */}
        <main
          className={`mx-auto w-full flex-1 px-4 py-6 sm:px-6 lg:px-8 ${
            wide ? "max-w-[1440px]" : "max-w-6xl"
          }`}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
