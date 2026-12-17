import type {
  PersonBalance,
  SettlementRecord,
  SettlementSnapshot,
} from "./types";

/**
 * All settlement sample values live in this file.
 * The API layer clones these objects before returning them.
 */

const DAY_MS = 24 * 60 * 60 * 1000;

function daysAgo(days: number, extraHours = 0): string {
  return new Date(Date.now() - days * DAY_MS - extraHours * 60 * 60 * 1000).toISOString();
}

export const MOCK_OVERALL_BALANCE = 2300;

export function createMockBalances(): PersonBalance[] {
  return [
    {
      id: "person_alex",
      name: "Alex",
      email: "alex@example.com",
      color: "#3B82F6",
      balance: 1200,
    },
    {
      id: "person_sam",
      name: "Sam",
      email: "sam@example.com",
      color: "#8B5CF6",
      balance: 1100,
    },
    {
      id: "person_john",
      name: "John",
      email: "john@example.com",
      color: "#F59E0B",
      balance: -2500,
    },
  ];
}

export function createMockHistory(): SettlementRecord[] {
  return [
    {
      id: "sample_settlement_1",
      personId: "person_alex",
      personName: "Alex",
      personColor: "#3B82F6",
      amount: 600,
      direction: "received",
      status: "completed",
      createdAt: daysAgo(2, 3),
      reference: "TXN-SX-8F2K1A",
      method: "upi",
      note: "Dinner split at Olive.",
    },
    {
      id: "sample_settlement_2",
      personId: "person_sam",
      personName: "Sam",
      personColor: "#8B5CF6",
      amount: 450,
      direction: "paid",
      status: "completed",
      createdAt: daysAgo(5, 1),
      reference: "TXN-SX-7D9M2P",
      method: "card",
    },
    {
      id: "sample_settlement_3",
      personId: "person_john",
      personName: "John",
      personColor: "#F59E0B",
      amount: 1200,
      direction: "requested",
      status: "pending",
      createdAt: daysAgo(8, 5),
      reference: "REQ-SX-3B6Q8T",
      note: "Weekend groceries.",
    },
    {
      id: "sample_settlement_4",
      personId: "person_priya",
      personName: "Priya Nair",
      personColor: "#EC4899",
      amount: 900,
      direction: "received",
      status: "completed",
      createdAt: daysAgo(16, 2),
      reference: "TXN-SX-2C4V7L",
      method: "upi",
    },
    {
      id: "sample_settlement_5",
      personId: "person_sam",
      personName: "Sam",
      personColor: "#8B5CF6",
      amount: 1500,
      direction: "paid",
      status: "pending",
      createdAt: daysAgo(26, 4),
      reference: "TXN-SX-9A3E5N",
      method: "netbanking",
      note: "Awaiting bank confirmation.",
    },
  ];
}

export function createMockSettlementSnapshot(): SettlementSnapshot {
  return {
    overallBalance: MOCK_OVERALL_BALANCE,
    balances: createMockBalances(),
    history: createMockHistory(),
  };
}
