import { api, apiClient } from "@/lib/api";
import {
  createCustomAvatar,
  createPresetAvatar,
  isPresetAvatarId,
} from "./avatarData";
import { DEFAULT_PREFERENCES } from "./mockData";
import type {
  AvatarSelection,
  ChangePasswordInput,
  DeleteAccountResult,
  LogoutResult,
  PasswordChangeResult,
  ProfileSnapshot,
  Sourced,
  UpdateProfileInput,
  UserPreferences,
  UserProfile,
} from "./types";

/**
 * Profile API boundary.
 *
 * Every function tries the shared Axios client first. If the backend is not
 * reachable, or returns an unexpected shape, the function falls back to local
 * data and reports source: "mock".
 *
 * Expected backend routes:
 *   GET    /profile
 *   PATCH  /profile
 *   PUT    /profile/avatar
 *   PUT    /profile/preferences
 *   POST   /profile/change-password
 *   DELETE /profile/account
 *   POST   /auth/logout
 */

const READ_TIMEOUT_MS = 2500;
const WRITE_TIMEOUT_MS = 3000;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toStringValue(value: unknown, fallback = ""): string {
  return typeof value === "string" && value.trim().length > 0 ? value.trim() : fallback;
}

function toBoolean(value: unknown, fallback: boolean): boolean {
  if (typeof value === "boolean") return value;
  if (value === "true") return true;
  if (value === "false") return false;
  return fallback;
}

function normalizeAvatar(raw: unknown, fallback: AvatarSelection): AvatarSelection {
  if (!isRecord(raw)) return fallback;

  const avatarId = raw.avatarId ?? raw.id;
  const avatarUrl = toStringValue(raw.avatarUrl ?? raw.url) || null;

  if (raw.type === "custom" || (!isPresetAvatarId(avatarId) && avatarUrl)) {
    return avatarUrl ? createCustomAvatar(avatarUrl) : fallback;
  }
  if (isPresetAvatarId(avatarId)) {
    return createPresetAvatar(avatarId);
  }
  return fallback;
}

function normalizeProfile(raw: unknown, fallback: UserProfile): UserProfile | null {
  if (!isRecord(raw)) return null;

  const recognizedKeys = [
    "fullName",
    "full_name",
    "name",
    "email",
    "phone",
    "avatar",
    "avatarId",
    "avatarUrl",
    "createdAt",
  ];
  if (!recognizedKeys.some((key) => key in raw)) return null;

  const avatarSource =
    raw.avatar ??
    ("avatarId" in raw || "avatarUrl" in raw
      ? { type: raw.avatarType, avatarId: raw.avatarId, avatarUrl: raw.avatarUrl }
      : undefined);

  return {
    id: toStringValue(raw.id, fallback.id),
    fullName: toStringValue(raw.fullName ?? raw.full_name ?? raw.name, fallback.fullName),
    email: toStringValue(raw.email, fallback.email),
    phone: typeof raw.phone === "string" ? raw.phone.trim() : fallback.phone,
    avatar:
      avatarSource !== undefined
        ? normalizeAvatar(avatarSource, fallback.avatar)
        : fallback.avatar,
    createdAt:
      toStringValue(raw.createdAt ?? raw.created_at, fallback.createdAt ?? "") || undefined,
  };
}

function mockSource<T>(data: T): Sourced<T> {
  return { data, source: "mock" };
}

function apiSource<T>(data: T): Sourced<T> {
  return { data, source: "api" };
}

/** Loads profile and preferences. Falls back to the supplied local data. */
export async function fetchProfileSnapshot(
  fallbackProfile: UserProfile,
  fallbackPreferences: UserPreferences = DEFAULT_PREFERENCES,
): Promise<Sourced<ProfileSnapshot>> {
  try {
    const [user, settings] = await Promise.all([
      api.get<unknown>("/auth/profile/"),
      api.get<unknown>("/auth/settings/"),
    ]);
    const profile = normalizeProfile(user, fallbackProfile);
    if (profile) {
      return apiSource({ profile, preferences: fromSettings(settings, fallbackPreferences) });
    }
  } catch {
    // The local preview profile is used below.
  }

  return mockSource({
    profile: { ...fallbackProfile, avatar: { ...fallbackProfile.avatar } },
    preferences: { ...fallbackPreferences },
  });
}

/** The backend stores email and push settings; dark mode and sound stay on this device. */
function fromSettings(raw: unknown, local: UserPreferences): UserPreferences {
  const settings = isRecord(raw) ? raw : {};
  return {
    ...local,
    emailNotifications: toBoolean(settings.email_notifications, local.emailNotifications),
    inAppNotifications: toBoolean(settings.push_notifications, local.inAppNotifications),
  };
}

/** Updates name, email and phone. Throws the server's message on failure. */
export async function updateProfileRequest(
  input: UpdateProfileInput,
  currentProfile: UserProfile,
): Promise<Sourced<UserProfile>> {
  const user = await api.patch<unknown>("/auth/profile/", {
    name: input.fullName.trim(),
    email: input.email.trim(),
    phone: input.phone.trim(),
  });
  return apiSource(normalizeProfile(user, currentProfile) ?? currentProfile);
}

/**
 * Uploads a custom picture. Preset avatars have no backend field, so choosing one
 * removes the uploaded picture and keeps the preset on this device.
 */
export async function updateAvatarRequest(
  avatar: AvatarSelection,
  currentProfile: UserProfile,
): Promise<Sourced<UserProfile>> {
  if (avatar.type === "custom" && avatar.avatarUrl?.startsWith("data:")) {
    const blob = await (await fetch(avatar.avatarUrl)).blob();
    const form = new FormData();
    form.append("profile_picture", blob, `avatar.${blob.type.split("/")[1] || "png"}`);
    const response = await apiClient.patch<unknown>("/auth/profile/", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return apiSource(normalizeProfile(response.data, currentProfile) ?? currentProfile);
  }

  if (avatar.type === "preset") {
    await api.patch<unknown>("/auth/profile/", { remove_profile_picture: true });
    return apiSource({ ...currentProfile, avatar });
  }

  return apiSource(currentProfile);
}

/** Saves the two preferences the backend knows about. */
export async function updatePreferencesRequest(
  preferences: UserPreferences,
): Promise<Sourced<UserPreferences>> {
  try {
    const settings = await api.patch<unknown>("/auth/settings/", {
      email_notifications: preferences.emailNotifications,
      push_notifications: preferences.inAppNotifications,
    });
    return apiSource(fromSettings(settings, preferences));
  } catch {
    return mockSource({ ...preferences });
  }
}

/** Changes the password. Throws the server's message on failure. */
export async function changePasswordRequest(
  input: ChangePasswordInput,
): Promise<Sourced<PasswordChangeResult>> {
  await api.post<unknown>("/auth/change-password/", {
    current_password: input.currentPassword,
    new_password: input.newPassword,
  });
  return apiSource({ changed: true });
}

/** Deletes the account. Never fakes success when the backend is unavailable. */
export async function deleteAccountRequest(): Promise<Sourced<DeleteAccountResult>> {
  try {
    await api.delete("/profile/account", { timeout: WRITE_TIMEOUT_MS });
    return apiSource({ deleted: true });
  } catch {
    return mockSource({ deleted: false });
  }
}

/** Server-side logout fallback when AuthContext has no logout method. */
export async function logoutRequest(): Promise<Sourced<LogoutResult>> {
  try {
    await api.post("/auth/logout/", undefined, { timeout: WRITE_TIMEOUT_MS });
    return apiSource({ loggedOut: true });
  } catch {
    return mockSource({ loggedOut: false });
  }
}
