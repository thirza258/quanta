/**
 * Experiment comparison helpers (labs M18A): cells that carry a reason, the
 * table's numbered notes, and what the compared versions differ in.
 *
 * Since labs M18A a comparison metric carries `notes`, one per column: for a
 * scoped category `{scope: reason}`, for a run-level one `{run: reason}`. A
 * value is null with a reason when it is not applicable (AUC of long/cash
 * signals), not recorded (a run stored before the measures), not simulated
 * (no linked market-simulator execution), not recovered (a drawdown still open
 * at the window's end) or undefined (precision of a strategy never long).
 */
import { formatComparison } from "@/features/research/model/optimization";
import type {
  Comparison,
  ComparisonItem,
  ComparisonUnit,
} from "@/features/research/model/registry";

const LABELS: [prefix: string, label: string][] = [
  ["Not applicable", "n/a"],
  ["Not recorded", "not recorded"],
  ["Not simulated", "not simulated"],
  ["Not measured", "not measured"],
  ["Not recovered", "not recovered"],
  ["Undefined", "undefined"],
];

/** A word or two for a reason, shown in the cell; the reason is a note. */
export function noteLabel(note: string): string {
  return LABELS.find(([prefix]) => note.startsWith(prefix))?.[1] ?? "see note";
}

/** A cell's text, and its reason when the value is missing for one. */
export function formatCell(
  value: number | null | undefined,
  unit: ComparisonUnit,
  note: string | undefined,
): { text: string; note: string | null } {
  const shown = value != null && Number.isFinite(value);
  if (!shown && note) return { text: noteLabel(note), note };
  return { text: formatComparison(value, unit), note: null };
}

/**
 * The distinct reasons of one category, numbered in reading order (metric by
 * metric, column by column), so a long reason is written once below the table.
 */
export function categoryNotes(category: Comparison["categories"][number]): {
  list: string[];
  mark: (note: string | undefined) => number | null;
} {
  const list: string[] = [];
  for (const metric of category.metrics)
    for (const notes of metric.notes ?? [])
      for (const note of Object.values(notes))
        if (note && !list.includes(note)) list.push(note);
  return {
    list,
    mark: (note) => (note ? list.indexOf(note) + 1 || null : null),
  };
}

type Difference = { differs: boolean; values: string[] };

const distinct = (keys: string[]) => new Set(keys).size > 1;

/** Labels that differ, or, when only the identities do, labels with a short id. */
function difference(
  labels: string[],
  identities: string[],
  ids: string[],
): Difference {
  const differs = distinct(identities);
  const values =
    differs && !distinct(labels)
      ? labels.map((label, i) => `${label} · ${ids[i].slice(0, 8)}`)
      : labels;
  return { differs, values: [...new Set(values)] };
}

/**
 * Whether the compared runs used different strategy or dataset versions. A
 * version is told apart by its id and digest, not only by its label: two runs
 * of "v1" on data whose file changed read different dataset versions.
 */
export function versionDifferences(items: ComparisonItem[]): {
  strategy: Difference;
  dataset: Difference;
  summary: string[];
} {
  const strategies = items.map(
    (i) => `${i.strategy.name} v${i.strategy.version}`,
  );
  const datasets = items.map(
    (i) =>
      `${i.dataset.label ?? i.dataset.key ?? "Data not recorded"}${i.dataset.version != null ? ` v${i.dataset.version}` : ""}`,
  );
  const strategy = difference(
    strategies,
    items.map((i) => `${i.strategy.name}|${i.strategy.sha256}`),
    items.map((i) => i.strategy.sha256),
  );
  const dataset = difference(
    datasets,
    items.map(
      (i) => `${i.dataset.key}|${i.dataset.version_id ?? i.dataset.version}`,
    ),
    items.map((i) => i.dataset.version_id ?? i.dataset.sha256 ?? ""),
  );
  const summary: string[] = [];
  if (strategy.differs)
    summary.push(`Strategy versions differ: ${strategy.values.join(", ")}.`);
  if (dataset.differs)
    summary.push(`Dataset versions differ: ${dataset.values.join(", ")}.`);
  if (!summary.length)
    summary.push(
      "Every run used the same strategy version and the same dataset version.",
    );
  return { strategy, dataset, summary };
}
