"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { HandCoins, LogOut, PlusCircle, Trash2, UserPlus } from "lucide-react";
import Button from "@/components/common/Button";
import Loader from "@/components/common/Loader";
import Modal from "@/components/common/Modal";
import { ApiError } from "@/lib/api";
import { deleteExpense, fetchGroupExpenses } from "@/lib/expenses";
import { deleteGroup, removeGroupMember } from "@/lib/groups";
import type { Expense } from "@/types/expense";
import type { GroupMember } from "@/types/group";
import { formatCurrency, formatWhen } from "./format";
import { getGroupMeta } from "./groupMeta";
import GroupMembers from "./GroupMembers";
import type { DashboardGroup } from "./types";

export interface GroupDetailsModalProps {
  /** The group to show. The modal is closed when null. */
  item: DashboardGroup | null;
  currentUserId: string;
  onClose: () => void;
  onInviteFriends: (groupId: string) => void;
  onAddExpense: (groupId: string) => void;
  /** Called after anything changed on the server so the page reloads its data. */
  onChanged: () => void;
}

type Confirm = { kind: "leave" } | { kind: "delete" } | { kind: "remove"; member: GroupMember } | null;

export default function GroupDetailsModal({
  item,
  currentUserId,
  onClose,
  onInviteFriends,
  onAddExpense,
  onChanged,
}: GroupDetailsModalProps) {
  const router = useRouter();
  const [expenses, setExpenses] = useState<Expense[] | null>(null);
  const [expensesError, setExpensesError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<Confirm>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLDivElement>(null);

  const groupId = item?.group.id ?? null;
  const isAdmin = item?.group.role === "admin";

  const loadExpenses = useCallback(async (id: string) => {
    setExpensesError(null);
    try {
      setExpenses(await fetchGroupExpenses(id));
    } catch (error) {
      setExpenses([]);
      setExpensesError(error instanceof ApiError ? error.message : "Couldn't load expenses.");
    }
  }, []);

  // Load the group's expenses whenever the modal opens or the group's data refreshes.
  useEffect(() => {
    setConfirm(null);
    setActionError(null);
    if (!groupId) {
      setExpenses(null);
      return;
    }
    void loadExpenses(groupId);
  }, [groupId, item?.expenseCount, loadExpenses]);

  // Bring the confirmation into view: it sits next to the buttons, below a long modal body.
  useEffect(() => {
    if (confirm) confirmRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [confirm]);

  const meta = item ? getGroupMeta(item.type) : null;
  const currency = item?.group.currency ?? "INR";
  const balance = item?.balance ?? 0;

  const balanceText =
    balance < 0
      ? `You owe ${formatCurrency(balance, currency).replace("-", "")}`
      : balance > 0
        ? `You are owed ${formatCurrency(balance, currency)}`
        : "All settled up";
  const balanceColor = balance < 0 ? "text-rose-700" : balance > 0 ? "text-brand-700" : "text-slate-600";

  async function runAction(action: () => Promise<void>, closeAfter: boolean) {
    setBusy(true);
    setActionError(null);
    try {
      await action();
      setConfirm(null);
      onChanged();
      if (closeAfter) onClose();
    } catch (error) {
      setActionError(error instanceof ApiError ? error.message : "That didn't work. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function handleConfirm() {
    if (!item || !confirm) return;
    const id = item.group.id;
    if (confirm.kind === "leave") void runAction(() => removeGroupMember(id, currentUserId), true);
    else if (confirm.kind === "delete") void runAction(() => deleteGroup(id), true);
    else {
      const { member } = confirm;
      void runAction(() => removeGroupMember(id, member.id), false);
    }
  }

  async function handleDeleteExpense(expense: Expense) {
    setBusy(true);
    setActionError(null);
    try {
      await deleteExpense(expense.id);
      setExpenses((current) => current?.filter((e) => e.id !== expense.id) ?? null);
      onChanged();
    } catch (error) {
      setActionError(error instanceof ApiError ? error.message : "Couldn't delete that expense.");
    } finally {
      setBusy(false);
    }
  }

  const confirmCopy =
    confirm?.kind === "leave"
      ? { title: "Leave this group?", body: "You'll lose access to its expenses. You can only leave when your balance is settled.", action: "Leave group" }
      : confirm?.kind === "delete"
        ? { title: "Delete this group?", body: "This permanently deletes the group, its expenses and settlements for everyone.", action: "Delete group" }
        : confirm?.kind === "remove"
          ? { title: `Remove ${confirm.member.name}?`, body: "They can only be removed when their balance is settled.", action: "Remove" }
          : null;

  return (
    <Modal
      open={item !== null}
      onClose={onClose}
      title={item?.group.name ?? ""}
      description={meta ? `${meta.label} group · ${currency}` : undefined}
      size="lg"
      footer={
        item && (
          <>
            <Button
              variant="secondary"
              leftIcon={<UserPlus className="h-4 w-4" aria-hidden="true" />}
              onClick={() => onInviteFriends(item.group.id)}
            >
              Invite
            </Button>
            <Button
              variant="secondary"
              leftIcon={<HandCoins className="h-4 w-4" aria-hidden="true" />}
              onClick={() => router.push("/settlement")}
            >
              Settle up
            </Button>
            <Button leftIcon={<PlusCircle className="h-4 w-4" aria-hidden="true" />} onClick={() => onAddExpense(item.group.id)}>
              Add expense
            </Button>
          </>
        )
      }
    >
      {item && (
        <div className="space-y-6">
          <dl className="grid grid-cols-3 gap-3 text-center">
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">Members</dt>
              <dd className="mt-1 text-sm font-semibold text-navy-900">{item.group.members.length}</dd>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">Expenses</dt>
              <dd className="mt-1 text-sm font-semibold text-navy-900">{item.expenseCount}</dd>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">Your balance</dt>
              <dd className={`mt-1 text-sm font-semibold ${balanceColor}`}>{balanceText}</dd>
            </div>
          </dl>

          <section aria-labelledby="group-expenses-heading">
            <h3 id="group-expenses-heading" className="mb-3 text-sm font-semibold text-navy-900">
              Expenses
            </h3>
            {expenses === null ? (
              <div className="flex justify-center py-6">
                <Loader label="Loading expenses" />
              </div>
            ) : expensesError ? (
              <p role="alert" className="rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">
                {expensesError}
              </p>
            ) : expenses.length === 0 ? (
              <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
                No expenses yet. Add the first one to start splitting.
              </p>
            ) : (
              <ul className="max-h-60 divide-y divide-slate-100 overflow-y-auto rounded-xl border border-slate-200">
                {expenses.map((expense) => {
                  const payer = item.group.members.find((m) => m.id === expense.paidBy);
                  const canDelete = isAdmin || expense.paidBy === currentUserId || expense.createdBy === currentUserId;
                  return (
                    <li key={expense.id} className="flex items-center gap-3 px-3 py-2.5">
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-navy-900">{expense.title}</p>
                        <p className="truncate text-xs text-slate-500">
                          {payer?.id === currentUserId ? "You" : (payer?.name ?? expense.payer?.name ?? "Someone")} paid · {formatWhen(expense.date)}
                        </p>
                      </div>
                      <span className="text-sm font-semibold text-navy-900">{formatCurrency(expense.amount, expense.currency)}</span>
                      {canDelete && (
                        <button
                          type="button"
                          onClick={() => handleDeleteExpense(expense)}
                          disabled={busy}
                          aria-label={`Delete ${expense.title}`}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
                        >
                          <Trash2 className="h-4 w-4" aria-hidden="true" />
                        </button>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <GroupMembers
            members={item.group.members}
            currentUserId={currentUserId}
            onInvite={() => onInviteFriends(item.group.id)}
            onRemove={isAdmin ? (member) => setConfirm({ kind: "remove", member }) : undefined}
            removingId={confirm?.kind === "remove" && busy ? confirm.member.id : null}
          />

          {confirmCopy && (
            <div ref={confirmRef} role="alertdialog" aria-label={confirmCopy.title} className="rounded-xl border border-rose-200 bg-rose-50 p-4">
              <p className="text-sm font-semibold text-rose-800">{confirmCopy.title}</p>
              <p className="mt-1 text-sm text-rose-700">{confirmCopy.body}</p>
              <div className="mt-3 flex gap-2">
                <Button size="sm" variant="danger" onClick={handleConfirm} loading={busy}>
                  {confirmCopy.action}
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setConfirm(null)} disabled={busy}>
                  Cancel
                </Button>
              </div>
            </div>
          )}
          {actionError && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {actionError}
            </p>
          )}

          <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-4">
            <Button
              size="sm"
              variant="secondary"
              leftIcon={<LogOut className="h-4 w-4" aria-hidden="true" />}
              onClick={() => setConfirm({ kind: "leave" })}
            >
              Leave group
            </Button>
            {isAdmin && (
              <Button
                size="sm"
                variant="ghost"
                className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
                leftIcon={<Trash2 className="h-4 w-4" aria-hidden="true" />}
                onClick={() => setConfirm({ kind: "delete" })}
              >
                Delete group
              </Button>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}
