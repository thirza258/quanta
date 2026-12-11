import type {
  Reproduction,
  RunSummary,
} from "@/features/research/model/registry";
import {
  cancelState,
  copyActionState,
  latestCopy,
  verdictSummary,
} from "@/features/research/model/runActions";
import { describe, expect, it } from "vitest";

const run = (overrides: Partial<RunSummary> = {}): RunSummary => ({
  id: "r1",
  experiment_id: "e1",
  number: 1,
  kind: "run",
  rerun_of: null,
  status: "completed",
  stage: "completed",
  progress: { done: 4, total: 4 },
  summary: {},
  reproduction: null,
  strategy: { id: "s", name: "trend", version: 1, sha256: "a".repeat(64) },
  error: null,
  created_at: "2026-12-01T00:00:00Z",
  started_at: null,
  finished_at: null,
  duration_ms: null,
  job: null,
  ...overrides,
});

const reproduction = (overrides: Partial<Reproduction> = {}): Reproduction => ({
  verdict: "identical",
  inputs: [],
  changed_inputs: [],
  output_identical: true,
  metric_differences: [],
  largest_relative_difference: 0,
  ...overrides,
});

describe("reproduce, re-run and fork buttons", () => {
  it("are enabled with a completed run and nothing in progress", () => {
    expect(
      copyActionState({ hasRun: true, running: false, busy: null }),
    ).toEqual({ disabled: false, title: undefined });
  });

  it("need a completed run first", () => {
    expect(
      copyActionState({ hasRun: false, running: false, busy: null }),
    ).toEqual({ disabled: true, title: "Complete a run first" });
  });

  it("wait while a run or another action is in progress", () => {
    expect(
      copyActionState({ hasRun: true, running: true, busy: null }),
    ).toEqual({ disabled: true, title: "A run is in progress" });
    expect(
      copyActionState({ hasRun: true, running: false, busy: "fork" }),
    ).toEqual({ disabled: true, title: "Another action is in progress" });
  });
});

describe("the cancel button", () => {
  it("is offered for a queued or running run, even while it runs", () => {
    for (const status of ["queued", "running"] as const)
      expect(cancelState(run({ status }), false)).toEqual({
        visible: true,
        disabled: false,
        label: "Cancel run",
      });
  });

  it("is hidden once the run has ended", () => {
    for (const status of ["completed", "failed", "interrupted"] as const)
      expect(cancelState(run({ status }), false).visible).toBe(false);
    expect(cancelState(null, false).visible).toBe(false);
  });

  it("is disabled while the request is sent and once the job is cancelling", () => {
    expect(cancelState(run({ status: "running" }), true)).toEqual({
      visible: true,
      disabled: true,
      label: "Cancelling…",
    });
    const cancelling = run({
      status: "running",
      job: {
        id: "j",
        state: "cancelling",
        attempts: 1,
        deadline_at: null,
        heartbeat_at: null,
        error: null,
        usage: {},
        created_at: "",
        started_at: null,
        finished_at: null,
      },
    });
    expect(cancelState(cancelling, false)).toEqual({
      visible: true,
      disabled: true,
      label: "Cancelling…",
    });
  });
});

describe("the reproduction verdict", () => {
  it("says a pinned reproduction was identical", () => {
    const summary = verdictSummary(reproduction(), "reproduce");
    expect(summary.label).toBe("Identical");
    expect(summary.tone).toBe("pass");
    expect(summary.text).toBe(
      "The reproduction on the pinned dataset version reproduced every output exactly.",
    );
    expect(summary.changed).toEqual([]);
  });

  it("names the inputs that differ", () => {
    const summary = verdictSummary(
      reproduction({
        verdict: "different",
        output_identical: false,
        changed_inputs: ["Dataset", "Environment"],
      }),
      "rerun",
    );
    expect(summary.label).toBe("Different");
    expect(summary.tone).toBe("fail");
    expect(summary.text).toBe(
      "The re-run on current data did not match the original run. Changed inputs: Dataset, Environment.",
    );
    expect(summary.changed).toEqual(["Dataset", "Environment"]);
  });

  it("says when outputs differ although no input changed", () => {
    const summary = verdictSummary(
      reproduction({ verdict: "different", output_identical: false }),
      "reproduce",
    );
    expect(summary.text).toContain("No recorded input changed.");
  });
});

describe("latestCopy", () => {
  it("picks the newest completed reproduction or re-run of the run", () => {
    const runs = [
      run({ id: "r1", number: 1 }),
      run({ id: "r2", number: 2, kind: "rerun", rerun_of: "r1" }),
      run({ id: "r3", number: 3, kind: "reproduce", rerun_of: "r1" }),
      run({
        id: "r4",
        number: 4,
        kind: "reproduce",
        rerun_of: "r1",
        status: "failed",
      }),
      run({ id: "r5", number: 5, kind: "rerun", rerun_of: "other" }),
    ];
    expect(latestCopy(runs, "r1")?.id).toBe("r3");
    expect(latestCopy(runs, "none")).toBeNull();
    expect(latestCopy(runs, null)).toBeNull();
  });
});
