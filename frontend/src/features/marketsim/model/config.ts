// Configuring a simulation within the limits /defaults publishes. The checks
// mirror the server's up-front refusals (backend/quanta/domain/marketsim/
// config.py, `check_limits`), so the code a run would be refused with is shown
// before it is sent. The server still decides.
import type { AgentConfig, Limits, Refusal, SimConfig } from "./types";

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

/** The parameters of each agent kind when /defaults has no agent of that kind. */
const TEMPLATES: Record<string, Omit<AgentConfig, "name">> = {
  symmetric_maker: {
    kind: "symmetric_maker",
    half_spread_ticks: 2,
    size: 100,
    interval_ms: 500,
    max_inventory: 5_000,
    execution: "passive",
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
  },
  twap: {
    kind: "twap",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    slices: 20,
  },
  vwap: {
    kind: "vwap",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    profile: [1.4, 1.1, 0.9, 0.8, 0.8, 0.9, 1.1, 1.5],
  },
  pov: {
    kind: "pov",
    side: "buy",
    quantity: 10_000,
    start_s: 120,
    end_s: 1_500,
    rate: 0.1,
    interval_ms: 5_000,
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
  },
  momentum: {
    kind: "momentum",
    lookback_ms: 30_000,
    threshold_bps: 5,
    size: 100,
    max_inventory: 2_000,
    interval_ms: 2_000,
  },
  mean_reversion: {
    kind: "mean_reversion",
    lookback_ms: 30_000,
    threshold_bps: 5,
    size: 100,
    max_inventory: 2_000,
    interval_ms: 3_000,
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
  },
};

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
