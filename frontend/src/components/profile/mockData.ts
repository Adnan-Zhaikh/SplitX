import {
  createCustomAvatar,
  createPresetAvatar,
  DEFAULT_AVATAR_ID,
  isPresetAvatarId,
} from "./avatarData";
import type { AvatarSelection, UserPreferences, UserProfile } from "./types";

export const DEFAULT_PREFERENCES: UserPreferences = {
  darkMode: false,
  emailNotifications: true,
  inAppNotifications: true,
  soundEffects: true,
};

/**
 * Sample profile used only when neither AuthContext nor the backend provides
 * account data. The UI marks this workspace as preview data.
 */
export const SAMPLE_PROFILE: UserProfile = {
  id: "sample_user",
  fullName: "Aarav Sharma",
  email: "aarav@example.com",
  phone: "+91 98765 43210",
  avatar: createPresetAvatar(DEFAULT_AVATAR_ID),
  createdAt: "2025-01-15T00:00:00.000Z",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readString(record: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string" && value.trim().length > 0) return value.trim();
  }
  return "";
}

function readAvatar(record: Record<string, unknown>): AvatarSelection {
  const rawAvatar = record.avatar;
  if (isRecord(rawAvatar)) {
    if (rawAvatar.type === "custom" && typeof rawAvatar.avatarUrl === "string" && rawAvatar.avatarUrl) {
      return createCustomAvatar(rawAvatar.avatarUrl);
    }
    if (isPresetAvatarId(rawAvatar.avatarId)) {
      return createPresetAvatar(rawAvatar.avatarId);
    }
    if (typeof rawAvatar.avatarUrl === "string" && rawAvatar.avatarUrl) {
      return createCustomAvatar(rawAvatar.avatarUrl);
    }
  }

  if (isPresetAvatarId(record.avatarId)) {
    return createPresetAvatar(record.avatarId);
  }

  const url = readString(record, [
    "avatarUrl",
    "avatar_url",
    "profileImage",
    "profile_image",
    "profilePicture",
    "image",
    "photoURL",
  ]);
  if (url) return createCustomAvatar(url);

  return createPresetAvatar(DEFAULT_AVATAR_ID);
}

/** Builds the starting profile from AuthContext, or the labeled sample profile. */
export function createProfileFromAuth(authUser: unknown): UserProfile {
  if (!isRecord(authUser)) {
    return { ...SAMPLE_PROFILE, avatar: { ...SAMPLE_PROFILE.avatar } };
  }

  const firstName = readString(authUser, ["firstName", "first_name"]);
  const lastName = readString(authUser, ["lastName", "last_name"]);
  const fullName =
    readString(authUser, ["fullName", "full_name", "name", "username"]) ||
    [firstName, lastName].filter(Boolean).join(" ");
  const email = readString(authUser, ["email"]);

  if (!fullName && !email) {
    return { ...SAMPLE_PROFILE, avatar: { ...SAMPLE_PROFILE.avatar } };
  }

  return {
    id: readString(authUser, ["id", "userId", "user_id"]) || "current_user",
    fullName: fullName || email.split("@")[0],
    email,
    phone: readString(authUser, ["phone", "phoneNumber", "phone_number"]),
    avatar: readAvatar(authUser),
    createdAt: readString(authUser, ["createdAt", "created_at"]) || undefined,
  };
}

export function createSamplePreferences(): UserPreferences {
  return { ...DEFAULT_PREFERENCES };
}
