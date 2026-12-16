import type { UserSummary } from "./auth";

export type GroupRole = "admin" | "member";

export interface GroupMember extends UserSummary {
  email?: string;
  role: GroupRole;
  joinedAt?: string;
}

export interface Group {
  id: string;
  name: string;
  description?: string;
  createdBy: string;
  createdAt: string;
  members: GroupMember[];
  /** Currency code for the group, e.g. "INR". */
  currency?: string;
}

export interface CreateGroupPayload {
  name: string;
  description?: string;
  currency?: string;
}

export interface GroupInvitation {
  id: string;
  groupId: string;
  /** Code or token embedded in the invite link / QR code. */
  code: string;
  inviteUrl?: string;
  expiresAt?: string;
}
