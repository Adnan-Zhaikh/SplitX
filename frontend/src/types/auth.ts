/** Authenticated user as returned by the current-user endpoint. */
export interface User {
  id: string;
  name: string;
  email: string;
  avatarUrl?: string | null;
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

/**
 * Raw auth response. The token field name differs between backends,
 * so lib/auth.ts reads whichever is present. Adjust there if needed.
 */
export interface AuthResponse {
  token?: string;
  access?: string;
  refresh?: string;
  user?: User;
}

export interface RegisterResult {
  /** True when registration also signed the user in. */
  authenticated: boolean;
  user: User | null;
}

export interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<RegisterResult>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}
