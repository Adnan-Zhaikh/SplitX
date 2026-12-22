import { resolveAvatar } from "@/lib/avatar";
import type { AvatarOption, AvatarSelection } from "./types";

export const DEFAULT_AVATAR_ID = "fox";

/**
 * 24 preset illustrated avatars. This catalog is the single source of truth
 * for avatar IDs, labels and artwork across the app.
 */
export const AVATAR_CATALOG: AvatarOption[] = [
  { id: "fox", label: "Fox", emoji: "🦊", gradient: "linear-gradient(135deg, #FFE8D1 0%, #FDBA74 100%)" },
  { id: "panda", label: "Panda", emoji: "🐼", gradient: "linear-gradient(135deg, #F1F5F9 0%, #CBD5E1 100%)" },
  { id: "tiger", label: "Tiger", emoji: "🐯", gradient: "linear-gradient(135deg, #FEF3C7 0%, #FBBF24 100%)" },
  { id: "koala", label: "Koala", emoji: "🐨", gradient: "linear-gradient(135deg, #E0F2FE 0%, #93C5FD 100%)" },
  { id: "frog", label: "Frog", emoji: "🐸", gradient: "linear-gradient(135deg, #DCFCE7 0%, #86EFAC 100%)" },
  { id: "penguin", label: "Penguin", emoji: "🐧", gradient: "linear-gradient(135deg, #E0E7FF 0%, #A5B4FC 100%)" },
  { id: "lion", label: "Lion", emoji: "🦁", gradient: "linear-gradient(135deg, #FEF3C7 0%, #F59E0B 100%)" },
  { id: "rabbit", label: "Rabbit", emoji: "🐰", gradient: "linear-gradient(135deg, #FCE7F3 0%, #F9A8D4 100%)" },
  { id: "bear", label: "Bear", emoji: "🐻", gradient: "linear-gradient(135deg, #F5E6D3 0%, #D6A77A 100%)" },
  { id: "cat", label: "Cat", emoji: "🐱", gradient: "linear-gradient(135deg, #FFE4E6 0%, #FDA4AF 100%)" },
  { id: "dog", label: "Dog", emoji: "🐶", gradient: "linear-gradient(135deg, #FEF3C7 0%, #FCD34D 100%)" },
  { id: "owl", label: "Owl", emoji: "🦉", gradient: "linear-gradient(135deg, #EDE9FE 0%, #C4B5FD 100%)" },
  { id: "turtle", label: "Turtle", emoji: "🐢", gradient: "linear-gradient(135deg, #D1FAE5 0%, #6EE7B7 100%)" },
  { id: "octopus", label: "Octopus", emoji: "🐙", gradient: "linear-gradient(135deg, #F3E8FF 0%, #D8B4FE 100%)" },
  { id: "unicorn", label: "Unicorn", emoji: "🦄", gradient: "linear-gradient(135deg, #FCE7F3 0%, #C4B5FD 100%)" },
  { id: "bee", label: "Bee", emoji: "🐝", gradient: "linear-gradient(135deg, #FEF9C3 0%, #FDE047 100%)" },
  { id: "whale", label: "Whale", emoji: "🐳", gradient: "linear-gradient(135deg, #DBEAFE 0%, #7DD3FC 100%)" },
  { id: "butterfly", label: "Butterfly", emoji: "🦋", gradient: "linear-gradient(135deg, #FAE8FF 0%, #F0ABFC 100%)" },
  { id: "sunflower", label: "Sunflower", emoji: "🌻", gradient: "linear-gradient(135deg, #FEF3C7 0%, #FDE68A 100%)" },
  { id: "rocket", label: "Rocket", emoji: "🚀", gradient: "linear-gradient(135deg, #E0E7FF 0%, #93C5FD 100%)" },
  { id: "artist", label: "Artist", emoji: "🎨", gradient: "linear-gradient(135deg, #FFEDD5 0%, #FDBA74 100%)" },
  { id: "music", label: "Music", emoji: "🎧", gradient: "linear-gradient(135deg, #E0F2FE 0%, #67E8F9 100%)" },
  { id: "surfer", label: "Surfer", emoji: "🏄", gradient: "linear-gradient(135deg, #CCFBF1 0%, #5EEAD4 100%)" },
  { id: "planet", label: "Planet", emoji: "🪐", gradient: "linear-gradient(135deg, #EDE9FE 0%, #A78BFA 100%)" },
];

const AVATAR_IDS = new Set(AVATAR_CATALOG.map((option) => option.id));

export function isPresetAvatarId(value: unknown): value is string {
  return typeof value === "string" && AVATAR_IDS.has(value);
}

export function getAvatarOption(id: string | null | undefined): AvatarOption | undefined {
  if (!id) return undefined;
  return AVATAR_CATALOG.find((option) => option.id === id);
}

export function createPresetAvatar(id: string = DEFAULT_AVATAR_ID): AvatarSelection {
  return {
    type: "preset",
    avatarId: isPresetAvatarId(id) ? id : DEFAULT_AVATAR_ID,
    avatarUrl: null,
  };
}

export function createCustomAvatar(url: string): AvatarSelection {
  return {
    type: "custom",
    avatarId: null,
    avatarUrl: url,
  };
}

/** API value -> selection. With nothing chosen, initials are shown, as on every other page. */
export function toAvatarSelection(value: string | null | undefined): AvatarSelection {
  const { src, presetId } = resolveAvatar(value);
  if (src) return createCustomAvatar(src);
  if (isPresetAvatarId(presetId)) return createPresetAvatar(presetId);
  return { type: "preset", avatarId: null, avatarUrl: null };
}

export function getDefaultAvatar(): AvatarSelection {
  return createPresetAvatar(DEFAULT_AVATAR_ID);
}

export function getAvatarLabel(avatar: AvatarSelection | null | undefined): string {
  if (!avatar) return "Default avatar";
  if (avatar.type === "custom" && avatar.avatarUrl) return "Custom photo";
  const option = getAvatarOption(avatar.avatarId);
  return option ? `${option.label} avatar` : "Default avatar";
}

export function isSameAvatar(
  first: AvatarSelection | null | undefined,
  second: AvatarSelection | null | undefined,
): boolean {
  if (!first || !second) return false;
  return (
    first.type === second.type &&
    first.avatarId === second.avatarId &&
    first.avatarUrl === second.avatarUrl
  );
}
