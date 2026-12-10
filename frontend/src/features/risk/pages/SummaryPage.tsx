import { HBars } from "@/features/risk/components/charts";
import { useReport } from "@/features/risk/components/NeedReport";
import { Kpi, NotComputed, VarFigure } from "@/features/risk/components/ui";
import {
  amount,
  level,
  METHOD_LABELS,
  num,
  pct,
  signedPct,
} from "@/features/risk/model/format";
import type { RiskRow } from "@/features/risk/model/types";
import { useState } from "react";

/** Risk summary (PRD §7.3): VaR and ES by method with the sign convention, volatility, drawdown. */
export default function SummaryPage() {
  const { report, fallback } = useReport();
  const [alpha, setAlpha] = useState<number | null>(null);
  if (!report) return <>{fallback}</>;
  const r = report.results;
  const ccy = r.portfolio.base_currency;
  const levels = report.config.confidence;
  const chosen = alpha !== null && levels.includes(alpha) ? alpha : levels[0];
  const methods: [
    string,
    { status: string; reason?: string; risk?: RiskRow[] },
  ][] = [
    ...Object.entries(r.var.methods).map(
      ([key, value]) => [key, value!] as [string, typeof value & object],
    ),
    ["monte_carlo", r.monte_carlo],
  ];
  const perf = r.performance.portfolio;
  const parametric = r.var.methods.parametric;
  const components = parametric?.components?.[String(chosen)] ?? [];
  const standalone =
    r.var.methods.historical?.standalone?.[String(chosen)] ?? [];
  const cf = r.var.methods.cornish_fisher;
  return (
    <>
      <section className="dl-panel" aria-label="Sign convention">
        <h2>Sign convention</h2>
        <p className="dl-muted" style={{ margin: 0 }}>
          VaR<sub>α</sub> is the α-quantile of the loss L = −r over{" "}
          {r.var.horizon} period(s) and ES<sub>α</sub> the mean loss at or
          beyond it, as fractions of NAV and as amounts in {ccy}.{" "}
          <strong>Positive figures are losses.</strong> They are never clipped
          at zero: a negative VaR means the α-quantile outcome is a gain, and is
          marked “(gain)”. Drawdowns are positive depths below the running peak.
        </p>
      </section>
      <section className="dl-panel">
        <h2>VaR and ES by method</h2>
        <div className="ds-table-scroll">
          <table className="rl-matrix">
            <thead>
              <tr>
                <th rowSpan={2}>Method</th>
                {levels.map((a) => (
                  <th key={a} colSpan={2} style={{ textAlign: "center" }}>
                    α = {level(a)}
                  </th>
                ))}
                <th rowSpan={2}>Status</th>
              </tr>
              <tr>
                {levels.flatMap((a) => [
                  <th key={`${a}v`}>VaR (loss +)</th>,
                  <th key={`${a}e`}>ES (loss +)</th>,
                ])}
              </tr>
            </thead>
            <tbody>
              {methods.map(([key, method]) => (
                <tr key={key}>
                  <td>{METHOD_LABELS[key] ?? key}</td>
                  {levels.flatMap((a) => {
                    const row = method.risk?.find(
                      (x) => Math.abs(x.confidence - a) < 1e-9,
                    );
                    return [
                      <td key={`${a}v`}>
                        <VarFigure value={row?.var} />
                        <span className="rl-sub">
                          {amount(row?.var_amount, ccy)}
                        </span>
                        {row?.var_interval ? (
                          <span className="rl-sub">
                            [{pct(row.var_interval[0])},{" "}
                            {pct(row.var_interval[1])}]
                          </span>
                        ) : null}
                      </td>,
                      <td key={`${a}e`}>
                        <VarFigure value={row?.es} />
                        <span className="rl-sub">
                          {amount(row?.es_amount, ccy)}
                        </span>
                        {row?.valid === false ? (
                          <span
                            className="rl-sub"
                            title="The expansion is not a valid quantile function here"
                          >
                            ⚠ not monotone
                          </span>
                        ) : null}
                      </td>,
                    ];
                  })}
                  <td>
                    {method.status}
                    {method.reason ? (
                      <span className="rl-sub">{method.reason}</span>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="dl-muted" style={{ marginBottom: 0 }}>
          Historical: the counting rule on{" "}
          {r.var.methods.historical?.sample ?? "—"} observations (
          {r.var.methods.historical?.windows ?? "—"}). Monte Carlo intervals are
          percentile-bootstrap intervals at{" "}
          {pct(r.monte_carlo.interval?.level, 0)}.
          {cf?.status === "computed"
            ? ` Cornish–Fisher uses the loss skewness ${num(cf.loss_skew, 3)} (return skewness ${num(cf.return_skew, 3)}) and excess kurtosis ${num(cf.excess_kurtosis, 3)}.`
            : ""}
        </p>
      </section>
      {r.performance.status === "computed" && perf ? (
        <div className="rl-kpis" aria-label="Performance and drawdown">
          <Kpi label="Volatility (ann.)" value={pct(perf.volatility)} />
          <Kpi
            label="Downside deviation"
            value={pct(perf.downside_deviation)}
          />
          <Kpi
            label="Max drawdown"
            value={pct(perf.max_drawdown)}
            hint="depth below peak"
          />
          <Kpi
            label="Recovery"
            value={
              perf.drawdown?.recovered
                ? `${perf.drawdown.recovery_periods} periods`
                : "not recovered"
            }
            hint={
              perf.drawdown?.duration_periods
                ? `${perf.drawdown.duration_periods} periods peak to recovery`
                : undefined
            }
          />
          <Kpi
            label="Expected return (ann.)"
            value={signedPct(perf.expected_return)}
          />
          <Kpi label="CAGR" value={signedPct(perf.cagr)} />
          <Kpi label="Sharpe" value={num(perf.sharpe)} />
          <Kpi label="Sortino" value={num(perf.sortino)} />
          <Kpi label="Calmar" value={num(perf.calmar)} />
        </div>
      ) : (
        <NotComputed section={r.performance} name="Performance" />
      )}
      {levels.length > 1 ? (
        <div
          className="dl-segmented"
          role="group"
          aria-label="Confidence level"
          style={{ marginBottom: "var(--space-3)" }}
        >
          {levels.map((a) => (
            <button
              key={a}
              type="button"
              aria-pressed={a === chosen}
              onClick={() => setAlpha(a)}
            >
              α = {level(a)}
            </button>
          ))}
        </div>
      ) : null}
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>Component VaR (parametric, Euler) · {level(chosen)}</h2>
          {components.length ? (
            <>
              <HBars
                label="Share of parametric VaR by position"
                rows={components.map((row) => ({
                  name: row.id,
                  value: row.share_of_var,
                }))}
                format={(v) => pct(v, 0)}
                valueName="Share of VaR"
              />
              <table className="rl-matrix">
                <thead>
                  <tr>
                    <th>Position</th>
                    <th>Weight</th>
                    <th>Marginal VaR</th>
                    <th>Component VaR</th>
                    <th>Amount</th>
                    <th>Share</th>
                  </tr>
                </thead>
                <tbody>
                  {components.map((row) => (
                    <tr key={row.id}>
                      <td className="dl-mono">{row.id}</td>
                      <td>{pct(row.weight)}</td>
                      <td>{pct(row.marginal_var, 3)}</td>
                      <td>{pct(row.component_var, 3)}</td>
                      <td>{amount(row.component_var_amount, ccy)}</td>
                      <td>{pct(row.share_of_var, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="dl-muted">
                Components sum exactly to the parametric VaR; a negative share
                hedges the rest.
              </p>
            </>
          ) : (
            <NotComputed section={parametric} name="Parametric VaR" />
          )}
        </section>
        <section className="dl-panel">
          <h2>Standalone historical VaR and ES · {level(chosen)}</h2>
          {standalone.length ? (
            <table className="rl-matrix">
              <thead>
                <tr>
                  <th>Position</th>
                  <th>VaR of w·r</th>
                  <th>ES of w·r</th>
                  <th>Tail count</th>
                </tr>
              </thead>
              <tbody>
                {standalone.map((row) => (
                  <tr key={row.id}>
                    <td className="dl-mono">{row.id}</td>
                    <td>
                      <VarFigure value={row.var} />
                    </td>
                    <td>
                      <VarFigure value={row.es} />
                    </td>
                    <td>{row.tail_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <NotComputed
              section={r.var.methods.historical}
              name="Historical VaR"
            />
          )}
          {r.performance.positions?.length ? (
            <>
              <h2 style={{ marginTop: "var(--space-4)" }}>
                Positions, standalone
              </h2>
              <table className="rl-matrix">
                <thead>
                  <tr>
                    <th>Position</th>
                    <th>Direction</th>
                    <th>Volatility</th>
                    <th>Max drawdown</th>
                    <th>Sharpe</th>
                  </tr>
                </thead>
                <tbody>
                  {r.performance.positions.map((row) => (
                    <tr key={row.id}>
                      <td className="dl-mono">{row.id}</td>
                      <td>{row.direction}</td>
                      <td>{pct(row.volatility)}</td>
                      <td>{pct(row.max_drawdown)}</td>
                      <td>{num(row.sharpe)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : null}
        </section>
      </div>
      {r.warnings.length ? (
        <section className="dl-panel">
          <h2>Warnings</h2>
          <ul className="rl-list">
            {r.warnings.map((warning, index) => (
              <li key={index}>{warning}</li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}
