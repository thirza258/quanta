import { afterEach, describe, expect, it, vi } from "vitest";

import { dataApi } from "@/features/data/api/client";
import { marketApi, SimulationRefused } from "@/features/marketsim/api/client";
import { riskApi } from "@/features/risk/api/client";
import { ApiError } from "@/shared/api/client";

import {
  type LabJob,
  isLabJob,
  jobError,
  labJobsApi,
  progressText,
  waitForJob,
} from "./jobs";

function job(changes: Partial<LabJob> = {}): LabJob {
  return {
    id: "job-1",
    kind: "simulation",
    subject_id: "sub-1",
    state: "queued",
    attempts: 0,
    max_attempts: 2,
    deadline_seconds: 900,
    deadline_at: null,
    progress: {},
    error: null,
    refusal: null,
    created_at: "2026-12-11T00:00:00Z",
    started_at: null,
    finished_at: null,
    ...changes,
  };
}

type Answer = { status: number; body: unknown };

/** Answer each fetch in turn; record the URLs and methods asked for. */
function script(...answers: Answer[]) {
  const calls: { url: string; method: string }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      calls.push({ url, method: init.method ?? "GET" });
      const next = answers.shift();
      if (!next) throw new Error(`unexpected fetch ${url}`);
      return new Response(JSON.stringify(next.body), { status: next.status });
    }),
  );
  return calls;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("lab jobs", () => {
  it("tells a queued job from a finished resource", () => {
    expect(isLabJob(job())).toBe(true);
    expect(isLabJob({ id: "s", seed: 1 })).toBe(false);
    expect(isLabJob({ id: "r", state: "completed" })).toBe(false);
    expect(isLabJob(null)).toBe(false);
  });

  it("polls until the job ends and reports each state", async () => {
    vi.useFakeTimers();
    const calls = script(
      { status: 200, body: job({ state: "running" }) },
      { status: 200, body: job({ state: "completed" }) },
    );
    const seen: string[] = [];
    const ended = waitForJob(job(), (j) => seen.push(j.state), 10);
    await vi.runAllTimersAsync();
    expect((await ended).state).toBe("completed");
    expect(seen).toEqual(["queued", "running", "completed"]);
    expect(calls.map((c) => c.url)).toEqual([
      "/api/v1/labs/jobs/job-1",
      "/api/v1/labs/jobs/job-1",
    ]);
  });

  it("cancels with a POST", async () => {
    const calls = script({ status: 202, body: job({ state: "cancelling" }) });
    await labJobsApi.cancel("job/1");
    expect(calls[0]).toEqual({
      url: "/api/v1/labs/jobs/job%2F1/cancel",
      method: "POST",
    });
  });

  it("turns an ended job into the error the create would have thrown", () => {
    const refused = jobError(
      job({ state: "failed", refusal: { status: 409, detail: "Full." } }),
    );
    expect(refused).toBeInstanceOf(ApiError);
    expect([refused.message, refused.status]).toEqual(["Full.", 409]);
    const cancelled = jobError(job({ state: "cancelled", error: "Stopped." }));
    expect([cancelled.message, cancelled.status]).toEqual(["Stopped.", 409]);
    expect(jobError(job({ state: "failed" })).status).toBe(500);
  });

  it("describes progress in its unit, as a fraction or by stage", () => {
    expect(progressText(job())).toBe("Queued");
    expect(
      progressText(
        job({ state: "running", progress: { done: 3, unit: "pages" } }),
      ),
    ).toBe("Running · 3 pages");
    expect(
      progressText(
        job({
          state: "running",
          progress: { done: 1, total: 4, fraction: 0.25 },
        }),
      ),
    ).toBe("Running · 25%");
    expect(progressText(job({ state: "cancelling" }))).toBe("Cancelling");
  });
});

describe("creates that answer 202", () => {
  it("a simulation resolves with the stored id once its job completes", async () => {
    vi.useFakeTimers();
    const calls = script(
      { status: 202, body: job() },
      { status: 200, body: job({ state: "completed" }) },
    );
    const created = marketApi.create({} as never);
    await vi.runAllTimersAsync();
    expect(await created).toEqual({ id: "sub-1" });
    expect(calls[0]).toEqual({
      url: "/api/v1/simulator/markets?wait=2",
      method: "POST",
    });
  });

  it("a simulation refused in its job throws the refusal", async () => {
    vi.useFakeTimers();
    const refusal = { code: 7, reason: "Too many events." };
    script(
      { status: 202, body: job() },
      {
        status: 200,
        body: job({
          state: "failed",
          refusal: { status: 422, detail: refusal },
        }),
      },
    );
    const created = marketApi.create({} as never);
    const outcome = expect(created).rejects.toBeInstanceOf(SimulationRefused);
    await vi.runAllTimersAsync();
    await outcome;
  });

  it("a risk report reads the stored report once its job completes", async () => {
    vi.useFakeTimers();
    const calls = script(
      { status: 202, body: job({ kind: "risk_report" }) },
      { status: 200, body: job({ kind: "risk_report", state: "completed" }) },
      { status: 200, body: { id: "sub-1" } },
    );
    const report = riskApi.createReport({} as never);
    await vi.runAllTimersAsync();
    expect((await report).id).toBe("sub-1");
    expect(calls.map((c) => c.url)).toEqual([
      "/api/v1/risk/reports?wait=2",
      "/api/v1/labs/jobs/job-1",
      "/api/v1/risk/reports/sub-1",
    ]);
  });

  it("a cancelled ingestion reads its record, which keeps the checkpoint", async () => {
    vi.useFakeTimers();
    const calls = script(
      { status: 202, body: job({ kind: "ingestion" }) },
      { status: 200, body: job({ kind: "ingestion", state: "cancelled" }) },
      { status: 200, body: { id: "sub-1", state: "failed", resumable: true } },
    );
    const record = dataApi.resume("sub-1");
    await vi.runAllTimersAsync();
    expect((await record).resumable).toBe(true);
    expect(calls.map((c) => c.url)).toEqual([
      "/api/v1/data/jobs/sub-1/resume?wait=2",
      "/api/v1/labs/jobs/job-1",
      "/api/v1/data/jobs/sub-1",
    ]);
  });
});
