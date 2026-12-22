"use client";

import Image from "next/image";
import { getAvatarOption } from "@/components/profile/avatarData";
import { resolveAvatar } from "@/lib/avatar";
import { cn, colorFromString, getInitials } from "./utils";

type AvatarSize = "sm" | "md" | "lg" | "xl";

interface SettlementAvatarProps {
  name: string;
  avatarUrl?: string | null;
  color?: string;
  size?: AvatarSize;
  className?: string;
}

const SIZE_CLASSES: Record<AvatarSize, string> = {
  sm: "h-8 w-8 text-[10px]",
  md: "h-11 w-11 text-xs",
  lg: "h-14 w-14 text-base",
  xl: "h-20 w-20 text-xl",
};

/**
 * One avatar renderer for balance rows, settlement cards, history and modals.
 * It matches the dashboard/profile pattern: use the selected image when present,
 * otherwise show colored initials. Swap this one component if Agent 1 exposes a
 * shared Avatar.
 */
export function SettlementAvatar({
  name,
  avatarUrl,
  color,
  size = "md",
  className,
}: SettlementAvatarProps) {
  const { src, presetId } = resolveAvatar(avatarUrl);
  const preset = getAvatarOption(presetId);
  return (
    <span
      className={cn(
        "flex shrink-0 items-center justify-center overflow-hidden rounded-full font-bold text-white shadow-sm ring-2 ring-white",
        SIZE_CLASSES[size],
        className,
      )}
      style={preset ? { background: preset.gradient } : { backgroundColor: color ?? colorFromString(name) }}
      aria-hidden="true"
    >
      {src ? (
        <Image
          src={src}
          alt=""
          width={80}
          height={80}
          unoptimized
          className="h-full w-full object-cover"
        />
      ) : (
        preset ? <span className="text-lg">{preset.emoji}</span> : getInitials(name)
      )}
    </span>
  );
}
