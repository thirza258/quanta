import { DataTable, type Column } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { AsOfInput } from "@/features/data/components/AsOfInput";
import { DataBadge } from "@/features/data/components/DataBadge";
import {
  DatasetPicker,
  NoDataset,
  useChosenDataset,
} from "@/features/data/components/DatasetPicker";
import { LayersPanel } from "@/features/data/components/LayersPanel";
import { SeriesChart } from "@/features/data/components/SeriesChart";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  asOfParam,
  formatInstant,
  VIEW_LABELS,
} from "@/features/data/model/labels";
import {
  actionTerms,
  exitTitle,
  factorLine,
} from "@/features/data/model/events";
import type { Bar, View } from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { ResizableSplit } from "@/features/labs/layout/ResizableSplit";
import { ResetLayout } from "@/features/labs/layout/LabPanels";
import { useLabLayout } from "@/features/labs/layout/useLabLayout";
import { useState } from "react";

const VIEWS = Object.keys(VIEW_LABELS) as View[];

/** One security's series in any view, as known at any instant, from any version. */
export default function Explorer() {
  const layout = useLabLayout("data-lab.explorer");
  const { catalog } = useDataLab();
  const dataset = useChosenDataset(["security_store"]);
  const [securityId, setSecurityId] = useState("");
  const [view, setView] = useState<View>("raw");
  const [asOf, setAsOf] = useState("");
  const [version, setVersion] = useState<number | "">("");
  const [compareRaw, setCompareRaw] = useState(true);
  const as = asOfParam(asOf);
  const id = dataset?.id ?? "";

  const detail = useLoad(id ? () => dataApi.get(id) : null, `detail:${id}`);
  const securities = useLoad(
    id ? () => dataApi.securities(id, as) : null,
    `secs:${id}:${as ?? ""}`,
  );
  const list = securities.data?.securities ?? [];
  const chosen =
    list.find((s) => s.security_id === securityId) ?? list[0] ?? null;
  const sid = chosen?.security_id ?? "";
  const v = version === "" ? undefined : version;
  const series = useLoad(
    id && sid ? () => dataApi.series(id, sid, view, as, v) : null,
    `series:${id}:${sid}:${view}:${as ?? ""}:${v ?? ""}`,
  );
  const raw = useLoad(
    id && sid && view !== "raw" && compareRaw
      ? () => dataApi.series(id, sid, "raw", as, v)
      : null,
    `raw:${id}:${sid}:${as ?? ""}:${v ?? ""}:${view !== "raw" && compareRaw}`,
  );

  if (catalog && !dataset) return <NoDataset />;
  const s = series.data;
  const columns: Column<Bar>[] = [
    {
      key: "time",
      header: "Session",
      value: (b) => b.time,
      cell: (b) => b.time,
    },
    ...(["open", "high", "low", "close"] as const).map((field) => ({
      key: field,
      header: field[0].toUpperCase() + field.slice(1),
      numeric: true,
      align: "right" as const,
      value: (b: Bar) => b[field],
      cell: (b: Bar) => b[field].toFixed(4),
    })),
    {
      key: "volume",
      header: "Volume",
      numeric: true,
      align: "right",
      value: (b) => b.volume,
      cell: (b) =>
        b.volume.toLocaleString("en-US", { maximumFractionDigits: 2 }),
    },
    ...(s?.ingestion_time === "bar"
      ? [
          {
            key: "ingested_at",
            header: "Ingested",
            value: (b: Bar) => b.ingested_at ?? "",
            cell: (b: Bar) => b.ingested_at?.replace("+00:00", "Z") ?? "—",
          },
        ]
      : []),
  ];
  return (
    <>
      <div className="dl-toolbar">
        <DatasetPicker kinds={["security_store"]} />
        <label>
          Security
          <select value={sid} onChange={(e) => setSecurityId(e.target.value)}>
            {list.map((sec) => (
              <option key={sec.security_id} value={sec.security_id}>
                {sec.ticker ?? "—"} · {sec.name}
                {sec.status === "delisted" ? " (delisted)" : ""}
              </option>
            ))}
          </select>
        </label>
        <label>
          Version
          <select
            value={version}
            onChange={(e) =>
              setVersion(e.target.value === "" ? "" : Number(e.target.value))
            }
          >
            <option value="">Latest</option>
            {(detail.data?.versions ?? []).map((ver) => (
              <option key={ver.number} value={ver.number}>
                v{ver.number} · {ver.sha256.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
        <AsOfInput value={asOf} onChange={setAsOf} />
        <div>
          <span className="dl-muted" id="dl-view">
            View
          </span>
          <div className="dl-segmented" role="group" aria-labelledby="dl-view">
            {VIEWS.map((name) => (
              <button
                key={name}
                type="button"
                aria-pressed={view === name}
                onClick={() => setView(name)}
              >
                {VIEW_LABELS[name]}
              </button>
            ))}
          </div>
        </div>
        {view !== "raw" ? (
          <label className="dl-check">
            <input
              type="checkbox"
              checked={compareRaw}
              onChange={(e) => setCompareRaw(e.target.checked)}
            />
            Show raw closes
          </label>
        ) : null}
      </div>
      {securities.error || series.error ? (
        <div className="dl-error" role="alert">
          {securities.error || series.error}
        </div>
      ) : null}
      {!s ? (
        series.loading || securities.loading ? (
          <Loading label="Loading the series…" />
        ) : null
      ) : (
        <>
          <div
            className="dl-actions"
            style={{ marginBottom: "var(--space-2)", alignItems: "center" }}
          >
            <DataBadge item={s} />
            <span className="dl-muted">
              {chosen?.ticker} · {VIEW_LABELS[s.view]} · version{" "}
              {s.version.version} · {s.bars.length} sessions · as of{" "}
              {formatInstant(s.as_of)}
            </span>
          </div>
          {s.bars.length ? (
            <SeriesChart
              bars={s.bars}
              compare={view !== "raw" && compareRaw ? raw.data?.bars : null}
              label={`${chosen?.ticker ?? sid} ${VIEW_LABELS[s.view]}`}
              compareLabel="Raw"
            />
          ) : (
            <div className="dl-notice info">
              No session is known at this instant.
            </div>
          )}
          <ResetLayout layout={layout} />
          <ResizableSplit
            label="Bars table width"
            share={layout.layout.splits.bars}
            defaultShare={2 / 3}
            onChange={(share) => layout.setSplit("bars", share)}
            start={
              <>
                <DataTable
                  caption={`${chosen?.ticker ?? sid} ${VIEW_LABELS[s.view]} bars`}
                  columns={columns}
                  rows={[...s.bars].reverse()}
                  rowKey={(b) => b.time}
                  exportName={`${chosen?.ticker ?? sid}-${s.view}`}
                  emptyTitle="No bars"
                />
              </>
            }
            end={
              <>
                <div>
                  <section className="dl-panel">
                    <h2>Methodology</h2>
                    <p className="dl-muted">{s.methodology}</p>
                    {s.ingestion_time === "version" && s.received_at ? (
                      <p className="dl-muted">
                        Ingestion time: these bars have no receipts, so each
                        counts as received with its version at{" "}
                        {s.received_at.replace("+00:00", "Z")}.
                      </p>
                    ) : s.ingestion_time === "bar" ? (
                      <p className="dl-muted">
                        Ingestion time: each bar keeps the time Quanta first
                        received it (the Ingested column).
                      </p>
                    ) : null}
                  </section>
                  <section className="dl-panel">
                    <h2>Actions applied ({s.applied_actions.length})</h2>
                    {s.actions.length ? (
                      <ul
                        className="dl-muted"
                        style={{ paddingLeft: "1rem", margin: 0 }}
                      >
                        {s.actions.map((a) => (
                          <li key={a.id}>
                            {a.ex_date} · {a.type.replace(/_/g, " ")} ·{" "}
                            {actionTerms(a)}
                            {s.applied_actions.includes(a.id)
                              ? ""
                              : " (not applied)"}
                            {s.factors?.[a.id] ? (
                              <div>{factorLine(s.factors[a.id])}</div>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="dl-muted">
                        No corporate action known at this instant.
                      </p>
                    )}
                  </section>
                  {s.delisting ? (
                    <section className="dl-panel">
                      <h2>{exitTitle(s.delisting.type)}</h2>
                      <p className="dl-muted">
                        {s.delisting.ex_date} ·{" "}
                        {s.delisting.consideration
                          ? `${s.delisting.consideration.cash} cash + ${s.delisting.consideration.ratio} × ${s.delisting.consideration.acquirer ?? "—"} at its close ${s.delisting.consideration.acquirer_close ?? "(not yet known)"}`
                          : (s.delisting.reason ?? "no reason given")}{" "}
                        · proceeds {s.delisting.proceeds ?? "—"} · delisting
                        return{" "}
                        {s.delisting.delisting_return == null
                          ? "—"
                          : `${(s.delisting.delisting_return * 100).toFixed(2)}%`}
                      </p>
                    </section>
                  ) : null}
                </div>
              </>
            }
          />
        </>
      )}
      {id && detail.data ? (
        <LayersPanel
          datasetId={id}
          versions={detail.data.versions}
          version={v}
        />
      ) : null}
    </>
  );
}
