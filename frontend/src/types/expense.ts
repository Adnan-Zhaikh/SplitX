import type { UserSummary } from "./auth";

export type SplitType = "equal" | "exact" | "unequal" | "percentage";

export interface ExpenseSplit {
  userId: string;
  amount: number;
  percentage?: number;
}

export interface Expense {
  id: string;
  groupId: string;
  groupName?: string;
  title: string;
  description?: string;
  amount: number;
  currency: string;
  /** User id of the payer. */
  paidBy: string;
  payer?: UserSummary;
  category?: string;
  /** ISO date (YYYY-MM-DD). */
  date: string;
  splitType: SplitType;
  splits: ExpenseSplit[];
  receiptId?: string;
  /** User id of whoever recorded the expense. */
  createdBy?: string;
  createdAt: string;
}

/** One participant in a create/update request. */
export interface SplitInput {
  userId: string;
  /** Exact amount owed (exact splits). */
  amount?: number;
  /** Percentage owed (percentage splits). */
  percentage?: number;
}

export interface CreateExpensePayload {
  groupId: string;
  title: string;
  amount: number;
  currency?: string;
  paidBy?: string;
  category?: string;
  description?: string;
  /** ISO date (YYYY-MM-DD). */
  date?: string;
  splitType: SplitType;
  splits: SplitInput[];
  receiptId?: string;
}

export type ReceiptStatus = "pending" | "processed" | "failed";

export interface Receipt {
  id: string;
  groupId: string;
  imageUrl: string;
  status: ReceiptStatus;
  merchant: string;
  /** Total read from the image, or null when OCR could not find one. */
  total: number | null;
  /** ISO date read from the image, if any. */
  date: string | null;
  rawText: string;
  error: string;
  isConfirmed: boolean;
  expenseId?: string;
}
