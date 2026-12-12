"use client";

import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { ToastContainer } from "../components/common/ToastContainer";
import {
  addToastItem,
  dismissToastItem,
  NewToastInput,
  ToastItem,
} from "./toastStore";

export interface ToastContextValue {
  toasts: ToastItem[];
  showToast: (input: NewToastInput) => string;
  dismissToast: (id: string) => void;
  success: (title: string, description?: string) => string;
  error: (title: string, description?: string) => string;
  info: (title: string, description?: string) => string;
  warning: (title: string, description?: string) => string;
}

const NOOP_TOAST_CONTEXT: ToastContextValue = {
  toasts: [],
  showToast: () => "",
  dismissToast: () => undefined,
  success: () => "",
  error: () => "",
  info: () => "",
  warning: () => "",
};

const ToastContext = createContext<ToastContextValue>(NOOP_TOAST_CONTEXT);

/**
 * Global Toast Notification Provider wrapped around both the Next.js App Router
 * root layout and the preview router. Handles automatic timed dismissal and
 * clean teardown on unmount.
 */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const timersRef = useRef<Map<string, number>>(new Map());
  const seqRef = useRef(0);

  const dismissToast = useCallback((id: string) => {
    const existingTimer = timersRef.current.get(id);
    if (existingTimer !== undefined) {
      window.clearTimeout(existingTimer);
      timersRef.current.delete(id);
    }
    setToasts((prev) => dismissToastItem(prev, id));
  }, []);

  const showToast = useCallback(
    (input: NewToastInput): string => {
      const id = `toast-${Date.now()}-${++seqRef.current}`;
      let createdDuration = input.durationMs ?? (input.variant === "error" ? 6000 : 4000);

      setToasts((prev) => {
        const next = addToastItem(prev, input, id);
        const added = next.find((item) => item.id === id);
        if (added) {
          createdDuration = added.durationMs;
        }
        return next;
      });

      if (typeof window !== "undefined" && createdDuration > 0) {
        const timerId = window.setTimeout(() => {
          timersRef.current.delete(id);
          setToasts((prev) => dismissToastItem(prev, id));
        }, createdDuration);
        timersRef.current.set(id, timerId);
      }

      return id;
    },
    []
  );

  // Clear pending timers cleanly on unmount
  useEffect(() => {
    const activeTimers = timersRef.current;
    return () => {
      for (const timerId of activeTimers.values()) {
        window.clearTimeout(timerId);
      }
      activeTimers.clear();
    };
  }, []);

  const value = useMemo<ToastContextValue>(
    () => ({
      toasts,
      showToast,
      dismissToast,
      success: (title, description) =>
        showToast({ variant: "success", title, description }),
      error: (title, description) =>
        showToast({ variant: "error", title, description }),
      info: (title, description) =>
        showToast({ variant: "info", title, description }),
      warning: (title, description) =>
        showToast({ variant: "warning", title, description }),
    }),
    [toasts, showToast, dismissToast]
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}
