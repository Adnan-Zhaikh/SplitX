"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  BellRing,
  CheckCircle2,
  CheckCheck,
  CreditCard,
  HandCoins,
  Info,
  ShieldCheck,
  Sparkles,
  Zap,
} from "lucide-react";
import Button from "@/components/common/Button";
import Loader from "@/components/common/Loader";
import { BalanceList } from "@/components/settlement/BalanceList";
import { OverallBalance } from "@/components/settlement/OverallBalance";
import { OwedAmount } from "@/components/settlement/OwedAmount";
import { OwesAmount } from "@/components/settlement/OwesAmount";
import { PaymentModal } from "@/components/settlement/PaymentModal";
import { SettleAllModal, type SettleAllResult } from "@/components/settlement/SettleAllModal";
import { SettlementCard } from "@/components/settlement/SettlementCard";
import { SettlementHistory } from "@/components/settlement/SettlementHistory";
import {
  cancelSettlement,
  completeSettlement,
  fetchSettlementSnapshot,
  makePayment,
  recordReceived,
  requestPayment,
} from "@/components/settlement/settlementApi";
import { ToastStack, type ToastItem, type ToastTone } from "@/components/settlement/Toast";
import type {
  MakePaymentInput,
  PaymentMethod,
  PersonBalance,
  RequestPaymentInput,
  SettlementRecord,
  SettlementSnapshot,
} from "@/components/settlement/types";
import { formatINR } from "@/components/settlement/utils";
import { useAuth } from "@/hooks/useAuth";

type ActiveModal = { kind: "none" } | { kind: "pay" | "request"; personId: string | null } | { kind: "settleAll" };

export default function SettlementPage() {
  const { user } = useAuth();
  const userId = user?.id ?? "";

  const [snapshot, setSnapshot] = useState<SettlementSnapshot | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [modal, setModal] = useState<ActiveModal>({ kind: "none" });
  const [personFilter, setPersonFilter] = useState<{ userId: string; name: string } | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const hasData = useRef(false);

  const pushToast = useCallback((message: string, tone: ToastTone = "success") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((current) => [...current, { id, message, tone }]);
    window.setTimeout(() => setToasts((current) => current.filter((t) => t.id !== id)), 5000);
  }, []);

  const dismissToast = useCallback((id: string) => setToasts((current) => current.filter((t) => t.id !== id)), []);

  const load = useCallback(async () => {
    if (!userId) return;
    try {
      const result = await fetchSettlementSnapshot(userId);
      hasData.current = true;
      setSnapshot(result);
      setLoadError(null);
    } catch (error) {
      if (!hasData.current) setLoadError(error instanceof Error ? error.message : "Couldn't load settlements.");
      else pushToast("Couldn't refresh settlements. Showing the last data.", "error");
    }
  }, [userId, pushToast]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loadError && !snapshot) {
    return (
      <div className="flex flex-col items-center gap-4 py-24 text-center">
        <p role="alert" className="text-slate-600">
          {loadError}
        </p>
        <Button
          onClick={() => {
            setLoadError(null);
            void load();
          }}
        >
          Try again
        </Button>
      </div>
    );
  }

  if (!snapshot) {
    return (
      <div className="flex justify-center py-24">
        <Loader size="lg" label="Loading settlements" />
      </div>
    );
  }

  const { summary, balances, history } = snapshot;
  const requestEligible = balances.filter((b) => b.balance > 0);
  const paymentEligible = balances.filter((b) => b.balance < 0);
  const outstanding = balances.filter((b) => b.balance !== 0);
  const allSettled = outstanding.length === 0;

  const openModal = (kind: "pay" | "request", person?: PersonBalance) => setModal({ kind, personId: person?.id ?? null });
  const closeModal = () => setModal({ kind: "none" });

  const handleViewPersonHistory = (person: PersonBalance) => {
    setPersonFilter({ userId: person.userId, name: person.name });
    document.getElementById("settlement-history")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  async function handleMakePayment(input: MakePaymentInput): Promise<SettlementRecord> {
    const record = await makePayment(input, userId);
    await load();
    pushToast(`Recorded ${formatINR(record.amount, record.currency)} paid to ${record.personName}.`);
    return record;
  }

  async function handleRequestPayment(input: RequestPaymentInput): Promise<SettlementRecord> {
    const record = await requestPayment(input, userId);
    await load();
    pushToast(`Requested ${formatINR(record.amount, record.currency)} from ${record.personName}.`);
    return record;
  }

  async function handleSettleAll(selected: PersonBalance[], method: PaymentMethod): Promise<SettleAllResult> {
    const result: SettleAllResult = { settled: 0, failed: [] };
    // One at a time: each recorded payment changes the balances the next one is checked against.
    for (const person of selected) {
      const amount = Math.abs(person.balance);
      try {
        if (person.balance < 0) await makePayment({ person, amount, method }, userId);
        else await recordReceived(person, amount, userId);
        result.settled += 1;
      } catch (error) {
        result.failed.push({ name: person.name, message: error instanceof Error ? error.message : "Failed." });
      }
    }
    await load();
    if (result.settled > 0) pushToast(`Settled ${result.settled} ${result.settled === 1 ? "balance" : "balances"}.`);
    return result;
  }

  async function handleComplete(record: SettlementRecord) {
    await completeSettlement(record.id, userId);
    await load();
    pushToast(record.direction === "received" ? "Marked as received." : "Marked as paid.");
  }

  async function handleCancel(record: SettlementRecord) {
    await cancelSettlement(record.id, userId);
    await load();
    pushToast("Request cancelled.", "info");
  }

  return (
    <>
      <div className="-mx-4 -mt-6 -mb-24 min-h-full bg-[#F6F8FB] pb-24 lg:-mx-8 lg:-mb-8 lg:pb-8">
        <div className="mx-auto w-full max-w-[1440px] px-4 pb-12 pt-6 sm:px-6 lg:px-8 lg:pb-14 lg:pt-8">
          <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
            <div className="min-w-0">
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-100 bg-white px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-emerald-700 shadow-[0_6px_18px_-12px_rgba(15,159,110,0.65)]">
                <span className="relative flex h-2 w-2" aria-hidden="true">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-70" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
                </span>
                Settlement centre
              </div>
              <h1 className="mt-4 text-[32px] font-bold leading-tight tracking-[-0.035em] text-[#0B1B3F] sm:text-[38px]">
                Settlement
              </h1>
              <p className="mt-2 max-w-2xl text-[15px] leading-6 text-slate-500">
                Settle up your balances and keep things fair!
              </p>
            </div>

            <div className="hidden items-center gap-2.5 rounded-2xl border border-slate-200/70 bg-white/80 px-4 py-3 text-xs font-medium text-slate-500 shadow-[0_16px_40px_-30px_rgba(15,35,75,0.45)] backdrop-blur sm:flex">
              <span
                className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 ring-1 ring-emerald-100"
                aria-hidden="true"
              >
                <ShieldCheck size={16} />
              </span>
              <span>
                Payments are recorded, not sent
                <span className="block text-[11px] text-slate-400">SplitX never moves money for you.</span>
              </span>
            </div>
          </header>

          <div className="mt-7 grid grid-cols-1 gap-5 xl:grid-cols-12">
            <OverallBalance
              balance={summary.netBalance}
              currency={summary.currency}
              otherCurrencies={summary.otherCurrencies}
              className="xl:col-span-7"
            />
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:col-span-5 xl:grid-cols-1">
              <OwedAmount amount={summary.totalOwed} count={summary.owedByCount} currency={summary.currency} />
              <OwesAmount amount={summary.totalOwes} count={summary.owesToCount} currency={summary.currency} />
            </div>
          </div>

          <div className="mt-7 grid grid-cols-1 gap-6 xl:grid-cols-12 xl:gap-7">
            <div className="min-w-0 space-y-6 xl:col-span-8">
              <BalanceList
                balances={balances}
                onRequestPayment={(person) => openModal("request", person)}
                onMakePayment={(person) => openModal("pay", person)}
                onViewHistory={handleViewPersonHistory}
              />

              <section
                aria-labelledby="settlement-options-heading"
                className="rounded-[26px] border border-slate-200/80 bg-white p-5 shadow-[0_18px_40px_-32px_rgba(15,35,75,0.45)] sm:p-6"
              >
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h2
                      id="settlement-options-heading"
                      className="text-xl font-bold tracking-[-0.02em] text-[#0B1F4A]"
                    >
                      Settlement Options
                    </h2>
                    <p className="mt-1 text-sm text-slate-500">
                      Request a payment or pay someone back in a few clicks.
                    </p>
                  </div>
                  <span
                    className="hidden h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#F2FBF7] text-[#0F9F6E] ring-1 ring-emerald-100 sm:flex"
                    aria-hidden="true"
                  >
                    <Sparkles size={18} />
                  </span>
                </div>

                <div className="mt-5 grid gap-4 md:grid-cols-2">
                  <SettlementCard
                    tone="request"
                    icon={BellRing}
                    title="Request Payment"
                    description="Create a pending request for a friend who owes you. Mark it as received once they pay."
                    actionLabel="Request payment"
                    footnote={
                      requestEligible.length > 0
                        ? `${requestEligible.length} ${requestEligible.length === 1 ? "person" : "people"} can pay you`
                        : "No one owes you right now"
                    }
                    onOpen={() => openModal("request")}
                    disabled={requestEligible.length === 0}
                  />

                  <SettlementCard
                    tone="payment"
                    icon={CreditCard}
                    title="Record Payment"
                    description="Log a payment you made to someone you owe. Your balance updates straight away."
                    actionLabel="Record payment"
                    footnote={
                      paymentEligible.length > 0
                        ? `${paymentEligible.length} ${paymentEligible.length === 1 ? "person" : "people"} to pay`
                        : "You don't owe anyone"
                    }
                    onOpen={() => openModal("pay")}
                    disabled={paymentEligible.length === 0}
                  />
                </div>
              </section>
            </div>

            <aside className="min-w-0 xl:col-span-4">
              <section
                aria-labelledby="settle-all-heading"
                className="relative isolate overflow-hidden rounded-[28px] bg-gradient-to-br from-[#0B1F4B] via-[#102A63] to-[#183D80] p-6 text-white shadow-[0_26px_55px_-28px_rgba(11,31,75,0.75)] xl:sticky xl:top-24 sm:p-7"
              >
                <div
                  className="pointer-events-none absolute -right-16 -top-20 -z-10 h-56 w-56 rounded-full bg-emerald-400/25 blur-3xl"
                  aria-hidden="true"
                />
                <div
                  className="pointer-events-none absolute -bottom-20 left-8 -z-10 h-44 w-44 rounded-full bg-[#6D4AD8]/25 blur-3xl"
                  aria-hidden="true"
                />

                <div className="relative">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.12em] text-emerald-200 ring-1 ring-white/10">
                        <Zap size={12} aria-hidden="true" />
                        Quick action
                      </span>
                      <h2
                        id="settle-all-heading"
                        className="mt-4 text-2xl font-bold tracking-[-0.025em]"
                      >
                        Settle All Balances
                      </h2>
                      <p className="mt-2 text-sm leading-6 text-white/65">
                        Clear every outstanding balance in one go. You stay in control until you
                        confirm.
                      </p>
                    </div>
                    <span
                      className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-white ring-1 ring-white/15"
                      aria-hidden="true"
                    >
                      <HandCoins size={22} strokeWidth={2} />
                    </span>
                  </div>

                  <dl className="mt-6 space-y-3 rounded-2xl bg-white/[0.07] p-4 ring-1 ring-white/10">
                    <div className="flex items-center justify-between gap-3 text-sm">
                      <dt className="text-white/65">People with open balances</dt>
                      <dd className="font-bold tabular-nums text-white">{outstanding.length}</dd>
                    </div>
                    <div className="flex items-center justify-between gap-3 border-t border-white/10 pt-3 text-sm">
                      <dt className="text-white/65">You&apos;ll receive</dt>
                      <dd
                        className={
                          summary.totalOwed > 0
                            ? "font-bold tabular-nums text-emerald-300"
                            : "font-bold tabular-nums text-white/50"
                        }
                      >
                        {summary.totalOwed > 0 ? `+${formatINR(summary.totalOwed, summary.currency)}` : formatINR(0, summary.currency)}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-3 border-t border-white/10 pt-3 text-sm">
                      <dt className="text-white/65">You&apos;ll pay</dt>
                      <dd
                        className={
                          summary.totalOwes > 0
                            ? "font-bold tabular-nums text-rose-200"
                            : "font-bold tabular-nums text-white/50"
                        }
                      >
                        {summary.totalOwes > 0 ? `-${formatINR(summary.totalOwes, summary.currency)}` : formatINR(0, summary.currency)}
                      </dd>
                    </div>
                  </dl>

                  <Button
                    type="button"
                    variant="primary"
                    size="lg"
                    className="mt-5 w-full"
                    onClick={() => setModal({ kind: "settleAll" })}
                    disabled={allSettled}
                  >
                    <span className="inline-flex items-center gap-2">
                      {allSettled ? (
                        <CheckCircle2 size={18} aria-hidden="true" />
                      ) : (
                        <CheckCheck size={18} aria-hidden="true" />
                      )}
                      {allSettled ? "All settled up" : "Settle All Balances"}
                    </span>
                  </Button>

                  <p className="mt-3 text-center text-[11px] leading-5 text-white/50">
                    {allSettled
                      ? "No outstanding balances remain. New expenses will appear here."
                      : "You choose which balances to include."}
                  </p>

                  <div className="mt-5 flex items-start gap-2 border-t border-white/10 pt-4 text-[11px] leading-5 text-white/55">
                    <Info size={14} className="mt-0.5 shrink-0 text-emerald-300" aria-hidden="true" />
                    Settling records the payments in your groups. Make sure the money has actually changed hands.
                  </div>
                </div>
              </section>
            </aside>
          </div>

          <div className="scroll-mt-24">
            <SettlementHistory
              history={history}
              personFilter={personFilter}
              onClearPersonFilter={() => setPersonFilter(null)}
              onComplete={handleComplete}
              onCancel={handleCancel}
              className="mt-6"
            />
          </div>
        </div>
      </div>

      <PaymentModal
        mode="request"
        open={modal.kind === "request"}
        onClose={closeModal}
        people={requestEligible}
        initialPersonId={modal.kind === "request" ? modal.personId : null}
        onSubmit={handleRequestPayment}
      />
      <PaymentModal
        mode="pay"
        open={modal.kind === "pay"}
        onClose={closeModal}
        people={paymentEligible}
        initialPersonId={modal.kind === "pay" ? modal.personId : null}
        onSubmit={handleMakePayment}
      />
      <SettleAllModal open={modal.kind === "settleAll"} onClose={closeModal} balances={balances} onSettle={handleSettleAll} />
      <ToastStack toasts={toasts} onDismiss={dismissToast} />
    </>
  );
}
