"use client";

import { useRouter } from "next/navigation";
import { HandCoins, UserPlus } from "lucide-react";
import Button from "@/components/common/Button";
import Modal from "@/components/common/Modal";
import { formatCurrency } from "./format";
import { getGroupMeta } from "./groupMeta";
import GroupMembers from "./GroupMembers";
import type { DashboardGroup } from "./types";

export interface GroupDetailsModalProps {
  /** The group to show. The modal is closed when null. */
  item: DashboardGroup | null;
  currentUserId: string;
  onClose: () => void;
  onInviteFriends: (groupId: string) => void;
}

export default function GroupDetailsModal({ item, currentUserId, onClose, onInviteFriends }: GroupDetailsModalProps) {
  const router = useRouter();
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

  return (
    <Modal
      open={item !== null}
      onClose={onClose}
      title={item?.group.name ?? ""}
      description={meta ? `${meta.label} group` : undefined}
      footer={
        item && (
          <>
            <Button
              variant="secondary"
              leftIcon={<UserPlus className="h-4 w-4" aria-hidden="true" />}
              onClick={() => onInviteFriends(item.group.id)}
            >
              Invite friends
            </Button>
            <Button leftIcon={<HandCoins className="h-4 w-4" aria-hidden="true" />} onClick={() => router.push("/settlement")}>
              Settle up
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
          <GroupMembers
            members={item.group.members}
            currentUserId={currentUserId}
            onInvite={() => onInviteFriends(item.group.id)}
          />
        </div>
      )}
    </Modal>
  );
}
