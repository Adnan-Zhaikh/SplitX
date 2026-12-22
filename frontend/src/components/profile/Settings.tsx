"use client";

import {
  AlertCircle,
  Bell,
  Cloud,
  CloudOff,
  Mail,
  Moon,
  Eye,
  HandCoins,
  SlidersHorizontal,
  type LucideIcon,
} from "lucide-react";
import { CURRENCIES } from "@/lib/format";
import Loader from "@/components/common/Loader";
import type {
  PreferencesSyncState,
  UserPreferences,
} from "./types";
import { cn } from "./utils";

interface SettingsProps {
  preferences: UserPreferences;
  syncState: PreferencesSyncState;
  onChange: (next: UserPreferences) => void | Promise<unknown>;
  className?: string;
}

interface SettingToggleProps {
  id: string;
  title: string;
  description: string;
  icon: LucideIcon;
  checked: boolean;
  onChange: (next: boolean) => void;
}

function SettingToggle({
  id,
  title,
  description,
  icon: Icon,
  checked,
  onChange,
}: SettingToggleProps) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-2xl border border-[var(--profile-border)] bg-[var(--profile-surface-soft)] p-4">
      <div className="flex min-w-0 items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--profile-surface)] text-emerald-600 shadow-sm">
          <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p
            id={`${id}-label`}
            className="text-sm font-semibold text-[var(--profile-text)]"
          >
            {title}
          </p>
          <p
            id={`${id}-description`}
            className="mt-0.5 text-xs leading-5 text-[var(--profile-muted)]"
          >
            {description}
          </p>
        </div>
      </div>

      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={`${id}-label`}
        aria-describedby={`${id}-description`}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--profile-surface)]",
          checked ? "bg-emerald-600" : "bg-slate-300",
        )}
      >
        <span
          className={cn(
            "inline-block h-5 w-5 transform rounded-full bg-[#fff] shadow-sm transition-transform",
            checked ? "translate-x-[22px]" : "translate-x-0.5",
          )}
          aria-hidden="true"
        />
      </button>
    </div>
  );
}

function SyncBadge({ syncState }: { syncState: PreferencesSyncState }) {
  if (syncState === "saving") {
    return (
      <span
        aria-live="polite"
        className="inline-flex items-center gap-1.5 rounded-full border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs font-semibold text-sky-700"
      >
        <Loader className="h-3.5 w-3.5" />
        Saving...
      </span>
    );
  }
  if (syncState === "synced") {
    return (
      <span
        aria-live="polite"
        className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700"
      >
        <Cloud className="h-3.5 w-3.5" aria-hidden="true" />
        Synced with your account
      </span>
    );
  }
  if (syncState === "error") {
    return (
      <span
        aria-live="polite"
        className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-700"
      >
        <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
        Couldn&apos;t sync with your account
      </span>
    );
  }
  return (
    <span
      aria-live="polite"
      className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-600"
    >
      <CloudOff className="h-3.5 w-3.5" aria-hidden="true" />
      Saved on this device
    </span>
  );
}

export function Settings({
  preferences,
  syncState,
  onChange,
  className,
}: SettingsProps) {
  const update = (
    key: "darkMode" | "emailNotifications" | "inAppNotifications" | "settlementReminders" | "profileVisible",
    value: boolean,
  ) => {
    void onChange({ ...preferences, [key]: value });
  };

  return (
    <div className={cn("space-y-6", className)}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600">
            <SlidersHorizontal className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-xl font-bold tracking-tight text-[var(--profile-text)] sm:text-2xl">
              Preferences &amp; Notifications
            </h2>
            <p className="mt-1 text-sm text-[var(--profile-muted)]">
              Choose how SplitX looks and keeps you updated.
            </p>
          </div>
        </div>
        <SyncBadge syncState={syncState} />
      </div>

      <section
        id="preferences"
        className="scroll-mt-24 rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6"
      >
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-600">
            <Moon className="h-[18px] w-[18px]" aria-hidden="true" />
          </span>
          <div>
            <h3 className="text-base font-bold text-[var(--profile-text)]">Preferences</h3>
            <p className="mt-0.5 text-sm text-[var(--profile-muted)]">
              Control how SplitX looks for you and which currency it uses.
            </p>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2">
          <SettingToggle
            id="setting-dark-mode"
            title="Dark Mode"
            description="Use a darker color theme with lower screen brightness."
            icon={Moon}
            checked={preferences.darkMode}
            onChange={(value) => update("darkMode", value)}
          />
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-[var(--profile-border)] bg-[var(--profile-surface-soft)] p-4">
            <div className="min-w-0">
              <label htmlFor="setting-currency" className="text-sm font-semibold text-[var(--profile-text)]">
                Preferred currency
              </label>
              <p className="mt-0.5 text-xs leading-5 text-[var(--profile-muted)]">
                Used for your dashboard and settlement totals.
              </p>
            </div>
            <select
              id="setting-currency"
              value={preferences.currency}
              onChange={(event) => void onChange({ ...preferences, currency: event.target.value })}
              className="h-10 max-w-[11rem] rounded-xl border border-[var(--profile-border)] bg-[var(--profile-surface)] px-2 text-sm text-[var(--profile-text)]"
            >
              {CURRENCIES.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.code}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      <section
        id="notifications"
        className="scroll-mt-24 rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6"
      >
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-600">
            <Bell className="h-[18px] w-[18px]" aria-hidden="true" />
          </span>
          <div>
            <h3 className="text-base font-bold text-[var(--profile-text)]">Notifications</h3>
            <p className="mt-0.5 text-sm text-[var(--profile-muted)]">
              Pick the updates you want about balances, requests and groups.
            </p>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2">
          <SettingToggle
            id="setting-email-notifications"
            title="Email notifications"
            description="Get payment requests, reminders and settlement updates by email."
            icon={Mail}
            checked={preferences.emailNotifications}
            onChange={(value) => update("emailNotifications", value)}
          />
          <SettingToggle
            id="setting-in-app-notifications"
            title="In-app notifications"
            description="Show alerts inside SplitX for new expenses and settlements."
            icon={Bell}
            checked={preferences.inAppNotifications}
            onChange={(value) => update("inAppNotifications", value)}
          />
          <SettingToggle
            id="setting-settlement-reminders"
            title="Settlement reminders"
            description="Get reminded about balances that haven't been settled."
            icon={HandCoins}
            checked={preferences.settlementReminders}
            onChange={(value) => update("settlementReminders", value)}
          />
          <SettingToggle
            id="setting-profile-visible"
            title="Visible to group members"
            description="Let people in your groups see your profile details."
            icon={Eye}
            checked={preferences.profileVisible}
            onChange={(value) => update("profileVisible", value)}
          />
        </div>
      </section>

      <p className="rounded-2xl border border-[var(--profile-border)] bg-[var(--profile-surface)] px-4 py-3.5 text-xs leading-5 text-[var(--profile-muted)]">
        Dark mode is saved on this device. Everything else is saved to your account,
        and a setting is only shown as changed once the server has accepted it.
      </p>
    </div>
  );
}
