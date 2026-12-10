import { describe, expect, it } from "vitest";
import { lineageView, stepSummary } from "./lineage";
import type { DatasetDetail, DatasetSummary } from "./types";

const summary = (id: string, parents: string[] = []): DatasetSummary => ({
  id,
  name: `name-${id}`,
  kind: parents.length ? "universe_snapshot" : "security_store",
  source: "s",
  created_at: "2024-01-01T00:00:00+00:00",
  version: null,
  versions: 1,
  number: 1,
  size: 0,
  start: null,
  end: null,
  quality: null,
  parents,
  synthetic: false,
  label: "User-supplied",
  origin: "user_supplied",
});

const detail: DatasetDetail = {
  id: "store",
  name: "Mine",
  kind: "security_store",
  source: "User-supplied CSV upload: a.csv",
  schema_version: 1,
  lineage: {},
  created_at: "2024-01-01T00:00:00+00:00",
  quality: [],
  synthetic: false,
  label: "User-supplied",
  origin: "user_supplied",
  versions: [1, 2].map((n) => ({
    number: n,
    version_id: `v${n}`,
    key: "store:store",
    version: n,
    sha256: `${n}`.repeat(64),
    kind: "security_store",
    meta: {},
    created_at: "2024-01-01T00:00:00+00:00",
    lineage: {
      source: "upload",
      source_ids: [`upload:sha256:${n}`],
      schema_version: 1,
      parents: [],
      previous:
        n === 2
          ? { id: "v1", key: "store:store", version: 1, sha256: "1" }
          : null,
      code_revision: null,
      adjustment: "none",
      adapter: { kind: "csv", version: 1 },
      steps: [
        {
          step: "fetch",
          adapter: "csv",
          pages: 2,
          rows_read: 10,
          retries: 1,
          attempts: 2,
        },
        { step: "deduplicate", dropped: 1, conflicts: 2 },
        { step: "custom_step" },
      ],
    },
  })),
};

describe("lineage", () => {
  it("lists sources, derived datasets and each version's steps", () => {
    const view = lineageView(detail, [
      summary("store"),
      summary("snap", ["store"]),
      summary("other"),
    ]);
    expect(view.sources).toEqual(["upload:sha256:1", "upload:sha256:2"]);
    expect(view.downstream.map((n) => n.id)).toEqual(["snap"]);
    expect(view.upstream).toEqual([]);
    expect(view.versions[1].previous).toBe(1);
    expect(view.versions[0].steps.map((s) => s.title)).toEqual([
      "Fetch",
      "Deduplicate",
      "custom step",
    ]);
  });

  it("marks a parent that is no longer in the catalogue", () => {
    const snapshot: DatasetDetail = {
      ...detail,
      id: "snap",
      versions: [
        {
          ...detail.versions[0],
          lineage: {
            ...detail.versions[0].lineage,
            parents: [
              {
                dataset_id: "gone",
                version_id: "x",
                key: "store:gone",
                version: 3,
                sha256: "f".repeat(64),
              },
            ],
          },
        },
      ],
    };
    const [parent] = lineageView(snapshot, [summary("snap")]).upstream;
    expect(parent).toMatchObject({
      id: "gone",
      present: false,
      name: "store:gone",
    });
    expect(parent.detail).toContain("version 3");
  });

  it("summarises the recorded steps", () => {
    expect(
      stepSummary({
        step: "fetch",
        adapter: "rest",
        pages: 3,
        rows_read: 9,
        retries: 2,
        attempts: 1,
      }),
    ).toBe("9 records in 3 page(s) via rest; 2 retries, 1 attempt(s)");
    expect(
      stepSummary({ step: "deduplicate", dropped: 1, conflicts: 0 }),
    ).toContain("1 exact duplicates");
    expect(stepSummary({ step: "unknown" })).toBe("");
  });
});
