import { describe, expect, it } from "vitest";

import {
  fromTemplate,
  graphColumns,
  outputsOf,
  parseSpec,
  specText,
  stopText,
  timelineRows,
  type PipelineSpec,
  type StreamTemplate,
} from "./streams";

const chain: PipelineSpec = {
  tick_ms: 100,
  nodes: [
    { id: "source", type: "simulated" },
    { id: "schema", type: "validate_schema" },
    { id: "order", type: "watermark" },
    { id: "preview", type: "preview_sink" },
    { id: "late", type: "preview_sink" },
  ],
  edges: [
    { source: "source", target: "schema" },
    { source: "schema", target: "order" },
    { source: "order", target: "preview" },
    { source: "order", target: "late", port: "late" },
  ],
};

describe("parseSpec", () => {
  it("reads a pipeline and says why text is not one", () => {
    expect(parseSpec(specText(chain))).toEqual({ ok: true, spec: chain });
    expect(parseSpec("{").ok).toBe(false);
    expect(parseSpec("[]")).toEqual({
      ok: false,
      error: "A pipeline is a JSON object with nodes and edges.",
    });
    expect(parseSpec('{"edges": []}')).toEqual({
      ok: false,
      error: "A pipeline needs a nodes list and an edges list.",
    });
    // Edges may be left out: the server then says what is missing.
    const parsed = parseSpec('{"nodes": [{"id": "a", "type": "inline"}]}');
    expect(parsed.ok && parsed.spec.edges).toEqual([]);
  });
});

describe("fromTemplate", () => {
  const template: StreamTemplate = {
    id: "replay_to_dataset",
    label: "Replay",
    description: "",
    needs_dataset: true,
    spec: {
      nodes: [
        { id: "source", type: "replay", dataset_id: "" },
        { id: "dataset", type: "dataset_sink", dataset_name: "Replayed bars" },
      ],
      edges: [{ source: "source", target: "dataset" }],
    },
  };

  it("fills in the chosen dataset and leaves the template alone", () => {
    const spec = fromTemplate(template, "ds-1");
    expect(spec.nodes[0].dataset_id).toBe("ds-1");
    expect(template.spec.nodes[0].dataset_id).toBe("");
    expect(fromTemplate(template, "").nodes[0].dataset_id).toBe("");
  });
});

describe("graphColumns", () => {
  it("places each node at its longest path from the source", () => {
    expect(
      graphColumns(chain).map((column) => column.map((n) => n.id)),
    ).toEqual([["source"], ["schema"], ["order"], ["preview", "late"]]);
    expect(outputsOf(chain, "order")).toEqual(["preview", "late (late)"]);
  });

  it("keeps unreachable nodes first and does not loop on a cycle", () => {
    const cycle: PipelineSpec = {
      nodes: [
        { id: "a", type: "dedup" },
        { id: "b", type: "dedup" },
        { id: "lonely", type: "inline" },
      ],
      edges: [
        { source: "a", target: "b" },
        { source: "b", target: "a" },
        { source: "a", target: "missing" },
      ],
    };
    const columns = graphColumns(cycle);
    expect(
      columns
        .flat()
        .map((n) => n.id)
        .sort(),
    ).toEqual(["a", "b", "lonely"]);
    expect(columns.length).toBeLessThanOrEqual(cycle.nodes.length);
  });
});

describe("the monitor", () => {
  it("sums the stages per timeline point", () => {
    expect(
      timelineRows([
        {
          t_ms: 1500,
          emitted: 4,
          processed: { schema: 4, time: 3 },
          depth: { schema: 0, time: 1 },
          dead_letters: 1,
          late: 0,
          watermarks: {},
        },
      ]),
    ).toEqual([
      { t: 1.5, emitted: 4, processed: 7, queued: 1, dead_letters: 1, late: 0 },
    ]);
  });

  it("says whether a run can be reproduced", () => {
    expect(stopText({ status: "completed", stop_reason: null })).toMatch(
      /exhausted/,
    );
    expect(stopText({ status: "stopped", stop_reason: "max_events" })).toMatch(
      /reproducible/,
    );
    expect(stopText({ status: "stopped", stop_reason: "wall_time" })).toMatch(
      /not reproducible/,
    );
  });
});
