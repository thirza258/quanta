// Stream pipelines (PRD §8.2E, §8.3): the API's shapes, and what the Pipeline
// Designer and Streaming Monitor compute from them (docs/DATA_LAB.md, "Streaming
// pipelines").

export type PipelineNode = {
  id: string;
  type: string;
  [field: string]: unknown;
};
export type PipelineEdge = { source: string; target: string; port?: string };
export type PipelineSpec = {
  tick_ms?: number;
  nodes: PipelineNode[];
  edges: PipelineEdge[];
};

export type StreamTemplate = {
  id: string;
  label: string;
  description: string;
  needs_dataset: boolean;
  spec: PipelineSpec;
};

export type StreamTemplates = {
  templates: StreamTemplate[];
  limits: {
    max_events: number;
    max_wall_ms: number;
    max_nodes: number;
    max_inline_events: number;
  };
  node_types: { sources: string[]; stages: string[]; sinks: string[] };
  reasons: Record<string, string>;
  engine_version: number;
};

export type SpecProblem = { path: string; message: string };
export type Validation = {
  valid: boolean;
  errors: SpecProblem[];
  order?: string[];
};

export type Digests = {
  output_sha256: string;
  metrics_sha256: string;
  run_sha256: string;
};

export type DatasetOutput = {
  sink: string;
  dataset_id: string;
  number: number;
  version_id: string;
  sha256: string;
  unchanged: boolean;
  rollup: Record<string, number>;
};

export type StreamRunSummary = {
  id: string;
  created_at: string;
  title: string | null;
  simulated: boolean;
  label: string;
  source: {
    type: string;
    dataset?: { dataset_id: string; number: number; name: string };
  } & Record<string, unknown>;
  status: "completed" | "stopped";
  stop_reason: string | null;
  spec_sha256: string;
  engine_version: number;
  max_events: number;
  digests: Digests;
  headline: {
    read: number;
    dead_letters: number;
    late_events: number;
    sinks: Record<string, number>;
    virtual_ms: number;
    ticks: number;
  };
  outputs: {
    simulations: Record<string, { ready: boolean; mapped: number }>;
    dataset: DatasetOutput | null;
    dataset_skipped?: { sink: string; rollup: Record<string, number> | null };
  };
  stored_sha256: string;
  size: number;
};

export type StageMetrics = {
  id: string;
  type: string;
  role: string;
  received: number;
  processed: number;
  emitted: number;
  shed: number;
  dead_letters: number;
  dead_letter_reasons: Record<string, number>;
  duplicates: number;
  retries: number;
  late_accepted: number;
  late_dropped: number;
  queue_depth_max: number;
  queue_depth_final: number;
  blocked_ticks: number;
  lag_ms: {
    mean: number | null;
    p50: number | null;
    p95: number | null;
    max: number | null;
  };
  throughput_per_s: number;
  peak_per_s: number;
};

export type TimelinePoint = {
  t_ms: number;
  emitted: number;
  processed: Record<string, number>;
  depth: Record<string, number>;
  dead_letters: number;
  late: number;
  watermarks: Record<string, number>;
};

export type DeadLetter = {
  stage: string;
  seq: number;
  event_id: string | null;
  reason: string;
  message: string;
  attempts: number;
  at_ms: number;
  record: Record<string, unknown>;
};

export type LateEvent = {
  stage: string;
  seq: number;
  event_id: string | null;
  event_ms: number;
  watermark_ms: number;
  lateness_ms: number;
  at_ms: number;
  record: Record<string, unknown>;
};

export type StreamDocument = {
  spec: PipelineSpec;
  stages: StageMetrics[];
  timeline: TimelinePoint[];
  dead_letters: {
    total: number;
    by_reason: Record<string, number>;
    by_stage: Record<string, number>;
    kept: number;
    items: DeadLetter[];
  };
  late_events: {
    total: number;
    by_stage: Record<string, number>;
    kept: number;
    items: LateEvent[];
  };
  sinks: Record<
    string,
    {
      type: string;
      count: number;
      events: Record<string, unknown>[];
      sha256: string;
    }
  >;
  simulations: Record<
    string,
    { mapping: Record<string, unknown>; config: unknown }
  >;
  tick_ms: number;
  virtual_ms: number;
  ticks: number;
  wall_ms: number;
};

export type StreamRunDetail = StreamRunSummary & { document: StreamDocument };

/** Where the designer keeps its draft between visits. */
export const DRAFT_KEY = "quanta.dataLab.pipelineDraft";

export type Parsed =
  { ok: true; spec: PipelineSpec } | { ok: false; error: string };

/** The editor's text as a specification, or why it is not one yet. */
export function parseSpec(text: string): Parsed {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch (error) {
    return { ok: false, error: `Not valid JSON: ${(error as Error).message}` };
  }
  if (!value || typeof value !== "object" || Array.isArray(value))
    return {
      ok: false,
      error: "A pipeline is a JSON object with nodes and edges.",
    };
  const spec = value as Partial<PipelineSpec>;
  if (!Array.isArray(spec.nodes) || !Array.isArray(spec.edges ?? []))
    return {
      ok: false,
      error: "A pipeline needs a nodes list and an edges list.",
    };
  return {
    ok: true,
    spec: { ...spec, nodes: spec.nodes, edges: spec.edges ?? [] },
  };
}

/** A specification as the editor shows it. */
export function specText(spec: PipelineSpec): string {
  return JSON.stringify(spec, null, 2);
}

/** A template's specification, with the chosen dataset filled in when it replays one. */
export function fromTemplate(
  template: StreamTemplate,
  datasetId: string,
): PipelineSpec {
  const spec = structuredClone(template.spec);
  if (template.needs_dataset && datasetId)
    for (const node of spec.nodes)
      if (node.type === "replay") node.dataset_id = datasetId;
  return spec;
}

/**
 * The graph as columns, for the read-only view: each node in the column of its
 * longest path from a node with no input. Nodes an edge never reaches stay in the
 * first column; a cycle (the server refuses it) does not loop here.
 */
export function graphColumns(spec: PipelineSpec): PipelineNode[][] {
  const ids = new Set(spec.nodes.map((node) => node.id));
  const depth = new Map(spec.nodes.map((node) => [node.id, 0]));
  const edges = spec.edges.filter(
    (e) => ids.has(e.source) && ids.has(e.target),
  );
  for (let pass = 0; pass < spec.nodes.length; pass += 1) {
    let changed = false;
    for (const edge of edges) {
      const next = (depth.get(edge.source) ?? 0) + 1;
      if (next > (depth.get(edge.target) ?? 0) && next < spec.nodes.length) {
        depth.set(edge.target, next);
        changed = true;
      }
    }
    if (!changed) break;
  }
  const columns: PipelineNode[][] = [];
  for (const node of spec.nodes) {
    const at = depth.get(node.id) ?? 0;
    (columns[at] ??= []).push(node);
  }
  return columns.filter(Boolean);
}

/** The edges leaving `id`, with the port when it is not the main output. */
export function outputsOf(spec: PipelineSpec, id: string): string[] {
  return spec.edges
    .filter((edge) => edge.source === id)
    .map((edge) =>
      edge.port && edge.port !== "out"
        ? `${edge.target} (${edge.port})`
        : edge.target,
    );
}

/** The timeline as chart rows: per point, the total processed and queued events. */
export function timelineRows(points: TimelinePoint[]) {
  return points.map((point) => ({
    t: point.t_ms / 1000,
    emitted: point.emitted,
    processed: Object.values(point.processed).reduce((sum, n) => sum + n, 0),
    queued: Object.values(point.depth).reduce((sum, n) => sum + n, 0),
    dead_letters: point.dead_letters,
    late: point.late,
  }));
}

/** Why a run stopped, in words. */
export function stopText(
  run: Pick<StreamRunSummary, "status" | "stop_reason">,
): string {
  if (run.status === "completed") return "Completed: the source was exhausted.";
  switch (run.stop_reason) {
    case "max_events":
      return "Stopped at its event bound: reproducible.";
    case "wall_time":
      return "Stopped by the wall-clock bound: not reproducible.";
    case "tick_limit":
      return "Stopped at the tick limit.";
    default:
      return `Stopped: ${run.stop_reason ?? "unknown"}.`;
  }
}
