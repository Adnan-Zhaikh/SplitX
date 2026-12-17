"use client";

import {
  CalendarDays,
  Mail,
  Pencil,
  Phone,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import Button from "@/components/common/Button";
import type { UserProfile } from "./types";
import { cn, formatMemberSince, formatPhoneDisplay } from "./utils";

interface AccountDetailsProps {
  profile: UserProfile;
  onEdit: () => void;
  className?: string;
}

interface DetailRow {
  label: string;
  value: string;
  icon: LucideIcon;
  muted?: boolean;
}

export function AccountDetails({ profile, onEdit, className }: AccountDetailsProps) {
  const rows: DetailRow[] = [
    { label: "Full name", value: profile.fullName, icon: UserRound },
    { label: "Email address", value: profile.email || "Not added", icon: Mail, muted: !profile.email },
    {
      label: "Phone number",
      value: formatPhoneDisplay(profile.phone),
      icon: Phone,
      muted: !profile.phone,
    },
    {
      label: "Member since",
      value: formatMemberSince(profile.createdAt),
      icon: CalendarDays,
    },
  ];

  return (
    <section
      className={cn(
        "rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6",
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600">
            <UserRound className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-bold tracking-tight text-[var(--profile-text)]">
              Account Details
            </h2>
            <p className="mt-0.5 text-sm text-[var(--profile-muted)]">
              Your personal information and contact details.
            </p>
          </div>
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={onEdit}>
          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          Edit profile
        </Button>
      </div>

      <dl className="mt-5 divide-y divide-[var(--profile-border)]">
        {rows.map((row) => {
          const Icon = row.icon;
          return (
            <div key={row.label} className="flex items-start gap-3 py-3.5 first:pt-0 last:pb-0">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--profile-surface-soft)] text-[var(--profile-muted)]">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <dt className="text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--profile-subtle)]">
                  {row.label}
                </dt>
                <dd
                  className={cn(
                    "mt-0.5 break-words text-sm font-semibold",
                    row.muted ? "text-[var(--profile-subtle)]" : "text-[var(--profile-text)]",
                  )}
                >
                  {row.value}
                </dd>
              </div>
            </div>
          );
        })}
      </dl>

      <p className="mt-5 rounded-xl bg-[var(--profile-surface-soft)] px-3.5 py-3 text-xs leading-5 text-[var(--profile-muted)]">
        Use Edit profile to update your name, email address or phone number. Changes
        are saved to your account when the backend confirms them.
      </p>
    </section>
  );
}
