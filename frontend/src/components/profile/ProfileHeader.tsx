"use client";

import { Camera, Mail, Pencil, Phone, Sparkles } from "lucide-react";
import Button from "@/components/common/Button";
import { UserAvatar } from "./UserAvatar";
import type { UserProfile } from "./types";
import { cn } from "./utils";

interface ProfileHeaderProps {
  profile: UserProfile;
  isPreview?: boolean;
  onEdit: () => void;
  onChooseAvatar?: () => void;
  className?: string;
}

export function ProfileHeader({
  profile,
  isPreview = false,
  onEdit,
  onChooseAvatar,
  className,
}: ProfileHeaderProps) {
  return (
    <section
      className={cn(
        "overflow-hidden rounded-[30px] border border-[var(--profile-border)] bg-[var(--profile-surface)] shadow-[0_18px_50px_-24px_rgba(15,23,42,0.22)]",
        className,
      )}
    >
      <div className="relative h-28 overflow-hidden bg-gradient-to-r from-[#087A55] via-[#0F9F6E] to-[#2BC48A] sm:h-32">
        <div
          className="pointer-events-none absolute -right-10 -top-16 h-56 w-56 rounded-full border-[28px] border-white/10"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute right-28 top-8 h-24 w-24 rounded-full bg-white/10 blur-sm"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-20 left-1/3 h-44 w-44 rounded-full border-[22px] border-white/[0.07]"
          aria-hidden="true"
        />
        {isPreview && (
          <span className="absolute right-4 top-4 inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-white/15 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.12em] text-white backdrop-blur-sm">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Preview data
          </span>
        )}
      </div>

      <div className="relative px-5 pb-6 sm:px-7 sm:pb-7">
        <div className="-mt-12 flex flex-col gap-5 sm:-mt-14 sm:flex-row sm:items-end sm:justify-between">
          <div className="flex min-w-0 flex-col gap-4 sm:flex-row sm:items-end sm:gap-6">
            <div className="relative w-fit shrink-0 rounded-full bg-[var(--profile-surface)] p-1.5 shadow-lg shadow-slate-900/10">
              <UserAvatar
                avatar={profile.avatar}
                name={profile.fullName}
                size="2xl"
                className="ring-1 ring-black/5"
              />
              {onChooseAvatar && (
                <button
                  type="button"
                  onClick={onChooseAvatar}
                  aria-label="Choose avatar"
                  title="Choose avatar"
                  className="absolute bottom-1.5 right-1.5 flex h-9 w-9 items-center justify-center rounded-full bg-emerald-600 text-white shadow-md ring-2 ring-[var(--profile-surface)] transition hover:bg-emerald-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2"
                >
                  <Camera className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>

            <div className="min-w-0 pb-1">
              <h1 className="truncate text-2xl font-bold tracking-tight text-[var(--profile-text)] sm:text-[28px]">
                {profile.fullName}
              </h1>
              <p className="mt-1.5 flex items-center gap-1.5 text-sm text-[var(--profile-muted)]">
                <Mail className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{profile.email || "No email added"}</span>
              </p>
              {profile.phone && (
                <p className="mt-1 flex items-center gap-1.5 text-sm text-[var(--profile-muted)]">
                  <Phone className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="truncate">{profile.phone}</span>
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 sm:justify-end">
            <Button type="button" variant="primary" size="md" onClick={onEdit}>
              <Pencil className="h-4 w-4" aria-hidden="true" />
              Edit Profile
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}
