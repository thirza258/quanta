import { describe, expect, it } from "vitest";
import { outcomeText, reasonText } from "./codes";
import { expectedEvents, userActionTemplate, userTemplate } from "./config";
import {
  barIntervals,
  l3Levels,
  ohlcv,
  orderTypeLabel,
  userEvents,
  userEventText,
  userStatusAt,
} from "./orders";
import { participantsAt } from "./replay";
import type { L3Order, L3View, SimConfig, Trade, UserResult } from "./types";

const CODES = {
  SESSION_CLOSED: 101,
  NOT_IN_CALL: 103,
  PRICE_BAND: 104,
  CONTINUOUS_ONLY: 107,
  AMEND_IN_CALL: 108,
};

function order(extra: Partial<L3Order>): L3Order {
  return {
    side: "buy",
    level: 0,
    price: 9990,
    position: 0,
    order_id: 1,
    agent: 0,
    name: "maker",
    type: "limit",
    visible: 100,
    quantity: 100,
    hidden: false,
    mine: false,
    ref: null,
    beyond: false,
    ...extra,
  };
}

function view(orders: L3Order[]): L3View {
  return {
    simulated: true,
    label: "Simulated",
    available: true,
    orders,
    waiting: [],
  };
}

function trade(time_ms: number, price: number, quantity: number): Trade {
  return {
    time_ms,
    price,
    quantity,
    buyer: 0,
    seller: 1,
    aggressor: 1,
    venue: "continuous",
    buy_order: 1,
    sell_order: 2,
    mid_before: null,
    mid_after: null,
  };
}

describe("L3 rows", () => {
  it("groups orders by level, in queue order, best level first on each side", () => {
    const shaped = l3Levels(
      view([
        order({ order_id: 3, price: 9990, position: 1 }),
        order({ order_id: 2, price: 9991, level: 0 }),
        order({ order_id: 1, price: 9990, position: 0 }),
        order({ order_id: 5, side: "sell", price: 10_002, level: 1 }),
        order({ order_id: 4, side: "sell", price: 10_001, level: 0 }),
      ]),
    );
    expect(shaped.bids.map((l) => [l.price, l.rows.map((r) => r.id)])).toEqual([
      [9991, [2]],
      [9990, [1, 3]],
    ]);
    expect(shaped.asks.map((l) => l.price)).toEqual([10_001, 10_002]);
    expect(shaped.bids[1].rows.map((r) => r.position)).toEqual([1, 2]);
  });

  it("shows others' hidden orders as hidden, and the user's in full", () => {
    const shaped = l3Levels(
      view([
        order({
          order_id: 1,
          type: "hidden",
          visible: 0,
          quantity: null,
          hidden: true,
        }),
        order({
          order_id: 2,
          position: 1,
          type: "peg_midpoint",
          visible: 0,
          quantity: 300,
          hidden: true,
          mine: true,
          ref: "mid",
          name: "You",
        }),
        order({
          order_id: 3,
          position: 2,
          type: "iceberg",
          visible: 100,
          quantity: 100,
        }),
      ]),
    );
    const rows = shaped.bids[0].rows;
    expect(rows.map((r) => r.quantity)).toEqual([
      "hidden",
      "300 (hidden)",
      "100",
    ]);
    expect(rows.map((r) => r.type)).toEqual([
      "Hidden",
      "Midpoint peg",
      "Iceberg",
    ]);
    expect(rows[1]).toMatchObject({ mine: true, owner: "You · mid" });
    expect(shaped.mine).toBe(1);
  });

  it("marks the user's orders beyond the levels asked for", () => {
    const shaped = l3Levels(
      view([order({ level: 7, beyond: true, mine: true, ref: "far" })]),
    );
    expect(shaped.bids[0]).toMatchObject({ level: 7, beyond: true });
  });

  it("names every order type", () => {
    expect(orderTypeLabel("peg_primary")).toBe("Primary peg");
    expect(orderTypeLabel("stop_limit")).toBe("Stop-limit");
    expect(orderTypeLabel("something")).toBe("something");
  });
});

describe("OHLCV bars from the tape", () => {
  const tape = [
    trade(100, 10_000, 5),
    trade(400, 10_004, 2),
    trade(900, 9_998, 1),
    trade(1_000, 10_001, 3),
    trade(3_500, 10_010, 4),
  ];

  it("buckets trades by interval with open, high, low, close and volume", () => {
    expect(ohlcv(tape, 1_000)).toEqual([
      {
        time: 0,
        open: 10_000,
        high: 10_004,
        low: 9_998,
        close: 9_998,
        volume: 8,
        trades: 3,
      },
      {
        time: 1_000,
        open: 10_001,
        high: 10_001,
        low: 10_001,
        close: 10_001,
        volume: 3,
        trades: 1,
      },
      {
        time: 3_000,
        open: 10_010,
        high: 10_010,
        low: 10_010,
        close: 10_010,
        volume: 4,
        trades: 1,
      },
    ]);
  });

  it("keeps the totals whatever the interval", () => {
    for (const interval of [1, 250, 1_000, 60_000]) {
      const bars = ohlcv(tape, interval);
      expect(bars.reduce((sum, b) => sum + b.volume, 0)).toBe(15);
      expect(bars.reduce((sum, b) => sum + b.trades, 0)).toBe(5);
      for (const b of bars) {
        expect(b.low).toBeLessThanOrEqual(Math.min(b.open, b.close));
        expect(b.high).toBeGreaterThanOrEqual(Math.max(b.open, b.close));
        expect(b.time % interval).toBe(0);
      }
    }
    expect(ohlcv([], 1_000)).toEqual([]);
  });

  it("offers intervals that give a readable number of bars", () => {
    const options = barIntervals(3_600_000);
    expect(options.every((ms) => 3_600_000 / ms <= 720)).toBe(true);
    expect(options).toContain(60_000);
    expect(barIntervals(60_000)).toContain(1_000);
  });
});

describe("the scripted user's orders", () => {
  const user: UserResult = {
    name: "You",
    agent: 2,
    participant: 3,
    orders: [],
    events: {
      columns: [
        "time_ms",
        "ref",
        "event",
        "price",
        "quantity",
        "open",
        "reason",
      ],
      rows: [
        [1_000, "a", "accepted", 9_990, 100, 100, 0],
        [2_000, "a", "fill", 9_990, 40, 60, 0],
        [3_000, "a", "amended", 9_995, 60, 60, 0],
        [4_000, "b", "rejected", 9_993, 15, 0, 8],
        [5_000, "a", "amend_rejected", 9_999, 60, 60, 108],
        [6_000, "a", "fill", 9_995, 60, 0, 0],
        [7_000, "c", "repriced", 0, 100, 100, 0],
        [8_000, "c", "cancelled", 0, 100, 0, 107],
        [9_000, "a", "cancel_rejected", 9_995, 0, 0, 14],
      ],
    },
  };
  const events = userEvents(user);

  it("reads the event tape as rows", () => {
    expect(events[1]).toEqual({
      time_ms: 2_000,
      ref: "a",
      event: "fill",
      price: 9_990,
      quantity: 40,
      open: 60,
      reason: 0,
    });
  });

  it("says why an order or an amend was refused", () => {
    expect(userEventText(events[3], CODES, 100)).toBe(
      "Rejected · TICK_SIZE (8): Price is not a multiple of the tick size.",
    );
    expect(userEventText(events[4], CODES, 100)).toBe(
      "Amend refused · AMEND_IN_CALL (108): An amend during a call auction.",
    );
    expect(userEventText(events[7], CODES, 100)).toMatch(
      /^Cancelled · CONTINUOUS_ONLY \(107\)/,
    );
    expect(userEventText(events[8], CODES, 100)).toMatch(
      /^Cancel refused · ORDER_CLOSED \(14\)/,
    );
    expect(userEventText(events[1], CODES, 100)).toBe(
      "Filled 40 at 99.90 · 60 open",
    );
    expect(userEventText(events[2], CODES, 100)).toBe("Amended to 60 at 99.95");
    expect(userEventText(events[6], CODES, 100)).toBe(
      "Pegged · no reference price: waiting",
    );
    expect(reasonText(104, CODES)).toBe(
      "PRICE_BAND (104): A limit price outside the static price band.",
    );
    expect(outcomeText("amend_rejected:108", CODES)).toBe(
      "Amend refused · AMEND_IN_CALL (108)",
    );
  });

  it("knows each order's state at a replay time", () => {
    expect(userStatusAt(events, "a", 500)).toBe("not sent");
    expect(userStatusAt(events, "a", 1_500)).toBe("open");
    expect(userStatusAt(events, "a", 2_500)).toBe("open");
    expect(userStatusAt(events, "a", 6_000)).toBe("filled");
    expect(userStatusAt(events, "a", 9_500)).toBe("filled");
    expect(userStatusAt(events, "b", 4_000)).toBe("rejected");
    expect(userStatusAt(events, "c", 7_500)).toBe("waiting");
    expect(userStatusAt(events, "c", 8_000)).toBe("cancelled");
  });
});

describe("participants net of fees", () => {
  it("subtracts each side's fee from its P&L", () => {
    const tape = [
      { ...trade(100, 10_000, 10), buyer_fee: 30, seller_fee: -5 },
      {
        ...trade(200, 10_010, 10),
        buyer: 1,
        seller: 0,
        buyer_fee: 4,
        seller_fee: 31,
      },
    ];
    const people = participantsAt(
      tape,
      [
        { agent: 0, name: "a", kind: "retail" },
        { agent: 1, name: "b", kind: "user" },
      ],
      1_000,
      10_000,
    );
    expect(people[0]).toMatchObject({ fees: 61, position: 0, pnl: 100 - 61 });
    expect(people[1]).toMatchObject({ fees: -1, position: 0, pnl: -100 + 1 });
  });
});

describe("the scripted user in the run form", () => {
  const base = {
    seed: 0,
    market: {
      reference_price: 10_000,
      tick_size: 5,
      lot_size: 10,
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

  it("starts with a resting buy on the tick and lot, inside the band", () => {
    const user = userTemplate(base);
    expect(user.orders).toEqual([
      {
        action: "submit",
        ref: "order-1",
        at_ms: 120_000,
        side: "buy",
        type: "limit",
        quantity: 1_000,
        price: 9_800,
        stop_price: 0,
        display: 0,
        peg_offset_ticks: 0,
      },
    ]);
  });

  it("amends and cancels the last order, later, and numbers new submits", () => {
    const orders = userTemplate(base).orders;
    const amend = userActionTemplate("amend", base, orders);
    expect(amend).toMatchObject({
      action: "amend",
      ref: "order-1",
      at_ms: 150_000,
    });
    const cancel = userActionTemplate("cancel", base, [...orders, amend]);
    expect(cancel).toEqual({
      action: "cancel",
      ref: "order-1",
      at_ms: 180_000,
    });
    expect(userActionTemplate("submit", base, orders).ref).toBe("order-2");
  });

  it("counts two events per instruction in the estimate, as the server does", () => {
    const user = userTemplate(base);
    const without = expectedEvents(base);
    expect(expectedEvents({ ...base, user })).toBe(without + 2);
  });
});
