import { api } from "@/lib/api";
import {
  createMockSettlementSnapshot,
  MOCK_OVERALL_BALANCE,
} from "./mockData";
import {
  fetchSettlementBalances,
  fetchSettlementHistory,
  fetchSettlementSuggestions,
  recordSettlement,
} from "@/lib/dashboard";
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
 * Expected backend routes (Task 4):
 *   GET  /api/settlements/summary/
 *   GET  /api/settlements/balances/
 *   GET  /api/settlements/suggestions/
 *   POST /api/settlements/record/
 *   GET  /api/settlements/history/
 *   GET  /api/settlements/{id}/
 *   POST /api/settlements/{id}/complete/
 *   POST /api/settlements/{id}/cancel/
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
  const name = toStringValue(raw.name ?? raw.personName ?? raw.user?.name);
  if (!name) return null;

  const email = toStringValue(raw.email ?? raw.user?.email) || null;
  const id = toStringValue(raw.id ?? raw.user_id ?? raw.user?.id ?? raw.userId, `person_api_${index}_${slugify(name)}`);
  const avatarUrl =
    toStringValue(raw.avatar_url ?? raw.avatarUrl ?? raw.user?.avatarUrl) || null;

  return {
    id,
    name,
    email,
    avatarUrl,
    color: toStringValue(raw.color, colorFromString(email ?? name)),
    balance: roundCurrency(toNumber(raw.balance ?? raw.amount, 0)),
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
    raw.personName ?? raw.name ?? person?.name ?? raw.friendName ?? raw.to_user?.name ?? raw.from_user?.name,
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

  const rawMethod = raw.method ?? raw.payment_method ?? raw.paymentMethod;
  const method: PaymentMethod | undefined = isPaymentMethod(rawMethod)
    ? rawMethod
    : undefined;

  const createdAt = toStringValue(
    raw.created_at ?? raw.createdAt ?? raw.date ?? raw.timestamp,
    new Date().toISOString(),
  );

  return {
    id: toStringValue(raw.id ?? raw._id, createLocalId("set_api")),
    personId: toStringValue(
      raw.personId ?? raw.friendId ?? person?.id ?? raw.to_user_id ?? raw.from_user_id,
      `person_${slugify(personName)}`,
    ),
    personName,
    personAvatarUrl:
      toStringValue(raw.personAvatarUrl ?? raw.avatarUrl ?? person?.avatarUrl ?? raw.to_user?.avatarUrl ?? raw.from_user?.avatarUrl) || null,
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

  // The backend /api/settlements/balances/ returns either {groups: [...]} or {group, balances, suggestions, ...}
  let rawBalances: unknown[] = [];
  let overallBalance = 0;

  if (isRecord(payload) && Array.isArray(payload.groups)) {
    // All groups format: {groups: [...]}
    for (const group of payload.groups) {
      if (isRecord(group) && Array.isArray(group.balances)) {
        for (const bal of group.balances) {
          rawBalances.push({ ...bal, groupId: group.group ?? group.groupId });
        }
      }
    }
    // Compute overall from all balances
    overallBalance = 0;
    for (const bal of rawBalances) {
      overallBalance += toNumber(bal.balance, 0);
    }
  } else if (isRecord(payload) && Array.isArray(payload.balances)) {
    // Single group format: {group, balances, suggestions, ...}
    rawBalances = payload.balances;
    overallBalance = toNumber(payload.my_balance ?? payload.myBalance, 0);
  } else if (isRecord(payload) && isRecord(payload.summary)) {
    // Summary format
    rawBalances = [];
    overallBalance = toNumber(payload.summary.net_balance ?? payload.summary.netBalance, 0);
  } else {
    return null;
  }

  const balances = rawBalances
    .map((balance, index) => normalizeBalance(balance, index))
    .filter((balance): balance is PersonBalance => balance !== null);

  // History is fetched separately
  const history: SettlementRecord[] = [];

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
    // Fetch balances (single group) - can be extended to support multiple groups
    const balancesData = await fetchSettlementBalances({});
    const snapshot = normalizeSnapshot(balancesData);
    if (snapshot) {
      // Also fetch history for the snapshot
      try {
        const historyData = await fetchSettlementHistory({});
        if (Array.isArray(historyData)) {
          const historyRecords = historyData
            .map((record) => normalizeRecord(record, "paid", "completed"))
            .filter((record): record is SettlementRecord => record !== null)
            .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime());
          snapshot.history = historyRecords;
        }
      } catch {
        // History is optional
      }
      return apiSource(snapshot);
    }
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
    // Backend doesn't have a separate "request" endpoint - record as pending
    // The receiver records a pending settlement from the payer
    const result = await recordSettlement({
      groupId: "", // Will need group context - for now use mock
      toUserId: "", // Not directly mappable
      amount,
      paymentMethod: "",
      note: input.message?.trim() || undefined,
    });
    const record = normalizeRecord(result, "requested", "pending");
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
    // Use the record settlement endpoint - payer records payment to receiver
    const result = await recordSettlement({
      groupId: "", // Would need group context
      toUserId: "", // Would need person context
      amount,
      paymentMethod: input.method,
      note: input.note?.trim() || undefined,
    });
    const record = normalizeRecord(result, "paid", "completed");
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

  // For settle all, we'd need to call recordSettlement for each person
  // This is complex without group context - fall back to mock for now
  return mockSource(buildPreviewSettleAllRecords(outstanding));
}

/** Exposed for integration tests and callers that need the sample totals. */
export const SETTLEMENT_PREVIEW_BALANCE = MOCK_OVERALL_BALANCE;

export function describeAmount(amount: number): string {
  return formatINR(amount);
}

export type { DataSource };