"use client";

import { useState } from "react";
import { Plus, Search, Users } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Modal from "@/components/common/Modal";
import GroupCard from "./GroupCard";
import type { DashboardGroup } from "./types";

export interface GroupListProps {
  groups: DashboardGroup[];
  onSelectGroup: (item: DashboardGroup) => void;
  onCreateGroup: () => void;
  /** How many groups to show before "View all". Default 4. */
  limit?: number;
}

export default function GroupList({ groups, onSelectGroup, onCreateGroup, limit = 4 }: GroupListProps) {
  const [viewAllOpen, setViewAllOpen] = useState(false);
  const [query, setQuery] = useState("");

  const needle = query.trim().toLowerCase();
  const filtered = groups.filter((item) => item.group.name.toLowerCase().includes(needle));

  function closeViewAll() {
    setViewAllOpen(false);
    setQuery("");
  }

  function selectFromModal(item: DashboardGroup) {
    closeViewAll();
    onSelectGroup(item);
  }

  return (
    <section aria-labelledby="your-groups-heading">
      <div className="mb-4 flex items-center justify-between">
        <h3 id="your-groups-heading" className="text-lg font-bold text-navy-900">
          Your groups
        </h3>
        {groups.length > 0 && (
          <button
            type="button"
            onClick={() => setViewAllOpen(true)}
            className="rounded-lg px-2 py-1 text-sm font-semibold text-brand-700 hover:bg-brand-50"
          >
            View all
          </button>
        )}
      </div>

      {groups.length === 0 ? (
        <div className="flex flex-col items-center rounded-2xl border border-dashed border-slate-200 px-6 py-12 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-pastel-mint text-brand-700">
            <Users className="h-6 w-6" aria-hidden="true" />
          </span>
          <p className="mt-4 font-semibold text-navy-900">No groups yet</p>
          <p className="mt-1 max-w-xs text-sm text-slate-500">Create a group to start splitting expenses with friends.</p>
          <Button className="mt-5" onClick={onCreateGroup} leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}>
            Create group
          </Button>
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {groups.slice(0, limit).map((item) => (
            <GroupCard key={item.group.id} item={item} onSelect={onSelectGroup} />
          ))}
        </div>
      )}

      <Modal
        open={viewAllOpen}
        onClose={closeViewAll}
        title="All groups"
        description={`You are in ${groups.length} ${groups.length === 1 ? "group" : "groups"}.`}
      >
        <Input
          label="Search groups"
          type="search"
          placeholder="Search by group name"
          leftIcon={<Search className="h-5 w-5" aria-hidden="true" />}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <div className="mt-4 flex flex-col gap-3">
          {filtered.length === 0 ? (
            <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
              No groups match &ldquo;{query.trim()}&rdquo;.
            </p>
          ) : (
            filtered.map((item) => <GroupCard key={item.group.id} item={item} onSelect={selectFromModal} />)
          )}
        </div>
      </Modal>
    </section>
  );
}
