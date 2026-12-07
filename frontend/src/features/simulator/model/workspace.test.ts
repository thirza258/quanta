import { describe, expect, it } from "vitest";
import { sortRows, type Sort } from "../components/SortHeader";
import { tone } from "./format";
import { GLOSSARY } from "./glossary";
import { LAYOUT, normalizePreferences } from "./preferences";

describe("workspace layout bounds", () => {
  const symbols = ["NVRA", "CLDS"];

  it("brings a layout saved under the old bounds inside the current ones", () => {
    // 250px and 130px were the minima before the type scale was raised. A
    // workspace saved then must not come back too narrow to read.
    const p = normalizePreferences(
      { rightWidth: 250, bottomHeight: 130 },
      symbols,
      "1m",
    );
    expect(p.rightWidth).toBe(LAYOUT.right.min);
    expect(p.bottomHeight).toBe(LAYOUT.bottom.min);
  });

  it("keeps a layout that is already inside them", () => {
    const p = normalizePreferences(
      { rightWidth: 400, bottomHeight: 300 },
      symbols,
      "1m",
    );
    expect(p.rightWidth).toBe(400);
    expect(p.bottomHeight).toBe(300);
  });

  it("clamps a layout dragged beyond the maximum", () => {
    const p = normalizePreferences(
      { rightWidth: 9000, bottomHeight: 9000 },
      symbols,
      "1m",
    );
    expect(p.rightWidth).toBe(LAYOUT.right.max);
    expect(p.bottomHeight).toBe(LAYOUT.bottom.max);
  });

  it("the defaults sit inside the bounds", () => {
    const p = normalizePreferences({}, symbols, "1m");
    expect(p.rightWidth).toBeGreaterThanOrEqual(LAYOUT.right.min);
    expect(p.rightWidth).toBeLessThanOrEqual(LAYOUT.right.max);
    expect(p.bottomHeight).toBeGreaterThanOrEqual(LAYOUT.bottom.min);
    expect(p.bottomHeight).toBeLessThanOrEqual(LAYOUT.bottom.max);
  });
});

describe("blotter sorting", () => {
  type Row = { symbol: string; pnl: number | null };
  const rows: Row[] = [
    { symbol: "CLDS", pnl: -40 },
    { symbol: "NVRA", pnl: 120 },
    { symbol: "ZEPH", pnl: null },
    { symbol: "VLOC", pnl: 5 },
  ];
  const values = {
    symbol: (r: Row) => r.symbol,
    pnl: (r: Row) => r.pnl,
  };

  it("leaves the order the engine produced alone when nothing is chosen", () => {
    expect(sortRows(rows, null, values)).toBe(rows);
  });

  it("sorts a figure highest first", () => {
    const out = sortRows(rows, { key: "pnl", dir: -1 }, values);
    expect(out.map((r) => r.symbol)).toEqual(["NVRA", "VLOC", "CLDS", "ZEPH"]);
  });

  it("sorts a figure lowest first", () => {
    const out = sortRows(rows, { key: "pnl", dir: 1 }, values);
    expect(out.map((r) => r.symbol)).toEqual(["CLDS", "VLOC", "NVRA", "ZEPH"]);
  });

  it("puts a missing figure last whichever way the column points", () => {
    // An unknown number is not a small one. Sorting it to the bottom of an
    // ascending column would read as if it were the worst result.
    for (const dir of [1, -1] as const) {
      const out = sortRows(rows, { key: "pnl", dir }, values);
      expect(out[out.length - 1].symbol).toBe("ZEPH");
    }
  });

  it("sorts text alphabetically", () => {
    const out = sortRows(rows, { key: "symbol", dir: 1 }, values);
    expect(out.map((r) => r.symbol)).toEqual(["CLDS", "NVRA", "VLOC", "ZEPH"]);
  });

  it("does not mutate the rows it was given", () => {
    const before = rows.map((r) => r.symbol);
    sortRows(rows, { key: "pnl", dir: -1 }, values);
    expect(rows.map((r) => r.symbol)).toEqual(before);
  });

  it("ignores a sort on a column it has no accessor for", () => {
    const out = sortRows(rows, { key: "nothing", dir: 1 } as Sort, values);
    expect(out).toBe(rows);
  });
});

describe("the glossary", () => {
  it("defines every term it claims to", () => {
    for (const [key, term] of Object.entries(GLOSSARY)) {
      expect(term.label, key).toMatch(/\S/);
      expect(term.text.length, key).toBeGreaterThan(40);
    }
  });

  it("states the rules this engine actually applies", () => {
    // These three numbers come from backend/quanta/domain/simulator_margin.py.
    // If one changes there, the help has to change with it, and this test is
    // what makes that a failure rather than a quietly wrong explanation.
    expect(GLOSSARY.buyingPower.text).toContain("50%");
    expect(GLOSSARY.maintenance.text).toContain("30%");
    expect(GLOSSARY.borrow.text).toContain("5% a year");
  });

  it("describes equity as cash plus positions, not as cash", () => {
    expect(GLOSSARY.equity.text).toMatch(/cash plus/i);
    expect(GLOSSARY.gross.text).toMatch(/no netting|not netted/i);
  });
});

describe("the gain-and-loss class", () => {
  it("gives a gain and a loss their own classes", () => {
    expect(tone(12.5)).toBe("sim-up");
    expect(tone(-0.01)).toBe("sim-down");
    expect(tone("120.00")).toBe("sim-up");
    expect(tone("-4.20")).toBe("sim-down");
  });

  it("leaves an unchanged figure in the ordinary text colour", () => {
    // §11: painting $0.00 green says the account made money.
    expect(tone(0)).toBe("");
    expect(tone("0.00")).toBe("");
    expect(tone(-0)).toBe("");
  });

  it("does not call an absent or undefined figure a loss", () => {
    expect(tone(null)).toBe("");
    expect(tone(undefined)).toBe("");
    expect(tone(Number.NaN)).toBe("");
    expect(tone("")).toBe("");
    expect(tone(Number.POSITIVE_INFINITY)).toBe("");
  });
});
