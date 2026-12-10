// Turning a version diff into what the Version Manager draws: one row per
// changed record, a before and after cell per field, and the pager.
import type { StatusTone } from "@/design-system";
import type {
  BarValues,
  ChangeKind,
  Diff,
  DiffChange,
} from "@/features/data/model/types";

export const DIFF_FIELDS: (keyof BarValues)[] = [
  "open",
  "high",
  "low",
  "close",
  "volume",
];

export const CHANGE_LABELS: Record<ChangeKind, string> = {
  added: "Added",
  removed: "Removed",
  changed: "Changed",
};

const TONES: Record<ChangeKind, StatusTone> = {
  added: "positive",
  removed: "negative",
  changed: "warning",
};

const SYMBOLS: Record<ChangeKind, string> = {
  added: "+",
  removed: "−",
  changed: "~",
};

export type DiffCell = {
  field: keyof BarValues;
  before: string;
  after: string;
  /** The value differs between the versions (always false for added/removed rows). */
  changed: boolean;
};

export type DiffRow = {
  key: string;
  securityId: string;
  time: string;
  change: ChangeKind;
  label: string;
  tone: StatusTone;
  symbol: string;
  cells: DiffCell[];
};

/** Prices to four decimals as stored; volumes without decimals unless fractional. */
export function formatValue(
  field: keyof BarValues,
  value: number | null | undefined,
): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  if (field === "volume")
    return Number.isInteger(value)
      ? new Intl.NumberFormat("en-US").format(value)
      : value.toFixed(4);
  return value.toFixed(4);
}

export function diffRow(change: DiffChange): DiffRow {
  const changed = new Set(change.fields);
  return {
    key: `${change.security_id}|${change.time}`,
    securityId: change.security_id,
    time: change.time,
    change: change.change,
    label: CHANGE_LABELS[change.change],
    tone: TONES[change.change],
    symbol: SYMBOLS[change.change],
    cells: DIFF_FIELDS.map((field) => ({
      field,
      before: change.before ? formatValue(field, change.before[field]) : "",
      after: change.after ? formatValue(field, change.after[field]) : "",
      changed: change.change === "changed" && changed.has(field),
    })),
  };
}

export function diffRows(diff: Diff): DiffRow[] {
  return diff.changes.map(diffRow);
}

/** "2 added · 1 removed · 2 changed · 1 unchanged" */
export function diffSummary(diff: Pick<Diff, "summary">): string {
  const { added, removed, changed, unchanged } = diff.summary;
  return `${added} added · ${removed} removed · ${changed} changed · ${unchanged} unchanged`;
}

/** True when the two versions hold exactly the same records. */
export function isIdentical(diff: Pick<Diff, "summary">): boolean {
  const { added, removed, changed } = diff.summary;
  return added + removed + changed === 0;
}

/** Which fields changed, most first: "close (12), volume (3)". */
export function fieldSummary(diff: Pick<Diff, "fields">): string {
  const entries = Object.entries(diff.fields).filter(
    ([, n]) => (n ?? 0) > 0,
  ) as [string, number][];
  if (!entries.length) return "No value changed";
  return entries
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([field, n]) => `${field} (${n})`)
    .join(", ");
}

export type Pager = {
  from: number;
  to: number;
  total: number;
  previous: number | null;
  next: number | null;
};

/** 1-based "from-to of total", and the offsets of the neighbouring pages. */
export function pager(
  diff: Pick<Diff, "offset" | "limit" | "total" | "changes">,
): Pager {
  const { offset, limit, total } = diff;
  const shown = diff.changes.length;
  return {
    from: shown ? offset + 1 : 0,
    to: offset + shown,
    total,
    previous: offset > 0 ? Math.max(0, offset - limit) : null,
    next: offset + shown < total ? offset + limit : null,
  };
}

/** What the source comparison says, in one sentence. */
export function sourceVerdict(diff: Pick<Diff, "source">): string {
  const { modified, content_modified } = diff.source;
  if (!modified && !content_modified) return "Same source and same content.";
  if (modified && content_modified)
    return "The source data was modified: the two versions came from different source files.";
  if (modified)
    return "The source changed, but the stored records are identical.";
  return "Same source checksum, but the stored records differ (settings or processing changed).";
}
