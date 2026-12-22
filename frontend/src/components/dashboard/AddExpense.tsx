"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import { ApiError } from "@/lib/api";
import { createExpense } from "@/lib/expenses";
import { roundMoney } from "@/lib/normalize";
import type { Expense, SplitInput, SplitType } from "@/types/expense";
import { formatCurrency } from "./format";
import type { DashboardGroup } from "./types";

export const EXPENSE_CATEGORIES = [
  { value: "food", label: "Food & drink" },
  { value: "groceries", label: "Groceries" },
  { value: "transport", label: "Transport" },
  { value: "entertainment", label: "Entertainment" },
  { value: "utilities", label: "Bills & utilities" },
  { value: "travel", label: "Travel" },
  { value: "shopping", label: "Shopping" },
  { value: "other", label: "Other" },
] as const;

export interface AddExpenseInitial {
  groupId?: string;
  title?: string;
  amount?: number;
  /** ISO date (YYYY-MM-DD). */
  date?: string;
  /** A confirmed receipt to attach. */
  receiptId?: string;
}

export interface AddExpenseProps {
  open: boolean;
  onClose: () => void;
  groups: DashboardGroup[];
  currentUserId: string;
  initial?: AddExpenseInitial | null;
  /** Called after the expense is saved so the page can reload its data. */
  onSaved: (expense: Expense) => void;
}

const SPLIT_OPTIONS: ReadonlyArray<{ value: SplitType; label: string }> = [
  { value: "equal", label: "Equally" },
  { value: "exact", label: "Exact amounts" },
  { value: "percentage", label: "Percentages" },
];

const SELECT_CLASS =
  "h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-navy-900 hover:border-slate-300 disabled:bg-slate-50";

const todayIso = () => {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
};

const toCents = (value: number) => Math.round(value * 100);

export default function AddExpense({ open, onClose, groups, currentUserId, initial, onSaved }: AddExpenseProps) {
  const [groupId, setGroupId] = useState("");
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState(todayIso());
  const [category, setCategory] = useState("other");
  const [paidBy, setPaidBy] = useState("");
  const [splitType, setSplitType] = useState<SplitType>("equal");
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [values, setValues] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const group = useMemo(() => groups.find((item) => item.group.id === groupId)?.group ?? null, [groups, groupId]);
  const members = group?.members ?? [];
  const currency = group?.currency ?? "INR";

  // Reset whenever the modal opens.
  useEffect(() => {
    if (!open) return;
    const startGroup = groups.find((item) => item.group.id === initial?.groupId) ?? groups[0];
    setGroupId(startGroup?.group.id ?? "");
    setTitle(initial?.title ?? "");
    setAmount(initial?.amount !== undefined ? String(initial.amount) : "");
    setDate(initial?.date || todayIso());
    setCategory("other");
    setSplitType("equal");
    setValues({});
    setErrors({});
    setFormError(null);
    setSubmitting(false);
    // `groups` is read once on open on purpose: reloading data must not wipe the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initial]);

  // Everyone is in by default and the current user pays, whenever the group changes.
  useEffect(() => {
    if (!open || !group) return;
    setSelected(Object.fromEntries(group.members.map((member) => [member.id, true])));
    setPaidBy(group.members.some((member) => member.id === currentUserId) ? currentUserId : (group.members[0]?.id ?? ""));
    setValues({});
  }, [open, group, currentUserId]);

  const total = Number(amount);
  const totalValid = Number.isFinite(total) && total > 0;
  const participants = members.filter((member) => selected[member.id]);

  const exactSum = participants.reduce((sum, member) => sum + (Number(values[member.id]) || 0), 0);
  const percentSum = participants.reduce((sum, member) => sum + (Number(values[member.id]) || 0), 0);
  const equalShare = totalValid && participants.length > 0 ? total / participants.length : 0;

  function validate(): { ok: boolean; splits: SplitInput[] } {
    const next: Record<string, string> = {};
    const splits: SplitInput[] = [];

    if (!group) next.group = "Choose a group.";
    if (!title.trim()) next.title = "Enter a title.";
    if (!amount.trim() || !totalValid) next.amount = "Enter an amount greater than 0.";
    else if (Math.abs(total * 100 - Math.round(total * 100)) > 1e-6) next.amount = "Use at most 2 decimal places.";
    if (!date) next.date = "Choose a date.";
    if (!paidBy) next.paidBy = "Choose who paid.";
    if (participants.length === 0) next.splits = "Select at least one person to split with.";

    if (!next.splits && !next.amount) {
      if (splitType === "equal") {
        participants.forEach((member) => splits.push({ userId: member.id }));
      } else if (splitType === "exact") {
        for (const member of participants) {
          const raw = values[member.id]?.trim();
          const value = Number(raw);
          if (!raw || !Number.isFinite(value) || value < 0) {
            next.splits = `Enter an amount for ${member.name}.`;
            break;
          }
          splits.push({ userId: member.id, amount: roundMoney(value) });
        }
        if (!next.splits && toCents(exactSum) !== toCents(total)) {
          next.splits = `The shares add up to ${formatCurrency(exactSum, currency)}, but the total is ${formatCurrency(total, currency)}.`;
        }
      } else {
        for (const member of participants) {
          const raw = values[member.id]?.trim();
          const value = Number(raw);
          if (!raw || !Number.isFinite(value) || value < 0 || value > 100) {
            next.splits = `Enter a percentage between 0 and 100 for ${member.name}.`;
            break;
          }
          splits.push({ userId: member.id, percentage: value });
        }
        if (!next.splits && Math.abs(percentSum - 100) > 0.0001) {
          next.splits = `Percentages add up to ${roundMoney(percentSum)}%. They must add up to 100%.`;
        }
      }
    }

    setErrors(next);
    return { ok: Object.keys(next).length === 0, splits };
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    const { ok, splits } = validate();
    if (!ok || !group) return;

    setSubmitting(true);
    try {
      const expense = await createExpense({
        groupId: group.id,
        title,
        amount: roundMoney(total),
        currency: group.currency,
        paidBy,
        category,
        date,
        splitType,
        splits,
        receiptId: initial?.receiptId && initial.groupId === group.id ? initial.receiptId : undefined,
      });
      onSaved(expense);
      onClose();
    } catch (error) {
      const apiError = error instanceof ApiError ? error : null;
      const fieldMessage = apiError ? Object.values(apiError.fieldErrors)[0]?.[0] : undefined;
      setFormError(apiError?.message ?? fieldMessage ?? "Couldn't save the expense. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  function toggleMember(memberId: string) {
    setSelected((current) => ({ ...current, [memberId]: !current[memberId] }));
    setErrors((current) => ({ ...current, splits: "" }));
  }

  function splitRemainderEvenly() {
    if (!totalValid || participants.length === 0) return;
    if (splitType === "exact") {
      const cents = toCents(total);
      const base = Math.floor(cents / participants.length);
      let leftover = cents - base * participants.length;
      setValues(
        Object.fromEntries(
          participants.map((member) => {
            const extra = leftover > 0 ? 1 : 0;
            leftover -= extra;
            return [member.id, ((base + extra) / 100).toFixed(2)];
          }),
        ),
      );
    } else {
      const base = Math.floor((10000 / participants.length)) / 100;
      const rest = roundMoney(100 - base * participants.length);
      setValues(
        Object.fromEntries(participants.map((member, index) => [member.id, String(index === 0 ? roundMoney(base + rest) : base)])),
      );
    }
  }

  const noGroups = groups.length === 0;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add expense"
      description="Record something someone paid for and choose how to split it."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" form="add-expense-form" loading={submitting} disabled={noGroups}>
            Save expense
          </Button>
        </>
      }
    >
      {noGroups ? (
        <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          Create a group first, then add expenses to it.
        </p>
      ) : (
        <form id="add-expense-form" onSubmit={handleSubmit} noValidate className="space-y-5">
          {formError && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {formError}
            </p>
          )}

          <div>
            <label htmlFor="expense-group" className="mb-1.5 block text-sm font-medium text-navy-900">
              Group
            </label>
            <select
              id="expense-group"
              value={groupId}
              onChange={(event) => setGroupId(event.target.value)}
              className={SELECT_CLASS}
              disabled={submitting}
            >
              {groups.map((item) => (
                <option key={item.group.id} value={item.group.id}>
                  {item.group.name} ({item.group.currency})
                </option>
              ))}
            </select>
            {errors.group && <p className="mt-1.5 text-sm text-rose-600">{errors.group}</p>}
          </div>

          <Input
            label="What was it for?"
            placeholder="For example, Dinner at the beach shack"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            error={errors.title}
            maxLength={200}
            disabled={submitting}
          />

          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label={`Amount (${currency})`}
              type="number"
              inputMode="decimal"
              min="0"
              step="0.01"
              placeholder="0.00"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              error={errors.amount}
              disabled={submitting}
            />
            <Input
              label="Date"
              type="date"
              value={date}
              max={todayIso()}
              onChange={(event) => setDate(event.target.value)}
              error={errors.date}
              disabled={submitting}
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="expense-paid-by" className="mb-1.5 block text-sm font-medium text-navy-900">
                Paid by
              </label>
              <select
                id="expense-paid-by"
                value={paidBy}
                onChange={(event) => setPaidBy(event.target.value)}
                className={SELECT_CLASS}
                disabled={submitting}
              >
                {members.map((member) => (
                  <option key={member.id} value={member.id}>
                    {member.name}
                    {member.id === currentUserId ? " (you)" : ""}
                  </option>
                ))}
              </select>
              {errors.paidBy && <p className="mt-1.5 text-sm text-rose-600">{errors.paidBy}</p>}
            </div>
            <div>
              <label htmlFor="expense-category" className="mb-1.5 block text-sm font-medium text-navy-900">
                Category
              </label>
              <select
                id="expense-category"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
                className={SELECT_CLASS}
                disabled={submitting}
              >
                {EXPENSE_CATEGORIES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <fieldset>
            <legend className="mb-1.5 text-sm font-medium text-navy-900">Split</legend>
            <div role="radiogroup" aria-label="Split method" className="flex flex-wrap gap-2">
              {SPLIT_OPTIONS.map((option) => {
                const active = splitType === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    onClick={() => {
                      setSplitType(option.value);
                      setValues({});
                      setErrors((current) => ({ ...current, splits: "" }));
                    }}
                    className={`rounded-xl border px-3.5 py-2 text-sm font-semibold transition-colors ${
                      active ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-200 text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>

            <ul className="mt-3 divide-y divide-slate-100 rounded-xl border border-slate-200">
              {members.map((member) => {
                const checked = Boolean(selected[member.id]);
                return (
                  <li key={member.id} className="flex items-center gap-3 px-3 py-2.5">
                    <input
                      id={`split-${member.id}`}
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleMember(member.id)}
                      disabled={submitting}
                      className="h-4 w-4 rounded border-slate-300 accent-emerald-600"
                    />
                    <label htmlFor={`split-${member.id}`} className="min-w-0 flex-1 truncate text-sm font-medium text-navy-900">
                      {member.name}
                      {member.id === currentUserId && <span className="ml-2 text-xs text-slate-400">You</span>}
                    </label>
                    {checked && splitType === "equal" && (
                      <span className="text-sm text-slate-500">{totalValid ? formatCurrency(equalShare, currency) : "—"}</span>
                    )}
                    {checked && splitType !== "equal" && (
                      <div className="flex w-32 items-center gap-1.5">
                        <input
                          aria-label={`${splitType === "exact" ? "Amount" : "Percentage"} for ${member.name}`}
                          type="number"
                          inputMode="decimal"
                          min="0"
                          step="0.01"
                          value={values[member.id] ?? ""}
                          onChange={(event) => setValues((current) => ({ ...current, [member.id]: event.target.value }))}
                          disabled={submitting}
                          placeholder="0"
                          className="h-9 w-full rounded-lg border border-slate-200 px-2 text-right text-sm"
                        />
                        <span className="text-sm text-slate-500">{splitType === "exact" ? currency : "%"}</span>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>

            {splitType !== "equal" && (
              <div className="mt-2 flex items-center justify-between text-sm">
                <span className="text-slate-500">
                  {splitType === "exact"
                    ? `Entered ${formatCurrency(exactSum, currency)} of ${totalValid ? formatCurrency(total, currency) : "—"}`
                    : `Entered ${roundMoney(percentSum)}% of 100%`}
                </span>
                <button
                  type="button"
                  onClick={splitRemainderEvenly}
                  className="rounded-lg px-2 py-1 font-semibold text-brand-700 hover:bg-brand-50"
                >
                  Fill evenly
                </button>
              </div>
            )}
            {errors.splits && (
              <p role="alert" className="mt-1.5 text-sm text-rose-600">
                {errors.splits}
              </p>
            )}
          </fieldset>
        </form>
      )}
    </Modal>
  );
}
