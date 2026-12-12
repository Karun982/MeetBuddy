import { apiRequest } from "../lib/api";
import {
  LoginRequest,
  MessageResponse,
  ProfileUpdateRequest,
  RegisterRequest,
  RegisterResponse,
  TokenResponse,
  UserProfile,
} from "../types/api";

/**
 * Frontend Authentication & Profile Service.
 *
 * Isolates all HTTP calls to `/api/v1/auth/*` and `/api/v1/users/*` so React
 * components and `AuthContext` remain clean and easy to maintain.
 */

/** POST /api/v1/auth/register — Create a new MeetBuddy account. */
export async function registerAccount(
  payload: RegisterRequest
): Promise<RegisterResponse> {
  return apiRequest<RegisterResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/**
 * POST /api/v1/auth/login — Authenticate with email and password.
 * Sends `credentials: "include"` so the browser stores the HttpOnly refresh cookie.
 */
export async function loginAccount(
  payload: LoginRequest
): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
    includeCredentials: true,
  });
}

/**
 * POST /api/v1/auth/refresh — Exchange the HttpOnly refresh cookie for a fresh
 * 15-minute JWT access token and a rotated refresh cookie.
 */
export async function refreshAccessToken(): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/auth/refresh", {
    method: "POST",
    includeCredentials: true,
  });
}

/**
 * POST /api/v1/auth/logout — Revoke the server-side refresh session and clear the cookie.
 */
export async function logoutAccount(): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/auth/logout", {
    method: "POST",
    includeCredentials: true,
  });
}

/** GET /api/v1/auth/me — Retrieve the currently authenticated user's profile. */
export async function fetchCurrentUser(
  accessToken: string
): Promise<UserProfile> {
  return apiRequest<UserProfile>("/auth/me", {
    method: "GET",
    accessToken,
  });
}

/** PUT /api/v1/users/me — Update the authenticated user's editable profile fields. */
export async function updateCurrentUserProfile(
  payload: ProfileUpdateRequest,
  accessToken: string
): Promise<UserProfile> {
  return apiRequest<UserProfile>("/users/me", {
    method: "PUT",
    body: JSON.stringify(payload),
    accessToken,
  });
}
