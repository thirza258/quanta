// The filter box of a filterable DataTable (PRD §11.3: advanced filtering).
// Words are matched case-insensitively and all must match. A word can name a
// column: "status:failed" looks only in Status, and "sharpe>1" or "rows<=500"
// compare a column's numbers. A column is named by its key or by its header
// without spaces.
import type { Column } from "./DataTable";

type Term =
  | { kind: "text"; column: string | null; text: string }
  | {
      kind: "compare";
      column: string;
      op: ">" | "<" | ">=" | "<=";
      value: number;
    };

const COMPARE = /^([^<>=:]+)(>=|<=|>|<)(-?\d+(?:\.\d+)?)$/;

function normal(text: string): string {
  return text.toLowerCase().replace(/\s+/g, "");
}

export function parseFilter(text: string): Term[] {
  return text
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((word): Term => {
      const compare = COMPARE.exec(word);
      if (compare)
        return {
          kind: "compare",
          column: normal(compare[1]),
          op: compare[2] as ">" | "<" | ">=" | "<=",
          value: Number(compare[3]),
        };
      const colon = word.indexOf(":");
      if (colon > 0 && colon < word.length - 1)
        return {
          kind: "text",
          column: normal(word.slice(0, colon)),
          text: word.slice(colon + 1).toLowerCase(),
        };
      return { kind: "text", column: null, text: word.toLowerCase() };
    });
}

function named<Row>(columns: Column<Row>[], name: string): Column<Row>[] {
  return columns.filter(
    (column) =>
      column.value &&
      (normal(column.key) === name || normal(column.header) === name),
  );
}

/**
 * The rows that match every word of `text`. A word naming a column the table
 * does not have matches nothing, so a typo shows an empty table rather than
 * silently ignoring the word.
 */
export function filterRows<Row>(
  rows: Row[],
  columns: Column<Row>[],
  text: string,
): Row[] {
  const terms = parseFilter(text);
  if (!terms.length) return rows;
  const searchable = columns.filter((column) => column.value);
  return rows.filter((row) =>
    terms.every((term) => {
      if (term.kind === "compare") {
        return named(columns, term.column).some((column) => {
          const raw = column.value!(row);
          const value = typeof raw === "number" ? raw : Number(raw);
          if (raw === null || raw === undefined || raw === "") return false;
          if (!Number.isFinite(value)) return false;
          if (term.op === ">") return value > term.value;
          if (term.op === "<") return value < term.value;
          if (term.op === ">=") return value >= term.value;
          return value <= term.value;
        });
      }
      const pool = term.column ? named(columns, term.column) : searchable;
      return pool.some((column) => {
        const raw = column.value!(row);
        return (
          raw !== null &&
          raw !== undefined &&
          String(raw).toLowerCase().includes(term.text)
        );
      });
    }),
  );
}
