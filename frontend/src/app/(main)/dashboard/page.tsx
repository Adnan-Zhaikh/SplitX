"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Button from "@/components/common/Button";
import Loader from "@/components/common/Loader";
import CreateGroup from "@/components/dashboard/CreateGroup";
import DashboardHeader from "@/components/dashboard/DashboardHeader";
import GroupDetailsModal from "@/components/dashboard/GroupDetailsModal";
import GroupList from "@/components/dashboard/GroupList";
import InviteFriends from "@/components/dashboard/InviteFriends";
import { mockApi } from "@/components/dashboard/mockData";
import QuickActions from "@/components/dashboard/QuickActions";
import ReceiptScanner from "@/components/dashboard/ReceiptScanner";
import RecentTransactions from "@/components/dashboard/RecentTransactions";
import SummaryCards from "@/components/dashboard/SummaryCards";
import type { DashboardData, DashboardGroup, Friend } from "@/components/dashboard/types";
import { useAuth } from "@/hooks/useAuth";
import type { UserSummary } from "@/types/auth";

/** Only one modal is open at a time. */
type ModalState =
  | { kind: "none" }
  | { kind: "scanner" }
  | { kind: "create" }
  | { kind: "details"; groupId: string }
  | { kind: "invite"; groupId: string | null };

export default function DashboardPage() {
  const { user } = useAuth();
  const me = useMemo<UserSummary>(
    () => ({ id: user?.id ?? "me", name: user?.name ?? "there", avatarUrl: user?.avatarUrl }),
    [user?.id, user?.name, user?.avatarUrl],
  );

  const [data, setData] = useState<DashboardData | null>(null);
  const [groups, setGroups] = useState<DashboardGroup[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [modal, setModal] = useState<ModalState>({ kind: "none" });

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setLoadError(null);
    mockApi
      .getDashboardData(me)
      .then((result) => {
        if (cancelled) return;
        setData(result);
        setGroups(result.groups);
      })
      .catch(() => {
        if (!cancelled) setLoadError("Couldn't load your dashboard. Check your connection and try again.");
      });
    return () => {
      cancelled = true;
    };
  }, [me, reloadKey]);

  const closeModal = useCallback(() => setModal({ kind: "none" }), []);

  const openInvite = useCallback(
    (groupId: string | null) => {
      // Inviting needs a group, so with none yet we start at group creation.
      setModal(groups.length === 0 ? { kind: "create" } : { kind: "invite", groupId });
    },
    [groups.length],
  );

  function handleAddMembers(groupId: string, friends: Friend[]) {
    const joinedAt = new Date().toISOString();
    setGroups((current) =>
      current.map((item) =>
        item.group.id !== groupId
          ? item
          : {
              ...item,
              group: {
                ...item.group,
                members: [
                  ...item.group.members,
                  ...friends
                    .filter((f) => !item.group.members.some((m) => m.id === f.id))
                    .map((f) => ({ id: f.id, name: f.name, email: f.email, avatarUrl: f.avatarUrl, role: "member" as const, joinedAt })),
                ],
              },
            },
      ),
    );
  }

  if (loadError) {
    return (
      <div className="flex flex-col items-center gap-4 py-24 text-center">
        <p role="alert" className="text-slate-600">
          {loadError}
        </p>
        <Button onClick={() => setReloadKey((n) => n + 1)}>Try again</Button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex justify-center py-24">
        <Loader size="lg" label="Loading your dashboard" />
      </div>
    );
  }

  const detailsItem = modal.kind === "details" ? (groups.find((g) => g.group.id === modal.groupId) ?? null) : null;

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      <DashboardHeader name={me.name} avatarUrl={me.avatarUrl} />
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
          onScanReceipt={() => setModal({ kind: "scanner" })}
          onCreateGroup={() => setModal({ kind: "create" })}
          onInviteFriends={() => openInvite(null)}
        />
      </div>

      <ReceiptScanner open={modal.kind === "scanner"} onClose={closeModal} />
      <CreateGroup
        open={modal.kind === "create"}
        onClose={closeModal}
        onCreated={(item) => setGroups((current) => [item, ...current])}
        onInviteFriends={(groupId) => setModal({ kind: "invite", groupId })}
        friends={data.friends}
        currentUser={me}
      />
      <GroupDetailsModal
        item={detailsItem}
        currentUserId={me.id}
        onClose={closeModal}
        onInviteFriends={(groupId) => openInvite(groupId)}
      />
      <InviteFriends
        open={modal.kind === "invite"}
        onClose={closeModal}
        groups={groups}
        initialGroupId={modal.kind === "invite" ? modal.groupId : null}
        friends={data.friends}
        onAddMembers={handleAddMembers}
      />
    </div>
  );
}
