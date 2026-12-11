// Contract for the research registry API (/api/v1/research). It mirrors the
// backend's services/experiments.py and domain/research/pipeline.py output.
import type { ArtifactSummary } from "@/features/research/model/artifacts";
import type { Params as DatasetParams } from "@/features/research/model/types";
import { api, ApiError, post } from "@/shared/api/client";

export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";
export type LifecycleStatus =
  | "CONFIGURED"
  | "RUNNING"
  | "FAILED"
  | "PASSED"
  | "WARNINGS"
  | "DOCUMENTED"
  | "REPRODUCIBLE";
export type RunStatus =
  "queued" | "running" | "completed" | "failed" | "interrupted";
export type Decision = "trust" | "reject" | "inconclusive" | "";

export type GridParameter = { name: string; values: number[] };

/** Nested walk-forward settings (spec.py NestedSpec); absent while the mode is off. */
export type NestedSpec = {
  inner_train_bars: number;
  inner_validation_bars: number;
  inner_anchored: boolean;
  embargo_bars: number;
  label_horizon_bars: number;
};

export type ExperimentSpec = {
  dataset: { kind: "synthetic" | "historical"; params: DatasetParams };
  strategy: {
    name: string;
    code: string;
    parameters: GridParameter[];
    base: Record<string, number>;
  };
  costs: { capital: number; commission_bps: number; slippage_bps: number };
  validation: {
    split: number;
    walk_forward: boolean;
    train_bars: number;
    test_bars: number;
    anchored: boolean;
    permutations: number;
    seed_paths: number;
    nested?: NestedSpec;
  };
  /** Declared feature columns the strategy receives (domain/features.py). */
  features?: FeatureSpec;
};

export type FeatureKind =
  "sma" | "ema" | "momentum" | "volatility" | "zscore" | "rsi" | "lag";

export type Feature = {
  name: string;
  kind: FeatureKind;
  window: number;
  source: "close" | "volume" | "returns";
};

export type FeatureSpec = { columns: Feature[] };

export type StrategyTemplate = {
  id: string;
  label: string;
  description: string;
  code: string;
  parameters: GridParameter[];
  base: Record<string, number>;
};

export type ResearchOptions = {
  defaults: ExperimentSpec;
  limits: {
    parameters: number;
    values: number;
    configurations: number;
    code: number;
    title: number;
    hypothesis_min: number;
    hypothesis_max: number;
    notebook: number;
  };
  synthetic: {
    models: { id: string; label: string }[];
    scenarios: { id: string; label: string }[];
  };
  historical: {
    symbol: string;
    versions: { version: number; sha256: string; created_at: string }[];
  }[];
  indicators: { name: string; signature: string; description: string }[];
  templates: StrategyTemplate[];
};

export type MetricSet = {
  total_return: number | null;
  cagr: number | null;
  sharpe: number | null;
  sortino: number | null;
  max_drawdown: number | null;
  calmar: number | null;
  volatility: number | null;
  turnover: number | null;
  win_rate: number | null;
  profit_factor: number | null;
  exposure: number | null;
  trades: number | null;
  final_equity: number | null;
};

export type HeadlineMetrics = MetricSet & {
  alpha: number | null;
  beta: number | null;
  var_95: number | null;
  cvar_95: number | null;
  round_trips: number;
};

export type CurvePoint = {
  time: string;
  equity: number;
  benchmark: number;
  drawdown: number;
};

export type Span = { start: string; end: string; bars: number };
export type Skipped = { status: "skipped" | "undefined"; reason: string };
export type Params = Record<string, number>;

export type SplitArm = {
  index: number;
  params: Params;
  in_sample: MetricSet;
  out_of_sample: MetricSet;
  decay: number | null;
};

export type TrainTest =
  | Skipped
  | {
      status: "completed";
      split: number;
      in_sample: Span;
      out_of_sample: Span;
      base: SplitArm;
      selected: SplitArm;
    };

export type Fold = {
  fold: number;
  train: Span;
  test: Span;
  chosen: number;
  params: Params;
  in_sample_sharpe: number | null;
  out_of_sample_sharpe: number | null;
  out_of_sample_return: number | null;
  base_out_of_sample_sharpe: number | null;
  base_out_of_sample_return: number | null;
};

export type WalkForward =
  | Skipped
  | {
      status: "completed";
      mode: "rolling" | "anchored";
      train_bars: number;
      test_bars: number;
      folds: Fold[];
      out_of_sample: Span;
      aggregate: {
        mean_in_sample_sharpe: number | null;
        out_of_sample: MetricSet;
        base_out_of_sample: MetricSet;
        decay: number | null;
        positive_folds: number;
        distinct_choices: number;
      };
      equity_curve: CurvePoint[];
    };

/** Half-open bar index ranges [start, end) of one split (nested.py Fold). */
export type FoldBars = {
  train: [number, number];
  purged: [number, number];
  embargo: [number, number];
};

export type NestedFold = Fold & {
  bars: FoldBars & { test: [number, number] };
  inner: (FoldBars & { validation: [number, number] })[];
  /** Per configuration, in grid order; in sample to the outer fold. */
  inner_validation_sharpes: (number | null)[];
  inner_validation_sharpe: number | null;
};

export type NestedWalkForward =
  | Skipped
  | {
      status: "completed";
      mode: "rolling" | "anchored";
      train_bars: number;
      test_bars: number;
      inner: {
        mode: "rolling" | "anchored";
        train_bars: number;
        validation_bars: number;
        embargo_bars: number;
        label_horizon_bars: number;
      };
      folds: NestedFold[];
      out_of_sample: Span;
      untested_tail_bars: number;
      aggregate: {
        mean_in_sample_sharpe: number | null;
        mean_inner_validation_sharpe: number | null;
        out_of_sample: MetricSet;
        base_out_of_sample: MetricSet;
        decay: number | null;
        inner_validation_decay: number | null;
        positive_folds: number;
        distinct_choices: number;
      };
      stability: {
        choices: { index: number; params: Params; folds: number }[];
        modal_share: number;
        out_of_sample_sharpe: {
          min: number | null;
          median: number | null;
          max: number | null;
          mean: number | null;
          stdev: number | null;
        };
      };
      equity_curve: CurvePoint[];
    };

export type Stability = {
  score: number | null;
  class: "robust" | "sensitive" | "fragile" | "untested" | "no-edge";
  neighbors: number;
  reason: string;
};

export type Surface = {
  configurations: number;
  parameters: GridParameter[];
  points: ({ index: number; params: Params } & MetricSet)[];
  base: number;
  best: number;
  median: number;
  worst: number;
  base_rank: number;
  positive_share: number;
  sharpe_distribution: {
    min: number | null;
    median: number | null;
    max: number | null;
    std: number | null;
  };
  influence: {
    name: string;
    values: number[];
    mean_sharpe: (number | null)[];
    spread: number;
  }[];
  stability: Stability;
  best_stability: Stability;
};

export type CostStress = {
  levels: {
    cost_bps: number;
    sharpe: number | null;
    cagr: number | null;
    total_return: number | null;
    final_equity: number | null;
  }[];
  current_bps: number;
  break_even_bps: number | null;
  break_even_above?: number;
  margin?: number | null;
  reason?: string;
};

export type SeedPath = {
  seed: number;
  strategy: MetricSet;
  benchmark: MetricSet;
};
export type SeedDispersion =
  | Skipped
  | {
      status: "completed";
      original: SeedPath;
      paths: SeedPath[];
      beats_benchmark_share: number;
      original_beats_benchmark: boolean;
      mean_sharpe: number | null;
      std_sharpe: number | null;
      positive_share: number;
      original_z: number | null;
    };

export type DeflatedSharpe =
  | Skipped
  | {
      status: "completed";
      dsr: number;
      psr: number;
      sharpe: number;
      expected_max_sharpe: number;
      trial_sharpe_std: number;
      trials: number;
      observations: number;
      skewness: number;
      kurtosis: number;
    };

export type Overfitting =
  | Skipped
  | {
      status: "completed";
      pbo: number;
      blocks: number;
      combinations: number;
      configurations: number;
      median_logit: number;
      oos_below_risk_free: number;
      in_sample_sharpe_median: number | null;
      out_of_sample_sharpe_median: number | null;
    };

export type RandomTiming =
  | Skipped
  | {
      status: "completed";
      p_value: number;
      permutations: number;
      seed: number;
      actual_sharpe: number;
      percentile: number;
      null_median: number | null;
      null_p05: number | null;
      null_p95: number | null;
    };

export type Concentration =
  | Skipped
  | {
      status: "completed";
      best_year: string;
      best_year_pnl: number;
      share: number;
      years: number;
      losing_years: number;
    };

export type CheckStatus = "pass" | "warn" | "fail" | "skip";
export type RedTeamCheck = {
  id: string;
  title: string;
  status: CheckStatus;
  severity: "medium" | "high" | null;
  finding: string;
  evidence: Record<string, unknown>;
  lesson: string | null;
};

export type RiskSummary = {
  level: RiskLevel;
  passed: number;
  warnings: number;
  high: number;
  failed: number;
  skipped: number;
};

export type Trade = {
  time: string;
  side: "BUY" | "SELL";
  price: number;
  quantity: number;
  commission: number;
  pnl: number | null;
};

export type Results = {
  valid: boolean;
  seeds: {
    dataset: number | null;
    random_timing: number;
    alternative_paths: number[];
  };
  dataset: {
    bars: number;
    start: string;
    end: string;
    quality: {
      checks: {
        id: string;
        label: string;
        status: "pass" | "warn" | "info";
        detail: string | null;
      }[];
      issues: number;
    };
  };
  configurations: Params[];
  base_index: number;
  headline: {
    params: Params;
    metrics: HeadlineMetrics;
    equity_curve: CurvePoint[];
    yearly: { year: string; pnl: number; return: number | null }[];
    trades: Trade[];
    trades_total: number;
    stdout: string;
  };
  benchmarks: {
    rows: {
      id: "strategy" | "buy_hold" | "trend" | "cash";
      label: string;
      metrics: MetricSet;
    }[];
  };
  lookahead: {
    status: "pass" | "fail";
    checks: {
      bars: number;
      time: string;
      match: boolean;
      first_difference?: string;
      error?: string;
    }[];
  };
  validation: {
    train_test: TrainTest;
    walk_forward: WalkForward;
    /** Present only when the run's specification set validation.nested. */
    nested?: NestedWalkForward;
  };
  robustness: { surface: Surface; costs: CostStress; seeds: SeedDispersion };
  diagnostics: {
    trials: { run: number; strategy_configurations: number };
    deflated_sharpe: DeflatedSharpe;
    pbo: Overfitting;
    random_timing: RandomTiming;
    concentration: Concentration;
  };
  redteam: { checks: RedTeamCheck[]; risk: RiskSummary };
};

export type Provenance = {
  quanta_version: string;
  engine: { name: string; version: string; sha256: string };
  environment: {
    python: string;
    implementation: string;
    numpy: string;
    platform: string;
    sha256: string;
    // Lineage facts (M1), recorded beside the fingerprinted four. A run stored
    // before M1 lacks them: read a missing key as "not recorded".
    lockfile_sha256?: string | null;
    engine_abi?: number | null;
    engine_lib_sha256?: string | null;
    image?: string | null;
    cpu_count?: number | null;
  };
  runtime: string;
  git_commit: string | null;
  code_revision_source?: "env" | "git" | "unknown";
  dataset: {
    kind: "synthetic" | "historical";
    key: string;
    label: string;
    source: string;
    version: number;
    version_id?: string;
    version_sha256: string;
    sha256: string;
    bars: number;
    start: string;
    end: string;
    // A reproduction read the version's retained bytes, not the current file.
    pinned?: boolean;
  };
  strategy: StrategyRef;
  config_sha256: string;
  // Recorded beside the environment snapshot since labs item 13: not part of
  // the environment id. A run stored before lacks them.
  hardware?: Hardware | null;
  packages?: Packages | null;
  seeds: Record<string, number | number[] | null>;
  configurations: number;
  prior_trials?: number;
  result_sha256: string;
};

export type Hardware = {
  cpu_model: string | null;
  cpu_count: number | null;
  memory_bytes: number | null;
  memory_limit_bytes: number | null;
};

/** Installed Python distributions as `name==version`, sorted by name. */
export type Packages = { count: number; sha256: string; items: string[] };

/** Packages that differ between a run's record and the current environment. */
export type PackageChanges = {
  added: string[];
  removed: string[];
  changed: { name: string; from: string; to: string }[];
};

/**
 * What the API process would record now (`GET /environment`), for drift. The
 * installed packages come by count and digest only; `package_changes` lists the
 * differences from the run named by `run_id`.
 */
export type CurrentEnvironment = Pick<
  Provenance,
  | "quanta_version"
  | "engine"
  | "environment"
  | "runtime"
  | "git_commit"
  | "hardware"
> & {
  packages?: Pick<Packages, "count" | "sha256"> | null;
  package_changes?: PackageChanges | null;
  code_revision_source: "env" | "git" | "unknown";
  worker: "embedded" | "external";
};

export type Reproduction = {
  verdict: "identical" | "equivalent" | "different";
  inputs: {
    id: string;
    label: string;
    same: boolean;
    original: string;
    rerun: string;
  }[];
  changed_inputs: string[];
  output_identical: boolean;
  metric_differences: {
    metric: string;
    original: number | string | null;
    rerun: number | string | null;
  }[];
  largest_relative_difference: number;
};

export type StrategyRef = {
  id: string;
  name: string;
  version: number;
  sha256: string;
};

export type RunSummary = {
  id: string;
  experiment_id: string;
  number: number;
  // `study` is a hyperparameter study (M7); it never becomes the current run.
  kind: RunKind;
  rerun_of: string | null;
  status: RunStatus;
  stage: string | null;
  progress: { done: number; total: number | null };
  summary: {
    risk?: RiskLevel;
    valid?: boolean;
    configurations?: number;
    metrics?: Pick<
      MetricSet,
      "cagr" | "sharpe" | "max_drawdown" | "turnover" | "total_return"
    >;
  };
  reproduction: Reproduction | null;
  strategy: StrategyRef;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  // How the run executes (M3); null for a run registered before jobs.
  job?: RunJob | null;
};

export type RunJob = {
  id: string;
  state:
    "queued" | "running" | "cancelling" | "cancelled" | "completed" | "failed";
  attempts: number;
  deadline_at: number | null;
  heartbeat_at: number | null;
  error: string | null;
  usage: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

export type RunKind = "run" | "rerun" | "reproduce" | "study";

export type RunDetail = RunSummary & {
  spec: {
    experiment: ExperimentSpec;
    strategy: StrategyRef;
    study?: StudySettings;
  };
  provenance: Provenance | Record<string, never>;
  results: Results | null;
  /**
   * Labs M18A: the run's output artifacts, what it produced and what names it,
   * as the Artifact Explorer lists them. Absent from older servers.
   */
  artifacts?: ArtifactSummary[];
};

// ---------------------------------------------------------------- studies (M7)

export type StudyAlgorithm =
  | "grid"
  | "random"
  | "successive_halving"
  | "tpe"
  | "hyperband"
  | "nsga2"
  | "gp";

/** Acquisition functions of the gp algorithm (labs M15A). */
export type StudyAcquisition = "ei" | "ucb" | "pi";

export type StudyObjective =
  | "sharpe"
  | "sortino"
  | "max_drawdown"
  | "turnover"
  | "cost_adjusted_return"
  | "prediction_error"
  | "transaction_costs";

export type SpaceParameter = {
  type: "integer" | "float" | "categorical";
  low?: number;
  high?: number;
  step?: number;
  log?: boolean;
  choices?: (number | string | boolean)[];
  condition?: { parameter: string; equals?: unknown; in?: unknown[] };
};

export type SearchSpace = Record<string, SpaceParameter>;

export type ResultConstraint = {
  metric: string;
  min?: number | null;
  max?: number | null;
};

export type StudyRequest = {
  algorithm: StudyAlgorithm;
  objective: StudyObjective;
  search_space?: SearchSpace;
  constraints?: string[];
  result_constraints?: ResultConstraint[];
  selection?: "auto" | "holdout" | "nested";
  seed: number;
  max_trials: number;
  max_wall_seconds?: number;
  steps?: number;
  parallelism?: number;
  cost_multiplier?: number;
  /** Successive halving and Hyperband: the rung growth and the first rung. */
  halving?: { reduction_factor: number; min_steps: number };
  /** NSGA-II (labs M14): two or three objectives; `objective` is the first. */
  objectives?: StudyObjective[];
  population_size?: number;
  /** Retries of a failed trial, 0 to 3 (default 1). */
  retries?: number;
  /**
   * The gp algorithm (labs M15A): the acquisition function, `xi` (ei, pi) or
   * `kappa` (ucb), and the random trials before the model is used.
   */
  acquisition?: StudyAcquisition;
  xi?: number;
  kappa?: number;
  startup_trials?: number;
};

/** Frozen settings. Studies from before labs M14 have none of the optional keys. */
export type StudySettings = Required<
  Omit<
    StudyRequest,
    | "search_space"
    | "result_constraints"
    | "objectives"
    | "population_size"
    | "retries"
    | "acquisition"
    | "xi"
    | "kappa"
    | "startup_trials"
  >
> & {
  search_space: SearchSpace;
  result_constraints: ResultConstraint[];
  halving: { reduction_factor: number; min_steps: number };
  objectives?: StudyObjective[];
  population_size?: number;
  retries?: number;
  /** gp studies only, with defaults applied: `xi` or `kappa`, never both. */
  acquisition?: StudyAcquisition;
  xi?: number;
  kappa?: number;
  startup_trials?: number;
};

/** `running` while a trial runs; `interrupted` when its study ended without it. */
export type TrialStatus =
  "complete" | "failed" | "pruned" | "cancelled" | "running" | "interrupted";

/** A failed try a retry followed, or an attempt that stopped while the trial ran. */
export type TrialEvent = {
  attempt: number;
  outcome: "failed" | "interrupted";
  error?: string;
};

export type Trial = {
  number: number;
  attempt: number;
  params: Record<string, number | string | boolean>;
  params_sha256: string;
  status: TrialStatus;
  value: number | null;
  intermediate: (number | null)[];
  metrics: Partial<MetricSet> | null;
  feasible: boolean | null;
  violations: string[];
  error: string | null;
  seed: number | null;
  wall_seconds: number | null;
  cpu_seconds: number | null;
  sandbox_cpu_seconds: number | null;
  created_at: string;
  /** Several objectives: one value each (labs M14). Absent on older studies. */
  objective_values?: (number | null)[] | null;
  history?: TrialEvent[];
};

export type StudyImportance =
  | {
      status: "completed";
      method: string;
      trials: number;
      values: { parameter: string; importance: number }[];
      excluded: string[];
    }
  | { status: "skipped"; reason: string };

export type StudyResults = {
  kind: "study";
  algorithm: StudyAlgorithm;
  optimizer: { engine: string; version: string };
  objective: {
    metric: StudyObjective;
    direction: "maximize" | "minimize";
    label: string;
    cost_multiplier: number;
  };
  seed: number;
  limits: Record<string, unknown>;
  selection: Record<string, unknown>;
  trials: Record<
    TrialStatus | "total" | "infeasible" | "rejected_samples",
    number
  >;
  stopped: string | null;
  failed_trials: {
    number: number;
    params: Trial["params"];
    error: string;
    tries?: number;
  }[];
  /** Several objectives (labs M14). */
  objectives?: ObjectiveView[];
  pareto_front?: ParetoFront;
  diagnostics?: StudyDiagnostics;
  best: {
    number: number;
    params: Trial["params"];
    params_sha256: string;
    value: number | null;
    selection: Partial<MetricSet> | null;
    out_of_sample: Partial<MetricSet> | null;
    decay: number | null;
    causal?: boolean;
    error?: string;
  } | null;
  best_so_far: {
    number: number;
    status: TrialStatus;
    value: number | null;
    feasible: boolean | null;
    best: number | null;
  }[];
  importance: StudyImportance;
  trial_sequence_sha256: string;
};

export type ObjectiveView = {
  metric: StudyObjective;
  direction: "maximize" | "minimize";
  label: string;
};

export type ParetoMember = {
  number: number;
  params: Trial["params"];
  params_sha256: string;
  values: number[];
  selection: Partial<MetricSet> | null;
  out_of_sample: Partial<MetricSet> | null;
  decay: number | null;
  causal: boolean | null;
  deflated_sharpe: DeflatedSharpe;
  error?: string;
};

export type ParetoFront = {
  size: number;
  evaluated: number;
  members: ParetoMember[];
};

export type StudyDiagnostics = {
  trials: { study: number; prior: number; total: number };
  deflated_sharpe: DeflatedSharpe;
  pbo: Overfitting;
};

/** What a resumed attempt recovered, from the run's provenance (labs M14). */
export type StudyRecovery = {
  attempt: number;
  replayed: number;
  interrupted: number[];
  diverged_at: number | null;
};

export type StudyRun = Omit<RunDetail, "results"> & {
  results: StudyResults | null;
};

export type TrialTable = {
  run: StudyRun;
  study: StudySettings | null;
  trials: Trial[];
};

// ---------------------------------------------------------------- comparison (M7)

export type ComparisonScope =
  "full" | "in_sample" | "out_of_sample" | "walk_forward";

export type ComparisonItem = {
  run_id: string;
  run_number: number;
  kind: RunKind;
  rerun_of: string | null;
  finished_at: string | null;
  experiment: { id: string; number: number; title: string };
  parent: { id: string; number: number; title: string } | null;
  strategy: StrategyRef;
  dataset: {
    key: string | null;
    version: number | null;
    version_id: string | null;
    label: string | null;
    sha256: string | null;
  };
  config_sha256: string | null;
  result_sha256: string | null;
  costs: ExperimentSpec["costs"];
  validation: ExperimentSpec["validation"];
  parameters: Record<string, number>;
  study: {
    algorithm: StudyAlgorithm;
    objective: StudyObjective;
    seed: number;
    best_params: Trial["params"] | null;
  } | null;
};

export type ComparisonUnit =
  "percent" | "ratio" | "number" | "count" | "bps" | "bars";

export type ComparisonMetric = {
  id: string;
  label: string;
  unit: ComparisonUnit;
  values: Partial<Record<ComparisonScope | "run", number | null>>[];
  /**
   * Labs M18A: why a value is missing, one record per column (`{scope:
   * reason}`, or `{run: reason}` for a run-level metric). Absent from older
   * servers.
   */
  notes?: Partial<Record<ComparisonScope | "run", string>>[];
};

export type Comparison = {
  items: ComparisonItem[];
  scopes: {
    id: ComparisonScope;
    label: string;
    sample: "full" | "in" | "out";
  }[];
  categories: {
    id: string;
    label: string;
    scoped: boolean;
    metrics: ComparisonMetric[];
  }[];
  unavailable: { category: string; metrics: string[]; reason: string }[];
};

export type Notebook = {
  conclusion?: string;
  limitations?: string;
  decision?: Decision;
};

export type QualityComponent = {
  id: string;
  label: string;
  weight: number;
  score: number;
  note: string;
};

export type ExperimentSummary = {
  id: string;
  number: number;
  title: string;
  strategy: string;
  dataset: string;
  status: LifecycleStatus;
  risk: RiskLevel | null;
  metrics: Pick<
    MetricSet,
    "cagr" | "sharpe" | "max_drawdown" | "turnover" | "total_return"
  > | null;
  run_count: number;
  active: boolean;
  created_at: string;
  updated_at: string;
};

export type ExperimentDetail = ExperimentSummary & {
  hypothesis: string;
  hypothesis_registered_at: string;
  hypothesis_locked: boolean;
  spec: ExperimentSpec;
  notebook: Notebook;
  lifecycle: {
    status: LifecycleStatus;
    steps: { id: string; label: string; done: boolean }[];
  };
  quality: { score: number | null; components: QualityComponent[] };
  spec_changed: boolean;
  strategy_versions: { version: number; sha256: string; created_at: string }[];
  runs: RunSummary[];
  active_run: RunSummary | null;
  current: RunDetail | null;
  reproduction: Reproduction | null;
  // Lineage (M2): the experiment this one was forked from, and its forks.
  parent?: ExperimentLink | null;
  children?: ExperimentLink[];
  // Audited edits after the first result (labs item 13), newest first.
  edits?: { count: number; items: ExperimentEdit[] };
};

/** One audited change to an experiment made after its first result. */
export type ExperimentEdit = {
  number: number;
  fields: ExperimentEditField[];
  before: Partial<Record<ExperimentEditField, string | null>>;
  after: Partial<Record<ExperimentEditField, string | null>>;
  current_run_id: string | null;
  created_at: string;
};

export type ExperimentEditField =
  | "title"
  | "spec_sha256"
  | "strategy_version_id"
  | "conclusion"
  | "limitations"
  | "decision";

export type ExperimentLink = {
  id: string;
  number: number;
  title: string;
  relation: "fork";
};

export type ExperimentFork = { title?: string; hypothesis?: string };

export type ExperimentCreate = {
  title: string;
  hypothesis: string;
  spec: ExperimentSpec;
  run?: boolean;
};

export type ExperimentUpdate = {
  title?: string;
  hypothesis?: string;
  spec?: ExperimentSpec;
  notebook?: Notebook;
};

export type ReportFormat = "markdown" | "html";

const base = "/research";

export const researchApi = {
  options: () => api<ResearchOptions>(`${base}/options`),
  list: () => api<{ experiments: ExperimentSummary[] }>(`${base}/experiments`),
  create: (body: ExperimentCreate) =>
    post<ExperimentDetail>(`${base}/experiments`, body),
  get: (id: string) => api<ExperimentDetail>(`${base}/experiments/${id}`),
  update: (id: string, body: ExperimentUpdate) =>
    api<ExperimentDetail>(`${base}/experiments/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  remove: (id: string) =>
    api<{ ok: boolean }>(`${base}/experiments/${id}`, { method: "DELETE" }),
  run: (id: string) => post<RunSummary>(`${base}/experiments/${id}/runs`, {}),
  getRun: (id: string) => api<RunDetail>(`${base}/runs/${id}`),
  rerun: (runId: string) => post<RunSummary>(`${base}/runs/${runId}/rerun`, {}),
  // Replays the run on the dataset version it read (its retained bytes).
  reproduce: (runId: string) =>
    post<RunSummary>(`${base}/runs/${encodeURIComponent(runId)}/reproduce`, {}),
  fork: (id: string, body: ExperimentFork = {}) =>
    post<ExperimentDetail>(
      `${base}/experiments/${encodeURIComponent(id)}/fork`,
      body,
    ),
  cancel: (runId: string) =>
    post<RunSummary>(`${base}/runs/${encodeURIComponent(runId)}/cancel`, {}),
  /** With a run id, `package_changes` lists packages that differ from its own. */
  environment: (runId?: string) =>
    api<CurrentEnvironment>(
      runId
        ? `${base}/environment?run_id=${encodeURIComponent(runId)}`
        : `${base}/environment`,
    ),
  startStudy: (id: string, body: StudyRequest) =>
    post<RunSummary>(`${base}/experiments/${id}/studies`, body),
  trials: (runId: string) => api<TrialTable>(`${base}/runs/${runId}/trials`),
  compare: (selection: { runs?: string[]; experiments?: string[] }) => {
    const query = new URLSearchParams();
    if (selection.runs?.length) query.set("runs", selection.runs.join(","));
    if (selection.experiments?.length)
      query.set("experiments", selection.experiments.join(","));
    return api<Comparison>(`${base}/compare?${query.toString()}`);
  },
  reportUrl: (id: string, format: ReportFormat) =>
    `/api/v1${base}/experiments/${id}/report?format=${format}`,
  async downloadReport(id: string, format: ReportFormat) {
    let response: Response;
    try {
      response = await fetch(researchApi.reportUrl(id, format), {
        credentials: "same-origin",
        signal: AbortSignal.timeout(20000),
      });
    } catch {
      throw new ApiError("The API is unavailable.", 0);
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new ApiError(
        typeof body?.detail === "string"
          ? body.detail
          : "The research note could not be exported.",
        response.status,
      );
    }
    const name =
      /filename="([^"]+)"/.exec(
        response.headers.get("Content-Disposition") || "",
      )?.[1] || `quanta-experiment.${format === "html" ? "html" : "md"}`;
    const url = URL.createObjectURL(await response.blob());
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = name;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};

export const activeStatuses: RunStatus[] = ["queued", "running"];
export const isActive = (run: Pick<RunSummary, "status"> | null | undefined) =>
  !!run && activeStatuses.includes(run.status);
