import {
  compareVersionsHref,
  describeEvent,
  evidenceLine,
  MAX_COMPARE_VERSIONS,
  modelApi,
  parseVersions,
  rollbackPlan,
  stageActions,
  stageCounts,
  toggleVersion,
  type ModelStage,
  type ModelVersion,
  type ValidationReport,
} from "@/features/research/model/modelRegistry";
import { ApiError } from "@/shared/api/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

describe("model registry API client", () => {
  let fetch: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    fetch = vi.fn(async () => reply({ ok: true }));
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

  it("lists, reads and registers models under the research prefix", async () => {
    await modelApi.list();
    await modelApi.get("m 1");
    await modelApi.create({
      name: "Trend",
      version: { run_id: "r1", configuration: "base" },
    });
    await modelApi.addVersion("m1", { run_id: "s1", trial_number: 3 });
    expect(call(0)).toEqual({
      url: "/api/v1/research/models",
      method: "GET",
      body: undefined,
    });
    expect(call(1).url).toBe("/api/v1/research/models/m%201");
    expect(call(2)).toEqual({
      url: "/api/v1/research/models",
      method: "POST",
      body: { name: "Trend", version: { run_id: "r1", configuration: "base" } },
    });
    expect(call(3)).toEqual({
      url: "/api/v1/research/models/m1/versions",
      method: "POST",
      body: { run_id: "s1", trial_number: 3 },
    });
  });

  it("sends transitions, rollbacks, annotations and comparisons", async () => {
    await modelApi.transition("m1", 2, "approved", "Passed review");
    await modelApi.transition("m1", 2, "staging", "", "approved");
    await modelApi.rollback("m1", "production_ready", "Drifted");
    await modelApi.describe("m1", "Annotated");
    await modelApi.history("m1");
    await modelApi.compare("m1", [1, 3]);
    expect(call(0)).toEqual({
      url: "/api/v1/research/models/m1/versions/2/transitions",
      method: "POST",
      body: { to: "approved", reason: "Passed review" },
    });
    expect(call(1).body).toEqual({
      to: "staging",
      reason: "",
      expected_stage: "approved",
    });
    expect(call(2)).toEqual({
      url: "/api/v1/research/models/m1/rollback",
      method: "POST",
      body: { stage: "production_ready", reason: "Drifted" },
    });
    expect(call(3)).toEqual({
      url: "/api/v1/research/models/m1",
      method: "PATCH",
      body: { description: "Annotated" },
    });
    expect(call(4).url).toBe("/api/v1/research/models/m1/history");
    expect(call(5).url).toBe("/api/v1/research/models/m1/compare?versions=1,3");
  });

  it("turns a refused transition into an ApiError with the server's reason", async () => {
    fetch.mockResolvedValueOnce(
      reply({ detail: "Approval refused. No out-of-sample result." }, 409),
    );
    const refused = modelApi.transition("m1", 1, "approved");
    await expect(refused).rejects.toBeInstanceOf(ApiError);
    fetch.mockResolvedValueOnce(reply({ detail: "Model not found." }, 404));
    await expect(modelApi.get("other")).rejects.toMatchObject({
      status: 404,
      message: "Model not found.",
    });
  });
});

const version = (
  stage: ModelStage,
  allowed: ModelStage[],
  approval = { ready: true, reasons: [] as string[] },
  number = 1,
) => ({ version: number, stage, allowed, approval });
const nobody = { staging: null, production_ready: null };

describe("stage actions", () => {
  it("words each allowed move by its direction, promotions first", () => {
    const actions = stageActions(
      version("validation", ["development", "approved", "archived"]),
      nobody,
    );
    expect(actions.map((a) => [a.label, a.kind])).toEqual([
      ["Promote to Approved", "promote"],
      ["Send back to Development", "demote"],
      ["Archive", "archive"],
    ]);
    expect(actions.every((a) => !a.disabled)).toBe(true);
  });

  it("disables approval while the gate refuses it, with the reasons", () => {
    const [approve] = stageActions(
      version("validation", ["development", "approved", "archived"], {
        ready: false,
        reasons: ["Approval needs an out-of-sample result."],
      }),
      nobody,
    );
    expect(approve).toMatchObject({
      to: "approved",
      disabled: true,
      note: "Approval needs an out-of-sample result.",
    });
  });

  it("says which version a promotion into a held stage demotes", () => {
    const [promote] = stageActions(
      version("approved", ["validation", "staging", "archived"], undefined, 3),
      { staging: 2, production_ready: null },
    );
    expect(promote).toMatchObject({
      to: "staging",
      note: "Version 2 moves back to Approved.",
    });
    const [next] = stageActions(
      version("staging", ["approved", "production_ready", "archived"]),
      nobody,
    );
    expect(next).toMatchObject({ to: "production_ready", note: null });
  });

  it("offers only a restore from Archived", () => {
    expect(stageActions(version("archived", ["development"]), nobody)).toEqual([
      {
        to: "development",
        label: "Restore to Development",
        kind: "restore",
        disabled: false,
        note: null,
      },
    ]);
  });

  it("describes a rollback only when there is a version to restore", () => {
    expect(
      rollbackPlan({ holders: nobody, rollback: nobody }, "production_ready"),
    ).toBeNull();
    expect(
      rollbackPlan(
        {
          holders: { staging: null, production_ready: 2 },
          rollback: { staging: null, production_ready: 1 },
        },
        "production_ready",
      ),
    ).toBe(
      "Restore version 1 to Production-ready; version 2 moves back to Approved.",
    );
    expect(
      rollbackPlan(
        { holders: nobody, rollback: { staging: 4, production_ready: null } },
        "staging",
      ),
    ).toBe("Restore version 4 to Staging.");
  });

  it("writes audit rows as readable lines and counts versions by stage", () => {
    const event = {
      number: 4,
      version: 2,
      actor: "guest:1",
      reason: "",
      created_at: "2026-12-10T00:00:00+00:00",
    };
    expect(
      describeEvent({
        ...event,
        kind: "demotion",
        from: "production_ready",
        to: "approved",
      }),
    ).toBe("v2 · Demoted · Production-ready → Approved");
    expect(
      describeEvent({
        ...event,
        kind: "register",
        from: null,
        to: "development",
      }),
    ).toBe("v2 · Registered · into Development");
    const counts = stageCounts([
      { stage: "approved" },
      { stage: "approved" },
      { stage: "archived" },
    ] as Pick<ModelVersion, "stage">[]);
    expect(counts).toMatchObject({ approved: 2, archived: 1, development: 0 });
  });

  it("summarizes a validation report's evidence", () => {
    const report = {
      out_of_sample: {
        bars: 504,
        metrics: { sharpe: 0.8123 },
      },
    } as unknown as ValidationReport;
    expect(evidenceLine(report)).toBe("504 out-of-sample bars · Sharpe 0.81");
    expect(
      evidenceLine({ out_of_sample: null } as unknown as ValidationReport),
    ).toBe("No out-of-sample result");
  });
});

describe("version comparison helpers", () => {
  it("parses whole, positive, distinct version numbers", () => {
    expect(parseVersions("3, 1,1,x,0,-2,2.5")).toEqual([3, 1]);
    expect(parseVersions(null)).toEqual([]);
  });

  it("links to a comparison in version order", () => {
    expect(compareVersionsHref("m 1", [3, 1])).toBe(
      "/models/m%201/compare?versions=1,3",
    );
  });

  it("toggles a selection up to the limit", () => {
    expect(toggleVersion([1, 2], 2)).toEqual([1]);
    expect(toggleVersion([1], 2)).toEqual([1, 2]);
    const full = Array.from({ length: MAX_COMPARE_VERSIONS }, (_, i) => i + 1);
    expect(toggleVersion(full, 99)).toEqual(full);
  });
});
