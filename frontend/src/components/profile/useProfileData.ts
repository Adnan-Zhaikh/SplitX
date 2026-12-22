"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/lib/api";
import { createCustomAvatar, createPresetAvatar, DEFAULT_AVATAR_ID, isPresetAvatarId } from "./avatarData";
import { DEFAULT_PREFERENCES } from "./preferences";
import {
  changePasswordRequest,
  deleteAccountRequest,
  fetchSettings,
  updateAvatarRequest,
  updateProfileRequest,
  updateSettingsRequest,
} from "./profileApi";
import { clearDeviceSettings, loadDeviceSettings, saveDeviceSettings } from "./profileStorage";
import type {
  AvatarSelection,
  ChangePasswordInput,
  PreferencesSyncState,
  ToastMessage,
  ToastTone,
  UpdateProfileInput,
  UserPreferences,
  UserProfile,
} from "./types";
import type { User } from "@/types/auth";

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError || error instanceof Error ? error.message : fallback;
}

function profileFromUser(user: User, presetAvatarId: string | null): UserProfile {
  const avatar: AvatarSelection = user.avatarUrl
    ? createCustomAvatar(user.avatarUrl)
    : createPresetAvatar(isPresetAvatarId(presetAvatarId) ? presetAvatarId : DEFAULT_AVATAR_ID);
  return {
    id: user.id,
    fullName: user.name,
    email: user.email,
    phone: user.phone ?? "",
    avatar,
    createdAt: user.joinedAt,
  };
}

/**
 * Shared state for the Profile routes.
 *
 * - The profile comes from the signed-in user (AuthContext), which is loaded from the API.
 * - Account settings load from and save to the API. Failures roll the change back and tell the person.
 * - Only dark mode and the chosen preset avatar are kept on this device.
 */
export function useProfileData() {
  const router = useRouter();
  const { user, refreshUser, logout: authLogout, clearSession } = useAuth();
  const userId = user?.id ?? "";

  const [device, setDevice] = useState(() => loadDeviceSettings(userId));
  const [preferences, setPreferences] = useState<UserPreferences>({
    ...DEFAULT_PREFERENCES,
    darkMode: device.darkMode,
  });
  const [preferencesSync, setPreferencesSync] = useState<PreferencesSyncState>("saving");
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const preferencesRef = useRef(preferences);
  preferencesRef.current = preferences;

  const profile = useMemo<UserProfile | null>(
    () => (user ? profileFromUser(user, device.presetAvatarId) : null),
    [user, device.presetAvatarId],
  );

  const dismissToast = useCallback((id: string) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const pushToast = useCallback((message: string, tone: ToastTone = "success") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setToasts((current) => [...current.slice(-2), { id, message, tone }]);
    window.setTimeout(() => setToasts((current) => current.filter((toast) => toast.id !== id)), 4500);
  }, []);

  // Load this account's device settings and server settings once the user is known.
  useEffect(() => {
    if (!userId) return;
    let active = true;
    const local = loadDeviceSettings(userId);
    setDevice(local);
    setPreferencesSync("saving");
    fetchSettings(local.darkMode)
      .then((loaded) => {
        if (!active) return;
        setPreferences(loaded);
        setPreferencesSync("synced");
      })
      .catch(() => {
        if (!active) return;
        setPreferences((current) => ({ ...current, darkMode: local.darkMode }));
        setPreferencesSync("error");
      });
    return () => {
      active = false;
    };
  }, [userId]);

  const updateProfile = useCallback(
    async (input: UpdateProfileInput): Promise<void> => {
      await updateProfileRequest(input, device.presetAvatarId);
      await refreshUser();
    },
    [device.presetAvatarId, refreshUser],
  );

  const saveAvatar = useCallback(
    async (avatar: AvatarSelection): Promise<void> => {
      if (avatar.type === "preset" && isPresetAvatarId(avatar.avatarId)) {
        const presetAvatarId = avatar.avatarId;
        await updateAvatarRequest(avatar, device.presetAvatarId);
        saveDeviceSettings(userId, { presetAvatarId });
        setDevice((current) => ({ ...current, presetAvatarId }));
      } else {
        await updateAvatarRequest(avatar, device.presetAvatarId);
      }
      await refreshUser();
    },
    [device.presetAvatarId, refreshUser, userId],
  );

  const updatePreferences = useCallback(
    async (next: UserPreferences): Promise<void> => {
      const previous = preferencesRef.current;
      setPreferences(next);

      if (next.darkMode !== previous.darkMode) {
        saveDeviceSettings(userId, { darkMode: next.darkMode });
        setDevice((current) => ({ ...current, darkMode: next.darkMode }));
      }

      const serverChanged =
        next.emailNotifications !== previous.emailNotifications ||
        next.inAppNotifications !== previous.inAppNotifications ||
        next.settlementReminders !== previous.settlementReminders ||
        next.profileVisible !== previous.profileVisible ||
        next.currency !== previous.currency;
      if (!serverChanged) return;

      setPreferencesSync("saving");
      try {
        setPreferences(await updateSettingsRequest(next));
        setPreferencesSync("synced");
      } catch (error) {
        // Roll back the server-backed settings so the screen never claims something that isn't saved.
        setPreferences({ ...previous, darkMode: next.darkMode });
        setPreferencesSync("error");
        pushToast(errorMessage(error, "Couldn't save that setting. Try again."), "error");
      }
    },
    [pushToast, userId],
  );

  const changePassword = useCallback(
    async (input: ChangePasswordInput): Promise<void> => {
      await changePasswordRequest(input);
      // The server signs every session out after a password change.
      clearSession();
      router.push("/login");
    },
    [clearSession, router],
  );

  const logout = useCallback(async (): Promise<void> => {
    await authLogout();
    router.push("/login");
  }, [authLogout, router]);

  const deleteAccount = useCallback(
    async (password: string): Promise<void> => {
      await deleteAccountRequest(password);
      clearDeviceSettings(userId);
      clearSession();
      router.push("/login");
    },
    [clearSession, router, userId],
  );

  return {
    profile,
    preferences,
    preferencesSync,
    toasts,
    pushToast,
    dismissToast,
    updateProfile,
    saveAvatar,
    updatePreferences,
    changePassword,
    logout,
    deleteAccount,
  };
}

export type ProfileController = ReturnType<typeof useProfileData>;
