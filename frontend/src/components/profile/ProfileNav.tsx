"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  Info,
  ShieldCheck,
  SlidersHorizontal,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import { cn } from "./utils";

type SectionKey = "account" | "preferences" | "notifications" | "privacy" | "about";

interface NavItem {
  key: SectionKey;
  label: string;
  href: string;
  icon: LucideIcon;
}

const NAV_ITEMS: NavItem[] = [
  { key: "account", label: "Account Settings", href: "/profile", icon: UserRound },
  {
    key: "preferences",
    label: "Preferences",
    href: "/profile/settings",
    icon: SlidersHorizontal,
  },
  {
    key: "notifications",
    label: "Notifications",
    href: "/profile/settings#notifications",
    icon: Bell,
  },
  {
    key: "privacy",
    label: "Privacy & Security",
    href: "/profile/privacy-security",
    icon: ShieldCheck,
  },
  { key: "about", label: "About SplitX", href: "/profile#about", icon: Info },
];

function normalizePath(pathname: string | null): string {
  if (!pathname) return "/profile";
  return pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
}

function resolveActive(pathname: string | null, hash: string): SectionKey {
  const path = normalizePath(pathname);
  if (path === "/profile/settings") {
    return hash === "#notifications" ? "notifications" : "preferences";
  }
  if (path === "/profile/privacy-security") return "privacy";
  if (path === "/profile") {
    return hash === "#about" ? "about" : "account";
  }
  return "account";
}

interface ProfileNavProps {
  className?: string;
}

/**
 * Subsection navigation inside the Profile destination. It does not add any
 * primary sidebar items.
 */
export function ProfileNav({ className }: ProfileNavProps) {
  const pathname = usePathname();
  const [active, setActive] = useState<SectionKey>(() => resolveActive(pathname, ""));

  useEffect(() => {
    const sync = () => setActive(resolveActive(pathname, window.location.hash));
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, [pathname]);

  return (
    <nav
      aria-label="Profile sections"
      className={cn(
        "rounded-2xl border border-[var(--profile-border)] bg-[var(--profile-surface)] p-1.5 shadow-sm shadow-slate-900/[0.03]",
        className,
      )}
    >
      <ul className="flex items-center gap-1 overflow-x-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = active === item.key;
          return (
            <li key={item.key} className="shrink-0">
              <Link
                href={item.href}
                onClick={() => setActive(item.key)}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex items-center gap-2 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 sm:px-4",
                  isActive
                    ? "bg-emerald-600 text-white shadow-sm shadow-emerald-600/25"
                    : "text-[var(--profile-muted)] hover:bg-[var(--profile-surface-soft)] hover:text-[var(--profile-text)]",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="whitespace-nowrap">{item.label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
