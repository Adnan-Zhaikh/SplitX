"use client";

import { Info, ShieldCheck, Sparkles, Users, Wallet } from "lucide-react";
import { cn } from "./utils";

interface AboutSplitXProps {
  className?: string;
}

const FEATURES = [
  {
    icon: Users,
    title: "Groups made simple",
    description: "Track shared expenses with friends, flatmates and travel crews.",
  },
  {
    icon: Wallet,
    title: "Fair settlements",
    description: "See who owes what and settle up with a clear record of every payment.",
  },
  {
    icon: ShieldCheck,
    title: "You stay in control",
    description: "Review every balance before you confirm a request or payment.",
  },
];

export function AboutSplitX({ className }: AboutSplitXProps) {
  return (
    <section
      id="about"
      className={cn(
        "scroll-mt-24 rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600">
            <Info className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-bold tracking-tight text-[var(--profile-text)]">
              About SplitX
            </h2>
            <p className="mt-0.5 text-sm text-[var(--profile-muted)]">
              Shared expenses without the awkward maths.
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-600">
          <Sparkles className="h-3 w-3" aria-hidden="true" />
          v1.0.0
        </span>
      </div>

      <p className="mt-4 text-sm leading-6 text-[var(--profile-muted)]">
        SplitX helps friends, flatmates and travel crews record shared costs, split
        them fairly and settle balances without confusion.
      </p>

      <ul className="mt-4 space-y-3">
        {FEATURES.map((feature) => {
          const Icon = feature.icon;
          return (
            <li key={feature.title} className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--profile-surface-soft)] text-emerald-600">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <p className="text-sm font-semibold text-[var(--profile-text)]">
                  {feature.title}
                </p>
                <p className="mt-0.5 text-xs leading-5 text-[var(--profile-muted)]">
                  {feature.description}
                </p>
              </div>
            </li>
          );
        })}
      </ul>

      <p className="mt-5 border-t border-[var(--profile-border)] pt-4 text-xs leading-5 text-[var(--profile-subtle)]">
        Built for clear, fair splits. Your profile and preferences are stored through
        the SplitX API when it is available.
      </p>
    </section>
  );
}
