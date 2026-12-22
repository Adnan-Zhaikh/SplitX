"use client";

import { useMemo, useState } from "react";
import { CheckCircle2, ChevronRight, History, SearchX, X, XCircle } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import { SettlementAvatar } from "./SettlementAvatar";
import { SettlementModal } from "./SettlementModal";
import type { SettlementRecord, SettlementStatus } from "./types";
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
  /** Limits the list to one person (set from "History" on a balance row). */
  personFilter?: { userId: string; name: string } | null;
  onClearPersonFilter?: () => void;
  onComplete: (record: SettlementRecord) => Promise<void>;
  onCancel: (record: SettlementRecord) => Promise<void>;
  className?: string;
}

const STATUS_OPTIONS: Array<{ value: StatusFilter; label: string }> = [
  { value: "all", label: "All statuses" },
  { value: "completed", label: "Completed" },
  { value: "pending", label: "Pending" },
  { value: "cancelled", label: "Cancelled" },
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

function titleFor(record: SettlementRecord): string {
  if (record.status === "pending") {
    return record.direction === "received"
      ? `Waiting for ${record.personName} to pay you`
      : `${record.personName} is waiting for your payment`;
  }
  return record.direction === "received"
    ? `${record.personName} paid you`
    : `You paid ${record.personName}`;
}

export function SettlementHistory({ history, personFilter, onClearPersonFilter, onComplete, onCancel, className }: SettlementHistoryProps) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [range, setRange] = useState<DateFilter>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [busy, setBusy] = useState<"complete" | "cancel" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const cutoff = range === "all" ? 0 : Date.now() - (range === "7d" ? 7 : 30) * DAY_MS;
    return history.filter((record) => {
      if (personFilter && record.personId !== personFilter.userId) return false;
      if (status !== "all" && record.status !== status) return false;
      if (cutoff && new Date(record.createdAt).getTime() < cutoff) return false;
      if (!needle) return true;
      return `${record.personName} ${record.groupName} ${record.reference} ${record.note ?? ""}`.toLowerCase().includes(needle);
    });
  }, [history, personFilter, query, status, range]);

  const selected = history.find((record) => record.id === selectedId) ?? null;

  async function run(kind: "complete" | "cancel", record: SettlementRecord) {
    setBusy(kind);
    setActionError(null);
    try {
      await (kind === "complete" ? onComplete(record) : onCancel(record));
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "That didn't work. Try again.");
    } finally {
      setBusy(null);
    }
  }

  const filtersActive = query.trim() !== "" || status !== "all" || range !== "all";

  return (
    <section
      id="settlement-history"
      aria-labelledby="settlement-history-heading"
      className={cn(
        "rounded-[26px] border border-slate-200/80 bg-white p-5 shadow-[0_18px_40px_-32px_rgba(15,35,75,0.45)] sm:p-6",
        className,
      )}
    >
      <div className="flex items-center gap-2.5">
        <h2 id="settlement-history-heading" className="text-xl font-bold tracking-[-0.02em] text-[#0B1F4A]">
          Settlement History
        </h2>
        <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-emerald-50 px-2 text-[11px] font-bold text-emerald-700 ring-1 ring-emerald-100">
          {history.length}
        </span>
      </div>
      <p className="mt-1 text-sm text-slate-500">Every payment and request across your groups.</p>

      {personFilter && (
        <p className="mt-4 inline-flex items-center gap-2 rounded-full bg-slate-100 py-1 pl-3 pr-1.5 text-xs font-semibold text-navy-900">
          Showing {personFilter.name}
          <button
            type="button"
            onClick={onClearPersonFilter}
            aria-label="Show everyone"
            className="rounded-full p-1 text-slate-500 hover:bg-slate-200 hover:text-navy-900"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </p>
      )}

      <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto_auto]">
        <Input
          aria-label="Search history"
          type="search"
          placeholder="Search by person, group or reference"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <select aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value as StatusFilter)} className={cn(SELECT_CLASSES, "sm:w-40")}>
          {STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <select aria-label="Filter by date" value={range} onChange={(e) => setRange(e.target.value as DateFilter)} className={cn(SELECT_CLASSES, "sm:w-36")}>
          {DATE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      {actionError && !selected && (
        <p role="alert" className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {actionError}
        </p>
      )}

      {history.length === 0 ? (
        <div className="mt-5 flex flex-col items-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 px-5 py-10 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <History size={22} aria-hidden="true" />
          </span>
          <p className="mt-3 text-sm font-semibold text-[#0B1F4A]">No settlements yet</p>
          <p className="mt-1 max-w-xs text-xs leading-5 text-slate-500">Payments and requests you make will appear here.</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="mt-5 flex flex-col items-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 px-5 py-10 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-500">
            <SearchX size={22} aria-hidden="true" />
          </span>
          <p className="mt-3 text-sm font-semibold text-[#0B1F4A]">Nothing matches</p>
          {(filtersActive || personFilter) && (
            <Button
              className="mt-3"
              size="sm"
              variant="secondary"
              onClick={() => {
                setQuery("");
                setStatus("all");
                setRange("all");
                onClearPersonFilter?.();
              }}
            >
              Clear filters
            </Button>
          )}
        </div>
      ) : (
        <ul className="mt-4 divide-y divide-slate-100">
          {filtered.map((record) => {
            const when = formatRecordDate(record.createdAt);
            return (
              <li key={record.id}>
                <button
                  type="button"
                  onClick={() => {
                    setActionError(null);
                    setSelectedId(record.id);
                  }}
                  className="flex w-full items-center gap-3 py-3.5 text-left hover:bg-slate-50/70 sm:px-2"
                >
                  <SettlementAvatar name={record.personName} avatarUrl={record.personAvatarUrl} size="md" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-bold text-[#0B1F4A]">{titleFor(record)}</span>
                    <span className="mt-0.5 block truncate text-xs text-slate-500">
                      {when.date} · {record.groupName}
                    </span>
                  </span>
                  <span className="flex shrink-0 flex-col items-end gap-1">
                    <span className={cn("text-sm font-bold tabular-nums", record.status === "cancelled" ? "text-slate-400 line-through" : getHistoryAmountClass(record.direction))}>
                      {formatHistoryAmount(record)}
                    </span>
                    <StatusBadge status={record.status} />
                  </span>
                  <ChevronRight className="h-4 w-4 shrink-0 text-slate-300" aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}

      <SettlementModal open={selected !== null} onClose={() => setSelectedId(null)} title="Settlement details" size="md">
        {selected && (
          <div className="space-y-5">
            <div className="flex items-center gap-3">
              <SettlementAvatar name={selected.personName} avatarUrl={selected.personAvatarUrl} size="lg" />
              <div className="min-w-0">
                <p className="truncate text-base font-bold text-[#0B1F4A]">{titleFor(selected)}</p>
                <p className="text-sm text-slate-500">{DIRECTION_META[selected.direction].label}</p>
              </div>
            </div>
            <p className={cn("text-3xl font-bold tabular-nums", getHistoryAmountClass(selected.direction))}>
              {formatHistoryAmount(selected)}
            </p>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Status</dt>
                <dd className="mt-1">
                  <StatusBadge status={selected.status} />
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Group</dt>
                <dd className="mt-1 font-semibold text-navy-900">{selected.groupName}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Created</dt>
                <dd className="mt-1 font-semibold text-navy-900">
                  {formatRecordDate(selected.createdAt).date}, {formatRecordDate(selected.createdAt).time}
                </dd>
              </div>
              {selected.paidAt && (
                <div>
                  <dt className="text-xs text-slate-500">Paid</dt>
                  <dd className="mt-1 font-semibold text-navy-900">
                    {formatRecordDate(selected.paidAt).date}, {formatRecordDate(selected.paidAt).time}
                  </dd>
                </div>
              )}
              {selected.method && (
                <div>
                  <dt className="text-xs text-slate-500">Method</dt>
                  <dd className="mt-1 font-semibold text-navy-900">{PAYMENT_METHOD_LABELS[selected.method]}</dd>
                </div>
              )}
              <div>
                <dt className="text-xs text-slate-500">Reference</dt>
                <dd className="mt-1 font-mono text-navy-900">{selected.reference}</dd>
              </div>
              {selected.note && (
                <div className="col-span-2">
                  <dt className="text-xs text-slate-500">Note</dt>
                  <dd className="mt-1 text-navy-900">{selected.note}</dd>
                </div>
              )}
            </dl>

            {actionError && (
              <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
                {actionError}
              </p>
            )}

            {selected.status === "pending" && (
              <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-4">
                <Button
                  onClick={() => run("complete", selected)}
                  loading={busy === "complete"}
                  disabled={busy !== null}
                  leftIcon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
                >
                  {selected.direction === "received" ? "Mark as received" : "Mark as paid"}
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => run("cancel", selected)}
                  loading={busy === "cancel"}
                  disabled={busy !== null}
                  leftIcon={<XCircle className="h-4 w-4" aria-hidden="true" />}
                >
                  Cancel request
                </Button>
              </div>
            )}
          </div>
        )}
      </SettlementModal>
    </section>
  );
}
