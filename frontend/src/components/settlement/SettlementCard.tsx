"use client";

import { ArrowRight, ArrowUpRight, type LucideIcon } from "lucide-react";
import { cn } from "./utils";

type SettlementCardTone = "request" | "payment";

interface SettlementCardProps {
  tone: SettlementCardTone;
  title: string;
  description: string;
  actionLabel: string;
  footnote: string;
  icon: LucideIcon;
  onOpen: () => void;
  disabled?: boolean;
  className?: string;
}

const TONE_STYLES: Record<
  SettlementCardTone,
  { card: string; icon: string; arrow: string; action: string }
> = {
  request: {
    card: "border-sky-100 bg-gradient-to-br from-[#F3F9FF] via-white to-[#F0FBF7] hover:border-sky-200",
    icon: "bg-sky-100 text-sky-600 ring-sky-200/70",
    arrow: "text-sky-600",
    action: "text-sky-700",
  },
  payment: {
    card: "border-emerald-100 bg-gradient-to-br from-[#F1FBF6] via-white to-[#F2F7FF] hover:border-emerald-200",
    icon: "bg-emerald-100 text-emerald-700 ring-emerald-200/70",
    arrow: "text-emerald-700",
    action: "text-emerald-700",
  },
};

export function SettlementCard({
  tone,
  title,
  description,
  actionLabel,
  footnote,
  icon: Icon,
  onOpen,
  disabled = false,
  className,
}: SettlementCardProps) {
  const styles = TONE_STYLES[tone];

  return (
    <button
      type="button"
      onClick={onOpen}
      disabled={disabled}
      className={cn(
        "group flex h-full w-full cursor-pointer flex-col rounded-[22px] border p-4 text-left transition-all duration-200 hover:-translate-y-0.5 hover:shadow-[0_18px_34px_-28px_rgba(15,35,75,0.55)] focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0 disabled:hover:shadow-none",
        styles.card,
        className,
      )}
    >
      <div className="flex w-full items-start justify-between gap-3">
        <span
          className={cn(
            "flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ring-1 transition-transform duration-200 group-hover:scale-105",
            styles.icon,
          )}
          aria-hidden="true"
        >
          <Icon size={20} strokeWidth={2.1} />
        </span>
        <span
          className={cn(
            "flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-slate-400 ring-1 ring-slate-200/80 transition-all duration-200 group-hover:bg-[#0F9F6E] group-hover:text-white group-hover:ring-[#0F9F6E]",
          )}
          aria-hidden="true"
        >
          <ArrowUpRight size={15} strokeWidth={2.2} />
        </span>
      </div>

      <h3 className="mt-4 text-base font-bold tracking-[-0.02em] text-[#0B1F4B]">{title}</h3>
      <p className="mt-1.5 text-xs leading-5 text-slate-500">{description}</p>

      <div className="mt-auto w-full pt-4">
        <span className="flex w-full items-center justify-between gap-2 rounded-xl bg-white/90 px-3 py-2.5 text-xs font-semibold text-slate-600 ring-1 ring-slate-200/80 transition group-hover:ring-emerald-200">
          <span className="min-w-0 truncate">{footnote}</span>
          <span className={cn("inline-flex shrink-0 items-center gap-1", styles.action)}>
            {actionLabel}
            <ArrowRight
              size={13}
              className="transition-transform duration-200 group-hover:translate-x-0.5"
              aria-hidden="true"
            />
          </span>
        </span>
      </div>
    </button>
  );
}
