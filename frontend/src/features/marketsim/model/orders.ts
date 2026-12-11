// Order-level views of a stored simulation (market model 2): the L3 queue at a
// snapshot, OHLCV bars from the tape, and the scripted user's orders and their
// events (docs/MARKET_SIMULATOR.md, "L3" and "The scripted user").
import { reasonText } from "./codes";
import { priceText, whole } from "./format";
import type { L3View, Trade, UserEvent, UserResult } from "./types";

const TYPE_LABELS: Record<string, string> = {
  market: "Market",
  limit: "Limit",
  ioc: "IOC",
  fok: "FOK",
  post_only: "Post-only",
  stop: "Stop",
  stop_limit: "Stop-limit",
  iceberg: "Iceberg",
  hidden: "Hidden",
  peg_primary: "Primary peg",
  peg_midpoint: "Midpoint peg",
};

export function orderTypeLabel(type: string): string {
  return TYPE_LABELS[type] ?? type;
}

export type L3Row = {
  id: number;
  /** 1-based place in the queue: the displayed tier, then the hidden. */
  position: number;
  owner: string;
  type: string;
  /** "hidden" when another participant's quantity is not shown. */
  quantity: string;
  hidden: boolean;
  mine: boolean;
  ref: string | null;
};

export type L3Level = {
  side: "buy" | "sell";
  price: number;
  /** 0 is the best level. */
  level: number;
  /** A level past those asked for, shown because the user has an order there. */
  beyond: boolean;
  rows: L3Row[];
};

/** The L3 view as levels, best first on each side, each in queue order. */
export function l3Levels(view: L3View): {
  bids: L3Level[];
  asks: L3Level[];
  mine: number;
} {
  const levels = new Map<string, L3Level>();
  for (const order of view.orders) {
    const key = `${order.side}:${order.price}`;
    let level = levels.get(key);
    if (!level) {
      level = {
        side: order.side,
        price: order.price,
        level: order.level,
        beyond: order.beyond,
        rows: [],
      };
      levels.set(key, level);
    }
    const shown =
      order.quantity === null
        ? "hidden"
        : order.hidden
          ? `${whole(order.quantity)} (hidden)`
          : whole(order.quantity);
    level.rows.push({
      id: order.order_id,
      position: order.position + 1,
      owner:
        order.mine && order.ref ? `${order.name} · ${order.ref}` : order.name,
      type: orderTypeLabel(order.type),
      quantity: shown,
      hidden: order.hidden,
      mine: order.mine,
      ref: order.ref,
    });
  }
  const all = [...levels.values()];
  for (const level of all) level.rows.sort((a, b) => a.position - b.position);
  return {
    bids: all.filter((l) => l.side === "buy").sort((a, b) => b.price - a.price),
    asks: all
      .filter((l) => l.side === "sell")
      .sort((a, b) => a.price - b.price),
    mine: view.orders.filter((o) => o.mine).length,
  };
}

export type Bar = {
  /** The bar's start, ms from the session start. */
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  trades: number;
};

/** Open, high, low, close and volume per `intervalMs` from the tape; no bar where
 * nothing traded. The tape is in time order. */
export function ohlcv(tape: Trade[], intervalMs: number): Bar[] {
  const width = Math.max(1, Math.floor(intervalMs));
  const bars: Bar[] = [];
  for (const trade of tape) {
    const time = Math.floor(trade.time_ms / width) * width;
    const bar = bars.at(-1);
    if (bar && bar.time === time) {
      bar.high = Math.max(bar.high, trade.price);
      bar.low = Math.min(bar.low, trade.price);
      bar.close = trade.price;
      bar.volume += trade.quantity;
      bar.trades += 1;
    } else {
      bars.push({
        time,
        open: trade.price,
        high: trade.price,
        low: trade.price,
        close: trade.price,
        volume: trade.quantity,
        trades: 1,
      });
    }
  }
  return bars;
}

const INTERVALS = [1_000, 5_000, 15_000, 30_000, 60_000, 300_000, 900_000];

/** The bar intervals that give between 4 and 720 bars over a session. */
export function barIntervals(sessionMs: number): number[] {
  const options = INTERVALS.filter(
    (ms) => sessionMs / ms <= 720 && sessionMs / ms >= 4,
  );
  return options.length ? options : [INTERVALS.at(-1)!];
}

/** The user's event tape as rows. */
export function userEvents(user: UserResult | null | undefined): UserEvent[] {
  if (!user) return [];
  const columns = user.events.columns;
  return user.events.rows.map(
    (row) =>
      Object.fromEntries(
        columns.map((column, i) => [column, row[i]]),
      ) as UserEvent,
  );
}

/** One event in words, with the reason for a refusal or a cancellation. */
export function userEventText(
  event: UserEvent,
  codes: Record<string, number>,
  scale: number,
): string {
  const price = priceText(event.price, scale);
  const why = event.reason ? ` · ${reasonText(event.reason, codes)}` : "";
  switch (event.event) {
    case "accepted":
      return `Accepted: ${whole(event.quantity)}${event.price ? ` at ${price}` : ""}`;
    case "rejected":
      return `Rejected${why}`;
    case "fill":
      return `Filled ${whole(event.quantity)} at ${price} · ${whole(event.open)} open`;
    case "amended":
      return `Amended to ${whole(event.open)} at ${price}`;
    case "amend_rejected":
      return `Amend refused${why}`;
    case "cancel_rejected":
      return `Cancel refused${why}`;
    case "cancelled":
      return `Cancelled${why}`;
    case "repriced":
      return event.price
        ? `Pegged · priced at ${price}`
        : "Pegged · no reference price: waiting";
    case "triggered":
      return "Stop triggered";
    case "moved_to_call":
      return `Moved to the call auction: ${whole(event.quantity)}`;
    default:
      return event.event;
  }
}

/** An order's state at a replay time, from its events up to then. */
export function userStatusAt(
  events: UserEvent[],
  ref: string,
  time: number,
): string {
  let state = "not sent";
  for (const event of events) {
    if (event.time_ms > time) break;
    if (event.ref !== ref) continue;
    switch (event.event) {
      case "accepted":
      case "amended":
      case "triggered":
        state = "open";
        break;
      case "fill":
        state = event.open === 0 ? "filled" : "open";
        break;
      case "repriced":
        state = event.price ? "open" : "waiting";
        break;
      case "moved_to_call":
        state = "in call";
        break;
      case "rejected":
      case "cancelled":
        state = event.event;
        break;
      default:
        break; // a refused amend or cancel changes nothing
    }
  }
  return state;
}
