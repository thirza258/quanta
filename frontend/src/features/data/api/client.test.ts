import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/shared/api/client";
import { dataApi, ingestQuery, query, uploadFile } from "./client";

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

describe("query", () => {
  it("skips empty values and encodes the rest", () => {
    expect(query({ a: 1, b: "", c: undefined, d: null, e: "x y" })).toBe(
      "?a=1&e=x+y",
    );
    expect(query({})).toBe("");
  });

  it("sends upload settings with the column mapping as JSON", () => {
    const text = ingestQuery({
      format: "csv",
      name: "Mine",
      delimiter: ";",
      columns: { time: "Date", close: "Adj" },
      synthetic: false,
    });
    const params = new URLSearchParams(text.slice(1));
    expect(params.get("format")).toBe("csv");
    expect(params.get("name")).toBe("Mine");
    expect(params.get("delimiter")).toBe(";");
    expect(JSON.parse(params.get("columns")!)).toEqual({
      time: "Date",
      close: "Adj",
    });
    expect(params.has("synthetic")).toBe(false);
    expect(ingestQuery({ format: "parquet", columns: {} })).toBe(
      "?format=parquet",
    );
    expect(
      ingestQuery({ format: "csv", kind: "actions", dataset_id: "d" }),
    ).toBe("?format=csv&kind=actions&dataset_id=d");
    expect(
      ingestQuery({
        format: "csv",
        kind: "rates",
        dataset_id: "d",
        rate_unit: "bps",
      }),
    ).toBe("?format=csv&kind=rates&dataset_id=d&rate_unit=bps");
  });
});

describe("dataApi", () => {
  it("asks for a diff page with its filters", async () => {
    const calls = mockFetch(200, { changes: [] });
    await dataApi.diff("ds 1", 1, 2, {
      offset: 100,
      limit: 50,
      change: "changed",
      securityId: "S1",
    });
    expect(calls[0].url).toBe(
      "/api/v1/data/datasets/ds%201/diff?base=1&target=2&offset=100&limit=50&change=changed&security_id=S1",
    );
  });

  it("reads a series at a version and an instant", async () => {
    const calls = mockFetch(200, {});
    await dataApi.series("d", "s/1", "total_return", "2024-01-02T00:00:00Z", 3);
    expect(calls[0].url).toBe(
      "/api/v1/data/datasets/d/securities/s%2F1/series?view=total_return&as_of=2024-01-02T00%3A00%3A00Z&version=3",
    );
  });

  it("reads a layer with its filters", async () => {
    const calls = mockFetch(200, { rows: [] });
    await dataApi.layer("d 1", "trades", {
      version: 3,
      security_id: "A",
      start: "2024-01-02T14:30Z",
    });
    expect(calls[0].url).toBe(
      "/api/v1/data/datasets/d%201/layers/trades?version=3&security_id=A&start=2024-01-02T14%3A30Z",
    );
    await dataApi.layer("d", "rates", { series: "USD", as_of: "2024-01-03" });
    expect(calls[1].url).toBe(
      "/api/v1/data/datasets/d/layers/rates?series=USD&as_of=2024-01-03",
    );
  });

  it("deletes a version and accepts the empty 204 answer", async () => {
    const calls = mockFetch(204, null);
    await expect(dataApi.deleteVersion("d", 2)).resolves.toBeNull();
    expect(calls[0].url).toBe("/api/v1/data/datasets/d/versions/2");
    expect(calls[0].init.method).toBe("DELETE");
  });

  it("surfaces the refusal to delete a referenced version", async () => {
    mockFetch(409, { detail: "Version 1 is used by research run abc." });
    await expect(dataApi.deleteVersion("d", 1)).rejects.toMatchObject({
      status: 409,
      message: "Version 1 is used by research run abc.",
    });
  });

  it("restores a version with an optional reason", async () => {
    const calls = mockFetch(201, { number: 4 });
    await expect(dataApi.restoreVersion("d 1", 2, "bad feed")).resolves.toEqual(
      {
        number: 4,
      },
    );
    await dataApi.restoreVersion("d 1", 2);
    expect(calls[0].url).toBe("/api/v1/data/datasets/d%201/versions/2/restore");
    expect(calls[0].init.method).toBe("POST");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({
      reason: "bad feed",
    });
    expect(JSON.parse(String(calls[1].init.body))).toEqual({});
  });

  it("surfaces the refusal to restore the latest version", async () => {
    mockFetch(409, {
      detail: "Version 3 is the latest version: there is nothing to restore.",
    });
    await expect(dataApi.restoreVersion("d", 3)).rejects.toMatchObject({
      status: 409,
      message: "Version 3 is the latest version: there is nothing to restore.",
    });
  });

  it("loads a named fixture and reads sectors as of an instant", async () => {
    const calls = mockFetch(201, {});
    await dataApi.loadFixture(undefined, "synthetic-corporate-events");
    await dataApi.loadFixture(7);
    await dataApi.sectors("d", "2021-06-30", undefined, "SYN-SECTORS");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({
      fixture: "synthetic-corporate-events",
    });
    expect(JSON.parse(String(calls[1].init.body))).toEqual({ seed: 7 });
    expect(calls[2].url).toBe(
      "/api/v1/data/datasets/d/sectors?as_of=2021-06-30&scheme=SYN-SECTORS",
    );
  });

  it("starts a research run on a store's universe member", async () => {
    const calls = mockFetch(202, { id: "run" });
    const source = {
      dataset_id: "d",
      universe: "ALL",
      as_of: "2024-06-28",
      view: "total_return" as const,
      security_id: "USR.A",
    };
    await dataApi.storeRun("exp 1", source);
    expect(calls[0].url).toBe("/api/v1/research/experiments/exp%201/runs");
    expect(calls[0].init.method).toBe("POST");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ store: source });
  });

  it("pages dead letters and resumes jobs", async () => {
    const calls = mockFetch(200, {});
    await dataApi.deadLetters("j", 50, 25);
    await dataApi.resume("j");
    expect(calls[0].url).toBe(
      "/api/v1/data/jobs/j/dead-letters?offset=50&limit=25",
    );
    expect(calls[1].url).toBe("/api/v1/data/jobs/j/resume?wait=2");
    expect(calls[1].init.method).toBe("POST");
  });
});

describe("uploadFile", () => {
  it("posts the raw file with its settings in the query string", async () => {
    const calls = mockFetch(201, { id: "job", state: "completed" });
    const file = new Blob(["time,open\n"], { type: "text/csv" });
    const job = await uploadFile(file, {
      format: "csv",
      name: "Upload",
      symbol: "ABC",
    });
    expect(job.id).toBe("job");
    expect(calls[0].url).toBe(
      "/api/v1/data/ingest?format=csv&name=Upload&symbol=ABC&wait=2",
    );
    expect(calls[0].init.method).toBe("POST");
    expect(calls[0].init.body).toBe(file);
    expect(
      (calls[0].init.headers as Record<string, string>)["Content-Type"],
    ).toBe("application/octet-stream");
  });

  it("reports the server's reason when an upload is refused", async () => {
    mockFetch(409, { detail: "This would exceed your storage quota." });
    const error = await uploadFile(new Blob(["x"]), {
      format: "csv",
      name: "n",
    }).catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(409);
    expect(error.message).toContain("quota");
  });

  it("says so when the upload never reaches the API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("network");
      }),
    );
    const error = await uploadFile(new Blob(["x"]), {
      format: "csv",
      name: "n",
    }).catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(0);
  });
});
