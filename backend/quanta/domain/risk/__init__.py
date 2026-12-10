"""Risk lab (milestone M11): portfolio risk, tail risk, Monte Carlo and hypothetical stress.

Pure functions only: no database, no HTTP. docs/RISK_LAB.md states every formula.

Sign convention, used by every module here: a return r is a simple return on the
portfolio's net asset value (NAV) over one period; the loss is L = -r. Value at Risk
and Expected Shortfall at confidence alpha over a horizon of h periods are reported as
positive numbers when they are losses, as a fraction of NAV (`var`, `es`) and in the
base currency (`var_amount`, `es_amount`). They are never clipped at zero: a negative
VaR means the alpha-quantile outcome is a gain. Drawdowns are positive depths below the
running peak (0.25 is 25 % below it).

| Module | Role |
| --- | --- |
| `portfolio` | Positions, NAV, weights, exposures, concentration, return history |
| `performance` | Return, volatility, downside deviation, Sharpe, Sortino, Calmar, drawdown |
| `tail` | VaR and ES: historical, parametric normal, Cornish-Fisher, Student t |
| `montecarlo` | Seeded simulation: normal, bootstrap, block bootstrap, Student t |
| `scenarios` | Hypothetical multi-shock scenarios and their sensitivities |
| `fixtures` | The labelled synthetic multi-asset portfolio |
| `report` | The configuration and the assembled report |
"""
