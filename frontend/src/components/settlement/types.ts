export type DataSource = "api" | "mock";

export interface Sourced<T> {
  data: T;
  source: DataSource;
}

export interface PersonBalance {
  id: string;
  name: string;
  email?: string | null;
  avatarUrl?: string | null;
  color?: string;
  /** Positive means the person owes you. Negative means you owe the person. */
  balance: number;
}

export type PaymentMethod = "upi" | "card" | "netbanking" | "wallet";

export type SettlementStatus = "completed" | "pending" | "preview";

export type SettlementDirection = "paid" | "received" | "requested";

export interface SettlementRecord {
  id: string;
  personId: string;
  personName: string;
  personAvatarUrl?: string | null;
  personColor?: string;
  amount: number;
  direction: SettlementDirection;
  status: SettlementStatus;
  /** ISO date string. */
  createdAt: string;
  reference: string;
  method?: PaymentMethod;
  note?: string;
}

export interface SettlementSnapshot {
  overallBalance: number;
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
