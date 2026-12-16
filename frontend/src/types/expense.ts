export type SplitType = "equal" | "exact" | "percentage";

export interface ExpenseSplit {
  userId: string;
  amount: number;
  percentage?: number;
}

export interface Expense {
  id: string;
  groupId: string;
  title: string;
  amount: number;
  currency: string;
  paidBy: string;
  category?: string;
  /** ISO date string. */
  date: string;
  splitType: SplitType;
  splits: ExpenseSplit[];
  receiptId?: string;
  createdAt: string;
}

export interface CreateExpensePayload {
  groupId: string;
  title: string;
  amount: number;
  currency: string;
  paidBy: string;
  category?: string;
  date: string;
  splitType: SplitType;
  splits: ExpenseSplit[];
  receiptId?: string;
}

export interface ReceiptItem {
  id: string;
  name: string;
  quantity: number;
  price: number;
}

export type ReceiptStatus = "pending" | "processed" | "failed";

export interface Receipt {
  id: string;
  imageUrl: string;
  status: ReceiptStatus;
  items: ReceiptItem[];
  total?: number;
  merchant?: string;
}
