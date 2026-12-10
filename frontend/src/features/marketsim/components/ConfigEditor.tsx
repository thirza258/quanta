import { Button, StatusBadge } from "@/design-system";
import { NumInput, RefusalBox } from "@/features/marketsim/components/bits";
import {
  agentTemplate,
  checkLimits,
  expectedEvents,
  sessionEnd,
} from "@/features/marketsim/model/config";
import { KIND_LABELS } from "@/features/marketsim/model/format";
import type {
  AgentConfig,
  Defaults,
  SimConfig,
} from "@/features/marketsim/model/types";

const ENUMS: Record<string, string[]> = {
  arrival: ["fixed", "poisson"],
  information: ["trades", "l1", "l2"],
  execution: ["aggressive", "passive"],
  side: ["buy", "sell"],
  matching: ["price_time", "pro_rata"],
};
/** Makers quote passively only (backend config: execution is Literal["passive"]). */
const PASSIVE_ONLY = new Set(["symmetric_maker", "avellaneda_stoikov"]);
const NULLABLE = new Set([
  "seed",
  "static_band_bps",
  "volatility_band_bps",
  "circuit_breaker_bps",
]);
const UNITS: Record<string, string> = {
  capital: "currency",
  interval_ms: "ms",
  data_delay_ms: "ms",
  reaction_delay_ms: "ms",
  lookback_ms: "ms",
  order_ttl_ms: "ms",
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
  if (ENUMS[name]) {
    const options =
      name === "execution" && kind && PASSIVE_ONLY.has(kind)
        ? ["passive"]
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
              {option}
            </option>
          ))}
        </select>
      </label>
    );
  }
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
            {Object.entries(config.market).map(([key, value]) => (
              <FieldInput
                key={key}
                name={key}
                value={value}
                onChange={(v) => set("market", key, v)}
              />
            ))}
          </div>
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
                {Object.entries(agent)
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
