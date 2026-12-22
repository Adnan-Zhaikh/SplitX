import { ENDPOINTS, apiClient, get, patch, post } from "@/lib/api";
import { asRecord, toBool, toId, toOptStr, toStr } from "@/lib/normalize";
import { createCustomAvatar, createPresetAvatar, DEFAULT_AVATAR_ID, isPresetAvatarId } from "./avatarData";
import { DEFAULT_PREFERENCES } from "./preferences";
import type { AvatarSelection, ChangePasswordInput, UpdateProfileInput, UserPreferences, UserProfile } from "./types";

/** Backend user JSON -> UserProfile. A custom picture wins; otherwise the device's preset, else the default. */
export function normalizeProfile(raw: unknown, presetAvatarId: string | null): UserProfile {
  const data = asRecord(raw);
  const avatarUrl = toOptStr(data.avatarUrl) ?? toOptStr(data.avatar_url);
  const avatar: AvatarSelection = avatarUrl
    ? createCustomAvatar(avatarUrl)
    : createPresetAvatar(isPresetAvatarId(presetAvatarId) ? presetAvatarId : DEFAULT_AVATAR_ID);
  const email = toStr(data.email);
  return {
    id: toId(data.id),
    fullName: toStr(data.name) || toStr(data.full_name) || email.split("@")[0],
    email,
    phone: toStr(data.phone) || toStr(data.phone_number),
    avatar,
    createdAt: toOptStr(data.joinedAt) ?? toOptStr(data.date_joined),
  };
}

/** Server-side settings merged over the defaults. `darkMode` comes from this device. */
export function normalizeSettings(raw: unknown, darkMode: boolean): UserPreferences {
  const data = asRecord(raw);
  return {
    darkMode,
    emailNotifications: toBool(data.email_notifications, DEFAULT_PREFERENCES.emailNotifications),
    inAppNotifications: toBool(data.push_notifications, DEFAULT_PREFERENCES.inAppNotifications),
    settlementReminders: toBool(data.settlement_reminders, DEFAULT_PREFERENCES.settlementReminders),
    profileVisible: toBool(data.profile_visible_to_group_members, DEFAULT_PREFERENCES.profileVisible),
    currency: toStr(data.currency, DEFAULT_PREFERENCES.currency) || DEFAULT_PREFERENCES.currency,
  };
}

export async function fetchProfile(presetAvatarId: string | null): Promise<UserProfile> {
  return normalizeProfile(await get<unknown>(ENDPOINTS.profile), presetAvatarId);
}

export async function fetchSettings(darkMode: boolean): Promise<UserPreferences> {
  return normalizeSettings(await get<unknown>(ENDPOINTS.settings), darkMode);
}

/** Updates name, email and phone. Throws an ApiError with the server's message on failure. */
export async function updateProfileRequest(input: UpdateProfileInput, presetAvatarId: string | null): Promise<UserProfile> {
  const user = await patch<unknown>(ENDPOINTS.profile, {
    name: input.fullName.trim(),
    email: input.email.trim(),
    phone: input.phone.trim(),
  });
  return normalizeProfile(user, presetAvatarId);
}

/**
 * Saves the avatar. A custom picture is uploaded to the account. Presets have no
 * backend field: choosing one removes the uploaded picture and remembers the preset on this device.
 */
export async function updateAvatarRequest(avatar: AvatarSelection, presetAvatarId: string | null): Promise<UserProfile | null> {
  if (avatar.type === "custom" && avatar.avatarUrl?.startsWith("data:")) {
    const blob = await (await fetch(avatar.avatarUrl)).blob();
    const form = new FormData();
    form.append("profile_picture", blob, `avatar.${blob.type.split("/")[1] || "png"}`);
    const response = await apiClient.patch<unknown>(ENDPOINTS.profile, form);
    return normalizeProfile(response.data, presetAvatarId);
  }
  if (avatar.type === "preset") {
    const user = await patch<unknown>(ENDPOINTS.profile, { remove_profile_picture: true });
    return normalizeProfile(user, avatar.avatarId);
  }
  return null;
}

/** Saves the account-level settings. Throws on failure so the UI can roll back. */
export async function updateSettingsRequest(preferences: UserPreferences): Promise<UserPreferences> {
  const settings = await patch<unknown>(ENDPOINTS.settings, {
    email_notifications: preferences.emailNotifications,
    push_notifications: preferences.inAppNotifications,
    settlement_reminders: preferences.settlementReminders,
    profile_visible_to_group_members: preferences.profileVisible,
    currency: preferences.currency,
  });
  return normalizeSettings(settings, preferences.darkMode);
}

/** Changes the password. The server then signs every session out. */
export async function changePasswordRequest(input: ChangePasswordInput): Promise<void> {
  await post<unknown>(ENDPOINTS.changePassword, {
    current_password: input.currentPassword,
    new_password: input.newPassword,
  });
}

/** Deletes (anonymises) the account. Requires the current password. */
export async function deleteAccountRequest(password: string): Promise<void> {
  await post<unknown>(ENDPOINTS.deleteAccount, { password });
}
