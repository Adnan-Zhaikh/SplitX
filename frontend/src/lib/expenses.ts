import { ENDPOINTS, del, get, post } from "./api";
import { asArray, asRecord, moneyString, toId, toNum, toOptStr, toStr } from "./normalize";
import type { Expense, ExpenseSplit, CreateExpensePayload, SplitType } from "@/types/expense";

const SPLIT_TYPES: readonly SplitType[] = ["equal", "exact", "unequal", "percentage"];

function normalizeSplit(raw: unknown): ExpenseSplit {
  const data = asRecord(raw);
  const percentage = data.percentage === null || data.percentage === undefined ? undefined : toNum(data.percentage);
  return {
    userId: toId(data.user_id ?? asRecord(data.user).id),
    amount: toNum(data.share_amount ?? data.amount),
    percentage,
  };
}

export function normalizeExpense(raw: unknown): Expense {
  const data = asRecord(raw);
  const payer = asRecord(data.payer);
  const splitType = toStr(data.split_type);
  return {
    id: toId(data.id),
    groupId: toId(data.group_id ?? data.group),
    groupName: toOptStr(data.group_name),
    title: toStr(data.title),
    description: toOptStr(data.description),
    amount: toNum(data.amount),
    currency: toStr(data.currency, "INR") || "INR",
    paidBy: toId(data.paid_by),
    payer: payer.id
      ? { id: toId(payer.id), name: toStr(payer.name) || toStr(payer.full_name), avatarUrl: toOptStr(payer.avatarUrl) ?? null }
      : undefined,
    category: toOptStr(data.category),
    date: toStr(data.expense_date) || toStr(data.date),
    splitType: (SPLIT_TYPES as readonly string[]).includes(splitType) ? (splitType as SplitType) : "equal",
    splits: asArray(data.splits).map(normalizeSplit),
    receiptId: data.receipt === null || data.receipt === undefined ? undefined : toId(data.receipt),
    createdBy: data.created_by === null || data.created_by === undefined ? undefined : toId(data.created_by),
    createdAt: toStr(data.created_at),
  };
}

export async function fetchGroupExpenses(groupId: string): Promise<Expense[]> {
  return asArray(await get<unknown>(`${ENDPOINTS.groups}${groupId}/expenses/`)).map(normalizeExpense);
}

export async function createExpense(payload: CreateExpensePayload): Promise<Expense> {
  const body = {
    group: Number(payload.groupId),
    title: payload.title.trim(),
    description: payload.description?.trim() ?? "",
    amount: moneyString(payload.amount),
    currency: payload.currency,
    paid_by: payload.paidBy ? Number(payload.paidBy) : undefined,
    category: payload.category ?? "",
    expense_date: payload.date,
    receipt: payload.receiptId ? Number(payload.receiptId) : undefined,
    split_type: payload.splitType,
    splits: payload.splits.map((split) => ({
      user_id: Number(split.userId),
      ...(split.amount !== undefined ? { amount: moneyString(split.amount) } : {}),
      ...(split.percentage !== undefined ? { percentage: String(split.percentage) } : {}),
    })),
  };
  return normalizeExpense(await post<unknown>(ENDPOINTS.expenses, body));
}

export async function deleteExpense(expenseId: string): Promise<void> {
  await del(`${ENDPOINTS.expenses}${expenseId}/`);
}
