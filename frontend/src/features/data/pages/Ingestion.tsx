import { LabJobProgress } from "@/features/labs/components/LabJobProgress";
import type { LabJob } from "@/features/labs/api/jobs";
import { Button, DataTable, StatusBadge, type Column } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { DataBadge } from "@/features/data/components/DataBadge";
import { UsagePanel } from "@/features/data/components/UsagePanel";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  formatBytes,
  formatInstant,
  jobTone,
  shortHash,
} from "@/features/data/model/labels";
import {
  FORMAT_LABELS,
  INGEST_KINDS,
  TABLE_NAME,
  formatOf,
  isDatabase,
  needsDataset,
  refusedFile,
} from "@/features/data/model/events";
import type {
  DeadLetter,
  IngestionJob,
  IngestKind,
  IngestOptions,
} from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { RotateCcw, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";

/** Upload a CSV, Parquet or SQLite file through the adapter; jobs, resumes and dead
 * letters. */
export default function Ingestion() {
  const { catalog, reloadCatalog } = useDataLab();
  const file = useRef<HTMLInputElement>(null);
  const [kind, setKind] = useState<IngestKind>("bars");
  const [target, setTarget] = useState<"new" | string>("new");
  const [name, setName] = useState("");
  const [symbol, setSymbol] = useState("");
  const [timezone, setTimezone] = useState("");
  const [delimiter, setDelimiter] = useState(",");
  const [table, setTable] = useState("");
  const [rateUnit, setRateUnit] = useState<"percent" | "decimal" | "bps">(
    "percent",
  );
  const [columns, setColumns] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [queued, setQueued] = useState<LabJob | null>(null);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [selected, setSelected] = useState("");
  const jobs = useLoad(() => dataApi.jobs(), `jobs:${refresh}`);
  const userDatasets = (catalog?.datasets ?? []).filter(
    (d) => d.origin === "user_supplied" && d.kind === "security_store",
  );
  // Actions and statements go into an uploaded dataset, never a new one.
  const into =
    needsDataset(kind) && target === "new"
      ? (userDatasets[0]?.id ?? "")
      : target;

  async function act(action: () => Promise<IngestionJob | null>) {
    setBusy(true);
    setError("");
    try {
      const job = await action();
      if (job) setSelected(job.id);
      setRefresh((n) => n + 1);
      reloadCatalog();
    } catch (e) {
      setError((e as Error).message);
      setRefresh((n) => n + 1);
    } finally {
      setBusy(false);
      setQueued(null);
    }
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const chosen = file.current?.files?.[0];
    if (!chosen) {
      setError("Choose a CSV, Parquet or SQLite file first.");
      return;
    }
    if (!into) {
      setError(
        "Upload bars first: actions and statements go into an uploaded dataset.",
      );
      return;
    }
    const refused = refusedFile(chosen.name);
    if (refused) {
      setError(refused);
      return;
    }
    const format = formatOf(chosen.name);
    if (isDatabase(format) && !TABLE_NAME.test(table.trim())) {
      setError(
        `A ${FORMAT_LABELS[format]} file is read from one table: give its name (letters, digits and _).`,
      );
      return;
    }
    const fields = INGEST_KINDS[kind].fields;
    const mapped = Object.fromEntries(
      Object.entries(columns).filter(
        ([f, v]) => v.trim() && fields.includes(f),
      ),
    );
    const options: IngestOptions = {
      format,
      kind: kind === "bars" ? undefined : kind,
      filename: chosen.name,
      ...(into === "new"
        ? { name: name.trim() || chosen.name }
        : { dataset_id: into }),
      symbol: symbol.trim() || undefined,
      timezone: timezone.trim() || undefined,
      delimiter: format === "csv" && delimiter !== "," ? delimiter : undefined,
      table: isDatabase(format) ? table.trim() : undefined,
      rate_unit: kind === "rates" ? rateUnit : undefined,
      columns: mapped,
    };
    void act(() => dataApi.upload(chosen, options, undefined, setQueued));
  }

  const list = jobs.data?.jobs ?? [];
  const job = list.find((j) => j.id === selected) ?? null;
  const columnsOf: Column<IngestionJob>[] = [
    {
      key: "state",
      header: "State",
      value: (j) => j.state,
      cell: (j) => (
        <StatusBadge tone={jobTone(j.state)}>
          {j.state}
          {j.resumable && j.state !== "completed" ? " · resumable" : ""}
        </StatusBadge>
      ),
    },
    {
      key: "source",
      header: "Source",
      value: (j) => j.source.name,
      cell: (j) => (
        <button
          type="button"
          className="dl-link"
          onClick={() => setSelected(j.id)}
        >
          {j.source.filename ?? j.source.url ?? j.source.name}
        </button>
      ),
    },
    {
      key: "format",
      header: "Format",
      value: (j) => j.format,
      cell: (j) =>
        `${FORMAT_LABELS[j.format] ?? j.format}${j.kind && j.kind !== "bars" ? ` · ${j.kind}` : ""}`,
    },
    {
      key: "accepted",
      header: "Accepted",
      numeric: true,
      align: "right",
      value: (j) => j.stats.accepted,
      cell: (j) => j.stats.accepted.toLocaleString("en-US"),
    },
    {
      key: "dead",
      header: "Dead letters",
      numeric: true,
      align: "right",
      value: (j) => j.stats.dead_letters,
      cell: (j) => j.stats.dead_letters.toLocaleString("en-US"),
    },
    {
      key: "version",
      header: "Version",
      value: (j) => j.version?.number ?? 0,
      cell: (j) =>
        j.version && j.dataset_id ? (
          <Link
            to={`/data-lab/versions?dataset=${encodeURIComponent(j.dataset_id)}`}
          >
            v{j.version.number}
            {j.unchanged ? " (unchanged)" : ""}
          </Link>
        ) : (
          "—"
        ),
    },
    {
      key: "created",
      header: "Started",
      value: (j) => j.created_at,
      cell: (j) => formatInstant(j.created_at),
      secondary: true,
    },
  ];

  return (
    <>
      <div className="dl-two">
        <form className="dl-panel" onSubmit={submit} aria-label="Upload a file">
          <h2>Upload</h2>
          <p className="dl-muted" style={{ marginTop: 0 }}>
            {INGEST_KINDS[kind].help} Times need a zone (or set one); rows that
            fail validation become dead letters with a reason. Uploaded data is
            labelled user-supplied, never verified history.
          </p>
          <div className="dl-form">
            <label>
              The file holds
              <select
                value={kind}
                onChange={(e) => setKind(e.target.value as IngestKind)}
              >
                {(Object.keys(INGEST_KINDS) as IngestKind[]).map((k) => (
                  <option key={k} value={k}>
                    {INGEST_KINDS[k].label}
                  </option>
                ))}
              </select>
            </label>
            {kind === "rates" ? (
              <label>
                Rate values are in
                <select
                  value={rateUnit}
                  onChange={(e) =>
                    setRateUnit(e.target.value as "percent" | "decimal" | "bps")
                  }
                >
                  <option value="percent">Percent (5.25)</option>
                  <option value="decimal">Decimals (0.0525)</option>
                  <option value="bps">Basis points (525)</option>
                </select>
              </label>
            ) : null}
            <label className="dl-wide">
              File (CSV, Parquet or SQLite)
              <input
                ref={file}
                type="file"
                accept=".csv,.txt,.parquet,.sqlite,.sqlite3,.db,text/csv"
                required
              />
            </label>
            <label>
              Table (SQLite files)
              <input
                value={table}
                maxLength={64}
                placeholder="prices"
                onChange={(e) => setTable(e.target.value)}
              />
            </label>
            <label>
              Into
              <select value={into} onChange={(e) => setTarget(e.target.value)}>
                {needsDataset(kind) ? (
                  userDatasets.length ? null : (
                    <option value="">No uploaded dataset yet</option>
                  )
                ) : (
                  <option value="new">A new dataset</option>
                )}
                {userDatasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    New version of {d.name}
                  </option>
                ))}
              </select>
            </label>
            {into === "new" ? (
              <label>
                Name
                <input
                  value={name}
                  maxLength={120}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
            ) : null}
            <label>
              Symbol (single-symbol files)
              <input
                value={symbol}
                maxLength={40}
                onChange={(e) => setSymbol(e.target.value)}
              />
            </label>
            <label>
              Time zone of naive times
              <input
                value={timezone}
                placeholder="UTC or America/New_York"
                onChange={(e) => setTimezone(e.target.value)}
              />
            </label>
            <label>
              CSV delimiter
              <select
                value={delimiter}
                onChange={(e) => setDelimiter(e.target.value)}
              >
                <option value=",">Comma</option>
                <option value=";">Semicolon</option>
                <option value={"\t"}>Tab</option>
                <option value="|">Pipe</option>
              </select>
            </label>
            <details className="dl-wide">
              <summary className="dl-muted">
                Column mapping (when headers differ)
              </summary>
              <div className="dl-form" style={{ marginTop: "var(--space-2)" }}>
                {INGEST_KINDS[kind].fields.map((field) => (
                  <label key={field}>
                    {field}
                    <input
                      value={columns[field] ?? ""}
                      placeholder={field}
                      onChange={(e) =>
                        setColumns({ ...columns, [field]: e.target.value })
                      }
                    />
                  </label>
                ))}
              </div>
            </details>
            <div className="dl-wide">
              <Button
                tone="primary"
                size="sm"
                type="submit"
                icon={<Upload size={15} />}
                disabled={busy}
              >
                {busy ? "Ingesting…" : "Ingest"}
              </Button>
            </div>
          </div>
          {queued ? <LabJobProgress job={queued} /> : null}
          {error ? (
            <div className="dl-error" role="alert">
              {error}
            </div>
          ) : null}
        </form>
        <UsagePanel refresh={String(refresh)} />
      </div>
      <div className="dl-toolbar" style={{ marginTop: "var(--space-4)" }}>
        <strong style={{ flex: 1 }}>Ingestion jobs</strong>
        <Button
          size="sm"
          tone="ghost"
          icon={<RotateCcw size={14} />}
          onClick={() => setRefresh((n) => n + 1)}
        >
          Refresh
        </Button>
      </div>
      {jobs.error ? <div className="dl-error">{jobs.error}</div> : null}
      {jobs.data ? (
        <DataTable
          caption="Ingestion jobs"
          columns={columnsOf}
          rows={list}
          rowKey={(j) => j.id}
          emptyTitle="No ingestion yet"
          emptyBody="Upload a CSV, Parquet or SQLite file above. Each run is kept with its statistics and dead letters."
        />
      ) : (
        <Loading label="Loading jobs…" />
      )}
      {job ? (
        <JobDetail
          job={job}
          busy={busy}
          onResume={() => void act(() => dataApi.resume(job.id, setQueued))}
          onDelete={() => {
            if (!window.confirm("Delete this job record and its staged files?"))
              return;
            void act(async () => {
              await dataApi.deleteJob(job.id);
              setSelected("");
              return null;
            });
          }}
        />
      ) : null}
    </>
  );
}

function JobDetail({
  job,
  busy,
  onResume,
  onDelete,
}: {
  job: IngestionJob;
  busy: boolean;
  onResume: () => void;
  onDelete: () => void;
}) {
  const [offset, setOffset] = useState(0);
  const limit = 50;
  const dead = useLoad(
    () => dataApi.deadLetters(job.id, offset, limit),
    `dead:${job.id}:${offset}:${job.updated_at ?? ""}`,
  );
  const s = job.stats;
  const columns: Column<DeadLetter>[] = [
    {
      key: "row",
      header: "Row",
      numeric: true,
      align: "right",
      value: (d) => d.row,
      cell: (d) => d.row,
    },
    {
      key: "reason",
      header: "Reason",
      value: (d) => d.reason,
      cell: (d) => (
        <StatusBadge tone="negative" symbol="✕">
          {d.reason.replace(/_/g, " ")}
        </StatusBadge>
      ),
    },
    {
      key: "message",
      header: "Message",
      value: (d) => d.message,
      cell: (d) => d.message,
    },
    {
      key: "record",
      header: "Record",
      cell: (d) => <code className="dl-mono">{JSON.stringify(d.record)}</code>,
    },
  ];
  const resumable =
    job.resumable && (job.state === "failed" || job.state === "paused");
  return (
    <section
      className="dl-panel"
      style={{ marginTop: "var(--space-4)" }}
      aria-label="Job detail"
    >
      <div
        className="dl-actions"
        style={{ alignItems: "center", marginBottom: "var(--space-2)" }}
      >
        <h2 className="dl-plain" style={{ margin: 0, flex: 1 }}>
          Job {job.id.slice(0, 8)}
        </h2>
        <DataBadge item={job} />
        {resumable ? (
          <Button size="sm" tone="primary" disabled={busy} onClick={onResume}>
            Resume from page {job.checkpoint.pages_done + 1}
          </Button>
        ) : null}
        <Button
          size="sm"
          tone="danger"
          disabled={busy || job.state === "running"}
          onClick={onDelete}
        >
          Delete job
        </Button>
      </div>
      {job.error ? <div className="dl-error">{job.error}</div> : null}
      <div className="dl-grid">
        <Stat label="Rows read" value={s.rows_read} />
        <Stat label="Accepted" value={s.accepted} />
        <Stat label="Dead letters" value={s.dead_letters} />
        <Stat label="Duplicates dropped" value={s.duplicates_dropped} />
        <Stat label="Conflicts" value={s.conflicts} />
        <Stat label="Out of order" value={s.out_of_order} />
        <Stat label="Converted to UTC" value={s.converted} />
        <Stat label="Retries" value={s.retries} />
      </div>
      <dl className="dl-kv">
        <dt>Source</dt>
        <dd>
          {job.source.name} · {formatBytes(job.source.size)} ·{" "}
          <span className="dl-hash">{shortHash(job.source.sha256, 16)}</span>
        </dd>
        <dt>Checkpoint</dt>
        <dd>
          {job.checkpoint.pages_done} page(s), {job.checkpoint.rows_read} rows ·
          attempt {job.attempts}
        </dd>
        <dt>Settings</dt>
        <dd className="dl-mono">{JSON.stringify(job.settings)}</dd>
      </dl>
      <h2 style={{ marginTop: "var(--space-4)" }}>Dead letters</h2>
      {dead.error ? <div className="dl-error">{dead.error}</div> : null}
      {dead.data ? (
        <>
          {Object.keys(dead.data.counts).length ? (
            <div
              className="dl-actions"
              style={{ marginBottom: "var(--space-2)" }}
            >
              {Object.entries(dead.data.counts).map(([reason, n]) => (
                <span
                  key={reason}
                  className="dl-muted"
                  title={dead.data?.reasons[reason]}
                >
                  {reason.replace(/_/g, " ")}: {n}
                </span>
              ))}
            </div>
          ) : null}
          <DataTable
            caption="Rejected rows with reasons"
            columns={columns}
            rows={dead.data.dead_letters}
            rowKey={(d) => `${d.row}:${d.reason}`}
            emptyTitle="No dead letter"
            emptyBody="Every row read so far was accepted."
          />
          {dead.data.total > limit ? (
            <div className="dl-pager">
              <span>
                {offset + 1}–{Math.min(offset + limit, dead.data.total)} of{" "}
                {dead.data.total}
              </span>
              <span className="dl-actions">
                <Button
                  size="sm"
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - limit))}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  disabled={offset + limit >= dead.data.total}
                  onClick={() => setOffset(offset + limit)}
                >
                  Next
                </Button>
              </span>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="dl-muted">{label}</div>
      <div
        style={{
          fontWeight: "var(--weight-numeric)",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {value.toLocaleString("en-US")}
      </div>
    </div>
  );
}
