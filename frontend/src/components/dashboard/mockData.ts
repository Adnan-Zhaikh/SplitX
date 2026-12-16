/*
 * ALL MOCK DATA FOR THE DASHBOARD LIVES IN THIS FILE.
 *
 * No backend endpoints are configured for the dashboard yet, so each function
 * in `mockApi` stands in for one API call, with the same inputs and outputs
 * the real call will need. To go live, replace the body of each function with
 * a request through "@/lib/api" (get/post) and delete the sample data below.
 * Components never import sample data directly, only `mockApi`.
 */
import type { UserSummary } from "@/types/auth";
import type { Expense, Receipt } from "@/types/expense";
import type { Group, GroupInvitation, GroupMember } from "@/types/group";
import type { DashboardData, DashboardGroup, Friend, GroupType, RecentTransaction } from "./types";

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

function at(daysAgo: number, hour: number, minute: number): string {
  const d = new Date();
  d.setDate(d.getDate() - daysAgo);
  d.setHours(hour, minute, 0, 0);
  return d.toISOString();
}

function hoursAgo(hours: number): string {
  return new Date(Date.now() - hours * 3_600_000).toISOString();
}

function equalSplits(amount: number, userIds: string[]) {
  const share = Math.round((amount / userIds.length) * 100) / 100;
  return userIds.map((userId) => ({ userId, amount: share }));
}

const FRIENDS: Friend[] = [
  { id: "mock-alex", name: "Alex Morgan", email: "alex.morgan@example.com" },
  { id: "mock-sam", name: "Sam Rivera", email: "sam.rivera@example.com" },
  { id: "mock-john", name: "John Carter", email: "john.carter@example.com" },
  { id: "mock-priya", name: "Priya Nair", email: "priya.nair@example.com" },
  { id: "mock-rohan", name: "Rohan Mehta", email: "rohan.mehta@example.com" },
  { id: "mock-meera", name: "Meera Iyer", email: "meera.iyer@example.com" },
  { id: "mock-kabir", name: "Kabir Shah", email: "kabir.shah@example.com" },
  { id: "mock-ananya", name: "Ananya Rao", email: "ananya.rao@example.com" },
];

const friend = (id: string): Friend => {
  const found = FRIENDS.find((f) => f.id === id);
  if (!found) throw new Error(`Unknown mock friend ${id}`);
  return found;
};

const toMember = (f: Friend, role: GroupMember["role"] = "member"): GroupMember => ({
  id: f.id,
  name: f.name,
  email: f.email,
  avatarUrl: f.avatarUrl,
  role,
  joinedAt: at(30, 10, 0),
});

function buildDashboardData(me: UserSummary): DashboardData {
  const meMember: GroupMember = { id: me.id, name: me.name, avatarUrl: me.avatarUrl, role: "admin", joinedAt: at(30, 10, 0) };

  const goa: Group = {
    id: "mock-group-goa",
    name: "Goa Trip",
    createdBy: me.id,
    createdAt: at(30, 10, 0),
    currency: "INR",
    members: [meMember, toMember(friend("mock-alex")), toMember(friend("mock-sam")), toMember(friend("mock-john"))],
  };
  const flat: Group = {
    id: "mock-group-flat",
    name: "Flatmates",
    createdBy: me.id,
    createdAt: at(90, 10, 0),
    currency: "INR",
    members: [meMember, toMember(friend("mock-sam")), toMember(friend("mock-john"))],
  };

  const groups: DashboardGroup[] = [
    { group: goa, type: "trip", expenseCount: 12, balance: -850 },
    { group: flat, type: "home", expenseCount: 8, balance: 600 },
  ];

  const expense = (
    id: string,
    group: Group,
    title: string,
    amount: number,
    paidBy: Friend,
    category: string,
    date: string,
  ): RecentTransaction => ({
    paidByName: paidBy.name.split(" ")[0] ?? paidBy.name,
    groupName: group.name,
    expense: {
      id,
      groupId: group.id,
      title,
      amount,
      currency: "INR",
      paidBy: paidBy.id,
      category,
      date,
      splitType: "equal",
      splits: equalSplits(amount, group.members.map((m) => m.id)),
      createdAt: date,
    } satisfies Expense,
  });

  const transactions: RecentTransaction[] = [
    expense("mock-exp-1", goa, "Dinner", 1200, friend("mock-alex"), "food", hoursAgo(3)),
    expense("mock-exp-2", flat, "Movie Tickets", 600, friend("mock-sam"), "entertainment", at(1, 19, 15)),
    expense("mock-exp-3", flat, "Groceries", 950, friend("mock-john"), "groceries", at(3, 11, 0)),
    expense("mock-exp-4", flat, "Electricity Bill", 4800, friend("mock-sam"), "utilities", at(6, 9, 30)),
    expense("mock-exp-5", goa, "Airport Cab", 1500, friend("mock-alex"), "transport", at(9, 6, 45)),
    expense("mock-exp-6", goa, "Beach Shack Lunch", 2100, friend("mock-john"), "food", at(10, 14, 10)),
  ];

  return {
    summary: {
      totalExpenses: 24500,
      totalOwes: 1200,
      totalOwed: 3500,
      netBalance: 2300,
      currency: "INR",
      owesToCount: 2,
      owedByCount: 3,
      groupCount: groups.length,
    },
    groups,
    transactions,
    friends: FRIENDS,
  };
}

export const mockApi = {
  /** Real call: summary, groups, recent expenses and friends for the signed-in user. */
  async getDashboardData(me: UserSummary): Promise<DashboardData> {
    await wait(350);
    return buildDashboardData(me);
  },

  /** Real call: create a group with the chosen members. */
  async createGroup(
    input: { name: string; type: GroupType; members: Friend[] },
    me: UserSummary,
  ): Promise<DashboardGroup> {
    await wait(500);
    const now = new Date().toISOString();
    return {
      type: input.type,
      expenseCount: 0,
      balance: 0,
      group: {
        id: `mock-group-${Date.now()}`,
        name: input.name,
        createdBy: me.id,
        createdAt: now,
        currency: "INR",
        members: [
          { id: me.id, name: me.name, avatarUrl: me.avatarUrl, role: "admin", joinedAt: now },
          ...input.members.map((f) => ({ ...toMember(f), joinedAt: now })),
        ],
      },
    };
  },

  /** Real call: upload the image to OCR. The result below is SAMPLE data, not read from the file. */
  async scanReceipt(file: File): Promise<Receipt> {
    void file;
    await wait(1600);
    return {
      id: `mock-receipt-${Date.now()}`,
      imageUrl: "",
      status: "processed",
      merchant: "Sample Restaurant",
      total: 900,
      items: [
        { id: "r1", name: "Paneer Tikka", quantity: 1, price: 320 },
        { id: "r2", name: "Butter Naan", quantity: 4, price: 45 },
        { id: "r3", name: "Dal Makhani", quantity: 1, price: 280 },
        { id: "r4", name: "Masala Soda", quantity: 2, price: 60 },
      ],
    };
  },

  /** Real call: create or fetch an invitation link for a group. The link below is a placeholder. */
  async createInvitation(groupId: string): Promise<GroupInvitation> {
    await wait(300);
    const code = Math.random().toString(36).slice(2, 10).toUpperCase();
    return {
      id: `mock-invite-${code}`,
      groupId,
      code,
      inviteUrl: `${window.location.origin}/invite/${code}`,
      expiresAt: new Date(Date.now() + 7 * 86_400_000).toISOString(),
    };
  },
};
