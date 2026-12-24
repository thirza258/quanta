"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 37.1-37.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_advanced_time_series.py."""

LESSONS = [
    {
        "id": '37.1',
        "part": 1,
        "title": 'State-space smoothing, missing data and maximum likelihood',
        "objective": 'Smooth a state-space model through a missing observation, evaluate and maximize its likelihood by prediction-error decomposition and EM, and recognize when a short sample cannot identify the variances.',
        "principle": r"""Lesson 3.38 ran the scalar Kalman filter for a time-varying beta, wrote its likelihood by prediction-error decomposition and stated the Rauch–Tung–Striebel smoother for a random walk. This lesson works in the general linear Gaussian form and adds what a nowcasting desk meets every month: releases that do not arrive, a smoother that never inverts a state variance matrix, estimation by EM, and a start with no prior information.

**The model and its assumptions.** For an observation vector $y_t$ and a hidden state $\alpha_t$,
$$y_t=Z\alpha_t+\varepsilon_t,\quad \varepsilon_t\sim N(0,H);\qquad \alpha_{t+1}=T\alpha_t+R\eta_t,\quad \eta_t\sim N(0,Q);\qquad \alpha_1\sim N(a_{1|0},P_{1|0}).$$
The disturbances are serially independent, independent of each other and of $\alpha_1$, and the system matrices are known functions of a parameter vector $\theta$. Write $a_{t|s}$ and $P_{t|s}$ for the mean and variance of $\alpha_t$ given data through date $s$. With $v_t=y_t-Za_{t|t-1}$, $F_t=ZP_{t|t-1}Z'+H$, $K_t=TP_{t|t-1}Z'F_t^{-1}$ and $L_t=T-K_tZ$, the filter predicts $a_{t+1|t}=Ta_{t|t-1}+K_tv_t$ and $P_{t+1|t}=TP_{t|t-1}L_t'+RQR'$. The local level used below has $Z=T=R=1$, $H=r$ and $Q=q$.

**Missing observations.** The update is a conditional expectation given the data actually seen. If $y_t$ is not released, the information set does not change, so the update is skipped: $a_{t|t}=a_{t|t-1}$, $P_{t|t}=P_{t|t-1}$, which is the same as setting $K_t=0$ and $L_t=T$. If only some elements of a vector are missing, keep the observed rows with a selection matrix $W_t$: use $W_ty_t$, $W_tZ$ and $W_tHW_t'$. Nothing is imputed. This is valid when the missingness is unrelated to the value that would have been seen; a release withheld because the number was bad breaks it. A forecast $h$ steps ahead is the same computation with the future treated as missing, which is why its variance grows with $h$.

**Likelihood with gaps.** Given the past, the innovations at observed dates are independent $N(0,F_t)$, so with $\mathcal O$ the set of observed dates,
$$\ln L(\theta)=-\tfrac12\sum_{t\in\mathcal O}\Big[\ln\lvert 2\pi F_t\rvert+v_t'F_t^{-1}v_t\Big].$$
A missing month removes a term; it does not add a zero.

**A smoother that does not invert P.** The Rauch–Tung–Striebel form of Lesson 3.38, generalized, uses $J_t=P_{t|t}T'P_{t+1|t}^{-1}$, which fails when $P_{t+1|t}$ is singular, for example when a state with no shock has been observed without error. Because the innovations are independent and carry the same information as the data,
$$a_{t|n}=a_{t|t-1}+\sum_{j\ge t,\ j\in\mathcal O}\operatorname{Cov}(\alpha_t,v_j)\,F_j^{-1}v_j .$$
The prediction error $x_t=\alpha_t-a_{t|t-1}$ evolves as $x_{t+1}=L_tx_t+R\eta_t-K_t\varepsilon_t$ and $v_j=Zx_j+\varepsilon_j$, so $\operatorname{Cov}(\alpha_t,v_j)=P_{t|t-1}L_t'L_{t+1}'\cdots L_{j-1}'Z'$. Collecting the sum from the end gives the backward recursion
$$r_{t-1}=Z'F_t^{-1}v_t+L_t'r_t,\qquad N_{t-1}=Z'F_t^{-1}Z+L_t'N_tL_t,$$
$$a_{t|n}=a_{t|t-1}+P_{t|t-1}r_{t-1},\qquad P_{t|n}=P_{t|t-1}-P_{t|t-1}N_{t-1}P_{t|t-1},$$
started at $r_n=0$ and $N_n=0$ (Durbin and Koopman 2012, chapter 4). At a missing date the first terms vanish and $L_t=T$, so $r$ and $N$ are only carried back through $T$. The output equals the Rauch–Tung–Striebel smoother (Rauch, Tung and Striebel 1965); only the bookkeeping differs.

**EM (Shumway and Stoffer 1982).** Treat the states as missing data. For the local level, the complete-data log likelihood is, up to constants,
$$-\tfrac{\lvert\mathcal O\rvert}{2}\ln r-\sum_{t\in\mathcal O}\frac{(y_t-\alpha_t)^2}{2r}-\tfrac{n-1}{2}\ln q-\sum_{t=2}^{n}\frac{(\alpha_t-\alpha_{t-1})^2}{2q}.$$
The E-step replaces each square by its smoothed expectation: $(y_t-a_{t|n})^2+P_{t|n}$, and $(a_{t|n}-a_{t-1|n})^2+P_{t|n}+P_{t-1|n}-2P_{t,t-1|n}$, where the lag-one smoothed covariance is $P_{t,t-1|n}=J_{t-1}P_{t|n}$ with $J_{t-1}=P_{t-1|t-1}/P_{t|t-1}$. The M-step sets $r$ to the average of the first expectation over the observed dates and $q$ to the average of the second over the $n-1$ transitions. Here the complete data are the states and the released months. Treating the unreleased reading as missing data too gives a variant that adds the current $r$ for that month and divides by $n$; both have the same fixed points. No iteration lowers the likelihood, but EM is slow near the optimum and gives no standard errors, so it is often followed by a quasi-Newton search on the prediction-error likelihood.

**Diffuse initialization.** When nothing is known about the first level, set $P_{1|0}=\kappa$ and let $\kappa$ grow. Then $F_1=\kappa+r$, the first log-likelihood term falls like $-\tfrac12\ln\kappa$ without bound, and $a_{1|1}\to y_1$ with $P_{1|1}\to r$: the first observation is used up fixing the level. The exact diffuse filter handles the $\kappa$ part analytically (Durbin and Koopman 2012, chapter 5); the approximate version uses a large finite $\kappa$ and leaves the first $d$ terms out of the likelihood by hand, $d$ being the number of diffuse states. Likelihoods that differ in this treatment cannot be compared.

**Evidence.** A synthetic experiment: five fictional months with one gap, run through a theoretical local-level model with chosen variances.""",
        "case": r"""The Cedar Nusantara nowcast desk tracks the underlying level of a fictional monthly activity index. The month-3 release missed the desk's deadline, so the data are 10.0, 10.6, (missing), 12.1 and 11.8. The desk uses a local level with $q=0.5$ and $r=1$, and before seeing month 1 it places a $N(10,4)$ prior on the month-1 level.

**Step 1: the forward pass.** Month 1 has $F_1=4+1=5$, innovation 0 and gain 0.8, so the filtered level is 10.0000 with variance 0.8000. Month 2 starts from $P_{2|1}=0.8+0.5=1.3$; the innovation 0.6 and gain 0.5652 give 10.3391 with variance 0.5652. Month 3 is missing, so there is no update: the filtered level stays at 10.3391 while the variance grows to 1.0652. Month 4 starts from 1.5652, the largest predicted variance since the prior, so its gain is 0.6102, and the innovation 1.7609 moves the level to 11.4136 (variance 0.6102). Month 5 has predicted variance 1.1102, innovation 0.3864 and gain 0.5261, giving 11.6169 with variance 0.5261.

**Step 2: the likelihood.** The four released months contribute $-1.7237$, $-1.4137$, $-1.9943$ and $-1.3277$, for a log likelihood of $-6.4593$. The gap contributes no term.

**Step 3: the backward pass.** Starting from $r_5=0$ and $N_5=0$, month 5 gives $r_4=0.1831$ and $N_4=0.4739$, and month 4 gives $r_3=0.7578$ and $N_3=0.4618$. Month 3 is missing and $T=1$, so $r_2$ and $N_2$ keep the same values. Then
$$a_{3|5}=10.3391+1.0652\times0.7578=11.1464,\qquad P_{3|5}=1.0652-1.0652^2\times0.4618=0.5412.$$
The smoothed path is 10.4723, 10.7675, 11.1464, 11.5253 and 11.6169, with variances 0.4659, 0.4177, 0.5412, 0.4337 and 0.5261. At the gap the variance falls from 1.0652 to 0.5412, because month 4's reading now constrains month 3 from the other side. Months 1 and 2 move up as well, toward the later, higher readings. Month 5 is unchanged, as it must be at the end of the sample.

**Step 4: one EM step.** The lag-one smoothed covariances $P_{t,t-1|5}$ for months 2 to 5 are 0.2570, 0.2871, 0.2952 and 0.2892. Averaging the expected squared measurement errors over the four released months gives $r=0.6146$, and averaging the expected squared level changes over the four transitions gives $q=0.4757$. At these values the log likelihood rises from $-6.4593$ to $-6.1188$, as EM guarantees.

**Step 5: a diffuse start.** Replace the prior variance 4 by $\kappa=10^6$. The first term becomes $-7.8267$ and keeps falling as $\kappa$ grows, while the other three terms sum to $-4.7538$ and barely move. That second number is what a package reports after leaving out the first term.""",
        "workflow": r"""**Tools.** statsmodels writes the local level as `UnobservedComponents` and accepts `np.nan` for a missing month. The recipe reproduces the example (statsmodels 0.15):

```python
import numpy as np
import statsmodels.api as sm

y = np.array([10.0, 10.6, np.nan, 12.1, 11.8])            # month 3 not released
mod = sm.tsa.UnobservedComponents(y, level="llevel")       # params: sigma2.irregular, sigma2.level
mod.initialize_known(np.array([10.0]), np.array([[4.0]]))  # N(10, 4) prior on month 1
mod.loglikelihood_burn = 0                                 # proper prior: keep every term
res = mod.smooth([1.0, 0.5])                               # r = 1, q = 0.5
print(round(res.llf, 4))                                   # -6.4593
print(res.smoothed_state[0].round(4))                      # 10.4723 ... 11.6169
print(res.smoothed_state_cov[0, 0].round(4))               # month 3: 0.5412
print(res.smoothed_state_autocov[0, 0].round(4))           # Cov(level[t+1], level[t] | all data)
fit = mod.fit(start_params=[1.0, 0.5], disp=False)
print(fit.params.round(4), round(fit.llf, 4))              # [0. 0.525] -5.2489
```

Two defaults matter. In statsmodels 0.15 this model keeps `loglikelihood_burn = 1` even after `initialize_known`, so without the reset line it reports the likelihood without month 1. Its default start is an approximate diffuse prior with $\kappa=10^6$ and one burned term, which reports $-4.7538$ here, the Step 5 number. `fit` maximizes the prediction-error likelihood by quasi-Newton. statsmodels has no generic EM for this model (`DynamicFactorMQ` in Lesson 37.3 uses EM), but an EM loop takes a few lines from `smoothed_state`, `smoothed_state_cov` and `smoothed_state_autocov`.

**Diagnostics.**
- Standardized innovations $v_t/\sqrt{F_t}$ at released dates should look like independent standard normal draws. statsmodels 0.15 stores 0 for the missing month in `standardized_forecasts_error`, so drop that month before a normality test, or the gap counts as a perfect forecast.
- Smoothed variances never exceed filtered ones, and the smoothed and filtered values agree at the last date. A violation usually means the code has misaligned the time index.
- Profile the likelihood over each variance separately, and report any estimate at zero.
- Count the dates that enter the likelihood. `res.nobs` counts all five months, including the gap.

**When the model fails.** Two failures show up even in this small example.
- *Look-ahead.* The smoothed month-1 level, 10.4723, is built from months 2 to 5. A backtest that acts on it in month 1 uses information that arrived up to four months later; the desk knew only the filtered 10.0000, a difference of 0.4723. A smoothed series with its gaps filled looks like data, which makes this mistake easy.
- *A flat likelihood that runs to the boundary.* With $r$ fixed at 1, $q=0$, 0.25, 0.5 and 1 give log likelihoods of $-6.7150$, $-6.4556$, $-6.4593$ and $-6.6160$. The best value on $[0,1]$ is $q=0.3535$ with log likelihood $-6.4434$, so the likelihood-ratio statistic against a constant level is 0.54. At this boundary the null law is non-standard, because the estimate of $q$ is exactly zero with positive probability, so neither the usual $\chi^2_1$ value 3.84 nor the 2.71 of a simple 50:50 mixture is exact; 0.54 is far below both. Four readings give almost no evidence against a fixed level. Freeing $r$ makes it worse. After 20 EM steps the estimates are $q=0.5106$ and $r=0.0511$ (log likelihood $-5.3500$), still crawling toward $r=0$, where the maximum is $q=0.525$ with log likelihood $-5.2489$. With no measurement noise the released months are exact readings of the level, and the increments 0.6, 1.5 (over two months) and $-0.3$ give $q=(0.36+2.25/2+0.09)/3=0.525$. A desk that knows its index is measured with error should not accept that estimate. It should fix the signal-to-noise ratio from a longer history, use a prior, or report that the sample cannot separate the two variances. Hessian standard errors are invalid at a boundary.

**What to report.** Report the initialization (a known prior, or approximate or exact diffuse, with $\kappa$ and the number of terms left out), the number of dates in the likelihood, each variance estimate with a flag if it sits at zero, and which series fed each decision: filtered values for anything dated, smoothed values only for describing history.""",
        "formula": "r_{t-1}=Z'F_t^{-1}v_t+L_t'r_t,\\qquad a_{t|n}=a_{t|t-1}+P_{t|t-1}\\,r_{t-1},\\qquad \\ln L(\\theta)=-\\tfrac12\\sum_{t\\in\\mathcal O}\\Big[\\ln\\lvert 2\\pi F_t\\rvert+v_t'F_t^{-1}v_t\\Big]",
        "language": 'python',
        "code": r"""from math import log, pi
import numpy as np

# Cedar Nusantara activity index; month 3 missed the deadline.
y = [10.0, 10.6, 0.0, 12.1, 11.8]
obs = [1, 1, 0, 1, 1]     # 1 = released, 0 = missing (the 0.0 above is a placeholder)
q = 0.5                   # level variance
r = 1.0                   # measurement noise variance
a1 = 10.0                 # prior mean of the month-1 level, before month 1 is seen
p1 = 4.0                  # prior variance of the month-1 level
idx = np.array(range(5))

def kfilter(qq, rr, pa, show):
    # Forward pass. Returns [loglik, first term, a(t|t-1), P(t|t-1), a(t|t), P(t|t), v, F].
    a = a1
    p = pa
    ll = 0.0
    first = 0.0
    ap = idx * 0.0
    pp = idx * 0.0
    af = idx * 0.0
    pf = idx * 0.0
    vv = idx * 0.0
    ff = idx * 0.0
    for t in range(5):
        ap = np.where(idx == t, a, ap)
        pp = np.where(idx == t, p, pp)
        if show == 1:
            print(f"Month {t + 1} predicted variance:", f"{p:.4f}")
        if obs[t] == 1:
            f = p + rr
            v = y[t] - a
            k = p / f
            term = -0.5 * (log(2 * pi * f) + v * v / f)
            if t == 0:
                first = term
            ll += term
            a = a + k * v
            p = p * (1 - k)
            vv = np.where(idx == t, v, vv)
            ff = np.where(idx == t, f, ff)
            if show == 1:
                print(f"Month {t + 1} innovation:", f"{v:.4f}")
                print(f"Month {t + 1} gain:", f"{k:.4f}")
                print(f"Month {t + 1} log-likelihood term:", f"{term:.4f}")
        else:
            if show == 1:
                print(f"Month {t + 1}: not released, update skipped")
        if show == 1:
            print(f"Month {t + 1} filtered level:", f"{a:.4f}")
            print(f"Month {t + 1} filtered variance:", f"{p:.4f}")
        af = np.where(idx == t, a, af)
        pf = np.where(idx == t, p, pf)
        p = p + qq
    return [ll, first, ap, pp, af, pf, vv, ff]

def ksmooth(res, show):
    # Backward pass: r and N start at zero after month 5; a gap only carries them back.
    ap = res[2]
    pp = res[3]
    vv = res[6]
    ff = res[7]
    rb = 0.0
    nb = 0.0
    am = idx * 0.0
    pm = idx * 0.0
    for i in range(5):
        t = 4 - i
        if obs[t] == 1:
            lt = 1 - pp[t] / ff[t]
            rb = vv[t] / ff[t] + lt * rb
            nb = 1 / ff[t] + lt * lt * nb
        if show == 1:
            print(f"Backward r computed at month {t + 1}:", f"{rb:.4f}")
            print(f"Backward N computed at month {t + 1}:", f"{nb:.4f}")
        am = np.where(idx == t, ap[t] + pp[t] * rb, am)
        pm = np.where(idx == t, pp[t] - pp[t] * pp[t] * nb, pm)
    return [am, pm]

def em_step(qq, rr):
    # One EM iteration: complete data = states and released months.
    res = kfilter(qq, rr, p1, 0)
    sm = ksmooth(res, 0)
    am = sm[0]
    pm = sm[1]
    pf = res[5]
    pp = res[3]
    sr = 0.0
    nobs = 0
    for t in range(5):
        if obs[t] == 1:
            sr += (y[t] - am[t]) * (y[t] - am[t]) + pm[t]
            nobs += 1
    sq = 0.0
    for t in range(1, 5):
        lag = pf[t - 1] / pp[t] * pm[t]
        sq += (am[t] - am[t - 1]) * (am[t] - am[t - 1]) + pm[t] + pm[t - 1] - 2 * lag
    return [sq / 4, sr / nobs]

base = kfilter(q, r, p1, 1)
print("Log-likelihood:", f"{base[0]:.4f}")
sm = ksmooth(base, 1)
for t in range(5):
    print(f"Month {t + 1} smoothed level:", f"{sm[0][t]:.4f}")
    print(f"Month {t + 1} smoothed variance:", f"{sm[1][t]:.4f}")
print("Month 1 smoothed minus filtered:", f"{sm[0][0] - base[4][0]:.4f}")

for t in range(1, 5):
    lag = base[5][t - 1] / base[3][t] * sm[1][t]
    print(f"Lag-one smoothed covariance, month {t + 1}:", f"{lag:.4f}")
step = em_step(q, r)
print("EM step, level variance q:", f"{step[0]:.4f}")
print("EM step, noise variance r:", f"{step[1]:.4f}")
print("Log-likelihood after one EM step:", f"{kfilter(step[0], step[1], p1, 0)[0]:.4f}")

dif = kfilter(q, r, 1000000.0, 0)
print("Diffuse start, first term:", f"{dif[1]:.4f}")
print("Diffuse start, other terms:", f"{dif[0] - dif[1]:.4f}")

# When the model fails: a flat likelihood in q, and a joint maximum on the boundary r = 0.
for g in [0.0, 0.25, 0.5, 1.0]:
    print(f"Log-likelihood at q = {g}, r = 1:", f"{kfilter(g, 1.0, p1, 0)[0]:.4f}")
lo = 0.0
hi = 1.0
for i in range(40):
    m1 = lo + 0.382 * (hi - lo)
    m2 = lo + 0.618 * (hi - lo)
    if kfilter(m1, 1.0, p1, 0)[0] < kfilter(m2, 1.0, p1, 0)[0]:
        lo = m1
    else:
        hi = m2
qhat = (lo + hi) / 2
llhat = kfilter(qhat, 1.0, p1, 0)[0]
print("Best q with r = 1:", f"{qhat:.4f}")
print("Log-likelihood at the best q:", f"{llhat:.4f}")
lr = 2 * (llhat - kfilter(0.0, 1.0, p1, 0)[0])
print("LR statistic against a constant level:", f"{lr:.2f}")
qe = q
rem = r
for i in range(20):
    step = em_step(qe, rem)
    qe = step[0]
    rem = step[1]
print("EM after 20 steps, q:", f"{qe:.4f}")
print("EM after 20 steps, r:", f"{rem:.4f}")
print("EM after 20 steps, log-likelihood:", f"{kfilter(qe, rem, p1, 0)[0]:.4f}")
qb = (0.6 * 0.6 + 1.5 * 1.5 / 2 + 0.3 * 0.3) / 3
print("Boundary estimate of q (r = 0):", f"{qb:.4f}")
print("Log-likelihood at the boundary:", f"{kfilter(qb, 0.0, p1, 0)[0]:.4f}")""",
        "expected": None,
        "task": 'The desk refits with q = 0.25, keeping r = 1 and the N(10, 4) prior on the month-1 level. In the new sample month 4 is missing and month 3 was released: 10.0, 10.6, 11.0, (missing), 11.8. Compute the filtered level and variance in every month, the smoothed level and variance in month 4, the log likelihood, and q and r after one EM step that averages over the released months. Then explain why the smoothed variance at the gap is lower than the filtered one, and which of the two estimates a decision dated month 4 may use.',
        "solution": "Forward pass: month 1 has F = 5 and gain 0.8, so the level is 10.0000 with variance 0.8000. Month 2 starts from 0.8 + 0.25 = 1.05, so F = 2.05, the gain is 0.5122 and the innovation 0.6 gives 10.3073 (variance 0.5122). Month 3 starts from 0.7622, so the gain is 0.4325 and the innovation 0.6927 gives 10.6069 (variance 0.4325). Month 4 is missing, so the level stays at 10.6069 and the variance grows to 0.4325 + 0.25 = 0.6825. Month 5 starts from 0.9325, so the gain is 0.4825 and the innovation 1.1931 gives 11.1826 (variance 0.4825). The four released months give a log likelihood of −6.0443. The backward pass gives a smoothed month-4 level of 11.0283 with variance 0.4415. One EM step gives q = 0.2393 and r = 0.5484, and the log likelihood rises to −5.5605. The smoothed variance at the gap (0.4415) is below the filtered 0.6825 because month 5's reading constrains month 4 from the other side, while the filter has only months 1 to 3. A decision dated month 4 may use only the filtered 10.6069, because the smoothed 11.0283 is built partly from month 5, which had not yet been released.",
        "questions": [
            ("A local-level model has level variance q = 0.4 and noise variance r = 1. After month 6 the filtered variance of the level is 0.6. Month 7's reading is not released; month 8's is. What is the Kalman gain at month 8?", '0.583', '0.500', '0.474', 'The predicted variance for month 7 is 0.6 + 0.4 = 1.0. With no reading there is no update, so the variance grows again to 1.4 for month 8, and the gain is 1.4/(1.4 + 1) = 0.583. The figure 0.500 adds q only once (1.0/2.0). The figure 0.474 treats the missing month as a reading equal to its forecast: that shrinks the variance to 0.5 as if information had arrived, then 0.9/1.9 = 0.474.'),
            ('A nowcasting backtest fits a state-space model to the full sample, stores the smoothed level for each month t and trades on it in month t. What is wrong with the test?', 'Each stored level uses data released after month t, so the test has look-ahead', 'Smoothed levels are noisier than filtered levels, so the test understates skill', 'Smoothing alters only months with missing data, so the test is unaffected', 'A smoothed state at month t conditions on the whole sample, including later releases, so its use at month t is look-ahead. A decision at month t may use only the filtered state, which conditions on data through t. Smoothed values are less noisy, not more (their variance is never above the filtered one), and smoothing revises every month except the last, not only the gaps.'),
            ('An EM iteration for a local-level model uses a five-month sample in which four months were released. At those four months the squared smoothed residuals (y_t minus the smoothed level, squared) are 0.30, 0.25, 0.10 and 0.35, and the smoothed state variances are 0.20, 0.45, 0.30 and 0.45. Treating the states and the released months as the complete data, what is the M-step value of the noise variance r?', '0.600', '0.250', '0.480', 'The M-step averages E[(y_t − level_t)²] = squared smoothed residual + smoothed variance over the released months: (1.00 + 1.40)/4 = 0.600. The figure 0.250 ignores the smoothed variances and treats the smoothed levels as known, which biases r downward. The figure 0.480 divides by all five months, although the unreleased month contributes no measurement term under this choice of complete data.'),
            ("A local-level model starts from an approximate diffuse prior with variance 1,000,000 on the first level. Why does software leave the first observation's term out of the log likelihood?", 'The term falls without bound as the prior variance grows and says little about q or r', 'The term depends strongly on q, so keeping it would bias the estimated level variance', 'The term turns positive for a large prior and would push the log likelihood above zero', 'With prior variance κ the first prediction-error variance is κ + r, so the first term behaves like −½ ln κ: about −7.83 at κ = 1,000,000 when r = 1, and lower still as κ grows, while it hardly depends on q or r. Keeping it would make the likelihood depend on an arbitrary κ. The term is negative, not positive, and it does not involve q at all, because q first enters the prediction for month 2; the first observation is simply used up in fixing the initial level.'),
        ],
        "references": [
            ('Durbin and Koopman 2012 · Time Series Analysis by State Space Methods', 'https://doi.org/10.1093/acprof:oso/9780199641178.001.0001'),
            ('Shumway and Stoffer 1982 · An approach to time series smoothing and forecasting using the EM algorithm', 'https://doi.org/10.1111/j.1467-9892.1982.tb00349.x'),
            ('Rauch, Tung and Striebel 1965 · Maximum likelihood estimates of linear dynamic systems', 'https://doi.org/10.2514/3.3166'),
            ('Kalman 1960 · A New Approach to Linear Filtering and Prediction Problems', 'https://doi.org/10.1115/1.3662552'),
        ],
        "terms": [
            ('Smoothed state', 'The estimate of a hidden state at date t from the whole sample, including data released after t. It describes history best but cannot drive a decision taken at t.'),
            ('Diffuse initialization', 'Starting a filter with an effectively infinite prior variance for states nothing is known about. The first observations are used up fixing those states; the approximate treatment leaves their likelihood terms out, while the exact diffuse likelihood keeps terms free of the prior variance.'),
            ('EM algorithm', 'An iterative estimator that alternates between expected complete-data statistics under the current parameters (here from the smoother) and maximizing over the parameters. The likelihood never falls between iterations.'),
        ],
    },
    {
        "id": '37.2',
        "part": 1,
        "title": 'VARMA identification and structural VARs: orderings and sign restrictions',
        "objective": 'Explain why a VARMA representation needs identifying restrictions, compute structural impulse responses under two recursive orderings, and derive the set of responses that sign restrictions leave open.',
        "principle": r"""Lesson 3.16 estimated a VAR, tested predictive causality and introduced orthogonalized impulse responses through a Cholesky factor. This lesson asks the two identification questions that 3.16 left open. When is a VARMA representation unique? And what does a "structural shock" mean when an ordering or a set of signs, rather than the data, defines it?

**VARMA and its moving-average form.** A VARMA($p,q$) model for an $m$-vector is
$$A(L)y_t=M(L)e_t,\qquad A(L)=I_m-A_1L-\dots-A_pL^p,\qquad M(L)=I_m+M_1L+\dots+M_qL^q,$$
with $e_t$ white noise of covariance $\Sigma$, and $\det A(z)\neq0$ and $\det M(z)\neq0$ for $\lvert z\rvert\le1$ (stationary and invertible). The second moments of $y_t$, and so a Gaussian likelihood, depend on the parameters only through $\Sigma$ and $\Psi(L)=A(L)^{-1}M(L)=\sum_j\Psi_jL^j$. The model is identified when only one pair $(A,M)$ of the allowed orders produces a given $\Psi$.

**Two ways uniqueness fails.** In one dimension, common factors cancel: $(1-0.5L)y_t=(1-0.5L)e_t$ is white noise, and so is every ARMA(1,1) with equal autoregressive and moving-average roots. Vectors add a failure with no scalar analogue. Any operator $U(L)$ whose determinant is a non-zero constant (a unimodular operator) can multiply both sides, giving a new representation of the same $\Psi$, sometimes with the same orders. Take a nilpotent matrix $N$, with $N^2=0$. Then $(I_m-NL)^{-1}=I_m+NL$, so $y_t=e_t+Ne_{t-1}$, and because $(I_m-cNL)(I_m+NL)=I_m+(1-c)NL$,
$$(I_m-cNL)\,y_t=\big(I_m+(1-c)NL\big)\,e_t\qquad\text{for every }c .$$
A whole line of VARMA(1,1) coefficient pairs fits the data equally well, and an optimizer can wander along it.

**Identification conditions.** Hannan (1969) gave conditions under which the representation is unique. With both operators normalized to start at $I_m$ and $p$, $q$ their orders, the two operators must have no common left factor other than a unimodular one (they are left coprime), and the highest-lag coefficients stacked side by side, $[A_p:M_q]$, must have full row rank. In the nilpotent example the operators are left coprime for every $c$, since $\det(I_m-cNL)=1$, but $[cN:(1-c)N]$ has rank 1 in two dimensions, so the rank condition fails. Practical parameterizations that guarantee uniqueness, such as the echelon form built on Kronecker indices, are surveyed by Lütkepohl (2006). Many forecasters avoid the issue by fitting a longer pure VAR, whose coefficients are always identified.

**Structural shocks.** Write the reduced-form errors as $u_t=B\varepsilon_t$, with structural shocks that are uncorrelated and have unit variance, so $\Sigma=BB'$. The symmetric $\Sigma$ supplies $m(m+1)/2$ equations for $m^2$ unknowns, so $m(m-1)/2$ restrictions are needed, one when $m=2$. Every solution has the form $B=PQ$, with $P$ the Cholesky factor and $Q$ orthogonal. If $BB'=PP'$, then $Q=P^{-1}B$ satisfies $QQ'=P^{-1}BB'P'^{-1}=I$. The impulse responses are $\Theta_h=\Psi_hB$, and $\Psi_h=A^h$ for a VAR(1).

**Recursive identification.** A lower-triangular $B$ makes the first variable respond on impact only to the first shock. The ordering is an economic claim. Putting the policy rate first says the central bank ignores the month's inflation shock while inflation can react to policy at once; putting it last says the opposite.

**Sign restrictions.** Uhlig (2005) proposed keeping every rotation $Q$ whose responses have the signs theory predicts, for example that a tightening raises the rate and does not raise inflation. Whatever summary is then reported, what the restrictions identify is a set. With $m=2$, $Q$ is a rotation by an angle $\theta$, and reflections only flip a column's sign. The candidate policy impact is $b(\theta)=P(\cos\theta,\sin\theta)'$. Each restriction keeps a half-circle of angles (an arc of length $\pi$), so the identified set is an arc whose ends are where a restriction holds with equality. In two variables, an end where one variable's impact is exactly zero is a recursive ordering. Larger systems draw $Q$ at random, usually uniformly through the QR decomposition of a Gaussian matrix (Rubio-Ramírez, Waggoner and Zha 2010).

**What a set is, and what it is not.** The data pin down $P$ and $A$, never $\theta$. The share of rotations accepted is a property of the uniform measure placed on $Q$, not a probability that the restrictions hold. [Baumeister and Hamilton 2015](https://doi.org/10.3982/ECTA12356) show that this uniform measure is itself an informative prior on the responses. Fry and Pagan (2011) add that the pointwise median of the accepted responses, taken separately at each horizon and for each variable, generally comes from different rotations. No single structural model produces the "median response" that is so often plotted.

**Evidence.** A theoretical model with chosen parameters; nothing is estimated from data.""",
        "case": r"""The Cedar Nusantara desk models monthly deviations of a fictional policy rate and inflation from their means, in percentage points, with a VAR(1):
$$A=\begin{pmatrix}0.5&0.1\\0.2&0.4\end{pmatrix},\qquad \Sigma=\begin{pmatrix}1&0.3\\0.3&0.5\end{pmatrix}.$$

**Step 1: stability.** The trace is 0.9 and the determinant 0.18, so the eigenvalues are $(0.9\pm\sqrt{0.81-0.72})/2$, that is 0.6000 and 0.3000. Both are inside the unit circle, so every response dies out.

**Step 2: rate first.** The Cholesky factor has $p_{11}=1$, $p_{21}=0.3$ and $p_{22}=\sqrt{0.5-0.09}=0.6403$. A one-standard-deviation policy shock raises the rate by 1.0000 and inflation by 0.3000 on impact. One month later the responses are 0.5300 and 0.3200, and after two months 0.2970 and 0.2340. Inflation rises after a tightening. That "price puzzle" comes from the ordering and the positive covariance, not from any finding about policy.

**Step 3: inflation first.** Reversing the order gives the factor entries $c_{22}=\sqrt{0.5}=0.7071$, $c_{12}=0.3/0.7071=0.4243$ and $c_{11}=\sqrt{1-0.18}=0.9055$. The policy shock, now ordered second, raises the rate by 0.9055 and leaves inflation unchanged on impact by construction. One month later the responses are 0.4528 and 0.1811, and after two months 0.2445 and 0.1630. The data and the likelihood are the same, yet inflation's impact response is 0.3 in one ordering and 0 in the other.

**Step 4: sign restrictions on impact.** Keep the rotations under which the policy shock raises the rate and lowers inflation on impact. The desk scans 720 angles offset by half a step, so that no angle lands exactly on a boundary, and accepts 130 of them, a share of 0.1806. Bisection on the boundary condition $p_{21}\cos\theta+p_{22}\sin\theta=0$ gives an exact share of 0.1803. Across the accepted grid, inflation's impact runs from $-0.6390$ to $-0.0018$, and the exact set is the open interval from $-0.6403$ to 0. Both ends are recognizable. At the upper end inflation's impact is zero: that is the inflation-first policy shock of Step 3. At the lower end the rate's impact is zero, with impact vector $(0,-0.6403)$: that is the rate-first inflation shock with its sign flipped, hardly a policy shock at all.

**Step 5: a VARMA that is not unique.** Take $N=\begin{pmatrix}0&0.8\\0&0\end{pmatrix}$, so $N^2=0$. With $c=0$ the model is a pure VMA(1); with $c=0.5$ it is a VARMA(1,1) with $A_1=M_1=\begin{pmatrix}0&0.4\\0&0\end{pmatrix}$. Both give the moving-average coefficients $\Psi_1$ with upper-right entry 0.8000 and $\Psi_2=0$ (sum of absolute entries 0.0000), so they have identical autocovariances and identical likelihoods.""",
        "workflow": r"""**Tools.** statsmodels estimates the reduced form; the identification step is a few lines of numpy. The recipe below keeps the policy shocks that pass the impact signs (statsmodels 0.15, numpy 2):

```python
import numpy as np
from statsmodels.tsa.api import VAR

res = VAR(data).fit(1)                     # data: T x 2 array, columns (rate, inflation)
A = res.coefs[0]                           # VAR(1) coefficient matrix
P = np.linalg.cholesky(res.sigma_u)        # rate-first recursive impact matrix
rng = np.random.default_rng(7)
kept = []
for _ in range(10000):
    q, r = np.linalg.qr(rng.standard_normal((2, 2)))
    q = q @ np.diag(np.sign(np.diag(r)))   # uniform (Haar) draw of an orthogonal matrix
    for j in range(2):                     # each column is a candidate policy shock
        b = P @ q[:, j]
        if b[0] < 0:
            b = -b                         # normalize: the shock raises the rate
        if b[1] < 0:
            kept.append(np.concatenate([b, A @ b]))
kept = np.array(kept)
print(kept[:, 1].min(), kept[:, 1].max())  # identified set for the inflation impact
```

`res.irf(10).orth_irfs` gives the recursive responses in the column order of `data`, so reordering the columns changes the identification. `sm.tsa.VARMAX(data, order=(1, 1))` fits a VARMA by maximum likelihood without imposing an echelon form, and statsmodels warns that such estimates are "not generically robust, due especially to identification issues."

**Diagnostics.**
- Check that the eigenvalues of the companion matrix lie inside the unit circle before reading any response.
- Report recursive responses under every ordering that is economically defensible, not only the one that looks best.
- For a sign-restricted model, report the bounds of the set at each horizon. Treat the acceptance share as a diagnostic of how tight the restrictions are, never as evidence.
- For a VARMA, check the rank condition on $[A_p:M_q]$, or fit an echelon form. Coefficients that drift between runs while the likelihood stays put signal a ridge.

**When the model fails.** The signs were imposed on impact only, and the desk wants to know what happens next month. Across the accepted grid, inflation's response one month after the shock runs from −0.2547 to 0.1802. The exact set is the open interval from −0.2561 to 0.1811. Here its ends are again at the two recursive shocks, because the one-month response is monotone along the arc (in general a later-horizon extreme can lie inside the arc): $a_{22}\,b_2=0.4\times(-0.6403)=-0.2561$ when the rate's impact is zero, and $a_{21}\,b_1=0.2\times0.9055=0.1811$ when inflation's is. Even the sign of next month's inflation response is not identified. A statement that "a tightening lowers inflation" was assumed for the impact month and learned for no later month. Adding a restriction at one month would narrow the set, but only by assuming more of the answer. The lower end of the arc also shows a subtler failure. Shocks there barely move the rate, so normalizing them to a 25-basis-point rate move would inflate their inflation response without bound. Finally, the pointwise median of such a set mixes rotations (Fry and Pagan 2011), so it is not the response of any one model.

**What to report.** State the identifying assumptions in economic language and the measure used to draw $Q$. Report the full set, or its bounds, at each horizon and for each variable. If a single model must be shown, choose one accepted rotation and show all its responses together, rather than medians taken one horizon at a time.""",
        "formula": "\\Sigma=BB',\\qquad B=PQ,\\quad QQ'=I,\\qquad \\Theta_h=\\Psi_hB,\\qquad b(\\theta)=P\\begin{pmatrix}\\cos\\theta\\\\ \\sin\\theta\\end{pmatrix}",
        "language": 'python',
        "code": r"""from math import sqrt, sin, cos, pi

# Cedar Nusantara monthly VAR(1) for (policy rate, inflation), deviations in percentage points.
a11 = 0.5
a12 = 0.1
a21 = 0.2
a22 = 0.4
s11 = 1.0
s12 = 0.3
s22 = 0.5

tr = a11 + a22
det = a11 * a22 - a12 * a21
disc = sqrt(tr * tr - 4 * det)
print("Trace of A:", f"{tr:.4f}")
print("Determinant of A:", f"{det:.4f}")
print("Eigenvalue 1 of A:", f"{(tr + disc) / 2:.4f}")
print("Eigenvalue 2 of A:", f"{(tr - disc) / 2:.4f}")

def responses(b1, b2, name):
    # Rate and inflation at horizons 0, 1 and 2 after an impact vector (b1, b2).
    r1 = a11 * b1 + a12 * b2
    i1 = a21 * b1 + a22 * b2
    r2 = a11 * r1 + a12 * i1
    i2 = a21 * r1 + a22 * i1
    print(f"{name}, rate impact:", f"{b1:.4f}")
    print(f"{name}, inflation impact:", f"{b2:.4f}")
    print(f"{name}, rate after 1 month:", f"{r1:.4f}")
    print(f"{name}, inflation after 1 month:", f"{i1:.4f}")
    print(f"{name}, rate after 2 months:", f"{r2:.4f}")
    print(f"{name}, inflation after 2 months:", f"{i2:.4f}")
    return i1

# Rate first: lower-triangular Cholesky factor of Sigma.
p11 = sqrt(s11)
p21 = s12 / p11
p22 = sqrt(s22 - p21 * p21)
print("Cholesky p22 (rate first):", f"{p22:.4f}")
responses(p11, p21, "Rate first")

# Inflation first: factor the reversed covariance, then read the policy column.
q22 = sqrt(s22)
q12 = s12 / q22
q11 = sqrt(s11 - q12 * q12)
print("Inflation first, c22:", f"{q22:.4f}")
print("Inflation first, c12:", f"{q12:.4f}")
upper_one = responses(q11, 0.0, "Inflation first")

# Sign restrictions on impact: rate up, inflation down. Angles offset by half a step.
n = 720
acc = 0
imp_lo = 1.0
imp_hi = -1.0
one_lo = 1.0
one_hi = -1.0
for k in range(n):
    th = (k + 0.5) * 2 * pi / n
    b1 = p11 * cos(th)
    b2 = p21 * cos(th) + p22 * sin(th)
    if b1 > 0:
        if b2 < 0:
            acc += 1
            i1 = a21 * b1 + a22 * b2
            imp_lo = min(imp_lo, b2)
            imp_hi = max(imp_hi, b2)
            one_lo = min(one_lo, i1)
            one_hi = max(one_hi, i1)
print("Accepted rotations of 720:", acc)
print("Accepted share:", f"{acc / n:.4f}")
print("Grid inflation impact, lowest:", f"{imp_lo:.4f}")
print("Grid inflation impact, highest:", f"{imp_hi:.4f}")
print("Grid inflation after 1 month, lowest:", f"{one_lo:.4f}")
print("Grid inflation after 1 month, highest:", f"{one_hi:.4f}")

# Exact set: the boundary angle where inflation's impact is zero, by bisection on (-pi/2, 0).
lo = -pi / 2
hi = 0.0
for i in range(50):
    mid = (lo + hi) / 2
    if p21 * cos(mid) + p22 * sin(mid) < 0:
        lo = mid
    else:
        hi = mid
print("Exact accepted share of the circle:", f"{(lo + pi / 2) / (2 * pi):.4f}")
print("Exact inflation impact, lower end:", f"{-p22:.4f}")
print("Exact inflation after 1 month, lower end:", f"{a22 * (-p22):.4f}")
print("Exact inflation after 1 month, upper end:", f"{upper_one:.4f}")

# A VARMA that is not unique: N nilpotent, (I - cNL) y = (I + (1 - c)NL) e for every c.
m12 = 0.8
def mult(x11, x12, x21, x22, y11, y12, y21, y22):
    # 2x2 matrix product, returned as [entry11, entry12, entry21, entry22].
    return [x11 * y11 + x12 * y21, x11 * y12 + x12 * y22, x21 * y11 + x22 * y21, x21 * y12 + x22 * y22]

for c in [0.0, 0.5]:
    a1 = c * m12          # A1 = c * N = (0, a1; 0, 0)
    mm1 = (1 - c) * m12   # M1 = (1 - c) * N = (0, mm1; 0, 0)
    psi1 = a1 + mm1       # Psi1 = A1 + M1
    psi2 = mult(0.0, a1, 0.0, 0.0, 0.0, psi1, 0.0, 0.0)    # Psi2 = A1 Psi1
    print(f"c = {c}, Psi1 upper-right entry:", f"{psi1:.4f}")
    print(f"c = {c}, Psi2 sum of absolute entries:", f"{abs(psi2[0]) + abs(psi2[1]) + abs(psi2[2]) + abs(psi2[3]):.4f}")""",
        "expected": None,
        "task": "A second fictional desk estimates A = [[0.6, 0.0], [0.3, 0.5]] and Sigma = [[1, 0.2], [0.2, 0.4]] for (policy rate, inflation). Compute the eigenvalues of A, the policy shock's impact and one-month responses under the rate-first and the inflation-first orderings, and the exact sets for inflation's impact and one-month response when the shock must raise the rate and lower inflation on impact. Is the sign of next month's inflation response identified? Name one additional assumption that would narrow the set, and say what it costs.",
        "solution": "A is lower triangular, so its eigenvalues are its diagonal entries, 0.6 and 0.5: the system is stable. Rate first: p11 = 1, p21 = 0.2 and p22 = sqrt(0.4 − 0.04) = 0.6. The policy shock's impact is (1, 0.2) and after one month A(1, 0.2)' = (0.6, 0.3 + 0.1) = (0.6, 0.4). Inflation first: c22 = sqrt(0.4) = 0.6325, c12 = 0.2/0.6325 = 0.3162 and c11 = sqrt(1 − 0.1) = 0.9487. The policy shock's impact is (0.9487, 0) and after one month (0.5692, 0.2846). Under the sign restriction the impact vector is b = (cos θ, 0.2 cos θ + 0.6 sin θ), and the accepted arc runs between the two recursive shocks. Inflation's impact lies in the open interval from −0.6 to 0. Its one-month response is 0.3 b1 + 0.5 b2, which is monotone along the arc and equals 0.5 × (−0.6) = −0.30 at the end where the rate's impact is zero and 0.3 × 0.9487 = 0.2846 at the end where inflation's impact is zero, so the set is the open interval from −0.30 to 0.2846. Next month's sign is not identified. Requiring inflation to be non-positive after one month as well would cut the set to responses at or below zero, but that assumes the answer to the question the desk wanted to ask. An external instrument for policy surprises, or a zero restriction justified by timing, would narrow it by bringing in outside information, at the cost of defending that information.",
        "questions": [
            ('Reduced-form errors have variances 4 and 1 and covariance 1.2. With the first variable ordered first, what is the impact of a one-standard-deviation shock to the first variable on the second variable?', '0.60', '0.30', '1.20', "The Cholesky factor has p11 = sqrt(4) = 2 and p21 = 1.2/2 = 0.60, which is the second variable's impact response. The figure 0.30 = 1.2/4 is the response per unit move in the first variable, but a one-standard-deviation shock moves the first variable by 2, not 1. The figure 1.20 is the covariance itself, the product of p11 and p21."),
            ('A study reports, separately at each horizon and for each variable, the median response across 5,000 rotations that pass its sign restrictions. What is the main problem with the plotted median path?', 'Medians at different horizons can come from different rotations, so no one model gives the path', 'The median path breaks the sign restrictions because medians do not respect inequalities', 'Medians need far more than 5,000 accepted rotations before their sampling error is small', "Each horizon's median is taken over the accepted set independently, so the rotation at the median for inflation at one month generally differs from the one at the median for the rate at two months. The plotted path need not belong to any single structural model, which is the critique of Fry and Pagan (2011). A median of values that all satisfy a sign restriction still satisfies it, and 5,000 draws already give small sampling error for a median; neither is the main issue."),
            ('A bivariate process is y_t = e_t + M e_{t−1}, where e_t is white noise, L is the lag operator and M = [[0, 0.6], [0, 0]], so that M² = 0. Which equation describes the same process exactly?', '(I − 0.5ML) y_t = (I + 0.5ML) e_t', '(I + 0.5ML) y_t = (I − 0.5ML) e_t', '(I − 0.5ML) y_t = (I + ML) e_t', 'Because M² = 0, (I − cML)(I + ML) = I + (1 − c)ML for any c. With c = 0.5 this gives (I − 0.5ML) y_t = (I + 0.5ML) e_t, the same process in VARMA(1,1) form. Writing (I + 0.5ML) y_t = (I − 0.5ML) e_t implies y_t = (I − 0.5ML)(I − 0.5ML) e_t = (I − ML) e_t, which flips the sign of the moving-average term. Writing (I − 0.5ML) y_t = (I + ML) e_t implies y_t = (I + 0.5ML)(I + ML) e_t = (I + 1.5ML) e_t.'),
            ("Two reduced-form errors have unit variances and correlation 0.5. A structural shock is required to raise the first variable and lower the second on impact, and nothing else is assumed. What is the identified set for the second variable's impact response to a one-standard-deviation shock?", 'Between −0.866 and 0', 'Between −1.000 and 0', 'Between −0.500 and 0', "With P the Cholesky factor, p21 = 0.5 and p22 = sqrt(1 − 0.25) = 0.866, and the impact vector is (cos θ, 0.5 cos θ + 0.866 sin θ). The arc of accepted angles ends where the second impact is zero (the other recursive ordering) and where the first impact is zero, with second impact −0.866. The figure −1.000 ignores the correlation: a shock with zero impact on the first variable can only use the part of the second variable's variance not shared with the first. The figure −0.500 uses the covariance instead."),
        ],
        "references": [
            ('Hannan 1969 · The identification of vector mixed autoregressive-moving average system', 'https://doi.org/10.1093/biomet/56.1.223'),
            ('Lütkepohl 2006 · Forecasting with VARMA models (Handbook of Economic Forecasting, chapter 6)', 'https://doi.org/10.1016/S1574-0706(05)01006-2'),
            ('Uhlig 2005 · What are the effects of monetary policy on output? Results from an agnostic identification procedure', 'https://doi.org/10.1016/j.jmoneco.2004.05.007'),
            ('Fry and Pagan 2011 · Sign restrictions in structural vector autoregressions: a critical review', 'https://doi.org/10.1257/jel.49.4.938'),
        ],
        "terms": [
            ('Unimodular operator', 'A matrix polynomial in the lag operator whose determinant is a non-zero constant. Multiplying both sides of a VARMA by one changes the coefficients without changing the process.'),
            ('Identified set', 'The collection of structural models, and so of impulse responses, that are consistent with the data and the imposed restrictions. Sign restrictions usually deliver a set, not a single estimate.'),
            ('Recursive ordering', 'An identification scheme that makes the impact matrix lower triangular, so each variable responds on impact only to shocks ordered before it or to its own.'),
        ],
    },
    {
        "id": '37.3',
        "part": 1,
        "title": 'Dynamic factor models and nowcasting: the ragged edge and the news',
        "objective": 'Write a dynamic factor model in state-space form, update a nowcast release by release, decompose its revision into gain times news, and explain why unstable loadings and revised data break the backtest.',
        "principle": r"""Lesson 3.22 extracted principal components from a covariance matrix, and Lesson 37.1 carried a hidden state through missing observations. A dynamic factor model joins the two. A few common factors drive many series, and the state-space machinery copes with a release calendar in which series arrive at different times.

**The model.** For $N$ standardized monthly indicators,
$$x_{it}=\lambda_if_t+e_{it},\qquad f_t=\phi f_{t-1}+u_t,\qquad u_t\sim N(0,q),\qquad e_{it}\sim N(0,\sigma_i^2).$$
In the exact factor model the idiosyncratic terms $e_{it}$ are independent across series; the approximate factor model lets them be weakly correlated. The factor is identified only up to scale and sign, since $\lambda_if_t=(c\lambda_i)(f_t/c)$, and with several factors only up to a rotation. A normalization fixes it, here $q=1-\phi^2$ so that the factor has unit variance. A different estimate may return all loadings negative; that is the same model.

**Principal components versus the Kalman route.** With $N$ large, a loading-weighted average $\sum_i\lambda_ix_{it}/\sum_i\lambda_i^2=f_t+\sum_i\lambda_ie_{it}/\sum_i\lambda_i^2$ has an error whose variance falls like $N^{-1}$ when the $e_{it}$ are weakly correlated. Stock and Watson (2002) showed that principal components of the panel estimate the factor space consistently as $N$ and $T$ grow, and used them to forecast. Principal components need a balanced panel, however, and ignore the factor's dynamics. Doz, Giannone and Reichlin (2011) proved that the two-step estimator used by Giannone, Reichlin and Small (2008) is consistent as $N$ and $T$ grow. Principal components on the balanced part give loadings and a factor autoregression; the Kalman smoother then re-estimates the factor, using the dynamics and any pattern of missing data. Bańbura and Modugno (2014) estimate the same model by maximum likelihood with the EM algorithm of Lesson 37.1. Their method allows an arbitrary pattern of missing data, including series observed at a lower frequency.

**The ragged edge.** At any nowcast date the latest month has some indicators and not others, because each has its own publication lag. In state-space form an unpublished series is a missing row of the observation vector, so the filter simply uses what has arrived.

**One release at a time.** With a diagonal noise covariance, the rows of an observation vector can be processed one after another. For release $i$, given the current nowcast $\hat f$ with variance $P$:
$$s_i=x_i-\lambda_i\hat f,\qquad F_i=\lambda_i^2P+\sigma_i^2,\qquad k_i=\frac{\lambda_iP}{F_i},\qquad \hat f\leftarrow\hat f+k_is_i,\qquad P\leftarrow(1-k_i\lambda_i)P .$$
The surprise $s_i$ is measured against the nowcast that already contains the earlier releases. Taking all releases together gives the precision form
$$\hat f_{\text{post}}=\frac{\hat f_{\text{prior}}/P_{\text{prior}}+\sum_i\lambda_ix_i/\sigma_i^2}{1/P_{\text{prior}}+\sum_i\lambda_i^2/\sigma_i^2},$$
which does not depend on the order. The final nowcast is therefore order-free, but the impact attributed to each release is not. A release processed late is surprising only to the extent that earlier releases did not already predict it.

**News.** Giannone, Reichlin and Small (2008) built nowcasts that are updated as each release arrives in a large panel. Bańbura and Modugno (2014) write the revision between two data vintages as a weighted sum of news, where each weight is a gain and each news item is an actual value minus the model's forecast of it. A release that matches its forecast moves nothing, however extreme the number. A release from a series with a small loading or a large idiosyncratic variance gets a small gain. The decomposition turns every revision into an audit trail. When earlier data are revised as well, a separate revision term joins the news.

**Evidence.** A theoretical model with chosen parameters, run as a synthetic experiment on fictional releases; nothing is estimated or calibrated to data.""",
        "case": r"""The Cedar Nusantara desk tracks one activity factor with three standardized monthly indicators: its activity index (loading 1, idiosyncratic variance 0.5), cement sales (0.8, 0.6) and motorbike sales (0.6, 0.8). The factor follows an AR(1) with $\phi=0.7$ and shock variance 0.51, so its unconditional variance is $q/(1-\phi^2)=1.0000$. Last month's factor estimate was 0.5 with variance 0.4. This month the activity index arrives first at $-1.2$, cement sales next at $-0.9$, and motorbike sales last at 0.1.

**Step 1: the prior nowcast.** Before any release the nowcast is $\phi\hat f_{\text{prev}}=0.3500$ with variance $\phi^2P_{\text{prev}}+q=0.7060$.

**Step 2: the activity index.** The model forecast the index at 1 × 0.35 = 0.3500, so the surprise is $-1.5500$. With $F=0.706+0.5=1.206$ the gain is 0.5854, the impact is $-0.9074$ and the nowcast falls to $-0.5574$ with variance 0.2927.

**Step 3: cement sales.** The model now forecasts cement at 0.8 × (−0.5574) = −0.4459. The reading of $-0.9$ is a surprise of only $-0.4541$, because weak cement was already expected. The gain is 0.2974, the impact $-0.1351$ and the nowcast $-0.6924$, with variance 0.2231.

**Step 4: motorbike sales.** The forecast is $-0.4155$, and the reading 0.1 is a surprise of $+0.5155$. The gain is only 0.1520, because this series has the smallest loading and the noisiest idiosyncratic part and because the nowcast's variance has already shrunk, so the impact is $+0.0784$. The final nowcast is $-0.6141$ with variance 0.2027. The three impacts sum to the total revision from the prior, $-0.9641$.

**Step 5: all at once, and in reverse.** The precision form with all three releases gives the same nowcast, $-0.6141$, and the same variance, 0.2027. Processed in reverse order, the impacts become $-0.0442$ for motorbike sales, $-0.5203$ for cement and $-0.3995$ for the activity index, and the final nowcast is again $-0.6141$. The total is fixed, but its split across releases depends on the order. A desk that reports "cement moved the nowcast by $-0.5203$" must also say which releases it treated as already known.""",
        "workflow": r"""**Tools.** statsmodels fits the model by EM and computes the news decomposition between two vintages of the panel (statsmodels 0.15, pandas):

```python
import pandas as pd
import statsmodels.api as sm

# old, new: monthly DataFrames (activity, cement, motorbikes) on a PeriodIndex;
# new adds the cement release for the last month, which is NaN in old.
mod = sm.tsa.DynamicFactorMQ(old, factors=1, factor_orders=1, idiosyncratic_ar1=False)
res = mod.fit(disp=False)                          # EM; any pattern of NaN is allowed
news = res.news(new, impact_date=old.index[-1], impacted_variable="motorbikes",
                comparison_type="updated")
print(news.summary())                              # prior nowcast, news, impact, new nowcast
print(news.weights)                                # weight on each release's news
```

`DynamicFactorMQ` also links quarterly series to monthly factors. `sm.tsa.DynamicFactor(endog, k_factors=1, factor_order=1)` fits the same kind of model by quasi-Newton maximum likelihood. For the Stock–Watson step, standardize the balanced panel and take the leading left singular vector from `np.linalg.svd`.

**Diagnostics.**
- Re-estimate the loadings on rolling windows. A loading that changes sign or halves is a warning, and the nowcast's gains change with it.
- Fix the sign convention, for example by making the activity index's loading positive, before comparing factors across estimates.
- Check the idiosyncratic residuals for correlation between series. A strong pair, such as two cement series, suggests a second factor or a model with correlated errors.
- Evaluate every nowcast on the data vintage that existed on its date, not on today's revised panel.

**When the model fails.** Two failures follow from treating the model as fixed and the data as final.
- *An unstable loading.* Suppose a policy change has made cement sales move against the cycle, so the true loading is $-0.8$ while the model still uses $+0.8$. After the activity index, both versions stand at $-0.5574$. When cement arrives at $-0.9$, the model moves the nowcast to $-0.6924$. With the correct loading the model would have forecast cement at $+0.4459$, seen a surprise of $-1.3459$ with a negative gain of $-0.2974$, and moved the nowcast up to $-0.1571$. The two nowcasts now differ by 0.5353, more than one posterior standard deviation (0.4723), from a single sign error.
- *Revised data.* The first cement figure was $-0.9$; suppose it was later revised to $-0.4$. A backtest run on the revised panel sees a cement surprise of $+0.0459$ and ends the month at $-0.4789$, against the $-0.6141$ the desk actually had. Such a backtest scores the model on news nobody received on the day, and its parameters, estimated on revised data, leak the same way.

**What to report.** Report the normalization, the vintage of every series, and the order in which releases were processed. Give each nowcast revision with its news, weights and impacts, and give rolling loading estimates with any change of sign.""",
        "formula": 'x_{it}=\\lambda_if_t+e_{it},\\qquad f_t=\\phi f_{t-1}+u_t,\\qquad \\hat f\\leftarrow\\hat f+\\frac{\\lambda_iP}{\\lambda_i^2P+\\sigma_i^2}\\,\\big(x_i-\\lambda_i\\hat f\\big)',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar Nusantara activity factor: three standardized monthly indicators.
names = ["Activity index", "Cement sales", "Motorbike sales"]
lam = [1.0, 0.8, 0.6]        # loadings
sig2 = [0.5, 0.6, 0.8]       # idiosyncratic variances
x = [-1.2, -0.9, 0.1]        # this month's releases, in arrival order
phi = 0.7
q = 0.51                     # factor shock variance
f_prev = 0.5                 # last month's factor estimate
p_prev = 0.4                 # and its variance
print("Unconditional factor variance:", f"{q / (1 - phi * phi):.4f}")

def process(order, loads, data, tag, show):
    # Sequential Kalman updates, one release at a time. Returns [nowcast, variance, total impact].
    f = phi * f_prev
    p = phi * phi * p_prev + q
    total = 0.0
    for i in order:
        fc = loads[i] * f
        s = data[i] - fc
        bigf = loads[i] * loads[i] * p + sig2[i]
        k = loads[i] * p / bigf
        f = f + k * s
        p = p - k * loads[i] * p
        total += k * s
        if show == 1:
            print(f"{tag}, {names[i]} forecast:", f"{fc:.4f}")
            print(f"{tag}, {names[i]} surprise:", f"{s:.4f}")
            print(f"{tag}, {names[i]} gain:", f"{k:.4f}")
        if show >= 1:
            print(f"{tag}, {names[i]} impact:", f"{k * s:.4f}")
            print(f"{tag}, nowcast after {names[i]}:", f"{f:.4f}")
            print(f"{tag}, variance after {names[i]}:", f"{p:.4f}")
    return [f, p, total]

print("Prior nowcast:", f"{phi * f_prev:.4f}")
print("Prior variance:", f"{phi * phi * p_prev + q:.4f}")
fwd = process([0, 1, 2], lam, x, "Arrival order", 1)
print("Total revision from the prior:", f"{fwd[2]:.4f}")

# All releases at once: the precision form.
p0 = phi * phi * p_prev + q
prec = 1 / p0
num = phi * f_prev / p0
for i in range(3):
    prec += lam[i] * lam[i] / sig2[i]
    num += lam[i] * x[i] / sig2[i]
print("Batch nowcast:", f"{num / prec:.4f}")
print("Batch variance:", f"{1 / prec:.4f}")
rev = process([2, 1, 0], lam, x, "Reverse order", 2)

# When the model fails (1): the true cement loading is -0.8, the model still uses +0.8.
wrong = process([0, 1], lam, x, "Model loading +0.8", 0)
right = process([0, 1], [1.0, -0.8, 0.6], x, "True loading -0.8", 1)
print("Nowcast after cement, model loading:", f"{wrong[0]:.4f}")
print("Nowcast after cement, true loading:", f"{right[0]:.4f}")
print("Gap between the two nowcasts:", f"{right[0] - wrong[0]:.4f}")
print("Posterior standard deviation after cement:", f"{sqrt(wrong[1]):.4f}")

# When the model fails (2): a backtest on the revised cement figure (-0.4 instead of -0.9).
revised = process([0, 1, 2], lam, [-1.2, -0.4, 0.1], "Revised vintage", 1)
print("Revised-vintage nowcast:", f"{revised[0]:.4f}")""",
        "expected": None,
        "task": "A second fictional factor has phi = 0.8 and shock variance 0.36 (unit variance), loadings 1, 0.5 and 0.9 and idiosyncratic variances 0.4, 0.5 and 0.7. Last month's estimate was 0.2 with variance 0.3, and this month's releases arrive in order at 0.6, −0.3 and 0.8. Compute the prior nowcast and its variance, each release's forecast, surprise, gain and impact, and the final nowcast with its variance. Then process the releases in reverse order and report the impacts. In each order, which release has the largest news (surprise) and which the largest impact, and why does the final nowcast not change?",
        "solution": "The prior nowcast is 0.8 × 0.2 = 0.16 with variance 0.64 × 0.3 + 0.36 = 0.552. Release 1: forecast 0.16, surprise 0.44, F = 0.952, gain 0.5798, impact 0.2551, nowcast 0.4151 (variance 0.2319). Release 2: forecast 0.5 × 0.4151 = 0.2076, surprise −0.5076, gain 0.2078, impact −0.1055, nowcast 0.3096 (variance 0.2078). Release 3: forecast 0.9 × 0.3096 = 0.2787, surprise 0.5213, gain 0.2154, impact 0.1123, final nowcast 0.4219 (variance 0.1675). In reverse order the impacts are 0.2841 for release 3, −0.1505 for release 2 and 0.1283 for release 1, and the final nowcast is again 0.4219 with variance 0.1675. In arrival order the largest news is release 3's surprise of 0.5213, but the largest impact is release 1's 0.2551: release 1 meets the widest prior and has the largest loading-to-noise ratio, so its gain (0.5798) is almost three times release 3's (0.2154). In reverse order release 3 comes first and has both the largest news (0.6560) and the largest impact (0.2841), and release 1 then surprises less (0.3064) because release 3 already pulled the nowcast up. The final nowcast is unchanged because the posterior depends only on the prior and the set of releases (the precision form adds λ²/σ² and λx/σ² for each release, whatever the order); only the attribution of the total revision of 0.2619 depends on the order.",
        "questions": [
            ('A nowcast of a unit-variance factor stands at 0.2 with variance 0.5. A release with loading 0.8 and idiosyncratic variance 0.3 comes in at 1.0. What is the updated nowcast?', '0.742', '0.716', '0.877', "The forecast of the release is 0.8 × 0.2 = 0.16, so the surprise is 0.84. The gain is 0.8 × 0.5/(0.64 × 0.5 + 0.3) = 0.4/0.62 = 0.6452, so the nowcast becomes 0.2 + 0.6452 × 0.84 = 0.742. The figure 0.716 measures the surprise against the nowcast itself (1.0 − 0.2) instead of the release's forecast. The figure 0.877 drops the loading from the gain's numerator (0.5/0.62)."),
            ('Two analysts process the same three releases with the same factor model, but in different orders. Which statement is correct?', 'Their final nowcasts agree, but the impact they assign to each release differs', 'Their impacts per release agree, but their final nowcasts differ with the order', 'Both agree exactly, because every surprise is measured against the same prior', 'The posterior depends only on the prior and the set of releases (the precision form is a sum over releases), so the final nowcast is the same. Each surprise, however, is measured against the nowcast that already includes the earlier releases, so the split of the total revision across releases depends on the order. Surprises are not measured against a common prior, except for the first release processed.'),
            ('A factor is estimated as the simple average of 25 standardized series, each with loading 1 and idiosyncratic variance 1, with idiosyncratic terms uncorrelated across series. What is the variance of the estimation error?', '0.04', '0.20', '1.00', 'With unit loadings the average equals the factor plus the average of the 25 idiosyncratic terms, whose variance is 1/25 = 0.04. This is why principal components work in large panels: the idiosyncratic part averages out across series. The figure 0.20 is the standard deviation of the error, not its variance. The figure 1.00 ignores the averaging and treats a single series as the estimate.'),
            ("In a nowcasting model, a release comes in 2.5 standard deviations above its long-run mean, and the model's forecast for that release just before it arrived was also 2.5. What does the release do to the nowcast?", "Leaves the nowcast unchanged, though it shrinks the nowcast's variance", "Raises the nowcast by the release's gain times 2.5, the size of the reading", 'Leaves both the nowcast and its variance unchanged, since nothing new was learned', "The impact of a release is its gain times its news, and the news is the reading minus the model's forecast of it: 2.5 − 2.5 = 0. The nowcast does not move, but the posterior variance still falls by the gain times the loading times the prior variance, because the release confirmed the forecast. Multiplying the gain by the raw reading ignores that the forecast already contained the information. The variance does not stay put either: a release that confirms the forecast is still information."),
        ],
        "references": [
            ('Stock and Watson 2002 · Forecasting using principal components from a large number of predictors', 'https://doi.org/10.1198/016214502388618960'),
            ('Giannone, Reichlin and Small 2008 · Nowcasting: the real-time informational content of macroeconomic data', 'https://doi.org/10.1016/j.jmoneco.2008.05.010'),
            ('Doz, Giannone and Reichlin 2011 · A two-step estimator for large approximate dynamic factor models based on Kalman filtering', 'https://doi.org/10.1016/j.jeconom.2011.02.012'),
            ('Bańbura and Modugno 2014 · Maximum likelihood estimation of factor models on datasets with arbitrary pattern of missing data', 'https://doi.org/10.1002/jae.2306'),
        ],
        "terms": [
            ('Ragged edge', 'The uneven end of a data panel at a forecast date, where some series have been published for the latest month and others have not, because each has its own release lag.'),
            ('News', "The part of a data release the model did not expect: the published value minus the model's forecast of it just before release. A nowcast revision is a weighted sum of news."),
            ('Factor loading', 'The sensitivity of one observed series to the common factor. Loadings and the factor are identified only up to scale and sign, so a normalization is required.'),
        ],
    },
    {
        "id": '37.4',
        "part": 1,
        "title": 'Stochastic volatility: quasi-maximum likelihood and particle filters',
        "objective": 'Contrast stochastic volatility with GARCH, filter the latent log variance by linearized QML and by a bootstrap particle filter, and diagnose weight degeneracy and the inlier problem against an exact grid filter.',
        "principle": r"""Lessons 3.18 and 3.19 made the variance a deterministic function of past returns: given yesterday's return and variance, GARCH tells you today's variance exactly. A stochastic volatility (SV) model gives the variance a shock of its own, so volatility stays hidden even when the whole past is known. That costs a closed-form likelihood and buys a different picture of risk.

**The model.** With returns $y_t$ and log variance $h_t$,
$$y_t=e^{h_t/2}\varepsilon_t,\qquad h_t=\mu+\phi\,(h_{t-1}-\mu)+\sigma_\eta\eta_t,\qquad \varepsilon_t,\eta_t\sim N(0,1)\ \text{independent}.$$
The log variance is a stationary AR(1) when $\lvert\phi\rvert<1$, with variance $\sigma_h^2=\sigma_\eta^2/(1-\phi^2)$ ($\mu=0$ below). Two consequences follow without any estimation. First, returns are fat-tailed even though $\varepsilon_t$ is normal. With $h\sim N(0,\sigma_h^2)$, $E[y^4]/E[y^2]^2=3\,E[e^{2h}]/E[e^{h}]^2=3e^{\sigma_h^2}$. Second, the likelihood $p(y_{1:T})=\int\prod_tp(y_t\mid h_t)\,p(h_{1:T})\,dh_{1:T}$ is a $T$-dimensional integral with no closed form, because $y_t$ depends on $h_t$ through $e^{h_t/2}$. Lesson 37.1's Kalman filter needs a linear Gaussian model, and this one is neither.

**Quasi-maximum likelihood (QML).** Squaring and taking logs makes the model linear:
$$\log y_t^2=h_t+\log\varepsilon_t^2,\qquad E[\log\varepsilon_t^2]=-1.2704,\qquad \operatorname{Var}[\log\varepsilon_t^2]=\pi^2/2 .$$
With $z_t=\log y_t^2+1.2704$ this is a linear state-space model whose measurement noise has mean zero and variance $\pi^2/2$, but follows a $\log\chi^2_1$ law rather than a normal one. Harvey, Ruiz and Shephard (1994) run the Kalman filter on $z_t$ and maximize the Gaussian likelihood anyway. The filter is then the best linear estimator rather than the conditional mean, and the parameter estimates are consistent but inefficient. The $\log\chi^2_1$ law has a long left tail. A return near zero produces a hugely negative $z_t$, an inlier that the linear filter reads as a collapse in volatility. A large return moves $z_t$ only logarithmically, and the big noise variance damps it further.

**Simulation-based inference.** Kim, Shephard and Chib (1998) approximate the $\log\chi^2_1$ law by a mixture of seven normals. Conditional on the mixture labels the model is linear and Gaussian, so a Markov chain Monte Carlo sampler can draw the whole volatility path; reweighting corrects for the approximation. They used it for likelihood inference and for comparing SV with ARCH models.

**The bootstrap particle filter.** Gordon, Salmond and Smith (1993) represent the filtering distribution of $h_t$ by $N$ particles. Each date, propagate every particle through the state equation, weight it by the measurement density $w_j\propto\exp\{-\tfrac12(h_j+y_t^2e^{-h_j})\}$, and resample in proportion to the weights. The weighted mean estimates $E[h_t\mid y_{1:t}]$. The average unnormalized weight estimates the likelihood increment $p(y_t\mid y_{1:t-1})$. The effective sample size
$$\text{ESS}=\Big(\sum_jw_j^2\Big)^{-1},\qquad \textstyle\sum_jw_j=1,$$
counts how many particles effectively carry the estimate, from $N$ for equal weights down to 1. Because particles are proposed blind to $y_t$, a surprising observation lands on few of them, and the ESS collapses exactly when the filter matters most. With random draws the likelihood estimate is unbiased. Andrieu, Doucet and Holenstein (2010) build particle MCMC on that fact: plugging the noisy estimate into a Metropolis–Hastings step still targets the exact posterior of the parameters.

**A reference you can trust.** With one state variable, the filtering recursion can be computed by numerical integration on a fixed grid of $h$ values. The grid filter is deterministic and, for a smooth density, accurate. It serves as the benchmark that QML and the particle filter are judged against below; it does not scale beyond a few state variables.

**Evidence.** A synthetic experiment: five fictional daily returns run through a theoretical SV model with chosen parameters, filtered by three methods.""",
        "case": r"""The Cedar Nusantara desk filters the log variance of a fictional index's daily returns, in percent, with $\phi=0.95$ and $\sigma_\eta=0.3$. The returns are 0.4, $-0.9$, 1.1, $-6.0$ and 2.0; the fourth day is a crash. The stationary variance of $h$ is $\sigma_\eta^2/(1-\phi^2)=0.9231$, so the model implies a return kurtosis of $E[y^4]/E[y^2]^2=3e^{\sigma_h^2}=7.5511$ before seeing any data.

**Step 1: one QML update at the crash.** Start from the stationary prior, mean 0 and variance 0.9231. Then $z=\log36+1.2704=4.8539$, the gain is 0.9231/(0.9231 + 4.9348) = 0.1576, and the filtered log variance is 0.7649 with variance 0.7776. A return six times the median daily volatility raises the volatility estimate only by a factor of $e^{0.7649/2}=1.4659$.

**Step 2: QML along the path.** Filtering all five days from the stationary prior gives $-0.0886$, 0.0740, 0.2443, 0.7680 and 0.9405.

**Step 3: a particle filter.** Fifty particles start from the stationary distribution. In place of random draws, the worksheet uses a fixed list of 25 standard normal quantiles, each used twice per date, with particle $j$ on date $t$ taking quantile number $(7j+11t)$ mod 25. Resampling is systematic, with offset 0.5. The filtered means are $-0.3198$, $-0.1373$, 0.0475, 1.0684 and 1.0470, and the effective sample sizes are 44.8278, 45.5907, 45.9177, 7.0110 and 49.5758. On the crash date the largest weight is 0.2156, so a handful of particles carry the estimate. The estimated log likelihood is $-15.8169$, of which $-9.3880$ comes from the crash date.

**Step 4: the grid benchmark.** A 31-point grid from $-4$ to 5 in steps of 0.3 gives filtered means of $-0.3124$, $-0.1937$, $-0.0406$, 1.7477 and 1.6377, and a log likelihood of $-14.7296$ ($-8.3391$ on the crash date). Refining the grid does not change these figures at four decimals.

**Step 5: reading the comparison.** On the three days before the crash, the particle filter stays within 0.0881 of the benchmark, while QML sits 0.2238 to 0.2850 above it. QML's linear update centres each observation at $\log y_t^2+1.2704$, while the exact likelihood of a single return peaks at $h_t=\log y_t^2$, so moderate returns pull QML up. On the crash date the benchmark puts the log variance at 1.7477, a volatility multiple $e^{h/2}$ of 2.3962. The particle filter says 1.0684 and QML 0.7680. Both understate the jump, for different reasons. QML's linear gain is small because the measurement noise is large. The particle filter's particles were proposed from a prior centred near zero, so almost none reached the region the crash points to. On day 5 the particle filter's ESS is back at 49.5758 of 50, yet its mean, 1.0470, is still 0.5907 below the benchmark's 1.6377. Resampling on the crash date copied the few particles that survived, and a healthy ESS afterwards does not repair that.""",
        "workflow": r"""**Tools.** QML is a state-space fit, so statsmodels can do it once the returns are transformed (statsmodels 0.15):

```python
import numpy as np
import statsmodels.api as sm

z = np.log(y ** 2) + 1.2704                    # zero returns must be dealt with first
mod = sm.tsa.SARIMAX(z, order=(1, 0, 0), trend="c", measurement_error=True)
with mod.fix_params({"var.measurement_error": np.pi ** 2 / 2}):
    res = mod.fit(disp=False, cov_type="robust")   # QML: sandwich standard errors
print(res.params)                              # ar.L1 estimates phi, sigma2 the h-shock variance
h_qml = res.filtered_state[0]
```

QML standard errors must be of the sandwich kind, as here; the default outer-product estimate assumes the Gaussian likelihood is the true one. A vectorized bootstrap filter takes a dozen lines of numpy:

```python
def bootstrap_pf(y, phi, sig, n=10_000, seed=0):
    rng = np.random.default_rng(seed)
    h = rng.normal(0.0, sig / np.sqrt(1 - phi ** 2), n)      # stationary start
    loglik, means, ess = 0.0, [], []
    for yt in y:
        h = phi * h + sig * rng.standard_normal(n)             # propagate through the state equation
        logw = -0.5 * (np.log(2 * np.pi) + h + yt ** 2 * np.exp(-h))
        top = logw.max()
        w = np.exp(logw - top)                                  # stable weights
        loglik += top + np.log(w.mean())                        # likelihood increment estimate
        w /= w.sum()
        means.append(w @ h)
        ess.append(1.0 / (w @ w))
        u = (rng.random() + np.arange(n)) / n                   # systematic resampling
        h = h[np.minimum(np.searchsorted(np.cumsum(w), u), n - 1)]
    return loglik, np.array(means), np.array(ess)
```

On the five returns above with 10,000 random particles it gives a crash-date mean near 1.73 and an ESS near 260, about 2.6% of the particles. For the GARCH comparison, `arch_model(y, mean="Zero", vol="GARCH", p=1, q=1).fit(disp="off")` from the `arch` package gives the conditional volatility path to set beside the SV estimates.

**Diagnostics.**
- Track the ESS at every date. Resample only when it falls below a threshold such as half of $N$, and treat a date with an ESS near 1 as unreliable whatever the mean says.
- Run the particle filter with several seeds and particle counts. If the log-likelihood estimate varies across seeds by more than the differences between the models being compared, it cannot rank them, and particle MCMC chains built on it mix poorly.
- Check QML's standardized innovations for the long left tail of $\log\chi^2_1$. Count zero and near-zero returns before taking logs.

**When the model fails.**
- *Weight degeneracy.* On the crash date the effective sample size falls from about 46 to 7.0110 of 50, and the largest weight is 0.2156. The filtered mean of 1.0684 misses the benchmark 1.7477 by 0.6794, a volatility multiple of 1.7061 instead of 2.3962. The likelihood is off by more than a log point ($-15.8169$ against $-14.7296$), almost all of it from that date. More particles fix the mean but not the ratio: with 10,000 random particles the crash-date mean is close to the benchmark, about 1.73, while the ESS is still only about 2.6% of the particles. Proposals that look at $y_t$, as in auxiliary particle filters, help more.
- *The inlier.* A return of 0.001 gives $\log y^2=-13.8155$ and $z=-12.5451$. From the stationary prior, one QML update sets the log variance to $-1.9768$, a volatility multiple of 0.3722. A near-zero return reads as a 63% fall in volatility.
- *Draws.* The worksheet's quantile list is a deterministic stand-in for random draws, so its particle results are exactly reproducible. The unbiasedness behind particle MCMC holds for genuinely random draws, not for this stand-in.

**What to report.** Report which filter produced each volatility path and its tuning (particle count, resampling rule, seeds). Give the ESS on stress dates and the treatment of zero returns. Where possible, add a benchmark such as a grid or a far larger particle run.""",
        "formula": 'y_t=e^{h_t/2}\\varepsilon_t,\\quad h_t=\\phi h_{t-1}+\\sigma_\\eta\\eta_t,\\qquad \\log y_t^2=h_t+\\log\\varepsilon_t^2,\\quad E[\\log\\varepsilon_t^2]=-1.2704,\\quad \\text{ESS}=\\Big(\\sum_jw_j^2\\Big)^{-1}',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log, pi, floor
import numpy as np

phi = 0.95
sig = 0.3
y = [0.4, -0.9, 1.1, -6.0, 2.0]          # daily returns of the fictional index, percent
v0 = sig * sig / (1 - phi * phi)          # stationary variance of h
print("Stationary variance of h:", f"{v0:.4f}")
print("Kurtosis of returns implied by SV:", f"{3 * exp(v0):.4f}")

# QML on z = log y^2 + 1.2704, measurement variance pi^2 / 2.
rq = pi * pi / 2
z4 = log(36.0) + 1.2704
k1 = v0 / (v0 + rq)
print("QML single step at the crash, z:", f"{z4:.4f}")
print("QML single step gain:", f"{k1:.4f}")
print("QML single step filtered h:", f"{k1 * z4:.4f}")
print("QML single step filtered variance:", f"{v0 * rq / (v0 + rq):.4f}")
qidx = np.array(range(5))
qf = qidx * 0.0
pm = qidx * 0.0
gm = qidx * 0.0
a = 0.0
p = v0
for t in range(5):
    z = log(y[t] * y[t]) + 1.2704
    k = p / (p + rq)
    af = a + k * (z - a)
    pf = p * (1 - k)
    print(f"QML date {t + 1} filtered h:", f"{af:.4f}")
    qf = np.where(qidx == t, af, qf)
    a = phi * af
    p = phi * phi * pf + sig * sig

# Bootstrap particle filter. Fixed normal quantiles stand in for random draws.
zq = [-2.0537, -1.5548, -1.2816, -1.0803, -0.9154, -0.7722, -0.6433, -0.5244, -0.4125,
      -0.3055, -0.2019, -0.1004, 0.0, 0.1004, 0.2019, 0.3055, 0.4125, 0.5244, 0.6433,
      0.7722, 0.9154, 1.0803, 1.2816, 1.5548, 2.0537]
n = 50
idx = np.array(range(n))
h = idx * 0.0
for j in range(n):
    h = np.where(idx == j, sqrt(v0) * zq[j % 25], h)
ll = 0.0
for t in range(1, 6):
    hn = idx * 0.0
    w = idx * 0.0
    tot = 0.0
    for j in range(n):
        hj = phi * h[j] + sig * zq[(7 * j + 11 * t) % 25]
        wj = exp(-0.5 * (hj + y[t - 1] * y[t - 1] * exp(-hj))) / sqrt(2 * pi)
        hn = np.where(idx == j, hj, hn)
        w = np.where(idx == j, wj, w)
        tot += wj
    wn = w / tot
    inc = log(tot / n)
    ll += inc
    print(f"Particle date {t} filtered h:", f"{sum(wn * hn):.4f}")
    pm = np.where(qidx == t - 1, sum(wn * hn), pm)
    print(f"Particle date {t} ESS:", f"{1 / sum(wn * wn):.4f}")
    if t == 4:
        pcrash = sum(wn * hn)
        print("Particle crash-date volatility multiple:", f"{exp(pcrash / 2):.4f}")
        print("Particle crash-date largest weight:", f"{max(wn):.4f}")
        print("Particle crash-date log-likelihood increment:", f"{inc:.4f}")
    # Systematic resampling with offset 0.5: particle i gets floor(n*C_i + 0.5) - floor(n*C_(i-1) + 0.5) copies.
    cum = 0.0
    prev = 0
    pos = 0
    h = idx * 0.0
    for i in range(n):
        cum += wn[i]
        upto = floor(n * cum + 0.5)
        for c in range(upto - prev):
            h = np.where(idx == pos, hn[i], h)
            pos += 1
        prev = upto
print("Particle log-likelihood:", f"{ll:.4f}")

# Grid benchmark: 31 points from -4 to 5, transition kernel normalized over the grid.
gn = 31
gidx = np.array(range(gn))
grid = gidx * 0.3 - 4.0
colsum = gidx * 0.0
for j in range(gn):
    acc = 0.0
    for i in range(gn):
        d = (grid[i] - phi * grid[j]) / sig
        acc += exp(-0.5 * d * d)
    colsum = np.where(gidx == j, acc, colsum)
post = gidx * 0.0
for i in range(gn):
    post = np.where(gidx == i, exp(-0.5 * grid[i] * grid[i] / v0), post)
post = post / sum(post)
gll = 0.0
for t in range(5):
    pred = gidx * 0.0
    lik = gidx * 0.0
    for i in range(gn):
        acc = 0.0
        for j in range(gn):
            d = (grid[i] - phi * grid[j]) / sig
            acc += exp(-0.5 * d * d) / colsum[j] * post[j]
        pred = np.where(gidx == i, acc, pred)
        lik = np.where(gidx == i, exp(-0.5 * (grid[i] + y[t] * y[t] * exp(-grid[i]))) / sqrt(2 * pi), lik)
    m = sum(pred * lik)
    gll += log(m)
    post = pred * lik / m
    print(f"Grid date {t + 1} filtered h:", f"{sum(post * grid):.4f}")
    gm = np.where(qidx == t, sum(post * grid), gm)
    if t == 3:
        print("Grid crash-date log-likelihood increment:", f"{log(m):.4f}")
        print("Grid crash-date volatility multiple:", f"{exp(sum(post * grid) / 2):.4f}")
        gcrash = sum(post * grid)
print("Grid log-likelihood:", f"{gll:.4f}")
print("Particle miss against the grid on the crash date:", f"{gcrash - pcrash:.4f}")
print("Largest particle-grid gap, days 1 to 3:", f"{max(abs(pm[0] - gm[0]), abs(pm[1] - gm[1]), abs(pm[2] - gm[2])):.4f}")
print("QML minus grid, smallest on days 1 to 3:", f"{min(qf[0] - gm[0], qf[1] - gm[1], qf[2] - gm[2]):.4f}")
print("QML minus grid, largest on days 1 to 3:", f"{max(qf[0] - gm[0], qf[1] - gm[1], qf[2] - gm[2]):.4f}")
print("Particle miss against the grid on day 5:", f"{gm[4] - pm[4]:.4f}")
print("QML single-step volatility multiple:", f"{exp(k1 * z4 / 2):.4f}")

# When the model fails: the inlier. A return of 0.001 from the stationary prior.
zt = log(0.001 * 0.001) + 1.2704
print("Log of the squared tiny return:", f"{log(0.001 * 0.001):.4f}")
print("QML z for the tiny return:", f"{zt:.4f}")
print("QML filtered h after the tiny return:", f"{k1 * zt:.4f}")
print("Implied volatility multiple:", f"{exp(k1 * zt / 2):.4f}")""",
        "expected": None,
        "task": 'Change the fourth return in the worksheet from −6.0 to −3.0 and rerun it with everything else unchanged. Report the date-4 effective sample size of the particle filter, and the date-4 filtered log variance from the grid benchmark, the particle filter and QML. Which approximation is now close to the benchmark, and why does a smaller shock help it? What would you change in the particle filter to cope with the original −6.0 day?',
        "solution": "With a fourth return of −3.0, the particle filter's effective sample size on date 4 is 21.8053 of 50 (largest weight 0.0701), against 7.0110 for the −6.0 return. The date-4 filtered log variance is 0.8544 from the grid benchmark, 0.8033 from the particle filter and 0.6073 from QML. The particle filter is now about 0.05 from the benchmark: a −3.0 return points to log variances that many propagated particles still reach, so the weights stay spread over many particles. QML still understates the move by about 0.25, because its gain on date 4 is only about 0.12 whatever the size of the shock: the linear update is damped by the measurement variance pi²/2 = 4.93. For the −6.0 day, use far more particles (thousands), resample only when the ESS falls below a threshold, and above all propose particles that look at the observation, as an auxiliary or guided particle filter does, so that some particles land where the crash points.",
        "questions": [
            ("A QML stochastic-volatility filter predicts a log variance of 0.2 with variance 0.5, and today's return is 3.0. Using z = log y² + 1.2704 with measurement variance π²/2 = 4.9348, what is the filtered log variance?", '0.501', '0.384', '0.400', 'z = log 9 + 1.2704 = 3.4676. The gain is 0.5/(0.5 + 4.9348) = 0.0920, so the filtered value is 0.2 + 0.0920 × (3.4676 − 0.2) = 0.501. The figure 0.384 leaves out the +1.2704 correction for the mean of log ε², which biases every filtered value down. The figure 0.400 uses log |y| instead of log y², which halves the signal.'),
            ('Which statement correctly distinguishes a stochastic volatility model from GARCH(1,1)?', 'In SV the log variance has its own shock, so it stays unknown given past returns', 'In GARCH the variance has its own shock, so its likelihood requires simulation', 'In SV the variance depends only on past squared returns, just as in GARCH', "GARCH makes today's variance an exact function of past returns and variances, so its likelihood is available in closed form. SV adds an independent shock to the log variance, so the variance is latent even given the whole past and the likelihood is an integral over the volatility path, approximated by QML, MCMC or particle filters. The other two statements swap the models' properties."),
            ("Four particles carry normalized weights 0.5, 0.3, 0.1 and 0.1. What is the particle filter's effective sample size?", '2.78', '4.00', '2.00', 'ESS = 1/Σw² = 1/(0.25 + 0.09 + 0.01 + 0.01) = 1/0.36 = 2.78. The figure 4.00 is the number of particles, which the ESS equals only when all weights are equal. The figure 2.00 is 1 divided by the largest weight, a cruder measure that ignores how the remaining weight is spread.'),
            ('In a stochastic volatility model with normal ε, the log variance is stationary with variance 0.5. What kurtosis does the model imply for returns?', '4.95', '3.00', '4.50', 'For h ~ N(0, σ²), E[y⁴]/E[y²]² = 3 E[e^(2h)]/E[e^h]² = 3e^(σ²) = 3e^0.5 = 4.95. The figure 3.00 is the normal kurtosis, which would hold only with constant variance. The figure 4.50 uses the first-order approximation 3(1 + σ²), which understates the effect of the lognormal mixing.'),
        ],
        "references": [
            ('Harvey, Ruiz and Shephard 1994 · Multivariate stochastic variance models', 'https://doi.org/10.2307/2297980'),
            ('Kim, Shephard and Chib 1998 · Stochastic volatility: likelihood inference and comparison with ARCH models', 'https://doi.org/10.1111/1467-937X.00050'),
            ('Gordon, Salmond and Smith 1993 · Novel approach to nonlinear/non-Gaussian Bayesian state estimation', 'https://doi.org/10.1049/ip-f-2.1993.0015'),
            ('Andrieu, Doucet and Holenstein 2010 · Particle Markov chain Monte Carlo methods', 'https://doi.org/10.1111/j.1467-9868.2009.00736.x'),
        ],
        "terms": [
            ('Stochastic volatility', 'A model in which the log variance of returns follows its own random process with its own shock, so volatility is latent even given all past returns.'),
            ('Effective sample size', 'For a particle filter, one divided by the sum of squared normalized weights: roughly how many equally weighted particles the weighted set is worth.'),
            ('Quasi-maximum likelihood', 'Maximizing a likelihood that is known to be misspecified, here a Gaussian one for log-chi-squared errors, which still gives consistent but inefficient estimates.'),
        ],
    },
    {
        "id": '37.5',
        "part": 2,
        "title": 'Realized volatility, microstructure noise and HAR forecasting',
        "objective": 'Compute realized variance and its sampling error, quantify the microstructure-noise bias and the two-scale correction, and forecast realized variance with a HAR model read as a restricted AR(22).',
        "principle": r"""Lesson 3.19 scored variance forecasts against a realized proxy with QLIKE. This lesson builds that proxy from intraday returns and the model most often used to forecast it.

**Realized variance and what it estimates.** Let the log price follow a diffusion with spot volatility $\sigma_t$, possibly with jumps, and split a trading day into $n$ intraday returns $r_1,\dots,r_n$. Realized variance is
$$RV=\sum_{i=1}^{n}r_i^2 .$$
As the grid gets finer, $RV$ converges to the day's quadratic variation: the integrated variance $IV=\int\sigma_t^2\,dt$ plus the sum of squared jumps, or $IV$ alone when there are no jumps (Andersen, Bollerslev, Diebold and Labys 2003). A squared daily return is also unbiased for that variance, but with one observation it is hopelessly noisy; $RV$ makes volatility nearly observable. Without noise or jumps its sampling error is mixed normal, $\sqrt n\,(RV-IV)\to MN(0,2\,IQ)$, because the integrated quarticity $IQ=\int\sigma_t^4\,dt$ is itself random. Estimating $IQ$ by the realized quarticity $RQ=(n/3)\sum_ir_i^4$ gives the studentized form $(RV-IV)/\sqrt{2\,RQ/n}\to N(0,1)$, which is what inference uses. Hence $\operatorname{Var}(RV)\approx 2\,RQ/n$.

**Microstructure noise.** Recorded prices are not the efficient price: bid-ask bounce, discreteness and stale quotes add an error. Model the observed log price as $p_i=p_i^*+u_i$, with $u_i$ independent and identically distributed with mean zero and variance $\omega^2$, independent of the efficient price $p^*$. Each observed return is $r_i=r_i^*+u_i-u_{i-1}$, so
$$E[RV]=IV+2n\,\omega^2 .$$
The noise bias grows linearly with the number of returns. Adjacent returns share one $u_i$ with opposite signs, so observed returns are negatively autocorrelated at lag 1, with autocovariance $-\omega^2$. Sampling more sparsely trades this bias for sampling variance. Minimizing $(2n\omega^2)^2+2\,IQ/n$ over $n$ gives the optimal sparse count
$$n^*=\Big(\frac{IQ}{4\,\omega^4}\Big)^{1/3}$$
for a one-day horizon (Zhang, Mykland and Aït-Sahalia 2005). In a comparison across asset classes, [Liu, Patton and Sheppard 2015](https://doi.org/10.1016/j.jeconom.2015.02.008) found the simple 5-minute RV hard to beat.

**Two scales.** Sparse sampling throws data away. Zhang, Mykland and Aït-Sahalia (2005) instead split the prices into $K$ offset subgrids, each using every $K$-th price, and average the subgrid RVs into $RV^{\text{avg}}$. Its noise bias is about twice $\bar n\,\omega^2$, with $\bar n=(n-K+1)/K$. Because $RV^{\text{all}}/(2n)$ estimates $\omega^2$ when noise dominates, the two-scale estimator
$$TSRV=RV^{\text{avg}}-\frac{\bar n}{n}\,RV^{\text{all}}$$
removes the bias and is consistent for $IV$; dividing by $(1-\bar n/n)$ is their small-sample adjustment. The correction is asymptotic. It needs thousands of returns, not a dozen.

**The HAR model.** Corsi (2009) forecasts tomorrow's RV with today's value and its weekly and monthly averages:
$$RV_{t+1}=c+\beta_d\,RV_t+\beta_w\,RV_t^{(w)}+\beta_m\,RV_t^{(m)}+\varepsilon_{t+1},$$
where $RV_t^{(w)}$ averages the last 5 daily values and $RV_t^{(m)}$ the last 22. It is an AR(22) with step-shaped weights. Lag 1 gets $\beta_d+\beta_w/5+\beta_m/22$, lags 2 to 5 get $\beta_w/5+\beta_m/22$, and lags 6 to 22 get $\beta_m/22$. Three parameters reproduce the slow decay of volatility autocorrelations that Andersen, Bollerslev, Diebold and Labys modelled with long memory. The model is fitted by OLS. Its persistence is $\beta_d+\beta_w+\beta_m$ and its unconditional mean is $c/(1-\beta_d-\beta_w-\beta_m)$. The errors are heteroskedastic, so use HAC standard errors (Lesson 3.11) or model $\log RV$.

**HARQ.** Today's RV is measured with error, $\operatorname{Var}(RV_t)\approx 2\,RQ_t/n$, and a noisy regressor has an attenuated coefficient. Bollerslev, Patton and Quaedvlieg (2016) let the daily coefficient vary as $\beta_d+\beta_Q\sqrt{RQ_t}$. Estimated $\beta_Q$ is negative in their data, so days whose RV is measured imprecisely get less weight.

**Evidence.** A theoretical noise model for the bias, plus synthetic intraday returns and chosen HAR coefficients for the worked numbers.""",
        "case": r"""The Cedar Nusantara desk measures the daily variance of a fictional index from 12 intraday returns, in percent: 0.3, $-0.2$, 0.4, 0.1, $-0.5$, 0.2, 0.6, $-0.1$, $-0.3$, 0.2, 0.1 and $-0.4$.

**Step 1: realized variance and its error.** The squares sum to $RV=1.2600$. The fourth powers sum to 0.2646, so $RQ=4\times0.2646=1.0584$ and the standard error of RV is $\sqrt{2\times1.0584/12}=0.4200$. With 12 returns, the estimate is uncertain by a third of its value even before any noise.

**Step 2: signs of noise and the two-scale correction.** The sum of products of adjacent returns is $-0.2400$, negative as noise predicts. Summing adjacent returns gives the two subgrids of $K=2$. One starts with the first price, with returns 0.1, 0.5, $-0.3$, 0.5, $-0.1$ and $-0.3$, and gives an RV of 0.7000. The other starts with the second price and gives 1.0900. Which offset you happen to use moves the sparse estimate by 0.3900. Their average is 0.8950, with $\bar n=5.5$. The implied noise variance is 1.26/24 = 0.0525, and $TSRV=0.895-(5.5/12)\times1.26=0.3175$, or 0.5862 with the small-sample adjustment. With 12 returns these corrections only illustrate the formulas. $RV/(2n)$ estimates the noise only when noise dominates RV, which takes thousands of returns.

**Step 3: a HAR forecast.** The desk's fitted HAR has $c=0.05$, $\beta_d=0.40$, $\beta_w=0.35$ and $\beta_m=0.20$. Today's RV is 2.5, its weekly average 1.6 and its monthly average 1.1, so tomorrow's forecast is
$$0.05+0.40\times2.5+0.35\times1.6+0.20\times1.1=1.8300 .$$
The persistence is 0.9500 and the unconditional mean 0.05/0.05 = 1.0000, so the forecast sits well above the long-run level and will decay toward it. Read as an AR(22), the weights are 0.4791 on lag 1, 0.0791 on each of lags 2 to 5 and 0.0091 on each of lags 6 to 22, summing to the same 0.9500.""",
        "workflow": r"""**Tools.** pandas builds the daily RV series and the `arch` package fits the HAR by OLS (arch 9, pandas 3):

```python
import numpy as np
import pandas as pd
from arch.univariate import HARX

lp = np.log(px.resample("5min").last().dropna())          # px: intraday prices, DatetimeIndex
r5 = 100 * lp.groupby(lp.index.date).diff().dropna()      # 5-minute returns in percent, no overnight
rv = (r5 ** 2).groupby(r5.index.date).sum()               # daily realized variance
res = HARX(rv.to_numpy(), lags=[1, 5, 22]).fit(disp="off")
print(res.params)                                         # Const, y[0:1], y[0:5], y[0:22]
print(res.forecast(horizon=1).mean.iloc[-1])              # next-day RV forecast
```

Grouping by date before differencing keeps the overnight return out of RV; report it separately. For HAC standard errors fit the same regressors with `statsmodels.api.OLS(...).fit(cov_type="HAC", cov_kwds={"maxlags": 22})`. Evaluate the forecasts with QLIKE as in Lesson 3.19, which ranks forecasts as the true variance would whenever the proxy is unbiased, however noisy.

**Diagnostics.**
- Plot average RV against the sampling interval. A curve that rises as the interval shrinks reveals noise; choose the interval where it flattens.
- Check the lag-1 autocorrelation of intraday returns. A clearly negative value at your chosen frequency means noise still matters there.
- Compare RV with a jump-robust measure on stress days. A large gap means RV is measuring jumps as well as diffusive variance.
- Re-estimate the HAR on rolling windows, and fit it to $\log RV$ as well. Coefficients that move after a volatility regime change signal a break (Lesson 3.37).

**When the model fails.** The estimator, not the model, fails first. With integrated variance 1 and noise variance $\omega^2=0.0025$, the expected RV is 1.0050 with one return a day, 1.3900 with 78 five-minute returns, 2.9500 with 390 one-minute returns and 118.0000 with 23,400 one-second returns. Sampling every second, the "most precise" choice, reports a variance 118 times the truth, and a HAR fitted to that series forecasts noise. With constant volatility, so that $IQ=1$, the optimal sparse count is $n^*=(1/(4\times0.0025^2))^{1/3}=34.1995$ returns a day, one every 11.4037 minutes of a 390-minute session. The HAR itself fails in a regime change. After a calm month, the weekly and monthly averages hold the forecast down for days after a volatility spike, because the model is linear and was fitted to calm data.

**What to report.** Report the sampling frequency and how it was chosen, the treatment of overnight returns and jumps, the noise diagnostics, the HAR coefficients with HAC errors, and the forecast loss (QLIKE) against a random-walk RV benchmark.""",
        "formula": 'RV=\\sum_{i=1}^{n}r_i^2,\\qquad E[RV]=IV+2n\\omega^2,\\qquad RV_{t+1}=c+\\beta_dRV_t+\\beta_wRV_t^{(w)}+\\beta_mRV_t^{(m)}+\\varepsilon_{t+1}',
        "language": 'python',
        "code": r"""from math import sqrt

# Twelve intraday returns of the fictional index, percent.
r = [0.3, -0.2, 0.4, 0.1, -0.5, 0.2, 0.6, -0.1, -0.3, 0.2, 0.1, -0.4]
n = len(r)
rv = 0.0
s4 = 0.0
for x in r:
    rv += x * x
    s4 += x * x * x * x
rq = n / 3 * s4
print("Realized variance:", f"{rv:.4f}")
print("Sum of fourth powers:", f"{s4:.4f}")
print("Realized quarticity:", f"{rq:.4f}")
print("Standard error of RV:", f"{sqrt(2 * rq / n):.4f}")

# Signs of noise: sum of products of adjacent returns.
ac = 0.0
for i in range(1, n):
    ac += r[i] * r[i - 1]
print("Sum of adjacent products:", f"{ac:.4f}")

# Two subgrids of K = 2: prices 0, 2, 4, ... and prices 1, 3, 5, ...
sub0 = 0.0
for i in range(0, n, 2):
    sub0 += (r[i] + r[i + 1]) * (r[i] + r[i + 1])
sub1 = 0.0
for i in range(1, n - 1, 2):
    sub1 += (r[i] + r[i + 1]) * (r[i] + r[i + 1])
avg = (sub0 + sub1) / 2
nbar = (n - 2 + 1) / 2
tsrv = avg - nbar / n * rv
print("Subgrid RV from the first price:", f"{sub0:.4f}")
print("Subgrid RV from the second price:", f"{sub1:.4f}")
print("Gap between the subgrids:", f"{sub1 - sub0:.4f}")
print("Average subgrid RV:", f"{avg:.4f}")
print("Implied noise variance:", f"{rv / (2 * n):.4f}")
print("Two-scale RV:", f"{tsrv:.4f}")
print("Two-scale RV, small-sample adjusted:", f"{tsrv / (1 - nbar / n):.4f}")

# HAR forecast.
c = 0.05
bd = 0.40
bw = 0.35
bm = 0.20
fc = c + bd * 2.5 + bw * 1.6 + bm * 1.1
pers = bd + bw + bm
print("HAR forecast:", f"{fc:.4f}")
print("Persistence:", f"{pers:.4f}")
print("Unconditional mean RV:", f"{c / (1 - pers):.4f}")
w1 = bd + bw / 5 + bm / 22
w2 = bw / 5 + bm / 22
w6 = bm / 22
print("AR(22) weight on lag 1:", f"{w1:.4f}")
print("AR(22) weight on lags 2 to 5:", f"{w2:.4f}")
print("AR(22) weight on lags 6 to 22:", f"{w6:.4f}")
print("Sum of AR(22) weights:", f"{w1 + 4 * w2 + 17 * w6:.4f}")

# When the model fails: noise bias E[RV] = IV + 2 n omega^2 with IV = 1, omega^2 = 0.0025.
om2 = 0.0025
for m in [1, 78, 390, 23400]:
    print(f"Expected RV with {m} returns:", f"{1 + 2 * m * om2:.4f}")
nstar = (1 / (4 * om2 * om2)) ** (1 / 3)
print("Optimal sparse count:", f"{nstar:.4f}")
print("Minutes between returns at the optimum:", f"{390 / nstar:.4f}")""",
        "expected": None,
        "task": "Another fictional day has 12 intraday returns, in percent: 0.2, −0.3, 0.1, 0.4, −0.2, −0.1, 0.3, −0.4, 0.2, 0.1, −0.3 and 0.2. Compute RV, RQ and the standard error of RV, the sum of adjacent products, the two K = 2 subgrid RVs, their average and the two-scale estimate. Then compute the HAR forecast with the lesson's coefficients when today's RV is 1.8, the weekly average 1.5 and the monthly average 1.2, and the expected RV with 78 and 390 returns, and the optimal sparse count, when IV = 1 and the noise variance is 0.004. Explain the sign of the two-scale estimate.",
        "solution": 'RV = 0.7800, the fourth powers sum to 0.0822, so RQ = 4 × 0.0822 = 0.3288 and the standard error of RV is sqrt(2 × 0.3288/12) = 0.2341. The sum of adjacent products is −0.4100, strongly negative. The subgrid from the first price has returns −0.1, 0.5, −0.3, −0.1, 0.3 and −0.1, giving 0.4600; the subgrid from the second price gives 0.2000. Their average is 0.3300, and the two-scale estimate is 0.33 − (5.5/12) × 0.78 = −0.0275 (−0.0508 adjusted). The HAR forecast is 0.05 + 0.40 × 1.8 + 0.35 × 1.5 + 0.20 × 1.2 = 1.5350. With noise variance 0.004 the expected RV is 1 + 2 × 78 × 0.004 = 1.6240 with 78 returns and 4.1200 with 390, and the optimal sparse count is (1/(4 × 0.004²))^(1/3) = 25.0. The two-scale estimate is negative, which no variance can be. Its correction treats RV/(2n) = 0.0325 as the noise variance, an estimate that is valid only when noise dominates RV over thousands of returns. With 12 returns RV is mostly integrated variance, so the correction subtracts far too much. The estimator is consistent, not reliable in tiny samples; at this size, report the sparse average and its uncertainty instead.',
        "questions": [
            ("A day's integrated variance is 0.8 (percent squared) and the price carries independent noise with variance 0.001. What realized variance do you expect from 288 intraday returns?", '1.376', '0.800', '1.088', 'Each observed return adds the difference of two noise terms, so E[RV] = IV + 2nω² = 0.8 + 2 × 288 × 0.001 = 1.376. The figure 0.800 ignores the noise; it is the limit only for an efficient price. The figure 1.088 adds nω² instead of 2nω², missing that each noise term enters two adjacent returns.'),
            ('How can a HAR model with only daily, weekly and monthly terms reproduce the slow decay of volatility autocorrelations?', 'Its averages make it an AR(22) whose lag weights fall in steps from short to long', 'It differences realized variance first, which removes the long memory before fitting', 'It filters daily returns through GARCH, whose persistence then carries to the RV terms', 'The weekly and monthly averages spread weight over lags 1 to 22 in three steps (here 0.4791, 0.0791 and 0.0091), so a three-parameter model mimics a slowly decaying lag profile. HAR is fitted to RV levels or logs, not to differences, and it uses no GARCH filter: its regressors are realized measures themselves.'),
            ("A HAR model has intercept 0.1 and coefficients 0.3 (daily), 0.4 (weekly) and 0.2 (monthly). Today's RV is 1.5, its weekly average 1.2 and its monthly average 1.0. What is tomorrow's RV forecast?", '1.23', '1.13', '1.50', "The forecast is 0.1 + 0.3 × 1.5 + 0.4 × 1.2 + 0.2 × 1.0 = 0.1 + 0.45 + 0.48 + 0.2 = 1.23. The figure 1.13 leaves out the intercept. The figure 1.50 is the random-walk forecast that repeats today's RV, ignoring the pull toward the unconditional mean of 0.1/(1 − 0.9) = 1.0."),
            ("A day's diffusive integrated variance is 1 (percent squared), and the price also jumps once by 3%. Ignoring microstructure noise, to what does realized variance converge as the sampling interval shrinks?", '10', '1', '4', 'Realized variance converges to the quadratic variation, which is the integrated variance plus the sum of squared jumps: 1 + 3² = 10. The figure 1 is the integrated variance alone, which RV estimates only on days without jumps; separating the two needs a jump-robust measure. The figure 4 adds the jump size (1 + 3) instead of its square.'),
        ],
        "references": [
            ('Andersen, Bollerslev, Diebold and Labys 2003 · Modeling and forecasting realized volatility', 'https://doi.org/10.1111/1468-0262.00418'),
            ('Corsi 2009 · A simple approximate long-memory model of realized volatility', 'https://doi.org/10.1093/jjfinec/nbp001'),
            ('Zhang, Mykland and Aït-Sahalia 2005 · A tale of two time scales', 'https://doi.org/10.1198/016214505000000169'),
            ('Bollerslev, Patton and Quaedvlieg 2016 · Exploiting the errors: a simple approach for improved volatility forecasting', 'https://doi.org/10.1016/j.jeconom.2015.10.007'),
        ],
        "terms": [
            ('Realized variance', "The sum of squared intraday returns over a day. Without noise it converges to the day's quadratic variation as sampling gets finer."),
            ('Microstructure noise', 'The gap between recorded prices and the efficient price, from bid-ask bounce, price discreteness and stale quotes. It biases realized variance upward in proportion to the number of returns.'),
            ('HAR model', "A regression of tomorrow's realized variance on today's value and its weekly and monthly averages: a restricted AR(22) that mimics long memory with three slopes."),
        ],
    },
    {
        "id": '37.6',
        "part": 2,
        "title": 'Mixed-frequency regression: MIDAS weights, U-MIDAS and real-time windows',
        "objective": 'Build beta-weighted MIDAS regressors from monthly data, estimate the weight shape by profiling a nonlinear least-squares fit, and keep every window inside the information set of its forecast date.',
        "principle": r"""Quarterly targets such as GDP growth arrive weeks after the quarter ends, while monthly indicators and daily market prices arrive sooner and more often. Lesson 37.3 noted that the state-space route can link quarterly series to monthly factors. Mixed-data sampling (MIDAS) regression is the direct, single-equation alternative (Ghysels, Santa-Clara and Valkanov 2006).

**Aggregation throws away timing.** The usual fix for a frequency mismatch averages the three months of each quarter and regresses quarterly on quarterly. That imposes equal weights. A collapse in the quarter's last month counts no more than a boom in its first, and months from earlier quarters count for nothing. The opposite extreme regresses on every monthly lag separately, which costs one coefficient per lag.

**MIDAS: a parsimonious lag polynomial.** For a quarterly target $y_q$ and the $K$ most recent monthly values $x_{q,1},\dots,x_{q,K}$, newest first,
$$y_q=a+b\sum_{k=1}^{K}w_k(\theta)\,x_{q,k}+\varepsilon_q,\qquad \sum_kw_k(\theta)=1 .$$
Normalizing the weights separates the size of the effect, $b$, from its timing, $w(\theta)$. Two weight families dominate (Ghysels, Sinko and Valkanov 2007). The normalized beta weights evaluate a beta density on an interior grid; this lesson uses
$$w_k(\theta_1,\theta_2)=\frac{x_k^{\theta_1-1}(1-x_k)^{\theta_2-1}}{\sum_jx_j^{\theta_1-1}(1-x_j)^{\theta_2-1}},\qquad x_k=\frac{k}{K+1},$$
so the endpoints 0 and 1, where the density can be infinite, are never used. Packages differ in how they keep the density off the endpoints, so numeric weights depend on the implementation. With $\theta_1=1$ and $\theta_2>1$ the weights decline monotonically, faster as $\theta_2$ grows; $\theta_2<1$ makes them rise, and $\theta_1=\theta_2=1$ gives flat weights, so the usual average is a special case. The exponential Almon weights set $w_k\propto\exp(\theta_1k+\theta_2k^2)$. Either way, two parameters describe any number of lags, which matters when $K$ is 66 trading days in a quarter.

**Estimation.** The model is linear in $(a,b)$ and nonlinear in $\theta$. For fixed $\theta$, OLS gives $a$, $b$ and the sum of squared residuals $SSR(\theta)$. Minimizing $SSR(\theta)$ over a grid or with a numerical optimizer gives the nonlinear least-squares estimate. Profiling this way shows directly how well the data pin down $\theta$. A flat $SSR$ means the timing is not identified, even when $b$ is.

**U-MIDAS.** Foroni, Marcellino and Schumacher (2015) showed that when the frequency gap is small, as from monthly to quarterly with a few lags, simply estimating every lag coefficient by OLS (unrestricted MIDAS) often forecasts as well or better. It needs no nonlinear optimization and imposes no shape. Its cost is one coefficient per lag plus the intercept, $K+1$ in all, which rules it out for daily data or short samples.

**Leads and real-time windows.** A forecast dated within the quarter can use only the months already released. Each forecast date therefore has its own window, and the weights estimated for "three months known" do not apply when two are known; Andreou, Ghysels and Kourtellos (2013) treat such within-quarter information as leads. They also found that daily financial data, entered through MIDAS weights, can improve quarterly macroeconomic forecasts. The discipline is the one of Lesson 37.3: a window must contain only values published by the forecast date, in the vintage then available.

**Evidence.** A synthetic experiment: one fictional monthly indicator and five fictional quarters of growth, fitted on a grid.""",
        "case": r"""The Cedar Nusantara desk nowcasts quarterly activity growth (percent) from its monthly activity indicator, using the latest $K=6$ monthly values with beta weights and $\theta_1=1$. Each quarter's nowcast is made the day the quarter's last monthly value is released.

**Step 1: what timing does to one nowcast.** With $\theta=(1,3)$ and $x_k=k/7$, the weights are 0.3956, 0.2747, 0.1758, 0.0989, 0.0440 and 0.0110. The latest six values, newest first, are 0.9, 0.6, 0.2, $-0.4$, 0.1 and 0.3, so the weighted indicator is 0.5242. With illustrative coefficients $a=1.0$ and $b=1.5$, the nowcast is 1.7863. Flat weights give a mean of 0.2833 and a nowcast of 1.4250. The two strong recent months add 0.3613 percentage points once timing is allowed to matter.

**Step 2: estimating the timing.** The monthly series, oldest first, is $-0.8$, $-1.0$, $-0.6$, 0.1, 0.6, 1.3, 0.7, $-0.7$, $-1.1$, 0.1, 0.5, $-0.8$, 0.3, 0.1, $-0.4$, 0.2, 0.6, 0.9. Quarters end in months 6, 9, 12, 15 and 18, so consecutive six-month windows overlap by three months, and quarterly growth was 2.1, 0.1, 0.5, 0.7 and 2.0. For each $\theta_2$ on the grid, OLS gives $a$ and $b$, and the sums of squared residuals are:
- $\theta_2=1$ (flat weights): 3.1061
- $\theta_2=2$: 0.5177
- $\theta_2=3$: 0.0429
- $\theta_2=4$: 0.0093
- $\theta_2=6$: 0.0230
- $\theta_2=8$: 0.0266

The minimum is at $\theta_2=4$, with $a=0.9677$ and $b=1.5604$. Its weights are 0.4898, 0.2834, 0.1451, 0.0612, 0.0181 and 0.0023, so the latest month alone carries almost half. The fitted value for the last quarter is 1.9319, against an outcome of 2.0.

**Step 3: what the grid says and does not say.** Flat weights leave a sum of squared residuals 334.3 times that of the best grid point. Measure each increase against the residual variance at the optimum, $SSR_{\min}/2$ with two degrees of freedom left, to get an approximate $F$ statistic, $(SSR(\theta_2)-SSR_{\min})/(SSR_{\min}/2)$. Flat weights give 666.57 and $\theta_2=2$ gives 109.43, far above 18.5128, the 5% critical value of $F(1,2)$. But $\theta_2=3$, 6 and 8 give only 7.23, 2.96 and 3.73. Recent months matter, but how fast the weights decay is barely identified by five quarters. U-MIDAS, with one coefficient per month plus an intercept, needs 7 parameters and cannot be estimated at all from 5 quarters.""",
        "workflow": r"""**Tools.** statsmodels has no MIDAS class, so the fit is a few lines of scipy. The recipe estimates all four parameters by nonlinear least squares (scipy 1.18):

```python
import numpy as np
from scipy.optimize import least_squares

def beta_weights(theta1, theta2, k):
    xg = np.arange(1, k + 1) / (k + 1)
    w = xg ** (theta1 - 1) * (1 - xg) ** (theta2 - 1)
    return w / w.sum()

def residuals(params, y, X):                      # X: quarters x K, months newest first
    a, b, t1, t2 = params
    return y - a - b * X @ beta_weights(t1, t2, X.shape[1])

fit = least_squares(residuals, x0=[0.0, 1.0, 1.0, 3.0], args=(y, X),
                    bounds=([-np.inf, -np.inf, 1.0, 1.0], [np.inf, np.inf, 50.0, 50.0]))
print(fit.x, 2 * fit.cost)                        # parameters and the sum of squared residuals
```

On the lesson's five quarters this fit moves to $\theta_1=2.45$ and $\theta_2=5.89$, with a sum of squared residuals of 0.0032 and one degree of freedom left, which is overfitting, not discovery. Build `X` from a monthly series indexed by release date, not by reference month. For U-MIDAS, regress `y` on the columns of `X` with `statsmodels.api.OLS`, using HAC standard errors (Lesson 3.11) if the residuals are autocorrelated, for example with multi-step targets.

**Diagnostics.**
- Plot $SSR(\theta)$, or the profile likelihood, over the weight parameters. Report the range of $\theta$ within a tolerance of the minimum, not only the argmin.
- Compare the MIDAS fit with flat weights and with U-MIDAS on a pseudo out-of-sample period. Keep the more complex model only if it wins there.
- For every forecast date, list the months in the window with their release dates. Any month released after the forecast date is a bug.
- Re-estimate on expanding windows, so that $\theta$, like $a$ and $b$, uses only past quarters.

**When the model fails.** Leakage is the failure that matters most in practice. Suppose the backtest's windows are aligned by reference month, and the month after the last quarter, with a value of $-1.5$, is slotted in as the newest value. At the nowcast date that month had not been released. With the fitted model ($\theta_2=4$, $a=0.9677$, $b=1.5604$), the window $(-1.5,0.9,0.6,0.2,-0.4,0.1)$ gives a nowcast of 0.3633 instead of 1.9319, a change of $-1.5686$ percentage points from one misaligned month. Whether that makes the backtest look better or worse in a given quarter, it scores a forecast that nobody could have made, and its average error cannot be compared with live performance. The second failure is weak identification: five quarters cannot separate $\theta_2=4$ from $\theta_2=8$ (an $F$ statistic of 3.73), and freeing $\theta_1$ as well, as in the recipe above, lowers the SSR further only by overfitting.

**What to report.** Report the weight family, the lag length $K$ and its justification, the profile of SSR over $\theta$, the information set of each forecast date with release dates, and the out-of-sample comparison with flat weights and U-MIDAS.""",
        "formula": 'y_q=a+b\\sum_{k=1}^{K}w_k(\\theta)\\,x_{q,k}+\\varepsilon_q,\\qquad w_k(\\theta_1,\\theta_2)=\\frac{x_k^{\\theta_1-1}(1-x_k)^{\\theta_2-1}}{\\sum_jx_j^{\\theta_1-1}(1-x_j)^{\\theta_2-1}},\\quad x_k=\\frac{k}{K+1}',
        "language": 'python',
        "code": r"""import numpy as np

kk = 6
idx = np.array(range(kk))

def wts(t1, t2):
    # Normalized beta weights on the interior grid x_k = k / (K + 1), newest month first.
    raw = idx * 0.0
    for k in range(kk):
        xk = (k + 1) / (kk + 1)
        raw = np.where(idx == k, xk ** (t1 - 1) * (1 - xk) ** (t2 - 1), raw)
    return raw / sum(raw)

# Step 1: one nowcast with theta = (1, 3) and illustrative coefficients a = 1.0, b = 1.5.
w3 = wts(1, 3)
for k in range(kk):
    print(f"Weight on month {k + 1}, theta2 = 3:", f"{w3[k]:.4f}")
latest = [0.9, 0.6, 0.2, -0.4, 0.1, 0.3]       # newest first
wv = 0.0
fl = 0.0
for k in range(kk):
    wv += w3[k] * latest[k]
    fl += latest[k] / kk
print("Weighted indicator:", f"{wv:.4f}")
print("Nowcast with beta weights:", f"{1.0 + 1.5 * wv:.4f}")
print("Flat mean:", f"{fl:.4f}")
print("Nowcast with flat weights:", f"{1.0 + 1.5 * fl:.4f}")
print("Effect of timing on the nowcast:", f"{1.5 * (wv - fl):.4f}")

# Step 2: one monthly series (oldest first) and five quarters ending in months 6, 9, 12, 15, 18.
x = [-0.8, -1.0, -0.6, 0.1, 0.6, 1.3, 0.7, -0.7, -1.1, 0.1, 0.5, -0.8, 0.3, 0.1, -0.4, 0.2, 0.6, 0.9]
ends = [6, 9, 12, 15, 18]
g = [2.1, 0.1, 0.5, 0.7, 2.0]

def window_value(w, e):
    # Weighted sum of months e, e-1, ..., e-5 (newest first); e is a 1-based month number.
    s = 0.0
    for k in range(kk):
        s += w[k] * x[e - 1 - k]
    return s

def fit(t2):
    # OLS of growth on the weighted indicator. Returns [a, b, SSR].
    w = wts(1, t2)
    mw = 0.0
    mg = 0.0
    for q in range(5):
        mw += window_value(w, ends[q]) / 5
        mg += g[q] / 5
    sxy = 0.0
    sxx = 0.0
    for q in range(5):
        d = window_value(w, ends[q]) - mw
        sxy += d * (g[q] - mg)
        sxx += d * d
    b = sxy / sxx
    a = mg - b * mw
    ssr = 0.0
    for q in range(5):
        e = g[q] - a - b * window_value(w, ends[q])
        ssr += e * e
    return [a, b, ssr]

best = 0
best_ssr = 1000000.0
for t2 in [1, 2, 3, 4, 6, 8]:
    res = fit(t2)
    print(f"SSR at theta2 = {t2}:", f"{res[2]:.4f}")
    if res[2] < best_ssr:
        best_ssr = res[2]
        best = t2
for t2 in [1, 2, 3, 6, 8]:
    print(f"F statistic against the best, theta2 = {t2}:", f"{(fit(t2)[2] - best_ssr) / (best_ssr / 2):.2f}")
print("Critical value, F(1, 2) at 5%:", f"{18.5128:.4f}")
res = fit(best)
wb = wts(1, best)
print("Best theta2 on the grid:", best)
print("Intercept a:", f"{res[0]:.4f}")
print("Slope b:", f"{res[1]:.4f}")
for k in range(kk):
    print(f"Weight on month {k + 1}, best theta2:", f"{wb[k]:.4f}")
fitted = res[0] + res[1] * window_value(wb, 18)
print("Fitted value, last quarter:", f"{fitted:.4f}")
print("Flat-weight SSR relative to the best:", f"{fit(1)[2] / best_ssr:.1f}")
print("U-MIDAS parameters needed:", kk + 1)

# When the model fails: month 19 (-1.5), released after the nowcast date, slips into the window.
leak = [-1.5, 0.9, 0.6, 0.2, -0.4, 0.1]
lv = 0.0
for k in range(kk):
    lv += wb[k] * leak[k]
print("Nowcast with the leaked month:", f"{res[0] + res[1] * lv:.4f}")
print("Change caused by the leak:", f"{res[0] + res[1] * lv - fitted:.4f}")""",
        "expected": None,
        "task": "Keep the lesson's monthly series, windows and theta1 = 1, but suppose quarterly growth was 1.6, 0.6, 0.8, 0.9 and 1.5. Compute the sum of squared residuals at theta2 = 1, 2, 3, 4, 6 and 8, the best grid value with its intercept and slope, the fitted value for the last quarter, and the nowcast when the unreleased month −1.5 slips into the last window. Is the decay of the weights better identified than in the lesson? Explain what the size of the leak's effect depends on.",
        "solution": "The sums of squared residuals are 0.7471 (theta2 = 1, flat weights), 0.1351 (2), 0.0119 (3), 0.0004 (4), 0.0017 (6) and 0.0020 (8). The best grid value is theta2 = 4, with a = 1.0253 and b = 0.7602, and the fitted value for the last quarter is 1.0253 + 0.7602 × 0.6179 = 1.4950. With the leaked month the weighted indicator becomes −0.3873, so the nowcast falls to 1.0253 + 0.7602 × (−0.3873) = 0.7309, a change of −0.7641. Absolute sums of squares cannot be compared across the two data sets, because their residual variances differ; compare F statistics instead, (SSR − SSR_min)/(SSR_min/2), against 18.5128. With the task's growth figures theta2 = 3 gives F = 61.89 and is rejected, while theta2 = 6 and 8 give 6.96 and 8.91 and are not. The lesson's data could not reject theta2 = 3 (F = 7.23). So the decay is somewhat better identified from below, but neither data set separates theta2 = 4 from 8. The leak's effect equals b times the weight on the newest slot (0.4898 at theta2 = 4) times the gap between the leaked value and the value it displaces, plus the shift of every other month by one slot. Here b is about half the lesson's, so the same misalignment moves the nowcast about half as much; a steeper weight profile would make it larger.",
        "questions": [
            ('MIDAS beta weights use K = 3 monthly lags, theta1 = 1 and theta2 = 2, on the grid x_k = k/(K + 1). What weight does the newest month get?', '0.500', '0.333', '0.750', 'The grid is x = 0.25, 0.50, 0.75, and with theta1 = 1 the raw weights are (1 − x)^(theta2 − 1) = 0.75, 0.50 and 0.25, summing to 1.5. Normalized, the newest month gets 0.75/1.5 = 0.500. The figure 0.333 is the flat weight, which needs theta2 = 1. The figure 0.750 is the raw weight before normalization.'),
            ("A desk replaces its regression of quarterly growth on the quarter's average monthly indicator with a two-parameter beta-weighted MIDAS regression over the last six months. What does MIDAS add?", 'It estimates the timing of the effect, so recent months can count more, at two extra parameters', 'It removes estimation error in the slope, because six months contain more data than one quarter', 'It makes the regression linear in all parameters, so OLS gives the weights directly', "MIDAS separates the size of the effect, b, from its timing, w(θ), and lets the data choose a weight profile with only two parameters; equal weights are a special case. The number of quarters, and so the slope's sampling error, is unchanged, and the weights enter nonlinearly: they need nonlinear least squares or a grid search, unlike U-MIDAS."),
            ('A quarterly target is to be predicted from 12 monthly lags of one indicator. How many coefficients, including the intercept, does U-MIDAS estimate, and how many does a beta-weighted MIDAS regression with free theta1 and theta2?', '13 and 4', '12 and 2', '36 and 4', 'U-MIDAS estimates one coefficient per monthly lag plus an intercept, 12 + 1 = 13. Beta-weighted MIDAS estimates the intercept, the slope and the two weight parameters, 4 in all, whatever the number of lags. The figure 12 and 2 leaves out the intercept and the slope, and 36 counts three months for each of the 12 lags, as if each lag were a quarter.'),
            ('A monthly indicator for March is released on 20 April, and first-quarter GDP is released on 5 May. Which monthly values may a nowcast of first-quarter GDP dated 10 April use?', 'January and February only, the months released by 10 April', 'January to March, because March belongs to the first quarter', 'February and March, the two latest months of the quarter', "A nowcast may use only data published by its date. On 10 April the March value is not yet out (it arrives on 20 April), so the window holds January and February, with a different weight scheme for a two-month-known position. Taking the quarter's latest months, or assigning months by reference period, puts the unreleased March value into the window; in a backtest that is leakage."),
        ],
        "references": [
            ('Ghysels, Santa-Clara and Valkanov 2006 · Predicting volatility: getting the most out of return data sampled at different frequencies', 'https://doi.org/10.1016/j.jeconom.2005.01.004'),
            ('Ghysels, Sinko and Valkanov 2007 · MIDAS regressions: further results and new directions', 'https://doi.org/10.1080/07474930600972467'),
            ('Foroni, Marcellino and Schumacher 2015 · Unrestricted mixed data sampling (MIDAS): MIDAS regressions with unrestricted lag polynomials', 'https://doi.org/10.1111/rssa.12043'),
            ('Andreou, Ghysels and Kourtellos 2013 · Should macroeconomic forecasters use daily financial data and how?', 'https://doi.org/10.1080/07350015.2013.767199'),
        ],
        "terms": [
            ('MIDAS regression', 'A regression of a low-frequency target on many high-frequency lags whose coefficients follow a parametric weight function, so the number of parameters does not grow with the number of lags.'),
            ('U-MIDAS', 'Unrestricted MIDAS: every high-frequency lag gets its own coefficient, estimated by OLS. It works when the frequency gap and lag length are small.'),
            ('Real-time window', 'The set of high-frequency values actually published by a forecast date, in the vintage then available. A backtest must rebuild it for every date.'),
        ],
    },
    {
        "id": '37.7',
        "part": 2,
        "title": 'Forecast combination and comparison: Diebold–Mariano and model confidence sets',
        "objective": 'Estimate combination weights and explain why equal weights often win, test equal predictive accuracy with the Diebold–Mariano statistic and its small-sample correction, handle nested models, and run a model confidence set elimination.',
        "principle": r"""Lesson 3.15 chose among forecasting models with information criteria and rolling windows, and recommended the Diebold–Mariano test with Newey–West weighting; Lesson 2.18 scored forecasts with MAE and RMSE. This lesson goes deeper: the test's small-sample correction and kernel choice, its failure for nested models, combinations of forecasts, and model confidence sets for many models.

**Combination weights.** Two forecasts with errors $e_A$ and $e_B$, combined with weight $w$ on A, have error $we_A+(1-w)e_B$ and mean squared error $w^2m_{AA}+(1-w)^2m_{BB}+2w(1-w)m_{AB}$, where $m$ denotes a mean product of errors. Setting the derivative to zero gives
$$w^*=\frac{m_{BB}-m_{AB}}{m_{AA}+m_{BB}-2m_{AB}}$$
(Bates and Granger 1969, who wrote it with variances; with unbiased forecasts the two coincide). The denominator is the mean squared difference of the two errors. When the errors are highly correlated it is small, so $w^*$ is estimated with large error and can land far outside $[0,1]$, putting a large positive weight on one forecast and a negative weight on the other. Out of sample, equal weights often beat estimated ones, the "forecast combination puzzle". [Smith and Wallis 2009](https://doi.org/10.1111/j.1468-0084.2008.00541.x) explain it by the sampling error in the estimated weights.

**The Diebold–Mariano test.** For a loss function $L$, let $d_t=L(e_{A,t})-L(e_{B,t})$, and test $H_0:E[d_t]=0$ with
$$DM=\frac{\bar d}{\sqrt{\widehat{\mathrm{LRV}}/n}},\qquad \mathrm{LRV}=\gamma_0+2\sum_{j\ge1}\gamma_j ,$$
where $\gamma_j$ are the autocovariances of $d_t$ and LRV is their long-run variance (Lesson 3.11). Diebold and Mariano (1995) showed that $DM$ is asymptotically standard normal when $d_t$ is covariance stationary. Optimal $h$-step errors follow an MA($h-1$), so $d_t$ is autocorrelated up to lag $h-1$. The original truncated (rectangular) kernel at that lag can return a negative variance; a Bartlett (Newey–West) kernel cannot. Harvey, Leybourne and Newbold (1997) found the test oversized in small samples. They proposed multiplying $DM$ by $\sqrt{(n+1-2h+h(h-1)/n)/n}$ and comparing it with Student's $t$ with $n-1$ degrees of freedom. As Lesson 3.15 noted, the test compares forecasts, treating each model with its estimation scheme as a fixed forecasting method. It is not a test of which population model is true.

**Nested models.** If model B adds predictors to model A, then under the null that the extra coefficients are zero both models have the same population forecast. The loss differential then degenerates, and the normal approximation fails. Worse, estimating the useless coefficients adds noise to B's forecasts, so B's MSE is expected to exceed A's even under the null. [Clark and West 2007](https://doi.org/10.1016/j.jeconom.2006.05.023) correct for that noise. They test the mean of $f_t=e_{A,t}^2-\big[e_{B,t}^2-(\hat y_{A,t}-\hat y_{B,t})^2\big]$ with a one-sided $t$ statistic, whose standard normal critical values give approximately correct size.

**The model confidence set.** With many models, pairwise tests multiply (Lesson 3.28). Hansen, Lunde and Nason (2011) start from the full set and test equal expected loss within it. If the test rejects, they drop the worst model and test again, until it no longer rejects. The survivors form a set that contains the best model with probability at least $(1-\alpha)$ asymptotically. One version of the statistic studentizes each model's mean loss relative to the set average, $t_i=(\bar L_i-\bar L_\cdot)/\widehat{se}_i$, and takes $T_{\max}=\max_it_i$. Its null distribution comes from a block bootstrap of the loss series, recentred at the sample means, and the model with the largest $t_i$ is the one eliminated.

**Evidence.** A synthetic experiment: fictional forecast errors and losses, with a ten-row bootstrap that is illustrative only.""",
        "case": r"""The Cedar Nusantara desk compares two forecasts of monthly activity growth over 12 months: A, its factor nowcast, and B, an autoregressive benchmark. The errors are
- A: 0.5, $-1.2$, 0.8, 0.3, $-0.6$, 1.5, $-0.9$, 0.4, 1.1, $-0.7$, 0.2, $-1.3$
- B: 0.9, $-1.0$, 1.4, 0.1, $-1.1$, 1.6, $-1.5$, 0.2, 1.3, $-1.2$, 0.6, $-1.4$

**Step 1: the Diebold–Mariano test at one step.** The mean squared errors are 0.7858 for A and 1.2742 for B. The squared-error differential averages $\bar d=-0.4883$, with variance $\gamma_0=0.3008$, so $DM=-0.4883/\sqrt{0.3008/12}=-3.0846$. The Harvey–Leybourne–Newbold factor $\sqrt{11/12}$ gives $-2.9532$. Its absolute value exceeds 2.2010, the 5% two-sided critical value of $t_{11}$, and the $p$-value from $t_{11}$ is 0.0131. The test rejects equal accuracy at 5% on these 12 months, but 12 months is a small sample, and the failure paragraph below shows the ranking reversing on a holdout.

**Step 2: a combination weight.** The mean products are $m_{AA}=0.7858$, $m_{BB}=1.2742$ and $m_{AB}=0.9583$, a correlation of 0.9577. The minimum-MSE weight on A is therefore $w^*=(1.2742-0.9583)/(0.7858+1.2742-2\times0.9583)=2.2035$, with $-1.2035$ on B. In sample the combination's MSE is 0.5782, below A's 0.7858, while equal weights give 0.9942.

**Step 3: a model confidence set.** In a separate illustration, three models have squared-error losses over eight months:
- model 1: 0.25, 1.44, 0.64, 0.09, 0.36, 2.25, 0.81, 0.16
- model 2: 0.40, 1.00, 0.81, 0.04, 0.49, 1.96, 0.64, 0.25
- model 3: 0.90, 2.10, 1.60, 0.50, 0.20, 3.10, 1.50, 0.70

Their mean losses are 0.7500, 0.6987 and 1.3250. Ten fixed resamples of the eight months stand in for the bootstrap: 01234567, 23456701, 45450167, 12561256, 34703470, 56127034, 67672345, 01014523, 56565656 and 34347070. In round 1 the studentized statistics are $-8.7009$, $-2.1453$ and 3.3433. No recentred resample reaches $T_{\max}=3.3433$, so the $p$-value is 0.0 and model 3 is eliminated. In round 2 the statistics for models 1 and 2 are $\pm0.5519$, and 4 of the 10 resamples reach the maximum, a $p$-value of 0.4. Elimination stops, and the set is {model 1, model 2}. Ten resamples give $p$-values only in steps of 0.1; a real application uses thousands.""",
        "workflow": r"""**Tools.** The DM statistic is a regression of $d_t$ on a constant with a HAC variance. The `arch` package implements the model confidence set (statsmodels 0.15, arch 9):

```python
import numpy as np
import statsmodels.api as sm
from scipy import stats
from arch.bootstrap import MCS

d = eA ** 2 - eB ** 2                                   # loss differential, squared error
n, h = len(d), 1
res = sm.OLS(d, np.ones(n)).fit(cov_type="HAC", cov_kwds={"maxlags": h - 1})
dm = res.tvalues[0]                                     # Diebold-Mariano statistic: -3.0846
hln = dm * np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
p = 2 * stats.t.sf(abs(hln), df=n - 1)                  # -2.9532 and 0.0131

mcs = MCS(losses, size=0.10, reps=5000, block_size=5, method="max", bootstrap="stationary", seed=7)
mcs.compute()                                           # losses: T x models array
print(mcs.included, mcs.pvalues)
```

statsmodels' HAC uses Bartlett weights, so `maxlags=h - 1` gives a Newey–West version that is always positive. For nested comparisons, compute the Clark–West $f_t$ from the two forecasts and test its mean with the same regression, one-sided.

**Diagnostics.**
- Plot the cumulative sum of $d_t$. A significant DM driven by one period, or a sum that reverses halfway, says more than the statistic does.
- State whether the models are nested, and use Clark–West when they are.
- For combinations, compare estimated weights with equal weights and with the best single forecast on a holdout that was never used to choose anything.
- Report the MCS with its bootstrap settings (block length, number of resamples) and the MCS $p$-value of every model.

**When the model fails.** Two failures, both from the same 12 errors.
- *The weight that overfits.* The estimated weight of 2.2035 rests on an error correlation of 0.9577. On a six-month holdout, with errors 1.4, $-0.3$, 0.9, $-1.6$, 0.5 and 0.8 for A and 0.6, $-0.5$, 0.4, $-0.9$, 0.9 and 0.3 for B, the combination's MSE is 2.6287. Equal weights give 0.6562, A alone 1.0517 and B alone 0.4133. The in-sample gain of 0.2076 over A has become the worst result of the four, because the weight amplifies the difference between two nearly identical forecasts. The holdout also reverses Step 1: B alone beats A, with an MSE of 0.4133 against 1.0517, a reminder of how fragile a 5% rejection on 12 months is.
- *The variance that goes negative.* Treat the same errors as two-step forecasts, so the differential is autocorrelated at lag 1. The lag-1 autocovariance is $-0.1975$, and the rectangular kernel gives $\mathrm{LRV}=0.3008+2\times(-0.1975)=-0.0942$, so no DM statistic exists. The Bartlett kernel gives $\gamma_0+\gamma_1=0.3008-0.1975=0.1033$ and $DM=-5.2635$, more "significant" than at one step. The Bartlett fix restores a positive number, not valid inference: with 12 observations the long-run variance is too poorly estimated to support any conclusion at two steps.

**What to report.** Report the loss function, the horizon and kernel, the HLN-corrected statistic with its degrees of freedom, whether the models are nested, the holdout performance of any estimated combination against equal weights, and the MCS settings.""",
        "formula": 'w^*=\\frac{m_{BB}-m_{AB}}{m_{AA}+m_{BB}-2m_{AB}},\\qquad DM=\\frac{\\bar d}{\\sqrt{\\widehat{\\mathrm{LRV}}/n}},\\qquad DM^{*}=DM\\sqrt{\\frac{n+1-2h+h(h-1)/n}{n}}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp

ea = [0.5, -1.2, 0.8, 0.3, -0.6, 1.5, -0.9, 0.4, 1.1, -0.7, 0.2, -1.3]
eb = [0.9, -1.0, 1.4, 0.1, -1.1, 1.6, -1.5, 0.2, 1.3, -1.2, 0.6, -1.4]
n = 12
maa = 0.0
mbb = 0.0
mab = 0.0
dbar = 0.0
for t in range(n):
    maa += ea[t] * ea[t] / n
    mbb += eb[t] * eb[t] / n
    mab += ea[t] * eb[t] / n
    dbar += (ea[t] * ea[t] - eb[t] * eb[t]) / n
g0 = 0.0
g1 = 0.0
for t in range(n):
    dt = ea[t] * ea[t] - eb[t] * eb[t]
    g0 += (dt - dbar) * (dt - dbar) / n
    if t >= 1:
        dp = ea[t - 1] * ea[t - 1] - eb[t - 1] * eb[t - 1]
        g1 += (dt - dbar) * (dp - dbar) / n
dm = dbar / sqrt(g0 / n)
hln = dm * sqrt((n + 1 - 2 * 1) / n)
print("MSE of A:", f"{maa:.4f}")
print("MSE of B:", f"{mbb:.4f}")
print("Mean loss differential:", f"{dbar:.4f}")
print("Variance of the differential:", f"{g0:.4f}")
print("DM statistic, h = 1:", f"{dm:.4f}")
print("HLN-corrected statistic:", f"{hln:.4f}")
print("Critical value, t with 11 df, 5% two-sided:", f"{2.2010:.4f}")

def tdens(u):
    return exp(-6.0 * log(1 + u * u / 11))     # Student t, 11 df, unnormalized

def simpson(a, b, m):
    hh = (b - a) / m
    s = tdens(a) + tdens(b)
    for i in range(1, m):
        if i % 2 == 1:
            s += 4 * tdens(a + i * hh)
        else:
            s += 2 * tdens(a + i * hh)
    return s * hh / 3

pval = 2 * simpson(abs(hln), 60.0, 2000) / simpson(-60.0, 60.0, 2000)
print("p-value from t with 11 df:", f"{pval:.4f}")

# Minimum-MSE combination weight on A.
w = (mbb - mab) / (maa + mbb - 2 * mab)
print("Mean product of errors:", f"{mab:.4f}")
print("Error correlation:", f"{mab / sqrt(maa * mbb):.4f}")
print("Combination weight on A:", f"{w:.4f}")
print("Combination weight on B:", f"{1 - w:.4f}")
msec = 0.0
msee = 0.0
for t in range(n):
    ec = w * ea[t] + (1 - w) * eb[t]
    msec += ec * ec / n
    msee += (0.5 * ea[t] + 0.5 * eb[t]) * (0.5 * ea[t] + 0.5 * eb[t]) / n
print("In-sample MSE, estimated weight:", f"{msec:.4f}")
print("In-sample MSE, equal weights:", f"{msee:.4f}")

# Model confidence set with ten fixed resamples (illustrative only).
loss = [[0.25, 1.44, 0.64, 0.09, 0.36, 2.25, 0.81, 0.16],
        [0.40, 1.00, 0.81, 0.04, 0.49, 1.96, 0.64, 0.25],
        [0.90, 2.10, 1.60, 0.50, 0.20, 3.10, 1.50, 0.70]]
rows = [[0, 1, 2, 3, 4, 5, 6, 7], [2, 3, 4, 5, 6, 7, 0, 1], [4, 5, 4, 5, 0, 1, 6, 7],
        [1, 2, 5, 6, 1, 2, 5, 6], [3, 4, 7, 0, 3, 4, 7, 0], [5, 6, 1, 2, 7, 0, 3, 4],
        [6, 7, 6, 7, 2, 3, 4, 5], [0, 1, 0, 1, 4, 5, 2, 3], [5, 6, 5, 6, 5, 6, 5, 6],
        [3, 4, 3, 4, 7, 0, 7, 0]]

def mean_over(i, row):
    s = 0.0
    for t in row:
        s += loss[i][t] / 8
    return s

def rel(i, models, row):
    # Model i's mean loss minus the average over the set, on the periods in row.
    avg = 0.0
    for j in models:
        avg += mean_over(j, row) / len(models)
    return mean_over(i, row) - avg

def mcs_round(models, tag):
    base = rows[0]
    tmax = -1000.0
    worst = -1
    ses = [0.0, 0.0, 0.0]
    for i in models:
        di = rel(i, models, base)
        v = 0.0
        for row in rows:
            v += (rel(i, models, row) - di) * (rel(i, models, row) - di) / 10
        se = sqrt(v)
        ses = [se, ses[0], ses[1]]
        ti = di / se
        print(f"{tag}, model {i + 1} mean loss:", f"{mean_over(i, base):.4f}")
        print(f"{tag}, model {i + 1} t statistic:", f"{ti:.4f}")
        if ti > tmax:
            tmax = ti
            worst = i
    count = 0
    for row in rows:
        tb = -1000.0
        for i in models:
            di = rel(i, models, base)
            v = 0.0
            for r2 in rows:
                v += (rel(i, models, r2) - di) * (rel(i, models, r2) - di) / 10
            tb = max(tb, (rel(i, models, row) - di) / sqrt(v))
        if tb >= tmax:
            count += 1
    print(f"{tag}, T max:", f"{tmax:.4f}")
    print(f"{tag}, p-value:", f"{count / 10:.1f}")
    return worst

out1 = mcs_round([0, 1, 2], "Round 1")
print("Round 1 eliminates model:", out1 + 1)
out2 = mcs_round([0, 1], "Round 2")

# When the model fails (1): the estimated weight on a six-month holdout.
ha = [1.4, -0.3, 0.9, -1.6, 0.5, 0.8]
hb = [0.6, -0.5, 0.4, -0.9, 0.9, 0.3]
hc = 0.0
he = 0.0
hma = 0.0
hmb = 0.0
for t in range(6):
    ec = w * ha[t] + (1 - w) * hb[t]
    hc += ec * ec / 6
    he += (0.5 * ha[t] + 0.5 * hb[t]) * (0.5 * ha[t] + 0.5 * hb[t]) / 6
    hma += ha[t] * ha[t] / 6
    hmb += hb[t] * hb[t] / 6
print("Holdout MSE, estimated weight:", f"{hc:.4f}")
print("Holdout MSE, equal weights:", f"{he:.4f}")
print("Holdout MSE, A alone:", f"{hma:.4f}")
print("Holdout MSE, B alone:", f"{hmb:.4f}")
print("In-sample gain over A:", f"{maa - msec:.4f}")

# When the model fails (2): two-step errors, lag-1 autocovariance of the differential.
print("Lag-1 autocovariance of the differential:", f"{g1:.4f}")
print("Long-run variance, rectangular kernel:", f"{g0 + 2 * g1:.4f}")
print("Long-run variance, Bartlett kernel:", f"{g0 + g1:.4f}")
print("DM statistic, h = 2, Bartlett:", f"{dbar / sqrt((g0 + g1) / n):.4f}")""",
        "expected": None,
        "task": "A third forecast, C, has errors 0.2, −0.8, 1.1, −0.4, −0.2, 0.9, −1.2, 0.7, 0.5, −0.3, 0.8 and −0.9 over the same 12 months as A. Compute both MSEs, the one-step DM statistic for A against C, its HLN correction and p-value, the error correlation, the minimum-MSE weight on A, and the in-sample MSE of that combination and of equal weights. Then score both combinations on the holdout, where C's errors are 0.3, −0.9, 0.2, −0.7, 1.0 and −0.2 and A's are as in the lesson. Why does the estimated weight behave so differently from the lesson's 2.2035?",
        "solution": "MSE is 0.7858 for A and 0.5517 for C. The differential d = eA² − eC² averages 0.2342 with variance 0.4378, so DM = 0.2342/sqrt(0.4378/12) = 1.2260, and the HLN statistic is 1.2260 × sqrt(11/12) = 1.1738, with p = 0.2653 from t with 11 df: equal accuracy is not rejected despite C's lower MSE. The mean products are 0.7858, 0.5517 and 0.5617 (correlation 0.8531), so the weight on A is (0.5517 − 0.5617)/(0.7858 + 0.5517 − 2 × 0.5617) = −0.0467, almost all weight on C. In sample the combination's MSE is 0.5512 and equal weights give 0.6152. On the holdout the estimated combination scores 0.4153, equal weights 0.5600, A alone 1.0517 and C alone 0.4117. The estimated weight works here because it sits near a boundary, close to choosing C alone, and the errors are less correlated (0.85 against 0.96), so the denominator, the mean squared difference of the errors, is larger and the weight is estimated more precisely. In the lesson the two forecasts were nearly identical, so a small difference in their errors was blown up into a weight above 2.",
        "questions": [
            ('One-step forecast errors of two models give a squared-error loss differential with mean −0.30 and variance 0.36 over 16 periods, with no autocorrelation. What is the Harvey–Leybourne–Newbold corrected Diebold–Mariano statistic?', '−1.94', '−2.00', '−0.50', 'DM = −0.30/sqrt(0.36/16) = −0.30/0.15 = −2.00, and with h = 1 the correction multiplies by sqrt((n − 1)/n) = sqrt(15/16), giving −1.94, compared with t with 15 degrees of freedom. The figure −2.00 is the uncorrected statistic. The figure −0.50 divides by the standard deviation of the differential (0.60) instead of the standard error of its mean.'),
            ('Model B is model A plus two extra predictors. Why is the plain Diebold–Mariano test on their out-of-sample MSEs not appropriate?', 'Under the null both models share one population forecast, so the loss differential degenerates', 'The test needs both models to contain the same number of estimated parameters to be valid', "The test assumes the two error series are independent, and nested models' errors are not", "If the extra coefficients are zero, A and B have the same population forecast, so the differential's variance collapses and DM's normal limit fails; estimating the useless coefficients also makes B's MSE larger under the null. Clark and West's adjusted statistic corrects for this. DM allows correlated errors, and parameter counts as such are not its requirement."),
            ('Two unbiased forecasts have error variances 1.0 and 2.0 and error covariance 0.5. What weight on the first forecast minimizes the combined mean squared error?', '0.75', '0.67', '0.50', 'The Bates–Granger weight is (2.0 − 0.5)/(1.0 + 2.0 − 2 × 0.5) = 1.5/2.0 = 0.75. The figure 0.67 uses inverse-variance weights, (1/1)/(1/1 + 1/2), which ignore the covariance and are optimal only for uncorrelated errors. The figure 0.50 is the equal weight, which is optimal only when the two error variances are equal.'),
            ('A model confidence set at the 90% level, computed for eight forecasting models, returns models 2 and 5. Which statement is correct?', 'The set contains the best model with probability about 90%, and 2 and 5 cannot be told apart', 'Model 2 is the best model with probability 90% because its mean loss is the lowest of the two', 'Each excluded model was significantly worse than model 2 in its own pairwise test', 'The MCS is built to contain the best model with probability at least 1 − α, here 90% asymptotically, and the surviving models are those the data cannot distinguish at that level. It says nothing about which survivor is best. Elimination tests each model against the average of the set, not pairwise against the survivors, so an excluded model need not be significantly worse than model 2 in a pairwise test.'),
        ],
        "references": [
            ('Bates and Granger 1969 · The combination of forecasts', 'https://doi.org/10.1057/jors.1969.103'),
            ('Diebold and Mariano 1995 · Comparing predictive accuracy', 'https://doi.org/10.1080/07350015.1995.10524599'),
            ('Harvey, Leybourne and Newbold 1997 · Testing the equality of prediction mean squared errors', 'https://doi.org/10.1016/S0169-2070(96)00719-4'),
            ('Hansen, Lunde and Nason 2011 · The model confidence set', 'https://doi.org/10.3982/ECTA5771'),
        ],
        "terms": [
            ('Loss differential', "The period-by-period difference between two forecasts' losses. The Diebold–Mariano test asks whether its mean is zero, using a long-run variance for its standard error."),
            ('Forecast combination puzzle', 'The repeated finding that equal-weight combinations often forecast better out of sample than combinations with estimated optimal weights, largely because the weights are estimated with error.'),
            ('Model confidence set', 'The set of models that survives sequential elimination by an equal-predictive-ability test; it contains the best model with a chosen probability.'),
        ],
    },
    {
        "id": '37.8',
        "part": 2,
        "title": 'Probabilistic forecasting: calibration, sharpness and proper scoring rules',
        "objective": 'Score density forecasts with the log score and the CRPS, explain why proper scores reward honest forecasts, check calibration with PIT values and coverage, and recognize when a single tail event decides a comparison.',
        "principle": r"""Lesson 3.39 scored a single quantile with the pinball loss. A density forecast states a whole distribution $F$ for the outcome $y$, and needs scores that judge all of it. Gneiting, Balabdaoui and Raftery (2007) put the goal as maximizing sharpness subject to calibration. Calibration means statistical consistency between forecasts and outcomes: events forecast at 80% happen about 80% of the time. Sharpness means concentration: narrow intervals, a property of the forecasts alone. A forecast can be calibrated and useless (the long-run climatology) or sharp and badly calibrated.

**Proper scoring rules.** A score $S(F,y)$, oriented here so that lower is better, is proper if, whenever outcomes follow $Q$, the expected score $E_Q[S(F,Y)]$ is minimized by reporting $F=Q$. It is strictly proper if $Q$ is the unique minimizer. Propriety means a forecaster cannot improve the expected score by reporting anything other than their actual belief (Gneiting and Raftery 2007). The squared error of the forecast mean is proper but not strictly proper for whole distributions, since any forecast with the right mean scores as well as the truth. An interval's hit rate alone is not proper at all, because a wider interval always scores better.

**The log score.** $LS(F,y)=-\log f(y)$, where $f$ is the predictive density. Its propriety is a one-line consequence of Gibbs' inequality:
$$E_Q[-\log f(Y)]=E_Q[-\log q(Y)]+\mathrm{KL}(q\,\Vert\,f)\ \ge\ E_Q[-\log q(Y)].$$
The log score is local, depending only on the density at the realized outcome, and it punishes tail misses without bound. Its level depends on the units of $y$, since rescaling $y$ by $c$ adds $\log c$ to every score, so only differences between forecasts carry meaning. For a normal forecast with mean $\mu$ and standard deviation $\sigma$, $LS=\tfrac12\log(2\pi)+\log\sigma+z^2/2$ with $z=(y-\mu)/\sigma$.

**The continuous ranked probability score.** Matheson and Winkler (1976) proposed
$$\mathrm{CRPS}(F,y)=\int_{-\infty}^{\infty}\big(F(x)-\mathbf 1\{y\le x\}\big)^2\,dx .$$
Taking expectations inside the integral gives $E_Q[\mathrm{CRPS}(F,Y)]=\int(F-Q)^2\,dx+\int Q(1-Q)\,dx$, minimized only at $F=Q$, so the CRPS is strictly proper among distributions with a finite mean. It has two further readings. First, $\mathrm{CRPS}(F,y)=E\lvert X-y\rvert-\tfrac12E\lvert X-X'\rvert$ for independent draws $X,X'$ from $F$, which gives a sample version for simulated forecasts. Second, it equals twice the pinball loss of Lesson 3.39 integrated over all quantile levels, $\int_0^1 2\rho_\tau\big(y-F^{-1}(\tau)\big)\,d\tau$. For the normal forecast, $E\lvert X-y\rvert=\sigma\big[z(2\Phi(z)-1)+2\varphi(z)\big]$ and $E\lvert X-X'\rvert=2\sigma/\sqrt\pi$, so
$$\mathrm{CRPS}=\sigma\Big[z\big(2\Phi(z)-1\big)+2\varphi(z)-\tfrac{1}{\sqrt\pi}\Big].$$
The CRPS is in the units of $y$ and grows only linearly in a tail miss, so it is far less dominated by one extreme outcome than the log score.

**Calibration checks.** The probability integral transform $u_t=F_t(y_t)$ is independent and uniform on $(0,1)$ when the one-step forecasts are the true conditional distributions (Diebold, Gunther and Tay 1998). A U-shaped PIT histogram means intervals that are too narrow, a hump means too wide, and a slope means bias. At horizons above one step the PIT values are autocorrelated, as Lesson 37.7's errors were. Coverage of a central interval is the special case of counting PIT values between 0.1 and 0.9; Lesson 2.40's Kupiec and Christoffersen tests apply to it unchanged.

**Evidence.** A synthetic experiment: five fictional outcomes scored against three chosen normal forecasts.""",
        "case": r"""The Cedar Nusantara desk issues density forecasts for a fictional daily index return, in percent. Three candidate forecasts are normal with mean zero and standard deviations 0.6, 1.0 and 2.5. Over five days the outcomes are 0.3, $-0.5$, 0.8, $-4.0$ and 0.1; the fourth day is a tail event.

**Step 1: the CRPS.** For the forecast with standard deviation 1.0 and the outcome 0.3, $z=0.3$, and the formula gives 0.2693. Averaged over the five days, the CRPS is 0.9634 for standard deviation 0.6, 0.9501 for 1.0 and 1.0399 for 2.5. The middle forecast wins narrowly. The $-4.0$ day contributes 3.6615 to the narrowest forecast, 3.4358 to the middle one and 2.7057 to the widest.

**Step 2: the log score.** The mean log scores are 5.1276, 2.6179 and 2.1071, so the widest forecast wins clearly. On the $-4.0$ day the narrow forecast scores 22.6303, because $z=-6.67$ and $z^2/2=22.2222$. Split the gap between the narrow and the wide forecast, 3.0205 in mean log score: the $-4.0$ day contributes 3.9030 and the other four days $-0.8825$, so on the other four days the narrow forecast is ahead.

**Step 3: calibration and sharpness.** The 80% central intervals, $\pm1.2816\sigma$, have widths 1.5379, 2.5632 and 6.4080, and they cover 3, 4 and 4 of the five outcomes. The PIT values are:
- standard deviation 0.6: 0.6915, 0.2023, 0.9088, 0.0000, 0.5662
- standard deviation 1.0: 0.6179, 0.3085, 0.7881, 0.0000, 0.5398
- standard deviation 2.5: 0.5478, 0.4207, 0.6255, 0.0548, 0.5160

The narrow forecast puts the tail outcome at a PIT of essentially zero, and its 80% interval misses two days out of five. The wide forecast's PIT values cluster between 0.4207 and 0.6255 on the quiet days, the hump that signals intervals too wide for ordinary days.""",
        "workflow": r"""**Tools.** Both scores are a few lines of scipy, and the sample version of the CRPS handles simulated forecasts (scipy 1.18):

```python
import numpy as np
from scipy import stats

def crps_normal(y, mu, sigma):
    z = (y - mu) / sigma
    return sigma * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))

def crps_ensemble(y, draws):                   # E|X - y| - E|X - X'| / 2 from a sample
    x = np.sort(draws)
    m = x.size
    return np.mean(np.abs(x - y)) - np.sum((2 * np.arange(1, m + 1) - m - 1) * x) / m ** 2

log_score = -stats.norm.logpdf(y, mu, sigma)  # y, mu, sigma: arrays over forecast dates
pit = stats.norm.cdf(y, mu, sigma)
```

For forecasts from `arch` or statsmodels, take the predictive mean and variance, or simulated paths, from the forecast object and score them the same way. Compare two forecasters' scores with the Diebold–Mariano test of Lesson 37.7, using the score difference as the loss differential.

**Diagnostics.**
- Plot the PIT histogram with at least ten bins and the autocorrelation of the PIT values and of their squares. A formal uniformity test means little when the PIT values are dependent.
- Report the coverage of several central intervals (50%, 80%, 95%) with Kupiec and Christoffersen tests.
- Report the mean score with and without the most extreme observations. If dropping one day reverses a ranking, say so.
- Pick the scoring rule before seeing results, and match it to the decision. The log score suits risk systems that must not be surprised by the tails; the CRPS suits decisions whose cost grows with distance.

**When the model fails.** The two proper scores disagree here: the CRPS prefers the forecast with standard deviation 1.0 (0.9501) and the log score the one with 2.5 (2.1071). Both rules are strictly proper, so the disagreement is not a flaw in either. With finite data they weigh tails differently, and one point drives the log score. The narrow forecast's gap of 3.0205 to the wide one comes entirely from the $-4.0$ day (3.9030); the other four days favour the narrow forecast by 0.8825. Drop that day and both rules rank the narrow forecast first: mean CRPS 0.2889, 0.3287 and 0.6235, and mean log score 0.7519, 1.0427 and 1.8550. Five points also cannot establish calibration. The Kolmogorov–Smirnov distances of the PIT values from uniformity are 0.2000, 0.2119 and 0.3745, all far below 0.5633, the 5% critical value for five observations, so not even the forecast that missed two of five 80% intervals is rejected. Which forecast is "best" here is decided by the scoring rule and by one day, not by evidence.

**What to report.** Report the scoring rule chosen in advance with its orientation, mean scores with standard errors from the Diebold–Mariano long-run variance, scores excluding the most extreme days, the PIT histogram and its autocorrelations, and interval coverage at several levels.""",
        "formula": '\\mathrm{CRPS}(F,y)=\\int_{-\\infty}^{\\infty}\\big(F(x)-\\mathbf 1\\{y\\le x\\}\\big)^2dx=\\sigma\\Big[z\\big(2\\Phi(z)-1\\big)+2\\varphi(z)-\\tfrac{1}{\\sqrt\\pi}\\Big],\\qquad LS=-\\log f(y),\\qquad u=F(y)',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log, pi

def phi(x):
    # Standard normal CDF, Abramowitz-Stegun 26.2.17 (error below 7.5e-8).
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(z):
    return exp(-0.5 * z * z) / sqrt(2 * pi)

y = [0.3, -0.5, 0.8, -4.0, 0.1]          # daily returns, percent
sds = [0.6, 1.0, 2.5]                    # zero-mean normal forecasts
z80 = 1.2816                             # 0.9 quantile of the standard normal

def crps(yv, s):
    z = yv / s
    return s * (z * (2 * phi(z) - 1) + 2 * dens(z) - 1 / sqrt(pi))

def logscore(yv, s):
    z = yv / s
    return 0.5 * log(2 * pi) + log(s) + 0.5 * z * z

print("CRPS, sd 1.0, outcome 0.3:", f"{crps(0.3, 1.0):.4f}")
for s in sds:
    c = 0.0
    ls = 0.0
    cov = 0
    c4 = 0.0
    l4 = 0.0
    for t in range(5):
        c += crps(y[t], s) / 5
        ls += logscore(y[t], s) / 5
        if abs(y[t]) <= z80 * s:
            cov += 1
        if t != 3:
            c4 += crps(y[t], s) / 4
            l4 += logscore(y[t], s) / 4
    print(f"Mean CRPS, sd {s}:", f"{c:.4f}")
    print(f"Mean log score, sd {s}:", f"{ls:.4f}")
    print(f"CRPS on the tail day, sd {s}:", f"{crps(-4.0, s):.4f}")
    print(f"Log score on the tail day, sd {s}:", f"{logscore(-4.0, s):.4f}")
    print(f"80% interval width, sd {s}:", f"{2 * z80 * s:.4f}")
    print(f"80% coverage, sd {s}:", cov)
    print(f"Mean CRPS without the tail day, sd {s}:", f"{c4:.4f}")
    print(f"Mean log score without the tail day, sd {s}:", f"{l4:.4f}")
    # PIT values and the Kolmogorov-Smirnov distance from uniformity (ranks by counting).
    ks = 0.0
    for t in range(5):
        u = phi(y[t] / s)
        print(f"PIT, sd {s}, day {t + 1}:", f"{u:.4f}")
        rank = 0
        for k in range(5):
            if phi(y[k] / s) <= u:
                rank += 1
        ks = max(ks, max(rank / 5 - u, u - (rank - 1) / 5))
    print(f"KS distance, sd {s}:", f"{ks:.4f}")
print("KS 5% critical value, five observations:", f"{0.5633:.4f}")
gap_tail = (logscore(-4.0, 0.6) - logscore(-4.0, 2.5)) / 5
gap_other = 0.0
for t in range(5):
    if t != 3:
        gap_other += (logscore(y[t], 0.6) - logscore(y[t], 2.5)) / 5
print("Log-score gap, sd 0.6 minus sd 2.5:", f"{gap_tail + gap_other:.4f}")
print("Tail day's part of the gap:", f"{gap_tail:.4f}")
print("Other days' part of the gap:", f"{gap_other:.4f}")
print("z on the tail day, sd 0.6:", f"{-4.0 / 0.6:.2f}")
print("Half of z squared on the tail day, sd 0.6:", f"{0.5 * (4.0 / 0.6) * (4.0 / 0.6):.4f}")""",
        "expected": None,
        "task": 'Five new outcomes are 0.6, −1.1, 0.2, 2.9 and −0.4, and the three zero-mean normal forecasts now have standard deviations 0.7, 1.2 and 2.0. Compute the mean CRPS, the mean log score, the 80% coverage and the PIT values for each forecast. Do the two scores agree this time? Explain which single outcome you would examine first, and why five outcomes still cannot settle calibration.',
        "solution": "Mean CRPS: 0.8081 (sd 0.7), 0.7821 (sd 1.2) and 0.8238 (sd 2.0). Mean log score: 2.6398, 1.8082 and 1.8666. 80% coverage: 3, 4 and 4 of 5. PIT values: sd 0.7: 0.8043, 0.0580, 0.6125, 1.0000, 0.2839; sd 1.2: 0.6915, 0.1797, 0.5662, 0.9922, 0.3694; sd 2.0: 0.6179, 0.2912, 0.5398, 0.9265, 0.4207. This time both scores pick the forecast with standard deviation 1.2, although the log score separates it from sd 2.0 by only 0.0584. The outcome to examine first is 2.9: it puts the narrow forecast's PIT at 1.0000 (z = 4.14), and of the 0.8316 gap in mean log score between the sd 0.7 and sd 1.2 forecasts it contributes 1.0245, while the other four days favour the narrow forecast by 0.1929. It is the day on which a different realization would most likely change the ranking. Five PIT values cannot settle calibration because any uniformity or coverage test has almost no power at this size: three hits out of five at 80% has a binomial probability of 0.26 of happening or worse even for a perfectly calibrated forecast.",
        "questions": [
            ('A forecast is standard normal and the outcome is exactly 0. What is the CRPS?', '0.234', '0.399', '0.000', 'With z = 0 the formula gives σ[0 + 2φ(0) − 1/√π] = 2 × 0.3989 − 0.5642 = 0.234. The figure 0.399 is the density φ(0), which belongs to the log score, not the CRPS. The figure 0.000 would be the score of a point forecast at 0; a density forecast pays for its spread even when the outcome sits at its centre.'),
            ('Why should density forecasts be evaluated with a proper scoring rule?', 'The expected score is best when the forecaster reports the distribution they actually believe', 'The score rewards the sharpest forecast whatever its calibration, which encourages precision', 'The score rewards forecasts whose intervals reach nominal coverage, whatever their width', 'Propriety means that if outcomes follow Q, reporting Q minimizes the expected score, so there is no gain from hedging or exaggerating. A proper score does not reward sharpness regardless of calibration: a sharp but miscalibrated forecast loses in expectation. Nor does it reward coverage whatever the width: a calibrated but needlessly wide forecast scores worse in expectation than a calibrated sharp one.'),
            ('A density forecast is standard normal and the outcome is 2.0. What is the log score, with lower values better?', '2.919', '0.919', '4.919', 'The log score is ½ log(2π) + log σ + z²/2 = 0.919 + 0 + 2.0 = 2.919. The figure 0.919 drops the z²/2 term and so scores every outcome the same. The figure 4.919 uses z² instead of z²/2.'),
            ("Over 200 days a density forecaster's PIT values pile up near 0 and near 1, giving a U-shaped histogram. What does this indicate?", 'The predictive distributions are too narrow, so outcomes land in their tails too often', 'The predictive distributions are too wide, so outcomes land near their centres too often', 'The forecasts are biased upward, so outcomes fall below the forecast median too often', 'A U-shaped PIT histogram means outcomes fall in the forecast tails more often than the forecast probabilities say, the mark of intervals that are too narrow. Too wide forecasts produce a hump in the middle, and an upward bias produces PIT values skewed toward 0, a slope rather than a U.'),
        ],
        "references": [
            ('Gneiting and Raftery 2007 · Strictly proper scoring rules, prediction, and estimation', 'https://doi.org/10.1198/016214506000001437'),
            ('Gneiting, Balabdaoui and Raftery 2007 · Probabilistic forecasts, calibration and sharpness', 'https://doi.org/10.1111/j.1467-9868.2007.00587.x'),
            ('Diebold, Gunther and Tay 1998 · Evaluating density forecasts with applications to financial risk management', 'https://doi.org/10.2307/2527342'),
            ('Matheson and Winkler 1976 · Scoring rules for continuous probability distributions', 'https://doi.org/10.1287/mnsc.22.10.1087'),
        ],
        "terms": [
            ('Proper scoring rule', 'A score for probabilistic forecasts whose expected value is optimized by reporting the true distribution of the outcome, so honest forecasting is the best strategy.'),
            ('CRPS', "The continuous ranked probability score: the integrated squared difference between the forecast distribution function and the step function at the outcome, in the outcome's units."),
            ('Probability integral transform', 'The forecast distribution function evaluated at the outcome. For correct one-step forecasts these values are independent and uniform on (0, 1).'),
        ],
    },
    {
        "id": '37.9',
        "part": 3,
        "title": 'Capstone: a forecasting competition with honest out-of-sample evaluation',
        "objective": 'Design, run and report a forecasting competition whose protocol, benchmark, scores, tests and combination rule are fixed before a locked holdout is scored once, and explain what the holdout can and cannot show.',
        "principle": r"""Lessons 37.1 to 37.8 built the parts: state-space filters, factor and mixed-frequency nowcasts, volatility models, tests of predictive accuracy and proper scores for densities. A competition puts them in one experiment. Its value depends less on the models than on the protocol. Every choice that can be tuned on the evaluation data, from the model set to the combination weights and the scoring rule, will be tuned on it unless the protocol forbids it.

**The protocol comes first.** Before any model is fitted, write down the target and its vintage, the horizon, the information set at each forecast date, the estimation scheme (expanding or rolling), the benchmark, the model classes, the loss and scoring rules, the combination rule, the test and the holdout period. This is a pre-registration in the sense of Lesson 3.28, and it turns a search into an experiment.

**Three periods, three jobs.** A burn-in gives the first estimates. A validation period, scored by rolling-origin one-step forecasts that use only data up to each origin, is where tuning is allowed. Forecast standard deviations for the density scores, combination weights and any hyperparameter are set there. A locked holdout, at the end, is scored once with everything frozen. Models may still be re-estimated as holdout data arrive, as a live forecaster would; what is frozen is the procedure.

**Benchmarks and nesting.** A naive benchmark, here the random walk, is mandatory, because many sophisticated models fail to beat it. Test design must respect nesting. The random walk is an AR(1) with zero intercept and unit slope, so comparing it with an estimated AR(1) calls for the Clark–West adjustment of Lesson 37.7, not a plain Diebold–Mariano test. The AR(1) and the local level are not nested in each other, so a Diebold–Mariano test with the Harvey–Leybourne–Newbold correction suits that pair.

**Scores and calibration.** Score point forecasts by MSE and densities by the CRPS or the log score (Lesson 37.8), chosen in advance, and check coverage or PIT values. Report scores with their uncertainty: a holdout of four points ranks models by luck.

**Combinations.** Large competitions have repeatedly found combinations of methods among the most accurate; the M4 competition is a prominent example (Makridakis, Spiliotis and Assimakopoulos 2020), and the M5 uncertainty competition scored quantile forecasts (Makridakis et al. 2022). Lesson 37.7 explained why estimated weights often lose to equal ones. A competition should therefore pre-register equal weights as the default and treat estimated weights as one more model.

**Real-time data.** Macroeconomic series are revised, so a backtest on today's data uses numbers nobody had on the forecast date. Croushore and Stark (2001) built a real-time data set of vintages for this reason, now maintained by the Federal Reserve Bank of Philadelphia ([Real-Time Data Set for Macroeconomists](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/real-time-data-set-for-macroeconomists)). The protocol must also say which vintage of the outcome is scored: the first release or a later one.

**Evidence.** A synthetic experiment: one short fictional series run through a pre-specified competition; the reuse of Lesson 37.7's errors is synthetic too.""",
        "case": r"""The Cedar Nusantara desk runs a small competition on a fictional quarterly activity series of 14 points: 0.5, 0.9, 0.7, 1.1, 1.4, 1.0, 0.8, 1.2, 1.5, 1.3, 0.9, 0.6, 0.8 and 1.1. The protocol, written before fitting, fixes:
- one-step forecasts with expanding-window estimation;
- points 1 to 4 as burn-in, 5 to 10 for validation and 11 to 14 as the locked holdout;
- a random walk benchmark, an AR(1) by OLS and a local level with signal-to-noise ratio $q/r=0.5$ and a diffuse start (Lesson 37.1 showed that a short sample cannot estimate $q$);
- MSE and the CRPS of normal forecasts whose standard deviation is each model's validation RMSE;
- an equal-weight and an estimated-weight combination of the AR(1) and the local level;
- a Diebold–Mariano test with the HLN correction for the AR(1) against the local level.

**Step 1: validation.** The validation MSEs are 0.0967 for the random walk, 0.1562 for the AR(1) and 0.0990 for the local level. The AR(1) suffers from its first fits on three or four points: at origin 4 its slope is $-0.5$. The validation RMSEs, 0.3109, 0.3952 and 0.3146, become the forecast standard deviations. The AR(1) and local-level errors have correlation 0.9668, and the minimum-MSE weight on the AR(1) is $-1.4384$, with 2.4384 on the local level. In validation that combination scores 0.0685, the best of all, against 0.1239 for equal weights. The HLN statistic for the AR(1) against the local level is 1.3354, below the $t_5$ critical value 2.5706.

**Step 2: the locked holdout, scored once.** At origin 10 the AR(1) has intercept 0.7546 and slope 0.3416 and forecasts 1.1987 for point 11. Over the four holdout points:
- MSE: 0.0950 for the random walk, 0.0798 for the AR(1) and 0.1197 for the local level;
- CRPS: 0.1840, 0.1672 and 0.2055;
- 80% interval coverage: 3, 4 and 3 of 4;
- combinations: 0.2032 with the estimated weight and 0.0979 with equal weights.

The HLN statistic for the AR(1) against the local level is $-2.4554$, below the $t_3$ critical value 3.1824 in absolute value.

**Step 3: what the competition shows.** The validation ranking (random walk, then local level, then the AR(1)) is reversed for the AR(1) in the holdout, where it has the best MSE and CRPS. Its difference from the local level is not significant in either period, and its comparison with the random walk, a nested pair, would need the Clark–West test. The estimated combination, the validation winner, is the holdout loser. Equal weights (0.0979) do far better and beat the local level, but they do not beat the naive random walk (0.0950), let alone the AR(1) (0.0798). The honest summary is that four points cannot separate these forecasters, that equal weights were the safer pre-registered choice of combination, and that on this holdout no combination beat the benchmark.""",
        "workflow": r"""**Build it on your computer.** statsmodels reproduces the worksheet's forecasts to within 1e-7; the local level differs slightly because statsmodels' default start is approximate diffuse (statsmodels 0.15, pandas 3):

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.ar_model import AutoReg

rows = []
for n_obs in range(4, len(y)):                        # forecast y[n_obs] from y[:n_obs]
    hist = y[:n_obs]
    ar = AutoReg(hist, lags=1, trend="c").fit()
    ll = sm.tsa.UnobservedComponents(hist, level="llevel").filter([1.0, 0.5])   # q/r fixed at 0.5
    rows.append({"origin": n_obs, "target": y[n_obs], "rw": hist[-1],
                 "ar": ar.forecast(1)[0], "ll": ll.forecast(1)[0]})
log = pd.DataFrame(rows)                              # every forecast with its origin
```

Write the log to disk with the code version, the data vintage and a timestamp, and compute every score from the log, never from a fresh run. Add volatility or density models from `arch` (`arch_model(...).forecast`) in the same loop, run the model confidence set with `arch.bootstrap.MCS` on the loss columns, and use the Clark–West statistic for nested pairs. For real-time data, download the vintages of your target from the Philadelphia Fed real-time data set and rebuild each origin's history from the vintage dated at that origin.

**Diagnostics.**
- Plot cumulative loss differences over the validation and holdout periods. A ranking that flips with one point is not a ranking.
- Report how many models, settings and combinations were tried in total, including the discarded ones.
- Compare each model with the benchmark and with equal weights, never only with each other.

**When the model fails.** The in-sample winner loses, twice. In this competition, the weight estimated on six validation errors (correlation 0.9668) made the combination the best validation forecaster at 0.0685. On the holdout it scored 0.2032, more than double the 0.0979 of equal weights. Lesson 37.7's errors tell the same story at a larger scale. Its weight of 2.2035, estimated on 12 errors with correlation 0.9577, cut the in-sample MSE to 0.5782. On a six-point holdout it scored 2.6287, against 0.6562 for equal weights. Both failures come from the same cause: when two forecasts' errors are nearly collinear, the estimated weight magnifies noise in their small difference. The second failure is the holdout itself. An HLN statistic of $-2.4554$ on four points does not reach the critical value 3.1824, so the holdout cannot confirm the AR(1)'s win. A team that reran the holdout after changing the protocol would be selecting on noise.

**What to report.** Report the protocol as written before fitting, the log of every forecast and every attempted model, validation and holdout scores with test statistics, coverage or PIT checks, the benchmark and equal-weight comparisons, and a failure analysis by period.""",
        "formula": 'e_{t+1|t}=y_{t+1}-\\hat y_{t+1|t},\\qquad \\mathrm{MSE}=\\frac1H\\sum e_{t+1|t}^2,\\qquad \\mathrm{CRPS}_t=\\sigma\\Big[z_t\\big(2\\Phi(z_t)-1\\big)+2\\varphi(z_t)-\\tfrac{1}{\\sqrt\\pi}\\Big],\\quad z_t=\\frac{e_{t+1|t}}{\\sigma}',
        "language": 'python',
        "code": r"""from math import sqrt, exp, pi

y = [0.5, 0.9, 0.7, 1.1, 1.4, 1.0, 0.8, 1.2, 1.5, 1.3, 0.9, 0.6, 0.8, 1.1]
ratio = 0.5                  # local level signal-to-noise q/r, fixed in the protocol

def ar_fit(upto):
    # OLS of point s on point s-1 for points 2..upto (1-based). Returns [c, phi].
    m = upto - 1
    mx = 0.0
    mz = 0.0
    for s in range(1, upto):
        mx += y[s - 1] / m
        mz += y[s] / m
    sxz = 0.0
    sxx = 0.0
    for s in range(1, upto):
        sxz += (y[s - 1] - mx) * (y[s] - mz)
        sxx += (y[s - 1] - mx) * (y[s - 1] - mx)
    phi = sxz / sxx
    return [mz - phi * mx, phi]

def ll_forecast(upto):
    # Local level with a diffuse start: level = point 1, variance r = 1; filtered through point upto.
    a = y[0]
    p = 1.0
    for t in range(1, upto):
        p = p + ratio
        k = p / (p + 1)
        a = a + k * (y[t] - a)
        p = p * (1 - k)
    return a

def phi_cdf(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def crps(e, s):
    z = e / s
    return s * (z * (2 * phi_cdf(z) - 1) + 2 * exp(-0.5 * z * z) / sqrt(2 * pi) - 1 / sqrt(pi))

def errors(t0):
    # One-step errors for point t0 + 1 from data through t0: [random walk, AR(1), local level].
    b = ar_fit(t0)
    return [y[t0] - y[t0 - 1], y[t0] - b[0] - b[1] * y[t0 - 1], y[t0] - ll_forecast(t0)]

# Validation: origins 4..9, targets 5..10.
vrw = 0.0
var_ = 0.0
vll = 0.0
val_al = 0.0
vd = 0.0
vd2 = 0.0
print("AR(1) slope at origin 4:", f"{ar_fit(4)[1]:.4f}")
for t0 in range(4, 10):
    e = errors(t0)
    vrw += e[0] * e[0] / 6
    var_ += e[1] * e[1] / 6
    vll += e[2] * e[2] / 6
    val_al += e[1] * e[2] / 6
    vd += (e[1] * e[1] - e[2] * e[2]) / 6
    vd2 += (e[1] * e[1] - e[2] * e[2]) * (e[1] * e[1] - e[2] * e[2]) / 6
print("Validation MSE, random walk:", f"{vrw:.4f}")
print("Validation MSE, AR(1):", f"{var_:.4f}")
print("Validation MSE, local level:", f"{vll:.4f}")
srw = sqrt(vrw)
sar = sqrt(var_)
sll = sqrt(vll)
print("Forecast sd, random walk:", f"{srw:.4f}")
print("Forecast sd, AR(1):", f"{sar:.4f}")
print("Forecast sd, local level:", f"{sll:.4f}")
w = (vll - val_al) / (var_ + vll - 2 * val_al)
print("Validation error correlation, AR(1) and local level:", f"{val_al / sqrt(var_ * vll):.4f}")
print("Estimated weight on AR(1):", f"{w:.4f}")
print("Estimated weight on local level:", f"{1 - w:.4f}")
vc = w * w * var_ + (1 - w) * (1 - w) * vll + 2 * w * (1 - w) * val_al
ve = 0.25 * var_ + 0.25 * vll + 0.5 * val_al
print("Validation MSE, estimated combination:", f"{vc:.4f}")
print("Validation MSE, equal weights:", f"{ve:.4f}")
print("Validation HLN statistic, AR(1) vs local level:", f"{vd / sqrt((vd2 - vd * vd) / 6) * sqrt(5 / 6):.4f}")
print("Critical value, t with 5 df:", f"{2.5706:.4f}")

# Locked holdout: origins 10..13, targets 11..14. Everything above is frozen.
b10 = ar_fit(10)
print("AR(1) intercept at origin 10:", f"{b10[0]:.4f}")
print("AR(1) slope at origin 10:", f"{b10[1]:.4f}")
print("AR(1) forecast of point 11:", f"{b10[0] + b10[1] * y[9]:.4f}")
hrw = 0.0
har = 0.0
hll = 0.0
crw = 0.0
car = 0.0
cll = 0.0
kra = 0
kar = 0
kll = 0
hc = 0.0
he = 0.0
hd = 0.0
hd2 = 0.0
for t0 in range(10, 14):
    e = errors(t0)
    hrw += e[0] * e[0] / 4
    har += e[1] * e[1] / 4
    hll += e[2] * e[2] / 4
    crw += crps(e[0], srw) / 4
    car += crps(e[1], sar) / 4
    cll += crps(e[2], sll) / 4
    if abs(e[0]) <= 1.2816 * srw:
        kra += 1
    if abs(e[1]) <= 1.2816 * sar:
        kar += 1
    if abs(e[2]) <= 1.2816 * sll:
        kll += 1
    ec = w * e[1] + (1 - w) * e[2]
    hc += ec * ec / 4
    he += (0.5 * e[1] + 0.5 * e[2]) * (0.5 * e[1] + 0.5 * e[2]) / 4
    hd += (e[1] * e[1] - e[2] * e[2]) / 4
    hd2 += (e[1] * e[1] - e[2] * e[2]) * (e[1] * e[1] - e[2] * e[2]) / 4
print("Holdout MSE, random walk:", f"{hrw:.4f}")
print("Holdout MSE, AR(1):", f"{har:.4f}")
print("Holdout MSE, local level:", f"{hll:.4f}")
print("Holdout CRPS, random walk:", f"{crw:.4f}")
print("Holdout CRPS, AR(1):", f"{car:.4f}")
print("Holdout CRPS, local level:", f"{cll:.4f}")
print("Holdout 80% coverage, random walk:", kra)
print("Holdout 80% coverage, AR(1):", kar)
print("Holdout 80% coverage, local level:", kll)
print("Holdout MSE, estimated combination:", f"{hc:.4f}")
print("Holdout MSE, equal weights:", f"{he:.4f}")
print("Holdout HLN statistic, AR(1) vs local level:", f"{hd / sqrt((hd2 - hd * hd) / 4) * sqrt(3 / 4):.4f}")
print("Critical value, t with 3 df:", f"{3.1824:.4f}")

# When the model fails: Lesson 37.7's weight on its own holdout.
ea = [0.5, -1.2, 0.8, 0.3, -0.6, 1.5, -0.9, 0.4, 1.1, -0.7, 0.2, -1.3]
eb = [0.9, -1.0, 1.4, 0.1, -1.1, 1.6, -1.5, 0.2, 1.3, -1.2, 0.6, -1.4]
maa = 0.0
mbb = 0.0
mab = 0.0
for t in range(12):
    maa += ea[t] * ea[t] / 12
    mbb += eb[t] * eb[t] / 12
    mab += ea[t] * eb[t] / 12
w7 = (mbb - mab) / (maa + mbb - 2 * mab)
print("Lesson 37.7 weight:", f"{w7:.4f}")
print("Lesson 37.7 error correlation:", f"{mab / sqrt(maa * mbb):.4f}")
print("Lesson 37.7 in-sample MSE:", f"{w7 * w7 * maa + (1 - w7) * (1 - w7) * mbb + 2 * w7 * (1 - w7) * mab:.4f}")
ha = [1.4, -0.3, 0.9, -1.6, 0.5, 0.8]
hb = [0.6, -0.5, 0.4, -0.9, 0.9, 0.3]
h7 = 0.0
h7e = 0.0
for t in range(6):
    h7 += (w7 * ha[t] + (1 - w7) * hb[t]) * (w7 * ha[t] + (1 - w7) * hb[t]) / 6
    h7e += (0.5 * ha[t] + 0.5 * hb[t]) * (0.5 * ha[t] + 0.5 * hb[t]) / 6
print("Lesson 37.7 holdout MSE, estimated weight:", f"{h7:.4f}")
print("Lesson 37.7 holdout MSE, equal weights:", f"{h7e:.4f}")""",
        "expected": None,
        "task": r"""Run a forecasting competition on your own computer with statsmodels and arch, using either vintages of a real macroeconomic series from the Philadelphia Fed real-time data set (cite the series, vintages and download date) or synthetic data with a published seed. Start with the worksheet: change the local level's signal-to-noise ratio from 0.5 to 2.0 and report the validation MSEs and forecast standard deviations, the estimated combination weight, and the holdout MSEs, CRPS values, combination MSEs and HLN statistic. Say whether the more adaptive local level changes any conclusion. Then build the full competition and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook, log or test output.

1. **Protocol first.** Target, vintage, horizon, estimation scheme, models, scores, combination rule, test and holdout are written down and dated before any model is fitted.
2. **Real-time information.** Each origin uses the vintage available on its date, or the report states plainly that revised data are used and what that may hide.
3. **Benchmarks and breadth.** A naive benchmark and at least three model classes (for example ARIMA, a state-space model and a factor or MIDAS model) are run through the same loop.
4. **Point and density scores.** MSE and a proper density score (CRPS or log score) are reported, with coverage at several levels or a PIT histogram.
5. **Valid tests.** Diebold–Mariano statistics use a HAC variance and the HLN correction, nested pairs use Clark–West, and an MCS is reported when more than two models compete.
6. **Combination.** Equal weights are the pre-registered default, and any estimated weights are scored on the holdout beside them.
7. **One look.** Every attempted model and setting is in the log, and the holdout is scored once, by a script that reads the frozen log.
8. **Failure analysis and reproducibility.** Losses are broken down by period with an explanation of the worst ones, and seeds, package versions and data vintages make the results reproducible from a clean environment.""",
        "solution": "With signal-to-noise ratio 2.0 only the local level changes. Its validation MSE becomes 0.0981 (random walk 0.0967, AR(1) 0.1562) and its forecast standard deviation 0.3131. The AR(1)–local-level error correlation falls to 0.9396 and the estimated weight on the AR(1) to −0.8401; in validation the combination scores 0.0828 against 0.1217 for equal weights. On the holdout the local level's MSE is 0.1164 and its CRPS 0.2045 (random walk 0.0950 and 0.1840, AR(1) 0.0798 and 0.1672), its 80% coverage drops to 2 of 4, the estimated combination scores 0.1792 and equal weights 0.0929, and the HLN statistic for the AR(1) against the local level is −1.2355. Some numbers improve and one worsens, but the conclusions that matter stay. The local level's holdout MSE falls from 0.1197 to 0.1164 and its CRPS from 0.2055 to 0.2045, and equal weights improve from 0.0979 to 0.0929, now ahead of the random walk's 0.0950; the local level's coverage, however, drops from 3 to 2 of 4. The single-model ranking is unchanged (AR(1), random walk, local level), no difference is significant, and the estimated weight still loses to equal weights. Because the ratio was changed after seeing the holdout, these gains are exactly the kind of result the protocol forbids a team to claim: a new ratio would have to be chosen on validation data and tested on a fresh holdout. A full-marks submission contains the dated protocol, a data folder with vintages and their sources, a forecast log written by the loop, a scoring script that reads only the log, tables of point and density scores with coverage, DM/HLN, Clark–West and MCS results, the equal-weight comparison, a by-period loss plot with notes on the worst periods, and an environment file. Worked check of criterion 5: for the AR(1) against the local level on the lesson's holdout, the squared-error differentials average −0.0399 with variance 0.000790, so DM = −0.0399/sqrt(0.000790/4) = −2.8352 and HLN = −2.8352 × sqrt(3/4) = −2.4554, below 3.1824 in absolute value. Worked check of criterion 6: the estimated weight of −1.4384 gives a holdout MSE of 0.2032 against 0.0979 for equal weights, so the pre-registered default wins.",
        "questions": [
            ('A competition compares a random walk with an AR(1) whose intercept and slope are estimated. Which test of equal predictive accuracy is appropriate?', 'Clark–West, because the random walk is the AR(1) with its coefficients fixed', 'Diebold–Mariano with the HLN correction, because both are one-step forecasts', 'A model confidence set, because there are two models and no clear favourite', "The random walk is the AR(1) with intercept 0 and slope 1, so the models are nested: under the null their population forecasts coincide and the plain DM statistic is not approximately normal. The Clark–West adjustment handles this. HLN corrects DM's small-sample size but not nesting, and an MCS with two models reduces to a pairwise test with the same problem."),
            ('On a four-point holdout, the HLN-corrected Diebold–Mariano statistic for model A against model B is −2.46. The 5% two-sided critical value of t with 3 degrees of freedom is 3.18. What may the team conclude?', 'Equal accuracy is not rejected; four points cannot separate the two models', 'Model A is significantly more accurate, since −2.46 is beyond the normal 1.96', 'Model B is significantly more accurate, since the statistic is below −1.96', '|−2.46| < 3.18, so equal predictive accuracy is not rejected at 5%. The normal critical value 1.96 does not apply to four observations: the HLN correction calls for t with 3 degrees of freedom. The negative sign says A had the smaller average loss on these four points, which is a description, not a significant difference, and the option that credits model B also misreads that sign.'),
            ("Which practice keeps a competition's holdout honest?", 'Fix the models, scores and weights before the holdout, then score it once', 'Use the holdout to pick between the two best validation models, then report its score', 'Score the holdout once for each model, as soon as that model is finalized', 'A holdout measures out-of-sample performance only if nothing was chosen or tuned on it: models, scoring rules and combination weights must be frozen beforehand and the holdout scored once. Picking between two models on the holdout turns it into another validation set, and the reported score is then the better of two noisy draws, biased upward. Scoring each model as it is finalized lets the results for early models shape the later ones, which is tuning on the holdout by another route.'),
            ("A combination puts weight 2.2 on forecast A and −1.2 on forecast B. In one period A's error is 0.5 and B's is 0.1. What is the combination's error?", '0.98', '0.30', '0.50', "The combined error is 2.2 × 0.5 − 1.2 × 0.1 = 1.10 − 0.12 = 0.98, almost twice A's own error. The figure 0.30 is the equal-weight error, (0.5 + 0.1)/2. The figure 0.50 is A's error alone. Extreme weights amplify any disagreement between the two forecasts."),
        ],
        "references": [
            ('Makridakis, Spiliotis and Assimakopoulos 2020 · The M4 Competition: 100,000 time series and 61 forecasting methods', 'https://doi.org/10.1016/j.ijforecast.2019.04.014'),
            ('Makridakis et al. 2022 · The M5 uncertainty competition: results, findings and conclusions', 'https://doi.org/10.1016/j.ijforecast.2021.10.009'),
            ('Croushore and Stark 2001 · A real-time data set for macroeconomists', 'https://doi.org/10.1016/S0304-4076(01)00072-0'),
        ],
        "terms": [
            ('Locked holdout', 'The final stretch of data that is scored once, after the models, scores and combination rule have been frozen. Anything tuned on it stops being an out-of-sample result.'),
            ('Rolling-origin evaluation', 'Producing each forecast from data available up to its origin, re-estimating as the origin moves forward, so that every error is a genuine out-of-sample error.'),
            ('Real-time vintage', 'The version of a data series as it was published on a given date, before later revisions; forecasts should be built and often scored on vintages.'),
        ],
    },
]

APPLICATIONS = [
    ('37.1', 'forecasting', 'The statsmodels forecasting examples update a state-space forecast as each new observation arrives and evaluate it out of sample. An observation that never arrives is handled by the same filter: the update is skipped and the variance keeps growing until data return.', "A fictional distributor's weekly demand, in thousands of cartons, follows a local level with q = 4 and r = 16. After week 10 the filtered level is 120 with variance 8. Week 11's count is lost and week 12 reads 131. Compute the filtered level and variance after week 12 and the variance of the one-step forecast of week 13's count.", "The week-11 predicted variance is 8 + 4 = 12; with no count there is no update, so week 12 starts from 16. Then F = 16 + 16 = 32, the gain is 0.5, the innovation is 131 − 120 = 11, the filtered level is 125.5 and its variance is 8. Week 13's count has forecast variance 8 + 4 + 16 = 28. The limitation: the filter assumes the count was lost for reasons unrelated to demand; a week missing because of a stock-out is informative, and skipping it biases the level, while q and r taken as known may be poorly identified from a short history."),
    ('37.2', 'bi_rate', "Bank Indonesia's April 2024 increase of 25 basis points to 6.25% was linked to rupiah stability and inflation risks. A structural VAR must decide how much of such a move is a systematic response to the economy and how much is a policy shock, and that split comes from the identification assumption, not from the data.", "A fictional two-variable VAR for the policy rate and inflation, in percentage points, has reduced-form covariance with variances 0.04 and 0.09 and covariance 0.006. Under the rate-first ordering, compute the impact on inflation of a policy shock scaled to raise the rate by 25 basis points. Then give the set for inflation's impact to a one-standard-deviation shock that must raise the rate and lower inflation.", "Rate first: p11 = 0.2, p21 = 0.006/0.2 = 0.03 and p22 = sqrt(0.09 − 0.0009) = 0.2985. Scaling the policy column by 0.25/0.2 = 1.25 gives an inflation impact of +0.0375 percentage points, a price puzzle created by the ordering. Under the sign restriction, inflation's impact to a one-standard-deviation shock lies in the open interval from −0.2985 to 0. The limitation: the bank cited the rupiah, which this two-variable system omits, so its 'policy shock' still contains the systematic response to the exchange rate whichever identification is used."),
    ('37.3', 'alfred', "ALFRED keeps each historical vintage of an economic series, so a nowcast can be rebuilt with the numbers published on each date. A factor model backtested on today's revised data uses news that nobody received on the day, and its loadings are estimated on the same leaked data.", "In the lesson's fictional model, after the activity release the nowcast is −0.5574 with variance 0.2927. The cement series was first published at −0.9 and later revised to −0.4. With loading 0.8 and idiosyncratic variance 0.6, compute the cement surprise, impact and resulting nowcast under the first-release vintage and under the revised vintage, and the gap between them.", "The model forecasts cement at 0.8 × (−0.5574) = −0.4459 and the gain is 0.2974 in both cases. With the first release the surprise is −0.4541, the impact −0.1351 and the nowcast −0.6924; with the revised figure the surprise is +0.0459, the impact +0.0137 and the nowcast −0.5437, a gap of 0.1487. The limitation: a vintage records what was published on a date, but not when during the day the desk could act on it, so a real-time backtest also needs the release times and the desk's own processing lag."),
    ('37.4', 'flash_crash', 'The joint CFTC and SEC report on 6 May 2010 describes prices moving rapidly as liquidity and execution capacity disappeared. A volatility filter sees only returns, so it must read such a move as a jump in the latent variance, and different filters read it very differently.', "A fictional index futures contract has standardized 5-minute returns whose log variance follows the lesson's SV model (phi = 0.95, sigma_eta = 0.3). From the stationary prior, a return of −8 arrives. Compute the QML z, gain, filtered log variance and implied volatility multiple, and say whether the lesson's grid comparison suggests this is an underestimate.", "z = log 64 + 1.2704 = 5.4293, the gain is 0.9231/(0.9231 + 4.9348) = 0.1576, the filtered log variance is 0.8555 and the volatility multiple is e^(0.8555/2) = 1.53. The lesson's grid benchmark showed QML understating a −6 shock by about 1 unit of log variance, so 1.53 is very likely too low. The limitation: a Gaussian SV model reads the move purely as volatility, while the documented disruption involved vanishing liquidity, which no return-only filter observes; a jump component or fat-tailed errors would split the move differently."),
    ('37.5', 'vol_feb2018', 'The BIS describes how inverse and leveraged volatility products, rebalancing daily near the close, bought heavily into a rising market on 5 February 2018. A HAR forecast carries only part of a one-day spike forward, because the spike enters the weekly and monthly averages with weights of 1/5 and 1/22, and that partial reaction is the kind of lag such products and their users can be caught by.', "A fictional index has had a calm month: RV averaged 0.6 over the previous four days and 0.5 over the previous 21. Then today's RV jumps to 6.0. Using the lesson's HAR (c = 0.05 and slopes 0.40, 0.35 and 0.20, with the weekly and monthly averages including today), compute today's weekly and monthly averages, tomorrow's forecast and the share of the spike it carries, and say what the model assumes about the spike.", "The averages include the spike: weekly (6.0 + 4 × 0.6)/5 = 1.68 and monthly (6.0 + 21 × 0.5)/22 = 0.75. The forecast is 0.05 + 0.40 × 6.0 + 0.35 × 1.68 + 0.20 × 0.75 = 3.188, or 53% of the spike day's 6.0. If the following days are calm, the forecast falls quickly, because the spike's weight drops from 0.4791 at lag 1 to 0.0791 at lags 2 to 5 and 0.0091 at lags 6 to 22. The limitation: the HAR is linear in past RV and fitted mostly to calm periods. It treats the spike as one more draw of diffusive variance, while a day driven by rebalancing flows may include jumps that RV counts but the HAR's dynamics do not describe."),
    ('37.6', 'bps_growth', "BPS published Indonesia's 2024 growth figures on 5 February 2025, weeks after the period they measure, and in one release reported annual, year-on-year and quarter-on-quarter growth. A MIDAS nowcast must target one of those measures and must use only the monthly data available before the release date.", "A fictional desk nowcasts quarter-on-quarter growth with intercept 0.4 and slope 0.5 (illustrative). With three months known, newest first 0.8, 0.2 and −0.1, it uses beta weights for K = 3, theta1 = 1 and theta2 = 2 (0.500, 0.333, 0.167). On the actual nowcast date only the two older months had been released, and for that position the desk's scheme is K = 2 with theta = (1, 2), weights 2/3 and 1/3. Compute the honest two-month nowcast, the nowcast that uses the unreleased month, and the gap between them.", 'The honest window (0.2, −0.1) gives a weighted indicator of 2/3 × 0.2 + 1/3 × (−0.1) = 0.100 and a nowcast of 0.4 + 0.5 × 0.100 = 0.450 percent. Using the unreleased month, the three-month window gives 0.500 × 0.8 + 0.333 × 0.2 + 0.167 × (−0.1) = 0.45 and a nowcast of 0.625 percent. The leak adds 0.175 points from a value nobody had on the day. The limitation: a real two-month scheme needs its own intercept and slope, estimated on two-month windows, so reusing 0.4 and 0.5 is for illustration only; and the model targets quarter-on-quarter growth, so its error cannot be compared with year-on-year figures from the same release.'),
    ('37.7', 'model_release', 'A saved model must reproduce its training-time behavior, and a forecast combination is part of the model: its weights, the error history they came from and the code that applies them must be released together. A combination rebuilt with weights from a different error sample is a different forecaster.', 'A fictional desk released a combination with weight 2.2 on forecast A and −1.2 on forecast B, estimated from errors whose correlation was 0.96. In the first live month A errs by 0.8 and B by 0.2. Compute the combined error and compare it with each forecast and with equal weights. What should the release record so that a reviewer can tell whether the weight is still justified?', 'The combined error is 2.2 × 0.8 − 1.2 × 0.2 = 1.52, against 0.8 for A, 0.2 for B and 0.5 for equal weights, so the extreme weight turns a modest disagreement into the largest error of all. The release should record the weight, the estimation window, the error correlation, the holdout comparison with equal weights and the software versions, so that a reviewer can recompute the weight and see how fragile it is. The limitation: one live month proves nothing about a weight; it only shows why the release must document the evidence behind it.'),
    ('37.8', 'ldi', 'The Bank of England describes forced gilt selling by liability-driven investment funds in 2022, when leveraged positions met collateral calls. A risk forecast that is sharp in calm markets can look good on average scores and still put almost no probability on the move that triggers those calls.', "A fictional pension fund forecasts the daily change in a long gilt yield, in percentage points, as normal with mean zero and standard deviation 0.1 or 0.3. A change of 0.5 then occurs. Compute each forecast's log score, PIT value and CRPS for that day, and say which forecast the fund's collateral planning should have trusted.", 'With standard deviation 0.1, z = 5, so the log score is 0.919 + log 0.1 + 12.5 = 11.116, the PIT is 0.9999997 and the CRPS is 0.4436. With standard deviation 0.3, z = 1.67, the log score is 1.104, the PIT is 0.9522 and the CRPS is 0.3426. The wider forecast wins on both scores, and the log scores differ by 10.01, the right warning for a collateral plan. The limitation: one day decides nothing, and a normal forecast scaled up for safety would be scored badly on ordinary days; the real lesson is to choose the score before the stress and to check tail calibration over many days.'),
    ('37.9', 'alfred', 'ALFRED preserves the vintages of economic series, so a competition can rebuild what was known at each forecast date. Without vintages, the competition scores forecasts against revised history and gives models credit for information that arrived later.', 'A fictional growth series was first published at 1.2 for the latest quarter and later revised to 0.8. An AR(1) with intercept 0.5 and slope 0.4 forecasts the next quarter, whose first release is 0.9. Compute the forecast from each vintage and its error against the first release, and say which error belongs in a real-time competition.', 'From the first release the forecast is 0.5 + 0.4 × 1.2 = 0.98, an error of 0.9 − 0.98 = −0.08. From the revised value it is 0.5 + 0.4 × 0.8 = 0.82, an error of +0.08. Only the first-release forecast was available on the day, so only −0.08 belongs in a real-time competition; the revised-data error describes a forecast nobody could make. The limitation: the protocol must also fix which vintage of the outcome is scored, and different choices (first release or later) can change the ranking of models.'),
]
