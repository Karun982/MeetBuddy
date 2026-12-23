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
import {
  fetchCurrentUser,
  loginAccount,
  logoutAccount,
  refreshAccessToken,
  registerAccount,
  updateCurrentUserProfile,
} from "../services/authService";
import {
  ApiRequestError,
  LoginRequest,
  ProfileUpdateRequest,
  RegisterRequest,
  UserProfile,
} from "../types/api";

interface AuthContextValue {
  user: UserProfile | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  /** True while restoring an existing HttpOnly refresh session on initial page load. */
  isLoading: boolean;
  register: (payload: RegisterRequest) => Promise<void>;
  login: (payload: LoginRequest) => Promise<UserProfile>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<string | null>;
  reloadCurrentUser: () => Promise<UserProfile | null>;
  updateProfile: (payload: ProfileUpdateRequest) => Promise<UserProfile>;
  /**
   * Runs an authenticated API request with the current in-memory JWT.
   * If the access token expired (`401`), silently refreshes once via cookie and retries.
   */
  withFreshToken: <T>(operation: (token: string) => Promise<T>) => Promise<T>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);
const SESSION_TOKEN_KEY = "meetbuddy_session_access_token";
const SESSION_USER_KEY = "meetbuddy_session_user";

function readSessionToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(SESSION_TOKEN_KEY);
  } catch {
    return null;
  }
}

function readSessionUser(): UserProfile | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(SESSION_USER_KEY);
    return raw ? (JSON.parse(raw) as UserProfile) : null;
  } catch {
    return null;
  }
}

function writeSessionAuth(token: string | null, profile: UserProfile | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) {
      window.sessionStorage.setItem(SESSION_TOKEN_KEY, token);
    } else {
      window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
    }
    if (profile) {
      window.sessionStorage.setItem(SESSION_USER_KEY, JSON.stringify(profile));
    } else {
      window.sessionStorage.removeItem(SESSION_USER_KEY);
    }
  } catch {
    // Ignore storage access errors in restricted browsing modes
  }
}

/**
 * Global Authentication Provider for MeetBuddy.
 *
 * Security model:
 * - Short-lived JWT `accessToken` is kept strictly in React memory (never `localStorage`).
 * - Long-lived refresh token lives in an `HttpOnly` cookie managed by FastAPI.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Deduplicates concurrent refresh calls so simultaneous 401s never double-rotate
  const inflightRefreshRef = useRef<Promise<string | null> | null>(null);

  const clearAuthState = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    writeSessionAuth(null, null);
  }, []);

  const refreshSession = useCallback(async (): Promise<string | null> => {
    if (inflightRefreshRef.current) {
      return inflightRefreshRef.current;
    }

    const refreshPromise = (async () => {
      try {
        const refreshed = await refreshAccessToken();
        setAccessToken(refreshed.access_token);
        setUser(refreshed.user);
        writeSessionAuth(refreshed.access_token, refreshed.user);
        return refreshed.access_token;
      } catch {
        // Fallback for browsers that block cross-site HttpOnly cookies (e.g. Safari/Brave/Incognito):
        // validate any short-lived access token stored in tab-scoped sessionStorage.
        const fallbackToken = readSessionToken();
        if (fallbackToken) {
          try {
            const profile = await fetchCurrentUser(fallbackToken);
            setAccessToken(fallbackToken);
            setUser(profile);
            writeSessionAuth(fallbackToken, profile);
            return fallbackToken;
          } catch (err) {
            const isUnauthorized =
              err instanceof ApiRequestError && err.statusCode === 401;
            const cachedUser = readSessionUser();
            if (!isUnauthorized && cachedUser) {
              // Keep session during transient Render cold-start/network errors
              setAccessToken(fallbackToken);
              setUser(cachedUser);
              return fallbackToken;
            }
          }
        }
        clearAuthState();
        return null;
      } finally {
        inflightRefreshRef.current = null;
      }
    })();

    inflightRefreshRef.current = refreshPromise;
    return refreshPromise;
  }, [clearAuthState]);

  // Restore session silently on initial mount / page reload
  useEffect(() => {
    let isMounted = true;
    refreshSession().finally(() => {
      if (isMounted) setIsLoading(false);
    });
    return () => {
      isMounted = false;
    };
  }, [refreshSession]);

  const register = useCallback(async (payload: RegisterRequest): Promise<void> => {
    await registerAccount(payload);
  }, []);

  const login = useCallback(async (payload: LoginRequest): Promise<UserProfile> => {
    const session = await loginAccount(payload);
    setAccessToken(session.access_token);
    setUser(session.user);
    writeSessionAuth(session.access_token, session.user);
    return session.user;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await logoutAccount();
    } finally {
      clearAuthState();
    }
  }, [clearAuthState]);

  const withFreshToken = useCallback(
    async <T,>(operation: (token: string) => Promise<T>): Promise<T> => {
      let token = accessToken;
      if (!token) {
        token = await refreshSession();
      }
      if (!token) {
        throw new ApiRequestError(
          "Your session has expired. Please sign in again.",
          401,
          "AUTHENTICATION_REQUIRED"
        );
      }

      try {
        return await operation(token);
      } catch (error) {
        if (error instanceof ApiRequestError && error.statusCode === 401) {
          const newToken = await refreshSession();
          if (newToken) {
            return await operation(newToken);
          }
          clearAuthState();
        }
        throw error;
      }
    },
    [accessToken, refreshSession, clearAuthState]
  );

  const reloadCurrentUser = useCallback(async (): Promise<UserProfile | null> => {
    try {
      const profile = await withFreshToken((token) => fetchCurrentUser(token));
      setUser(profile);
      return profile;
    } catch {
      return null;
    }
  }, [withFreshToken]);

  const updateProfile = useCallback(
    async (payload: ProfileUpdateRequest): Promise<UserProfile> => {
      const updatedUser = await withFreshToken((token) =>
        updateCurrentUserProfile(payload, token)
      );
      setUser(updatedUser);
      return updatedUser;
    },
    [withFreshToken]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      isAuthenticated: Boolean(user && accessToken),
      isLoading,
      register,
      login,
      logout,
      refreshSession,
      reloadCurrentUser,
      updateProfile,
      withFreshToken,
    }),
    [
      user,
      accessToken,
      isLoading,
      register,
      login,
      logout,
      refreshSession,
      reloadCurrentUser,
      updateProfile,
      withFreshToken,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Hook for reading authentication state and calling auth actions inside components. */
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside an <AuthProvider>.");
  }
  return context;
}
