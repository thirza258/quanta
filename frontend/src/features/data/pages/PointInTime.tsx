import { DataTable, type Column } from "@/design-system";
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
import { asOfParam, formatInstant } from "@/features/data/model/labels";
import type { Observation, Security } from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";

/**
 * What was knowable at an instant: the securities and their tickers then, a
 * universe's members, and the latest revision of each fundamental published by
 * then. Move the instant to watch revisions and listings appear.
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
  const universes = [
    ...new Set(
      (detail.data?.versions ?? []).flatMap((v) => v.meta.universes ?? []),
    ),
  ];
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
          <h3 className="dl-muted">Securities known then</h3>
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
          <h3>
            {u || "Universe"} members ({members.data?.members.length ?? 0})
          </h3>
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
      <h3 className="dl-muted" style={{ marginTop: "var(--space-4)" }}>
        Fundamentals: latest revision published by then
      </h3>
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
