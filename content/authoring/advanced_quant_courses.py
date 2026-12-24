"""The advanced quantitative courses (28.x-35.x) and the specialist courses (36.x-43.x):
course metadata and assembly.

Lesson data lives in one generated module per course (``<slug>_lessons.py``, spliced from
verified drafts). A course joins the catalog only when its module is listed in INTEGRATED, so the
build stays complete while the other courses are written.
"""

from importlib import import_module

from advanced_quant_common import build_course

# Teaching order of the advanced courses; integrated ones are inserted into the catalog.
INTEGRATED = [
    "fixed-income",
    "derivatives-risk",
    "microstructure-execution",
    "portfolio-optimization",
    "deep-learning-finance",
    "alt-data-nlp",
    "rl-trading-agents",
    "hpc-trading-systems",
    "commodity-quant",
    "advanced-time-series",
    "fx-international",
    "research-reproducibility",
    "stat-arb-ii",
    "causal-inference-finance",
    "financial-risk-engineering",
    "bayesian-quant-finance",
]

META = {
    "derivatives-risk": {
        "number": 28,
        "title": "Derivatives pricing & quantitative risk management",
        "description": "Price and hedge options with Black–Scholes–Merton, trees, local and stochastic volatility, SABR, exotics, Monte Carlo and rate derivatives, then build a pricing and hedging engine.",
        "source": "Original Quanta course · Black & Scholes, Merton, Cox–Ross–Rubinstein, Heston, Gatheral, Hagan et al., Longstaff–Schwartz, Leland and Hull–White",
        "icon": "distribution",
        "prerequisites": "Complete Quantitative Investment Analysis, including Monte Carlo variance reduction (2.34), which benchmarks a simulated call spread against Black–Scholes, and stress testing of nonlinear exposures (2.26), and Fixed income & interest rate modeling (30.x) for discounting and rate derivatives. Comfort with calculus, the normal distribution and expectations is assumed; Itô calculus is motivated, not proved.",
        "outcomes": [
            "Derive Black–Scholes–Merton prices and Greeks and explain each assumption a hedge relies on.",
            "Price European and American options on binomial and trinomial trees and show their convergence.",
            "Contrast local and stochastic volatility, fit SABR and SVI smiles and test a surface for static arbitrage.",
            "Value barrier, Asian and lookback options and Monte Carlo prices with variance reduction and confidence intervals.",
            "Price caps, floors and swaptions with Black's model and the swap annuity.",
            "Simulate discrete delta and gamma hedging with costs and explain the hedging-error distribution.",
        ],
        "parts": [
            ("Pricing foundations and volatility", "Black–Scholes–Merton, lattices, local and stochastic volatility, SABR and surfaces."),
            ("Exotics, simulation, rates and hedging", "Barriers, Monte Carlo, rate derivatives and discrete delta–gamma hedging."),
            ("Capstone: options pricing and hedging engine", "Integrate pricers, Greeks and a hedging simulator with tests."),
        ],
    },
    "microstructure-execution": {
        "number": 29,
        "title": "Market microstructure & algorithmic execution",
        "description": "Model limit order books, queues, spreads, impact and adverse selection, derive Almgren–Chriss schedules, benchmark TWAP, VWAP and POV, route orders across venues, and build a matching engine with an execution simulator.",
        "source": "Original Quanta course · Kyle, Glosten–Milgrom, Roll, Almgren–Chriss, Perold, Cont–Stoikov–Talreja, Cont–Kukanov, Nasdaq ITCH, IDX and Reg NMS",
        "icon": "terminal",
        "prerequisites": "Complete Algorithmic & AI stock bots (5.x), including its execution lessons (5.12-5.14), and Quantitative Investment Analysis. Lessons 4.17 (short-horizon reversal and microstructure effects) and 4.27 (turnover, costs and capacity) are assumed; this course derives the impact and spread models they apply.",
        "outcomes": [
            "Reconstruct a limit order book from add, cancel and execute events and measure depth and imbalance.",
            "Estimate queue position and fill probability under price–time priority, including IDX rules.",
            "Decompose spreads into order-processing, inventory and adverse-selection components.",
            "Estimate impact with Kyle's lambda, Amihud illiquidity and the square-root law, and know each one's limits.",
            "Derive Almgren–Chriss trajectories and compare TWAP, VWAP, POV and implementation shortfall.",
            "Design a router across venues and a deterministic matching engine with an execution simulator.",
        ],
        "parts": [
            ("Order books, queues, spreads and impact", "Book mechanics, priority, spread decomposition and liquidity measures."),
            ("Optimal execution and routing", "Almgren–Chriss, schedule benchmarks, adverse selection and venue routing."),
            ("Capstone: matching engine and execution simulator", "A price–time matching engine and an execution backtest with costs."),
        ],
    },
    "fixed-income": {
        "number": 30,
        "title": "Fixed income & interest rate modeling",
        "description": "Price bonds on spot curves, measure duration, convexity and key-rate risk, bootstrap and fit Nelson–Siegel–Svensson curves, model short rates with Vasicek, CIR and Hull–White, value credit and swaps, and immunize liabilities.",
        "source": "Original Quanta course · Redington, Macaulay, Nelson & Siegel, Svensson, Vasicek, Cox–Ingersoll–Ross, Hull & White, Merton, Duffie & Singleton, U.S. Treasury, ARRC and Bank Indonesia",
        "icon": "factors",
        "prerequisites": "Complete Quantitative Investment Analysis, especially time value of money (2.1) and the term structure (2.33), and Financial econometrics. Comfort with logarithms, exponentials, the normal distribution and solving small linear systems is assumed.",
        "outcomes": [
            "Price bonds from spot and forward curves, separate clean and dirty prices and compute yields.",
            "Measure duration, convexity, DV01 and key-rate exposures and know where the approximations fail.",
            "Bootstrap discount factors, choose an interpolation and fit Nelson–Siegel and Svensson curves.",
            "Price zero-coupon bonds under Vasicek, CIR and Hull–White and interpret their parameters.",
            "Turn credit spreads into default probabilities and value swaps on compounded overnight rates.",
            "Immunize a liability and test the hedge against parallel and non-parallel curve moves.",
        ],
        "parts": [
            ("Bonds, risk measures and curves", "Bond math, duration and convexity, bootstrapping and Nelson–Siegel–Svensson."),
            ("Rate models, credit, swaps and immunization", "Short-rate models, credit spreads, swaps and liability hedging."),
            ("Capstone: curve construction and bond valuation", "A tested platform from quotes to curves, prices and risk."),
        ],
    },
    "portfolio-optimization": {
        "number": 31,
        "title": "Advanced portfolio optimization & asset allocation",
        "description": "Build portfolios that survive estimation error: mean–variance with shrinkage, Black–Litterman in practice, risk parity and hierarchical risk parity, minimum variance, maximum diversification, fractional Kelly, transaction costs, robust and multi-period allocation.",
        "source": "Original Quanta course · Markowitz, Merton, Black & Litterman, Ledoit & Wolf, Maillard–Roncalli–Teïletche, López de Prado, Choueifaty & Coignard, Kelly, Gârleanu & Pedersen, Goldfarb & Iyengar and OJK",
        "icon": "factors",
        "prerequisites": "Complete Quantitative Investment Analysis, including Black–Litterman (2.39) and the fundamental law (2.38), and The strategy lab. Matrix notation, covariance matrices and Lagrange multipliers are assumed.",
        "outcomes": [
            "Derive the efficient frontier and show how estimation error and shrinkage change optimal weights.",
            "Run Black–Litterman with absolute and relative views and calibrate view confidence.",
            "Construct equal-risk-contribution and hierarchical-risk-parity portfolios and compare their risk.",
            "Compute minimum-variance, maximum-diversification and fractional-Kelly allocations.",
            "Add turnover, cost and robustness terms and explain how each changes the solution.",
            "Build a multi-asset optimizer with realistic constraints, including a regulatory concentration limit.",
        ],
        "parts": [
            ("Single-period construction", "Mean–variance, Black–Litterman, risk parity, HRP, minimum variance and diversification."),
            ("Growth, costs, robustness and time", "Kelly sizing, transaction costs, robust and multi-period allocation."),
            ("Capstone: multi-asset optimizer", "A constrained, cost-aware optimizer with out-of-sample evaluation."),
        ],
    },
    "deep-learning-finance": {
        "number": 32,
        "title": "Deep learning for quantitative finance",
        "description": "Train MLPs, LSTMs, GRUs, temporal convolutional networks and transformers on financial sequences, use temporal fusion transformers and self-supervised representations, quantify uncertainty with ensembles and conformal intervals, calibrate, and build a chronological research pipeline.",
        "source": "Original Quanta course · Rumelhart et al., Hochreiter & Schmidhuber, Bai et al., Vaswani et al., Lim et al., Gu–Kelly–Xiu, Lakshminarayanan et al. and Guo et al.",
        "icon": "machine-learning",
        "prerequisites": "Complete Machine learning for stocks (7.x), including purged validation and calibration, and Financial econometrics. Gradients, matrix products and the bias–variance trade-off are assumed; the worksheets compute small networks by hand so every number can be checked.",
        "outcomes": [
            "Derive backpropagation for an MLP and train one on financial features without look-ahead.",
            "Explain gating in LSTMs and GRUs and why they mitigate vanishing gradients.",
            "Compute dilated causal convolutions and receptive fields for temporal convolutional networks.",
            "Implement scaled dot-product attention with causal masks and judge when transformers help.",
            "Quantify predictive uncertainty with ensembles and conformal intervals and calibrate probabilities.",
            "Run a chronological, multi-asset deep-learning pipeline with honest baselines.",
        ],
        "parts": [
            ("Architectures for financial sequences", "MLPs, recurrent networks, temporal convolutions and attention."),
            ("Modern models, representations and reliability", "Temporal fusion transformers, self-supervision, uncertainty and calibration."),
            ("Capstone: chronological deep-learning pipeline", "A walk-forward, multi-asset pipeline with baselines and diagnostics."),
        ],
    },
    "alt-data-nlp": {
        "number": 34,
        "title": "Alternative data & financial NLP",
        "description": "Measure sentiment with finance-specific dictionaries and models, analyze earnings calls and filings, embed documents, classify news events, resolve entities, evaluate satellite, web and supply-chain data, and validate everything point in time.",
        "source": "Original Quanta course · Loughran & McDonald, Tetlock, Matsumoto et al., Cohen–Malloy–Nguyen, Devlin et al., Fellegi & Sunter, Cohen & Frazzini, SEC EDGAR and GLEIF",
        "icon": "news",
        "prerequisites": "Complete Machine learning for stocks (7.x) and Financial news to company & stock analysis (8.x). Lessons 2.22 (alternative data and text features) and 8.22 (sentiment tools as supervised research aids) introduced the ideas; this course builds the full research workflow on text and alternative data.",
        "outcomes": [
            "Score financial text with domain dictionaries and transformer models and know where each fails.",
            "Extract tone and evasiveness measures from earnings-call transcripts.",
            "Retrieve and diff SEC filings point in time and extract structured facts.",
            "Compare documents with embeddings and classify news events with calibrated models.",
            "Resolve entities across identifiers and build a supply-chain graph.",
            "Validate alternative data for provenance, coverage and point-in-time availability.",
        ],
        "parts": [
            ("Text as data", "Sentiment, earnings calls, filings and document embeddings."),
            ("Events, entities and alternative data", "Event classification, entity resolution, satellite and supply-chain data, and point-in-time validation."),
            ("Capstone: event-driven research system", "News, filings and structured data joined point in time."),
        ],
    },
    "rl-trading-agents": {
        "number": 33,
        "title": "Reinforcement learning & autonomous trading agents",
        "description": "Formulate trading as Markov decision processes, solve them by dynamic programming, learn with Q-learning, DQN, policy gradients, actor–critic and PPO, study multi-agent markets, shape risk-adjusted rewards, learn offline from logs, and train an execution agent in a simulator.",
        "source": "Original Quanta course · Sutton & Barto's framework, Watkins & Dayan, Mnih et al., Williams, Schulman et al., Ng–Harada–Russell, Moody & Saffell, Levine et al., Kumar et al. and Nevmyvaka–Feng–Kearns",
        "icon": "bot",
        "prerequisites": "Complete Deep learning for quantitative finance (32.x) and Machine learning for stocks. Market microstructure & algorithmic execution (29.x) is recommended before the capstone, whose environment is an execution problem.",
        "outcomes": [
            "Write a trading or execution problem as an MDP with states, actions, rewards and a horizon.",
            "Solve small MDPs exactly with value and policy iteration.",
            "Train tabular Q-learning and explain what DQN adds and why it can diverge.",
            "Derive policy-gradient, actor–critic and PPO updates and their variance controls.",
            "Shape rewards without changing the optimal policy and optimize risk-adjusted objectives.",
            "Train and evaluate an execution agent against Almgren–Chriss and TWAP baselines, offline and online.",
        ],
        "parts": [
            ("Decision processes and value-based learning", "MDPs, dynamic programming, Q-learning and policy gradients."),
            ("Modern agents, markets and objectives", "Actor–critic and PPO, multi-agent markets, reward design and offline RL."),
            ("Capstone: an execution agent", "Train, evaluate and stress an execution agent in a simulated market."),
        ],
    },
    "hpc-trading-systems": {
        "number": 35,
        "title": "High-performance trading systems & quant engineering",
        "description": "Design low-latency, event-driven trading infrastructure: lock-free queues, memory ordering, threads, SIMD and GPU batching, distributed market data with synchronized clocks, fault tolerance, and deterministic replay with event sourcing.",
        "source": "Original Quanta course · LMAX Disruptor, Herlihy, Michael & Scott, Boehm & Adve, Amdahl, Roofline, Lamport, Schneider, Raft, Nasdaq ITCH and MiFID II RTS 25",
        "icon": "systems",
        "prerequisites": "Complete Algorithmic trading II: C & high-performance computing (9.x). Lessons 9.17 (SIMD), 9.20 (ring buffers) and 9.24 (systems capstone) are assumed. Market microstructure & algorithmic execution (29.x) is recommended for the order-book components.",
        "outcomes": [
            "Budget latency across a tick-to-trade path and design for the tail, not the mean.",
            "Build an event-driven core with sequenced events and a single-writer state machine.",
            "Reason about lock-free queues with C11/C++ memory orders and avoid ABA and false sharing.",
            "Predict speedups with Amdahl's law and the roofline model for SIMD and GPU work.",
            "Sequence distributed market data with gap detection and synchronized clocks.",
            "Recover deterministically from failures with snapshots, journals and replay.",
        ],
        "parts": [
            ("Latency, events and concurrency", "Latency budgets, event-driven cores, lock-free structures and threads."),
            ("Throughput, distribution and resilience", "SIMD and GPUs, distributed market data, fault tolerance and replay."),
            ("Capstone: trading infrastructure", "A journaled, replayable C core with a Python control and analysis layer."),
        ],
    },
}

# The eight specialist courses (36.x-43.x, December 2026). Each joins the catalog only once
# its verified lessons are spliced and its slug is added to INTEGRATED.
META.update({
    "bayesian-quant-finance": {
        "number": 36,
        "title": "Bayesian quantitative finance",
        "description": "Reason about financial parameters as distributions: conjugate models, MCMC and Hamiltonian Monte Carlo with diagnostics, hierarchical pooling, shrinkage priors, model comparison, portfolio choice under estimation risk, and dynamic linear models.",
        "source": "Original Quanta course · Gelman et al., Metropolis–Hastings, Gibbs, Hamiltonian Monte Carlo, Vehtari et al. (PSIS-LOO), Carvalho et al. (horseshoe), West and Harrison",
        "icon": "chart",
        "prerequisites": "Complete Financial econometrics (3.x). Lessons 2.9 (Bayes), 2.35 (shrinkage) and 3.33 (likelihood) are assumed; Portfolio optimization (31.x) helps for lesson 36.7.",
        "outcomes": [
            "Derive conjugate posteriors for returns and default rates and read their uncertainty.",
            "Run and diagnose Metropolis–Hastings, Gibbs and Hamiltonian Monte Carlo samplers.",
            "Pool estimates across funds or sectors with hierarchical models.",
            "Use shrinkage priors and compare models with posterior predictive checks and PSIS-LOO.",
            "Choose portfolios from the predictive distribution, not plug-in estimates.",
            "Update dynamic linear models online and say when the prior or the model fails.",
        ],
        "parts": [
            ("Inference and computation", "Conjugate models, MCMC, Hamiltonian Monte Carlo and hierarchical pooling."),
            ("Models, decisions and time", "Shrinkage priors, model checking, portfolio choice and dynamic linear models."),
            ("Capstone: a Bayesian research report", "A fund-universe study with pooled alphas, checks and decisions."),
        ],
    },
    "advanced-time-series": {
        "number": 37,
        "title": "Advanced time-series forecasting",
        "description": "Forecast with state-space models, VARMAX and structural VARs, dynamic factors and nowcasts, stochastic and realized volatility, MIDAS, forecast combination and tests, and probabilistic forecasts scored with proper rules.",
        "source": "Original Quanta course · Durbin and Koopman, Lütkepohl, Stock and Watson, Corsi (HAR), Ghysels (MIDAS), Diebold–Mariano, Hansen et al. (MCS), Gneiting and Raftery",
        "icon": "chart",
        "prerequisites": "Complete Financial econometrics (3.x), especially 3.13–3.19, 3.37 and 3.38, and lesson 2.18 on forecast evaluation.",
        "outcomes": [
            "Estimate state-space models by maximum likelihood and handle missing data with the Kalman smoother.",
            "Identify VARMA and structural VAR models and read impulse responses.",
            "Nowcast with dynamic factor models from mixed, ragged data.",
            "Compare stochastic volatility, GARCH and HAR forecasts of risk.",
            "Test and combine forecasts honestly with Diebold–Mariano and model confidence sets.",
            "Produce and score quantile and density forecasts with proper scoring rules.",
        ],
        "parts": [
            ("Structure and dynamics", "State-space models, VARMAX and structural VARs, factors and stochastic volatility."),
            ("Frequency, evaluation and uncertainty", "Realized volatility, MIDAS, forecast tests and combination, probabilistic forecasts."),
            ("Capstone: a forecasting competition", "Honest out-of-sample evaluation across competing models."),
        ],
    },
    "causal-inference-finance": {
        "number": 38,
        "title": "Causal inference for finance",
        "description": "Identify causal effects in financial data: potential outcomes and DAGs, weak and many instruments, staggered difference-in-differences, synthetic control, regression discontinuity, careful event studies, causal forests and double machine learning, and sensitivity analysis.",
        "source": "Original Quanta course · Rubin, Pearl, Angrist and Imbens (LATE), Callaway and Sant'Anna, Abadie et al. (synthetic control), Imbens and Lemieux, Chernozhukov et al. (DML), Wager and Athey",
        "icon": "chart",
        "prerequisites": "Complete Financial econometrics (3.x): lessons 3.12 (endogeneity), 3.23 (panels), 3.24 (instruments) and 3.25 (difference-in-differences and event studies) are assumed.",
        "outcomes": [
            "State an identifying assumption with potential outcomes and a DAG, and spot bad controls.",
            "Diagnose weak and many instruments and interpret LATE.",
            "Estimate staggered-adoption effects without the two-way fixed-effects bias.",
            "Build synthetic controls and regression discontinuity estimates and test them.",
            "Run event studies that survive clustered dates and long horizons.",
            "Estimate heterogeneous effects with double machine learning and bound what confounding could do.",
        ],
        "parts": [
            ("Identification and designs", "Potential outcomes, instruments, staggered DiD and synthetic control."),
            ("Discontinuities, events and learning", "Regression discontinuity, event studies, causal forests, DML and sensitivity."),
            ("Capstone: a causal study", "A fictional policy shock studied with several designs and falsification tests."),
        ],
    },
    "financial-risk-engineering": {
        "number": 39,
        "title": "Financial risk engineering",
        "description": "Measure and manage counterparty, funding, liquidity and model risk: exposure profiles and netting, CVA and DVA, FVA and XVA, collateral and initial margin, wrong-way risk, liquidity survival, stress and reverse stress tests, and model validation under SR 26-2.",
        "source": "Original Quanta course · Basel Committee (CRE, MAR, LCR), Gregory, Andersen–Duffie–Song, ISDA SIMM, Federal Reserve SR 26-2",
        "icon": "shield",
        "prerequisites": "Complete Derivatives pricing & quantitative risk management (28.x). Fixed income (30.x) and the Risk Lab are recommended.",
        "outcomes": [
            "Compute expected and potential future exposure for netting sets with and without collateral.",
            "Price CVA and DVA from exposure profiles and default curves.",
            "Explain FVA and the XVA debate and compute a funding adjustment.",
            "Size initial margin and quantify wrong-way risk.",
            "Measure liquidity survival horizons and design stress and reverse stress tests.",
            "Validate models and report their limits under current supervisory guidance.",
        ],
        "parts": [
            ("Counterparty risk and valuation adjustments", "Exposure, CVA and DVA, FVA and XVA, collateral and margin."),
            ("Wrong-way, liquidity, stress and model risk", "Wrong-way risk, liquidity horizons, stress design and validation."),
            ("Capstone: an XVA and stress report", "A fictional derivatives book measured, stressed and validated."),
        ],
    },
    "fx-international": {
        "number": 40,
        "title": "FX & international finance",
        "description": "Work with currencies as a quant: quoting conventions, covered interest parity and the cross-currency basis, carry and crash risk, PPP, Garman–Kohlhagen options and smile quotes, dealer microstructure and fixings, portfolio currency hedging, and emerging-market pegs.",
        "source": "Original Quanta course · BIS Triennial Survey, Du–Tepper–Verdelhan, Lustig–Verdelhan, Brunnermeier–Nagel–Pedersen, Garman–Kohlhagen, Evans–Lyons, Flood–Garber, CFTC and SNB primary sources",
        "icon": "globe",
        "prerequisites": "Complete Fixed income & interest rate modeling (30.x). Derivatives (28.x) is recommended for lesson 40.5.",
        "outcomes": [
            "Price spot, forwards, swaps and NDFs with the right quoting and day-count conventions.",
            "Measure covered interest parity deviations and the cross-currency basis.",
            "Explain carry returns and their crash risk, and test uncovered parity.",
            "Price FX options with Garman–Kohlhagen and convert delta-quoted smiles.",
            "Analyse dealer flows and fixing risk with documented cases.",
            "Design a currency hedge for an international portfolio and stress a peg.",
        ],
        "parts": [
            ("Parity, carry and options", "Conventions, CIP and the basis, UIP and carry, PPP and FX options."),
            ("Markets, hedging and pegs", "Microstructure and fixings, portfolio hedging and emerging-market risk."),
            ("Capstone: an FX hedging and carry report", "A hedging policy and a carry study with crash risk measured."),
        ],
    },
    "commodity-quant": {
        "number": 41,
        "title": "Commodity quantitative finance",
        "description": "Model commodity futures: cost of carry and convenience yield, curve shape and roll yield, calendar and inter-commodity spreads, seasonality, Schwartz and Gibson–Schwartz factor models, Black-76 options and negative prices, and the index-investing debate.",
        "source": "Original Quanta course · Kaldor and Working (storage), Gibson–Schwartz, Schwartz (1997), Black (1976), Gorton–Rouwenhorst, Erb–Harvey, CFTC staff reports",
        "icon": "chart",
        "prerequisites": "Complete Derivatives pricing & quantitative risk management (28.x). Fixed income (30.x) and Financial econometrics (3.x) are recommended.",
        "outcomes": [
            "Price futures with the cost of carry and back out convenience yields.",
            "Read curve shapes and decompose futures returns into spot and roll.",
            "Value calendar and crack spreads and model seasonality.",
            "Estimate one- and two-factor mean-reverting commodity models.",
            "Price commodity options with Black-76 and handle negative prices.",
            "Assess index investing claims and the financialization evidence.",
        ],
        "parts": [
            ("Carry, curves and spreads", "Cost of carry, storage theory, curve shape, roll yield and spreads."),
            ("Seasonality, factor models and options", "Seasonality, Schwartz models, Black-76, negative prices and indices."),
            ("Capstone: a futures-curve study", "A curve trading and risk study with documented limits."),
        ],
    },
    "stat-arb-ii": {
        "number": 42,
        "title": "Statistical arbitrage II",
        "description": "Build statistical arbitrage beyond pairs: Johansen baskets, Ornstein–Uhlenbeck thresholds, PCA residual signals, factor-neutral books, costs, borrow and capacity, regime breaks, ETF arbitrage, and machine-learned selection with multiple-testing control.",
        "source": "Original Quanta course · Johansen, Bertram, Avellaneda–Lee, Ross (APT), Khandani–Lo, Shleifer–Vishny, SEC Rule 6c-11, Petajisto",
        "icon": "chart",
        "prerequisites": "Complete the Strategy lab (4.x). Lessons 3.2 and 3.17 (cointegration), 4.3 and 4.19–4.21 (pairs) and 3.28 (multiple testing) are assumed.",
        "outcomes": [
            "Find cointegrated baskets with the Johansen procedure and test their stability.",
            "Estimate Ornstein–Uhlenbeck spreads and choose entry and exit thresholds net of costs.",
            "Trade PCA residuals and neutralise a book to modelled factors.",
            "Size a strategy for costs, borrow and capacity.",
            "Monitor spreads for breaks and manage forced deleveraging.",
            "Select pairs and baskets with machine learning under multiple-testing control.",
        ],
        "parts": [
            ("Spreads, factors and neutrality", "Johansen baskets, OU thresholds, PCA residuals and factor-neutral books."),
            ("Execution, breaks and selection", "Costs and capacity, regime breaks, ETF arbitrage and selection."),
            ("Capstone: a factor-neutral book", "A stat-arb book with honest validation, run on your own computer."),
        ],
    },
    "research-reproducibility": {
        "number": 43,
        "title": "Quantitative research reproducibility",
        "description": "Make quantitative research trustworthy: governance and pre-registration, registries and provenance, Holm, Benjamini–Hochberg and Romano–Wolf, the deflated Sharpe ratio, PBO and CPCV, model validation, data versioning, replication, and honest performance reporting.",
        "source": "Original Quanta course · Holm, Benjamini–Hochberg, Romano–Wolf, Bailey and López de Prado, Harvey–Liu–Zhu, Federal Reserve SR 26-2, W3C PROV, CFA Institute GIPS (awareness only)",
        "icon": "shield",
        "prerequisites": "Complete the Strategy lab (4.x). Lesson 3.28 (multiple testing) and Algorithm evaluation (10.x) are recommended; the research registry (docs/RESEARCH_PLATFORM.md) is used throughout.",
        "outcomes": [
            "Pre-register a study and design governance that resists data mining.",
            "Record provenance and environments so a result can be reproduced.",
            "Control family-wise and false-discovery error rates across many strategies.",
            "Measure backtest overfitting with the deflated Sharpe ratio, PBO and CPCV.",
            "Validate models independently and version data point-in-time.",
            "Report performance honestly, with GIPS awareness and no compliance claims.",
        ],
        "parts": [
            ("Governance, provenance and testing", "Pre-registration, registries, multiple testing and backtest overfitting."),
            ("Validation, data, replication and reporting", "Model validation, data versioning, replication and reporting."),
            ("Capstone: audit a published strategy", "Reproduce, stress and report on a fictional published result."),
        ],
    },
})

# Course descriptions and introductions for learning_guidance.COURSE_GUIDES.
GUIDES = {
    "derivatives-risk": (
        "Learn how options are priced and hedged, from Black–Scholes–Merton and trees to volatility surfaces, exotics, Monte Carlo, rate derivatives and hedging with costs.",
        "A derivative's price is the cost of a hedging strategy under stated assumptions, so this course treats every model as a hedge and asks where the hedge breaks. You will price the same option several ways and make the answers agree, then let volatility move, add barriers and paths, and finally run a hedge through time and measure what it leaves behind.\n\nEach lesson pairs a derivation with a worked example that the worksheet reproduces, and names the tools a practitioner would use. The capstone is an options pricing and hedging engine with tests.",
    ),
    "microstructure-execution": (
        "Understand how orders become trades: order books, queues, spreads, market impact, adverse selection, optimal execution schedules and order routing.",
        "Every strategy eventually trades, and the order book decides at what price. This course starts from the events that build a limit order book and the rules that decide who trades first, then measures what trading costs: the spread, the impact of size and the hidden cost of trading with better-informed counterparties.\n\nThe second unit turns those costs into decisions: how fast to trade, which benchmark to beat and where to send each order. The capstone is a matching engine and an execution simulator you can test against the schedules you derive.",
    ),
    "fixed-income": (
        "Price bonds and swaps, measure interest-rate risk, build and fit yield curves, model short rates and credit, and hedge liabilities.",
        "Fixed income is where the mathematics of discounting meets markets that quote yields, spreads and swap rates rather than prices. This course builds the toolkit in the order a rates desk uses it: price bonds on a curve, measure how prices move when the curve moves, construct the curve from quotes, and smooth it with Nelson–Siegel and Svensson.\n\nThe second unit adds models for how rates and credit evolve, values swaps on overnight benchmarks such as SOFR and INDONIA, and immunizes a liability. The capstone is a tested curve-construction and bond-valuation platform.",
    ),
    "portfolio-optimization": (
        "Turn forecasts and risk estimates into portfolios that survive estimation error, costs, constraints and time.",
        "Optimizers maximize estimation error as eagerly as they maximize return. This course starts from mean–variance and shows exactly how noisy inputs become extreme weights, then works through the methods that practitioners use to tame them: shrinkage, Black–Litterman views, risk-based allocation, robust formulations and transaction-cost penalties.\n\nThe second unit adds growth-optimal sizing and multi-period trading. The capstone is a multi-asset optimizer with realistic constraints, including a regulatory concentration limit, evaluated out of sample.",
    ),
    "deep-learning-finance": (
        "Apply neural networks to financial sequences, measure their uncertainty and calibration, and build a research pipeline that respects time.",
        "Deep networks can fit almost anything, which is exactly why financial applications need discipline. This course explains each architecture from its equations, with tiny networks you can compute by hand: multilayer perceptrons, recurrent cells, dilated convolutions and attention, then temporal fusion transformers and self-supervised representations.\n\nThe second half asks whether you can trust a prediction, through ensembles, conformal intervals and calibration. The capstone is a chronological, multi-asset pipeline that must beat simple baselines honestly before any claim is made.",
    ),
    "alt-data-nlp": (
        "Turn text and alternative data into research signals that are measurable, traceable and available at the time a decision is made.",
        "Text and alternative data promise information that prices have not absorbed, but they arrive messy, late, revised and sometimes misrepresented. This course measures sentiment with finance-specific tools, reads earnings calls and filings, embeds documents and classifies news events.\n\nThe second unit links entities across identifiers, evaluates satellite, web and supply-chain data, and validates every dataset point in time, including its provenance. The capstone is an event-driven research system that joins news, filings and prices without look-ahead.",
    ),
    "rl-trading-agents": (
        "Formulate trading decisions as reinforcement-learning problems, train agents from tabular methods to PPO, and evaluate them honestly.",
        "Reinforcement learning optimizes sequential decisions, and trading is full of them: how much to sell now, whether to wait, when to cut risk. This course builds the theory on small problems you can solve exactly, then moves to learning from experience with Q-learning, policy gradients and actor–critic methods.\n\nThe second unit covers what makes markets hard for agents: other agents, rewards that can be gamed and data that cannot be re-collected. The capstone trains an execution agent in a simulated market and compares it with analytical baselines.",
    ),
    "hpc-trading-systems": (
        "Engineer low-latency, fault-tolerant trading infrastructure with lock-free queues, careful concurrency, vectorized and distributed processing, and deterministic replay.",
        "A trading system is a pipeline of events with deadlines. This course extends the C and HPC course from research throughput to production infrastructure: latency budgets across a tick-to-trade path, a single-writer event core, lock-free queues and the memory model behind them, and the limits of parallel speedup.\n\nThe second unit distributes and protects that core: sequenced market data, synchronized clocks, failover that is actually tested, and replay that reproduces every decision. The capstone is a journaled, replayable trading core in C with a Python layer for control and analysis.",
    ),
}


GUIDES.update({
    "bayesian-quant-finance": (
        "Treat every financial parameter as uncertain: conjugate updating, MCMC and Hamiltonian Monte Carlo, hierarchical pooling, shrinkage priors, model checks, portfolio choice under estimation risk and dynamic linear models.",
        "Point estimates hide how little the data say. This course makes the uncertainty explicit: you will update conjugate models by hand, then write samplers and learn to distrust them until their diagnostics pass, and pool noisy fund alphas so that the extreme ones shrink toward the group.\n\nThe second unit turns posteriors into decisions: priors that shrink regression coefficients, checks that show where a model misfits, portfolios chosen from the predictive distribution, and models that update as each observation arrives. Every lesson says when its model fails. The capstone is a Bayesian research report on a fund universe.",
    ),
    "advanced-time-series": (
        "Forecast with state-space models, structural VARs, dynamic factors, stochastic and realized volatility, MIDAS, forecast tests and combination, and probabilistic forecasts.",
        "Econometrics taught the core time-series models; this course makes them forecast honestly. You will estimate state-space models by likelihood, identify structural shocks, nowcast from mixed data, and compare volatility models on the risk they predict.\n\nThe second unit is about evaluation: mixed frequencies, tests that tell two forecasts apart, combinations that beat their parts, and density forecasts judged by proper scores. Every lesson shows a failure. The capstone is a forecasting competition with an untouched test period.",
    ),
    "causal-inference-finance": (
        "Identify causal effects with instruments, staggered difference-in-differences, synthetic control, regression discontinuity, event studies, double machine learning and sensitivity analysis.",
        "Most financial correlations are not causal, and most regressions do not say what they claim. This course starts from potential outcomes and graphs, so each design states the assumption that identifies its effect, and then shows how to test what can be tested.\n\nYou will diagnose weak instruments, avoid the staggered two-way fixed-effects trap, build synthetic controls, estimate discontinuities, run event studies that survive clustered dates, and bound the confounding a result could tolerate. The capstone studies a fictional policy shock with several designs.",
    ),
    "financial-risk-engineering": (
        "Measure counterparty, funding, liquidity and model risk: exposure, CVA and DVA, FVA and XVA, margin, wrong-way risk, liquidity horizons, stress tests and model validation.",
        "A derivatives book is a set of promises with counterparties who may not keep them. This course measures what those promises are worth after default, funding and collateral, starting from exposure profiles and netting and building to the valuation adjustments desks charge.\n\nThe second unit widens the lens to wrong-way risk, liquidity survival, stress and reverse stress tests, and the validation that supervisors expect. The Risk Lab's simplified models are used where they fit, and their limits are stated. The capstone is an XVA and stress report for a fictional book.",
    ),
    "fx-international": (
        "Work with currencies: conventions, covered parity and the basis, carry and crash risk, PPP, FX options and smiles, fixings, portfolio hedging and pegs.",
        "Currencies connect every other market, and their conventions trip up even experienced quants. This course starts with how FX is quoted and settled, then tests the parity conditions, measures the cross-currency basis, and examines why carry pays and how it crashes.\n\nThe second unit prices FX options from delta-quoted smiles, follows dealer flows and the fixing cases, designs currency hedges for an international portfolio, and stresses an emerging-market peg. The capstone is a hedging and carry research report.",
    ),
    "commodity-quant": (
        "Model commodity futures: carry and convenience yield, curves and roll yield, spreads, seasonality, factor models, Black-76 options, negative prices and indices.",
        "Commodities are physical: they must be stored, shipped and refined, and their futures curves say what that costs. This course derives futures prices from the cost of carry, reads convenience yields from curves, and decomposes returns into spot and roll.\n\nThe second unit models seasonality and mean reversion, prices options with Black-76 even when prices go negative, and weighs the evidence on index investing. The capstone is a futures-curve trading and risk study.",
    ),
    "stat-arb-ii": (
        "Statistical arbitrage beyond pairs: Johansen baskets, OU thresholds, PCA residuals, factor-neutral books, costs and capacity, breaks, ETF arbitrage and selection.",
        "Pairs trading is where statistical arbitrage starts, not where it ends. This course builds baskets from cointegration, sets thresholds from the spread's dynamics and costs, trades factor residuals, and neutralises the book to the factors it does not want.\n\nThe second unit confronts what breaks these strategies: costs, borrow and capacity, regime breaks and forced deleveraging, ETF arbitrage limits, and the multiple testing hidden in pair selection. The capstone is a factor-neutral book with honest validation.",
    ),
    "research-reproducibility": (
        "Make research trustworthy: pre-registration, provenance, multiple testing, overfitting statistics, model validation, data versioning, replication and honest reporting.",
        "A backtest that cannot be reproduced or that survived many silent trials proves little. This course turns research hygiene into practice: pre-registration, registries and provenance, error-rate control across many strategies, and the statistics that measure backtest overfitting.\n\nThe second unit covers independent validation, point-in-time data versioning, what failed replications teach, and how to present performance honestly. The capstone audits and reproduces a fictional published strategy.",
    ),
})


def lessons_for(slug):
    module = import_module(slug.replace("-", "_") + "_lessons")
    return module.LESSONS, module.APPLICATIONS


def _reading_guide():
    return (
        "9 lessons × 45 minutes ≈ 7 hours of guided study in three units, plus exam and capstone time. "
        "Each lesson has two practice questions, a worked example reproduced by its worksheet, an assignment with a worked solution, "
        "and primary references. Two four-question checkpoints and a nine-question final assess the course; the capstone is "
        "self-assessed against the published rubric. Worksheets use fictional data; no result is a performance claim or investment advice."
    )


def build_advanced_courses():
    courses = []
    for slug in INTEGRATED:
        meta = dict(META[slug], id=slug)
        meta["readingGuide"] = _reading_guide()
        lessons, _ = lessons_for(slug)
        meta["references"] = _course_references(lessons)
        meta["resources"] = [
            {
                "title": "Download the capstone brief and rubric",
                "url": f"/course-assets/{slug}/capstone-brief.md",
            }
        ]
        courses.append(build_course(meta, lessons))
    return courses


def _course_references(lessons):
    seen, out = set(), []
    for spec in lessons:
        for title, url in spec["references"]:
            if url not in seen:
                seen.add(url)
                out.append((title, url))
    return out


def applications():
    rows = []
    for slug in INTEGRATED:
        rows += lessons_for(slug)[1]
    return rows
