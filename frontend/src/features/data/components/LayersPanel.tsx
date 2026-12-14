import { Button, DataTable, type Column } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  INGEST_KINDS,
  isSeriesLayer,
  layerColumns,
  SERIES_FILTER,
  versionLayers,
} from "@/features/data/model/events";
import { asOfParam, formatBytes } from "@/features/data/model/labels";
import type {
  LayerKind,
  LayerRow,
  VersionDetail,
} from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";

const PAGE = 200;

function cell(value: LayerRow[string]): string {
  if (value == null) return "—";
  if (typeof value === "number") {
    return Number.isInteger(value)
      ? value.toLocaleString("en-US")
      : value.toLocaleString("en-US", { maximumFractionDigits: 8 });
  }
  return value;
}

/**
 * The trades, quotes, book levels, indicators and rates a store version keeps.
 * Events are filtered by security and time; indicators and rates are read as of
 * an instant, the latest revision of each fact published by then.
 */
export function LayersPanel({
  datasetId,
  versions,
  version,
}: {
  datasetId: string;
  versions: VersionDetail[];
  /** The version chosen on the page; undefined is the latest. */
  version: number | undefined;
}) {
  const chosen =
    version === undefined
      ? versions[versions.length - 1]
      : versions.find((v) => v.number === version);
  const layers = versionLayers(chosen?.meta.layers);
  const [picked, setPicked] = useState<LayerKind | "">("");
  const kind = layers.some((l) => l.kind === picked)
    ? (picked as LayerKind)
    : (layers[0]?.kind ?? null);
  const [filter, setFilter] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [asOf, setAsOf] = useState("");
  const [offset, setOffset] = useState(0);
  const series = kind ? isSeriesLayer(kind) : false;
  const params = {
    version: chosen?.number,
    ...(series
      ? { series: filter.trim() || undefined, as_of: asOfParam(asOf) }
      : {
          security_id: filter.trim() || undefined,
          start: start.trim() || undefined,
          end: end.trim() || undefined,
        }),
    limit: PAGE,
    offset,
  };
  const key = `layer:${datasetId}:${kind}:${JSON.stringify(params)}`;
  const rows = useLoad(
    kind ? () => dataApi.layer(datasetId, kind, params) : null,
    key,
  );
  if (!chosen || !layers.length || !kind) return null;
  const columns: Column<LayerRow>[] = layerColumns(kind).map((name) => ({
    key: name,
    header: name.replace(/_/g, " "),
    numeric: typeof rows.data?.rows[0]?.[name] === "number",
    align:
      typeof rows.data?.rows[0]?.[name] === "number"
        ? ("right" as const)
        : undefined,
    value: (row: LayerRow) => row[name] ?? "",
    cell: (row: LayerRow) => cell(row[name]),
  }));
  const total = rows.data?.total ?? 0;
  return (
    <section className="dl-panel" aria-labelledby="layers-title">
      <h2 id="layers-title">Events and series (v{chosen.number})</h2>
      <p className="dl-muted">
        {layers
          .map(
            (l) =>
              `${INGEST_KINDS[l.kind].label}: ${l.rows.toLocaleString("en-US")} rows, ${formatBytes(l.size)}`,
          )
          .join(" · ")}
      </p>
      <div className="dl-toolbar">
        <label>
          Layer
          <select
            value={kind}
            onChange={(e) => {
              setPicked(e.target.value as LayerKind);
              setFilter("");
              setOffset(0);
            }}
          >
            {layers.map((l) => (
              <option key={l.kind} value={l.kind}>
                {INGEST_KINDS[l.kind].label}
              </option>
            ))}
          </select>
        </label>
        <label>
          {series ? SERIES_FILTER[kind] : "Security"}
          <input
            value={filter}
            maxLength={40}
            placeholder={kind === "fx" ? "All, or EUR/USD" : "All"}
            onChange={(e) => {
              setFilter(e.target.value);
              setOffset(0);
            }}
          />
        </label>
        {series ? (
          <label>
            As of
            <input
              value={asOf}
              placeholder="Now, or 2024-03-01T12:00Z"
              onChange={(e) => {
                setAsOf(e.target.value);
                setOffset(0);
              }}
            />
          </label>
        ) : (
          <>
            <label>
              From
              <input
                value={start}
                placeholder="2024-01-02T14:30Z"
                onChange={(e) => {
                  setStart(e.target.value);
                  setOffset(0);
                }}
              />
            </label>
            <label>
              Until (exclusive)
              <input
                value={end}
                placeholder="2024-01-02T16:00Z"
                onChange={(e) => {
                  setEnd(e.target.value);
                  setOffset(0);
                }}
              />
            </label>
          </>
        )}
      </div>
      {rows.error ? (
        <p role="alert" className="dl-error">
          {rows.error}
        </p>
      ) : null}
      {rows.loading && !rows.data ? (
        <Loading label="Loading the layer…" />
      ) : (
        <>
          <DataTable
            caption={`${INGEST_KINDS[kind].label} of version ${chosen.number}`}
            columns={columns}
            rows={rows.data?.rows ?? []}
            rowKey={(row) => JSON.stringify(row)}
            emptyTitle="No row matches"
            emptyBody={
              series
                ? "Nothing was published by this instant for this series."
                : "No event in this window for this security."
            }
          />
          <div className="dl-toolbar">
            <span className="dl-muted">
              {total
                ? `Rows ${offset + 1}–${Math.min(offset + PAGE, total)} of ${total.toLocaleString("en-US")}`
                : ""}
            </span>
            <Button
              size="sm"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - PAGE))}
            >
              Previous
            </Button>
            <Button
              size="sm"
              disabled={offset + PAGE >= total}
              onClick={() => setOffset(offset + PAGE)}
            >
              Next
            </Button>
          </div>
        </>
      )}
    </section>
  );
}
