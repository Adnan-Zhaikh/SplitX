"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, UserPlus } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import { ApiError } from "@/lib/api";
import { CURRENCIES } from "@/lib/format";
import { addGroupMemberById, createGroup } from "@/lib/groups";
import type { Group } from "@/types/group";
import FriendPicker from "./FriendPicker";
import { pluralize } from "./format";
import { GROUP_TYPES } from "./groupMeta";
import type { Friend, GroupType } from "./types";

export interface CreateGroupProps {
  open: boolean;
  onClose: () => void;
  /** Called once the group exists on the server so the page can reload. */
  onCreated: (group: Group) => void | Promise<void>;
  /** Called from the success step to open the invite flow for the new group. */
  onInviteFriends?: (groupId: string) => void;
  friends: Friend[];
  /** The person's preferred currency, used as the default for the new group. */
  defaultCurrency: string;
}

type FieldErrors = { name?: string; type?: string };

export default function CreateGroup({ open, onClose, onCreated, onInviteFriends, friends, defaultCurrency }: CreateGroupProps) {
  const [name, setName] = useState("");
  const [type, setType] = useState<GroupType | null>(null);
  const [currency, setCurrency] = useState(defaultCurrency);
  const [members, setMembers] = useState<Friend[]>([]);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [created, setCreated] = useState<{ group: Group; added: number; failed: string[] } | null>(null);

  useEffect(() => {
    if (open) {
      setCurrency(defaultCurrency);
      return;
    }
    setName("");
    setType(null);
    setMembers([]);
    setErrors({});
    setFormError(null);
    setSubmitting(false);
    setCreated(null);
  }, [open, defaultCurrency]);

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
      const group = await createGroup({ name: trimmed, type, currency });
      // Add the chosen people; one failing must not undo the group.
      const failed: string[] = [];
      let added = 0;
      for (const member of members) {
        try {
          await addGroupMemberById(group.id, member.id);
          added += 1;
        } catch {
          failed.push(member.name);
        }
      }
      // Wait for the page to reload so the new group is available to "Invite friends".
      await onCreated(group);
      setCreated({ group, added, failed });
    } catch (error) {
      const apiError = error instanceof ApiError ? error : null;
      setErrors({ name: apiError?.fieldErrors.name?.[0] });
      setFormError(apiError?.message ?? "Couldn't create the group. Try again.");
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
            <Button variant="secondary" onClick={onClose} disabled={submitting}>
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
            {pluralize(1 + created.added, "member")} in this group. Invite more people any time.
          </p>
          {created.failed.length > 0 && (
            <p role="alert" className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-left text-sm text-amber-800">
              The group was created, but {created.failed.join(", ")} could not be added. Try again from Invite friends.
            </p>
          )}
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
            disabled={submitting}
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
                    disabled={submitting}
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
            <label htmlFor="group-currency" className="mb-1.5 block text-sm font-medium text-navy-900">
              Currency
            </label>
            <select
              id="group-currency"
              value={currency}
              onChange={(event) => setCurrency(event.target.value)}
              disabled={submitting}
              className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-navy-900 hover:border-slate-300"
            >
              {CURRENCIES.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.label}
                </option>
              ))}
            </select>
            <p className="mt-1.5 text-sm text-slate-500">Every expense in this group uses this currency. It can&apos;t be changed after expenses exist.</p>
          </div>

          {friends.length > 0 && (
            <div>
              <p className="mb-2 text-sm font-medium text-navy-900">
                Add people you already split with <span className="font-normal text-slate-500">({members.length} added, optional)</span>
              </p>
              <FriendPicker friends={friends} selectedIds={members.map((m) => m.id)} onToggle={toggleMember} />
            </div>
          )}
          <p className="text-sm text-slate-500">
            You can also invite anyone by email, link or QR code once the group is created.
          </p>
        </form>
      )}
    </Modal>
  );
}
