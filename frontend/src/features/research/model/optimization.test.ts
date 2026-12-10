import {
  bestSoFar,
  compareHref,
  formatComparison,
  formatTrialParams,
  parseConstraints,
  parseIds,
  parseSpace,
  rangesFromGrid,
  spaceFromGrid,
  trialCounts,
} from "@/features/research/model/optimization";
import type { ExperimentSpec, Trial } from "@/features/research/model/registry";
import { describe, expect, it } from "vitest";

const spec = {
  strategy: {
    parameters: [
      { name: "fast", values: [10, 20] },
      { name: "slow", values: [100, 150, 200] },
      { name: "scale", values: [0.5] },
    ],
  },
} as unknown as ExperimentSpec;

const trial = (
  number: number,
  status: Trial["status"],
  value: number | null,
  feasible: boolean | null = true,
) => ({ number, status, value, feasible });

describe("study helpers", () => {
  it("turns the grid into a categorical space in grid order", () => {
    expect(spaceFromGrid(spec)).toEqual({
      fast: { type: "categorical", choices: [10, 20] },
      slow: { type: "categorical", choices: [100, 150, 200] },
      scale: { type: "categorical", choices: [0.5] },
    });
  });

  it("offers ranges spanning each grid parameter", () => {
    expect(rangesFromGrid(spec)).toEqual({
      fast: { type: "integer", low: 10, high: 20 },
      slow: { type: "integer", low: 100, high: 200 },
      scale: { type: "categorical", choices: [0.5] },
    });
  });

  it("parses the search-space editor and explains what is wrong", () => {
    expect(
      parseSpace('{"fast": {"type": "integer", "low": 1, "high": 5}}'),
    ).toEqual({
      ok: true,
      value: { fast: { type: "integer", low: 1, high: 5 } },
    });
    expect(parseSpace("{").ok).toBe(false);
    expect(parseSpace("[]")).toMatchObject({ ok: false });
    expect(parseSpace('{"fast": 3}')).toEqual({
      ok: false,
      error: 'fast must be an object with a "type".',
    });
    expect(parseSpace('{"fast": {"low": 1}}')).toEqual({
      ok: false,
      error: 'fast needs a "type".',
    });
  });

  it("reads constraints one per line", () => {
    expect(parseConstraints("fast < slow\n\n  fast * 3 < slow  \n")).toEqual([
      "fast < slow",
      "fast * 3 < slow",
    ]);
  });

  it("tracks the best feasible complete value, by direction", () => {
    const trials = [
      trial(2, "complete", 0.9, false),
      trial(0, "complete", 0.5),
      trial(1, "failed", null),
      trial(3, "pruned", 2),
      trial(4, "complete", 0.7),
      trial(5, "complete", 0.6),
    ];
    expect(bestSoFar(trials, "maximize").map((p) => p.best)).toEqual([
      0.5, 0.5, 0.5, 0.5, 0.7, 0.7,
    ]);
    expect(bestSoFar(trials, "minimize").map((p) => p.best)).toEqual([
      0.5, 0.5, 0.5, 0.5, 0.5, 0.5,
    ]);
    expect(bestSoFar([trial(0, "failed", null)], "maximize")).toEqual([
      { number: 0, best: null },
    ]);
  });

  it("counts trials by status", () => {
    expect(
      trialCounts([
        { status: "complete" },
        { status: "complete" },
        { status: "pruned" },
        { status: "cancelled" },
      ]),
    ).toEqual({ complete: 2, failed: 0, pruned: 1, cancelled: 1 });
  });

  it("formats parameters in the space's order", () => {
    expect(
      formatTrialParams({ slow: 120, fast: 0.123456, model: "a" }, [
        "fast",
        "slow",
      ]),
    ).toBe("fast=0.1235 · slow=120 · model=a");
    expect(formatTrialParams({}, [])).toBe("—");
  });
});

describe("comparison helpers", () => {
  it("formats each unit and shows a dash for missing values", () => {
    expect(formatComparison(0.1234, "percent")).toBe("12.3%");
    expect(formatComparison(1.234, "ratio")).toBe("1.23");
    expect(formatComparison(5, "bps")).toBe("5 bps");
    expect(formatComparison(12.5, "bps")).toBe("12.5 bps");
    expect(formatComparison(41.6, "count")).toBe("42");
    expect(formatComparison(null, "ratio")).toBe("—");
    expect(formatComparison(Number.NaN, "number")).toBe("—");
  });

  it("builds and reads the comparison link", () => {
    const href = compareHref({ experiments: ["a", "b"], runs: ["r"] });
    expect(href).toBe("/research/compare?experiments=a%2Cb&runs=r");
    const query = new URLSearchParams(href.split("?")[1]);
    expect(parseIds(query.get("experiments"))).toEqual(["a", "b"]);
    expect(parseIds(" a, ,a,b ")).toEqual(["a", "b"]);
    expect(parseIds(null)).toEqual([]);
  });
});
