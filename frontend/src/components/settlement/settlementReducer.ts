import { createMockSettlementSnapshot } from "./mockData";
import type {
  PersonBalance,
  SettlementRecord,
  SettlementSnapshot,
} from "./types";

export interface SettlementState {
  overallBalance: number;
  balances: PersonBalance[];
  history: SettlementRecord[];
}

export type SettlementAction =
  | { type: "hydrate"; snapshot: SettlementSnapshot }
  | { type: "add_request"; record: SettlementRecord }
  | { type: "record_payment"; record: SettlementRecord; amount: number }
  | { type: "settle_all"; records: SettlementRecord[] };

export function createInitialSettlementState(): SettlementState {
  return createMockSettlementSnapshot();
}

function prependUnique(
  history: SettlementRecord[],
  additions: SettlementRecord[],
): SettlementRecord[] {
  const additionIds = new Set(additions.map((record) => record.id));
  return [...additions, ...history.filter((record) => !additionIds.has(record.id))];
}

export function settlementReducer(
  state: SettlementState,
  action: SettlementAction,
): SettlementState {
  switch (action.type) {
    case "hydrate":
      return {
        overallBalance: action.snapshot.overallBalance,
        balances: action.snapshot.balances,
        history: action.snapshot.history,
      };

    case "add_request":
      return {
        ...state,
        history: prependUnique(state.history, [action.record]),
      };

    case "record_payment": {
      let receivedAmount = 0;
      let foundPerson = false;

      const balances = state.balances.map((person) => {
        if (person.id !== action.record.personId) return person;
        foundPerson = true;

        if (action.record.direction === "received") {
          const appliedAmount = Math.min(action.amount, Math.max(0, person.balance));
          receivedAmount += appliedAmount;
          return { ...person, balance: person.balance - appliedAmount };
        }

        // Paying someone you owe clears your debt. It does not change what others owe you.
        const appliedAmount = Math.min(action.amount, Math.max(0, -person.balance));
        return { ...person, balance: person.balance + appliedAmount };
      });

      // Balances can arrive before the person list. Keep history even then.
      if (!foundPerson) {
        return {
          ...state,
          history: prependUnique(state.history, [action.record]),
        };
      }

      const allSettled = balances.every((person) => person.balance === 0);
      const nextOverall = Math.max(0, state.overallBalance - receivedAmount);

      return {
        ...state,
        balances,
        overallBalance: allSettled ? 0 : nextOverall,
        history: prependUnique(state.history, [action.record]),
      };
    }

    case "settle_all": {
      if (action.records.length === 0) return state;
      return {
        ...state,
        overallBalance: 0,
        balances: state.balances.map((person) => ({ ...person, balance: 0 })),
        history: prependUnique(state.history, action.records),
      };
    }

    default:
      return state;
  }
}
