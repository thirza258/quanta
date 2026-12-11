import {
  ACQUISITIONS,
  ALGORITHMS,
  bestSoFar,
  clampInteger,
  clampNumber,
  compareHref,
  defaultStartupTrials,
  describeAcquisition,
  GP_LIMITS,
  gpRequest,
  PARALLEL_ALGORITHMS,
  formatComparison,
  OBJECTIVES,
  frontLine,
  historyNote,
  objectiveValue,
  parameterAxis,
  parameterPoints,
  paretoPoints,
  scale,
  studyRecovery,
  formatTrialParams,
  parseConstraints,
  parseIds,
  parseSpace,
  rangesFromGrid,
  spaceFromGrid,
  trialCounts,
} from "@/features/research/model/optimization";
import type {
  ExperimentSpec,
  StudyAlgorithm,
  StudyRequest,
  StudySettings,
  Trial,
} from "@/features/research/model/registry";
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
    ).toEqual({
      complete: 2,
      failed: 0,
      pruned: 1,
      cancelled: 1,
      running: 0,
      interrupted: 0,
    });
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
    // Labs M18A: drawdown duration and time to recovery count bars.
    expect(formatComparison(12, "bars")).toBe("12 bars");
    expect(formatComparison(1, "bars")).toBe("1 bar");
  });

  it("offers the prediction-error and transaction-cost objectives (labs M18A)", () => {
    const found = Object.fromEntries(
      OBJECTIVES.map((o) => [o.id, o.direction]),
    );
    expect(found.prediction_error).toBe("minimize");
    expect(found.transaction_costs).toBe("minimize");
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

type Plotted = Pick<
  Trial,
  "number" | "status" | "value" | "feasible" | "params" | "objective_values"
>;

const plotted = (
  number: number,
  params: Trial["params"],
  value: number | null,
  extra: Partial<Plotted> = {},
): Plotted => ({
  number,
  status: "complete",
  value,
  feasible: true,
  params,
  objective_values: null,
  ...extra,
});

describe("search-space views (labs M14)", () => {
  const trials: Plotted[] = [
    plotted(0, { fast: 10, slow: 100 }, 0.4),
    plotted(1, { fast: 20, slow: 150 }, 0.9, { feasible: false }),
    plotted(2, { fast: 30, slow: 100 }, null),
    plotted(3, { fast: 40 }, 0.2),
    plotted(4, { fast: 50, slow: 200 }, 1.1, { status: "failed" }),
    plotted(5, { fast: 60, slow: 200 }, Number.NaN),
  ];

  it("plots each complete trial with a value against a parameter", () => {
    expect(parameterPoints(trials, "fast")).toEqual([
      { number: 0, x: 10, value: 0.4, feasible: true },
      { number: 1, x: 20, value: 0.9, feasible: false },
      { number: 3, x: 40, value: 0.2, feasible: true },
    ]);
    // A conditional parameter a trial does not set is left out.
    expect(parameterPoints(trials, "slow").map((p) => p.number)).toEqual([
      0, 1,
    ]);
  });

  it("uses a linear axis for numbers and bands for choices", () => {
    expect(parameterAxis(parameterPoints(trials, "fast"))).toEqual({
      kind: "linear",
      min: 10,
      max: 40,
    });
    const words = [
      plotted(0, { model: "tree" }, 1),
      plotted(1, { model: "linear" }, 2),
      plotted(2, { model: "tree" }, 3),
    ];
    const points = parameterPoints(words, "model");
    expect(points.map((p) => p.x)).toEqual(["tree", "linear", "tree"]);
    expect(parameterAxis(points, ["linear", "forest", "tree"])).toEqual({
      kind: "category",
      categories: ["linear", "tree"],
    });
    expect(parameterAxis([])).toEqual({ kind: "category", categories: [] });
  });

  it("scales values, and a flat domain to the middle", () => {
    expect(scale([0, 10], [100, 200])(2.5)).toBe(125);
    expect(scale([0, 10], [200, 100])(10)).toBe(100);
    expect(scale([3, 3], [0, 50])(3)).toBe(25);
  });

  it("reads each objective of a multi-objective trial", () => {
    const trial = plotted(0, {}, 1.2, { objective_values: [1.2, 30, null] });
    expect(objectiveValue(trial, 0)).toBe(1.2);
    expect(objectiveValue(trial, 1)).toBe(30);
    expect(objectiveValue(trial, 2)).toBeNull();
    expect(objectiveValue(plotted(1, {}, 0.5), 1)).toBeNull();
  });

  it("shapes the Pareto scatter and marks the stored front", () => {
    const study: Plotted[] = [
      plotted(0, {}, 1.0, { objective_values: [1.0, 20] }),
      plotted(1, {}, 2.0, { objective_values: [2.0, 30] }),
      plotted(2, {}, 0.5, { objective_values: [0.5, 10] }),
      plotted(3, {}, 3.0, { objective_values: [3.0, 5], feasible: false }),
      plotted(4, {}, 1.5, { objective_values: [1.5, null] }),
      plotted(5, {}, null, { status: "failed" }),
      plotted(6, {}, 0.8, { objective_values: [0.8, 25] }),
    ];
    const points = paretoPoints(study, [0, 1, 2]);
    expect(points).toEqual([
      { number: 0, x: 1.0, y: 20, onFront: true, feasible: true },
      { number: 1, x: 2.0, y: 30, onFront: true, feasible: true },
      { number: 2, x: 0.5, y: 10, onFront: true, feasible: true },
      { number: 3, x: 3.0, y: 5, onFront: false, feasible: false },
      { number: 6, x: 0.8, y: 25, onFront: false, feasible: true },
    ]);
    // The line joins the front along the x objective, best first.
    expect(frontLine(points, "maximize").map((p) => p.number)).toEqual([
      1, 0, 2,
    ]);
    expect(frontLine(points, "minimize").map((p) => p.number)).toEqual([
      2, 0, 1,
    ]);
    // Other axes: the second objective against the first.
    expect(paretoPoints(study, [0], 1, 0)[0]).toEqual({
      number: 0,
      x: 20,
      y: 1.0,
      onFront: true,
      feasible: true,
    });
  });

  it("counts running and interrupted trials", () => {
    expect(
      trialCounts([
        { status: "running" },
        { status: "interrupted" },
        { status: "complete" },
      ]),
    ).toEqual({
      complete: 1,
      failed: 0,
      pruned: 0,
      cancelled: 0,
      running: 1,
      interrupted: 1,
    });
  });

  it("notes retries and interruptions", () => {
    expect(historyNote(undefined)).toBeNull();
    expect(historyNote([])).toBeNull();
    expect(
      historyNote([{ attempt: 1, outcome: "failed", error: "timeout" }]),
    ).toBe("1 failed try");
    expect(
      historyNote([
        { attempt: 1, outcome: "interrupted" },
        { attempt: 2, outcome: "failed", error: "x" },
        { attempt: 2, outcome: "failed", error: "x" },
      ]),
    ).toBe("2 failed tries · interrupted in attempt 1");
  });

  it("reads a resumed study's recovery from its provenance", () => {
    const recovery = {
      attempt: 2,
      replayed: 5,
      interrupted: [5],
      diverged_at: null,
    };
    expect(studyRecovery({ study: { recovery } })).toEqual(recovery);
    expect(studyRecovery({ study: {} })).toBeNull();
    expect(studyRecovery({})).toBeNull();
    expect(studyRecovery(null)).toBeNull();
  });

  it("clamps the form's whole numbers to the server's bounds", () => {
    expect(clampInteger(12, 1, 8, 1)).toBe(8);
    expect(clampInteger(0, 1, 8, 1)).toBe(1);
    expect(clampInteger(Number.NaN, 5, 3600, 600)).toBe(600);
    expect(clampInteger(2.6, 0, 3, 1)).toBe(3);
  });
});

describe("Gaussian-process studies (labs M15A)", () => {
  it("offers gp with its three acquisition functions", () => {
    expect(ALGORITHMS.map((a) => a.id)).toContain("gp");
    expect(ACQUISITIONS.map((a) => [a.id, a.parameter])).toEqual([
      ["ei", "xi"],
      ["ucb", "kappa"],
      ["pi", "xi"],
    ]);
    expect(PARALLEL_ALGORITHMS).toContain("gp");
    expect(PARALLEL_ALGORITHMS).not.toContain("random" as StudyAlgorithm);
  });

  it("defaults the startup trials as the server does", () => {
    expect([2, 6, 12, 30, 200].map(defaultStartupTrials)).toEqual([
      2, 2, 4, 10, 10,
    ]);
  });

  it("sends only the chosen acquisition's parameter, within bounds", () => {
    expect(
      gpRequest({ acquisition: "ei", xi: 0.05, kappa: 3, startupTrials: null }),
    ).toEqual({ acquisition: "ei", xi: 0.05 });
    expect(
      gpRequest({ acquisition: "ucb", xi: 0.05, kappa: 3, startupTrials: 4 }),
    ).toEqual({ acquisition: "ucb", kappa: 3, startup_trials: 4 });
    expect(
      gpRequest({ acquisition: "pi", xi: 7, kappa: 3, startupTrials: 1 }),
    ).toEqual({ acquisition: "pi", xi: GP_LIMITS.maxXi, startup_trials: 2 });
    expect(
      gpRequest({
        acquisition: "ucb",
        xi: 0,
        kappa: Number.NaN,
        startupTrials: 500,
      }),
    ).toEqual({
      acquisition: "ucb",
      kappa: GP_LIMITS.defaultKappa,
      startup_trials: GP_LIMITS.maxStartup,
    });
    // The result is part of a typed request.
    const request: StudyRequest = {
      algorithm: "gp",
      objective: "sharpe",
      seed: 0,
      max_trials: 20,
      ...gpRequest({ acquisition: "ei", xi: 0.01, kappa: 2, startupTrials: 5 }),
    };
    expect(request.startup_trials).toBe(5);
  });

  it("clamps decimals to the server's bounds", () => {
    expect(clampNumber(1.5, 0, 1, 0.01)).toBe(1);
    expect(clampNumber(-0.2, 0, 1, 0.01)).toBe(0);
    expect(clampNumber(Number.NaN, 0, 1, 0.01)).toBe(0.01);
    expect(clampNumber(0.25, 0, 1, 0.01)).toBe(0.25);
  });

  it("describes a gp study's acquisition for its summary", () => {
    const settings = (
      extra: Partial<StudySettings>,
    ): Pick<
      StudySettings,
      "algorithm" | "acquisition" | "xi" | "kappa" | "startup_trials"
    > => ({ algorithm: "gp", ...extra });
    expect(
      describeAcquisition(
        settings({ acquisition: "ei", xi: 0.01, startup_trials: 10 }),
      ),
    ).toBe("Expected improvement (ξ = 0.01) after 10 random trials");
    expect(
      describeAcquisition(
        settings({ acquisition: "ucb", kappa: 1.96, startup_trials: 4 }),
      ),
    ).toBe("Upper confidence bound (κ = 1.96) after 4 random trials");
    expect(describeAcquisition(settings({ acquisition: "pi", xi: 0.2 }))).toBe(
      "Probability of improvement (ξ = 0.2)",
    );
    expect(describeAcquisition(settings({}))).toBeNull();
    expect(
      describeAcquisition({ algorithm: "tpe", acquisition: "ei" }),
    ).toBeNull();
    expect(describeAcquisition(null)).toBeNull();
  });
});
