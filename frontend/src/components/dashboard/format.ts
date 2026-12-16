export function formatCurrency(amount: number, currency = "INR", options: { signed?: boolean } = {}): string {
  const abs = Math.abs(amount);
  const text = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: Number.isInteger(abs) ? 0 : 2,
  }).format(abs);
  if (options.signed) return `${amount < 0 ? "-" : "+"}${text}`;
  return amount < 0 ? `-${text}` : text;
}

export function pluralize(count: number, singular: string, plural = `${singular}s`): string {
  return `${count} ${count === 1 ? singular : plural}`;
}

/** "Today, 8:30 PM", "Yesterday, 7:15 PM", or "12 Dec, 11:00 AM". */
export function formatWhen(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  const time = date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", hour12: true });
  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diffDays = Math.round((startOfDay(now) - startOfDay(date)) / 86_400_000);
  if (diffDays === 0) return `Today, ${time}`;
  if (diffDays === 1) return `Yesterday, ${time}`;
  return `${date.toLocaleDateString("en-GB", { day: "numeric", month: "short" })}, ${time}`;
}
