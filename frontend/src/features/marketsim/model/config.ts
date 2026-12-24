// Configuring a simulation within the limits /defaults publishes. The checks
// mirror the server's up-front refusals (backend/quanta/domain/marketsim/
// config.py, `check_limits`), so the code a run would be refused with is shown
// before it is sent. The server still decides.
import type {
  AgentConfig,
  ExchangeProfile,
  Limits,
  Refusal,
  SimConfig,
  UserAction,
  UserConfig,
} from "./types";

export function sessionEnd(config: SimConfig): number {
  const { pre_open_s, continuous_s, closing_auction_s } = config.session;
  return pre_open_s + continuous_s + closing_auction_s;
}

const num = (value: unknown, fallback: number) =>
  typeof value === "number" && Number.isFinite(value) ? value : fallback;

/** The server's rough count of the exchange events the agents will cause. */
export function expectedEvents(config: SimConfig): number {
  const endMs = sessionEnd(config) * 1000;
  let total = 0;
  for (const agent of config.agents) {
    const interval = Math.max(1, num(agent.interval_ms, 1000));
    switch (agent.kind) {
      case "symmetric_maker":
      case "avellaneda_stoikov":
      case "retail":
        total += Math.floor((2 * endMs) / interval);
        break;
      case "twap":
      case "implementation_shortfall":
        total += 2 * num(agent.slices, 20) + 2;
        break;
      case "vwap":
        total +=
          2 * (Array.isArray(agent.profile) ? agent.profile.length : 8) + 2;
        break;
      case "pov":
        total += Math.floor(
          (2 * (num(agent.end_s, 0) - num(agent.start_s, 0)) * 1000) / interval,
        );
        break;
      default:
        total += Math.floor(endMs / interval);
    }
  }
  // Each user instruction, and its cancel when a call or the close comes.
  total += 2 * (config.user?.orders.length ?? 0);
  return total;
}

/** Every limit the configuration is over, in the order the server checks them. */
export function checkLimits(
  config: SimConfig,
  limits: Limits,
  codes: Record<string, number>,
): Refusal[] {
  const out: Refusal[] = [];
  const refuse = (reason: string, message: string) =>
    out.push({ code: codes[reason] ?? 0, reason, message });
  if (config.agents.length > limits.agents)
    refuse("AGENT_LIMIT", `A simulation has at most ${limits.agents} agents.`);
  const end = sessionEnd(config);
  if (end > limits.session_s)
    refuse(
      "SESSION_LIMIT",
      `A session lasts at most ${limits.session_s} seconds.`,
    );
  const interval = Math.max(1, config.output.snapshot_interval_ms);
  const snapshots = Math.floor((end * 1000) / interval) + 1;
  if (snapshots > limits.snapshots)
    refuse(
      "SNAPSHOT_LIMIT",
      `At most ${limits.snapshots} L2 snapshots (this needs ${snapshots}): lengthen snapshot_interval_ms.`,
    );
  if (config.max_events > limits.events)
    refuse("EVENT_LIMIT", `max_events is at most ${limits.events}.`);
  const expected = expectedEvents(config);
  if (expected > config.max_events)
    refuse(
      "EVENT_LIMIT",
      `These agents would need about ${expected} events, more than max_events (${config.max_events}): use fewer or slower agents, or a shorter session.`,
    );
  return out;
}

// The order types each kind can use (backend config: `_Quoting`, `_Routing`).
const QUOTING = {
  order_type: "limit",
  display: null,
  peg_offset_ticks: 0,
  amend: false,
};
const ROUTING = {
  passive_type: "limit",
  aggressive_type: "market",
  limit_ticks: 0,
  display: null,
};

/** The parameters of each agent kind when /defaults has no agent of that kind. */
const TEMPLATES: Record<string, Omit<AgentConfig, "name">> = {
  symmetric_maker: {
    kind: "symmetric_maker",
    half_spread_ticks: 2,
    size: 100,
    interval_ms: 500,
    max_inventory: 5_000,
    execution: "passive",
    ...QUOTING,
  },
  avellaneda_stoikov: {
    kind: "avellaneda_stoikov",
    gamma: 2e-6,
    sigma: 2,
    k: 0.4,
    size: 100,
    interval_ms: 500,
    max_inventory: 5_000,
    execution: "passive",
    ...QUOTING,
  },
  twap: {
    kind: "twap",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    slices: 20,
    ...ROUTING,
    amend: false,
  },
  vwap: {
    kind: "vwap",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    profile: [1.4, 1.1, 0.9, 0.8, 0.8, 0.9, 1.1, 1.5],
    ...ROUTING,
    amend: false,
  },
  pov: {
    kind: "pov",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    rate: 0.1,
    interval_ms: 5_000,
    ...ROUTING,
    amend: false,
  },
  implementation_shortfall: {
    kind: "implementation_shortfall",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    slices: 20,
    sigma: 2,
    eta: 0.05,
    gamma: 0,
    risk_aversion: 1e-6,
    ...ROUTING,
    amend: false,
  },
  momentum: {
    kind: "momentum",
    lookback_ms: 30_000,
    threshold_bps: 5,
    size: 100,
    max_inventory: 2_000,
    interval_ms: 2_000,
    ...ROUTING,
    stop_ticks: 1,
  },
  mean_reversion: {
    kind: "mean_reversion",
    lookback_ms: 30_000,
    threshold_bps: 5,
    size: 100,
    max_inventory: 2_000,
    interval_ms: 3_000,
    ...ROUTING,
    stop_ticks: 1,
  },
  // An external signal: target positions by time. Use "From a staging model" to fill
  // the schedule from a registered model version instead of typing it.
  signal: {
    kind: "signal",
    points: [
      { at_ms: 120_000, target: 1_000 },
      { at_ms: 900_000, target: 0 },
    ],
    size: 500,
    max_inventory: 1_000,
    interval_ms: 1_000,
    ...ROUTING,
  },
  retail: {
    kind: "retail",
    arrival: "poisson",
    interval_ms: 500,
    market_share: 0.3,
    buy_share: 0.5,
    max_lots: 5,
    max_offset_ticks: 10,
    order_ttl_ms: 60_000,
    ...ROUTING,
  },
};

/** A new scripted user: one resting buy a minute into continuous trading, 2% below
 * the reference, inside the default 10% band. */
export function userTemplate(config: SimConfig): UserConfig {
  return {
    name: "You",
    capital: 1_000_000,
    orders: [userActionTemplate("submit", config, [])],
  };
}

/** A new instruction: a submit with a fresh reference, or an amend or cancel of the
 * last order submitted. */
export function userActionTemplate(
  action: UserAction["action"],
  config: SimConfig,
  orders: UserAction[],
): UserAction {
  const { tick_size, lot_size, reference_price } = config.market;
  const at_ms = (config.session.pre_open_s + 60) * 1000;
  const submits = orders.filter((o) => o.action === "submit");
  const last = submits.at(-1);
  const price =
    Math.max(1, Math.floor((reference_price * 0.98) / tick_size)) * tick_size;
  if (action !== "submit" && last) {
    const later = Math.max(...orders.map((o) => o.at_ms)) + 30_000;
    return action === "amend"
      ? {
          action,
          ref: last.ref,
          at_ms: later,
          price: last.price || price,
          quantity: last.quantity,
        }
      : { action, ref: last.ref, at_ms: later };
  }
  let n = submits.length + 1;
  while (submits.some((o) => o.ref === `order-${n}`)) n += 1;
  return {
    action: "submit",
    ref: `order-${n}`,
    at_ms,
    side: "buy",
    type: "limit",
    quantity: 100 * lot_size,
    price,
    stop_price: 0,
    display: 0,
    peg_offset_ticks: 0,
  };
}

/** A new agent of a kind, from the defaults' agent of that kind where there is one. */
export function agentTemplate(
  kind: string,
  defaults: SimConfig | null,
  taken: string[],
  label: string,
): AgentConfig {
  const base =
    defaults?.agents.find((agent) => agent.kind === kind) ??
    ({ ...TEMPLATES[kind] } as AgentConfig);
  let name = label;
  for (let n = 2; taken.includes(name); n += 1) name = `${label} ${n}`;
  return { ...structuredClone(base), kind, name };
}

/**
 * The configuration with a profile's venue fields and its name as a label
 * (backend `apply_profile`). The instrument's reference price and price scale
 * stay; the reference price moves down to the profile's tick grid.
 */
export function applyProfile(
  config: SimConfig,
  profile: ExchangeProfile,
): SimConfig {
  const market = { ...config.market, ...profile.market, profile: profile.name };
  const tick = Number(market.tick_size) || 1;
  market.reference_price = Math.max(
    tick,
    Math.floor(config.market.reference_price / tick) * tick,
  );
  return { ...config, market: market as SimConfig["market"] };
}

/** Plain words for a self-trade prevention mode. */
export const SELF_TRADE_LABELS: Record<string, string> = {
  none: "Off: a participant can trade with itself",
  cancel_newest: "Cancel the newest (the incoming order)",
  cancel_oldest: "Cancel the oldest (the resting order)",
  cancel_both: "Cancel both",
};
