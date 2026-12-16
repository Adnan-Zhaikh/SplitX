"use client";

import { useState } from "react";
import { Check, Plus, Search } from "lucide-react";
import Input from "@/components/common/Input";
import MemberAvatar from "./MemberAvatar";
import type { Friend } from "./types";

export interface FriendPickerProps {
  friends: Friend[];
  selectedIds: string[];
  /** Friends who can't be picked (already in the group). */
  disabledIds?: string[];
  onToggle: (friend: Friend) => void;
}

/** Searchable friend list with add/remove toggles. Shared by CreateGroup and InviteFriends. */
export default function FriendPicker({ friends, selectedIds, disabledIds = [], onToggle }: FriendPickerProps) {
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const visible = friends.filter((f) => `${f.name} ${f.email}`.toLowerCase().includes(needle));

  return (
    <div>
      <Input
        label="Search friends"
        type="search"
        placeholder="Search by name or email"
        leftIcon={<Search className="h-5 w-5" aria-hidden="true" />}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      {visible.length === 0 ? (
        <p className="mt-3 rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          No friends match &ldquo;{query.trim()}&rdquo;.
        </p>
      ) : (
        <ul className="mt-3 max-h-56 divide-y divide-slate-100 overflow-y-auto rounded-xl border border-slate-200">
          {visible.map((friend) => {
            const inGroup = disabledIds.includes(friend.id);
            const selected = selectedIds.includes(friend.id);
            return (
              <li key={friend.id} className="flex items-center gap-3 px-3 py-2.5">
                <MemberAvatar name={friend.name} avatarUrl={friend.avatarUrl} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-navy-900">{friend.name}</p>
                  <p className="truncate text-xs text-slate-500">{friend.email}</p>
                </div>
                {inGroup ? (
                  <span className="text-xs font-medium text-slate-400">In group</span>
                ) : (
                  <button
                    type="button"
                    onClick={() => onToggle(friend)}
                    aria-pressed={selected}
                    aria-label={`${selected ? "Remove" : "Add"} ${friend.name}`}
                    className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                      selected
                        ? "bg-brand-600 text-white hover:bg-brand-700"
                        : "border border-slate-200 text-navy-900 hover:bg-slate-50"
                    }`}
                  >
                    {selected ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : <Plus className="h-3.5 w-3.5" aria-hidden="true" />}
                    {selected ? "Added" : "Add"}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
