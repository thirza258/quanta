import { describe, expect, it } from "vitest";
import { aggregateLevels, depthLadder } from "./book";
import { BOOK_CODES, describeCode, outcomeText, refusalText } from "./codes";
import {
  SELF_TRADE_LABELS,
  applyProfile,
  checkLimits,
  expectedEvents,
  sessionEnd,
} from "./config";
import { priceText, simTime } from "./format";
import {
  clampIndex,
  indexAtTime,
  participantsAt,
  phaseAt,
  playTick,
  step,
  tradesUntil,
} from "./replay";
import type { Account, SimConfig, Snapshot, Trade } from "./types";

const CODES = {
  SESSION_CLOSED: 101,
  HALTED: 102,
  NOT_IN_CALL: 103,
  PRICE_BAND: 104,
  VOLATILITY_INTERRUPTION: 105,
  AUCTION_UNFILLED: 106,
  EVENT_LIMIT: 110,
  AGENT_LIMIT: 111,
  SESSION_LIMIT: 112,
  SNAPSHOT_LIMIT: 113,
  OPEN_ORDER_LIMIT: 114,
};

function snapshot(time_ms: number, extra: Partial<Snapshot> = {}): Snapshot {
  return {
    time_ms,
    phase: "continuous",
    bids: [],
    asks: [],
    last: 0,
    mid: null,
    indicative_price: null,
    indicative_volume: null,
    ...extra,
  };
}

describe("L2 depth from a snapshot", () => {
  it("aggregates repeated prices and orders each side best first", () => {
    expect(
      aggregateLevels(
        [
          [9990, 100],
          [9994, 50],
          [9990, 25],
        ],
        "bid",
      ),
    ).toEqual([
      [9994, 50],
      [9990, 125],
    ]);
    expect(
      aggregateLevels(
        [
          [10002, 10],
          [9995, 5],
          [10002, 1],
        ],
        "ask",
      ),
    ).toEqual([
      [9995, 5],
      [10002, 11],
    ]);
  });

  it("builds a ladder with cumulative depth, spread and mid", () => {
    const ladder = depthLadder(
      snapshot(70_000, {
        bids: [
          [9994, 231],
          [9993, 358],
        ],
        asks: [
          [9998, 805],
          [9995, 27],
        ],
        mid: 9994.5,
      }),
    );
    expect(ladder.bids).toEqual([
      { price: 9994, quantity: 231, cumulative: 231 },
      { price: 9993, quantity: 358, cumulative: 589 },
    ]);
    // Asks run best (lowest) first, with cumulative depth from the touch.
    expect(ladder.asks).toEqual([
      { price: 9995, quantity: 27, cumulative: 27 },
      { price: 9998, quantity: 805, cumulative: 832 },
    ]);
    expect(ladder.spread).toBe(1);
    expect(ladder.maxCumulative).toBe(832);
    expect(ladder.bidDepth).toBe(589);
    expect(ladder.askDepth).toBe(832);
    expect(ladder.imbalance).toBeCloseTo((589 - 832) / (589 + 832), 12);
  });

  it("has no spread with an empty side, as in a call or at the close", () => {
    const ladder = depthLadder(snapshot(0, { bids: [[100, 5]] }));
    expect(ladder.spread).toBeNull();
    expect(ladder.asks).toEqual([]);
    expect(depthLadder(null).bids).toEqual([]);
  });
});

describe("replay stepping", () => {
  const snapshots = [0, 1000, 2000, 3000, 4000].map((t) => snapshot(t));

  it("clamps and steps within the stored snapshots", () => {
    expect(clampIndex(-3, 5)).toBe(0);
    expect(clampIndex(9, 5)).toBe(4);
    expect(clampIndex(2.7, 5)).toBe(2);
    expect(clampIndex(0, 0)).toBe(0);
    expect(step(0, 1, 5)).toBe(1);
    expect(step(4, 1, 5)).toBe(4);
    expect(step(1, -10, 5)).toBe(0);
  });

  it("finds the snapshot shown at a time: the last at or before it", () => {
    expect(indexAtTime(snapshots, -1)).toBe(0);
    expect(indexAtTime(snapshots, 0)).toBe(0);
    expect(indexAtTime(snapshots, 1999)).toBe(1);
    expect(indexAtTime(snapshots, 2000)).toBe(2);
    expect(indexAtTime(snapshots, 10_000)).toBe(4);
    expect(indexAtTime([], 5)).toBe(0);
  });

  it("plays forward by the speed and stops at the end", () => {
    expect(playTick(0, 2, 5)).toEqual({ index: 2, done: false });
    expect(playTick(3, 2, 5)).toEqual({ index: 4, done: true });
    expect(playTick(4, 1, 5)).toEqual({ index: 4, done: true });
  });

  it("names the phase in force at a time", () => {
    const phases = [
      { time_ms: 0, phase: "pre_open", cause: "session" },
      { time_ms: 60_000, phase: "continuous", cause: "opening" },
      { time_ms: 1_860_000, phase: "closing_auction", cause: "session" },
    ];
    expect(phaseAt(phases, 0)?.phase).toBe("pre_open");
    expect(phaseAt(phases, 59_999)?.phase).toBe("pre_open");
    expect(phaseAt(phases, 60_000)?.phase).toBe("continuous");
    expect(phaseAt(phases, 2_000_000)?.phase).toBe("closing_auction");
    expect(phaseAt([], 5)).toBeNull();
  });
});

describe("participants at a point of the replay", () => {
  const tape: Trade[] = [
    trade(1000, 100, 10, 0, 1),
    trade(2000, 102, 5, 1, 0),
    trade(3000, 101, 4, 2, 0),
  ];
  const accounts = [0, 1, 2].map(
    (agent) =>
      ({
        agent,
        name: `A${agent}`,
        kind: "retail",
        capital: 1_000_000,
      }) as Account,
  );

  function trade(
    time_ms: number,
    price: number,
    quantity: number,
    buyer: number,
    seller: number,
  ): Trade {
    return {
      time_ms,
      price,
      quantity,
      buyer,
      seller,
      aggressor: 1,
      venue: "continuous",
      buy_order: 1,
      sell_order: 2,
      mid_before: null,
      mid_after: null,
    };
  }

  it("counts trades up to and including a time", () => {
    expect(tradesUntil(tape, 999)).toBe(0);
    expect(tradesUntil(tape, 1000)).toBe(1);
    expect(tradesUntil(tape, 2500)).toBe(2);
    expect(tradesUntil(tape, 99_999)).toBe(3);
  });

  it("rebuilds positions, cash and P&L at the last trade's price", () => {
    const at = participantsAt(tape, accounts, 2000, 100);
    // Agent 0 bought 10 at 100 and sold 5 at 102; marked at 102.
    expect(at[0]).toMatchObject({ position: 5, cash: -1000 + 510, mark: 102 });
    expect(at[0].pnl).toBe(-1000 + 510 + 5 * 102);
    expect(at[1]).toMatchObject({ position: -5, cash: 1000 - 510 });
    expect(at[2]).toMatchObject({ position: 0, cash: 0, pnl: 0 });
    // Positions and cash each sum to zero, as on the book's ledger.
    expect(at.reduce((sum, row) => sum + row.position, 0)).toBe(0);
    expect(at.reduce((sum, row) => sum + row.cash, 0)).toBe(0);
  });

  it("marks at the reference price before the first trade", () => {
    const at = participantsAt(tape, accounts, 0, 100);
    expect(at.every((row) => row.mark === 100 && row.pnl === 0)).toBe(true);
  });
});

describe("refusal codes", () => {
  it("spells out a refused simulation with its code", () => {
    expect(
      refusalText({
        code: 112,
        reason: "SESSION_LIMIT",
        message: "A session lasts at most 14400 seconds.",
      }),
    ).toBe(
      "Refused — SESSION_LIMIT (112): A session lasts at most 14400 seconds.",
    );
  });

  it("names book and simulator codes", () => {
    expect(BOOK_CODES[36]).toBe("FILL_LIMIT");
    expect(describeCode(101, CODES)).toMatchObject({
      name: "SESSION_CLOSED",
      source: "simulator",
    });
    expect(describeCode(101, CODES).meaning).toMatch(/closed/i);
    expect(describeCode(32, CODES)).toMatchObject({
      name: "CANCEL_REQUESTED",
      source: "book",
    });
    expect(describeCode(999, CODES)).toMatchObject({
      name: "UNKNOWN",
      source: "unknown",
    });
  });

  it("reads an order outcome key", () => {
    expect(outcomeText("cancelled:101", CODES)).toBe(
      "Cancelled · SESSION_CLOSED (101)",
    );
    expect(outcomeText("rejected:104", CODES)).toBe(
      "Rejected · PRICE_BAND (104)",
    );
    expect(outcomeText("refused:114", CODES)).toBe(
      "Refused · OPEN_ORDER_LIMIT (114)",
    );
    expect(outcomeText("odd", CODES)).toBe("odd");
  });
});

describe("limits before a run", () => {
  const limits = {
    agents: 24,
    events: 150_000,
    session_s: 14_400,
    snapshots: 5000,
    fills_per_event: 10_000,
    simulations_per_owner: 50,
  };
  const base: SimConfig = {
    seed: 0,
    market: {
      reference_price: 10_000,
      tick_size: 1,
      lot_size: 1,
      price_scale: 100,
    },
    session: {
      pre_open_s: 60,
      continuous_s: 1800,
      closing_auction_s: 60,
      auctions: [],
      halts: [],
    },
    output: { snapshot_interval_ms: 1000, snapshot_depth: 5 },
    agents: [{ kind: "retail", name: "Retail", interval_ms: 400 }],
    max_events: 100_000,
  } as SimConfig;

  it("measures the session and estimates the events as the server does", () => {
    expect(sessionEnd(base)).toBe(1920);
    // Retail: 2 x end_ms / interval.
    expect(expectedEvents(base)).toBe(2 * Math.floor(1_920_000 / 400));
    expect(checkLimits(base, limits, CODES)).toEqual([]);
  });

  it("predicts each refusal with the code the server would return", () => {
    const tooLong = {
      ...base,
      session: { ...base.session, continuous_s: 14_400 },
    };
    expect(checkLimits(tooLong, limits, CODES).map((r) => r.reason)).toContain(
      "SESSION_LIMIT",
    );
    const dense = {
      ...base,
      output: { ...base.output, snapshot_interval_ms: 100 },
    };
    expect(checkLimits(dense, limits, CODES)[0]).toMatchObject({
      code: 113,
      reason: "SNAPSHOT_LIMIT",
    });
    const crowd = {
      ...base,
      agents: Array.from({ length: 25 }, (_, i) => ({
        kind: "momentum",
        name: `M${i}`,
        interval_ms: 60_000,
      })),
    } as SimConfig;
    expect(checkLimits(crowd, limits, CODES)[0]).toMatchObject({
      code: 111,
      reason: "AGENT_LIMIT",
    });
    const busy = { ...base, max_events: 1000 };
    expect(checkLimits(busy, limits, CODES)[0]).toMatchObject({
      code: 110,
      reason: "EVENT_LIMIT",
    });
  });
});

describe("market formatting", () => {
  it("shows simulation time from the session start, never as a date", () => {
    expect(simTime(0)).toBe("00:00");
    expect(simTime(61_500)).toBe("01:01");
    expect(simTime(61_500, true)).toBe("01:01.500");
    expect(simTime(3_725_000)).toBe("1:02:05");
  });

  it("scales integer prices to currency units", () => {
    expect(priceText(9998, 100)).toBe("99.98");
    expect(priceText(9994.5, 100)).toBe("99.945");
    expect(priceText(10000, 1)).toBe("10000");
    expect(priceText(null, 100)).toBe("—");
  });
});

describe("exchange profiles and self-trade prevention", () => {
  const base = {
    seed: 1,
    market: {
      tick_size: 1,
      lot_size: 1,
      reference_price: 10_003,
      price_scale: 100,
    },
  } as unknown as SimConfig;
  const profile = {
    name: "pro_rata_futures",
    title: "Pro-rata futures book (illustrative)",
    description: "",
    illustrative: true,
    market: {
      tick_size: 5,
      matching: "pro_rata",
      self_trade_prevention: "cancel_oldest",
    },
  };

  it("fills the venue fields, keeps the instrument and labels the profile", () => {
    const applied = applyProfile(base, profile);
    expect(applied.market.tick_size).toBe(5);
    expect(applied.market.matching).toBe("pro_rata");
    expect(applied.market.self_trade_prevention).toBe("cancel_oldest");
    expect(applied.market.profile).toBe("pro_rata_futures");
    expect(applied.market.price_scale).toBe(100);
    expect(applied.market.reference_price).toBe(10_000); // down to the 5-tick grid
    expect(base.market.tick_size).toBe(1); // not mutated
  });

  it("names the self-trade reason", () => {
    expect(BOOK_CODES[37]).toBe("SELF_TRADE");
    expect(describeCode(37, {}).meaning).toMatch(/own participant/);
    expect(Object.keys(SELF_TRADE_LABELS)).toEqual([
      "none",
      "cancel_newest",
      "cancel_oldest",
      "cancel_both",
    ]);
  });
});
