import { ArrowDownLeft } from "lucide-react";
import { cn, formatINR } from "./utils";

interface OwedAmountProps {
  amount: number;
  count: number;
  currency?: string;
  className?: string;
}

export function OwedAmount({ amount, count, currency = "INR", className }: OwedAmountProps) {
  const hasAmount = amount > 0;

  return (
    <article
      aria-label={`You are owed ${formatINR(amount, currency)}`}
      className={cn(
        "relative flex items-center justify-between gap-4 overflow-hidden rounded-[26px] border border-emerald-100 bg-gradient-to-br from-white via-white to-emerald-50/80 p-5 shadow-[0_18px_40px_-32px_rgba(15,35,75,0.45)]",
        className,
      )}
    >
      <div
        className="pointer-events-none absolute -right-8 -top-10 h-24 w-24 rounded-full bg-emerald-100/50 blur-2xl"
        aria-hidden="true"
      />
      <div className="relative min-w-0">
        <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-emerald-700">
          You Are Owed
        </p>
        <p className="mt-2 text-[26px] font-bold leading-none tracking-[-0.03em] text-[#0B1F4B]">
          {formatINR(amount, currency)}
        </p>
        <p className="mt-2 text-xs font-medium text-slate-500">
          {hasAmount
            ? `From ${count} ${count === 1 ? "person" : "people"}`
            : "Nobody owes you right now"}
        </p>
      </div>
      <span
        className={cn(
          "relative flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-white ring-1 ring-emerald-200/70",
          hasAmount
            ? "bg-gradient-to-br from-emerald-500 to-emerald-600 shadow-[0_12px_24px_-14px_rgba(15,159,110,0.9)]"
            : "bg-slate-300",
        )}
        aria-hidden="true"
      >
        <ArrowDownLeft size={22} strokeWidth={2.2} />
      </span>
    </article>
  );
}
