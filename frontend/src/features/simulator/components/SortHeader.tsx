import { HelpTip } from "@/design-system";
import type { Term } from "@/features/simulator/model/glossary";
import { ChevronDown, ChevronUp } from "lucide-react";

/** Which column a table is sorted by, and which way. `null` is arrival order. */
export type Sort = { key: string; dir: 1 | -1 } | null;

export type Column = {
  /** The visible header text. Unchanged from before sorting existed. */
  label: string;
  /** Omitted for a column there is no sensible order for, such as Action. */
  key?: string;
  /** A definition of the figure, shown beside the header. */
  help?: Term;
};

/**
 * A table head whose figure columns can be ordered.
 *
 * The first click sorts descending, because the question a trader asks of a
 * blotter is almost always "which is the biggest". A third click returns to
 * arrival order rather than cycling back to descending, so the order the
 * engine produced is always one click away.
 */
export function SortRow({
  columns,
  sort,
  onSort,
}: {
  columns: Column[];
  sort: Sort;
  onSort: (next: Sort) => void;
}) {
  return (
    <thead>
      <tr>
        {columns.map(({ label, key, help }) => {
          const active = key && sort?.key === key ? sort.dir : 0;
          return (
            <th
              key={label}
              aria-sort={
                !active ? "none" : active === -1 ? "descending" : "ascending"
              }
            >
              {key ? (
                <button
                  type="button"
                  className="sim-sort-header"
                  aria-label={
                    active === -1
                      ? `${label}, sorted highest first. Sort lowest first.`
                      : active === 1
                        ? `${label}, sorted lowest first. Return to the order they arrived in.`
                        : `Sort by ${label}, highest first.`
                  }
                  onClick={() =>
                    onSort(
                      active === -1
                        ? { key, dir: 1 }
                        : active === 1
                          ? null
                          : { key, dir: -1 },
                    )
                  }
                >
                  {label}
                  {active === -1 ? (
                    <ChevronDown size={12} aria-hidden="true" />
                  ) : active === 1 ? (
                    <ChevronUp size={12} aria-hidden="true" />
                  ) : null}
                </button>
              ) : (
                label
              )}
              {help ? <HelpTip {...help} /> : null}
            </th>
          );
        })}
      </tr>
    </thead>
  );
}

/**
 * Order rows by the chosen column.
 *
 * A value that is absent sorts last whichever way the column is pointing: an
 * unknown figure is not a small one, and burying it under the zeroes would
 * read as if it were.
 */
export function sortRows<T>(
  rows: T[],
  sort: Sort,
  values: Record<string, (row: T) => number | string | null | undefined>,
): T[] {
  if (!sort || !values[sort.key]) return rows;
  const read = values[sort.key];
  return [...rows].sort((a, b) => {
    const x = read(a);
    const y = read(b);
    const xMissing = x === null || x === undefined || x === "";
    const yMissing = y === null || y === undefined || y === "";
    if (xMissing && yMissing) return 0;
    if (xMissing) return 1;
    if (yMissing) return -1;
    if (typeof x === "number" && typeof y === "number")
      return (x - y) * sort.dir;
    return String(x).localeCompare(String(y)) * sort.dir;
  });
}
