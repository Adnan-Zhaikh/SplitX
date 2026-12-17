"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import {
  changePasswordRequest,
  deleteAccountRequest,
  fetchProfileSnapshot,
  logoutRequest,
  updateAvatarRequest,
  updatePreferencesRequest,
  updateProfileRequest,
} from "./profileApi";
import {
  clearCachedPreferences,
  clearCachedProfile,
  loadCachedPreferences,
  loadCachedProfile,
  saveCachedPreferences,
  saveCachedProfile,
} from "./profileStorage";
import { createProfileFromAuth, DEFAULT_PREFERENCES } from "./mockData";
import type {
  AvatarSelection,
  ChangePasswordInput,
  DataSource,
  DeleteAccountResult,
  LogoutResult,
  PasswordChangeResult,
  PreferencesSyncState,
  Sourced,
  ToastMessage,
  ToastTone,
  UpdateProfileInput,
  UserPreferences,
  UserProfile,
} from "./types";

interface AuthContextLike {
  user?: unknown;
  logout?: () => void | Promise<void>;
  signOut?: () => void | Promise<void>;
  refreshUser?: () => Promise<void>;
  updateUser?: (patch: Record<string, unknown>) => void | Promise<void>;
  setUser?: (patch: Record<string, unknown>) => void | Promise<void>;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function getAuthUserId(authUser: unknown): string {
  if (!isRecord(authUser)) return "anonymous";
  const id = authUser.id ?? authUser.userId ?? authUser.email;
  return typeof id === "string" && id ? id : "anonymous";
}

/**
 * Shared profile state for all Profile routes.
 *
 * - Starts from AuthContext (or the labeled sample profile).
 * - Hydrates from the backend when available, otherwise keeps local preview data.
 * - Caches profile and preferences locally so preview edits survive route changes.
 * - Never stores passwords.
 */
export function useProfileData() {
  const router = useRouter();
  const auth = useAuth() as AuthContextLike | null | undefined;
  const authUser = auth?.user;

  const authRef = useRef<AuthContextLike | null | undefined>(auth);
  const authUserRef = useRef<unknown>(authUser);
  authRef.current = auth;
  authUserRef.current = authUser;

  const [profile, setProfile] = useState<UserProfile>(() => createProfileFromAuth(authUser));
  const [preferences, setPreferences] = useState<UserPreferences>(() => ({
    ...DEFAULT_PREFERENCES,
  }));
  const [dataSource, setDataSource] = useState<DataSource>("mock");
  const [preferencesSync, setPreferencesSync] = useState<PreferencesSyncState>("local");
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const hasLocalChangesRef = useRef(false);

  const authUserId = getAuthUserId(authUser);

  useEffect(() => {
    if (hasLocalChangesRef.current) return;
    let active = true;
    const cachedProfile = loadCachedProfile();
    const cachedPreferences = loadCachedPreferences();

    if (cachedProfile) setProfile(cachedProfile);
    if (cachedPreferences) setPreferences(cachedPreferences);

    const authProfile = createProfileFromAuth(authUserRef.current);
    // Only reuse the cache if it belongs to the signed-in account.
    const ownCache = cachedProfile?.id === authProfile.id ? cachedProfile : null;

    fetchProfileSnapshot(ownCache ?? authProfile, cachedPreferences ?? undefined).then((result) => {
      if (!active || hasLocalChangesRef.current) return;

      setDataSource(result.source);

      if (result.source === "api") {
        setProfile(result.data.profile);
        saveCachedProfile(result.data.profile);
        setPreferences(result.data.preferences);
        saveCachedPreferences(result.data.preferences);
        setPreferencesSync("synced");
        return;
      }

      if (!cachedProfile) {
        setProfile(result.data.profile);
        saveCachedProfile(result.data.profile);
      }
      if (!cachedPreferences) {
        setPreferences(result.data.preferences);
        saveCachedPreferences(result.data.preferences);
      }
      setPreferencesSync("local");
    });

    return () => {
      active = false;
    };
  }, [authUserId]);

  const dismissToast = useCallback((id: string) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const pushToast = useCallback(
    (message: string, tone: ToastTone = "success") => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      setToasts((current) => [...current.slice(-2), { id, message, tone }]);
      window.setTimeout(() => {
        setToasts((current) => current.filter((toast) => toast.id !== id));
      }, 4500);
    },
    [],
  );

  const syncAuthUser = useCallback((nextProfile: UserProfile) => {
    const authRecord = authRef.current as unknown as Record<string, unknown> | null;
    if (!authRecord) return;
    const updater = authRecord.updateUser ?? authRecord.setUser;
    if (typeof updater !== "function") return;

    const current = isRecord(authUserRef.current) ? authUserRef.current : {};
    try {
      updater.call(authRecord, {
        ...current,
        name: nextProfile.fullName,
        fullName: nextProfile.fullName,
        email: nextProfile.email,
        phone: nextProfile.phone,
        avatar: nextProfile.avatar,
        avatarId: nextProfile.avatar.avatarId,
        avatarUrl: nextProfile.avatar.avatarUrl,
      });
    } catch {
      // AuthContext may not accept profile patches. The profile page still updates.
    }
  }, []);

  const updateProfile = useCallback(
    async (input: UpdateProfileInput): Promise<Sourced<UserProfile>> => {
      hasLocalChangesRef.current = true;
      const result = await updateProfileRequest(input, profile);
      setProfile(result.data);
      saveCachedProfile(result.data);
      syncAuthUser(result.data);
      await authRef.current?.refreshUser?.();
      return result;
    },
    [profile, syncAuthUser],
  );

  const saveAvatar = useCallback(
    async (avatar: AvatarSelection): Promise<Sourced<UserProfile>> => {
      hasLocalChangesRef.current = true;
      const result = await updateAvatarRequest(avatar, profile);
      setProfile(result.data);
      saveCachedProfile(result.data);
      syncAuthUser(result.data);
      await authRef.current?.refreshUser?.();
      return result;
    },
    [profile, syncAuthUser],
  );

  const updatePreferences = useCallback(
    async (nextPreferences: UserPreferences): Promise<Sourced<UserPreferences>> => {
      hasLocalChangesRef.current = true;
      setPreferences(nextPreferences);
      saveCachedPreferences(nextPreferences);
      setPreferencesSync("saving");

      const result = await updatePreferencesRequest(nextPreferences);
      if (result.source === "api") {
        setPreferences(result.data);
        saveCachedPreferences(result.data);
        setPreferencesSync("synced");
      } else {
        setPreferencesSync("local");
      }
      return result;
    },
    [],
  );

  const changePassword = useCallback(
    async (input: ChangePasswordInput): Promise<Sourced<PasswordChangeResult>> => {
      const result = await changePasswordRequest(input);
      // The server revokes sessions after a password change.
      clearCachedProfile();
      await authRef.current?.logout?.();
      router.push("/login");
      return result;
    },
    [router],
  );

  const logout = useCallback(async (): Promise<Sourced<LogoutResult>> => {
    // Stop hydration before auth state changes. This prevents a profile fetch
    // from writing the cache back after logout.
    hasLocalChangesRef.current = true;
    const authRecord = authRef.current;
    const logoutFn = authRecord?.logout ?? authRecord?.signOut;

    try {
      if (typeof logoutFn === "function") {
        await logoutFn.call(authRecord);
        clearCachedProfile();
        router.push("/login");
        router.refresh();
        return { data: { loggedOut: true }, source: "api" };
      }

      const result = await logoutRequest();
      if (result.source === "mock") {
        throw new Error(
          "Could not log out because the backend is unavailable. Nothing changed.",
        );
      }

      clearCachedProfile();
      router.push("/login");
      router.refresh();
      return result;
    } catch (error) {
      hasLocalChangesRef.current = false;
      throw error;
    }
  }, [router]);

  const deleteAccount = useCallback(async (): Promise<Sourced<DeleteAccountResult>> => {
    hasLocalChangesRef.current = true;
    const result = await deleteAccountRequest();
    if (result.source === "api") {
      clearCachedProfile();
      clearCachedPreferences();

      const authRecord = authRef.current;
      const logoutFn = authRecord?.logout ?? authRecord?.signOut;
      if (typeof logoutFn === "function") {
        try {
          await logoutFn.call(authRecord);
        } catch {
          // The account is already deleted. Continue to the login page.
        }
      }

      router.push("/login");
      router.refresh();
    } else {
      hasLocalChangesRef.current = false;
    }
    return result;
  }, [router]);

  return {
    profile,
    preferences,
    dataSource,
    preferencesSync,
    isPreview: dataSource === "mock",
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
