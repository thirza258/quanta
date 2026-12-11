import { Notes } from "@/features/risk/components/ui";
import {
  copulaOf,
  garchOf,
  jumpsOf,
  regimesOf,
  sci,
} from "@/features/risk/model/fitted";
import { count, num, pct, signedPct } from "@/features/risk/model/format";
import type { FittedModel } from "@/features/risk/model/types";

/** A square matrix with its positions on both axes. */
function Matrix({
  caption,
  names,
  values,
}: {
  caption: string;
  names: string[];
  values: number[][];
}) {
  return (
    <table className="rl-matrix">
      <caption className="rl-caption">{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Position</th>
          {names.map((name) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {values.map((row, i) => (
          <tr key={names[i] ?? i}>
            <th scope="row">{names[i]}</th>
            {row.map((value, j) => (
              <td key={j}>{num(value, 3)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Parameters({ fit }: { fit: FittedModel }) {
  const garch = garchOf(fit);
  if (garch) {
    const names = garch.positions.map((row) => row.position);
    return (
      <>
        <table className="rl-matrix">
          <caption className="rl-caption">
            σ²ₜ = ω + α ε²ₜ₋₁ + β σ²ₜ₋₁ per position; α + β is bounded below 1
          </caption>
          <thead>
            <tr>
              <th scope="col">Position</th>
              <th scope="col">ω</th>
              <th scope="col">α</th>
              <th scope="col">β</th>
              <th scope="col">α + β</th>
              <th scope="col" title="sqrt(252 ω / (1 − α − β))">
                Long-run vol (annual)
              </th>
              <th
                scope="col"
                title="The one-step-ahead volatility paths start from"
              >
                Start vol (annual)
              </th>
              <th scope="col">Half-life (periods)</th>
            </tr>
          </thead>
          <tbody>
            {garch.positions.map((row) => (
              <tr key={row.position}>
                <th scope="row">{row.position}</th>
                <td>{sci(row.omega)}</td>
                <td>{num(row.alpha, 3)}</td>
                <td>{num(row.beta, 3)}</td>
                <td>
                  {num(row.persistence, 4)}
                  {row.constant_variance ? (
                    <span className="rl-sub">α = 0: constant variance</span>
                  ) : row.at_stationarity_bound ? (
                    <span className="rl-sub">at the bound</span>
                  ) : null}
                </td>
                <td>{pct(row.unconditional_volatility_annual, 1)}</td>
                <td>{pct(row.start_volatility_annual, 1)}</td>
                <td>{num(row.half_life, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {garch.correlation.a !== undefined ? (
          <p className="rl-caption">
            Dynamic conditional correlation: Qₜ = (1 − a − b) Q̄ + a zₜ₋₁ zₜ₋₁′ +
            b Qₜ₋₁, with a = {num(garch.correlation.a, 4)}, b ={" "}
            {num(garch.correlation.b ?? null, 4)} and a half-life of{" "}
            {num(garch.correlation.half_life ?? null, 1)} periods
            {garch.correlation.no_dynamics
              ? " (a = 0: no correlation dynamics)"
              : ""}
            .
          </p>
        ) : null}
        {names.length > 1 ? (
          <Matrix
            caption={
              garch.correlation.a !== undefined
                ? "Long-run correlation Q̄ the dynamics revert to"
                : "Constant correlation of the standardized residuals"
            }
            names={names}
            values={garch.correlation.matrix}
          />
        ) : null}
        {names.length > 1 && garch.correlation.start ? (
          <Matrix
            caption="Correlation at the start of every path (from Q at the end of the history)"
            names={names}
            values={garch.correlation.start}
          />
        ) : null}
      </>
    );
  }
  const regimes = regimesOf(fit);
  if (regimes) {
    const labels = regimes.regimes.map((regime) => regime.label);
    return (
      <>
        <table className="rl-matrix">
          <caption className="rl-caption">
            Transition matrix: P(next state | this state)
          </caption>
          <thead>
            <tr>
              <th scope="col">From \ to</th>
              {labels.map((label) => (
                <th key={label} scope="col">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {regimes.transition_matrix.map((row, i) => (
              <tr key={labels[i] ?? i}>
                <th scope="row">{labels[i]}</th>
                {row.map((value, j) => (
                  <td key={j}>{num(value, 4)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <table className="rl-matrix">
          <caption className="rl-caption">States</caption>
          <thead>
            <tr>
              <th scope="col">State</th>
              <th scope="col">Long-run share</th>
              <th scope="col">Expected duration (periods)</th>
              <th scope="col">Periods' weight</th>
              <th scope="col">P(first simulated period)</th>
            </tr>
          </thead>
          <tbody>
            {regimes.regimes.map((regime) => (
              <tr key={regime.label}>
                <th scope="row">{regime.label}</th>
                <td>{pct(regime.stationary_probability, 1)}</td>
                <td>{num(regime.expected_duration, 1)}</td>
                <td>{num(regime.weight, 1)}</td>
                <td>{pct(regime.start_probability, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className="rl-matrix">
          <caption className="rl-caption">
            Mean return per period and annual volatility in each state
          </caption>
          <thead>
            <tr>
              <th scope="col">Position</th>
              {labels.flatMap((label) => [
                <th key={`${label}-mean`} scope="col">
                  Mean, {label}
                </th>,
                <th key={`${label}-vol`} scope="col">
                  Vol, {label}
                </th>,
              ])}
            </tr>
          </thead>
          <tbody>
            {regimes.positions.map((name) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                {regimes.regimes.flatMap((regime) => [
                  <td key={`${regime.label}-mean`}>
                    {signedPct(regime.mean[name], 3)}
                  </td>,
                  <td key={`${regime.label}-vol`}>
                    {pct(regime.volatility_annual[name], 1)}
                  </td>,
                ])}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="dl-muted">
          EM {regimes.converged ? "converged" : "did not converge"} in{" "}
          {count(regimes.iterations)} iterations from the deterministic
          initialisation stated above.
        </p>
      </>
    );
  }
  const jumps = jumpsOf(fit);
  if (jumps)
    return (
      <>
        <table className="rl-matrix">
          <caption className="rl-caption">
            Threshold k = {num(jumps.threshold, 1)} robust standard deviations;
            the diffusion is estimated on {count(jumps.clean_periods)} periods
            with no jump
          </caption>
          <thead>
            <tr>
              <th scope="col">Position</th>
              <th scope="col">Diffusion vol (annual)</th>
              <th scope="col">Jumps detected</th>
              <th scope="col">λ (per year)</th>
              <th scope="col">Jump mean μ_J</th>
              <th scope="col">Jump sd σ_J</th>
              <th scope="col" title="μ + λ μ_J against the sample mean">
                Implied mean / sample
              </th>
              <th
                scope="col"
                title="σ² + λ (σ_J² + μ_J²) against the sample variance"
              >
                Implied vol / sample (per period)
              </th>
            </tr>
          </thead>
          <tbody>
            {jumps.positions.map((row) => (
              <tr key={row.position}>
                <th scope="row">{row.position}</th>
                <td>{pct(row.diffusion_volatility_annual, 1)}</td>
                <td>{count(row.jumps_detected)}</td>
                <td>{num(row.intensity_per_year, 2)}</td>
                <td>{signedPct(row.jump_mean, 2)}</td>
                <td>{pct(row.jump_std, 2)}</td>
                <td>
                  {signedPct(row.implied_mean, 3)}
                  <span className="rl-sub">
                    {signedPct(row.sample_mean, 3)}
                  </span>
                </td>
                <td>
                  {pct(Math.sqrt(row.implied_variance), 2)}
                  <span className="rl-sub">
                    {row.sample_variance === null
                      ? "—"
                      : pct(Math.sqrt(row.sample_variance), 2)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="dl-muted">
          A position with no jump above the threshold has λ = 0 and no jump size
          (—).
        </p>
      </>
    );
  const copula = copulaOf(fit);
  if (copula)
    return (
      <>
        <table className="rl-matrix">
          <caption className="rl-caption">Copula</caption>
          <tbody>
            <tr>
              <th scope="row">Family</th>
              <td>{copula.family === "t" ? "Student t" : "Gaussian"}</td>
            </tr>
            {copula.family === "t" ? (
              <tr>
                <th scope="row">Degrees of freedom ν</th>
                <td>
                  {num(copula.nu, 2)}
                  <span className="rl-sub">
                    range {num(copula.nu_bounds?.[0], 1)}–
                    {num(copula.nu_bounds?.[1], 0)}
                    {copula.nu_at_bound ? " · at a bound" : ""}
                  </span>
                </td>
              </tr>
            ) : null}
            <tr>
              <th scope="row">Pseudo-log-likelihood</th>
              <td>
                {num(copula.pseudo_loglik, 1)}
                {copula.family === "t" ? (
                  <span className="rl-sub">
                    Gaussian {num(copula.gaussian_pseudo_loglik, 1)}
                  </span>
                ) : null}
              </td>
            </tr>
            <tr>
              <th scope="row">Correlation projected</th>
              <td>{copula.correlation_adjusted ? "yes" : "no"}</td>
            </tr>
          </tbody>
        </table>
        <Matrix
          caption="Copula correlation, sin(π τ / 2) from Kendall's τ"
          names={copula.positions}
          values={copula.correlation}
        />
      </>
    );
  return null;
}

/**
 * A fitted Monte Carlo model's estimates (PRD §7.2 C, advanced extensions):
 * what was estimated, how, and what the model assumes. Figures are estimates
 * from the stated history, not observed values.
 */
export function FittedModelPanel({ fit }: { fit: FittedModel }) {
  return (
    <>
      <section className="dl-panel" aria-labelledby="rl-fitted-heading">
        <h2 id="rl-fitted-heading">Fitted parameters · {fit.label}</h2>
        <p className="dl-muted">
          Estimated from {count(fit.observations)} periods of the portfolio's
          history: estimates, not observed values. {fit.estimator}
        </p>
        <Parameters fit={fit} />
        <p className="dl-muted">
          Simulation: {fit.simulation}
          {typeof fit.correlation_override === "number"
            ? ` Correlation override: every pair at ρ = ${num(fit.correlation_override, 2)} in the simulation; the table shows the fitted values.`
            : ""}
        </p>
      </section>
      <div className="rl-grid-2">
        <Notes title="Model assumptions" items={fit.assumptions} />
        <Notes title="Model limitations" items={fit.limitations} />
      </div>
      <Notes title="References" items={fit.references} />
    </>
  );
}
