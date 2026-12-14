// Shaping for build-queue items 2 and 8: default universes of ingested stores,
// action and statement uploads, the new corporate actions' terms and factors,
// point-in-time sectors and store-backed research runs. Pure functions, so the
// rules are tested without rendering.
import type {
  ActionFactor,
  CorporateAction,
  DatasetDetail,
  FileFormat,
  IngestKind,
  SectorClass,
  StoreSource,
  Validation,
  View,
} from "@/features/data/model/types";

/** The universe every ingested store has: each security, first to last bar. */
export const DEFAULT_UNIVERSE = "ALL";

/**
 * The universes a store answers for. The API lists them (ALL included for an
 * ingested store); an older answer without the list falls back to what its
 * versions record.
 */
export function universeNames(
  detail: DatasetDetail | null | undefined,
): string[] {
  if (!detail) return [];
  if (detail.universes) return [...detail.universes];
  return [
    ...new Set(detail.versions.flatMap((v) => v.meta.universes ?? [])),
  ].sort();
}

/** A number without float noise: 1.6000000000000014 -> "1.6". */
export function plain(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return "—";
  return String(Number(value.toFixed(6)));
}

/** A corporate action's terms in words, by type. */
export function actionTerms(a: CorporateAction): string {
  const other = a.other_security_id ?? "?";
  if (a.type === "rights_issue")
    return `${plain(a.ratio)} new share(s) per share at ${plain(a.price)}`;
  if (a.type === "spin_off")
    return `${plain(a.ratio)} share(s) of ${other} per share`;
  if (a.type === "merger" || a.type === "acquisition") {
    const parts = [
      a.cash ? `${plain(a.cash)} cash` : "",
      a.ratio ? `${plain(a.ratio)} share(s) of ${other}` : "",
    ].filter(Boolean);
    return `${parts.join(" + ") || "no terms"} per share`;
  }
  return (
    [
      a.ratio != null ? `ratio ${plain(a.ratio)}` : "",
      a.amount != null ? `amount ${plain(a.amount)}` : "",
      a.new_ticker ? `new ticker ${a.new_ticker}` : "",
      a.proceeds != null ? `proceeds ${plain(a.proceeds)}` : "",
      a.reason ?? "",
    ]
      .filter(Boolean)
      .join(" · ") || "—"
  );
}

/**
 * A rights issue's or spin-off's price adjustment factor in words, or why it
 * is not applied: the formula is MSCI's (Corporate Events Methodology, May
 * 2020, Appendix I), PAF = (P + value per share) / P at the ex-date close.
 */
export function factorLine(f: ActionFactor): string {
  const close = Number(f.inputs.close);
  if (!f.applied)
    return `No factor at the ${f.session} close: ${f.reason ?? "not applied"}`;
  return (
    `PAF ${f.paf.toFixed(4)} = (${plain(close)} + ${plain(f.value_per_share)}) / ` +
    `${plain(close)} at the ${f.session} close`
  );
}

/** The heading of the event that ended a security's bars. */
export function exitTitle(type: string | null | undefined): string {
  if (type === "merger") return "Merger";
  if (type === "acquisition") return "Acquisition";
  return "Delisting";
}

/** An ingestion's validation, for the quality page. */
export function validationLines(v: Validation): string[] {
  const lines = [
    `${v.rows_read} record(s) read: ${v.added} added, ${v.already_stored} already stored, ` +
      `${v.dead_letters} dead letter(s).`,
  ];
  const reasons = Object.entries(v.reasons).sort(
    (a, b) => b[1] - a[1] || a[0].localeCompare(b[0]),
  );
  for (const [reason, count] of reasons)
    lines.push(`${reason.replace(/_/g, " ")}: ${count}`);
  return lines;
}

/** When a sector classification holds, and when it became known. */
export function sectorSpan(row: SectorClass): string {
  const to = row.effective_to ? ` to ${row.effective_to}` : "";
  return `from ${row.effective_from}${to}`;
}

/** How each kind of upload is read, and the fields a column can map to. */
export const INGEST_KINDS: Record<
  IngestKind,
  { label: string; help: string; fields: readonly string[] }
> = {
  bars: {
    label: "Daily bars",
    help:
      "Daily bars with time, open, high, low, close and volume, plus a symbol column or a " +
      "single symbol below.",
    fields: ["time", "symbol", "open", "high", "low", "close", "volume"],
  },
  actions: {
    label: "Corporate actions",
    help:
      "One action per row: symbol, type, ex_date, published_at, and the terms its type " +
      "needs (ratio, amount, price, cash, other_security_id). A bare published date counts " +
      "from the end of that day. Goes into an uploaded dataset as a new version.",
    fields: [
      "symbol",
      "type",
      "ex_date",
      "published_at",
      "ratio",
      "amount",
      "price",
      "cash",
      "proceeds",
      "other_security_id",
      "reason",
    ],
  },
  statements: {
    label: "Financial statements",
    help:
      "One value per row: symbol, field, period, value, event_time (the period end) and " +
      "published_at. A later publication of the same field and period is a revision. " +
      "Goes into an uploaded dataset as a new version.",
    fields: [
      "symbol",
      "field",
      "period",
      "value",
      "event_time",
      "published_at",
      "effective_at",
    ],
  },
};

/** Whether a kind of upload needs an existing dataset. */
export function needsDataset(kind: IngestKind): boolean {
  return kind !== "bars";
}

export type StoreRunInput = {
  experimentId: string;
  datasetId: string;
  universe: string;
  asOf: string | undefined;
  view: View;
  securityId: string;
};

/** The research run request for one universe member, or why it cannot be sent. */
export function storeRunRequest(
  input: StoreRunInput,
):
  | { ok: true; experimentId: string; source: StoreSource }
  | { ok: false; reason: string } {
  if (!input.experimentId)
    return {
      ok: false,
      reason: "Choose a research experiment, or create one first.",
    };
  if (!input.universe)
    return { ok: false, reason: "This dataset has no universe." };
  if (!input.securityId)
    return { ok: false, reason: "Choose a member of the universe." };
  if (!input.asOf)
    return {
      ok: false,
      reason: "Set the instant: a run reads the universe as of it.",
    };
  return {
    ok: true,
    experimentId: input.experimentId,
    source: {
      dataset_id: input.datasetId,
      universe: input.universe,
      as_of: input.asOf,
      view: input.view,
      security_id: input.securityId,
    },
  };
}

/** Display names of the upload formats and the REST source. */
export const FORMAT_LABELS: Record<FileFormat | "rest", string> = {
  csv: "CSV",
  parquet: "Parquet",
  sqlite: "SQLite",
  rest: "REST",
};

/** The upload format a file name implies; anything unknown is read as CSV. */
export function formatOf(filename: string): FileFormat {
  if (/\.parquet$/i.test(filename)) return "parquet";
  if (/\.(sqlite3?|db)$/i.test(filename)) return "sqlite";
  return "csv";
}

/** Why a file cannot be uploaded as it is, or null when it can. */
export function refusedFile(filename: string): string | null {
  return /\.duckdb$/i.test(filename)
    ? "DuckDB database files are not accepted. Export the table to Parquet (COPY prices TO 'prices.parquet') and upload that."
    : null;
}

/** Whether a format is a database file, read from one named table. */
export function isDatabase(format: FileFormat): boolean {
  return format === "sqlite";
}

/** A table name the server accepts: an identifier of at most 64 characters. */
export const TABLE_NAME = /^[A-Za-z_][A-Za-z0-9_]{0,63}$/;
