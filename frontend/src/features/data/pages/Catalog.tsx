import { Button, DataTable, type Column } from "@/design-system";
import { useUrlFilter } from "@/features/labs/components/useUrlFilter";
import { dataApi } from "@/features/data/api/client";
import { DataBadge } from "@/features/data/components/DataBadge";
import { UsagePanel } from "@/features/data/components/UsagePanel";
import { useDataLab } from "@/features/data/context";
import {
  formatBytes,
  kindLabel,
  qualitySymbol,
  qualityTone,
  shortHash,
} from "@/features/data/model/labels";
import type { DatasetSummary, FixtureName } from "@/features/data/model/types";
import { StatusBadge } from "@/design-system";
import { Loading } from "@/shared/components/ui";
import { Plus, RotateCcw } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

/** Every dataset the owner has, with its origin, versions, size and quality. */
export default function Catalog() {
  const filter = useUrlFilter("q");
  const { catalog, catalogError, reloadCatalog } = useDataLab();
  const [seed, setSeed] = useState("");
  const [fixture, setFixture] = useState<FixtureName>("synthetic-equities");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
      setMessage(done);
      reloadCatalog();
      setRefresh((n) => n + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function remove(d: DatasetSummary) {
    if (
      !window.confirm(
        `Delete “${d.name}” and every version? This cannot be undone.`,
      )
    )
      return;
    void run(() => dataApi.deleteDataset(d.id), `Deleted ${d.name}.`);
  }

  const link = (to: string, d: DatasetSummary) =>
    `/data-lab/${to}?dataset=${encodeURIComponent(d.id)}`;
  const columns: Column<DatasetSummary>[] = [
    {
      key: "name",
      header: "Dataset",
      value: (d) => d.name,
      cell: (d) => (
        <div>
          <Link to={link("explorer", d)}>{d.name}</Link>
          <div className="dl-muted dl-hash">{shortHash(d.version?.sha256)}</div>
        </div>
      ),
    },
    {
      key: "origin",
      header: "Origin",
      value: (d) => d.origin,
      cell: (d) => <DataBadge item={d} />,
    },
    {
      key: "kind",
      header: "Kind",
      value: (d) => d.kind,
      cell: (d) => kindLabel(d.kind),
    },
    {
      key: "versions",
      header: "Versions",
      numeric: true,
      align: "right",
      value: (d) => d.versions,
      cell: (d) => `${d.versions} (latest v${d.number ?? "—"})`,
    },
    {
      key: "size",
      header: "Size",
      numeric: true,
      align: "right",
      value: (d) => d.size,
      cell: (d) => formatBytes(d.size),
    },
    {
      key: "range",
      header: "Sessions",
      value: (d) => d.start ?? "",
      cell: (d) => (d.start ? `${d.start} → ${d.end ?? "—"}` : "—"),
    },
    {
      key: "quality",
      header: "Quality",
      value: (d) => d.quality ?? "",
      cell: (d) => (
        <StatusBadge
          tone={qualityTone(d.quality)}
          symbol={qualitySymbol(d.quality)}
        >
          {d.quality ?? "not run"}
        </StatusBadge>
      ),
    },
    {
      key: "created",
      header: "Created",
      value: (d) => d.created_at,
      cell: (d) => d.created_at.slice(0, 10),
      secondary: true,
    },
    {
      key: "actions",
      header: "",
      cell: (d) => (
        <div className="dl-actions">
          <Link to={link("versions", d)}>Versions</Link>
          <Link to={link("lineage", d)}>Lineage</Link>
          <Link to={link("quality", d)}>Quality</Link>
          <button
            type="button"
            className="dl-link danger"
            disabled={busy}
            onClick={() => remove(d)}
          >
            Delete
          </button>
        </div>
      ),
    },
  ];

  return (
    <>
      <div className="dl-toolbar">
        <label>
          Fixture
          <select
            value={fixture}
            onChange={(e) => setFixture(e.target.value as FixtureName)}
          >
            <option value="synthetic-equities">Synthetic equities</option>
            <option value="synthetic-corporate-events">
              Synthetic corporate events
            </option>
          </select>
        </label>
        <label>
          Fixture seed
          <input
            type="number"
            min={0}
            value={seed}
            placeholder="7"
            onChange={(e) => setSeed(e.target.value)}
          />
        </label>
        <Button
          tone="primary"
          size="sm"
          icon={<Plus size={15} />}
          disabled={busy}
          onClick={() =>
            void run(
              () =>
                dataApi.loadFixture(
                  seed === "" ? undefined : Number(seed),
                  fixture,
                ),
              "Loaded the labelled synthetic fixture.",
            )
          }
        >
          Load synthetic fixture
        </Button>
        <Link className="button secondary small" to="/data-lab/ingestion">
          Upload CSV or Parquet
        </Link>
        <Button
          size="sm"
          tone="ghost"
          icon={<RotateCcw size={14} />}
          onClick={reloadCatalog}
        >
          Refresh
        </Button>
      </div>
      {message ? (
        <div className="dl-notice info" role="status">
          {message}
        </div>
      ) : null}
      {error || catalogError ? (
        <div className="dl-error" role="alert">
          {error || catalogError}
        </div>
      ) : null}
      <div className="dl-side">
        <div>
          {catalog ? (
            <DataTable
              caption="Datasets in the catalogue"
              columns={columns}
              rows={catalog.datasets}
              rowKey={(d) => d.id}
              emptyTitle="No dataset yet"
              emptyBody="Load the labelled synthetic fixture, or upload a CSV or Parquet file. Quanta ships no real market data."
              exportName="data-lab-catalog"
              filterable
              {...filter}
            />
          ) : catalogError ? null : (
            <Loading label="Loading the catalogue…" />
          )}
        </div>
        <UsagePanel refresh={`${refresh}:${catalog?.datasets.length ?? 0}`} />
      </div>
    </>
  );
}
