import { Button, StatusBadge } from "@/design-system";
import { NumInput, RefusalBox } from "@/features/marketsim/components/bits";
import {
  SELF_TRADE_LABELS,
  agentTemplate,
  applyProfile,
  checkLimits,
  expectedEvents,
  sessionEnd,
  userActionTemplate,
  userTemplate,
} from "@/features/marketsim/model/config";
import { FromModel } from "@/features/marketsim/components/FromModel";
import { KIND_LABELS } from "@/features/marketsim/model/format";
import { orderTypeLabel } from "@/features/marketsim/model/orders";
import type {
  AgentConfig,
  Defaults,
  Fees,
  SimConfig,
  UserAction,
  UserConfig,
} from "@/features/marketsim/model/types";
import { useState, type ReactNode } from "react";

const RESTING = [
  "limit",
  "post_only",
  "iceberg",
  "hidden",
  "peg_primary",
  "peg_midpoint",
];
const ENUMS: Record<string, string[]> = {
  arrival: ["fixed", "poisson"],
  information: ["trades", "l1", "l2"],
  execution: ["aggressive", "passive"],
  side: ["buy", "sell"],
  matching: ["price_time", "pro_rata"],
  // Makers peg to the same side only; a midpoint pair would trade with itself.
  order_type: RESTING.slice(0, 5),
  passive_type: RESTING,
  aggressive_type: ["market", "ioc", "fok"],
};
/** Makers quote passively only (backend config: execution is Literal["passive"]). */
const PASSIVE_ONLY = new Set(["symmetric_maker", "avellaneda_stoikov"]);
/** Signal traders may also enter with a stop or a stop-limit. */
const STOP_ENTRY = new Set(["momentum", "mean_reversion"]);
const ORDER_TYPES = [
  "market",
  "limit",
  "ioc",
  "fok",
  "post_only",
  "stop",
  "stop_limit",
  "iceberg",
  "hidden",
  "peg_primary",
  "peg_midpoint",
];
const NULLABLE = new Set([
  "seed",
  "max_loss",
  "static_band_bps",
  "volatility_band_bps",
  "circuit_breaker_bps",
  "display",
]);
const UNITS: Record<string, string> = {
  capital: "currency",
  max_loss: "fraction of capital",
  interval_ms: "ms",
  data_delay_ms: "ms",
  reaction_delay_ms: "ms",
  lookback_ms: "ms",
  order_ttl_ms: "ms",
  limit_ticks: "ticks",
  stop_ticks: "ticks",
  peg_offset_ticks: "ticks",
  start_s: "s",
  end_s: "s",
  threshold_bps: "bp",
  half_spread_ticks: "ticks",
  max_offset_ticks: "ticks",
  reference_price: "price units",
  price_scale: "units per currency",
  static_band_bps: "bp",
  volatility_band_bps: "bp",
  circuit_breaker_bps: "bp",
  volatility_auction_s: "s",
  halt_s: "s",
  reopen_auction_s: "s",
};

/** "volatility_auction_s" is "Volatility auction"; the unit is shown apart. */
const human = (key: string) => {
  const name = key.replace(/_(bps|ms|s)$/, "");
  return name.charAt(0).toUpperCase() + name.slice(1).replace(/_/g, " ");
};

function FieldInput({
  name,
  value,
  kind,
  onChange,
}: {
  name: string;
  value: unknown;
  kind?: string;
  onChange: (value: unknown) => void;
}) {
  const label = (
    <>
      {human(name)}
      {UNITS[name] ? <span className="rl-unit"> ({UNITS[name]})</span> : null}
    </>
  );
  if (typeof value === "boolean")
    return (
      <label>
        {label}
        <input
          type="checkbox"
          checked={value}
          onChange={(e) => onChange(e.target.checked)}
        />
      </label>
    );
  if (ENUMS[name]) {
    const options =
      name === "execution" && kind && PASSIVE_ONLY.has(kind)
        ? ["passive"]
        : name === "aggressive_type" && kind && STOP_ENTRY.has(kind)
          ? [...ENUMS[name], "stop", "stop_limit"]
          : ENUMS[name];
    return (
      <label>
        {label}
        <select
          value={String(value)}
          onChange={(e) => onChange(e.target.value)}
        >
          {options.map((option) => (
            <option key={option} value={option}>
              {name.endsWith("_type") ? orderTypeLabel(option) : option}
            </option>
          ))}
        </select>
      </label>
    );
  }
  // A signal agent's target schedule: [{"at_ms": …, "target": …}, …] as JSON.
  if (Array.isArray(value) && value.some((v) => typeof v === "object"))
    return <JsonField label={label} value={value} onChange={onChange} />;
  // Where a schedule came from (a registered model version): shown, not edited.
  if (value !== null && typeof value === "object" && !Array.isArray(value))
    return (
      <div className="dl-wide">
        {label}
        <pre className="ms-source">{JSON.stringify(value, null, 2)}</pre>
      </div>
    );
  if (Array.isArray(value))
    return (
      <label className="dl-wide">
        {label} <span className="rl-unit">(comma-separated)</span>
        <input
          defaultValue={value.join(", ")}
          onBlur={(e) =>
            onChange(
              e.target.value
                .split(/[\s,]+/)
                .filter(Boolean)
                .map(Number)
                .filter(Number.isFinite),
            )
          }
        />
      </label>
    );
  if (typeof value === "string")
    return (
      <label>
        {label}
        <input value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
    );
  return (
    <label>
      {label}
      <NumInput
        value={value as number | null}
        nullable={NULLABLE.has(name)}
        placeholder={name === "seed" ? "derived from the run seed" : undefined}
        onChange={onChange}
      />
    </label>
  );
}

/** A JSON value edited as text; kept as typed until it parses. */
function JsonField({
  label,
  value,
  onChange,
}: {
  label: ReactNode;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  return (
    <label className="dl-wide">
      {label} <span className="rl-unit">(JSON)</span>
      <textarea
        rows={6}
        defaultValue={JSON.stringify(value)}
        onBlur={(e) => {
          try {
            onChange(JSON.parse(e.target.value));
            setError(null);
          } catch {
            setError("Not valid JSON: the previous value is kept.");
          }
        }}
      />
      {error ? <span className="dl-error">{error}</span> : null}
    </label>
  );
}

/** Configure a simulation within the limits the server publishes at /defaults. */
export function ConfigEditor({
  defaults,
  config,
  onChange,
  onRun,
  running,
}: {
  defaults: Defaults;
  config: SimConfig;
  onChange: (config: SimConfig) => void;
  onRun: () => void;
  running: boolean;
}) {
  const limits = defaults.limits;
  const refusals = checkLimits(config, limits, defaults.codes);
  const end = sessionEnd(config);
  const snapshots =
    Math.floor((end * 1000) / Math.max(1, config.output.snapshot_interval_ms)) +
    1;
  const events = expectedEvents(config);
  const set = (
    part: "market" | "session" | "output",
    key: string,
    value: unknown,
  ) => onChange({ ...config, [part]: { ...config[part], [key]: value } });
  // A venue rule changed by hand is no longer the profile's: drop the label.
  const INSTRUMENT = new Set(["reference_price", "price_scale"]);
  const setVenue = (key: string, value: unknown) =>
    onChange({
      ...config,
      market: {
        ...config.market,
        [key]: value,
        ...(INSTRUMENT.has(key) ? {} : { profile: null }),
      },
    });
  const setAgent = (index: number, agent: AgentConfig) =>
    onChange({
      ...config,
      agents: config.agents.map((a, i) => (i === index ? agent : a)),
    });
  const meter = (label: string, used: number, max: number) => (
    <tr>
      <td>{label}</td>
      <td className={used > max ? "ms-limit-over" : "ms-limit-ok"}>
        {used.toLocaleString("en-US")}
      </td>
      <td>{max.toLocaleString("en-US")}</td>
      <td title={used > max ? "over the limit" : "within the limit"}>
        {used > max ? "✗" : "✓"}
      </td>
    </tr>
  );
  return (
    <div className="ms-grid">
      <div>
        <section className="dl-panel">
          <h2>Run</h2>
          <div className="dl-form">
            <label>
              Seed
              <NumInput
                value={config.seed}
                onChange={(v) => onChange({ ...config, seed: v ?? 0 })}
              />
            </label>
            <label>
              Max events
              <NumInput
                value={config.max_events}
                onChange={(v) => onChange({ ...config, max_events: v ?? 0 })}
              />
            </label>
          </div>
        </section>
        <section className="dl-panel">
          <h2>Market</h2>
          <div className="dl-form">
            {defaults.profiles?.length ? (
              <label>
                Exchange profile
                <select
                  value={config.market.profile ?? ""}
                  onChange={(e) => {
                    const chosen = defaults.profiles?.find(
                      (p) => p.name === e.target.value,
                    );
                    if (chosen) onChange(applyProfile(config, chosen));
                    else set("market", "profile", null);
                  }}
                >
                  <option value="">Custom</option>
                  {defaults.profiles.map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.title}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            <label>
              Self-trade prevention
              <select
                value={config.market.self_trade_prevention ?? "none"}
                onChange={(e) =>
                  setVenue("self_trade_prevention", e.target.value)
                }
              >
                {(
                  defaults.self_trade_modes ?? [
                    "none",
                    "cancel_newest",
                    "cancel_oldest",
                    "cancel_both",
                  ]
                ).map((mode) => (
                  <option key={mode} value={mode}>
                    {SELF_TRADE_LABELS[mode] ?? mode}
                  </option>
                ))}
              </select>
            </label>
            {Object.entries(config.market)
              .filter(
                ([key]) =>
                  key !== "fees" &&
                  key !== "profile" &&
                  key !== "self_trade_prevention",
              )
              .map(([key, value]) => (
                <FieldInput
                  key={key}
                  name={key}
                  value={value}
                  onChange={(v) => setVenue(key, v)}
                />
              ))}
          </div>
          <FeeFields
            fees={config.market.fees}
            limits={limits.fees}
            onChange={(fees) => setVenue("fees", fees)}
          />
        </section>
        <section className="dl-panel">
          <h2>Session</h2>
          <div className="dl-form">
            {(["pre_open_s", "continuous_s", "closing_auction_s"] as const).map(
              (key) => (
                <label key={key}>
                  {human(key.replace(/_s$/, ""))}{" "}
                  <span className="rl-unit">(s)</span>
                  <NumInput
                    value={config.session[key]}
                    onChange={(v) => set("session", key, v ?? 0)}
                  />
                </label>
              ),
            )}
            <label>
              Snapshot interval <span className="rl-unit">(ms)</span>
              <NumInput
                value={config.output.snapshot_interval_ms}
                onChange={(v) => set("output", "snapshot_interval_ms", v ?? 0)}
              />
            </label>
            <label>
              Snapshot depth <span className="rl-unit">(levels)</span>
              <NumInput
                value={config.output.snapshot_depth}
                onChange={(v) => set("output", "snapshot_depth", v ?? 0)}
              />
            </label>
          </div>
          {(["auctions", "halts"] as const).map((kind) => (
            <div key={kind} style={{ marginTop: "var(--space-2)" }}>
              <span className="dl-muted">
                {kind === "auctions"
                  ? "On-demand call auctions"
                  : "Scheduled halts"}{" "}
                (continuous trading only)
              </span>
              {config.session[kind].map((row, index) => (
                <div key={index} className="dl-form" style={{ marginTop: 4 }}>
                  {Object.entries(row).map(([key, value]) => (
                    <label key={key}>
                      {human(key.replace(/_s$/, ""))}{" "}
                      <span className="rl-unit">(s)</span>
                      <NumInput
                        value={value as number}
                        onChange={(v) =>
                          onChange({
                            ...config,
                            session: {
                              ...config.session,
                              [kind]: config.session[kind].map((r, i) =>
                                i === index ? { ...r, [key]: v ?? 0 } : r,
                              ),
                            },
                          })
                        }
                      />
                    </label>
                  ))}
                  <div>
                    <Button
                      size="sm"
                      tone="ghost"
                      onClick={() =>
                        onChange({
                          ...config,
                          session: {
                            ...config.session,
                            [kind]: config.session[kind].filter(
                              (_, i) => i !== index,
                            ),
                          },
                        })
                      }
                    >
                      Remove
                    </Button>
                  </div>
                </div>
              ))}
              <Button
                size="sm"
                tone="ghost"
                onClick={() =>
                  onChange({
                    ...config,
                    session: {
                      ...config.session,
                      [kind]: [
                        ...config.session[kind],
                        kind === "auctions"
                          ? {
                              at_s: config.session.pre_open_s + 600,
                              call_s: 30,
                            }
                          : {
                              at_s: config.session.pre_open_s + 900,
                              duration_s: 60,
                            },
                      ],
                    },
                  })
                }
              >
                + {kind === "auctions" ? "Auction" : "Halt"}
              </Button>
            </div>
          ))}
        </section>
        <section className="dl-panel ms-agents">
          <div
            className="dl-actions"
            style={{
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "var(--space-2)",
            }}
          >
            <h2 style={{ margin: 0 }}>
              Agents · {config.agents.length} of at most {limits.agents}
            </h2>
            <label
              className="dl-muted"
              style={{ display: "flex", gap: 6, alignItems: "center" }}
            >
              Add
              <select
                value=""
                onChange={(e) => {
                  const kind = e.target.value;
                  if (!kind) return;
                  onChange({
                    ...config,
                    agents: [
                      ...config.agents,
                      agentTemplate(
                        kind,
                        defaults.config,
                        config.agents.map((a) => a.name),
                        KIND_LABELS[kind] ?? kind,
                      ),
                    ],
                  });
                }}
              >
                <option value="">agent kind…</option>
                {defaults.agent_kinds.map((kind) => (
                  <option key={kind} value={kind}>
                    {KIND_LABELS[kind] ?? kind}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <FromModel
            config={config}
            onAdd={(agent) =>
              onChange({ ...config, agents: [...config.agents, agent] })
            }
          />
          {config.agents.map((agent, index) => (
            <details key={index}>
              <summary>
                <strong>{agent.name}</strong>
                <span className="dl-muted">
                  {KIND_LABELS[agent.kind] ?? agent.kind}
                </span>
                <button
                  type="button"
                  className="dl-link danger"
                  onClick={(e) => {
                    e.preventDefault();
                    onChange({
                      ...config,
                      agents: config.agents.filter((_, i) => i !== index),
                    });
                  }}
                >
                  Remove
                </button>
              </summary>
              <div className="dl-form" style={{ marginTop: "var(--space-2)" }}>
                {/* Every agent may carry a loss limit (risk tolerance); unset, it is
                    left out of the stored configuration. */}
                {Object.entries({ ...agent, max_loss: agent.max_loss ?? null })
                  .filter(([key]) => key !== "kind")
                  .map(([key, value]) => (
                    <FieldInput
                      key={key}
                      name={key}
                      value={value}
                      kind={agent.kind}
                      onChange={(v) => setAgent(index, { ...agent, [key]: v })}
                    />
                  ))}
              </div>
            </details>
          ))}
        </section>
        <UserOrders
          config={config}
          max={limits.user_orders ?? 200}
          onChange={(user) => onChange({ ...config, user })}
        />
      </div>
      <div>
        <section className="dl-panel">
          <h2>Published limits</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Limit</th>
                <th>This run</th>
                <th>Max</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {meter("Agents", config.agents.length, limits.agents)}
              {meter("Session (s)", end, limits.session_s)}
              {meter("L2 snapshots", snapshots, limits.snapshots)}
              {meter("Max events", config.max_events, limits.events)}
              {meter("Expected events (estimate)", events, config.max_events)}
            </tbody>
          </table>
          <p className="dl-muted">
            Fills per book event: at most{" "}
            {limits.fills_per_event.toLocaleString("en-US")}. Stored simulations
            per owner: {limits.simulations_per_owner}
            {limits.simulations_per_guest !== undefined
              ? ` (${limits.simulations_per_guest} for a guest)`
              : ""}
            . Market model version {defaults.market_model_version}; runs are{" "}
            {defaults.run}.
          </p>
          {refusals.map((refusal, i) => (
            <RefusalBox
              key={i}
              refusal={refusal}
              codes={defaults.codes}
              note="Predicted here; the server decides."
            />
          ))}
          <div className="dl-actions" style={{ marginTop: "var(--space-2)" }}>
            <Button tone="primary" onClick={onRun} disabled={running}>
              {running ? "Running on the server…" : "Run simulation"}
            </Button>
            <Button
              tone="ghost"
              onClick={() => onChange(structuredClone(defaults.config))}
              disabled={running}
            >
              Reset to defaults
            </Button>
          </div>
          {refusals.length ? (
            <p className="dl-muted">
              Running anyway sends it: the server refuses it with the same code.
            </p>
          ) : null}
        </section>
        <section className="dl-panel">
          <h2>Refusal codes</h2>
          <table className="rl-matrix">
            <tbody>
              {Object.entries(defaults.codes).map(([name, code]) => (
                <tr key={name}>
                  <td className="dl-mono">{code}</td>
                  <td
                    style={{
                      fontFamily: "var(--font-sans)",
                      textAlign: "left",
                    }}
                  >
                    <StatusBadge tone="neutral">{name}</StatusBadge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="dl-muted">
            Codes below 100 are the order book&apos;s (ORDER_BOOK.md).
          </p>
        </section>
      </div>
    </div>
  );
}

const FEE_FIELDS: { key: keyof Fees; label: string; unit: string }[] = [
  { key: "maker_bps", label: "Maker fee", unit: "bp; negative is a rebate" },
  { key: "taker_bps", label: "Taker fee", unit: "bp" },
  { key: "per_order", label: "Fee per executed order", unit: "price units" },
];

/** The fee schedule: per-fill bps on the notional, and a ticket on an order's first fill. */
function FeeFields({
  fees,
  limits,
  onChange,
}: {
  fees: Fees | undefined;
  limits: Record<keyof Fees, [number, number]> | undefined;
  onChange: (fees: Fees) => void;
}) {
  const current = fees ?? { maker_bps: 0, taker_bps: 0, per_order: 0 };
  return (
    <div style={{ marginTop: "var(--space-2)" }}>
      <span className="dl-muted">
        Fees · the aggressor pays the taker fee, the resting order the maker
        fee; in an auction both pay the taker fee.
      </span>
      <div className="dl-form" style={{ marginTop: 4 }}>
        {FEE_FIELDS.map(({ key, label, unit }) => (
          <label key={key}>
            {label}{" "}
            <span className="rl-unit">
              ({unit}
              {limits?.[key] ? `; ${limits[key][0]} to ${limits[key][1]}` : ""})
            </span>
            <NumInput
              value={current[key]}
              onChange={(v) => onChange({ ...current, [key]: v ?? 0 })}
            />
          </label>
        ))}
      </div>
    </div>
  );
}

/** The scripted user: the learner's own timed orders, amends and cancels. */
function UserOrders({
  config,
  max,
  onChange,
}: {
  config: SimConfig;
  max: number;
  onChange: (user: UserConfig | null) => void;
}) {
  const user = config.user ?? null;
  if (!user)
    return (
      <section className="dl-panel" aria-label="Your orders">
        <h2>Your orders</h2>
        <p className="dl-muted">
          Place your own orders in the simulated market: each reaches the
          exchange at its time, and the book checks tick, lot and session rules
          as it would an agent&apos;s.
        </p>
        <Button size="sm" onClick={() => onChange(userTemplate(config))}>
          + Add a scripted user
        </Button>
      </section>
    );
  const orders = user.orders;
  const setOrders = (next: UserAction[]) => onChange({ ...user, orders: next });
  const update = (index: number, patch: Partial<UserAction>) =>
    setOrders(
      orders.map((o, i) =>
        i === index ? ({ ...o, ...patch } as UserAction) : o,
      ),
    );
  const number = (index: number, key: string, value: number, unit?: string) => (
    <label key={key}>
      {human(key)}
      {unit ? <span className="rl-unit"> ({unit})</span> : null}
      <NumInput
        value={value}
        onChange={(v) =>
          update(index, { [key]: v ?? 0 } as Partial<UserAction>)
        }
      />
    </label>
  );
  return (
    <section className="dl-panel" aria-label="Your orders">
      <div
        className="dl-actions"
        style={{ justifyContent: "space-between", alignItems: "center" }}
      >
        <h2 style={{ margin: 0 }}>
          Your orders · {orders.length} of at most {max}
        </h2>
        <button
          type="button"
          className="dl-link danger"
          onClick={() => onChange(null)}
        >
          Remove the user
        </button>
      </div>
      <div className="dl-form" style={{ marginTop: "var(--space-2)" }}>
        <label>
          Name
          <input
            value={user.name}
            onChange={(e) => onChange({ ...user, name: e.target.value })}
          />
        </label>
        <label>
          Capital <span className="rl-unit">(currency)</span>
          <NumInput
            value={user.capital}
            onChange={(v) => onChange({ ...user, capital: v ?? 0 })}
          />
        </label>
      </div>
      {orders.map((order, index) => (
        <div
          key={index}
          className="dl-form ms-user-order"
          aria-label={`Instruction ${index + 1}`}
          style={{ marginTop: "var(--space-2)" }}
        >
          <label>
            {order.action === "submit"
              ? "Submit"
              : order.action === "amend"
                ? "Amend"
                : "Cancel"}{" "}
            reference
            <input
              value={order.ref}
              onChange={(e) => update(index, { ref: e.target.value })}
            />
          </label>
          {number(index, "at_ms", order.at_ms, "ms from the start")}
          {order.action === "submit" ? (
            <>
              <label>
                Side
                <select
                  value={order.side}
                  onChange={(e) =>
                    update(index, { side: e.target.value as "buy" | "sell" })
                  }
                >
                  <option value="buy">buy</option>
                  <option value="sell">sell</option>
                </select>
              </label>
              <label>
                Type
                <select
                  value={order.type}
                  onChange={(e) =>
                    update(index, {
                      type: e.target.value as typeof order.type,
                    })
                  }
                >
                  {ORDER_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {orderTypeLabel(type)}
                    </option>
                  ))}
                </select>
              </label>
              {number(index, "quantity", order.quantity)}
              {number(
                index,
                "price",
                order.price,
                order.type.startsWith("peg")
                  ? "cap; 0 for none"
                  : "price units",
              )}
              {order.type.startsWith("stop")
                ? number(index, "stop_price", order.stop_price, "price units")
                : null}
              {order.type === "iceberg"
                ? number(index, "display", order.display)
                : null}
              {order.type === "peg_primary"
                ? number(
                    index,
                    "peg_offset_ticks",
                    order.peg_offset_ticks,
                    "ticks",
                  )
                : null}
            </>
          ) : order.action === "amend" ? (
            <>
              {number(index, "price", order.price, "price units")}
              {number(index, "quantity", order.quantity, "new open quantity")}
            </>
          ) : null}
          <div>
            <Button
              size="sm"
              tone="ghost"
              onClick={() => setOrders(orders.filter((_, i) => i !== index))}
            >
              Remove
            </Button>
          </div>
        </div>
      ))}
      <div className="dl-actions" style={{ marginTop: "var(--space-2)" }}>
        {(["submit", "amend", "cancel"] as const).map((action) => (
          <Button
            key={action}
            size="sm"
            tone="ghost"
            disabled={
              orders.length >= max ||
              (action !== "submit" &&
                !orders.some((o) => o.action === "submit"))
            }
            onClick={() =>
              setOrders([...orders, userActionTemplate(action, config, orders)])
            }
          >
            + {action.charAt(0).toUpperCase() + action.slice(1)}
          </Button>
        ))}
      </div>
      <p className="dl-muted">
        Times are milliseconds from the session start. Prices are integer price
        units ({config.market.price_scale} per currency unit). A rejection
        (tick, lot, band, session) shows in your order tape with its code.
      </p>
    </section>
  );
}
