import { ENDPOINTS, del, get, patch, post } from "./api";
import { asArray, asRecord, toId, toOptStr, toStr } from "./normalize";
import type { CreateGroupPayload, Group, GroupMember, GroupRole, GroupType } from "@/types/group";

const GROUP_TYPES: readonly GroupType[] = ["trip", "home", "friends", "work", "other"];

function toRole(value: unknown): GroupRole {
  return value === "admin" ? "admin" : "member";
}

/** A membership row. NOTE: `id` is the *user's* id, not the membership row's id. */
export function normalizeMember(raw: unknown): GroupMember {
  const data = asRecord(raw);
  const user = asRecord(data.user);
  const email = toStr(data.email) || toStr(user.email);
  return {
    id: toId(data.user_id ?? user.id),
    name: toStr(data.name) || toStr(user.name) || toStr(user.full_name) || email.split("@")[0] || "Member",
    email: email || undefined,
    avatarUrl: toOptStr(data.avatarUrl) ?? toOptStr(user.avatarUrl) ?? null,
    role: toRole(data.role),
    joinedAt: toOptStr(data.joinedAt) ?? toOptStr(data.joined_at),
  };
}

export function normalizeGroup(raw: unknown): Group {
  const data = asRecord(raw);
  const type = toStr(data.type) || toStr(data.group_type);
  return {
    id: toId(data.id),
    name: toStr(data.name),
    description: toOptStr(data.description),
    type: (GROUP_TYPES as readonly string[]).includes(type) ? (type as GroupType) : "other",
    createdBy: toId(data.created_by ?? data.createdBy),
    createdAt: toStr(data.createdAt) || toStr(data.created_at),
    members: asArray(data.members).map(normalizeMember),
    currency: toStr(data.currency, "INR") || "INR",
    role: data.role === "admin" || data.role === "member" ? data.role : undefined,
  };
}

export async function fetchGroups(): Promise<Group[]> {
  return asArray(await get<unknown>(ENDPOINTS.groups)).map(normalizeGroup);
}

export async function fetchGroup(groupId: string): Promise<Group> {
  return normalizeGroup(await get<unknown>(`${ENDPOINTS.groups}${groupId}/`));
}

export async function createGroup(payload: CreateGroupPayload): Promise<Group> {
  return normalizeGroup(
    await post<unknown>(ENDPOINTS.groups, {
      name: payload.name.trim(),
      group_type: payload.type,
      description: payload.description?.trim() ?? "",
      currency: payload.currency,
    }),
  );
}

export async function updateGroup(
  groupId: string,
  changes: Partial<Pick<CreateGroupPayload, "name" | "description" | "type">>,
): Promise<Group> {
  return normalizeGroup(
    await patch<unknown>(`${ENDPOINTS.groups}${groupId}/`, {
      ...(changes.name !== undefined ? { name: changes.name.trim() } : {}),
      ...(changes.description !== undefined ? { description: changes.description.trim() } : {}),
      ...(changes.type !== undefined ? { group_type: changes.type } : {}),
    }),
  );
}

export async function deleteGroup(groupId: string): Promise<void> {
  await del(`${ENDPOINTS.groups}${groupId}/`);
}

/** Adds an existing SplitX user to a group by email (admins only). */
export async function addGroupMemberByEmail(groupId: string, email: string): Promise<GroupMember> {
  return normalizeMember(
    await post<unknown>(`${ENDPOINTS.groups}${groupId}/members/`, { email: email.trim().toLowerCase() }),
  );
}

export async function addGroupMemberById(groupId: string, userId: string): Promise<GroupMember> {
  return normalizeMember(await post<unknown>(`${ENDPOINTS.groups}${groupId}/members/`, { user_id: Number(userId) }));
}

/** Removes a member (admins), or leaves the group when `userId` is the caller. */
export async function removeGroupMember(groupId: string, userId: string): Promise<void> {
  await del(`${ENDPOINTS.groups}${groupId}/members/${userId}/`);
}
