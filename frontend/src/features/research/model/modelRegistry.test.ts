import {
  approvalRows,
  compareVersionsHref,
  describeEvent,
  featureRows,
  gateSummary,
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

describe("the approval gate (labs M18A)", () => {
  const GATE = {
    min_oos_bars: 126,
    max_drawdown: 0.25,
    min_dsr: 0.95,
    max_pbo: 0.2,
  };

  it("states every threshold it checks", () => {
    expect(gateSummary(GATE)).toBe(
      "Approval needs a validation report with at least 126 out-of-sample bars, a passed look-ahead test, an out-of-sample maximum drawdown of at most 25.0%, a deflated Sharpe ratio of at least 95.0% and a probability of backtest overfitting of at most 20.0%.",
    );
  });

  it("words a past gate for an approval record", () => {
    expect(
      gateSummary({ min_oos_bars: 60, max_pbo: 0.5 }, "The gate then needed"),
    ).toBe(
      "The gate then needed a validation report with at least 60 out-of-sample bars, a passed look-ahead test and a probability of backtest overfitting of at most 50.0%.",
    );
  });

  it("leaves out a threshold switched off, and reads an older server", () => {
    expect(
      gateSummary({ ...GATE, max_drawdown: 1, min_dsr: 0, max_pbo: 1 }),
    ).toBe(
      "Approval needs a validation report with at least 126 out-of-sample bars and a passed look-ahead test.",
    );
    expect(gateSummary({ min_oos_bars: 60 })).toBe(
      "Approval needs a validation report with at least 60 out-of-sample bars and a passed look-ahead test.",
    );
  });

  it("shows each check with its value, threshold and reason", () => {
    const rows = approvalRows({
      ready: false,
      reasons: [
        "The out-of-sample maximum drawdown is 31.0%; approval allows at most 25.0%.",
      ],
      checks: [
        {
          id: "out_of_sample_bars",
          label: "Out-of-sample bars",
          status: "pass",
          value: 200,
          threshold: 126,
          reason: null,
        },
        {
          id: "look_ahead",
          label: "Look-ahead test",
          status: "pass",
          value: null,
          threshold: true,
          reason: null,
        },
        {
          id: "max_drawdown",
          label: "Out-of-sample maximum drawdown",
          status: "fail",
          value: 0.31,
          threshold: 0.25,
          reason:
            "The out-of-sample maximum drawdown is 31.0%; approval allows at most 25.0%.",
        },
        {
          id: "deflated_sharpe",
          label: "Deflated Sharpe ratio",
          status: "pass",
          value: 0.97,
          threshold: 0.95,
          reason: null,
        },
        {
          id: "pbo",
          label: "Probability of backtest overfitting",
          status: "off",
          value: null,
          threshold: 1,
          reason: null,
        },
      ],
      records: [],
    });
    expect(rows.map((r) => [r.label, r.status, r.value, r.threshold])).toEqual([
      ["Out-of-sample bars", "Passed", "200", "at least 126"],
      ["Look-ahead test", "Passed", "not run", "passed"],
      ["Out-of-sample maximum drawdown", "Failed", "31.0%", "at most 25.0%"],
      ["Deflated Sharpe ratio", "Passed", "97.0%", "at least 95.0%"],
      ["Probability of backtest overfitting", "Off", "—", "not checked"],
    ]);
    expect(rows.map((r) => r.tone)).toEqual([
      "pass",
      "pass",
      "fail",
      "pass",
      "neutral",
    ]);
    expect(rows[2].reason).toMatch(
      /^The out-of-sample maximum drawdown is 31.0%/,
    );
    expect(rows[0].reason).toBeNull();
  });

  it("falls back to the reasons alone from an older server", () => {
    expect(approvalRows({ ready: false, reasons: ["Too few bars."] })).toEqual(
      [],
    );
  });
});

describe("the feature schema (labs M18A)", () => {
  it("names the SMA by its window and the column that holds it", () => {
    const rows = featureRows({
      type: "bars",
      frequency: "daily",
      columns: ["open", "close"],
      derived: ["sma_20", "sma_200", "returns"],
      features: [
        {
          name: "sma_20",
          column: "sma_50",
          window: 20,
          definition: "Mean of the last 20 closes.",
        },
        {
          name: "returns",
          column: "returns",
          window: null,
          definition: "Close-to-close return.",
        },
      ],
    });
    expect(rows).toEqual([
      {
        name: "sma_20",
        detail: "column sma_50 · window 20",
        definition: "Mean of the last 20 closes.",
      },
      {
        name: "returns",
        detail: "column returns",
        definition: "Close-to-close return.",
      },
    ]);
  });

  it("reads a version stored before the schema, by its derived names", () => {
    expect(
      featureRows({
        type: "bars",
        frequency: "daily",
        columns: [],
        derived: ["sma_50", "returns"],
      }),
    ).toEqual([
      { name: "sma_50", detail: "", definition: "" },
      { name: "returns", detail: "", definition: "" },
    ]);
  });
});
