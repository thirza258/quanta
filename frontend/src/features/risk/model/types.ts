// The risk lab's API shapes (/api/v1/risk; docs/RISK_LAB.md). Only the fields
// the pages read are typed; the rest of a report is passed through untouched,
// so an export keeps everything the server sent.

export type AssetClass =
  "equity" | "bond" | "credit" | "fx" | "commodity" | "other";

export type Sensitivities = {
  beta: number;
  duration: number;
  convexity: number;
  spread_duration: number;
  commodity_beta: number;
};

export type Position = {
  id: string;
  name?: string | null;
  asset_class: AssetClass;
  currency: string;
  sizing?: "quantity" | "weight";
  quantity?: number | null;
  price?: number | null;
  fx_rate?: number | null;
  market_value: number;
  weight: number;
  sector?: string | null;
  industry?: string | null;
  security_id?: string | null;
  sensitivities?: Sensitivities;
  defaulted?: string[];
};

export type Grouping = {
  net: number;
  gross: number;
  net_weight: number;
  gross_weight: number;
};

export type Exposures = {
  nav: number;
  cash: number;
  long: number;
  short: number;
  gross: number;
  net: number;
  gross_to_nav: number;
  net_to_nav: number;
  leverage: number;
  cash_weight: number;
  by_asset_class: Record<string, Grouping>;
  by_currency: Record<string, Grouping>;
  by_sector: Record<string, Grouping>;
  /** Present on reports computed after the industry field existed. */
  by_industry?: Record<string, Grouping>;
  fx: Record<string, number>;
};

export type Hhi = { hhi: number; effective_number: number };

export type Concentration = {
  positions: Hhi;
  by_asset_class: Hhi;
  by_sector: Hhi;
  by_industry?: Hhi;
  by_currency: Hhi;
  top: Record<
    string,
    { weight: number; share_of_gross: number; ids: string[] }
  >;
  largest: string | null;
};

export type Links = {
  run_id: string | null;
  dataset_id: string | null;
  dataset_version_id: string | null;
};

/** What every risk object says about its data (PRD §12.3). */
export type Labelled = { synthetic: boolean; label: string };

export type PortfolioSummary = Labelled & {
  id: string;
  name: string;
  base_currency: string;
  nav: number;
  positions: number;
  history: {
    periods: number;
    start: string | null;
    end: string | null;
    positions: number;
  } | null;
  source: string;
  links: Links;
  sha256: string;
  created_at: string;
  note: string;
};

export type Portfolio = Omit<PortfolioSummary, "positions"> & {
  positions: Position[];
  cash: number;
  exposures: Exposures;
  concentration: Concentration;
};

export type PortfolioList = { portfolios: PortfolioSummary[]; note: string };

export type Shocks = {
  equity_market?: number;
  interest_rates_bps?: number;
  credit_spreads_bps?: number;
  commodity?: number;
  fx?: Record<string, number>;
  volatility?: number;
  correlation?: number;
  market_liquidity?: number;
};

export type Constraints = {
  max_participation_rate?: number;
  liquidation_horizon_days?: number;
  spread_multiplier?: number;
  adv_multiplier?: number;
};

export type Dependency = { shock: string; depends_on: string; note: string };

export type ScenarioCreate = {
  name: string;
  kind: "hypothetical";
  shocks: Shocks;
  constraints: Constraints | null;
  dependencies: Dependency[];
  source: string;
  methodology: string;
  limitations: string[];
};

export type ScenarioTemplate = {
  id: string;
  scenario: Omit<ScenarioCreate, "kind"> & { kind: string };
};

export type Templates = {
  templates: ScenarioTemplate[];
  note: string;
  historical: string;
};

export type Scenario = ScenarioCreate & {
  id: string;
  sha256: string;
  created_at: string;
  units?: Record<string, string>;
  not_modelled?: { item: string; value?: unknown; reason: string }[];
};

export type ScenarioList = { scenarios: Scenario[] };

export type RiskRow = {
  confidence: number;
  var: number | null;
  es: number | null;
  var_amount: number | null;
  es_amount: number | null;
  tail_count?: number;
  var_interval?: [number, number] | null;
  es_interval?: [number, number] | null;
  valid?: boolean;
  z?: number;
};

export type Method =
  "historical" | "parametric" | "cornish_fisher" | "student_t" | "monte_carlo";

export type Unavailable = { status: string; reason?: string };

export type MethodResult = {
  status: string;
  reason?: string;
  risk?: RiskRow[];
  sample?: number;
  windows?: string;
  mean?: number;
  std?: number;
  return_skew?: number;
  loss_skew?: number;
  excess_kurtosis?: number;
  dof?: number;
  components?: Record<
    string,
    {
      id: string;
      weight: number;
      marginal_var: number;
      component_var: number;
      component_es: number;
      component_var_amount: number;
      component_es_amount: number;
      share_of_var: number;
    }[]
  >;
  standalone?: Record<
    string,
    { id: string; var: number; es: number; tail_count: number }[]
  >;
};

export type Quantiles = Record<string, number>;

/** A fitted GARCH(1,1) per position, with constant conditional correlation. */
export type GarchParameters = {
  positions: {
    position: string;
    mu: number;
    omega: number;
    alpha: number;
    beta: number;
    persistence: number;
    unconditional_variance: number;
    unconditional_volatility_annual: number;
    start_volatility_annual: number;
    half_life: number | null;
    at_stationarity_bound: boolean | null;
    /** α fitted at 0: no clustering, β not identified, constant variance. */
    constant_variance: boolean | null;
    loglik: number | null;
  }[];
  correlation: {
    kind: string;
    /** The constant correlation, or under DCC its long-run target. */
    matrix: number[][];
    /** DCC(1,1) only: Q_t = (1 - a - b) Q̄ + a z z' + b Q_(t-1). */
    a?: number;
    b?: number;
    persistence?: number;
    half_life?: number | null;
    start?: number[][];
    no_dynamics?: boolean | null;
  };
  stationarity_margin: number;
};

export type Regime = {
  label: string;
  mean: Record<string, number>;
  volatility_annual: Record<string, number>;
  stationary_probability: number;
  expected_duration: number | null;
  weight: number | null;
  start_probability: number;
};

/** A two-state Markov-switching Gaussian fitted by EM. */
export type RegimeParameters = {
  positions: string[];
  regimes: Regime[];
  transition_matrix: number[][];
  stationary: number[];
  loglik: number | null;
  iterations: number | null;
  converged: boolean;
  initialisation: string;
};

/** Merton jumps on a Gaussian diffusion, by the threshold estimator. */
export type JumpParameters = {
  positions: {
    position: string;
    diffusion_mean: number;
    diffusion_volatility_annual: number;
    intensity: number;
    intensity_per_year: number;
    jumps_detected: number | null;
    jump_mean: number | null;
    jump_std: number | null;
    implied_mean: number;
    implied_variance: number;
    sample_mean: number | null;
    sample_variance: number | null;
  }[];
  threshold: number | null;
  clean_periods: number | null;
};

/** A Gaussian or Student t copula with empirical marginals. */
export type CopulaParameters = {
  family: "gaussian" | "t";
  positions: string[];
  correlation: number[][];
  correlation_adjusted: boolean;
  pseudo_loglik: number | null;
  nu?: number;
  nu_bounds?: number[];
  nu_at_bound?: boolean;
  gaussian_pseudo_loglik?: number | null;
};

/** What a fitted Monte Carlo model estimated, and how (results.monte_carlo.fit). */
export type FittedModel = {
  model: string;
  label: string;
  observations: number;
  estimator: string;
  parameters:
    GarchParameters | RegimeParameters | JumpParameters | CopulaParameters;
  simulation: string;
  correlation_override: number | null;
  assumptions: string[];
  limitations: string[];
  references: string[];
};

export type MonteCarlo = {
  status: string;
  reason?: string;
  model?: string;
  simulations?: number;
  horizon?: number;
  seed?: number;
  /** Null: the sample correlation. A number: every pair overridden to it. */
  correlation?: number | null;
  risk?: RiskRow[];
  interval?: { method: string; level: number; resamples: number };
  loss_probability?: number;
  ruin_probability?: number;
  returns?: {
    mean: number;
    std: number;
    quantiles: Quantiles;
    histogram: { edges: number[]; counts: number[] };
  };
  losses?: { quantiles_amount: Quantiles };
  drawdown?: { mean: number; quantiles: Quantiles };
  /** Only for a fitted model (GARCH, regime switching, jumps, copulas). */
  fit?: FittedModel;
  /** A key is present only when that limit was set in the report's config. */
  limit_breaches?: {
    loss?: { limit: number; probability: number };
    drawdown?: { limit: number; probability: number };
  };
};

export type Performance = {
  periods: number;
  expected_return: number;
  total_return: number;
  cagr: number;
  volatility: number;
  downside_deviation: number;
  sharpe: number | null;
  sortino: number | null;
  calmar: number | null;
  max_drawdown: number;
  drawdown?: {
    max_drawdown: number;
    peak: number | null;
    trough: number | null;
    recovery_periods: number | null;
    duration_periods: number | null;
    recovered: boolean;
  };
};

export type ScenarioResult = {
  id: string;
  name: string;
  kind: string;
  nature: string;
  source: string;
  shocks: Shocks;
  units: Record<string, string>;
  constraints: Constraints | null;
  dependencies: Dependency[];
  pnl: number;
  loss: number;
  return_on_nav: number;
  nav_after: number;
  by_factor: Record<string, number>;
  affected_factors: string[];
  positions: {
    id: string;
    market_value: number;
    defaulted: string[];
    return: number;
    pnl: number;
    attribution: Record<string, number>;
  }[];
  fx_shocks_without_exposure: string[];
  stressed_var?: {
    volatility_multiplier: number | null;
    correlation: number | null;
    risk: {
      confidence: number;
      var: number;
      es: number;
      stressed_var: number;
      stressed_es: number;
      var_amount?: number;
      stressed_var_amount: number;
      stressed_es_amount: number;
    }[];
  } | null;
  not_modelled: { item: string; value?: unknown; reason: string }[];
  liquidity?: { item: string; value?: unknown; reason: string }[];
  notes: string[];
  /** Reports from engine m22 on: the Monte Carlo under the scenario's shocks. */
  monte_carlo?: ScenarioMonteCarlo;
};

export type ShockNotApplied = { shock: string; reason: string };

export type ScenarioMonteCarlo = {
  status: string;
  reason?: string;
  model?: string;
  applied?: Record<string, number>;
  not_applied?: ShockNotApplied[];
  instantaneous_loss?: number;
  risk?: {
    confidence: number;
    var: number;
    es: number;
    base_var: number | null;
    base_es: number | null;
    var_with_shock: number;
    es_with_shock: number;
    var_amount_with_shock: number;
  }[];
  method?: string;
};

export type CounterpartyUnderScenario = {
  status: string;
  reason?: string;
  scenario?: string;
  applied?: Record<string, number>;
  how?: Record<string, string>;
  not_applied?: ShockNotApplied[];
  counterparties?: {
    id: string;
    credit_spread_bps: number;
    epe: number;
    peak_pfe: number;
    cva: number;
    epe_change: number;
    cva_change: number;
  }[];
  totals?: Record<string, number>;
  change?: Record<string, number>;
  note?: string;
};

export type FactorEstimate = {
  factor: string;
  coefficient: number;
  standard_error: number;
  t_stat: number;
  p_value: number;
  lower: number;
  upper: number;
};

export type FactorSection = {
  status: string;
  reason?: string;
  label?: string;
  factors?: { name: string; source: string; description: string }[];
  estimated_exposures?: {
    alpha: FactorEstimate;
    exposures: FactorEstimate[];
    r_squared: number;
    adjusted_r_squared: number;
    observations: number;
    hac_lags: number;
    condition_number: number;
  };
  ex_ante_risk?: {
    annualized_volatility: number;
    systematic_share: number;
    residual_share: number;
    systematic_volatility: number;
    residual_volatility: number;
    contributions: {
      factor: string;
      exposure: number;
      share_of_variance: number;
      annualized_volatility_contribution: number;
    }[];
    residual: {
      share_of_variance: number;
      annualized_volatility_contribution: number;
    };
    concentration: {
      hhi: number;
      effective_number: number;
      largest: string;
      largest_share: number;
    };
  };
  realized_attribution?: {
    total: number;
    alpha: number;
    factors: Record<string, number>;
    residual: number;
    risk_free: number;
    portfolio_return: number;
    note: string;
  };
  rolling_exposures?: {
    status: string;
    window?: number;
    step?: number;
    windows?: {
      start: number;
      end: number;
      alpha: number;
      exposures: Record<string, number>;
      r_squared: number;
      start_date?: string;
      end_date?: string;
    }[];
    note?: string;
  };
  methodology?: unknown;
  assumptions?: string[];
  limitations?: string[];
};

export type LiquidityPosition = {
  id: string;
  market_value: number;
  quantity: number | null;
  adv: number | null;
  spread: number | null;
  spread_cost: number | null;
  days_to_liquidate: number | null;
  impact_cost: number | null;
  commission_cost?: number;
  expected_cost: number | null;
  cost_model: string;
  liquidatable: boolean;
  reason?: string;
  not_assessed: string[];
  /** "synthetic_fixture", "owner" or "market_simulation". */
  input_source?: string | null;
  book?: {
    valuation?: string;
    cost_fraction: number | null;
    complete: boolean;
  } | null;
};

/** What a liquidity section read from a stored market simulation. */
export type SimulatedBookRecord = {
  simulation_id: string;
  label?: string;
  seed: number;
  result_sha256?: string;
  market_model_version?: number;
  positions: string[];
  snapshot: {
    index: number;
    time_ms: number;
    phase: string;
    selected: string;
  };
  price_scale?: number;
  spread: number;
  spread_std?: number;
  spread_snapshots: number;
  mid?: number;
  simulated: boolean;
};

export type LvarRow = {
  confidence: number;
  var_amount: number;
  spread_cost_amount: number;
  lvar_amount: number;
  lvar: number;
  liquidity_share: number;
};

export type Liquidation = {
  status: string;
  reason?: string;
  days?: number;
  risk?: { confidence: number; var_amount: number; es_amount: number }[];
  adjusted_loss?: {
    confidence: number;
    liquidation_var_amount: number;
    cost_amount: number;
    loss_amount: number;
    loss: number;
  }[];
};

export type LiquidityTotals = {
  spread_cost: number;
  impact_cost: number;
  commission_cost?: number;
  expected_cost: number;
  adjusted_cost: number;
  max_days_to_liquidate: number | null;
  expected_cost_fraction: number;
};

export type LiquiditySection = {
  status: string;
  reason?: string;
  label?: string;
  inputs?: {
    source: string;
    label: string;
    simulation?: SimulatedBookRecord | null;
  };
  parameters?: Record<string, unknown>;
  positions?: LiquidityPosition[];
  totals?: LiquidityTotals;
  coverage?: {
    complete: boolean;
    assessed_share_of_gross: number;
    not_assessed: { id: string; reason: string }[];
  };
  lvar?: Record<string, LvarRow[]>;
  liquidation?: Liquidation;
  stressed?: {
    positions: LiquidityPosition[];
    totals: LiquidityTotals;
    parameters: Record<string, unknown>;
    lvar: Record<string, LvarRow[]>;
    liquidation: Liquidation;
    beyond_horizon?: {
      id: string;
      days_to_liquidate: number | null;
      remaining_quantity: number | null;
      remaining_value: number | null;
      required_participation: number | null;
      feasible: boolean;
    }[];
  } | null;
  assumptions?: string[];
  limitations?: string[];
};

export type ExposurePoint = {
  time: number;
  ee: number;
  effective_ee: number;
  pfe: number;
  /** Expected negative exposure, present when a funding spread was given. */
  ene?: number;
};

/** The simplified FVA of one counterparty: FVA = FBA − FCA (negative is a cost). */
export type FundingAdjustment = {
  fca: number;
  fba: number;
  fva: number;
  spread: number;
};

export type CounterpartyRow = {
  id: string;
  name: string;
  credit_spread_bps: number;
  recovery: number;
  netting_sets: string[];
  current_exposure: number;
  epe: number;
  effective_epe: number;
  peak_pfe: number;
  peak_pfe_time: number;
  peak_ee: number;
  profile: ExposurePoint[];
  cva: { cva: number; hazard_rate: number };
  wrong_way: { cva: number; cva_ratio: number | null; tail: number };
  fva?: FundingAdjustment;
};

export type Share = {
  shares: Record<string, number>;
  hhi: number;
  effective_number: number;
  largest: string | null;
  largest_share: number | null;
};

export type CounterpartySection = {
  status: string;
  reason?: string;
  label?: string;
  model?: string;
  parameters?: { simulations: number; pfe_quantile: number } & Record<
    string,
    unknown
  >;
  netting_sets?: {
    id: string;
    counterparty: string;
    netting: boolean;
    collateral: Record<string, unknown> | null;
    current: {
      value: number;
      exposure: number;
      collateral: number;
      netting_benefit: number;
    };
    epe: number;
    peak_pfe: number;
  }[];
  counterparties?: CounterpartyRow[];
  totals?: {
    current_exposure: number;
    epe: number;
    cva: number;
    cva_wrong_way: number;
    fca?: number;
    fba?: number;
    fva?: number;
  };
  concentration?: { by_epe: Share; by_current_exposure: Share };
  wrong_way_note?: string;
  /** Present when the report has a scenario (engine m22 on). */
  scenario?: CounterpartyUnderScenario;
  fva?: {
    status: string;
    reason?: string;
    model?: string;
    spread_bps?: number;
    formula?: string;
    sign?: string;
  };
  assumptions?: string[];
  limitations?: string[];
};

export type Results = {
  nature: string;
  disclaimer: string;
  synthetic: boolean;
  label: string;
  conventions: Record<string, string>;
  portfolio: {
    nav: number;
    base_currency: string;
    exposures: Exposures;
    concentration: Concentration;
    positions: Position[];
    history_periods: number | null;
  };
  performance: {
    status: string;
    reason?: string;
    portfolio?: Performance;
    positions?: (Partial<Performance> & { id: string; direction: string })[];
    note?: string;
  };
  var: {
    horizon: number;
    methods: Partial<Record<Exclude<Method, "monte_carlo">, MethodResult>>;
  };
  monte_carlo: MonteCarlo;
  scenario: ScenarioResult | Unavailable | null;
  factors: FactorSection;
  liquidity: LiquiditySection;
  counterparty: CounterpartySection;
  warnings: string[];
};

export type ReportConfig = {
  confidence: number[];
  horizon_days: number;
  methods: Method[];
  dof?: number;
  monte_carlo?: Record<string, unknown>;
  limits?: { loss: number | null; drawdown: number | null };
  seed?: number;
  factors?: Record<string, unknown>;
  liquidity?: Record<string, unknown>;
  counterparty?: Record<string, unknown>;
};

/** The research run a report is linked to (its lineage). */
export type RunLink = {
  id: string;
  number: number;
  experiment_id: string;
  experiment_title: string | null;
  status: string;
};

/** The M1 artifact a stored report is registered as. */
export type ArtifactRef = {
  id: string;
  kind: string;
  sha256: string;
  size: number;
  media_type: string;
  storage_ref: string | null;
};

/** A completed research run a report can be linked to (`GET /risk/runs`). */
export type LinkableRun = {
  id: string;
  number: number;
  kind: string;
  experiment_id: string;
  experiment_number: number;
  experiment_title: string;
  finished_at: string | null;
  created_at: string;
};

export type RunList = { runs: LinkableRun[]; note?: string };

/** The fields of a stored market simulation the report composer shows. */
export type SimulationOption = {
  id: string;
  created_at: string;
  seed: number;
  simulated: boolean;
  label: string;
  headline: {
    trades: number;
    events?: number;
    volume?: number;
    agents?: number;
  };
};

export type ReportSummary = Labelled & {
  id: string;
  portfolio_id: string;
  scenario_id: string | null;
  /** Absent on reports stored before runs could be linked. */
  run?: RunLink | null;
  config_sha256: string;
  seed: number;
  created_at: string;
  nature: string;
  disclaimer: string;
  headline: Record<string, number | null>;
};

export type RiskReport = Omit<ReportSummary, "headline"> & {
  config: ReportConfig;
  results: Results;
  methodology: Record<string, unknown>;
  provenance: Record<string, unknown>;
  /** Null for a report stored before reports were registered as artifacts. */
  artifact?: ArtifactRef | null;
};

export type ReportList = { reports: ReportSummary[] };

export type Comparison = {
  reports: ReportSummary[];
  same: { portfolio: boolean; scenario: boolean; config: boolean };
  rows: { key: string; values: (number | null)[] }[];
  nature: string;
  disclaimer: string;
};

export type ReportCreate = {
  portfolio_id: string;
  scenario_id?: string;
  /** A completed research run of the owner; metadata, not part of `config`. */
  run_id?: string;
  config: ReportConfig;
};
