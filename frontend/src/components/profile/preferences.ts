import type { UserPreferences } from "./types";

/** Used until the account's saved settings have loaded. */
export const DEFAULT_PREFERENCES: UserPreferences = {
  darkMode: false,
  emailNotifications: true,
  inAppNotifications: true,
  settlementReminders: true,
  profileVisible: true,
  currency: "INR",
};
