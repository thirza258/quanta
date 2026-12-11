import { afterEach, describe, expect, it, vi } from "vitest";
import { legacyLabTarget, workbenchSections } from "@/app/layout/navigation";
import {
  acquisitionLabel,
  algorithmLabel,
  datasetLabel,
  datasetVersion,
  formatStudyBest,
  objectivesLabel,
  pageInfo,
  pageQuery,
  runLink,
  studyTrials,
  toggleRun,
  walkHeadline,
  walkModeLabel,
  workbenchApi,
  type HubRun,
  type HubStudy,
  type HubWalkForwardRun,
} from "./workbench";

function run(overrides: Partial<HubRun> = {}): HubRun {
  return {
    id: "r1",
    number: 3,
    kind: "run",
    status: "completed",
    stage: "completed",
    progress: { done: 10, total: 10 },
    error: null,
    experiment: { id: "e1", number: 7, title: "Trend beats cash" },
    strategy: { name: "crossover", version: 1 },
    dataset: {
      kind: "synthetic",
      label: "Bull · seed 7 · 3y",
      synthetic: true,
    },
    risk: "LOW",
    metrics: null,
    created_at: "2026-12-10T10:00:00+00:00",
    started_at: null,
    finished_at: "2026-12-10T10:01:00+00:00",
    duration_ms: 60000,
    ...overrides,
  };
}

function study(overrides: Partial<HubStudy["study"]> = {}): HubStudy {
  return {
    ...run({ id: "s1", kind: "study" }),
    study: {
      algorithm: "tpe",
      objective: "sharpe",
      objectives: null,
      direction: "maximize",
      seed: 3,
      max_trials: 20,
      acquisition: null,
      xi: null,
      kappa: null,
      startup_trials: null,
      trials: { total: 20, complete: 18, failed: 1, pruned: 1 },
      best: {
        number: 4,
        value: 1.234,
        params: { fast: 10 },
        selection_sharpe: 1.234,
        out_of_sample_sharpe: 0.512,
        out_of_sample_return: 0.081,
        decay: 0.58,
      },
      pareto_size: null,
      deflated_sharpe: 0.91,
      pbo: 0.2,
      diagnostics: { deflated_sharpe: null, pbo: null },
      ...overrides,
    },
  };
}

const completedWalk = {
  status: "completed" as const,
  reason: null,
  mode: "rolling" as const,
  folds: 5,
  train_bars: 252,
  test_bars: 63,
  out_of_sample: {
    sharpe: 0.7,
    total_return: 0.12,
    cagr: 0.04,
    max_drawdown: -0.1,
  },
  base_out_of_sample_sharpe: 0.5,
  mean_in_sample_sharpe: 1.1,
  decay: 0.36,
  positive_folds: 4,
  distinct_choices: 2,
  span: { start: "2021-01-01", end: "2023-01-01", bars: 315 },
};

function walk(overrides: Partial<HubWalkForwardRun> = {}): HubWalkForwardRun {
  return {
    ...run(),
    current: true,
    walk_forward: completedWalk,
    nested: null,
    ...overrides,
  };
}

describe("workbench tabs", () => {
  it("declares the seven hub tabs in order, overview first", () => {
    expect(workbenchSections.map(([path]) => path)).toEqual([
      "",
      "studies",
      "walk-forward",
      "comparisons",
      "models",
      "artifacts",
      "sandbox",
    ]);
    // Title case, as page names.
    expect(workbenchSections.map(([, label]) => label)).toEqual([
      "Overview",
      "Studies",
      "Walk-Forward",
      "Comparisons",
      "Models",
      "Artifacts",
      "Sandbox",
    ]);
  });

  it("sends an old /lab link to the sandbox tab with its query and hash", () => {
    expect(legacyLabTarget("", "")).toBe("/workbench/sandbox");
    expect(legacyLabTarget("?tool=valuation", "")).toBe(
      "/workbench/sandbox?tool=valuation",
    );
    expect(legacyLabTarget("?experiment=abc&tool=market", "#guide")).toBe(
      "/workbench/sandbox?experiment=abc&tool=market#guide",
    );
  });
});

describe("pagination", () => {
  it("builds a query from a page and its filters, dropping empty ones", () => {
    expect(pageQuery({ offset: 0, limit: 20 })).toBe("offset=0&limit=20");
    expect(pageQuery({ offset: 40, limit: 20, mode: "nested" })).toBe(
      "offset=40&limit=20&mode=nested",
    );
    expect(pageQuery({ offset: 0, limit: 20, status: undefined })).toBe(
      "offset=0&limit=20",
    );
  });

  it("describes where a page sits in the list", () => {
    expect(pageInfo({ total: 45, offset: 0, limit: 20 })).toEqual({
      label: "1–20 of 45",
      previous: null,
      next: 20,
    });
    expect(pageInfo({ total: 45, offset: 40, limit: 20 })).toEqual({
      label: "41–45 of 45",
      previous: 20,
      next: null,
    });
    expect(pageInfo({ total: 0, offset: 0, limit: 20 })).toEqual({
      label: "0 of 0",
      previous: null,
      next: null,
    });
    // An offset past the end still steps back to a real page.
    expect(pageInfo({ total: 3, offset: 10, limit: 2 }).previous).toBe(2);
  });
});

describe("the API client", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("asks for one page of each list in one request", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        calls.push(url);
        return new Response(
          JSON.stringify({ runs: [], total: 0, offset: 0, limit: 20 }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          },
        );
      }),
    );
    await workbenchApi.overview();
    await workbenchApi.studies({ offset: 20, limit: 20 });
    await workbenchApi.walkForward({ offset: 0, limit: 20, mode: "nested" });
    await workbenchApi.runs({ offset: 0, limit: 50, status: "completed" });
    await workbenchApi.artifacts();
    expect(calls).toEqual([
      "/api/v1/research/workbench",
      "/api/v1/research/workbench/studies?offset=20&limit=20",
      "/api/v1/research/workbench/walk-forward?offset=0&limit=20&mode=nested",
      "/api/v1/research/workbench/runs?offset=0&limit=50&status=completed",
      "/api/v1/research/artifacts?limit=5",
    ]);
  });
});

describe("studies", () => {
  it("names the algorithm, and passes an unknown one through", () => {
    expect(algorithmLabel("tpe")).toBe("Bayesian (TPE)");
    expect(algorithmLabel("grid")).toBe("Grid search");
    // A newer server may know an algorithm this build does not.
    expect(algorithmLabel("future_sampler")).toBe("future_sampler");
    expect(algorithmLabel(null)).toBe("—");
  });

  it("describes a Gaussian-process study's acquisition, and nothing for others", () => {
    expect(algorithmLabel("gp")).toBe("Bayesian (Gaussian process)");
    expect(
      acquisitionLabel(
        study({
          algorithm: "gp",
          acquisition: "ei",
          xi: 0.01,
          startup_trials: 5,
        }).study,
      ),
    ).toBe("Expected improvement (ξ = 0.01) after 5 random trials");
    expect(
      acquisitionLabel(
        study({
          algorithm: "gp",
          acquisition: "ucb",
          kappa: 1.96,
          startup_trials: 3,
        }).study,
      ),
    ).toBe("Upper confidence bound (κ = 1.96) after 3 random trials");
    expect(acquisitionLabel(study().study)).toBeNull();
  });

  it("lists one objective, or every objective of a multi-objective study", () => {
    expect(objectivesLabel(study().study)).toBe("Sharpe ratio");
    expect(
      objectivesLabel(
        study({
          algorithm: "nsga2",
          objectives: ["sharpe", "turnover"],
        }).study,
      ),
    ).toBe("Sharpe ratio · Turnover");
    expect(objectivesLabel(study({ objective: null }).study)).toBe("—");
  });

  it("formats the best value in the objective's own unit", () => {
    expect(formatStudyBest(study().study)).toBe("1.23");
    expect(
      formatStudyBest(
        study({
          objective: "max_drawdown",
          best: { ...study().study.best!, value: -0.153 },
        }).study,
      ),
    ).toBe("-15.3%");
    expect(
      formatStudyBest(
        study({
          objective: "prediction_error",
          best: { ...study().study.best!, value: 0.4286 },
        }).study,
      ),
    ).toBe("42.9%");
    expect(formatStudyBest(study({ best: null }).study)).toBe("—");
    // A multi-objective study has a Pareto front, not a single best.
    expect(
      formatStudyBest(
        study({
          objectives: ["sharpe", "turnover"],
          best: null,
          pareto_size: 6,
        }).study,
      ),
    ).toBe("Pareto front of 6");
  });

  it("counts trials, or shows progress while the study runs", () => {
    expect(studyTrials(study())).toBe("18 of 20 complete");
    const running = {
      ...study({ trials: null }),
      status: "running" as const,
      progress: { done: 5, total: 20 },
    };
    expect(studyTrials(running)).toBe("5 of 20 run");
    expect(studyTrials({ ...running, status: "queued" })).toBe("Queued");
    expect(studyTrials({ ...running, status: "failed" })).toBe("—");
  });
});

describe("walk-forward", () => {
  it("headlines the nested result when there is one", () => {
    expect(walkHeadline(walk())).toEqual({
      label: "Single",
      result: completedWalk,
    });
    const nested = { ...completedWalk, mean_inner_validation_sharpe: 0.4 };
    expect(walkHeadline(walk({ nested }))).toEqual({
      label: "Nested",
      result: nested,
    });
    const skipped = { status: "skipped" as const, reason: "Too few bars." };
    expect(walkHeadline(walk({ walk_forward: skipped }))).toEqual({
      label: "Single",
      result: skipped,
    });
  });

  it("says which modes a run asked for", () => {
    expect(walkModeLabel(walk())).toBe("Single");
    expect(
      walkModeLabel(walk({ walk_forward: null, nested: completedWalk })),
    ).toBe("Nested");
    expect(walkModeLabel(walk({ nested: completedWalk }))).toBe(
      "Single + nested",
    );
  });
});

describe("links and labels", () => {
  it("opens that study in the experiment's optimization section", () => {
    expect(runLink(study())).toEqual({
      to: "/research/e1?study=s1#optimization",
      label: "Open study",
    });
  });

  it("opens the current run's validation, and any other run's report", () => {
    expect(runLink(walk())).toEqual({
      to: "/research/e1#validation",
      label: "Open validation",
    });
    expect(runLink(walk({ current: false }))).toEqual({
      to: "/research/runs/r1/report",
      label: "Run report",
    });
    expect(runLink(run({ status: "running" }))).toEqual({
      to: "/research/e1",
      label: "Open experiment",
    });
    expect(runLink(run())).toEqual({
      to: "/research/runs/r1/report",
      label: "Run report",
    });
  });

  it("marks generated data as simulated", () => {
    expect(datasetLabel(run().dataset)).toBe("Simulated data");
    expect(
      datasetLabel({ kind: "historical", label: "SPY", synthetic: false }),
    ).toBe("Historical data");
    expect(datasetLabel({ kind: null, label: null, synthetic: false })).toBe(
      "Data not recorded",
    );
  });

  it("names the dataset version a run read, once it has run", () => {
    const read = {
      kind: "synthetic" as const,
      label: "GBM · seed 7 · 3y",
      synthetic: true,
      key: "synthetic:gbm:abc",
      version: 2,
    };
    expect(datasetVersion(read)).toBe("GBM · seed 7 · 3y v2");
    expect(datasetVersion({ ...read, label: null })).toBe(
      "synthetic:gbm:abc v2",
    );
    expect(datasetVersion({ ...read, version: null })).toBe("—");
    // A row from an older server has no version.
    expect(datasetVersion({ kind: null, label: null, synthetic: false })).toBe(
      "—",
    );
  });
});

describe("choosing runs to compare", () => {
  it("adds and removes a run, keeping the order of choice", () => {
    expect(toggleRun([], "a")).toEqual(["a"]);
    expect(toggleRun(["a", "b"], "c")).toEqual(["a", "b", "c"]);
    expect(toggleRun(["a", "b", "c"], "b")).toEqual(["a", "c"]);
  });

  it("never holds more than the comparison allows", () => {
    const full = ["1", "2", "3", "4", "5", "6", "7", "8"];
    expect(toggleRun(full, "9")).toEqual(full);
    expect(toggleRun(full, "8")).toEqual(full.slice(0, 7));
  });
});
