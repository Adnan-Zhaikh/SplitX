import { ENDPOINTS, get, post } from "@/lib/api";
import { normalizeSummary } from "@/lib/dashboard";
import { asArray, asRecord, moneyString, toId, toNum, toOptStr, toStr } from "@/lib/normalize";
import { isPaymentMethod } from "./utils";
import type {
  MakePaymentInput,
  PersonBalance,
  RequestPaymentInput,
  SettlementRecord,
  SettlementSnapshot,
  SettlementStatus,
} from "./types";

export function normalizeSettlement(raw: unknown, currentUserId: string): SettlementRecord {
  const data = asRecord(raw);
  const from = asRecord(data.from_user ?? data.from);
  const to = asRecord(data.to_user ?? data.to);
  const payerId = toId(data.paid_by ?? from.id);
  const iPaid = payerId === currentUserId;
  const other = iPaid ? to : from;
  const status = toStr(data.status);
  const method = toStr(data.payment_method);
  const id = toId(data.id);
  return {
    id,
    groupId: toId(data.group_id ?? data.groupId ?? data.group),
    groupName: toStr(data.group_name),
    currency: toStr(data.currency, "INR") || "INR",
    personId: toId(other.id ?? (iPaid ? data.paid_to : data.paid_by)),
    personName: toStr(other.name) || toStr(other.full_name) || "Member",
    personAvatarUrl: toOptStr(other.avatarUrl) ?? null,
    amount: toNum(data.amount),
    direction: iPaid ? "paid" : "received",
    status: (["completed", "pending", "cancelled"].includes(status) ? status : "pending") as SettlementStatus,
    createdAt: toStr(data.created_at),
    paidAt: toOptStr(data.paid_at) ?? null,
    reference: `SX-${id.padStart(5, "0")}`,
    method: isPaymentMethod(method) ? method : null,
    note: toOptStr(data.note),
  };
}

/** Per-person balances for the signed-in user, derived from each group's suggested transfers. */
function balancesFromSuggestions(raw: unknown, currentUserId: string): PersonBalance[] {
  const balances: PersonBalance[] = [];
  for (const groupPayload of asArray(asRecord(raw).groups)) {
    const group = asRecord(groupPayload);
    const groupId = toId(group.groupId ?? group.group);
    const groupName = toStr(group.groupName ?? group.group_name);
    const currency = toStr(group.currency, "INR") || "INR";
    for (const suggestionRaw of asArray(group.suggestions)) {
      const suggestion = asRecord(suggestionRaw);
      const fromId = toId(suggestion.from_user_id);
      const toUserId = toId(suggestion.to_user_id);
      const amount = toNum(suggestion.amount);
      if (amount <= 0) continue;
      let other: Record<string, unknown> | null = null;
      let signed = 0;
      if (toUserId === currentUserId) {
        other = asRecord(suggestion.from);
        signed = amount;
      } else if (fromId === currentUserId) {
        other = asRecord(suggestion.to);
        signed = -amount;
      }
      if (!other) continue;
      const userId = toId(other.id);
      balances.push({
        id: `${groupId}:${userId}`,
        userId,
        groupId,
        groupName,
        currency,
        name: toStr(other.name) || toStr(other.full_name) || "Member",
        email: toOptStr(other.email) ?? null,
        avatarUrl: toOptStr(other.avatarUrl) ?? null,
        balance: signed,
      });
    }
  }
  // Biggest amounts first, grouped sensibly.
  return balances.sort((a, b) => Math.abs(b.balance) - Math.abs(a.balance));
}

export async function fetchSettlementSnapshot(currentUserId: string): Promise<SettlementSnapshot> {
  const [summary, suggestions, history] = await Promise.all([
    get<unknown>(ENDPOINTS.settlementsSummary),
    get<unknown>(ENDPOINTS.settlementsSuggestions),
    get<unknown>(ENDPOINTS.settlementsHistory),
  ]);
  return {
    summary: normalizeSummary(summary, "INR"),
    balances: balancesFromSuggestions(suggestions, currentUserId),
    history: asArray(history).map((row) => normalizeSettlement(row, currentUserId)),
  };
}

/** You paid someone: recorded as completed straight away. */
export async function makePayment(input: MakePaymentInput, currentUserId: string): Promise<SettlementRecord> {
  const { person } = input;
  const created = await post<unknown>(ENDPOINTS.settlementsRecord, {
    group: Number(person.groupId),
    paid_to: Number(person.userId),
    amount: moneyString(input.amount),
    currency: person.currency,
    payment_method: input.method,
    note: input.note?.trim() ?? "",
  });
  return normalizeSettlement(created, currentUserId);
}

/** Ask someone who owes you to pay: recorded as pending until it's marked as paid. */
export async function requestPayment(input: RequestPaymentInput, currentUserId: string): Promise<SettlementRecord> {
  const { person } = input;
  const created = await post<unknown>(ENDPOINTS.settlementsRecord, {
    group: Number(person.groupId),
    paid_by: Number(person.userId),
    paid_to: Number(currentUserId),
    amount: moneyString(input.amount),
    currency: person.currency,
    status: "pending",
    note: input.message?.trim() ?? "",
  });
  return normalizeSettlement(created, currentUserId);
}

/** Confirm that someone already paid you: recorded as completed. */
export async function recordReceived(
  person: PersonBalance,
  amount: number,
  currentUserId: string,
  note?: string,
): Promise<SettlementRecord> {
  const created = await post<unknown>(ENDPOINTS.settlementsRecord, {
    group: Number(person.groupId),
    paid_by: Number(person.userId),
    paid_to: Number(currentUserId),
    amount: moneyString(amount),
    currency: person.currency,
    status: "completed",
    note: note?.trim() ?? "",
  });
  return normalizeSettlement(created, currentUserId);
}

export async function completeSettlement(id: string, currentUserId: string): Promise<SettlementRecord> {
  return normalizeSettlement(await post<unknown>(`${ENDPOINTS.settlements}${id}/complete/`, {}), currentUserId);
}

export async function cancelSettlement(id: string, currentUserId: string): Promise<SettlementRecord> {
  return normalizeSettlement(await post<unknown>(`${ENDPOINTS.settlements}${id}/cancel/`, {}), currentUserId);
}
