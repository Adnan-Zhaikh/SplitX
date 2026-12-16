import axios, {
  AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";

/* ------------------------------------------------------------------ */
/* Token storage                                                       */
/* ------------------------------------------------------------------ */

export const TOKEN_STORAGE_KEY = "splitx.auth.token";

export const tokenStorage = {
  get(): string | null {
    if (typeof window === "undefined") return null;
    try {
      return window.localStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  },
  set(token: string): void {
    if (typeof window === "undefined") return;
    try {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } catch {
      /* storage unavailable: session lasts until reload */
    }
  },
  clear(): void {
    if (typeof window === "undefined") return;
    try {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      /* ignore */
    }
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
  if (Array.isArray(value)) return value.filter((v): v is string => typeof v === "string");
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

    return new ApiError(
      message ?? (status === 401 ? "Your session has expired. Log in again." : "Something went wrong. Try again."),
      status,
      data,
      fieldErrors,
    );
  }

  if (error instanceof Error) return new ApiError(error.message);
  return new ApiError("Something went wrong. Try again.");
}

/* ------------------------------------------------------------------ */
/* Configurable endpoint paths                                         */
/* ------------------------------------------------------------------ */
/*
 * Paths come from environment variables so no backend route is invented
 * here. Next.js only inlines NEXT_PUBLIC_* variables that are referenced
 * literally, so each one is listed explicitly.
 *
 * Other modules (groups, expenses, ...) add their own entries to this
 * map and read them with getEndpoint("name").
 */
const ENDPOINT_ENV = {
  login: process.env.NEXT_PUBLIC_API_PATH_LOGIN,
  register: process.env.NEXT_PUBLIC_API_PATH_REGISTER,
  currentUser: process.env.NEXT_PUBLIC_API_PATH_CURRENT_USER,
  logout: process.env.NEXT_PUBLIC_API_PATH_LOGOUT,
  dashboard: process.env.NEXT_PUBLIC_API_PATH_DASHBOARD,
  settlementsSummary: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENTS_SUMMARY,
  settlementsBalances: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENTS_BALANCES,
  settlementsSuggestions: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENTS_SUGGESTIONS,
  settlementsRecord: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENTS_RECORD,
  settlementsHistory: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENTS_HISTORY,
  settlementDetail: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENT_DETAIL,
  settlementComplete: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENT_COMPLETE,
  settlementCancel: process.env.NEXT_PUBLIC_API_PATH_SETTLEMENT_CANCEL,
} as const satisfies Record<string, string | undefined>;

export type EndpointName = keyof typeof ENDPOINT_ENV;

function envVarFor(name: string): string {
  return `NEXT_PUBLIC_API_PATH_${name.replace(/[A-Z]/g, (c) => `_${c}`).toUpperCase()}`;
}

/** Returns the configured path or throws a descriptive ApiError. */
export function getEndpoint(name: EndpointName): string {
  const path = ENDPOINT_ENV[name];
  if (!path) {
    throw new ApiError(`API path "${name}" is not configured. Set ${envVarFor(name)} in .env.local.`);
  }
  return path;
}

/** Returns the configured path, or null when it is intentionally unset. */
export function getOptionalEndpoint(name: EndpointName): string | null {
  return ENDPOINT_ENV[name] || null;
}

/* ------------------------------------------------------------------ */
/* Axios instance                                                      */
/* ------------------------------------------------------------------ */

const DEFAULT_TIMEOUT_MS = 15000;
const AUTH_SCHEME = process.env.NEXT_PUBLIC_AUTH_SCHEME || "Bearer";

export const apiClient: AxiosInstance = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_BASE_URL || undefined,
  timeout: Number(process.env.NEXT_PUBLIC_API_TIMEOUT_MS) || DEFAULT_TIMEOUT_MS,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

let unauthorizedHandler: (() => void) | null = null;

/** Registers a callback that runs whenever the API answers 401. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    if (!config.baseURL) {
      return Promise.reject(
        new ApiError("API base URL is not configured. Set NEXT_PUBLIC_API_BASE_URL in .env.local."),
      );
    }
    const token = tokenStorage.get();
    if (token && !config.headers.has("Authorization")) {
      config.headers.set("Authorization", `${AUTH_SCHEME} ${token}`);
    }
    return config;
  },
  (error: unknown) => Promise.reject(normalizeError(error)),
);

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    const apiError = normalizeError(error);
    if (apiError.status === 401) unauthorizedHandler?.();
    return Promise.reject(apiError);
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

export async function put<T, B = unknown>(url: string, body?: B, config?: AxiosRequestConfig): Promise<T> {
  const response = await apiClient.put<T>(url, body, config);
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

export const api = { get, post, put, patch, delete: del };
