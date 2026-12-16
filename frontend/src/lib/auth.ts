import { ApiError, get, getEndpoint, getOptionalEndpoint, post, tokenStorage } from "./api";
import type { AuthResponse, LoginPayload, RegisterPayload, RegisterResult, User } from "@/types/auth";

export const MIN_PASSWORD_LENGTH = 8;

export function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

/** The only place that knows how the backend names its token field. */
function extractToken(response: AuthResponse): string | null {
  return response.token ?? response.access ?? null;
}

export function getStoredToken(): string | null {
  return tokenStorage.get();
}

export function hasStoredToken(): boolean {
  return getStoredToken() !== null;
}

export function clearSession(): void {
  tokenStorage.clear();
}

export async function fetchCurrentUser(): Promise<User> {
  return get<User>(getEndpoint("currentUser"));
}

export async function login(payload: LoginPayload): Promise<User> {
  const response = await post<AuthResponse, LoginPayload>(getEndpoint("login"), payload);
  const token = extractToken(response);
  if (!token) throw new ApiError("Login succeeded but no access token was returned.");
  tokenStorage.set(token);
  return response.user ?? (await fetchCurrentUser());
}

export async function register(payload: RegisterPayload): Promise<RegisterResult> {
  const response = await post<AuthResponse, RegisterPayload>(getEndpoint("register"), payload);
  const token = extractToken(response);
  if (!token) return { authenticated: false, user: response.user ?? null };
  tokenStorage.set(token);
  return { authenticated: true, user: response.user ?? (await fetchCurrentUser()) };
}

/** Always clears the local session, even if the server call fails. */
export async function logout(): Promise<void> {
  const path = getOptionalEndpoint("logout");
  try {
    if (path) await post<unknown>(path);
  } catch {
    /* the local session is cleared regardless */
  } finally {
    tokenStorage.clear();
  }
}
