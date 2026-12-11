import { artifactApi } from "@/features/research/model/artifacts";
import { researchApi } from "@/features/research/model/registry";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

describe("research API client: reproduce, re-run, fork, cancel", () => {
  let fetch: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    fetch = vi.fn(async () => reply({ id: "x" }));
    vi.stubGlobal("fetch", fetch);
  });
  afterEach(() => vi.unstubAllGlobals());

  const call = (index = 0) => {
    const [url, init] = fetch.mock.calls[index] as [string, RequestInit];
    return {
      url,
      method: init.method ?? "GET",
      body: init.body ? JSON.parse(init.body as string) : undefined,
    };
  };

  it("reproduces on the pinned dataset version, not on current data", async () => {
    await researchApi.reproduce("run-1");
    expect(call()).toEqual({
      url: "/api/v1/research/runs/run-1/reproduce",
      method: "POST",
      body: {},
    });
  });

  it("keeps the re-run on current data as its own request", async () => {
    await researchApi.rerun("run-1");
    expect(call().url).toBe("/api/v1/research/runs/run-1/rerun");
    expect(call().method).toBe("POST");
  });

  it("forks an experiment, with or without a new title", async () => {
    await researchApi.fork("exp-1");
    await researchApi.fork("exp-1", { title: "Variant" });
    expect(call(0)).toEqual({
      url: "/api/v1/research/experiments/exp-1/fork",
      method: "POST",
      body: {},
    });
    expect(call(1).body).toEqual({ title: "Variant" });
  });

  it("cancels a run", async () => {
    await researchApi.cancel("run-2");
    expect(call()).toEqual({
      url: "/api/v1/research/runs/run-2/cancel",
      method: "POST",
      body: {},
    });
  });

  it("escapes identifiers in the path", async () => {
    await researchApi.reproduce("a/b");
    await researchApi.cancel("a b");
    await researchApi.fork("c?d");
    expect(call(0).url).toBe("/api/v1/research/runs/a%2Fb/reproduce");
    expect(call(1).url).toBe("/api/v1/research/runs/a%20b/cancel");
    expect(call(2).url).toBe("/api/v1/research/experiments/c%3Fd/fork");
  });

  it("reads the current environment", async () => {
    await researchApi.environment();
    await researchApi.environment("run/1");
    expect(call(0)).toEqual({
      url: "/api/v1/research/environment",
      method: "GET",
      body: undefined,
    });
    expect(call(1).url).toBe("/api/v1/research/environment?run_id=run%2F1");
  });
});

describe("artifact API client", () => {
  let fetch: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    fetch = vi.fn(async () =>
      reply({ artifacts: [], total: 0, limit: 200, kinds: [], runs: [] }),
    );
    vi.stubGlobal("fetch", fetch);
  });
  afterEach(() => vi.unstubAllGlobals());

  const url = (index = 0) => (fetch.mock.calls[index] as [string])[0];

  it("lists every artifact, or those of one kind and run", async () => {
    await artifactApi.list({});
    await artifactApi.list({ kind: "run_results", run: "r 1" });
    expect(url(0)).toBe("/api/v1/research/artifacts");
    expect(url(1)).toBe(
      "/api/v1/research/artifacts?kind=run_results&run_id=r+1",
    );
  });

  it("reads one artifact and names its download", async () => {
    await artifactApi.get("a/1");
    expect(url()).toBe("/api/v1/research/artifacts/a%2F1");
    expect(artifactApi.downloadUrl("a/1")).toBe(
      "/api/v1/research/artifacts/a%2F1/download",
    );
  });
});
