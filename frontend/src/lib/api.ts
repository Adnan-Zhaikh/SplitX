import axios, {
  AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";

/* ------------------------------------------------------------------ */
/* Session storage (access token + CSRF token)                         */
/* ------------------------------------------------------------------ */

export const TOKEN_STORAGE_KEY = "splitx.auth.token";
export const CSRF_STORAGE_KEY = "splitx.auth.csrf";
const CSRF_COOKIE_NAME = "splitx_csrf_token";

function readStorage(key: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    /* storage unavailable: the session lasts until reload */
  }
}

export const tokenStorage = {
  get: (): string | null => readStorage(TOKEN_STORAGE_KEY),
  set: (token: string): void => writeStorage(TOKEN_STORAGE_KEY, token),
  clear: (): void => {
    writeStorage(TOKEN_STORAGE_KEY, null);
    writeStorage(CSRF_STORAGE_KEY, null);
  },
};

export const csrfStorage = {
  /**
   * The backend sets a readable CSRF cookie. When the API shares our origin
   * (the default, through the Next.js proxy) JavaScript can read it directly.
   * Otherwise we fall back to the copy the API returned in the login response.
   */
  get(): string | null {
    if (typeof document !== "undefined") {
      const match = document.cookie.split("; ").find((part) => part.startsWith(`${CSRF_COOKIE_NAME}=`));
      if (match) return decodeURIComponent(match.slice(CSRF_COOKIE_NAME.length + 1));
    }
    return readStorage(CSRF_STORAGE_KEY);
  },
  set: (token: string | null | undefined): void => {
    if (token) writeStorage(CSRF_STORAGE_KEY, token);
  },
};

/* ------------------------------------------------------------------ */
/* Standard error                                                      */
/* ------------------------------------------------------------------ */

export class ApiError extends Error {
  readonly status: number | null;
  readonly data: unknown;
  /** Field-level messages, e.g. { email: ["Already in use."] }. */
  readonly fieldErrors: Record<string, string[]>;

  constructor(
    message: string,
    status: number | null = null,
    data: unknown = null,
    fieldErrors: Record<string, string[]> = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
    this.fieldErrors = fieldErrors;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toMessages(value: unknown): string[] {
  if (typeof value === "string") return [value];
  if (Array.isArray(value)) return value.flatMap(toMessages);
  if (isRecord(value)) return Object.values(value).flatMap(toMessages);
  return [];
}

/** Converts any thrown value into an ApiError with a user-readable message. */
export function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;

  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<unknown>;
    const status = axiosError.response?.status ?? null;
    const data = axiosError.response?.data ?? null;

    if (!axiosError.response) {
      if (axiosError.code === "ECONNABORTED") {
        return new ApiError("The server took too long to respond. Try again.", null);
      }
      return new ApiError("Can't reach the server. Check your connection and try again.", null);
    }

    const fieldErrors: Record<string, string[]> = {};
    let message: string | null = null;

    if (isRecord(data)) {
      for (const key of ["detail", "message", "error"]) {
        const found = toMessages(data[key])[0];
        if (found) {
          message = found;
          break;
        }
      }
      for (const [key, value] of Object.entries(data)) {
        if (["detail", "message", "error"].includes(key)) continue;
        const messages = toMessages(value);
        if (messages.length > 0) fieldErrors[key] = messages;
      }
      if (!message) {
        message = fieldErrors.non_field_errors?.[0] ?? Object.values(fieldErrors)[0]?.[0] ?? null;
      }
    }

    if (!message) {
      if (status === 401) message = "Your session has expired. Log in again.";
      else if (status === 403) message = "You don't have permission to do that.";
      else if (status === 404) message = "That item could not be found.";
      else if (status !== null && status >= 500) message = "The server ran into a problem. Try again in a moment.";
      else message = "Something went wrong. Try again.";
    }

    return new ApiError(message, status, data, fieldErrors);
  }

  if (error instanceof Error) return new ApiError(error.message);
  return new ApiError("Something went wrong. Try again.");
}

/* ------------------------------------------------------------------ */
/* Endpoints                                                           */
/* ------------------------------------------------------------------ */

/** Every backend route the frontend calls, relative to NEXT_PUBLIC_API_BASE_URL. */
export const ENDPOINTS = {
  login: "/auth/login/",
  register: "/auth/register/",
  logout: "/auth/logout/",
  refresh: "/auth/token/refresh/",
  profile: "/auth/profile/",
  changePassword: "/auth/change-password/",
  deleteAccount: "/auth/delete-account/",
  settings: "/auth/settings/",
  dashboard: "/dashboard/",
  groups: "/groups/",
  expenses: "/expenses/",
  receipts: "/receipts/",
  invitations: "/invitations/",
  settlementsSummary: "/settlements/summary/",
  settlementsBalances: "/settlements/balances/",
  settlementsSuggestions: "/settlements/suggestions/",
  settlementsRecord: "/settlements/record/",
  settlementsHistory: "/settlements/history/",
  settlements: "/settlements/",
} as const;

/* ------------------------------------------------------------------ */
/* Axios instance                                                      */
/* ------------------------------------------------------------------ */

const DEFAULT_TIMEOUT_MS = 20000;
const TIMEOUT_MS = Number(process.env.NEXT_PUBLIC_API_TIMEOUT_MS) || DEFAULT_TIMEOUT_MS;
const BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL || "/api").replace(/\/+$/, "");

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: TIMEOUT_MS,
  // Send/receive the HttpOnly refresh cookie.
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

let unauthorizedHandler: (() => void) | null = null;

/** Registers a callback that runs when the session can no longer be refreshed. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

/** Auth endpoints must never trigger a refresh-and-retry loop. */
const NO_REFRESH_PATHS: string[] = [ENDPOINTS.login, ENDPOINTS.register, ENDPOINTS.refresh, ENDPOINTS.logout];

function isNoRefreshRequest(config: AxiosRequestConfig | undefined): boolean {
  const url = config?.url ?? "";
  return NO_REFRESH_PATHS.some((path) => url.startsWith(path));
}

/* ------------------------- token refresh -------------------------- */

interface RefreshResponse {
  access?: string;
  csrf_token?: string;
}

let refreshPromise: Promise<string | null> | null = null;

/**
 * Exchanges the HttpOnly refresh cookie for a new access token.
 * Concurrent callers share one request, because the backend rotates (and
 * blacklists) the refresh token on every use.
 */
export function refreshAccessToken(): Promise<string | null> {
  if (!refreshPromise) {
    const csrf = csrfStorage.get();
    refreshPromise = axios
      .post<RefreshResponse>(
        `${BASE_URL}${ENDPOINTS.refresh}`,
        {},
        {
          withCredentials: true,
          timeout: TIMEOUT_MS,
          headers: csrf ? { "X-CSRF-Token": csrf } : undefined,
        },
      )
      .then((response) => {
        const access = response.data.access ?? null;
        if (access) tokenStorage.set(access);
        csrfStorage.set(response.data.csrf_token);
        return access;
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

/* --------------------------- interceptors ------------------------- */

apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = tokenStorage.get();
    if (token && !config.headers.has("Authorization")) {
      config.headers.set("Authorization", `Bearer ${token}`);
    }
    // Let the browser set the multipart boundary itself.
    if (typeof FormData !== "undefined" && config.data instanceof FormData) {
      config.headers.delete("Content-Type");
    }
    // The logout endpoint verifies a CSRF header when it relies on the cookie.
    if (config.url?.startsWith(ENDPOINTS.logout)) {
      const csrf = csrfStorage.get();
      if (csrf) config.headers.set("X-CSRF-Token", csrf);
    }
    return config;
  },
  (error: unknown) => Promise.reject(normalizeError(error)),
);

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

apiClient.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const config = error.config as RetriableConfig | undefined;
      if (config && !config._retried && !isNoRefreshRequest(config)) {
        config._retried = true;
        const access = await refreshAccessToken();
        if (access) {
          config.headers.set("Authorization", `Bearer ${access}`);
          try {
            return await apiClient.request(config);
          } catch (retryError) {
            throw normalizeError(retryError);
          }
        }
      }
      if (!isNoRefreshRequest(config)) unauthorizedHandler?.();
    }
    throw normalizeError(error);
  },
);

/* ------------------------------------------------------------------ */
/* Reusable request helpers (resolve with response data)               */
/* ------------------------------------------------------------------ */

export async function get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
  const response = await apiClient.get<T>(url, config);
  return response.data;
}

export async function post<T, B = unknown>(url: string, body?: B, config?: AxiosRequestConfig): Promise<T> {
  const response = await apiClient.post<T>(url, body, config);
  return response.data;
}

export async function patch<T, B = unknown>(url: string, body?: B, config?: AxiosRequestConfig): Promise<T> {
  const response = await apiClient.patch<T>(url, body, config);
  return response.data;
}

export async function del<T = void>(url: string, config?: AxiosRequestConfig): Promise<T> {
  const response = await apiClient.delete<T>(url, config);
  return response.data;
}

export const api = { get, post, patch, delete: del };
