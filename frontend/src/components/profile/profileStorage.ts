import { isPresetAvatarId } from "./avatarData";

/**
 * Two things have no backend field and stay on this device, per account:
 * the dark mode choice and which preset avatar (if any) is selected.
 */
interface DeviceSettings {
  darkMode: boolean;
  presetAvatarId: string | null;
}

const KEY_PREFIX = "splitx.device.v1:";
const LEGACY_KEYS = ["splitx.profile.v1", "splitx.preferences.v1"];

const DEFAULTS: DeviceSettings = { darkMode: false, presetAvatarId: null };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function loadDeviceSettings(userId: string): DeviceSettings {
  if (typeof window === "undefined" || !userId) return DEFAULTS;
  try {
    // Older versions cached a whole (sample) profile here. It is never read again.
    LEGACY_KEYS.forEach((key) => window.localStorage.removeItem(key));
    const raw: unknown = JSON.parse(window.localStorage.getItem(`${KEY_PREFIX}${userId}`) ?? "null");
    if (!isRecord(raw)) return DEFAULTS;
    return {
      darkMode: raw.darkMode === true,
      presetAvatarId: isPresetAvatarId(raw.presetAvatarId) ? raw.presetAvatarId : null,
    };
  } catch {
    return DEFAULTS;
  }
}

export function saveDeviceSettings(userId: string, patch: Partial<DeviceSettings>): void {
  if (typeof window === "undefined" || !userId) return;
  try {
    const next = { ...loadDeviceSettings(userId), ...patch };
    window.localStorage.setItem(`${KEY_PREFIX}${userId}`, JSON.stringify(next));
  } catch {
    /* storage unavailable: the choice lasts until reload */
  }
}

export function clearDeviceSettings(userId: string): void {
  if (typeof window === "undefined" || !userId) return;
  try {
    window.localStorage.removeItem(`${KEY_PREFIX}${userId}`);
  } catch {
    /* nothing to clear */
  }
}
