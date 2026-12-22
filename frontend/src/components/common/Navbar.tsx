"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, ChevronDown, LogOut, Settings, ShieldCheck, UserRound } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { ENDPOINTS, get } from "@/lib/api";
import { asArray } from "@/lib/normalize";
import { normalizeSettlement } from "@/components/settlement/settlementApi";
import { formatINR } from "@/components/settlement/utils";
import type { SettlementRecord } from "@/components/settlement/types";
import { BrandMark, NAV_ITEMS, isNavActive } from "./Sidebar";

export interface NavbarProps {
  /** Overrides the page title. Defaults to the active navigation label. */
  title?: string;
}

type OpenMenu = "notifications" | "profile" | null;

function initialsOf(name: string | undefined, email: string | undefined): string {
  const source = name?.trim() || email || "?";
  const parts = source.split(/\s+/).filter(Boolean);
  const first = parts[0]?.[0] ?? "?";
  const last = parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? "") : "";
  return (first + last).toUpperCase();
}

const PROFILE_LINKS = [
  { label: "Profile", href: "/profile", icon: UserRound },
  { label: "Settings", href: "/profile/settings", icon: Settings },
  { label: "Privacy & security", href: "/profile/privacy-security", icon: ShieldCheck },
] as const;

export default function Navbar({ title }: NavbarProps) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [openMenu, setOpenMenu] = useState<OpenMenu>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const [pending, setPending] = useState<SettlementRecord[]>([]);
  const [pendingLoaded, setPendingLoaded] = useState(false);
  const userId = user?.id ?? "";

  // Pending settlement requests are the app's notifications. Refetched on navigation and when the bell opens.
  const loadPending = useCallback(async () => {
    if (!userId) return;
    try {
      const rows = await get<unknown>(`${ENDPOINTS.settlementsHistory}?status=pending`);
      setPending(asArray(rows).map((row) => normalizeSettlement(row, userId)));
    } catch {
      /* keep the last known list */
    } finally {
      setPendingLoaded(true);
    }
  }, [userId]);

  useEffect(() => {
    void loadPending();
  }, [loadPending, pathname]);

  /** Requests waiting on this person to pay. */
  const needsAction = pending.filter((record) => record.direction === "paid").length;

  const heading = title ?? NAV_ITEMS.find((item) => isNavActive(pathname, item.href))?.label ?? "SplitX";
  const closeMenus = useCallback(() => setOpenMenu(null), []);

  // Close on outside click and Escape.
  useEffect(() => {
    if (!openMenu) return;
    function onMouseDown(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) closeMenus();
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") closeMenus();
    }
    document.addEventListener("mousedown", onMouseDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onMouseDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [openMenu, closeMenus]);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logout();
    } finally {
      setLoggingOut(false);
      closeMenus();
      router.replace("/login");
    }
  }

  const initials = initialsOf(user?.name, user?.email);

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/70 bg-white/90 px-4 backdrop-blur lg:px-8">
      <BrandMark className="lg:hidden" />
      <h1 className="hidden text-xl font-bold text-navy-900 lg:block">{heading}</h1>

      <div ref={containerRef} className="flex items-center gap-2">
        {/* Notifications */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              if (openMenu !== "notifications") void loadPending();
              setOpenMenu(openMenu === "notifications" ? null : "notifications");
            }}
            aria-label="Notifications"
            aria-haspopup="true"
            aria-expanded={openMenu === "notifications"}
            className="relative rounded-full p-2.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
          >
            <Bell className="h-5 w-5" aria-hidden="true" />
            {needsAction > 0 && (
              <span className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">
                {needsAction}
              </span>
            )}
          </button>
          {openMenu === "notifications" && (
            <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-slate-200/70 bg-white p-2 shadow-card">
              <p className="px-3 pb-2 pt-3 text-sm font-semibold text-navy-900">Notifications</p>
              {!pendingLoaded ? (
                <p className="px-3 pb-3 text-sm text-slate-500">Loading…</p>
              ) : pending.length === 0 ? (
                <p className="px-3 pb-3 text-sm text-slate-500">
                  You&apos;re all caught up. Payment requests will show up here.
                </p>
              ) : (
                <ul className="max-h-80 overflow-y-auto">
                  {pending.map((record) => (
                    <li key={record.id}>
                      <Link
                        href="/settlement"
                        onClick={closeMenus}
                        className="block rounded-xl px-3 py-2.5 hover:bg-slate-50"
                      >
                        <span className="block text-sm font-semibold text-navy-900">
                          {record.direction === "paid"
                            ? `${record.personName} is waiting for ${formatINR(record.amount, record.currency)}`
                            : `Waiting for ${record.personName} to pay ${formatINR(record.amount, record.currency)}`}
                        </span>
                        <span className="block text-xs text-slate-500">
                          {record.groupName} · {record.direction === "paid" ? "Needs your payment" : "Requested by you"}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* Profile dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setOpenMenu(openMenu === "profile" ? null : "profile")}
            aria-label="Open profile menu"
            aria-haspopup="menu"
            aria-expanded={openMenu === "profile"}
            className="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-slate-100"
          >
            {user?.avatarUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={user.avatarUrl} alt="" className="h-9 w-9 rounded-full object-cover" />
            ) : (
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-600 text-sm font-semibold text-white">
                {initials}
              </span>
            )}
            <ChevronDown
              className={`h-4 w-4 text-slate-400 transition-transform ${openMenu === "profile" ? "rotate-180" : ""}`}
              aria-hidden="true"
            />
          </button>

          {openMenu === "profile" && (
            <div
              role="menu"
              className="absolute right-0 mt-2 w-64 rounded-2xl border border-slate-200/70 bg-white p-2 shadow-card"
            >
              <div className="border-b border-slate-100 px-3 pb-3 pt-2">
                <p className="truncate text-sm font-semibold text-navy-900">{user?.name}</p>
                <p className="truncate text-sm text-slate-500">{user?.email}</p>
              </div>
              <div className="py-1">
                {PROFILE_LINKS.map(({ label, href, icon: Icon }) => (
                  <Link
                    key={href}
                    href={href}
                    role="menuitem"
                    onClick={closeMenus}
                    className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50 hover:text-navy-900"
                  >
                    <Icon className="h-4 w-4 text-slate-400" aria-hidden="true" />
                    {label}
                  </Link>
                ))}
              </div>
              <div className="border-t border-slate-100 pt-1">
                <button
                  type="button"
                  role="menuitem"
                  onClick={handleLogout}
                  disabled={loggingOut}
                  className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-rose-600 hover:bg-rose-50 disabled:opacity-60"
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  {loggingOut ? "Logging out…" : "Log out"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
