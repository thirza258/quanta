import type { ReactNode } from "react";
import { useId, useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import { filterRows } from "./tableFilter";

/**
 * The shared financial table (§9).
 *
 * Sorting, a sticky header, right-aligned tabular numerals, an empty state and
 * CSV export in one place, so every table in the product behaves the same and
 * a column of prices actually lines up.
 *
 * Below the tablet breakpoint each row becomes a card (§7.4). That is done in
 * CSS from the same markup rather than by rendering a second tree, so sorting
 * and export keep working on a phone.
 */

export type Column<Row> = {
  key: string;
  header: string;
  /** What to show. Return a pre-formatted string for numbers. */
  cell: (row: Row) => ReactNode;
  /** The value to sort and export by. Omit to make the column unsortable. */
  value?: (row: Row) => string | number | null | undefined;
  align?: "left" | "right";
  /** Render with tabular numerals. Default true for right-aligned columns. */
  numeric?: boolean;
  /** Hide below the tablet breakpoint. */
  secondary?: boolean;
};

type Sort = { key: string; direction: "asc" | "desc" } | null;

function compare(
  a: string | number | null | undefined,
  b: string | number | null | undefined,
): number {
  // Missing values sort last in either direction: an absent figure is not a
  // small one.
  const aMissing = a === null || a === undefined || a === "";
  const bMissing = b === null || b === undefined || b === "";
  if (aMissing && bMissing) return 0;
  if (aMissing) return 1;
  if (bMissing) return -1;
  if (typeof a === "number" && typeof b === "number") return a - b;
  return String(a).localeCompare(String(b), undefined, { numeric: true });
}

export function toCsv<Row>(columns: Column<Row>[], rows: Row[]): string {
  const escape = (v: unknown) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const head = columns.map((c) => escape(c.header)).join(",");
  const body = rows.map((row) =>
    columns.map((c) => escape(c.value ? c.value(row) : "")).join(","),
  );
  return [head, ...body].join("\n");
}

export function DataTable<Row>({
  columns,
  rows,
  rowKey,
  caption,
  emptyTitle = "Nothing to show",
  emptyBody,
  initialSort,
  onExport,
  exportName,
  filterable = false,
  filter,
  onFilterChange,
}: {
  columns: Column<Row>[];
  rows: Row[];
  rowKey: (row: Row, index: number) => string;
  /** Describes the table to a screen reader. Always supply one. */
  caption: string;
  emptyTitle?: string;
  /** Says why there is no data and what to do about it (§12). */
  emptyBody?: string;
  initialSort?: Sort;
  onExport?: (csv: string) => void;
  exportName?: string;
  /**
   * Show a filter box (see tableFilter.ts for its syntax). The filter is kept
   * here unless `filter` and `onFilterChange` hold it, for example in the URL.
   */
  filterable?: boolean;
  filter?: string;
  onFilterChange?: (text: string) => void;
}) {
  const [sort, setSort] = useState<Sort>(initialSort ?? null);
  const [ownFilter, setOwnFilter] = useState("");
  const text = filterable ? (filter ?? ownFilter) : "";
  const setText = onFilterChange ?? setOwnFilter;
  const id = useId();

  const shown = useMemo(
    () => (text ? filterRows(rows, columns, text) : rows),
    [rows, columns, text],
  );

  const sorted = useMemo(() => {
    if (!sort) return shown;
    const column = columns.find((c) => c.key === sort.key);
    if (!column?.value) return shown;
    const copy = [...shown];
    copy.sort((a, b) => {
      const result = compare(column.value!(a), column.value!(b));
      return sort.direction === "asc" ? result : -result;
    });
    return copy;
  }, [shown, sort, columns]);

  function toggle(key: string) {
    setSort((current) =>
      current?.key === key
        ? current.direction === "asc"
          ? { key, direction: "desc" }
          : null
        : { key, direction: "asc" },
    );
  }

  function exportCsv() {
    const csv = toCsv(columns, sorted);
    if (onExport) {
      onExport(csv);
      return;
    }
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${exportName || caption.toLowerCase().replace(/\s+/g, "-")}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  if (rows.length === 0) {
    return (
      <div className="ds-table-empty">
        <strong>{emptyTitle}</strong>
        {emptyBody ? <p>{emptyBody}</p> : null}
      </div>
    );
  }

  const exportable = onExport !== undefined || !!exportName;
  return (
    <div className="ds-table-wrap">
      {exportable || filterable ? (
        <div className="ds-table-toolbar">
          {filterable ? (
            <div className="ds-table-filter">
              <label htmlFor={`${id}-filter`}>Filter</label>
              <input
                id={`${id}-filter`}
                type="search"
                value={text}
                onChange={(event) => setText(event.target.value)}
                aria-describedby={`${id}-filter-help ${id}-filter-count`}
                autoComplete="off"
                spellCheck={false}
              />
              <span id={`${id}-filter-help`} className="sr-only">
                Every word must match. Name a column to look only there, as in
                status:failed, or compare its numbers, as in sharpe&gt;1.
              </span>
              <span
                id={`${id}-filter-count`}
                className="ds-table-filter-count"
                role="status"
              >
                {text ? `${shown.length} of ${rows.length}` : ""}
              </span>
            </div>
          ) : null}
          {exportable ? (
            <button
              type="button"
              className="button secondary small"
              onClick={exportCsv}
            >
              Export CSV
            </button>
          ) : null}
        </div>
      ) : null}
      {text && shown.length === 0 ? (
        <div className="ds-table-empty">
          <strong>No rows match the filter</strong>
          <p>
            Every word must match. A word such as status:failed looks only in
            that column, and sharpe&gt;1 compares its numbers.
          </p>
        </div>
      ) : (
        <div className="ds-table-scroll">
          <table className="ds-table">
            <caption className="sr-only">{caption}</caption>
            <thead>
              <tr>
                {columns.map((column) => {
                  const align = column.align ?? "left";
                  const active = sort?.key === column.key;
                  const classes = [
                    `ds-${align}`,
                    column.secondary ? "ds-secondary-col" : "",
                  ]
                    .filter(Boolean)
                    .join(" ");
                  if (!column.value)
                    return (
                      <th key={column.key} scope="col" className={classes}>
                        {column.header}
                      </th>
                    );
                  return (
                    <th
                      key={column.key}
                      scope="col"
                      className={classes}
                      aria-sort={
                        active
                          ? sort!.direction === "asc"
                            ? "ascending"
                            : "descending"
                          : "none"
                      }
                    >
                      <button
                        type="button"
                        className="ds-sort"
                        onClick={() => toggle(column.key)}
                      >
                        {column.header}
                        {active ? (
                          sort!.direction === "asc" ? (
                            <ArrowUp size={13} aria-hidden="true" />
                          ) : (
                            <ArrowDown size={13} aria-hidden="true" />
                          )
                        ) : (
                          <ChevronsUpDown
                            size={13}
                            aria-hidden="true"
                            opacity={0.45}
                          />
                        )}
                      </button>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row, index) => (
                <tr key={rowKey(row, index)}>
                  {columns.map((column) => {
                    const align = column.align ?? "left";
                    const numeric = column.numeric ?? align === "right";
                    const classes = [
                      `ds-${align}`,
                      numeric ? "num" : "",
                      column.secondary ? "ds-secondary-col" : "",
                    ]
                      .filter(Boolean)
                      .join(" ");
                    return (
                      <td
                        key={column.key}
                        className={classes}
                        data-label={column.header}
                      >
                        {column.cell(row)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
