import { ApiErrorResponse, ApiRequestError } from "../types/api";

const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";
// 30s default timeout accommodates Render cold starts without hanging indefinitely
const REQUEST_TIMEOUT_MS = 30000;
const UPLOAD_TIMEOUT_MS = 300000; // 5 minutes for large audio/video files (up to 100 MB)

export interface ApiRequestOptions extends RequestInit {
  /** Short-lived JWT access token stored in memory (attached as Bearer header). */
  accessToken?: string | null;
  /**
   * When true, tells the browser to send and accept `HttpOnly` cookies across
   * origins (`localhost:3000` <-> `localhost:8000`). Required for login,
   * token refresh, and logout.
   */
  includeCredentials?: boolean;
  /** Optional custom request timeout in milliseconds (defaults to 8000ms). */
  timeoutMs?: number;
}

export interface ApiUploadOptions {
  /** Short-lived JWT access token stored in memory (attached as Bearer header). */
  accessToken?: string | null;
  /** Progress callback receiving integer upload percentage (`0` to `100`). */
  onProgress?: (percent: number) => void;
}

/**
 * Resolves the centralized backend API base URL from environment configuration.
 *
 * Supports both `NEXT_PUBLIC_API_URL` (recommended for Vercel) and
 * `NEXT_PUBLIC_API_BASE_URL` (local `.env.local` compatibility), and ensures
 * the `/api/v1` prefix is present once without trailing slashes.
 */
export function getApiBaseUrl(): string {
  const configuredUrl =
    typeof process !== "undefined"
      ? process.env?.NEXT_PUBLIC_API_BASE_URL || process.env?.NEXT_PUBLIC_API_URL
      : undefined;

  const trimmed = (configuredUrl?.trim() || DEFAULT_API_BASE_URL).replace(/\/+$/, "");
  if (trimmed.endsWith("/api/v1")) {
    return trimmed;
  }
  return `${trimmed}/api/v1`;
}

/**
 * Extracts a clear, user-friendly message from FastAPI's structured `ErrorResponse`.
 * For Pydantic 422 validation errors, pulls the first specific field message when present.
 */
function extractBackendError(
  payload: unknown,
  fallbackStatus: number,
  fallbackStatusText: string
): { message: string; errorCode?: string; details?: unknown } {
  if (payload && typeof payload === "object" && "error" in payload) {
    const structured = payload as Partial<ApiErrorResponse>;
    const err = structured.error;
    if (err && typeof err.message === "string") {
      let message = err.message;

      if (err.code === "VALIDATION_ERROR" && Array.isArray(err.details) && err.details.length > 0) {
        const firstDetail = err.details[0] as { msg?: unknown };
        if (typeof firstDetail?.msg === "string" && firstDetail.msg.trim().length > 0) {
          message = firstDetail.msg.replace(/^Value error,\s*/i, "");
        }
      }

      return {
        message,
        errorCode: err.code,
        details: err.details,
      };
    }
  }

  return {
    message: `Backend responded with HTTP ${fallbackStatus} (${fallbackStatusText || "Error"}).`,
  };
}

/**
 * Centralized HTTP client built on the browser's native Fetch API.
 *
 * Handles:
 * - Joining the endpoint path with `API_BASE_URL`
 * - Setting JSON + CSRF (`X-Requested-With`) headers consistently
 * - Skipping `Content-Type` for `FormData` so the browser generates the multipart boundary
 * - Optionally attaching `Authorization: Bearer <accessToken>`
 * - Optionally enabling `credentials: "include"` for HttpOnly refresh cookies
 * - Enforcing a timeout so offline backends fail cleanly
 * - Parsing FastAPI's structured `ErrorResponse` into `ApiRequestError`
 */
export async function apiRequest<T>(
  endpoint: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const {
    accessToken,
    includeCredentials = false,
    timeoutMs = REQUEST_TIMEOUT_MS,
    headers: customHeaders,
    ...fetchOptions
  } = options;

  const normalizedEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${getApiBaseUrl()}${normalizedEndpoint}`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const headers = new Headers(customHeaders);
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  const isFormDataBody =
    typeof FormData !== "undefined" && fetchOptions.body instanceof FormData;
  if (!headers.has("Content-Type") && fetchOptions.body !== undefined && !isFormDataBody) {
    headers.set("Content-Type", "application/json");
  }
  // Custom header paired with FastAPI's `verify_csrf_protection` dependency
  if (!headers.has("X-Requested-With")) {
    headers.set("X-Requested-With", "XMLHttpRequest");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  try {
    const response = await fetch(url, {
      ...fetchOptions,
      headers,
      credentials: includeCredentials ? "include" : fetchOptions.credentials ?? "same-origin",
      signal: controller.signal,
    });

    if (!response.ok) {
      let errorPayload: unknown = null;
      try {
        errorPayload = await response.json();
      } catch {
        errorPayload = null;
      }

      const parsed = extractBackendError(
        errorPayload,
        response.status,
        response.statusText
      );
      throw new ApiRequestError(
        parsed.message,
        response.status,
        parsed.errorCode,
        parsed.details
      );
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiRequestError) {
      throw error;
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiRequestError(
        "Request timed out. Make sure the FastAPI server is running on port 8000."
      );
    }

    throw new ApiRequestError(
      "Could not reach the MeetBuddy backend. Confirm FastAPI is running and CORS is enabled."
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Multipart `FormData` upload helper using native `XMLHttpRequest` so the UI
 * receives genuine byte-level upload progress (`0%` to `100%`)—something the
 * browser Fetch API does not yet expose for request bodies.
 */
export function apiUploadWithProgress<T>(
  endpoint: string,
  formData: FormData,
  options: ApiUploadOptions = {}
): Promise<T> {
  const { accessToken, onProgress } = options;
  const normalizedEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${getApiBaseUrl()}${normalizedEndpoint}`;

  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.timeout = UPLOAD_TIMEOUT_MS;
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    if (accessToken) {
      xhr.setRequestHeader("Authorization", `Bearer ${accessToken}`);
    }

    if (onProgress && xhr.upload) {
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          const percent = Math.min(100, Math.round((event.loaded / event.total) * 100));
          onProgress(percent);
        }
      };
    }

    xhr.onload = () => {
      let parsedBody: unknown = null;
      if (xhr.responseText) {
        try {
          parsedBody = JSON.parse(xhr.responseText);
        } catch {
          parsedBody = null;
        }
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        if (onProgress) {
          onProgress(100);
        }
        resolve(parsedBody as T);
        return;
      }

      const parsedError = extractBackendError(
        parsedBody,
        xhr.status,
        xhr.statusText
      );
      reject(
        new ApiRequestError(
          parsedError.message,
          xhr.status,
          parsedError.errorCode,
          parsedError.details
        )
      );
    };

    xhr.onerror = () => {
      reject(
        new ApiRequestError(
          "Upload failed because the MeetBuddy backend could not be reached. Confirm FastAPI is running on port 8000."
        )
      );
    };

    xhr.ontimeout = () => {
      reject(
        new ApiRequestError(
          "Recording upload timed out. Please try again with a smaller file or verify your server."
        )
      );
    };

    xhr.send(formData);
  });
}

/**
 * Authenticated binary fetch helper used to load protected audio/video recordings
 * into an in-memory Blob URL without exposing JWT access tokens in query strings.
 */
export async function apiFetchBlob(
  endpoint: string,
  options: { accessToken?: string | null; timeoutMs?: number } = {}
): Promise<Blob> {
  const { accessToken, timeoutMs = UPLOAD_TIMEOUT_MS } = options;
  const normalizedEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${getApiBaseUrl()}${normalizedEndpoint}`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const headers = new Headers();
  headers.set("X-Requested-With", "XMLHttpRequest");
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  try {
    const response = await fetch(url, {
      method: "GET",
      headers,
      signal: controller.signal,
    });

    if (!response.ok) {
      let errorPayload: unknown = null;
      try {
        errorPayload = await response.json();
      } catch {
        errorPayload = null;
      }

      const parsed = extractBackendError(
        errorPayload,
        response.status,
        response.statusText
      );
      throw new ApiRequestError(
        parsed.message,
        response.status,
        parsed.errorCode,
        parsed.details
      );
    }

    const blob = await response.blob();
    if (blob.size === 0) {
      throw new ApiRequestError(
        "The recording file is empty and cannot be played.",
        422,
        "EMPTY_MEDIA"
      );
    }
    return blob;
  } catch (error) {
    if (error instanceof ApiRequestError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiRequestError(
        "Media loading timed out. Make sure the FastAPI server is running."
      );
    }
    throw new ApiRequestError(
      "Could not load the meeting recording from the MeetBuddy backend."
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

