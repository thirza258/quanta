import { LabJobProgress } from "@/features/labs/components/LabJobProgress";
import type { LabJob } from "@/features/labs/api/jobs";
import { Button } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import { riskApi } from "@/features/risk/api/client";
import { useRiskLab } from "@/features/risk/context";
import { METHOD_LABELS } from "@/features/risk/model/format";
import {
  runOptionLabel,
  simulationOptionLabel,
} from "@/features/risk/model/links";
import {
  CORRELATED_MODELS,
  defaultReportForm,
  FITTED_MODELS,
  JUMP_THRESHOLD,
  lowestCorrelation,
  MC_MODELS,
  METHODS,
  reportBody,
  type ReportForm,
} from "@/features/risk/model/reportConfig";
import { useState } from "react";

/**
 * Compose and run a report. It runs synchronously on the server, within the
 * lab's limits, and is stored with its configuration digest and seed, as an
 * artifact that a completed research run's lineage can include.
 */
export function ReportComposer({
  scenarioId: initialScenario,
  onClose,
}: {
  scenarioId: string;
  onClose: () => void;
}) {
  const { portfolio, scenarios, reloadReports, selectReport } = useRiskLab();
  const fixture = !!portfolio?.source.includes("synthetic risk fixture");
  const [form, setForm] = useState<ReportForm>(() => ({
    ...defaultReportForm(),
    factors: true,
    liquidity: fixture,
    counterparty: fixture,
    // The fixture's counterparties show a simplified FVA beside the CVA.
    fundingSpread: fixture ? "50" : "",
  }));
  const [scenarioId, setScenarioId] = useState(initialScenario);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [job, setJob] = useState<LabJob | null>(null);
  const set = <K extends keyof ReportForm>(key: K, value: ReportForm[K]) =>
    setForm((current) => ({ ...current, [key]: value }));
  const runs = useLoad(() => riskApi.runs(), "risk-runs");
  const simulated = form.liquidity && form.bookSource === "simulation";
  const simulations = useLoad(
    simulated ? () => riskApi.simulations() : null,
    simulated ? "risk-simulations" : "",
  );
  if (!portfolio) return null;
  const assets = portfolio.positions.length;
  const correlated = CORRELATED_MODELS.includes(form.model);
  const fittedMinimum = FITTED_MODELS[form.model];

  async function run() {
    const { body, errors: found } = reportBody(
      form,
      portfolio!.id,
      scenarioId,
      assets,
    );
    setErrors(found);
    if (!body) return;
    setBusy(true);
    setFailure("");
    try {
      const report = await riskApi.createReport(body, setJob);
      reloadReports();
      selectReport(report.id);
      onClose();
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy(false);
      setJob(null);
    }
  }

  const error = (key: string) =>
    errors[key] ? <span className="rl-field-error">{errors[key]}</span> : null;
  return (
    <section className="rl-composer" aria-label="New risk report">
      <h2>New report · {portfolio.name}</h2>
      <div className="dl-form">
        <label>
          Hypothetical scenario
          <select
            value={scenarioId}
            onChange={(e) => setScenarioId(e.target.value)}
          >
            <option value="">None</option>
            {(scenarios?.scenarios ?? []).map((scenario) => (
              <option key={scenario.id} value={scenario.id}>
                {scenario.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Research run <span className="rl-unit">(lineage)</span>
          <select
            value={form.runId}
            onChange={(e) => set("runId", e.target.value)}
          >
            <option value="">None</option>
            {(runs.data?.runs ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {runOptionLabel(item)}
                {item.id === portfolio.links.run_id
                  ? " · this portfolio's run"
                  : ""}
              </option>
            ))}
          </select>
          {runs.error ? (
            <span className="rl-field-error">{runs.error}</span>
          ) : runs.data && !runs.data.runs.length ? (
            <span className="rl-unit">No completed research run yet.</span>
          ) : null}
        </label>
        <label>
          Confidence levels
          <input
            value={form.confidence}
            onChange={(e) => set("confidence", e.target.value)}
            aria-invalid={!!errors.confidence}
          />
          {error("confidence")}
        </label>
        <label>
          Horizon <span className="rl-unit">(periods)</span>
          <input
            type="number"
            min={1}
            max={252}
            value={form.horizon}
            onChange={(e) => set("horizon", e.target.value)}
          />
          {error("horizon")}
        </label>
        <label>
          Monte Carlo model
          <select
            value={form.model}
            onChange={(e) =>
              setForm((current) => ({
                ...current,
                model: e.target.value,
                // The bootstrap models keep the sample correlation.
                correlation: CORRELATED_MODELS.includes(e.target.value)
                  ? current.correlation
                  : "sample",
              }))
            }
          >
            {MC_MODELS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          {fittedMinimum ? (
            <span className="rl-unit">
              Fitted to the history (at least {fittedMinimum} periods); the
              Monte Carlo tab shows its estimates.
            </span>
          ) : null}
        </label>
        {form.model === "jump_diffusion" ? (
          <label>
            Jump threshold{" "}
            <span className="rl-unit">
              (robust sd, {JUMP_THRESHOLD.low}–{JUMP_THRESHOLD.high}; blank for{" "}
              {JUMP_THRESHOLD.fallback})
            </span>
            <input
              type="number"
              min={JUMP_THRESHOLD.low}
              max={JUMP_THRESHOLD.high}
              step={0.5}
              placeholder={String(JUMP_THRESHOLD.fallback)}
              value={form.jumpThreshold}
              onChange={(e) => set("jumpThreshold", e.target.value)}
              aria-invalid={!!errors.jumpThreshold}
            />
            {error("jumpThreshold")}
          </label>
        ) : null}
        <label>
          Correlation
          <select
            value={form.correlation}
            disabled={!correlated}
            onChange={(e) =>
              set("correlation", e.target.value as ReportForm["correlation"])
            }
          >
            <option value="sample">Sample (from the history)</option>
            <option value="override">Stressed override: every pair at ρ</option>
          </select>
          {!correlated ? (
            <span className="rl-unit">
              Resampled rows keep the sample correlation.
            </span>
          ) : null}
        </label>
        {form.correlation === "override" && correlated ? (
          <label>
            ρ for every pair{" "}
            <span className="rl-unit">
              (≥ {lowestCorrelation(assets).toFixed(2).replace("-", "−")})
            </span>
            <input
              type="number"
              min={Math.max(-1, lowestCorrelation(assets))}
              max={1}
              step={0.05}
              value={form.rho}
              onChange={(e) => set("rho", e.target.value)}
              aria-invalid={!!errors.rho}
            />
            {error("rho")}
          </label>
        ) : null}
        <label>
          Paths
          <input
            type="number"
            min={100}
            max={20000}
            step={100}
            value={form.simulations}
            onChange={(e) => set("simulations", e.target.value)}
          />
          {error("simulations")}
        </label>
        <label>
          Seed
          <input
            type="number"
            min={0}
            value={form.seed}
            onChange={(e) => set("seed", e.target.value)}
          />
          {error("seed")}
        </label>
        <label>
          Loss limit <span className="rl-unit">(% of NAV)</span>
          <input
            type="number"
            placeholder="none"
            value={form.limitLoss}
            onChange={(e) => set("limitLoss", e.target.value)}
          />
          {error("limitLoss")}
        </label>
        <label>
          Drawdown limit <span className="rl-unit">(% of NAV)</span>
          <input
            type="number"
            placeholder="none"
            value={form.limitDrawdown}
            onChange={(e) => set("limitDrawdown", e.target.value)}
          />
          {error("limitDrawdown")}
        </label>
        <div className="dl-wide">
          <span className="dl-muted">Methods</span>
          <div className="rl-checks">
            {METHODS.map((method) => (
              <label key={method}>
                <input
                  type="checkbox"
                  checked={form.methods.includes(method)}
                  onChange={(e) =>
                    set(
                      "methods",
                      e.target.checked
                        ? [...form.methods, method]
                        : form.methods.filter((m) => m !== method),
                    )
                  }
                />
                {METHOD_LABELS[method]}
              </label>
            ))}
          </div>
          {error("methods")}
        </div>
        <div className="dl-wide">
          <span className="dl-muted">Sections (M12)</span>
          <div className="rl-checks">
            <label>
              <input
                type="checkbox"
                checked={form.factors}
                onChange={(e) => set("factors", e.target.checked)}
              />
              Factor risk (synthetic factors)
            </label>
            <label>
              <input
                type="checkbox"
                checked={form.liquidity}
                onChange={(e) => set("liquidity", e.target.checked)}
              />
              Liquidity (synthetic fixture inputs)
            </label>
            <label>
              <input
                type="checkbox"
                checked={form.counterparty}
                onChange={(e) => set("counterparty", e.target.checked)}
              />
              Counterparty (synthetic fixture, simplified model)
            </label>
          </div>
          {form.counterparty ? (
            <label className="rl-funding">
              Funding spread for the simplified FVA{" "}
              <span className="rl-unit">(bp; blank for no FVA)</span>
              <input
                type="number"
                min={0}
                max={2000}
                step={5}
                placeholder="none"
                value={form.fundingSpread}
                onChange={(e) => set("fundingSpread", e.target.value)}
                aria-invalid={!!errors.fundingSpread}
              />
              {error("fundingSpread")}
            </label>
          ) : null}
          {form.liquidity ? (
            <label className="rl-funding">
              Commission on liquidation{" "}
              <span className="rl-unit">(bp of |MV|; blank for none)</span>
              <input
                type="number"
                min={0}
                max={500}
                step={0.5}
                placeholder="none"
                value={form.commission}
                onChange={(e) => set("commission", e.target.value)}
                aria-invalid={!!errors.commission}
              />
              {error("commission")}
            </label>
          ) : null}
          {form.liquidity ? (
            <div className="rl-book-source">
              <span className="dl-muted">Liquidity depth and spreads</span>
              <div className="rl-checks">
                <label>
                  <input
                    type="radio"
                    name="book-source"
                    checked={form.bookSource === "fixture"}
                    onChange={() => set("bookSource", "fixture")}
                  />
                  Synthetic fixture inputs
                </label>
                <label>
                  <input
                    type="radio"
                    name="book-source"
                    checked={form.bookSource === "simulation"}
                    onChange={() =>
                      setForm((current) => ({
                        ...current,
                        bookSource: "simulation",
                        bookPositions: current.bookPositions.length
                          ? current.bookPositions
                          : portfolio.positions.slice(0, 1).map((p) => p.id),
                      }))
                    }
                  />
                  A stored market simulation&apos;s book
                </label>
              </div>
              {simulated ? (
                <div className="dl-form">
                  <label>
                    Simulation
                    <select
                      value={form.simulationId}
                      onChange={(e) => set("simulationId", e.target.value)}
                      aria-invalid={!!errors.simulationId}
                    >
                      <option value="">Choose…</option>
                      {(simulations.data ?? []).map((item) => (
                        <option key={item.id} value={item.id}>
                          {simulationOptionLabel(item)}
                        </option>
                      ))}
                    </select>
                    {simulations.error ? (
                      <span className="rl-field-error">
                        {simulations.error}
                      </span>
                    ) : simulations.data && !simulations.data.length ? (
                      <span className="rl-unit">
                        No stored simulation: run one in the Market Simulator.
                      </span>
                    ) : null}
                    {error("simulationId")}
                  </label>
                  <label>
                    Snapshot{" "}
                    <span className="rl-unit">(index; blank = last)</span>
                    <input
                      type="number"
                      min={0}
                      placeholder="last continuous"
                      value={form.snapshot}
                      onChange={(e) => set("snapshot", e.target.value)}
                      aria-invalid={!!errors.snapshot}
                    />
                    {error("snapshot")}
                  </label>
                  <div className="dl-wide">
                    <span className="dl-muted">Positions it describes</span>
                    <div className="rl-checks">
                      {portfolio.positions.map((position) => (
                        <label key={position.id}>
                          <input
                            type="checkbox"
                            checked={form.bookPositions.includes(position.id)}
                            onChange={(e) =>
                              set(
                                "bookPositions",
                                e.target.checked
                                  ? [...form.bookPositions, position.id]
                                  : form.bookPositions.filter(
                                      (id) => id !== position.id,
                                    ),
                              )
                            }
                          />
                          {position.id}
                        </label>
                      ))}
                    </div>
                    {error("bookPositions")}
                  </div>
                  <p className="dl-muted dl-wide" style={{ margin: 0 }}>
                    Spreads and depth come from the simulation&apos;s
                    continuous-trading snapshots: simulated, not market data.
                    ADV and volatility stay the fixture&apos;s, so each chosen
                    position needs fixture inputs.
                  </p>
                </div>
              ) : null}
            </div>
          ) : null}
          {!fixture && (form.liquidity || form.counterparty) ? (
            <p className="dl-muted" style={{ margin: "4px 0 0" }}>
              The synthetic liquidity inputs describe the fixture&apos;s
              positions only; positions of this portfolio will be listed as not
              assessed.
            </p>
          ) : null}
        </div>
      </div>
      {failure ? (
        <div className="dl-error" role="alert">
          {failure}
        </div>
      ) : null}
      <div className="dl-actions" style={{ marginTop: "var(--space-3)" }}>
        <Button tone="primary" size="sm" onClick={run} disabled={busy}>
          {busy ? "Computing…" : "Run report"}
        </Button>
        <Button tone="ghost" size="sm" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
      </div>
      {job ? <LabJobProgress job={job} /> : null}
    </section>
  );
}
