"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 42.1-42.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_stat_arb_ii.py."""

LESSONS = [
    {
        "id": '42.1',
        "part": 1,
        "title": 'Multivariate cointegration: the Johansen test and basket weights',
        "objective": 'Estimate the cointegrating rank of a three-asset system from its Johansen eigenvalues, turn the leading eigenvector into basket weights and loadings, and test whether old weights still hold.',
        "principle": r"""Lesson 3.2 tested one residual for a unit root (Engle–Granger), and Lesson 3.17 wrote the two-variable error-correction model and its half-life. With three banks, B1, B2 and B3, both tools run out. Engle–Granger needs a dependent variable, its verdict can change with that choice, and one residual regression can find at most one stationary combination even when there are two. Johansen's method (Johansen 1988; 1991) estimates the whole system by maximum likelihood and counts the relations.

**The model.** Stack the three price levels, in index points, into $y_t$ and write the vector error-correction model (VECM)
$$\Delta y_t=\Pi y_{t-1}+\sum_{i=1}^{k}\Gamma_i\Delta y_{t-i}+\mu+\varepsilon_t,\qquad \varepsilon_t\sim N(0,\Omega)\ \text{i.i.d.}$$
Assume each level is integrated of order one (Lesson 3.13) and that the lag length $k$ leaves serially uncorrelated Gaussian errors. Every term except $\Pi y_{t-1}$ is then stationary, so $\Pi y_{t-1}$ must be stationary too. If $\Pi$ has rank $r$ strictly between zero and $p$, it factors as $\Pi=\alpha\beta^{\top}$ with $\alpha$ and $\beta$ both $p\times r$. The columns of $\beta$ are the cointegrating relations, the stationary baskets; $\alpha$ holds the adjustment loadings, how far each price moves per unit of a basket's deviation. Rank zero is a VAR in differences, with no reverting basket; full rank means the levels themselves are stationary.

**Concentrating the likelihood.** Regress $\Delta y_t$ and $y_{t-1}$ on the lagged differences and the deterministic terms, call the residuals $R_{0t}$ and $R_{1t}$, and form $S_{ij}=T^{-1}\sum_t R_{it}R_{jt}^{\top}$. For a fixed $\beta$, regressing $R_{0t}$ on $\beta^{\top}R_{1t}$ gives $\hat\alpha(\beta)=S_{01}\beta(\beta^{\top}S_{11}\beta)^{-1}$ and the residual covariance $\hat\Omega(\beta)=S_{00}-S_{01}\beta(\beta^{\top}S_{11}\beta)^{-1}\beta^{\top}S_{10}$. Expanding the determinant of the partitioned matrix with blocks $S_{00}$, $S_{01}\beta$, $\beta^{\top}S_{10}$ and $\beta^{\top}S_{11}\beta$ through each of its two Schur complements gives
$$|\hat\Omega(\beta)|=|S_{00}|\,\frac{|\beta^{\top}(S_{11}-S_{10}S_{00}^{-1}S_{01})\beta|}{|\beta^{\top}S_{11}\beta|}.$$
Maximising the likelihood means minimising this ratio over $\beta$, which is a generalised eigenvalue problem:
$$|\lambda S_{11}-S_{10}S_{00}^{-1}S_{01}|=0,\qquad 1>\hat\lambda_1>\hat\lambda_2>\hat\lambda_3\ge0.$$
The $\hat\lambda_i$ are squared canonical correlations between the changes and the lagged levels, the eigenvectors are the candidate baskets, and the maximised likelihood satisfies $L_{\max}^{-2/T}\propto|S_{00}|\prod_{i\le r}(1-\hat\lambda_i)$.

**The tests.** The likelihood ratio of rank $r$ against full rank is the trace statistic $-T\sum_{i>r}\ln(1-\hat\lambda_i)$; the maximum-eigenvalue statistic $-T\ln(1-\hat\lambda_{r+1})$ tests $r$ against $r+1$. Test $r=0$ first and stop at the first rank you cannot reject. Under the null these statistics converge to functionals of Brownian motion, a multivariate version of the Dickey–Fuller distribution, not to $\chi^2$. The one exception is the last statistic, with $p-r=1$, when the levels trend: it is asymptotically $\chi^2_1$. The quantiles depend on $p-r$ and on how the constant and trend enter the model, and are tabulated by simulation (MacKinnon, Haug and Michelis 1999). Match the case to the data before you look at the statistic:
- **Levels that trend.** Use an unrestricted constant, `det_order=0` in statsmodels, whose 95% trace values for three series are 29.80, 15.49 and 3.84 for $r=0,1,2$. The last is the $\chi^2_1$ point.
- **Levels without a trend, basket with a nonzero mean.** Restrict the constant to the cointegrating relation. MacKinnon, Haug and Michelis give 95% values of 35.19, 20.26 and 9.16, and `coint_johansen` does not offer this case. The unrestricted-constant values over-reject here: for driftless random walks the true 95% points are near 32, 18 and 8.
- **No trend and a zero-mean basket.** Use no deterministic terms, `det_order=-1`, with 24.28, 12.32 and 4.13.

**From eigenvector to basket.** $\beta$ is identified only up to an invertible $r\times r$ transformation. With $r=1$, divide by the B1 coefficient: the basket is one unit of B1 against $\beta_2$ units of B2 and $\beta_3$ units of B3. With $r\ge2$, any combination of the vectors is also stationary, so a tradable basket needs economic restrictions, and Johansen's likelihood ratio tests of linear restrictions on $\beta$ are asymptotically $\chi^2$. For a fully specified vector $\beta_0$ in a rank-one system, set $\tilde\lambda=\beta_0^{\top}S_{10}S_{00}^{-1}S_{01}\beta_0/\beta_0^{\top}S_{11}\beta_0$; then $\mathrm{LR}=T\ln[(1-\tilde\lambda)/(1-\hat\lambda_1)]$ is asymptotically $\chi^2$ with $p-1$ degrees of freedom. Eigenvector baskets usually put weight on every name. d'Aspremont (2011) searches instead for sparse baskets that keep strong mean reversion, giving up some fit for fewer legs to trade.

**Evidence.** Synthetic experiment: the moment matrices below are fictional inputs, written down rather than estimated from prices. The critical values come from the asymptotic theory of the test, a theoretical model.""",
        "case": r"""The Cedar relative-value desk tracks three fictional bank indexes, B1, B2 and B3, in index points. All three trend upward over the sample, so the desk uses the unrestricted-constant case. After concentrating out the short-run terms and the constant over $T=250$ days, its moment matrices are
$$S_{00}=\begin{pmatrix}1&0.3&0.2\\0.3&1&0.25\\0.2&0.25&1\end{pmatrix},\quad S_{11}=\begin{pmatrix}4&2&1.5\\2&3&1.2\\1.5&1.2&2.5\end{pmatrix},\quad S_{01}=\begin{pmatrix}-0.50&0.20&0.10\\0.15&-0.20&0.05\\0.10&0.05&-0.10\end{pmatrix},$$
where a row of $S_{01}$ is a bank's daily change and a column is a lagged level.

**Step 1: the matrix of the eigenproblem.** Multiplying the generalised problem through by $S_{11}^{-1}$ turns it into an ordinary one for $M=S_{11}^{-1}S_{10}S_{00}^{-1}S_{01}$. The worksheet writes the two 3×3 inverses out by cofactors. It finds $\operatorname{tr}M=0.3229$ and $\det M=0.3251\times10^{-6}$.

**Step 2: the largest root by power iteration.** Start from $v=(1,0,0)$, multiply by $M$ and rescale so the first entry is 1. The error shrinks by the ratio of the second root to the first, about 0.095, at every step, so 60 steps are more than enough. The result is $\hat\lambda_1=0.294843$ with eigenvector $(1,-0.8715,-0.2828)$.

**Step 3: the other two roots.** Power iteration finds only the dominant root, and the trace test needs all three. The trace and determinant of $M$ supply the rest: $\hat\lambda_2+\hat\lambda_3=0.3229-0.2948=0.0281$ and $\hat\lambda_2\hat\lambda_3=\det M/\hat\lambda_1$. The quadratic formula gives $\hat\lambda_2=0.028043$, and $\hat\lambda_3=\det M/(\hat\lambda_1\hat\lambda_2)=0.000039$.

**Step 4: the rank.** For $r=0$ the trace statistic is $-250[\ln(1-0.294843)+\ln(1-0.028043)+\ln(1-0.000039)]=94.45$, far above 29.80, so you reject no cointegration. For $r\le1$ it is 7.12, below 15.49, so you cannot reject one relation. For $r\le2$ it is 0.01 against 3.84. The rank is 1. The maximum-eigenvalue statistics agree: 87.33 against 21.13, then 7.11 against 14.26.

**Step 5: weights and loadings.** The basket is
$$z_t=B1_t-0.8715\,B2_t-0.2828\,B3_t,$$
held as a long unit of B1 against short positions of 0.8715 units of B2 and 0.2828 units of B3. The loadings $\hat\alpha=S_{01}\hat\beta/(\hat\beta^{\top}S_{11}\hat\beta)$ are −0.2568 for B1, 0.1134 for B2 and 0.0310 for B3. When the basket sits one point above its mean, B1 is expected to fall 0.2568 points the next day and B2 to rise 0.1134, while B3 barely moves. Most of the correction runs through B1 and B2. The basket's own expected change is $\hat\beta^{\top}\hat\alpha=-0.3644$ points per point of deviation per day, the multivariate counterpart of the adjustment speed in Lesson 3.17.""",
        "workflow": r"""**Tools.** statsmodels implements the test and the VECM. The recipe below runs on statsmodels 0.15; `levels` is a $T\times3$ array of index points, oldest row first:

```python
import numpy as np
from statsmodels.tsa.vector_ar.vecm import VECM, coint_johansen, select_coint_rank, select_order

k = select_order(levels, maxlags=8, deterministic="co").bic        # lags in differences
jo = coint_johansen(levels, det_order=0, k_ar_diff=k)              # unrestricted constant
print(jo.lr1, jo.cvt[:, 1])                  # trace statistics, 5% critical values
print(jo.lr2, jo.cvm[:, 1])                  # maximum-eigenvalue statistics, 5% values
print((jo.evec[:, 0] / jo.evec[0, 0]).real)  # first basket, B1 normalized to 1
rank = select_coint_rank(levels, det_order=0, k_ar_diff=k, method="trace", signif=0.05).rank
fit = VECM(levels, k_ar_diff=k, coint_rank=rank, deterministic="co").fit()
print(fit.beta, fit.alpha)                   # beta: first rank rows set to the identity
print(fit.test_whiteness(nlags=10).pvalue)   # residual autocorrelation check

# Why the case matters: det_order=0 applied to driftless, non-trending levels.
rng = np.random.default_rng(1)
r0 = [coint_johansen(np.cumsum(rng.normal(size=(401, 3)), axis=0), 0, 0).lr1[0] for _ in range(3000)]
print(np.percentile(r0, 95), np.mean(np.array(r0) > 29.80))
```

`det_order=-1` drops the constant and `det_order=1` adds a trend; the critical values in `cvt` change with it. The last two lines simulate the $r=0$ statistic on driftless levels: its 95th percentile is about 31.9, and a nominal 5% test at 29.80 rejects 7.7% of the time. For levels without a trend, fit VECM with `deterministic="ci"`, which puts the constant inside the relation, compute the trace statistic yourself with a constant appended to the lagged levels, and compare it with the restricted-constant values. State which case you used and why.

**Diagnostics.**
- Confirm that each level is integrated of order one and each difference is stationary (Lesson 3.13). A stationary series on its own forms a "relation" with a unit vector.
- Check residual autocorrelation, then rerun the rank test at $k-1$ and $k+1$ lags. A rank that flips with one lag is not established.
- Report both deterministic cases that the data make plausible. The rank can differ between them.
- The critical values are asymptotic. With a few hundred observations and several lags, the true size of a nominal 5% test can differ from 5%; a bootstrap from the fitted VECM shows by how much.
- Read the signs of $\hat\alpha$. A basket that only "corrects" through a price moving away from equilibrium is not error correction.

**When the model fails.** A rank test can pass while the basket changes under you. In a second 250-day window, $S_{01}$ moves to rows $(-0.45, 0.10, 0.20)$, $(0.10, -0.20, 0.05)$ and $(0.15, 0.05, -0.12)$. The rank is still 1: trace 76.55 against 29.80, then 10.08 against 15.49. But the weights become $(1,-0.6321,-0.5891)$: the B3 hedge has roughly doubled. Now test the old weights in the new window. The restricted root is $\tilde\lambda=0.217172$ against $\hat\lambda_1=0.233458$, so $\mathrm{LR}=250\ln(0.782828/0.766542)=5.26$, below the $\chi^2_2$ 5% value of 5.99. At 5% you cannot reject that the window-1 weights still hold. Both readings are uncomfortable. The rank test says nothing about which weights are right, and the window-2 data cannot reject a B3 weight of 0.28 although their own estimate is 0.59. If the window-2 relation is the true one, the window-1 basket is under-hedged by 0.3063 units of B3 per unit of B1. Take a lasting 10-point rise in B3 with B2 unchanged. For the window-2 basket to return to its mean, B1 must end 5.89 points higher, so the old basket ends 5.89 − 2.83 = 3.06 points from its old level, and nothing pulls that back; on the day itself, before B1 adjusts, it moves −2.83. The old basket is also over-hedged in B2 by 0.2393 units. After a lasting joint 10-point rise in B2 and B3, B1 must end 12.21 points higher, and the old basket's lasting error is only about 0.67 points, although its first-day move is −11.54. The error depends on which legs move. Size positions for the weight uncertainty, measured with rolling windows or a bootstrap, not for the point estimate.

**Where it runs.** The Quanta `/research` backtester trades one asset, long or cash, so it cannot hold a three-leg basket. Run the analysis in this worksheet or on your own computer.

**What to report.** Give the deterministic case, the lag order, $T$, all eigenvalues, both statistics with their critical values and source, the normalized $\hat\beta$ with its rolling or bootstrap range, $\hat\alpha$, and a likelihood ratio test of the weights you trade against the latest window.""",
        "formula": '\\Delta y_t=\\alpha\\beta^{\\top}y_{t-1}+\\sum_{i=1}^{k}\\Gamma_i\\Delta y_{t-i}+\\mu+\\varepsilon_t,\\qquad \\big|\\lambda S_{11}-S_{10}S_{00}^{-1}S_{01}\\big|=0,\\qquad \\mathrm{LR}_{\\text{trace}}(r)=-T\\sum_{i=r+1}^{p}\\ln(1-\\hat\\lambda_i)',
        "language": 'python',
        "code": r"""from math import sqrt, log

# Cedar relative-value desk: banks B1, B2, B3, T = 250 daily observations.
# Literal moment matrices of the concentrated residuals, stored as row-major 3x3 lists.
# S00: changes; S11: lagged levels; S01: row = change of a bank, column = lagged level.
T = 250
S00 = [1.0, 0.3, 0.2, 0.3, 1.0, 0.25, 0.2, 0.25, 1.0]
S11 = [4.0, 2.0, 1.5, 2.0, 3.0, 1.2, 1.5, 1.2, 2.5]
S01 = [-0.50, 0.20, 0.10, 0.15, -0.20, 0.05, 0.10, 0.05, -0.10]

def mm(a, b):
    return [a[0] * b[0] + a[1] * b[3] + a[2] * b[6], a[0] * b[1] + a[1] * b[4] + a[2] * b[7],
            a[0] * b[2] + a[1] * b[5] + a[2] * b[8], a[3] * b[0] + a[4] * b[3] + a[5] * b[6],
            a[3] * b[1] + a[4] * b[4] + a[5] * b[7], a[3] * b[2] + a[4] * b[5] + a[5] * b[8],
            a[6] * b[0] + a[7] * b[3] + a[8] * b[6], a[6] * b[1] + a[7] * b[4] + a[8] * b[7],
            a[6] * b[2] + a[7] * b[5] + a[8] * b[8]]

def tp(a):
    return [a[0], a[3], a[6], a[1], a[4], a[7], a[2], a[5], a[8]]

def det3(a):
    return a[0] * (a[4] * a[8] - a[5] * a[7]) - a[1] * (a[3] * a[8] - a[5] * a[6]) + a[2] * (a[3] * a[7] - a[4] * a[6])

# Inverse by cofactors (adjugate over determinant).
def inv3(a):
    d = det3(a)
    return [(a[4] * a[8] - a[5] * a[7]) / d, (a[2] * a[7] - a[1] * a[8]) / d, (a[1] * a[5] - a[2] * a[4]) / d,
            (a[5] * a[6] - a[3] * a[8]) / d, (a[0] * a[8] - a[2] * a[6]) / d, (a[2] * a[3] - a[0] * a[5]) / d,
            (a[3] * a[7] - a[4] * a[6]) / d, (a[1] * a[6] - a[0] * a[7]) / d, (a[0] * a[4] - a[1] * a[3]) / d]

def mv(a, v):
    return [a[0] * v[0] + a[1] * v[1] + a[2] * v[2], a[3] * v[0] + a[4] * v[1] + a[5] * v[2],
            a[6] * v[0] + a[7] * v[1] + a[8] * v[2]]

def quad(u, a, v):
    w = mv(a, v)
    return u[0] * w[0] + u[1] * w[1] + u[2] * w[2]

# Power iteration for the largest root of M = S11^-1 S10 S00^-1 S01; the other two
# roots from the trace and determinant of M (power iteration alone cannot give them).
def johansen(s01):
    num = mm(tp(s01), mm(inv3(S00), s01))
    m = mm(inv3(S11), num)
    v = [1.0, 0.0, 0.0]
    for i in range(60):
        w = mv(m, v)
        v = [1.0, w[1] / w[0], w[2] / w[0]]
    lam1 = mv(m, v)[0]
    trm = m[0] + m[4] + m[8]
    dtm = det3(m)
    s = trm - lam1
    p = dtm / lam1
    lam2 = (s + sqrt(s * s - 4 * p)) / 2
    lam3 = p / lam2
    return [lam1, lam2, lam3, v[1], v[2], trm, dtm, num]

def trace_stats(lam1, lam2, lam3):
    return [-T * (log(1 - lam1) + log(1 - lam2) + log(1 - lam3)),
            -T * (log(1 - lam2) + log(1 - lam3)), -T * log(1 - lam3)]

# Steps 1-3: the eigenvalues.
r = johansen(S01)
print("Trace of M:", f"{r[5]:.4f}")
print("Determinant of M x 1e6:", f"{r[6] * 1000000:.4f}")
print("Eigenvalue 1 (power iteration):", f"{r[0]:.6f}")
print("Sum of roots 2 and 3 (trace minus root 1):", f"{r[5] - r[0]:.4f}")
print("Eigenvalue 2:", f"{r[1]:.6f}")
print("Eigenvalue 3:", f"{r[2]:.6f}")
print("Convergence ratio, root 2 over root 1:", f"{r[1] / r[0]:.3f}")

# Step 4: trace and maximum-eigenvalue statistics; 5% values for an unrestricted constant.
ts = trace_stats(r[0], r[1], r[2])
cv = [29.80, 15.49, 3.84]
print("Trace statistic r=0:", f"{ts[0]:.2f}")
print("Trace statistic r<=1:", f"{ts[1]:.2f}")
print("Trace statistic r<=2:", f"{ts[2]:.2f}")
print("5% trace critical value r=0:", f"{cv[0]:.2f}")
print("5% trace critical value r<=1:", f"{cv[1]:.2f}")
print("5% trace critical value r<=2:", f"{cv[2]:.2f}")
print("Same, no deterministic terms, r=0:", 24.28)
print("Same, no deterministic terms, r<=1:", 12.32)
print("Same, no deterministic terms, r<=2:", 4.13)
print("Max-eigenvalue statistic r=0:", f"{-T * log(1 - r[0]):.2f}")
print("Max-eigenvalue statistic r=1:", f"{-T * log(1 - r[1]):.2f}")
print("5% max-eigenvalue critical value r=0:", 21.13)
print("5% max-eigenvalue critical value r=1:", 14.26)
rank = 3
if ts[2] < cv[2]:
    rank = 2
if ts[1] < cv[1]:
    rank = 1
if ts[0] < cv[0]:
    rank = 0
print("Cointegrating rank at 5%:", rank)

# Step 5: basket weights (B1 normalized to 1) and adjustment loadings.
beta = [1.0, r[3], r[4]]
print("Basket weight B2:", f"{beta[1]:.4f}")
print("Basket weight B3:", f"{beta[2]:.4f}")
bsb = quad(beta, S11, beta)
a = mv(S01, beta)
print("Loading on B1:", f"{a[0] / bsb:.4f}")
print("Loading on B2:", f"{a[1] / bsb:.4f}")
print("Loading on B3:", f"{a[2] / bsb:.4f}")
print("Basket adjustment per day:", f"{(a[0] + beta[1] * a[1] + beta[2] * a[2]) / bsb:.4f}")

# When the model fails: a second window with a new S01.
S01b = [-0.45, 0.10, 0.20, 0.10, -0.20, 0.05, 0.15, 0.05, -0.12]
q = johansen(S01b)
ts2 = trace_stats(q[0], q[1], q[2])
print("Window 2 eigenvalue 1:", f"{q[0]:.6f}")
print("Window 2 trace r=0:", f"{ts2[0]:.2f}")
print("Window 2 trace r<=1:", f"{ts2[1]:.2f}")
print("Window 2 basket weight B2:", f"{q[3]:.4f}")
print("Window 2 basket weight B3:", f"{q[4]:.4f}")
lam_r = quad(beta, q[7], beta) / bsb
lr = T * log((1 - lam_r) / (1 - q[0]))
print("Window 1 weights, restricted eigenvalue in window 2:", f"{lam_r:.6f}")
print("One minus the restricted root:", f"{1 - lam_r:.6f}")
print("One minus the window 2 root:", f"{1 - q[0]:.6f}")
print("LR statistic for the window 1 weights:", f"{lr:.2f}")
print("Chi-square 5% critical value, 2 degrees of freedom:", 5.99)
print("B3 units left unhedged per unit of B1:", f"{beta[2] - q[4]:.4f}")
print("Basket move after a 10-point B3 rally:", f"{10 * (beta[2] - q[4]):.2f}")
print("B1 move that restores the window-2 basket after a lasting 10-point B3 rise:", f"{-10 * q[4]:.2f}")
print("First-day move of the window-1 basket, B3 case:", f"{10 * beta[2]:.2f}")
print("B2 units over-hedged per unit of B1:", f"{q[3] - beta[1]:.4f}")
print("B1 move that restores the window-2 basket after a lasting joint rise:", f"{-10 * (q[3] + q[4]):.2f}")
print("First-day move of the window-1 basket, joint case:", f"{10 * (beta[1] + beta[2]):.2f}")
print("Basket move after a joint 10-point rally in B2 and B3:", f"{10 * (beta[1] - q[3] + beta[2] - q[4]):.2f}")""",
        "expected": None,
        "task": 'The desk re-estimates over a 180-day window (T = 180). S00 and S11 are unchanged, and S01 now has rows (−0.40, 0.25, 0.05), (0.20, −0.15, 0.05) and (0.05, 0.10, −0.10). Compute the three eigenvalues, the three trace statistics and the rank at 5% with an unrestricted constant, the basket weights with B1 normalized to 1, and the three loadings. Then compute the likelihood ratio statistic for the window-1 weights (1, −0.8715, −0.2828) in this window and state the decision at 5%. Finally, what would the r = 0 trace statistic be with the same moment matrices but only T = 60, and what does that say about the test?',
        "solution": "With the new S01, tr M = 0.2739 and power iteration gives λ1 = 0.253825; the quadratic formula gives λ2 = 0.019921 and λ3 = 0.000145. Trace statistics: −180[ln(0.746175) + ln(0.980079) + ln(0.999855)] = 56.35 > 29.80, so reject r = 0; −180[ln(0.980079) + ln(0.999855)] = 3.65 < 15.49, so the rank is 1; the last is 0.03 < 3.84. The normalized basket is B1 − 1.0097 B2 − 0.1305 B3, and the loadings are −0.2206 (B1), 0.1155 (B2) and −0.0127 (B3): B1 and B2 still carry the correction; B3's weight halves to −0.1305 and its loading is close to zero. For the window-1 weights the restricted root is 0.249002, so LR = 180 ln(0.750998/0.746175) = 1.16 < 5.99: the old weights are not rejected, even though the point estimate moved the B2 weight from −0.87 to −1.01 and the B3 weight from −0.28 to −0.13. With T = 60 and the same moments, every statistic scales with T: the r = 0 trace statistic becomes 56.35 × 60/180 = 18.78 < 29.80, so you could not reject no cointegration. The eigenvalues are identical; only the evidence is thinner. A rank decision is a statement about power as much as about the relation, so a short window that 'finds no basket' has not shown that none exists.",
        "questions": [
            ('A Johansen analysis of three price series over T = 200 days gives eigenvalues 0.20, 0.05 and 0.01. What is the trace statistic for the null hypothesis of at most one cointegrating relation (r ≤ 1)?', '12.27', '10.26', '56.90', 'The trace statistic for r ≤ 1 sums over the two smallest roots: −200[ln(0.95) + ln(0.99)] = 200 × (0.051293 + 0.010050) = 12.27. The figure 10.26 is the maximum-eigenvalue statistic −200 ln(0.95), which uses only the second root. The figure 56.90 is the trace statistic for r = 0, which also includes −200 ln(0.80) = 44.63.'),
            ('A trace test on three bank indexes rejects r = 0 and cannot reject r ≤ 1, and the leading eigenvector, normalized on the first bank, is (1, −0.87, −0.28). What does this establish about the basket weights?', 'One stationary basket exists; the weights are estimates whose precision is untested', 'The weights are exact, because rejecting r = 0 confirms this cointegrating vector', 'All three eigenvectors are equally valid baskets, since the rank decision is one', 'The rank test counts stationary combinations; it does not measure how precisely the weights are estimated. That needs a likelihood ratio test of restrictions on β, rolling windows or a bootstrap. Rejecting r = 0 says at least one relation exists, not that this vector is exact. With rank 1, only the leading eigenvector is a cointegrating relation; the other two eigenvectors belong to roots the test treats as zero.'),
            ('A desk runs the Johansen trace test on four series. For r = 0 the statistic is 44.0. The 5% critical value is 47.85 with an unrestricted constant and 40.17 with no deterministic terms. What follows?', 'Rank 0 with the constant and at least 1 without it: the case decides', 'At least rank 1 in both cases, because 44.0 exceeds a 5% chi-square value', 'Rank 0 in both cases, because the larger critical value is the safe choice', "With the constant, 44.0 < 47.85, so r = 0 is not rejected; with no deterministic terms, 44.0 > 40.17, so it is rejected. The deterministic case changes the limiting distribution, so it must be chosen from the data's behaviour before the test, not after. Chi-square quantiles do not apply to an r = 0 trace statistic with four series, and taking the larger critical value is not a rule: it changes the hypothesis being tested."),
            ("In a rank-one system of three series over T = 250 days, the largest Johansen eigenvalue is 0.30. Last quarter's basket weights give a restricted eigenvalue of 0.28. The χ² 5% value with 2 degrees of freedom is 5.99. What is the likelihood ratio statistic, and the decision?", "7.04: reject last quarter's weights", "5.00: keep last quarter's weights", "89.17: reject last quarter's weights", 'LR = T ln[(1 − λ̃)/(1 − λ̂1)] = 250 ln(0.72/0.70) = 250 × 0.028171 = 7.04 > 5.99, so the old weights are rejected at 5%. The figure 5.00 linearizes the logarithm as T(λ̂1 − λ̃), which understates the statistic and reverses the decision. The figure 89.17 is −250 ln(0.70), the maximum-eigenvalue statistic for r = 0, which tests the rank, not the weights.'),
        ],
        "references": [
            ('Johansen 1988 · Statistical analysis of cointegration vectors', 'https://doi.org/10.1016/0165-1889(88)90041-3'),
            ('Johansen 1991 · Estimation and hypothesis testing of cointegration vectors in Gaussian vector autoregressive models', 'https://doi.org/10.2307/2938278'),
            ('MacKinnon, Haug and Michelis 1999 · Numerical distribution functions of likelihood ratio tests for cointegration', 'https://doi.org/10.1002/(sici)1099-1255(199909/10)14:5%3C563::aid-jae530%3E3.0.co;2-r'),
            ("d'Aspremont 2011 · Identifying small mean-reverting portfolios", 'https://doi.org/10.1080/14697688.2010.481634'),
        ],
        "terms": [
            ('Cointegrating rank', 'The number of independent stationary combinations of a set of integrated price series. In a VECM it is the rank of the matrix Π that multiplies the lagged levels.'),
            ('Trace statistic', "Johansen's likelihood ratio statistic for at most r relations against full rank: minus T times the sum of ln(1 − λ) over the smallest p − r eigenvalues. Its critical values come from simulation, except for the last statistic with trending data, which is chi-square with one degree of freedom."),
            ('Adjustment loading', 'An entry of α in Π = αβ′: how far a price is expected to move in one period per unit of deviation of a basket from its mean.'),
        ],
    },
    {
        "id": '42.2',
        "part": 1,
        "title": 'Ornstein–Uhlenbeck spreads: exact estimation and cost-aware trading bands',
        "objective": "Map an AR(1) spread fit to Ornstein–Uhlenbeck parameters, compute the expected trade cycle with Bertram's first-passage formula, and choose entry and exit bands that maximise the profit rate after costs.",
        "principle": r"""Lesson 3.17 read a half-life off an AR(1) coefficient. This lesson treats the spread as a continuous-time process, so the AR(1) fit maps to parameters with units, and then asks what a half-life cannot answer: where to enter and exit once each round trip costs money.

**The model.** The Ornstein–Uhlenbeck (OU) process (Uhlenbeck and Ornstein 1930),
$$dX_t=\kappa(\mu-X_t)\,dt+\sigma\,dW_t,\qquad \kappa>0,$$
pulls the spread $X$ toward a fixed mean $\mu$ at speed $\kappa$, with Gaussian shocks of scale $\sigma$. Its transition over a step $\Delta$ is known exactly:
$$X_{t+\Delta}=\mu\big(1-e^{-\kappa\Delta}\big)+e^{-\kappa\Delta}X_t+\epsilon_{t+\Delta},\qquad \epsilon\sim N\Big(0,\ \frac{\sigma^2}{2\kappa}\big(1-e^{-2\kappa\Delta}\big)\Big).$$
A daily regression $X_{t+1}=a+bX_t+e_t$ is therefore not an approximation. It estimates $b=e^{-\kappa\Delta}$, $a=\mu(1-b)$ and $s_e^2=\sigma^2(1-b^2)/(2\kappa)$. Inverting gives $\kappa=-\ln b/\Delta$ and $\mu=a/(1-b)$. The stationary standard deviation is $\sigma_{\text{eq}}=\sigma/\sqrt{2\kappa}=s_e/\sqrt{1-b^2}$, and the half-life is $\ln 2/\kappa$. With Gaussian shocks, least squares is the conditional maximum likelihood estimator.

**Estimation error.** Least squares estimates of $b$ are biased toward zero in short samples, so $\hat\kappa$ is biased upward and the half-life downward. Information about $\kappa$ accumulates with the time span of the sample, not with how often you sample within it. Tang and Chen (2009) derive expansions for the bias of such drift estimators in the Vasicek (OU) and CIR models and propose corrections; the drift is far harder to pin down than the volatility. When $b$ is close to one, a year of daily data can confuse a half-life of two weeks with one of several months.

**Cycle time.** Standardise $Y=(X-\mu)/\sigma_{\text{eq}}$, so that $dY=-\kappa Y\,dt+\sqrt{2\kappa}\,dW$ with unit stationary variance. A desk buys when $Y$ falls to $a$, sells when it rises to $m>a$, and then waits for the next touch of $a$; monitoring is continuous. The diffusion has scale density $e^{y^2/2}$ and speed density $e^{-y^2/2}/\kappa$. The expected time to climb from $a$ to $m$ is therefore $\kappa^{-1}\int_a^m e^{y^2/2}\int_{-\infty}^{y}e^{-z^2/2}\,dz\,dy$, and the expected time to fall back is the same expression with $\int_y^{\infty}$ inside. Neither leg has a simple form. The two inner integrals add to $\sqrt{2\pi}$, however, so a full cycle takes
$$E[T]=\frac{\sqrt{2\pi}}{\kappa}\int_a^m e^{y^2/2}\,dy=\frac{\pi}{\kappa}\Big[\operatorname{erfi}\Big(\frac{m}{\sqrt2}\Big)-\operatorname{erfi}\Big(\frac{a}{\sqrt2}\Big)\Big],\qquad \operatorname{erfi}(x)=\frac{2}{\sqrt\pi}\int_0^x e^{t^2}\,dt.$$
This is the cycle time in Bertram (2010). With symmetric bands $a=-d$ and $m=d$, each leg takes $E[T]/2$ by symmetry, so a long position is held for half the cycle on average.

**The profit rate and its optimum.** Each cycle earns $(m-a)\sigma_{\text{eq}}-c$ points after a round-trip cost $c$, so the expected profit per day with symmetric bands is
$$\rho(d)=\frac{2d\,\sigma_{\text{eq}}-c}{E[T]}=\frac{\kappa}{2\pi}\cdot\frac{2d\,\sigma_{\text{eq}}-c}{\operatorname{erfi}(d/\sqrt2)}.$$
Wide bands earn more per cycle but cycle rarely, because erfi grows like $e^{x^2}$. Narrow bands cycle often, but the cost eats the gain. Two consequences follow:
- $\kappa$ multiplies $\rho$ at every $d$, so the optimal band in standard deviations depends only on $c/\sigma_{\text{eq}}$. Speed changes how much the trade earns, not where to set it.
- A desk that also sells at $+d$ and buys back at $-d$ trades both legs. Its rate doubles, and the optimal $d$ does not move.

Stop-losses are outside this calculation. Leung and Li (2015) treat entry and exit as an optimal double-stopping problem with transaction costs and a stop-loss exit, and find that the stop level moves the optimal take-profit level too, so thresholds cannot be tuned one at a time.

**Evidence.** Theoretical model: OU dynamics evaluated at synthetic parameters, not at estimates from market data. The small-sample bias figure in the workflow comes from a synthetic experiment, a Monte Carlo simulation with a stated seed.""",
        "case": r"""The Cedar desk fits a daily AR(1) to the spread between the fictional miners M1 and M2, in index points, and gets $b=0.95$ and $s_e=0.5$ points. A round trip, both legs in and out, costs 0.4 points in spreads and fees.

**Step 1: from regression to OU parameters.** With $\Delta=1$ day, $\kappa=-\ln 0.95=0.051293$ per day. The stationary standard deviation is $\sigma_{\text{eq}}=0.5/\sqrt{1-0.9025}=1.6013$ points, the half-life is $\ln 2/\kappa=13.51$ days, and the diffusion scale is $\sigma=s_e\sqrt{2\kappa/(1-b^2)}=0.5129$ points per root day.

**Step 2: erfi without a library.** The guided runtime has no erfi, and $x^{2n+1}$ breaks its exponent cap, so the worksheet sums the series
$$\operatorname{erfi}(x)=\frac{2}{\sqrt\pi}\sum_{n\ge0}\frac{x^{2n+1}}{n!\,(2n+1)}$$
with a running term. It starts at $x$, multiplies by $x^2/n$ at step $n$, and adds the term divided by $(2n+1)$. Forty terms are far more than double precision needs on this grid, whose largest argument is $x=3/\sqrt2=2.1213$. For example, $\operatorname{erfi}(0.75/\sqrt2)=0.659583$.

**Step 3: search the band.** The worksheet evaluates $\rho(d)$ for $d=0.05,0.10,\dots,3.00$ standard deviations. The best band is $d=0.75$, which is $\pm1.2010$ points around the mean. Each cycle then earns 2 × 0.75 × 1.6013 − 0.4 = 2.0019 points and takes
$$E[T]=\frac{2\pi}{0.051293}\times0.659583=80.80\text{ days},$$
so the position is held for 40.40 days on average and the profit rate is 2.0019/80.80 = 0.02478 points per day. Wider is not better. At $d=2$ each cycle earns 6.0051 points but takes 462.19 days, a rate of 0.01299, about half the optimum. Narrower is not better either: at $d=0.25$ the cost takes half of each cycle's gross gain of 0.8006 points, and the rate is 0.01623.

**Step 4: what sets the optimum.** The cost is 0.4/1.6013 = 0.2498 standard deviations. That ratio alone fixes $d=0.75$. A spread with the same cost and stationary standard deviation but twice the speed has the same best band and twice the profit rate.""",
        "workflow": r"""**Tools.** statsmodels fits the AR(1) and scipy provides erfi and a bounded optimiser. The recipe runs on statsmodels 0.15 and scipy 1.18; `spread` is a one-dimensional array of daily points, oldest first:

```python
import numpy as np
from scipy import optimize, signal, special
from statsmodels.tsa.ar_model import AutoReg

fit = AutoReg(spread, lags=1, trend="c").fit()
a, b = fit.params
se = np.sqrt(fit.sigma2)
kappa, mu, sd_eq = -np.log(b), a / (1 - b), se / np.sqrt(1 - b**2)

def rate(d, cost=0.4):
    return (2 * d * sd_eq - cost) * kappa / (2 * np.pi * special.erfi(d / np.sqrt(2)))

best = optimize.minimize_scalar(lambda d: -rate(d), bounds=(0.05, 3.0), method="bounded")

# Small-sample bias: simulate 2,000 paths of 250 days with b = 0.99 and refit each one.
rng = np.random.default_rng(1)
paths = signal.lfilter([1.0], [1.0, -0.99], rng.normal(0, 0.5, (2000, 250)), axis=1)
b_hat = [np.polyfit(x[:-1], x[1:], 1)[0] for x in paths]
print(np.median(b_hat))
```

The continuous optimum lies within the grid's step of the worksheet's $d=0.75$. The simulation starts each path at the mean and prints a median $\hat b$ of about 0.973, a half-life near 25 days for a process whose true half-life is 69 days.

**Diagnostics.**
- Check that $\hat b$ lies strictly between zero and one. A coefficient at or above one has no OU interpretation and no half-life.
- Report $\hat\kappa$ with a confidence interval, for example from a parametric bootstrap of the fitted model, and translate both ends into half-lives.
- Compare the profit rate at the optimum with the rate at the band you actually trade. The curve is flat near the top, so a band chosen at the edge of its uncertainty costs little.
- Recompute the bands after every re-estimation, and log the change; a moving band is itself a sign that the parameters are moving.
- Check the residuals for fat tails and jumps. The first-passage formula assumes Gaussian increments.

**When the model fails.** Suppose the true coefficient is $b=0.99$, with the same daily shock of 0.5 points, and the fit of 0.95 was an unlucky estimate of the kind the simulation above produces. The true half-life is 68.97 days, not 13.51, and the true stationary standard deviation is 3.5444 points. The desk's band of $\pm1.2010$ points is then only 0.3388 true standard deviations wide. Each cycle still earns 2.0019 points, but it takes 172.31 days instead of 80.80, so the profit rate is 0.01162 points per day, less than half of the planned 0.02478. Re-optimising under the true parameters gives $d=0.55$ and a rate of 0.01211, a gain of only 4% with cycles of 288.83 days. The damage comes from the slower reversion, not from the band. A desk that understates the half-life will commit capital and borrow for far longer than it planned. The OU model also has no jumps and a fixed mean. A spread whose mean shifts, the subject of Lesson 42.6, can stay beyond the entry band for good, and the cycle-time formula no longer applies.

**What to report.** Give $\hat b$, $\hat\kappa$ and the half-life with intervals, $\sigma_{\text{eq}}$, the cost per round trip, the chosen band in standard deviations and in points, the expected cycle and holding times, and the profit rate under the low end of the $\hat\kappa$ interval. Quanta's `/research` backtester trades one asset, long or cash, so it cannot run this two-leg spread; work in the worksheet or on your own computer.""",
        "formula": 'b=e^{-\\kappa\\Delta},\\qquad \\sigma_{\\text{eq}}=\\frac{s_e}{\\sqrt{1-b^2}},\\qquad E[T]=\\frac{\\pi}{\\kappa}\\Big[\\operatorname{erfi}\\Big(\\frac{m}{\\sqrt2}\\Big)-\\operatorname{erfi}\\Big(\\frac{a}{\\sqrt2}\\Big)\\Big],\\qquad \\rho=\\frac{(m-a)\\,\\sigma_{\\text{eq}}-c}{E[T]}',
        "language": 'python',
        "code": r"""from math import sqrt, log, pi

# Cedar desk: daily AR(1) fit to the M1-M2 spread, x[t+1] = a + b x[t] + e, sd(e) = s_e.
b = 0.95
se = 0.5
cost = 0.4

# Step 1: exact discretization, Delta = 1 day.
kappa = -log(b)
sd_eq = se / sqrt(1 - b * b)
sigma = se * sqrt(2 * kappa / (1 - b * b))
print("Mean-reversion speed kappa per day:", f"{kappa:.6f}")
print("Stationary sd (points):", f"{sd_eq:.4f}")
print("Half-life (days):", f"{log(2) / kappa:.2f}")
print("Diffusion sigma per root day:", f"{sigma:.4f}")

# Step 2: erfi(x) = 2/sqrt(pi) * sum x^(2n+1) / (n! (2n+1)), with a running term.
def erfi(x):
    term = x
    total = x
    for n in range(1, 41):
        term = term * x * x / n
        total += term / (2 * n + 1)
    return 2 * total / sqrt(pi)

# Bertram cycle: buy at -d, sell at +d (sd units), wait for the next touch of -d.
def cycle_days(d, k):
    return 2 * pi / k * erfi(d / sqrt(2))

def rate(d, k, s):
    return (2 * d * s - cost) / cycle_days(d, k)

def best_band(k, s):
    best_d = 0.0
    best_r = -1.0
    for i in range(1, 61):
        d = 0.05 * i
        r = rate(d, k, s)
        if r > best_r:
            best_r = r
            best_d = d
    return [best_d, best_r]

print("erfi at d = 0.75:", f"{erfi(0.75 / sqrt(2)):.6f}")
print("Largest erfi argument on the grid:", f"{3 / sqrt(2):.4f}")

# Step 3: grid search over symmetric bands.
opt = best_band(kappa, sd_eq)
d0 = opt[0]
print("Optimal band d (sd units):", f"{d0:.2f}")
print("Band in points:", f"{d0 * sd_eq:.4f}")
print("Profit per cycle net of cost (points):", f"{2 * d0 * sd_eq - cost:.4f}")
print("Expected cycle at optimum (days):", f"{cycle_days(d0, kappa):.2f}")
print("Expected holding time (days):", f"{cycle_days(d0, kappa) / 2:.2f}")
print("Profit rate at optimum (points/day):", f"{opt[1]:.5f}")
print("Profit per cycle at d = 2 (points):", f"{4 * sd_eq - cost:.4f}")
print("Expected cycle at d = 2 (days):", f"{cycle_days(2.0, kappa):.2f}")
print("Profit rate at d = 2 (points/day):", f"{rate(2.0, kappa, sd_eq):.5f}")
print("Gross gain per cycle at d = 0.25 (points):", f"{2 * 0.25 * sd_eq:.4f}")
print("Profit rate at d = 0.25 (points/day):", f"{rate(0.25, kappa, sd_eq):.5f}")
print("Cost over stationary sd:", f"{cost / sd_eq:.4f}")

# When the model fails: the true b is 0.99 with the same shock size.
bt = 0.99
kt = -log(bt)
st = se / sqrt(1 - bt * bt)
dt = d0 * sd_eq / st
print("True half-life (days):", f"{log(2) / kt:.2f}")
print("True stationary sd (points):", f"{st:.4f}")
print("Same point band in true sd units:", f"{dt:.4f}")
print("True expected cycle (days):", f"{cycle_days(dt, kt):.2f}")
print("True profit rate (points/day):", f"{rate(dt, kt, st):.5f}")
opt2 = best_band(kt, st)
print("Re-optimised band under the true model (sd units):", f"{opt2[0]:.2f}")
print("Re-optimised profit rate (points/day):", f"{opt2[1]:.5f}")
print("Re-optimised expected cycle (days):", f"{cycle_days(opt2[0], kt):.2f}")
print("Gain from re-optimising (percent):", f"{(opt2[1] / rate(dt, kt, st) - 1) * 100:.1f}")""",
        "expected": None,
        "task": "A second Cedar spread, between the fictional banks B2 and B3, has a daily AR(1) fit of b = 0.97 with s_e = 0.4 points, and a round trip costs 0.3 points. Compute κ, the stationary standard deviation, the half-life, the best symmetric band on the worksheet's grid (in standard deviations and in points), the expected cycle and holding times, and the profit rate; compare the rate at d = 2. Then suppose the true coefficient is 0.995 with the same shock size: what do the desk's point bands earn, and how much would re-optimising recover? Explain which parameter error does the damage.",
        "solution": 'κ = −ln 0.97 = 0.030459 per day; σ_eq = 0.4/√(1 − 0.9409) = 1.6454 points; half-life = ln 2/κ = 22.76 days. The cost ratio is 0.3/1.6454 = 0.1823 standard deviations, and the grid optimum is d = 0.65, a band of ±1.0695 points. Each cycle earns 2(0.65)(1.6454) − 0.3 = 1.8390 points and takes E[T] = (2π/0.030459) × erfi(0.65/√2) = 115.02 days, so the position is held 57.51 days on average and the profit rate is 0.01599 points per day. At d = 2 the cycle takes 778.33 days and the rate falls to 0.00807. If the true b is 0.995, the true half-life is 138.28 days and σ_eq is 4.0050 points, so the ±1.0695-point band is only 0.2670 true standard deviations wide; cycles take 270.29 days and the rate is 0.00680 points per day, 43% of plan. Re-optimising under the truth gives d = 0.50 and 0.00710, a gain of about 4%. The damage comes from overstating κ, which scales the profit rate at every band; re-optimising the band recovers little because the rate curve is flat near its maximum.',
        "questions": [
            ("A daily AR(1) fit to a spread gives b = 0.90 and a residual standard deviation of 0.6 points. What are the spread's stationary standard deviation and its OU speed κ per day?", '1.3765 points and 0.1054 per day', '1.8974 points and 0.1000 per day', '1.3765 points and 0.1000 per day', 'The stationary standard deviation is s_e/√(1 − b²) = 0.6/√0.19 = 1.3765 points, and the exact discretization gives κ = −ln b = −ln 0.90 = 0.1054 per day. The value 0.1000 is the first-order approximation 1 − b, which understates κ, increasingly so as b falls. The value 1.8974 divides by √(1 − b) instead of √(1 − b²).'),
            ('Under the OU cycle-time model with a fixed round-trip cost, a desk learns that its spread reverts twice as fast as it thought (κ doubles) while the stationary standard deviation is unchanged. How should the optimal symmetric band d, in standard deviations, change?', 'It stays the same, and the profit rate doubles', 'It narrows, because faster reversion pays for more trades', 'It widens, because each cycle now takes half as long', 'The profit rate is ρ(d) = (κ/2π)(2dσ_eq − c)/erfi(d/√2). κ multiplies ρ at every d, so the maximising d depends only on c/σ_eq, which has not changed; the rate at that d doubles. Faster reversion does shorten every cycle, but by the same factor at every band, so it cannot favour narrower or wider bands.'),
            ('A spread follows an OU process with κ = 0.05 per day. A desk buys at −1 and sells at +1 stationary standard deviation, monitoring continuously, and erfi(1/√2) = 0.9534. What is the expected length of a full cycle: buy, sell, and return to the buy level?', '119.8 days', '59.9 days', '13.9 days', 'E[T] = (π/κ)[erfi(1/√2) − erfi(−1/√2)] = (2π/0.05) × 0.9534 = 119.8 days, because erfi is odd. The figure 59.9 days is the expected time of one leg, the holding period of the long position, which is half the cycle by symmetry. The figure 13.9 days is the half-life ln 2/0.05, which describes the decay of the expected deviation, not the time between band touches.'),
            ("A desk estimates a spread's AR(1) coefficient as 0.96 from 200 daily observations and reads off a half-life of 17 days. Which bias is most likely in that half-life?", 'Too short, because the estimate of b is biased toward zero', 'Too long, because the estimate of b is biased toward one', 'None, because least squares is the maximum likelihood estimator', 'In short samples the least squares estimate of an AR(1) coefficient near one is biased downward, so κ̂ = −ln b̂ is too large and the half-life too short. Least squares is indeed the conditional maximum likelihood estimator under Gaussian shocks, but maximum likelihood estimators can be biased in finite samples, and this one is. The bias shrinks with the time span of the data, not with more frequent sampling.'),
        ],
        "references": [
            ('Uhlenbeck and Ornstein 1930 · On the theory of the Brownian motion', 'https://doi.org/10.1103/physrev.36.823'),
            ('Bertram 2010 · Analytic solutions for optimal statistical arbitrage trading', 'https://doi.org/10.1016/j.physa.2010.01.045'),
            ('Leung and Li 2015 · Optimal mean reversion trading with transaction costs and stop-loss exit', 'https://doi.org/10.1142/s021902491550020x'),
            ('Tang and Chen 2009 · Parameter estimation and bias correction for diffusion processes', 'https://doi.org/10.1016/j.jeconom.2008.11.001'),
        ],
        "terms": [
            ('Ornstein–Uhlenbeck process', 'A continuous-time process pulled toward a fixed mean at a constant speed κ, with Gaussian shocks. Sampled at fixed intervals it is exactly an AR(1) with coefficient e^(−κΔ).'),
            ('Expected cycle time', 'The average time from one entry to the next under a band rule: from the entry level to the exit level and back. For OU it has a closed form in the imaginary error function erfi.'),
            ('Profit rate', 'Expected profit per unit of time: the net gain of one cycle divided by the expected cycle time. Maximising it trades off the size of each gain against how often the gain arrives.'),
        ],
    },
    {
        "id": '42.3',
        "part": 1,
        "title": 'PCA residual statistical arbitrage: eigenportfolios and s-scores',
        "objective": "Build eigenportfolios from a correlation matrix by power iteration and deflation, compute a stock's factor residual and its s-score, and show how the number of factors can create or remove a trade.",
        "principle": r"""Lessons 4.3 and 5.38 hedged one stock with another. Avellaneda and Lee (2010) hedge each stock with factors instead, estimated from the cross-section of returns, and trade the part of its return that the factors do not explain. This lesson derives the pieces of that construction and shows where its choices hide.

**Eigenportfolios.** Standardise each stock's daily return over an estimation window, $z_{it}=(R_{it}-\bar R_i)/\sigma_i$, and take the correlation matrix $C$ of the $N$ standardised returns. Its eigen-decomposition $Cv_k=\lambda_k v_k$, with $\lambda_1\ge\lambda_2\ge\dots$ and $v_k^{\top}v_k=1$, defines factor returns $F_{kt}=v_k^{\top}z_t$. Eigenportfolio $k$ holds $v_{ik}/\sigma_i$ of stock $i$ per unit of factor. Three facts follow from $Cv_k=\lambda_k v_k$ alone:
- The variance of $F_k$ is $v_k^{\top}Cv_k=\lambda_k$, and its share of total variance is $\lambda_k/N$, because $\operatorname{tr}C=N$.
- In the estimation window, factor returns are uncorrelated: $\operatorname{cov}(F_j,F_k)=v_j^{\top}Cv_k=\lambda_k v_j^{\top}v_k=0$ for $j\ne k$.
- The regression loading of $z_i$ on $F_k$ is $\operatorname{cov}(z_i,F_k)/\operatorname{var}(F_k)=(Cv_k)_i/\lambda_k=v_{ik}$, the stock's own entry in the eigenvector.

Because the factors are uncorrelated, adding a factor leaves the loadings on the others unchanged. A $K$-factor residual is therefore the one-factor residual minus the extra factor terms.

**Residuals and the s-score.** Write $z_{it}=\sum_{k\le K}v_{ik}F_{kt}+\epsilon_{it}$ and cumulate the residual, $X_{it}=\sum_{s\le t}\epsilon_{is}$. Avellaneda and Lee model $X$ as an Ornstein–Uhlenbeck process (Lesson 42.2), fit it as an AR(1) $X_{t+1}=a+bX_t+e_t$, and measure its distance from equilibrium with the s-score
$$s=\frac{X-m}{\sigma_{\text{eq}}},\qquad m=\frac{a}{1-b},\qquad \sigma_{\text{eq}}=\frac{s_e}{\sqrt{1-b^2}}.$$
A large negative $s$ says the stock has lagged what its factor exposure explains. The trade buys the stock and sells factor portfolios against it: $v_{ik}$ units of each per unit of standardised return or, per dollar of stock, whose return is $\sigma_i z_i$, $\sigma_i v_{ik}$ units. It is neutral to the factors in the model, and only to those. One detail matters in practice. With an intercept, least-squares residuals sum to zero over the window in which they are estimated, so $X$ at that window's end is zero by construction. Avellaneda and Lee accept this, and their s-score becomes $-m/\sigma_{\text{eq}}$ with $m$ centred across stocks. The paper also allows the loadings to come from a separate window, and the Cedar desk uses that variant: loadings from the previous window, residuals cumulated over the current one.

**How many factors?** $K$ is a modelling choice, and the s-score inherits it. Two common rules are a target share of variance explained and the penalised information criteria of Bai and Ng (2002). Those criteria weigh the residual variance with $K$ factors against a penalty that grows with $K$, and they estimate the number of factors consistently when both the number of stocks and the number of dates grow large. With a handful of stocks, as here, neither rule is reliable, so show whether the choice matters by computing the signal both ways.

**Thresholds.** Avellaneda and Lee open a trade when $|s|>1.25$ and close it when the residual is back within 0.5 standard deviations of equilibrium. In their backtest a long is closed when $s$ rises above $-0.5$ and a short sooner, when $s$ falls below 0.75. The Cedar desk uses 1.25 to open and 0.5 to close on both sides. The paper chose its values on its own sample, and Lesson 42.2 showed how such bands should depend on costs and on the speed of reversion.

**Evidence.** Synthetic experiment: the correlation matrix, the AR(1) estimates and the factor returns are fictional inputs.""",
        "case": r"""The Cedar desk standardises 60 days of returns for the banks B1, B2 and B3 and the miner M1. Their correlation matrix is
$$C=\begin{pmatrix}1&0.6&0.5&0.4\\0.6&1&0.55&0.45\\0.5&0.55&1&0.35\\0.4&0.45&0.35&1\end{pmatrix}.$$

**Step 1: the first eigenportfolio.** Power iteration from $(1,1,1,1)$, rescaled to unit length at each step, converges at the rate $\lambda_2/\lambda_1=0.2771$ per step. It gives $\lambda_1=2.4369$, which is 60.9% of the total variance of 4, and $v_1=(0.5202,0.5430,0.4949,0.4354)$: a market-like factor with weight on all four names.

**Step 2: the second eigenportfolio.** Deflation replaces $C$ by $C-\lambda_1v_1v_1^{\top}$, which has the same eigenvectors, with $v_1$'s eigenvalue set to zero. Power iteration on it, started from $(0,0,0,1)$, gives $\lambda_2=0.6753$, or 16.9% of the variance. With the sign fixed so that M1's entry is positive, $v_2=(-0.2053,-0.1226,-0.4200,0.8755)$: M1 against the banks. The last two eigenvalues share the remaining 0.8878. The worksheet also confirms that $v_1^{\top}Cv_2=0.000000$, so the two factor returns are uncorrelated.

**Step 3: M1's one-factor s-score.** With one factor, M1's loading is its eigenvector entry, 0.4354. Over the current window, M1's cumulative one-factor residual is $X=-1.6$, and an AR(1) fit to the residual path gives $a=0.02$, $b=0.90$ and $s_e=0.60$. The residual reverts at $-\ln0.90=0.1054$ per day, a half-life of 6.58 days, short against the 60-day window. Then
$$m=\frac{0.02}{0.10}=0.2000,\qquad \sigma_{\text{eq}}=\frac{0.60}{\sqrt{0.19}}=1.3765,\qquad s=\frac{-1.6-0.2}{1.3765}=-1.3077.$$
The s-score is below the entry level of $-1.25$, so the desk opens a long residual trade. It buys M1 and sells 0.4354 units of eigenportfolio 1 per unit of M1's standardised return.""",
        "workflow": r"""**Tools.** scikit-learn's PCA gives the eigenvectors and variance shares; statsmodels fits the AR(1). The recipe runs on scikit-learn 1.10 and statsmodels 0.15. `past` and `now` are arrays of daily returns with 60 rows and one column per stock, oldest first; the loadings come from `past`, and the residuals are cumulated over `now`:

```python
import numpy as np
from sklearn.decomposition import PCA
from statsmodels.tsa.ar_model import AutoReg

mu, sd = past.mean(0), past.std(0)
pca = PCA(n_components=2).fit((past - mu) / sd)
print(pca.explained_variance_ratio_)
z_now = (now - mu) / sd
f_now = z_now @ pca.components_.T               # eigenportfolio returns in the current window
X = np.cumsum(z_now - f_now @ pca.components_, axis=0)   # loadings = eigenvector entries
fit = AutoReg(X[:, 3], lags=1, trend="c").fit()
a, b = fit.params
s_score = (X[-1, 3] - a / (1 - b)) / np.sqrt(fit.sigma2 / (1 - b**2))
```

Because the inputs are standardised, each stock's loadings are its entries in `pca.components_`, as derived above. With raw returns, regress each stock's past returns on the past factor returns and apply those loadings to `f_now`. Regressing on the current window with an intercept would bring back residuals that sum to zero.

**Diagnostics.**
- Fix a sign convention for each eigenvector. A solver may return $-v$, which flips every loading and the sign of the factor.
- Track rotation. Compare each window's eigenvectors with the last window's through $|v_{\text{old}}^{\top}v_{\text{new}}|$. A second factor estimated on 60 days can turn a long way between windows, and every residual changes with it.
- Compute the s-score with $K$ and $K+1$ factors. A trade that exists under one choice only is a bet on the choice.
- Check the residual AR(1): $\hat b$ must lie between zero and one, and the half-life should be short against the estimation window.
- Look for events. An earnings release or index change moves one stock's residual for reasons the model treats as noise.

**When the model fails.** The factor count decides the trade. Add the second factor. Over the window its cumulative return was $-1.2$, and M1's loading on it is 0.8755, so the second factor explains 0.8755 × (−1.2) = −1.0506 of what the one-factor model called M1's residual. The two-factor residual is
$$X_2=-1.6-0.8755\times(-1.2)=-0.5494,$$
and with the same AR(1) parameters, $s=(-0.5494-0.2)/1.3765=-0.5445$. That is inside the band, so there is no trade. Most of M1's apparent lag was its exposure to the miner-versus-bank factor, which fell over the window. Holding the AR(1) parameters fixed is an assumption made here for clarity. In practice you refit the AR(1) to the two-factor residual path, and $m$ and $\sigma_{\text{eq}}$ change too. Neither answer is "true": the second factor carries only 16.9% of the variance, it is estimated with error, and it may rotate next window. Report the signal under both factor counts, and size the trade, if any, for that disagreement.

**What to report.** Give the window dates, the number of factors and the rule that chose it, the variance shares, the loadings, the residual's AR(1) estimates with its half-life, the s-score under $K$ and $K+1$ factors, and the thresholds with their source. A residual trade is long one name and short factor portfolios. Quanta's `/research` backtester trades one asset, long or cash, so run it in the worksheet or on your own computer.""",
        "formula": 'Cv_k=\\lambda_kv_k,\\qquad F_{kt}=v_k^{\\top}z_t,\\qquad z_{it}=\\sum_{k\\le K}v_{ik}F_{kt}+\\epsilon_{it},\\qquad X_{it}=\\sum_{s\\le t}\\epsilon_{is},\\qquad s=\\frac{X-m}{\\sigma_{\\text{eq}}}=\\frac{X-a/(1-b)}{s_e/\\sqrt{1-b^2}}',
        "language": 'python',
        "code": r"""from math import sqrt, log

# Cedar desk: correlation matrix of standardized daily returns of B1, B2, B3 and M1
# over the previous 60-day window (row-major 4x4 list).
C = [1.0, 0.6, 0.5, 0.4,
     0.6, 1.0, 0.55, 0.45,
     0.5, 0.55, 1.0, 0.35,
     0.4, 0.45, 0.35, 1.0]

def mv4(a, v):
    return [a[0] * v[0] + a[1] * v[1] + a[2] * v[2] + a[3] * v[3],
            a[4] * v[0] + a[5] * v[1] + a[6] * v[2] + a[7] * v[3],
            a[8] * v[0] + a[9] * v[1] + a[10] * v[2] + a[11] * v[3],
            a[12] * v[0] + a[13] * v[1] + a[14] * v[2] + a[15] * v[3]]

def dot4(u, v):
    return u[0] * v[0] + u[1] * v[1] + u[2] * v[2] + u[3] * v[3]

# Power iteration with unit-length rescaling; the Rayleigh quotient gives the eigenvalue.
def power(a, start):
    v = start
    for i in range(100):
        w = mv4(a, v)
        n = sqrt(dot4(w, w))
        v = [w[0] / n, w[1] / n, w[2] / n, w[3] / n]
    return [dot4(v, mv4(a, v)), v]

# Deflation: subtract lam * v v' to expose the next eigenvalue.
def deflate(a, lam, v):
    return [a[0] - lam * v[0] * v[0], a[1] - lam * v[0] * v[1], a[2] - lam * v[0] * v[2], a[3] - lam * v[0] * v[3],
            a[4] - lam * v[1] * v[0], a[5] - lam * v[1] * v[1], a[6] - lam * v[1] * v[2], a[7] - lam * v[1] * v[3],
            a[8] - lam * v[2] * v[0], a[9] - lam * v[2] * v[1], a[10] - lam * v[2] * v[2], a[11] - lam * v[2] * v[3],
            a[12] - lam * v[3] * v[0], a[13] - lam * v[3] * v[1], a[14] - lam * v[3] * v[2], a[15] - lam * v[3] * v[3]]

# Step 1: first eigenportfolio.
p1 = power(C, [1.0, 1.0, 1.0, 1.0])
lam1 = p1[0]
v1 = p1[1]
print("Eigenvalue 1:", f"{lam1:.4f}")
print("Variance explained by factor 1 (percent):", f"{lam1 / 4 * 100:.1f}")
print("Eigenvector 1, B1:", f"{v1[0]:.4f}")
print("Eigenvector 1, B2:", f"{v1[1]:.4f}")
print("Eigenvector 1, B3:", f"{v1[2]:.4f}")
print("Eigenvector 1, M1 (M1 loading on factor 1):", f"{v1[3]:.4f}")

# Step 2: second eigenportfolio by deflation; sign chosen so that M1's entry is positive.
p2 = power(deflate(C, lam1, v1), [0.0, 0.0, 0.0, 1.0])
lam2 = p2[0]
v2 = p2[1]
sgn = 1.0
if v2[3] < 0:
    sgn = -1.0
print("Eigenvalue 2:", f"{lam2:.4f}")
print("Convergence ratio lambda2/lambda1:", f"{lam2 / lam1:.4f}")
print("Variance explained by factor 2 (percent):", f"{lam2 / 4 * 100:.1f}")
print("Eigenvalues 3 and 4 together:", f"{4 - lam1 - lam2:.4f}")
print("Eigenvector 2, B1:", f"{sgn * v2[0]:.4f}")
print("Eigenvector 2, B2:", f"{sgn * v2[1]:.4f}")
print("Eigenvector 2, B3:", f"{sgn * v2[2]:.4f}")
print("Eigenvector 2, M1 (M1 loading on factor 2):", f"{sgn * v2[3]:.4f}")
print("Factor 1 and 2 covariance v1'Cv2:", f"{abs(dot4(v1, mv4(C, v2))):.6f}")

# Step 3: s-score of M1's one-factor cumulative residual (loadings from the previous window).
a = 0.02
b = 0.90
se = 0.60
X = -1.6
m = a / (1 - b)
sd_eq = se / sqrt(1 - b * b)
s1 = (X - m) / sd_eq
print("Residual mean-reversion speed per day:", f"{-log(b):.4f}")
print("Residual half-life (days):", f"{log(2) / -log(b):.2f}")
print("Equilibrium mean m:", f"{m:.4f}")
print("Equilibrium sd:", f"{sd_eq:.4f}")
print("One-factor s-score:", f"{s1:.4f}")
if s1 < -1.25:
    print("Signal: open long residual (buy M1, sell factor 1)")

# When the model fails: add factor 2. Its cumulative return over the window is -1.2.
F2 = -1.2
X2 = X - sgn * v2[3] * F2
s2 = (X2 - m) / sd_eq
print("Part of X explained by factor 2:", f"{sgn * v2[3] * F2:.4f}")
print("Two-factor residual X:", f"{X2:.4f}")
print("Two-factor s-score (AR parameters held fixed):", f"{s2:.4f}")
if s2 > -1.25:
    print("Signal: no trade")""",
        "expected": None,
        "task": "Suppose M1's correlations with B1, B2 and B3 fall to 0.20, 0.25 and 0.15, with the bank block unchanged. Recompute λ1, its variance share, v1, λ2, its variance share and v2 (sign fixed so that M1's entry is positive). Keep M1's one-factor residual at X = −1.6 with the same AR(1) estimates (a = 0.02, b = 0.90, s_e = 0.60) and the same factor-2 cumulative return of −1.2, and compute the one- and two-factor s-scores. Explain why M1's factor-2 loading matters more here than in the worked example, and why holding X fixed is a simplification.",
        "solution": "Power iteration gives λ1 = 2.2020, 55.0% of the variance, with v1 = (0.5551, 0.5775, 0.5299, 0.2786): M1's weight in the market-like factor drops from 0.4354 to 0.2786. Deflation gives λ2 = 0.9071, 22.7% of the variance, with v2 = (−0.1492, −0.0806, −0.2562, 0.9516); the last two eigenvalues share 0.8909. The one-factor s-score is unchanged at (−1.6 − 0.2)/1.3765 = −1.3077, a long-residual signal at Avellaneda and Lee's entry level of 1.25. The second factor explains 0.9516 × (−1.2) = −1.1420 of the residual, so the two-factor residual is −1.6 + 1.1420 = −0.4580 and s = (−0.4580 − 0.2)/1.3765 = −0.4781: no trade. With weaker links to the banks, M1 is almost the whole second factor (loading 0.9516), so a one-factor model leaves nearly all of M1's own sector move in the residual and calls it mispricing. Holding X fixed is a simplification because the one-factor residual itself depends on M1's factor-1 loading: with the loading at 0.2786 instead of 0.4354, the same returns produce a different cumulative residual, and the AR(1) fit to it changes too.",
        "questions": [
            ("A stock's cumulative factor residual follows a fitted AR(1) with a = 0.05, b = 0.80 and residual standard deviation 0.50. The residual now stands at X = 1.20. What is its s-score?", '1.14', '1.44', '1.90', 'm = a/(1 − b) = 0.05/0.20 = 0.25 and σ_eq = 0.50/√(1 − 0.64) = 0.8333, so s = (1.20 − 0.25)/0.8333 = 1.14. The value 1.44 ignores the equilibrium mean and divides 1.20 by 0.8333. The value 1.90 divides the deviation 0.95 by the one-step shock 0.50 instead of the equilibrium standard deviation, which overstates how unusual the residual is.'),
            ("Returns are standardised, and F_k = v_kᵀz is the return of the k-th eigenportfolio of their correlation matrix C. Why is a stock's regression loading on F_k equal to its own entry v_ik in that eigenvector?", 'Because Cv_k = λ_k v_k gives cov(z_i, F_k) = λ_k v_ik and var(F_k) = λ_k', 'Because eigenvectors have unit length, so every entry is a regression loading', 'Because standardised returns have unit variance, so loadings equal correlations', 'The loading is cov(z_i, F_k)/var(F_k). The covariance vector of z with F_k is Cv_k = λ_k v_k, and var(F_k) = v_kᵀCv_k = λ_k, so the ratio is v_ik. Unit length alone does not make entries into loadings; it fixes the scale of F_k. A loading on F_k is a correlation only if F_k also has unit variance, and its variance is λ_k.'),
            ("A stock's one-factor cumulative residual is X = 2.0. Its loading on a second, uncorrelated factor is −0.6, and that factor's cumulative return over the window is 1.5. With m = 0 and σ_eq = 1.5 held fixed, what is the two-factor s-score?", '1.93', '0.73', '1.33', "The two-factor residual removes the second factor's contribution: X₂ = 2.0 − (−0.6)(1.5) = 2.0 + 0.9 = 2.9, so s = 2.9/1.5 = 1.93. The value 0.73 adds the contribution instead of removing it, giving (2.0 − 0.9)/1.5. The value 1.33 is the one-factor score 2.0/1.5. Here the second factor makes the residual larger: the stock rose even though its exposure to the factor predicted a fall."),
            ('The eigenvalues of a five-stock correlation matrix are 2.9, 0.9, 0.6, 0.4 and 0.2. Using a rule of at least 75% of variance explained, how many factors does the model keep?', '2 factors', '1 factor', '3 factors', 'The total variance is the trace, 5. One factor explains 2.9/5 = 58%, and two explain (2.9 + 0.9)/5 = 76%, which passes 75%, so the model keeps 2 factors. Three factors would explain 88%, more than the rule asks. Such rules are conventions; with only five stocks, Bai–Ng criteria, which are justified when both the number of stocks and of dates are large, would not settle the choice either.'),
        ],
        "references": [
            ('Avellaneda and Lee 2010 · Statistical arbitrage in the US equities market', 'https://doi.org/10.1080/14697680903124632'),
            ('Bai and Ng 2002 · Determining the number of factors in approximate factor models', 'https://doi.org/10.1111/1468-0262.00273'),
            ('scikit-learn developers · sklearn.decomposition.PCA', 'https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.PCA.html'),
        ],
        "terms": [
            ('Eigenportfolio', "A portfolio whose weights are an eigenvector of the correlation matrix of standardised returns, each divided by the stock's volatility. Its return is a statistical factor whose variance equals the eigenvalue."),
            ('s-score', "The distance of a stock's cumulative factor residual from its fitted equilibrium mean, in units of the residual's equilibrium standard deviation: s = (X − m)/σ_eq."),
            ('Deflation', 'Subtracting λvvᵀ from a symmetric matrix after finding the eigenpair (λ, v), so that power iteration converges to the next eigenpair instead.'),
        ],
    },
    {
        "id": '42.4',
        "part": 1,
        "title": 'Factor-neutral portfolio construction: projections, GLS weights and their limits',
        "objective": 'Derive factor-neutral weights from a constrained mean-variance problem, compute them by projection for a five-name book, and measure what neutrality costs and what a loading error leaves exposed.',
        "principle": r"""Lesson 42.3 removed factor exposure from one stock's return before trading it. This lesson removes it from a whole book: given a forecast for every name, find the positions that keep as much of the forecast as possible while carrying no exposure to a chosen set of factors.

**Why neutralise.** Ross's arbitrage pricing theory (Ross 1976) assumes that returns follow a factor model, $r=E[r]+Bf+\varepsilon$, with $N$ names, $K$ factors in the columns of $B$, and diversifiable residuals. The absence of asymptotic arbitrage then forces expected returns to be nearly linear in the loadings, $E[r]\approx\lambda_0\mathbf 1+B\lambda$, with squared deviations whose sum stays bounded as $N$ grows. A forecast vector $\alpha$ therefore mixes two things: a part explained by $\mathbf 1$ and $B$, which is a premium for bearing factor risk, and a remainder, which is a claimed mispricing. A desk whose edge is the remainder should not hold the first part by accident. Daniel, Mota, Rottke and Santos (2020) make a related point about characteristic-sorted portfolios: they carry unpriced factor risk, and hedging that risk out raises their Sharpe ratios, since exposure that earns no premium only adds variance. Blitz, Huij and Martens (2011) find that ranking stocks on residual rather than total returns gives a momentum strategy with much smaller time-varying factor exposures and risk-adjusted profits about twice as large.

**The optimisation.** Choose positions $w$ to maximise expected return less a variance penalty, subject to zero exposure:
$$\max_w\ \alpha^{\top}w-\frac{\gamma}{2}\,w^{\top}Dw\quad\text{subject to}\quad B^{\top}w=0,$$
where $D$ is the covariance of the residual (specific) returns. The Lagrangian $\alpha^{\top}w-\tfrac{\gamma}{2}w^{\top}Dw-\eta^{\top}B^{\top}w$ has first-order condition $\alpha-\gamma Dw-B\eta=0$, so $w=\gamma^{-1}D^{-1}(\alpha-B\eta)$. The constraint fixes $\eta=(B^{\top}D^{-1}B)^{-1}B^{\top}D^{-1}\alpha$, which gives
$$w\propto D^{-1}\big(\alpha-B(B^{\top}D^{-1}B)^{-1}B^{\top}D^{-1}\alpha\big).$$
The bracket is the residual of a generalised least-squares (GLS) regression of $\alpha$ on the columns of $B$. When $D$ is proportional to the identity, it becomes the ordinary projection
$$w\propto(I_N-P_B)\,\alpha,\qquad P_B=B(B^{\top}B)^{-1}B^{\top},$$
the least-squares residual of $\alpha$ on $B$. Two properties follow at once. First, $B^{\top}(I_N-P_B)=0$, so every modelled exposure is exactly zero. Second, $\alpha^{\top}(I_N-P_B)\alpha=\|(I_N-P_B)\alpha\|^2$, so among neutral books of a given Euclidean size the projection keeps the most expected return; whatever lies in the span of $B$ is given up.

**Design choices.**
- Dollar neutrality is a column of ones in $B$, beta neutrality a column of market betas, and sector neutrality a column of dummies.
- Scaling does not affect neutrality, so the desk scales the residual to a gross exposure of 100. With a ones column, that means 50 long and 50 short.
- Projection can give large weight to a name with a small forecast, and can flip a name's sign, because the hedge is spread across every name with loadings.
- Nearly collinear columns, such as a ones column next to betas that are all close to 1, make $B^{\top}B$ nearly singular. Then small errors in the loadings move the hedge a long way.

**Evidence.** Theoretical model: the projection and its optimality are exact results; the forecasts, loadings and variances are synthetic.""",
        "case": r"""The Cedar desk forecasts total returns, in percent over the next month, for five names: the banks B1 and B2 and the miners M1, M2 and M3. The forecasts are $\alpha=(1.8,-1.2,0.6,-0.9,0.4)$. $B$ has three columns: ones, for dollar neutrality; market betas $(1.2,0.8,1.0,1.1,0.9)$; and a bank dummy $(1,1,0,0,0)$.

**Step 1: the normal equations.** The worksheet forms
$$B^{\top}B=\begin{pmatrix}5&5&2\\5&5.10&2\\2&2&2\end{pmatrix},\qquad B^{\top}\alpha=(0.70,\ 1.17,\ 0.60).$$
The cofactor inverse divides by its determinant, 0.6000. Its condition number, the ratio of its largest to its smallest eigenvalue, is 220.8, because betas close to 1 make the ones and beta columns nearly collinear.

**Step 2: regress the forecast on the factors.** The cofactor inverse gives the coefficients $(B^{\top}B)^{-1}B^{\top}\alpha=(-4.6667,\ 4.7000,\ 0.2667)$. The large, opposite coefficients on ones and beta are the collinearity at work. The residual, the forecast minus its fitted value, is
$$(0.5600,\ -0.5600,\ 0.5667,\ -1.4033,\ 0.8367).$$

**Step 3: scale and check.** The residual's gross is 3.9267, so multiplying by 100/3.9267 gives
$$w=(14.26,\ -14.26,\ 14.43,\ -35.74,\ 21.31).$$
The worksheet confirms $B^{\top}w=0$ to six decimals, with 50.00 long and 50.00 short. M3, whose forecast of 0.4 is the smallest in size, receives the largest long position, 21.31. The fitted beta slope is steep, 4.7000, so M3's low beta of 0.9 gives it a fitted value of −0.4367, and its residual, 0.8367, is about twice its forecast.

**Step 4: what neutrality costs.** The neutral book's expected return is $\alpha^{\top}w/100=0.9213$ points per 100 gross. Scaling the raw forecasts to a gross of 100 instead gives 1.2265 points, but that naive book carries a dollar exposure of 14.29, a beta exposure of 23.88 and a bank exposure of 12.24. Neutrality keeps 75.1% of the naive expected return; the rest was the forecast reward for a net long, high-beta, long-bank tilt, which the desk chose not to hold. In squared-norm terms, $\|(I_N-P_B)\alpha\|^2/\|\alpha\|^2$ is 60.2%.

**Step 5: unequal specific risk.** With specific variances $D=\operatorname{diag}(4,4,9,9,1)$, the GLS weights become $(16.48,\ -16.48,\ -1.14,\ -32.38,\ 33.52)$, still with zero exposures. Weight moves toward the low-variance M3, and M1's position turns short although its forecast is positive.""",
        "workflow": r"""**Tools.** The GLS formula takes a few lines of numpy (numpy 2.5). The function below reproduces Step 3 with `D = np.eye(5)` and Step 5 with `D = np.diag([4.0, 4.0, 9.0, 9.0, 1.0])`:

```python
import numpy as np

def neutral_weights(alpha, B, D, gross=100.0):
    # Maximise alpha'w - (gamma/2) w'Dw subject to B'w = 0, then scale to a gross exposure.
    Di_a = np.linalg.solve(D, alpha)
    Di_B = np.linalg.solve(D, B)
    eta = np.linalg.solve(B.T @ Di_B, B.T @ Di_a)
    w = Di_a - Di_B @ eta
    return gross * w / np.abs(w).sum()

alpha = np.array([1.8, -1.2, 0.6, -0.9, 0.4])
B = np.column_stack([np.ones(5), [1.2, 0.8, 1.0, 1.1, 0.9], [1, 1, 0, 0, 0]])
w = neutral_weights(alpha, B, np.eye(5))
print(w.round(2), B.T @ w, np.linalg.cond(B.T @ B))
```

Position limits, a borrow list or a turnover penalty turn this into a quadratic program with linear constraints. A convex solver such as cvxpy handles it, at the price of losing the closed form and its diagnostics.

**Diagnostics.**
- Report $B^{\top}w$ after every rebalance and between rebalances. Weights drift with prices, so neutrality holds exactly only on the day it is imposed.
- Report the conditioning of $B^{\top}B$, for example with `np.linalg.cond`. A large value warns that loading errors will move the hedge.
- Perturb each loading by its standard error and recompute $w$ and the true exposures. A book whose exposures swing with one beta is neutral only on paper.
- List the names whose sign the projection flipped, and the share of the signal kept. A desk that keeps 60% of its signal's squared norm should know what the other 40% was.
- Check concentration. Here M2 carries 35.74 of 100 gross: its residual of −1.4033 combines its own forecast of −0.9 with a further −0.5033 of hedge for the other positions.

**When the model fails.** Neutral to the modelled factors is not neutral to the true ones. Suppose B1's true beta is 1.5, not 1.2. The book still shows zero modelled exposure, but its true beta exposure is $\sum_i w_i\beta_i^{\text{true}}=0.3\times14.26=4.28$ per 100 gross. A 10% market fall then costs 0.428 points, nearly half of the 0.9213 points the book expects to earn in a month. Correcting the beta and projecting again moves the book to $(9.10,-9.10,18.10,-40.90,22.80)$: the B1 and B2 positions shrink by more than a third, and the M2 short grows. How far a corrected loading moves the hedge depends on the conditioning of $B^{\top}B$; here its condition number falls from 220.8 to 91.1. The same logic covers factors that are not in $B$ at all. Desks that use similar signals hold similar residual books, and when they unwind together, the residual becomes a common factor of its own (Lesson 42.6). A projection cannot hedge a factor it does not know about.

**What to report.** Give the columns of $B$ and where each loading came from, the scaling rule, the weights, $B^{\top}w$ at construction and at the latest prices, the conditioning of $B^{\top}B$, the share of the signal kept, and the exposures under perturbed loadings. Quanta's `/research` backtester trades one asset, long or cash, so a long–short neutral book runs in the worksheet or on your own computer.""",
        "formula": '\\max_w\\ \\alpha^{\\top}w-\\frac{\\gamma}{2}w^{\\top}Dw\\ \\ \\text{s.t.}\\ B^{\\top}w=0\\ \\ \\Longrightarrow\\ \\ w\\propto D^{-1}\\big(\\alpha-B(B^{\\top}D^{-1}B)^{-1}B^{\\top}D^{-1}\\alpha\\big)\\ \\overset{D\\propto I}{=}\\ \\big(I_N-B(B^{\\top}B)^{-1}B^{\\top}\\big)\\alpha',
        "language": 'python',
        "code": r"""import numpy as np
from math import sqrt

# Cedar desk: five names (B1, B2, M1, M2, M3), expected returns in percent.
alpha = np.array([1.8, -1.2, 0.6, -0.9, 0.4])
ones = np.array([1.0, 1.0, 1.0, 1.0, 1.0])
beta = np.array([1.2, 0.8, 1.0, 1.1, 0.9])
bank = np.array([1.0, 1.0, 0.0, 0.0, 0.0])

def det3(a):
    return a[0] * (a[4] * a[8] - a[5] * a[7]) - a[1] * (a[3] * a[8] - a[5] * a[6]) + a[2] * (a[3] * a[7] - a[4] * a[6])

# Inverse by cofactors (adjugate over determinant).
def inv3(a):
    d = det3(a)
    return [(a[4] * a[8] - a[5] * a[7]) / d, (a[2] * a[7] - a[1] * a[8]) / d, (a[1] * a[5] - a[2] * a[4]) / d,
            (a[5] * a[6] - a[3] * a[8]) / d, (a[0] * a[8] - a[2] * a[6]) / d, (a[2] * a[3] - a[0] * a[5]) / d,
            (a[3] * a[7] - a[4] * a[6]) / d, (a[1] * a[6] - a[0] * a[7]) / d, (a[0] * a[4] - a[1] * a[3]) / d]

def mv(a, v):
    return [a[0] * v[0] + a[1] * v[1] + a[2] * v[2], a[3] * v[0] + a[4] * v[1] + a[5] * v[2],
            a[6] * v[0] + a[7] * v[1] + a[8] * v[2]]

# Largest eigenvalue of a symmetric 3x3 matrix by power iteration (Rayleigh quotient).
def top_eig(a):
    v = [1.0, 1.0, 1.0]
    for i in range(100):
        u = mv(a, v)
        n = sqrt(u[0] * u[0] + u[1] * u[1] + u[2] * u[2])
        v = [u[0] / n, u[1] / n, u[2] / n]
    u = mv(a, v)
    return v[0] * u[0] + v[1] * u[1] + v[2] * u[2]

def exposures(w):
    return [sum(w * ones), sum(w * beta), sum(w * bank)]

def normal_matrix(bt):
    return [sum(ones * ones), sum(ones * bt), sum(ones * bank),
            sum(bt * ones), sum(bt * bt), sum(bt * bank),
            sum(bank * ones), sum(bank * bt), sum(bank * bank)]

# Step 1: B'B and B'alpha, columns (ones, beta, bank dummy).
btb = normal_matrix(beta)
bta = exposures(alpha)
print("B'B diagonal:", btb[0], f"{btb[4]:.2f}", btb[8])
print("Determinant of B'B:", f"{det3(btb):.4f}")
print("Condition number of B'B (largest over smallest eigenvalue):", f"{top_eig(btb) * top_eig(inv3(btb)):.1f}")
print("B'alpha (dollar, beta, bank):", f"{bta[0]:.2f}", f"{bta[1]:.2f}", f"{bta[2]:.2f}")

# Step 2: regression of alpha on B; the residual is the neutral direction.
c = mv(inv3(btb), bta)
print("Coefficient on ones:", f"{c[0]:.4f}")
print("Coefficient on beta:", f"{c[1]:.4f}")
print("Coefficient on bank dummy:", f"{c[2]:.4f}")
res = alpha - c[0] * ones - c[1] * beta - c[2] * bank
print("Residual B1:", f"{res[0]:.4f}")
print("Residual B2:", f"{res[1]:.4f}")
print("Residual M1:", f"{res[2]:.4f}")
print("Residual M2:", f"{res[3]:.4f}")
print("Residual M3:", f"{res[4]:.4f}")
print("Fitted value M3:", f"{alpha[4] - res[4]:.4f}")
print("Fitted value M2:", f"{alpha[3] - res[3]:.4f}")

# Step 3: scale to a gross of 100 and check neutrality.
gross = sum(np.abs(res))
w = res * 100 / gross
print("Residual gross:", f"{gross:.4f}")
print("Weight B1:", f"{w[0]:.2f}")
print("Weight B2:", f"{w[1]:.2f}")
print("Weight M1:", f"{w[2]:.2f}")
print("Weight M2:", f"{w[3]:.2f}")
print("Weight M3:", f"{w[4]:.2f}")
e = exposures(w)
print("Exposures B'w (dollar, beta, bank):", f"{abs(e[0]):.6f}", f"{abs(e[1]):.6f}", f"{abs(e[2]):.6f}")
print("Long side:", f"{sum(np.where(w > 0, w, 0.0)):.2f}")
print("Short side:", f"{sum(np.where(w < 0, w, 0.0)):.2f}")
print("Expected return of the neutral book per 100 gross:", f"{sum(alpha * w) / 100:.4f}")

# Comparison: the raw signal scaled to gross 100.
wn = alpha * 100 / sum(np.abs(alpha))
en = exposures(wn)
print("Naive book dollar exposure:", f"{en[0]:.2f}")
print("Naive book beta exposure:", f"{en[1]:.2f}")
print("Naive book bank exposure:", f"{en[2]:.2f}")
print("Expected return of the naive book per 100 gross:", f"{sum(alpha * wn) / 100:.4f}")

print("Return kept by neutrality (percent of naive):", f"{sum(alpha * w) / sum(alpha * wn) * 100:.1f}")
print("Share of squared signal norm kept, |(I-P)alpha|^2 / |alpha|^2 (percent):", f"{sum(res * res) / sum(alpha * alpha) * 100:.1f}")

# Step 5: general D, specific variances (4, 4, 9, 9, 1); w is D^-1 (alpha - B eta).
dinv = np.array([0.25, 0.25, 1.0 / 9, 1.0 / 9, 1.0])
btdb = [sum(ones * ones * dinv), sum(ones * beta * dinv), sum(ones * bank * dinv),
        sum(beta * ones * dinv), sum(beta * beta * dinv), sum(beta * bank * dinv),
        sum(bank * ones * dinv), sum(bank * beta * dinv), sum(bank * bank * dinv)]
eta = mv(inv3(btdb), [sum(ones * alpha * dinv), sum(beta * alpha * dinv), sum(bank * alpha * dinv)])
wd = dinv * (alpha - eta[0] * ones - eta[1] * beta - eta[2] * bank)
wd = wd * 100 / sum(np.abs(wd))
print("GLS weight B1:", f"{wd[0]:.2f}")
print("GLS weight B2:", f"{wd[1]:.2f}")
print("GLS weight M1:", f"{wd[2]:.2f}")
print("GLS weight M2:", f"{wd[3]:.2f}")
print("GLS weight M3:", f"{wd[4]:.2f}")
ed = exposures(wd)
print("GLS exposures (dollar, beta, bank):", f"{abs(ed[0]):.6f}", f"{abs(ed[1]):.6f}", f"{abs(ed[2]):.6f}")

# When the model fails: B1's true beta is 1.5, not 1.2.
true_beta = np.array([1.5, 0.8, 1.0, 1.1, 0.9])
tb = sum(w * true_beta)
print("True beta exposure of the 'neutral' book:", f"{tb:.2f}")
print("Loss on a 10% market fall per 100 gross:", f"{tb * 0.10:.3f}")

# Re-hedge with the corrected beta: how far does the neutral book move?
btb2 = normal_matrix(true_beta)
c2 = mv(inv3(btb2), [sum(alpha), sum(true_beta * alpha), sum(bank * alpha)])
res2 = alpha - c2[0] * ones - c2[1] * true_beta - c2[2] * bank
w2 = res2 * 100 / sum(np.abs(res2))
print("Determinant of B'B with the corrected beta:", f"{det3(btb2):.4f}")
print("Condition number of B'B with the corrected beta:", f"{top_eig(btb2) * top_eig(inv3(btb2)):.1f}")
print("Re-hedged weight B1:", f"{w2[0]:.2f}")
print("Re-hedged weight B2:", f"{w2[1]:.2f}")
print("Re-hedged weight M1:", f"{w2[2]:.2f}")
print("Re-hedged weight M2:", f"{w2[3]:.2f}")
print("Re-hedged weight M3:", f"{w2[4]:.2f}")""",
        "expected": None,
        "task": "The desk's new forecasts are α = (0.9, 0.3, −1.5, 0.6, −0.2) for B1, B2, M1, M2 and M3, with the same three columns of B (ones, betas 1.2, 0.8, 1.0, 1.1, 0.9, and the bank dummy). Compute B'α, the regression coefficients, the residual, the weights scaled to a gross of 100, and the long and short totals; confirm that the exposures are zero. Compare the neutral book's expected return per 100 gross with the naive book's, and give the naive book's three exposures. Explain why B1 ends up short although its forecast is positive. Finally, if M2's true beta is 0.8 rather than 1.1, what is the book's true beta exposure?",
        "solution": "B'α = (0.10, 0.30, 1.20). With the same inverse of B'B (determinant 0.6000), the coefficients are (−2.3667, 2.0000, 0.9667), and the residual is (−0.1000, 0.1000, −1.1333, 0.7667, 0.3667), with gross 2.4667. Scaling by 100/2.4667 gives w = (−4.05, 4.05, −45.95, 31.08, 14.86): 50.00 long and 50.00 short, with B'w = 0. The neutral book expects 0.8216 points per 100 gross; the naive book (forecasts scaled to gross 100) expects 1.0143 but carries a dollar exposure of 2.86, a beta exposure of 8.57 and a bank exposure of 34.29. B1 ends up short because the factors explain more than its whole forecast: its fitted value is −2.3667 + 2.0000 × 1.2 + 0.9667 = 1.0000, above its forecast of 0.9. Both banks have positive forecasts, which the bank dummy treats as a sector bet, and B1's higher beta claims another part, so relative to its factor-implied value B1 is expected to lag by 0.1. If M2's true beta is 0.8, the true beta exposure is 31.08 × (0.8 − 1.1) = −9.32 per 100 gross: a 10% market fall would gain about 0.93 points and a 10% rally would lose about as much, a bet the book was built not to hold.",
        "questions": [
            ('A desk neutralises only the dollar exposure of three forecasts, α = (2, 0, −0.5), so B is a single column of ones. What are the neutral weights scaled to a gross of 100?', '(50.0, −16.7, −33.3)', '(80.0, 0.0, −20.0)', '(50.0, −25.0, −25.0)', 'Projecting on a ones column subtracts the mean, 0.5, giving (1.5, −0.5, −1.0) with gross 3, so the weights are (50.0, −16.7, −33.3). The set (80.0, 0.0, −20.0) scales the raw forecasts and is 60 net long. The set (50.0, −25.0, −25.0) is dollar neutral, but it splits the short side equally instead of in proportion to the residual forecasts, so it gives up expected return.'),
            ('A desk forms its book as w ∝ (I − P_B)α, the least-squares residual of its forecasts on the factor loadings B. Which statement about this book is correct?', "Among books with B'w = 0 and the same Euclidean size, it has the highest α'w", "It keeps every name's sign from α and removes all factor exposure from the book", 'It also fully hedges factors outside B, as long as they are correlated with the columns', "The projection is the solution of max α'w − (γ/2)w'w subject to B'w = 0, and α'(I − P_B)α = ‖(I − P_B)α‖², so no neutral book of the same size keeps more expected return. Signs can flip, because the hedge is spread across all names with loadings. A factor outside B is hedged only to the extent that it lies in the span of B, which the desk cannot check without modelling it."),
            ("A book is built to zero modelled beta. Name A holds +20 per 100 gross, and its true beta is 0.4 higher than modelled; name B holds −10, and its true beta is 0.2 lower than modelled. All other betas are right. What is the book's true beta exposure per 100 gross?", '+10.0', '+6.0', '0.0', "The true exposure is the modelled exposure, zero, plus Σ wᵢ × (beta errorᵢ) = 20 × 0.4 + (−10) × (−0.2) = 8 + 2 = +10.0. The value +6.0 drops the sign of B's beta error and computes 8 − 2. The value 0.0 trusts the modelled neutrality, which holds only for the modelled betas."),
            ('In the GLS form w ∝ D⁻¹(α − Bη) with diagonal specific variances, two names have the same bracketed residual of 0.5, but their specific variances are 1 and 4. What is the ratio of their weights?', '4 to 1, toward the lower variance', '2 to 1, toward the lower variance', '1 to 1, since the residuals match', "Each weight is the bracketed residual divided by the name's specific variance: 0.5/1 = 0.5 and 0.5/4 = 0.125, a ratio of 4 to 1 toward the lower-variance name. A ratio of 2 to 1 would divide by standard deviations, which is not what the first-order condition gives. Equal weights would ignore D, which is the special case D ∝ I."),
        ],
        "references": [
            ('Ross 1976 · The arbitrage theory of capital asset pricing', 'https://doi.org/10.1016/0022-0531(76)90046-6'),
            ('Daniel, Mota, Rottke and Santos 2020 · The cross-section of risk and returns', 'https://doi.org/10.1093/rfs/hhaa021'),
            ('Blitz, Huij and Martens 2011 · Residual momentum', 'https://doi.org/10.1016/j.jempfin.2011.01.003'),
        ],
        "terms": [
            ('Factor-neutral portfolio', 'A set of long and short positions whose exposure to every modelled factor, the vector Bᵀw, is zero. It is neutral only to the factors and loadings in the model.'),
            ('Projection residual', 'The part of a forecast vector left after a least-squares regression on the factor loadings, (I − P_B)α. Used as weights, it gives the neutral book with the most expected return for its size.'),
            ('Gross exposure', 'The sum of the absolute sizes of all positions, long plus short. Scaling a book to a gross of 100 makes books and their exposures comparable.'),
        ],
    },
    {
        "id": '42.5',
        "part": 2,
        "title": 'Execution-aware arbitrage: spread, square-root impact, borrow and capacity',
        "objective": "Write a stat-arb book's annual net P&L as a function of its size, solve for the profit-maximising and break-even sizes, and show how borrow fees, recalls and liquidity change capacity.",
        "principle": r"""Lessons 4.20, 4.27 and 5.43 priced the two legs of a pair, stated turnover conventions and stressed capacity. This lesson puts the three costs of a stat-arb book, spread and fees, market impact and borrow, into one profit function of book size, and solves for the size that maximises profit.

**The cost model.** Let $A$ be the gross exposure of the book, half long and half short, spread equally over $n$ names. The strategy earns gross alpha $\alpha$ per year on $A$. Its one-way turnover $\tau$ follows Lesson 4.27: half the sum of absolute weight changes over a year. Replacing the whole book once sells $A/n$ of every old position and buys $A/n$ of every new one, so each unit of one-way turnover is two trades of $A/n$ per name, and the book trades twice $\tau A$ a year. Counting it as $\tau A$ is the factor-of-two error that Lesson 4.27 warns about. Each trade pays a half-spread plus fees $f$, as a fraction of the amount traded, and a market-impact cost. For that cost, use the square-root form
$$\text{cost per trade}=Y\sigma\sqrt{Q/V},$$
where $Q$ is the trade size, $V$ the average daily volume in the same currency, $\sigma$ the daily volatility and $Y$ a constant of order one. Tóth et al. (2011) document that the impact of large metaorders grows roughly with the square root of their size, and explain it by liquidity that is thin close to the current price. Lesson 29.4 states the law for the peak impact of a completed metaorder. Here $Y$ is fitted to execution cost, the average shortfall of the fills against the arrival price, so the formula is already a cost per unit traded. If $Y$ were fitted to peak impact, an order executed at a constant rate would cost on average two thirds of its peak, because the mean of $\sqrt{q}$ over the execution is two thirds of $\sqrt{Q}$. The model charges the cost on every trade, as if each rebalance were executed within a day with no netting between trades. The short side also pays an annual borrow fee $b$ on $A/2$. The annual net P&L is then
$$\Pi(A)=kA-hA^{3/2},\qquad k=\alpha-2\tau f-\frac{b}{2},\qquad h=2\tau\,Y\sigma\sqrt{\frac{1}{nV}}.$$
Spread, fees and borrow scale with $A$. Impact grows faster, because the cost rate of each trade rises with its size.

**Capacity.** $\Pi$ is concave in $A$. The first-order condition $k=\tfrac32h\sqrt{A}$ gives the profit-maximising size, and $\Pi=0$ gives the break-even size:
$$A^{*}=\Big(\frac{2k}{3h}\Big)^2,\qquad A_0=\Big(\frac{k}{h}\Big)^2=\frac94A^{*}.$$
At $A^{*}$, $h\sqrt{A^{*}}=2k/3$, so the net return on the book is exactly $k/3$. A desk that runs the profit-maximising size gives up two thirds of its linear edge to impact. Three scaling rules follow:
- $A^{*}$ grows with the square of the linear edge $k$, so anything that eats into $k$, such as a borrow fee, shrinks capacity more than proportionally.
- $A^{*}$ is proportional to $nV$, the total daily liquidity of the names traded.
- Holding $k$ fixed, $A^{*}$ falls with the square of turnover and with the square of volatility.

The return-maximising size is zero. The profit-maximising size is where the marginal dollar adds nothing.

**Borrow and recalls.** Borrow is a market, not a constant. D'Avolio (2002) shows that most stocks are cheap to borrow while a minority are "specials" with much higher fees, and that lenders can recall their loans. Muravyev, Pearson and Pollet (2025) find that short-sale costs eliminate, on average, the abnormal returns of the published long–short anomalies they study. Novy-Marx and Velikov (2016) find that trading costs erase the profits of most high-turnover anomalies. A recall does not raise a cost: it removes the hedge leg, and the book stays directional until it finds a new lender or closes the long side.

**Evidence.** Theoretical cost model: the functional forms are standard, but every parameter below is assumed, not calibrated to a market.""",
        "case": r"""The Cedar book earns an assumed gross alpha of 9% a year on its gross exposure. Its one-way turnover, in Lesson 4.27's convention, is 24 a year, so it trades 48 times its gross exposure a year. Each trade costs 5 basis points in half-spread and fees. The impact constant is $Y=0.5$, fitted to execution cost; each of the 20 names has daily volatility of 2% and an average daily volume of USD 5 million; and borrow costs 1.5% a year on the short half.

**Step 1: the linear edge.** Spread and fees cost 48 × 5 bp, or 2.40% a year, and borrow costs 1.5% × 0.5, or 0.75% a year. That leaves $k=9\%-2.40\%-0.75\%=5.85\%$.

**Step 2: the impact coefficient.** $h=48\times0.5\times0.02\times\sqrt{1/(20\times5{,}000{,}000)}=4.8000\times10^{-5}$ per root dollar.

**Step 3: three book sizes.**
- **USD 250,000.** Each trade is USD 12,500 per name, 0.25% of daily volume, at a cost of 0.5 × 2% × √0.0025 = 5.00 bp. Impact costs USD 6,000 a year and the net P&L is USD 8,625, a net return of 3.450%.
- **USD 1 million.** Each trade is 1.00% of daily volume and costs 10.00 bp. Impact costs USD 48,000 a year and the net P&L is USD 10,500, or 1.050%.
- **USD 2 million.** Each trade is 2.00% of daily volume and costs 14.14 bp. Impact costs USD 135,765 a year, and the book loses USD 18,765, or −0.938%.

Doubling from 1 to 2 million turns a profit into a loss.

**Step 4: capacity.** The profit-maximising size is
$$A^{*}=\Big(\frac{2\times0.0585}{3\times4.8\times10^{-5}}\Big)^2=\text{USD }660{,}156,$$
where the net P&L is USD 12,873. That is a net return of 1.950%, exactly $k/3$. The break-even size is USD 1,485,352, which is 2.25 times $A^{*}$. Between them, each extra dollar still earns its linear edge but adds more than that in impact, so total profit falls while staying positive.

**Step 5: two convention errors.** Counting each unit of turnover as one trade of the book instead of two gives $k=7.05\%$, $h=2.4000\times10^{-5}$ and $A^{*}=$ USD 3,835,069, 5.81 times too large. Treating a peak-impact $Y$ as a cost errs the other way: the true cost is two thirds of the formula, and the true $A^{*}$ is USD 1,485,352.""",
        "workflow": r"""**Tools.** The model is a few lines of numpy and scipy (numpy 2.5, scipy 1.18). The recipe reproduces Step 4 and stresses the borrow fee:

```python
import numpy as np
from scipy import optimize

def net_pnl(A, alpha=0.09, turns=24, fee=5e-4, Y=0.5, sigma=0.02, adv=5e6, names=20, borrow=0.015):
    # turns: one-way turnover in Lesson 4.27's convention, so 2 * turns trades of A / names a year
    cost = Y * sigma * np.sqrt(A / names / adv)          # square-root cost per trade, as a fraction
    return A * (alpha - 2 * turns * (fee + cost) - borrow / 2)

for borrow in (0.015, 0.04, 0.08):                       # borrow stress
    best = optimize.minimize_scalar(lambda A: -net_pnl(A, borrow=borrow), bounds=(1e4, 5e6), method="bounded")
    print(borrow, round(best.x), round(-best.fun))
```

Replace the assumed $Y$ with one fitted to your own fills: regress each metaorder's execution shortfall against its arrival price on $\sigma\sqrt{Q/V}$ without an intercept, for example with `statsmodels.api.OLS`. If your estimate measures peak impact instead, multiply it by two thirds before using it as a cost. Use dated volumes and volatilities, not today's.

**Diagnostics.**
- Report participation at $A^{*}$. Here each trade is 0.66% of a name's daily volume. Check that your fills at that participation match the assumed impact.
- State which way each simplification biases capacity. Charging every trade in full ignores netting and crossing, which overstates cost. Executing within a day ignores slicing over several days, which also overstates it. Ignoring permanent impact that accumulates, and stressed liquidity, understates it.
- Stress $Y$, $\sigma$, volume and borrow one at a time. $A^{*}$ moves with the square of $k$ and inversely with the squares of $Y$ and $\sigma$, so a modest error moves capacity a lot.
- Check locates and fee history for each short name, and flag specials.

**When the model fails.** Suppose borrow on the short half jumps from 1.5% to 8%. The linear edge falls to $k=9\%-2.40\%-4.00\%=2.60\%$, and capacity falls with its square: $A^{*}=$ USD 130,401, down 80%, with a net P&L of only USD 1,130 and a break-even size of USD 293,403. A desk that stays at the old USD 660,156 now loses USD 8,582 a year. A recall is worse, because it removes the hedge rather than pricing it. If the whole short side is recalled at $A^{*}$, the desk holds USD 330,078 of unhedged longs. Assuming those longs have a market beta of 1, a 10% market fall costs USD 33,008, 2.56 times the year's expected net profit of USD 12,873. Depth also varies: when volume falls, $A^{*}$ falls in proportion, as the application below works through.

**What to report.** Give the decomposition of $k$, the inputs of $h$ and where each came from, $A^{*}$, $A_0$, the net return at $A^{*}$, participation per trade, a stress table for $Y$, $\sigma$, volume and borrow, and a plan for recalls. Quanta's `/research` backtester trades one asset, long or cash, and does not model borrow for a short leg, so run this analysis in the worksheet or on your own computer.""",
        "formula": '\\Pi(A)=\\Big(\\alpha-2\\tau f-\\frac{b}{2}\\Big)A-2\\tau Y\\sigma\\sqrt{\\frac{1}{nV}}\\,A^{3/2}=kA-hA^{3/2},\\qquad A^{*}=\\Big(\\frac{2k}{3h}\\Big)^2,\\qquad \\frac{\\Pi(A^{*})}{A^{*}}=\\frac{k}{3},\\qquad A_0=\\frac94A^{*}',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar book: gross exposure A (USD), half of it short, spread over 20 names.
alpha = 0.09          # gross alpha per year on A
turns = 24            # one-way turnover per year, Lesson 4.27 convention
fee = 0.0005          # half-spread plus fees per trade (5 bp)
Y = 0.5               # square-root constant, fitted to execution cost (assumed, not calibrated)
sigma = 0.02          # daily volatility of each name
adv = 5000000.0       # average daily volume per name, USD
names = 20
borrow = 0.015        # annual borrow fee on the short side
short_share = 0.5

# One unit of one-way turnover = two trades of A/names per name (sell old, buy new),
# so the book trades 2 * turns * A a year. Annual net P&L = k A - h A^1.5.
trades = 2 * turns
k = alpha - trades * fee - borrow * short_share
h = trades * Y * sigma * sqrt(1 / (names * adv))
print("Traded notional per year (multiple of A):", trades)
print("Spread and fee drag per year (percent):", f"{trades * fee * 100:.2f}")
print("Borrow drag per year (percent):", f"{borrow * short_share * 100:.2f}")
print("Linear net edge k (percent):", f"{k * 100:.2f}")
print("Impact coefficient h x 1e5:", f"{h * 100000:.4f}")

def net(A):
    return k * A - h * A * sqrt(A)

def report(A, label):
    part = A / names / adv
    imp = Y * sigma * sqrt(part)
    print(label, "participation per trade (percent of ADV):", f"{part * 100:.2f}")
    print(label, "impact per trade (bp):", f"{imp * 10000:.2f}")
    print(label, "annual impact cost (USD):", f"{trades * A * imp:.0f}")
    print(label, "annual net P&L (USD):", f"{net(A):.0f}")
    print(label, "net return (percent):", f"{net(A) / A * 100:.3f}")

report(250000.0, "A = 0.25m")
report(1000000.0, "A = 1m")
report(2000000.0, "A = 2m")

# Profit-maximizing size: k = 1.5 h sqrt(A*); break-even where k = h sqrt(A0).
a_star = (2 * k / (3 * h)) ** 2
a_zero = (k / h) ** 2
print("Profit-maximizing gross A* (USD):", f"{a_star:.0f}")
print("Net P&L at A* (USD):", f"{net(a_star):.0f}")
print("Net return at A* (percent):", f"{net(a_star) / a_star * 100:.3f}")
print("k / 3 (percent):", f"{k / 3 * 100:.3f}")
print("Break-even gross A0 (USD):", f"{a_zero:.0f}")
print("A0 / A*:", f"{a_zero / a_star:.2f}")
print("Participation per trade at A* (percent of ADV):", f"{a_star / names / adv * 100:.2f}")

# Convention checks: counting only `turns` trades a year, or fitting Y to peak impact.
k_half = alpha - turns * fee - borrow * short_share
h_half = turns * Y * sigma * sqrt(1 / (names * adv))
a_half = (2 * k_half / (3 * h_half)) ** 2
print("k with miscounted turnover (percent):", f"{k_half * 100:.2f}")
print("h x 1e5 with miscounted turnover:", f"{h_half * 100000:.4f}")
print("A* if turnover is miscounted as one trade per unit (USD):", f"{a_half:.0f}")
print("Ratio to the correct A*:", f"{a_half / a_star:.2f}")
a_peak = (2 * k / (3 * h * 2 / 3)) ** 2
print("A* if Y measured peak impact, cost two thirds of it (USD):", f"{a_peak:.0f}")

# When the model fails: the borrow fee jumps to 8%.
k8 = alpha - trades * fee - 0.08 * short_share
a8 = (2 * k8 / (3 * h)) ** 2
print("Borrow drag at 8% (percent):", f"{0.08 * short_share * 100:.2f}")
print("Linear net edge at 8% borrow (percent):", f"{k8 * 100:.2f}")
print("A* at 8% borrow (USD):", f"{a8:.0f}")
print("Fall in A* (percent):", f"{(1 - a8 / a_star) * 100:.0f}")
print("Net P&L at the new A* (USD):", f"{k8 * a8 - h * a8 * sqrt(a8):.0f}")
print("Net P&L at the old A* with 8% borrow (USD):", f"{k8 * a_star - h * a_star * sqrt(a_star):.0f}")
print("Break-even gross at 8% borrow (USD):", f"{(k8 / h) ** 2:.0f}")
# A recall of the whole short side leaves the long half unhedged (beta 1 assumed).
print("Long exposure left after a full recall at A* (USD):", f"{a_star * 0.5:.0f}")
print("Loss on a 10% market fall after the recall (USD):", f"{a_star * 0.5 * 0.10:.0f}")
print("Recall loss over the year's expected net P&L:", f"{a_star * 0.5 * 0.10 / net(a_star):.2f}")""",
        "expected": None,
        "task": "A second Cedar book earns an assumed gross alpha of 7% a year, has one-way turnover of 12 a year in Lesson 4.27's convention, and pays 4 bp per trade in spread and fees. Its 30 names have daily volatility of 1.5% and average daily volume of USD 8 million each; take Y = 0.6, fitted to execution cost, and a borrow fee of 2% on the short half. Compute k, h, the net P&L and net return at USD 10 million, the profit-maximising size A*, the net P&L and net return there, and the break-even size. Then let borrow jump to 6%: recompute A* and its P&L, and the P&L if the desk stays at the old A*. Explain why this book's capacity is so much larger than the worked example's, and what A* would be if the turnover were miscounted as 12 trades of the book a year.",
        "solution": "The book trades 2 × 12 = 24 times its gross exposure a year. Spread and fees cost 24 × 4 bp = 0.96% a year and borrow 2% × 0.5 = 1.00%, so k = 7% − 0.96% − 1.00% = 5.04%. h = 24 × 0.6 × 0.015 × √(1/(30 × 8,000,000)) = 1.3943 × 10⁻⁵. At USD 10 million each trade is 4.17% of daily volume with 18.37 bp of impact cost; impact costs USD 440,908 a year and the net P&L is USD 63,092, or 0.631%. A* = (2 × 0.0504/(3 × 1.3943 × 10⁻⁵))² = USD 5,807,407, where the net P&L is USD 97,564, a net return of 1.680% = k/3; the break-even size is USD 13,066,667 = 2.25 A*, so USD 10 million lies between the two. With 6% borrow, k = 3.04%, A* falls to USD 2,112,849 with a net P&L of USD 21,410, and staying at USD 5,807,407 loses USD 18,584 a year. Capacity is far larger because h is about 3.4 times smaller. Half the turnover, lower volatility and 2.4 times the total daily volume (30 × 8 million against 20 × 5 million) would on their own shrink h by 2 × (2.0/1.5) × √2.4 = 4.13 times; the higher Y, 0.6 against 0.5, offsets part of that and leaves 3.44 times. Since A* scales with (k/h)², a smaller h raises capacity with its square, even though this book's k is lower. Miscounting the turnover as 12 trades of the book a year would give A* = USD 27,865,021, 4.80 times the correct value.",
        "questions": [
            ('Under square-root impact with Y = 0.6, a name with daily volatility of 2.5% is traded in a size equal to 4% of its average daily volume. What is the impact cost of the trade, in basis points of the amount traded?', '30 bp', '6 bp', '50 bp', 'Impact = Yσ√(Q/V) = 0.6 × 0.025 × √0.04 = 0.6 × 0.025 × 0.2 = 0.003, or 30 bp. The figure 6 bp uses the participation rate itself instead of its square root, a linear impact model that understates the cost of a trade this size. The figure 50 bp drops the constant Y and computes 0.025 × 0.2.'),
            ("A book's annual net P&L is kA − hA^(3/2), where k is the linear edge after spread, fees and borrow. At the profit-maximising size A*, what is the net return on the book, Π(A*)/A*?", 'One third of k', 'One half of k', 'Two thirds of k', 'The first-order condition k = (3/2)h√A* gives h√A* = 2k/3, so Π(A*)/A* = k − h√A* = k − 2k/3 = k/3. Two thirds of k is the share lost to impact, not the share kept. One half of k would hold if impact grew with A² instead of A^(3/2), a linear-impact model.'),
            ("A book's gross alpha is 6% a year, its trading costs are 1.5% a year, and borrow costs 1% a year on the short half, so k = 4%. If the borrow fee jumps to 5%, by what factor does the profit-maximising size A* change, all else equal?", 'It falls to a quarter', 'It falls to a half', 'It does not change', 'The new edge is k = 6% − 1.5% − 5% × 0.5 = 2%, half the old 4%. Since A* = (2k/3h)², capacity falls with the square of k, to (2/4)² = 1/4 of its old value. A fall to one half would treat capacity as linear in k. Borrow is charged per dollar of book, like gross alpha, but it reduces k, and impact does not fall to compensate, so A* does change.'),
            ('Average daily volume halves in every name the book trades, and nothing else changes. Under the square-root cost model, how does the profit-maximising size A* change?', 'It halves', 'It falls by 29%', 'It falls by 75%', 'h is proportional to 1/√V, so halving V multiplies h by √2, and A* = (2k/3h)² is multiplied by 1/2: capacity is proportional to total daily volume. A fall of 29% (to 1/√2) would hold if A* scaled with √V, which confuses the impact per trade with capacity. A fall of 75% would treat A* as proportional to V².'),
        ],
        "references": [
            ('Tóth et al. 2011 · Anomalous price impact and the critical nature of liquidity in financial markets', 'https://doi.org/10.1103/physrevx.1.021006'),
            ("D'Avolio 2002 · The market for borrowing stock", 'https://doi.org/10.1016/s0304-405x(02)00206-4'),
            ('Novy-Marx and Velikov 2016 · A taxonomy of anomalies and their trading costs', 'https://doi.org/10.1093/rfs/hhv063'),
            ('Muravyev, Pearson and Pollet 2025 · Anomalies and their short-sale costs', 'https://doi.org/10.1111/jofi.13501'),
        ],
        "terms": [
            ('Square-root impact law', 'The empirical regularity that the price impact of a large order grows roughly with the square root of its size relative to daily volume, scaled by volatility: impact ≈ Yσ√(Q/V).'),
            ('Capacity', 'The book size beyond which adding capital lowers total profit, A* = (2k/3h)² in this model. Profit falls to zero at 2.25 times that size.'),
            ('Recall', "A lender's demand that borrowed shares be returned. The short seller must buy them back or find another lender, and until then the book has lost its hedge."),
        ],
    },
    {
        "id": '42.6',
        "part": 2,
        "title": 'Regime breaks in spreads: break searches, CUSUM monitors, stops and deleveraging',
        "objective": 'Date a mean shift in a spread with an SSR search, monitor it in real time with a CUSUM, decide what the monitor may do to a trade, and compute the forced selling that leverage adds after a break.',
        "principle": r"""Lesson 4.21 separated a trading stop from model re-estimation and showed a spread gapping through a stop. Lesson 3.37 tested a known break date with a Chow test and explained why searching over dates changes the critical values. This lesson turns both into a monitoring and risk system for spreads: detect a shift early, decide what the detector is allowed to do, and see why leverage turns a spread's break into forced trading.

**Breaks in a cointegrating relation.** A spread $s_t=y_t-\beta x_t$ can stop reverting because its mean shifts, its hedge ratio changes, or the relation ends. Gregory and Hansen (1996) test the null of no cointegration against cointegration with one regime shift at an unknown date. They fit the cointegrating regression with a level shift, or a level and slope shift, at each candidate date, compute an ADF-type statistic on each residual series, and take the smallest. Because the date is searched, their critical values are more negative than Engle–Granger's. Two readings matter. Rejecting their null says the series are cointegrated once a shift is allowed, not that a shift happened. And the search uses the whole sample, so it dates a break only in hindsight.

**A simpler search, and what it is not.** The worksheet runs a sum-of-squared-residuals (SSR) search for one shift in the mean of the z-score series. For each split $b$ it fits one mean before and one after, and it picks the $b$ with the smallest
$$\mathrm{SSR}(b)=\sum_{t\le b}\big(z_t-\bar z_{1:b}\big)^2+\sum_{t>b}\big(z_t-\bar z_{b+1:T}\big)^2.$$
This is the least-squares estimator of a mean-shift date. It is not the Gregory–Hansen test. It does not test cointegration, it takes the hedge ratio as given, and its minimum has no p-value unless it is compared with critical values for a searched break.

**Monitoring in real time: CUSUM.** A desk needs an alarm that uses only past data. The one-sided cumulative sum
$$S_t=\max\big(0,\ S_{t-1}+z_t-k\big),\qquad S_0=0,\qquad \text{alarm when } S_t>h,$$
accumulates evidence that the mean of $z$ has risen above $k$. With $z$ standardised, $k=0.5$ is tuned to a shift of one standard deviation. The threshold $h$ trades false alarms against delay: a low $h$ fires often on noise, and a high $h$ fires late after a real shift. Standard tables for that trade-off assume independent observations, but the z-scores of a mean-reverting spread are autocorrelated by construction, so calibrate $h$ by simulating the fitted spread model.

**Exits a monitor cannot replace.**
- A time stop closes a trade that has not reverted within a set multiple of its half-life (Lesson 42.2).
- A loss stop limits the loss on one trade, though a gap can carry the price through it, and on a spread that does revert it sells at the widest point.
- A gross limit caps total exposure across spreads.

None of these proves the model wrong. An alarm should trigger review and re-estimation, while stops bound the risk until that review is done.

**Leverage and forced selling.** With equity $E$ and gross exposure $G$, leverage is $L=G/E$. Suppose an adverse move of $x$ costs $xG$ and hits both sides equally, longs falling and shorts rising by the same amount, so that the gross itself is unchanged. Restoring $L$ then means cutting the gross to $L(E-xG)$, a cut of $LxG$: leverage times the loss. For a net-long book, whose loss also shrinks the gross, the cut is $(L-1)$ times the loss. The cut sells longs and buys back shorts in the market that has just moved against the book, and that trading can move it further. Shleifer and Vishny (1997) explain why this matters for arbitrage in general: arbitrageurs who manage other people's capital lose that capital when prices move against them, so they are forced to liquidate when the opportunity is largest. Khandani and Lo (2011) link the sharp losses of quantitative long/short equity strategies in August 2007 to the rapid unwinding of similar positions, to market-wide deleveraging and to a sudden withdrawal of market-making risk capital. Crowding turned each fund's spread risk into a common factor.

**Evidence.** Synthetic experiment: the z-scores, thresholds and balance sheet are fictional.""",
        "case": r"""The Cedar desk standardises the B1–M1 spread with its pre-sample mean and standard deviation and watches 16 daily z-scores: 0.2, −0.5, 0.8, −0.3, 0.4, −0.9, 0.6, 0.1, 1.2, 1.8, 1.5, 2.4, 2.1, 2.8, 3.0 and 2.6. Its rule shorts the spread when $z>2$. The CUSUM uses $k=0.5$ and $h=4$. Each day the monitor is checked before the entry rule, and an alarm blocks new entries and closes open trades.

**Step 1: the CUSUM.** $S$ stays at or near zero for eight days. It then reads 0.7, 2.0 and 3.0 after observations 9, 10 and 11. At observation 12 it reaches 3.0 + 2.4 − 0.5 = 4.9, above $h=4$, and the alarm fires.

**Step 2: the entry on the same day.** The entry rule also fires at observation 12, since $z=2.4>2$. Because the monitor is checked first, the alarm blocks the trade. A desk that checked the entry rule first would open the short at 2.4 and close it at once when the alarm fired, a round trip that pays costs for nothing. A desk with no monitor would stay short at 2.4 into a spread that reaches 3.0 at observation 15, a mark-to-market loss of 0.6 standard deviations, and still 0.2 at the last observation. The order of the checks is part of the strategy.

**Step 3: the break date in hindsight.** With no break, the SSR is 23.2575. The best single split comes after observation 8, with an SSR of 5.1950 and means of 0.050 before and 2.175 after. A split after observation 9 gives 5.2841, almost as good, so the data cannot place the break to within a day. The search also uses observations that arrived after the entry signal; at observation 12 a desk did not have this answer.

**Step 4: leverage.** The desk runs equity of 100 against a gross book of 600, leverage of 6. An adverse move of 3% on the gross book, with longs falling and shorts rising by equal amounts so that the gross stays at 600, costs 18.00, leaving equity of 82.00 and leverage of 7.317. Returning to 6 times requires a gross of 492.00, a cut of 108.00, six times the loss. If those forced trades move the spread a further 1% against the remaining book, again on both sides equally, the second round costs 4.92, equity falls to 77.08, and another 29.52 of gross must go: a total cut of 137.52.""",
        "workflow": r"""**Tools.** The SSR search and the CUSUM are a few lines of numpy. The harder part is calibrating $h$. The recipe below (numpy 2.5, scipy 1.18) simulates the median in-control run length, the time to a false alarm, for independent z-scores and for an AR(1) spread with $b=0.95$ and unit variance:

```python
import numpy as np
from scipy import signal

def median_run_length(b, h, k=0.5, paths=2000, horizon=5000, seed=0):
    rng = np.random.default_rng(seed)
    shocks = rng.normal(0.0, np.sqrt(1 - b**2), (paths, horizon))
    shocks[:, 0] = rng.normal(0.0, 1.0, paths)             # start from the stationary law
    z = signal.lfilter([1.0], [1.0, -b], shocks, axis=1)
    S, first = np.zeros(paths), np.full(paths, horizon)
    for t in range(horizon):
        S = np.maximum(0.0, S + z[:, t] - k)
        first = np.where((S > h) & (first == horizon), t + 1, first)
    return np.median(first)

for b in (0.0, 0.95):
    print(b, [median_run_length(b, h) for h in (4.0, 8.0)])
```

It prints a median of 235 observations at $h=4$ for independent data, but 56 for the AR(1). At $h=8$ the median for independent data lies beyond the 5,000-day horizon, while the AR(1) still raises a false alarm after a median of 88 days. For tests after the fact, statsmodels' `breaks_cusumolsresid(resid)` tests the stability of a fitted regression from its residuals. It is a test on a finished sample, not a real-time monitor.

**Diagnostics.**
- Calibrate $h$ on simulations of the fitted spread model, and report the false-alarm run length and the detection delay for a shift of the size you care about.
- Re-estimate the spread after every alarm, on data that end at the alarm. A break date found later with the full sample is not information you had.
- Fix the order of daily checks (monitor, stops, entries) and test it, since the same signals give different trades in different orders.
- Report leverage after stress: the loss on an adverse move of a few percent of gross, and the cut needed to restore the limit.

**When the model fails.** A threshold set on calm data fires either constantly or too late, and a stop can fire at the worst point. Run the same series with $h=8$. At observation 12, $S=4.9$ is below the threshold, so the desk shorts at 2.4. The alarm comes only at observation 14, with $S=8.8$, and the exit at 2.8 locks in a loss of 0.4 standard deviations, after more of the move. A desk that relies on a loss stop at 0.6 instead of a monitor exits at observation 15, at $z=3.0$, the widest point of the series; the next day the spread is back at 2.6. In the other direction, the simulation above shows that $h=4$ on an autocorrelated spread raises a false alarm after a median of 56 days, so a desk that lets every alarm close trades will close many good ones. The monitor's job is to trigger review. The size limits and the leverage arithmetic of Step 4 are what keep a break from becoming a forced sale.

**What to report.** Give the monitor's $k$ and $h$ with their simulated run lengths, the order of daily checks, every alarm with the action taken, break dates labelled as hindsight estimates, and the leverage stress. A spread book is long one leg and short another, so it cannot run in Quanta's `/research` backtester, which trades one asset, long or cash; use the worksheet or your own computer.""",
        "formula": 'S_t=\\max\\big(0,\\,S_{t-1}+z_t-k\\big),\\ \\ \\text{alarm if } S_t>h;\\qquad \\hat b=\\arg\\min_b\\Big[\\sum_{t\\le b}(z_t-\\bar z_{1:b})^2+\\sum_{t>b}(z_t-\\bar z_{b+1:T})^2\\Big];\\qquad \\Delta G=L\\,xG',
        "language": 'python',
        "code": r"""# Cedar spread z-scores (standardized with pre-sample mean and sd), 16 daily observations.
z = [0.2, -0.5, 0.8, -0.3, 0.4, -0.9, 0.6, 0.1, 1.2, 1.8, 1.5, 2.4, 2.1, 2.8, 3.0, 2.6]
n = len(z)
k = 0.5          # CUSUM allowance: half of a one-sd shift
entry = 2.0      # short the spread when z > 2

# Upper CUSUM S_t = max(0, S_{t-1} + z_t - k); returns [first alarm (1-based), S there].
def cusum(kk, h):
    S = 0.0
    first = 0
    s_first = 0.0
    for t in range(n):
        S = max(0.0, S + z[t] - kk)
        if S > h:
            if first == 0:
                first = t + 1
                s_first = S
    return [first, s_first]

def path_value(kk, t_end):
    S = 0.0
    for t in range(t_end):
        S = max(0.0, S + z[t] - kk)
    return S

print("CUSUM after observation 9:", f"{path_value(k, 9):.1f}")
print("CUSUM after observation 10:", f"{path_value(k, 10):.1f}")
print("CUSUM after observation 11:", f"{path_value(k, 11):.1f}")
a4 = cusum(k, 4.0)
print("Alarm with h = 4 at observation:", a4[0])
print("CUSUM at the h = 4 alarm:", f"{a4[1]:.1f}")

# First entry signal: z > 2.
first_entry = 0
for t in range(n):
    if z[t] > entry:
        if first_entry == 0:
            first_entry = t + 1
print("First entry signal at observation:", first_entry)
print("Spread z at entry:", z[first_entry - 1])

# The monitor is checked before the entry rule. h = 4 blocks the trade.
# With h = 8 the trade is entered and the alarm exits it later.
a8 = cusum(k, 8.0)
print("Alarm with h = 8 at observation:", a8[0])
print("CUSUM at the h = 8 alarm:", f"{a8[1]:.1f}")
loss8 = z[a8[0] - 1] - z[first_entry - 1]
print("Spread z at the h = 8 exit:", z[a8[0] - 1])
print("Loss on the short when h = 8 exits (z units):", f"{loss8:.1f}")
worst = 0.0
worst_t = 0
for t in range(first_entry, n):
    if z[t] - z[first_entry - 1] > worst:
        worst = z[t] - z[first_entry - 1]
        worst_t = t + 1
print("Worst mark-to-market loss without a monitor (z units):", f"{worst:.1f}")
print("Observation of the worst loss:", worst_t)
stop_t = 0
for t in range(first_entry, n):
    if z[t] - z[first_entry - 1] > 0.6 - 0.000001:
        if stop_t == 0:
            stop_t = t + 1
print("Loss stop at 0.6 fires at observation:", stop_t)
print("Spread z one observation after the stop:", z[stop_t])
print("Open loss at the last observation (z units):", f"{z[n - 1] - z[first_entry - 1]:.1f}")

# SSR mean-shift search: one break in the mean after observation b (not Gregory-Hansen).
def ssr_split(b):
    m1 = sum(z[0:b]) / b
    m2 = sum(z[b:n]) / (n - b)
    total = 0.0
    for t in range(n):
        if t < b:
            total += (z[t] - m1) * (z[t] - m1)
        else:
            total += (z[t] - m2) * (z[t] - m2)
    return total

best_b = 0
best_ssr = 1000000.0
for b in range(1, n):
    s = ssr_split(b)
    if s < best_ssr:
        best_ssr = s
        best_b = b
mean_all = sum(z) / n
ss0 = 0.0
for t in range(n):
    ss0 += (z[t] - mean_all) * (z[t] - mean_all)
print("SSR with no break:", f"{ss0:.4f}")
print("Best break after observation:", best_b)
print("SSR at the best break:", f"{best_ssr:.4f}")
print("SSR with the break after observation 9:", f"{ssr_split(9):.4f}")
print("Mean before the break:", f"{sum(z[0:best_b]) / best_b:.3f}")
print("Mean after the break:", f"{sum(z[best_b:n]) / (n - best_b):.3f}")

# Deleveraging: equity 100, gross 600 (6x); a 3% adverse move on the gross book.
equity = 100.0
gross = 600.0
lev = gross / equity
loss = 0.03 * gross
equity1 = equity - loss
gross1 = lev * equity1
print("Loss on the 3% adverse move:", f"{loss:.2f}")
print("Equity after the move:", f"{equity1:.2f}")
print("Leverage after the move:", f"{gross / equity1:.3f}")
print("Gross that restores 6x:", f"{gross1:.2f}")
print("Gross to cut (sell longs, buy back shorts):", f"{gross - gross1:.2f}")
# Second round: the forced trades move the spread a further 1% against the remaining book.
loss2 = 0.01 * gross1
equity2 = equity1 - loss2
gross2 = lev * equity2
print("Second-round loss:", f"{loss2:.2f}")
print("Equity after the second round:", f"{equity2:.2f}")
print("Further gross to cut:", f"{gross1 - gross2:.2f}")
print("Total gross cut:", f"{gross - gross2:.2f}")""",
        "expected": None,
        "task": 'Use the same 16 z-scores and the same entry rule (short when z > 2), but a CUSUM with k = 1.0 and h = 3, checked before the entry rule each day. Find the observation of the first alarm and the CUSUM value there, decide whether the trade is entered, and give its result if the alarm closes it. Then run the SSR mean-shift search using only the first 12 observations, the data a desk had on the entry day, and report the best break, its SSR and the two means. Finally, a book with equity 100 and gross 800 suffers an adverse move of 2.5% of gross that leaves its gross unchanged (longs fall and shorts rise by equal amounts): compute the cut that restores its leverage, and the further cut if the forced trades cost another 1% of the remaining gross. What does each number say about what the monitor can and cannot do?',
        "solution": 'With k = 1.0 the CUSUM stays at zero until observation 9 (0.2), then reads 1.0, 1.5 and 2.9 after observations 10, 11 and 12. At observation 12 it is below h = 3, so the trade is entered short at z = 2.4. At observation 13 it reaches 2.9 + 2.1 − 1.0 = 4.0 > 3, and the alarm closes the trade at z = 2.1, a gain of 0.3 standard deviations. That gain is luck of the path: the alarm fired on a day the spread happened to dip, while the shift in the mean was still under way. The SSR search on observations 1 to 12 already places the break after observation 8, with SSR 3.1275 and means of 0.050 before and 1.725 after (a split after observation 9 gives 3.9356). So on the entry day the data did point to a shift, though the search has no p-value and gives no warning before a break. For the book, the loss is 2.5% × 800 = 20, equity falls to 80 and leverage rises from 8 to 10; restoring 8 times needs a gross of 640, a cut of 160, eight times the loss. If those trades cost another 1% of 640, equity falls to 73.60, the target gross to 588.80, and a further 51.20 must be cut, 211.20 in all. The monitor can block or close single trades; only the leverage limit decides how much of the book must be sold into the move.',
        "questions": [
            ('An upper CUSUM uses k = 0.5 and h = 3 and starts at S = 0. The next four z-scores are 0.9, 1.4, 1.1 and 1.8. At which observation does the alarm first fire?', 'The 4th, at S = 3.2', 'The 3rd, at S = 3.4', 'None of the four', "S moves to max(0, 0 + 0.9 − 0.5) = 0.4, then 0.4 + 1.4 − 0.5 = 1.3, then 1.3 + 1.1 − 0.5 = 1.9, then 1.9 + 1.8 − 0.5 = 3.2 > 3, so the alarm fires at the 4th observation. The 3rd, at 3.4, sums the z-scores without subtracting the allowance k. 'None' compares each z − k with h separately instead of accumulating them."),
            ('A Gregory–Hansen test on a pair rejects its null hypothesis at 5%. What has the test established?', 'That the pair is cointegrated once one regime shift is allowed', 'That a structural break occurred at the date the search selected', 'That the hedge ratio is stable apart from a single level shift', 'The null is no cointegration and the alternative is cointegration with one shift at an unknown date, so a rejection supports cointegration allowing a shift. It does not show that a shift occurred: an ordinary cointegrated pair can also reject. The selected date comes from a search over the whole sample, and the model with a slope shift explicitly allows the hedge ratio to change.'),
            ('A book has equity of 50 and gross exposure of 400, leverage of 8. An adverse move costs 2% of the gross book and leaves the gross unchanged, longs falling and shorts rising by equal amounts. How much gross exposure must be cut to restore leverage of 8?', '64', '56', '8', 'The loss is 2% × 400 = 8, so equity falls to 42, and a leverage of 8 allows a gross of 8 × 42 = 336. The cut is 400 − 336 = 64, which is leverage times the loss, 8 × 8. The figure 8 is the loss itself. The figure 56 is (8 − 1) × 8, the cut for a book whose loss also reduces the gross, such as a long-only book; the stem rules that out.'),
            ('A desk sets its CUSUM threshold h from tables built for independent observations, but its spread z-scores follow an AR(1) with coefficient 0.95. What happens to the monitor?', 'False alarms arrive far sooner than the tables say', 'Alarms arrive later, since autocorrelation smooths z', 'Nothing changes, since each z-score has unit variance', 'With positive autocorrelation a deviation persists, so S keeps accumulating the same excursion and crosses h sooner. In a simulation with k = 0.5 and h = 4, the median time to a false alarm falls from 235 observations for independent data to 56 for the AR(1). Unit variance fixes the scale of each observation but not their dependence, which is what the tables assume away.'),
        ],
        "references": [
            ('Gregory and Hansen 1996 · Residual-based tests for cointegration in models with regime shifts', 'https://doi.org/10.1016/0304-4076(69)41685-7'),
            ('Khandani and Lo 2011 · What happened to the quants in August 2007? Evidence from factors and transactions data', 'https://doi.org/10.1016/j.finmar.2010.07.005'),
            ('Shleifer and Vishny 1997 · The limits of arbitrage', 'https://doi.org/10.1111/j.1540-6261.1997.tb03807.x'),
        ],
        "terms": [
            ('CUSUM', 'A cumulative-sum monitor, S_t = max(0, S_{t−1} + z_t − k), that raises an alarm when S exceeds h. It uses only past data, so it can run in real time.'),
            ('Break-date search', 'Estimating when a parameter changed by trying every candidate date and keeping the best fit. The answer uses the whole sample, so it is known only in hindsight, and its statistic needs critical values that allow for the search.'),
            ('Forced deleveraging', 'Cutting positions after a loss to bring leverage back to its limit. The cut equals leverage times the loss and is made in the market that has just moved against the book.'),
        ],
    },
    {
        "id": '42.7',
        "part": 2,
        "title": 'ETF arbitrage: creation and redemption, no-arbitrage bands and stale NAV',
        "objective": "Compute an ETF's NAV and its creation and redemption no-arbitrage band from basket quotes, fees and financing, price a creation trade, and recognise when a stale NAV turns an apparent premium into a loss.",
        "principle": r"""Lessons 42.1 to 42.4 traded statistical relations. An ETF offers a mechanical one: its shares are claims on a basket, and some participants can exchange one for the other. This lesson prices that exchange and shows when an apparent mispricing is not one.

**The primary market.** ETF shares trade on an exchange like a stock, but they are created and redeemed only in large blocks, called creation units, and only by authorised participants (APs). To create, an AP delivers the basket of holdings, or cash, to the fund and receives a creation unit of new shares; to redeem, it does the reverse. The SEC's adopting release for Rule 6c-11 (SEC 2019) describes this structure, and it requires ETFs that rely on the rule to publish their portfolio holdings and premium or discount information on their websites each business day. Everyone else trades shares in the secondary market at the quoted price.

**NAV and its estimates.** Net asset value (NAV) per share is the value of the holdings divided by the shares outstanding, struck once a day from closing prices. During the day, desks estimate it from the latest prices of the holdings, an intraday indicative value. Either number is only as current as the prices that go into it. The premium or discount is $P_{\text{ETF}}/\mathrm{NAV}-1$.

**Arbitrage bounds.** Let one ETF share hold $q_i$ units of security $i$, quoted at bid $b_i$ and ask $a_i$, and let a creation unit of $U$ shares carry a fixed fee $F$. Creating units and selling the shares earns, per share,
$$\pi_{\text{create}}=P^{\text{bid}}_{\text{ETF}}-\sum_i q_ia_i-\frac{F}{U}-c_{\text{fin}},$$
and buying shares to redeem them earns
$$\pi_{\text{redeem}}=\sum_i q_ib_i-P^{\text{ask}}_{\text{ETF}}-\frac{F}{U}-c_{\text{fin}},$$
where $c_{\text{fin}}$ covers financing and the cost of carrying the position until settlement. Neither trade pays as long as the ETF's bid stays at or below an upper bound and its ask at or above a lower bound:
$$P^{\text{bid}}_{\text{ETF}}\ \le\ \sum_i q_ia_i+\frac{F}{U}+c_{\text{fin}},\qquad P^{\text{ask}}_{\text{ETF}}\ \ge\ \sum_i q_ib_i-\frac{F}{U}-c_{\text{fin}}.$$
The bounds move apart with the basket's spreads, with the fee relative to the unit, and with any difficulty in trading or hedging the holdings. A wide-quoted ETF can have its bid below the lower bound without offering any arbitrage, because redemption needs shares bought at the ask. Within these bounds, a premium is not an opportunity.

**When NAV is stale.** If the holdings' market is closed, or the holdings trade rarely, NAV and the indicative value rest on old prices while the ETF price keeps moving with news. A premium can then be the ETF anticipating where its holdings will open. Petajisto (2017) finds that premiums and discounts are larger for ETFs whose holdings are illiquid or trade in other time zones, where NAV is often stale, but also that sizeable deviations remain after allowing for stale prices. A premium is therefore not always stale pricing, and an arbitrage that needs a halted or closed basket is still not available at the stale price.

**Flows move the underlying.** Arbitrage carries demand in both directions. Ben-David, Franzoni and Moussawi (2018) find that stocks with higher ETF ownership are more volatile, consistent with arbitrage passing ETF demand shocks into the holdings. Brown, Davies and Ringgenberg (2021) use creation and redemption activity to measure non-fundamental demand and find that it predicts return reversals. Products that rebalance mechanically every day add predictable flows of their own, as the application below works through.

**Evidence.** Synthetic experiment: the basket, the quotes, the fee and the financing rate are fictional.""",
        "case": r"""The fictional ETF CDRX holds, per 100 shares, 40 shares of A, 25 of B and 10 of C, so $q=(0.40,0.25,0.10)$ per ETF share. The quotes are A 99.8/100.2, B 199.6/200.4 and C 49.9/50.1 points. A creation unit is 50,000 shares with a fee of 1,500 points, and the desk finances positions at an assumed 5% a year.

**Step 1: NAV and the basket at the touch.** At mid prices, NAV per share is 0.40 × 100 + 0.25 × 200 + 0.10 × 50 = 95.00. Buying the basket at the asks costs 95.19 per ETF share, and selling it at the bids raises 94.81.

**Step 2: the band.** The fee is 1,500/50,000 = 0.03 per share. Before financing, the lower bound is 94.81 − 0.03 = 94.78 and the upper bound is 95.19 + 0.03 = 95.22. While the ETF's bid stays below 95.22 and its ask above 94.78, an AP has no arbitrage, however large the premium looks against mid NAV.

**Step 3: a creation trade.** CDRX is bid at 95.60, 63.16 bp above NAV and 0.38 above the upper bound. An AP buys the basket for 50,000 ETF shares, 20,000 A, 12,500 B and 5,000 C, for 4,759,500 points, delivers them to the fund for one creation unit, and sells the 50,000 new shares at 95.60 for 4,780,000. The gross gain is 20,500; after the fee it is 19,000; and after one day of financing on the basket, 651.99, it is 18,348.01. The buys and the sale must be executed together. Lesson 4.20 showed what a partial fill on one leg leaves behind: here it would be an unhedged basket or a short ETF position.""",
        "workflow": r"""**Tools.** The band needs the fund's published basket, quotes for each holding and a staleness check. A pandas recipe (pandas 3.0) that computes the band with one day of financing and flags holdings whose last trade is more than five minutes old:

```python
import pandas as pd

def arbitrage_band(holdings, fee, unit, fin_rate=0.05, days=1):
    # holdings: one row per security; qty is units per ETF share.
    buy = (holdings["qty"] * holdings["ask"]).sum()
    sell = (holdings["qty"] * holdings["bid"]).sum()
    fin = buy * fin_rate * days / 365
    return sell - fee / unit - fin, buy + fee / unit + fin

h = pd.DataFrame({"qty": [0.40, 0.25, 0.10], "bid": [99.8, 199.6, 49.9], "ask": [100.2, 200.4, 50.1],
                  "last_trade": pd.to_datetime(["2026-12-24 15:59:58", "2026-12-24 15:59:59",
                                                "2026-12-24 11:02:13"])})
low, high = arbitrage_band(h, fee=1500, unit=50000)
stale = h[pd.Timestamp("2026-12-24 16:00:00") - h["last_trade"] > pd.Timedelta(minutes=5)]
```

With financing included the bounds move out to 94.767 and 95.233, and the fictional timestamps flag C as stale.

**Diagnostics.**
- Measure the share of NAV that rests on stale prices: halted names, closed markets and holdings that have not traded recently.
- Check executability, not just price. Confirm that every holding can be bought or sold now in the basket's size, and that the ETF side has depth at its quote.
- Use the fund's own basket. Funds can accept substitutes or cash in place of some holdings, and the basket they accept can differ from the index weights.
- Only APs deal with the fund directly. A desk that is not an AP works through one, and that cost widens its band.
- Record the timing: the trade is open from the first fill to settlement, and financing and price risk accrue over that time.

**When the model fails.** Suppose A is halted at a last price of 100 while news puts its fair value at 102. Reported NAV is still 95.00, so the 95.60 bid looks like the same 63.16 bp premium. At fair value, though, NAV is 0.40 × 102 + 50 + 5 = 95.80, and the ETF bid is 20.88 bp below it: the market is pricing the news, and the "premium" is a discount. The basket leg cannot be bought while A is halted. A desk that sells CDRX at 95.60 anyway and buys the basket when A reopens at 101.8/102.2 pays 95.99 per share, and the trade that showed a profit of 19,000 before financing loses 21,000. The stale price was the whole of the opportunity.

**What to report.** Give the band per share with each component, the premium against both reported and fair-value NAV, the share of NAV at stale prices, the executable size on both legs, and the timing assumptions. Quanta's `/research` backtester trades one asset, long or cash, so it cannot hold the basket against the ETF; price this trade in the worksheet or on your own computer.""",
        "formula": '\\mathrm{NAV}=\\sum_iq_i\\,m_i,\\qquad P^{\\text{bid}}_{\\text{ETF}}\\le\\sum_iq_ia_i+\\frac{F}{U}+c_{\\text{fin}},\\quad P^{\\text{ask}}_{\\text{ETF}}\\ge\\sum_iq_ib_i-\\frac{F}{U}-c_{\\text{fin}},\\qquad \\pi_{\\text{create}}=U\\Big(P^{\\text{bid}}_{\\text{ETF}}-\\sum_iq_ia_i\\Big)-F',
        "language": 'python',
        "code": r"""# CDRX: each ETF share holds 0.40 A + 0.25 B + 0.10 C (40, 25 and 10 shares per 100 ETF shares).
qA = 0.40
qB = 0.25
qC = 0.10
bidA = 99.8
askA = 100.2
bidB = 199.6
askB = 200.4
bidC = 49.9
askC = 50.1
etf_bid = 95.60
unit = 50000          # ETF shares per creation unit
fee = 1500.0          # creation or redemption fee per unit, points
fin_rate = 0.05       # annual financing rate, one day held

# Step 1: NAV at mid, and the basket at the touch.
nav = qA * (bidA + askA) / 2 + qB * (bidB + askB) / 2 + qC * (bidC + askC) / 2
buy = qA * askA + qB * askB + qC * askC
sell = qA * bidA + qB * bidB + qC * bidC
print("NAV per share at mid:", f"{nav:.2f}")
print("Basket cost per share at the asks:", f"{buy:.2f}")
print("Basket value per share at the bids:", f"{sell:.2f}")

# Step 2: the no-arbitrage band before financing.
print("Fee per ETF share:", f"{fee / unit:.2f}")
print("Lower bound (redeem):", f"{sell - fee / unit:.2f}")
print("Upper bound (create):", f"{buy + fee / unit:.2f}")

# Step 3: the ETF bid against NAV and against the band.
print("Premium of the ETF bid to NAV (bp):", f"{(etf_bid / nav - 1) * 10000:.2f}")
print("ETF bid above the upper bound:", f"{etf_bid - (buy + fee / unit):.2f}")
print("Basket purchase for one unit:", f"{unit * buy:.0f}")
print("ETF sale for one unit:", f"{unit * etf_bid:.0f}")
gross_pnl = unit * (etf_bid - buy)
print("Gross creation arbitrage:", f"{gross_pnl:.0f}")
print("Profit after the fee, before financing:", f"{gross_pnl - fee:.0f}")
financing = unit * buy * fin_rate / 365
print("One day of financing at 5%:", f"{financing:.2f}")
print("Profit after financing:", f"{gross_pnl - fee - financing:.2f}")
fin_share = buy * fin_rate / 365
print("Band with one day of financing, lower:", f"{sell - fee / unit - fin_share:.3f}")
print("Band with one day of financing, upper:", f"{buy + fee / unit + fin_share:.3f}")

# When the model fails: A is halted at a last price of 100, but news puts its fair value at 102.
fair_nav = qA * 102.0 + qB * (bidB + askB) / 2 + qC * (bidC + askC) / 2
print("Reported NAV with A's stale price:", f"{nav:.2f}")
print("Fair NAV with A at 102:", f"{fair_nav:.2f}")
print("ETF bid relative to fair NAV (bp):", f"{(etf_bid / fair_nav - 1) * 10000:.2f}")
# Selling the ETF now and buying the basket when A reopens at 101.8 / 102.2.
buy_reopen = qA * 102.2 + qB * askB + qC * askC
print("Basket cost per share after A reopens:", f"{buy_reopen:.2f}")
print("P&L of the 'arbitrage' after the reopening:", f"{unit * (etf_bid - buy_reopen) - fee:.0f}")""",
        "expected": None,
        "task": "Later the same day CDRX is quoted 94.66/94.70, while the basket quotes are unchanged and redemption costs 1,500 points per unit of 50,000 shares. Compute the ETF ask's discount to mid NAV, the lower bound of the band before financing, the redemption arbitrage profit per unit before and after one day of financing at 5% on the ETF purchase, and explain each step of the trade. Then suppose C's home market has closed, its last price of 50 is stale, and news puts its fair value at 48 (it will reopen at 47.9/48.1). Recompute fair NAV, the ETF ask against it, and the P&L of the redemption if C can only be sold at the reopening.",
        "solution": "The ETF ask of 94.70 is 94.70/95.00 − 1 = −31.58 bp against mid NAV. The lower bound is 94.81 − 0.03 = 94.78, and the ask is 0.08 below it. The trade: buy 50,000 CDRX shares at 94.70 for 4,735,000 points, redeem them with the fund for one unit's basket (20,000 A, 12,500 B and 5,000 C), and sell the basket at the bids for 4,740,500. The profit is 50,000 × (94.81 − 94.70) − 1,500 = 4,000 before financing; one day at 5% on the ETF purchase costs 50,000 × 94.70 × 0.05/365 = 648.63, leaving 3,351.37. If C's fair value is 48, fair NAV is 40 + 50 + 4.80 = 94.80, and the ask is only 10.55 bp below it, inside any realistic band: most of the apparent discount was C's stale price. Selling C at the reopening bid of 47.9 makes the basket worth 39.92 + 49.90 + 4.79 = 94.61 per share, so the redemption loses 50,000 × (94.61 − 94.70) − 1,500 = −6,000 points before financing. As in the creation case, a discount measured against a stale NAV is not an executable price.",
        "questions": [
            ('Each share of an ETF holds 0.5 units of X (quoted 39.9/40.1) and 0.2 units of Y (quoted 99.5/100.5). The ETF is bid at 40.45, a creation unit is 100,000 shares and the creation fee is 2,000. What is the creation arbitrage profit per unit before financing?', '28,000', '43,000', '30,000', 'The basket costs 0.5 × 40.1 + 0.2 × 100.5 = 40.15 per ETF share at the asks, so the profit is 100,000 × (40.45 − 40.15) − 2,000 = 28,000. The figure 43,000 prices the basket at mid NAV, 40.00, which an AP cannot buy at. The figure 30,000 forgets the creation fee.'),
            ("An ETF's holdings trade in a market that closed hours ago, and the ETF now trades at a 1% premium to its reported NAV after market-moving news. Which reading is most defensible?", 'Part of the premium may be the ETF pricing news that the stale NAV lacks', 'The premium is a riskless profit for an AP that creates units right now', 'Part of the premium likely reflects the creation fee, which APs pass on to buyers', "Reported NAV uses the holdings' last closing prices, so after news the ETF price can be the better estimate of value, and the premium may close by the holdings opening higher rather than by the ETF falling. Creating units needs the basket at executable prices, which are not available while the market is closed, so the profit is not riskless. A creation fee is fixed per unit and tiny per share, 0.03 points in the worked example against a premium near 0.95 points here, and it does not change with news. Petajisto (2017) finds larger premiums and discounts where holdings are illiquid or trade in other time zones, though deviations also remain after allowing for stale prices, hence 'part of'."),
            ('A 2× daily leveraged fund with assets of 500 tracks an index. The index rises 10% in a day. What trade restores its target exposure at the close?', 'Buy 100 of the index', 'Buy 50 of the index', 'Sell 100 of the index', 'Assets rise to 500 × (1 + 2 × 0.10) = 600, so the target exposure is 2 × 600 = 1,200. The exposure after the move is 1,000 × 1.10 = 1,100, so the fund buys 100, in general A·L(L − 1)·r = 500 × 2 × 1 × 0.10. Selling would be right only for a fund with leverage between 0 and 1. Leveraged and inverse funds both buy after a rise, which concentrates their flows in the same direction.'),
            ("An ETF's basket is worth 49.90 per share at the bids and 50.10 at the asks. A redemption unit is 20,000 shares with a fee of 1,000. Below what ETF ask price does redemption arbitrage become profitable before financing?", '49.85', '50.05', '49.95', 'Redemption sells the basket at the bids, so it pays when 49.90 − ask − 1,000/20,000 > 0, that is, when the ask is below 49.90 − 0.05 = 49.85. The figure 50.05 subtracts the fee from the ask-side value, which is the cost of buying the basket, not the proceeds of selling it. The figure 49.95 adds the fee instead of subtracting it.'),
        ],
        "references": [
            ('SEC 2019 · Exchange-traded funds, Rule 6c-11 adopting release 33-10695', 'https://www.sec.gov/files/rules/final/2019/33-10695.pdf'),
            ('Petajisto 2017 · Inefficiencies in the pricing of exchange-traded funds', 'https://doi.org/10.2469/faj.v73.n1.7'),
            ('Ben-David, Franzoni and Moussawi 2018 · Do ETFs increase volatility?', 'https://doi.org/10.1111/jofi.12727'),
            ('Brown, Davies and Ringgenberg 2021 · ETF arbitrage, non-fundamental demand, and return predictability', 'https://doi.org/10.1093/rof/rfaa027'),
        ],
        "terms": [
            ('Authorised participant', 'A firm with an agreement to create and redeem ETF shares directly with the fund, in creation units, by delivering or receiving the basket or cash.'),
            ('Creation unit', 'The block of ETF shares, often tens of thousands, in which the fund issues or redeems shares. A fixed fee per unit makes small arbitrages uneconomic.'),
            ('Premium or discount', "The ETF's market price relative to its NAV per share, P/NAV − 1. It is an arbitrage signal only when the bid is above the upper bound or the ask below the lower bound set by spreads, fees and financing, and only if the NAV's prices are current."),
        ],
    },
    {
        "id": '42.8',
        "part": 2,
        "title": 'Pair selection at scale: screens, dependence, and FDR control with BH and BY',
        "objective": 'Size the search space of a pair screen, decide what family a correction must count, and apply Bonferroni, Holm, Benjamini–Hochberg and Benjamini–Yekutieli to a set of cointegration p-values.',
        "principle": r"""Lessons 3.28 and 4.30 distinguished family-wise error control from false-discovery control and asked how a selected backtest should be read. Pair selection is where these ideas bite hardest: the number of candidates grows with the square of the universe, the tests share legs, and the selection step is easy to hide.

**The size of the search.** With $n$ names there are $n(n-1)/2$ pairs, 190 for 20 names. If no pair were truly cointegrated and each test ran at 5%, about 9.5 would pass by chance. With independent tests, at least one would pass with probability 1 − 0.95¹⁹⁰ = 0.99994. Under the global null each p-value is uniform, so the smallest of 190 independent ones has expected value 1/191 = 0.0052. A best pair with $p=0.004$ is roughly what pure noise produces.

**Shrinking the search honestly.** Sarmento and Horta (2020) cluster a universe of 208 commodity-linked ETFs with the OPTICS algorithm and search for pairs only within clusters. Krauss, Do and Huck (2017) skip pairs altogether: they train deep networks, gradient-boosted trees and random forests on rolling study periods, each split into a training window and a later trading window, rank individual S&P 500 stocks by the forecast probability of beating the cross-sectional median, and trade the top and bottom of the ranking. Both restrict the candidates before anything is traded. A restriction lowers the multiple-testing burden only if it is independent of the test results that follow:
- A screen built on an earlier window, or on information that does not depend on the test window's prices, defines a legitimate smaller family.
- A screen built on the same window as the test, such as "keep the ten most correlated pairs, then test them", selects on the same noise that the test measures. The family is still all 190 pairs.

The walk-forward rules of Lessons 4.22 and 5.41 apply to the screen as much as to the trading model.

**The procedures.** Sort the $m$ p-values, $p_{(1)}\le p_{(2)}\le\dots\le p_{(m)}$, and fix a level $q$.
- Bonferroni rejects every $p_{(k)}\le q/m$. Holm steps down, comparing $p_{(k)}$ with $q/(m-k+1)$ and stopping at the first failure. Both control the probability of any false rejection under any dependence.
- Benjamini–Hochberg (BH; Benjamini and Hochberg 1995) finds the largest $k$ with $p_{(k)}\le kq/m$ and rejects the $k$ smallest. With independent tests it controls the false discovery rate (FDR), the expected share of false rejections among all rejections, at $qm_0/m\le q$, where $m_0$ is the number of true nulls.
- Benjamini and Yekutieli (2001) show that BH still controls the FDR under positive regression dependence, and that replacing $q$ by $q/c(m)$, with $c(m)=\sum_{i=1}^{m}1/i$, controls it under any dependence.

Pair tests are dependent by construction: (B1, B2) and (B1, M1) share B1's price path. Whether their statistics are positively dependent in the required sense is hard to verify. BY is the safe choice; BH is the more powerful one.

**What a discovery means.** FDR control is a statement about the share of flukes among the pairs selected in this sample. It says nothing about whether a real relation will persist next quarter.

**Evidence.** Synthetic experiment: the p-values below are fictional inputs, not the results of tests run on data.""",
        "case": r"""The Cedar desk's universe has 20 names, so 190 candidate pairs. A screen fitted on an earlier window leaves ten pairs, whose cointegration-test p-values in the current window, sorted, are 0.0004, 0.003, 0.008, 0.012, 0.021, 0.04, 0.09, 0.2, 0.45 and 0.8. Because the screen used other data, the desk treats the ten as the whole family, at $q=0.05$.

**Step 1: no correction.** Six of the ten are below 5%.

**Step 2: family-wise control.** The Bonferroni threshold is 0.05/10 = 0.0050, which two p-values pass. Holm also rejects the first two, but the third p-value, 0.008, exceeds its threshold 0.05/8 = 0.00625, so Holm stops at 2.

**Step 3: Benjamini–Hochberg.** The thresholds rise in steps of 0.005. The fifth p-value, 0.021, is below its threshold of 0.0250, and the sixth, 0.04, is above 0.0300, while no later p-value passes its own threshold. BH rejects 5. Equivalently, the BH-adjusted p-values, the running minimum of $p_{(k)}m/k$ taken from the top, are 0.0420 for rank 5 and 0.0667 for rank 6.

**Step 4: Benjamini–Yekutieli.** Here $c(10)=2.928968$, so the thresholds shrink by that factor. Rank 2 passes, since 0.003 is below 0.003414, but rank 3 fails, since 0.008 is above 0.005121. BY rejects 2.

The counts are 6, 2, 2, 5 and 2: no correction, Bonferroni, Holm, BH and BY. The choice of error rate and the dependence assumption, not the data, decide whether the desk trades two pairs or five.""",
        "workflow": r"""**Tools.** statsmodels and scipy implement every procedure here. The recipe below (statsmodels 0.15, scipy 1.18) screens pairs on the first half of a price history and tests the survivors on the second half, so the screen is independent of the tests it precedes:

```python
import itertools
import numpy as np
from scipy.stats import false_discovery_control
from statsmodels.stats.multitest import multipletests
from statsmodels.tsa.stattools import coint

# prices: (T, n) array of log prices; screen on the first half, test on the second.
half = len(prices) // 2
screen, test = prices[:half], prices[half:]
pairs = list(itertools.combinations(range(prices.shape[1]), 2))
corr = np.corrcoef(np.diff(screen, axis=0).T)
chosen = sorted(pairs, key=lambda ij: -corr[ij])[:10]       # the screen sees only the first half
pvals = np.array([coint(test[:, i], test[:, j])[1] for i, j in chosen])
reject_bh = multipletests(pvals, alpha=0.05, method="fdr_bh")[0]
reject_by = multipletests(pvals, alpha=0.05, method="fdr_by")[0]
adjusted = false_discovery_control(pvals, method="bh")
```

`multipletests` also accepts `method="bonferroni"` and `method="holm"`.

**Diagnostics.**
- Write down the family before testing: every pair, every lookback and every test variant that could have produced a selection.
- Record the window each screen used and confirm that it ends before the test window starts.
- Report adjusted p-values, not only reject or accept, so a reader can apply their own level.
- Prefer BY when pairs share legs, or show both BH and BY.
- Re-test the discoveries on a third window. Selection and confirmation on the same data is not confirmation.

**When the model fails.** Suppose instead that all 190 tests ran on the same data and the screen kept the ten best, so that the six p-values below 0.05 are the only ones below 0.05 among all 190. The family is then 190, not 10. The BH threshold for rank 1 becomes 0.05/190 = 0.000263, below the smallest p-value of 0.0004, and every later rank fails too, so BH rejects 0, and so does Bonferroni. The five BH discoveries came from the definition of the family, not from the data. Note the tension: a smallest p-value of 0.0004 is less than a tenth of the 0.0052 expected under pure noise, yet a family of 190 still demands more evidence than that. And even a correctly counted discovery says nothing about stability: a pair that clears BY this quarter can break next quarter (Lesson 42.6), so the desk still needs out-of-sample confirmation and a monitor.

**What to report.** Give the size of the full search, the screen and the data it used, the family each correction counts, the error rate and level, raw and adjusted p-values, the counts under each procedure, and the out-of-sample check. Quanta's `/research` backtester trades one asset, long or cash, so pair trades and their selection run in the worksheet or on your own computer.""",
        "formula": '\\text{BH: } \\hat k=\\max\\Big\\{k:\\ p_{(k)}\\le\\frac{k}{m}\\,q\\Big\\},\\qquad \\text{BY: } q\\to\\frac{q}{c(m)},\\ c(m)=\\sum_{i=1}^{m}\\frac1i,\\qquad \\mathrm{FDR}=E\\Big[\\frac{V}{\\max(R,1)}\\Big]\\le\\frac{m_0}{m}\\,q',
        "language": 'python',
        "code": r"""import numpy as np
from math import exp, log

# Cedar desk: 20 names give 20 * 19 / 2 candidate pairs.
names = 20
pairs = names * (names - 1) // 2
q = 0.05
print("Candidate pairs:", pairs)
print("Expected false positives at 5% if every null is true:", f"{pairs * q:.1f}")
print("Chance of at least one false positive (independent tests):", f"{1 - exp(pairs * log(1 - q)):.5f}")
print("Expected smallest of 190 null p-values:", f"{1 / (pairs + 1):.4f}")

# Ten cointegration-test p-values, sorted, treated as the whole family.
p = [0.0004, 0.003, 0.008, 0.012, 0.021, 0.04, 0.09, 0.2, 0.45, 0.8]
m = len(p)
idx = np.array(range(m))

raw = 0
for k in range(m):
    if p[k] < q:
        raw += 1
print("Raw rejections at 5%:", raw)

bonf = 0
for k in range(m):
    if p[k] <= q / m:
        bonf += 1
print("Bonferroni threshold:", f"{q / m:.4f}")
print("Bonferroni rejections:", bonf)

# Holm: step down, compare p_(k) with q / (m - k + 1) and stop at the first failure.
holm = 0
going = 1
for k in range(m):
    if going == 1:
        if p[k] <= q / (m - k):
            holm += 1
        else:
            going = 0
print("Holm threshold for rank 3:", f"{q / (m - 2):.5f}")
print("Holm rejections:", holm)

# Benjamini-Hochberg: step up, the largest k with p_(k) <= k q / m.
def step_up(level, mm):
    largest = 0
    for k in range(m):
        if p[k] <= (k + 1) * level / mm:
            largest = k + 1
    return largest

bh = step_up(q, m)
print("BH threshold for rank 5:", f"{5 * q / m:.4f}")
print("BH threshold for rank 6:", f"{6 * q / m:.4f}")
print("BH rejections:", bh)

# Benjamini-Yekutieli: replace q by q / c(m), c(m) = 1 + 1/2 + ... + 1/m.
cm = 0.0
for k in range(m):
    cm += 1.0 / (k + 1)
by = step_up(q / cm, m)
print("c(m) for m = 10:", f"{cm:.6f}")
print("BY threshold for rank 2:", f"{2 * q / (m * cm):.6f}")
print("BY threshold for rank 3:", f"{3 * q / (m * cm):.6f}")
print("BY rejections:", by)

# BH-adjusted p-values: running minimum of p_(k) m / k from the top.
adj = idx * 0.0
run = 1.0
for j in range(m):
    k = m - 1 - j
    run = min(run, p[k] * m / (k + 1))
    adj = np.where(idx == k, run, adj)
print("BH-adjusted p, rank 5:", f"{adj[4]:.4f}")
print("BH-adjusted p, rank 6:", f"{adj[5]:.4f}")

# When the model fails: all 190 tests ran on the same data, and the six p-values below 0.05
# are the only ones below 0.05 among the 190. Any other p-value is at least 0.05 and fails
# every BH threshold up to rank 190, so the ranks of these ten are all that matter.
bh190 = step_up(q, pairs)
print("BH threshold for rank 1 over 190 tests:", f"{q / pairs:.6f}")
print("BH rejections over 190 tests:", bh190)
bonf190 = 0
for k in range(m):
    if p[k] <= q / pairs:
        bonf190 += 1
print("Bonferroni rejections over 190 tests:", bonf190)""",
        "expected": None,
        "task": 'A smaller Cedar universe has 12 names. Compute the number of candidate pairs, the expected number of false positives at a 10% level if every null is true, the chance of at least one, and the expected smallest null p-value. A screen fitted on an earlier window leaves eight pairs with p-values 0.001, 0.004, 0.006, 0.015, 0.02, 0.03, 0.2 and 0.6. Treating these as the whole family at q = 0.10, count the rejections with no correction, Bonferroni, Holm, BH and BY, and give the BH-adjusted p-values for ranks 5 and 6. Then suppose all 66 pair tests ran on the same data and the six p-values below 0.10 are the only ones below 0.10 among them: how many survive BH and Bonferroni now? Explain why Holm does as well as BH here, which it did not in the worked example.',
        "solution": "Twelve names give 12 × 11/2 = 66 pairs. At 10%, 6.6 would pass by chance if every null were true; with independent tests at least one passes with probability 1 − 0.9^66 = 0.99904, and the expected smallest null p-value is 1/67 = 0.0149. With m = 8 and q = 0.10: six p-values are below 10%. Bonferroni's threshold is 0.10/8 = 0.0125, which three pass (0.001, 0.004, 0.006). Holm compares p₍ₖ₎ with 0.10/(9 − k): 0.001 ≤ 0.0125, 0.004 ≤ 0.01429, 0.006 ≤ 0.01667, 0.015 ≤ 0.02, 0.02 ≤ 0.025 and 0.03 ≤ 0.03333, then 0.2 > 0.05, so Holm rejects 6. BH's thresholds are 0.0125k; the sixth p-value, 0.03, is below 0.0750, and the last two fail, so BH rejects 6. With c(8) = 2.717857, BY's thresholds are 0.0046k, and rank 6 fails (0.03 > 0.0276), so BY rejects 5. The BH-adjusted p-values are 0.0320 for rank 5 and 0.0400 for rank 6. If all 66 tests ran on the same data and only these six are below 0.10, the BH rank-1 threshold is 0.10/66 = 0.001515, which only 0.001 passes; no later rank passes, so BH and Bonferroni each reject 1. Holm matches BH here because the six small p-values are all at or below even the strict Holm thresholds and the remaining two are large; Holm's thresholds only bind when p-values sit in the middle range, as 0.008 to 0.04 did in the worked example.",
        "questions": [
            ('Five pair tests, treated as one family, give p-values 0.001, 0.012, 0.02, 0.03 and 0.2. At q = 0.05, how many pairs does Benjamini–Hochberg select?', '4', '2', '1', "BH's thresholds are kq/m = 0.01, 0.02, 0.03, 0.04 and 0.05. The fourth p-value, 0.03, is below 0.04, and the fifth, 0.2, is above 0.05, so BH rejects the 4 smallest. The answer 2 is Holm, which stops when 0.02 exceeds 0.05/3 = 0.0167. The answer 1 is Bonferroni, whose threshold 0.05/5 = 0.01 only 0.001 passes."),
            ('Pair tests share legs, so their statistics are dependent. Which statement about Benjamini–Hochberg (BH) and Benjamini–Yekutieli (BY) is correct?', 'BY controls the FDR under any dependence; BH needs independence or positive dependence', 'BH controls the FDR under any dependence, while BY is valid only for independent tests', 'Both need independent tests, so pairs that share a leg cannot be corrected at all', 'Benjamini and Yekutieli (2001) proved that BH controls the FDR under positive regression dependence and that dividing q by c(m) = Σ 1/i controls it under arbitrary dependence. The claim that BH works under any dependence while BY needs independence reverses the two procedures. The claim that dependent pairs cannot be corrected at all ignores both results: dependent tests can be corrected, at the cost of the factor c(m), which is 2.93 for ten tests.'),
            ('A desk screens 30 names and keeps the 12 most correlated pairs, measured on the same window in which it then runs its cointegration tests. How many tests must its multiple-testing correction count?', '435', '12', '30', 'Thirty names give 30 × 29/2 = 435 pairs. The screen used the same window as the tests, so it selected on the same noise that the tests measure, and the correction must count all 435 tests. Counting 12 treats a data-dependent screen as if it had been independent of the tests. Counting 30 counts names, not pairs.'),
            ('A family has m = 4 tests, and q = 0.05. Using Benjamini–Yekutieli, what is the threshold for the largest p-value, rank 4?', '0.0240', '0.0500', '0.0125', 'c(4) = 1 + 1/2 + 1/3 + 1/4 = 2.0833, so the BY threshold for rank 4 is 4 × 0.05/(4 × 2.0833) = 0.0240. The figure 0.0500 is the BH threshold for rank 4, kq/m = 0.05, which does not adjust for arbitrary dependence. The figure 0.0125 is the Bonferroni threshold q/m, which applies to every rank.'),
        ],
        "references": [
            ('Sarmento and Horta 2020 · Enhancing a pairs trading strategy with the application of machine learning', 'https://doi.org/10.1016/j.eswa.2020.113490'),
            ('Krauss, Do and Huck 2017 · Deep neural networks, gradient-boosted trees, random forests: statistical arbitrage on the S&P 500', 'https://doi.org/10.1016/j.ejor.2016.10.031'),
            ('Benjamini and Hochberg 1995 · Controlling the false discovery rate: a practical and powerful approach to multiple testing', 'https://doi.org/10.1111/j.2517-6161.1995.tb02031.x'),
            ('Benjamini and Yekutieli 2001 · The control of the false discovery rate in multiple testing under dependency', 'https://doi.org/10.1214/aos/1013699998'),
        ],
        "terms": [
            ('False discovery rate', 'The expected share of false rejections among all rejections, counting zero when nothing is rejected. Controlling it at 5% allows some flukes, unlike family-wise control.'),
            ('Step-up procedure', 'A rule that compares sorted p-values with rising thresholds and rejects everything up to the largest rank that passes, as Benjamini–Hochberg does.'),
            ('Selection family', 'The set of tests a correction must count: every test whose result could have led to the final choice, including those dropped by a screen that used the same data.'),
        ],
    },
    {
        "id": '42.9',
        "part": 3,
        "title": 'Capstone: a factor-neutral stat-arb book with honest validation',
        "objective": 'Join signals, neutral construction, costs, borrow, stops and multiple-testing control into one walk-forward pipeline, attribute its P&L to factors and residuals, and defend it against a rubric that rewards honesty, not profit.',
        "principle": r"""This capstone joins the course into one pipeline and asks you to defend it. Each stage has a lesson behind it, and each has a way of making a backtest look better than the strategy is.

**The pipeline.**
- **Universe and data.** Names, dates and prices as they were known on each date.
- **Selection.** Johansen baskets (Lesson 42.1) or factor residuals (Lesson 42.3), with every screen counted as part of the search (Lesson 42.8).
- **Signal.** s-scores of mean-reverting residuals with entry and exit bands (Lessons 42.2 and 42.3). The 1.25 entry threshold is Avellaneda and Lee's own.
- **Construction.** The projection that removes modelled exposures (Lesson 42.4).
- **Costs and capacity.** Spread, impact and borrow, and the size where profit peaks (Lesson 42.5).
- **Risk.** Monitors, stops and leverage limits (Lesson 42.6).
- **Validation.** Formation and trading windows that never overlap. Gatev, Goetzmann and Rouwenhorst (2006) formed pairs in one period and traded them in the next, the split that every honest pairs study needs. Guijarro-Ordóñez, Pelger and Zanotti (2025) keep the same three stages, residual portfolios from factor models, a signal extracted from each residual's recent path, and an allocation rule, and learn the last two with neural networks.

**What a neutral book earns.** Write each day's returns as $r_t=Bf_t+u_t$, where $f_t$ are factor returns and $u_t$ residuals; a cross-sectional regression estimates $\hat f_t=(B^{\top}B)^{-1}B^{\top}r_t$. The book's P&L is then
$$w^{\top}r_t=(B^{\top}w)^{\top}f_t+w^{\top}u_t=w^{\top}u_t\quad\text{when }B^{\top}w=0.$$
Neutrality removes the factor term exactly and leaves the one risk the desk chose to take, that the residuals revert. It cannot remove that risk, and it holds only at the weights set on the rebalance date. As prices move, weights drift and exposures reappear.

**Evidence.** Synthetic experiment: the s-scores, loadings, returns and costs are fictional, and five days are far too few to evaluate a strategy. The worksheet tests the plumbing, not the edge.""",
        "case": r"""The Cedar desk runs the five names of Lesson 42.4 (B1, B2, M1, M2, M3) with the same three columns of $B$: ones, betas $(1.2,0.8,1.0,1.1,0.9)$ and the bank dummy.

**Step 1: signals.** The residual s-scores are $(-1.8,1.6,-1.4,1.5,0.3)$. The signal is $-s$ where $|s|>1.25$ and zero otherwise, so $(1.8,-1.6,1.4,-1.5,0)$: buy B1 and M1, sell B2 and M2, nothing for M3.

**Step 2: the neutral book.** Regressing the signal on $B$ gives coefficients $(-5.3333,\ 5.3000,\ 0.1333)$. Scaling the residual to a gross of 100 gives
$$w=(12.14,\ -12.14,\ 27.18,\ -37.86,\ 10.68),$$
with all three exposures zero to six decimals and a short gross of 50.00. M3 receives 10.68 although its signal is zero. Its fitted signal is $-5.3333+5.3000\times0.9=-0.5633$, so its residual is positive: the dollar and beta exposure of the four active positions has to be offset somewhere, and the projection places part of that hedge on M3.

**Step 3: five days of P&L.** Entry costs 10 bp of gross, 0.10 per 100, and borrow costs 3 bp a day on the short gross, 0.015 per day. The daily P&L per 100 gross is 0.391, 0.318, −0.120, −0.865 and −1.148. Cumulative gross P&L is 0.391, 0.709, 0.589, −0.276 and −1.424; net of costs it is 0.276, 0.579, 0.444, −0.436 and −1.599. These figures apply the entry weights every day, as if the book were reset to them at no cost after each close. Letting the positions drift instead gives a cumulative gross P&L of −1.426 by day 5. The stop watches net cumulative P&L at each close and fires on day 5. It was set at −1.0 but is checked only at closes, so the book exits at −1.599, before any exit cost.

**Step 4: where the loss came from.** On day 5 the cross-sectional factor returns are $(5.2000,\ -5.2000,\ -0.2500)$, large and offsetting because the ones and beta columns are nearly collinear. Their contribution to the book is 0.000000, and the residual part $w^{\top}u$ is the whole −1.148. Position by position, the M2 short loses 0.454, the M1 long 0.272, the B1 long 0.231 and the B2 short 0.170, and M3 adds a loss of 0.021: every position lost at once. Split instead by residual, the contributions $w_iu_i$ are −0.651 for M2, −0.272 for M1, −0.074 each for B1 and B2, and −0.077 for M3. The two splits differ name by name but agree in total, because the factor part is zero.""",
        "workflow": r"""**Tools.** On your own computer, each stage maps to a library call: `coint_johansen` and `VECM` from statsmodels for baskets, `PCA` from scikit-learn for eigenportfolios, `AutoReg` for s-scores, `multipletests` for selection, numpy for the projection, and `scipy.optimize` for capacity. The attribution check below (numpy 2.5) splits one day's P&L into its factor and residual parts; it reproduces Step 4 with the rounded weights:

```python
import numpy as np

def attribute(w, B, r):
    # Cross-sectional factor returns, residuals, and the split of one day's P&L per 100 gross.
    f = np.linalg.lstsq(B, r, rcond=None)[0]
    u = r - B @ f
    return (B.T @ w) @ f / 100, w @ u / 100

B = np.column_stack([np.ones(5), [1.2, 0.8, 1.0, 1.1, 0.9], [1, 1, 0, 0, 0]])
w = np.array([12.14, -12.14, 27.18, -37.86, 10.68])
print(attribute(w, B, np.array([-1.9, 1.4, -1.0, 1.2, -0.2])))
```

It prints a factor part of about −0.0001, from the rounding of the weights, and a residual part of −1.148. Run it every day of a backtest. A factor part that is not close to zero means the book is not neutral, whatever its construction says.

**Diagnostics.**
- Fix the walk-forward windows before the first run, and log every configuration tried.
- Report exposures at each rebalance and between rebalances. In the worked example, four days without rebalancing leave a dollar exposure of −0.277 and a beta exposure of −0.290 per 100 gross.
- Report results gross, net, and net under doubled costs and a borrow spike.
- Inject a break into synthetic data and confirm that the monitor and stops behave as designed.

**When the model fails.** In the worked example, every modelled exposure is zero at the entry weights, and the book still loses 1.424 per 100 gross, 1.599 after costs, and hits its stop on day 5. The attribution shows why: the factor part is zero and the residual part is the entire loss. On day 4 every position except the small M3 long lost, and on day 5 every position lost. Neutrality hedged the market, the bank sector and the dollar balance, and left exactly the bet that broke, that these spreads revert. A stop checked at closes then overshoots its −1.0 level by 0.599. Neither neutral construction nor a stop protects against the spreads themselves breaking; only size limits and the leverage arithmetic of Lesson 42.6 bound the damage.

**What to submit.** A notebook or report for the brief below, with code that a reviewer can rerun. Quanta's `/research` backtester trades one asset, long or cash, so the book runs on your own computer, and the worksheet beside this lesson checks only the arithmetic.""",
        "formula": 'w\\propto\\big(I_N-B(B^{\\top}B)^{-1}B^{\\top}\\big)\\,\\mathrm{signal},\\qquad w^{\\top}r_t=(B^{\\top}w)^{\\top}f_t+w^{\\top}u_t=w^{\\top}u_t,\\qquad \\mathrm{net}_T=\\sum_{t\\le T}\\frac{w^{\\top}r_t}{100}-c_{\\text{entry}}-T\\,c_{\\text{borrow}}',
        "language": 'python',
        "code": r"""import numpy as np

# Cedar capstone book: B1, B2, M1, M2, M3 with the factor columns of Lesson 42.4.
ones = np.array([1.0, 1.0, 1.0, 1.0, 1.0])
beta = np.array([1.2, 0.8, 1.0, 1.1, 0.9])
bank = np.array([1.0, 1.0, 0.0, 0.0, 0.0])

def det3(a):
    return a[0] * (a[4] * a[8] - a[5] * a[7]) - a[1] * (a[3] * a[8] - a[5] * a[6]) + a[2] * (a[3] * a[7] - a[4] * a[6])

def inv3(a):
    d = det3(a)
    return [(a[4] * a[8] - a[5] * a[7]) / d, (a[2] * a[7] - a[1] * a[8]) / d, (a[1] * a[5] - a[2] * a[4]) / d,
            (a[5] * a[6] - a[3] * a[8]) / d, (a[0] * a[8] - a[2] * a[6]) / d, (a[2] * a[3] - a[0] * a[5]) / d,
            (a[3] * a[7] - a[4] * a[6]) / d, (a[1] * a[6] - a[0] * a[7]) / d, (a[0] * a[4] - a[1] * a[3]) / d]

def mv(a, v):
    return [a[0] * v[0] + a[1] * v[1] + a[2] * v[2], a[3] * v[0] + a[4] * v[1] + a[5] * v[2],
            a[6] * v[0] + a[7] * v[1] + a[8] * v[2]]

def bt(x):
    return [sum(ones * x), sum(beta * x), sum(bank * x)]

btb_inv = inv3([sum(ones * ones), sum(ones * beta), sum(ones * bank),
                sum(beta * ones), sum(beta * beta), sum(beta * bank),
                sum(bank * ones), sum(bank * beta), sum(bank * bank)])

# Step 1: signals from s-scores (Lesson 42.3), desk threshold 1.25.
s = np.array([-1.8, 1.6, -1.4, 1.5, 0.3])
signal = np.where(np.abs(s) > 1.25, 0.0 - s, 0.0)
print("Signal M3:", signal[4])

# Step 2: project out dollar, beta and bank exposure (Lesson 42.4), scale to gross 100.
c = mv(btb_inv, bt(signal))
res = signal - c[0] * ones - c[1] * beta - c[2] * bank
w = res * 100 / sum(np.abs(res))
print("Coefficient on ones:", f"{c[0]:.4f}")
print("Coefficient on beta:", f"{c[1]:.4f}")
print("Coefficient on bank dummy:", f"{c[2]:.4f}")
print("Fitted signal for M3:", f"{signal[4] - res[4]:.4f}")
print("Weight B1:", f"{w[0]:.2f}")
print("Weight B2:", f"{w[1]:.2f}")
print("Weight M1:", f"{w[2]:.2f}")
print("Weight M2:", f"{w[3]:.2f}")
print("Weight M3:", f"{w[4]:.2f}")
e = bt(w)
print("Exposures (dollar, beta, bank):", f"{abs(e[0]):.6f}", f"{abs(e[1]):.6f}", f"{abs(e[2]):.6f}")
short_gross = 0.0 - sum(np.where(w < 0, w, 0.0))
print("Short gross:", f"{short_gross:.2f}")

# Step 3: five days of returns (percent); costs: entry 10 bp of gross, borrow 3 bp a day on the short gross.
R = [np.array([0.8, -0.5, 0.4, -0.3, 0.1]),
     np.array([0.5, -0.2, 0.3, -0.4, 0.0]),
     np.array([-0.3, 0.2, 0.1, 0.2, -0.1]),
     np.array([-1.6, 1.1, -0.9, 0.8, 0.1]),
     np.array([-1.9, 1.4, -1.0, 1.2, -0.2])]
entry_cost = 0.10
borrow_day = short_gross * 0.0003
print("Entry cost per 100 gross:", f"{entry_cost:.2f}")
print("Borrow per day per 100 gross:", f"{borrow_day:.3f}")
cum = 0.0
cum_drift = 0.0
g = ones * 1.0
day = 0
stop_day = 0
net_stop = 0.0
growth = ones * 1.0
for r in R:
    day += 1
    pnl = sum(w * r) / 100
    cum += pnl
    cum_drift += sum(w * g * r) / 100
    g = g * (1 + r / 100)
    net = cum - entry_cost - borrow_day * day
    print(f"Day {day} P&L per 100 gross:", f"{pnl:.3f}")
    print(f"Day {day} cumulative gross P&L:", f"{cum:.3f}")
    print(f"Day {day} cumulative net P&L:", f"{net:.3f}")
    if net <= -1.0:
        if stop_day == 0:
            stop_day = day
            net_stop = net
    if day < 5:
        growth = growth * (1 + r / 100)
print("Stop at cumulative net -1.0 fires on day:", stop_day)
print("Cumulative gross P&L with drifting positions:", f"{cum_drift:.3f}")
print("Stop overshoot beyond -1.0:", f"{-1.0 - net_stop:.3f}")

# Step 4: the day-5 loss is all residual, because B'w = 0 removes the factor part.
r5 = R[4]
f5 = mv(btb_inv, bt(r5))
u5 = r5 - f5[0] * ones - f5[1] * beta - f5[2] * bank
print("Day 5 factor returns (dollar, beta, bank):", f"{f5[0]:.4f}", f"{f5[1]:.4f}", f"{f5[2]:.4f}")
print("Day 5 factor part of P&L:", f"{abs(e[0] * f5[0] + e[1] * f5[1] + e[2] * f5[2]) / 100:.6f}")
print("Day 5 residual part w'u:", f"{sum(w * u5) / 100:.3f}")
print("Day 5 loss on M2 short:", f"{w[3] * r5[3] / 100:.3f}")
print("Day 5 loss on M1 long:", f"{w[2] * r5[2] / 100:.3f}")
print("Day 5 loss on B1 long:", f"{w[0] * r5[0] / 100:.3f}")
print("Day 5 loss on B2 short:", f"{w[1] * r5[1] / 100:.3f}")
print("Day 5 result on M3 long:", f"{w[4] * r5[4] / 100:.3f}")
print("Day 5 residual contribution, M2:", f"{w[3] * u5[3] / 100:.3f}")
print("Day 5 residual contribution, M1:", f"{w[2] * u5[2] / 100:.3f}")
print("Day 5 residual contribution, B1:", f"{w[0] * u5[0] / 100:.3f}")
print("Day 5 residual contribution, B2:", f"{w[1] * u5[1] / 100:.3f}")
print("Day 5 residual contribution, M3:", f"{w[4] * u5[4] / 100:.3f}")
# Drift: positions held without rebalancing for four days no longer have exactly zero exposure.
wd = w * growth
ed = bt(wd)
print("Dollar exposure after four days of drift:", f"{ed[0]:.3f}")
print("Beta exposure after four days of drift:", f"{ed[1]:.3f}")""",
        "expected": None,
        "task": r"""Build a factor-neutral stat-arb book on your own computer in Python, with numpy, statsmodels and scikit-learn, using synthetic data generated from a stated seed or market data you are permitted to use, cited with source and dates. Start with the worksheet: change M3's s-score from 0.3 to −1.3, so that it passes the threshold as a long signal, and recompute the weights, the daily and cumulative P&L gross and net of costs, the stop day and the day-5 attribution. Say what moved and why the loss barely changed. Then build the full pipeline (selection, signals, neutral construction, costs and borrow, a capacity estimate and walk-forward evaluation) and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output. No mark depends on profit.

1. **Point-in-time universe.** The universe, dates and data source are stated, and every input is what was known on its date, with no survivorship or look-ahead.
2. **Counted search.** Every configuration tried (lookbacks, thresholds, factor sets, tests) is listed, and a multiple-testing adjustment over that count is reported (Lesson 42.8).
3. **Past data only.** Selection, hedge weights, loadings and thresholds are estimated only on data before each trading date, in a walk-forward loop whose windows are stated (Lessons 4.22 and 5.41).
4. **Exposures over time.** Dollar and factor exposures are reported at every rebalance and between rebalances, with drift shown (Lesson 42.4).
5. **Costs and capacity.** Results are net of spread, impact and borrow, with a capacity estimate (A* and the break-even size) and a stress with doubled costs and a borrow spike (Lesson 42.5).
6. **Break scenario.** At least one injected break, a mean shift or a hedge change, is run, and the monitor's alarm, the stop's result and its overshoot are reported (Lesson 42.6).
7. **Failure and limits.** One specific failure of the book is shown with numbers, and the limitations of the model, the data, the cost assumptions and the tests not run are listed.
8. **Reproducible.** A rerun from a clean environment with the stated seed and package versions reproduces every reported number.""",
        "solution": "With M3's s-score at −1.3 the signal is (1.8, −1.6, 1.4, −1.5, 1.3). The coefficients become (−3.6000, 4.0000, −0.3000), and M3's fitted signal is 0.0000, so its whole signal of 1.3 is residual. Scaled to a gross of 100, w = (14.06, −14.06, 15.63, −35.94, 20.31), with zero exposures and a short gross of 50.00, so borrow is still 0.015 a day. The daily P&L per 100 gross is 0.373, 0.289, −0.147, −0.788 and −1.092; cumulative gross P&L is 0.373, 0.663, 0.516, −0.272 and −1.364; net of the 0.10 entry cost and borrow it is 0.258, 0.533, 0.371, −0.432 and −1.539. The stop still fires on day 5 and overshoots to −1.539 before exit costs. On day 5 the factor part is 0.000000 and the residual part is −1.092; position by position, the M2 short loses 0.431, the B1 long 0.267, the B2 short 0.197, the M1 long 0.156 and the M3 long 0.041. Weight moved from M1 (27.18 to 15.63) to M3 (10.68 to 20.31), yet the loss barely changed (−1.364 against −1.424 gross), because days 4 and 5 reversed the residuals of almost every name at once: the break is in the spreads, and the construction only redistributes it. A full-marks submission contains a seeded data generator or a cited data source with dates, a configuration ledger with the multiple-testing adjustment, a walk-forward loop whose estimation windows end before each trading date, an exposure table over time, gross, net and stressed results with A* and the break-even size, a break scenario with the alarm, stop and overshoot, a failure analysis, and a README that reproduces every number from a clean environment. Worked check of criterion 4: at entry B'w = 0 to six decimals, but after four days without rebalancing the worked example's book carries a dollar exposure of −0.277 and a beta exposure of −0.290 per 100 gross, which the report must show and then either rebalance or accept. Worked check of criterion 6: the stop watches net cumulative P&L at each close; in the worked example it fires on day 5 at −1.599, 0.599 beyond its level, because a stop checked at closes cannot exit at its own level after a large move.",
        "questions": [
            ("A book holds w = (30, −30, 20, −20) per 100 gross in four names, which return 1.0%, 0.5%, −0.5% and 0.0% on the day. What is the day's P&L per 100 gross?", '0.05', '0.35', '−0.05', 'The P&L is Σ wᵢrᵢ/100 = (30 × 1.0 − 30 × 0.5 + 20 × (−0.5) − 20 × 0.0)/100 = (30 − 15 − 10)/100 = 0.05. The figure 0.35 treats the short in the name that returned 0.5% as a long, adding 15 instead of subtracting it. The figure −0.05 flips the sign of the whole book.'),
            ("In the worked example M3's signal is zero, yet the neutral book holds 10.68 of M3 per 100 gross. Why?", 'Its fitted signal is −0.5633, so its residual, and hence its weight, is positive', 'The projection spreads the gross evenly across every name in the universe first', 'Names with small s-scores are kept long as a liquidity buffer for the short side', "The weight is the signal minus its fitted value from the regression on B, scaled. M3's fitted value is −5.3333 + 5.3000 × 0.9 = −0.5633, so its residual is +0.5633: part of the hedge for the dollar and beta exposure of the four active positions lands on M3. The projection does not spread gross evenly, and no liquidity rule is involved; the weight follows from B'w = 0 alone."),
            ('A stop at a cumulative P&L of −1.0 is checked only at each close. Cumulative P&L at the closes is −0.4, −0.7 and then −1.6, and exiting costs another 0.1. What is the realised cumulative loss?', '−1.7', '−1.0', '−1.1', 'The stop is first breached at the third close, when the book is already at −1.6, and exiting costs 0.1 more, so the realised result is −1.7. A stop checked at closes cannot fill at its own level after a large move, so −1.0 is not achievable here. The figure −1.1 adds the exit cost to the stop level, which assumes the same impossible fill.'),
            ('A researcher tried 4 lookbacks, 3 entry thresholds and 2 factor sets, 24 configurations in all, and reports the one with the best net Sharpe ratio. What does criterion 2 of the rubric require in the report?', 'All 24 configurations, with an adjustment for searching over them', 'Only the best configuration, rerun once on a fresh random seed', 'The three best configurations, to show that the result is robust', 'Criterion 2 asks that every configuration tried be counted and that a multiple-testing adjustment over that count be reported, as in Lesson 42.8. Rerunning the winner on a new seed tests the noise of the simulation, not the selection of the winner. Showing the three best still hides the 21 others and the size of the search.'),
        ],
        "references": [
            ('Gatev, Goetzmann and Rouwenhorst 2006 · Pairs trading: performance of a relative-value arbitrage rule', 'https://doi.org/10.1093/rfs/hhj020'),
            ('Guijarro-Ordóñez, Pelger and Zanotti 2025 · Deep learning statistical arbitrage', 'https://doi.org/10.1287/mnsc.2022.03132'),
            ('statsmodels developers · statsmodels.tsa.vector_ar.vecm.coint_johansen', 'https://www.statsmodels.org/stable/generated/statsmodels.tsa.vector_ar.vecm.coint_johansen.html'),
        ],
        "terms": [
            ('Walk-forward evaluation', 'Estimating every choice, from selection and weights to thresholds, on data that end before each trading date, then moving the windows forward and repeating.'),
            ('P&L attribution', "Splitting a book's return into the part explained by factor returns, (Bᵀw)ᵀf, and the residual part, wᵀu. For a neutral book the first part is zero."),
            ('Weight drift', 'The change in position sizes as prices move between rebalances. It brings back exposures that were zero when the book was built.'),
        ],
    },
]

APPLICATIONS = [
    ('42.1', 'factors', "French's documentation defines the market, size and value factors from published portfolio rules. A basket that the Johansen test calls stationary can still carry a common factor exposure, and published definitions give a reproducible way to measure it.", "The Cedar basket holds 1 unit of B1, −0.8715 units of B2 and −0.2828 units of B3, at fictional prices of 100, 80 and 120 points. Regressions on a market factor give fictional betas of 1.1, 0.9 and 1.2. Compute the basket's net value, its gross value and its exposure in points to a 1% market move.", "The legs are worth 100, −69.72 and −33.936 points, so the net value is −3.66 points and the gross value 203.66. The market exposure is (100 × 1.1 − 69.72 × 0.9 − 33.936 × 1.2)/100 = (110 − 62.75 − 40.72)/100 = 0.0653 points per 1% move, so a 5% market fall costs about 0.33 points: a stationary basket is not automatically market neutral. The limitation: the betas are estimates with their own error, and French's factors describe U.S. portfolios built from his stated universe, so a desk trading another market needs local factor definitions before it treats the exposure as exact."),
    ('42.2', 'forecasting', 'The statsmodels forecasting examples update a model as new observations arrive and evaluate it out of sample. An OU fit is a forecasting model for the spread, and every trading band inherits each revision of the coefficient b.', "The desk refits the spread's AR(1) on an expanding window each month and gets b = 0.95, 0.96 and 0.97 in three successive months, with s_e = 0.5 points and a mean of zero throughout. For each month compute the half-life, the stationary standard deviation, and the one-day-ahead forecast from a spread of 2.0 points.", 'Half-lives are ln 2/(−ln b) = 13.51, 16.98 and 22.76 days; stationary standard deviations are 0.5/√(1 − b²) = 1.6013, 1.7857 and 2.0567 points; one-day forecasts are b × 2.0 = 1.90, 1.92 and 1.94 points. The forecasts barely move, yet the half-life rises by 68% and the band in points widens with the standard deviation, so the trading rule changes far more than the forecast does. The limitation: an expanding window adapts slowly after a break because old data keep their weight, so each refit needs an out-of-sample check before the desk resets its bands.'),
    ('42.3', 'factors', "Statistical eigenportfolios carry no labels and rotate from window to window, while French's factors are built from documented rules. Comparing a residual signal with documented factors shows whether an 'idiosyncratic' move is really a known factor exposure.", 'Over 20 days, M1 returned −2.4%. Fictional regressions give M1 loadings of 1.1 on the market factor and 0.5 on the value factor, which returned −1.0% and −1.5% over the same days. Compute the factor-explained return and the residual, and compare the residual with the raw move.', "The factor-explained return is 1.1 × (−1.0%) + 0.5 × (−1.5%) = −1.85%, so the residual is −2.4% − (−1.85%) = −0.55%. About 77% of the move is explained by documented factors, and the residual signal is far weaker than the raw underperformance suggests. The limitation: French's factors describe U.S. portfolios built from his stated universe, and the loadings are estimates, so a desk trading another market needs local factor definitions and should report how the residual moves with the loadings."),
    ('42.4', 'factors', "French's documentation defines market, size and value factors from published portfolio rules. Loadings on documented factors can serve as columns of B, so a desk can state exactly which exposures its book is neutral to and which it still holds.", "A four-name Cedar book holds w = (30, −20, 10, −20), a gross exposure of 80. Fictional regressions give market loadings of 1.0, 1.2, 0.8 and 1.1 and value loadings of 0.5, −0.3, 0.2 and 0.4. Compute the book's dollar, market and value exposures, and the P&L of a 2% market rise together with a 1% value fall.", "The dollar exposure is 30 − 20 + 10 − 20 = 0. The market exposure is 30 × 1.0 − 20 × 1.2 + 10 × 0.8 − 20 × 1.1 = −8, and the value exposure is 30 × 0.5 + 20 × 0.3 + 10 × 0.2 − 20 × 0.4 = 15. A 2% market rise costs 0.16 points and a 1% value fall another 0.15, so the dollar-neutral book loses 0.31 points from factors alone. The limitation: French's factors describe U.S. portfolios built from his stated universe, and the loadings are estimates, so neutrality to them says nothing about exposures the model leaves out or about loading error."),
    ('42.5', 'flash_crash', 'The CFTC and SEC staff findings on 6 May 2010 describe rapidly changing liquidity across futures and equities. A capacity estimate built on normal daily volume assumes depth that may not be there on the day a book most needs to trade.', 'The Cedar book runs at its capacity of USD 660,156 over 20 names, with Y = 0.5 and daily volatility of 2%. On a fictional stressed day, volume falls from USD 5 million to USD 1 million per name, and the desk must rebalance the whole book that day. Compute the participation and impact per trade under normal and stressed volume, and the capacity if the stressed volume persisted.', 'Each trade is 660,156/20 = USD 33,008. At normal volume that is 0.66% of daily volume with an impact cost of 0.5 × 2% × √0.0066 = 8.125 bp; at stressed volume it is 3.30% with 18.17 bp, more than twice the cost. Capacity is proportional to volume, so a persistent fall to a fifth cuts A* to USD 132,031. The limitation: the square-root law is an average regularity estimated in normal markets, and in a disorderly market volatility rises while depth can vanish, so the stressed figure is a scenario, not a forecast of what an order would actually cost.'),
    ('42.6', 'ltcm', "The President's Working Group report on Long-Term Capital Management focuses on excessive leverage, on counterparties that lacked information, and on positions that looked diversified but moved together when liquidity disappeared. The leverage arithmetic of this lesson shows how quickly a modest spread move becomes a forced sale.", 'A fictional relative-value fund has equity of 100 and gross positions of 2,500. Its spreads widen, longs falling and shorts rising by equal amounts so that the gross is unchanged, and it loses 1.5% of its gross book. Compute the new equity, the leverage after the loss, and the cut in gross needed to return to the original leverage. Then compute the second round if the forced trades cost a further 0.5% of the remaining gross.', "The loss is 1.5% × 2,500 = 37.5, so equity falls to 62.5 and leverage rises from 25 to 2,500/62.5 = 40. Returning to 25 times allows a gross of 25 × 62.5 = 1,562.5, a cut of 937.5, which is 25 times the loss. If those trades cost another 0.5% of 1,562.5, or 7.81, equity falls to 54.69, the allowed gross to 1,367.19, and another 195.31 must be cut. The limitation: these are illustrative numbers, not the fund's positions, and the report's emphasis is on counterparty risk management and disclosure; real margin terms, haircuts and funding lines, which this arithmetic ignores, decide when a lender forces the cut."),
    ('42.7', 'vol_feb2018', 'The BIS describes leveraged and inverse volatility products that rebalanced daily in VIX futures near the close and bought heavily into a rising market on 5 February 2018. Daily rebalancing rules create predictable flows in the very instruments that arbitrageurs and hedgers rely on.', 'A fictional inverse (−1×) product and a fictional 2× long product each start the day with assets of 1,000 points and track the same futures index. The index rises 20% in one day. For each product compute the end-of-day assets, the exposure after the move, the target exposure, and the futures it must trade at the close.', "The inverse product's assets fall to 1,000 × (1 − 0.20) = 800; its exposure after the move is −1,000 × 1.20 = −1,200 against a target of −800, so it buys 400. The 2× product's assets rise to 1,000 × 1.40 = 1,400; its exposure is 2,000 × 1.20 = 2,400 against a target of 2,800, so it also buys 400. Together they buy 800 of futures into the rise, 40% of their combined starting assets, and the formula A·L(L − 1)·r shows why both buy. The limitation: these are fictional products, and the price impact of such flows depends on the timing of the rebalance, the futures roll and the depth of the market at the close, none of which this arithmetic models."),
    ('42.8', 'ml_pipeline', 'The scikit-learn guide to common pitfalls explains that preprocessing and feature selection must be learned on training data. A pair screen is feature selection, so it must be fitted on an earlier window than the tests it feeds.', 'A fictional ranking model scores all 190 pairs with features from window 1 and keeps the top ten. On window 2, the ten cointegration p-values are 0.002, 0.006, 0.028, 0.07, 0.15, 0.3, 0.5, 0.6, 0.8 and 0.9. Apply BH and BY at q = 0.10, treating the ten as the family, and say what FDR control at 10% does and does not promise about these picks.', "BH's thresholds are 0.01k: 0.002, 0.006 and 0.028 pass at ranks 1 to 3, and no later rank passes (0.07 > 0.04), so BH selects 3. BY divides by c(10) = 2.928968: rank 2 passes (0.006 ≤ 0.00683) but rank 3 fails (0.028 > 0.01024), so BY selects 2. Because the screen used only window 1, a family of ten is legitimate. FDR control at 10% means that, averaged over repeated samples, at most a tenth of BH's selections are false; read loosely, about 0.3 of these three picks. The limitation: the guarantee assumes valid p-values, and cointegration p-values rest on asymptotic tables, pairs that share a leg are dependent, and the selected pairs still need a third window before anyone trusts their stability."),
    ('42.9', 'ltcm', "The President's Working Group report describes positions that looked diversified but moved together when liquidity disappeared. A set of neutral spread books can look diversified in calm data and then lose together when their residuals become correlated in a stress.", 'The Cedar desk runs three fictional neutral books, each with a daily P&L standard deviation of 0.4 per 100 gross. In calm data their pairwise correlation is 0.1; in a stress it rises to 0.9. Compute the standard deviation of the combined daily P&L in each case, and the ratio between them.', 'For three books with equal standard deviation σ and pairwise correlation ρ, the combined standard deviation is σ√(3 + 6ρ). In calm data it is 0.4 × √3.6 = 0.759; in the stress it is 0.4 × √8.4 = 1.159, 1.53 times larger, so the risk budget set on calm data is exceeded by half without any book changing its positions. The limitation: the numbers are illustrative, and the correlation in a stress is not known in advance; it depends on who else holds similar positions and on how funding and margin respond, which this calculation does not model.'),
]
