import { api } from "@/lib/api";
import {
  createMockSettlementSnapshot,
  MOCK_OVERALL_BALANCE,
} from "./mockData";
import type {
  DataSource,
  MakePaymentInput,
  PaymentMethod,
  PersonBalance,
  RequestPaymentInput,
  SettlementDirection,
  SettlementRecord,
  SettlementSnapshot,
  SettlementStatus,
  Sourced,
} from "./types";
import {
  colorFromString,
  formatINR,
  isPaymentMethod,
  roundCurrency,
} from "./utils";

/**
 * Settlement API boundary.
 *
 * Every function tries the shared Axios client first. If the backend is not
 * reachable, or returns an unexpected shape, the function falls back to the
 * isolated mock data and reports source: "mock".
 *
 * Expected backend routes:
 *   GET  /settlements
 *   POST /settlements/request
 *   POST /settlements/pay
 *   POST /settlements/settle-all
 */

const READ_TIMEOUT_MS = 2500;
const WRITE_TIMEOUT_MS = 3000;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toNumber(value: unknown, fallback = 0): number {
  const parsed = typeof value === "string" ? Number(value) : value;
  return typeof parsed === "number" && Number.isFinite(parsed) ? parsed : fallback;
}

function toStringValue(value: unknown, fallback = ""): string {
  return typeof value === "string" && value.trim().length > 0 ? value.trim() : fallback;
}

/** Accepts both a plain payload and a `{ data: ... }` envelope. */
function unwrapPayload(payload: unknown): unknown {
  if (isRecord(payload) && "data" in payload) {
    return payload.data;
  }
  return payload;
}

function normalizeStatus(
  value: unknown,
  fallback: SettlementStatus,
): SettlementStatus {
  const raw = toStringValue(value).toLowerCase();
  if (raw.includes("complete") || raw.includes("success") || raw.includes("confirm")) {
    return "completed";
  }
  if (raw.includes("pending") || raw.includes("process") || raw.includes("await")) {
    return "pending";
  }
  if (raw.includes("preview") || raw.includes("mock") || raw.includes("local")) {
    return "preview";
  }
  return fallback;
}

function normalizeDirection(
  value: unknown,
  fallback: SettlementDirection,
): SettlementDirection {
  const raw = toStringValue(value).toLowerCase();
  if (raw.includes("request")) return "requested";
  if (raw.includes("receiv") || raw.includes("incoming") || raw.includes("credit")) {
    return "received";
  }
  if (raw.includes("paid") || raw.includes("sent") || raw.includes("debit")) {
    return "paid";
  }
  return fallback;
}

function createLocalId(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

function createReference(prefix: "PAY" | "REQ" | "REC"): string {
  const timePart = Date.now().toString(36).toUpperCase().slice(-5);
  const randomPart = Math.random().toString(36).slice(2, 6).toUpperCase().padEnd(4, "0");
  return `${prefix}-SX-${timePart}${randomPart}`;
}

function slugify(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "") || "person";
}

function normalizeBalance(raw: unknown, index: number): PersonBalance | null {
  if (!isRecord(raw)) return null;
  const name = toStringValue(raw.name ?? raw.personName);
  if (!name) return null;

  const email = toStringValue(raw.email) || null;
  const id = toStringValue(raw.id ?? raw.personId, `person_api_${index}_${slugify(name)}`);
  const avatarUrl =
    toStringValue(raw.avatarUrl ?? raw.avatar ?? raw.profileImage ?? raw.image) || null;

  return {
    id,
    name,
    email,
    avatarUrl,
    color: toStringValue(raw.color, colorFromString(email ?? name)),
    balance: roundCurrency(toNumber(raw.balance ?? raw.netBalance ?? raw.amount, 0)),
  };
}

function normalizeRecord(
  raw: unknown,
  fallbackDirection: SettlementDirection = "paid",
  fallbackStatus: SettlementStatus = "completed",
): SettlementRecord | null {
  if (!isRecord(raw)) return null;

  const person = isRecord(raw.person) ? raw.person : null;
  const personName = toStringValue(
    raw.personName ?? raw.name ?? person?.name ?? raw.friendName,
  );
  if (!personName) return null;

  const amount = roundCurrency(
    Math.abs(toNumber(raw.amount ?? raw.total, Number.NaN)),
  );
  if (!Number.isFinite(amount) || amount <= 0) return null;

  const direction = normalizeDirection(raw.direction ?? raw.type, fallbackDirection);
  const defaultStatus: SettlementStatus =
    fallbackStatus === "pending" || direction === "requested" ? "pending" : fallbackStatus;
  const status = normalizeStatus(raw.status, defaultStatus);

  const rawMethod = raw.method ?? raw.paymentMethod;
  const method: PaymentMethod | undefined = isPaymentMethod(rawMethod)
    ? rawMethod
    : undefined;

  const createdAt = toStringValue(
    raw.createdAt ?? raw.date ?? raw.timestamp,
    new Date().toISOString(),
  );

  return {
    id: toStringValue(raw.id ?? raw._id, createLocalId("set_api")),
    personId: toStringValue(
      raw.personId ?? raw.friendId ?? person?.id,
      `person_${slugify(personName)}`,
    ),
    personName,
    personAvatarUrl:
      toStringValue(raw.personAvatarUrl ?? raw.avatarUrl ?? person?.avatarUrl) || null,
    personColor: toStringValue(
      raw.personColor ?? raw.color ?? person?.color,
      colorFromString(personName),
    ),
    amount,
    direction,
    status,
    createdAt,
    reference: toStringValue(
      raw.reference ?? raw.transactionReference ?? raw.ref,
      createReference(direction === "requested" ? "REQ" : "PAY"),
    ),
    method,
    note: toStringValue(raw.note ?? raw.message ?? raw.memo) || undefined,
  };
}

function normalizeSnapshot(payload: unknown): SettlementSnapshot | null {
  if (!isRecord(payload)) return null;

  const rawBalances = Array.isArray(payload.balances)
    ? payload.balances
    : Array.isArray(payload.people)
      ? payload.people
      : null;
  if (!rawBalances) return null;

  const balances = rawBalances
    .map((balance, index) => normalizeBalance(balance, index))
    .filter((balance): balance is PersonBalance => balance !== null);

  const rawHistory = Array.isArray(payload.history)
    ? payload.history
    : Array.isArray(payload.settlements)
      ? payload.settlements
      : [];

  const history = rawHistory
    .map((record) => normalizeRecord(record, "paid", "completed"))
    .filter((record): record is SettlementRecord => record !== null)
    .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime());

  const computedNet = balances.reduce((sum, person) => sum + person.balance, 0);
  const summary = isRecord(payload.summary) ? payload.summary : null;
  const rawOverall = payload.overallBalance ?? payload.balance ?? summary?.balance;
  const overallBalance = roundCurrency(
    toNumber(rawOverall, computedNet),
  );

  return { overallBalance, balances, history };
}

function mockSource<T>(data: T): Sourced<T> {
  return { data, source: "mock" };
}

function apiSource<T>(data: T): Sourced<T> {
  return { data, source: "api" };
}

function buildPreviewRequestRecord(input: RequestPaymentInput): SettlementRecord {
  return {
    id: createLocalId("set_request"),
    personId: input.person.id,
    personName: input.person.name,
    personAvatarUrl: input.person.avatarUrl ?? null,
    personColor: input.person.color ?? colorFromString(input.person.name),
    amount: roundCurrency(input.amount),
    direction: "requested",
    status: "preview",
    createdAt: new Date().toISOString(),
    reference: createReference("REQ"),
    note: input.message?.trim() || undefined,
  };
}

function buildPreviewPaymentRecord(input: MakePaymentInput): SettlementRecord {
  return {
    id: createLocalId("set_payment"),
    personId: input.person.id,
    personName: input.person.name,
    personAvatarUrl: input.person.avatarUrl ?? null,
    personColor: input.person.color ?? colorFromString(input.person.name),
    amount: roundCurrency(input.amount),
    direction: "paid",
    status: "preview",
    createdAt: new Date().toISOString(),
    reference: createReference("PAY"),
    method: input.method,
    note: input.note?.trim() || undefined,
  };
}

function buildPreviewSettleAllRecords(people: PersonBalance[]): SettlementRecord[] {
  return people
    .filter((person) => person.balance !== 0)
    .map((person) => {
      const youReceive = person.balance > 0;
      return {
        id: createLocalId("set_all"),
        personId: person.id,
        personName: person.name,
        personAvatarUrl: person.avatarUrl ?? null,
        personColor: person.color ?? colorFromString(person.name),
        amount: roundCurrency(Math.abs(person.balance)),
        direction: youReceive ? "received" : "paid",
        status: "preview",
        createdAt: new Date().toISOString(),
        reference: createReference(youReceive ? "REC" : "PAY"),
        note: "Cleared with Settle All Balances in preview mode.",
      } satisfies SettlementRecord;
    });
}

/** Loads the settlement workspace. Falls back to cloned sample data on failure. */
export async function fetchSettlementSnapshot(): Promise<Sourced<SettlementSnapshot>> {
  try {
    const response = await api.get<unknown>("/settlements", { timeout: READ_TIMEOUT_MS });
    const snapshot = normalizeSnapshot(unwrapPayload(response));
    if (snapshot) return apiSource(snapshot);
  } catch {
    // The sample workspace is used below. The UI never reports this as a server save.
  }

  return mockSource(createMockSettlementSnapshot());
}

/** Creates a payment request. Falls back to a clearly marked preview record. */
export async function requestPayment(
  input: RequestPaymentInput,
): Promise<Sourced<SettlementRecord>> {
  const amount = roundCurrency(input.amount);

  try {
    const response = await api.post<unknown>(
      "/settlements/request",
      {
        personId: input.person.id,
        amount,
        message: input.message?.trim() || undefined,
      },
      { timeout: WRITE_TIMEOUT_MS },
    );
    const payload = unwrapPayload(response);
    const raw =
      isRecord(payload) && isRecord(payload.settlement) ? payload.settlement : payload;
    const record = normalizeRecord(raw, "requested", "pending");

    if (record) {
      return apiSource({
        ...record,
        direction: "requested",
        personId: record.personId || input.person.id,
        personName: record.personName || input.person.name,
      });
    }
  } catch {
    // Fall through to the local preview record.
  }

  return mockSource(buildPreviewRequestRecord(input));
}

/** Records a payment. Falls back to a preview-only record when offline. */
export async function makePayment(
  input: MakePaymentInput,
): Promise<Sourced<SettlementRecord>> {
  const amount = roundCurrency(input.amount);

  try {
    const response = await api.post<unknown>(
      "/settlements/pay",
      {
        personId: input.person.id,
        amount,
        method: input.method,
        note: input.note?.trim() || undefined,
      },
      { timeout: WRITE_TIMEOUT_MS },
    );
    const payload = unwrapPayload(response);
    const raw =
      isRecord(payload) && isRecord(payload.settlement) ? payload.settlement : payload;
    const record = normalizeRecord(raw, "paid", "completed");

    if (record) {
      return apiSource({
        ...record,
        direction: "paid",
        personId: record.personId || input.person.id,
        personName: record.personName || input.person.name,
      });
    }
  } catch {
    // Fall through to the local preview record.
  }

  return mockSource(buildPreviewPaymentRecord(input));
}

/** Settles every outstanding balance. Falls back to preview-only records. */
export async function settleAllBalances(
  people: PersonBalance[],
): Promise<Sourced<SettlementRecord[]>> {
  const outstanding = people.filter((person) => person.balance !== 0);

  if (outstanding.length === 0) {
    return mockSource([]);
  }

  try {
    const response = await api.post<unknown>(
      "/settlements/settle-all",
      {
        personIds: outstanding.map((person) => person.id),
        items: outstanding.map((person) => ({
          personId: person.id,
          amount: roundCurrency(Math.abs(person.balance)),
          direction: person.balance > 0 ? "received" : "paid",
        })),
      },
      { timeout: WRITE_TIMEOUT_MS },
    );
    const payload = unwrapPayload(response);
    const rawList = Array.isArray(payload)
      ? payload
      : isRecord(payload) && Array.isArray(payload.settlements)
        ? payload.settlements
        : isRecord(payload) && Array.isArray(payload.records)
          ? payload.records
          : null;

    if (rawList) {
      const records = rawList
        .map((record) => normalizeRecord(record, "paid", "completed"))
        .filter((record): record is SettlementRecord => record !== null);
      if (records.length > 0) return apiSource(records);
    }
  } catch {
    // Fall through to local preview records.
  }

  return mockSource(buildPreviewSettleAllRecords(outstanding));
}

/** Exposed for integration tests and callers that need the sample totals. */
export const SETTLEMENT_PREVIEW_BALANCE = MOCK_OVERALL_BALANCE;

export function describeAmount(amount: number): string {
  return formatINR(amount);
}

export type { DataSource };
