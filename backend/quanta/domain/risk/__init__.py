"""Risk lab (milestones M11 and M12): portfolio risk, tail risk, Monte Carlo, hypothetical
stress, and (M12) factor risk, liquidity-adjusted VaR and counterparty exposure.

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
| `montecarlo` | Seeded simulation: normal, bootstrap, block bootstrap, Student t, and the fitted models |
| `mcmodels` | Fitted models: GARCH(1,1), regime switching, jump diffusion, Gaussian and t copulas |
| `scenarios` | Hypothetical multi-shock scenarios and their sensitivities |
| `fixtures` | The labelled synthetic multi-asset portfolio and its M12 inputs |
| `factors` | Factor exposures, ex-ante factor risk, realized attribution (M12) |
| `liquidity` | Liquidity-adjusted VaR, time to liquidate, impact, book walk (M12) |
| `counterparty` | Simplified counterparty exposure, EE/EPE/PFE, CVA (M12) and FVA |
| `report` | The configuration and the assembled report |
"""
