"use client";

import { useState } from "react";
import { Car, Clapperboard, Receipt, ShoppingCart, Utensils, Zap, type LucideIcon } from "lucide-react";
import Modal from "@/components/common/Modal";
import { formatCurrency, formatWhen } from "./format";
import type { RecentTransaction } from "./types";

export interface RecentTransactionsProps {
  transactions: RecentTransaction[];
  /** How many rows to show before "View all". Default 3. */
  limit?: number;
}

const CATEGORY_ICONS: Record<string, { icon: LucideIcon; tint: string }> = {
  food: { icon: Utensils, tint: "bg-pastel-peach text-orange-600" },
  entertainment: { icon: Clapperboard, tint: "bg-pastel-lavender text-violet-600" },
  groceries: { icon: ShoppingCart, tint: "bg-pastel-mint text-brand-700" },
  utilities: { icon: Zap, tint: "bg-pastel-sky text-navy-700" },
  transport: { icon: Car, tint: "bg-slate-100 text-slate-600" },
};
const FALLBACK = { icon: Receipt, tint: "bg-slate-100 text-slate-600" };

function Row({ item }: { item: RecentTransaction }) {
  const { expense, paidByName, groupName } = item;
  const { icon: Icon, tint } = CATEGORY_ICONS[expense.category ?? ""] ?? FALLBACK;
  return (
    <li className="flex items-center gap-4 py-4">
      <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${tint}`}>
        <Icon className="h-5 w-5" aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-navy-900">{expense.title}</p>
        <p className="mt-0.5 truncate text-sm text-slate-500">
          Paid by {paidByName} in {groupName}
        </p>
      </div>
      <div className="text-right">
        <p className="text-sm font-bold text-navy-900">{formatCurrency(expense.amount, expense.currency)}</p>
        <p className="mt-0.5 text-xs text-slate-500">{formatWhen(expense.date)}</p>
      </div>
    </li>
  );
}

export default function RecentTransactions({ transactions, limit = 3 }: RecentTransactionsProps) {
  const [viewAllOpen, setViewAllOpen] = useState(false);

  return (
    <section aria-labelledby="recent-transactions-heading">
      <div className="mb-2 flex items-center justify-between">
        <h3 id="recent-transactions-heading" className="text-lg font-bold text-navy-900">
          Recent transactions
        </h3>
        {transactions.length > 0 && (
          <button
            type="button"
            onClick={() => setViewAllOpen(true)}
            className="rounded-lg px-2 py-1 text-sm font-semibold text-brand-700 hover:bg-brand-50"
          >
            View all
          </button>
        )}
      </div>

      {transactions.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-200 px-6 py-10 text-center text-sm text-slate-500">
          No expenses yet. Added expenses will appear here.
        </p>
      ) : (
        <ul className="divide-y divide-slate-100 rounded-2xl border border-slate-100 bg-white px-5 shadow-card">
          {transactions.slice(0, limit).map((item) => (
            <Row key={item.expense.id} item={item} />
          ))}
        </ul>
      )}

      <Modal
        open={viewAllOpen}
        onClose={() => setViewAllOpen(false)}
        title="All transactions"
        description={`${transactions.length} recent expenses across your groups.`}
      >
        <ul className="divide-y divide-slate-100">
          {transactions.map((item) => (
            <Row key={item.expense.id} item={item} />
          ))}
        </ul>
      </Modal>
    </section>
  );
}
