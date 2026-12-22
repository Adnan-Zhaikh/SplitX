/**
 * Helpers that turn loosely-typed backend JSON into the shapes the UI uses.
 * The backend sends numeric ids and 2-decimal money strings ("1100.00"); the UI
 * works with string ids and numbers, so every conversion happens here.
 */

export type Raw = Record<string, unknown>;

export function isRecord(value: unknown): value is Raw {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function asRecord(value: unknown): Raw {
  return isRecord(value) ? value : {};
}

export function asArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

/** Ids are strings everywhere in the UI. */
export function toId(value: unknown): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return "";
}

export function toNum(value: unknown, fallback = 0): number {
  const parsed = typeof value === "string" ? Number(value) : value;
  return typeof parsed === "number" && Number.isFinite(parsed) ? parsed : fallback;
}

export function toStr(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

export function toOptStr(value: unknown): string | undefined {
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

export function toBool(value: unknown, fallback = false): boolean {
  return typeof value === "boolean" ? value : fallback;
}

/** Rounds to cents, avoiding floating point drift such as 0.1 + 0.2. */
export function roundMoney(value: number): number {
  return Math.round((value + Number.EPSILON) * 100) / 100;
}

/** Money as the 2-decimal string the backend expects. */
export function moneyString(value: number): string {
  return roundMoney(value).toFixed(2);
}
