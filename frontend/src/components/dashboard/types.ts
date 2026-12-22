import type { UserSummary } from "@/types/auth";
import type { Expense } from "@/types/expense";
import type { Group, GroupType } from "@/types/group";
import type { BalanceSummary } from "@/types/settlement";

export type { GroupType };

export interface DashboardGroup {
  group: Group;
  type: GroupType;
  expenseCount: number;
  /** Positive: you are owed. Negative: you owe. Zero: settled. Denominated in the group's currency. */
  balance: number;
}

export interface DashboardSummary extends BalanceSummary {
  totalExpenses: number;
  /** Number of people you owe. */
  owesToCount: number;
  /** Number of people who owe you. */
  owedByCount: number;
  groupCount: number;
  /** Other currencies the person has groups in (never added into the totals above). */
  otherCurrencies: Array<{ currency: string; totalOwed: number; totalOwes: number; netBalance: number }>;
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
  /** People who share a group with the signed-in user. */
  friends: Friend[];
}
