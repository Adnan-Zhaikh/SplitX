"use client";

import { useMemo, useState } from "react";
import {
  ChevronRight,
  History,
  Info,
  RotateCcw,
  SearchX,
} from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import { SettlementAvatar } from "./SettlementAvatar";
import { SettlementModal } from "./SettlementModal";
import type {
  SettlementRecord,
  SettlementStatus,
} from "./types";
import {
  cn,
  DIRECTION_META,
  formatHistoryAmount,
  formatRecordDate,
  getHistoryAmountClass,
  PAYMENT_METHOD_LABELS,
  SELECT_CLASSES,
  SETTLEMENT_STATUS_META,
} from "./utils";

type StatusFilter = "all" | SettlementStatus;
type DateFilter = "all" | "7d" | "30d";

interface SettlementHistoryProps {
  history: SettlementRecord[];
  isDemo?: boolean;
  className?: string;
}

const STATUS_OPTIONS: Array<{ value: StatusFilter; label: string }> = [
  { value: "all", label: "All statuses" },
  { value: "completed", label: "Completed" },
  { value: "pending", label: "Pending" },
  { value: "preview", label: "Preview only" },
];

const DATE_OPTIONS: Array<{ value: DateFilter; label: string }> = [
  { value: "all", label: "All time" },
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
];

const DAY_MS = 24 * 60 * 60 * 1000;

function StatusBadge({ status }: { status: SettlementStatus }) {
  const meta = SETTLEMENT_STATUS_META[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-[10px] font-bold ring-1",
        meta.className,
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", meta.dotClassName)} aria-hidden="true" />
      {meta.label}
    </span>
  );
}

function getDirectionSentence(record: SettlementRecord): string {
  if (record.direction === "received") {
    return `You received this payment from ${record.personName}.`;
  }
  if (record.direction === "paid") {
    return `You sent this payment to ${record.personName}.`;
  }
  return `You requested this payment from ${record.personName}.`;
}

export function SettlementHistory({
  history,
  isDemo = false,
  className,
}: SettlementHistoryProps) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [dateFilter, setDateFilter] = useState<DateFilter>("all");
  const [selectedRecord, setSelectedRecord] = useState<SettlementRecord | null>(null);

  const filtersActive =
    query.trim().length > 0 || statusFilter !== "all" || dateFilter !== "all";

  const clearFilters = () => {
    setQuery("");
    setStatusFilter("all");
    setDateFilter("all");
  };

  const filteredHistory = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const now = Date.now();
    const cutoff =
      dateFilter === "7d"
        ? now - 7 * DAY_MS
        : dateFilter === "30d"
          ? now - 30 * DAY_MS
          : null;

    return history.filter((record) => {
      if (statusFilter !== "all" && record.status !== statusFilter) return false;

      if (cutoff !== null) {
        const createdAt = new Date(record.createdAt).getTime();
        if (!Number.isFinite(createdAt) || createdAt < cutoff) return false;
      }

      if (!needle) return true;

      const searchable = [
        record.personName,
        record.reference,
        record.note ?? "",
        DIRECTION_META[record.direction].label,
        record.method ? PAYMENT_METHOD_LABELS[record.method] : "",
      ]
        .join(" ")
        .toLowerCase();

      return searchable.includes(needle);
    });
  }, [history, query, statusFilter, dateFilter]);

  const selectedDate = selectedRecord ? formatRecordDate(selectedRecord.createdAt) : null;

  return (
    <>
      <section
        aria-labelledby="settlement-history-heading"
        className={cn(
          "rounded-[26px] border border-slate-200/80 bg-white p-5 shadow-[0_18px_40px_-32px_rgba(15,35,75,0.45)] sm:p-6",
          className,
        )}
      >
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-3">
            <span
              className="mt-0.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600 ring-1 ring-emerald-100"
              aria-hidden="true"
            >
              <History size={20} strokeWidth={2.1} />
            </span>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h2
                  id="settlement-history-heading"
                  className="text-xl font-bold tracking-[-0.02em] text-[#0B1F4A]"
                >
                  Settlement History
                </h2>
                <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-slate-100 px-2 text-[11px] font-bold text-slate-600">
                  {history.length}
                </span>
                {isDemo && (
                  <span className="rounded-full bg-sky-50 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.08em] text-sky-700 ring-1 ring-sky-100">
                    Preview data
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm text-slate-500">
                Every payment and request, with a clear record you can check later.
              </p>
            </div>
          </div>
        </div>

        <div className="mt-5 grid gap-3 md:grid-cols-[minmax(0,1fr)_180px_180px] md:items-start">
          <Input
            id="settlement-history-search"
            name="settlementHistorySearch"
            type="search"
            label="Search history"
            placeholder="Search by name, reference or note"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />

          <div>
            <label
              htmlFor="settlement-history-status"
              className="mb-1.5 block text-sm font-medium text-slate-700"
            >
              Status
            </label>
            <select
              id="settlement-history-status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as StatusFilter)}
              className={SELECT_CLASSES}
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="settlement-history-date"
              className="mb-1.5 block text-sm font-medium text-slate-700"
            >
              Date
            </label>
            <select
              id="settlement-history-date"
              value={dateFilter}
              onChange={(event) => setDateFilter(event.target.value as DateFilter)}
              className={SELECT_CLASSES}
            >
              {DATE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-medium text-slate-400" aria-live="polite">
            Showing {filteredHistory.length} of {history.length}{" "}
            {history.length === 1 ? "settlement" : "settlements"}
          </p>
          {filtersActive && (
            <button
              type="button"
              onClick={clearFilters}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-emerald-700 transition-colors hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
            >
              <RotateCcw size={12} aria-hidden="true" />
              Clear filters
            </button>
          )}
        </div>

        {filteredHistory.length === 0 ? (
          <div className="mt-4 flex flex-col items-center justify-center rounded-[22px] border border-dashed border-slate-200 bg-slate-50/60 px-6 py-10 text-center">
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-slate-400 shadow-sm ring-1 ring-slate-200/70">
              <SearchX size={24} aria-hidden="true" />
            </span>
            <h3 className="mt-4 text-base font-bold text-[#0B1F4A]">
              {history.length === 0 ? "No settlements yet" : "No matching settlements"}
            </h3>
            <p className="mt-1 max-w-md text-sm leading-6 text-slate-500">
              {history.length === 0
                ? "Payments, requests and settled balances will appear here once you record them."
                : "Try a different name, status or date range. Clearing the filters shows every record again."}
            </p>
            {filtersActive && (
              <Button type="button" variant="secondary" size="sm" className="mt-4" onClick={clearFilters}>
                <span className="inline-flex items-center gap-1.5">
                  <RotateCcw size={13} aria-hidden="true" />
                  Clear filters
                </span>
              </Button>
            )}
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto rounded-[22px] border border-slate-100">
            <table className="relative w-full min-w-[880px] border-collapse text-left">
              <thead>
                <tr className="bg-slate-50/80 text-[10px] font-bold uppercase tracking-[0.12em] text-slate-400">
                  <th scope="col" className="px-4 py-3.5">Person</th>
                  <th scope="col" className="px-4 py-3.5">Type</th>
                  <th scope="col" className="px-4 py-3.5">Amount</th>
                  <th scope="col" className="px-4 py-3.5">Date</th>
                  <th scope="col" className="px-4 py-3.5">Status</th>
                  <th scope="col" className="px-4 py-3.5">Reference</th>
                  <th scope="col" className="px-4 py-3.5 text-right">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredHistory.map((record) => {
                  const date = formatRecordDate(record.createdAt);
                  const direction = DIRECTION_META[record.direction];

                  return (
                    <tr key={record.id} className="align-middle transition-colors hover:bg-slate-50/60">
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <SettlementAvatar
                            name={record.personName}
                            avatarUrl={record.personAvatarUrl}
                            color={record.personColor}
                            size="sm"
                            className="ring-1 ring-slate-100"
                          />
                          <span className="text-sm font-semibold text-[#0B1F4A]">
                            {record.personName}
                          </span>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <p className="text-xs font-semibold text-slate-600">{direction.label}</p>
                        {record.method && (
                          <p className="mt-0.5 text-[11px] text-slate-400">
                            {PAYMENT_METHOD_LABELS[record.method]}
                          </p>
                        )}
                      </td>
                      <td
                        className={cn(
                          "whitespace-nowrap px-4 py-3.5 text-sm font-bold tabular-nums",
                          getHistoryAmountClass(record.direction),
                        )}
                      >
                        {formatHistoryAmount(record)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <p className="text-xs font-semibold text-slate-600">{date.date}</p>
                        <p className="mt-0.5 text-[11px] text-slate-400">{date.time}</p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <StatusBadge status={record.status} />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <span className="rounded-lg bg-slate-50 px-2 py-1 font-mono text-[10px] font-semibold text-slate-500 ring-1 ring-slate-200/70">
                          {record.reference}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-right">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => setSelectedRecord(record)}
                          aria-label={`View details for ${record.personName} settlement ${record.reference}`}
                        >
                          <span className="inline-flex items-center gap-1">
                            Details
                            <ChevronRight size={14} aria-hidden="true" />
                          </span>
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <SettlementModal
        open={Boolean(selectedRecord)}
        onClose={() => setSelectedRecord(null)}
        title="Settlement Details"
        size="md"
      >
        {selectedRecord && selectedDate && (
          <div>
            <div className="flex items-start gap-4">
              <SettlementAvatar
                name={selectedRecord.personName}
                avatarUrl={selectedRecord.personAvatarUrl}
                color={selectedRecord.personColor}
                size="lg"
              />
              <div className="min-w-0 flex-1">
                <h3 className="truncate text-lg font-bold tracking-[-0.02em] text-[#0B1F4A]">
                  {selectedRecord.personName}
                </h3>
                <p className="mt-0.5 text-sm text-slate-500">
                  {DIRECTION_META[selectedRecord.direction].label}
                </p>
              </div>
              <StatusBadge status={selectedRecord.status} />
            </div>

            <div className="mt-5 rounded-[22px] border border-slate-200/80 bg-[#F7F9FC] p-4 sm:p-5">
              <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-slate-400">
                Amount
              </p>
              <p
                className={cn(
                  "mt-1.5 text-3xl font-bold tracking-[-0.03em] tabular-nums",
                  getHistoryAmountClass(selectedRecord.direction),
                )}
              >
                {formatHistoryAmount(selectedRecord)}
              </p>
              <p className="mt-2 text-xs leading-5 text-slate-500">
                {getDirectionSentence(selectedRecord)}
              </p>
            </div>

            {selectedRecord.status === "preview" && (
              <p className="mt-3 flex items-start gap-2 rounded-2xl border border-sky-100 bg-sky-50/70 px-4 py-3 text-xs leading-5 text-sky-800">
                <Info size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
                This entry was created in preview mode. No real payment or request was processed.
              </p>
            )}

            <dl className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border border-slate-100 bg-white p-3.5">
                <dt className="text-[10px] font-bold uppercase tracking-[0.1em] text-slate-400">
                  Date &amp; time
                </dt>
                <dd className="mt-1 text-sm font-semibold text-[#0B1F4A]">
                  {selectedDate.date}
                </dd>
                <dd className="mt-0.5 text-xs text-slate-500">{selectedDate.time}</dd>
              </div>

              <div className="rounded-2xl border border-slate-100 bg-white p-3.5">
                <dt className="text-[10px] font-bold uppercase tracking-[0.1em] text-slate-400">
                  Payment method
                </dt>
                <dd className="mt-1 text-sm font-semibold text-[#0B1F4A]">
                  {selectedRecord.method
                    ? PAYMENT_METHOD_LABELS[selectedRecord.method]
                    : selectedRecord.direction === "requested"
                      ? "Not applicable"
                      : "Not specified"}
                </dd>
              </div>

              <div className="rounded-2xl border border-slate-100 bg-white p-3.5">
                <dt className="text-[10px] font-bold uppercase tracking-[0.1em] text-slate-400">
                  Transaction reference
                </dt>
                <dd className="mt-1 break-all font-mono text-sm font-semibold text-[#0B1F4A]">
                  {selectedRecord.reference}
                </dd>
              </div>

              <div className="rounded-2xl border border-slate-100 bg-white p-3.5">
                <dt className="text-[10px] font-bold uppercase tracking-[0.1em] text-slate-400">
                  Payment status
                </dt>
                <dd className="mt-1.5">
                  <StatusBadge status={selectedRecord.status} />
                </dd>
              </div>
            </dl>

            {selectedRecord.note && (
              <div className="mt-3 rounded-2xl border border-slate-100 bg-white p-3.5">
                <p className="text-[10px] font-bold uppercase tracking-[0.1em] text-slate-400">
                  Note
                </p>
                <p className="mt-1.5 text-sm leading-6 text-slate-600">{selectedRecord.note}</p>
              </div>
            )}

            <div className="mt-5 flex justify-end border-t border-slate-100 pt-4">
              <Button
                type="button"
                variant="secondary"
                size="md"
                onClick={() => setSelectedRecord(null)}
              >
                Close
              </Button>
            </div>
          </div>
        )}
      </SettlementModal>
    </>
  );
}

export type { SettlementHistoryProps };
