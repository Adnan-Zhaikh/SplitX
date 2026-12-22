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

/**
 * `darkMode` lives on this device; everything else is saved to the account.
 */
export interface UserPreferences {
  darkMode: boolean;
  emailNotifications: boolean;
  /** Stored by the backend as "push notifications". */
  inAppNotifications: boolean;
  /** Reminders about unsettled balances. */
  settlementReminders: boolean;
  /** Whether other group members can see your profile details. */
  profileVisible: boolean;
  /** Preferred currency for totals on the dashboard and settlement pages. */
  currency: string;
}

export type PreferencesSyncState = "local" | "saving" | "synced" | "error";

export interface UpdateProfileInput {
  fullName: string;
  email: string;
  phone: string;
}

export interface ChangePasswordInput {
  currentPassword: string;
  newPassword: string;
}

export type ToastTone = "success" | "error" | "info";

export interface ToastMessage {
  id: string;
  message: string;
  tone: ToastTone;
}
