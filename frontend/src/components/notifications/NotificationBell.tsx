"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bell,
  CheckCheck,
  CheckCircle2,
  Clock,
  ListChecks,
  Loader2,
  Settings,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  deleteNotification,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  syncNotificationReminders,
} from "../../services/notificationService";
import { NotificationItem, NotificationType } from "../../types/api";

interface NotificationBellProps {
  onNavigate?: (path: string) => void;
}

function formatRelativeTime(isoDate: string): string {
  const timestamp = new Date(isoDate).getTime();
  if (Number.isNaN(timestamp)) {
    return "";
  }
  const diffSeconds = Math.max(0, Math.floor((Date.now() - timestamp) / 1000));
  if (diffSeconds < 60) {
    return "Just now";
  }
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) {
    return `${diffMinutes}m ago`;
  }
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) {
    return `${diffHours}h ago`;
  }
  const diffDays = Math.floor(diffHours / 24);
  return `${diffDays}d ago`;
}

function renderNotificationIcon(type: NotificationType) {
  switch (type) {
    case "transcription_completed":
      return <CheckCircle2 className="h-4 w-4 text-[#16A34A]" />;
    case "transcription_failed":
    case "task_overdue":
      return <AlertTriangle className="h-4 w-4 text-[#DC2626]" />;
    case "summary_generated":
    case "intelligence_generated":
      return <Sparkles className="h-4 w-4 text-[#6346FF]" />;
    case "action_items_extracted":
      return <ListChecks className="h-4 w-4 text-[#2563EB]" />;
    case "task_due_soon":
      return <Clock className="h-4 w-4 text-[#D97706]" />;
  }
}

/**
 * Header Notification Bell + Dropdown Center for Phase 9.
 */
export function NotificationBell({ onNavigate }: NotificationBellProps) {
  const { isAuthenticated, withFreshToken } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const hasSyncedRemindersRef = useRef(false);

  const [isOpen, setIsOpen] = useState(false);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadNotifications = useCallback(
    async (opts?: { syncReminders?: boolean; unreadFilter?: boolean }) => {
      if (!isAuthenticated) {
        return;
      }
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const data = await withFreshToken(async (token) => {
          if (opts?.syncReminders) {
            await syncNotificationReminders(token);
          }
          return fetchNotifications(token, {
            unreadOnly: opts?.unreadFilter ?? unreadOnly,
            limit: 25,
          });
        });
        setItems(data.items);
        setUnreadCount(data.unread_count);
      } catch {
        setErrorMessage("Could not load notifications.");
      } finally {
        setIsLoading(false);
      }
    },
    [isAuthenticated, unreadOnly, withFreshToken]
  );

  useEffect(() => {
    if (!isAuthenticated) {
      return;
    }
    const shouldSync = !hasSyncedRemindersRef.current;
    hasSyncedRemindersRef.current = true;
    void loadNotifications({ syncReminders: shouldSync });

    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void loadNotifications({ syncReminders: false });
      }
    }, 45_000);

    const handleNotificationsChanged = () => {
      void loadNotifications({ syncReminders: false });
    };
    window.addEventListener(
      "meetbuddy:notifications-changed",
      handleNotificationsChanged
    );

    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener(
        "meetbuddy:notifications-changed",
        handleNotificationsChanged
      );
    };
  }, [isAuthenticated, loadNotifications]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleOutsideClick = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  const navigateTo = (path: string) => {
    setIsOpen(false);
    if (onNavigate) {
      onNavigate(path);
    } else if (typeof window !== "undefined") {
      window.location.href = path;
    }
  };

  const handleToggleOpen = () => {
    const nextOpen = !isOpen;
    setIsOpen(nextOpen);
    if (nextOpen) {
      void loadNotifications({ syncReminders: false });
    }
  };

  const handleFilterChange = (nextUnreadOnly: boolean) => {
    setUnreadOnly(nextUnreadOnly);
    void loadNotifications({
      syncReminders: false,
      unreadFilter: nextUnreadOnly,
    });
  };

  const handleItemClick = async (item: NotificationItem) => {
    if (!item.is_read) {
      try {
        const res = await withFreshToken((token) =>
          markNotificationRead(item.id, token)
        );
        setUnreadCount(res.unread_count);
        setItems((prev) =>
          unreadOnly
            ? prev.filter((n) => n.id !== item.id)
            : prev.map((n) => (n.id === item.id ? res.notification : n))
        );
      } catch {
        // Keep navigation functional even if read state update fails
      }
    }
    if (item.action_url) {
      navigateTo(item.action_url);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      const res = await withFreshToken((token) =>
        markAllNotificationsRead(token)
      );
      setUnreadCount(res.unread_count);
      setItems((prev) =>
        unreadOnly
          ? []
          : prev.map((n) => ({
              ...n,
              is_read: true,
              read_at: n.read_at ?? new Date().toISOString(),
            }))
      );
    } catch {
      setErrorMessage("Could not mark notifications as read.");
    }
  };

  const handleDelete = async (
    event: React.MouseEvent,
    notificationId: string
  ) => {
    event.stopPropagation();
    try {
      const res = await withFreshToken((token) =>
        deleteNotification(notificationId, token)
      );
      setUnreadCount(res.unread_count);
      setItems((prev) => prev.filter((n) => n.id !== notificationId));
    } catch {
      setErrorMessage("Could not delete notification.");
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={handleToggleOpen}
        aria-label={`Notifications${unreadCount > 0 ? ` (${unreadCount} unread)` : ""}`}
        aria-expanded={isOpen}
        className="relative inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#EAECEF] bg-white text-[#4B5563] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] cursor-pointer"
      >
        <Bell className="h-4 w-4" />
        {unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 inline-flex min-w-[16px] items-center justify-center rounded-full bg-[#6346FF] px-1 text-[10px] font-semibold leading-4 text-white">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {isOpen && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="absolute right-0 mt-2 w-[340px] max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-[#EAECEF] bg-white shadow-lg z-50"
        >
          {/* Header */}
          <div className="flex items-center justify-between border-b border-[#F1F2F6] px-4 py-3">
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-semibold text-[#111827]">
                Notifications
              </h3>
              {unreadCount > 0 && (
                <span className="rounded-full bg-[#F4F1FF] px-2 py-0.5 text-[11px] font-medium text-[#6346FF]">
                  {unreadCount} new
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[#6346FF] hover:underline cursor-pointer"
                >
                  <CheckCheck className="h-3.5 w-3.5" />
                  <span>Mark all read</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => navigateTo("/settings")}
                title="Notification preferences"
                aria-label="Notification preferences"
                className="rounded-md p-1 text-[#6B7280] hover:bg-[#F5F6F8] hover:text-[#111827] cursor-pointer"
              >
                <Settings className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {/* Filter Tabs */}
          <div className="flex items-center gap-1 border-b border-[#F1F2F6] bg-[#FAFAFC] px-3 py-1.5">
            <button
              type="button"
              onClick={() => handleFilterChange(false)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                !unreadOnly
                  ? "bg-white text-[#111827] shadow-xs"
                  : "text-[#6B7280] hover:text-[#111827]"
              }`}
            >
              All
            </button>
            <button
              type="button"
              onClick={() => handleFilterChange(true)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                unreadOnly
                  ? "bg-white text-[#111827] shadow-xs"
                  : "text-[#6B7280] hover:text-[#111827]"
              }`}
            >
              Unread
            </button>
          </div>

          {/* Body */}
          <div className="max-h-[360px] overflow-y-auto divide-y divide-[#F1F2F6]">
            {isLoading && items.length === 0 ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-[#6B7280]">
                <Loader2 className="h-4 w-4 animate-spin text-[#6346FF]" />
                <span>Loading notifications...</span>
              </div>
            ) : errorMessage ? (
              <div className="px-4 py-6 text-center text-xs text-[#DC2626]">
                {errorMessage}
              </div>
            ) : items.length === 0 ? (
              <div className="px-4 py-8 text-center">
                <Bell className="mx-auto h-6 w-6 text-[#D1D5DB]" />
                <p className="mt-2 text-xs font-medium text-[#374151]">
                  {unreadOnly
                    ? "No unread notifications"
                    : "You're all caught up"}
                </p>
                <p className="mt-0.5 text-[11px] text-[#6B7280]">
                  Transcription updates, AI summaries, and due task reminders appear here.
                </p>
              </div>
            ) : (
              items.map((item) => (
                <div
                  key={item.id}
                  onClick={() => void handleItemClick(item)}
                  className={`group flex items-start gap-3 px-4 py-3 transition-colors cursor-pointer ${
                    item.is_read
                      ? "bg-white hover:bg-[#FAFAFC]"
                      : "bg-[#FAF8FF] hover:bg-[#F4F1FF]/60"
                  }`}
                >
                  <span className="mt-0.5 shrink-0">
                    {renderNotificationIcon(item.type)}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-start justify-between gap-2">
                      <p
                        className={`text-xs leading-snug ${
                          item.is_read
                            ? "font-medium text-[#374151]"
                            : "font-semibold text-[#111827]"
                        }`}
                      >
                        {item.title}
                      </p>
                      {!item.is_read && (
                        <span
                          aria-label="Unread"
                          className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[#6346FF]"
                        />
                      )}
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-[11px] text-[#6B7280]">
                      {item.message}
                    </p>
                    <p className="mt-1 text-[10px] text-[#9CA3AF]">
                      {formatRelativeTime(item.created_at)}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(event) => void handleDelete(event, item.id)}
                    aria-label="Delete notification"
                    className="mt-0.5 shrink-0 rounded p-1 text-[#9CA3AF] opacity-0 transition-opacity hover:bg-[#F3F4F6] hover:text-[#DC2626] group-hover:opacity-100 cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
