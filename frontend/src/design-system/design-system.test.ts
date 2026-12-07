import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { format, toCsv } from "./index";
import type { Column } from "./index";

/**
 * The formatting rules in §9 are financial requirements, not presentation
 * preferences, so they are tested rather than left to each caller.
 */

describe("format.currency", () => {
  it("writes the convention the PRD specifies", () => {
    expect(format.currency(102450.25)).toBe("$102,450.25");
  });
  it("keeps two decimals on a whole amount", () => {
    expect(format.currency(100000)).toBe("$100,000.00");
  });
  it("never shows a missing amount as zero", () => {
    expect(format.currency(null)).toBe("—");
    expect(format.currency(undefined)).toBe("—");
    expect(format.currency(Number.NaN)).toBe("—");
  });
  it("shows a loss with its sign", () => {
    expect(format.currency(-240.5)).toBe("-$240.50");
  });
});

describe("format.percent", () => {
  it("signs a gain and a loss", () => {
    expect(format.percent(2.45)).toBe("+2.45%");
    expect(format.percent(-1.25)).toBe("-1.25%");
  });
  it("leaves zero unsigned", () => {
    expect(format.percent(0)).toBe("0.00%");
  });
  it("never shows a missing percentage as zero", () => {
    expect(format.percent(null)).toBe("—");
    expect(format.percent(undefined)).toBe("—");
  });
});

describe("format.shares", () => {
  it("groups thousands", () => {
    expect(format.shares(1250)).toBe("1,250");
  });
  it("distinguishes no position from an unknown one", () => {
    expect(format.shares(0)).toBe("0");
    expect(format.shares(null)).toBe("—");
  });
});

describe("format.ratio", () => {
  it("tells an undefined ratio apart from a missing one", () => {
    // A Sharpe ratio with no variance is undefined, not absent.
    expect(format.ratio(Number.POSITIVE_INFINITY)).toBe("N/A");
    expect(format.ratio(Number.NaN)).toBe("N/A");
    expect(format.ratio(null)).toBe("—");
  });
  it("keeps a real ratio to two decimals", () => {
    expect(format.ratio(1.234)).toBe("1.23");
    expect(format.ratio(0)).toBe("0.00");
  });
});

type Row = { symbol: string; qty: number | null };
const columns: Column<Row>[] = [
  { key: "symbol", header: "Symbol", cell: (r) => r.symbol, value: (r) => r.symbol },
  {
    key: "qty",
    header: "Quantity",
    cell: (r) => format.shares(r.qty),
    value: (r) => r.qty,
    align: "right",
  },
];

describe("toCsv", () => {
  it("exports a header row and the sort values", () => {
    const csv = toCsv(columns, [
      { symbol: "NVRA", qty: 25 },
      { symbol: "AXL", qty: null },
    ]);
    expect(csv).toBe("Symbol,Quantity\nNVRA,25\nAXL,");
  });
  it("quotes a field containing a comma", () => {
    const csv = toCsv(
      [{ key: "n", header: "Name", cell: (r: { n: string }) => r.n, value: (r) => r.n }],
      [{ n: "Novara, Inc" }],
    );
    expect(csv).toBe('Name\n"Novara, Inc"');
  });
});

describe("the stylesheet stays on tokens", () => {
  const css = readFileSync(
    fileURLToPath(new URL("./design-system.css", import.meta.url)),
    "utf8",
  );
  it("states no colour of its own", () => {
    // #fff on a saturated status fill is the one exception, and it is checked
    // for contrast in tokens.test.ts.
    const literals = (css.match(/:\s*#[0-9a-fA-F]{3,8}/g) ?? []).filter(
      (m) => !/#fff\b/.test(m),
    );
    expect(literals).toEqual([]);
  });
  it("turns table rows into cards below the tablet breakpoint", () => {
    expect(css).toMatch(/@media \(max-width: 767px\)/);
    expect(css).toMatch(/content: attr\(data-label\)/);
  });
});
