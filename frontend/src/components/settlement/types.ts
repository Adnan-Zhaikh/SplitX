import type { DashboardSummary } from "@/components/dashboard/types";

export type PaymentMethod = "upi" | "card" | "netbanking" | "wallet" | "cash";
export type SettlementStatus = "completed" | "pending" | "cancelled";
/** From the signed-in user's point of view. */
export type SettlementDirection = "paid" | "received";

/**
 * What one person owes you (or you owe them) inside one group.
 * Balances are per group because every group has its own currency.
 */
export interface PersonBalance {
  /** Unique row key: `${groupId}:${userId}`. */
  id: string;
  userId: string;
  groupId: string;
  groupName: string;
  currency: string;
  name: string;
  email?: string | null;
  avatarUrl?: string | null;
  /** Positive: they owe you. Negative: you owe them. */
  balance: number;
}

export interface SettlementRecord {
  id: string;
  groupId: string;
  groupName: string;
  currency: string;
  /** The other person in the payment. */
  personId: string;
  personName: string;
  personAvatarUrl?: string | null;
  amount: number;
  direction: SettlementDirection;
  status: SettlementStatus;
  /** ISO datetime the record was created. */
  createdAt: string;
  /** ISO datetime the payment was completed, if it was. */
  paidAt?: string | null;
  reference: string;
  method?: PaymentMethod | null;
  note?: string;
}

export interface SettlementSnapshot {
  summary: DashboardSummary;
  balances: PersonBalance[];
  history: SettlementRecord[];
}

export interface RequestPaymentInput {
  person: PersonBalance;
  amount: number;
  message?: string;
}

export interface MakePaymentInput {
  person: PersonBalance;
  amount: number;
  method: PaymentMethod;
  note?: string;
}

export interface PaymentMethodOption {
  value: PaymentMethod;
  label: string;
  description: string;
}
