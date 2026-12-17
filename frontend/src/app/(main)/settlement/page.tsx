"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
} from "react";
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
import { BalanceList } from "@/components/settlement/BalanceList";
import { MakePaymentModal } from "@/components/settlement/MakePaymentModal";
import { OverallBalance } from "@/components/settlement/OverallBalance";
import { OwedAmount } from "@/components/settlement/OwedAmount";
import { OwesAmount } from "@/components/settlement/OwesAmount";
import { RequestPaymentModal } from "@/components/settlement/RequestPaymentModal";
import { SettleAllModal } from "@/components/settlement/SettleAllModal";
import { SettlementCard } from "@/components/settlement/SettlementCard";
import { SettlementHistory } from "@/components/settlement/SettlementHistory";
import {
  fetchSettlementSnapshot,
  makePayment as makePaymentRequest,
  requestPayment as requestPaymentRequest,
  settleAllBalances,
} from "@/components/settlement/settlementApi";
import {
  createInitialSettlementState,
  settlementReducer,
} from "@/components/settlement/settlementReducer";
import {
  ToastStack,
  type ToastItem,
  type ToastTone,
} from "@/components/settlement/Toast";
import type {
  DataSource,
  MakePaymentInput,
  PersonBalance,
  RequestPaymentInput,
} from "@/components/settlement/types";
import { formatINR } from "@/components/settlement/utils";

export default function SettlementPage() {
  const [state, dispatch] = useReducer(
    settlementReducer,
    undefined,
    createInitialSettlementState,
  );

  // The sample workspace renders immediately. A backend snapshot replaces it if available.
  const [dataSource, setDataSource] = useState<DataSource>("mock");
  const hasLocalChangesRef = useRef(false);
  const settleAllInFlightRef = useRef(false);

  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [requestOpen, setRequestOpen] = useState(false);
  const [requestPersonId, setRequestPersonId] = useState<string | null>(null);
  const [paymentOpen, setPaymentOpen] = useState(false);
  const [paymentPersonId, setPaymentPersonId] = useState<string | null>(null);
  const [settleAllOpen, setSettleAllOpen] = useState(false);

  const pushToast = useCallback((message: string, tone: ToastTone = "success") => {
    const id = `toast_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
    setToasts((current) => [...current.slice(-2), { id, message, tone }]);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  useEffect(() => {
    let active = true;

    fetchSettlementSnapshot()
      .then((result) => {
        if (!active || hasLocalChangesRef.current) return;
        dispatch({ type: "hydrate", snapshot: result.data });
        setDataSource(result.source);
      })
      .catch(() => {
        // The sample workspace is already on screen. Nothing else is needed here.
      });

    return () => {
      active = false;
    };
  }, []);

  const {
    requestEligible,
    paymentEligible,
    outstandingBalances,
    totalOwed,
    totalOwes,
    owedCount,
    owesCount,
  } = useMemo(() => {
    const requestPeople = state.balances.filter((person) => person.balance > 0);
    const paymentPeople = state.balances.filter((person) => person.balance < 0);
    const outstanding = state.balances.filter((person) => person.balance !== 0);
    const owedTotal = requestPeople.reduce((sum, person) => sum + person.balance, 0);
    const owesTotal = paymentPeople.reduce((sum, person) => sum + Math.abs(person.balance), 0);

    return {
      requestEligible: requestPeople,
      paymentEligible: paymentPeople,
      outstandingBalances: outstanding,
      totalOwed: owedTotal,
      totalOwes: owesTotal,
      owedCount: requestPeople.length,
      owesCount: paymentPeople.length,
    };
  }, [state.balances]);

  const allSettled = outstandingBalances.length === 0;

  const handleRequestPayment = useCallback(async (input: RequestPaymentInput) => {
    hasLocalChangesRef.current = true;
    const result = await requestPaymentRequest(input);
    dispatch({ type: "add_request", record: result.data });
    return result;
  }, []);

  const handleMakePayment = useCallback(async (input: MakePaymentInput) => {
    hasLocalChangesRef.current = true;
    const result = await makePaymentRequest(input);
    dispatch({
      type: "record_payment",
      record: result.data,
      amount: result.data.amount,
    });
    return result;
  }, []);

  const handleSettleAll = useCallback(async (outstanding: PersonBalance[]) => {
    if (settleAllInFlightRef.current) {
      throw new Error("A settlement is already in progress. Please wait for it to finish.");
    }
    if (outstanding.length === 0) {
      throw new Error("There are no outstanding balances to settle.");
    }

    settleAllInFlightRef.current = true;
    hasLocalChangesRef.current = true;

    try {
      const result = await settleAllBalances(outstanding);
      if (result.data.length === 0) {
        throw new Error("No settlements were recorded. Nothing changed.");
      }
      dispatch({ type: "settle_all", records: result.data });
      return result;
    } finally {
      settleAllInFlightRef.current = false;
    }
  }, []);

  const openRequestModal = (person?: PersonBalance) => {
    setRequestPersonId(person?.id ?? null);
    setRequestOpen(true);
  };

  const openPaymentModal = (person?: PersonBalance) => {
    setPaymentPersonId(person?.id ?? null);
    setPaymentOpen(true);
  };

  const handleViewPersonHistory = (person: PersonBalance) => {
    document.getElementById("settlement-history")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
    pushToast(`Showing settlement history. Search for "${person.name}" to filter by this person.`, "info");
  };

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
                {dataSource === "mock" ? "Preview workspace" : "Settlement centre"}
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
                You review every balance
                <span className="block text-[11px] text-slate-400">before a settlement is recorded.</span>
              </span>
            </div>
          </header>

          <div className="mt-7 grid grid-cols-1 gap-5 xl:grid-cols-12">
            <OverallBalance balance={state.overallBalance} className="xl:col-span-7" />
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:col-span-5 xl:grid-cols-1">
              <OwedAmount amount={totalOwed} count={owedCount} />
              <OwesAmount amount={totalOwes} count={owesCount} />
            </div>
          </div>

          <div className="mt-7 grid grid-cols-1 gap-6 xl:grid-cols-12 xl:gap-7">
            <div className="min-w-0 space-y-6 xl:col-span-8">
              <BalanceList
                balances={state.balances}
                onRequestPayment={openRequestModal}
                onMakePayment={openPaymentModal}
                onViewHistory={handleViewPersonHistory}
                isDemo={dataSource === "mock"}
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
                    description="Ask a friend who owes you to pay you back. Add a polite note and send one request."
                    actionLabel="Request payment"
                    footnote={
                      requestEligible.length > 0
                        ? `${requestEligible.length} ${requestEligible.length === 1 ? "person" : "people"} can pay you`
                        : "No one owes you right now"
                    }
                    onOpen={() => openRequestModal()}
                    disabled={requestEligible.length === 0}
                  />

                  <SettlementCard
                    tone="payment"
                    icon={CreditCard}
                    title="Make Payment"
                    description="Pay someone you owe, pick a payment method, then review everything before you confirm."
                    actionLabel="Make payment"
                    footnote={
                      paymentEligible.length > 0
                        ? `${paymentEligible.length} ${paymentEligible.length === 1 ? "person" : "people"} to pay`
                        : "You don't owe anyone"
                    }
                    onOpen={() => openPaymentModal()}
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
                      <dd className="font-bold tabular-nums text-white">{outstandingBalances.length}</dd>
                    </div>
                    <div className="flex items-center justify-between gap-3 border-t border-white/10 pt-3 text-sm">
                      <dt className="text-white/65">You&apos;ll receive</dt>
                      <dd
                        className={
                          totalOwed > 0
                            ? "font-bold tabular-nums text-emerald-300"
                            : "font-bold tabular-nums text-white/50"
                        }
                      >
                        {totalOwed > 0 ? `+${formatINR(totalOwed)}` : formatINR(0)}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-3 border-t border-white/10 pt-3 text-sm">
                      <dt className="text-white/65">You&apos;ll pay</dt>
                      <dd
                        className={
                          totalOwes > 0
                            ? "font-bold tabular-nums text-rose-200"
                            : "font-bold tabular-nums text-white/50"
                        }
                      >
                        {totalOwes > 0 ? `-${formatINR(totalOwes)}` : formatINR(0)}
                      </dd>
                    </div>
                  </dl>

                  <Button
                    type="button"
                    variant="primary"
                    size="lg"
                    className="mt-5 w-full"
                    onClick={() => setSettleAllOpen(true)}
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
                      : "You'll see every balance before you confirm."}
                  </p>

                  <div className="mt-5 flex items-start gap-2 border-t border-white/10 pt-4 text-[11px] leading-5 text-white/55">
                    <Info size={14} className="mt-0.5 shrink-0 text-emerald-300" aria-hidden="true" />
                    {dataSource === "mock"
                      ? "Preview mode is active. Clearing balances updates this page only and never sends money."
                      : "Confirmed settlements are sent to your SplitX backend."}
                  </div>
                </div>
              </section>
            </aside>
          </div>

          <div id="settlement-history" className="scroll-mt-24">
            <SettlementHistory
              history={state.history}
              isDemo={dataSource === "mock"}
              className="mt-6"
            />
          </div>
        </div>
      </div>

      <RequestPaymentModal
        open={requestOpen}
        onClose={() => setRequestOpen(false)}
        balances={state.balances}
        initialPersonId={requestPersonId}
        onRequest={handleRequestPayment}
        onNotify={pushToast}
      />

      <MakePaymentModal
        open={paymentOpen}
        onClose={() => setPaymentOpen(false)}
        balances={state.balances}
        initialPersonId={paymentPersonId}
        onPay={handleMakePayment}
        onNotify={pushToast}
      />

      <SettleAllModal
        open={settleAllOpen}
        onClose={() => setSettleAllOpen(false)}
        balances={state.balances}
        isDemo={dataSource === "mock"}
        onSettleAll={handleSettleAll}
        onNotify={pushToast}
      />

      <ToastStack toasts={toasts} onDismiss={dismissToast} />
    </>
  );
}
