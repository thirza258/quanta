# Advanced quantitative courses (28.x–35.x) and specialist courses (36.x–43.x)

Eight advanced courses joined the catalogue on 2026-12-10. They cover derivatives, market microstructure, fixed income, portfolio optimization, deep learning, reinforcement learning, alternative data and trading-system engineering. This document lists what each course teaches, what it builds on, what it cites and what it leaves out. It then describes how every course was built and checked.

The figures here describe main at `e28c3ad`. The catalogue then holds 36 courses and 543 lessons.

## At a glance

Course numbers are lesson namespaces, not teaching order. The catalogue places each course after the courses it needs (see [Teaching order](#teaching-order)).

| No. | Course id                  | Title                                                | Catalogue stage                             | Worksheets                             |
| --- | -------------------------- | ---------------------------------------------------- | ------------------------------------------- | -------------------------------------- |
| 28  | `derivatives-risk`         | Derivatives pricing & quantitative risk management   | Empirical Finance & Econometrics            | Python                                 |
| 29  | `microstructure-execution` | Market microstructure & algorithmic execution        | Algorithmic & AI Trading                    | Python                                 |
| 30  | `fixed-income`             | Fixed income & interest rate modeling                | Empirical Finance & Econometrics            | Python                                 |
| 31  | `portfolio-optimization`   | Advanced portfolio optimization & asset allocation   | Research Methodology & Strategy Development | Python                                 |
| 32  | `deep-learning-finance`    | Deep learning for quantitative finance               | Machine Learning for Markets                | Python                                 |
| 33  | `rl-trading-agents`        | Reinforcement learning & autonomous trading agents   | Algorithmic & AI Trading                    | Python                                 |
| 34  | `alt-data-nlp`             | Alternative data & financial NLP                     | Machine Learning for Markets                | Python                                 |
| 35  | `hpc-trading-systems`      | High-performance trading systems & quant engineering | High-Performance Computing                  | C17 (7 lessons) and Python (2 lessons) |

### Shape of every course

- Nine 45-minute lessons in three units: four topic lessons, four topic lessons, then a capstone lesson. The catalogue estimates 405 minutes (6.8 hours) per course, plus exam and capstone time.
- Each lesson has an objective, a derivation or model, a worked example, a worksheet that reproduces the example, an assignment with a worked solution, key terms, a real-world application and two to twelve references.
- Each lesson has two practice questions. Each course has two four-question checkpoints and a nine-question final.
- The builder places answer keys by a balanced, course-level assignment (`advanced_quant_common.balanced_positions`, 2026-12-25). Practice, final and checkpoint keys are each spread evenly over the three positions, in a seeded order, so always choosing one letter earns no more than a third of the marks. `backend/tests/test_answer_positions.py` checks every course. The change moved option orders, so the advanced exams are version 2. Before it, a hash of each prompt placed the key, which left some courses with up to 67% of keys in one position.
- The capstone is self-assessed. Its brief and rubric download from `/course-assets/<course-id>/capstone-brief.md`. Each rubric has eight criteria. A criterion earns full marks only when its evidence is in the learner's notebook, repository or test output.
- Worksheets use fictional data unless a source is cited. No result is a performance claim or investment advice.
- **Depth standard (since 2026-12-25, every advanced course 28.x–43.x).** Each lesson has two parts:
  - a **When the model fails.** paragraph that works one concrete failure of the lesson's own model with numbers, printed by the worksheet and recomputed in `independent()`;
  - an **Evidence.** line saying whether it rests on a theoretical model, a calibrated model, a synthetic experiment or historical observations.

  The lesson validator enforces both. For 28.x–35.x they were added without changing any question, key or worked-example figure, so those exams stayed at version 2.

  Three earlier errors found along the way were corrected:
  - 29.3: a misclassified trade sign affects only the sign-based estimators, not Roll's.
  - 35.2: the wire's FNV-1a hash is 9746762965791181075, as the worksheet prints.
  - 28.6: a wrong control mean biases the estimate; it does not move the variance-reduction factor.

### Worksheets

- **Python worksheets** run in the guided runtime beside the lesson. The runtime is a restricted Python subset with no external libraries, so worksheets write their loops out by hand. Each lesson names the practitioner tools (numpy, scipy, QuantLib, cvxpy, PyTorch, Gymnasium, scikit-learn and others) that a learner uses on their own computer.
- **C worksheets** (35.1, 35.2, 35.3, 35.5, 35.7, 35.8 and 35.9) are not run by the app. The lesson page shows a C editor, the source and the exact expected output. The learner compiles locally, for example with `cc -std=c17 -O2 -Wall -Wextra worksheet.c -lm`. Timings differ by machine; printed counts and checksums must not.

### Where the files are

| Path                                                         | Role                                                                                                                                                                    |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `content/authoring/advanced_quant_courses.py`                | Course metadata (`META`), introductions (`GUIDES`) and `INTEGRATED`, the list of courses that join the catalogue                                                        |
| `content/authoring/advanced_quant_common.py`                 | The shared builder: lessons, units, checkpoints, the final, answer-key placement and the worksheet notes                                                                |
| `content/authoring/<course_id>_lessons.py`                   | One module per course with its nine lessons (`LESSONS`) and real-world applications (`APPLICATIONS`); hyphens become underscores, for example `fixed_income_lessons.py` |
| `content/authoring/advanced_quant_cases.py`                  | The 12 real-world cases these courses added, such as Barings, LTCM, the Facebook IPO cross, INDONIA and the LIBOR-to-SOFR transition                                    |
| `content/authoring/curriculum_metadata.py`                   | `ADVANCED_COURSES` (stage, difficulty, required and recommended courses, skills) and `ORDER` (teaching order)                                                           |
| `content/projects/<course-id>/capstone-brief.md`             | The capstone brief and rubric; `content/scripts/package_projects.py` copies it to `frontend/public/course-assets/<course-id>/`                                          |
| `content/catalog/curriculum.json`                            | The generated catalogue                                                                                                                                                 |
| `backend/tests/test_course_<course_id>.py`                   | Independent recomputation of every worksheet, and the course's shape                                                                                                    |
| `frontend/src/features/references/model/resources.ts`        | At least one learning resource per course, as the resources test requires                                                                                               |
| `frontend/src/features/learning/components/LocalCodeLab.tsx` | Links the HPC course's C lessons to its own capstone brief, not to the 9.x project                                                                                      |

### Teaching order

`ORDER` in `curriculum_metadata.py` sets the sequence. The advanced courses sit as follows:

1. Financial econometrics & factor models, then **Fixed income (30)**, then **Derivatives (28)**.
2. The strategy lab, then **Portfolio optimization (31)**.
3. Machine learning for stocks, then **Deep learning (32)**, then **Alternative data & NLP (34)**.
4. Algorithmic & AI stock bots, then Algorithmic trading II: C & high-performance computing, then **Microstructure (29)**, then **Reinforcement learning (33)**, then **High-performance trading systems (35)**.

### How to read the prerequisites below

Each course states its prerequisites in two places, and they differ in strength.

- **Required and recommended courses** come from the catalogue (`prerequisite_course_ids` and `recommended_course_ids`). The course map and the course page use them.
- **Builds on** quotes the course's own prerequisite text. It names earlier lessons and sometimes asks for more than the catalogue requires. For example, the derivatives course text asks for Fixed income first, while the catalogue only recommends it.

## 28.x Derivatives pricing & quantitative risk management

Course id `derivatives-risk`. Price and hedge options with Black–Scholes–Merton, trees, local and stochastic volatility, SABR, exotics, Monte Carlo and rate derivatives, then build a pricing and hedging engine.

| Lesson | Title                                                                            | Topic                                                                                                           |
| ------ | -------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| 28.1   | Black–Scholes–Merton pricing, the Greeks and implied volatility                  | Derive the price from a delta hedge, compute the five Greeks in stated units and recover implied volatility     |
| 28.2   | Binomial and trinomial trees: American exercise, convergence and extrapolation   | CRR and trinomial trees, American puts, odd–even convergence and safe extrapolation                             |
| 28.3   | Local and stochastic volatility: Dupire, Heston and smile dynamics               | Dupire local volatility, Heston with full truncation, and why models that fit one smile hedge differently       |
| 28.4   | SABR, SVI and static-arbitrage checks on a volatility surface                    | Hagan's SABR formula with Obłój's correction, SVI parameters, butterfly and calendar checks                     |
| 28.5   | Barrier, Asian and digital options: closed forms, monitoring and Greeks          | A closed-form down-and-out call, discrete-monitoring correction, geometric Asians, Greeks near a discontinuity  |
| 28.6   | Monte Carlo pricing: exact paths, control variates, Greeks and American exercise | Simulation with a stated error, control variates, pathwise and likelihood-ratio deltas, Longstaff–Schwartz bias |
| 28.7   | Caps, floors and swaptions: Black-76, the annuity and normal volatility          | Black-76 under the right numeraire, lognormal and normal volatility, SOFR compounded in arrears                 |
| 28.8   | Delta and gamma hedging: rebalancing, P&L attribution, costs and VaR             | Discrete delta hedging, gamma P&L, Leland's volatility, gamma hedges and delta-gamma VaR                        |
| 28.9   | Capstone: an options pricing and hedging engine                                  | One tested engine of pricers, Greeks, implied volatility and a hedging simulator                                |

**Capstone.** An options pricing and hedging engine in Python (numpy and scipy, optionally QuantLib). The learner first reruns the worksheet at a strike of 110 and explains the new tree error. The rubric covers conventions, invariants such as put–call parity, tree convergence, simulation error, Greeks and implied volatility, smile and exotics, hedging, and tests with a README.

**Prerequisites.**

- Required course: Quantitative Investment Analysis (`statistical-foundations`).
- Recommended: Financial econometrics & factor models; Fixed income & interest rate modeling.
- Builds on: Monte Carlo error and variance reduction (2.34), stress testing of nonlinear exposures (2.26), and Fixed income (30.x) for discounting and rate derivatives. Calculus, the normal distribution and expectations are assumed.

**Worksheet language.** Python, all nine lessons.

**Main references.** Black and Scholes 1973; Merton 1973; Cox, Ross and Rubinstein 1979; Heston 1993; Gatheral 2006; Obłój 2008 on Hagan et al.; Gatheral and Jacquier 2014; Broadie, Glasserman and Kou 1997; Glasserman 2003; Longstaff and Schwartz 2001; Black 1976; Brigo and Mercurio 2006; Leland 1985; Hull and White 2017; Buehler et al. 2019 (deep hedging); the ARRC's SOFR transition pages; QuantLib.

**Limits stated by the course and capstone.**

- Itô calculus is motivated, not proved.
- The capstone README must state these limits: constant volatility outside the smile module, no jumps, a continuous dividend yield, European exercise in the simulator, and no liquidity or market impact.

## 29.x Market microstructure & algorithmic execution

Course id `microstructure-execution`. Model limit order books, queues, spreads, impact and adverse selection, derive Almgren–Chriss schedules, benchmark TWAP, VWAP and POV, route orders across venues, and build a matching engine with an execution simulator.

| Lesson | Title                                                                           | Topic                                                                                                |
| ------ | ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| 29.1   | Limit order book mechanics: messages, book state and top-of-book statistics     | Rebuild a book from add, cancel and execute events; spread, mid, depth, imbalance and microprice     |
| 29.2   | Price–time priority, pro-rata matching and the value of queue position          | Time to fill, fill probability, FIFO against pro-rata, and adverse selection of fills                |
| 29.3   | Bid–ask spread decomposition: effective, realized, Roll and Glosten–Harris      | Effective and realized spreads, Roll's estimator and a Glosten–Harris split                          |
| 29.4   | Market impact and liquidity: Kyle's lambda, Amihud, the square-root law and OFI | Kyle's lambda, Amihud illiquidity, square-root impact and order-flow imbalance, with their noise     |
| 29.5   | The Almgren–Chriss model: optimal trajectories and the efficient frontier       | The optimal discrete trajectory, its cost and risk, and its limit at TWAP                            |
| 29.6   | TWAP, VWAP and POV against implementation shortfall: benchmarks and their games | Three schedules on one parent order, and shortfall split into delay, execution, opportunity and fees |
| 29.7   | Adverse selection: Glosten–Milgrom, PIN, Avellaneda–Stoikov quotes and markouts | Glosten–Milgrom quotes, inventory-aware quotes, PIN and markouts                                     |
| 29.8   | Optimal order routing: Reg NMS, best execution and the Cont–Kukanov split       | Rules 611 and 606 and FINRA Rule 5310; a cost-minimizing split across venues                         |
| 29.9   | Capstone: a price–time matching engine and execution simulator                  | A deterministic matching engine with IDX-style checks, invariants, a replay hash and shortfall       |

**Capstone.** A price–time matching engine and an execution simulator, in Python or C/C++. The learner first changes the worksheet's parent order to one market order and explains why the shortfall falls although the order is incomplete. The rubric covers order validation with IDX tick bands and lots, priority rules, book invariants, deterministic replay hashes, a property-based test against a brute-force reference engine, TWAP, VWAP, POV and Almgren–Chriss schedules, cost attribution, and comparison over at least 100 seeds.

**Prerequisites.**

- Required course: Algorithmic & AI stock bots (`stock-bots`).
- Recommended: Quantitative Investment Analysis; The strategy lab.
- Builds on: the bot course's execution lessons 5.12 to 5.14, Quantitative Investment Analysis, and lessons 4.17 (short-horizon reversal and microstructure effects) and 4.27 (turnover, transaction costs and strategy capacity). This course derives the impact and spread models those lessons apply.

**Worksheet language.** Python, all nine lessons.

**Main references.** Gould et al. 2013; Nasdaq TotalView-ITCH 5.0; the Indonesia Stock Exchange's trading mechanism; Cont, Stoikov and Talreja 2010; Roll 1984; Glosten and Harris 1988; Stoll 1989; Huang and Stoll 1997; Kyle 1985; Amihud 2002; Tóth et al. 2011; Cont, Kukanov and Stoikov 2014; Almgren and Chriss 2001; Bertsimas and Lo 1998; Perold 1988; Glosten and Milgrom 1985; Easley et al. 1996; Avellaneda and Stoikov 2008; Cont and Kukanov 2017; 17 CFR 242.611 and 242.606; FINRA Rule 5310.

**Limits stated by the course and capstone.** The capstone README must state these limits: flow that does not react to the strategy, no queue-reactive arrivals, no latency, no hidden or iceberg orders, a single venue, and illustrative rather than complete IDX rules.

## 30.x Fixed income & interest rate modeling

Course id `fixed-income`. Price bonds on spot curves, measure duration, convexity and key-rate risk, bootstrap and fit Nelson–Siegel–Svensson curves, model short rates with Vasicek, CIR and Hull–White, value credit and swaps, and immunize liabilities.

| Lesson | Title                                                                       | Topic                                                                                                             |
| ------ | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| 30.1   | Bond mathematics: spot, par and forward curves, yields and accrued interest | Price off a spot curve, yields as blends of spot rates, par yields and forwards, clean and dirty prices           |
| 30.2   | Duration, convexity, DV01 and key-rate risk                                 | Macaulay, modified and effective duration, convexity, DV01 and key-rate DV01s                                     |
| 30.3   | Bootstrapping zero curves and choosing the interpolation                    | Discount factors from deposits and par quotes; interpolation choices diagnosed through forwards                   |
| 30.4   | Nelson–Siegel and Svensson: smooth parametric yield curves                  | Least-squares fits, a profile search over the decay, factor meaning and over-fitting                              |
| 30.5   | Short-rate models: Vasicek, CIR and Hull–White                              | Zero-coupon prices, mean reversion, negative-rate probability, the Feller condition and Hull–White's fitted drift |
| 30.6   | Credit spreads, hazard rates and the Merton model                           | Hazard rates, recovery conventions, Merton equity and debt, risk-neutral against real-world default               |
| 30.7   | Interest-rate swaps: par rates, valuation, DV01 and overnight compounding   | Single-curve par swaps, off-market value and DV01, overnight compounding, when one curve is not enough            |
| 30.8   | Immunization: Redington, Fisher–Weil, twists and collateral                 | Redington's conditions, surplus under shifts and twists, and what duration matching misses                        |
| 30.9   | Capstone: a yield-curve construction and bond valuation platform            | One tested pipeline from quotes to curves, prices, DV01, key-rate risk and scenarios                              |

**Capstone.** A yield-curve construction and bond valuation platform in Python (numpy and scipy, optionally QuantLib). The learner first changes the worksheet's 10-year quote from 4.90% to 5.00% and recomputes the curve and risks. The rubric covers conventions, an exact bootstrap, forward sanity, a parametric fit, pricing, analytic and key-rate risk, scenarios, and tests with a README.

**Prerequisites.**

- Required course: Quantitative Investment Analysis (`statistical-foundations`).
- Recommended: Valuation under uncertainty; Financial econometrics & factor models.
- Builds on: time value of money (2.1), the term structure (2.33) and Financial econometrics. Logarithms, exponentials, the normal distribution and small linear systems are assumed.

**Worksheet language.** Python, all nine lessons.

**Main references.** U.S. Treasury yield curve methodology; BIS Papers No 25; Ho 1992; Litterman and Scheinkman 1991; Redington 1952; Hagan and West 2006; Nelson and Siegel 1987; Svensson 1994; Diebold and Li 2006; the Federal Reserve's nominal yield curve data; Vasicek 1977; Cox, Ingersoll and Ross 1985; Hull and White 1990; Heath, Jarrow and Morton 1992; Merton 1974; Jarrow and Turnbull 1995; Duffie and Singleton 1999; Longstaff, Mithal and Neis 2005; the ARRC closing report; Bank Indonesia on INDONIA; Fisher and Weil 1971; QuantLib.

**Limits stated by the course and capstone.** The capstone platform is single-curve, without credit or optionality and without bid–ask spreads. Its README must state these limits, the interpolation and extrapolation choices, and the timing of the quotes. Credit is taught in 30.6 but is not part of the capstone.

## 31.x Advanced portfolio optimization & asset allocation

Course id `portfolio-optimization`. Build portfolios that survive estimation error: mean–variance with shrinkage, Black–Litterman in practice, risk parity and hierarchical risk parity, minimum variance, maximum diversification, fractional Kelly, transaction costs, robust and multi-period allocation.

| Lesson | Title                                                                         | Topic                                                                                                          |
| ------ | ----------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| 31.1   | Mean–variance optimization: Merton's frontier, estimation error and shrinkage | The closed-form frontier, minimum-variance and tangency portfolios, error sensitivity and covariance shrinkage |
| 31.2   | Black–Litterman in practice: calibration, confidence and constraints          | Consistent calibration, view confidence as Ω, the τ and δ traps, constraints as shrinkage                      |
| 31.3   | Risk parity and hierarchical risk parity                                      | Risk contributions, risk budgets by iteration, leverage, and HRP step by step                                  |
| 31.4   | Minimum variance, maximum diversification and the 1/N benchmark               | Long-only minimum variance and maximum diversification, optimality checks, why 1/N is hard to beat             |
| 31.5   | The Kelly criterion in continuous time: multi-asset and fractional Kelly      | Growth rates, single- and multi-asset Kelly, the cost of fractional Kelly and of overestimated returns         |
| 31.6   | Transaction costs: no-trade regions and trading partially toward an aim       | Linear and quadratic costs, no-trade bands, the Gârleanu–Pedersen adjustment rate, a convex rebalance          |
| 31.7   | Robust portfolio optimization: uncertainty sets for expected returns          | Box and ellipsoidal sets, robust counterparts, calibration from sampling error, over-conservatism              |
| 31.8   | Multi-period allocation: Merton, time diversification and receding horizons   | Merton's rule, horizon independence under i.i.d. returns, shortfall probability, model predictive control      |
| 31.9   | Capstone: a constrained, cost-aware multi-asset optimizer                     | Shrinkage, a view, turnover, long-only limits and a single-issuer cap in one certified optimizer               |

**Capstone.** A rebalancing engine in Python (numpy, scipy and cvxpy). The learner first changes the worksheet's view and lowers the issuer cap. The rubric covers data timing, the risk model, views, constraints with KKT certificates, costs, walk-forward evaluation against 1/N and minimum variance, compliance monitoring of a single-issuer limit (POJK 23/POJK.04/2016), and tests with a README.

**Prerequisites.**

- Required course: Quantitative Investment Analysis (`statistical-foundations`).
- Recommended: Financial econometrics & factor models; The strategy lab.
- Builds on: Black–Litterman (2.39), the fundamental law of active management (2.38) and The strategy lab. Matrix notation, covariance matrices and Lagrange multipliers are assumed.

**Worksheet language.** Python, all nine lessons.

**Main references.** Markowitz 1952; Merton 1972; Michaud 1989; Ledoit and Wolf 2004; Black and Litterman 1992; Jagannathan and Ma 2003; Maillard, Roncalli and Teïletche 2010; López de Prado 2016; Asness, Frazzini and Pedersen 2012; Clarke, de Silva and Thorley 2006; Choueifaty and Coignard 2008; DeMiguel, Garlappi and Uppal 2009; Kelly 1956; MacLean, Thorp and Ziemba 2011; Gârleanu and Pedersen 2013; Lobo, Fazel and Boyd 2007; Goldfarb and Iyengar 2003; Ceria and Stubbs 2006; Merton 1969; Samuelson 1969; Boyd et al. 2017; OJK's POJK 23/POJK.04/2016.

**Limits stated by the course and capstone.** The capstone README must say how it treats government securities and other holdings under the single-issuer limit and which rule text supports that. It must say that the regulatory limit has to be checked against the consolidated current rules, and that nothing in the project is investment advice.

## 32.x Deep learning for quantitative finance

Course id `deep-learning-finance`. Train MLPs, LSTMs, GRUs, temporal convolutional networks and transformers on financial sequences, use temporal fusion transformers and self-supervised representations, quantify uncertainty with ensembles and conformal intervals, calibrate, and build a chronological research pipeline.

| Lesson | Title                                                                           | Topic                                                                                                     |
| ------ | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| 32.1   | Multilayer perceptrons: forward pass, backpropagation and regularization        | A hand-computed MLP, a finite-difference gradient check, an SGD step, time-respecting regularization      |
| 32.2   | Recurrent networks: vanishing gradients, LSTM and GRU cells                     | Hand-run LSTM and GRU cells, gradient decay, and leak-free windows and state                              |
| 32.3   | Temporal convolutional networks: causal, dilated and residual                   | A causal dilated convolution by hand, its receptive field, and a perturbation test for causality          |
| 32.4   | Transformers for time series: attention, causal masks and patching              | Scaled dot-product attention with and without a mask, positional information, the cost patching saves     |
| 32.5   | Temporal Fusion Transformers: gating, variable selection and quantile loss      | A gated residual network, variable selection, the pinball loss and input classes                          |
| 32.6   | Self-supervised representations: contrastive losses, false negatives and probes | InfoNCE and its gradients, adjacent-day false negatives, a chronological linear probe                     |
| 32.7   | Ensembles and uncertainty: deep ensembles, MC dropout and conformal intervals   | Aleatoric and epistemic variance, exact MC-dropout variance, split-conformal intervals and their coverage |
| 32.8   | Calibrating network probabilities: reliability, ECE and temperature scaling     | Reliability, ECE, temperature fitted on a chronological fold, and probabilities to position size          |
| 32.9   | Capstone: a chronological, purged deep-learning research pipeline               | Purged walk-forward splits, train-only scaling, validation-only selection and a base-rate baseline        |

**Capstone.** Part 1 reruns the worksheet with the signal switched off (`phi = 0.0`) and asks the learner to explain the pipeline's verdict on noise. Part 2 builds the pipeline in PyTorch on a daily panel of at least 20 assets, cited or synthetic with a documented seed. The rubric covers point-in-time data, splits, fitting inside the fold, models against baselines, uncertainty, calibration, repeatability and cost-aware evaluation.

**Prerequisites.**

- Required course: Machine learning for stocks (`stock-machine-learning`).
- Recommended: Financial econometrics & factor models.
- Builds on: Machine learning for stocks (7.x), including purged validation and calibration, and Financial econometrics. Gradients, matrix products and the bias–variance trade-off are assumed.

**Worksheet language.** Python, all nine lessons.

**Main references.** Rumelhart, Hinton and Williams 1986; Gu, Kelly and Xiu 2020; Goodfellow, Bengio and Courville 2016; Hochreiter and Schmidhuber 1997; Gers, Schmidhuber and Cummins 2000; Cho et al. 2014; Fischer and Krauss 2018; Bai, Kolter and Koltun 2018; WaveNet; DeepLOB; Vaswani et al. 2017; Zeng et al. 2023; PatchTST; Lim et al. 2021; CPC and SimCLR; TS2Vec; Lakshminarayanan, Pritzel and Blundell 2017; Gal and Ghahramani 2016; Angelopoulos and Bates 2021; Gibbs and Candès 2021; Guo et al. 2017; Niculescu-Mizil and Caruana 2005; Sirignano and Cont 2019; scikit-learn's calibration and pitfalls guides.

**Limits stated by the course and capstone.**

- The worksheets compute small networks by hand, so every number can be checked. No network is trained at scale in the app.
- The capstone requires an explicit list of limitations with its cost-aware evaluation.

## 33.x Reinforcement learning & autonomous trading agents

Course id `rl-trading-agents`. Formulate trading as Markov decision processes, solve them by dynamic programming, learn with Q-learning, DQN, policy gradients, actor–critic and PPO, study multi-agent markets, shape risk-adjusted rewards, learn offline from logs, and train an execution agent in a simulator.

| Lesson | Title                                                                           | Topic                                                                                               |
| ------ | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| 33.1   | Markov decision processes: states, rewards, values and the Bellman equations    | A trading problem as an MDP, the Markov check, and exact policy evaluation three ways               |
| 33.2   | Dynamic programming: backward induction, value iteration and policy iteration   | Exact solutions, the contraction bound, and when dynamic programming fits                           |
| 33.3   | Q-learning and deep Q-networks: TD targets, convergence and overestimation      | Tabular Q-learning against the exact optimum, convergence conditions, DQN and Double DQN targets    |
| 33.4   | Policy gradients: the log-derivative trick, REINFORCE, baselines and GAE        | Softmax and Gaussian policy gradients, REINFORCE error, baselines and GAE                           |
| 33.5   | Actor–critic methods and PPO: critics, clipped surrogates and seed variance     | An actor–critic step, PPO's clipped loss, and comparing configurations across seeds                 |
| 33.6   | Multi-agent reinforcement learning: non-stationarity, equilibria and simulators | Non-stationarity, Nash equilibria of a quoting game, independent learners, centralized critics      |
| 33.7   | Reward shaping and risk-adjusted rewards: potentials, reward hacking, Sharpe    | Potential-based shaping, a naive bonus that changes the policy, risk penalties, differential Sharpe |
| 33.8   | Offline reinforcement learning: logs, importance sampling and conservatism      | Ordinary and weighted importance sampling, coverage, and a conservative penalty                     |
| 33.9   | Capstone: an execution agent against TWAP and the exact optimum, in simulation  | An exact solution, a tabular learner, and paired comparison on held-out episodes                    |

**Capstone.** Part 1 reruns the worksheet with independent price moves (`RHO = 0.5`) and asks what the optimum's gain over TWAP becomes. Part 2 builds an execution agent with Gymnasium and PyTorch in a documented simulated market. The rubric covers the environment, baselines, agent and reward, training and evaluation separation, statistics, stress tests under unseen regimes, offline evaluation, and controls with limitations.

**Prerequisites.**

- Required course: Deep learning for quantitative finance (`deep-learning-finance`).
- Recommended: Market microstructure & algorithmic execution.
- Builds on: Deep learning (32.x) and Machine learning for stocks. Microstructure (29.x) is recommended before the capstone, whose environment is an execution problem. The capstone also uses the bot course's pre-trade gates and halt rules (5.16 and 5.17).

**Worksheet language.** Python, all nine lessons.

**Main references.** Bellman 1957; Hambly, Xu and Yang 2023; Gymnasium; Watkins and Dayan 1992; Mnih et al. 2015; van Hasselt, Guez and Silver 2016; Williams 1992; Schulman et al. 2015 (GAE) and 2017 (PPO); Mnih et al. 2016; Stable-Baselines3; Buşoniu, Babuška and De Schutter 2008; Lowe et al. 2017; ABIDES; Ng, Harada and Russell 1999; Moody and Saffell 2001; Levine et al. 2020; Kumar et al. 2020 (CQL); Fujimoto, Meger and Precup 2019; Nevmyvaka, Feng and Kearns 2006; Ning, Lin and Jaimungal 2018; Almgren and Chriss 2001. Sutton and Barto's framework is named in the course source line but not linked.

**Limits stated by the course and capstone.** The capstone's limitations must state plainly that a simulated market is not the real market.

## 34.x Alternative data & financial NLP

Course id `alt-data-nlp`. Measure sentiment with finance-specific dictionaries and models, analyze earnings calls and filings, embed documents, classify news events, resolve entities, evaluate satellite, web and supply-chain data, and validate everything point in time.

| Lesson | Title                                                                            | Topic                                                                                                   |
| ------ | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| 34.1   | Financial sentiment: dictionaries, weighting, negation and labeled evaluation    | Finance word lists, tf-idf weighting, negation, precision, recall and F1 with standard errors           |
| 34.2   | Earnings-call transcripts: sections, speakers, evasiveness and event time        | Tone by section and speaker, an evasiveness proxy, peer z-scores, availability time                     |
| 34.3   | SEC filings: EDGAR keys, year-over-year text change and point-in-time XBRL facts | Accession numbers and acceptance times as keys, text-change measures, knowable XBRL values              |
| 34.4   | Document embeddings: pooling, cosine search, chunking and cutoff leakage         | Mean pooling, cosine ranking, chunking, and backtests inside a model's training window                  |
| 34.5   | News event classification: softmax models, macro-F1, thresholds and duplicates   | A softmax classifier, confusion matrix and macro-F1, thresholds, duplicates and coarse timestamps       |
| 34.6   | Entity resolution and knowledge graphs: identifiers, Fellegi–Sunter and exposure | Fellegi–Sunter weights, review bands, dated ticker maps, supply-chain shocks                            |
| 34.7   | Satellite, web and supply-chain data: nowcasts, panel drift and lead–lag tests   | Nowcast slopes, same-store indexes, inverse-variance blends, lead–lag tests on small samples            |
| 34.8   | Point-in-time validation: availability, backfill, decay, embargo and provenance  | Event against availability time, backfill effects, decay, embargo from delivery lags, provenance checks |
| 34.9   | Capstone: a point-in-time event-driven research system for filings and news      | Filings, news, entities, text features, an as-of join, an event study and a walk-forward signal         |

**Capstone.** An event-driven research system in Python (pandas, numpy, scikit-learn and statsmodels, with requests), on EDGAR filings and a news source the learner is licensed to use, or on documented synthetic data. The learner first moves one event's availability to an end-of-day batch and recomputes the event study. The rubric covers data access and licences, timestamps and the as-of join, point-in-time inputs, entity resolution, text features and baselines, the event study, walk-forward evaluation, and provenance and safety.

**Prerequisites.**

- Required course: Machine learning for stocks (`stock-machine-learning`).
- Recommended: Financial news to company & stock analysis; Deep learning for quantitative finance.
- Builds on: Machine learning for stocks (7.x) and Financial news (8.x), with lessons 2.22 (alternative data, text features and reproducibility) and 8.22 (AI and sentiment tools as supervised research aids).

**Worksheet language.** Python, all nine lessons.

**Main references.** Loughran and McDonald 2011 and their Master Dictionary; Tetlock 2007; Araci 2019 (FinBERT); Matsumoto, Pronk and Roelofsen 2011; Larcker and Zakolyukina 2012; the SEC's EDGAR APIs and Form 10-K instructions; Cohen, Malloy and Nguyen 2020; IDX XBRL; Mikolov et al. 2013; Devlin et al. 2019; Reimers and Gurevych 2019; Huang, Wang and Yang 2023; Boudoukh et al. 2019; Ke, Kelly and Xiu 2019; Gentzkow, Kelly and Taddy 2019; Fellegi and Sunter 1969; GLEIF; OpenFIGI; Cohen and Frazzini 2008; Zhu 2019; Henderson, Storeygard and Weil 2012; the SEC's App Annie action; Lo and MacKinlay 1990; Jegadeesh and Wu 2013.

**Limits stated by the course and capstone.**

- Lesson 34.5 classifies synthetic headlines, not a licensed news feed.
- The capstone treats document text as data, never as instructions. Its README must state its limitations and that nothing in it is investment advice.

## 35.x High-performance trading systems & quant engineering

Course id `hpc-trading-systems`. Design low-latency, event-driven trading infrastructure: lock-free queues, memory ordering, threads, SIMD and GPU batching, distributed market data with synchronized clocks, fault tolerance, and deterministic replay with event sourcing.

| Lesson | Title                                                                          | Topic                                                                                    | Worksheet |
| ------ | ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- | --------- |
| 35.1   | Low-latency architecture: the tick-to-trade path, tail budgets and measurement | Tail budgets, why percentiles do not add, open-loop measurement and coordinated omission | C         |
| 35.2   | Event-driven trading systems: decoding, sequencing and a single-writer book    | Big-endian feed decoding, a handler table, sequence checks and a state hash              | C         |
| 35.3   | Lock-free data structures: progress guarantees, CAS, ABA and memory order      | Progress guarantees, a CAS queue under interleaving, tagged indexes, release and acquire | C         |
| 35.4   | Multithreading and concurrency: data races, contention, queueing and schedules | Mutexes, atomics or messages; Amdahl and the Universal Scalability Law; queueing delay   | Python    |
| 35.5   | SIMD and GPU acceleration: layout, intensity, coalescing and batch size        | Bytes moved, vector lanes, the roofline, warp transactions, GPU batch break-even         | C         |
| 35.6   | Distributed market-data processing: line arbitration, ordering and clocks      | Line arbitration, partition keys, consumer lag, Lamport timestamps and clock limits      | Python    |
| 35.7   | Fault tolerance and recovery: replication, majority commit and failover        | Quorums, leader election under partition, failover time, an independent kill switch      | C         |
| 35.8   | Deterministic replay and event sourcing: journals, snapshots and checksums     | Full and snapshot replay, torn records, schema evolution, hidden inputs                  | C         |
| 35.9   | Capstone: a high-performance trading core in C with a Python control layer     | Parse, book, strategy, risk, kill switch, journal and replay in one deterministic core   | C         |

**Capstone.** A trading core in C17 or C++17 with a Python 3 control and analysis layer. The learner first changes the worksheet's kill rule from two severe rejects to three and reports the journal hash and the replay result. The rubric covers determinism, concurrency (ThreadSanitizer-clean), risk checks and the kill switch, journal and recovery, latency, a release check that replays journals through two builds, the control layer, and limitations.

**Prerequisites.**

- Required course: Algorithmic trading II: C & high-performance computing (`c-hpc-trading`).
- Recommended: Market microstructure & algorithmic execution.
- Builds on: lessons 9.17 (SIMD and vectorization), 9.20 (bounded queues, backpressure and memory ordering) and 9.24 (the C capstone). Microstructure (29.x) is recommended for the order-book parts.

**Worksheet language.** C17 for seven lessons; Python for 35.4 and 35.6.

**Main references.** The LMAX Disruptor paper and Fowler's LMAX architecture; Drepper 2007; Tene's wrk2 notes on coordinated omission; Fowler on event sourcing; Nasdaq TotalView-ITCH 5.0; Herlihy 1991; Michael and Scott 1996; cppreference on `memory_order`; Cambridge's C/C++11 processor mappings; Boehm and Adve 2008; Amdahl 1967; Gunther's Universal Scalability Law; Williams, Waterman and Patterson 2009 (roofline); NVIDIA's CUDA best practices guide; Lamport 1978; Apache Kafka documentation; Commission Delegated Regulation (EU) 2017/574 (RTS 25); Schneider 1990; Ongaro and Ousterhout 2014 (Raft); JPX on the 1 October 2020 failure; the SEC's Knight Capital action.

**Limits stated by the course and capstone.**

- Timings depend on the learner's machine. Only the printed counts and checksums are fixed.
- The capstone README must state what the core does not model: queue position, partial fills, exchange behaviour and the hardware the numbers came from.

## Specialist courses (36.x–43.x)

Eight specialist courses joined the catalogue on 2026-12-25, after a curriculum review that asked for Bayesian, time-series, causal, risk-engineering, FX, commodity, statistical-arbitrage and reproducibility courses. They have the same shape and builder as 28.x–35.x. The catalogue now holds 44 courses and 615 lessons.

| No. | Course id | Title | Academic track |
| --- | --- | --- | --- |
| 36 | `bayesian-quant-finance` | Bayesian quantitative finance | Quantitative Finance & Econometrics |
| 37 | `advanced-time-series` | Advanced time-series forecasting | Quantitative Finance & Econometrics |
| 38 | `causal-inference-finance` | Causal inference for finance | Quantitative Finance & Econometrics |
| 39 | `financial-risk-engineering` | Financial risk engineering | Portfolio & Risk Engineering |
| 40 | `fx-international` | FX & international finance | Portfolio & Risk Engineering |
| 41 | `commodity-quant` | Commodity quantitative finance | Portfolio & Risk Engineering |
| 42 | `stat-arb-ii` | Statistical arbitrage II | Quantitative Research & Machine Learning |
| 43 | `research-reproducibility` | Quantitative research reproducibility | Quantitative Research Practicum |

**The academic standard.** Every lesson meets the review's depth standard:
- mathematical foundations, with derivations and stated assumptions;
- verified references;
- a worksheet that reproduces the worked example;
- independent recomputation of every printed figure;
- a documented real-world case where one applies;
- a capstone with an eight-criterion rubric.

Two rules are enforced by the lesson validator for these courses:
- **Failure analysis.** WORKFLOW contains a `**When the model fails.**` paragraph that works a failure example with numbers.
- **Evidence label.** The body contains an `**Evidence.**` line saying whether the lesson rests on a theoretical model, a calibrated model, a synthetic experiment or historical observations.

**How they were checked.** Each course went through these steps:
1. **Plan.** Verified references and a nine-lesson plan, with every DOI checked through Crossref or OpenAlex.
2. **Draft.** Drafted by one author agent, with every lesson passing the validator. The validator builds the lesson through the real builder, runs the worksheet in the guided sandbox, renders the markdown through the lesson page's KaTeX pipeline, and checks `independent()`.
3. **Independent review.** The reviewer first answered the course's 36 questions blind, without the key, then checked formulas, conventions, sources and paper claims against their abstracts.
   - Blind scores: 36/36 for seven courses and 35/36 for one, where the miss was a guess and the key was confirmed against SR 26-2.
   - No answer key was wrong.
   - In total the reviews found 21 errors, 112 should-fix items and 166 nits.
4. **Fixes.** The authors applied the findings; rejections are listed below. The course was then spliced, and its generated test (`backend/tests/test_course_<slug>.py`) recomputes every worksheet figure independently.

**Partial rejections and open items:**
- 40.1 no longer states which rate the offshore IDR NDF fixes on, because no verified source was in the refs.
- 42 omits Petajisto's 100/200 bp figures, which could not be verified. Its restricted-constant Johansen values are checked by simulation only.
- 43.4 does not cite Mertens 2002, which is not in the verified refs.
- 38.5 does not state the IDR 10 tick band.
- 39.1's SA-CCR add-on statement rests on the reviewer's reading of CRE52.
- 37.2's Hannan condition matches the standard statement but was not checked against Lütkepohl's text.

**Real-world cases added:** `wti_april_2020` (CFTC interim staff report: the May contract opened at USD 17.73 after closing at USD 18.27 on 17 April and settled at minus USD 37.63), `fx_fixing_2014` and `snb_floor_2015`.

## How the courses were built and checked

Every course went through the same seven stages. A course joined the catalogue only after the last one.

1. **Research from primary sources.** Before drafting, each lesson had a fixed list of sources it may cite: the original papers (by DOI where one exists), regulators' and exchanges' own pages, standards, and library documentation. Drafts cite only those sources. Reviews added a few sources, each checked before use. A claim that no listed source supports is removed or reworded.
2. **Draft.** Each lesson is a structured record: id, unit, title, objective, principle, worked case, workflow, formulas, worksheet code, assignment, worked solution, four questions (two for practice, the others for the checkpoints and the final), references and key terms. Its worksheet reproduces every number in the worked example.
3. **Lesson checker.** A checker runs each worksheet as the lesson page runs it: in the guided Python runtime, or compiled as C17 with warnings treated as errors. It then compares every printed figure with an independent calculation written from the definitions with numpy or scipy, not copied from the lesson. A printed figure passes when it is within half a unit of its last printed decimal, or within one part in 10⁹ of a large value. C worksheets must also print their expected output exactly. The checker also enforces the lesson's shape.
4. **KaTeX render check.** Every markdown string of every lesson goes through the lesson page's own pipeline: `normalizeMarkdownMath` from `frontend/src/shared/components/MarkdownRenderer.tsx`, then remark-math, then KaTeX in strict mode. The check reports each formula KaTeX rejects, each strict-mode warning and each `$` left in plain text.
5. **Blind quiz review.** A reviewer receives the course's questions without the answer key and answers them. The answers are then graded against the key; a disagreement points to a wrong key, an ambiguous stem or a guessable distractor. The reviewer then reads the lessons for technical errors, unsupported claims, look-ahead in worked examples and wording problems.
6. **Fixes.** The author fixes each finding. The lesson goes back through the checker and the render check.
7. **Catalogue integration, only after the full suites pass.** The course's lessons are generated into `content/authoring/<course_id>_lessons.py`, its capstone brief into `content/projects/<course-id>/`, and its checker into `backend/tests/test_course_<course_id>.py`. The course id is added to `INTEGRATED`, and the catalogue and downloads are rebuilt (`npm run content:build`). Hard-coded catalogue counts in tests are updated, and the course gets a learning-resource link. The full backend suite, the frontend unit tests, the type check, the render check and ruff on the generated files must all pass before the course is committed.

### What stays in the repository

- `backend/tests/test_course_<course_id>.py` keeps stage 3 as a regression test. `test_worksheet_matches_independent_computation` runs every worksheet and compares its figures with the independent calculation. `test_course_shape` checks the lesson ids, the 4–4–1 unit layout, the two checkpoints and the final, the balance of answer-key positions (no position holds more than 60% of keys), two to twelve references per lesson, a real-world case and at least two key terms.
- `INTEGRATED` gates the catalogue. A course whose module exists but is not listed builds nothing, and prerequisites on a course that is not integrated are dropped.

### Integration history

| Commit    | Date       | Courses                                                                                                                                |
| --------- | ---------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `ec84937` | 2026-12-10 | Fixed income (30), Derivatives (28), Microstructure (29), Portfolio optimization (31), Deep learning (32), Alternative data & NLP (34) |
| `3771d96` | 2026-12-10 | Reinforcement learning (33)                                                                                                            |
| `e60cfff` | 2026-12-10 | High-performance trading systems (35), with the course-aware C project panel                                                           |

## Known limitations

- **Two checks are not in the test suites.** The render check (stage 4) and the blind review (stage 5) were run before integration but are not committed tests, so CI does not repeat them. `MarkdownRenderer.test.ts` tests `normalizeMarkdownMath` on fixed samples, but no test renders the whole catalogue. On `e28c3ad` the render check finds no problem in the 72 lessons of 28.x–35.x (3,615 formulas).
- **C checks need a compiler.** The C part of each worksheet test skips when the machine has no C compiler.
- **Worksheets are small by design.** The guided runtime has no numpy, PyTorch or other library, so worksheets compute small fictional examples by hand. Production libraries appear only in the capstones, which run on the learner's computer.
- **Capstones are self-assessed.** Quanta does not grade them. The generic `POST /api/v1/courses/{course_id}/capstone` route records a submission for any course id, but it checks content only for the MSME and data-hygiene capstones.
- **Required and recommended courses differ from the course text.** For example, the microstructure text asks learners to complete Quantitative Investment Analysis, but the catalogue only recommends it. The catalogue values drive the course map.
- **Regulatory and market rules are dated.** Lessons cite rules as their sources state them, for example Reg NMS, FINRA Rule 5310, POJK 23/POJK.04/2016, IDX trading rules and RTS 25. The portfolio and microstructure capstones tell learners to check the current rule text.

### Formula rendering in older lessons

Lessons 2.3, 2.34, 2.39, 3.27, 3.34, 3.37 and 14.9 predate these courses. Some of their inline formulas were shown as dollar amounts, because `normalizeMarkdownMath` keeps inline math that starts with a digit only when it contains a LaTeX command or an operator. `d037d2a` fixed them: the short spans are braced (`${1/N}$`), the renderer now treats the braced thousands separator `{,}` as LaTeX, and 14.9's literal `($)` is escaped. A render check of the whole catalogue now reports no KaTeX errors or strict-mode warnings. No committed test renders the whole catalogue; the check is a script run by hand.
