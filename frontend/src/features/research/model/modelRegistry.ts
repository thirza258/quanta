// Contract for the model registry API (/api/v1/research/models, labs M8). It
// mirrors backend/quanta/services/model_registry.py. The server is the
// authority on the lifecycle: it returns each version's allowed moves and its
// approval gate, and refuses anything else with 409. The logic here only turns
// those answers into labels and buttons.
import type {
  Comparison,
  MetricSet,
  Span,
  StrategyRef,
} from "@/features/research/model/registry";
import { api, post } from "@/shared/api/client";

export type ModelStage =
  | "development"
  | "validation"
  | "approved"
  | "staging"
  | "production_ready"
  | "archived";
export type HeldStage = "staging" | "production_ready";
export type StageEventKind =
  "register" | "transition" | "demotion" | "rollback" | "restore";
export type Selection = "selected" | "base" | "trial";

export type OutOfSample = {
  source:
    "nested_walk_forward" | "walk_forward" | "train_test" | "study_test_window";
  label: string;
  bars: number;
  span: Span;
  metrics: Partial<MetricSet>;
};

export type ValidationReport = {
  schema: number;
  selection: Selection;
  parameters: Record<string, number>;
  out_of_sample: OutOfSample | null;
  sources: OutOfSample[];
  missing: string | null;
  in_sample: Partial<MetricSet> | null;
  look_ahead: { test: string; passed: boolean | null };
  trials: {
    run: number;
    prior_trials: number;
    deflation_n: number | null;
    at_registration: { runs: number; study_trials: number; total: number };
    undercounted: boolean;
  };
  deflated_sharpe: {
    dsr: number;
    psr: number;
    sharpe: number;
    expected_max_sharpe: number;
    trials: number;
  } | null;
  pbo: number | null;
  risk: "LOW" | "MEDIUM" | "HIGH" | null;
  dataset: DatasetRef;
  trial?: { feasible: boolean | null; violations: unknown[] };
};

export type DatasetRef = {
  id: string;
  key: string;
  version: number;
  sha256: string;
  label: string | null;
  source: string | null;
  synthetic: boolean;
};

export type ArtifactRef = {
  id: string;
  kind: "run_results" | "validation_report" | string;
  sha256: string;
  size: number;
  media_type: string;
  storage_ref: string | null;
};

export type ModelVersion = {
  id: string;
  version: number;
  stage: ModelStage;
  allowed: ModelStage[];
  note: string;
  selection: Selection;
  parameters: Record<string, number>;
  synthetic: boolean;
  created_at: string;
  experiment: { id: string; number: number | null; title: string | null };
  run: { id: string; number: number | null; kind: string | null };
  trial: { id: string; number: number } | null;
  dataset: DatasetRef;
  strategy: StrategyRef;
  schema: {
    kind: string;
    strategy: StrategyRef;
    parameters: { name: string; values: number[] }[];
    base: Record<string, number>;
    search_space: Record<string, unknown> | null;
  };
  signature: {
    input: SignatureInput;
    parameters: Record<string, string>;
    output: { type: string; values: string; execution: string };
  };
  code_revision: { commit: string | null; source: string | null };
  environment: Record<string, unknown>;
  evaluation: ValidationReport;
  evaluation_sha256: string;
  artifacts: ArtifactRef[];
  approval: Approval;
};

/**
 * What a version's strategy reads. Labs M18A names each derived feature by its
 * window (`sma_20`) beside the column that holds it (`sma_50`); a version
 * registered earlier has only `derived`, and the server infers its features
 * from the strategy schema and says so.
 */
export type SignatureInput = {
  type: string;
  frequency: string;
  columns: string[];
  derived?: string[];
  features?: {
    name: string;
    column: string;
    window: number | null;
    definition: string;
  }[];
  features_inferred?: boolean;
  features_note?: string;
};

export type ApprovalCheck = {
  id:
    | "out_of_sample_bars"
    | "look_ahead"
    | "max_drawdown"
    | "deflated_sharpe"
    | "pbo";
  label: string;
  status: "pass" | "fail" | "off";
  value: number | boolean | null;
  threshold: number | boolean;
  reason: string | null;
};

/** The thresholds the approval gate checks (labs M8, risk thresholds M18A). */
export type Gate = {
  min_oos_bars: number;
  max_drawdown?: number;
  min_dsr?: number;
  max_pbo?: number;
};

/**
 * The gate on the version now, and (labs M18A) each check and the records of
 * its approvals, with the thresholds each was checked against.
 */
export type Approval = {
  ready: boolean;
  reasons: string[];
  checks?: ApprovalCheck[];
  records?: {
    id: string;
    approved_at: string;
    event: number;
    gate: Gate;
    checks: ApprovalCheck[];
  }[];
};

export type StageEvent = {
  number: number;
  version: number;
  kind: StageEventKind;
  from: ModelStage | null;
  to: ModelStage;
  actor: string;
  reason: string;
  created_at: string;
};

export type ModelDetail = {
  id: string;
  name: string;
  description: string;
  created_at: string;
  versions: ModelVersion[];
  holders: Record<HeldStage, number | null>;
  rollback: Record<HeldStage, number | null>;
  history: StageEvent[];
  gate: Gate;
  notice: string;
};

export type ModelSummary = {
  id: string;
  name: string;
  description: string;
  created_at: string;
  versions: number;
  latest: { version: number; stage: ModelStage; created_at: string } | null;
  holders: Record<HeldStage, number | null>;
  synthetic: boolean;
};

export type ModelList = {
  models: ModelSummary[];
  limits: { models: number; versions: number; min_oos_bars: number };
};

export type VersionSource = {
  run_id: string;
  trial_number?: number;
  configuration?: "selected" | "base";
  note?: string;
};

export type ModelCreate = {
  name: string;
  description?: string;
  version: VersionSource;
};

export type ModelComparison = Comparison & {
  model: { id: string; name: string };
  versions: ModelVersion[];
};

const base = "/research/models";
const path = (id: string) => `${base}/${encodeURIComponent(id)}`;

export const modelApi = {
  list: () => api<ModelList>(base),
  get: (id: string) => api<ModelDetail>(path(id)),
  create: (body: ModelCreate) => post<ModelDetail>(base, body),
  addVersion: (id: string, source: VersionSource) =>
    post<ModelDetail>(`${path(id)}/versions`, source),
  describe: (id: string, description: string) =>
    api<ModelDetail>(path(id), {
      method: "PATCH",
      body: JSON.stringify({ description }),
    }),
  transition: (
    id: string,
    version: number,
    to: ModelStage,
    reason = "",
    expected?: ModelStage,
  ) =>
    post<ModelDetail>(`${path(id)}/versions/${version}/transitions`, {
      to,
      reason,
      ...(expected ? { expected_stage: expected } : {}),
    }),
  rollback: (id: string, stage: HeldStage, reason = "") =>
    post<ModelDetail>(`${path(id)}/rollback`, { stage, reason }),
  history: (id: string) => api<{ events: StageEvent[] }>(`${path(id)}/history`),
  compare: (id: string, versions: number[]) =>
    api<ModelComparison>(`${path(id)}/compare?versions=${versions.join(",")}`),
};

// ---------------------------------------------------------------- stages

/** The main line of the lifecycle, in order; Archived sits beside it. */
export const LIFECYCLE: ModelStage[] = [
  "development",
  "validation",
  "approved",
  "staging",
  "production_ready",
];
export const HELD_STAGES: HeldStage[] = ["staging", "production_ready"];

type RegistryTone = "neutral" | "info" | "active" | "low" | "medium";

export const STAGE: Record<
  ModelStage,
  { label: string; tone: RegistryTone; hint: string }
> = {
  development: {
    label: "Development",
    tone: "neutral",
    hint: "Registered during research; not yet checked",
  },
  validation: {
    label: "Validation",
    tone: "info",
    hint: "Statistical and out-of-sample checks under way",
  },
  approved: {
    label: "Approved",
    tone: "low",
    hint: "Passed the out-of-sample gate",
  },
  staging: {
    label: "Staging",
    tone: "active",
    hint: "Chosen for controlled simulation; one version at a time",
  },
  production_ready: {
    label: "Production-ready",
    tone: "medium",
    hint: "A label only: Quanta deploys nothing; one version at a time",
  },
  archived: {
    label: "Archived",
    tone: "neutral",
    hint: "Kept for reproducibility; restore it to use it again",
  },
};

export const stageLabel = (stage: ModelStage | null) =>
  stage ? STAGE[stage].label : "—";

export const isHeld = (stage: ModelStage): stage is HeldStage =>
  stage === "staging" || stage === "production_ready";

export type StageAction = {
  to: ModelStage;
  label: string;
  kind: "promote" | "demote" | "archive" | "restore";
  disabled: boolean;
  /** Why the action is disabled, or what it will also do. */
  note: string | null;
};

const rank = (stage: ModelStage) => LIFECYCLE.indexOf(stage);
const ORDER: StageAction["kind"][] = [
  "promote",
  "demote",
  "restore",
  "archive",
];

/**
 * The buttons for one version: one per move the server allows, worded for the
 * direction of travel. Approval is disabled while the gate refuses it, and a
 * promotion into a held stage says which version it will demote.
 */
export function stageActions(
  version: Pick<ModelVersion, "version" | "stage" | "allowed" | "approval">,
  holders: Record<HeldStage, number | null>,
): StageAction[] {
  const actions = version.allowed.map((to): StageAction => {
    if (to === "archived")
      return {
        to,
        label: "Archive",
        kind: "archive",
        disabled: false,
        note: null,
      };
    if (version.stage === "archived")
      return {
        to,
        label: `Restore to ${STAGE[to].label}`,
        kind: "restore",
        disabled: false,
        note: null,
      };
    if (rank(to) < rank(version.stage))
      return {
        to,
        label: `Send back to ${STAGE[to].label}`,
        kind: "demote",
        disabled: false,
        note: null,
      };
    const blocked = to === "approved" && !version.approval.ready;
    const holder = isHeld(to) ? holders[to] : null;
    return {
      to,
      label: `Promote to ${STAGE[to].label}`,
      kind: "promote",
      disabled: blocked,
      note: blocked
        ? version.approval.reasons.join(" ")
        : holder != null && holder !== version.version
          ? `Version ${holder} moves back to Approved.`
          : null,
    };
  });
  return actions.sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));
}

/** What a rollback of a held stage would do, or null when there is none. */
export function rollbackPlan(
  detail: Pick<ModelDetail, "holders" | "rollback">,
  stage: HeldStage,
): string | null {
  const target = detail.rollback[stage];
  if (target == null) return null;
  const holder = detail.holders[stage];
  return holder == null
    ? `Restore version ${target} to ${STAGE[stage].label}.`
    : `Restore version ${target} to ${STAGE[stage].label}; version ${holder} moves back to Approved.`;
}

const EVENT_KIND: Record<StageEventKind, string> = {
  register: "Registered",
  transition: "Moved",
  demotion: "Demoted",
  rollback: "Rolled back",
  restore: "Restored",
};

/** One audit row as a line: "v2 · Demoted · Staging → Approved". */
export function describeEvent(event: StageEvent): string {
  const move = event.from
    ? `${stageLabel(event.from)} → ${stageLabel(event.to)}`
    : `into ${stageLabel(event.to)}`;
  return `v${event.version} · ${EVENT_KIND[event.kind]} · ${move}`;
}

/** How many versions sit in each stage. */
export function stageCounts(
  versions: Pick<ModelVersion, "stage">[],
): Record<ModelStage, number> {
  const counts = Object.fromEntries(
    [...LIFECYCLE, "archived"].map((stage) => [stage, 0]),
  ) as Record<ModelStage, number>;
  for (const version of versions) counts[version.stage] += 1;
  return counts;
}

export const SELECTION: Record<Selection, string> = {
  selected: "Train/test selection",
  base: "Base configuration",
  trial: "Study trial",
};

/** The headline of a validation report, for a card or a table cell. */
export function evidenceLine(report: ValidationReport): string {
  const found = report.out_of_sample;
  if (!found) return "No out-of-sample result";
  const sharpe = found.metrics.sharpe;
  return `${found.bars} out-of-sample bars · Sharpe ${sharpe == null ? "—" : sharpe.toFixed(2)}`;
}

// ---------------------------------------------------------------- comparison

export const MAX_COMPARE_VERSIONS = 8;

/** Version numbers from a `versions=1,3` query: whole, positive, distinct. */
export function parseVersions(value: string | null): number[] {
  const numbers = (value ?? "")
    .split(",")
    .map((part) => part.trim())
    .filter((part) => /^\d+$/.test(part))
    .map(Number)
    .filter((n) => n > 0);
  return [...new Set(numbers)];
}

export const compareVersionsHref = (modelId: string, versions: number[]) =>
  `/models/${encodeURIComponent(modelId)}/compare?versions=${[...versions].sort((a, b) => a - b).join(",")}`;

/** Add or remove a version from a compare selection, up to the limit. */
export function toggleVersion(selected: number[], version: number): number[] {
  if (selected.includes(version)) return selected.filter((v) => v !== version);
  if (selected.length >= MAX_COMPARE_VERSIONS) return selected;
  return [...selected, version];
}

// ---------------------------------------------------------------- approval gate (labs M18A)

const pct = (value: number) => `${(value * 100).toFixed(1)}%`;

/** The gate in one sentence, leaving out a threshold that is switched off. */
export function gateSummary(gate: Gate, lead = "Approval needs"): string {
  const parts = [
    `at least ${gate.min_oos_bars} out-of-sample bars`,
    "a passed look-ahead test",
  ];
  if (gate.max_drawdown != null && gate.max_drawdown < 1)
    parts.push(
      `an out-of-sample maximum drawdown of at most ${pct(gate.max_drawdown)}`,
    );
  if (gate.min_dsr != null && gate.min_dsr > 0)
    parts.push(`a deflated Sharpe ratio of at least ${pct(gate.min_dsr)}`);
  if (gate.max_pbo != null && gate.max_pbo < 1)
    parts.push(
      `a probability of backtest overfitting of at most ${pct(gate.max_pbo)}`,
    );
  const listed =
    parts.length === 1
      ? parts[0]
      : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
  return `${lead} a validation report with ${listed}.`;
}

const STATUS: Record<
  ApprovalCheck["status"],
  { label: string; tone: "pass" | "fail" | "neutral" }
> = {
  pass: { label: "Passed", tone: "pass" },
  fail: { label: "Failed", tone: "fail" },
  off: { label: "Off", tone: "neutral" },
};

function checkValue(check: ApprovalCheck): string {
  if (check.id === "look_ahead")
    return check.value == null ? "not run" : check.value ? "passed" : "failed";
  if (typeof check.value !== "number") return "—";
  return check.id === "out_of_sample_bars"
    ? String(check.value)
    : pct(check.value);
}

function checkThreshold(check: ApprovalCheck): string {
  if (check.status === "off") return "not checked";
  if (check.id === "look_ahead") return "passed";
  const limit = Number(check.threshold);
  switch (check.id) {
    case "out_of_sample_bars":
      return `at least ${limit}`;
    case "deflated_sharpe":
      return `at least ${pct(limit)}`;
    default:
      return `at most ${pct(limit)}`;
  }
}

/** One row per check of the gate; an older server sends only the reasons. */
export function approvalRows(approval: Approval): {
  id: string;
  label: string;
  status: string;
  tone: "pass" | "fail" | "neutral";
  value: string;
  threshold: string;
  reason: string | null;
}[] {
  return (approval.checks ?? []).map((check) => ({
    id: check.id,
    label: check.label,
    status: STATUS[check.status].label,
    tone: STATUS[check.status].tone,
    value: checkValue(check),
    threshold: checkThreshold(check),
    reason: check.reason,
  }));
}

/** The features a version reads: from its schema, or its derived names. */
export function featureRows(
  input: SignatureInput,
): { name: string; detail: string; definition: string }[] {
  if (input.features)
    return input.features.map((feature) => ({
      name: feature.name,
      detail: [
        `column ${feature.column}`,
        feature.window != null ? `window ${feature.window}` : null,
      ]
        .filter(Boolean)
        .join(" · "),
      definition: feature.definition,
    }));
  return (input.derived ?? []).map((name) => ({
    name,
    detail: "",
    definition: "",
  }));
}
