import { LabJobProgress } from "@/features/labs/components/LabJobProgress";
import { useUrlFilter } from "@/features/labs/components/useUrlFilter";
import { LabSessionActions } from "@/features/labs/session/LabSession";
import type { LabJob } from "@/features/labs/api/jobs";
import {
  DataTable,
  PageHeader,
  StatusBadge,
  type Column,
} from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import { LabExercisesLink } from "@/features/labs/components/LabExercisesLink";
import { marketApi, SimulationRefused } from "@/features/marketsim/api/client";
import {
  RefusalBox,
  SimulatedNotice,
} from "@/features/marketsim/components/bits";
import { ConfigEditor } from "@/features/marketsim/components/ConfigEditor";
import { priceText, whole } from "@/features/marketsim/model/format";
import type {
  Refusal,
  SimConfig,
  SimulationSummary,
} from "@/features/marketsim/model/types";
import { instant, shortId } from "@/features/risk/model/format";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

/** Every stored simulation, and the form that runs a new one. */
export default function SimulationsPage() {
  const filter = useUrlFilter("q");
  const navigate = useNavigate();
  const defaults = useLoad(() => marketApi.defaults(), "defaults");
  const list = useLoad(() => marketApi.list(), "simulations");
  const [config, setConfig] = useState<SimConfig | null>(null);
  const [running, setRunning] = useState(false);
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const [failure, setFailure] = useState("");
  const [job, setJob] = useState<LabJob | null>(null);
  const editing =
    config ?? (defaults.data ? structuredClone(defaults.data.config) : null);
  const scale = editing?.market.price_scale ?? 100;
  const rows = list.data ?? [];

  async function run() {
    if (!editing) return;
    setRunning(true);
    setRefusal(null);
    setFailure("");
    try {
      const created = await marketApi.create(editing, setJob);
      navigate(`/simulator/markets/${created.id}`);
    } catch (error) {
      if (error instanceof SimulationRefused) setRefusal(error.refusal);
      else setFailure((error as Error).message);
    } finally {
      setRunning(false);
      setJob(null);
    }
  }

  const columns: Column<SimulationSummary>[] = [
    {
      key: "created",
      header: "Run",
      value: (s) => s.created_at,
      cell: (s) => (
        <Link className="dl-link" to={`/simulator/markets/${s.id}`}>
          {instant(s.created_at)}
        </Link>
      ),
    },
    {
      key: "id",
      header: "Id",
      value: (s) => s.id,
      cell: (s) => <span className="dl-hash">{shortId(s.id)}</span>,
      secondary: true,
    },
    {
      key: "seed",
      header: "Seed",
      align: "right",
      value: (s) => s.seed,
      cell: (s) => s.seed,
    },
    {
      key: "agents",
      header: "Agents",
      align: "right",
      value: (s) => s.headline.agents,
      cell: (s) => s.headline.agents,
    },
    {
      key: "events",
      header: "Events",
      align: "right",
      value: (s) => s.headline.events,
      cell: (s) => whole(s.headline.events),
    },
    {
      key: "trades",
      header: "Trades",
      align: "right",
      value: (s) => s.headline.trades,
      cell: (s) => whole(s.headline.trades),
    },
    {
      key: "volume",
      header: "Volume",
      align: "right",
      value: (s) => s.headline.volume,
      cell: (s) => whole(s.headline.volume),
    },
    {
      key: "vwap",
      header: "VWAP",
      align: "right",
      value: (s) => s.headline.vwap,
      cell: (s) => priceText(s.headline.vwap, scale),
    },
    {
      key: "auctions",
      header: "Auctions",
      align: "right",
      value: (s) => s.headline.auctions,
      cell: (s) => s.headline.auctions,
      secondary: true,
    },
    {
      key: "stopped",
      header: "Ended",
      value: (s) => (s.stopped ? s.stopped.code : 0),
      cell: (s) =>
        s.stopped ? (
          <span title={s.stopped.detail}>
            <StatusBadge tone="warning" symbol="!">
              {s.stopped.reason} {s.stopped.code}
            </StatusBadge>
          </span>
        ) : (
          <StatusBadge tone="positive" symbol="✓">
            session end
          </StatusBadge>
        ),
    },
  ];

  return (
    <>
      <PageHeader
        eyebrow="Research platform · Trading Simulator"
        title="Market Simulator"
        subtitle="Simulated participants trading on a simulated order book: makers, execution algorithms, momentum, mean reversion and retail flow, with call auctions, halts and volatility interruptions. Runs are deterministic from their seed and stored as a tape you replay here."
        actions={
          <div className="lab-head-actions">
            <LabSessionActions />
            <LabExercisesLink lab="market-simulator" />
            <Link className="text-link" to="/simulator/markets/compare">
              Compare two simulations
            </Link>
          </div>
        }
      />
      <SimulatedNotice label={defaults.data?.label} />
      <section className="dl-panel">
        <h2>Stored simulations</h2>
        {list.loading && !list.data ? (
          <Loading label="Loading simulations…" />
        ) : null}
        {list.error ? (
          <div className="dl-error" role="alert">
            {list.error}
          </div>
        ) : null}
        <DataTable
          caption="Stored market simulations"
          columns={columns}
          rows={rows}
          rowKey={(s) => s.id}
          initialSort={{ key: "created", direction: "desc" }}
          emptyTitle="No simulation yet"
          emptyBody="Configure one below and run it."
          filterable
          {...filter}
        />
        {defaults.data ? (
          <p className="dl-muted" style={{ marginBottom: 0 }}>
            {rows.length} of at most{" "}
            {defaults.data.limits.simulations_per_owner}
            {defaults.data.limits.simulations_per_guest !== undefined
              ? ` (${defaults.data.limits.simulations_per_guest} for a guest)`
              : ""}{" "}
            stored.
          </p>
        ) : null}
      </section>
      <h2
        style={{
          fontSize: "var(--text-lg)",
          margin: "var(--space-4) 0 var(--space-2)",
        }}
      >
        New simulation
      </h2>
      {refusal && defaults.data ? (
        <RefusalBox
          refusal={refusal}
          codes={defaults.data.codes}
          note="Refused by the server before the run; nothing was stored."
        />
      ) : null}
      {failure ? (
        <div className="dl-error" role="alert">
          {failure}
        </div>
      ) : null}
      {defaults.error ? (
        <div className="dl-error" role="alert">
          {defaults.error}
        </div>
      ) : null}
      {defaults.data && editing ? (
        <ConfigEditor
          defaults={defaults.data}
          config={editing}
          onChange={setConfig}
          onRun={run}
          running={running}
        />
      ) : defaults.loading ? (
        <Loading label="Loading the defaults and limits…" />
      ) : null}
      {job ? <LabJobProgress job={job} /> : null}
    </>
  );
}
