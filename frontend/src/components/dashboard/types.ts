import type { UserSummary } from "@/types/auth";
import type { Expense } from "@/types/expense";
import type { Group } from "@/types/group";
import type { BalanceSummary } from "@/types/settlement";

/** Dashboard-only presentation fields that the shared Group type does not carry. */
export type GroupType = "trip" | "home" | "friends" | "work" | "other";

export interface DashboardGroup {
  group: Group;
  type: GroupType;
  expenseCount: number;
  /** Positive: you are owed. Negative: you owe. Zero: settled. */
  balance: number;
}

export interface DashboardSummary extends BalanceSummary {
  totalExpenses: number;
  /** Number of people you owe. */
  owesToCount: number;
  /** Number of people who owe you. */
  owedByCount: number;
  groupCount: number;
}

export interface RecentTransaction {
  expense: Expense;
  paidByName: string;
  groupName: string;
}

export interface Friend extends UserSummary {
  email: string;
}

export interface DashboardData {
  summary: DashboardSummary;
  groups: DashboardGroup[];
  transactions: RecentTransaction[];
  friends: Friend[];
}
