"use client";

import { useEffect, useState } from "react";
import { CheckCircle2 } from "lucide-react";
import Button from "@/components/common/Button";
import Modal from "@/components/common/Modal";
import { SettlementAvatar } from "./SettlementAvatar";
import type { PaymentMethod, PersonBalance } from "./types";
import { PAYMENT_METHOD_OPTIONS, SELECT_CLASSES, formatINR } from "./utils";

export interface SettleAllResult {
  settled: number;
  failed: Array<{ name: string; message: string }>;
}

interface SettleAllModalProps {
  open: boolean;
  onClose: () => void;
  balances: PersonBalance[];
  onSettle: (selected: PersonBalance[], method: PaymentMethod) => Promise<SettleAllResult>;
}

export function SettleAllModal({ open, onClose, balances, onSettle }: SettleAllModalProps) {
  const outstanding = balances.filter((b) => b.balance !== 0);
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [method, setMethod] = useState<PaymentMethod>("upi");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<SettleAllResult | null>(null);

  useEffect(() => {
    if (!open) return;
    setSelected(Object.fromEntries(outstanding.map((b) => [b.id, true])));
    setMethod("upi");
    setResult(null);
    setSubmitting(false);
    // Read once on open; a background refresh must not reset the choices.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const chosen = outstanding.filter((b) => selected[b.id]);
  const youPay = chosen.filter((b) => b.balance < 0);
  const youReceive = chosen.filter((b) => b.balance > 0);

  async function handleSubmit() {
    setSubmitting(true);
    try {
      setResult(await onSettle(chosen, method));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={result ? "Settle up" : "Settle all balances"}
      description={
        result
          ? undefined
          : "Record every selected balance as settled. SplitX doesn't move money, so only do this once the payments have actually happened."
      }
      size="lg"
      footer={
        result ? (
          <Button onClick={onClose}>Done</Button>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose} disabled={submitting}>
              Cancel
            </Button>
            <Button onClick={handleSubmit} loading={submitting} disabled={chosen.length === 0}>
              {chosen.length > 0 ? `Settle ${chosen.length}` : "Settle"}
            </Button>
          </>
        )
      }
    >
      {result ? (
        <div className="space-y-4">
          {result.settled > 0 && (
            <div className="flex items-center gap-3 rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
              <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
              {result.settled} {result.settled === 1 ? "balance" : "balances"} settled.
            </div>
          )}
          {result.failed.length > 0 && (
            <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              <p className="font-semibold">Couldn&apos;t settle {result.failed.length}:</p>
              <ul className="mt-1 list-disc pl-5">
                {result.failed.map((item) => (
                  <li key={item.name}>
                    {item.name}: {item.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ) : outstanding.length === 0 ? (
        <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">You&apos;re all settled up.</p>
      ) : (
        <div className="space-y-5">
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
            {outstanding.map((item) => (
              <li key={item.id} className="flex items-center gap-3 px-3 py-2.5">
                <input
                  id={`settle-${item.id}`}
                  type="checkbox"
                  checked={Boolean(selected[item.id])}
                  onChange={() => setSelected((current) => ({ ...current, [item.id]: !current[item.id] }))}
                  disabled={submitting}
                  className="h-4 w-4 rounded border-slate-300 accent-emerald-600"
                />
                <SettlementAvatar name={item.name} avatarUrl={item.avatarUrl} size="sm" />
                <label htmlFor={`settle-${item.id}`} className="min-w-0 flex-1 cursor-pointer">
                  <span className="block truncate text-sm font-semibold text-navy-900">{item.name}</span>
                  <span className="block truncate text-xs text-slate-500">
                    {item.balance < 0 ? "You paid them" : "They paid you"} · {item.groupName}
                  </span>
                </label>
                <span className={`text-sm font-bold tabular-nums ${item.balance < 0 ? "text-rose-600" : "text-emerald-600"}`}>
                  {formatINR(item.balance, item.currency)}
                </span>
              </li>
            ))}
          </ul>

          {youPay.length > 0 && (
            <div>
              <label htmlFor="settle-method" className="mb-1.5 block text-sm font-medium text-navy-900">
                How did you pay?
              </label>
              <select
                id="settle-method"
                value={method}
                onChange={(event) => setMethod(event.target.value as PaymentMethod)}
                className={SELECT_CLASSES}
                disabled={submitting}
              >
                {PAYMENT_METHOD_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          <p className="text-sm text-slate-500">
            {youPay.length > 0 && `You'll record ${youPay.length} ${youPay.length === 1 ? "payment" : "payments"} you made. `}
            {youReceive.length > 0 &&
              `You'll confirm ${youReceive.length} ${youReceive.length === 1 ? "payment" : "payments"} you received.`}
          </p>
        </div>
      )}
    </Modal>
  );
}
