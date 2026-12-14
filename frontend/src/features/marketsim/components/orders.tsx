// The order-level panels of the workspace (market model 2): the L3 queue at the
// replay cursor, the scripted user's orders and their event tape, and the
// candles with their interval.
import { marketApi } from "@/features/marketsim/api/client";
import { CandleChart } from "@/features/marketsim/components/charts";
import {
  OVERLAY_LABELS,
  overlayLines,
  type Overlay,
} from "@/features/marketsim/model/indicators";
import { reasonText } from "@/features/marketsim/model/codes";
import { priceText, simTime, whole } from "@/features/marketsim/model/format";
import {
  barIntervals,
  l3Levels,
  ohlcv,
  orderTypeLabel,
  userEventText,
  userStatusAt,
  type L3Level,
} from "@/features/marketsim/model/orders";
import type {
  L3View,
  Trade,
  UserEvent,
  UserResult,
} from "@/features/marketsim/model/types";
import { useEffect, useMemo, useRef, useState } from "react";

const LEVEL_CHOICES = [3, 5, 10];
/** While the replay plays, ask for the book only once the cursor rests this long. */
const SETTLE_MS = 250;
const USER_TAPE_ROWS = 200;

/** Candles and volume from the tape, with the bar interval to choose. */
export function Candles({
  tape,
  scale,
  cursor,
  endMs,
  digits,
}: {
  tape: Trade[];
  scale: number;
  cursor: number;
  endMs: number;
  digits: number;
}) {
  const options = barIntervals(endMs);
  const [interval, setBarInterval] = useState(
    () => options.find((ms) => endMs / ms <= 120) ?? options.at(-1)!,
  );
  const bars = useMemo(() => ohlcv(tape, interval), [tape, interval]);
  const [chosen, setChosen] = useState<Overlay[]>([]);
  const [period, setPeriod] = useState(20);
  const lines = useMemo(
    () => overlayLines(chosen, bars, tape, interval, period),
    [chosen, bars, tape, interval, period],
  );
  const toggle = (overlay: Overlay, on: boolean) =>
    setChosen((now) =>
      on ? [...now, overlay] : now.filter((item) => item !== overlay),
    );
  return (
    <>
      <div className="ms-heading">
        <h2>Candles and volume · from the tape</h2>
        <label className="dl-muted">
          Bar{" "}
          <select
            aria-label="Bar interval"
            value={interval}
            onChange={(e) => setBarInterval(Number(e.target.value))}
          >
            {options.map((ms) => (
              <option key={ms} value={ms}>
                {ms < 60_000 ? `${ms / 1000} s` : `${ms / 60_000} min`}
              </option>
            ))}
          </select>
        </label>
      </div>
      <fieldset className="ms-overlays">
        <legend className="dl-muted">Overlays</legend>
        {(Object.keys(OVERLAY_LABELS) as Overlay[]).map((overlay) => (
          <label key={overlay}>
            <input
              type="checkbox"
              checked={chosen.includes(overlay)}
              onChange={(e) => toggle(overlay, e.target.checked)}
            />{" "}
            {OVERLAY_LABELS[overlay]}
          </label>
        ))}
        <label>
          Period{" "}
          <input
            type="number"
            min={2}
            max={200}
            value={period}
            aria-label="Overlay period in bars"
            onChange={(e) =>
              setPeriod(
                Math.min(
                  200,
                  Math.max(2, Math.round(Number(e.target.value) || 2)),
                ),
              )
            }
          />{" "}
          bars
        </label>
      </fieldset>
      {bars.length ? (
        <CandleChart
          bars={bars}
          scale={scale}
          cursor={cursor}
          intervalMs={interval}
          digits={digits}
          overlays={lines}
        />
      ) : (
        <p className="dl-muted">No trade in this session.</p>
      )}
      <p className="dl-muted" style={{ marginBottom: 0 }}>
        Open, high, low and close of the trades in each bar, auction prints
        included; no bar where nothing traded. Bars after the cursor are grey.
        Overlays use each bar's close and earlier bars only (the session VWAP
        uses every trade up to the bar's end); a moving average starts once its
        period of bars has traded.
      </p>
    </>
  );
}

/**
 * The resting orders of the top levels at the replay cursor, in queue order.
 * The server rebuilds them from the stored book log; another participant's
 * hidden quantity is shown only as "hidden".
 */
export function L3Panel({
  simulationId,
  index,
  playing,
  available,
  scale,
}: {
  simulationId: string;
  index: number;
  playing: boolean;
  available: boolean;
  scale: number;
}) {
  const [levels, setLevels] = useState(5);
  const [view, setView] = useState<L3View | null>(null);
  const [error, setError] = useState("");
  const cache = useRef(new Map<string, L3View>());
  useEffect(() => {
    if (!available) return;
    const key = `${index}:${levels}`;
    const known = cache.current.get(key);
    if (known) {
      setView(known);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(
      () => {
        marketApi
          .l3(simulationId, index, levels)
          .then((loaded) => {
            cache.current.set(key, loaded);
            if (!cancelled) {
              setView(loaded);
              setError("");
            }
          })
          .catch((e: Error) => {
            if (!cancelled) setError(e.message);
          });
      },
      playing ? SETTLE_MS : 0,
    );
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [simulationId, index, levels, playing, available]);

  if (!available)
    return (
      <p className="dl-muted">
        L3 is not available: this simulation was stored before market model 2,
        without the book&apos;s event log. Rerun it to see the queues.
      </p>
    );
  const shaped = view?.available && !view.note ? l3Levels(view) : null;
  const stale = view && view.index !== index;
  return (
    <>
      <div className="ms-heading">
        <span className="dl-muted">
          {view?.time_ms !== undefined
            ? `T+${simTime(view.time_ms, true)} · ${whole(view.book_events)} book events`
            : "Loading…"}
          {stale ? " · updating" : ""}
        </span>
        <label className="dl-muted">
          Levels{" "}
          <select
            aria-label="L3 levels per side"
            value={levels}
            onChange={(e) => setLevels(Number(e.target.value))}
          >
            {LEVEL_CHOICES.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error ? (
        <div className="dl-error" role="alert">
          {error}
        </div>
      ) : null}
      {view?.note ? <p className="dl-muted">{view.note}</p> : null}
      {shaped ? (
        <>
          <div className="ms-l3-scroll">
            <table className="ms-l3">
              <thead>
                <tr>
                  <th>Queue</th>
                  <th>Order</th>
                  <th>Owner</th>
                  <th>Type</th>
                  <th>Qty</th>
                </tr>
              </thead>
              <tbody>
                {[...shaped.asks].reverse().map((level) => (
                  <LevelRows
                    key={`a${level.price}`}
                    level={level}
                    scale={scale}
                  />
                ))}
                <tr className="spread">
                  <td colSpan={5}>
                    {shaped.bids.length || shaped.asks.length
                      ? "asks above · bids below"
                      : "the book is empty"}
                  </td>
                </tr>
                {shaped.bids.map((level) => (
                  <LevelRows
                    key={`b${level.price}`}
                    level={level}
                    scale={scale}
                  />
                ))}
              </tbody>
            </table>
          </div>
          {view!.waiting.length ? (
            <p className="dl-muted">
              Your orders off the book:{" "}
              {view!.waiting
                .map(
                  (w) =>
                    `${w.ref ?? w.order_id} ${w.side} ${whole(w.quantity)} ${orderTypeLabel(w.type)}${
                      w.stop_price
                        ? ` stop ${priceText(w.stop_price, scale)}`
                        : ""
                    }`,
                )
                .join(" · ")}
            </p>
          ) : null}
        </>
      ) : null}
      <p className="dl-muted" style={{ marginBottom: 0 }}>
        Rebuilt from the stored book log at this snapshot. Queue is the place in
        the level: the displayed orders by time, then hidden orders and midpoint
        pegs. Others&apos; hidden quantity shows as &quot;hidden&quot;; an
        iceberg shows its displayed slice. Your orders are marked; a stop or an
        unpriced peg waits off the book.
      </p>
    </>
  );
}

function LevelRows({ level, scale }: { level: L3Level; scale: number }) {
  return (
    <>
      <tr className={`level ${level.side === "buy" ? "bid" : "ask"}`}>
        <td colSpan={5}>
          {level.side === "buy" ? "Bid" : "Ask"} {priceText(level.price, scale)}
          {level.beyond
            ? ` · level ${level.level + 1}, shown for your order`
            : ""}
        </td>
      </tr>
      {level.rows.map((row) => (
        <tr
          key={row.id}
          className={row.mine ? "mine" : undefined}
          aria-label={row.mine ? `Your order ${row.ref ?? row.id}` : undefined}
        >
          <td>{row.position}</td>
          <td>{row.id}</td>
          <td style={{ fontFamily: "var(--font-sans)" }}>{row.owner}</td>
          <td style={{ fontFamily: "var(--font-sans)" }}>{row.type}</td>
          <td>{row.quantity}</td>
        </tr>
      ))}
    </>
  );
}

/** The scripted user's orders as of the cursor, and their event tape. */
export function UserOrdersPanel({
  user,
  events,
  time,
  scale,
  codes,
  onJump,
}: {
  user: UserResult;
  events: UserEvent[];
  time: number;
  scale: number;
  codes: Record<string, number>;
  onJump: (time: number) => void;
}) {
  const until = events.findIndex((e) => e.time_ms > time);
  const seen = until === -1 ? events : events.slice(0, until);
  const rows = seen.slice(-USER_TAPE_ROWS).reverse();
  return (
    <>
      <div className="ds-table-scroll">
        <table className="rl-matrix" aria-label="Your orders blotter">
          <thead>
            <tr>
              <th>Ref</th>
              <th>Sent</th>
              <th>Side</th>
              <th>Type</th>
              <th>Qty</th>
              <th>Price</th>
              <th>At T+{simTime(time)}</th>
              <th>Final</th>
              <th>Filled</th>
              <th>Avg</th>
              <th>Fees</th>
            </tr>
          </thead>
          <tbody>
            {user.orders.map((o) => (
              <tr key={o.ref}>
                <td style={{ fontFamily: "var(--font-sans)" }}>
                  <button
                    type="button"
                    className="dl-link"
                    onClick={() => onJump(o.submitted_ms)}
                  >
                    {o.ref}
                  </button>
                </td>
                <td>{simTime(o.submitted_ms, true)}</td>
                <td style={{ fontFamily: "var(--font-sans)" }}>{o.side}</td>
                <td style={{ fontFamily: "var(--font-sans)" }}>
                  {orderTypeLabel(o.type)}
                </td>
                <td>{whole(o.quantity)}</td>
                <td>{o.price ? priceText(o.price, scale) : "—"}</td>
                <td style={{ fontFamily: "var(--font-sans)" }}>
                  {userStatusAt(events, o.ref, time)}
                </td>
                <td
                  style={{ fontFamily: "var(--font-sans)" }}
                  title={o.reason ? reasonText(o.reason, codes) : undefined}
                >
                  {o.status}
                  {o.reason
                    ? ` · ${reasonText(o.reason, codes).split(":")[0]}`
                    : ""}
                </td>
                <td>{whole(o.filled)}</td>
                <td>
                  {o.average_price === null
                    ? "—"
                    : priceText(o.average_price, scale)}
                </td>
                <td>{priceText(o.fees, scale)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="ms-tape" style={{ marginTop: "var(--space-2)" }}>
        <table aria-label="Your order events">
          <thead>
            <tr>
              <th>Time</th>
              <th>Ref</th>
              <th>Event</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((e, i) => (
              <tr
                key={`${e.time_ms}-${e.ref}-${i}`}
                className={
                  e.event.endsWith("rejected") ? "rejected" : undefined
                }
              >
                <td>{simTime(e.time_ms, true)}</td>
                <td>{e.ref}</td>
                <td style={{ fontFamily: "var(--font-sans)" }}>
                  {userEventText(e, codes, scale)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length ? (
          <p className="dl-muted">
            None of your orders has reached the book yet.
          </p>
        ) : null}
      </div>
    </>
  );
}
