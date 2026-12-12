/**
 * Pure toast queue helpers for MeetBuddy's global notification system.
 *
 * Keeping deduplication, max-stack capping, and dismissal pure makes the
 * notification queue deterministic and directly unit-testable.
 */

export type ToastVariant = "success" | "error" | "info" | "warning";

export interface ToastItem {
  id: string;
  variant: ToastVariant;
  title: string;
  description?: string;
  durationMs: number;
}

export interface NewToastInput {
  variant: ToastVariant;
  title: string;
  description?: string;
  durationMs?: number;
}

export const DEFAULT_TOAST_DURATION_MS = 4000;
export const ERROR_TOAST_DURATION_MS = 6000;
export const MAX_VISIBLE_TOASTS = 4;

/**
 * Append a toast while deduplicating an identical active `(variant, title, description)`
 * entry and capping the stack to `MAX_VISIBLE_TOASTS`.
 */
export function addToastItem(
  current: ToastItem[],
  input: NewToastInput,
  id: string
): ToastItem[] {
  const title = input.title.trim();
  if (!title) {
    return current;
  }

  const description = input.description?.trim() || undefined;
  const durationMs =
    input.durationMs ??
    (input.variant === "error"
      ? ERROR_TOAST_DURATION_MS
      : DEFAULT_TOAST_DURATION_MS);

  const withoutDuplicate = current.filter(
    (item) =>
      !(
        item.variant === input.variant &&
        item.title.toLowerCase() === title.toLowerCase() &&
        (item.description ?? "").toLowerCase() ===
          (description ?? "").toLowerCase()
      )
  );

  const next: ToastItem[] = [
    ...withoutDuplicate,
    { id, variant: input.variant, title, description, durationMs },
  ];

  if (next.length > MAX_VISIBLE_TOASTS) {
    return next.slice(next.length - MAX_VISIBLE_TOASTS);
  }
  return next;
}

export function dismissToastItem(current: ToastItem[], id: string): ToastItem[] {
  return current.filter((item) => item.id !== id);
}
