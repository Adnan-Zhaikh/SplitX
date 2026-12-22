"use client";

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { AlertTriangle, ImagePlus, ScanLine } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import { ApiError } from "@/lib/api";
import { roundMoney } from "@/lib/normalize";
import { confirmReceipt, scanReceipt } from "@/lib/receipts";
import type { Receipt } from "@/types/expense";
import type { AddExpenseInitial } from "./AddExpense";
import type { DashboardGroup } from "./types";

export interface ReceiptScannerProps {
  open: boolean;
  onClose: () => void;
  groups: DashboardGroup[];
  /** Called with the confirmed receipt data; the page opens the expense form with it. */
  onConfirmed: (initial: AddExpenseInitial) => void;
}

const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/png", "image/webp"];

type Step = "choose" | "scanning" | "review";

const SELECT_CLASS =
  "h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-navy-900 hover:border-slate-300";

export default function ReceiptScanner({ open, onClose, groups, onConfirmed }: ReceiptScannerProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [step, setStep] = useState<Step>("choose");
  const [groupId, setGroupId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [merchant, setMerchant] = useState("");
  const [total, setTotal] = useState("");
  const [date, setDate] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ total?: string }>({});
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    if (!open) return;
    setStep("choose");
    setGroupId(groups[0]?.group.id ?? "");
    setFile(null);
    setError(null);
    setReceipt(null);
    setMerchant("");
    setTotal("");
    setDate("");
    setFieldErrors({});
    setConfirming(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Local preview of the chosen image; always released.
  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0] ?? null;
    event.target.value = "";
    setError(null);
    if (!chosen) return;
    if (!ACCEPTED.includes(chosen.type)) {
      setFile(null);
      setError("Choose a JPG, PNG or WebP image.");
      return;
    }
    if (chosen.size > MAX_BYTES) {
      setFile(null);
      setError("That image is larger than 10 MB. Choose a smaller one.");
      return;
    }
    setFile(chosen);
  }

  async function handleScan() {
    if (!file || !groupId) return;
    setError(null);
    setStep("scanning");
    try {
      const scanned = await scanReceipt(groupId, file);
      setReceipt(scanned);
      setMerchant(scanned.merchant);
      setTotal(scanned.total !== null ? String(scanned.total) : "");
      setDate(scanned.date ?? "");
      setStep("review");
    } catch (scanError) {
      setError(scanError instanceof ApiError ? scanError.message : "Couldn't scan that receipt. Try again.");
      setStep("choose");
    }
  }

  async function handleConfirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!receipt) return;
    const amount = Number(total);
    if (!total.trim() || !Number.isFinite(amount) || amount <= 0) {
      setFieldErrors({ total: "Enter the receipt total." });
      return;
    }
    setFieldErrors({});
    setError(null);
    setConfirming(true);
    try {
      const confirmed = await confirmReceipt(receipt.id, { merchant, total: roundMoney(amount), date });
      onConfirmed({
        groupId: confirmed.groupId || groupId,
        title: confirmed.merchant || merchant.trim(),
        amount: confirmed.total ?? roundMoney(amount),
        date: confirmed.date ?? (date || undefined),
        receiptId: confirmed.id,
      });
      // No onClose(): the page swaps this dialog for the expense form. Closing here would
      // also close the form it just opened.
    } catch (confirmError) {
      setError(confirmError instanceof ApiError ? confirmError.message : "Couldn't save the receipt. Try again.");
    } finally {
      setConfirming(false);
    }
  }

  const noGroups = groups.length === 0;
  const ocrFailed = receipt?.status === "failed";

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Scan receipt"
      description={
        step === "review"
          ? "Check what was read from the receipt and correct anything that's wrong."
          : "Upload a photo of a receipt and we'll read the merchant, date and total."
      }
      size="md"
      closeOnBackdrop={step !== "scanning"}
      footer={
        step === "review" ? (
          <>
            <Button variant="secondary" onClick={() => setStep("choose")} disabled={confirming}>
              Choose another
            </Button>
            <Button type="submit" form="receipt-review-form" loading={confirming}>
              Continue to expense
            </Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose} disabled={step === "scanning"}>
              Cancel
            </Button>
            <Button
              onClick={handleScan}
              loading={step === "scanning"}
              disabled={!file || !groupId || noGroups}
              leftIcon={<ScanLine className="h-4 w-4" aria-hidden="true" />}
            >
              {step === "scanning" ? "Reading receipt…" : "Scan receipt"}
            </Button>
          </>
        )
      }
    >
      {noGroups ? (
        <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          Create a group first. Receipts are saved against a group.
        </p>
      ) : step === "review" && receipt ? (
        <form id="receipt-review-form" onSubmit={handleConfirm} noValidate className="space-y-4">
          {ocrFailed ? (
            <div role="alert" className="flex gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <p>We couldn&apos;t read this receipt automatically{receipt.error ? ` (${receipt.error})` : ""}. Enter the details yourself.</p>
            </div>
          ) : (
            receipt.total === null && (
              <p className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                We found the receipt but couldn&apos;t spot a total. Enter it below.
              </p>
            )
          )}
          {error && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          )}
          {previewUrl && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={previewUrl} alt="Receipt you uploaded" className="mx-auto max-h-44 rounded-xl border border-slate-200 object-contain" />
          )}
          <Input label="Merchant" value={merchant} onChange={(e) => setMerchant(e.target.value)} maxLength={200} disabled={confirming} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Total"
              type="number"
              inputMode="decimal"
              min="0"
              step="0.01"
              value={total}
              onChange={(e) => setTotal(e.target.value)}
              error={fieldErrors.total}
              disabled={confirming}
            />
            <Input label="Date" type="date" value={date} onChange={(e) => setDate(e.target.value)} disabled={confirming} />
          </div>
        </form>
      ) : (
        <div className="space-y-5">
          {error && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          )}
          <div>
            <label htmlFor="receipt-group" className="mb-1.5 block text-sm font-medium text-navy-900">
              Group
            </label>
            <select
              id="receipt-group"
              value={groupId}
              onChange={(event) => setGroupId(event.target.value)}
              className={SELECT_CLASS}
              disabled={step === "scanning"}
            >
              {groups.map((item) => (
                <option key={item.group.id} value={item.group.id}>
                  {item.group.name}
                </option>
              ))}
            </select>
          </div>

          <input ref={inputRef} type="file" accept={ACCEPTED.join(",")} onChange={handleFile} className="sr-only" aria-label="Receipt image" tabIndex={-1} />
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={step === "scanning"}
            className="flex w-full flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-slate-300 px-4 py-8 text-center transition-colors hover:border-brand-600 hover:bg-brand-50/40 disabled:opacity-60"
          >
            {previewUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={previewUrl} alt="Selected receipt" className="max-h-48 rounded-lg object-contain" />
            ) : (
              <ImagePlus className="h-8 w-8 text-slate-400" aria-hidden="true" />
            )}
            <span className="text-sm font-semibold text-navy-900">{file ? file.name : "Choose a receipt image"}</span>
            <span className="text-xs text-slate-500">JPG, PNG or WebP, up to 10 MB</span>
          </button>
        </div>
      )}
    </Modal>
  );
}
