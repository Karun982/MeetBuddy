"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchBackendHealth } from "../services/healthService";
import type { HealthCheckResponse } from "../types/api";

export type BackendConnectionState = "loading" | "connected" | "unavailable";

interface UseBackendHealthResult {
  connectionState: BackendConnectionState;
  healthData: HealthCheckResponse | null;
  errorMessage: string | null;
  recheck: () => void;
}

/**
 * Custom hook that calls the FastAPI health-check endpoint on mount and
 * exposes clean loading, connected, and unavailable states for dev verification.
 */
export function useBackendHealth(): UseBackendHealthResult {
  const [connectionState, setConnectionState] =
    useState<BackendConnectionState>("loading");
  const [healthData, setHealthData] = useState<HealthCheckResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    setConnectionState("loading");
    setErrorMessage(null);

    try {
      const response = await fetchBackendHealth();
      setHealthData(response);
      setConnectionState("connected");
    } catch (error) {
      setHealthData(null);
      setConnectionState("unavailable");
      setErrorMessage(
        error instanceof Error
          ? error.message
          : "Unable to connect to the MeetBuddy backend."
      );
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  return {
    connectionState,
    healthData,
    errorMessage,
    recheck: () => {
      void checkHealth();
    },
  };
}
