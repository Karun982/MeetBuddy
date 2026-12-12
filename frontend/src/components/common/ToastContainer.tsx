"use client";

import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  X,
} from "lucide-react";
import { ToastItem, ToastVariant } from "../../context/toastStore";

interface ToastContainerProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

const VARIANT_STYLES: Record<
  ToastVariant,
  { border: string; iconTone: string; iconBg: string }
> = {
  success: {
    border: "border-[#D1FAE5]",
    iconTone: "text-[#16A34A]",
    iconBg: "bg-[#ECFDF5]",
  },
  error: {
    border: "border-[#FECACA]",
    iconTone: "text-[#DC2626]",
    iconBg: "bg-[#FEF2F2]",
  },
  warning: {
    border: "border-[#FDE68A]",
    iconTone: "text-[#D97706]",
    iconBg: "bg-[#FFFBEB]",
  },
  info: {
    border: "border-[#DDD6FE]",
    iconTone: "text-[#6346FF]",
    iconBg: "bg-[#F4F1FF]",
  },
};

function renderVariantIcon(variant: ToastVariant) {
  if (variant === "success") return <CheckCircle2 className="h-4 w-4" />;
  if (variant === "error") return <AlertCircle className="h-4 w-4" />;
  if (variant === "warning") return <AlertTriangle className="h-4 w-4" />;
  return <Info className="h-4 w-4" />;
}

/**
 * Accessible fixed bottom-right toast stack rendered in MeetBuddy's crisp
 * light-mode design language.
 */
export function ToastContainer({ toasts, onDismiss }: ToastContainerProps) {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-label="Notifications"
      aria-live="polite"
      className="pointer-events-none fixed bottom-5 right-5 z-[60] flex w-[calc(100vw-2.5rem)] max-w-sm flex-col gap-2.5"
    >
      {toasts.map((toast) => {
        const style = VARIANT_STYLES[toast.variant];
        const isAlert = toast.variant === "error";

        return (
          <div
            key={toast.id}
            role={isAlert ? "alert" : "status"}
            className={`pointer-events-auto flex items-start gap-3 rounded-xl border bg-white p-3.5 shadow-lg ${style.border}`}
          >
            <span
              className={`mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${style.iconBg} ${style.iconTone}`}
              aria-hidden="true"
            >
              {renderVariantIcon(toast.variant)}
            </span>

            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-[#111827]">
                {toast.title}
              </p>
              {toast.description ? (
                <p className="mt-0.5 text-xs leading-relaxed text-[#4B5563]">
                  {toast.description}
                </p>
              ) : null}
            </div>

            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Dismiss notification"
              className="rounded-md p-1 text-[#9CA3AF] transition-colors hover:bg-[#F5F6F8] hover:text-[#374151] cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
