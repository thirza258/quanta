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
import { actionTerms } from "@/features/data/model/events";
import { asOfParam, formatInstant } from "@/features/data/model/labels";
import type { CorporateAction } from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";

/**
 * Splits, dividends, rights issues, spin-offs, mergers and acquisitions, ticker
 * changes and delistings known at an instant.
 */
export default function Actions() {
  const { catalog } = useDataLab();
  const dataset = useChosenDataset(["security_store"]);
  const id = dataset?.id ?? "";
  const [asOf, setAsOf] = useState("");
  const [type, setType] = useState("");
  const [security, setSecurity] = useState("");
  const as = asOfParam(asOf);
  const actions = useLoad(
    id
      ? () =>
          dataApi.actions(
            id,
            as,
            security.trim() || undefined,
            type || undefined,
          )
      : null,
    `actions:${id}:${as ?? ""}:${type}:${security.trim()}`,
  );
  if (catalog && !dataset) return <NoDataset />;
  const columns: Column<CorporateAction>[] = [
    {
      key: "ex",
      header: "Ex-date",
      value: (a) => a.ex_date,
      cell: (a) => a.ex_date,
    },
    {
      key: "type",
      header: "Type",
      value: (a) => a.type,
      cell: (a) => a.type.replace(/_/g, " "),
    },
    {
      key: "ticker",
      header: "Ticker",
      value: (a) => a.ticker ?? "",
      cell: (a) => a.ticker ?? "—",
    },
    {
      key: "security",
      header: "Security",
      value: (a) => a.security_id,
      cell: (a) => <span className="dl-mono">{a.security_id}</span>,
      secondary: true,
    },
    {
      key: "detail",
      header: "Terms",
      value: (a) => actionTerms(a),
      cell: (a) => actionTerms(a),
    },
    {
      key: "published",
      header: "Published",
      value: (a) => a.published_at,
      cell: (a) => formatInstant(a.published_at),
    },
    {
      key: "ingested",
      header: "Ingested",
      value: (a) => a.ingested_at ?? "",
      cell: (a) => formatInstant(a.ingested_at),
      secondary: true,
    },
  ];
  const data = actions.data;
  return (
    <>
      <div className="dl-toolbar">
        <DatasetPicker kinds={["security_store"]} />
        <AsOfInput value={asOf} onChange={setAsOf} />
        <label>
          Type
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All</option>
            {(data?.types ?? []).map((t) => (
              <option key={t} value={t}>
                {t.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Security id
          <input
            value={security}
            onChange={(e) => setSecurity(e.target.value)}
          />
        </label>
      </div>
      {actions.error ? (
        <div className="dl-error" role="alert">
          {actions.error}
        </div>
      ) : null}
      {!data ? (
        <Loading label="Loading corporate actions…" />
      ) : (
        <>
          <div
            className="dl-actions"
            style={{ alignItems: "center", marginBottom: "var(--space-2)" }}
          >
            <DataBadge item={data} />
            <span className="dl-muted">
              {data.actions.length} action(s) known at{" "}
              {formatInstant(data.as_of)}. An action published later is not
              shown.
            </span>
          </div>
          <DataTable
            caption="Corporate actions known at the instant"
            columns={columns}
            rows={data.actions}
            rowKey={(a) => a.id}
            exportName="corporate-actions"
            emptyTitle="No corporate action"
            emptyBody="None was published and ingested by this instant. Upload a corporate-action file on the Ingestion page to add actions to an uploaded dataset."
          />
        </>
      )}
    </>
  );
}
