// Reason codes. Below 100 they are the order book's (docs/ORDER_BOOK.md,
// "Reason codes"), which /defaults does not list; from 101 they are the
// simulator's, whose names /defaults publishes (docs/MARKET_SIMULATOR.md).
import type { Refusal } from "./types";

export const BOOK_CODES: Record<number, string> = {
  1: "INVALID_EVENT",
  2: "INVALID_SIDE",
  3: "INVALID_TYPE",
  4: "INVALID_PARTICIPANT",
  5: "INVALID_QUANTITY",
  6: "LOT_SIZE",
  7: "INVALID_PRICE",
  8: "TICK_SIZE",
  9: "INVALID_STOP_PRICE",
  10: "STOP_TICK_SIZE",
  11: "INVALID_DISPLAY",
  12: "POST_ONLY_WOULD_CROSS",
  13: "UNKNOWN_ORDER",
  14: "ORDER_CLOSED",
  15: "NOT_AMENDABLE",
  16: "INVALID_PEG_OFFSET",
  32: "CANCEL_REQUESTED",
  33: "UNFILLED_IOC",
  34: "UNFILLED_MARKET",
  35: "FOK_UNFILLABLE",
  36: "FILL_LIMIT",
  37: "SELF_TRADE",
};

/** What each code means, in a sentence. */
export const MEANINGS: Record<string, string> = {
  INVALID_EVENT: "Unknown event kind.",
  INVALID_SIDE: "Side is not buy or sell.",
  INVALID_TYPE: "Unknown order type.",
  INVALID_PARTICIPANT: "Participant is negative.",
  INVALID_QUANTITY: "Quantity out of range.",
  LOT_SIZE: "Quantity is not a multiple of the lot size.",
  INVALID_PRICE: "Price out of range.",
  TICK_SIZE: "Price is not a multiple of the tick size.",
  INVALID_STOP_PRICE: "Stop price out of range.",
  STOP_TICK_SIZE: "Stop price is not a multiple of the tick size.",
  INVALID_DISPLAY: "Iceberg display is not valid.",
  POST_ONLY_WOULD_CROSS: "A post-only order would have traded.",
  UNKNOWN_ORDER: "The order named was never an order.",
  ORDER_CLOSED: "The order was already filled, cancelled or rejected.",
  NOT_AMENDABLE: "A waiting stop or a pegged order cannot be amended.",
  INVALID_PEG_OFFSET:
    "A peg offset on an order that is not a primary peg, or out of range.",
  CANCEL_REQUESTED: "Cancelled by its owner.",
  UNFILLED_IOC: "Immediate-or-cancel remainder.",
  UNFILLED_MARKET: "Market-order remainder: the other side ran out.",
  FOK_UNFILLABLE: "Fill-or-kill could not fill completely.",
  FILL_LIMIT: "The event reached the engine's fill cap.",
  SELF_TRADE:
    "Self-trade prevention: the order would have traded with its own participant's order.",
  SESSION_CLOSED: "The market was closed, or the order was open at the close.",
  HALTED: "A new order during a trading halt.",
  NOT_IN_CALL:
    "Only market and resting limit orders join a call auction: no IOC, FOK, stop or peg.",
  PRICE_BAND: "A limit price outside the static price band.",
  VOLATILITY_INTERRUPTION:
    "An order a call cannot take (IOC, FOK, stop, peg), or an amend, that would have traded outside the dynamic band.",
  AUCTION_UNFILLED: "A market order's remainder after an uncross.",
  CONTINUOUS_ONLY:
    "A stop or pegged order, cancelled when continuous trading stopped.",
  AMEND_IN_CALL: "An amend during a call auction.",
  EVENT_LIMIT: "The simulation's event budget is spent.",
  AGENT_LIMIT: "More agents than the limit.",
  SESSION_LIMIT: "A session longer than the limit.",
  SNAPSHOT_LIMIT: "More L2 snapshots than the limit.",
  OPEN_ORDER_LIMIT: "The agent was at its open-order limit.",
};

export type CodeInfo = {
  code: number;
  name: string;
  source: "book" | "simulator" | "unknown";
  meaning: string;
};

export function describeCode(
  code: number,
  simulatorCodes: Record<string, number>,
): CodeInfo {
  const simulator = Object.entries(simulatorCodes).find(
    ([, value]) => value === code,
  )?.[0];
  if (simulator)
    return {
      code,
      name: simulator,
      source: "simulator",
      meaning: MEANINGS[simulator] ?? "",
    };
  const book = BOOK_CODES[code];
  if (book)
    return { code, name: book, source: "book", meaning: MEANINGS[book] ?? "" };
  return { code, name: "UNKNOWN", source: "unknown", meaning: "" };
}

const VERBS: Record<string, string> = {
  cancelled: "Cancelled",
  rejected: "Rejected",
  refused: "Refused",
  amend_rejected: "Amend refused",
};

/** A participant's outcome key, "cancelled:101", as "Cancelled · SESSION_CLOSED (101)". */
export function outcomeText(
  key: string,
  simulatorCodes: Record<string, number>,
): string {
  const match = key.match(
    /^(cancelled|rejected|refused|amend_rejected):(\d+)$/,
  );
  if (!match) return key;
  const info = describeCode(Number(match[2]), simulatorCodes);
  return `${VERBS[match[1]]} · ${info.name} (${info.code})`;
}

/** A rejection or cancellation reason, as "TICK_SIZE (8): Price is not a multiple…". */
export function reasonText(
  code: number,
  simulatorCodes: Record<string, number>,
): string {
  const info = describeCode(code, simulatorCodes);
  return info.meaning
    ? `${info.name} (${info.code}): ${info.meaning}`
    : `${info.name} (${info.code})`;
}

/** A simulation refused before it ran, with its code. */
export function refusalText(refusal: Refusal): string {
  return `Refused — ${refusal.reason} (${refusal.code}): ${refusal.message}`;
}
