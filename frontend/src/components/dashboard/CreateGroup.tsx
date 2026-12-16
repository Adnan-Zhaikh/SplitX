"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, UserPlus } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import type { UserSummary } from "@/types/auth";
import DemoNotice from "./DemoNotice";
import FriendPicker from "./FriendPicker";
import { pluralize } from "./format";
import { GROUP_TYPES } from "./groupMeta";
import { mockApi } from "./mockData";
import type { DashboardGroup, Friend, GroupType } from "./types";

export interface CreateGroupProps {
  open: boolean;
  onClose: () => void;
  /** Called with the new group so the page can add it to its list. */
  onCreated: (group: DashboardGroup) => void;
  /** Called from the success step to open the invite flow for the new group. */
  onInviteFriends?: (groupId: string) => void;
  friends: Friend[];
  currentUser: UserSummary;
}

type FieldErrors = { name?: string; type?: string };

export default function CreateGroup({ open, onClose, onCreated, onInviteFriends, friends, currentUser }: CreateGroupProps) {
  const [name, setName] = useState("");
  const [type, setType] = useState<GroupType | null>(null);
  const [members, setMembers] = useState<Friend[]>([]);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [created, setCreated] = useState<DashboardGroup | null>(null);

  useEffect(() => {
    if (open) return;
    setName("");
    setType(null);
    setMembers([]);
    setErrors({});
    setFormError(null);
    setSubmitting(false);
    setCreated(null);
  }, [open]);

  function toggleMember(friend: Friend) {
    setMembers((current) =>
      current.some((m) => m.id === friend.id) ? current.filter((m) => m.id !== friend.id) : [...current, friend],
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    const next: FieldErrors = {};
    if (!trimmed) next.name = "Enter a group name.";
    else if (trimmed.length < 2) next.name = "Use at least 2 characters.";
    if (!type) next.type = "Choose a group type.";
    setErrors(next);
    setFormError(null);
    if (next.name || next.type || !type) return;

    setSubmitting(true);
    try {
      const group = await mockApi.createGroup({ name: trimmed, type, members }, currentUser);
      onCreated(group);
      setCreated(group);
    } catch {
      setFormError("Couldn't create the group. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={created ? "Group created" : "Create group"}
      description={created ? undefined : "Name your group, pick a type and add the people who share expenses."}
      size="lg"
      footer={
        created ? (
          <>
            {onInviteFriends && (
              <Button
                variant="secondary"
                leftIcon={<UserPlus className="h-4 w-4" aria-hidden="true" />}
                onClick={() => onInviteFriends(created.group.id)}
              >
                Invite friends
              </Button>
            )}
            <Button onClick={onClose}>Done</Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" form="create-group-form" loading={submitting}>
              Create group
            </Button>
          </>
        )
      }
    >
      {created ? (
        <div className="flex flex-col items-center text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-brand-50 text-brand-600">
            <CheckCircle2 className="h-8 w-8" aria-hidden="true" />
          </span>
          <p className="mt-4 text-lg font-semibold text-navy-900">{created.group.name}</p>
          <p className="mt-1 text-sm text-slate-500">
            {pluralize(created.group.members.length, "member")} in this group.
          </p>
          <DemoNotice className="mt-5 text-left">
            This group exists on this page only. It hasn&apos;t been saved to the server, so it will disappear when you
            reload.
          </DemoNotice>
        </div>
      ) : (
        <form id="create-group-form" onSubmit={handleSubmit} noValidate className="space-y-6">
          {formError && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {formError}
            </p>
          )}
          <Input
            label="Group name"
            placeholder="For example, Goa Trip"
            value={name}
            onChange={(event) => setName(event.target.value)}
            error={errors.name}
            maxLength={60}
          />

          <fieldset>
            <legend className="mb-1.5 text-sm font-medium text-navy-900">Group type</legend>
            <div role="radiogroup" aria-label="Group type" className="flex flex-wrap gap-2">
              {GROUP_TYPES.map(({ value, label, icon: Icon, tint }) => {
                const selected = type === value;
                return (
                  <button
                    key={value}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setType(value)}
                    className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-semibold transition-colors ${
                      selected
                        ? "border-brand-600 bg-brand-50 text-brand-700"
                        : "border-slate-200 text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <span className={`flex h-6 w-6 items-center justify-center rounded-md ${tint}`}>
                      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    {label}
                  </button>
                );
              })}
            </div>
            {errors.type && <p className="mt-1.5 text-sm text-rose-600">{errors.type}</p>}
          </fieldset>

          <div>
            <p className="mb-2 text-sm font-medium text-navy-900">
              Add members <span className="font-normal text-slate-500">({members.length} added, optional)</span>
            </p>
            <FriendPicker friends={friends} selectedIds={members.map((m) => m.id)} onToggle={toggleMember} />
          </div>
        </form>
      )}
    </Modal>
  );
}
