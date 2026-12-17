"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  BellRing,
  CheckCircle2,
  Info,
  MessageSquareText,
  Send,
} from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Loader from "@/components/common/Loader";
import { SettlementAvatar } from "./SettlementAvatar";
import { SettlementModal } from "./SettlementModal";
import type { ToastTone } from "./Toast";
import type {
  DataSource,
  PersonBalance,
  RequestPaymentInput,
  SettlementRecord,
  Sourced,
} from "./types";
import {
  cn,
  formatINR,
  roundCurrency,
  SELECT_CLASSES,
  SETTLEMENT_STATUS_META,
  TEXTAREA_CLASSES,
} from "./utils";

interface RequestPaymentModalProps {
  open: boolean;
  onClose: () => void;
  balances: PersonBalance[];
  initialPersonId?: string | null;
  onRequest: (input: RequestPaymentInput) => Promise<Sourced<SettlementRecord>>;
  onNotify?: (message: string, tone?: ToastTone) => void;
}

interface RequestErrors {
  personId?: string;
  amount?: string;
  message?: string;
  form?: string;
}

const MAX_MESSAGE_LENGTH = 160;

export function RequestPaymentModal({
  open,
  onClose,
  balances,
  initialPersonId,
  onRequest,
  onNotify,
}: RequestPaymentModalProps) {
  const eligiblePeople = balances.filter((person) => person.balance > 0);

  const [step, setStep] = useState<"form" | "success">("form");
  const [personId, setPersonId] = useState("");
  const [amount, setAmount] = useState("");
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<RequestErrors>({});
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
    setAmount(preferredBalance ? String(preferredBalance.balance) : "");
    setMessage("");
    setErrors({});
    setSubmitting(false);
    setRecord(null);
    setSource("mock");
    // Reset only when the modal opens or its starting person changes.
    // Balance updates while the modal is open must not clear the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialPersonId]);

  const selectedPerson = eligiblePeople.find((person) => person.id === personId) ?? null;

  const handlePersonChange = (nextPersonId: string) => {
    setPersonId(nextPersonId);
    const nextPerson = eligiblePeople.find((person) => person.id === nextPersonId);
    if (nextPerson) setAmount(String(nextPerson.balance));
    setErrors((current) => ({ ...current, personId: undefined, amount: undefined }));
  };

  const validate = (): RequestErrors => {
    const nextErrors: RequestErrors = {};

    if (!selectedPerson) {
      nextErrors.personId = "Select a person who owes you.";
    }

    const numericAmount = Number(amount);
    if (!amount.trim()) {
      nextErrors.amount = "Enter an amount.";
    } else if (!Number.isFinite(numericAmount) || numericAmount <= 0) {
      nextErrors.amount = "Enter an amount greater than ₹0.";
    } else if (
      selectedPerson &&
      roundCurrency(numericAmount) > roundCurrency(selectedPerson.balance)
    ) {
      nextErrors.amount = `Amount cannot be more than ${formatINR(selectedPerson.balance)}.`;
    }

    if (message.trim().length > MAX_MESSAGE_LENGTH) {
      nextErrors.message = `Keep the message under ${MAX_MESSAGE_LENGTH} characters.`;
    }

    return nextErrors;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;

    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0 || !selectedPerson) return;

    setSubmitting(true);
    try {
      const response = await onRequest({
        person: selectedPerson,
        amount: roundCurrency(Number(amount)),
        message: message.trim() || undefined,
      });

      setRecord(response.data);
      setSource(response.source);
      setStep("success");

      if (response.source === "api") {
        onNotify?.(`Payment request sent to ${selectedPerson.name}.`, "success");
      } else {
        onNotify?.(
          `Payment request saved in preview mode. Nothing was sent to ${selectedPerson.name}.`,
          "info",
        );
      }
    } catch {
      setErrors({
        form: "Could not save the request right now. Check the details and try again.",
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
    <SettlementModal open={open} onClose={handleClose} title="Request Payment" size="lg">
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
            {source === "api" ? "Request sent" : "Request saved in preview"}
          </h3>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
            {source === "api"
              ? `Your payment request was sent to ${record.personName}.`
              : `This request is stored on this page only. No request was sent to ${record.personName}, and no money moved.`}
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
                <p className="mt-0.5 text-xs text-slate-500">Payment request</p>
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
              {record.note && (
                <div className="flex items-start justify-between gap-4">
                  <dt className="shrink-0 text-slate-500">Message</dt>
                  <dd className="text-right font-medium text-slate-700">{record.note}</dd>
                </div>
              )}
            </dl>
          </div>

          {source === "mock" && (
            <p className="mt-3 flex items-start gap-2 rounded-2xl border border-sky-100 bg-sky-50/70 px-4 py-3 text-left text-xs leading-5 text-sky-800">
              <Info size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
              Preview mode: the backend is unavailable. This entry is marked Preview only in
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
            <BellRing size={24} aria-hidden="true" />
          </span>
          <h3 className="mt-4 text-base font-bold text-[#0B1F4B]">Nobody owes you right now</h3>
          <p className="mt-1 max-w-sm text-sm leading-6 text-slate-500">
            When a friend owes you money, you can send them a payment request from here.
          </p>
          <Button type="button" variant="secondary" size="md" className="mt-5" onClick={handleClose}>
            Close
          </Button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate>
          <p className="text-sm leading-6 text-slate-500">
            Ask a friend to pay you back. Choose who owes you, then enter the amount.
          </p>

          <div className="mt-5 space-y-4">
            <div>
              <label
                htmlFor="request-person"
                className="mb-1.5 block text-sm font-medium text-slate-700"
              >
                Who owes you? <span className="text-rose-500">*</span>
              </label>
              <select
                id="request-person"
                name="requestPerson"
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
                    {person.name} — owes you {formatINR(person.balance)}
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
                id="request-amount"
                name="requestAmount"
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
                  {selectedPerson.name} currently owes you {formatINR(selectedPerson.balance)}. You
                  can request up to that amount.
                </p>
              )}
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between gap-3">
                <label
                  htmlFor="request-message"
                  className="flex items-center gap-1.5 text-sm font-medium text-slate-700"
                >
                  <MessageSquareText size={14} className="text-slate-400" aria-hidden="true" />
                  Message (optional)
                </label>
                <span className="text-[11px] font-medium text-slate-400">
                  {message.length}/{MAX_MESSAGE_LENGTH}
                </span>
              </div>
              <textarea
                id="request-message"
                name="requestMessage"
                rows={3}
                maxLength={MAX_MESSAGE_LENGTH}
                value={message}
                onChange={(event) => {
                  setMessage(event.target.value);
                  if (errors.message) setErrors((current) => ({ ...current, message: undefined }));
                }}
                disabled={submitting}
                placeholder="Hey! Could you settle your share when you get a chance?"
                className={cn(
                  TEXTAREA_CLASSES,
                  errors.message ? "border-rose-300" : "border-slate-200",
                )}
              />
              {errors.message && (
                <p role="alert" className="mt-1.5 text-xs font-medium text-rose-600">
                  {errors.message}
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
              If the backend is unavailable, the request is saved locally and marked Preview only.
              It is not sent to your friend.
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
                {submitting ? <Loader size="sm" tone="inherit" /> : <Send size={16} aria-hidden="true" />}
                {submitting ? "Saving request..." : "Send request"}
              </span>
            </Button>
          </div>
        </form>
      )}
    </SettlementModal>
  );
}

export type { RequestPaymentModalProps };
