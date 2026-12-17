"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";

const PRIMARY =
  "inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 font-semibold text-white shadow-sm transition-colors hover:bg-brand-700 active:bg-brand-700";
const SECONDARY =
  "inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white font-semibold text-navy-900 transition-colors hover:bg-slate-50";

export interface AuthLinksProps {
  /** "nav" renders compact buttons for the header, "hero" renders large buttons. */
  variant?: "nav" | "hero" | "dark";
}

/**
 * Sign-in aware call-to-action links.
 * Signed-in visitors get a single "Open dashboard" link; everyone else gets
 * "Log in" and "Get started". While the session is restoring we show the
 * signed-out version so the layout never jumps.
 */
export default function AuthLinks({ variant = "hero" }: AuthLinksProps) {
  const { isAuthenticated, isLoading } = useAuth();
  const signedIn = !isLoading && isAuthenticated;

  const size = variant === "nav" ? "h-10 px-4 text-sm" : "h-12 px-6 text-base";

  if (signedIn) {
    return (
      <Link href="/dashboard" className={`${PRIMARY} ${size}`}>
        Open dashboard
        <ArrowRight className="h-4 w-4" aria-hidden="true" />
      </Link>
    );
  }

  if (variant === "dark") {
    return (
      <div className="flex flex-col gap-3 sm:flex-row">
        <Link
          href="/register"
          className={`${size} inline-flex items-center justify-center gap-2 rounded-xl bg-white font-semibold text-navy-900 transition-colors hover:bg-brand-50`}
        >
          Create free account
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
        <Link
          href="/login"
          className={`${size} inline-flex items-center justify-center rounded-xl border border-white/20 font-semibold text-white transition-colors hover:bg-white/10`}
        >
          Log in
        </Link>
      </div>
    );
  }

  if (variant === "nav") {
    return (
      <div className="flex items-center gap-2">
        <Link
          href="/login"
          className="inline-flex h-10 items-center rounded-xl px-4 text-sm font-semibold text-slate-600 transition-colors hover:bg-slate-100 hover:text-navy-900"
        >
          Log in
        </Link>
        <Link href="/register" className={`${PRIMARY} ${size}`}>
          Get started
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3 sm:flex-row">
      <Link href="/register" className={`${PRIMARY} ${size}`}>
        Get started free
        <ArrowRight className="h-4 w-4" aria-hidden="true" />
      </Link>
      <Link href="/login" className={`${SECONDARY} ${size}`}>
        Log in
      </Link>
    </div>
  );
}
