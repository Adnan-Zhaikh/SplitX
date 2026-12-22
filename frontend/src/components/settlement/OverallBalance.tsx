import { Scale, ShieldCheck, TrendingUp } from "lucide-react";
import type { ReactNode } from "react";
import { cn, formatINR, formatSignedINR } from "./utils";

interface OverallBalanceProps {
  balance: number;
  currency?: string;
  /** Balances in other currencies, shown as a note (never added into the main number). */
  otherCurrencies?: Array<{ currency: string; netBalance: number }>;
  className?: string;
  children?: ReactNode;
}

function getBalanceCopy(balance: number, currency: string): string {
  if (balance > 0) return `You are owed ${formatINR(balance, currency)}.`;
  if (balance < 0) return `You owe ${formatINR(balance, currency)}.`;
  return "You're all settled up. Nothing is pending.";
}

export function OverallBalance({ balance, currency = "INR", otherCurrencies = [], className, children }: OverallBalanceProps) {
  const isPositive = balance > 0;
  const isNegative = balance < 0;

  return (
    <section
      aria-labelledby="overall-balance-heading"
      className={cn(
        "relative isolate flex flex-col overflow-hidden rounded-[30px] bg-gradient-to-br from-[#0A8A60] via-[#0F9F6E] to-[#20BA86] p-6 text-white shadow-[0_26px_55px_-28px_rgba(15,159,110,0.75)] sm:p-7 xl:p-8",
        className,
      )}
    >
      <div
        className="pointer-events-none absolute -right-16 -top-20 -z-10 h-64 w-64 rounded-full bg-white/10 blur-2xl"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute -bottom-24 left-16 -z-10 h-56 w-56 rounded-full bg-[#A7F3D0]/20 blur-3xl"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute right-24 top-10 -z-10 h-24 w-24 rounded-full border border-white/10"
        aria-hidden="true"
      />

      <div className="relative flex items-start justify-between gap-4">
        <div className="min-w-0">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.12em] text-white ring-1 ring-white/20 backdrop-blur-sm">
            <TrendingUp size={13} strokeWidth={2.4} aria-hidden="true" />
            Overall Balance
          </span>

          <p
            id="overall-balance-heading"
            className="mt-6 text-xs font-semibold uppercase tracking-[0.14em] text-white/70"
          >
            Your Balance
          </p>
          <p className="mt-2 text-[38px] font-bold leading-none tracking-[-0.04em] sm:text-[46px] xl:text-[50px]">
            {formatSignedINR(balance, currency)}
          </p>
          <p className="mt-3 text-sm font-medium leading-6 text-white/85 sm:text-[15px]">
            {getBalanceCopy(balance, currency)}
          </p>
        </div>

        <div className="relative shrink-0">
          <span
            className="flex h-16 w-16 items-center justify-center rounded-[22px] bg-white/15 text-white ring-1 ring-white/25 backdrop-blur-sm sm:h-20 sm:w-20 sm:rounded-[26px]"
            aria-hidden="true"
          >
            <Scale size={34} strokeWidth={1.9} className="sm:h-10 sm:w-10" />
          </span>
          <span
            className={cn(
              "absolute -bottom-2 -right-2 flex h-7 w-7 items-center justify-center rounded-full border-2 border-[#0F9F6E] text-[11px] font-black",
              isNegative
                ? "bg-rose-100 text-rose-600"
                : isPositive
                  ? "bg-white text-emerald-700"
                  : "bg-slate-100 text-slate-600",
            )}
            aria-hidden="true"
          >
            {isNegative ? "−" : isPositive ? "+" : "="}
          </span>
        </div>
      </div>

      {children}

      <div className="relative mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-white/15 pt-4 text-xs font-medium text-white/70">
        <span className="inline-flex items-center gap-1.5">
          <ShieldCheck size={14} aria-hidden="true" />
          SplitX records payments. It doesn&apos;t move money.
        </span>
        <span className="hidden h-1 w-1 rounded-full bg-white/40 sm:block" aria-hidden="true" />
        <span>
          {otherCurrencies.length > 0
            ? `${currency} groups. Also: ${otherCurrencies.map((entry) => `${entry.currency} ${formatSignedINR(entry.netBalance, entry.currency)}`).join(", ")}`
            : "Across all your groups"}
        </span>
      </div>
    </section>
  );
}
