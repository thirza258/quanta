// The market simulator's API shapes (/api/v1/simulator/markets;
// docs/MARKET_SIMULATOR.md, "HTTP API"). Prices are integer price units
// (`market.price_scale` per currency unit) and times are milliseconds from the
// start of the simulated session.

export type Level = [price: number, quantity: number];

export type Snapshot = {
  time_ms: number;
  phase: string;
  bids: Level[];
  asks: Level[];
  /** The last trade's price; 0 before the first trade. */
  last: number;
  mid: number | null;
  indicative_price: number | null;
  indicative_volume: number | null;
  /** The book's event count at this snapshot (market model 2): its L3 is rebuilt from it. */
  book_events?: number;
};

export type Trade = {
  time_ms: number;
  price: number;
  quantity: number;
  /** Agent indices (0-based), as in `accounts[].agent`. */
  buyer: number;
  seller: number;
  /** 1 buy, 2 sell; 0 for an auction print. */
  aggressor: number;
  venue: string;
  buy_order: number;
  sell_order: number;
  mid_before: number | null;
  mid_after: number | null;
  /** Fees in price units (market model 2); a rebate is negative. */
  buyer_fee?: number;
  seller_fee?: number;
};

export type Page<Row> = {
  simulated: boolean;
  label: string;
  total: number;
  offset: number;
  limit: number;
  rows: Row[];
};

export type Phase = { time_ms: number; phase: string; cause: string };

export type Auction = {
  kind: string;
  time_ms: number;
  price: number | null;
  volume: number;
  imbalance: number;
  orders: number;
  reference: number;
  rule: string;
};

export type Account = {
  agent: number;
  name: string;
  kind: string;
  participant: number;
  capital: number;
  cash: number;
  position: number;
  bought: number;
  sold: number;
  mark: number;
  /** Net of fees since market model 2. */
  pnl: number;
  equity: number;
  pnl_currency: number;
  fees?: number;
  pnl_before_fees?: number;
};

export type OrderSummary = {
  agent: number;
  orders: number;
  submitted: number;
  filled: number;
  open: number;
  amends?: number;
  outcomes: Record<string, number>;
};

export type Stopped = {
  code: number;
  reason: string;
  time_ms: number;
  detail: string;
} | null;

export type Headline = {
  events: number;
  trades: number;
  volume: number;
  vwap: number | null;
  auctions: number;
  agents: number;
};

export type SimulationSummary = {
  id: string;
  created_at: string;
  simulated: boolean;
  label: string;
  seed: number;
  market_model_version: number;
  book_rules_version: number;
  engine_abi: number;
  config_sha256: string;
  result_sha256: string;
  stored_sha256: string;
  size: number;
  stopped: Stopped;
  headline: Headline;
};

export type AgentConfig = {
  kind: string;
  name: string;
  [field: string]: unknown;
};

export type Fees = { maker_bps: number; taker_bps: number; per_order: number };

export type OrderTypeName =
  | "market"
  | "limit"
  | "ioc"
  | "fok"
  | "post_only"
  | "stop"
  | "stop_limit"
  | "iceberg"
  | "hidden"
  | "peg_primary"
  | "peg_midpoint";

export type UserSubmit = {
  action: "submit";
  ref: string;
  at_ms: number;
  side: "buy" | "sell";
  type: OrderTypeName;
  quantity: number;
  /** The limit; a pegged order's cap (0 for none); 0 for market and stop orders. */
  price: number;
  stop_price: number;
  display: number;
  peg_offset_ticks: number;
};
export type UserAmend = {
  action: "amend";
  ref: string;
  at_ms: number;
  price: number;
  quantity: number;
};
export type UserCancel = { action: "cancel"; ref: string; at_ms: number };
export type UserAction = UserSubmit | UserAmend | UserCancel;

export type UserConfig = {
  name: string;
  capital: number;
  orders: UserAction[];
};

export type SimConfig = {
  seed: number;
  market: {
    tick_size: number;
    lot_size: number;
    reference_price: number;
    price_scale: number;
    fees?: Fees;
    profile?: string | null;
    self_trade_prevention?: SelfTradeMode;
    [field: string]: unknown;
  };
  session: {
    pre_open_s: number;
    continuous_s: number;
    closing_auction_s: number;
    auctions: { at_s: number; call_s: number }[];
    halts: { at_s: number; duration_s: number }[];
  };
  output: { snapshot_interval_ms: number; snapshot_depth: number };
  agents: AgentConfig[];
  /** The scripted user (market model 2). */
  user?: UserConfig | null;
  max_events: number;
};

/** One of the scripted user's orders, at the end of the run. */
export type UserOrder = {
  ref: string;
  submitted_ms: number;
  side: "buy" | "sell";
  type: string;
  quantity: number;
  price: number;
  stop_price: number;
  display: number;
  peg_offset_ticks: number;
  status: string;
  reason: number;
  filled: number;
  average_price: number | null;
  fees: number;
  open: number;
  amends: number;
  order_id: number | null;
  order_ids: number[];
};

/** An entry in the user's order-event tape: accepted, rejected, fill, amended… */
export type UserEvent = {
  time_ms: number;
  ref: string;
  event: string;
  price: number;
  quantity: number;
  open: number;
  reason: number;
};

export type UserResult = {
  name: string;
  agent: number;
  participant: number;
  orders: UserOrder[];
  events: { columns: string[]; rows: unknown[][] };
};

/** One resting order in the L3 view; others' hidden quantity is null. */
export type L3Order = {
  side: "buy" | "sell";
  level: number;
  price: number;
  position: number;
  order_id: number;
  agent: number;
  name: string;
  type: string;
  visible: number;
  quantity: number | null;
  hidden: boolean;
  mine: boolean;
  ref: string | null;
  beyond: boolean;
};

export type L3View = {
  simulated: boolean;
  label: string;
  available: boolean;
  note?: string;
  index?: number;
  time_ms?: number;
  phase?: string;
  book_events?: number;
  levels?: number;
  orders: L3Order[];
  waiting: {
    order_id: number;
    ref: string | null;
    side: "buy" | "sell";
    type: string;
    price: number;
    stop_price: number;
    quantity: number;
  }[];
};

export type Simulation = SimulationSummary & {
  config: SimConfig;
  events: number;
  book_events: number;
  phases: Phase[];
  auctions: Auction[];
  arrivals: Record<string, { mid: number | null; time_ms: number }>;
  accounts: Account[];
  orders: OrderSummary[];
  user?: UserResult | null;
  /** Whether the stored result keeps the book's log, for the L3 view. */
  l3_available?: boolean;
};

export type Limits = {
  agents: number;
  events: number;
  session_s: number;
  snapshots: number;
  fills_per_event: number;
  simulations_per_owner: number;
  /** Since M13 a guest keeps fewer. */
  simulations_per_guest?: number;
  fees?: Record<keyof Fees, [number, number]>;
  user_orders?: number;
  l3_levels?: number;
};

/** What happens when an order would trade with its own participant's order. */
export type SelfTradeMode =
  "none" | "cancel_newest" | "cancel_oldest" | "cancel_both";

/** A named, illustrative set of venue rules (backend `EXCHANGE_PROFILES`). */
export type ExchangeProfile = {
  name: string;
  title: string;
  description: string;
  illustrative: boolean;
  market: Record<string, unknown>;
};

export type Defaults = {
  simulated: boolean;
  label: string;
  market_model_version: number;
  config: SimConfig;
  agent_kinds: string[];
  order_types?: OrderTypeName[];
  self_trade_modes?: SelfTradeMode[];
  profiles?: ExchangeProfile[];
  limits: Limits;
  codes: Record<string, number>;
  run: string;
};

export type Execution = {
  agent: number;
  name: string;
  kind: string;
  side: string;
  quantity: number;
  filled: number;
  fill_rate: number;
  arrival_time_ms: number | null;
  arrival_mid: number | null;
  average_price: number | null;
  slippage_bps: number | null;
  spread_cost_bps: number | null;
  participation: number | null;
  permanent_impact_bps: number | null;
  temporary_impact_bps: number | null;
  immediate_impact_bps: number | null;
  post_trade_mid: number | null;
  last_fill_ms: number | null;
  fills: number;
  square_root_reference_bps: number | null;
  fees?: number;
  fee_bps?: number;
  total_cost_bps?: number;
  /** Since analytics version 2: the agent's mark-outs and spread decomposition. */
  adverse_selection?: AdverseSelection | null;
  /** Since analytics version 3: the whole quantity swept through the arrival book. */
  arrival_book?: ArrivalBook | null;
  book_walk_cost_bps?: number | null;
  saved_vs_sweep_bps?: number | null;
};

/** A mark-out horizon: book events after the fill's own event, or milliseconds. */
export type Horizon = { unit: "events" | "ms"; horizon: number; label: string };

/** The Huang–Stoll decomposition of some fills, quantity-weighted, in bp of the
 * mid before each fill, signed by the trade's aggressor (d = +1 buyer-initiated). */
export type SpreadSide = {
  quantity: number;
  effective_bps: number | null;
  realized_bps: number | null;
  impact_bps: number | null;
  adverse_share: number | null;
};

export type MarkoutHorizon = Horizon & {
  fills: number;
  quantity: number;
  dropped: number;
  /** s q (mid at the horizon − price), price units; positive is a gain. */
  markout: number | null;
  markout_bps: number | null;
  provided: SpreadSide;
  took: SpreadSide;
};

export type AdverseSelection = {
  available: boolean;
  source: "book_log" | "snapshots";
  fills: number;
  quantity: number;
  provided_quantity: number;
  took_quantity: number;
  no_mid_fills: number;
  auction_fills: number;
  auction_quantity: number;
  horizons: MarkoutHorizon[];
};

export type Regression = {
  n: number;
  slope: number | null;
  intercept: number | null;
  r2: number | null;
  slope_se: number | null;
};

export type ImbalanceRow = {
  low: number;
  high: number;
  count: number;
  mean_change_ticks: number | null;
  up: number;
  down: number;
  unchanged: number;
  hit_rate: number | null;
};

export type ImbalanceHorizon = {
  horizon: number;
  unit: "events" | "snapshots";
  samples: number;
  rows: ImbalanceRow[];
};

/** Order-flow imbalance, the imbalance table and the market-wide spread
 * decomposition (docs/MARKET_SIMULATOR.md). */
export type Microstructure = {
  simulated: boolean;
  available: boolean;
  source: "book_log" | "snapshots";
  unit: "events" | "snapshots";
  note: string;
  tick_size: number;
  bar_ms: number;
  horizons: Horizon[];
  ofi: {
    columns: string[];
    rows: (number | null)[][];
    excluded_bars: number;
    regression: Regression;
    normalized_regression: Regression;
    stylized_slope: number;
  };
  imbalance: {
    edges: number[];
    unit: "events" | "snapshots";
    horizons: ImbalanceHorizon[];
  };
  spreads: (Horizon & SpreadSide & { trades: number })[];
  excluded: {
    auction_fills: number;
    no_mid_fills: number;
    outside_continuous_fills: number;
  };
};

export type Analytics = {
  id: string;
  simulated: boolean;
  label: string;
  market: {
    trades: number;
    volume: number;
    fees?: number;
    volume_by_venue: Record<string, number>;
    vwap: number | null;
    high: number | null;
    low: number | null;
    continuous_trades: number;
    average_quoted_spread: number | null;
    average_quoted_spread_bps: number | null;
    session_volatility: number | null;
    /** Since analytics version 3. */
    liquidity_cost?: LiquidityCost;
    auctions: Auction[];
    interruptions: {
      time_ms: number;
      kind?: string;
      [field: string]: unknown;
    }[];
  };
  participants: (Account & {
    max_abs_inventory: number;
    orders: number;
    submitted: number;
    fill_rate: number | null;
    outcomes: Record<string, number>;
    adverse_selection?: AdverseSelection | null;
  })[];
  execution: Execution[];
  /** 2 adds the microstructure section; a report without it is shown as unavailable. */
  analytics_version?: number;
  microstructure?: Microstructure;
  square_root_reference: {
    formula: string;
    assumptions: Record<string, unknown>;
    curve: { participation: number; cost_bps: number }[];
  };
  definitions: Record<string, string>;
};

export type Replayed = {
  id: string;
  simulated: boolean;
  identical: boolean;
  result_sha256: string;
  replayed_sha256: string;
  book_log_sha256: string;
  market_model_version: number;
};

/** The body of a 422 refusal before a run. */
export type Refusal = { code: number; reason: string; message: string };

/** A book walk: the cost of taking a quantity at once from displayed depth. */
export type ArrivalBook = {
  snapshot_ms: number;
  depth: number;
  levels: number;
  walked: number;
  covered: boolean;
  cost_bps: number | null;
  size_to_depth: number | null;
};

/** The session's walk cost by size, over continuous snapshots (analytics 3). */
export type LiquidityCost = {
  mean_depth: number | null;
  mean_depth_by_side?: { buy: number; sell: number };
  snapshots?: number;
  points: {
    fraction: number;
    quantity: number;
    buy_cost_bps: number | null;
    buy_coverage: number;
    sell_cost_bps: number | null;
    sell_coverage: number;
  }[];
};
