"use client";

import { useEffect, useState } from "react";
import Button from "@/components/common/Button";
import Modal from "@/components/common/Modal";
import DemoNotice from "./DemoNotice";
import FriendPicker from "./FriendPicker";
import { pluralize } from "./format";
import { mockApi } from "./mockData";
import QRInvitation from "./QRInvitation";
import type { DashboardGroup, Friend } from "./types";
import type { GroupInvitation } from "@/types/group";

export interface InviteFriendsProps {
  open: boolean;
  onClose: () => void;
  groups: DashboardGroup[];
  /** Group preselected when the modal opens. Falls back to the first group. */
  initialGroupId: string | null;
  friends: Friend[];
  /** Adds the chosen friends to the group in the page's state. */
  onAddMembers: (groupId: string, friends: Friend[]) => void;
}

type Tab = "friends" | "link";

export default function InviteFriends({ open, onClose, groups, initialGroupId, friends, onAddMembers }: InviteFriendsProps) {
  const [groupId, setGroupId] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("friends");
  const [selected, setSelected] = useState<Friend[]>([]);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [invitation, setInvitation] = useState<GroupInvitation | null>(null);
  const [invLoading, setInvLoading] = useState(false);
  const [invError, setInvError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  const active = groups.find((item) => item.group.id === groupId) ?? null;

  // Reset each time the modal opens. `groups` is read once on purpose: adding members must not reset the tab.
  useEffect(() => {
    if (!open) return;
    setGroupId(initialGroupId ?? groups[0]?.group.id ?? null);
    setTab("friends");
    setSelected([]);
    setFeedback(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialGroupId]);

  // Fetch an invitation for the chosen group.
  useEffect(() => {
    if (!open || !groupId) return;
    let cancelled = false;
    setInvitation(null);
    setInvError(null);
    setInvLoading(true);
    mockApi
      .createInvitation(groupId)
      .then((result) => {
        if (!cancelled) setInvitation(result);
      })
      .catch(() => {
        if (!cancelled) setInvError("Couldn't create an invitation link. Try again.");
      })
      .finally(() => {
        if (!cancelled) setInvLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, groupId, nonce]);

  function toggle(friend: Friend) {
    setFeedback(null);
    setSelected((current) =>
      current.some((f) => f.id === friend.id) ? current.filter((f) => f.id !== friend.id) : [...current, friend],
    );
  }

  function handleAdd() {
    if (!active || selected.length === 0) return;
    onAddMembers(active.group.id, selected);
    setFeedback(`Added ${pluralize(selected.length, "friend")} to ${active.group.name}.`);
    setSelected([]);
  }

  function changeGroup(id: string) {
    setGroupId(id);
    setSelected([]);
    setFeedback(null);
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Invite friends"
      description={active ? `Add people to ${active.group.name}.` : undefined}
      size="lg"
      footer={
        tab === "friends" ? (
          <>
            <Button variant="secondary" onClick={onClose}>
              Close
            </Button>
            <Button onClick={handleAdd} disabled={selected.length === 0}>
              {selected.length > 0 ? `Add ${pluralize(selected.length, "friend")}` : "Add friends"}
            </Button>
          </>
        ) : (
          <Button onClick={onClose}>Done</Button>
        )
      }
    >
      {!active ? (
        <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          Create a group first, then invite friends to it.
        </p>
      ) : (
        <div className="space-y-5">
          <div>
            <label htmlFor="invite-group" className="mb-1.5 block text-sm font-medium text-navy-900">
              Group
            </label>
            <select
              id="invite-group"
              value={active.group.id}
              onChange={(event) => changeGroup(event.target.value)}
              className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-navy-900 hover:border-slate-300"
            >
              {groups.map((item) => (
                <option key={item.group.id} value={item.group.id}>
                  {item.group.name}
                </option>
              ))}
            </select>
          </div>

          <div role="tablist" aria-label="Invite method" className="flex gap-1 rounded-xl bg-slate-100 p-1">
            {(
              [
                ["friends", "Add friends"],
                ["link", "Link and QR code"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                role="tab"
                id={`invite-tab-${value}`}
                aria-selected={tab === value}
                aria-controls={`invite-panel-${value}`}
                onClick={() => setTab(value)}
                className={`flex-1 rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
                  tab === value ? "bg-white text-navy-900 shadow-sm" : "text-slate-500 hover:text-navy-900"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "friends" ? (
            <div role="tabpanel" id="invite-panel-friends" aria-labelledby="invite-tab-friends" className="space-y-4">
              <FriendPicker
                friends={friends}
                selectedIds={selected.map((f) => f.id)}
                disabledIds={active.group.members.map((m) => m.id)}
                onToggle={toggle}
              />
              {feedback && (
                <DemoNotice>
                  {feedback} This change exists on this page only and isn&apos;t saved to the server yet.
                </DemoNotice>
              )}
            </div>
          ) : (
            <div role="tabpanel" id="invite-panel-link" aria-labelledby="invite-tab-link" className="space-y-5">
              <DemoNotice>
                Preview link. Invitations aren&apos;t connected to the server yet, so this link won&apos;t let anyone join.
              </DemoNotice>
              <QRInvitation
                inviteUrl={invitation?.inviteUrl ?? null}
                groupName={active.group.name}
                loading={invLoading}
                error={invError}
                onRegenerate={() => setNonce((n) => n + 1)}
              />
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
