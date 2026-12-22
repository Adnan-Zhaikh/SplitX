import { ENDPOINTS, get } from "./api";
import { normalizeExpense } from "./expenses";
import { normalizeGroup } from "./groups";
import { asArray, asRecord, toId, toNum, toOptStr, toStr } from "./normalize";
import type { DashboardData, DashboardGroup, DashboardSummary, Friend, RecentTransaction } from "@/components/dashboard/types";
import type { GroupType } from "@/types/group";

const GROUP_TYPES: readonly string[] = ["trip", "home", "friends", "work", "other"];

export function normalizeSummary(raw: unknown, preferredCurrency: string): DashboardSummary {
  const data = asRecord(raw);
  const currency = toStr(data.currency, preferredCurrency) || preferredCurrency;
  const byCurrency = asRecord(data.byCurrency);
  const otherCurrencies = Object.entries(byCurrency)
    .filter(([code]) => code !== currency)
    .map(([code, bucket]) => {
      const entry = asRecord(bucket);
      return {
        currency: code,
        totalOwed: toNum(entry.totalOwed),
        totalOwes: toNum(entry.totalOwes),
        netBalance: toNum(entry.netBalance),
      };
    })
    .filter((entry) => entry.totalOwed !== 0 || entry.totalOwes !== 0);

  return {
    currency,
    totalExpenses: toNum(data.totalExpenses),
    totalOwed: toNum(data.totalOwed),
    totalOwes: toNum(data.totalOwes),
    netBalance: toNum(data.netBalance),
    owesToCount: toNum(data.owesToCount),
    owedByCount: toNum(data.owedByCount),
    groupCount: toNum(data.groupCount),
    otherCurrencies,
  };
}

function normalizeDashboardGroup(raw: unknown): DashboardGroup {
  const data = asRecord(raw);
  const group = normalizeGroup(data.group);
  const type = toStr(data.type);
  return {
    group,
    type: (GROUP_TYPES.includes(type) ? type : group.type) as GroupType,
    expenseCount: toNum(data.expenseCount),
    balance: toNum(data.balance),
  };
}

function normalizeTransaction(raw: unknown): RecentTransaction {
  const data = asRecord(raw);
  return {
    expense: normalizeExpense(data.expense),
    paidByName: toStr(data.paidByName, "Someone"),
    groupName: toStr(data.groupName),
  };
}

function normalizeFriend(raw: unknown): Friend {
  const data = asRecord(raw);
  const email = toStr(data.email);
  return {
    id: toId(data.id),
    name: toStr(data.name) || toStr(data.full_name) || email.split("@")[0],
    email,
    avatarUrl: toOptStr(data.avatarUrl) ?? null,
  };
}

export async function fetchDashboard(preferredCurrency = "INR"): Promise<DashboardData> {
  const data = asRecord(await get<unknown>(ENDPOINTS.dashboard));
  return {
    // `byCurrency` sits beside `summary` in the dashboard payload, so merge it in.
    summary: normalizeSummary({ ...asRecord(data.summary), byCurrency: data.byCurrency }, preferredCurrency),
    groups: asArray(data.groups).map(normalizeDashboardGroup),
    transactions: asArray(data.transactions).map(normalizeTransaction),
    friends: asArray(data.friends).map(normalizeFriend),
  };
}
