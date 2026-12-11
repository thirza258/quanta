// The Streaming Monitor (PRD §8.3, §8.2E): the owner's stream runs, and for one run
// what each stage did, how the queues moved over virtual time, which events were
// dead-lettered or late, and what the sinks wrote.
import { DownloadArtifact } from "@/features/labs/components/DownloadArtifact";
import { useUrlFilter } from "@/features/labs/components/useUrlFilter";
import { Button, DataTable, Metric, type Column } from "@/design-system";
import { streamsApi } from "@/features/data/api/client";
import { useLoad } from "@/features/data/hooks/useLoad";
import { formatInstant, shortHash } from "@/features/data/model/labels";
import {
  DRAFT_KEY,
  specText,
  stopText,
  timelineRows,
  type DeadLetter,
  type LateEvent,
  type StageMetrics,
  type StreamRunDetail,
  type StreamRunSummary,
} from "@/features/data/model/streams";
import type { LabJob } from "@/features/labs/api/jobs";
import { LabJobProgress } from "@/features/labs/components/LabJobProgress";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const count = (n: number) => n.toLocaleString();

const runColumns: Column<StreamRunSummary>[] = [
  {
    key: "created",
    header: "Run",
    cell: (run) => (
      <Link to={`/data-lab/streams?run=${encodeURIComponent(run.id)}`}>
        {run.title || formatInstant(run.created_at)}
      </Link>
    ),
    value: (run) => run.created_at,
  },
  {
    key: "source",
    header: "Source",
    cell: (run) => run.source.type,
    value: (run) => run.source.type,
  },
  {
    key: "data",
    header: "Data",
    cell: (run) => (run.simulated ? "Synthetic" : "User-supplied"),
    value: (run) => (run.simulated ? "Synthetic" : "User-supplied"),
    secondary: true,
  },
  {
    key: "read",
    header: "Read",
    cell: (run) => count(run.headline.read),
    value: (run) => run.headline.read,
    numeric: true,
  },
  {
    key: "dead",
    header: "Dead letters",
    cell: (run) => count(run.headline.dead_letters),
    value: (run) => run.headline.dead_letters,
    numeric: true,
  },
  {
    key: "late",
    header: "Late",
    cell: (run) => count(run.headline.late_events),
    value: (run) => run.headline.late_events,
    numeric: true,
    secondary: true,
  },
  {
    key: "stop",
    header: "Ended",
    cell: (run) =>
      run.status === "completed" ? "Completed" : (run.stop_reason ?? "Stopped"),
    value: (run) => run.stop_reason ?? run.status,
    secondary: true,
  },
];

const stageColumns: Column<StageMetrics>[] = [
  {
    key: "id",
    header: "Stage",
    cell: (s) => <code>{s.id}</code>,
    value: (s) => s.id,
  },
  {
    key: "type",
    header: "Type",
    cell: (s) => s.type,
    value: (s) => s.type,
    secondary: true,
  },
  {
    key: "in",
    header: "Received",
    cell: (s) => count(s.received),
    value: (s) => s.received,
    numeric: true,
  },
  {
    key: "out",
    header: "Emitted",
    cell: (s) => count(s.emitted),
    value: (s) => s.emitted,
    numeric: true,
  },
  {
    key: "dead",
    header: "Dead letters",
    cell: (s) => count(s.dead_letters),
    value: (s) => s.dead_letters,
    numeric: true,
  },
  {
    key: "shed",
    header: "Shed",
    cell: (s) => count(s.shed),
    value: (s) => s.shed,
    numeric: true,
  },
  {
    key: "dup",
    header: "Duplicates",
    cell: (s) => count(s.duplicates),
    value: (s) => s.duplicates,
    numeric: true,
    secondary: true,
  },
  {
    key: "retry",
    header: "Retries",
    cell: (s) => count(s.retries),
    value: (s) => s.retries,
    numeric: true,
    secondary: true,
  },
  {
    key: "late",
    header: "Late kept / dropped",
    cell: (s) => `${count(s.late_accepted)} / ${count(s.late_dropped)}`,
    value: (s) => s.late_accepted + s.late_dropped,
    numeric: true,
    secondary: true,
  },
  {
    key: "queue",
    header: "Peak queue",
    cell: (s) => count(s.queue_depth_max),
    value: (s) => s.queue_depth_max,
    numeric: true,
  },
  {
    key: "lag",
    header: "Lag p95 (ms)",
    cell: (s) =>
      s.lag_ms.p95 === null ? "—" : count(Math.round(s.lag_ms.p95)),
    value: (s) => s.lag_ms.p95,
    numeric: true,
    secondary: true,
  },
  {
    key: "rate",
    header: "Events/s",
    cell: (s) => s.throughput_per_s.toFixed(1),
    value: (s) => s.throughput_per_s,
    numeric: true,
    secondary: true,
  },
];

const deadColumns: Column<DeadLetter>[] = [
  {
    key: "stage",
    header: "Stage",
    cell: (d) => <code>{d.stage}</code>,
    value: (d) => d.stage,
  },
  {
    key: "reason",
    header: "Reason",
    cell: (d) => d.reason,
    value: (d) => d.reason,
  },
  {
    key: "event",
    header: "Event",
    cell: (d) => d.event_id ?? "—",
    value: (d) => d.event_id,
    secondary: true,
  },
  {
    key: "message",
    header: "Message",
    cell: (d) => d.message,
    value: (d) => d.message,
  },
  {
    key: "attempts",
    header: "Attempts",
    cell: (d) => d.attempts,
    value: (d) => d.attempts,
    numeric: true,
    secondary: true,
  },
];

const lateColumns: Column<LateEvent>[] = [
  {
    key: "stage",
    header: "Stage",
    cell: (e) => <code>{e.stage}</code>,
    value: (e) => e.stage,
  },
  {
    key: "event",
    header: "Event",
    cell: (e) => e.event_id ?? "—",
    value: (e) => e.event_id,
  },
  {
    key: "late",
    header: "Late by (ms)",
    cell: (e) => count(e.lateness_ms),
    value: (e) => e.lateness_ms,
    numeric: true,
  },
  {
    key: "at",
    header: "Arrived (virtual s)",
    cell: (e) => (e.at_ms / 1000).toFixed(1),
    value: (e) => e.at_ms,
    numeric: true,
    secondary: true,
  },
];

export default function Streams() {
  const runFilter = useUrlFilter("runs");
  const [params, setParams] = useSearchParams();
  const runId = params.get("run") ?? "";
  const runs = useLoad(() => streamsApi.runs(), "stream-runs");
  const detail = useLoad(
    runId ? () => streamsApi.run(runId) : null,
    `stream-run:${runId}`,
  );

  return (
    <>
      <p className="dl-muted">
        Each run of a pipeline is kept with its specification, per-stage
        metrics, a timeline in virtual time, its dead letters and late events,
        and what its sinks wrote.{" "}
        <Link to="/data-lab/pipelines">Design a pipeline</Link>.
      </p>
      {runs.error ? <div className="dl-error">{runs.error}</div> : null}
      {!runs.data ? (
        <Loading label="Loading stream runs…" />
      ) : (
        <DataTable
          caption="Stream runs"
          columns={runColumns}
          rows={runs.data.runs}
          rowKey={(run) => run.id}
          emptyTitle="No stream runs yet"
          emptyBody="Run a pipeline from the Pipeline designer; its runs appear here."
          exportName="stream-runs"
          filterable
          {...runFilter}
        />
      )}
      {runId ? (
        detail.error ? (
          <div className="dl-error">{detail.error}</div>
        ) : !detail.data ? (
          <Loading label="Loading the run…" />
        ) : (
          <RunDetail
            run={detail.data}
            onDeleted={() => {
              setParams(new URLSearchParams(), { replace: true });
              runs.reload();
            }}
          />
        )
      ) : null}
    </>
  );
}

function RunDetail({
  run,
  onDeleted,
}: {
  run: StreamRunDetail;
  onDeleted: () => void;
}) {
  const navigate = useNavigate();
  const deadFilter = useUrlFilter("dead");
  const [job, setJob] = useState<LabJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const document = run.document;
  const rows = timelineRows(document.timeline);
  const dataset = run.outputs.dataset;
  const simulators = Object.entries(run.outputs.simulations);

  function openInDesigner() {
    try {
      localStorage.setItem(DRAFT_KEY, specText(document.spec));
    } catch {
      // The designer opens with its own draft instead.
    }
    navigate("/data-lab/pipelines");
  }

  async function simulate(sink: string) {
    setBusy(true);
    setFailure("");
    try {
      const made = await streamsApi.simulate(run.id, sink, setJob);
      navigate(`/simulator/markets/${encodeURIComponent(made.id)}`);
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy(false);
      setJob(null);
    }
  }

  async function remove() {
    setBusy(true);
    setFailure("");
    try {
      await streamsApi.remove(run.id);
      onDeleted();
    } catch (error) {
      setFailure((error as Error).message);
      setBusy(false);
    }
  }

  return (
    <section className="dl-panel" aria-labelledby="dl-run-title">
      <h2 id="dl-run-title" className="dl-plain">
        {run.title || `Run of ${formatInstant(run.created_at)}`}
      </h2>
      <div className={`dl-notice${run.simulated ? "" : " info"}`} role="note">
        {run.label}
      </div>
      <div className="dl-grid">
        <Metric label="Source events read" value={count(run.headline.read)} />
        <Metric label="Dead letters" value={count(run.headline.dead_letters)} />
        <Metric label="Late events" value={count(run.headline.late_events)} />
        <Metric
          label="Virtual time"
          value={`${(run.headline.virtual_ms / 1000).toFixed(1)} s`}
        />
        <Metric
          label="Wall time"
          value={`${count(Math.round(document.wall_ms))} ms`}
        />
      </div>
      <dl className="dl-kv">
        <dt>Ended</dt>
        <dd>{stopText(run)}</dd>
        <dt>Run digest</dt>
        <dd className="dl-hash">{shortHash(run.digests.run_sha256)}</dd>
        <dt>Specification</dt>
        <dd className="dl-hash">{shortHash(run.spec_sha256)}</dd>
        {run.source.dataset ? (
          <>
            <dt>Replayed</dt>
            <dd>
              <Link
                to={`/data-lab/versions?dataset=${encodeURIComponent(run.source.dataset.dataset_id)}`}
              >
                {run.source.dataset.name} v{run.source.dataset.number}
              </Link>
            </dd>
          </>
        ) : null}
        {dataset ? (
          <>
            <dt>Wrote</dt>
            <dd>
              <Link
                to={`/data-lab/versions?dataset=${encodeURIComponent(dataset.dataset_id)}`}
              >
                version {dataset.number}
              </Link>
              {dataset.unchanged
                ? " (same content as that version: nothing new written)"
                : ""}
              {` · ${count(dataset.rollup.daily_bars ?? 0)} daily bars`}
            </dd>
          </>
        ) : null}
        {run.outputs.dataset_skipped ? (
          <>
            <dt>Dataset sink</dt>
            <dd>No bar reached it, so no version was written.</dd>
          </>
        ) : null}
      </dl>
      <div className="dl-actions">
        <Button size="sm" onClick={openInDesigner}>
          Open in designer
        </Button>
        {simulators.map(([sink, ready]) => (
          <Button
            key={sink}
            size="sm"
            tone="primary"
            disabled={busy || !ready.ready}
            onClick={() => void simulate(sink)}
          >
            {simulators.length > 1
              ? `Run ${sink} in the market simulator`
              : "Run in market simulator"}
          </Button>
        ))}
        <DownloadArtifact id={run.id} what="stream run" />
        <Button
          size="sm"
          tone="danger"
          disabled={busy}
          onClick={() => void remove()}
        >
          Delete run
        </Button>
      </div>
      {job ? <LabJobProgress job={job} /> : null}
      {failure ? <div className="dl-error">{failure}</div> : null}

      <h2>Timeline</h2>
      {rows.length ? (
        <div className="dl-chart" style={{ height: 220 }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={rows}
              title="Stream timeline"
              desc="Events emitted by the source, processed by all stages, and queued, over virtual time"
              margin={{ top: 6, right: 24, bottom: 0, left: 0 }}
            >
              <CartesianGrid vertical={false} stroke="var(--border)" />
              <XAxis
                dataKey="t"
                tickFormatter={(value) => `${value}s`}
                tick={{ fontSize: 11, fill: "var(--muted)" }}
                minTickGap={40}
              />
              <YAxis tick={{ fontSize: 11, fill: "var(--muted)" }} width={48} />
              <Tooltip labelFormatter={(value) => `${value} s (virtual)`} />
              <Legend />
              <Line
                dataKey="emitted"
                name="Emitted by the source"
                stroke="var(--primary)"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                dataKey="processed"
                name="Processed"
                stroke="var(--positive)"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                dataKey="queued"
                name="Queued"
                stroke="var(--warning)"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                dataKey="dead_letters"
                name="Dead letters"
                stroke="var(--negative)"
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="dl-muted">No timeline point was recorded.</p>
      )}

      <h2>Stages</h2>
      <DataTable
        caption="Stages"
        columns={stageColumns}
        rows={document.stages}
        rowKey={(stage) => stage.id}
        exportName={`stream-${run.id}-stages`}
      />
      <h2>Dead letters</h2>
      <DataTable
        caption={`Dead letters (${count(document.dead_letters.total)}; ${count(document.dead_letters.kept)} kept)`}
        columns={deadColumns}
        rows={document.dead_letters.items}
        rowKey={(item) => `${item.stage}-${item.seq}`}
        emptyTitle="No dead letters"
        exportName={`stream-${run.id}-dead-letters`}
        filterable
        {...deadFilter}
      />
      <h2>Late events</h2>
      <DataTable
        caption={`Late events beyond the allowed lateness (${count(document.late_events.total)}; ${count(document.late_events.kept)} kept)`}
        columns={lateColumns}
        rows={document.late_events.items}
        rowKey={(item) => `${item.stage}-${item.seq}`}
        emptyTitle="No late events"
        exportName={`stream-${run.id}-late`}
      />
    </section>
  );
}
