import { ENDPOINTS, get, post } from "./api";
import { asRecord, toBool, toId, toNum, toOptStr, toStr } from "./normalize";
import { normalizeGroup } from "./groups";
import type { Group, GroupInvitation, InvitationPreview } from "@/types/group";

/** Creates a shareable link/QR invitation, or an email-restricted one when `email` is given. */
export async function createInvitation(groupId: string, email?: string): Promise<GroupInvitation> {
  const trimmed = email?.trim().toLowerCase();
  const data = asRecord(
    await post<unknown>(ENDPOINTS.invitations, {
      group: Number(groupId),
      invitation_type: trimmed ? "manual" : "qr",
      ...(trimmed ? { email: trimmed } : {}),
    }),
  );
  return {
    id: toId(data.id),
    groupId: toId(data.group),
    code: toStr(data.token),
    // Built from the address this site is open on, so it can never point at the wrong host.
    inviteUrl: `${window.location.origin}/invite/${encodeURIComponent(toStr(data.token))}`,
    email: toOptStr(data.email) ?? null,
    expiresAt: toOptStr(data.expires_at),
  };
}

export async function previewInvitation(token: string): Promise<InvitationPreview> {
  const data = asRecord(await get<unknown>(`${ENDPOINTS.invitations}${encodeURIComponent(token)}/`));
  const group = asRecord(data.group);
  const inviter = asRecord(data.inviter);
  const status = toStr(data.status);
  return {
    status: (["pending", "accepted", "expired", "cancelled"].includes(status) ? status : "pending") as InvitationPreview["status"],
    canAccept: toBool(data.can_accept),
    isEmailRestricted: toBool(data.is_email_restricted),
    email: toOptStr(data.email) ?? null,
    groupName: toStr(group.name, "a group"),
    groupDescription: toOptStr(group.description),
    memberCount: toNum(group.member_count),
    currency: toStr(group.currency, "INR"),
    inviterName: toStr(inviter.name, "Someone"),
  };
}

export async function acceptInvitation(token: string): Promise<Group> {
  const data = asRecord(await post<unknown>(`${ENDPOINTS.invitations}${encodeURIComponent(token)}/accept/`, {}));
  return normalizeGroup(data.group);
}
