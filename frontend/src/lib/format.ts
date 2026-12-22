const formatterCache = new Map<string, Intl.NumberFormat>();

function formatterFor(currency: string, fractionDigits: number | "auto"): Intl.NumberFormat {
  const key = `${currency}:${fractionDigits}`;
  let formatter = formatterCache.get(key);
  if (!formatter) {
    const options: Intl.NumberFormatOptions = { style: "currency", currency };
    if (fractionDigits !== "auto") {
      options.minimumFractionDigits = fractionDigits;
      options.maximumFractionDigits = fractionDigits;
    }
    try {
      formatter = new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", options);
    } catch {
      formatter = new Intl.NumberFormat("en-US", { style: "decimal", minimumFractionDigits: 2 });
    }
    formatterCache.set(key, formatter);
  }
  return formatter;
}

/** "₹1,200", "₹1,200.50", "-₹300" or, with `signed`, "+₹300". Whole amounts drop the decimals. */
export function formatMoney(amount: number, currency = "INR", options: { signed?: boolean } = {}): string {
  const safe = Number.isFinite(amount) ? amount : 0;
  const abs = Math.round(Math.abs(safe) * 100) / 100;
  const text = formatterFor(currency, Number.isInteger(abs) ? 0 : 2).format(abs);
  if (options.signed) {
    if (abs === 0) return text;
    return `${safe < 0 ? "-" : "+"}${text}`;
  }
  return safe < 0 && abs !== 0 ? `-${text}` : text;
}

export function pluralize(count: number, singular: string, plural = `${singular}s`): string {
  return `${count} ${count === 1 ? singular : plural}`;
}

/** Currencies the backend accepts (apps.accounts.models.UserSettings.Currency). */
export const CURRENCIES: readonly { code: string; label: string }[] = [
  { code: "INR", label: "Indian Rupee (INR)" },
  { code: "USD", label: "US Dollar (USD)" },
  { code: "EUR", label: "Euro (EUR)" },
  { code: "GBP", label: "British Pound (GBP)" },
  { code: "JPY", label: "Japanese Yen (JPY)" },
  { code: "CAD", label: "Canadian Dollar (CAD)" },
  { code: "AUD", label: "Australian Dollar (AUD)" },
  { code: "CHF", label: "Swiss Franc (CHF)" },
  { code: "CNY", label: "Chinese Yuan (CNY)" },
  { code: "BRL", label: "Brazilian Real (BRL)" },
  { code: "NGN", label: "Nigerian Naira (NGN)" },
  { code: "ZAR", label: "South African Rand (ZAR)" },
  { code: "KES", label: "Kenyan Shilling (KES)" },
  { code: "AED", label: "UAE Dirham (AED)" },
  { code: "SGD", label: "Singapore Dollar (SGD)" },
];
