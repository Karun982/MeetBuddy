import { apiRequest } from "../lib/api";
import type { HealthCheckResponse } from "../types/api";

/**
 * Service function for checking backend availability via `GET /api/v1/health`.
 *
 * Keeping endpoint calls inside `src/services/` separates HTTP details from
 * React UI components so components stay clean and easy to test.
 */
export async function fetchBackendHealth(): Promise<HealthCheckResponse> {
  return apiRequest<HealthCheckResponse>("/health", {
    method: "GET",
    cache: "no-store",
  });
}
