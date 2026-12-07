/**
 * What the terminal's figures mean, stated as this engine computes them.
 *
 * Every entry describes the arithmetic in `backend/engine/src/engine.cpp` and
 * `backend/quanta/domain/simulator_margin.py`, not a textbook. A learner who
 * reads one of these and then checks the numbers on screen should find they
 * agree; if they ever stop agreeing, the text here is the thing that is wrong.
 *
 * The rules referenced:
 *   exposure()         equity = cash + Σ(mark × quantity)
 *                      gross  = Σ|mark × quantity|
 *   buying_power()     margin: max(0, 2 × equity − gross); cash: the balance
 *   called()           gross > 0 and equity < maintenance × gross
 *   execution_price()  market and trailing: bar.open; stop: max/min(open,
 *                      stop) on the bar it triggers; stop-limit: no fill on
 *                      the trigger bar, then limit rules; limit: open when
 *                      the open is already through it, else the limit, and
 *                      never on a touch alone
 *   friction           (slippage_bps + spread_bps / 2) / 10000, against the
 *                      fill in both directions
 *   participation      a fill takes at most bar.volume × participation
 *   DAY                expires at the session boundary
 *   realized           flow × closing − allocated basis − commission
 *   position.cost      signed, so value − cost is unrealized either way;
 *                      opening carries the commission only when no closing
 *                      leg already did
 *   INITIAL_MARGIN 0.5 · MAINTENANCE_MARGIN 0.3 · BORROW_RATE 0.05 / 252
 */

export type Term = { label: string; text: string };

export const GLOSSARY = {
  equity: {
    label: "What equity means",
    text:
      "Your cash plus the current value of every position you hold. A short " +
      "position has a negative value here, so it subtracts. This is the " +
      "number the account is measured by, and the one a margin call is " +
      "tested against.",
  },
  cash: {
    label: "What cash means",
    text:
      "The settled balance. On a margin account it includes the proceeds of " +
      "anything you sold short, which you still owe, so it can look larger " +
      "than the account is worth. Buying power is the figure that constrains " +
      "what you can buy.",
  },
  buyingPower: {
    label: "What buying power means",
    text:
      "On a margin account, twice your equity less what you already carry, " +
      "which is what a 50% initial requirement comes to. Capital reserved by " +
      "working orders is taken off as well. On a cash account it is simply " +
      "your cash.",
  },
  gross: {
    label: "What gross exposure means",
    text:
      "Every position added together at the absolute value of what it is " +
      "worth, longs and shorts alike, with no netting. Two offsetting " +
      "positions still consume margin, which is why this is the number the " +
      "maintenance requirement is applied to.",
  },
  realized: {
    label: "What realized P&L means",
    text:
      "What you took in on the shares you closed, less the cost allocated " +
      "to them and less the commission. It does not move when a price " +
      "moves; only a fill changes it.",
  },
  unrealized: {
    label: "What unrealized P&L means",
    text:
      "Current value less what the position cost, for everything still open. " +
      "It is a mark, not money: it changes on every bar and becomes realized " +
      "only when you close.",
  },
  averageCost: {
    label: "What average cost means",
    text:
      "What the shares you still hold cost you, commission included, " +
      "divided by how many there are. Adding to a position moves it. " +
      "Reducing one does not: closing takes away its share of the cost in " +
      "the same proportion, which leaves the average where it was.",
  },
  maintenance: {
    label: "What a margin call means",
    text:
      "If your equity falls below 30% of your gross exposure while a short " +
      "is open, the account is bought in: the engine closes positions at the " +
      "market rather than asking. Only shorts can trigger it.",
  },
  borrow: {
    label: "What the borrow fee means",
    text:
      "Shares sold short are borrowed, and the loan costs 5% a year on their " +
      "current value, charged once each session. One flat rate stands in for " +
      "a real borrow market, which quotes a different rate per name every day.",
  },
  marketOrder: {
    label: "What a market order does",
    text:
      "Trades at the open of the next bar, whatever that turns out to be, " +
      "plus the modelled friction. It will fill; the price is what you give " +
      "up. The preview estimates from the last close, so the fill differs " +
      "whenever the bar opens somewhere else.",
  },
  limitOrder: {
    label: "What a limit order does",
    text:
      "Sets the worst price you will accept, and never fills worse than it. " +
      "The bar has to trade through your limit, not merely touch it — this " +
      "model will not assume you were first in the queue. It controls your " +
      "price, not whether you trade at all.",
  },
  stopOrder: {
    label: "What a stop order does",
    text:
      "Sits inactive until a bar reaches your stop, then trades on that same " +
      "bar at the stop — or at the open, if the market gapped past it. That " +
      "gap is the reason a stop caps a loss without guaranteeing a price.",
  },
  stopLimitOrder: {
    label: "What a stop-limit order does",
    text:
      "The stop wakes the order; the limit then governs the price. It " +
      "becomes a limit order rather than a market one, so it can sit " +
      "unfilled, and the earliest it can trade is the bar after it " +
      "triggered. You keep control of the price and give up the certainty.",
  },
  trailingStop: {
    label: "What a trailing stop does",
    text:
      "A stop held the percentage you choose below the highest price the " +
      "position has seen. It ratchets up and never back down. This account " +
      "trails stops on exits only, so it is a sell.",
  },
  bracket: {
    label: "What a bracket does",
    text:
      "Attaches a take-profit and a stop-loss to the entry. Both are held " +
      "until the entry fills, then work together: whichever trades first " +
      "cancels the other.",
  },
  timeInForce: {
    label: "What time in force means",
    text:
      "How long an unfilled order survives. GTC rests until it trades or you " +
      "cancel it. DAY expires at the boundary of the session it was placed " +
      "in, whether or not it ever came close to filling.",
  },
  notional: {
    label: "What notional means",
    text: "Shares times price — the face value of the trade, before commission.",
  },
  slippage: {
    label: "What slippage means",
    text:
      "The difference between the price you expected and the price you got. " +
      "This run models it as a fixed friction — the slippage setting plus " +
      "half the spread — charged against you on every market fill, on top " +
      "of wherever the next bar happens to open.",
  },
  participation: {
    label: "Why an order fills in pieces",
    text:
      "A fill cannot take more of a bar than the participation setting " +
      "allows of its volume. A large order in a quiet bar therefore fills " +
      "partly and keeps working, which is what a real order of that size " +
      "would do.",
  },
} as const satisfies Record<string, Term>;

export type GlossaryKey = keyof typeof GLOSSARY;
