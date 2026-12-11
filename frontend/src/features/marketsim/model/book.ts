// The L2 order book as a stored snapshot shows it: price levels with their
// visible quantity, a side at a time. The order-level (L3) view is rebuilt by
// the server from the stored book log (model/orders.ts, l3Levels).
import type { Level, Snapshot } from "./types";

export type Rung = { price: number; quantity: number; cumulative: number };

export type Ladder = {
  /** Best (highest) bid first. */
  bids: Rung[];
  /** Best (lowest) ask first. */
  asks: Rung[];
  spread: number | null;
  bidDepth: number;
  askDepth: number;
  maxCumulative: number;
  /** (bid depth − ask depth) / total, in the levels shown; null when empty. */
  imbalance: number | null;
};

/** One entry per price, quantities summed, best price first. */
export function aggregateLevels(levels: Level[], side: "bid" | "ask"): Level[] {
  const byPrice = new Map<number, number>();
  for (const [price, quantity] of levels)
    byPrice.set(price, (byPrice.get(price) ?? 0) + quantity);
  return [...byPrice.entries()].sort((a, b) =>
    side === "bid" ? b[0] - a[0] : a[0] - b[0],
  );
}

function rungs(levels: Level[]): Rung[] {
  let cumulative = 0;
  return levels.map(([price, quantity]) => {
    cumulative += quantity;
    return { price, quantity, cumulative };
  });
}

export function depthLadder(snapshot: Snapshot | null | undefined): Ladder {
  const bids = rungs(aggregateLevels(snapshot?.bids ?? [], "bid"));
  const asks = rungs(aggregateLevels(snapshot?.asks ?? [], "ask"));
  const bidDepth = bids.at(-1)?.cumulative ?? 0;
  const askDepth = asks.at(-1)?.cumulative ?? 0;
  const total = bidDepth + askDepth;
  return {
    bids,
    asks,
    spread: bids.length && asks.length ? asks[0].price - bids[0].price : null,
    bidDepth,
    askDepth,
    maxCumulative: Math.max(bidDepth, askDepth),
    imbalance: total ? (bidDepth - askDepth) / total : null,
  };
}
