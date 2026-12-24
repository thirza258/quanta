// Contract for the data lab API (/api/v1/data). It mirrors the backend's
// services/datasets.py, services/ingestion.py and services/dataset_diff.py.

/** What the data is. Nothing user-supplied is ever "historical, verified". */
export type Origin = "synthetic" | "user_supplied";

export type Labelled = { synthetic: boolean; label: string; origin: Origin };

export type DatasetKind = "security_store" | "universe_snapshot";

export type VersionRef = {
  id: string;
  key: string;
  version: number;
  sha256: string;
};

export type DatasetSummary = Labelled & {
  id: string;
  name: string;
  kind: DatasetKind;
  source: string;
  created_at: string;
  version: VersionRef | null;
  versions: number;
  number: number | null;
  size: number;
  start: string | null;
  end: string | null;
  quality: QualityStatus | null;
  /** Datasets this one was derived from (a snapshot names its store). */
  parents: string[];
};

export type DatasetList = {
  datasets: DatasetSummary[];
  synthetic: boolean;
  label: string | null;
};

export type LineageStep = { step: string } & Record<string, unknown>;

export type ParentRef = {
  dataset_id: string;
  version_id: string;
  key: string;
  version: number;
  sha256: string;
};

export type VersionLineage = {
  source: string;
  source_ids: string[];
  schema_version: number;
  parents: ParentRef[];
  previous?: VersionRef | null;
  code_revision: string | null;
  adjustment: string;
  adapter?: { kind: string; version: number };
  settings?: Record<string, unknown>;
  checksum?: {
    source_sha256: string;
    bars_sha256: string;
    base_sha256?: string;
    version_sha256: string;
    content_sha256?: string;
  };
  /** A restored version: its source, and the audit record's id, actor, time and reason. */
  restored_from?: RestoredFrom;
  restore?: { id: string; actor: string; at: string; reason: string };
  ingestion?: { job_id: string; kind?: IngestKind };
  /** How an ingested version's default universe (ALL) is made. */
  default_universe?: { universe: string; rule: string; stored: string };
  provenance?: string;
  steps: LineageStep[];
};

export type VersionDetail = {
  number: number;
  version_id: string;
  key: string;
  version: number;
  sha256: string;
  kind: string;
  meta: Record<string, unknown> & {
    universes?: string[];
    start?: string | null;
    end?: string | null;
    bars?: { sha256: string; rows: number; size: number } | number;
    size?: number;
    members?: { security_id: string; ticker: string | null }[];
    universe?: string;
    as_of?: string;
    view?: string;
    layers?: Partial<Record<LayerKind, LayerInfo>>;
  };
  lineage: VersionLineage;
  created_at: string;
  /** The version this one was restored from, or null (absent before item 4). */
  restored_from?: RestoredFrom | null;
  /** The digest of the version's content: its source's for a restore. */
  content_sha256?: string;
};

export type RestoredFrom = {
  number: number;
  version_id: string;
  sha256: string;
  content_sha256: string;
};

/** One audited restore of a dataset version. */
export type DatasetRestore = {
  id: string;
  number: number;
  version_id: string;
  from_number: number;
  from_version_id: string;
  content_sha256: string;
  actor: string;
  reason: string;
  created_at: string;
};

export type RestoreResult = {
  dataset_id: string;
  number: number;
  version_id: string;
  sha256: string;
  content_sha256: string;
  restored_from: RestoredFrom;
  restore: DatasetRestore;
};

export type DatasetDetail = Labelled & {
  id: string;
  name: string;
  kind: DatasetKind;
  source: string;
  schema_version: number;
  lineage: Record<string, unknown>;
  created_at: string;
  /** Universes the store answers for: recorded ones, plus ALL when ingested. */
  universes?: string[];
  versions: VersionDetail[];
  /** The audit trail of restores, newest first (absent before item 4). */
  restores?: DatasetRestore[];
  quality: {
    id: string;
    status: QualityStatus;
    trigger: string;
    created_at: string;
  }[];
};

export type Security = {
  security_id: string;
  name: string;
  asset_class: string;
  currency: string;
  listed_on: string;
  ticker: string | null;
  tickers: { ticker: string; valid_from: string; valid_to: string | null }[];
  status: "listed" | "delisted";
  delisted_on: string | null;
  /** What ended it: a delisting, merger or acquisition. */
  exit_type?: string | null;
};

export type SecurityList = Labelled & {
  dataset_id: string;
  as_of: string;
  securities: Security[];
};

export type View =
  "raw" | "split_adjusted" | "dividend_adjusted" | "total_return";

export type Bar = {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  /** When Quanta received the bar: its own time for ingested bars, else its version's. */
  ingested_at?: string;
};

export type CorporateAction = {
  id: string;
  security_id: string;
  type: string;
  ex_date: string;
  published_at: string;
  ingested_at: string | null;
  ratio: number | null;
  amount: number | null;
  new_ticker: string | null;
  proceeds: number | null;
  reason: string | null;
  /** A rights issue's subscription price. */
  price?: number | null;
  /** Cash per target share in a merger or acquisition. */
  cash?: number | null;
  /** The spun-off security, or the acquirer. */
  other_security_id?: string | null;
  ticker?: string | null;
};

/** The price adjustment factor of a rights issue or spin-off (MSCI Appendix I). */
export type ActionFactor = {
  type: string;
  /** The ex-date session whose close the factor uses. */
  session: string;
  source: string;
  paf: number;
  value_per_share: number;
  applied: boolean;
  inputs: Record<string, number | string | null>;
  reason?: string;
};

export type Consideration = {
  cash: number;
  ratio: number;
  acquirer: string | null;
  acquirer_close: number | null;
  acquirer_session: string | null;
  source: string;
};

export type Series = Labelled & {
  dataset_id: string;
  version: VersionRef;
  security_id: string;
  tickers: { ticker: string; valid_from: string; valid_to: string | null }[];
  as_of: string;
  view: View;
  methodology: string;
  applied_actions: string[];
  actions: CorporateAction[];
  delisting: {
    action_id: string;
    type?: string;
    ex_date: string;
    reason: string | null;
    proceeds: number | null;
    delisting_return: number | null;
    consideration?: Consideration;
  } | null;
  /** By action id: each rights issue's and spin-off's factor, applied or not. */
  factors?: Record<string, ActionFactor>;
  /** `bar`: each bar's own ingestion time; `version`: the version's creation time. */
  ingestion_time?: "bar" | "version";
  /** When the version was created: the ingestion time of bars without receipts. */
  received_at?: string;
  bars: Bar[];
};

export type ActionList = Labelled & {
  dataset_id: string;
  as_of: string;
  types: string[];
  actions: CorporateAction[];
};

export type UniverseMembers = Labelled & {
  dataset_id: string;
  universe: string;
  as_of: string;
  members: {
    security_id: string;
    ticker: string | null;
    name: string | null;
  }[];
};

export type Observation = {
  id: string;
  security_id: string;
  field: string;
  period: string;
  value: number | null;
  event_time: string;
  published_at: string;
  ingested_at: string | null;
  effective_at: string | null;
};

export type ObservationList = Labelled & {
  dataset_id: string;
  as_of: string;
  observations: Observation[];
};

/** A security's sector in a scheme over an effective date range, point in time. */
export type SectorClass = {
  id: string;
  security_id: string;
  scheme: string;
  sector: string;
  effective_from: string;
  effective_to: string | null;
  published_at: string;
  ingested_at: string | null;
  ticker: string | null;
};

export type SectorList = Labelled & {
  dataset_id: string;
  as_of: string;
  schemes: string[];
  scheme_label: string | null;
  sectors: SectorClass[];
};

export type QualityStatus = "pass" | "warn" | "fail";

/** An ingestion's record-level validation, kept with its quality result. */
export type Validation = {
  kind: IngestKind;
  job_id: string;
  rows_read: number;
  accepted: number;
  added: number;
  already_stored: number;
  dead_letters: number;
  reasons: Record<string, number>;
  status: "pass" | "warn";
};

export type QualityRule = {
  id: string;
  label: string;
  description: string;
  severity: "error" | "warn";
  params: Record<string, number | boolean>;
  /** `warn`: an opt-in rule found only warnings. `skipped`: disabled, or nothing to check. */
  status: "pass" | "warn" | "fail" | "skipped";
  count: number;
  examples: Record<string, unknown>[];
  /** Opt-in rules: findings by level, measurements and why a rule was skipped. */
  counts?: Record<string, number>;
  metrics?: Record<string, unknown>;
  note?: string | null;
};

export type QualityResult = Labelled & {
  id: string;
  dataset_id: string;
  version_id: string;
  trigger: "registration" | "request" | "ingestion" | "reconciliation";
  status: QualityStatus;
  config: Record<string, unknown>;
  config_sha256: string;
  rules: QualityRule[];
  rows: Record<string, number>;
  validation?: Validation | null;
  /** The saved configuration's version the run used (0: the default); null when ad hoc. */
  config_version?: number | null;
  created_at: string;
};

export type QualityList = Labelled & {
  dataset_id: string;
  results: QualityResult[];
};

export type ChangeKind = "added" | "removed" | "changed";

export type BarValues = {
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  volume: number | null;
};

export type DiffChange = {
  security_id: string;
  time: string;
  change: ChangeKind;
  fields: (keyof BarValues)[];
  before: BarValues | null;
  after: BarValues | null;
};

export type DiffSide = {
  dataset_id: string;
  number: number;
  version_id: string;
  sha256: string;
  created_at: string;
  source: string | null;
  source_ids: string[];
  source_sha256: string | null;
};

export type Diff = Labelled & {
  dataset_id: string;
  against_dataset_id: string | null;
  base: DiffSide;
  target: DiffSide;
  summary: Record<ChangeKind | "unchanged", number>;
  fields: Partial<Record<keyof BarValues, number>>;
  securities: { added: string[]; removed: string[]; changed: string[] };
  source: {
    modified: boolean;
    content_modified: boolean;
    base_sha256: string | null;
    target_sha256: string | null;
  };
  total: number;
  offset: number;
  limit: number;
  change: ChangeKind | null;
  security_id: string | null;
  changes: DiffChange[];
};

export type JobState = "running" | "paused" | "failed" | "completed";

export type JobStats = {
  pages: number;
  rows_read: number;
  accepted: number;
  dead_letters: number;
  duplicates_dropped: number;
  conflicts: number;
  out_of_order: number;
  converted: number;
  retries: number;
};

export type IngestionJob = Labelled & {
  id: string;
  state: JobState;
  resumable: boolean;
  format: FileFormat | "rest";
  kind?: IngestKind;
  source: {
    name: string;
    filename: string | null;
    url: string | null;
    sha256: string;
    size: number;
    media_type: string;
  };
  settings: Record<string, unknown>;
  dataset_id: string | null;
  version: { number: number; version_id: string; sha256: string } | null;
  unchanged: boolean;
  quality: QualityStatus | null;
  stats: JobStats;
  checkpoint: { pages_done: number; rows_read: number; done: boolean };
  attempts: number;
  error: string | null;
  created_at: string;
  updated_at: string | null;
  started_at: string | null;
  finished_at: string | null;
};

export type DeadLetter = {
  row: number;
  reason: string;
  message: string;
  record: Record<string, unknown>;
};

export type DeadLetters = {
  job_id: string;
  total: number;
  reported: number;
  offset: number;
  limit: number;
  counts: Record<string, number>;
  reasons: Record<string, string>;
  dead_letters: DeadLetter[];
};

export type Usage = {
  guest: boolean;
  bytes: {
    datasets: number;
    staging: number;
    used: number;
    cap: number;
    free: number;
  };
  counts: {
    stores: number;
    snapshots: number;
    blobs: number;
    max_stores: number;
    max_snapshots: number;
  };
  limits: {
    upload_bytes: number;
    rows: number;
    pages: number;
    seconds: number;
    rest: boolean;
  };
  formats: string[];
  mode: "synchronous";
};

/** What an uploaded file holds. */
export type IngestKind = "bars" | "actions" | "statements" | LayerKind;

/** A layer of intraday events or macro series kept by a store version. */
export type LayerKind =
  "trades" | "quotes" | "book" | "indicators" | "rates" | "fx" | "commodities";

export type LayerInfo = {
  kind: LayerKind;
  sha256: string;
  rows: number;
  size: number;
};

/** One row of a layer: its columns depend on the kind (backend LAYER_TYPES). */
export type LayerRow = Record<string, string | number | null>;

export type LayerList = Labelled & {
  dataset_id: string;
  number: number;
  kind: LayerKind;
  layer: LayerInfo;
  as_of: string | null;
  total: number;
  offset: number;
  rows: LayerRow[];
};

export type LayerQuery = {
  version?: number;
  security_id?: string;
  series?: string;
  start?: string;
  end?: string;
  as_of?: string;
  limit?: number;
  offset?: number;
};

/** How an uploaded file is read (backend adapters.py). */
export type FileFormat = "csv" | "parquet" | "sqlite";

/** Upload settings sent as query parameters (backend adapters.IngestSettings). */
export type IngestOptions = {
  format: FileFormat;
  /** The base table of a SQLite file; required for it, unused else. */
  table?: string;
  /** What a rates file's values are; stored as decimal fractions. */
  rate_unit?: "percent" | "decimal" | "bps";
  /** Bars by default; actions and statements need `dataset_id`. */
  kind?: IngestKind;
  name?: string;
  dataset_id?: string;
  filename?: string;
  symbol?: string;
  timezone?: string;
  currency?: string;
  asset_class?: string;
  delimiter?: string;
  synthetic?: boolean;
  page_rows?: number;
  columns?: Record<string, string>;
};

/** The synthetic fixtures the data lab can load. */
export type FixtureName = "synthetic-equities" | "synthetic-corporate-events";

/** What a research run on a store reads (backend datasets.StoreSource). */
export type StoreSource = {
  dataset_id: string;
  universe: string;
  as_of: string;
  view: View;
  security_id: string;
};

/** The few fields of a research experiment and run the data lab shows. */
export type ExperimentChoice = { id: string; number: number; title: string };
export type StartedRun = {
  id: string;
  experiment_id: string;
  number: number;
  status: string;
};

/** A cross-source reconciliation request: another store's version as reference. */
export type ReconcileRequest = {
  reference_dataset_id: string;
  version?: number;
  reference_version?: number;
  params?: Record<string, number | boolean>;
};
