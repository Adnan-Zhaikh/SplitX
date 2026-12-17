"use client";

import {
  BellRing,
  History,
  Info,
  Send,
  UsersRound,
} from "lucide-react";
import Button from "@/components/common/Button";
import { SettlementAvatar } from "./SettlementAvatar";
import type { PersonBalance } from "./types";
import { cn, formatSignedINR } from "./utils";

interface BalanceListProps {
  balances: PersonBalance[];
  onRequestPayment: (person: PersonBalance) => void;
  onMakePayment: (person: PersonBalance) => void;
  onViewHistory: (person: PersonBalance) => void;
  isDemo?: boolean;
  className?: string;
}

function getStatusView(balance: number) {
  if (balance > 0) {
    return {
      label: "Owes you",
      textClassName: "text-emerald-700",
      dotClassName: "bg-emerald-500",
      amountClassName: "text-emerald-600",
    };
  }
  if (balance < 0) {
    return {
      label: "You owe",
      textClassName: "text-rose-600",
      dotClassName: "bg-rose-500",
      amountClassName: "text-rose-600",
    };
  }
  return {
    label: "Settled up",
    textClassName: "text-slate-500",
    dotClassName: "bg-slate-400",
    amountClassName: "text-slate-500",
  };
}

export function BalanceList({
  balances,
  onRequestPayment,
  onMakePayment,
  onViewHistory,
  isDemo = false,
  className,
}: BalanceListProps) {
  return (
    <section
      aria-labelledby="balance-summary-heading"
      className={cn(
        "rounded-[26px] border border-slate-200/80 bg-white p-5 shadow-[0_18px_40px_-32px_rgba(15,35,75,0.45)] sm:p-6",
        className,
      )}
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h2
              id="balance-summary-heading"
              className="text-xl font-bold tracking-[-0.02em] text-[#0B1F4A]"
            >
              Balance Summary
            </h2>
            <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-emerald-50 px-2 text-[11px] font-bold text-emerald-700 ring-1 ring-emerald-100">
              {balances.length}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-500">
            See who owes you and who you owe at a glance.
          </p>
        </div>
      </div>

      {balances.length === 0 ? (
        <div className="mt-5 flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 px-5 py-10 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <UsersRound size={22} aria-hidden="true" />
          </span>
          <p className="mt-3 text-sm font-semibold text-[#0B1F4A]">No balances to show</p>
          <p className="mt-1 max-w-xs text-xs leading-5 text-slate-500">
            When you split expenses with friends, their balances will appear here.
          </p>
        </div>
      ) : (
        <ul className="mt-4 divide-y divide-slate-100">
          {balances.map((person) => {
            const status = getStatusView(person.balance);
            const owesYou = person.balance > 0;
            const youOwe = person.balance < 0;

            return (
              <li
                key={person.id}
                className="flex flex-col gap-3 py-4 first:pt-2 last:pb-1 sm:flex-row sm:items-center sm:gap-4"
              >
                <div className="flex min-w-0 flex-1 items-center gap-3">
                  <SettlementAvatar
                    name={person.name}
                    avatarUrl={person.avatarUrl}
                    color={person.color}
                    size="md"
                  />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-bold text-[#0B1F4A]">{person.name}</p>
                    <p
                      className={cn(
                        "mt-1 inline-flex items-center gap-1.5 text-xs font-semibold",
                        status.textClassName,
                      )}
                    >
                      <span
                        className={cn("h-1.5 w-1.5 rounded-full", status.dotClassName)}
                        aria-hidden="true"
                      />
                      {status.label}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-3 pl-[56px] sm:justify-end sm:pl-0">
                  <p
                    className={cn(
                      "min-w-[84px] text-right text-[15px] font-bold tabular-nums",
                      status.amountClassName,
                    )}
                  >
                    {formatSignedINR(person.balance)}
                  </p>

                  {owesYou && (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => onRequestPayment(person)}
                      aria-label={`Request payment from ${person.name}`}
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <BellRing size={14} aria-hidden="true" />
                        Request
                      </span>
                    </Button>
                  )}

                  {youOwe && (
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      onClick={() => onMakePayment(person)}
                      aria-label={`Make payment to ${person.name}`}
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <Send size={14} aria-hidden="true" />
                        Pay
                      </span>
                    </Button>
                  )}

                  {!owesYou && !youOwe && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => onViewHistory(person)}
                      aria-label={`View ${person.name} settlement history`}
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <History size={14} aria-hidden="true" />
                        History
                      </span>
                    </Button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {isDemo && balances.length > 0 && (
        <p className="mt-4 flex items-start gap-2 rounded-2xl bg-[#F7F9FC] px-3.5 py-3 text-[11px] leading-5 text-slate-500">
          <Info size={14} className="mt-0.5 shrink-0 text-sky-600" aria-hidden="true" />
          Preview balances. Payments and requests are recorded on this page only when the backend
          is unavailable. No real money is moved.
        </p>
      )}
    </section>
  );
}
