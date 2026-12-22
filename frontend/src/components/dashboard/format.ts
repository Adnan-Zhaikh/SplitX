import { formatMoney, pluralize } from "@/lib/format";

export { pluralize };

/** Kept as the dashboard's name for the shared money formatter. */
export const formatCurrency = formatMoney;

/** "Today, 8:30 PM", "Yesterday, 7:15 PM", or "12 Dec, 11:00 AM". Accepts an ISO date or datetime. */
export function formatWhen(iso: string, now: Date = new Date()): string {
  // A bare date (YYYY-MM-DD) has no time of day; parse it as local so it doesn't shift a day.
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(iso);
  const date = dateOnly ? new Date(`${iso}T00:00:00`) : new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diffDays = Math.round((startOfDay(now) - startOfDay(date)) / 86_400_000);
  const time = dateOnly ? "" : `, ${date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", hour12: true })}`;
  if (diffDays === 0) return `Today${time}`;
  if (diffDays === 1) return `Yesterday${time}`;
  return `${date.toLocaleDateString("en-GB", { day: "numeric", month: "short" })}${time}`;
}
