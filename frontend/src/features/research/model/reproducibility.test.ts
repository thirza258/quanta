import type {
  CurrentEnvironment,
  Provenance,
  RunDetail,
  RunSummary,
} from "@/features/research/model/registry";
import {
  buildReport,
  reportDocument,
  reportFilename,
  reproductionsOf,
} from "@/features/research/model/reproducibility";
import { describe, expect, it } from "vitest";

const H = (c: string) => c.repeat(64);

const provenance = (overrides: Partial<Provenance> = {}): Provenance => ({
  quanta_version: "0.1.0",
  engine: { name: "quanta-research", version: "1.0.0", sha256: H("e") },
  environment: {
    python: "3.14.0",
    implementation: "CPython",
    numpy: "2.3.0",
    platform: "Linux-x86_64",
    sha256: H("1"),
    lockfile_sha256: H("2"),
    engine_abi: 7,
    engine_lib_sha256: H("3"),
    image: "quanta-backend:abc",
    cpu_count: 2,
  },
  runtime: "guided",
  git_commit: "c".repeat(40),
  code_revision_source: "env",
  dataset: {
    kind: "synthetic",
    key: "synthetic:0123",
    label: "Trend regime",
    source: "Synthetic",
    version: 1,
    version_id: "dv1",
    version_sha256: H("4"),
    sha256: H("5"),
    bars: 756,
    start: "2020-01-01",
    end: "2022-12-30",
  },
  strategy: { id: "s1", name: "trend", version: 2, sha256: H("6") },
  config_sha256: H("7"),
  seeds: { dataset: 42, random_timing: 7, alternative_paths: [1, 2] },
  configurations: 4,
  prior_trials: 3,
  result_sha256: H("8"),
  hardware: {
    cpu_model: "Example CPU 3000",
    cpu_count: 2,
    memory_bytes: 8 * 2 ** 30,
    memory_limit_bytes: null,
  },
  packages: {
    count: 2,
    sha256: H("a"),
    items: ["numpy==2.3.0", "pandas==2.3.1"],
  },
  ...overrides,
});

const current = (
  overrides: Partial<CurrentEnvironment["environment"]> = {},
): CurrentEnvironment => {
  const recorded = provenance();
  return {
    quanta_version: recorded.quanta_version,
    engine: recorded.engine,
    environment: { ...recorded.environment, ...overrides },
    runtime: recorded.runtime,
    git_commit: recorded.git_commit,
    hardware: recorded.hardware,
    packages: { count: 2, sha256: H("a") },
    package_changes: { added: [], removed: [], changed: [] },
    code_revision_source: "env",
    worker: "embedded",
  };
};

const run = (prov: RunDetail["provenance"] = provenance()): RunDetail =>
  ({
    id: "run-1",
    experiment_id: "exp-1",
    number: 3,
    kind: "run",
    rerun_of: null,
    status: "completed",
    stage: "completed",
    progress: { done: 4, total: 4 },
    summary: {},
    reproduction: null,
    strategy: { id: "s1", name: "trend", version: 2, sha256: H("6") },
    error: null,
    created_at: "2026-12-01T00:00:00Z",
    started_at: "2026-12-01T00:00:01Z",
    finished_at: "2026-12-01T00:00:05Z",
    duration_ms: 4000,
    job: null,
    spec: {
      experiment: { strategy: { name: "trend" } },
      strategy: { id: "s1", name: "trend", version: 2, sha256: H("6") },
    },
    provenance: prov,
    results: null,
  }) as unknown as RunDetail;

const row = (report: ReturnType<typeof buildReport>, id: string) =>
  report.sections.flatMap((s) => s.rows).find((r) => r.id === id);

describe("buildReport", () => {
  it("shows every fact the PRD asks for", () => {
    const report = buildReport(run(), current());
    const ids = report.sections.flatMap((s) => s.rows.map((r) => r.id));
    for (const id of [
      "python",
      "lockfile",
      "engine_abi",
      "image",
      "platform",
      "cpu_count",
      "git_commit",
      "dataset_version_sha256",
      "dataset_sha256",
      "config_sha256",
    ])
      expect(ids).toContain(id);
    expect(report.sections.map((s) => s.id)).toEqual([
      "environment",
      "engine",
      "code",
      "dataset",
      "seeds",
      "configuration",
    ]);
    expect(row(report, "lockfile")).toMatchObject({
      label: "Dependency lockfile",
      recorded: H("2"),
      current: H("2"),
      drift: "same",
      hash: true,
    });
    expect(row(report, "engine_abi")?.recorded).toBe("7");
    expect(row(report, "cpu_count")?.recorded).toBe("2");
  });

  it("shows hardware and packages, and lists package differences", () => {
    const changes = {
      added: ["scipy==1.17.0"],
      removed: ["pandas==2.3.1"],
      changed: [{ name: "numpy", from: "2.3.0", to: "2.4.0" }],
    };
    const report = buildReport(run(), {
      ...current(),
      packages: { count: 2, sha256: H("b") },
      package_changes: changes,
    });
    expect(row(report, "cpu_model")?.recorded).toBe("Example CPU 3000");
    expect(row(report, "memory")?.recorded).toBe("8.0 GiB");
    expect(row(report, "memory_limit")).toMatchObject({
      recorded: "None",
      drift: "same",
    });
    expect(row(report, "packages")).toMatchObject({
      drift: "changed",
      hash: true,
    });
    expect(report.packages).toEqual(changes);
  });

  it("does not compare hardware or packages a run never recorded", () => {
    const old = provenance({ hardware: undefined, packages: undefined });
    const report = buildReport(run(old), {
      ...current(),
      package_changes: null,
    });
    expect(row(report, "cpu_model")?.drift).toBe("unknown");
    expect(row(report, "packages")?.drift).toBe("unknown");
    expect(report.packages).toBeNull();
    expect(report.drift.changed).toEqual([]);
  });

  it("finds no drift when the environment is unchanged", () => {
    const report = buildReport(run(), current());
    expect(report.drift.changed).toEqual([]);
    expect(report.drift.compared).toBeGreaterThan(10);
    expect(report.drift.unknown).toBe(0);
  });

  it("names the facts that drifted", () => {
    const report = buildReport(
      run(),
      current({ python: "3.14.1", lockfile_sha256: H("9") }),
    );
    expect(report.drift.changed).toEqual([
      "Python version",
      "Dependency lockfile",
    ]);
    expect(row(report, "python")).toMatchObject({
      recorded: "3.14.0",
      current: "3.14.1",
      drift: "changed",
    });
  });

  it("does not compare run-specific facts with the environment", () => {
    const report = buildReport(run(), current());
    for (const id of ["dataset_sha256", "seed_dataset", "config_sha256"])
      expect(row(report, id)?.drift).toBeUndefined();
  });

  it("marks facts a run stored before they existed as not recorded", () => {
    const report = buildReport(
      run({
        ...provenance(),
        environment: {
          python: "3.14.0",
          implementation: "CPython",
          numpy: "2.3.0",
          platform: "Linux-x86_64",
          sha256: H("1"),
        },
        git_commit: null,
        code_revision_source: undefined,
        prior_trials: undefined,
      }),
      current(),
    );
    expect(row(report, "lockfile")).toMatchObject({
      recorded: null,
      drift: "unknown",
    });
    expect(row(report, "git_commit")?.recorded).toBeNull();
    expect(row(report, "prior_trials")?.recorded).toBeNull();
    expect(report.drift.changed).toEqual([]);
    expect(report.drift.unknown).toBeGreaterThanOrEqual(6);
  });

  it("cannot compare without the current environment", () => {
    const report = buildReport(run(), null);
    expect(row(report, "python")).toMatchObject({
      recorded: "3.14.0",
      current: null,
      drift: "unknown",
    });
    expect(report.drift.compared).toBe(0);
  });

  it("lists every seed, including a study's and a list of paths", () => {
    const report = buildReport(run(), current());
    const seeds = report.sections.find((s) => s.id === "seeds")!.rows;
    expect(seeds.map((r) => [r.label, r.recorded])).toEqual([
      ["Dataset seed", "42"],
      ["Random timing seed", "7"],
      ["Alternative path seeds", "1, 2"],
    ]);
    const historical = buildReport(
      run(provenance({ seeds: { dataset: null, alternative_paths: [] } })),
      null,
    );
    expect(
      historical.sections
        .find((s) => s.id === "seeds")!
        .rows.map((r) => [r.label, r.recorded]),
    ).toEqual([
      ["Dataset seed", "None"],
      ["Alternative path seeds", "None"],
    ]);
    const study = buildReport(run(provenance({ seeds: { study: 9 } })), null);
    expect(study.sections.find((s) => s.id === "seeds")!.rows).toEqual([
      { id: "seed_study", label: "Study seed", recorded: "9" },
    ]);
  });

  it("says when a run recorded no provenance", () => {
    const report = buildReport(run({}), current());
    expect(report.recorded).toBe(false);
    expect(report.sections).toEqual([]);
  });

  it("reports whether the data was pinned", () => {
    const pinned = provenance();
    pinned.dataset = { ...pinned.dataset, pinned: true };
    expect(row(buildReport(run(pinned), null), "dataset_read")?.recorded).toBe(
      "The retained bytes of the pinned version",
    );
    expect(row(buildReport(run(), null), "dataset_read")?.recorded).toBe(
      "The data current when it ran",
    );
  });
});

describe("reproductionsOf", () => {
  const summary = (overrides: Partial<RunSummary>): RunSummary =>
    ({ ...run(), ...overrides }) as RunSummary;

  it("lists the completed copies of a run, newest first, with their verdicts", () => {
    const verdict = {
      verdict: "identical" as const,
      inputs: [],
      changed_inputs: [],
      output_identical: true,
      metric_differences: [],
      largest_relative_difference: 0,
    };
    const copies = reproductionsOf(
      [
        summary({ id: "run-1", number: 3 }),
        summary({
          id: "c1",
          number: 4,
          kind: "rerun",
          rerun_of: "run-1",
          reproduction: { ...verdict, verdict: "different" },
        }),
        summary({
          id: "c2",
          number: 5,
          kind: "reproduce",
          rerun_of: "run-1",
          reproduction: verdict,
        }),
        summary({
          id: "c3",
          number: 6,
          kind: "reproduce",
          rerun_of: "run-1",
          status: "running",
        }),
      ],
      "run-1",
    );
    expect(copies.map((c) => [c.id, c.reproduction?.verdict])).toEqual([
      ["c2", "identical"],
      ["c1", "different"],
    ]);
  });
});

describe("the JSON export", () => {
  it("carries the run, the recorded facts, the config snapshot and the drift", () => {
    const detail = run();
    const env = current({ python: "3.14.1" });
    const report = buildReport(detail, env);
    const document = reportDocument(
      detail,
      env,
      report,
      [],
      "2026-12-10T00:00:00Z",
    );
    expect(document).toMatchObject({
      format: "quanta.reproducibility-report",
      version: 1,
      generated_at: "2026-12-10T00:00:00Z",
      run: {
        id: "run-1",
        number: 3,
        experiment_id: "exp-1",
        kind: "run",
        status: "completed",
      },
      recorded: detail.provenance,
      configuration: detail.spec.experiment,
      current_environment: env,
      reproductions: [],
    });
    expect(document.drift).toContainEqual({
      id: "python",
      label: "Python version",
      recorded: "3.14.0",
      current: "3.14.1",
      status: "changed",
    });
    // Round-trips as JSON.
    expect(JSON.parse(JSON.stringify(document))).toEqual(document);
    expect(reportFilename(detail)).toBe(
      "quanta-run-3-reproducibility-report.json",
    );
  });
});
