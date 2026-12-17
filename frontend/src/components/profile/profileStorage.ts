import {
  createCustomAvatar,
  createPresetAvatar,
  isPresetAvatarId,
} from "./avatarData";
import { DEFAULT_PREFERENCES } from "./mockData";
import type { AvatarSelection, UserPreferences, UserProfile } from "./types";

export const PROFILE_STORAGE_KEY = "splitx.profile.v1";
export const PREFERENCES_STORAGE_KEY = "splitx.preferences.v1";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseAvatar(raw: unknown): AvatarSelection | null {
  if (!isRecord(raw)) return null;
  if (raw.type === "custom" && typeof raw.avatarUrl === "string" && raw.avatarUrl) {
    return createCustomAvatar(raw.avatarUrl);
  }
  if (isPresetAvatarId(raw.avatarId)) {
    return createPresetAvatar(raw.avatarId);
  }
  if (typeof raw.avatarUrl === "string" && raw.avatarUrl) {
    return createCustomAvatar(raw.avatarUrl);
  }
  return null;
}

function parseProfile(raw: unknown): UserProfile | null {
  if (!isRecord(raw)) return null;
  if (typeof raw.fullName !== "string" || typeof raw.email !== "string") return null;
  const avatar = parseAvatar(raw.avatar);
  if (!avatar) return null;

  return {
    id: typeof raw.id === "string" && raw.id ? raw.id : "current_user",
    fullName: raw.fullName,
    email: raw.email,
    phone: typeof raw.phone === "string" ? raw.phone : "",
    avatar,
    createdAt: typeof raw.createdAt === "string" ? raw.createdAt : undefined,
  };
}

function parsePreferences(raw: unknown): UserPreferences | null {
  if (!isRecord(raw)) return null;
  const keys: Array<keyof UserPreferences> = [
    "darkMode",
    "emailNotifications",
    "inAppNotifications",
    "soundEffects",
  ];
  if (!keys.some((key) => typeof raw[key] === "boolean")) return null;

  return {
    darkMode:
      typeof raw.darkMode === "boolean" ? raw.darkMode : DEFAULT_PREFERENCES.darkMode,
    emailNotifications:
      typeof raw.emailNotifications === "boolean"
        ? raw.emailNotifications
        : DEFAULT_PREFERENCES.emailNotifications,
    inAppNotifications:
      typeof raw.inAppNotifications === "boolean"
        ? raw.inAppNotifications
        : DEFAULT_PREFERENCES.inAppNotifications,
    soundEffects:
      typeof raw.soundEffects === "boolean"
        ? raw.soundEffects
        : DEFAULT_PREFERENCES.soundEffects,
  };
}

export function loadCachedProfile(): UserProfile | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    if (!raw) return null;
    return parseProfile(JSON.parse(raw));
  } catch {
    return null;
  }
}

export function saveCachedProfile(profile: UserProfile): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(profile));
  } catch {
    // Storage can be full or blocked. The in-memory profile still works.
  }
}

export function clearCachedProfile(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(PROFILE_STORAGE_KEY);
  } catch {
    // Ignore blocked storage.
  }
}

export function loadCachedPreferences(): UserPreferences | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(PREFERENCES_STORAGE_KEY);
    if (!raw) return null;
    return parsePreferences(JSON.parse(raw));
  } catch {
    return null;
  }
}

export function saveCachedPreferences(preferences: UserPreferences): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(PREFERENCES_STORAGE_KEY, JSON.stringify(preferences));
  } catch {
    // Storage can be full or blocked. The in-memory preferences still work.
  }
}

export function clearCachedPreferences(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(PREFERENCES_STORAGE_KEY);
  } catch {
    // Ignore blocked storage.
  }
}
