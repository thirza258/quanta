import { Button, PageHeader, StatusBadge } from "@/design-system";
import { DownloadArtifact } from "@/features/labs/components/DownloadArtifact";
import { LabSessionActions } from "@/features/labs/session/LabSession";
import { useLoad } from "@/features/data/hooks/useLoad";
import { marketApi } from "@/features/marketsim/api/client";
import {
  RefusalBox,
  SimulatedNotice,
} from "@/features/marketsim/components/bits";
import {
  AGENT_SERIES,
  AgentLines,
  ImpactChart,
  PriceChart,
  type Shade,
} from "@/features/marketsim/components/charts";
import {
  AdverseSelectionPanel,
  ImbalancePanel,
  OrderFlowPanel,
} from "@/features/marketsim/components/microstructure";
import { depthLadder } from "@/features/marketsim/model/book";
import {
  Candles,
  L3Panel,
  UserOrdersPanel,
} from "@/features/marketsim/components/orders";
import { describeCode, outcomeText } from "@/features/marketsim/model/codes";
import { sessionEnd } from "@/features/marketsim/model/config";
import {
  bps,
  KIND_LABELS,
  PHASE_LABELS,
  priceText,
  scaleDigits,
  share,
  simTime,
  whole,
} from "@/features/marketsim/model/format";
import {
  DEFAULT_HORIZON,
  markoutAt,
} from "@/features/marketsim/model/microstructure";
import { userEvents } from "@/features/marketsim/model/orders";
import {
  clampIndex,
  indexAtTime,
  participantPaths,
  participantsAt,
  phaseAt,
  playTick,
  step,
  thin,
  tradesUntil,
} from "@/features/marketsim/model/replay";
import type {
  Analytics,
  LiquidityCost,
  Phase,
  Replayed,
  Simulation,
  Snapshot,
  Trade,
} from "@/features/marketsim/model/types";
import { instant, shortId } from "@/features/risk/model/format";
import { Loading } from "@/shared/components/ui";
import { ResetLayout } from "@/features/labs/layout/LabPanels";
import { ResizableSplit } from "@/features/labs/layout/ResizableSplit";
import { useLabLayout } from "@/features/labs/layout/useLabLayout";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

const SPEEDS = [1, 5, 20, 60];
const TICK_MS = 120;
const TAPE_ROWS = 200;

function phaseTone(phase: string): Shade["tone"] | null {
  if (phase === "continuous") return null;
  if (phase === "halted") return "halted";
  if (phase === "closed") return "closed";
  return "call";
}

function timelineClass(phase: string): string {
  if (phase === "continuous") return "continuous";
  if (phase === "halted") return "halted";
  if (phase === "closed") return "closed";
  return "call";
}

/** A stored simulation, replayed by moving through its L2 snapshots, with the
 * L3 queue rebuilt at the cursor (market model 2). */
export default function WorkspacePage() {
  const { simulationId = "" } = useParams();
  const simulation = useLoad(
    () => marketApi.get(simulationId),
    `sim:${simulationId}`,
  );
  const tape = useLoad(
    () => marketApi.tapeAll(simulationId),
    `tape:${simulationId}`,
  );
  const snapshots = useLoad(
    () => marketApi.snapshotsAll(simulationId),
    `snapshots:${simulationId}`,
  );
  const analytics = useLoad(
    () => marketApi.analytics(simulationId),
    `analytics:${simulationId}`,
  );
  const defaults = useLoad(() => marketApi.defaults(), "defaults");
  const error =
    simulation.error || tape.error || snapshots.error || analytics.error;
  if (error)
    return (
      <>
        <Header id={simulationId} />
        <div className="dl-error" role="alert">
          {error}
        </div>
      </>
    );
  if (!simulation.data || !tape.data || !snapshots.data || !analytics.data)
    return (
      <>
        <Header id={simulationId} />
        <Loading label="Loading the stored tape and snapshots…" />
      </>
    );
  return (
    <Workspace
      sim={simulation.data}
      tape={tape.data}
      snapshots={snapshots.data}
      analytics={analytics.data}
      codes={defaults.data?.codes ?? {}}
    />
  );
}

function Header({ id, sim }: { id: string; sim?: Simulation }) {
  const [verify, setVerify] = useState<Replayed | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  return (
    <>
      <PageHeader
        eyebrow={
          <>
            <Link className="dl-link ms-back" to="/simulator/markets">
              Market Simulator
            </Link>{" "}
            · Simulation
          </>
        }
        title={`Simulation ${shortId(id)}`}
        subtitle={
          sim
            ? `Seed ${sim.seed} · ${sim.config.agents.length} agents · run ${instant(sim.created_at)} · market model v${sim.market_model_version}, book rules v${sim.book_rules_version}`
            : undefined
        }
        actions={
          sim ? (
            <div className="lab-head-actions">
              <LabSessionActions />
              <DownloadArtifact id={id} what="simulation" />
              <Button
                size="sm"
                disabled={busy}
                title="Run the stored configuration and seed again on the server and compare the result digests"
                onClick={async () => {
                  setBusy(true);
                  setFailure("");
                  try {
                    setVerify(await marketApi.replay(id));
                  } catch (e) {
                    setFailure((e as Error).message);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                {busy ? "Re-running…" : "Verify by re-running"}
              </Button>
            </div>
          ) : null
        }
      />
      {verify ? (
        <div className="dl-notice" role="status">
          {verify.identical ? (
            <StatusBadge tone="positive" symbol="✓">
              identical
            </StatusBadge>
          ) : (
            <StatusBadge tone="negative" symbol="✗">
              different
            </StatusBadge>
          )}
          <span>
            Re-run from the stored configuration and seed: result sha256{" "}
            <span className="dl-hash">
              {verify.replayed_sha256.slice(0, 16)}
            </span>
            {verify.identical ? " matches" : " differs from"} the stored{" "}
            <span className="dl-hash">{verify.result_sha256.slice(0, 16)}</span>
            .
          </span>
        </div>
      ) : null}
      {failure ? (
        <div className="dl-error" role="alert">
          {failure}
        </div>
      ) : null}
    </>
  );
}

function Workspace({
  sim,
  tape,
  snapshots,
  analytics,
  codes,
}: {
  sim: Simulation;
  tape: Trade[];
  snapshots: Snapshot[];
  analytics: Analytics;
  codes: Record<string, number>;
}) {
  const layout = useLabLayout("market-sim.workspace");
  const n = snapshots.length;
  // Open on the last snapshot of continuous trading, where the book is full,
  // rather than after the close, where it is empty.
  const [index, setIndex] = useState(() => {
    for (let i = n - 1; i >= 0; i -= 1)
      if (snapshots[i].phase === "continuous") return i;
    return Math.max(0, n - 1);
  });
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(5);
  const scale = sim.config.market.price_scale;
  const digits = scaleDigits(scale);
  const endMs = Math.max(
    sessionEnd(sim.config) * 1000,
    snapshots.at(-1)?.time_ms ?? 0,
    tape.at(-1)?.time_ms ?? 0,
  );
  const at = clampIndex(index, n);
  const snapshot = snapshots[at] ?? null;
  const time = snapshot?.time_ms ?? 0;

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      setIndex((current) => playTick(current, speed, n).index);
    }, TICK_MS);
    return () => window.clearInterval(timer);
  }, [playing, speed, n]);
  useEffect(() => {
    if (playing && at >= n - 1) setPlaying(false);
  }, [playing, at, n]);

  const names = useMemo(
    () => new Map(sim.accounts.map((a) => [a.agent, a.name])),
    [sim.accounts],
  );
  const mids = useMemo(
    () =>
      thin(snapshots, 800).map((s) => ({
        time: s.time_ms,
        mid: s.mid === null ? null : s.mid / scale,
      })),
    [snapshots, scale],
  );
  const shades = useMemo<Shade[]>(
    () =>
      sim.phases.flatMap((phase, i) => {
        const tone = phaseTone(phase.phase);
        const to = sim.phases[i + 1]?.time_ms ?? endMs;
        return tone && to > phase.time_ms
          ? [{ from: phase.time_ms, to, tone }]
          : [];
      }),
    [sim.phases, endMs],
  );
  const traded = tradesUntil(tape, time);
  const tradePoints = useMemo(
    () => tape.map((t) => ({ time: t.time_ms, price: t.price / scale })),
    [tape, scale],
  );
  const before = useMemo(
    () => thin(tradePoints.slice(0, traded), 700),
    [tradePoints, traded],
  );
  const after = useMemo(
    () => thin(tradePoints.slice(traded), 700),
    [tradePoints, traded],
  );
  const phase = phaseAt(sim.phases, time);
  const ladder = depthLadder(snapshot);
  const people = participantsAt(
    tape,
    sim.accounts,
    time,
    sim.config.market.reference_price,
  );
  const charted = useMemo(() => sim.accounts.slice(0, 8), [sim.accounts]);
  const paths = useMemo(() => {
    const raw = participantPaths(
      tape,
      charted.map((a) => a.agent),
      endMs,
      sim.config.market.reference_price,
      240,
    );
    return {
      pnl: raw.pnl.map((row) => {
        const out: Record<string, number> = { time: row.time };
        for (const a of charted)
          out[`a${a.agent}`] = row[`a${a.agent}`] / scale;
        return out;
      }),
      position: raw.position as Record<string, number>[],
    };
  }, [tape, charted, endMs, scale, sim.config.market.reference_price]);
  const lines = charted.map((a, i) => ({
    key: `a${a.agent}`,
    name: a.name,
    color: AGENT_SERIES[i],
  }));
  const color = new Map(charted.map((a, i) => [a.agent, AGENT_SERIES[i]]));
  const orders = new Map(sim.orders.map((o) => [o.agent, o]));
  const m = analytics.market;
  const jump = (t: number) => setIndex(indexAtTime(snapshots, t));
  const mine = useMemo(() => userEvents(sim.user), [sim.user]);
  const charged = sim.accounts.some((a) => a.fees);
  const atEnd = at >= n - 1;

  return (
    <>
      <Header id={sim.id} sim={sim} />
      <SimulatedNotice label={sim.label} />
      {sim.stopped ? (
        <RefusalBox
          refusal={{
            code: sim.stopped.code,
            reason: sim.stopped.reason,
            message: `Stopped at ${simTime(sim.stopped.time_ms)}: ${sim.stopped.detail}`,
          }}
          codes={codes}
          note={describeCode(sim.stopped.code, codes).meaning}
        />
      ) : null}
      <div className="rl-kpis" aria-label="Session">
        <Kpi
          label="Events"
          value={whole(sim.events)}
          hint={`${whole(sim.book_events)} on the book`}
        />
        <Kpi
          label="Trades"
          value={whole(m.trades)}
          hint={`${whole(m.continuous_trades)} continuous`}
        />
        <Kpi
          label="Volume"
          value={whole(m.volume)}
          hint={Object.entries(m.volume_by_venue)
            .map(([v, q]) => `${v} ${whole(q)}`)
            .join(" · ")}
        />
        <Kpi
          label="VWAP"
          value={priceText(m.vwap, scale)}
          hint={`ref ${priceText(sim.config.market.reference_price, scale)}`}
        />
        <Kpi
          label="High / low"
          value={`${priceText(m.high, scale)} / ${priceText(m.low, scale)}`}
        />
        <Kpi
          label="Avg quoted spread"
          value={bps(m.average_quoted_spread_bps)}
          hint={priceText(m.average_quoted_spread, scale)}
        />
        <Kpi
          label="Session volatility"
          value={share(m.session_volatility, 2)}
        />
        <Kpi
          label="Auctions"
          value={m.auctions.length}
          hint={
            m.interruptions.length
              ? `${m.interruptions.length} interruptions`
              : "no interruption"
          }
        />
      </div>

      <div className="ms-replay" role="group" aria-label="Replay">
        <div className="ms-buttons">
          <button
            type="button"
            aria-label="First snapshot"
            disabled={at === 0}
            onClick={() => setIndex(0)}
          >
            ⏮
          </button>
          <button
            type="button"
            aria-label="Back 10 snapshots"
            disabled={at === 0}
            onClick={() => setIndex(step(at, -10, n))}
          >
            −10
          </button>
          <button
            type="button"
            aria-label="Back one snapshot"
            disabled={at === 0}
            onClick={() => setIndex(step(at, -1, n))}
          >
            −1
          </button>
          <button
            type="button"
            aria-label={playing ? "Pause" : "Play"}
            aria-pressed={playing}
            onClick={() => {
              if (!playing && atEnd) setIndex(0);
              setPlaying(!playing);
            }}
          >
            {playing ? "❚❚" : "▶"}
          </button>
          <button
            type="button"
            aria-label="Forward one snapshot"
            disabled={atEnd}
            onClick={() => setIndex(step(at, 1, n))}
          >
            +1
          </button>
          <button
            type="button"
            aria-label="Forward 10 snapshots"
            disabled={atEnd}
            onClick={() => setIndex(step(at, 10, n))}
          >
            +10
          </button>
          <button
            type="button"
            aria-label="Last snapshot"
            disabled={atEnd}
            onClick={() => setIndex(n - 1)}
          >
            ⏭
          </button>
        </div>
        <label
          className="dl-muted"
          style={{ display: "flex", gap: 6, alignItems: "center" }}
        >
          Speed
          <select
            value={speed}
            onChange={(e) => setSpeed(Number(e.target.value))}
          >
            {SPEEDS.map((s) => (
              <option key={s} value={s}>
                {s}×
              </option>
            ))}
          </select>
        </label>
        <input
          type="range"
          min={0}
          max={Math.max(0, n - 1)}
          value={at}
          aria-label="Replay position"
          aria-valuetext={`${simTime(time)}, snapshot ${at + 1} of ${n}`}
          onChange={(e) => {
            setPlaying(false);
            setIndex(Number(e.target.value));
          }}
        />
        <span
          className="ms-clock"
          title="Session clock: time from the start of the simulated session"
        >
          T+{simTime(time, true)}
        </span>
        <StatusBadge
          tone={
            phase?.phase === "continuous"
              ? "positive"
              : phase?.phase === "halted"
                ? "negative"
                : "warning"
          }
        >
          {PHASE_LABELS[phase?.phase ?? ""] ?? phase?.phase ?? "—"}
        </StatusBadge>
        <span className="dl-muted">
          snapshot {at + 1} of {n} · {whole(traded)} trades
        </span>
      </div>

      <section className="dl-panel" aria-label="Session and auction timeline">
        <h2>Session and auction timeline</h2>
        <Timeline
          phases={sim.phases}
          auctions={sim.auctions.map((a) => a.time_ms)}
          endMs={endMs}
          cursor={time}
          onJump={jump}
        />
        <p className="dl-muted" style={{ margin: 0 }}>
          Click a phase to jump to its start. ▼ marks an auction uncross.
          Shaded: call phases (amber), halts (red), closed (grey).
        </p>
      </section>

      <ResetLayout layout={layout} />
      <ResizableSplit
        label="Price chart width"
        share={layout.layout.splits.price}
        defaultShare={2 / 3}
        stackBelow={1100}
        onChange={(share) => layout.setSplit("price", share)}
        start={
          <>
            <section className="dl-panel">
              <h2>Price · mid and trades</h2>
              <PriceChart
                mids={mids}
                before={before}
                after={after}
                shades={shades}
                cursor={time}
                endMs={endMs}
                digits={digits}
              />
            </section>
          </>
        }
        end={
          <>
            <section className="dl-panel" aria-label="Order book">
              <h2>Order book · L2 at T+{simTime(time)}</h2>
              <Ladder ladder={ladder} scale={scale} snapshot={snapshot} />
            </section>
          </>
        }
      />

      <div className="ms-grid">
        <section className="dl-panel" aria-label="Candles">
          <Candles
            tape={tape}
            scale={scale}
            cursor={time}
            endMs={endMs}
            digits={digits}
          />
        </section>
        <section className="dl-panel" aria-label="L3 order book">
          <h2>Order book · L3 queues</h2>
          <L3Panel
            simulationId={sim.id}
            index={at}
            playing={playing}
            available={Boolean(sim.l3_available)}
            scale={scale}
          />
        </section>
      </div>

      {sim.user ? (
        <section className="dl-panel" aria-label="Your orders">
          <h2>
            Your orders · {sim.user.name} at T+{simTime(time)}
          </h2>
          <UserOrdersPanel
            user={sim.user}
            events={mine}
            time={time}
            scale={scale}
            codes={codes}
            onJump={jump}
          />
          <p className="dl-muted">
            Click a reference to jump to the snapshot where the order was sent.
            A rejection or a refused amend gives the book&apos;s or the
            simulator&apos;s code and why.
          </p>
        </section>
      ) : null}

      <div className="ms-grid-2">
        <section className="dl-panel">
          <h2>Trade tape · to the cursor, newest first</h2>
          <Tape tape={tape} until={traded} names={names} scale={scale} />
        </section>
        <section className="dl-panel">
          <h2>Participants at T+{simTime(time)}</h2>
          <div className="ds-table-scroll">
            <table className="rl-matrix">
              <thead>
                <tr>
                  <th>Agent</th>
                  <th>Inventory</th>
                  <th>P&amp;L</th>
                  {charged ? <th>Fees</th> : null}
                  <th>Bought</th>
                  <th>Sold</th>
                </tr>
              </thead>
              <tbody>
                {people.map((p) => (
                  <tr key={p.agent}>
                    <td style={{ fontFamily: "var(--font-sans)" }}>
                      <span
                        className="ms-agent-key"
                        style={{
                          background: color.get(p.agent) ?? "transparent",
                        }}
                      />
                      {p.name}
                      <span className="rl-sub">
                        {KIND_LABELS[p.kind] ?? p.kind}
                      </span>
                    </td>
                    <td>{whole(p.position)}</td>
                    <td className={p.pnl < 0 ? "rl-loss" : undefined}>
                      {priceText(p.pnl, scale)}
                    </td>
                    {charged ? <td>{priceText(p.fees, scale)}</td> : null}
                    <td>{whole(p.bought)}</td>
                    <td>{whole(p.sold)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="dl-muted">
            Rebuilt from the tape to the cursor and marked at the last trade
            (the reference price before any). P&amp;L is cash less fees plus
            inventory at the mark, in currency; at the end it equals the stored
            accounts.
          </p>
        </section>
      </div>

      <div className="ms-grid-2">
        <section className="dl-panel">
          <h2>P&amp;L by agent through the session</h2>
          <AgentLines
            data={paths.pnl}
            lines={lines}
            label="Simulated P&L by agent through the session"
            cursor={time}
            endMs={endMs}
            format={(v) => whole(Math.round(v))}
          />
          <Legend lines={lines} more={sim.accounts.length - charted.length} />
        </section>
        <section className="dl-panel">
          <h2>Inventory by agent through the session</h2>
          <AgentLines
            data={paths.position}
            lines={lines}
            label="Simulated inventory by agent through the session"
            cursor={time}
            endMs={endMs}
            format={(v) => whole(v)}
          />
          <Legend lines={lines} more={sim.accounts.length - charted.length} />
        </section>
      </div>

      <section className="dl-panel">
        <h2>Participants at the end · orders and outcomes</h2>
        <div className="ds-table-scroll">
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Agent</th>
                <th>Final inventory</th>
                <th>Max |inventory|</th>
                <th>P&amp;L</th>
                {charged ? <th>Fees</th> : null}
                <th>Orders</th>
                <th>Submitted</th>
                <th>Filled</th>
                <th>Fill rate</th>
                <th>Open</th>
                <th title="Mark-out per share at 5 s, in bp: positive is a gain">
                  Mark-out · 5 s
                </th>
                <th>Outcomes</th>
              </tr>
            </thead>
            <tbody>
              {analytics.participants.map((p) => (
                <tr key={p.agent}>
                  <td style={{ fontFamily: "var(--font-sans)" }}>
                    <span
                      className="ms-agent-key"
                      style={{
                        background: color.get(p.agent) ?? "transparent",
                      }}
                    />
                    {p.name}
                    <span className="rl-sub">
                      {KIND_LABELS[p.kind] ?? p.kind}
                    </span>
                  </td>
                  <td>{whole(p.position)}</td>
                  <td>{whole(p.max_abs_inventory)}</td>
                  <td className={p.pnl < 0 ? "rl-loss" : undefined}>
                    {priceText(p.pnl, scale)}
                  </td>
                  {charged ? <td>{priceText(p.fees ?? 0, scale)}</td> : null}
                  <td>{whole(p.orders)}</td>
                  <td>{whole(p.submitted)}</td>
                  <td>{whole(orders.get(p.agent)?.filled)}</td>
                  <td>{share(p.fill_rate)}</td>
                  <td>{whole(orders.get(p.agent)?.open)}</td>
                  <td>
                    {bps(
                      markoutAt(p.adverse_selection, DEFAULT_HORIZON)
                        ?.markout_bps,
                    )}
                  </td>
                  <td className="ms-outcomes">
                    {Object.entries(p.outcomes).length
                      ? Object.entries(p.outcomes)
                          .map(
                            ([key, count]) =>
                              `${outcomeText(key, codes)} × ${whole(count)}`,
                          )
                          .join("; ")
                      : "none"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="dl-panel">
        <h2>Execution analytics</h2>
        {analytics.execution.length ? (
          <div className="ds-table-scroll">
            <table className="rl-matrix">
              <thead>
                <tr>
                  <th>Agent</th>
                  <th>Side</th>
                  <th>Target</th>
                  <th>Fill rate</th>
                  <th>Arrival mid</th>
                  <th>Avg price</th>
                  <th>Slippage</th>
                  <th>Spread cost</th>
                  {charged ? <th>Fees</th> : null}
                  {charged ? <th>Total cost</th> : null}
                  <th>Participation</th>
                  <th>Immediate</th>
                  <th>Temporary</th>
                  <th>Permanent</th>
                  <th>√ reference</th>
                  <th title="Cost of sweeping the whole quantity through the arrival book's displayed depth">
                    Sweep at arrival
                  </th>
                  <th title="Sweep cost minus slippage: positive means slicing saved">
                    Saved vs sweep
                  </th>
                  <th title="Parent quantity / displayed depth on the opposite side at arrival">
                    Size / depth
                  </th>
                  <th title="Mark-out per share at 5 s, in bp: positive is a gain">
                    Mark-out · 5 s
                  </th>
                </tr>
              </thead>
              <tbody>
                {analytics.execution.map((e) => (
                  <tr key={e.agent}>
                    <td style={{ fontFamily: "var(--font-sans)" }}>
                      {e.name}
                      <span className="rl-sub">
                        {KIND_LABELS[e.kind] ?? e.kind}
                      </span>
                    </td>
                    <td style={{ fontFamily: "var(--font-sans)" }}>{e.side}</td>
                    <td>{whole(e.quantity)}</td>
                    <td>{share(e.fill_rate)}</td>
                    <td>{priceText(e.arrival_mid, scale)}</td>
                    <td>{priceText(e.average_price, scale)}</td>
                    <td>{bps(e.slippage_bps)}</td>
                    <td>{bps(e.spread_cost_bps)}</td>
                    {charged ? <td>{bps(e.fee_bps ?? null)}</td> : null}
                    {charged ? <td>{bps(e.total_cost_bps ?? null)}</td> : null}
                    <td>{share(e.participation)}</td>
                    <td>{bps(e.immediate_impact_bps)}</td>
                    <td>{bps(e.temporary_impact_bps)}</td>
                    <td>{bps(e.permanent_impact_bps)}</td>
                    <td>{bps(e.square_root_reference_bps)}</td>
                    <td>
                      {e.arrival_book && !e.arrival_book.covered
                        ? "deeper than shown"
                        : bps(e.book_walk_cost_bps ?? null)}
                    </td>
                    <td>{bps(e.saved_vs_sweep_bps ?? null)}</td>
                    <td>
                      {e.arrival_book?.size_to_depth == null
                        ? "—"
                        : `${e.arrival_book.size_to_depth.toFixed(2)}×`}
                    </td>
                    <td>
                      {bps(
                        markoutAt(e.adverse_selection, DEFAULT_HORIZON)
                          ?.markout_bps,
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="dl-muted">No execution algorithm in this run.</p>
        )}
        <p className="dl-muted">
          Positive slippage is a cost to the agent, against the mid at its first
          order. Fees are in bp of the filled quantity at that mid; total cost
          is slippage plus fees. Impacts are signed in the agent&apos;s
          direction. The mark-out values the agent&apos;s fills at the mid 5 s
          later, positive when it gained; the panels below give every horizon.
          The sweep is the whole parent quantity taken at once from the arrival
          snapshot&apos;s displayed levels; &quot;deeper than shown&quot; means
          the displayed depth could not fill it.
        </p>
        {analytics.market.liquidity_cost?.points.length ? (
          <LiquidityCostTable cost={analytics.market.liquidity_cost} />
        ) : null}
      </section>
      <OrderFlowPanel micro={analytics.microstructure} />
      <ImbalancePanel micro={analytics.microstructure} />
      <AdverseSelectionPanel
        micro={analytics.microstructure}
        participants={analytics.participants}
        scale={scale}
      />
      <div className="ms-grid-2">
        <section className="dl-panel">
          <h2>Impact against the square-root reference</h2>
          <ImpactChart
            curve={analytics.square_root_reference.curve}
            points={analytics.execution
              .filter(
                (e) => e.participation !== null && e.slippage_bps !== null,
              )
              .map((e) => ({
                participation: e.participation!,
                slippage: e.slippage_bps!,
                name: e.name,
              }))}
          />
          <p className="dl-muted">
            {analytics.square_root_reference.formula}. A textbook reference, not
            a fit to this run.
          </p>
        </section>
        <div>
          <section className="dl-panel">
            <h2>Auctions</h2>
            {sim.auctions.length ? (
              <table className="rl-matrix">
                <thead>
                  <tr>
                    <th>Auction</th>
                    <th>Uncross</th>
                    <th>Price</th>
                    <th>Volume</th>
                    <th>Imbalance</th>
                    <th>Orders</th>
                    <th>Reference</th>
                    <th>Rule</th>
                  </tr>
                </thead>
                <tbody>
                  {sim.auctions.map((a, i) => (
                    <tr key={i}>
                      <td>
                        <button
                          type="button"
                          className="dl-link"
                          onClick={() => jump(a.time_ms)}
                        >
                          {a.kind}
                        </button>
                      </td>
                      <td>{simTime(a.time_ms)}</td>
                      <td>{priceText(a.price, scale)}</td>
                      <td>{whole(a.volume)}</td>
                      <td>{whole(a.imbalance)}</td>
                      <td>{whole(a.orders)}</td>
                      <td>{priceText(a.reference, scale)}</td>
                      <td style={{ fontFamily: "var(--font-sans)" }}>
                        {a.rule}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="dl-muted">No auction uncrossed.</p>
            )}
          </section>
          <section className="dl-panel">
            <h2>Phases</h2>
            <table className="rl-matrix">
              <thead>
                <tr>
                  <th>From</th>
                  <th style={{ textAlign: "left" }}>Phase</th>
                  <th style={{ textAlign: "left" }}>Cause</th>
                </tr>
              </thead>
              <tbody>
                {sim.phases.map((p, i) => (
                  <tr
                    key={i}
                    className={p === phase ? "rl-row-select" : undefined}
                  >
                    <td>
                      <button
                        type="button"
                        className="dl-link"
                        onClick={() => jump(p.time_ms)}
                      >
                        {simTime(p.time_ms)}
                      </button>
                    </td>
                    <td
                      style={{
                        fontFamily: "var(--font-sans)",
                        textAlign: "left",
                      }}
                    >
                      {PHASE_LABELS[p.phase] ?? p.phase}
                    </td>
                    <td
                      style={{
                        fontFamily: "var(--font-sans)",
                        textAlign: "left",
                      }}
                    >
                      {p.cause}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      </div>

      <section className="dl-panel">
        <h2>Definitions</h2>
        <dl className="dl-kv">
          {Object.entries(analytics.definitions).map(([key, text]) => (
            <div key={key} style={{ display: "contents" }}>
              <dt className="dl-mono">{key}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
        <p className="dl-muted" style={{ marginBottom: 0 }}>
          Stored result sha256{" "}
          <span className="dl-hash">{sim.result_sha256.slice(0, 16)}</span> ·
          configuration sha256{" "}
          <span className="dl-hash">{sim.config_sha256.slice(0, 16)}</span> ·
          engine ABI {sim.engine_abi}.
        </p>
      </section>
    </>
  );
}

function Kpi({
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

function Legend({
  lines,
  more,
}: {
  lines: { key: string; name: string; color: string }[];
  more: number;
}) {
  return (
    <div className="rl-legend">
      {lines.map((line) => (
        <span key={line.key}>
          <i style={{ background: line.color }} />
          {line.name}
        </span>
      ))}
      {more > 0 ? (
        <span className="dl-muted">
          +{more} more agents, in the tables only
        </span>
      ) : null}
    </div>
  );
}

function Timeline({
  phases,
  auctions,
  endMs,
  cursor,
  onJump,
}: {
  phases: Phase[];
  auctions: number[];
  endMs: number;
  cursor: number;
  onJump: (time: number) => void;
}) {
  const span = Math.max(1, endMs);
  return (
    <div className="ms-timeline">
      {phases.map((p, i) => {
        const to = phases[i + 1]?.time_ms ?? endMs;
        const width = Math.max(0, to - p.time_ms) / span;
        return (
          <button
            key={i}
            type="button"
            className={timelineClass(p.phase)}
            style={{
              flex: `${Math.max(width, p.phase === "closed" ? 0.004 : 0.002)} 0 0`,
            }}
            title={`${PHASE_LABELS[p.phase] ?? p.phase} from ${simTime(p.time_ms)} (${p.cause})`}
            onClick={() => onJump(p.time_ms)}
          >
            {width > 0.06 ? (PHASE_LABELS[p.phase] ?? p.phase) : ""}
          </button>
        );
      })}
      {auctions.map((t, i) => (
        <span
          key={i}
          className="ms-tick"
          style={{ left: `${(t / span) * 100}%` }}
        />
      ))}
      <span
        className="ms-cursor"
        style={{ left: `calc(${(cursor / span) * 100}% - 1px)` }}
      />
    </div>
  );
}

function Ladder({
  ladder,
  scale,
  snapshot,
}: {
  ladder: ReturnType<typeof depthLadder>;
  scale: number;
  snapshot: Snapshot | null;
}) {
  const max = Math.max(1, ladder.maxCumulative);
  const asks = [...ladder.asks].reverse();
  return (
    <>
      <table className="ms-ladder">
        <thead>
          <tr>
            <th>Depth</th>
            <th>Cum.</th>
            <th>Qty</th>
            <th>Price</th>
          </tr>
        </thead>
        <tbody>
          {asks.map((r) => (
            <tr key={`a${r.price}`} className="ask">
              <td className="depth">
                <span style={{ width: `${(r.cumulative / max) * 100}%` }} />
              </td>
              <td>{whole(r.cumulative)}</td>
              <td>{whole(r.quantity)}</td>
              <td className="price">{priceText(r.price, scale)}</td>
            </tr>
          ))}
          <tr className="spread">
            <td colSpan={4}>
              {ladder.spread !== null
                ? `spread ${priceText(ladder.spread, scale)} · mid ${priceText(snapshot?.mid, scale)}`
                : snapshot?.indicative_price
                  ? `call: indicative ${priceText(snapshot.indicative_price, scale)} for ${whole(snapshot.indicative_volume)}`
                  : "no two-sided market"}
            </td>
          </tr>
          {ladder.bids.map((r) => (
            <tr key={`b${r.price}`} className="bid">
              <td className="depth">
                <span style={{ width: `${(r.cumulative / max) * 100}%` }} />
              </td>
              <td>{whole(r.cumulative)}</td>
              <td>{whole(r.quantity)}</td>
              <td className="price">{priceText(r.price, scale)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="dl-muted">
        Bid depth {whole(ladder.bidDepth)} · ask depth {whole(ladder.askDepth)}{" "}
        · imbalance {ladder.imbalance === null ? "—" : share(ladder.imbalance)}{" "}
        · last {snapshot?.last ? priceText(snapshot.last, scale) : "—"}
      </p>
    </>
  );
}

function Tape({
  tape,
  until,
  names,
  scale,
}: {
  tape: Trade[];
  until: number;
  names: Map<number, string>;
  scale: number;
}) {
  const rows = tape.slice(Math.max(0, until - TAPE_ROWS), until).reverse();
  return (
    <div className="ms-tape">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Price</th>
            <th>Qty</th>
            <th>Side</th>
            <th>Buyer ← seller</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((t, i) => (
            <tr key={`${t.time_ms}-${t.buy_order}-${t.sell_order}-${i}`}>
              <td>{simTime(t.time_ms, true)}</td>
              <td>{priceText(t.price, scale)}</td>
              <td>{whole(t.quantity)}</td>
              <td>
                <span
                  className={`ms-side ${t.aggressor === 1 ? "buy" : t.aggressor === 2 ? "sell" : "auction"}`}
                >
                  {t.aggressor === 1
                    ? "buy"
                    : t.aggressor === 2
                      ? "sell"
                      : "auction"}
                </span>
              </td>
              <td>
                {names.get(t.buyer) ?? t.buyer} ←{" "}
                {names.get(t.seller) ?? t.seller}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length ? (
        <p className="dl-muted">No trade yet at this point.</p>
      ) : null}
      {until > TAPE_ROWS ? (
        <p className="dl-muted">
          The last {TAPE_ROWS} of {whole(until)} trades to the cursor.
        </p>
      ) : null}
    </div>
  );
}

/** The session's walk cost by size, from the displayed depth of each snapshot. */
function LiquidityCostTable({ cost }: { cost: LiquidityCost }) {
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  return (
    <div className="dl-table-wrap">
      <table
        className="dl-table"
        aria-label="Liquidity cost by size from displayed depth"
      >
        <caption className="dl-muted" style={{ textAlign: "left" }}>
          Liquidity cost by size: the mean cost of sweeping each quantity
          through a continuous-session snapshot&apos;s displayed levels, over
          the snapshots that can fill it (coverage). Mean displayed depth{" "}
          {whole(Math.round(cost.mean_depth ?? 0))} per side. Hidden quantity is
          not displayed, so real depth may be larger.
        </caption>
        <thead>
          <tr>
            <th>Size</th>
            <th>Share of depth</th>
            <th>Buy cost</th>
            <th>Buy coverage</th>
            <th>Sell cost</th>
            <th>Sell coverage</th>
          </tr>
        </thead>
        <tbody>
          {cost.points.map((p) => (
            <tr key={p.fraction}>
              <td>{whole(p.quantity)}</td>
              <td>{pct(p.fraction)}</td>
              <td>{bps(p.buy_cost_bps)}</td>
              <td>{pct(p.buy_coverage)}</td>
              <td>{bps(p.sell_cost_bps)}</td>
              <td>{pct(p.sell_coverage)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
