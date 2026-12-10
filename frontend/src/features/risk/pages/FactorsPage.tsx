import { HBars, Lines, SERIES } from "@/features/risk/components/charts";
import { useReport } from "@/features/risk/components/NeedReport";
import { Kpi, NotComputed, Notes } from "@/features/risk/components/ui";
import { num, pct, signedPct } from "@/features/risk/model/format";

/** Factor analysis (PRD §7.3, §7.2 D): estimated exposures, ex-ante contributions, residual. */
export default function FactorsPage() {
  const { report, fallback } = useReport();
  if (!report) return <>{fallback}</>;
  const f = report.results.factors;
  const est = f.estimated_exposures;
  const risk = f.ex_ante_risk;
  if (f.status !== "computed" || !est || !risk)
    return (
      <NotComputed
        section={
          f.status === "computed"
            ? {
                status: "incomplete",
                reason: "The stored section has no exposures or ex-ante risk.",
              }
            : f
        }
        name="Factor risk"
        hint="Run a report with the factor section to see exposures and contributions."
      />
    );
  const attribution = f.realized_attribution;
  const rolling = f.rolling_exposures;
  const names = est.exposures.map((row) => row.factor);
  const contributions = [
    ...risk.contributions.map((row) => ({
      name: row.factor,
      value: row.share_of_variance,
    })),
    {
      name: "Residual",
      value: risk.residual.share_of_variance,
      tone: "muted" as const,
    },
  ];
  const rollingRows = (rolling?.windows ?? []).map((w) => ({
    end: w.end,
    ...w.exposures,
  }));
  return (
    <>
      <div className="dl-notice" role="note">
        <span>{f.label}</span>
      </div>
      <div className="rl-kpis">
        <Kpi
          label="R²"
          value={num(est.r_squared, 3)}
          hint={`adjusted ${num(est.adjusted_r_squared, 3)}`}
        />
        <Kpi
          label="Volatility (ann.)"
          value={pct(risk.annualized_volatility)}
        />
        <Kpi
          label="Systematic share"
          value={pct(risk.systematic_share)}
          hint={`vol ${pct(risk.systematic_volatility)}`}
        />
        <Kpi
          label="Residual share"
          value={pct(risk.residual_share)}
          hint={`vol ${pct(risk.residual_volatility)}`}
        />
        <Kpi
          label="Factor concentration"
          value={num(risk.concentration.effective_number, 2)}
          hint={`largest ${risk.concentration.largest} (${pct(risk.concentration.largest_share, 0)})`}
        />
        <Kpi
          label="Observations"
          value={est.observations}
          hint={`HAC lags ${est.hac_lags}`}
        />
        <Kpi label="Condition number" value={num(est.condition_number, 0)} />
      </div>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>Ex-ante risk: share of variance</h2>
          <HBars
            label="Share of variance by factor and residual"
            rows={contributions}
            format={(v) => pct(v, 0)}
            valueName="Share of variance"
          />
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Factor</th>
                <th>Exposure b</th>
                <th>Share of variance</th>
                <th>Vol contribution (ann.)</th>
              </tr>
            </thead>
            <tbody>
              {risk.contributions.map((row) => (
                <tr key={row.factor}>
                  <td>{row.factor}</td>
                  <td>{num(row.exposure, 3)}</td>
                  <td>{pct(row.share_of_variance)}</td>
                  <td>{pct(row.annualized_volatility_contribution)}</td>
                </tr>
              ))}
              <tr>
                <td>Residual</td>
                <td>—</td>
                <td>{pct(risk.residual.share_of_variance)}</td>
                <td>{pct(risk.residual.annualized_volatility_contribution)}</td>
              </tr>
            </tbody>
          </table>
          <p className="dl-muted">
            σ²ₚ = bᵀΣ_f b + σ²_ε. A negative contribution hedges the other
            factors; the systematic share equals R².
          </p>
        </section>
        <section className="dl-panel">
          <h2>Estimated exposures (OLS, Newey–West)</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Term</th>
                <th>Coefficient</th>
                <th>SE</th>
                <th>t</th>
                <th>p</th>
                <th>95% interval</th>
              </tr>
            </thead>
            <tbody>
              {[est.alpha, ...est.exposures].map((row) => (
                <tr key={row.factor}>
                  <td>{row.factor}</td>
                  <td>{num(row.coefficient, 4)}</td>
                  <td>{num(row.standard_error, 4)}</td>
                  <td>{num(row.t_stat, 2)}</td>
                  <td>{num(row.p_value, 3)}</td>
                  <td>
                    [{num(row.lower, 3)}, {num(row.upper, 3)}]
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {attribution ? (
            <>
              <h2 style={{ marginTop: "var(--space-4)" }}>
                Realized attribution (in-sample, arithmetic)
              </h2>
              <table className="rl-matrix">
                <tbody>
                  <tr>
                    <td>Portfolio return (sum)</td>
                    <td>{signedPct(attribution.portfolio_return)}</td>
                  </tr>
                  <tr>
                    <td>Risk-free</td>
                    <td>{signedPct(attribution.risk_free)}</td>
                  </tr>
                  <tr>
                    <td>Alpha</td>
                    <td>{signedPct(attribution.alpha)}</td>
                  </tr>
                  {Object.entries(attribution.factors).map(([name, value]) => (
                    <tr key={name}>
                      <td>{name}</td>
                      <td>{signedPct(value)}</td>
                    </tr>
                  ))}
                  <tr>
                    <td>Residual</td>
                    <td>{signedPct(attribution.residual)}</td>
                  </tr>
                </tbody>
              </table>
              <p className="dl-muted">{attribution.note}</p>
            </>
          ) : null}
        </section>
      </div>
      {rolling?.status === "computed" && rollingRows.length ? (
        <section className="dl-panel">
          <h2>
            Rolling exposures · {rolling.window}-period windows every{" "}
            {rolling.step}
          </h2>
          <Lines
            label="Rolling factor exposures"
            data={rollingRows}
            xKey="end"
            series={names.slice(0, 8).map((name, i) => ({
              key: name,
              name,
              color: SERIES[i],
            }))}
            xFormat={(v) => `period ${v}`}
            yFormat={(v) => num(v, 2)}
            className="tall"
            reference={{ y: 0 }}
          />
          <p className="dl-muted">{rolling.note}</p>
        </section>
      ) : null}
      <div className="rl-grid-2">
        <Notes title="Assumptions" items={f.assumptions} />
        <Notes title="Limitations" items={f.limitations} />
      </div>
    </>
  );
}
