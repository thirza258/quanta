import { Button, DataTable, type Column } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { AsOfInput } from "@/features/data/components/AsOfInput";
import { DataBadge } from "@/features/data/components/DataBadge";
import {
  DatasetPicker,
  NoDataset,
  useChosenDataset,
} from "@/features/data/components/DatasetPicker";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  sectorSpan,
  storeRunRequest,
  universeNames,
} from "@/features/data/model/events";
import {
  asOfParam,
  formatInstant,
  VIEW_LABELS,
} from "@/features/data/model/labels";
import type {
  Observation,
  SectorClass,
  Security,
  StartedRun,
  View,
} from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { Play } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

/**
 * What was knowable at an instant: the securities and their tickers then, a
 * universe's members, each security's sector then, and the latest revision of
 * each fundamental published by then. Move the instant to watch revisions,
 * reclassifications and listings appear. A member can be sent to a research
 * run, which reads the universe as of the same instant.
 */
export default function PointInTime() {
  const { catalog } = useDataLab();
  const dataset = useChosenDataset(["security_store"]);
  const id = dataset?.id ?? "";
  const [asOf, setAsOf] = useState("2021-06-30T00:00");
  const [universe, setUniverse] = useState("");
  const [field, setField] = useState("");
  const as = asOfParam(asOf);
  const detail = useLoad(id ? () => dataApi.get(id) : null, `detail:${id}`);
  const universes = universeNames(detail.data);
  const u = universes.includes(universe) ? universe : (universes[0] ?? "");
  const securities = useLoad(
    id ? () => dataApi.securities(id, as) : null,
    `secs:${id}:${as ?? ""}`,
  );
  const members = useLoad(
    id && u ? () => dataApi.universe(id, u, as) : null,
    `members:${id}:${u}:${as ?? ""}`,
  );
  const observations = useLoad(
    id
      ? () => dataApi.observations(id, as, undefined, field || undefined)
      : null,
    `obs:${id}:${as ?? ""}:${field}`,
  );
  const sectors = useLoad(
    id ? () => dataApi.sectors(id, as) : null,
    `sectors:${id}:${as ?? ""}`,
  );
  if (catalog && !dataset) return <NoDataset />;
  const fields = [
    ...new Set((observations.data?.observations ?? []).map((o) => o.field)),
  ];
  const secColumns: Column<Security>[] = [
    {
      key: "ticker",
      header: "Ticker then",
      value: (s) => s.ticker ?? "",
      cell: (s) => s.ticker ?? "—",
    },
    { key: "name", header: "Name", value: (s) => s.name, cell: (s) => s.name },
    {
      key: "status",
      header: "Status",
      value: (s) => s.status,
      cell: (s) => s.status,
    },
    {
      key: "listed",
      header: "Listed",
      value: (s) => s.listed_on,
      cell: (s) => s.listed_on,
    },
    {
      key: "history",
      header: "Ticker history",
      cell: (s) =>
        s.tickers
          .map((t) => `${t.ticker} ${t.valid_from}→${t.valid_to ?? "…"}`)
          .join(", "),
      secondary: true,
    },
  ];
  const obsColumns: Column<Observation>[] = [
    {
      key: "security",
      header: "Security",
      value: (o) => o.security_id,
      cell: (o) => <span className="dl-mono">{o.security_id}</span>,
    },
    {
      key: "field",
      header: "Field",
      value: (o) => o.field,
      cell: (o) => o.field,
    },
    {
      key: "period",
      header: "Period",
      value: (o) => o.period,
      cell: (o) => o.period,
    },
    {
      key: "value",
      header: "Value",
      numeric: true,
      align: "right",
      value: (o) => o.value,
      cell: (o) => (o.value == null ? "—" : String(o.value)),
    },
    {
      key: "published",
      header: "Published",
      value: (o) => o.published_at,
      cell: (o) => formatInstant(o.published_at),
    },
    {
      key: "revision",
      header: "Revision",
      value: (o) => o.id,
      cell: (o) => <span className="dl-mono">{o.id.split("-").pop()}</span>,
      secondary: true,
    },
  ];
  const sectorColumns: Column<SectorClass>[] = [
    {
      key: "ticker",
      header: "Ticker then",
      value: (r) => r.ticker ?? "",
      cell: (r) => r.ticker ?? "—",
    },
    {
      key: "sector",
      header: "Sector",
      value: (r) => r.sector,
      cell: (r) => r.sector,
    },
    {
      key: "span",
      header: "In force",
      value: (r) => r.effective_from,
      cell: (r) => sectorSpan(r),
    },
    {
      key: "published",
      header: "Published",
      value: (r) => r.published_at,
      cell: (r) => formatInstant(r.published_at),
    },
    {
      key: "scheme",
      header: "Scheme",
      value: (r) => r.scheme,
      cell: (r) => <span className="dl-mono">{r.scheme}</span>,
      secondary: true,
    },
  ];
  const label = securities.data ?? observations.data;
  return (
    <>
      <div className="dl-toolbar">
        <DatasetPicker kinds={["security_store"]} />
        <AsOfInput value={asOf} onChange={setAsOf} />
        <label>
          Universe
          <select value={u} onChange={(e) => setUniverse(e.target.value)}>
            {universes.length ? null : <option value="">None</option>}
            {universes.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Field
          <select value={field} onChange={(e) => setField(e.target.value)}>
            <option value="">All</option>
            {fields.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
        </label>
      </div>
      {label ? (
        <div
          className="dl-actions"
          style={{ alignItems: "center", marginBottom: "var(--space-3)" }}
        >
          <DataBadge item={label} />
          <span className="dl-muted">
            Everything below was knowable at {formatInstant(label.as_of)}.
          </span>
        </div>
      ) : null}
      {securities.error || members.error || observations.error ? (
        <div className="dl-error" role="alert">
          {securities.error || members.error || observations.error}
        </div>
      ) : null}
      <div className="dl-two">
        <section>
          <h2 className="dl-muted">Securities known then</h2>
          {securities.data ? (
            <DataTable
              caption="Securities known at the instant"
              columns={secColumns}
              rows={securities.data.securities}
              rowKey={(s) => s.security_id}
              emptyTitle="No security known"
              emptyBody="Nothing was listed at this instant."
            />
          ) : (
            <Loading label="Loading securities…" />
          )}
        </section>
        <section className="dl-panel">
          <h2>
            {u || "Universe"} members ({members.data?.members.length ?? 0})
          </h2>
          {u ? (
            <ul className="dl-muted" style={{ margin: 0, paddingLeft: "1rem" }}>
              {(members.data?.members ?? []).map((m) => (
                <li key={m.security_id}>
                  {m.ticker ?? "—"} · {m.name ?? m.security_id}
                </li>
              ))}
            </ul>
          ) : (
            <p className="dl-muted">This dataset records no universe.</p>
          )}
        </section>
      </div>
      <h2 className="dl-muted" style={{ marginTop: "var(--space-4)" }}>
        Sectors in force and published by then
      </h2>
      {sectors.error ? (
        <div className="dl-error" role="alert">
          {sectors.error}
        </div>
      ) : sectors.data ? (
        <>
          {sectors.data.scheme_label ? (
            <p className="dl-muted">{sectors.data.scheme_label}</p>
          ) : null}
          <DataTable
            caption="Point-in-time sector classifications"
            columns={sectorColumns}
            rows={sectors.data.sectors}
            rowKey={(r) => r.id}
            exportName="point-in-time-sectors"
            emptyTitle="No sector known"
            emptyBody="This dataset has no sector classification in force and published by this instant."
          />
        </>
      ) : (
        <Loading label="Loading sectors…" />
      )}
      {id && u ? (
        <StoreRun
          datasetId={id}
          universe={u}
          asOf={as}
          members={members.data?.members ?? []}
        />
      ) : null}
      <h2 className="dl-muted" style={{ marginTop: "var(--space-4)" }}>
        Fundamentals: latest revision published by then
      </h2>
      {observations.data ? (
        <DataTable
          caption="Point-in-time observations"
          columns={obsColumns}
          rows={observations.data.observations}
          rowKey={(o) => o.id}
          exportName="point-in-time-observations"
          emptyTitle="No observation known"
          emptyBody="No fundamental was published by this instant."
        />
      ) : (
        <Loading label="Loading observations…" />
      )}
    </>
  );
}

const VIEWS = Object.keys(VIEW_LABELS) as View[];

/**
 * Start a research run on one member of the universe as of the instant. The
 * run reads an as-of snapshot of the universe and keeps the dataset's label
 * (synthetic, or user-supplied and unverified) in its provenance.
 */
function StoreRun({
  datasetId,
  universe,
  asOf,
  members,
}: {
  datasetId: string;
  universe: string;
  asOf: string | undefined;
  members: { security_id: string; ticker: string | null }[];
}) {
  const experiments = useLoad(() => dataApi.experiments(), "experiments");
  const [experiment, setExperiment] = useState("");
  const [member, setMember] = useState("");
  const [view, setView] = useState<View>("total_return");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [started, setStarted] = useState<StartedRun | null>(null);
  const list = experiments.data?.experiments ?? [];
  const experimentId = list.some((e) => e.id === experiment)
    ? experiment
    : (list[0]?.id ?? "");
  const securityId = members.some((m) => m.security_id === member)
    ? member
    : (members[0]?.security_id ?? "");

  async function start() {
    const request = storeRunRequest({
      experimentId,
      datasetId,
      universe,
      asOf,
      view,
      securityId,
    });
    setStarted(null);
    if (!request.ok) {
      setError(request.reason);
      return;
    }
    setBusy(true);
    setError("");
    try {
      setStarted(await dataApi.storeRun(request.experimentId, request.source));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      className="dl-panel"
      aria-label="Research run on this universe"
      style={{ marginTop: "var(--space-4)" }}
    >
      <h2>Research run on {universe} as of this instant</h2>
      <p className="dl-muted" style={{ marginTop: 0 }}>
        The run reads a snapshot of the universe as of the instant above and
        keeps this dataset&apos;s label in its provenance.
      </p>
      <div className="dl-form">
        <label>
          Experiment
          <select
            value={experimentId}
            onChange={(e) => setExperiment(e.target.value)}
          >
            {list.length ? null : <option value="">None yet</option>}
            {list.map((e) => (
              <option key={e.id} value={e.id}>
                #{e.number} {e.title}
              </option>
            ))}
          </select>
        </label>
        <label>
          Member
          <select
            value={securityId}
            onChange={(e) => setMember(e.target.value)}
          >
            {members.length ? null : <option value="">No member</option>}
            {members.map((m) => (
              <option key={m.security_id} value={m.security_id}>
                {m.ticker ?? m.security_id}
              </option>
            ))}
          </select>
        </label>
        <label>
          View
          <select
            value={view}
            onChange={(e) => setView(e.target.value as View)}
          >
            {VIEWS.map((name) => (
              <option key={name} value={name}>
                {VIEW_LABELS[name]}
              </option>
            ))}
          </select>
        </label>
        <div className="dl-wide">
          <Button
            size="sm"
            tone="primary"
            icon={<Play size={14} />}
            disabled={busy}
            onClick={() => void start()}
          >
            {busy ? "Starting…" : "Start research run"}
          </Button>
        </div>
      </div>
      {experiments.error ? (
        <div className="dl-error" role="alert">
          {experiments.error}
        </div>
      ) : null}
      {error ? (
        <div className="dl-error" role="alert">
          {error}
        </div>
      ) : null}
      {started ? (
        <div className="dl-notice info" role="status">
          Run #{started.number} started ({started.status}).{" "}
          <Link to={`/research/${encodeURIComponent(started.experiment_id)}`}>
            Open the experiment
          </Link>
        </div>
      ) : null}
      {!list.length && !experiments.error ? (
        <p className="dl-muted">
          <Link to="/research/new">Create an experiment</Link> first.
        </p>
      ) : null}
    </section>
  );
}
