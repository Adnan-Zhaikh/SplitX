"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Button from "@/components/common/Button";
import Loader from "@/components/common/Loader";
import AddExpense, { type AddExpenseInitial } from "@/components/dashboard/AddExpense";
import CreateGroup from "@/components/dashboard/CreateGroup";
import DashboardHeader from "@/components/dashboard/DashboardHeader";
import GroupDetailsModal from "@/components/dashboard/GroupDetailsModal";
import GroupList from "@/components/dashboard/GroupList";
import InviteFriends from "@/components/dashboard/InviteFriends";
import QuickActions from "@/components/dashboard/QuickActions";
import ReceiptScanner from "@/components/dashboard/ReceiptScanner";
import RecentTransactions from "@/components/dashboard/RecentTransactions";
import SummaryCards from "@/components/dashboard/SummaryCards";
import type { DashboardData } from "@/components/dashboard/types";
import { useAuth } from "@/hooks/useAuth";
import { fetchDashboard } from "@/lib/dashboard";

/** Only one modal is open at a time. */
type ModalState =
  | { kind: "none" }
  | { kind: "scanner" }
  | { kind: "create" }
  | { kind: "expense"; initial: AddExpenseInitial | null }
  | { kind: "details"; groupId: string }
  | { kind: "invite"; groupId: string | null };

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [modal, setModal] = useState<ModalState>({ kind: "none" });

  const hasData = useRef(false);

  const load = useCallback(async () => {
    try {
      const result = await fetchDashboard();
      hasData.current = true;
      setData(result);
      setLoadError(null);
    } catch (error) {
      // Keep showing the data we already have if a background refresh fails.
      if (!hasData.current) {
        setLoadError(error instanceof Error ? error.message : "Couldn't load your dashboard.");
      }
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const groups = useMemo(() => data?.groups ?? [], [data]);
  const closeModal = useCallback(() => setModal({ kind: "none" }), []);

  const openInvite = useCallback(
    (groupId: string | null) => {
      // Inviting needs a group, so with none yet we start at group creation.
      setModal(groups.length === 0 ? { kind: "create" } : { kind: "invite", groupId });
    },
    [groups.length],
  );

  if (loadError && !data) {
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

  if (!data || !user) {
    return (
      <div className="flex justify-center py-24">
        <Loader size="lg" label="Loading your dashboard" />
      </div>
    );
  }

  const detailsItem = modal.kind === "details" ? (groups.find((g) => g.group.id === modal.groupId) ?? null) : null;

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      <DashboardHeader name={user.name} avatarUrl={user.avatarUrl} />
      <SummaryCards summary={data.summary} />

      <div className="grid gap-8 xl:grid-cols-3">
        <div className="space-y-8 xl:col-span-2">
          <GroupList
            groups={groups}
            onSelectGroup={(item) => setModal({ kind: "details", groupId: item.group.id })}
            onCreateGroup={() => setModal({ kind: "create" })}
          />
          <RecentTransactions transactions={data.transactions} />
        </div>
        <QuickActions
          onAddExpense={() => setModal({ kind: "expense", initial: null })}
          onScanReceipt={() => setModal({ kind: "scanner" })}
          onCreateGroup={() => setModal({ kind: "create" })}
          onInviteFriends={() => openInvite(null)}
        />
      </div>

      <ReceiptScanner
        open={modal.kind === "scanner"}
        onClose={closeModal}
        groups={groups}
        onConfirmed={(initial) => setModal({ kind: "expense", initial })}
      />
      <AddExpense
        open={modal.kind === "expense"}
        onClose={closeModal}
        groups={groups}
        currentUserId={user.id}
        initial={modal.kind === "expense" ? modal.initial : null}
        onSaved={() => void load()}
      />
      <CreateGroup
        open={modal.kind === "create"}
        onClose={closeModal}
        onCreated={load}
        onInviteFriends={(groupId) => setModal({ kind: "invite", groupId })}
        friends={data.friends}
        defaultCurrency={data.summary.currency}
      />
      <GroupDetailsModal
        item={detailsItem}
        currentUserId={user.id}
        onClose={closeModal}
        onInviteFriends={(groupId) => openInvite(groupId)}
        onAddExpense={(groupId) => setModal({ kind: "expense", initial: { groupId } })}
        onChanged={() => void load()}
      />
      <InviteFriends
        open={modal.kind === "invite"}
        onClose={closeModal}
        groups={groups}
        initialGroupId={modal.kind === "invite" ? modal.groupId : null}
        friends={data.friends}
        onMembersAdded={() => void load()}
      />
    </div>
  );
}
