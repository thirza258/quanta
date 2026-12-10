import { afterEach, describe, expect, it, vi } from "vitest";
import { marketApi, SimulationRefused } from "./client";

type Call = { url: string; init: RequestInit };

function mockFetch(
  respond: (url: string) => { status: number; body: unknown },
) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      const { status, body } = respond(url);
      return new Response(JSON.stringify(body), { status });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("marketApi", () => {
  it("keeps a refusal's code, reason and message", async () => {
    mockFetch(() => ({
      status: 422,
      body: {
        detail: {
          code: 113,
          reason: "SNAPSHOT_LIMIT",
          message: "At most 5000 L2 snapshots: lengthen snapshot_interval_ms.",
        },
      },
    }));
    const error = await marketApi.create({} as never).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(SimulationRefused);
    const refused = error as SimulationRefused;
    expect(refused.status).toBe(422);
    expect(refused.code).toBe(113);
    expect(refused.reason).toBe("SNAPSHOT_LIMIT");
    expect(refused.message).toBe(
      "Refused — SNAPSHOT_LIMIT (113): At most 5000 L2 snapshots: lengthen snapshot_interval_ms.",
    );
  });

  it("lists validation errors by field", async () => {
    mockFetch(() => ({
      status: 422,
      body: {
        detail: [
          {
            loc: ["body", "agents"],
            msg: "List should have at least 1 item after validation, not 0",
          },
        ],
      },
    }));
    const error = await marketApi.create({} as never).catch((e: unknown) => e);
    expect(error).not.toBeInstanceOf(SimulationRefused);
    expect((error as Error).message).toBe(
      "agents: List should have at least 1 item after validation, not 0",
    );
  });

  it("reads a plain refusal, such as the per-owner limit", async () => {
    mockFetch(() => ({
      status: 409,
      body: { detail: "An owner can keep 50 simulations." },
    }));
    const error = await marketApi.create({} as never).catch((e: unknown) => e);
    expect((error as Error).message).toBe("An owner can keep 50 simulations.");
  });

  it("reads the whole tape a page at a time", async () => {
    const total = 12;
    const calls = mockFetch((url) => {
      const params = new URL(url, "http://x").searchParams;
      const offset = Number(params.get("offset"));
      const limit = Number(params.get("limit"));
      const rows = Array.from(
        { length: Math.max(0, Math.min(limit, total - offset)) },
        (_, i) => ({ time_ms: offset + i }),
      );
      return {
        status: 200,
        body: { simulated: true, label: "", total, offset, limit, rows },
      };
    });
    const tape = await marketApi.tapeAll("s 1", 5);
    expect(tape.map((row) => row.time_ms)).toEqual(
      Array.from({ length: total }, (_, i) => i),
    );
    expect(calls.map((call) => call.url)).toEqual([
      "/api/v1/simulator/markets/s%201/tape?offset=0&limit=5",
      "/api/v1/simulator/markets/s%201/tape?offset=5&limit=5",
      "/api/v1/simulator/markets/s%201/tape?offset=10&limit=5",
    ]);
  });

  it("asks for snapshots in one page and replays with a POST", async () => {
    const calls = mockFetch(() => ({
      status: 200,
      body: { total: 0, offset: 0, limit: 5000, rows: [] },
    }));
    await marketApi.snapshotsAll("s1");
    await marketApi.replay("s1");
    expect(calls[0].url).toBe(
      "/api/v1/simulator/markets/s1/snapshots?offset=0&limit=5000",
    );
    expect(calls[1].url).toBe("/api/v1/simulator/markets/s1/replay");
    expect(calls[1].init.method).toBe("POST");
  });
});
