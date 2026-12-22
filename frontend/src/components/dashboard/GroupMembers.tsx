import { UserMinus, UserPlus } from "lucide-react";
import type { GroupMember } from "@/types/group";
import MemberAvatar from "./MemberAvatar";

export interface GroupMembersProps {
  members: GroupMember[];
  currentUserId: string;
  /** Shows an "Invite" button when provided. */
  onInvite?: () => void;
  /** When provided, a remove button is shown next to every member except the current user. */
  onRemove?: (member: GroupMember) => void;
  /** Id of the member currently being removed, to disable its button. */
  removingId?: string | null;
}

export default function GroupMembers({ members, currentUserId, onInvite, onRemove, removingId = null }: GroupMembersProps) {
  return (
    <section aria-labelledby="group-members-heading">
      <div className="mb-3 flex items-center justify-between">
        <h3 id="group-members-heading" className="text-sm font-semibold text-navy-900">
          Members ({members.length})
        </h3>
        {onInvite && (
          <button
            type="button"
            onClick={onInvite}
            className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm font-semibold text-brand-700 hover:bg-brand-50"
          >
            <UserPlus className="h-4 w-4" aria-hidden="true" />
            Invite
          </button>
        )}
      </div>
      <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
        {members.map((member) => (
          <li key={member.id} className="flex items-center gap-3 px-3 py-2.5">
            <MemberAvatar name={member.name} avatarUrl={member.avatarUrl} size="sm" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-navy-900">
                {member.name}
                {member.id === currentUserId && <span className="ml-2 text-xs font-medium text-slate-400">You</span>}
              </p>
              {member.email && <p className="truncate text-xs text-slate-500">{member.email}</p>}
            </div>
            {member.role === "admin" && (
              <span className="rounded-full bg-pastel-lavender px-2.5 py-0.5 text-xs font-semibold text-violet-600">
                Admin
              </span>
            )}
            {onRemove && member.id !== currentUserId && (
              <button
                type="button"
                onClick={() => onRemove(member)}
                disabled={removingId === member.id}
                aria-label={`Remove ${member.name} from group`}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
              >
                <UserMinus className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
