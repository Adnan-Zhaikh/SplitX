"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { CheckCircle2 } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import { ApiError } from "@/lib/api";
import { SettlementAvatar } from "./SettlementAvatar";
import type { MakePaymentInput, PaymentMethod, PersonBalance, RequestPaymentInput, SettlementRecord } from "./types";
import { PAYMENT_METHOD_OPTIONS, SELECT_CLASSES, TEXTAREA_CLASSES, formatINR, roundCurrency } from "./utils";

type PaymentModalProps = {
  open: boolean;
  onClose: () => void;
  /** People the action can target: people you owe (pay) or who owe you (request). */
  people: PersonBalance[];
  /** Row id of the person chosen when the dialog opens. */
  initialPersonId: string | null;
} & (
  | { mode: "pay"; onSubmit: (input: MakePaymentInput) => Promise<SettlementRecord> }
  | { mode: "request"; onSubmit: (input: RequestPaymentInput) => Promise<SettlementRecord> }
);

export function PaymentModal(props: PaymentModalProps) {
  const { open, onClose, people, initialPersonId, mode } = props;
  const [personId, setPersonId] = useState("");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("upi");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [amountError, setAmountError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState<SettlementRecord | null>(null);

  const person = useMemo(() => people.find((p) => p.id === personId) ?? null, [people, personId]);
  const max = person ? Math.abs(person.balance) : 0;

  // Reset whenever the dialog opens.
  useEffect(() => {
    if (!open) return;
    const start = people.find((p) => p.id === initialPersonId) ?? people[0] ?? null;
    setPersonId(start?.id ?? "");
    setAmount(start ? String(roundCurrency(Math.abs(start.balance))) : "");
    setMethod("upi");
    setNote("");
    setError(null);
    setAmountError(null);
    setDone(null);
    setSubmitting(false);
    // `people` is read once on open on purpose: a background refresh must not reset the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialPersonId]);

  function choosePerson(id: string) {
    setPersonId(id);
    const next = people.find((p) => p.id === id);
    setAmount(next ? String(roundCurrency(Math.abs(next.balance))) : "");
    setAmountError(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!person) return;
    const value = Number(amount);
    if (!amount.trim() || !Number.isFinite(value) || value <= 0) {
      setAmountError("Enter an amount greater than 0.");
      return;
    }
    if (Math.abs(value * 100 - Math.round(value * 100)) > 1e-6) {
      setAmountError("Use at most 2 decimal places.");
      return;
    }
    if (roundCurrency(value) > roundCurrency(max)) {
      setAmountError(`That's more than the ${formatINR(max, person.currency)} outstanding.`);
      return;
    }
    setAmountError(null);
    setError(null);
    setSubmitting(true);
    try {
      const record =
        props.mode === "pay"
          ? await props.onSubmit({ person, amount: roundCurrency(value), method, note })
          : await props.onSubmit({ person, amount: roundCurrency(value), message: note });
      setDone(record);
    } catch (submitError) {
      setError(submitError instanceof ApiError ? submitError.message : "That didn't work. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  const isPay = mode === "pay";
  const title = isPay ? "Record a payment" : "Request payment";
  const description = isPay
    ? "Log money you've paid someone outside SplitX. It updates your balance straight away."
    : "Create a pending request. It stays pending until it's marked as paid.";

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={done ? (isPay ? "Payment recorded" : "Request created") : title}
      description={done ? undefined : description}
      footer={
        done ? (
          <Button onClick={onClose}>Done</Button>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" form="payment-form" loading={submitting} disabled={!person}>
              {isPay ? "Record payment" : "Send request"}
            </Button>
          </>
        )
      }
    >
      {done ? (
        <div className="flex flex-col items-center text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
            <CheckCircle2 className="h-8 w-8" aria-hidden="true" />
          </span>
          <p className="mt-4 text-lg font-semibold text-navy-900">
            {formatINR(done.amount, done.currency)} {isPay ? "to" : "from"} {done.personName}
          </p>
          <p className="mt-1 text-sm text-slate-500">
            {isPay ? "Your balance has been updated." : "Mark it as paid from History once the money arrives."} Reference{" "}
            <span className="font-mono">{done.reference}</span>
          </p>
        </div>
      ) : people.length === 0 ? (
        <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          {isPay ? "You don't owe anyone right now." : "Nobody owes you right now."}
        </p>
      ) : (
        <form id="payment-form" onSubmit={handleSubmit} noValidate className="space-y-5">
          {error && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          )}

          <div>
            <label htmlFor="payment-person" className="mb-1.5 block text-sm font-medium text-navy-900">
              {isPay ? "Pay" : "Request from"}
            </label>
            <select
              id="payment-person"
              value={personId}
              onChange={(event) => choosePerson(event.target.value)}
              className={SELECT_CLASSES}
              disabled={submitting}
            >
              {people.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name} · {item.groupName} · {formatINR(item.balance, item.currency)}
                </option>
              ))}
            </select>
            {person && (
              <p className="mt-2 flex items-center gap-2 text-sm text-slate-500">
                <SettlementAvatar name={person.name} avatarUrl={person.avatarUrl} size="sm" />
                {isPay ? "You owe" : "Owes you"} {formatINR(max, person.currency)} in {person.groupName}
              </p>
            )}
          </div>

          <Input
            label={`Amount (${person?.currency ?? ""})`}
            type="number"
            inputMode="decimal"
            min="0"
            step="0.01"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            error={amountError ?? undefined}
            disabled={submitting}
          />

          {isPay && (
            <fieldset>
              <legend className="mb-1.5 text-sm font-medium text-navy-900">How did you pay?</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {PAYMENT_METHOD_OPTIONS.map((option) => (
                  <label
                    key={option.value}
                    className={`flex cursor-pointer flex-col rounded-xl border px-3 py-2.5 text-sm transition-colors ${
                      method === option.value ? "border-brand-600 bg-brand-50" : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <span className="flex items-center gap-2 font-semibold text-navy-900">
                      <input
                        type="radio"
                        name="payment-method"
                        value={option.value}
                        checked={method === option.value}
                        onChange={() => setMethod(option.value)}
                        className="accent-emerald-600"
                        disabled={submitting}
                      />
                      {option.label}
                    </span>
                    <span className="mt-0.5 pl-6 text-xs text-slate-500">{option.description}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <div>
            <label htmlFor="payment-note" className="mb-1.5 block text-sm font-medium text-navy-900">
              {isPay ? "Note (optional)" : "Message (optional)"}
            </label>
            <textarea
              id="payment-note"
              rows={2}
              maxLength={1000}
              value={note}
              onChange={(event) => setNote(event.target.value)}
              className={TEXTAREA_CLASSES}
              placeholder={isPay ? "For example, UPI ref 4829…" : "For example, for the Goa trip"}
              disabled={submitting}
            />
          </div>
        </form>
      )}
    </Modal>
  );
}
