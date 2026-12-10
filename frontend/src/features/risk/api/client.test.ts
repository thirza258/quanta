import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/shared/api/client";
import { riskApi } from "./client";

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

describe("riskApi", () => {
  it("loads the synthetic fixture with a POST", async () => {
    const calls = mockFetch(200, { id: "p1" });
    await riskApi.loadFixture();
    expect(calls[0].url).toBe("/api/v1/risk/portfolios/fixture");
    expect(calls[0].init.method).toBe("POST");
  });

  it("builds a portfolio from a universe snapshot", async () => {
    const calls = mockFetch(201, { id: "p2" });
    await riskApi.fromSnapshot({ dataset_id: "d 1", nav: 2_000_000 });
    expect(calls[0].url).toBe("/api/v1/risk/portfolios/from-snapshot");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({
      dataset_id: "d 1",
      nav: 2_000_000,
    });
  });

  it("repeats ids= for a comparison, which takes two to five reports", async () => {
    const calls = mockFetch(200, { rows: [] });
    await riskApi.compare(["a", "b c", "d"]);
    expect(calls[0].url).toBe(
      "/api/v1/risk/reports/compare?ids=a&ids=b+c&ids=d",
    );
    await expect(riskApi.compare(["a"])).rejects.toThrow(/two to five/);
    await expect(
      riskApi.compare(["1", "2", "3", "4", "5", "6"]),
    ).rejects.toThrow(/two to five/);
  });

  it("filters reports by portfolio only when one is given", async () => {
    const calls = mockFetch(200, { reports: [] });
    await riskApi.reports("p/1");
    await riskApi.reports();
    expect(calls[0].url).toBe("/api/v1/risk/reports?portfolio_id=p%2F1");
    expect(calls[1].url).toBe("/api/v1/risk/reports");
  });

  it("encodes ids in paths", async () => {
    const calls = mockFetch(200, {});
    await riskApi.report("r/1");
    await riskApi.portfolio("p 1");
    expect(calls[0].url).toBe("/api/v1/risk/reports/r%2F1");
    expect(calls[1].url).toBe("/api/v1/risk/portfolios/p%201");
  });

  it("passes the refusal of a historical scenario through", async () => {
    mockFetch(422, {
      detail:
        "Historical scenarios require validated historical data, which this installation does not have.",
    });
    const error = await riskApi
      .createScenario({
        name: "GFC",
        kind: "hypothetical",
        shocks: { equity_market: -0.5 },
        constraints: null,
        dependencies: [],
        source: "",
        methodology: "",
        limitations: [],
      })
      .catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).message).toMatch(/Historical scenarios/);
  });
});
