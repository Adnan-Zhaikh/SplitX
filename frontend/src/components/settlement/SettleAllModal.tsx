"use client";

import { useEffect, useState } from "react";
import { CheckCheck, CheckCircle2, Info, ShieldCheck } from "lucide-react";
import Button from "@/components/common/Button";
import Loader from "@/components/common/Loader";
import { SettlementAvatar } from "./SettlementAvatar";
import { SettlementModal } from "./SettlementModal";
import type { ToastTone } from "./Toast";
import type {
  DataSource,
  PersonBalance,
  SettlementRecord,
  Sourced,
} from "./types";
import { cn, formatINR, formatSignedINR } from "./utils";

interface SettleAllModalProps {
  open: boolean;
  onClose: () => void;
  balances: PersonBalance[];
  isDemo: boolean;
  onSettleAll: (outstanding: PersonBalance[]) => Promise<Sourced<SettlementRecord[]>>;
  onNotify?: (message: string, tone?: ToastTone) => void;
}

export function SettleAllModal({
  open,
  onClose,
  balances,
  isDemo,
  onSettleAll,
  onNotify,
}: SettleAllModalProps) {
  const outstanding = balances.filter((person) => person.balance !== 0);
  const totalReceiving = outstanding.reduce(
    (sum, person) => sum + (person.balance > 0 ? person.balance : 0),
    0,
  );
  const totalPaying = outstanding.reduce(
    (sum, person) => sum + (person.balance < 0 ? Math.abs(person.balance) : 0),
    0,
  );

  const [step, setStep] = useState<"confirm" | "success">("confirm");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [records, setRecords] = useState<SettlementRecord[]>([]);
  const [source, setSource] = useState<DataSource>("mock");

  useEffect(() => {
    if (!open) return;
    setStep("confirm");
    setSubmitting(false);
    setError(null);
    setRecords([]);
    setSource("mock");
  }, [open]);

  const handleConfirm = async () => {
    if (submitting || outstanding.length === 0) return;

    const snapshot = outstanding;
    setSubmitting(true);
    setError(null);

    try {
      const response = await onSettleAll(snapshot);
      setRecords(response.data);
      setSource(response.source);
      setStep("success");

      if (response.source === "api") {
        onNotify?.(
          `All ${snapshot.length} outstanding ${snapshot.length === 1 ? "balance was" : "balances were"} settled.`,
          "success",
        );
      } else {
        onNotify?.(
          `All ${snapshot.length} ${snapshot.length === 1 ? "balance was" : "balances were"} cleared in preview mode. No real payments were sent.`,
          "info",
        );
      }
    } catch (caught) {
      setError(
        caught instanceof Error && caught.message
          ? caught.message
          : "Could not settle the balances right now. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleClose = () => {
    if (submitting) return;
    onClose();
  };

  return (
    <SettlementModal open={open} onClose={handleClose} title="Settle All Balances" size="lg">
      {step === "success" ? (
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
            {source === "api" ? "All settled up" : "Balances cleared in preview mode"}
          </h3>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
            {source === "api"
              ? `${records.length} ${records.length === 1 ? "balance was" : "balances were"} settled and added to your history.`
              : `${records.length} ${records.length === 1 ? "balance was" : "balances were"} cleared on this page only. No real payments were sent.`}
          </p>

          <div className="mt-5 rounded-[22px] border border-slate-200/80 bg-[#F7F9FC] p-4 text-left">
            <ul className="divide-y divide-slate-200/70">
              {records.map((record) => (
                <li key={record.id} className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0">
                  <SettlementAvatar
                    name={record.personName}
                    avatarUrl={record.personAvatarUrl}
                    color={record.personColor}
                    size="sm"
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-[#0B1F4B]">
                      {record.personName}
                    </p>
                    <p className="truncate font-mono text-[10px] text-slate-400">
                      {record.reference}
                    </p>
                  </div>
                  <p
                    className={cn(
                      "shrink-0 text-sm font-bold tabular-nums",
                      record.direction === "received" ? "text-emerald-600" : "text-rose-600",
                    )}
                  >
                    {formatSignedINR(record.direction === "received" ? record.amount : -record.amount)}
                  </p>
                </li>
              ))}
            </ul>
          </div>

          {source === "mock" && (
            <p className="mt-3 flex items-start gap-2 rounded-2xl border border-sky-100 bg-sky-50/70 px-4 py-3 text-left text-xs leading-5 text-sky-800">
              <Info size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
              Preview mode: the backend is unavailable. New history entries are marked Preview
              only, and no payment was processed.
            </p>
          )}

          <Button type="button" variant="primary" size="md" className="mt-5 w-full" onClick={handleClose}>
            Done
          </Button>
        </div>
      ) : outstanding.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-[24px] border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <ShieldCheck size={24} aria-hidden="true" />
          </span>
          <h3 className="mt-4 text-base font-bold text-[#0B1F4B]">Nothing to settle</h3>
          <p className="mt-1 max-w-sm text-sm leading-6 text-slate-500">
            Every balance is already clear. There is nothing pending for you to confirm.
          </p>
          <Button type="button" variant="secondary" size="md" className="mt-5" onClick={handleClose}>
            Close
          </Button>
        </div>
      ) : (
        <div>
          <p className="text-sm leading-6 text-slate-500">
            You have {outstanding.length} outstanding{" "}
            {outstanding.length === 1 ? "balance" : "balances"}. Review every one before you
            confirm.
          </p>

          <ul className="mt-4 max-h-[260px] divide-y divide-slate-100 overflow-y-auto rounded-[22px] border border-slate-200/80 bg-[#F7F9FC] px-4">
            {outstanding.map((person) => {
              const owesYou = person.balance > 0;
              return (
                <li key={person.id} className="flex items-center gap-3 py-3.5">
                  <SettlementAvatar
                    name={person.name}
                    avatarUrl={person.avatarUrl}
                    color={person.color}
                    size="md"
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-bold text-[#0B1F4B]">{person.name}</p>
                    <p
                      className={cn(
                        "mt-0.5 text-xs font-semibold",
                        owesYou ? "text-emerald-700" : "text-rose-600",
                      )}
                    >
                      {owesYou ? "They owe you" : "You owe them"}
                    </p>
                  </div>
                  <p
                    className={cn(
                      "shrink-0 text-sm font-bold tabular-nums",
                      owesYou ? "text-emerald-600" : "text-rose-600",
                    )}
                  >
                    {formatSignedINR(person.balance)}
                  </p>
                </li>
              );
            })}
          </ul>

          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="rounded-2xl border border-emerald-100 bg-emerald-50/60 px-4 py-3">
              <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-emerald-700">
                You&apos;ll receive
              </p>
              <p className="mt-1 text-lg font-bold tabular-nums text-emerald-700">
                {totalReceiving > 0 ? `+${formatINR(totalReceiving)}` : formatINR(0)}
              </p>
            </div>
            <div className="rounded-2xl border border-rose-100 bg-rose-50/60 px-4 py-3">
              <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-rose-600">
                You&apos;ll pay
              </p>
              <p className="mt-1 text-lg font-bold tabular-nums text-rose-600">
                {totalPaying > 0 ? `-${formatINR(totalPaying)}` : formatINR(0)}
              </p>
            </div>
          </div>

          <p
            className={cn(
              "mt-3 flex items-start gap-2 rounded-2xl border px-4 py-3 text-xs leading-5",
              isDemo
                ? "border-amber-100 bg-amber-50/70 text-amber-800"
                : "border-sky-100 bg-sky-50/70 text-sky-800",
            )}
          >
            <Info size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
            {isDemo
              ? "Preview mode: no real payments are processed. Confirming clears these balances on this page only and adds Preview only entries to Settlement History."
              : "Confirming records a settlement for every outstanding balance. This action cannot be undone."}
          </p>

          {error && (
            <p
              role="alert"
              className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700"
            >
              {error}
            </p>
          )}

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
            <Button
              type="button"
              variant="primary"
              size="md"
              onClick={handleConfirm}
              disabled={submitting}
            >
              <span className="inline-flex items-center gap-2">
                {submitting ? <Loader size="sm" tone="inherit" /> : <CheckCheck size={16} aria-hidden="true" />}
                {submitting ? "Settling balances..." : "Confirm settlement"}
              </span>
            </Button>
          </div>
        </div>
      )}
    </SettlementModal>
  );
}

export type { SettleAllModalProps };
