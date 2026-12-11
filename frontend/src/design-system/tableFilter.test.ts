import { describe, expect, it } from "vitest";

import type { Column } from "./DataTable";
import { filterRows, parseFilter } from "./tableFilter";

type Row = { name: string; status: string; sharpe: number | null };

const columns: Column<Row>[] = [
  {
    key: "name",
    header: "Study name",
    cell: (r) => r.name,
    value: (r) => r.name,
  },
  {
    key: "status",
    header: "Status",
    cell: (r) => r.status,
    value: (r) => r.status,
  },
  { key: "sharpe", header: "Sharpe", cell: () => "", value: (r) => r.sharpe },
  // Not searchable: no value.
  { key: "open", header: "Open", cell: () => "open" },
];

const rows: Row[] = [
  { name: "Momentum TPE", status: "completed", sharpe: 1.4 },
  { name: "Momentum grid", status: "failed", sharpe: null },
  { name: "Carry random", status: "completed", sharpe: 0.6 },
];

const names = (text: string) =>
  filterRows(rows, columns, text).map((r) => r.name);

describe("table filter", () => {
  it("matches every word in any column, ignoring case", () => {
    expect(names("")).toHaveLength(3);
    expect(names("momentum")).toEqual(["Momentum TPE", "Momentum grid"]);
    expect(names("MOMENTUM completed")).toEqual(["Momentum TPE"]);
    // A column without a value is not searched.
    expect(names("open")).toEqual([]);
  });

  it("looks in one column when a word names it, by key or header", () => {
    expect(names("status:failed")).toEqual(["Momentum grid"]);
    expect(names("studyname:carry")).toEqual(["Carry random"]);
    expect(names("nosuch:carry")).toEqual([]);
  });

  it("compares numbers and leaves out missing ones", () => {
    expect(names("sharpe>1")).toEqual(["Momentum TPE"]);
    expect(names("sharpe<=1.4")).toEqual(["Momentum TPE", "Carry random"]);
    expect(names("sharpe>=-1 carry")).toEqual(["Carry random"]);
    expect(names("sharpe<0")).toEqual([]);
  });

  it("parses words", () => {
    expect(parseFilter("  a  Status:Done x>=2 ")).toEqual([
      { kind: "text", column: null, text: "a" },
      { kind: "text", column: "status", text: "done" },
      { kind: "compare", column: "x", op: ">=", value: 2 },
    ]);
    // A trailing or leading colon is plain text.
    expect(parseFilter("a: :b")).toEqual([
      { kind: "text", column: null, text: "a:" },
      { kind: "text", column: null, text: ":b" },
    ]);
  });
});
