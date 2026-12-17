"use client";

import Image from "next/image";
import { getAvatarOption } from "./avatarData";
import type { AvatarSelection } from "./types";
import { cn, colorFromString, getInitials } from "./utils";

export type UserAvatarSize = "xs" | "sm" | "md" | "lg" | "xl" | "2xl";

interface UserAvatarProps {
  avatar?: AvatarSelection | null;
  name?: string;
  size?: UserAvatarSize;
  className?: string;
}

const SIZE_CLASSES: Record<UserAvatarSize, string> = {
  xs: "h-7 w-7 text-base",
  sm: "h-9 w-9 text-lg",
  md: "h-11 w-11 text-xl",
  lg: "h-14 w-14 text-2xl",
  xl: "h-20 w-20 text-4xl",
  "2xl": "h-28 w-28 text-5xl",
};

const INITIALS_SIZE_CLASSES: Record<UserAvatarSize, string> = {
  xs: "text-[10px]",
  sm: "text-xs",
  md: "text-sm",
  lg: "text-base",
  xl: "text-xl",
  "2xl": "text-3xl",
};

/**
 * Canonical avatar renderer for SplitX.
 *
 * Use this component in Profile, Dashboard, Settlement, group member lists and
 * transaction rows so every page shows the same selected avatar.
 */
export function UserAvatar({
  avatar,
  name = "SplitX user",
  size = "md",
  className,
}: UserAvatarProps) {
  const preset = avatar?.type === "preset" ? getAvatarOption(avatar.avatarId) : undefined;
  const customUrl = avatar?.type === "custom" ? avatar.avatarUrl : null;

  if (customUrl) {
    return (
      <span
        className={cn(
          "relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-slate-100 shadow-sm",
          SIZE_CLASSES[size],
          className,
        )}
        aria-hidden="true"
      >
        <Image
          src={customUrl}
          alt=""
          width={160}
          height={160}
          unoptimized
          className="h-full w-full object-cover"
        />
      </span>
    );
  }

  if (preset) {
    return (
      <span
        className={cn(
          "inline-flex shrink-0 select-none items-center justify-center rounded-full leading-none shadow-sm",
          SIZE_CLASSES[size],
          className,
        )}
        style={{ background: preset.gradient }}
        aria-hidden="true"
      >
        {preset.emoji}
      </span>
    );
  }

  return (
    <span
      className={cn(
        "inline-flex shrink-0 select-none items-center justify-center rounded-full font-bold text-white shadow-sm",
        SIZE_CLASSES[size],
        INITIALS_SIZE_CLASSES[size],
        className,
      )}
      style={{ backgroundColor: colorFromString(name) }}
      aria-hidden="true"
    >
      {getInitials(name)}
    </span>
  );
}
