import { Button, DataTable, type Column } from "@/design-system";
import { riskApi } from "@/features/risk/api/client";
import { HBars } from "@/features/risk/components/charts";
import { Kpi, NotComputed, VarFigure } from "@/features/risk/components/ui";
import { useRiskLab } from "@/features/risk/context";
import {
  amount,
  instant,
  level,
  pct,
  signedPct,
} from "@/features/risk/model/format";
import {
  CONSTRAINTS,
  SHOCKS,
  scenarioBody,
  scenarioForm,
  type Bound,
  type ScenarioForm,
} from "@/features/risk/model/scenario";
import type {
  Scenario,
  ScenarioMonteCarlo,
  ScenarioResult,
} from "@/features/risk/model/types";
import { useState } from "react";

const FACTOR_LABELS: Record<string, string> = {
  equity_market: "Equity market",
  interest_rates: "Interest rates",
  credit_spreads: "Credit spreads",
  commodity: "Commodities",
  fx: "Currency",
  fx_cross: "Currency × local",
};

/** Stress testing (PRD §7.3, §7.2 B): hypothetical scenarios and their impact. */
export default function StressPage() {
  const { report } = useRiskLab();
  const scenario = report?.results.scenario as
    ScenarioResult | { status: string } | null;
  return (
    <>
      <div className="rl-grid-2">
        <ScenarioBuilder />
        <SavedScenarios />
      </div>
      <h2
        style={{
          fontSize: "var(--text-lg)",
          margin: "var(--space-4) 0 var(--space-2)",
        }}
      >
        Impact in the selected report
      </h2>
      {!report ? (
        <p className="dl-muted">
          Select or run a report to see a scenario&apos;s impact.
        </p>
      ) : scenario && "pnl" in scenario ? (
        <Impact
          scenario={scenario}
          currency={report.results.portfolio.base_currency}
          nav={report.results.portfolio.nav}
        />
      ) : (
        <NotComputed
          section={scenario ?? { status: "no scenario" }}
          name="Scenario"
          hint="Run a report with a saved scenario (New report, or Use in report below)."
        />
      )}
    </>
  );
}

function BoundField({
  bound,
  value,
  error,
  onChange,
}: {
  bound: Bound;
  value: string;
  error?: string;
  onChange: (value: string) => void;
}) {
  return (
    <label title={bound.help}>
      {bound.label} <span className="rl-unit">({bound.unit})</span>
      <input
        type="number"
        step="any"
        value={value}
        placeholder="—"
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={!!error}
      />
      {error ? <span className="rl-field-error">{error}</span> : null}
    </label>
  );
}

function ScenarioBuilder() {
  const { templates, reloadScenarios, openComposer } = useRiskLab();
  const [templateId, setTemplateId] = useState("");
  const [form, setForm] = useState<ScenarioForm>(() => scenarioForm(null));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Scenario | null>(null);
  const [failure, setFailure] = useState("");
  const pick = (id: string) => {
    setTemplateId(id);
    const template = templates?.templates.find((t) => t.id === id) ?? null;
    setForm(scenarioForm(template));
    setErrors({});
    setSaved(null);
  };
  const edit = (part: "shocks" | "constraints", key: string, value: string) =>
    setForm((current) => ({
      ...current,
      [part]: { ...current[part], [key]: value },
    }));

  async function save() {
    const { body, errors: found } = scenarioBody(form);
    setErrors(found);
    if (!body) return;
    setBusy(true);
    setFailure("");
    try {
      const created = await riskApi.createScenario(body);
      setSaved(created);
      reloadScenarios();
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="dl-panel" aria-label="Scenario builder">
      <h2>Scenario builder · hypothetical only</h2>
      <div className="dl-form">
        <label className="dl-wide">
          Start from a template
          <select value={templateId} onChange={(e) => pick(e.target.value)}>
            <option value="">Blank scenario</option>
            {(templates?.templates ?? []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.scenario.name}
              </option>
            ))}
          </select>
        </label>
        <label className="dl-wide">
          Name
          <input
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            aria-invalid={!!errors.name}
          />
          {errors.name ? (
            <span className="rl-field-error">{errors.name}</span>
          ) : null}
        </label>
        {SHOCKS.map((bound) => (
          <BoundField
            key={bound.key}
            bound={bound}
            value={form.shocks[bound.key] ?? ""}
            error={errors[bound.key]}
            onChange={(value) => edit("shocks", bound.key, value)}
          />
        ))}
        {form.fx.map((row, index) => (
          <label key={index}>
            Currency shock <span className="rl-unit">(code, %)</span>
            <span style={{ display: "flex", gap: 4 }}>
              <input
                style={{ minWidth: 0, width: "4.5rem" }}
                value={row.currency}
                placeholder="EUR"
                maxLength={3}
                onChange={(e) =>
                  setForm({
                    ...form,
                    fx: form.fx.map((r, i) =>
                      i === index ? { ...r, currency: e.target.value } : r,
                    ),
                  })
                }
              />
              <input
                style={{ minWidth: 0 }}
                type="number"
                step="any"
                value={row.change}
                placeholder="−10"
                onChange={(e) =>
                  setForm({
                    ...form,
                    fx: form.fx.map((r, i) =>
                      i === index ? { ...r, change: e.target.value } : r,
                    ),
                  })
                }
              />
            </span>
            {errors[`fx.${index}`] ? (
              <span className="rl-field-error">{errors[`fx.${index}`]}</span>
            ) : null}
          </label>
        ))}
        <div>
          <Button
            size="sm"
            tone="ghost"
            onClick={() =>
              setForm({
                ...form,
                fx: [...form.fx, { currency: "", change: "" }],
              })
            }
          >
            + Currency shock
          </Button>
        </div>
      </div>
      <h2 style={{ marginTop: "var(--space-3)" }}>Liquidity constraints</h2>
      <div className="dl-form">
        {CONSTRAINTS.map((bound) => (
          <BoundField
            key={bound.key}
            bound={bound}
            value={form.constraints[bound.key] ?? ""}
            error={errors[bound.key]}
            onChange={(value) => edit("constraints", bound.key, value)}
          />
        ))}
        <label className="dl-wide">
          Source
          <input
            value={form.source}
            onChange={(e) => setForm({ ...form, source: e.target.value })}
          />
        </label>
        <label className="dl-wide">
          Methodology <span className="rl-unit">(optional)</span>
          <textarea
            rows={2}
            value={form.methodology}
            onChange={(e) => setForm({ ...form, methodology: e.target.value })}
          />
        </label>
      </div>
      {form.dependencies.length ? (
        <p className="dl-muted">
          Stated dependencies (recorded, never applied):{" "}
          {form.dependencies
            .map((d) => `${d.shock} depends on ${d.depends_on}`)
            .join("; ")}
          .
        </p>
      ) : null}
      {errors.shocks ? <div className="dl-error">{errors.shocks}</div> : null}
      {failure ? (
        <div className="dl-error" role="alert">
          {failure}
        </div>
      ) : null}
      <div
        className="dl-actions"
        style={{ marginTop: "var(--space-2)", alignItems: "center" }}
      >
        <Button tone="primary" size="sm" onClick={save} disabled={busy}>
          {busy ? "Saving…" : "Save scenario"}
        </Button>
        {saved ? (
          <>
            <span className="dl-muted" role="status">
              Saved “{saved.name}”.
            </span>
            <Button size="sm" onClick={() => openComposer(saved.id)}>
              Run a report with it
            </Button>
          </>
        ) : null}
      </div>
      <p className="dl-muted">
        {templates?.note} {templates?.historical}
      </p>
    </section>
  );
}

function SavedScenarios() {
  const { scenarios, openComposer } = useRiskLab();
  const rows = scenarios?.scenarios ?? [];
  const columns: Column<Scenario>[] = [
    {
      key: "name",
      header: "Scenario",
      value: (s) => s.name,
      cell: (s) => s.name,
    },
    {
      key: "shocks",
      header: "Shocks",
      cell: (s) => (
        <span className="dl-muted">
          {Object.keys(s.shocks).join(", ")}
          {s.constraints ? " · constraints" : ""}
        </span>
      ),
    },
    {
      key: "created",
      header: "Created",
      value: (s) => s.created_at,
      cell: (s) => instant(s.created_at),
      secondary: true,
    },
    {
      key: "use",
      header: "",
      cell: (s) => (
        <button
          type="button"
          className="dl-link"
          onClick={() => openComposer(s.id)}
        >
          Use in report
        </button>
      ),
    },
  ];
  return (
    <section className="dl-panel">
      <h2>Saved scenarios</h2>
      <DataTable
        caption="Saved hypothetical scenarios"
        columns={columns}
        rows={rows}
        rowKey={(s) => s.id}
        emptyTitle="No scenario yet"
        emptyBody="Build one from a template on the left."
      />
    </section>
  );
}

function Impact({
  scenario,
  currency,
  nav,
}: {
  scenario: ScenarioResult;
  currency: string;
  nav: number;
}) {
  const factors = Object.entries(scenario.by_factor).filter(([, v]) => v !== 0);
  const stressed = scenario.stressed_var;
  return (
    <>
      <div className="dl-notice" role="note">
        <span>
          <strong>{scenario.name}</strong> · {scenario.nature}:{" "}
          {scenario.source}
        </span>
      </div>
      <div className="rl-kpis">
        <Kpi
          label="Scenario P&L"
          value={amount(scenario.pnl, currency)}
          className={scenario.pnl < 0 ? "rl-loss" : "rl-gain"}
          hint={scenario.pnl < 0 ? "loss" : "gain"}
        />
        <Kpi label="Return on NAV" value={signedPct(scenario.return_on_nav)} />
        <Kpi label="NAV before" value={amount(nav, currency)} />
        <Kpi label="NAV after" value={amount(scenario.nav_after, currency)} />
        <Kpi
          label="Affected factors"
          value={scenario.affected_factors.length}
          hint={scenario.affected_factors
            .map((f) => FACTOR_LABELS[f] ?? f)
            .join(", ")}
        />
      </div>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>Shocks as applied</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Shock</th>
                <th>Value</th>
                <th>Unit</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(scenario.shocks).map(([key, value]) => (
                <tr key={key}>
                  <td className="dl-mono">{key}</td>
                  <td>
                    {typeof value === "object"
                      ? JSON.stringify(value)
                      : String(value)}
                  </td>
                  <td
                    style={{
                      whiteSpace: "normal",
                      fontFamily: "var(--font-sans)",
                    }}
                  >
                    {scenario.units[key] ?? ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <h2 style={{ marginTop: "var(--space-3)" }}>P&amp;L by factor</h2>
          <HBars
            label="Scenario P&L by factor"
            rows={factors.map(([name, value]) => ({
              name: FACTOR_LABELS[name] ?? name,
              value,
            }))}
            format={(v) => amount(v, currency)}
            className="short"
            valueName="P&L"
          />
        </section>
        <section className="dl-panel">
          <h2>P&amp;L by position</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Position</th>
                <th>MV</th>
                <th>Return</th>
                <th>P&amp;L</th>
                <th>Defaults used</th>
              </tr>
            </thead>
            <tbody>
              {scenario.positions.map((row) => (
                <tr key={row.id}>
                  <td className="dl-mono">{row.id}</td>
                  <td>{amount(row.market_value, currency)}</td>
                  <td>{signedPct(row.return)}</td>
                  <td className={row.pnl < 0 ? "rl-loss" : undefined}>
                    {amount(row.pnl, currency)}
                  </td>
                  <td style={{ fontFamily: "var(--font-sans)" }}>
                    {row.defaulted.length ? row.defaulted.length : "none"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>Stressed parametric VaR</h2>
          {stressed ? (
            <>
              <table className="rl-matrix">
                <thead>
                  <tr>
                    <th>α</th>
                    <th>VaR</th>
                    <th>Stressed VaR</th>
                    <th>ES</th>
                    <th>Stressed ES</th>
                    <th>Stressed VaR amount</th>
                  </tr>
                </thead>
                <tbody>
                  {stressed.risk.map((row) => (
                    <tr key={row.confidence}>
                      <td>{level(row.confidence)}</td>
                      <td>
                        <VarFigure value={row.var} />
                      </td>
                      <td>
                        <VarFigure value={row.stressed_var} />
                      </td>
                      <td>
                        <VarFigure value={row.es} />
                      </td>
                      <td>
                        <VarFigure value={row.stressed_es} />
                      </td>
                      <td>{amount(row.stressed_var_amount, currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="dl-muted">
                Volatility × {stressed.volatility_multiplier ?? 1}
                {stressed.correlation !== null
                  ? `, every correlation set to ${stressed.correlation}`
                  : ""}
                ; means unchanged.
              </p>
            </>
          ) : (
            <p className="dl-muted">
              No volatility or correlation shock: no stressed VaR.
            </p>
          )}
        </section>
        {scenario.monte_carlo ? (
          <ScenarioMonteCarloPanel mc={scenario.monte_carlo} />
        ) : null}
        <section className="dl-panel">
          <h2>Not modelled, liquidity and notes</h2>
          <ul className="rl-list">
            {scenario.not_modelled.map((item, i) => (
              <li key={`n${i}`}>
                <strong>{item.item}</strong> not modelled: {item.reason}
              </li>
            ))}
            {(scenario.liquidity ?? []).map((item, i) => (
              <li key={`l${i}`}>
                <strong>{item.item}</strong>: {item.reason}
              </li>
            ))}
            {scenario.dependencies.map((d, i) => (
              <li key={`d${i}`}>
                Stated dependency: {d.shock} on {d.depends_on}. {d.note}
              </li>
            ))}
            {scenario.fx_shocks_without_exposure.length ? (
              <li>
                Currency shocks that matched no exposure:{" "}
                {scenario.fx_shocks_without_exposure.join(", ")}
              </li>
            ) : null}
            {scenario.notes.map((note, i) => (
              <li key={`x${i}`}>{note}</li>
            ))}
          </ul>
          <p className="dl-muted">
            Liquidation costs are never part of the scenario P&amp;L; see
            Liquidity. Total loss {pct(scenario.loss / nav)} of NAV.
          </p>
        </section>
      </div>
    </>
  );
}

/** The Monte Carlo rerun under the scenario's shocks (engine m22 on). */
function ScenarioMonteCarloPanel({ mc }: { mc: ScenarioMonteCarlo }) {
  return (
    <section className="dl-panel" aria-labelledby="scenario-mc">
      <h2 id="scenario-mc">Monte Carlo under the scenario</h2>
      {mc.status !== "computed" ? (
        <p className="dl-muted">
          {mc.status}
          {mc.reason ? `: ${mc.reason}` : ""}
        </p>
      ) : (
        <>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th scope="col">Confidence</th>
                <th scope="col">Base VaR</th>
                <th scope="col">Stressed VaR</th>
                <th scope="col">Stressed ES</th>
                <th scope="col">VaR with the instant shock</th>
              </tr>
            </thead>
            <tbody>
              {(mc.risk ?? []).map((row) => (
                <tr key={row.confidence}>
                  <td>{pct(row.confidence, 1)}</td>
                  <td>
                    <VarFigure value={row.base_var} />
                  </td>
                  <td>
                    <VarFigure value={row.var} />
                  </td>
                  <td>
                    <VarFigure value={row.es} />
                  </td>
                  <td>
                    <VarFigure value={row.var_with_shock} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="dl-muted">
            Model {mc.model}. Applied:{" "}
            {Object.entries(mc.applied ?? {})
              .map(([key, value]) => `${key} ${value}`)
              .join(", ") || "none"}
            .{" "}
            {(mc.not_applied ?? [])
              .map((item) => `${item.shock} not applied: ${item.reason}`)
              .join(" ")}{" "}
            {mc.method}
          </p>
        </>
      )}
    </section>
  );
}
