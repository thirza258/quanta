# Risk lab: portfolio risk, VaR and ES, Monte Carlo and hypothetical stress

Milestones M11 and M12 of [ADVANCED_LABS_GAP_ANALYSIS.md](ADVANCED_LABS_GAP_ANALYSIS.md) §8 (PRD [§7.2](ADVANCED_LABS_PRD.md) A–G, §7.5, §14 "Risk management"). M11 adds owner-scoped portfolios, hypothetical stress scenarios and risk reports. M12 adds three optional report sections: [factor risk](#factor-risk-m12), [liquidity-adjusted VaR](#liquidity-m12) and [counterparty exposure](#counterparty-exposure-m12). A report holds portfolio and position metrics, Value at Risk (VaR) and Expected Shortfall (ES) by four analytic methods and by seeded Monte Carlo, and the scenario's losses. Every report records its configuration digest, seed, methodology and input provenance.

**Results are simulated or hypothetical, never actual performance** (PRD §12.3). Every report, report list and comparison carries `nature: "simulated_hypothetical"` and a disclaimer. Every portfolio carries `synthetic` and a `label` that says what its data is. Every scenario is `hypothetical`.

**Data is labelled synthetic first.** Following the user's decision, M11 and M12 ship no real market data. The data Quanta generates is the labelled synthetic fixture portfolio and, in M12, its labelled synthetic factor returns, liquidity inputs and counterparties. M4's synthetic universe snapshots can also be used. **Historical stress scenarios are refused**: they need validated historical data, which the repository does not have, and Quanta never invents historical shock magnitudes.

| Path | Role |
| --- | --- |
| `backend/quanta/domain/risk/portfolio.py` | Positions, valuation, NAV, weights, exposures, concentration, history |
| `backend/quanta/domain/risk/performance.py` | Return, volatility, downside deviation, Sharpe, Sortino, Calmar, drawdown and recovery |
| `backend/quanta/domain/risk/tail.py` | VaR and ES: historical, parametric normal, Cornish–Fisher, Student t; component VaR |
| `backend/quanta/domain/risk/montecarlo.py` | Seeded simulation: normal, bootstrap, block bootstrap, Student t, and the fitted models |
| `backend/quanta/domain/risk/mcmodels.py` | The [fitted models](#fitted-models): GARCH(1,1), regime switching, jump diffusion, Gaussian and t copulas |
| `backend/quanta/domain/risk/scenarios.py` | Hypothetical shocks, sensitivities, stressed VaR, templates, the historical refusal |
| `backend/quanta/domain/risk/fixtures.py` | The labelled synthetic multi-asset portfolio, and its synthetic liquidity and counterparty inputs (M12) |
| `backend/quanta/domain/risk/factors.py` | M12: factor exposures, ex-ante factor risk, realized attribution, rolling exposures; the synthetic factor library |
| `backend/quanta/domain/risk/liquidity.py` | M12: liquidity-adjusted VaR, days to liquidate, impact, order-book walk, liquidation-adjusted loss |
| `backend/quanta/domain/risk/counterparty.py` | M12: netting sets, collateral, exposure profiles (EE, EPE, PFE), simplified CVA, wrong-way scenario; the simplified FVA |
| `backend/quanta/domain/econometrics.py` | `factor_model`'s estimator, extended in M12 with `decompose`, `factor_risk`, `attribution` and `rolling_exposures` |
| `backend/quanta/domain/risk/report.py` | The configuration and the assembled report |
| `backend/quanta/services/risk.py` | Storage, ownership, links to runs and snapshots |
| `backend/quanta/api/routes/risk.py` | `/api/v1/risk/…` |
| `backend/quanta/db/migrations/versions/0005_add_risk_lab_tables.py` | The three new tables |
| `backend/tests/test_risk_lab.py` | The M11 tests |
| `backend/tests/test_risk_lab_m12.py` | The M12 tests |
| `backend/tests/test_risk_lab_m14.py` | Reference values for the performance measures, reports as artifacts and their run link, the simulated liquidity book, and the Monte Carlo correlation setting |
| `backend/tests/test_risk_lab_m17.py` | The fitted Monte Carlo models (parameter recovery, closed forms, determinism, refusals) and the simplified FVA |

The domain package is pure: no database and no HTTP. It is not part of the research engine fingerprint (`provenance.ENGINE_SOURCES`), so adding it changed no stored run's rerun verdict.

## Conventions

These conventions hold in every module, response and report.

| Item | Convention |
| --- | --- |
| Return | A simple return r on NAV per period. Periods are daily, 252 a year |
| Loss | L = −r, as a fraction of NAV. An amount is a fraction times NAV, in the base currency |
| VaR, ES | VaR_α is the α-quantile of L over the horizon, and ES_α the mean loss at or beyond it. Both are **positive when they are losses**, given as fractions (`var`, `es`) and amounts (`var_amount`, `es_amount`). They are **never clipped at zero**: a negative VaR means the α-quantile outcome is a gain |
| Drawdown | A positive depth below the running peak: 0.25 is 25 % below it. (`analytics.summarize` reports drawdowns negative; the risk lab negates them) |
| Confidence α | Between 0.8 and 0.999; default 0.95 and 0.99 |
| Horizon h | 1 to 252 periods; default 1 |
| Risk-free rate | 3 % a year, compounded to a daily rate (`research.metrics.RISK_FREE`), as in the research platform |

**Horizon scaling.** Only the parametric methods scale with the horizon: the mean by h and the volatility by √h. That rule assumes independent, identically distributed returns, constant weights and positions linear in returns. It does not hold under autocorrelation or volatility clustering, for positions that change within the horizon, or for option-like payoffs. The historical method uses overlapping h-period compounded returns and Monte Carlo simulates h periods, so neither scales. For the Student t, √h scaling is an approximation, because a sum of t variables is not t.

## Portfolios

### Valuation

A position has an `id`, an `asset_class` (`equity`, `bond`, `credit`, `fx`, `commodity` or `other`) and a `currency`, which defaults to the base currency. It is sized in one of two ways:

- **By quantity**: market value MV = quantity × price × fx_rate. `fx_rate` is base-currency units per unit of the position's currency. It is 1 for the base currency and required for any other. A negative quantity is a short.
- **By weight**: MV = weight × NAV, which needs `nav`. With a price, the quantity is MV / (price × fx_rate).

NAV is set in one of two ways:

- When `nav` is given, cash = NAV − Σ MV.
- Otherwise NAV = Σ MV + `cash`, where cash defaults to 0. Giving both is refused.

Cash, positive or borrowed, is in the base currency and earns nothing in M11. NAV must be positive.

### Weights and exposures

- **Weight.** w_i = MV_i / NAV.
- **Long and short.** Long is the sum of positive MV, short the sum of negative MV (a negative number).
- **Gross and net.** Gross = Σ |MV_i| and net = Σ MV_i.
- **Leverage** = gross / NAV.
- **FX exposure.** The net MV in each currency other than the base currency.
- **Groupings.** Exposures are also reported by asset class, currency and sector.

**Reconciliation (PRD §14).** Σ w_i = net / NAV, Σ |w_i| = gross / NAV, and Σ w_i + cash / NAV = 1 (`test_weights_and_exposures_reconcile_by_hand`).

### Concentration

- **Gross share** of a position: s_i = |MV_i| / Σ |MV_j|.
- **Herfindahl–Hirschman index**: HHI = Σ s_i². The **effective number** of positions is 1 / HHI.
- **Top-n weight**: the sum of the n largest |w_i|, of NAV, with the position ids. Given for n = 1, 3 and 5.
- **Groupings**: the same index by asset class, sector, industry and currency, from their gross exposures. `industry` is an optional position field, finer than `sector` (for example a GICS industry); positions without one group as `unassigned`. It is stored in the book only when given, so a portfolio saved before the field existed keeps its digest.

### Return history

- **Shape.** Optional: one series per position, given by position id, all of one length. Each value is a simple return per period of the position's asset in the base currency.
- **Bounds.** 20 to 2,520 periods, at most 60,000 values, and every value above −1.
- **Portfolio return.** Σ_i w_i r_i,t. Weights are constant, rebalanced to the starting weights each period, and cash earns nothing.

Without a history, a report still values the portfolio, its exposures and the scenario. Its performance, VaR and Monte Carlo sections say `unavailable` and give the reason.

### Sensitivities

Sensitivities feed the scenarios. A default is recorded as such: each position lists its `defaulted` sensitivities in the portfolio and in every scenario result.

| Field | Unit | Default |
| --- | --- | --- |
| `beta` | Equity beta to the equity market shock | 1 for equity, else 0 |
| `duration` | Modified duration, years | 0 |
| `convexity` | Years² | 0 |
| `spread_duration` | Years | 0 |
| `commodity_beta` | Beta to the commodity shock | 1 for commodity, else 0 |

### Where a portfolio comes from

| Source | `synthetic` | `label` | Links |
| --- | --- | --- | --- |
| `POST /portfolios`: positions entered by the owner | false | "Entered by its owner … not verified by Quanta and not presented as historical market data" | `run_id`, optional |
| `POST /portfolios/fixture`: the synthetic fixture | true | The fixture's label (below) | none |
| `POST /portfolios/from-snapshot`: an M4 universe snapshot | the snapshot's flag (true for M4 fixtures) | the snapshot's label | `dataset_id`, `dataset_version_id` |

- **From a snapshot.** The snapshot must belong to the owner (404 otherwise). It must be a snapshot, not a store (409). Its bytes are read through M1's verified read, so bytes that are missing or do not verify return 409.
- **Holdings.** By default the portfolio holds every member with more than 20 bars at an equal weight. `weights` picks members and weights; a non-member gets 422.
- **History.** The close-to-close returns of the members' common sessions, up to the last 2,521.
  - The default snapshot view, `total_return`, includes dividends.
  - Another view gives price-only returns, and the portfolio's `source` says so.
- **Linking a research run.** `run_id` must name a completed run of the same owner: 404 for another owner's, 409 for a run that is not completed.
  - The run is linked, not converted. A research run stores no positions: one asset, a long-or-cash signal, a downsampled equity curve and truncated trades. Daily returns cannot be recovered from that curve. The portfolio's `source` says so.
  - Positions are not derived from runs until runs store positions. That is the M11 decision.

Portfolios are written once and never updated. `sha256` is the digest of the valued content (base currency, NAV, cash, positions and history) that a report reads, and each report records it.

## Metrics

### Performance

`performance.summary` computes these measures for the portfolio's return series, and for each position standalone. A standalone position uses its asset's returns signed by its direction, as if held alone at constant size.

| Measure | Definition |
| --- | --- |
| `total_return`, `cagr`, `sharpe`, `sortino`, `calmar` | From `analytics.summarize`, the function research reports use, so the two labs agree on a series |
| `max_drawdown` | The largest fall from a running peak of the wealth curve, which starts at 1. Taken from `summarize` and negated |
| `expected_return` | The annualized arithmetic mean, mean × 252 |
| `volatility` | Sample standard deviation (ddof = 1) × √252 |
| `downside_deviation` | √(mean(min(r − r_f, 0)²)) × √252, the root mean square over all periods, as `summarize` computes it for Sortino. So Sortino = (mean − r_f) × 252 / downside deviation |
| `drawdown.recovery_periods` | Periods from the trough until wealth first regains the peak; null when it never does |
| `drawdown.duration_periods` | Periods from that peak to the recovery; null when it never recovers |

**Conventions.** Each summary also returns `periods_per_year`, `risk_free`, `risk_free_per_period` and `downside_target`.

- **Annualisation.** There are 252 periods a year. Expected return is mean × 252. Volatility and downside deviation scale by √252. CAGR over n periods is (final wealth)^(252/n) − 1.
- **Risk-free rate.** 3 % a year, compounded to a rate per period: r_f = 1.03^(1/252) − 1 ≈ 0.0117 %. Sharpe and Sortino subtract it from the arithmetic mean. Calmar is CAGR / maximum drawdown, with no risk-free rate.
- **Downside deviation.** The target is r_f, not 0. It is the root mean square of min(r − r_f, 0) over **all** n periods, not only those below the target. A return of exactly 0 is below the target, so it counts.
- **Drawdown sign.** A drawdown is a positive depth below the running peak: 0.2 means 20 % below it. `summarize` reports the same figure negated. The wealth curve starts at 1 before the first return. The peak of the deepest drawdown is the last period at that level before the trough.
- **Recovery.** Wealth within 10⁻¹² (relative) of the peak counts as having regained it. Before this tolerance, a series that returns exactly to its peak could fall a rounding error short in floating point and be reported as never recovered. For example, 1.01 × 0.71 × 1.4084507042253521 regains 1.01 exactly in rational arithmetic, but not in floating point.
- **Undefined ratios are null.** Sharpe is null with no dispersion, Sortino with no return below r_f, and Calmar with no drawdown.

**Reference values** (`test_risk_lab_m14.py`). The expected figures are literals, computed outside the code with 50-digit decimal arithmetic. A second, plain-Python formula in the test checks them again.

| Series | Total return | CAGR | Sharpe | Sortino | Calmar | Max drawdown, recovery |
| --- | --- | --- | --- | --- | --- | --- |
| 0.1, −0.2, 0.05, 0.2, −0.1 | −0.00208 | −0.0996225 | 0.982439 | 1.567726 | −0.498113 | 0.2, regained after 2 periods |
| 0.25, −0.2, 0.25, then 60 zeros (a quarter) | 0.25 | 1.25⁴ − 1 = 1.44140625 | 1.435459 | 2.924353 | 7.20703125 | 0.2, regained after 1 period |
| 0.001 × 10 | 1.001¹⁰ − 1 | 1.001²⁵² − 1 | null | null | null | 0 |

### VaR and ES

All four analytic methods use the sample mean μ and standard deviation σ (ddof = 1) of one period's portfolio return. Cornish–Fisher also uses the skewness and excess kurtosis K, computed as moment estimators. Its S is the skewness of the **loss**, S = −S_r, where S_r is the skewness of returns. z = Φ⁻¹(α).

| Method | VaR | ES |
| --- | --- | --- |
| `historical` | Sort the n losses from largest, L(1) ≥ … ≥ L(n). With k = ⌈n(1 − α)⌉, VaR = L(k) | Mean of L(1) … L(k) |
| `parametric` (normal) | −hμ + √h σ z | −hμ + √h σ φ(z) / (1 − α) |
| `cornish_fisher` | −hμ + √h σ z_cf, where z_cf = z + (z² − 1)S/6 + (z³ − 3z)K/24 − (2z³ − 5z)S²/36, using S = −S_r/√h and K/h | −hμ + √h σ φ(z)/(1 − α) × [1 + Sz/6 + K(z² − 1)/24 − S²(2z² − 1)/36] |
| `student_t` (ν > 2, default 5) | −hμ + s t, with s = √h σ √((ν − 2)/ν) and t = t_ν⁻¹(α) | −hμ + s f_ν(t)(ν + t²) / ((ν − 1)(1 − α)) |

**Historical rule.**

- k is computed as ⌈n(1 − α) − 10⁻⁹⌉. Without the small offset, n = 20 and α = 0.95 would count two losses, because 20 × 0.05 is 1.0000000000000009 in floating point.
- With 250 losses at 99 %, VaR is the third-largest loss.
- ES ≥ VaR by construction.
- When n(1 − α) < 1, the report warns that the VaR is the worst observed loss.
- `analytics.summarize` interpolates its 95 % figure instead; the risk lab uses the counting rule everywhere, Monte Carlo samples included.
- For h > 1 the sample is the overlapping h-period compounded returns, ∏(1 + r_s) − 1, and the report warns that they are serially dependent.
- A leveraged portfolio can lose more than its NAV in one period. Such a return is floored at −1: ruin is absorbing, as in Monte Carlo, so a wiped-out window never compounds into a gain.

**Cornish–Fisher.**

- **Skewness sign.** The expansion adjusts the quantile of the loss L = −r, so it uses the loss skewness S = −S_r. A fat left tail of returns (S_r < 0, the usual case) is a fat right tail of losses, and it raises VaR and ES above the normal figures. `tail.cornish_fisher` takes the return skewness and negates it itself. Each report gives both, as `return_skew` and `loss_skew`. The excess kurtosis is the same for returns and losses.
- Its ES is the exact integral of the expansion's quantile over the tail. This uses ∫ z^m φ(z) dz in closed form, and is checked against numerical integration.
- The expansion is a quantile function only where it increases in z. Its slope, with the same loss skewness S, 1 + Sz/3 + K(z² − 1)/8 − S²(6z² − 5)/36, is checked from z_α to 8. Where it is not positive the row has `valid: false` and the report warns.

**Student t.** The scale makes the distribution's standard deviation equal σ.

**Component VaR (normal).** The Euler allocation:

- marginal VaR_i = −hμ_i + √h z (Σw)_i / σ_p;
- component VaR_i = w_i × marginal VaR_i.

The components sum exactly to the parametric VaR, and likewise for ES with φ(z)/(1 − α) in place of z. They are reported per position at each confidence level, with the share of the total. The historical section also gives each position's standalone historical VaR and ES, from w_i r_i.

## Monte Carlo

`montecarlo.run` simulates paths of h periods.

- **Each period.** One vector of asset returns R is drawn. The portfolio returns w·R, with constant weights rebalanced each period and cash earning nothing.
- **Wealth.** It compounds from 1, V_t = V_(t−1)(1 + w·R_t), and is floored at 0. Ruin is absorbing.
- **Loss.** The horizon return is V_h − 1, and the loss its negative.

| Model | Draw for one period |
| --- | --- |
| `normal` | R ~ N(μ, Σ), from the sample mean and covariance (ddof = 1). Drawn as μ + A z with AAᵀ = Σ, taken from the symmetric eigendecomposition, which also accepts a singular Σ |
| `student_t` | R = μ + A z √((ν − 2)/W), where W ~ χ²_ν is drawn once per path and period. The scale matrix is Σ(ν − 2)/ν, so Cov(R) = Σ: **the covariance matches the sample's** |
| `bootstrap` | One whole historical row, drawn uniformly with replacement. This keeps cross-sectional dependence and fat tails, but not serial dependence |
| `block_bootstrap` | Moving blocks of b consecutive rows, each starting uniformly in [0, T − b], concatenated and cut at h. **Default b = max(1, round(T^(1/3)))**, the usual order for the block length (Hall, Horowitz and Jing, 1995), capped at T: 9 for 756 periods. Serial dependence is kept up to b periods. With h = 1 this is the ordinary bootstrap |
| `garch` | Per-position GARCH(1,1) volatility with constant-correlation normal innovations. [Fitted](#fitted-models) |
| `regime_switching` | A two-state Markov-switching Gaussian: N(μ_s, Σ_s) in state s. [Fitted](#fitted-models) |
| `jump_diffusion` | Merton jumps on a Gaussian diffusion, per position. [Fitted](#fitted-models) |
| `gaussian_copula`, `t_copula` | Empirical marginals joined by a Gaussian or Student t copula. [Fitted](#fitted-models) |

**Settings.**

- `correlation`: **null uses the sample correlation** of the history, through its sample covariance. The bootstrap models resample whole rows, so they keep it too. A number ρ is a stressed override: it replaces every pairwise correlation by ρ and keeps the sample volatilities. No shrinkage estimator is offered.
  - An override applies to the normal and t models and to the fitted models. In a fitted model it replaces the correlation of every matrix the model draws from: the GARCH constant correlation, both regimes' covariances, the jump model's diffusion covariance, or the copula correlation. The fitted values are still reported. The configuration refuses an override for a bootstrap model (422), even when Monte Carlo is not among the methods.
  - It needs ρ ≥ −1/(n − 1) for n positions. A report refuses an impossible ρ (422) whether or not it simulates.
  - The report's methodology states it: `methodology.monte_carlo.correlation` gives the assumption (`sample` or `override`), ρ and a description, and `methodology.methods.monte_carlo` names it. The results keep `monte_carlo.correlation`.
- `dof` (ν, default 5) is shared with the parametric Student t.
- `jump_threshold` (k, 2.5 to 8, default 4 when unset) belongs to `jump_diffusion` only; any other model refuses it (422). An unset threshold is left out of the stored configuration, so older configurations keep their digest.

**Outputs.**

| Output | Content |
| --- | --- |
| VaR and ES | By the historical rule on the simulated losses, at each α, as fractions and amounts |
| Bootstrap intervals | Percentile intervals for VaR and ES: `ci_resamples` resamples (default 200, at most 500) at `ci_level` (default 90 %) |
| Loss probability | P(horizon return < 0) |
| Ruin probability | The share of paths that reach V = 0 |
| Return distribution | Mean, standard deviation, quantiles (1 % to 99 %) and a 40-bin histogram |
| Loss quantiles | In the base currency |
| Drawdown | Distribution of each path's maximum drawdown: mean and quantiles |
| Limit breaches | P(loss > `limits.loss`) and P(maximum drawdown > `limits.drawdown`), for limits given as fractions of NAV |
| `fit` (fitted models only) | The model and its label, the number of periods it was fitted to, the estimator, the fitted parameters, how paths are simulated, the correlation override, assumptions, limitations and references. The report's `methodology.monte_carlo.fit` holds the same record, and `methodology.methods.monte_carlo` names the model |

**Reproducibility (PRD §14).**

- **Paths.** One `numpy.random.Generator` (PCG64), seeded with `SeedSequence(seed)`, draws the paths in a fixed order.
- **Intervals.** The bootstrap intervals use a second generator, seeded with `SeedSequence([seed, 1])`, so changing the number of resamples never changes the paths.
- **Guarantee.** The same seed, configuration, inputs and NumPy version give identical output. This is tested for every model, and through the API: two reports give identical `results`.
- **Not guaranteed across NumPy versions.** NumPy does not promise a Generator's stream across versions, so each report records the NumPy, SciPy and Python versions.

**Limits.** These make one request unable to exhaust the worker. Exceeding one returns 422 before anything is computed.

| Limit | Value |
| --- | --- |
| Paths | 100 to 20,000 (default 5,000) |
| Horizon | 252 periods |
| Drawn asset returns (paths × periods × assets) | 20,000,000 |
| Bootstrap resamples | 500 |
| Positions | 50 |
| History | 2,520 periods; 60,000 values |

The largest allowed simulation took about 0.5 s in development: 20,000 paths × 125 periods × 8 assets, or × 20 periods × 50 assets, with 500 resamples. Memory is O(paths × assets) per period. With the fitted models, 20,000 paths × 250 periods × 4 assets with 500 resamples took 0.7 to 0.9 s, except the t copula, which took about 4 s: its Student t distribution function dominates. Fitting took under 0.7 s on 1,200 periods × 50 positions and on 2,520 × 23.

### Fitted models

PRD §7.2 C's advanced extensions, in `mcmodels.py`. Each is estimated from the portfolio's whole return history (T periods, n positions) when the report runs; the fit itself is deterministic and uses no random numbers. Its sampler then draws one vector of asset returns per period and path from the report's generator, and `montecarlo.simulate` compounds them as for the other models. So every output above (distribution, loss probability, VaR and ES with intervals, drawdowns, limit breaches) exists for every model, with the same signs, and **the same seed, configuration and inputs give byte-identical results** (`test_every_advanced_model_is_reproducible_and_reports_its_fit`, and through the API).

**Nothing falls back.** Each of these is refused with a 422 that names the cause; no other model is ever substituted:

- a history shorter than the model's minimum: 250 periods for GARCH, regime switching and jump diffusion, 100 for the copulas. These are this lab's choices, not values from the literature;
- a position whose returns are all equal, or, for the jump model, at least half equal (its MAD is zero);
- an estimation that does not converge: GARCH from none of its three starting points, EM within 1,000 iterations, or the t copula's search for ν;
- a degenerate fit: a regime holding fewer than max(2(n + 1), 20) periods' weight, or a singular regime covariance; fewer than max(2(n + 1), 30) periods without a jump for the jump model's diffusion; a copula with one position.

Fitted values are **estimates from the stated history, not observed values**, and carry estimation error that the bootstrap intervals do not include.

#### GARCH(1,1) with constant correlation (`garch`)

- **Model.** For each position, r_t = μ + ε_t, ε_t = σ_t z_t and σ²_t = ω + α ε²_(t−1) + β σ²_(t−1) (Bollerslev, 1986). The innovations z_t are jointly normal with a constant correlation C (Bollerslev, 1990).
- **Estimator.** μ is the sample mean. ω, α and β maximize the Gaussian log-likelihood with σ²_1 set to the sample variance. The series is scaled to unit variance first. L-BFGS-B, with an analytic gradient, starts from (α, β) = (0.05, 0.90), (0.10, 0.80) and (0.02, 0.97) and keeps the best converged fit. It works in (ω, p = α + β, s = α / p), whose box bounds are exactly **ω > 0, α ≥ 0, β ≥ 0 and α + β ≤ 1 − 10⁻⁴**, so every fit is stationary. C is the sample correlation of the standardized residuals ε_t / σ_t.
- **α = 0.** When α is fitted at 0 (below 10⁻⁸) there is no volatility clustering and β is not identified: the likelihood can then only use β to bend a deterministic path away from σ²_1. Such a position is reported as the constant-variance special case α = β = 0, ω = the mean squared deviation, flagged `constant_variance`, and simulated with that constant variance. This is a stated rule for the boundary, not a refusal or a substitute model.
- **Reported.** Per position: μ, ω, α, β, α + β, the **unconditional variance ω / (1 − α − β)** and its annual volatility, the starting volatility, the half-life ln 0.5 / ln(α + β), the log-likelihood, and flags when α + β sits at the bound or α is 0. Also the correlation matrix.
- **Simulation.** Each path starts at the one-step-ahead variance σ²_(T+1) = ω + α ε²_T + β σ²_T, then follows the recursion.
- **Limitations.** A Gaussian quasi-likelihood, so fat-tailed innovations are not modelled. No leverage effect. Correlations do not move with volatility. A fit at the bound has a large, imprecise unconditional variance. Most of the fixture's positions have no volatility clustering (their returns are i.i.d. by construction), so they come out as the constant-variance case.

#### GARCH(1,1) with dynamic conditional correlation (`dcc_garch`)

- **Model.** Each position's variance follows its own GARCH(1,1), as for `garch`. The standardized residuals z_t are jointly normal with a correlation R_t that moves over time (Engle, 2002): Q_t = (1 − a − b) Q̄ + a z_(t−1) z_(t−1)′ + b Q_(t−1) and R_t = diag(Q_t)^(−½) Q_t diag(Q_t)^(−½). Q̄ is the sample correlation of the residuals. This is the PRD's stochastic correlation: every path carries its own Q, so the correlation of simulated returns changes along the path.
- **Estimator.** Engle's two-step estimator. Step 1 fits each position's GARCH(1,1) exactly as for `garch`. Step 2 maximizes the correlation part of the Gaussian quasi-likelihood, −½ Σ_t (log |R_t| + z_t′ R_t⁻¹ z_t − z_t′ z_t), over a and b by L-BFGS-B in (p = a + b, s = a / p), from (a, b) = (0.02, 0.95), (0.05, 0.90), (0.01, 0.98) and (0.10, 0.80). The box bounds are exactly **a ≥ 0, b ≥ 0 and a + b ≤ 1 − 10⁻⁴**. The recursion is filtered for every element of Q at once, so a fit on 3,000 periods takes about a second.
- **Reported.** The per-position GARCH table, a, b, a + b, the correlation half-life ln 0.5 / ln(a + b), the long-run correlation Q̄, the correlation each path starts from (R at T + 1), the log-likelihood and flags when a is 0 (no dynamics) or a + b sits at the bound.
- **Simulation.** Each path starts at each position's one-step-ahead variance and at Q_(T+1); each period draws z = L e with L L′ = R_t, sets ε = σ z, then updates the variances and Q. With a correlation override ρ, Q̄ has every pair at ρ and each path starts from it.
- **Needs** at least two positions and 250 periods.
- **Validation** (`test_risk_dcc.py`). From 3,000 periods of a simulated DCC process with a = 0.05, b = 0.90 and ρ = 0.5, the estimates fall within 0.025 of a, 0.06 of b and 0.08 of ρ. The per-period correlation across paths varies along a path; a fixed seed reproduces the paths; an override of 0.9 moves the pooled simulated correlation above 0.8.
- **Limitations.** Two-step estimation understates the uncertainty of a and b. One (a, b) drives every pair, and correlations do not respond more to falls than to rises. Gaussian quasi-likelihood.

#### Two-state regime switching (`regime_switching`)

- **Model.** An unobserved state s_t ∈ {calm, turbulent} follows a Markov chain with transition matrix P; r_t ~ N(μ_s, Σ_s) given the state, with full covariances (Hamilton, 1989).
- **Estimator.** EM: the Hamilton filter and Kim's smoother give the smoothed state and transition probabilities (Hamilton, 1990; Kim, 1994), and the M-step updates P, μ_s, Σ_s and the first period's state probabilities. It stops when the log-likelihood changes by at most 10⁻⁹ (1 + |log L|).
- **Initialisation (deterministic).** A period starts in the turbulent state when the 20-period trailing mean of its squared standardized returns, averaged over positions, is above its 80 % quantile; otherwise in the calm state. The states' means and covariances start at those groups' sample moments, P at 0.95 on the diagonal, and the first period's probabilities at ½. The state with the smaller total variance is labelled calm.
- **Reported.** The transition matrix, the stationary probabilities and expected durations 1 / (1 − p_ss), each state's means, annual volatilities, covariance and correlation, its periods' weight, the log-likelihood and the number of iterations.
- **Simulation.** Each path's first state is drawn from the filtered one-step-ahead probabilities P′ ξ_(T|T); it then moves by P.
- **Limitations.** EM finds a local maximum from this start. With many positions and few turbulent periods, the turbulent covariance is poorly estimated. On data with no second regime, the second state collapses and the fit is refused.

#### Merton jump diffusion (`jump_diffusion`)

- **Model.** Per period and position, r = μ + (A z)_i + Σ_(k ≤ N) Y_k with N ~ Poisson(λ) and Y ~ N(μ_J, σ_J²) (Merton, 1976, in discrete time); A Aᵀ = Σ is the diffusion covariance. Jumps are independent across positions and periods. The one-period moments are E r = μ + λ μ_J and Var r = σ² + λ (σ_J² + μ_J²).
- **Estimator: a threshold rule.** A return is a jump when |r − median| > k × 1.4826 MAD, the robust standard deviation; k is `jump_threshold` (default 4). Then λ = flagged periods / T; μ_J and σ_J are the mean and standard deviation (ddof = 0) of the flagged returns less the diffusion mean; μ and Σ are the sample mean and covariance (ddof = 1) of the periods where no position jumped. A position with no flagged return has λ = 0 and no jump size: that is the estimate, not a fallback.
- **Reported.** Per position: the diffusion mean and annual volatility, the jumps detected, λ per period and per year, μ_J and σ_J, and the implied mean and variance beside the sample ones. Also k and the number of periods without a jump.
- **Limitations.** Jumps smaller than k robust standard deviations are missed, and the diffusion's own tail beyond k counts as jumps: at k = 4 a normal diffusion crosses it in about 0.006 % of periods. At most one jump per period is identified. σ_J includes the diffusion noise of the jump periods. With few jumps, the sizes are imprecise. Joint jumps are not modelled, which understates joint crashes.

#### Gaussian and Student t copulas (`gaussian_copula`, `t_copula`)

- **Model.** Each position keeps its empirical distribution; an elliptical copula joins them.
- **Estimator.** The correlation is ρ_ij = sin(π τ_ij / 2) from Kendall's τ-b, which holds for every elliptical copula (Lindskog, McNeil and Schmock). When that matrix is not positive definite, its eigenvalues are floored at 10⁻⁸ and it is rescaled to a unit diagonal; the report flags it. For the t copula (Demarta and McNeil, 2005), ν maximizes the copula pseudo-log-likelihood on u = rank / (T + 1) with that correlation fixed. The search runs over the grid 2.5, 3, 4, 5, 6, 8, 10, 15, 20, 30, 50, 100, then a bounded scalar search between the best point's neighbours, within [2.5, 100]. Both copulas report their pseudo-log-likelihood, and the t copula reports the Gaussian one beside it.
- **Simulation.** u = Φ(A z) for the Gaussian copula; u = t_ν(A z √(ν / W)) with W ~ χ²_ν once per path and period for the t copula. Each position's return is its empirical quantile at u: the k-th smallest historical return, k = ⌈T u⌉.
- **Limitations.** No draw lies outside a position's historical range. The Gaussian copula has no tail dependence; the t copula has one ν for every pair. A ν at a bound of its range is flagged: the data favour a heavier, or a Gaussian, dependence than the range allows. Periods are i.i.d.

#### Validation (`test_risk_lab_m17.py`)

| Check | Data and tolerance |
| --- | --- |
| GARCH parameter recovery | 4,000 periods simulated in the test from ω = 2 × 10⁻⁶, α = 0.08, β = 0.90: α within 0.03, β within 0.04, α + β within 0.02, unconditional variance within 30 % |
| GARCH unconditional variance | Reported as exactly ω / (1 − α − β); a sampler started there keeps E ε² within 3 % over 60 periods × 20,000 paths |
| GARCH stationarity | An integrated process (α + β = 1) is fitted at α + β ≤ 1 − 10⁻⁴ |
| GARCH without clustering | I.i.d. normal returns give α = β = 0, flagged, with the sample's mean squared deviation as the variance |
| Regime recovery | 3,000 periods from a known two-state model: P's diagonal within 0.02 and 0.04, volatilities within 15 %, correlations within 0.1 |
| Regime paths | The simulated states reach the stationary distribution of P within 0.015 |
| Jump closed-form moments | 200,000 draws: mean within 4 standard errors of μ + λ μ_J, variance within 3 % of σ² + λ (σ_J² + μ_J²), third central moment within 10 % of λ (μ_J³ + 3 μ_J σ_J²) |
| Jump recovery | 5,000 periods with λ = 0.02, μ_J = −5 %, σ_J = 1 %, σ = 0.5 %: λ within 25 %, μ_J within 0.4 %, σ_J within 0.3 %, σ within 10 % |
| Copula Kendall's τ | 20,000 draws of both copulas with three correlations: τ within 0.015 of 2/π · arcsin(ρ) |
| t copula recovery | 2,000 periods from ν = 5, ρ = 0.5 with mixed marginals: ν in [3.5, 8], correlations within 0.06 |
| Determinism, refusals | Byte-identical results per seed for every model; 422 for short histories, constant positions, one-position copulas and a non-converging fit |

#### References

Checked against the publishers' or RePEc records, unless stated:

- Bollerslev, T. (1986). Generalized autoregressive conditional heteroskedasticity. *Journal of Econometrics*, 31(3), 307–327.
- Bollerslev, T. (1990). Modelling the coherence in short-run nominal exchange rates: a multivariate generalized ARCH model. *Review of Economics and Statistics*, 72(3), 498–505.
- Hamilton, J. D. (1989). A new approach to the economic analysis of nonstationary time series and the business cycle. *Econometrica*, 57(2), 357–384.
- Hamilton, J. D. (1990). Analysis of time series subject to changes in regime. *Journal of Econometrics*, 45(1–2), 39–70.
- Kim, C.-J. (1994). Dynamic linear models with Markov-switching. *Journal of Econometrics*, 60(1–2), 1–22.
- Merton, R. C. (1976). Option pricing when underlying stock returns are discontinuous. *Journal of Financial Economics*, 3(1–2), 125–144.
- Demarta, S. and McNeil, A. J. (2005). The t copula and related copulas. *International Statistical Review*, 73(1), 111–129.
- Lindskog, F., McNeil, A. and Schmock, U. (2001). Kendall's tau for elliptical distributions. RiskLab preprint, ETH Zurich. **Not checked:** its publication in 2003 in *Credit Risk: Measurement, Evaluation and Management* (Physica-Verlag), as later papers cite it.

Only the bibliographic records and abstracts were checked, not the papers' full text.

## Scenarios

### Hypothetical only

`kind` is `hypothetical` or `historical`. Creating a **historical** scenario returns 422, and nothing is stored:

> Historical scenarios require validated historical data, which this installation does not have. Quanta does not invent historical shock magnitudes or present them as history. Create a hypothetical scenario instead.

The global financial crisis, the euro debt crisis, COVID-19 and 2022 (PRD §7.2 B) need validated historical data first (gap analysis open question 1). The templates at `GET /scenario-templates` are hypothetical, and their source says the magnitudes are illustrative and not calibrated to any period.

### Shocks and units

Shocks are instantaneous and applied simultaneously. An unknown key returns 422; nothing is silently ignored.

| Shock | Unit | Bounds | Applied through |
| --- | --- | --- | --- |
| `equity_market` | Relative return (−0.25 = −25 %) | −1 to 5 | r = beta × shock |
| `interest_rates_bps` | Absolute parallel shift, basis points | −1,000 to 2,000 | r = −D dy + C dy² / 2, where dy = bps / 10,000 |
| `credit_spreads_bps` | Absolute parallel change, basis points | −1,000 to 5,000 | r = −SD ds, where ds = bps / 10,000 (first order) |
| `commodity` | Relative return | −1 to 5 | r = beta_c × shock |
| `fx` | `{currency: change}`: the relative change of that currency's value in the base currency (EUR: −0.10 is a 10 % depreciation) | above −1, at most 5 | The position's currency |
| `volatility` | Multiplier of every volatility | above 0, at most 10 | The stressed parametric VaR only |
| `correlation` | One correlation for every pair of assets | −1 to 1 | The stressed parametric VaR only |
| `market_liquidity` | Relative change of market liquidity | −1 to 1 | Average daily volume × (1 + m), in a report's liquidity section (M12); not part of the repricing |

`constraints` hold the liquidity assumptions. The scenario repricing never applies them; a report's [liquidity section](#liquidity-m12) does, when its configuration asks for one (M12). Otherwise they are listed as not modelled.

| Constraint | Unit | Bounds | Applied through |
| --- | --- | --- | --- |
| `max_participation_rate` | Share of average daily volume traded per day | above 0, at most 1 | Replaces the report's participation rate |
| `liquidation_horizon_days` | Trading days | 1 to 250 | Positions that need longer are listed with what remains unsold |
| `spread_multiplier` (M12) | Multiplier of relative spreads, mean and volatility | above 0, at most 50 | Spread costs and LVaR |
| `adv_multiplier` (M12) | Multiplier of average daily volume | above 0, at most 10 | Days to liquidate and impact |

The shock `market_liquidity` = m sets the volume multiplier to 1 + m (−0.6 leaves 40 % of the volume) when `adv_multiplier` is not given. Giving both returns 422.

`dependencies` (`{shock, depends_on, note}`, naming shocks of the scenario) record the author's assumptions. M11 applies the shocks as given and never derives one from another.

### Valuation

For each position:

- **Local return.** r_local = beta × equity + (−D dy + C dy²/2) + (−SD ds) + beta_c × commodity. The terms add up without cross terms.
- **Currency.** r_fx is the shock to the position's currency, or 0 for the base currency.
- **Return and P&L.** The base-currency return is (1 + r_local)(1 + r_fx) − 1, and the P&L is MV × that return.
- **Attribution.** Each local factor gets MV × its term, `fx` gets MV × r_fx, and `fx_cross` gets MV × r_local × r_fx. The attributions sum exactly to the total.
- **Cash** in the base currency is not shocked.

Worked example (`test_scenario_pnl_matches_hand_computed_sensitivities`). The shocks are equity −25 %, rates +150 bp, spreads +300 bp, commodity −10 %, EUR −10 %, volatility × 2 and liquidity −60 %, so dy = 0.015 and ds = 0.03:

| Position | MV | Arithmetic | P&L |
| --- | --- | --- | --- |
| Equity, beta 1.2 | 100,000 | 1.2 × −0.25 = −0.30 | −30,000 |
| Bond, D 6, C 50 | 200,000 | −6 × 0.015 + ½ × 50 × 0.015² = −0.084375 | −16,875 |
| Credit, D 4, C 20, SD 4 | 100,000 | −0.05775 (rates) − 0.12 (spread) | −17,775 |
| Euro equity, beta 0.9 | 110,000 | (1 − 0.225)(1 − 0.10) − 1 = −0.3025: equity −24,750, fx −11,000, cross +2,475 | −33,275 |
| Commodity, default beta 1 | 50,000 | −0.10 | −5,000 |
| Euro deposit | 55,000 | −0.10 | −5,500 |
| **Total** | 615,000 | | **−108,425** |

The volatility shock moves no price, because M11 has no option positions. Liquidity is listed under `not_modelled`, unless the report computes a liquidity section; then it is listed under the scenario's `liquidity`, with the reason that it was applied there.

### Stressed VaR

When a scenario has `volatility` or `correlation`, the report adds the parametric normal VaR and ES before and after the shock:

- every volatility is multiplied by the multiplier;
- every pairwise correlation is set to ρ, which needs ρ ≥ −1/(n − 1), else 422;
- the means are unchanged.

### Monte Carlo under the scenario

When a report has both a scenario and the Monte Carlo method, `results.scenario.monte_carlo` reruns the Monte Carlo under the scenario's shocks, with the same model and seed:

- **Volatility** m scales every return's deviation from the sample mean, r′ = μ + m (r − μ), before the model is estimated. For the normal model this multiplies the covariance by m² exactly; the fitted models are estimated on the scaled history.
- **Correlation** ρ is the Monte Carlo correlation override, for the parametric and fitted models. The bootstrap models resample whole historical rows, so it is recorded as not applied.
- **With the instant shock.** `var_with_shock` and `es_with_shock` add the scenario's instantaneous loss (as a fraction of NAV) to the stressed VaR and ES. The horizon returns then act on the pre-shock weights: a first-order approximation, stated in the result's `method`.

Each row also gives the base run's VaR and ES at the same confidence. Engine `quanta-risk/m22` adds this, and the counterparty rerun below; reports from earlier engines do not have them.

### What each scenario result records

This is PRD §7.2 B's list:

- the shock assumptions with their units;
- the affected factors (those with a non-zero attribution);
- the source;
- the methodology: the engine's formulas plus the author's text;
- the valuation assumptions;
- the losses: total, by factor and by position, with the sensitivities used and which were defaults;
- the stressed VaR;
- `not_modelled`, notes and limitations; with a liquidity section, the liquidity items move to `liquidity`;
- currency shocks that matched no exposure.

### The PRD's "Severe Liquidity Shock"

The template `severe_liquidity_shock` is the PRD §7.2 G example: equity −25 %, volatility × 2, rates +150 bp, spreads +300 bp, market liquidity −60 %, participation 10 % and a 5-day liquidation. It is covered in four parts:

- **Repriced:** equity, rates and spreads.
- **Stressed VaR only:** the volatility multiplier.
- **Liquidity section (M12), when the report asks for one:** volume × 0.4, participation 10 %, the 5-day horizon, and the volatility × 2 in the impact model and the liquidation-period VaR. On the fixture with its synthetic liquidity inputs, the corporate bond needs 2,000 / (0.1 × 0.4 × 2,000) = 25 days and the euro equity 2,500 / (0.1 × 0.4 × 8,000) = 7.8 days, so both are listed beyond the horizon.
- **Otherwise not modelled:** without a liquidity section, liquidity and the two constraints are listed under `not_modelled`. The scenario losses never include a liquidation cost.

## Factor risk (M12)

PRD §7.2 D. `factors.analyse` regresses the portfolio's daily excess return y_t = Σ_i w_i r_i,t − r_f on factor returns with `econometrics.factor_model`'s estimator: OLS on [1, factors] with Newey–West standard errors and lags ⌊4 (n / 100)^(2/9)⌋. The estimator was moved into `econometrics._regress` and is shared; `factor_model`'s output is unchanged unless a request sets `decomposition: true`, which adds a `decomposition` key (`test_factor_model_is_unchanged_unless_the_decomposition_is_asked_for`).

**Factor data is synthetic or supplied by the owner.** No real factor returns, vendor or network access are used.

| Factor | Daily volatility | Loading on the standardized market |
| --- | --- | --- |
| `SYN-MARKET` | 1 % (Student t, 4 degrees of freedom) | The fixture portfolio's own equity market factor |
| `SYN-SIZE` | 0.50 % | 0.2 |
| `SYN-VALUE` | 0.45 % | −0.1 |
| `SYN-MOMENTUM` | 0.60 % | 0 |
| `SYN-QUALITY` | 0.35 % | −0.2 |
| `SYN-LOWVOL` | 0.40 % | −0.4 |
| `SYN-PROFITABILITY` | 0.30 % | −0.1 |
| `SYN-INVESTMENT` | 0.30 % | −0.1 |

- **Names.** They follow the PRD list (market, size, value, momentum, quality, low volatility, profitability, investment) but are made up. They are **not Fama–French factors or any other real dataset**, and every section says so in its `label`.
- **Construction.** `SYN-MARKET` is `fixtures.market_factor(seed)`, the first draw of the fixture history for the same seed. So the fixture portfolio and the factors tell one story: the growth equity's planted beta of 1.2 is recovered (`test_the_synthetic_market_factor_is_the_fixture_market_factor`). Each style factor j is vol_j (c_j m_t / 0.01 + √(1 − c_j²) u_j,t), with u_t ~ N(0, R), R a fixed correlation matrix of the style parts, drawn from `SeedSequence([seed, 101])`. The seed is `factors.seed` (default 11).
- **Relevance.** The seven style factors are unrelated to every portfolio. When the factors explain under 10 % of the variance, the report warns and suggests custom factors.
- **Custom factors.** `factors.custom` takes up to 10 series `{name, description, returns}`, one simple return per history period (422 otherwise). Their names may not reuse the synthetic names. Their label says they were supplied by the owner and are not verified.
- **Selection.** `factors.include` picks synthetic factors (default all eight); `[]` with custom factors uses only those.

### Estimated exposures, ex-ante risk and realized attribution

The section keeps the three apart, as the PRD asks.

| Key | Content |
| --- | --- |
| `estimated_exposures` | Alpha and each b_k with its Newey–West standard error, t statistic, p value and 95 % interval; R², adjusted R², HAC lags and condition number |
| `ex_ante_risk` | The decomposition below, with the factor covariance and concentration |
| `realized_attribution` | The past returns split by factor, in-sample |
| `rolling_exposures` | Exposures over moving windows |
| `position_exposures` | Each position's exposures and standard errors, and their reconciliation |

**Risk decomposition.** With Σ_f the sample covariance of the factors and σ_ε² the residual variance, both with ddof = 1:

- σ_p² = bᵀ Σ_f b + σ_ε². This equals the sample variance of y exactly, because OLS residuals have mean zero and are orthogonal to the factors (`test_factor_contributions_sum_to_the_total_variance_and_volatility`).
- Factor k contributes b_k (Σ_f b)_k to the variance and, by Euler, b_k (Σ_f b)_k / σ_p to the volatility. The residual contributes σ_ε² and σ_ε² / σ_p. The contributions sum to the totals, and the systematic share equals R².
- A contribution can be negative: that factor hedges the others.
- Volatilities are annualized by √252. `residual_variance_unbiased` gives RSS / (n − k) for reference; it is not used in the identity.
- **Factor concentration** is the Herfindahl–Hirschman index of the absolute contribution shares |c_k| / Σ_j |c_j| over the factors (the residual left out), with the effective number 1 / HHI and the largest factor.

**Realized attribution.** Each period, r_t = r_f + α + Σ_k b_k f_k,t + e_t exactly. The section sums each term over the history (arithmetic, not compounded) and gives a downsampled cumulative path; the terms add up to the sum of the portfolio's returns. The exposures are estimated on the same periods, so this explains the past; it is not a forecast and not the ex-ante risk.

**Rolling exposures.** OLS point estimates, without standard errors, over windows of `rolling_window` periods (default 126) ending every `rolling_step` periods (default 21), the last at the last period. There are at most 120 windows; the step is widened to stay within that, and the section reports the step used.

**Positions.** Each position's series is regressed on the same factors. OLS slopes are linear in the dependent series, so Σ_i w_i b_i,k = b_p,k; the section reports the largest difference.

**Limits.** A history needs at least K + 10 periods for K factors. Estimates are in-sample, assume a stable model and carry estimation error.

## Liquidity (M12)

PRD §7.2 E. `liquidity.analyse` takes inputs per position id in `config.liquidity.positions`, or `{"fixture": true}` for the synthetic fixture's inputs.

| Input | Unit | Bounds |
| --- | --- | --- |
| `adv` | Average daily volume, units of the instrument | above 0 |
| `spread` | Mean relative spread μ_s = (ask − bid) / mid | 0 to 1 |
| `spread_std` | Its standard deviation σ_s (default 0) | 0 to 1 |
| `volatility` | Daily return volatility for the impact model; default the history's (ddof = 1) | above 0, at most 1 |
| `book` | Optional visible depth: `{price_scale, bids, asks}`, best first, integer prices, at most 500 levels a side | |

| Parameter | Default | Meaning |
| --- | --- | --- |
| `participation` | 0.1 | ρ, the share of ADV traded per day |
| `spread_multiple` | 3.0 | a, the multiple of σ_s in the spread cost |
| `impact_coefficient` | 1.0 | Y, the square-root law's coefficient |
| `use_book` | true | Walk a supplied book instead of the parametric cost |

### Formulas

**Exogenous spread cost and LVaR** (Bangia, Diebold, Schuermann and Stroughair). Liquidating at the bid, or buying back at the ask, costs half the spread:

- COL_i = ½ |MV_i| (μ_s,i + a σ_s,i), with relative spreads;
- LVaR = VaR + Σ_i COL_i, for every VaR method the report computed, Monte Carlo included, at every α.

The paper chooses a so the spread term covers roughly 99 % of outcomes. Because spreads are far from normal, it finds a between 2.0 and 4.5 empirically, depending on the instrument. The default here is **a = 3**, inside that range. The same a applies at every confidence level, so LVaR − VaR does not change with α.

Citation: A. Bangia, F. X. Diebold, T. Schuermann and J. D. Stroughair, "Modeling Liquidity Risk, with Implications for Traditional Market Risk Measurement and Management", in *Risk Management: The State of the Art*, The New York University Salomon Center Series on Financial Markets and Institutions, Springer US (Kluwer Academic), Boston, pp. 3–13, doi:10.1007/978-1-4615-0791-8_1. Crossref dates the volume 2001 and library catalogues 2002. The paper first appeared as NYU Stern Finance working paper FIN-99-062 and Wharton Financial Institutions Center working paper 99-06 (1998–99), which states the formula and the range of a.

**Time to liquidate.** D_i = |q_i| / (ρ ADV_i) trading days. A position sized by weight without a price has no quantity, so its days and impact are not assessed.

**Market impact.** By the square-root law, the cost is a fraction Y σ_i √(|q_i| / ADV_i) of |MV_i|, with σ_i daily. Y = 1 is an order-of-magnitude choice, not a calibration. Spread over D days, with volatility σ √D and volume ADV × D, the law gives the same figure: it depends on the size traded, not on the schedule. See, for example, B. Tóth, Y. Lempérière, C. Deremble, J. de Lataillade, J. Kockelkoren and J.-P. Bouchaud (2011), "Anomalous Price Impact and the Critical Nature of Liquidity in Financial Markets", *Physical Review X* 1, 021006.

**Book walk.** When a position's inputs carry a book and `use_book` is true, the cost of liquidating at once is the walk of the visible depth from the mid. A long position sells into the bids, a short one buys back from the asks:

cost = Σ_j x_j |mid − p_j| / price_scale, in the position's currency, times its `fx_rate`.

- It replaces the spread and impact model for that position.
- If the depth runs out, the unfilled quantity is reported, nothing beyond the last level is extrapolated, and the position falls back to the parametric model with a warning.
- **From M9.** `liquidity.book_levels(book.depth(public=True), price_scale)` turns an M9 `Book`'s L2 view into a snapshot. Only visible quantity is used: hidden orders and iceberg reserves are invisible to a liquidating trader. The domain does not import the engine; the caller passes the levels.
- Worked example (`test_walking_a_hand_built_m9_book_gives_the_hand_computed_cost`): bids 100 at 99.98, 200 at 99.95 and 500 at 99.90, asks 150 at 100.02 and 300 at 100.06, in cents (`price_scale` 100), and a hidden bid at 99.99 that the walk ignores. The mid is 100.00. Selling 250 costs 100 × 0.02 + 150 × 0.05 = 9.50; buying back 200 costs 150 × 0.02 + 50 × 0.06 = 6.00.

**Liquidation-period VaR.** Each position is sold in equal daily slices at the participation cap. On day t it still holds max(0, 1 − (t − 1) / D_i) of its value, for t = 1 … ⌈max D⌉. With the history's daily mean μ and covariance Σ, and days taken as independent, the P&L over the schedule is normal:

- mean Σ_t x_tᵀ μ and variance Σ_t x_tᵀ Σ x_t;
- VaR = −mean + z_α σ and ES = −mean + σ φ(z_α) / (1 − α).

When every position is sold within a day, this is the one-day parametric VaR. It needs a history and every position assessed, and at most 2,520 days. **It follows the liquidation schedule, not `horizon_days`**, whereas LVaR adds the spread cost to each method's VaR over `horizon_days`: with h = 10 the two describe different periods.

**Expected liquidation cost** = Σ_i (½ |MV_i| μ_s,i + impact_i), or the book walk.

**Liquidation-adjusted loss** at α = liquidation-period VaR + Σ_i (COL_i + impact_i), or the book walk in place of COL_i + impact_i.

Worked example (`test_bangia_lvar_on_a_small_portfolio_by_hand`):

| Position | MV | μ_s | σ_s | COL (a = 3) |
| --- | --- | --- | --- | --- |
| A | 1,000,000 | 0.002 | 0.001 | ½ × 1,000,000 × 0.005 = 2,500 |
| B (short) | −500,000 | 0.004 | 0.002 | ½ × 500,000 × 0.010 = 2,500 |

With a VaR of 30,000, LVaR = 35,000.

**Commission.** `liquidity.commission_bps` c charges c / 10,000 × |MV_i| per assessed position on top of the spread and impact cost, or the book walk. It adds to the expected cost and the liquidation-adjusted loss, not to the Bangia LVaR, which is the spread term alone. Unset, no commission is charged and the configuration is stored without the key, so earlier digests hold. A also has ADV 200,000 and volatility 2 %, so at ρ = 0.1 it needs 10,000 / 20,000 = 0.5 days, and its impact is 0.02 × √0.05 × 1,000,000 ≈ 4,472.

### From a stored market simulation

`config.liquidity.simulation = {simulation_id, positions, snapshot?}` takes the spreads and depth of the named positions from a stored M10 market simulation of the owner. Another owner's simulation, or an unknown id, returns 404.

- **Which snapshots.** Only continuous-trading snapshots with a bid and an ask are usable. Call-phase snapshots hold the auction's orders, which may cross.
- **Spreads.** μ_s and σ_s are the mean and the sample standard deviation (ddof = 1) of (ask − bid) / mid over every usable snapshot. σ_s is 0 for one snapshot.
- **Depth.** The book is the named `snapshot` (an index into the stored snapshots), else the last usable one. A named snapshot that is out of range, or not usable, returns 422. Only visible quantity is stored, so only visible quantity is walked.
- **Valuation.** The simulated price level is not the position's, so the walk is valued relative to the simulated mid: cost = (Σ_j x_j |mid − p_j|) / (q × mid) × |MV_i|. Its `book.valuation` is `relative_to_simulated_mid`. A book pasted by the owner keeps `position_currency` (cost × `fx_rate`).
- **ADV and volatility are not taken from the simulation.** One simulated session is not a day's volume. They come from the fixture's or the owner's inputs for that position. A mapped position with neither returns 422, naming the missing ADV.
- **Recorded and labelled.** `inputs.simulation` records the simulation's id, seed, result and stored digests, configuration digest, model and book-rule versions, and the snapshot (index, `time_ms`, phase, and whether it was named or the last usable one). It also records the price scale, the positions, the spread figures and the number of snapshots they used, with `simulated: true` and the simulator's label. The section's `label` says which positions' depth and spreads are simulated, and each such position has `input_source: "market_simulation"`. The report's provenance and its artifact repeat the record. The stored simulation is content-addressed and verified on read, so the same simulation and snapshot always give the same section.
- **The fixture path is unchanged.** A configuration without `simulation` is stored without the key, so its digest is the same as before (`test_the_fixture_path_is_unchanged`).

**Coverage.** A position without inputs is listed under `coverage.not_assessed`, with the reason. Its cost is unknown, not zero: the totals cover only the assessed share of gross exposure, the report warns, and the liquidation-period VaR is unavailable.

### Liquidity deterioration

When the report's scenario has `market_liquidity` or any constraint, the section adds `stressed`:

- spreads (μ_s and σ_s) × `spread_multiplier`;
- ADV × `adv_multiplier`, else × (1 + `market_liquidity`);
- `max_participation_rate` replaces ρ;
- the scenario's `volatility` multiplies the impact volatility, and the liquidation-period VaR uses the stressed covariance of the stressed VaR;
- the stressed LVaR adds the stressed spread cost to the stressed parametric VaR;
- positions that need more than `liquidation_horizon_days` are listed in `beyond_horizon`, with the quantity and value left after the horizon and the participation they would need (`feasible` when at most 100 %). **No volume** (m = −1) means a position cannot be liquidated at any participation rate. Its row has `liquidatable: false`, a reason, and null days to liquidate, impact and costs. It is listed in `beyond_horizon` as not feasible, and the liquidation-period VaR is unavailable. No figure is ever infinite. `adv_multiplier` must be above 0 (422 otherwise).

The book snapshot describes today's depth, so stressed costs use the parametric model. The multipliers are hypothetical, not calibrated to any period.

**Limits.** Inputs are synthetic or owner-supplied, not market data. LVaR adds the spread cost to VaR without modelling the dependence of spreads and prices. Y is not calibrated. Impact is temporary only, with no decay and no interaction between positions.

## Counterparty exposure (M12)

PRD §7.2 F. **A simplified educational model, labelled as such in every section: not a production valuation, exposure or CVA framework, and not a regulatory figure.** Inputs are in `config.counterparty`: counterparties, netting sets and trades, or `{"fixture": true}` for the synthetic fixture (three made-up counterparties and four netting sets, labelled).

| Input | Unit |
| --- | --- |
| Counterparty `credit_spread_bps`, `recovery` | Basis points; a fraction (default 0.4) |
| Trade `value` | Today's mark-to-market in the base currency; positive means the counterparty owes us |
| Trade `volatility` | Annual standard deviation of the value, base currency |
| Trade `maturity_years`, `profile` | Years (at most 30); `bullet` or `amortising` |
| Trade `factor`, `direction` | The synthetic risk factor that drives it, and ±1 |
| Collateral `threshold` H, `minimum_transfer_amount` MTA, `independent_amount` IA, `held` | Base currency |
| Collateral `margin_period_of_risk_days` | Trading days (default 10, at most one time step) |

| Setting | Default |
| --- | --- |
| `simulations` | 2,000 (100 to 20,000) |
| `steps_per_year` | 12 (4 to 52) |
| `pfe_quantile` | 0.95 |
| `factor_correlation` | 0, one correlation between all factors |
| `discount_rate` | 0.03 |
| `wrong_way` | `{tail: 0.1, spread_multiplier: 1}` |
| `funding` | absent: no FVA. `{spread_bps: s_f}`, 0 to 2,000, asks for the [simplified FVA](#fva-simplified) |

**Trade value.** V_j(t) = A_j(t) (V_j + d_j s_j W_f(t)) up to its maturity T_j and 0 after it. W_f is a standard Brownian motion of the trade's factor, d_j = ±1, and A_j = 1 for a bullet or (T_j − t) / T_j for an amortising trade.

**Netting and collateral.**

- **With netting**, V(t) = Σ_j V_j(t) and E(t) = max(V(t) − C(t), 0).
- **Without netting**, E(t) = Σ_j max(V_j(t), 0). A collateral agreement needs netting, so it is refused here.
- **Collateral** is one way: the counterparty posts, we do not. C(t) = IA + VM(V(t − δ)), where δ is the margin period of risk and VM(v) = max(v − H, 0) when that is at least the MTA, else 0.
- **Today.** Collateral is `held`, or IA + VM(V(0)) when `held` is not given. The current exposure is CE = max(V(0) − C(0), 0) with netting, and Σ_j max(V_j(0), 0) without.

Worked example (`test_netting_and_collateral_reduce_exposure_by_hand`): trades of +100, −40 and +30.

| Case | Exposure |
| --- | --- |
| Without netting | 100 + 30 = 130 |
| With netting | 90; the netting benefit is 40 |
| H = 20, MTA = 5 | 70 is called, so 90 − 70 = 20 |
| H = 88, MTA = 5 | The call of 2 is below the MTA: 90 |
| H = 20, MTA = 5, IA = 10 | 90 − 80 = 10 |
| `held` = 100 | 0 |

**Profiles.** Paths are seeded with `SeedSequence([seed, 2])` on the grid t_i = i / `steps_per_year` up to the longest maturity (at most 600 points). W at t_i − δ is drawn from the Brownian bridge between t_(i−1) and t_i, so the margin lag is exact on every path.

- **EE(t)** is the mean of E(t).
- **PFE(t)** is its q-quantile by the lab's counting rule: the k-th largest, k = ⌈n(1 − q)⌉.
- **EPE** is the time average of EE over the netting set's life.
- **Effective EE** is EE made non-decreasing; **effective EPE** is its average over the first year.

A counterparty's exposure is the sum over its netting sets, path by path: separate netting sets do not net. Checks: with one uncollateralized trade, EE(t) = σ√t φ(d) + V Φ(d), d = V / (σ√t), within simulation error (`test_expected_exposure_matches_its_closed_form`); and the same seed gives the same profiles.

**CVA (simplified, unilateral).** CVA = (1 − R) Σ_i EE(t_i) (PD(t_i) − PD(t_(i−1))) DF(t_i), with:

- a flat hazard rate λ = s / (1 − R) from the credit spread s;
- PD(t) = 1 − e^(−λt);
- DF(t) = e^(−rt).

`test_cva_matches_the_hand_summed_formula_over_three_periods` sums it by hand for EE = 100, 80 and 50 at 1, 2 and 3 years, s = 200 bp, R = 0.4 and r = 3 %.

**Wrong-way risk: a scenario, not a model.** It assumes the counterparty defaults only in the paths where its exposure is in the worst `tail` share at each date (EE becomes the mean of the k = ⌈n × tail⌉ largest exposures), with its spread × `spread_multiplier`. It bounds how much adverse dependence could matter; it does not estimate it.

**Concentration.** Shares of total EPE and of current exposure by counterparty, with the Herfindahl–Hirschman index, the effective number and the largest counterparty.

### Under the scenario

When a report has a scenario, `results.counterparty.scenario` recomputes the section with the same seed, so the Brownian paths are the same and the change is the shocks' alone:

| Shock | Applied as |
| --- | --- |
| `credit_spreads_bps` | added to every counterparty's credit spread, floored at 0 bp |
| `volatility` | multiplies every trade's value volatility |
| `correlation` | the factors' shared correlation (refused, and recorded, when impossible for the number of factors or when there is one factor) |
| `interest_rates_bps` | added to the flat discount rate, when it stays within −5 % to 20 % |

Equity, commodity, FX and liquidity shocks are recorded as not applied: trade values are stated, not priced from market factors. The result gives each counterparty's spread, EPE, peak PFE and CVA with their changes, and the totals and their changes. A scenario that moves nothing in this model is reported as not applied.

### FVA (simplified)

PRD §7.2 F. **A simplified educational model, not a production valuation**, labelled so in the section's `fva.model` and on the Counterparty tab. It is computed only when `funding.spread_bps` is given; otherwise `fva` is `{"status": "not requested"}` and the configuration leaves `funding` out, so its digest does not change. It uses the same paths as the exposure, so it changes no EE, EPE, PFE or CVA.

- **Negative exposure.** NE(t) = max(C(t) − V(t), 0) with netting and Σ_j max(−V_j(t), 0) without: the negative part of the quantity whose positive part is E(t). ENE(t) is its mean; per counterparty, its netting sets' NE add up path by path, as E does.
- **Funding cost and benefit.** With one flat funding spread s_f for borrowing and lending, the grid step Δt = 1 / `steps_per_year` and DF(t) = e^(−rt):
  - FCA = s_f Σ_i EE(t_i) Δt DF(t_i), the cost of funding the positive exposure;
  - FBA = s_f Σ_i ENE(t_i) Δt DF(t_i), the benefit of the negative exposure.
- **FVA = FBA − FCA**, an adjustment to value: **negative is a net funding cost**. With no negative exposure it is −s_f Σ_i EE(t_i) Δt DF(t_i). CVA is stated as a positive charge, so the two signs differ; the tab says so.
- **Outputs.** Per counterparty, `fva` with `fca`, `fba`, `fva`, the spread and the terms (t, EE, ENE, Δt, DF), and ENE in its profile; `totals.fca`, `fba` and `fva`; the comparison headline `counterparty.fva`.
- **Checks.** `test_fva_matches_a_hand_computed_case`: EE = 100, 80, 50 and ENE = 20, 30, 10 at 1, 2 and 3 years, Δt = 1, s_f = 100 bp, r = 3 %, give FCA = 0.01 (97.0446 + 75.3412 + 45.6966) = 2.180823, FBA = 0.01 (19.4089 + 28.2529 + 9.1393) = 0.568012 and FVA = −1.612811. `test_expected_negative_exposure_matches_its_closed_form`: for one uncollateralized trade, ENE(t) = σ√t φ(d) − V Φ(−d), d = V / (σ√t), within simulation error.
- **Limitations.** No survival weighting of either party, no funding curve or separate borrowing and lending spreads, and no collateral funding policy (posted collateral, rehypothecation, margin funding). The FBA overlaps with a DVA, which is not computed.

**Limits.**

| Limit | Value |
| --- | --- |
| Counterparties, netting sets | 20 each |
| Trades | 50 per netting set, 200 in all |
| Grid points | 600 |
| Path values (simulations × points × (trades × (1 + distinct margin lags) + factors)) | 50,000,000; 422 beyond |

In development, the largest admissible simulations took about 0.5 s: 20,000 paths on a 600-point grid with a collateralized trade, or 20,000 paths over 20 collateralized netting sets of 20 counterparties. The factor section on 50 positions, 1,200 periods and 18 factors, with 120 rolling windows, took under 0.1 s; a liquidity section with a 2,500-day schedule took under 0.05 s.

Other limits: no term structure or option pricing, no settlement risk, no two-way margin, no haircuts, flat hazard and discount rates, CVA without DVA, and a flat-spread FVA only.

## Reports

`POST /reports` takes `{portfolio_id, scenario_id?, run_id?, config}`.

- **`run_id`** links the report to a completed research run of the same owner: 404 for another owner's, 409 for a run that is not completed.
- **The link is metadata.** It sits beside `config`, not in it, so it changes neither the configuration digest nor any figure.
- **Lineage.** The run appears in the report's `run` and `provenance.run`, with its id, number, experiment id and title, and status. The report then belongs to the run's lineage: `GET /reports?run_id=` lists the reports linked to a run, and `artifacts.linked_to_run` returns the run's own artifacts plus those whose provenance names it.

| `config` field | Default | Meaning |
| --- | --- | --- |
| `confidence` | `[0.95, 0.99]` | One to five levels from 0.8 to 0.999, stored sorted |
| `horizon_days` | 1 | 1 to 252 |
| `methods` | All five | `historical`, `parametric`, `cornish_fisher`, `student_t`, `monte_carlo`; stored in that order |
| `dof` | 5 | Student t degrees of freedom, above 2 and at most 100 |
| `monte_carlo` | `{model: "normal", simulations: 5000, block_length: null, correlation: null, ci_resamples: 200, ci_level: 0.9}`; `jump_threshold` only when set | See [Monte Carlo](#monte-carlo) |
| `limits` | `{loss: null, drawdown: null}` | Fractions of NAV, for breach probabilities |
| `seed` | 7 | 0 to 2³² − 1 |
| `factors` (M12) | absent | The [factor section](#factor-risk-m12); `{}` asks for it with its defaults |
| `liquidity` (M12) | absent | The [liquidity section](#liquidity-m12) |
| `counterparty` (M12) | absent | The [counterparty section](#counterparty-exposure-m12) |

Unknown fields get 422. **An absent M12 section is left out of the stored configuration**, so a configuration without them has the same digest as before M12 (`test_an_m11_configuration_keeps_its_digest`), and comparisons with M11 reports still find the same configuration. So are an unset `monte_carlo.jump_threshold` and `counterparty.funding` (`report.OPTIONAL`).

**Stored row (`riskreport`).**

- `config`: the full configuration with defaults applied.
- `config_sha256`: the SHA-256 of its canonical JSON (sorted keys, no spaces; `provenance.digest`).
- **No non-finite numbers.** Before a report is stored, its results and methodology go through `report.clean`, which turns NaN and infinities into null. A strict JSON check (`allow_nan=False`) then refuses anything left, so nothing non-finite is ever stored or returned (`test_a_non_finite_result_is_stored_and_returned_as_null`).
- `seed`.
- `results`.
- `methodology`: the formulas, estimation, conventions and limitations.
- `provenance`:
  - the portfolio: id, name, `sha256`, `synthetic`, label, source and links;
  - the scenario: id, name, kind and `sha256`;
  - the configuration digest and the seed;
  - the engine version (`quanta-risk/m17.1`; earlier reports say `quanta-risk/m12.1` or `quanta-risk/m11.1`. M17 added the fitted Monte Carlo models and FVA and changed the counterparty methodology text, so a rerun of an older report differs from it);
  - the code revision and its source;
  - the Python, NumPy and SciPy versions;
  - the linked research run (`run`), and the simulated book (`simulation`), each null when there is none.
- **An artifact (M1).** Every report stored from now on is registered in the same commit as an `artifact` row:
  - kind and producer kind `risk_report`, `producer_id` the report id;
  - `storage_ref` `riskreport:<id>`, because the report is kept inline on its row;
  - `sha256` and `size` over the canonical JSON of `{config, results, methodology}`. That is what the report computed, so a reproduced report has the same digest whatever run it is linked to;
  - `provenance` holding `report_id`, `run_id`, `experiment_id` and `run_number` (null when not linked), the portfolio (id, name, digest, synthetic) and scenario (id, name, kind, digest), and `config_sha256`;
  - `seeds`: the report's, the Monte Carlo seed and the interval generator's `[seed, 1]` when used, `factors.seed`, the counterparty seed and the simulation's seed;
  - a methodology summary: engine, methods, Monte Carlo model, paths, correlation and ρ, sections, liquidity input source, and the methodology's digest;
  - the simulated book's record, and the code revision with its source.

  The full report returns `artifact` (id, kind, digest, size, media type, storage reference). Deleting a report deletes its artifact. Reports stored before this change have none, and none is registered for them.

**Results.**

- `nature` and `disclaimer`.
- `synthetic` and `label`, from the portfolio.
- `conventions`.
- `portfolio`: NAV, exposures, concentration and positions.
- `performance`: the portfolio and each position.
- `var`: per method, a row per α with fractions and amounts. The parametric method adds component VaR and ES; the historical method adds standalone figures.
- `monte_carlo`.
- `scenario`.
- `factors`, `liquidity` and `counterparty` (M12): each `{"status": "not requested"}` unless the configuration asks for it. A computed section carries `nature: "simulated_hypothetical"`, its data `label`, and its own `methodology`, `assumptions` and `limitations`.
- `warnings`.

**Execution: a lab job, with hard limits.** M11 computed a report in the request. Since build-queue item 9, a report is a lab job (`labjob`, migration 0011), separate from the research queue so it never blocks a research run. The create waits up to `wait` seconds and answers 201 with the report, or 202 with the job. The job can be cancelled; Monte Carlo stops between steps and bootstrap resamples. Deadlines, caps and the jobs API are in [LABS_OPERATIONS.md](LABS_OPERATIONS.md#lab-jobs). The rate limit is 30 creations a minute per owner, shared by portfolios, scenarios and reports.

**Comparison.**

- `GET /reports/compare?ids=a&ids=b` takes two to five of the owner's reports.
- `same` says whether they share the portfolio (by digest), the scenario (by digest) and the configuration (by `config_sha256`).
- `rows` lines up every headline figure: VaR and ES per method and α, Monte Carlo loss probability and mean drawdown, volatility, maximum drawdown, Sharpe, Sortino, exposures, and scenario P&L.
- M12 adds the systematic share, factor volatility and R²; the expected liquidation cost, spread cost, longest time to liquidate, LVaR per method and α and the liquidation-adjusted loss per α; and the counterparty current exposure, EPE, CVA and wrong-way CVA, and FVA when it was requested.

## The synthetic fixture

`fixtures.portfolio(seed=11)` is a pure function of its seed: "Synthetic multi-asset portfolio (seed 11)".

| Id | Class | Currency | Size | Sensitivities |
| --- | --- | --- | --- | --- |
| `SYN-EQ-GROWTH` | equity | USD | 4,000 × 125 | beta 1.2 |
| `SYN-EQ-VALUE` | equity | USD | 10,000 × 30 | beta 0.8 |
| `SYN-EQ-SHORT` | equity | USD | −2,000 × 50 (short) | beta 1.0 |
| `SYN-GOVT-7Y` | bond | USD | 3,000 × 98.5 | D 6.3, C 48 |
| `SYN-CORP-5Y` | credit | USD | 2,000 × 101.2 | D 4.4, C 23, SD 4.2 |
| `SYN-EQ-EURO` | equity | EUR | 2,500 × 40 at 1.10 USD/EUR | beta 0.9 |
| `SYN-FX-EUR` | fx | EUR | 150,000 × 1 at 1.10 | — |
| `SYN-CMDTY` | commodity | USD | 500 × 80 | commodity beta 1 |

Cash is 60,000 USD, and NAV is 1,572,900 USD.

**Label.** "Synthetic portfolio generated by Quanta from a fixed seed: not real holdings, not market data and not historical. Made-up instruments, prices and exchange rate." There are no real tickers.

**History.** 756 daily returns on a weekday calendar from 2021-01-04; the dates only give a time axis. They come from a seeded factor model whose loadings are the positions' stated sensitivities, so the history and the scenarios tell one story:

| Factor | Daily volatility | Dependence |
| --- | --- | --- |
| Equity market | 1 % | Student t, 4 degrees of freedom |
| Rate changes | 6 bp | Correlation −0.3 with the market |
| Spread changes | 2.5 bp | Correlation −0.5 with the market |
| EUR/USD | 0.5 % | Independent |
| Commodities | 1.5 % | Correlation 0.3 with the market |

Equities add idiosyncratic noise. Bonds earn a small carry. The euro equity compounds its local return with EUR/USD.

## Tables

Revision `0005` adds three tables with no foreign keys, like the data lab's. Their names, `portfolio`, `scenario` and `riskreport`, are the PRD §9.2 shared contracts. The service checks `owner` on every read, and checks the owner of a linked run or dataset when the link is made. Portfolios and scenarios are written once.

| Table | Fields |
| --- | --- |
| `portfolio` | `id`, `owner` (indexed), `name`, `base_currency`, `nav`, `cash`, `positions` (JSON), `history` (JSON, nullable), `synthetic`, `label`, `source`, `run_id`, `dataset_id`, `dataset_version_id`, `sha256`, `created_at` |
| `scenario` | `id`, `owner` (indexed), `name`, `kind`, `shocks` (JSON), `constraints` (JSON), `dependencies` (JSON), `source`, `methodology`, `limitations` (JSON), `sha256`, `created_at` |
| `riskreport` | `id`, `owner` (indexed), `portfolio_id` (indexed), `scenario_id`, `config` (JSON), `config_sha256`, `seed`, `results` (JSON), `methodology` (JSON), `provenance` (JSON), `created_at` |

`scenario.constraints` was stored from M11 so that M12's liquidity work needed no migration. M12 added none: its inputs live in the report configuration (stored in `riskreport.config`) and in `scenario.constraints`.

## HTTP API

All paths start with `/api/v1/risk`. Ownership is the research registry's: the signed-in account or the guest cookie. Another owner's portfolio, scenario or report, or a run or dataset named in a request, returns 404. Responses carry `Cache-Control: no-store`. Per owner, the limits are 100 portfolios, 200 scenarios and 500 reports, and for a guest 20, 40 and 100 (409 beyond). Every route shares the `risk` rate limit of 30 per minute.

**Deletion (M13).** A report, portfolio or scenario can be deleted (204). A portfolio or scenario that a stored report reads is refused with 409, naming the reports: delete those first. Nothing cascades. A portfolio built from a dataset snapshot keeps that dataset from being deleted until the portfolio is deleted. See [LABS_OPERATIONS.md](LABS_OPERATIONS.md#deletion).

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| POST | `/portfolios` | 201 | Positions by quantity or weight, optional history and `run_id` |
| POST | `/portfolios/fixture` | 201, or 200 when already loaded | The synthetic fixture portfolio |
| POST | `/portfolios/from-snapshot` | 201 | Body `{dataset_id, weights?, nav?, name?}` |
| GET | `/portfolios` | 200 | The owner's portfolios, labelled |
| GET | `/portfolios/{id}` | 200 | Positions with weights and sensitivities, exposures, concentration |
| GET | `/scenario-templates` | 200 | Hypothetical templates, including the Severe Liquidity Shock |
| POST | `/scenarios` | 201 | A hypothetical scenario; a historical one gets 422 |
| GET | `/scenarios`, `/scenarios/{id}` | 200 | Scenarios with units and what is not modelled |
| POST | `/reports` | 201 or 202 | Queue a report as a lab job; 201 with the stored report when it ends within `wait` seconds, else 202 with the job; registers it as an artifact; optional `run_id` |
| GET | `/reports?portfolio_id=&run_id=` | 200 | Summaries with headline figures, of one portfolio or linked to one research run (404 for another owner's run) |
| GET | `/runs` | 200 | The owner's completed research runs, newest first (at most 200), which a report can be linked to |
| GET | `/reports/compare?ids=…` | 200 | Two to five reports side by side |
| GET | `/reports/{id}` | 200 | The full report |
| DELETE | `/portfolios/{id}` | 204 | Delete a portfolio; 409 while a report reads it |
| DELETE | `/scenarios/{id}` | 204 | Delete a scenario; 409 while a report reads it |
| DELETE | `/reports/{id}` | 204 | Delete a report |

Invalid bodies, unknown fields or shocks, impossible correlations, oversized simulations and NAVs that are not positive get 422.

## Web interface

M13 added the dashboards of PRD §7.3 at `/risk` (sidebar: Research platform › Risk Management Lab), in `frontend/src/features/risk/`. One page holds a portfolio selector, a report selector and **New report**. The tabs below them show the selected report; the `?portfolio=` and `?report=` query parameters keep the choice across tabs and in links. Every view carries the label "Simulated / hypothetical — not actual performance", the report's disclaimer and each portfolio's data label.

| Tab | Shows |
| --- | --- |
| Portfolio | The owner's portfolios; **Load synthetic fixture**; **Build from snapshot** with a small form that materializes an M4 universe snapshot first when there is none; exposures, allocation by asset class, currency or sector, concentration, FX and positions |
| Risk summary | The sign convention, VaR and ES by method and confidence, with amounts, Monte Carlo intervals and the Cornish–Fisher validity flag; volatility, drawdown and recovery, ratios; component VaR and standalone VaR |
| Factor analysis | Estimated exposures with Newey–West errors, ex-ante share of variance including the residual, realized attribution, rolling exposures |
| Stress testing | A scenario builder that starts from any template and checks the API's bounds and units before saving; saved scenarios with **Use in report**; the selected report's scenario impact by factor and position, stressed VaR and what is not modelled |
| Monte Carlo | Return and loss histograms with the tail beyond the VaR marked, VaR and ES with bootstrap intervals, loss, ruin and limit-breach probabilities, quantiles; for a fitted model, a **Fitted parameters** panel (per-model tables, the estimator and how paths start) with its assumptions, limitations and references |
| Liquidity | LVaR by method, days to liquidate against the horizon, costs and the liquidatable flag per position, liquidation-period VaR, the stressed section and positions beyond the horizon |
| Counterparty | Marked "Simplified educational model": EE, effective EE and PFE profiles per counterparty, CVA and the wrong-way scenario, concentration, netting sets; with a funding spread, FVA beside CVA (FCA, FBA, FVA per counterparty) and ENE in the profile |
| Reports | The portfolio's reports with headline figures; compare two to five (differing figures in bold); export the stored report as JSON, or as a self-contained printable HTML page with the label, figures, methodology and provenance |

**New report.** The composer can:

- link a completed research run (`GET /runs`), marking the portfolio's own run when it has one;
- choose the Monte Carlo model, the four historical ones or the five fitted ones, with the shortest history each fitted model accepts and, for the jump model, its threshold k;
- set the Monte Carlo correlation: sample, or a stressed override ρ, offered for every model but the bootstraps and checked against −1/(n − 1);
- give the counterparty section a funding spread for the simplified FVA (50 bp by default for the fixture; blank for none);
- take the liquidity section's depth and spreads from a stored market simulation (`GET /api/v1/simulator/markets`), naming the snapshot (blank for the last usable one) and the positions it describes.

**Where these show.**

- The Monte Carlo tab shows the correlation as a KPI.
- The Liquidity tab says which positions use a simulated book, from which simulation and snapshot, and marks them in the positions table.
- The Reports tab shows each report's research run, and the selected report's run and artifact.
- The printable HTML names the run, the artifact, the correlation and the simulated book.

VaR and ES keep the server's sign: a positive figure is a loss and a negative one is shown with "(gain)". Percentages and amounts are formatted in the browser only; nothing is rounded before display. The shaping code (VaR display, histogram bins and the tail, scenario and report bodies, comparison keys, the HTML export) is in `features/risk/model/` with unit tests in `risk.test.ts`; the client is tested in `api/client.test.ts`.

## Limits

- **Hypothetical scenarios only.** Historical scenarios wait for validated data (open question 1).
- **M12 sections are simplified and labelled.** Factor data is synthetic or owner-supplied; liquidity inputs are synthetic or owner-supplied; the counterparty model is educational, not a production valuation. Each section states its own assumptions and limitations (above). FVA is a flat-spread educational figure, computed only on request.
- **Fitted Monte Carlo models are fitted to the whole history once.** Their parameters carry estimation error that the bootstrap intervals do not include; stochastic correlation models (PRD §7.2 C) are not offered.
- **Liquidity is not part of the scenario repricing.** A scenario's liquidity shock and constraints are applied only in a report's liquidity section; scenario losses include no liquidation cost.
- **Linear instruments.** There are no options; repricing is first order, plus convexity for rates. Spreads have no convexity term. Local factor terms add without cross terms.
- **Constant weights.** No intra-horizon trading, no costs, no financing; cash earns nothing.
- **Estimation error.** Parameters are full-sample estimates with no decay weighting. Only the Monte Carlo VaR and ES have intervals.
- **Research runs are linked, not converted.** A run stores no positions and only a downsampled curve, so positions are not derived from runs until runs store them. A report's run link records lineage only.
- **A simulated book is one instrument's market.** A stored simulation describes one simulated instrument. Mapping it to a position takes that market's depth (in units) and relative spreads, not its prices, and not its volume.
- **The pages show stored results and delete nothing.** The dashboard reads a stored report and recomputes no figure in the browser. The DELETE routes above have no button yet.
