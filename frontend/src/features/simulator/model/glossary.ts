/**
 * What the terminal's figures mean, stated as this engine computes them.
 *
 * Every entry describes the arithmetic in `backend/engine/src/engine.cpp` and
 * `backend/quanta/domain/simulator_margin.py`, not a textbook. A learner who
 * reads one of these and then checks the numbers on screen should find they
 * agree; if they ever stop agreeing, the text here is the thing that is wrong.
 *
 * The rules referenced:
 *   exposure()      engine.cpp — equity = cash + Σ(mark × quantity)
 *                                gross  = Σ|mark × quantity|
 *   buying_power()  engine.cpp — margin: max(0, 2 × equity − gross)
 *                                cash:   the cash balance itself
 *   called()        engine.cpp — gross > 0 and equity < maintenance × gross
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
      "The result of positions you have closed, after commission. It does " +
      "not move when a price moves; only a fill changes it.",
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
      "What the shares you still hold cost you, including commission, " +
      "divided by how many there are. Adding to a position moves it; " +
      "reducing one does not.",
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
      "Trades at the next bar's price, whatever it is. It will fill; the " +
      "price is what you give up. The preview's estimate uses the last " +
      "price, so the fill can differ.",
  },
  limitOrder: {
    label: "What a limit order does",
    text:
      "Sets the worst price you will accept. It fills only if the market " +
      "reaches it, so it controls your price and not whether you trade.",
  },
  stopOrder: {
    label: "What a stop order does",
    text:
      "Sits inactive until the price trades through your stop, then becomes " +
      "a market order. It is how a loss is capped, and it does not guarantee " +
      "the price you set.",
  },
  trailingStop: {
    label: "What a trailing stop does",
    text:
      "A stop that follows the best price reached by the percentage you " +
      "choose, and never moves back. It locks in a gain without naming a " +
      "level in advance.",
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
      "cancel it; DAY expires at the close of the session it was placed in.",
  },
  notional: {
    label: "What notional means",
    text: "Shares times price — the face value of the trade, before commission.",
  },
  slippage: {
    label: "What slippage means",
    text:
      "The difference between the price you expected and the price you got. " +
      "The engine fills on the following bar, so a market order in a moving " +
      "market will show some.",
  },
} as const satisfies Record<string, Term>;

export type GlossaryKey = keyof typeof GLOSSARY;
