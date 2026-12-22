import { ENDPOINTS, post } from "./api";
import { asRecord, moneyString, toBool, toId, toNum, toOptStr, toStr } from "./normalize";
import type { Receipt, ReceiptStatus } from "@/types/expense";

export function normalizeReceipt(raw: unknown): Receipt {
  const data = asRecord(raw);
  const status = toStr(data.ocr_status) || toStr(data.status);
  const total = data.extracted_total ?? data.total;
  return {
    id: toId(data.id),
    groupId: toId(data.group_id ?? data.group),
    imageUrl: toStr(data.image_url),
    status: (["pending", "processed", "failed"].includes(status) ? status : "pending") as ReceiptStatus,
    merchant: toStr(data.merchant_name) || toStr(data.merchant),
    total: total === null || total === undefined ? null : toNum(total),
    date: toOptStr(data.receipt_date) ?? null,
    rawText: toStr(data.raw_text),
    error: toStr(data.ocr_error),
    isConfirmed: toBool(data.is_confirmed),
    expenseId: data.expense_id === null || data.expense_id === undefined ? undefined : toId(data.expense_id),
  };
}

/** Uploads a receipt image to a group and runs OCR on it. Values are a draft until confirmed. */
export async function scanReceipt(groupId: string, image: File): Promise<Receipt> {
  const form = new FormData();
  form.append("group", groupId);
  form.append("image", image);
  return normalizeReceipt(await post<unknown>(`${ENDPOINTS.receipts}scan/`, form, { timeout: 60000 }));
}

export interface ConfirmReceiptInput {
  merchant: string;
  total: number;
  /** ISO date or empty string. */
  date: string;
}

/** Saves the reviewed values; only a confirmed receipt can be attached to an expense. */
export async function confirmReceipt(receiptId: string, input: ConfirmReceiptInput): Promise<Receipt> {
  return normalizeReceipt(
    await post<unknown>(`${ENDPOINTS.receipts}${receiptId}/confirm/`, {
      merchant_name: input.merchant.trim(),
      receipt_date: input.date || null,
      extracted_total: moneyString(input.total),
    }),
  );
}
