import type {
  PaymentMethod,
  PaymentMethodOption,
  SettlementDirection,
  SettlementStatus,
} from "./types";

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

const INR_ZERO_DECIMALS = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

const INR_TWO_DECIMALS = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatINR(amount: number): string {
  const safeAmount = Number.isFinite(amount) ? Math.abs(amount) : 0;
  const rounded = Math.round(safeAmount * 100) / 100;
  const formatter = Number.isInteger(rounded) ? INR_ZERO_DECIMALS : INR_TWO_DECIMALS;
  return formatter.format(rounded).replace(/^₹\s?/, "₹");
}

export function formatSignedINR(amount: number): string {
  const safeAmount = Number.isFinite(amount) ? amount : 0;
  const rounded = Math.round(safeAmount * 100) / 100;
  if (rounded > 0) return `+${formatINR(rounded)}`;
  if (rounded < 0) return `-${formatINR(rounded)}`;
  return formatINR(0);
}

export function roundCurrency(amount: number): number {
  return Math.round(amount * 100) / 100;
}

export function getInitials(name: string): string {
  const parts = name
    .trim()
    .split(/\s+/)
    .filter(Boolean);

  if (parts.length === 0) return "SX";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

const AVATAR_COLORS = [
  "#0F9F6E",
  "#3B82F6",
  "#8B5CF6",
  "#F59E0B",
  "#EC4899",
  "#14B8A6",
  "#EF4444",
  "#6366F1",
];

export function colorFromString(value: string): string {
  let hash = 0;
  for (let index = 0; index < value.length; index += 1) {
    hash = (hash * 31 + value.charCodeAt(index)) >>> 0;
  }
  return AVATAR_COLORS[hash % AVATAR_COLORS.length];
}

export const PAYMENT_METHOD_OPTIONS: PaymentMethodOption[] = [
  {
    value: "upi",
    label: "UPI",
    description: "Google Pay, PhonePe, Paytm or any UPI app",
  },
  {
    value: "card",
    label: "Debit / Credit Card",
    description: "Visa, Mastercard, RuPay or Amex",
  },
  {
    value: "netbanking",
    label: "Net Banking",
    description: "Pay from your bank account",
  },
  {
    value: "wallet",
    label: "Wallet",
    description: "Paytm, Amazon Pay or another wallet",
  },
];

export const PAYMENT_METHOD_LABELS: Record<PaymentMethod, string> = {
  upi: "UPI",
  card: "Debit / Credit Card",
  netbanking: "Net Banking",
  wallet: "Wallet",
};

export function isPaymentMethod(value: unknown): value is PaymentMethod {
  return value === "upi" || value === "card" || value === "netbanking" || value === "wallet";
}

export const SETTLEMENT_STATUS_META: Record<
  SettlementStatus,
  { label: string; className: string; dotClassName: string }
> = {
  completed: {
    label: "Completed",
    className: "bg-emerald-50 text-emerald-700 ring-emerald-100",
    dotClassName: "bg-emerald-500",
  },
  pending: {
    label: "Pending",
    className: "bg-amber-50 text-amber-700 ring-amber-100",
    dotClassName: "bg-amber-500",
  },
  preview: {
    label: "Preview only",
    className: "bg-sky-50 text-sky-700 ring-sky-100",
    dotClassName: "bg-sky-500",
  },
};

export const DIRECTION_META: Record<SettlementDirection, { label: string; shortLabel: string }> = {
  paid: { label: "Payment sent", shortLabel: "You paid" },
  received: { label: "Payment received", shortLabel: "You received" },
  requested: { label: "Payment request", shortLabel: "Requested" },
};

export function formatHistoryAmount(record: {
  direction: SettlementDirection;
  amount: number;
}): string {
  if (record.direction === "received") return `+${formatINR(record.amount)}`;
  if (record.direction === "paid") return `-${formatINR(record.amount)}`;
  return formatINR(record.amount);
}

export function getHistoryAmountClass(direction: SettlementDirection): string {
  if (direction === "received") return "text-emerald-600";
  if (direction === "paid") return "text-rose-600";
  return "text-[#0B1F4B]";
}

const DATE_FORMATTER = new Intl.DateTimeFormat("en-IN", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Kolkata",
});

const TIME_FORMATTER = new Intl.DateTimeFormat("en-IN", {
  hour: "numeric",
  minute: "2-digit",
  hour12: true,
  timeZone: "Asia/Kolkata",
});

export function formatRecordDate(isoDate: string): { date: string; time: string } {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) {
    return { date: isoDate || "Unknown date", time: "" };
  }
  return {
    date: DATE_FORMATTER.format(parsed),
    time: TIME_FORMATTER.format(parsed),
  };
}

export const SELECT_CLASSES =
  "h-11 w-full cursor-pointer rounded-xl border border-slate-200 bg-white px-3.5 text-sm font-medium text-[#0B1F4B] outline-none transition focus:border-emerald-400 focus:ring-4 focus:ring-emerald-100 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400";

export const TEXTAREA_CLASSES =
  "w-full resize-none rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-sm text-[#0B1F4B] outline-none transition placeholder:text-slate-400 focus:border-emerald-400 focus:ring-4 focus:ring-emerald-100 disabled:cursor-not-allowed disabled:bg-slate-50";
