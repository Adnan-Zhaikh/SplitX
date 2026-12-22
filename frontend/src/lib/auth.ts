import {
  ApiError,
  ENDPOINTS,
  csrfStorage,
  get,
  post,
  refreshAccessToken,
  tokenStorage,
} from "./api";
import { asRecord, toId, toOptStr, toStr } from "./normalize";
import type { AuthResponse, LoginPayload, RegisterPayload, User } from "@/types/auth";

export const MIN_PASSWORD_LENGTH = 8;

export function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

/** Backend user JSON -> the UI's User. */
export function normalizeUser(raw: unknown): User {
  const data = asRecord(raw);
  const email = toStr(data.email);
  return {
    id: toId(data.id),
    name: toStr(data.name) || toStr(data.full_name) || email.split("@")[0] || "User",
    email,
    phone: toOptStr(data.phone) ?? toOptStr(data.phone_number),
    avatarUrl: toOptStr(data.avatarUrl) ?? toOptStr(data.avatar_url) ?? null,
    joinedAt: toOptStr(data.joinedAt) ?? toOptStr(data.date_joined),
  };
}

export function hasStoredToken(): boolean {
  return tokenStorage.get() !== null;
}

export function clearSession(): void {
  tokenStorage.clear();
}

export async function fetchCurrentUser(): Promise<User> {
  return normalizeUser(await get<unknown>(ENDPOINTS.profile));
}

/**
 * Restores a session on page load.
 *
 * The 15-minute access token may have expired while the tab was closed, so when
 * the stored token is rejected (or missing) we try the HttpOnly refresh cookie
 * before giving up.  Returns null when the person is signed out.
 */
export async function restoreSession(): Promise<User | null> {
  if (!hasStoredToken()) {
    // A refresh cookie can outlive the access token (e.g. storage was cleared).
    if (!csrfStorage.get()) return null;
    const access = await refreshAccessToken();
    if (!access) return null;
  }
  try {
    return await fetchCurrentUser();
  } catch {
    clearSession();
    return null;
  }
}

function storeSession(response: AuthResponse): void {
  if (!response.access) {
    throw new ApiError("Signed in, but the server did not return an access token.");
  }
  tokenStorage.set(response.access);
  csrfStorage.set(response.csrf_token);
}

export async function login(payload: LoginPayload): Promise<User> {
  const response = await post<AuthResponse, LoginPayload>(ENDPOINTS.login, payload);
  storeSession(response);
  return response.user ? normalizeUser(response.user) : fetchCurrentUser();
}

export async function register(payload: RegisterPayload): Promise<User> {
  const response = await post<AuthResponse, RegisterPayload>(ENDPOINTS.register, payload);
  storeSession(response);
  return response.user ? normalizeUser(response.user) : fetchCurrentUser();
}

/** Always clears the local session, even if the server call fails. */
export async function logout(): Promise<void> {
  try {
    await post<unknown>(ENDPOINTS.logout, {});
  } catch {
    /* the local session is cleared regardless */
  } finally {
    tokenStorage.clear();
  }
}
