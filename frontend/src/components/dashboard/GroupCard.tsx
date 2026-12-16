import { ChevronRight, Receipt, Users } from "lucide-react";
import { formatCurrency, pluralize } from "./format";
import { getGroupMeta } from "./groupMeta";
import type { DashboardGroup } from "./types";

export interface GroupCardProps {
  item: DashboardGroup;
  onSelect: (item: DashboardGroup) => void;
}

export default function GroupCard({ item, onSelect }: GroupCardProps) {
  const { group, type, expenseCount, balance } = item;
  const meta = getGroupMeta(type);
  const Icon = meta.icon;
  const currency = group.currency ?? "INR";

  const balanceText =
    balance < 0
      ? `You owe ${formatCurrency(balance, currency).replace("-", "")}`
      : balance > 0
        ? `You are owed ${formatCurrency(balance, currency)}`
        : "All settled up";
  const balanceStyle =
    balance < 0 ? "bg-rose-50 text-rose-700" : balance > 0 ? "bg-brand-50 text-brand-700" : "bg-slate-100 text-slate-600";
  const dotStyle = balance < 0 ? "bg-rose-500" : balance > 0 ? "bg-brand-500" : "bg-slate-400";

  return (
    <button
      type="button"
      onClick={() => onSelect(item)}
      aria-label={`Open ${group.name}. ${balanceText}`}
      className="group flex w-full flex-col gap-4 rounded-2xl border border-slate-100 bg-white p-5 text-left shadow-card transition-colors hover:border-slate-200"
    >
      <div className="flex items-center gap-4">
        <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${meta.tint}`}>
          <Icon className="h-6 w-6" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-base font-semibold text-navy-900">{group.name}</p>
          <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <Users className="h-4 w-4" aria-hidden="true" />
              {pluralize(group.members.length, "member")}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Receipt className="h-4 w-4" aria-hidden="true" />
              {pluralize(expenseCount, "expense")}
            </span>
          </div>
        </div>
        <ChevronRight className="h-5 w-5 shrink-0 text-slate-300 group-hover:text-slate-500" aria-hidden="true" />
      </div>
      <span className={`inline-flex w-fit items-center gap-2 rounded-full px-3 py-1 text-sm font-semibold ${balanceStyle}`}>
        <span className={`h-2 w-2 rounded-full ${dotStyle}`} aria-hidden="true" />
        {balanceText}
      </span>
    </button>
  );
}
