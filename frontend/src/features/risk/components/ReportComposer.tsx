import { Button } from "@/design-system";
import { riskApi } from "@/features/risk/api/client";
import { useRiskLab } from "@/features/risk/context";
import { METHOD_LABELS } from "@/features/risk/model/format";
import {
  defaultReportForm,
  MC_MODELS,
  METHODS,
  reportBody,
  type ReportForm,
} from "@/features/risk/model/reportConfig";
import { useState } from "react";

/**
 * Compose and run a report. It runs synchronously on the server, within the
 * lab's limits, and is stored with its configuration digest and seed.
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
  }));
  const [scenarioId, setScenarioId] = useState(initialScenario);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const set = <K extends keyof ReportForm>(key: K, value: ReportForm[K]) =>
    setForm((current) => ({ ...current, [key]: value }));
  if (!portfolio) return null;

  async function run() {
    const { body, errors: found } = reportBody(form, portfolio!.id, scenarioId);
    setErrors(found);
    if (!body) return;
    setBusy(true);
    setFailure("");
    try {
      const report = await riskApi.createReport(body);
      reloadReports();
      selectReport(report.id);
      onClose();
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy(false);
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
            onChange={(e) => set("model", e.target.value)}
          >
            {MC_MODELS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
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
    </section>
  );
}
