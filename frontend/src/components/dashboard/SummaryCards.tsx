import { ArrowDownLeft, ArrowUpRight, Scale, Wallet, type LucideIcon } from "lucide-react";
import { formatCurrency, pluralize } from "./format";
import type { DashboardSummary } from "./types";

export interface SummaryCardsProps {
  summary: DashboardSummary;
}

interface CardSpec {
  key: string;
  label: string;
  value: string;
  note: string;
  icon: LucideIcon;
  card: string;
  tile: string;
  valueColor: string;
}

export default function SummaryCards({ summary }: SummaryCardsProps) {
  const { currency, netBalance } = summary;
  const balanceNote =
    netBalance > 0 ? "You are owed overall" : netBalance < 0 ? "You owe overall" : "You are all settled up";

  const cards: CardSpec[] = [
    {
      key: "total",
      label: "Total Expenses",
      value: formatCurrency(summary.totalExpenses, currency),
      note: `Across ${pluralize(summary.groupCount, "group")}`,
      icon: Wallet,
      card: "bg-pastel-sky",
      tile: "bg-navy-900 text-white",
      valueColor: "text-navy-900",
    },
    {
      key: "owe",
      label: "You Owe",
      value: formatCurrency(summary.totalOwes, currency),
      note: `To ${pluralize(summary.owesToCount, "friend")}`,
      icon: ArrowUpRight,
      card: "bg-[#f8f0e6]",
      tile: "bg-[#b4814f] text-white",
      valueColor: "text-[#7a4f27]",
    },
    {
      key: "owed",
      label: "You Are Owed",
      value: formatCurrency(summary.totalOwed, currency),
      note: `From ${pluralize(summary.owedByCount, "friend")}`,
      icon: ArrowDownLeft,
      card: "bg-pastel-mint",
      tile: "bg-brand-600 text-white",
      valueColor: "text-brand-700",
    },
    {
      key: "balance",
      label: "Your Balance",
      value: formatCurrency(netBalance, currency, { signed: true }),
      note: balanceNote,
      icon: Scale,
      card: "bg-pastel-lavender",
      tile: "bg-violet-600 text-white",
      valueColor: "text-violet-700",
    },
  ];

  return (
    <div>
    <section aria-label="Expense summary" className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map(({ key, label, value, note, icon: Icon, card, tile, valueColor }) => (
        <div key={key} className={`flex items-start gap-4 rounded-2xl p-5 ${card}`}>
          <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${tile}`}>
            <Icon className="h-6 w-6" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium text-slate-600">{label}</p>
            <p className={`mt-1 text-2xl font-bold ${valueColor}`}>{value}</p>
            <p className="mt-1 text-sm text-slate-500">{note}</p>
          </div>
        </div>
      ))}
    </section>
    {summary.otherCurrencies.length > 0 && (
      <p className="mt-3 text-sm text-slate-500">
        Totals above are in {currency}. You also have balances in{" "}
        {summary.otherCurrencies
          .map((entry) => `${entry.currency} (${formatCurrency(entry.netBalance, entry.currency, { signed: true })})`)
          .join(", ")}
        .
      </p>
    )}
    </div>
  );
}
