import { Histogram } from "@/features/risk/components/charts";
import { FittedModelPanel } from "@/features/risk/components/FittedModelPanel";
import { useReport } from "@/features/risk/components/NeedReport";
import { Kpi, NotComputed, VarFigure } from "@/features/risk/components/ui";
import {
  histogramBins,
  lossBins,
  markTail,
  tailMass,
} from "@/features/risk/model/distribution";
import { fitHeadline } from "@/features/risk/model/fitted";
import { amount, level, pct, signedPct } from "@/features/risk/model/format";
import { correlationText } from "@/features/risk/model/links";
import { useState } from "react";

/** Monte Carlo (PRD §7.3, §7.2 C): return and loss distributions, VaR and ES, breaches. */
export default function MonteCarloPage() {
  const { report, fallback } = useReport();
  const [alpha, setAlpha] = useState<number | null>(null);
  if (!report) return <>{fallback}</>;
  const mc = report.results.monte_carlo;
  const ccy = report.results.portfolio.base_currency;
  if (mc.status !== "computed" || !mc.returns)
    return <NotComputed section={mc} name="Monte Carlo" />;
  const rows = mc.risk ?? [];
  const chosen =
    rows.find(
      (row) => alpha !== null && Math.abs(row.confidence - alpha) < 1e-9,
    ) ?? rows[0];
  const returns = histogramBins(
    mc.returns.histogram.edges,
    mc.returns.histogram.counts,
  );
  const losses = markTail(lossBins(returns), chosen?.var ?? null);
  const returnBins = markTail(returns, null);
  const quantiles = Object.entries(mc.returns.quantiles);
  const loss = mc.limit_breaches?.loss;
  const drawdown = mc.limit_breaches?.drawdown;
  const lossAt = (level: number) =>
    Object.entries(mc.losses?.quantiles_amount ?? {}).find(
      ([key]) => Math.abs(Number(key) - level) < 1e-9,
    )?.[1] ?? null;
  return (
    <>
      <div className="rl-kpis">
        <Kpi
          label="Model"
          value={mc.model}
          hint={`${mc.simulations} paths · seed ${mc.seed}`}
          title={mc.fit?.label}
        />
        {mc.fit ? (
          <Kpi
            label="Fit"
            value={fitHeadline(mc.fit)}
            hint={`${mc.fit.observations} periods · estimates`}
          />
        ) : null}
        <Kpi
          label="Correlation"
          value={typeof mc.correlation === "number" ? "override" : "sample"}
          hint={correlationText(mc)}
        />
        <Kpi label="Horizon" value={`${mc.horizon} period(s)`} />
        <Kpi
          label="Loss probability"
          value={pct(mc.loss_probability)}
          hint="P(horizon return < 0)"
        />
        <Kpi
          label="Ruin probability"
          value={pct(mc.ruin_probability)}
          hint="paths reaching 0"
        />
        <Kpi
          label="Mean return"
          value={signedPct(mc.returns.mean, 3)}
          hint={`sd ${pct(mc.returns.std, 3)}`}
        />
        <Kpi label="Mean max drawdown" value={pct(mc.drawdown?.mean, 3)} />
        <Kpi
          label="Loss-limit breach"
          value={loss ? pct(loss.probability) : "no limit"}
          hint={
            loss
              ? `P(loss > ${pct(loss.limit, 1)} of NAV)`
              : "set one in New report"
          }
        />
        <Kpi
          label="Drawdown-limit breach"
          value={drawdown ? pct(drawdown.probability) : "no limit"}
          hint={
            drawdown
              ? `P(max drawdown > ${pct(drawdown.limit, 1)})`
              : "set one in New report"
          }
        />
      </div>
      {rows.length > 1 ? (
        <div
          className="dl-segmented"
          role="group"
          aria-label="Confidence level"
          style={{ marginBottom: "var(--space-3)" }}
        >
          {rows.map((row) => (
            <button
              key={row.confidence}
              type="button"
              aria-pressed={row === chosen}
              onClick={() => setAlpha(row.confidence)}
            >
              α = {level(row.confidence)}
            </button>
          ))}
        </div>
      ) : null}
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>Simulated return distribution · {mc.simulations} paths</h2>
          <Histogram
            bins={returnBins}
            label="Histogram of simulated horizon returns"
            format={(v) => pct(v, 1)}
            threshold={chosen?.var != null ? -chosen.var : null}
            thresholdLabel={
              chosen ? `−VaR ${level(chosen.confidence)}` : undefined
            }
          />
          <p className="dl-muted">
            Simulated, not observed. Share of paths per bin.
          </p>
        </section>
        <section className="dl-panel">
          <h2>
            Loss distribution, L = −r · tail beyond VaR{" "}
            {chosen ? level(chosen.confidence) : ""}
          </h2>
          <Histogram
            bins={losses}
            label="Histogram of simulated horizon losses with the tail beyond VaR"
            format={(v) => pct(v, 1)}
            threshold={chosen?.var ?? null}
            thresholdLabel={
              chosen ? `VaR ${level(chosen.confidence)}` : undefined
            }
          />
          <p className="dl-muted">
            Bins at or beyond the VaR are marked as tail (
            {pct(tailMass(losses), 1)} of paths, binned; the exact tail is{" "}
            {chosen?.tail_count ?? "—"} paths).
          </p>
        </section>
      </div>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>VaR and ES with bootstrap intervals</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>α</th>
                <th>VaR (loss +)</th>
                <th>Interval</th>
                <th>ES (loss +)</th>
                <th>Interval</th>
                <th>Tail paths</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.confidence}>
                  <td>{level(row.confidence)}</td>
                  <td>
                    <VarFigure value={row.var} />
                    <span className="rl-sub">
                      {amount(row.var_amount, ccy)}
                    </span>
                  </td>
                  <td>
                    {row.var_interval
                      ? `${pct(row.var_interval[0])} – ${pct(row.var_interval[1])}`
                      : "—"}
                  </td>
                  <td>
                    <VarFigure value={row.es} />
                    <span className="rl-sub">{amount(row.es_amount, ccy)}</span>
                  </td>
                  <td>
                    {row.es_interval
                      ? `${pct(row.es_interval[0])} – ${pct(row.es_interval[1])}`
                      : "—"}
                  </td>
                  <td>{row.tail_count ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="dl-muted">
            {mc.interval?.method} at {pct(mc.interval?.level, 0)},{" "}
            {mc.interval?.resamples} resamples.
          </p>
        </section>
        <section className="dl-panel">
          <h2>Quantiles</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>q</th>
                <th title="The q-quantile of the simulated horizon return">
                  Return at q
                </th>
                <th title="The (1 − q)-quantile of the loss amount: the same paths as the return at q, in currency (positive is a loss)">
                  Loss at 1 − q
                </th>
                <th title="The q-quantile of the simulated maximum drawdown, a separate distribution">
                  Max drawdown at q
                </th>
              </tr>
            </thead>
            <tbody>
              {quantiles.map(([q, value]) => (
                <tr key={q}>
                  <td>{level(Number(q))}</td>
                  <td>{signedPct(value, 3)}</td>
                  <td>{amount(lossAt(1 - Number(q)), ccy)}</td>
                  <td>{pct(mc.drawdown?.quantiles[q], 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
      {mc.fit ? <FittedModelPanel fit={mc.fit} /> : null}
    </>
  );
}
