export type DataSource = "api" | "mock";

export interface Sourced<T> {
  data: T;
  source: DataSource;
}

export type AvatarType = "preset" | "custom";

/**
 * Canonical avatar shape shared by Profile, Dashboard, Settlement and groups.
 * - Preset: type "preset", avatarId from AVATAR_CATALOG, avatarUrl null.
 * - Custom upload: type "custom", avatarId null, avatarUrl is the image URL/data URL.
 */
export interface AvatarSelection {
  type: AvatarType;
  avatarId: string | null;
  avatarUrl: string | null;
}

export interface AvatarOption {
  id: string;
  label: string;
  emoji: string;
  gradient: string;
}

export interface UserProfile {
  id: string;
  fullName: string;
  email: string;
  phone: string;
  avatar: AvatarSelection;
  createdAt?: string;
}

export interface UserPreferences {
  darkMode: boolean;
  emailNotifications: boolean;
  inAppNotifications: boolean;
  soundEffects: boolean;
}

export type PreferencesSyncState = "local" | "saving" | "synced" | "error";

export interface ProfileSnapshot {
  profile: UserProfile;
  preferences: UserPreferences;
}

export interface UpdateProfileInput {
  fullName: string;
  email: string;
  phone: string;
}

export interface ChangePasswordInput {
  currentPassword: string;
  newPassword: string;
}

export interface PasswordChangeResult {
  changed: boolean;
}

export interface DeleteAccountResult {
  deleted: boolean;
}

export interface LogoutResult {
  loggedOut: boolean;
}

export type ToastTone = "success" | "error" | "info";

export interface ToastMessage {
  id: string;
  message: string;
  tone: ToastTone;
}
