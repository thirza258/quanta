// Replay of a stored simulation. The result is a tape and a series of L2
// snapshots, so "replay" means moving an index through the stored snapshots and
// showing everything as of that snapshot's time. Nothing is simulated again in
// the browser.
import type { Account, Phase, Snapshot, Trade } from "./types";

export function clampIndex(index: number, length: number): number {
  if (length <= 0) return 0;
  return Math.min(length - 1, Math.max(0, Math.floor(index)));
}

export function step(index: number, delta: number, length: number): number {
  return clampIndex(index + delta, length);
}

/** One tick of playback: `speed` snapshots on, stopping at the last. */
export function playTick(
  index: number,
  speed: number,
  length: number,
): { index: number; done: boolean } {
  const next = clampIndex(index + Math.max(1, Math.floor(speed)), length);
  return { index: next, done: next >= length - 1 };
}

/** The number of items whose time is at or before `time` (they are in time order). */
function countUntil<T>(
  rows: T[],
  time: number,
  at: (row: T) => number,
): number {
  let low = 0;
  let high = rows.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (at(rows[middle]) <= time) low = middle + 1;
    else high = middle;
  }
  return low;
}

/** The snapshot shown at a time: the last one at or before it (the first, before any). */
export function indexAtTime(snapshots: Snapshot[], time: number): number {
  return clampIndex(
    countUntil(snapshots, time, (row) => row.time_ms) - 1,
    snapshots.length,
  );
}

export function tradesUntil(tape: Trade[], time: number): number {
  return countUntil(tape, time, (row) => row.time_ms);
}

export function phaseAt(phases: Phase[], time: number): Phase | null {
  const n = countUntil(phases, time, (row) => row.time_ms);
  return n ? phases[n - 1] : null;
}

export type ParticipantState = {
  agent: number;
  name: string;
  kind: string;
  position: number;
  /** Price units, from trades alone; capital is not included. */
  cash: number;
  /** Fees paid, in price units (market model 2; a rebate is negative). */
  fees: number;
  mark: number;
  /** cash − fees + position × mark, in price units. */
  pnl: number;
  bought: number;
  sold: number;
};

/**
 * Every participant's position, cash, fees and P&L as of `time`, rebuilt from
 * the tape. The mark is the last trade at or before `time`, else the reference
 * price, as the server marks the final accounts. A tape stored before fees
 * (market model 1) has none.
 */
export function participantsAt(
  tape: Trade[],
  accounts: Pick<Account, "agent" | "name" | "kind">[],
  time: number,
  referencePrice: number,
): ParticipantState[] {
  const n = tradesUntil(tape, time);
  const state = new Map<
    number,
    {
      position: number;
      cash: number;
      fees: number;
      bought: number;
      sold: number;
    }
  >(
    accounts.map((account) => [
      account.agent,
      { position: 0, cash: 0, fees: 0, bought: 0, sold: 0 },
    ]),
  );
  for (let i = 0; i < n; i += 1) {
    const trade = tape[i];
    const value = trade.price * trade.quantity;
    const buyer = state.get(trade.buyer);
    const seller = state.get(trade.seller);
    if (buyer) {
      buyer.position += trade.quantity;
      buyer.cash -= value;
      buyer.fees += trade.buyer_fee ?? 0;
      buyer.bought += trade.quantity;
    }
    if (seller) {
      seller.position -= trade.quantity;
      seller.cash += value;
      seller.fees += trade.seller_fee ?? 0;
      seller.sold += trade.quantity;
    }
  }
  const mark = n ? tape[n - 1].price : referencePrice;
  return accounts.map((account) => {
    const row = state.get(account.agent)!;
    return {
      agent: account.agent,
      name: account.name,
      kind: account.kind,
      ...row,
      mark,
      pnl: row.cash - row.fees + row.position * mark,
    };
  });
}

export type PathPoint = { time: number } & Record<string, number>;

/**
 * Each agent's P&L and position at evenly spaced times, in one pass over the
 * tape, for the participant monitor's charts. Keys are `a<index>`.
 */
export function participantPaths(
  tape: Trade[],
  agents: number[],
  endMs: number,
  referencePrice: number,
  points = 240,
): { pnl: PathPoint[]; position: PathPoint[] } {
  const position = new Map(agents.map((agent) => [agent, 0]));
  const cash = new Map(agents.map((agent) => [agent, 0]));
  const pnl: PathPoint[] = [];
  const held: PathPoint[] = [];
  let i = 0;
  let mark = referencePrice;
  const count = Math.max(2, points);
  for (let k = 0; k < count; k += 1) {
    const time = Math.round((endMs * k) / (count - 1));
    while (i < tape.length && tape[i].time_ms <= time) {
      const trade = tape[i];
      const value = trade.price * trade.quantity;
      // Cash here is net of fees, so the path ends at the stored P&L.
      if (position.has(trade.buyer)) {
        position.set(trade.buyer, position.get(trade.buyer)! + trade.quantity);
        cash.set(
          trade.buyer,
          cash.get(trade.buyer)! - value - (trade.buyer_fee ?? 0),
        );
      }
      if (position.has(trade.seller)) {
        position.set(
          trade.seller,
          position.get(trade.seller)! - trade.quantity,
        );
        cash.set(
          trade.seller,
          cash.get(trade.seller)! + value - (trade.seller_fee ?? 0),
        );
      }
      mark = trade.price;
      i += 1;
    }
    const pnlRow: PathPoint = { time };
    const heldRow: PathPoint = { time };
    for (const agent of agents) {
      pnlRow[`a${agent}`] = cash.get(agent)! + position.get(agent)! * mark;
      heldRow[`a${agent}`] = position.get(agent)!;
    }
    pnl.push(pnlRow);
    held.push(heldRow);
  }
  return { pnl, position: held };
}

/** At most `max` items, evenly spaced, always keeping the last. */
export function thin<T>(rows: T[], max: number): T[] {
  if (rows.length <= max) return rows;
  const stride = rows.length / max;
  const out: T[] = [];
  for (let k = 0; k < max - 1; k += 1) out.push(rows[Math.floor(k * stride)]);
  out.push(rows[rows.length - 1]);
  return out;
}
