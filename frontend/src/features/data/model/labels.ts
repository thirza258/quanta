// How the data lab labels what it shows (PRD §12.3): synthetic data is never
// shown without saying so, and user-supplied data is never called verified
// history. Pure functions, so the rules are tested without rendering.
import type { StatusTone } from "@/design-system";
import type {
  JobState,
  Labelled,
  QualityStatus,
} from "@/features/data/model/types";

export const SYNTHETIC_BADGE = "Synthetic — not historical";
export const USER_SUPPLIED_BADGE = "User-supplied — unverified";

export type BadgeSpec = {
  text: string;
  tone: StatusTone;
  symbol: string;
  /** The dataset's own label, in full. */
  title: string;
};

/** The badge every dataset, version, series and job carries. */
export function dataBadge(item: Labelled): BadgeSpec {
  if (item.synthetic)
    return {
      text: SYNTHETIC_BADGE,
      tone: "warning",
      symbol: "◇",
      title: item.label,
    };
  return {
    text: USER_SUPPLIED_BADGE,
    tone: "info",
    symbol: "↥",
    title: item.label,
  };
}

/** True when any item is synthetic: the page then shows the synthetic notice. */
export function anySynthetic(items: Labelled[]): boolean {
  return items.some((item) => item.synthetic);
}

/**
 * Whether the page shows the synthetic notice: when the dataset being viewed is
 * synthetic, or, with none chosen (the catalogue), when any dataset is.
 */
export function showsSyntheticNotice(
  datasets: (Labelled & { id: string })[],
  datasetId: string,
): boolean {
  const current = datasets.find((d) => d.id === datasetId);
  return current ? current.synthetic : anySynthetic(datasets);
}

export function qualityTone(
  status: QualityStatus | "skipped" | null | undefined,
): StatusTone {
  if (status === "pass") return "positive";
  if (status === "warn") return "warning";
  if (status === "fail") return "negative";
  return "neutral";
}

export function qualitySymbol(
  status: QualityStatus | "skipped" | null | undefined,
): string {
  if (status === "pass") return "✓";
  if (status === "warn") return "!";
  if (status === "fail") return "✕";
  return "–";
}

export function jobTone(state: JobState): StatusTone {
  return state === "completed"
    ? "positive"
    : state === "failed"
      ? "negative"
      : state === "paused"
        ? "warning"
        : "info";
}

export function kindLabel(kind: string): string {
  if (kind === "security_store") return "Security store";
  if (kind === "universe_snapshot") return "Universe snapshot";
  return kind.replace(/_/g, " ");
}

export const VIEW_LABELS = {
  raw: "Raw",
  split_adjusted: "Split-adjusted",
  dividend_adjusted: "Dividend-adjusted",
  total_return: "Total return",
} as const;

/** 1536 -> "1.5 KB"; binary units, one decimal. */
export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes))
    return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return unit === 0 ? `${value} B` : `${value.toFixed(1)} ${units[unit]}`;
}

/** The share of a quota used, 0-1, clamped; 0 when the cap is 0. */
export function usedShare(used: number, cap: number): number {
  if (cap <= 0) return used > 0 ? 1 : 0;
  return Math.min(1, Math.max(0, used / cap));
}

export function shortHash(sha: string | null | undefined, length = 12): string {
  return sha ? sha.slice(0, length) : "—";
}

/** "2024-01-02T21:00:00+00:00" -> "2024-01-02 21:00 UTC"; dates pass through. */
export function formatInstant(value: string | null | undefined): string {
  if (!value) return "—";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${date.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}

/**
 * The as-of picker's value (a `datetime-local`, read as UTC) as the API's
 * `as_of`: "2024-03-01T12:00" -> "2024-03-01T12:00:00Z". Empty means now.
 */
export function asOfParam(local: string): string | undefined {
  const value = local.trim();
  if (!value) return undefined;
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return `${value}:00Z`;
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(value)) return `${value}Z`;
  return value;
}
