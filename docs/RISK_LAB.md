# Risk lab: portfolio risk, VaR and ES, Monte Carlo and hypothetical stress

Milestone M11 of [ADVANCED_LABS_GAP_ANALYSIS.md](ADVANCED_LABS_GAP_ANALYSIS.md) §8 (PRD [§7.2](ADVANCED_LABS_PRD.md) A–C and G, §7.5, §14 "Risk management"). It adds owner-scoped portfolios, hypothetical stress scenarios and risk reports. A report holds portfolio and position metrics, Value at Risk (VaR) and Expected Shortfall (ES) by four analytic methods and by seeded Monte Carlo, and the scenario's losses. Every report records its configuration digest, seed, methodology and input provenance.

**Results are simulated or hypothetical, never actual performance** (PRD §12.3). Every report, report list and comparison carries `nature: "simulated_hypothetical"` and a disclaimer. Every portfolio carries `synthetic` and a `label` that says what its data is. Every scenario is `hypothetical`.

**Data is labelled synthetic first.** Following the user's decision, M11 ships no real market data. The only data Quanta generates is the labelled synthetic fixture portfolio. M4's synthetic universe snapshots can also be used. **Historical stress scenarios are refused**: they need validated historical data, which the repository does not have, and Quanta never invents historical shock magnitudes.

| Path | Role |
| --- | --- |
| `backend/quanta/domain/risk/portfolio.py` | Positions, valuation, NAV, weights, exposures, concentration, history |
| `backend/quanta/domain/risk/performance.py` | Return, volatility, downside deviation, Sharpe, Sortino, Calmar, drawdown and recovery |
| `backend/quanta/domain/risk/tail.py` | VaR and ES: historical, parametric normal, Cornish–Fisher, Student t; component VaR |
| `backend/quanta/domain/risk/montecarlo.py` | Seeded simulation: normal, bootstrap, block bootstrap, Student t |
| `backend/quanta/domain/risk/scenarios.py` | Hypothetical shocks, sensitivities, stressed VaR, templates, the historical refusal |
| `backend/quanta/domain/risk/fixtures.py` | The labelled synthetic multi-asset portfolio |
| `backend/quanta/domain/risk/report.py` | The configuration and the assembled report |
| `backend/quanta/services/risk.py` | Storage, ownership, links to runs and snapshots |
| `backend/quanta/api/routes/risk.py` | `/api/v1/risk/…` |
| `backend/quanta/db/migrations/versions/0005_add_risk_lab_tables.py` | The three new tables |
| `backend/tests/test_risk_lab.py` | The M11 tests |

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
- **Groupings**: the same index by asset class, sector and currency, from their gross exposures.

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

**Settings.**

- `correlation` replaces every pairwise correlation by one value ρ and keeps the sample volatilities. It applies to the normal and t models only, and needs ρ ≥ −1/(n − 1).
- `dof` (ν, default 5) is shared with the parametric Student t.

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

The largest allowed simulation took about 0.5 s in development: 20,000 paths × 125 periods × 8 assets, or × 20 periods × 50 assets, with 500 resamples. Memory is O(paths × assets) per period.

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
| `market_liquidity` | Relative change of market liquidity | −1 to 1 | **Not modelled in M11** |

`constraints` (`max_participation_rate`, `liquidation_horizon_days`) are recorded and **not modelled in M11**, because liquidity is M12.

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

The volatility shock moves no price, because M11 has no option positions. Liquidity is listed under `not_modelled`.

### Stressed VaR

When a scenario has `volatility` or `correlation`, the report adds the parametric normal VaR and ES before and after the shock:

- every volatility is multiplied by the multiplier;
- every pairwise correlation is set to ρ, which needs ρ ≥ −1/(n − 1), else 422;
- the means are unchanged.

### What each scenario result records

This is PRD §7.2 B's list:

- the shock assumptions with their units;
- the affected factors (those with a non-zero attribution);
- the source;
- the methodology: the engine's formulas plus the author's text;
- the valuation assumptions;
- the losses: total, by factor and by position, with the sensitivities used and which were defaults;
- the stressed VaR;
- `not_modelled`, notes and limitations;
- currency shocks that matched no exposure.

### The PRD's "Severe Liquidity Shock" in M11

The template `severe_liquidity_shock` is the PRD §7.2 G example: equity −25 %, volatility × 2, rates +150 bp, spreads +300 bp, market liquidity −60 %, participation 10 % and a 5-day liquidation. M11 covers it in three parts:

- **Repriced:** equity, rates and spreads.
- **Stressed VaR only:** the volatility multiplier.
- **Not modelled:** liquidity and the two constraints, each with the reason "Liquidity is milestone M12: not modelled in M11". The losses include no liquidation cost.

## Reports

`POST /reports` takes `{portfolio_id, scenario_id?, config}`.

| `config` field | Default | Meaning |
| --- | --- | --- |
| `confidence` | `[0.95, 0.99]` | One to five levels from 0.8 to 0.999, stored sorted |
| `horizon_days` | 1 | 1 to 252 |
| `methods` | All five | `historical`, `parametric`, `cornish_fisher`, `student_t`, `monte_carlo`; stored in that order |
| `dof` | 5 | Student t degrees of freedom, above 2 and at most 100 |
| `monte_carlo` | `{model: "normal", simulations: 5000, block_length: null, correlation: null, ci_resamples: 200, ci_level: 0.9}` | See [Monte Carlo](#monte-carlo) |
| `limits` | `{loss: null, drawdown: null}` | Fractions of NAV, for breach probabilities |
| `seed` | 7 | 0 to 2³² − 1 |

Unknown fields get 422.

**Stored row (`riskreport`).**

- `config`: the full configuration with defaults applied.
- `config_sha256`: the SHA-256 of its canonical JSON (sorted keys, no spaces; `provenance.digest`).
- `seed`.
- `results`.
- `methodology`: the formulas, estimation, conventions and limitations.
- `provenance`:
  - the portfolio: id, name, `sha256`, `synthetic`, label, source and links;
  - the scenario: id, name, kind and `sha256`;
  - the configuration digest and the seed;
  - the engine version (`quanta-risk/m11.1`);
  - the code revision and its source;
  - the Python, NumPy and SciPy versions.

**Results.**

- `nature` and `disclaimer`.
- `synthetic` and `label`, from the portfolio.
- `conventions`.
- `portfolio`: NAV, exposures, concentration and positions.
- `performance`: the portfolio and each position.
- `var`: per method, a row per α with fractions and amounts. The parametric method adds component VaR and ES; the historical method adds standalone figures.
- `monte_carlo`.
- `scenario`.
- `warnings`.

**Execution: synchronous, with hard limits. This is the M11 choice.** A report is computed in the request, in the API's thread pool, under the limits above. It is not sent through the M3 job queue:

- `researchjob` is bound to research runs: one job per `run_id`, joined to `researchrun`.
- Its unique `active_owner` admits one active job per owner, so a risk job there would block that owner's research runs.

Running reports on that worker means generalizing the job table, which is a later milestone's change. The rate limit is 30 creations a minute per owner, shared by portfolios, scenarios and reports.

**Comparison.**

- `GET /reports/compare?ids=a&ids=b` takes two to five of the owner's reports.
- `same` says whether they share the portfolio (by digest), the scenario (by digest) and the configuration (by `config_sha256`).
- `rows` lines up every headline figure: VaR and ES per method and α, Monte Carlo loss probability and mean drawdown, volatility, maximum drawdown, Sharpe, Sortino, exposures, and scenario P&L.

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

`scenario.constraints` is stored now so that M12's liquidity work needs no migration for it.

## HTTP API

All paths start with `/api/v1/risk`. Ownership is the research registry's: the signed-in account or the guest cookie. Another owner's portfolio, scenario or report, or a run or dataset named in a request, returns 404. Responses carry `Cache-Control: no-store`. Per owner, the limits are 100 portfolios, 200 scenarios and 500 reports (409 beyond). There is no delete yet.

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
| POST | `/reports` | 201 | Compute and store a report, synchronously |
| GET | `/reports?portfolio_id=` | 200 | Summaries with headline figures |
| GET | `/reports/compare?ids=…` | 200 | Two to five reports side by side |
| GET | `/reports/{id}` | 200 | The full report |

Invalid bodies, unknown fields or shocks, impossible correlations, oversized simulations and NAVs that are not positive get 422.

## Limits

- **Hypothetical scenarios only.** Historical scenarios wait for validated data (open question 1).
- **Not modelled in M11: liquidity, factors and counterparty exposure.** These are M12:
  - days to liquidate and liquidity-adjusted VaR;
  - factor decomposition and contribution;
  - counterparty exposure, netting and collateral.

  Liquidity shocks and constraints are recorded and reported as not modelled.
- **Linear instruments.** There are no options; repricing is first order, plus convexity for rates. Spreads have no convexity term. Local factor terms add without cross terms.
- **Constant weights.** No intra-horizon trading, no costs, no financing; cash earns nothing.
- **Estimation error.** Parameters are full-sample estimates with no decay weighting. Only the Monte Carlo VaR and ES have intervals.
- **Research runs are linked, not converted.** A run stores no positions and only a downsampled curve, so positions are not derived from runs until runs store them.
- **Synchronous reports.** They are bounded by the limits above, not by the job queue, and cannot be cancelled.
- **No frontend.** The PRD §7.3 dashboards are M13.
