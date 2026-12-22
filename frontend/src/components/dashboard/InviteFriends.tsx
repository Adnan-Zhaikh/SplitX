"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Mail } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import { ApiError } from "@/lib/api";
import { isValidEmail } from "@/lib/auth";
import { addGroupMemberByEmail, addGroupMemberById } from "@/lib/groups";
import { createInvitation } from "@/lib/invitations";
import type { GroupInvitation } from "@/types/group";
import FriendPicker from "./FriendPicker";
import { pluralize } from "./format";
import QRInvitation from "./QRInvitation";
import type { DashboardGroup, Friend } from "./types";

export interface InviteFriendsProps {
  open: boolean;
  onClose: () => void;
  groups: DashboardGroup[];
  /** Group preselected when the modal opens. Falls back to the first group. */
  initialGroupId: string | null;
  friends: Friend[];
  /** Called after people were added so the page can reload its data. */
  onMembersAdded: () => void;
}

type Tab = "friends" | "link";

const SELECT_CLASS =
  "h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-navy-900 hover:border-slate-300";

export default function InviteFriends({ open, onClose, groups, initialGroupId, friends, onMembersAdded }: InviteFriendsProps) {
  const [groupId, setGroupId] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("friends");
  const [selected, setSelected] = useState<Friend[]>([]);
  const [adding, setAdding] = useState(false);
  const [feedback, setFeedback] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState<string | null>(null);
  const [emailBusy, setEmailBusy] = useState(false);
  /** Set when the email isn't a SplitX user yet, so we offer an invitation link instead. */
  const [unregistered, setUnregistered] = useState<string | null>(null);
  const [emailInvite, setEmailInvite] = useState<GroupInvitation | null>(null);

  const [invitation, setInvitation] = useState<GroupInvitation | null>(null);
  const [invLoading, setInvLoading] = useState(false);
  const [invError, setInvError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  const active = groups.find((item) => item.group.id === groupId) ?? null;
  const memberIds = active?.group.members.map((member) => member.id) ?? [];
  const isAdmin = active?.group.role === "admin";

  // Reset each time the modal opens.
  useEffect(() => {
    if (!open) return;
    setGroupId(initialGroupId ?? groups[0]?.group.id ?? null);
    setTab("friends");
    setSelected([]);
    setFeedback(null);
    setEmail("");
    setEmailError(null);
    setUnregistered(null);
    setEmailInvite(null);
    setInvitation(null);
    // `groups` is read once on purpose: adding members must not reset the tab.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialGroupId]);

  // Changing group clears the per-group state.
  useEffect(() => {
    setSelected([]);
    setFeedback(null);
    setUnregistered(null);
    setEmailInvite(null);
    setInvitation(null);
  }, [groupId]);

  // Fetch a shareable link for the chosen group while the Link tab is shown.
  const loadInvitation = useCallback(async (id: string) => {
    setInvLoading(true);
    setInvError(null);
    try {
      setInvitation(await createInvitation(id));
    } catch (error) {
      setInvitation(null);
      setInvError(error instanceof ApiError ? error.message : "Couldn't create the invitation link.");
    } finally {
      setInvLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!open || tab !== "link" || !groupId) return;
    void loadInvitation(groupId);
  }, [open, tab, groupId, nonce, loadInvitation]);

  function toggleFriend(friend: Friend) {
    setSelected((current) =>
      current.some((f) => f.id === friend.id) ? current.filter((f) => f.id !== friend.id) : [...current, friend],
    );
  }

  async function handleAddSelected() {
    if (!groupId || selected.length === 0) return;
    setAdding(true);
    setFeedback(null);
    const failed: string[] = [];
    let added = 0;
    for (const friend of selected) {
      try {
        await addGroupMemberById(groupId, friend.id);
        added += 1;
      } catch {
        failed.push(friend.name);
      }
    }
    setAdding(false);
    if (added > 0) onMembersAdded();
    setSelected(failed.length ? selected.filter((f) => failed.includes(f.name)) : []);
    setFeedback(
      failed.length
        ? { tone: "error", text: `${added > 0 ? `Added ${pluralize(added, "person", "people")}. ` : ""}Couldn't add ${failed.join(", ")}.` }
        : { tone: "ok", text: `Added ${pluralize(added, "person", "people")} to ${active?.group.name ?? "the group"}.` },
    );
  }

  async function handleAddByEmail(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!groupId) return;
    const value = email.trim().toLowerCase();
    setUnregistered(null);
    setEmailInvite(null);
    setFeedback(null);
    if (!isValidEmail(value)) {
      setEmailError("Enter a valid email address.");
      return;
    }
    setEmailError(null);
    setEmailBusy(true);
    try {
      const member = await addGroupMemberByEmail(groupId, value);
      setEmail("");
      onMembersAdded();
      setFeedback({ tone: "ok", text: `${member.name} was added to ${active?.group.name ?? "the group"}.` });
    } catch (error) {
      const apiError = error instanceof ApiError ? error : null;
      if (apiError?.status === 400 || apiError?.status === 404) {
        // Most likely "no SplitX account with this email", which an invitation link solves.
        setUnregistered(value);
        setEmailError(apiError.message);
      } else {
        setEmailError(apiError?.message ?? "Couldn't add that person. Try again.");
      }
    } finally {
      setEmailBusy(false);
    }
  }

  async function handleCreateEmailInvite() {
    if (!groupId || !unregistered) return;
    setEmailBusy(true);
    try {
      setEmailInvite(await createInvitation(groupId, unregistered));
      setEmailError(null);
    } catch (error) {
      setEmailError(error instanceof ApiError ? error.message : "Couldn't create the invitation.");
    } finally {
      setEmailBusy(false);
    }
  }

  const noGroups = groups.length === 0;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Invite friends"
      description="Add people to a group directly, or share a link or QR code so they can join."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Close
          </Button>
          {tab === "friends" && !noGroups && (
            <Button onClick={handleAddSelected} loading={adding} disabled={selected.length === 0 || !isAdmin}>
              {selected.length > 0 ? `Add ${pluralize(selected.length, "person", "people")}` : "Add selected"}
            </Button>
          )}
        </>
      }
    >
      {noGroups ? (
        <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          Create a group first, then invite people to it.
        </p>
      ) : (
        <div className="space-y-5">
          <div>
            <label htmlFor="invite-group" className="mb-1.5 block text-sm font-medium text-navy-900">
              Group
            </label>
            <select
              id="invite-group"
              value={groupId ?? ""}
              onChange={(event) => setGroupId(event.target.value)}
              className={SELECT_CLASS}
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
                ["friends", "Add people"],
                ["link", "Link & QR code"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={tab === value}
                onClick={() => setTab(value)}
                className={`flex-1 rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
                  tab === value ? "bg-white text-navy-900 shadow-sm" : "text-slate-500 hover:text-navy-900"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "friends" && (
            <div className="space-y-5">
              {!isAdmin && (
                <p className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                  Only group admins can add people directly. You can still share the link or QR code.
                </p>
              )}

              {friends.length > 0 ? (
                <FriendPicker
                  friends={friends}
                  selectedIds={selected.map((f) => f.id)}
                  disabledIds={memberIds}
                  onToggle={toggleFriend}
                />
              ) : (
                <p className="rounded-xl bg-slate-50 px-4 py-4 text-sm text-slate-500">
                  You don&apos;t share a group with anyone yet. Add someone by email below, or share the link.
                </p>
              )}

              <form onSubmit={handleAddByEmail} noValidate className="space-y-2">
                <Input
                  label="Add by email"
                  type="email"
                  placeholder="friend@example.com"
                  leftIcon={<Mail className="h-5 w-5" aria-hidden="true" />}
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  error={emailError ?? undefined}
                  disabled={!isAdmin || emailBusy}
                  hint="They need a SplitX account. Otherwise you can send an invitation link."
                />
                <Button type="submit" variant="secondary" size="sm" loading={emailBusy} disabled={!isAdmin || !email.trim()}>
                  Add member
                </Button>
              </form>

              {unregistered && !emailInvite && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm">
                  <p className="text-navy-900">
                    <strong>{unregistered}</strong> isn&apos;t on SplitX yet. Create an invitation link just for them.
                  </p>
                  <Button className="mt-3" size="sm" onClick={handleCreateEmailInvite} loading={emailBusy}>
                    Create invitation
                  </Button>
                </div>
              )}
              {emailInvite && (
                <div className="rounded-xl border border-brand-100 bg-brand-50/50 p-4">
                  <p className="mb-3 text-sm text-navy-900">
                    Invitation created for <strong>{emailInvite.email}</strong>. Send them this link:
                  </p>
                  <QRInvitation inviteUrl={emailInvite.inviteUrl} groupName={active?.group.name ?? "group"} />
                </div>
              )}

              {feedback && (
                <p
                  role={feedback.tone === "error" ? "alert" : "status"}
                  className={`text-sm ${feedback.tone === "error" ? "text-rose-600" : "text-brand-700"}`}
                >
                  {feedback.text}
                </p>
              )}
            </div>
          )}

          {tab === "link" && active && (
            <QRInvitation
              inviteUrl={invitation?.inviteUrl ?? null}
              groupName={active.group.name}
              loading={invLoading}
              error={invError}
              onRegenerate={() => setNonce((n) => n + 1)}
            />
          )}
        </div>
      )}
    </Modal>
  );
}
