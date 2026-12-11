// Order-flow imbalance, the imbalance table, and adverse selection with
// mark-outs: three whole-run panels of the workspace. Every figure is measured
// by the server on the simulated book (docs/MARKET_SIMULATOR.md).
import { OfiChart, OfiScatter } from "@/features/marketsim/components/charts";
import {
  bps,
  KIND_LABELS,
  priceText,
  share,
  whole,
} from "@/features/marketsim/model/format";
import {
  fittedLine,
  horizonKey,
  imbalanceRows,
  marketSpread,
  markoutRows,
  ofiSeries,
  pickHorizon,
  type Role,
} from "@/features/marketsim/model/microstructure";
import { thin } from "@/features/marketsim/model/replay";
import type {
  Analytics,
  Horizon,
  Microstructure,
} from "@/features/marketsim/model/types";
import { useMemo, useState } from "react";

const SIMULATED = "Simulated";

function Unavailable({ title, note }: { title: string; note: string }) {
  return (
    <section className="dl-panel">
      <h2>{title}</h2>
      <p className="dl-muted" role="note">
        Unavailable: {note}
      </p>
    </section>
  );
}

const NO_SECTION =
  "this report has no order-flow or adverse-selection figures (analytics version 1).";

function Choice({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { key: string; text: string }[];
  value: string;
  onChange: (key: string) => void;
}) {
  return (
    <div className="ms-buttons ms-choice" role="group" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          aria-pressed={o.key === value}
          onClick={() => onChange(o.key)}
        >
          {o.text}
        </button>
      ))}
    </div>
  );
}

function Figure({
  label,
  value,
  hint,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
}) {
  return (
    <div className="rl-kpi">
      <span>{label}</span>
      <strong>{value}</strong>
      {hint ? <small>{hint}</small> : null}
    </div>
  );
}

const fixed = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined || !Number.isFinite(v)
    ? "—"
    : v.toFixed(digits).replace(/^-/, "−");

/** OFI per bar, its regression on the mid change, and the depth-normalised fit. */
export function OrderFlowPanel({ micro }: { micro?: Microstructure }) {
  const title = `Order-flow imbalance · ${SIMULATED}`;
  const series = useMemo(() => (micro ? ofiSeries(micro, 600) : []), [micro]);
  const scatter = useMemo(() => {
    if (!micro) return { points: [], line: [] };
    const points = ofiSeries(micro, 100_000)
      .filter((p) => p.change !== null)
      .map((p) => ({ x: p.ofi, y: p.change as number }));
    return {
      points: thin(points, 1500),
      line: fittedLine(
        micro.ofi.regression,
        points.map((p) => p.x),
      ),
    };
  }, [micro]);
  if (!micro) return <Unavailable title={title} note={NO_SECTION} />;
  if (!micro.available) return <Unavailable title={title} note={micro.note} />;
  const fit = micro.ofi.regression;
  const scaled = micro.ofi.normalized_regression;
  return (
    <section className="dl-panel" aria-labelledby="ms-ofi-title">
      <h2 id="ms-ofi-title">{title}</h2>
      <div className="rl-kpis" aria-label="Order-flow imbalance regression">
        <Figure
          label="Price impact coefficient"
          value={
            fit.slope === null ? "—" : `${fixed(fit.slope * 1000, 2)} ticks`
          }
          hint="mid change per 1 000 shares of OFI"
        />
        <Figure
          label="R²"
          value={fixed(fit.r2)}
          hint={
            fit.slope_se === null
              ? undefined
              : `slope s.e. ${fixed(fit.slope_se * 1000, 3)} per 1 000`
          }
        />
        <Figure
          label="Bars"
          value={whole(fit.n)}
          hint={`${whole(micro.ofi.excluded_bars)} outside continuous trading`}
        />
        <Figure
          label="Depth-normalised slope"
          value={fixed(scaled.slope)}
          hint={`stylized book: ${micro.ofi.stylized_slope}; R² ${fixed(scaled.r2)}`}
        />
      </div>
      <div className="ms-grid-2">
        <div>
          <h3 className="ms-subhead">OFI and mid change per bar</h3>
          <OfiChart points={series} />
        </div>
        <div>
          <h3 className="ms-subhead">Mid change against OFI</h3>
          <OfiScatter
            points={scatter.points}
            line={scatter.line}
            xLabel="OFI (shares)"
          />
        </div>
      </div>
      <p className="dl-muted">
        Each {micro.source === "book_log" ? "book event" : "snapshot step"} adds
        e<sub>n</sub>: the new best-bid size when the bid rises or holds, minus
        the old best-bid size when it falls or holds, minus the new best-ask
        size when the ask falls or holds, plus the old best-ask size when it
        rises or holds (Cont, Kukanov and Stoikov 2014). OFI is their sum over a{" "}
        {whole(micro.bar_ms)} ms bar: positive means buying pressure (bids
        added, asks taken or cancelled), negative means selling pressure. The
        mid change is in ticks of {whole(micro.tick_size)}, positive when the
        mid rose. The slope is least squares with an intercept over bars wholly
        in continuous trading; bars that touch a call, a halt or the close are
        left out. Depth-normalised OFI divides by the bar&apos;s mean best-quote
        depth, (bid size + ask size) / 2. {micro.note}
      </p>
    </section>
  );
}

/** Exercise 2: the next mid move by best-quote imbalance bucket. */
export function ImbalancePanel({ micro }: { micro?: Microstructure }) {
  const title = `Imbalance and the next mid move · ${SIMULATED}`;
  const steps = micro?.imbalance.horizons.map((h) => h.horizon) ?? [];
  const [chosen, setChosen] = useState<number | null>(null);
  if (!micro) return <Unavailable title={title} note={NO_SECTION} />;
  if (!micro.available) return <Unavailable title={title} note={micro.note} />;
  const horizon = chosen ?? (steps.includes(5) ? 5 : steps[0]);
  const table = imbalanceRows(micro, horizon);
  const unit = micro.imbalance.unit;
  return (
    <section className="dl-panel" aria-labelledby="ms-imbalance-title">
      <div className="ms-heading">
        <h2 id="ms-imbalance-title">{title}</h2>
        <Choice
          label={`Horizon in ${unit}`}
          options={steps.map((k) => ({
            key: String(k),
            text: `${k} ${unit === "events" ? (k === 1 ? "event" : "events") : k === 1 ? "snapshot" : "snapshots"}`,
          }))}
          value={String(horizon)}
          onChange={(k) => setChosen(Number(k))}
        />
      </div>
      {table ? (
        <div className="ds-table-scroll">
          <table
            className="rl-matrix"
            aria-label={`Mid change over the next ${horizon} ${unit} by imbalance`}
          >
            <thead>
              <tr>
                <th style={{ textAlign: "left" }}>Imbalance ρ</th>
                <th>Samples</th>
                <th>Share</th>
                <th>Mean change</th>
                <th>Up</th>
                <th>Down</th>
                <th>Unchanged</th>
                <th>Hit rate</th>
              </tr>
            </thead>
            <tbody>
              {table.rows.map((r) => (
                <tr key={r.label}>
                  <td
                    style={{
                      fontFamily: "var(--font-sans)",
                      textAlign: "left",
                    }}
                  >
                    {r.label}
                  </td>
                  <td>{whole(r.count)}</td>
                  <td>{share(r.share)}</td>
                  <td>
                    {r.mean_change_ticks === null
                      ? "—"
                      : `${fixed(r.mean_change_ticks)} ticks`}
                  </td>
                  <td>{whole(r.up)}</td>
                  <td>{whole(r.down)}</td>
                  <td>{whole(r.unchanged)}</td>
                  <td>{share(r.hit_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="dl-muted">No sample at this horizon.</p>
      )}
      <p className="dl-muted">
        ρ = (best-bid size − best-ask size) / (best-bid size + best-ask size),
        from −1 (all on the ask) to +1 (all on the bid); positive means the bid
        is deeper. The mean change is the mid {horizon} {unit} later minus the
        mid now, in ticks, positive when it rose. A hit is a move in ρ&apos;s
        direction; no move counts as a miss and ρ = 0 has no direction. Every
        two-sided state in continuous trading is a sample,{" "}
        {whole(table?.samples)} in all; neighbouring samples overlap, so they
        are not independent observations.
        {micro.source === "snapshots"
          ? " Without the book log the steps are snapshots, not book events."
          : ""}
      </p>
    </section>
  );
}

const ROLE_TEXT: Record<Role, string> = {
  provides: "provides",
  takes: "takes",
  both: "both",
  none: "—",
};

function horizonOptions(horizons: Horizon[]) {
  return horizons.map((h) => ({ key: horizonKey(h), text: h.label }));
}

/** Mark-outs and the Huang–Stoll decomposition for every participant that traded. */
export function AdverseSelectionPanel({
  micro,
  participants,
  scale,
}: {
  micro?: Microstructure;
  participants: Analytics["participants"];
  scale: number;
}) {
  const title = `Adverse selection and mark-outs · ${SIMULATED}`;
  const [chosen, setChosen] = useState<string | null>(null);
  if (!micro) return <Unavailable title={title} note={NO_SECTION} />;
  const key = pickHorizon(micro.horizons, chosen ?? undefined);
  const rows = markoutRows(participants, key);
  const market = marketSpread(micro, key);
  const label = micro.horizons.find((h) => horizonKey(h) === key)?.label ?? "";
  return (
    <section className="dl-panel" aria-labelledby="ms-adverse-title">
      <div className="ms-heading">
        <h2 id="ms-adverse-title">{title}</h2>
        <Choice
          label="Mark-out horizon"
          options={horizonOptions(micro.horizons)}
          value={key}
          onChange={setChosen}
        />
      </div>
      {micro.source === "snapshots" ? (
        <p className="dl-muted" role="note">
          Event horizons unavailable: {micro.note}
        </p>
      ) : null}
      {rows.length ? (
        <div className="ds-table-scroll">
          <table
            className="rl-matrix"
            aria-label={`Mark-outs and spread decomposition at ${label}`}
          >
            <thead>
              <tr>
                <th rowSpan={2} style={{ textAlign: "left" }}>
                  Participant
                </th>
                <th rowSpan={2}>Role</th>
                <th rowSpan={2}>Fills</th>
                <th colSpan={2}>Mark-out at {label}</th>
                <th colSpan={5}>Liquidity provided</th>
                <th colSpan={3}>Liquidity taken</th>
              </tr>
              <tr>
                <th>P&amp;L</th>
                <th>per share</th>
                <th>Quantity</th>
                <th>Effective</th>
                <th>Realized</th>
                <th>Impact</th>
                <th>Adverse share</th>
                <th>Quantity</th>
                <th>Effective</th>
                <th>Impact</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const h = r.horizon;
                return (
                  <tr key={r.agent}>
                    <td
                      style={{
                        fontFamily: "var(--font-sans)",
                        textAlign: "left",
                      }}
                    >
                      {r.name}
                      <span className="rl-sub">
                        {KIND_LABELS[r.kind] ?? r.kind}
                      </span>
                    </td>
                    <td style={{ fontFamily: "var(--font-sans)" }}>
                      {ROLE_TEXT[r.role]}
                    </td>
                    <td>
                      {whole(h.fills)}
                      {h.dropped ? (
                        <span className="rl-sub">{whole(h.dropped)} cut</span>
                      ) : null}
                    </td>
                    <td
                      className={
                        h.markout !== null && h.markout < 0
                          ? "rl-loss"
                          : undefined
                      }
                    >
                      {priceText(h.markout, scale)}
                    </td>
                    <td>{bps(h.markout_bps)}</td>
                    <td>{whole(h.provided.quantity)}</td>
                    <td>{bps(h.provided.effective_bps)}</td>
                    <td>{bps(h.provided.realized_bps)}</td>
                    <td>{bps(h.provided.impact_bps)}</td>
                    <td>{share(h.provided.adverse_share)}</td>
                    <td>{whole(h.took.quantity)}</td>
                    <td>{bps(h.took.effective_bps)}</td>
                    <td>{bps(h.took.impact_bps)}</td>
                  </tr>
                );
              })}
              {market ? (
                <tr className="ms-total">
                  <td
                    style={{
                      fontFamily: "var(--font-sans)",
                      textAlign: "left",
                    }}
                  >
                    All continuous trades
                    <span className="rl-sub">the market</span>
                  </td>
                  <td />
                  <td>{whole(market.trades)}</td>
                  <td />
                  <td />
                  <td>{whole(market.quantity)}</td>
                  <td>{bps(market.effective_bps)}</td>
                  <td>{bps(market.realized_bps)}</td>
                  <td>{bps(market.impact_bps)}</td>
                  <td>{share(market.adverse_share)}</td>
                  <td />
                  <td />
                  <td />
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="dl-muted">No continuous fill to mark out at {label}.</p>
      )}
      <p className="dl-muted">
        A mark-out values each continuous fill at the mid {label} later: s × q ×
        (mid later − price), with s = +1 for a buy and −1 for a sell, so a
        positive mark-out is a gain to that participant. Event horizons count
        book events after the fill&apos;s own event; time horizons use the first
        snapshot at or after the fill plus the horizon, so they are exact to the
        {` ${whole(micro.bar_ms)}`} ms snapshot interval. A horizon that would
        run into a call, a halt or the close is cut and the fill left out
        (&quot;cut&quot;). The decomposition is signed by the trade&apos;s
        aggressor, d = +1 when the buyer took: effective spread d(price − mid
        before), realized spread d(price − mid later) and price impact d(mid
        later − mid before), in bp of the mid before, so effective = realized +
        impact. For liquidity provided, effective and realized spreads are
        earned and the impact is lost to better-informed takers; the adverse
        share is impact ÷ effective. For liquidity taken, the effective spread
        is paid and the impact is how far the mid followed the trade. Auction
        prints have no aggressor and are left out.
      </p>
    </section>
  );
}
