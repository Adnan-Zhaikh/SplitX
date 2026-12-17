"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CreditCard,
  Info,
  Send,
  ShieldCheck,
} from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Loader from "@/components/common/Loader";
import { SettlementAvatar } from "./SettlementAvatar";
import { SettlementModal } from "./SettlementModal";
import type { ToastTone } from "./Toast";
import type {
  DataSource,
  MakePaymentInput,
  PaymentMethod,
  PersonBalance,
  SettlementRecord,
  Sourced,
} from "./types";
import {
  cn,
  formatINR,
  isPaymentMethod,
  PAYMENT_METHOD_LABELS,
  PAYMENT_METHOD_OPTIONS,
  roundCurrency,
  SELECT_CLASSES,
  SETTLEMENT_STATUS_META,
  TEXTAREA_CLASSES,
} from "./utils";

interface MakePaymentModalProps {
  open: boolean;
  onClose: () => void;
  balances: PersonBalance[];
  initialPersonId?: string | null;
  onPay: (input: MakePaymentInput) => Promise<Sourced<SettlementRecord>>;
  onNotify?: (message: string, tone?: ToastTone) => void;
}

type PaymentStep = "form" | "confirm" | "success";

interface PaymentErrors {
  personId?: string;
  amount?: string;
  method?: string;
  note?: string;
  form?: string;
}

const MAX_NOTE_LENGTH = 140;

export function MakePaymentModal({
  open,
  onClose,
  balances,
  initialPersonId,
  onPay,
  onNotify,
}: MakePaymentModalProps) {
  const eligiblePeople = balances.filter((person) => person.balance < 0);

  const [step, setStep] = useState<PaymentStep>("form");
  const [personId, setPersonId] = useState("");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("upi");
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<PaymentErrors>({});
  const [submitting, setSubmitting] = useState(false);
  const [record, setRecord] = useState<SettlementRecord | null>(null);
  const [source, setSource] = useState<DataSource>("mock");

  useEffect(() => {
    if (!open) return;

    const preferredPerson =
      initialPersonId && eligiblePeople.some((person) => person.id === initialPersonId)
        ? initialPersonId
        : eligiblePeople[0]?.id ?? "";
    const preferredBalance = eligiblePeople.find((person) => person.id === preferredPerson);

    setStep("form");
    setPersonId(preferredPerson);
    setAmount(preferredBalance ? String(Math.abs(preferredBalance.balance)) : "");
    setMethod("upi");
    setNote("");
    setErrors({});
    setSubmitting(false);
    setRecord(null);
    setSource("mock");
    // Reset only when the modal opens or its starting person changes.
    // Balance updates while the modal is open must not clear the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialPersonId]);

  const selectedPerson = eligiblePeople.find((person) => person.id === personId) ?? null;
  const outstanding = selectedPerson ? Math.abs(selectedPerson.balance) : 0;
  const selectedMethod = PAYMENT_METHOD_OPTIONS.find((option) => option.value === method);

  const handlePersonChange = (nextPersonId: string) => {
    setPersonId(nextPersonId);
    const nextPerson = eligiblePeople.find((person) => person.id === nextPersonId);
    if (nextPerson) setAmount(String(Math.abs(nextPerson.balance)));
    setErrors((current) => ({ ...current, personId: undefined, amount: undefined }));
  };

  const validate = (): PaymentErrors => {
    const nextErrors: PaymentErrors = {};

    if (!selectedPerson) {
      nextErrors.personId = "Select a person you owe.";
    }

    const numericAmount = Number(amount);
    if (!amount.trim()) {
      nextErrors.amount = "Enter an amount.";
    } else if (!Number.isFinite(numericAmount) || numericAmount <= 0) {
      nextErrors.amount = "Enter an amount greater than ₹0.";
    } else if (roundCurrency(numericAmount) > roundCurrency(outstanding)) {
      nextErrors.amount = `Amount cannot be more than ${formatINR(outstanding)}.`;
    }

    if (!isPaymentMethod(method)) {
      nextErrors.method = "Choose a payment method.";
    }

    if (note.trim().length > MAX_NOTE_LENGTH) {
      nextErrors.note = `Keep the note under ${MAX_NOTE_LENGTH} characters.`;
    }

    return nextErrors;
  };

  const handleReview = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;

    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0 || !selectedPerson) return;

    setStep("confirm");
  };

  const handleConfirmPayment = async () => {
    if (!selectedPerson || submitting) return;

    setSubmitting(true);
    setErrors({});
    try {
      const response = await onPay({
        person: selectedPerson,
        amount: roundCurrency(Number(amount)),
        method,
        note: note.trim() || undefined,
      });

      setRecord(response.data);
      setSource(response.source);
      setStep("success");

      if (response.source === "api") {
        onNotify?.(`Payment to ${selectedPerson.name} was confirmed.`, "success");
      } else {
        onNotify?.(
          `Payment to ${selectedPerson.name} recorded in preview mode. No money was sent.`,
          "info",
        );
      }
    } catch {
      setErrors({
        form: "Could not record this payment right now. Check the details and try again.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleClose = () => {
    if (submitting) return;
    onClose();
  };

  return (
    <SettlementModal open={open} onClose={handleClose} title="Make Payment" size="lg">
      {step === "success" && record ? (
        <div className="text-center">
          <span
            className={cn(
              "mx-auto flex h-16 w-16 items-center justify-center rounded-[22px] ring-1",
              source === "api"
                ? "bg-emerald-50 text-emerald-600 ring-emerald-100"
                : "bg-sky-50 text-sky-600 ring-sky-100",
            )}
            aria-hidden="true"
          >
            <CheckCircle2 size={30} strokeWidth={2} />
          </span>
          <h3 className="mt-4 text-xl font-bold tracking-[-0.02em] text-[#0B1F4B]">
            {source === "api" ? "Payment confirmed" : "Recorded in preview mode"}
          </h3>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
            {source === "api"
              ? `Your payment to ${record.personName} was confirmed.`
              : `No money was sent. Your balances and history were updated on this page for preview only.`}
          </p>

          <div className="mt-5 rounded-[22px] border border-slate-200/80 bg-[#F7F9FC] p-4 text-left">
            <div className="flex items-center gap-3">
              <SettlementAvatar
                name={record.personName}
                avatarUrl={record.personAvatarUrl}
                color={record.personColor}
                size="md"
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-bold text-[#0B1F4B]">
                  {record.personName}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  Paid with {record.method ? PAYMENT_METHOD_LABELS[record.method] : "a saved method"}
                </p>
              </div>
              <p className="text-lg font-bold tabular-nums text-[#0B1F4B]">
                {formatINR(record.amount)}
              </p>
            </div>
            <dl className="mt-4 space-y-2 border-t border-dashed border-slate-200 pt-3 text-xs">
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500">Reference</dt>
                <dd className="font-mono font-semibold text-[#0B1F4B]">{record.reference}</dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500">Status</dt>
                <dd>
                  <span
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold ring-1",
                      SETTLEMENT_STATUS_META[record.status].className,
                    )}
                  >
                    <span
                      className={cn(
                        "h-1.5 w-1.5 rounded-full",
                        SETTLEMENT_STATUS_META[record.status].dotClassName,
                      )}
                      aria-hidden="true"
                    />
                    {SETTLEMENT_STATUS_META[record.status].label}
                  </span>
                </dd>
              </div>
            </dl>
          </div>

          {source === "mock" && (
            <p className="mt-3 flex items-start gap-2 rounded-2xl border border-sky-100 bg-sky-50/70 px-4 py-3 text-left text-xs leading-5 text-sky-800">
              <Info size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
              Preview mode: no payment gateway was contacted. The entry is marked Preview only in
              Settlement History.
            </p>
          )}

          <Button type="button" variant="primary" size="md" className="mt-5 w-full" onClick={handleClose}>
            Done
          </Button>
        </div>
      ) : eligiblePeople.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-[24px] border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <CreditCard size={24} aria-hidden="true" />
          </span>
          <h3 className="mt-4 text-base font-bold text-[#0B1F4B]">You don't owe anyone</h3>
          <p className="mt-1 max-w-sm text-sm leading-6 text-slate-500">
            There are no pending payments for you to make right now.
          </p>
          <Button type="button" variant="secondary" size="md" className="mt-5" onClick={handleClose}>
            Close
          </Button>
        </div>
      ) : step === "confirm" && selectedPerson ? (
        <div>
          <div className="text-center">
            <span
              className="mx-auto flex h-14 w-14 items-center justify-center rounded-[20px] bg-emerald-50 text-emerald-600 ring-1 ring-emerald-100"
              aria-hidden="true"
            >
              <ShieldCheck size={26} strokeWidth={2} />
            </span>
            <h3 className="mt-3 text-xl font-bold tracking-[-0.02em] text-[#0B1F4B]">
              Confirm your payment
            </h3>
            <p className="mx-auto mt-1.5 max-w-md text-sm leading-6 text-slate-500">
              Review the details below. Nothing is charged until you confirm.
            </p>
          </div>

          <div className="mt-5 rounded-[22px] border border-slate-200/80 bg-[#F7F9FC] p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <SettlementAvatar
                name={selectedPerson.name}
                avatarUrl={selectedPerson.avatarUrl}
                color={selectedPerson.color}
                size="lg"
              />
              <div className="min-w-0 flex-1">
                <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-slate-400">
                  Paying
                </p>
                <p className="mt-0.5 truncate text-base font-bold text-[#0B1F4B]">
                  {selectedPerson.name}
                </p>
                <p className="text-xs text-slate-500">
                  You owe {formatINR(outstanding)}
                </p>
              </div>
              <p className="text-2xl font-bold tabular-nums tracking-[-0.03em] text-[#0B1F4B]">
                {formatINR(Number(amount))}
              </p>
            </div>

            <dl className="mt-4 space-y-2.5 border-t border-dashed border-slate-200 pt-4 text-sm">
              <div className="flex items-start justify-between gap-4">
                <dt className="text-slate-500">Payment method</dt>
                <dd className="text-right font-semibold text-[#0B1F4B]">
                  {PAYMENT_METHOD_LABELS[method]}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-slate-500">Balance after payment</dt>
                <dd className="text-right font-semibold text-[#0B1F4B]">
                  {formatINR(Math.max(0, outstanding - roundCurrency(Number(amount))))}
                </dd>
              </div>
              {note.trim() && (
                <div className="flex items-start justify-between gap-4">
                  <dt className="shrink-0 text-slate-500">Note</dt>
                  <dd className="text-right font-medium text-slate-700">{note.trim()}</dd>
                </div>
              )}
            </dl>
          </div>

          <p className="mt-3 flex items-start gap-2 rounded-2xl border border-amber-100 bg-amber-50/70 px-4 py-3 text-xs leading-5 text-amber-800">
            <Info size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
            If the backend is unavailable, this payment is recorded locally as Preview only. No
            real money is sent.
          </p>

          {errors.form && (
            <p
              role="alert"
              className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700"
            >
              {errors.form}
            </p>
          )}

          <div className="mt-5 flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-between">
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={() => {
                setErrors({});
                setStep("form");
              }}
              disabled={submitting}
            >
              <span className="inline-flex items-center gap-1.5">
                <ArrowLeft size={15} aria-hidden="true" />
                Back
              </span>
            </Button>
            <Button
              type="button"
              variant="primary"
              size="md"
              onClick={handleConfirmPayment}
              disabled={submitting}
            >
              <span className="inline-flex items-center gap-2">
                {submitting ? <Loader size="sm" tone="inherit" /> : <Send size={15} aria-hidden="true" />}
                {submitting ? "Recording payment..." : "Confirm payment"}
              </span>
            </Button>
          </div>
        </div>
      ) : (
        <form onSubmit={handleReview} noValidate>
          <p className="text-sm leading-6 text-slate-500">
            Pay someone you owe. Pick a person, enter the amount and choose how you want to pay.
          </p>

          <div className="mt-5 space-y-4">
            <div>
              <label
                htmlFor="payment-person"
                className="mb-1.5 block text-sm font-medium text-slate-700"
              >
                Who are you paying? <span className="text-rose-500">*</span>
              </label>
              <select
                id="payment-person"
                name="paymentPerson"
                value={personId}
                onChange={(event) => handlePersonChange(event.target.value)}
                disabled={submitting}
                aria-invalid={Boolean(errors.personId)}
                className={cn(
                  SELECT_CLASSES,
                  errors.personId ? "border-rose-300" : "border-slate-200",
                )}
              >
                {eligiblePeople.map((person) => (
                  <option key={person.id} value={person.id}>
                    {person.name} — you owe {formatINR(person.balance)}
                  </option>
                ))}
              </select>
              {errors.personId && (
                <p role="alert" className="mt-1.5 text-xs font-medium text-rose-600">
                  {errors.personId}
                </p>
              )}
            </div>

            <div>
              <Input
                id="payment-amount"
                name="paymentAmount"
                type="number"
                inputMode="decimal"
                min={0.01}
                step="0.01"
                label="Amount (₹)"
                placeholder="0"
                value={amount}
                onChange={(event) => {
                  setAmount(event.target.value);
                  if (errors.amount) setErrors((current) => ({ ...current, amount: undefined }));
                }}
                error={errors.amount}
                disabled={submitting}
              />
              {selectedPerson && !errors.amount && (
                <p className="mt-1.5 text-xs text-slate-400">
                  You currently owe {selectedPerson.name} {formatINR(outstanding)}. You can pay up
                  to that amount.
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="payment-method"
                className="mb-1.5 block text-sm font-medium text-slate-700"
              >
                Payment method <span className="text-rose-500">*</span>
              </label>
              <select
                id="payment-method"
                name="paymentMethod"
                value={method}
                onChange={(event) => {
                  const value = event.target.value;
                  if (isPaymentMethod(value)) setMethod(value);
                  if (errors.method) setErrors((current) => ({ ...current, method: undefined }));
                }}
                disabled={submitting}
                className={cn(
                  SELECT_CLASSES,
                  errors.method ? "border-rose-300" : "border-slate-200",
                )}
              >
                {PAYMENT_METHOD_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
              {errors.method ? (
                <p role="alert" className="mt-1.5 text-xs font-medium text-rose-600">
                  {errors.method}
                </p>
              ) : (
                <p className="mt-1.5 text-xs text-slate-400">
                  {selectedMethod?.description}
                </p>
              )}
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between gap-3">
                <label
                  htmlFor="payment-note"
                  className="text-sm font-medium text-slate-700"
                >
                  Note (optional)
                </label>
                <span className="text-[11px] font-medium text-slate-400">
                  {note.length}/{MAX_NOTE_LENGTH}
                </span>
              </div>
              <textarea
                id="payment-note"
                name="paymentNote"
                rows={2}
                maxLength={MAX_NOTE_LENGTH}
                value={note}
                onChange={(event) => {
                  setNote(event.target.value);
                  if (errors.note) setErrors((current) => ({ ...current, note: undefined }));
                }}
                disabled={submitting}
                placeholder="e.g. Settling the Goa trip share"
                className={cn(
                  TEXTAREA_CLASSES,
                  errors.note ? "border-rose-300" : "border-slate-200",
                )}
              />
              {errors.note && (
                <p role="alert" className="mt-1.5 text-xs font-medium text-rose-600">
                  {errors.note}
                </p>
              )}
            </div>

            {errors.form && (
              <p
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700"
              >
                {errors.form}
              </p>
            )}

            <p className="flex items-start gap-2 rounded-2xl bg-[#F7F9FC] px-4 py-3 text-xs leading-5 text-slate-500">
              <Info size={15} className="mt-0.5 shrink-0 text-sky-600" aria-hidden="true" />
              A payment goes through only when the backend confirms it. Otherwise, it is saved as a
              Preview only record and no money is sent.
            </p>
          </div>

          <div className="mt-5 flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={handleClose}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="md" disabled={submitting}>
              <span className="inline-flex items-center gap-2">
                Review payment
                <ArrowRight size={15} aria-hidden="true" />
              </span>
            </Button>
          </div>
        </form>
      )}
    </SettlementModal>
  );
}

export type { MakePaymentModalProps };
