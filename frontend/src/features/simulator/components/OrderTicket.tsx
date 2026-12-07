import { HelpTip } from "@/design-system";
import { dollars, price } from "@/features/simulator/model/format";
import { GLOSSARY } from "@/features/simulator/model/glossary";
import { orderEstimate } from "@/features/simulator/model/orders";
import type { SimRun, Ticket } from "@/features/simulator/model/types";
import { ArrowDownLeft, ArrowUpRight } from "lucide-react";
import { useId } from "react";
export default function OrderTicket({
  run,
  symbol,
  ticket,
  setTicket,
  onPreview,
  disabled,
}: {
  run: SimRun;
  symbol: string;
  ticket: Ticket;
  setTicket: (t: Ticket) => void;
  onPreview: () => void;
  disabled: boolean;
}) {
  const ids = useId();
  const quote = run.quotes.find((q) => q.symbol === symbol),
    position = run.positions.find((p) => p.symbol === symbol);
  const quantity = Number(ticket.quantity),
    limit = Number(ticket.limit),
    stop = Number(ticket.stop);
  const needsLimit = ticket.kind === "limit" || ticket.kind === "stop_limit",
    needsStop = ticket.kind === "stop" || ticket.kind === "stop_limit",
    needsTrail = ticket.kind === "trailing_stop";
  const calculation = orderEstimate(run, symbol, ticket);
  const estimate = calculation.price,
    cost = calculation.total;
  // Exits can only be attached to an entry: there is nothing for them to
  // protect on an order that is closing a position.
  const canBracket = ticket.side === "buy" && ticket.kind !== "trailing_stop";
  const held = position?.quantity ?? 0;
  const after = held + (ticket.side === "buy" ? quantity : -quantity);
  const margin = run.account === "margin";
  // What a purchase can draw on. Buying back borrowed stock returns something
  // already owed, so it is not checked against it at all.
  const capacity = margin ? run.buying_power : run.available;
  const covering = margin && ticket.side === "buy" && quantity <= -held;
  // On a margin account a sale beyond what is held borrows the difference.
  const borrowing =
    margin && ticket.side === "sell" && quantity > Math.max(0, held);
  const bracket = canBracket && ticket.bracket;
  const trail = Number(ticket.trail),
    target = Number(ticket.takeProfit),
    loss = Number(ticket.stopLoss),
    lossTrail = Number(ticket.stopTrail);
  // The price the exits are measured against is the one this entry would pay.
  const reference = needsLimit ? limit : needsStop ? stop : estimate;
  const problem = !quote
    ? "No quote available."
    : !Number.isInteger(quantity) || quantity <= 0
      ? "Enter a positive whole number of shares."
      : needsLimit && (!Number.isFinite(limit) || limit <= 0)
        ? "Enter a positive limit price."
        : needsStop && (!Number.isFinite(stop) || stop <= 0)
          ? "Enter a positive stop price."
          : needsTrail && (!(trail > 0) || trail > 50)
            ? "Enter a trail between 0 and 50 percent."
            : needsTrail && ticket.side === "buy"
              ? "A trailing stop is an exit. Sell to use one."
              : bracket &&
                  !ticket.takeProfit &&
                  !ticket.stopLoss &&
                  !ticket.stopTrail
                ? "Set a target, a stop, or both."
                : bracket && ticket.takeProfit && !(target > reference)
                  ? "A take-profit has to sit above the entry it protects."
                  : bracket && ticket.stopLoss && !(loss < reference)
                    ? "A stop-loss has to sit below the entry it protects."
                    : bracket && ticket.stopLoss && ticket.stopTrail
                      ? "Choose a fixed stop or a trailing one, not both."
                      : bracket &&
                          ticket.stopTrail &&
                          !(lossTrail > 0 && lossTrail <= 50)
                        ? "Enter a trail between 0 and 50 percent."
                        : ticket.side === "buy" &&
                            cost > Number(capacity) &&
                            !covering
                          ? margin
                            ? "Insufficient buying power, including working orders and fees."
                            : "Insufficient available cash, including working orders and fees."
                          : ticket.side === "sell" &&
                              quantity > (position?.available ?? 0) &&
                              !margin
                            ? "Insufficient available shares. This account is long-only."
                            : "";
  const risk =
    bracket && loss > 0 && reference > 0 ? (reference - loss) * quantity : null;
  const reward =
    bracket && target > 0 && reference > 0
      ? (target - reference) * quantity
      : null;
  const change = (key: keyof Ticket, value: string) =>
    setTicket({ ...ticket, [key]: value });
  // The help beside the order-type picker explains the type that is chosen,
  // not order types in general.
  const kindHelp = {
    market: GLOSSARY.marketOrder,
    limit: GLOSSARY.limitOrder,
    stop: GLOSSARY.stopOrder,
    // A stop-limit becomes a limit order, not a market one, so it needs its
    // own entry: the stop text would tell a learner it is certain to fill.
    stop_limit: GLOSSARY.stopLimitOrder,
    trailing_stop: GLOSSARY.trailingStop,
  }[ticket.kind];
  /**
   * What a size preset means depends on the side and the account.
   *
   * A sale is a fraction of the position it closes. A purchase is a fraction
   * of what the account can commit, less the commission, which is owed
   * whether or not the shares are. Selling short is a purchase of exposure in
   * the other direction and sizes the same way — but only on a margin
   * account, because a cash account cannot sell what it does not hold, and a
   * preset that filled a quantity the ticket then rejects would be worse than
   * no preset at all.
   *
   * Rounded down throughout: overshooting into a rejection is the one outcome
   * a size control must not produce.
   */
  const sellingHeld = ticket.side === "sell" && (position?.available ?? 0) > 0;
  const sizingAgainstCapital =
    !sellingHeld && (ticket.side === "buy" || margin);
  const sizeTo = (fraction: number) => {
    if (sellingHeld) return Math.floor((position?.available ?? 0) * fraction);
    if (!sizingAgainstCapital) return 0;
    const reference = needsLimit ? limit : estimate;
    if (!(reference > 0)) return 0;
    const spendable =
      Number(capacity) * fraction - Number(run.config.commission ?? 0);
    if (!(spendable > 0)) return 0;
    return Math.floor(spendable / reference);
  };
  const sizeBasis = sellingHeld
    ? "of the position"
    : margin
      ? "of buying power"
      : "of available cash";
  return (
    <section className="sim-ticket" aria-label="Order ticket">
      <div className="sim-ticket-heading">
        <strong>{symbol}</strong>
        <span>Order ticket</span>
      </div>
      <div className="sim-side-tabs">
        <button
          className={ticket.side === "buy" ? "active buy" : ""}
          aria-pressed={ticket.side === "buy"}
          onClick={() => change("side", "buy")}
        >
          <ArrowUpRight size={15} /> Buy
        </button>
        <button
          className={ticket.side === "sell" ? "active sell" : ""}
          aria-pressed={ticket.side === "sell"}
          onClick={() => change("side", "sell")}
        >
          <ArrowDownLeft size={15} /> Sell
        </button>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!problem && !disabled) onPreview();
        }}
      >
        {/* The help button is a labelable element, so it cannot sit inside the
            `label` that names the control: it would become the thing the label
            names and the control would be left without one. The label wraps
            only its own text, and the control is tied to it by id. */}
        <div className="sim-field">
          <span className="sim-field-label">
            <label htmlFor={`${ids}-kind`}>Order type</label>
            <HelpTip {...kindHelp} />
          </span>
          <select
            id={`${ids}-kind`}
            value={ticket.kind}
            onChange={(e) => change("kind", e.target.value)}
          >
            <option value="market">Market</option>
            <option value="limit">Limit</option>
            <option value="stop">Stop</option>
            <option value="stop_limit">Stop-limit</option>
            <option value="trailing_stop">Trailing stop</option>
          </select>
        </div>
        <div className="sim-field-pair">
          <label className="sim-field">
            Shares
            <input
              type="number"
              min="1"
              max="1000000"
              step="1"
              value={ticket.quantity}
              onChange={(e) => change("quantity", e.target.value)}
              aria-describedby="sim-ticket-problem"
              required
            />
          </label>
          <div className="sim-field">
            <span className="sim-field-label">
              <label htmlFor={`${ids}-tif`}>Duration</label>
              <HelpTip {...GLOSSARY.timeInForce} />
            </span>
            <select
              id={`${ids}-tif`}
              value={ticket.tif}
              onChange={(e) => change("tif", e.target.value)}
            >
              <option>GTC</option>
              <option>DAY</option>
            </select>
          </div>
        </div>
        <div
          className="sim-size-presets"
          role="group"
          aria-label="Size the order"
        >
          {([0.25, 0.5, 1] as const).map((fraction) => {
            const shares = sizeTo(fraction);
            const label = `${Math.round(fraction * 100)}%`;
            return (
              <button
                key={label}
                type="button"
                disabled={disabled || shares < 1}
                aria-label={
                  sellingHeld
                    ? `Sell ${label} of the position — ${shares} shares`
                    : ticket.side === "sell"
                      ? `Sell short with ${label} of buying power — ${shares} shares`
                      : `Buy with ${label} ${sizeBasis} — ${shares} shares`
                }
                onClick={() => change("quantity", String(shares))}
              >
                {label}
              </button>
            );
          })}
          <span className="sim-small">
            {sellingHeld
              ? "of the position"
              : ticket.side === "sell"
                ? margin
                  ? "of buying power, sold short"
                  : "— this account is long-only"
                : sizeBasis}
          </span>
        </div>
        {needsLimit ? (
          <label className="sim-field">
            Limit price
            <input
              type="number"
              step="0.01"
              min="0.01"
              value={ticket.limit}
              onChange={(e) => change("limit", e.target.value)}
              aria-describedby="sim-ticket-problem"
              required
            />
          </label>
        ) : null}
        {needsStop ? (
          <label className="sim-field">
            Stop price
            <input
              type="number"
              step="0.01"
              min="0.01"
              value={ticket.stop}
              onChange={(e) => change("stop", e.target.value)}
              aria-describedby="sim-ticket-problem"
              required
            />
          </label>
        ) : null}
        {needsTrail ? (
          <label className="sim-field">
            Trail (% below the high)
            <input
              type="number"
              step="0.25"
              min="0.25"
              max="50"
              value={ticket.trail}
              onChange={(e) => change("trail", e.target.value)}
              aria-describedby="sim-ticket-problem"
              required
            />
          </label>
        ) : null}
        {canBracket ? (
          <fieldset className="sim-bracket">
            <div className="sim-field-label">
              <label className="sim-check">
                <input
                  type="checkbox"
                  checked={ticket.bracket}
                  onChange={(e) =>
                    setTicket({ ...ticket, bracket: e.target.checked })
                  }
                />
                Attach exits to this entry
              </label>
              <HelpTip {...GLOSSARY.bracket} />
            </div>
            {bracket ? (
              <>
                <div className="sim-field-pair">
                  <label className="sim-field">
                    Take profit
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={ticket.takeProfit}
                      onChange={(e) => change("takeProfit", e.target.value)}
                      aria-describedby="sim-ticket-problem"
                    />
                  </label>
                  <label className="sim-field">
                    Stop loss
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={ticket.stopLoss}
                      onChange={(e) => change("stopLoss", e.target.value)}
                      aria-describedby="sim-ticket-problem"
                      disabled={!!ticket.stopTrail}
                    />
                  </label>
                </div>
                <label className="sim-field">
                  Or trail the stop (%)
                  <input
                    type="number"
                    step="0.25"
                    min="0.25"
                    max="50"
                    value={ticket.stopTrail}
                    onChange={(e) => change("stopTrail", e.target.value)}
                    aria-describedby="sim-ticket-problem"
                    disabled={!!ticket.stopLoss}
                  />
                </label>
                {risk !== null || reward !== null ? (
                  <p className="sim-small">
                    {risk !== null ? `Risking ${dollars(risk)}` : "No stop set"}
                    {reward !== null
                      ? ` to make ${dollars(reward)}`
                      : ", no target set"}
                    {risk !== null && reward !== null && risk > 0
                      ? ` · ${(reward / risk).toFixed(2)}:1`
                      : ""}
                    . Both exits are placed with the entry and wait, held, until
                    it fills; whichever triggers first cancels the other.
                  </p>
                ) : null}
              </>
            ) : null}
          </fieldset>
        ) : null}
        <div className="sim-order-estimates">
          <div>
            <span>Reserved cash</span>
            <strong>{dollars(run.reserved)}</strong>
          </div>
          <div>
            <span>Last price</span>
            <strong>{quote ? price(quote.close) : "Unavailable"}</strong>
          </div>
          <div>
            <span>
              Estimated value
              <HelpTip {...GLOSSARY.notional} />
            </span>
            <strong>
              {Number.isFinite(quantity * estimate)
                ? dollars(quantity * estimate)
                : "—"}
            </strong>
          </div>
          <div>
            <span>Commission / order</span>
            <strong>{dollars(run.config.commission)}</strong>
          </div>
          <div>
            <span>
              {ticket.side === "buy"
                ? margin
                  ? "Buying power"
                  : "Available cash"
                : "Available shares"}
              {ticket.side === "buy" && margin ? (
                <HelpTip {...GLOSSARY.buyingPower} />
              ) : null}
            </span>
            <strong>
              {ticket.side === "buy"
                ? dollars(capacity)
                : (position?.available ?? 0)}
            </strong>
          </div>
          <div>
            <span>Position after full fill</span>
            <strong>
              {Number.isFinite(after) ? after : 0} shares
              {after < 0 ? " short" : ""}
            </strong>
          </div>
        </div>
        {/* A mission that asks for a written reason should not hide the box. */}
        <details className="sim-journal-fields" open={!!run.config.mission}>
          <summary>Trade thesis & lesson</summary>
          <label className="sim-field">
            Trade thesis
            <textarea
              rows={3}
              maxLength={2000}
              value={ticket.note}
              onChange={(e) => change("note", e.target.value)}
              placeholder="Why this trade? What would change your view?"
            />
          </label>
          <label className="sim-field">
            Linked lesson
            <select
              value={ticket.lesson}
              onChange={(e) => change("lesson", e.target.value)}
            >
              <option value="">No lesson</option>
              <option value="0.4">0.4 · Quotes and orders</option>
              <option value="0.5">0.5 · Returns and costs</option>
              <option value="0.7">0.7 · Risk and sizing</option>
              <option value="0.8">0.8 · Trading plan</option>
            </select>
          </label>
        </details>
        {problem ? (
          <p className="sim-validation" role="status" id="sim-ticket-problem">
            {problem}
          </p>
        ) : null}
        <button
          className={`sim-submit ${ticket.side}`}
          disabled={!!problem || disabled}
        >
          Preview {ticket.side} order
        </button>
        {borrowing ? (
          <p className="sim-small" role="note">
            This sale borrows {quantity - Math.max(0, held)} shares. Half its
            value is held as initial margin, the borrow accrues a fee each
            session it stays open, and the account is bought in if equity falls
            under 30% of what it is carrying. Dividends are not modelled in this
            simulator, in either direction.
          </p>
        ) : null}
        <p className="sim-small">
          Orders become eligible on the next replay bar. Estimated prices and
          stop triggers are not guaranteed fills.
        </p>
      </form>
    </section>
  );
}
