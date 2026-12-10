import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/shared/api/client";
import { exercisesApi } from "./client";

type Call = { url: string; init: RequestInit };

function mockFetch(status: number, body: unknown) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return new Response(body === null ? null : JSON.stringify(body), {
        status,
      });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("exercisesApi", () => {
  it("lists every exercise as summaries by default", async () => {
    const calls = mockFetch(200, { exercises: [] });
    await exercisesApi.list();
    expect(calls[0].url).toBe("/api/v1/labs/exercises");
    expect(calls[0].init.method).toBeUndefined();
  });

  it("filters by lab and mode on the server when asked", async () => {
    const calls = mockFetch(200, { exercises: [] });
    await exercisesApi.list({ lab: "risk-lab", mode: "guided", full: true });
    expect(calls[0].url).toBe(
      "/api/v1/labs/exercises?lab=risk-lab&mode=guided&full=true",
    );
    await exercisesApi.list({ lab: null, mode: null, full: false });
    expect(calls[1].url).toBe("/api/v1/labs/exercises");
  });

  it("reads one exercise by id, encoded", async () => {
    const calls = mockFetch(200, { id: "sim-twap" });
    await expect(exercisesApi.get("sim-twap")).resolves.toEqual({
      id: "sim-twap",
    });
    expect(calls[0].url).toBe("/api/v1/labs/exercises/sim-twap");
    await exercisesApi.get("a/b c");
    expect(calls[1].url).toBe("/api/v1/labs/exercises/a%2Fb%20c");
  });

  it("reads the schema", async () => {
    const calls = mockFetch(200, { title: "Catalogue" });
    await exercisesApi.schema();
    expect(calls[0].url).toBe("/api/v1/labs/exercises/schema");
  });

  it("keeps the status of a missing exercise, so the page can say so", async () => {
    mockFetch(404, { detail: "Exercise not found." });
    const error = await exercisesApi.get("nope").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(404);
    expect((error as ApiError).message).toBe("Exercise not found.");
  });
});
