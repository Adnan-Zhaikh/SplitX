"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { HandCoins, LayoutDashboard, UserRound, type LucideIcon } from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
}

/** Single source of truth for primary navigation (used by Sidebar, BottomNav and Navbar). */
export const NAV_ITEMS: readonly NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Settlement", href: "/settlement", icon: HandCoins },
  { label: "Profile", href: "/profile", icon: UserRound },
];

export function isNavActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export interface BrandMarkProps {
  href?: string;
  className?: string;
}

/** Logo + wordmark. */
export function BrandMark({ href = "/dashboard", className = "" }: BrandMarkProps) {
  return (
    <Link href={href} className={`inline-flex items-center gap-2.5 ${className}`}>
      <Image src="/logo.svg" alt="" width={32} height={32} priority />
      <span className="text-xl font-bold tracking-tight text-navy-900">SplitX</span>
    </Link>
  );
}

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-slate-200/70 bg-white px-4 py-6 lg:flex">
      <BrandMark className="px-2" />
      <nav aria-label="Primary" className="mt-10 flex flex-col gap-1">
        {NAV_ITEMS.map(({ label, href, icon: Icon }) => {
          const active = isNavActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-colors ${
                active ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-50 hover:text-navy-900"
              }`}
            >
              <Icon className={`h-5 w-5 ${active ? "text-brand-600" : "text-slate-400"}`} aria-hidden="true" />
              {label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
