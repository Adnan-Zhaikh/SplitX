import type { UserSummary } from "./auth";

export type GroupRole = "admin" | "member";

/** Presentation type chosen when a group is created. */
export type GroupType = "trip" | "home" | "friends" | "work" | "other";

export interface GroupMember extends UserSummary {
  email?: string;
  role: GroupRole;
  joinedAt?: string;
}

export interface Group {
  id: string;
  name: string;
  description?: string;
  type: GroupType;
  createdBy: string;
  createdAt: string;
  members: GroupMember[];
  /** Currency code for the group, e.g. "INR". */
  currency: string;
  /** The signed-in user's role in this group. */
  role?: GroupRole;
}

export interface CreateGroupPayload {
  name: string;
  type: GroupType;
  description?: string;
  currency?: string;
}

export interface GroupInvitation {
  id: string;
  groupId: string;
  /** Token embedded in the invite link / QR code. */
  code: string;
  inviteUrl: string;
  /** Present when the invitation is restricted to one email address. */
  email?: string | null;
  expiresAt?: string;
}

/** What anyone holding an invitation link may see before accepting. */
export interface InvitationPreview {
  status: "pending" | "accepted" | "expired" | "cancelled";
  canAccept: boolean;
  isEmailRestricted: boolean;
  email?: string | null;
  groupName: string;
  groupDescription?: string;
  memberCount: number;
  currency: string;
  inviterName: string;
}
