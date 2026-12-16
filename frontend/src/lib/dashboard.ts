/* ------------------------------------------------------------------ */
/* Dashboard & Settlement API calls                                    */
/* ------------------------------------------------------------------ */

import { get, post, type ApiError } from "./api";
import type { UserSummary } from "@/types/auth";
import type { DashboardData, DashboardGroup, Friend } from "@/components/dashboard/types";
import type { Settlement, MemberBalance, BalanceSummary, CreateSettlementPayload } from "@/types/settlement";

/** Build a URL with optional query params. */
function withQuery(base: string, params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.append(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `${base}?${qs}` : base;
}

/* -------------------------- Dashboard ----------------------------- */

export async function fetchDashboard(): Promise<DashboardData> {
  const url = getEndpoint("dashboard");
  return get<DashboardData>(url);
}

/* -------------------------- Settlements --------------------------- */

export interface SettlementSummaryParams {
  group?: string | number;
  groupId?: string | number;
}

export async function fetchSettlementSummary(params?: SettlementSummaryParams): Promise<{
  currency: string;
  total_owed: number;
  totalOwed: number;
  total_owes: number;
  totalOwes: number;
  net_balance: number;
  netBalance: number;
  owed_by_count: number;
  owedByCount: number;
  owes_to_count: number;
  owesToCount: number;
  group_count: number;
  groupCount: number;
  total_groups?: number;
  totalGroups?: number;
  group?: number;
  groupId?: number;
  group_name?: string;
  groupName?: string;
  by_currency?: Record<string, any>;
  byCurrency?: Record<string, any>;
  currencies?: any[];
}> {
  const url = withQuery(getEndpoint("settlementsSummary"), params || {});
  return get(url);
}

export async function fetchSettlementBalances(params?: SettlementSummaryParams): Promise<{
  groups?: Array<{
    group: number;
    groupId: number;
    group_name: string;
    groupName: string;
    currency: string;
    balances: Array<{
      user: UserSummary;
      user_id: number;
      userId: number;
      paid: string;
      share: string;
      balance: string;
      status: string;
      is_settled: boolean;
    }>;
    suggestions: Array<{
      from: UserSummary;
      to: UserSummary;
      amount: string;
      currency: string;
    }>;
    my_balance: string;
    myBalance: string;
    is_settled: boolean;
    allSettled: boolean;
  }>;
  group?: number;
  groupId?: number;
  group_name?: string;
  groupName?: string;
  currency?: string;
  balances?: Array<any>;
  suggestions?: Array<any>;
  my_balance?: string;
  myBalance?: string;
  is_settled?: boolean;
  allSettled?: boolean;
}> {
  const url = withQuery(getEndpoint("settlementsBalances"), params || {});
  return get(url);
}

export async function fetchSettlementSuggestions(params?: SettlementSummaryParams): Promise<{
  groups?: Array<{
    group: number;
    groupId: number;
    group_name: string;
    groupName: string;
    currency: string;
    suggestions: Array<{
      from: UserSummary;
      to: UserSummary;
      amount: string;
      currency: string;
    }>;
    count: number;
    is_settled: boolean;
  }>;
  group?: number;
  groupId?: number;
  group_name?: string;
  groupName?: string;
  currency?: string;
  suggestions?: Array<any>;
  count?: number;
  is_settled?: boolean;
}> {
  const url = withQuery(getEndpoint("settlementsSuggestions"), params || {});
  return get(url);
}

export async function recordSettlement(payload: CreateSettlementPayload & {
  groupId?: string | number;
  toUserId?: string | number;
  paymentMethod?: string;
  note?: string;
}): Promise<Settlement> {
  const url = getEndpoint("settlementsRecord");
  return post<Settlement>(url, payload);
}

export async function fetchSettlementHistory(params?: {
  group?: string | number;
  groupId?: string | number;
  status?: "pending" | "completed" | "cancelled";
}): Promise<Settlement[]> {
  const url = withQuery(getEndpoint("settlementsHistory"), params || {});
  return get<Settlement[]>(url);
}

export async function fetchSettlementDetail(id: string | number): Promise<Settlement> {
  const base = getEndpoint("settlementDetail");
  return get<Settlement>(`${base}${id}/`);
}

export async function completeSettlement(id: string | number): Promise<Settlement> {
  const base = getEndpoint("settlementComplete");
  return post<Settlement>(`${base}${id}/complete/`, {});
}

export async function cancelSettlement(id: string | number): Promise<Settlement> {
  const base = getEndpoint("settlementCancel");
  return post<Settlement>(`${base}${id}/cancel/`, {});
}