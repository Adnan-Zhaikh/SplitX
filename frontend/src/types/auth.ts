/** Authenticated user as returned by the profile/login endpoints. */
export interface User {
  id: string;
  name: string;
  email: string;
  phone?: string;
  avatarUrl?: string | null;
  /** ISO date the account was created. */
  joinedAt?: string;
}

/** Lightweight user reference used inside groups, expenses and settlements. */
export type UserSummary = Pick<User, "id" | "name" | "avatarUrl">;

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

/** Raw login/register response. */
export interface AuthResponse {
  access?: string;
  csrf_token?: string;
  user?: unknown;
}

export interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  /** Re-reads the signed-in user from the server (after a profile edit). */
  refreshUser: () => Promise<void>;
  /** Signs the user out locally without calling the server (after account deletion). */
  clearSession: () => void;
}
