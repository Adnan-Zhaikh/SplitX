import type { UserSummary } from "./auth";

export type SettlementStatus = "pending" | "completed";

export interface Settlement {
  id: string;
  groupId?: string;
  from: UserSummary;
  to: UserSummary;
  amount: number;
  currency: string;
  status: SettlementStatus;
  createdAt: string;
  settledAt?: string;
}

/** One person's running balance with the current user. */
export interface MemberBalance {
  user: UserSummary;
  /** Positive: they owe the current user. Negative: the current user owes them. */
  amount: number;
  currency: string;
}

export interface BalanceSummary {
  totalOwed: number;
  totalOwes: number;
  netBalance: number;
  currency: string;
}

export interface CreateSettlementPayload {
  toUserId: string;
  amount: number;
  currency: string;
  groupId?: string;
}
