"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 31.1-31.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_portfolio_optimization.py."""

LESSONS = [
    {
        "id": '31.1',
        "part": 1,
        "title": "Mean–variance optimization: Merton's frontier, estimation error and shrinkage",
        "objective": "Derive the efficient frontier in closed form with Merton's constants, compute the minimum-variance and tangency portfolios, measure how weights respond to input errors, and shrink a covariance matrix toward a stated target.",
        "principle": r"""Lesson 2.10 built portfolio variance from a covariance matrix, Lesson 3.3 set up the mean–variance problem and named the error-maximization critique, and Lesson 2.39 showed how $w=(\delta\Sigma)^{-1}\mu$ amplifies errors in the means. This lesson solves the problem in closed form, reads the geometry of the solution, and then treats the covariance matrix itself as an estimate that can be improved.

**The problem and its assumptions.** For $n$ risky assets with expected returns $\mu$ and a positive-definite covariance matrix $\Sigma$, Markowitz (1952) asks for the portfolio with the least variance at a chosen expected return $m$:
$$\min_w\ \tfrac12\,w^\top\Sigma w\quad\text{subject to}\quad w^\top\mu=m,\quad w^\top\mathbf 1=1 .$$
The model has one period, the investor cares only about mean and variance (quadratic utility, or jointly normal returns), short positions are allowed, and $\mu$ and $\Sigma$ are treated as known.

**Merton's constants.** The first-order condition of the Lagrangian is $\Sigma w=\lambda_1\mu+\lambda_2\mathbf 1$, so every solution is a combination of $\Sigma^{-1}\mu$ and $\Sigma^{-1}\mathbf 1$. Merton (1972) collects four scalars:
$$A=\mathbf 1^\top\Sigma^{-1}\mu,\qquad B=\mu^\top\Sigma^{-1}\mu,\qquad C=\mathbf 1^\top\Sigma^{-1}\mathbf 1,\qquad D=BC-A^2 .$$
$B$ and $C$ are positive because $\Sigma^{-1}$ is positive definite, and $D>0$ by the Cauchy–Schwarz inequality in the $\Sigma^{-1}$ inner product unless every mean is equal. Putting $w$ back into the two constraints gives a 2×2 linear system for the multipliers, and solving it yields the frontier
$$w(m)=g+h\,m,\qquad g=\frac{B\,\Sigma^{-1}\mathbf 1-A\,\Sigma^{-1}\mu}{D},\qquad h=\frac{C\,\Sigma^{-1}\mu-A\,\Sigma^{-1}\mathbf 1}{D},\qquad \sigma^2(m)=\frac{Cm^2-2Am+B}{D}.$$
Three facts follow.
- **The global minimum-variance (GMV) portfolio** sits at the vertex of the parabola: $m=A/C$, $\sigma^2=C^{-1}$ and $w=\Sigma^{-1}\mathbf 1/C$. It does not depend on $\mu$ at all, which is why practitioners who distrust their means often start there.
- **Two-fund separation.** The weights are affine in $m$, so any two distinct frontier portfolios span the whole frontier. A target $m$ is reached by holding $\lambda$ in one fund and $(1-\lambda)$ in the other, with $\lambda$ fixed by their means. A target beyond both funds needs $\lambda>1$, a short position in one of them.
- **Only the upper branch is efficient.** In the $(\sigma,m)$ plane the frontier is a hyperbola whose asymptotes have slope $\pm\sqrt{D/C}$; points with $m<A/C$ are dominated.

**Adding a riskless asset.** With a riskless rate $r$, every efficient investor holds cash and one risky portfolio, the one with the highest Sharpe ratio. Maximizing $(w^\top\mu-r)/\sqrt{w^\top\Sigma w}$ gives the tangency portfolio
$$w_T=\frac{\Sigma^{-1}(\mu-r\mathbf 1)}{A-Cr},\qquad \text{SR}_T^2=(\mu-r\mathbf 1)^\top\Sigma^{-1}(\mu-r\mathbf 1)=B-2Ar+Cr^2 .$$
It lies on the efficient branch only when $r<A/C$, the GMV mean. Otherwise $A-Cr\le 0$, and the formula returns a portfolio on the wrong branch or divides by zero. The line from $r$ through $w_T$ dominates every risky-only point except $w_T$ itself.

**Why estimates break the optimizer.** In practice $\mu$ and $\Sigma$ are estimates, and the weights are a linear map of the means through $\Sigma^{-1}$. Write $\Sigma=\sum_k\lambda_k v_kv_k^\top$ with eigenvalues $\lambda_1\ge\dots\ge\lambda_n>0$. Then $\Sigma^{-1}=\sum_k v_kv_k^\top/\lambda_k$, and an error $\varepsilon$ in the means moves the unnormalized weights by $\sum_k(v_k^\top\varepsilon)\,v_k/\lambda_k$. An error aligned with the smallest-eigenvalue direction, typically a long–short spread between similar assets, is multiplied by $\lambda_n^{-1}$. The condition number $\lambda_1/\lambda_n$ measures how unequal that amplification is. Michaud (1989) called the result error maximization: the optimizer favors the assets whose means are overestimated and whose risks are underestimated, so the "optimal" portfolio partly portrays estimation error. Sample eigenvalues make it worse, because the largest are biased up and the smallest biased down (Lesson 3.22).

**Ledoit–Wolf shrinkage.** Ledoit and Wolf (2004) replace the sample covariance matrix $S$ of $p$ assets by a convex combination with a structured target, the identity scaled by the average variance:
$$\hat\Sigma=(1-\delta)\,S+\delta\,\bar m\,I_p,\qquad \bar m=\operatorname{tr}(S)/p ,$$
where $I_p$ is the $p\times p$ identity matrix.
Because the target is a multiple of $I_p$, the eigenvectors are unchanged and each eigenvalue moves linearly toward the average, $\hat\lambda_k=(1-\delta)\lambda_k+\delta\bar m$. The trace is preserved, the smallest eigenvalue rises and the condition number falls, so $\hat\Sigma$ is always invertible and well conditioned. The paper chooses $\delta$ to minimize expected squared Frobenius loss. Stated without derivation, with $\lVert M\rVert^2=\operatorname{tr}(MM^\top)/p$ and $T$ demeaned observation vectors $x_t$, the estimated intensity is
$$d^2=\lVert S-\bar m I_p\rVert^2,\qquad \bar b^2=\frac{1}{T^2}\sum_{t=1}^{T}\lVert x_tx_t^\top-S\rVert^2,\qquad b^2=\min(\bar b^2,d^2),\qquad \delta^*=b^2/d^2 .$$
Here $\bar b^2$ estimates how noisy $S$ is and $d^2$ how far $S$ sits from the target: noisier data, or a sample already close to the target, both call for more shrinkage. The price of this target is that it treats all variances as interchangeable. That suits a large universe of stocks with similar risk. For asset classes with very different volatilities it also pulls every variance toward the average, which changes the risk estimate itself, not only its noise. A common alternative keeps each asset's own variance and shrinks only the correlations, for example toward their average, which is called a constant-correlation target.

**Evidence.** Theoretical model: Merton's frontier algebra and the shrinkage formula applied to fictional inputs. No figure in this lesson, including the failure case in the workflow, is estimated from market data.""",
        "case": r"""The fictional Cedar multi-asset fund holds three sleeves: IDX equities, SBN bonds and gold. Its annual inputs are expected returns of 9%, 6% and 4%, volatilities of 20%, 7% and 15%, and correlations of 0.1 (equity–bond), 0.2 (equity–gold) and 0.3 (bond–gold). The riskless rate is 3%.

**Step 1: the covariance matrix and its inverse.** $\Sigma_{ij}=\rho_{ij}\sigma_i\sigma_j$ gives variances 0.0400, 0.0049 and 0.0225, and covariances 0.00140 (equity–bond), 0.00600 (equity–gold) and 0.00315 (bond–gold). The determinant is $\det\Sigma=3.8455\times10^{-6}$, and the cofactors divided by it give
$$\Sigma^{-1}=\begin{pmatrix}26.0894&-3.2765&-6.4985\\-3.2765&224.6770&-30.5810\\-6.4985&-30.5810&50.4587\end{pmatrix}.$$
The bond's diagonal entry dominates. It is the lowest-variance asset, so each unit of its mean buys the most weight.

**Step 2: Merton's constants.** The row sums give $\Sigma^{-1}\mathbf 1=(16.3144,\ 190.8194,\ 13.3792)$, and $\Sigma^{-1}\mu$ has equity entry 1.891519. Hence $A=13.4526$, $B=0.871931$, $C=220.5131$ and $D=11.2989$.

**Step 3: the GMV portfolio.** Its weights are $\Sigma^{-1}\mathbf 1/C$, that is 7.40% equities, 86.53% bonds and 6.07% gold, with mean $A/C=6.1006\%$ and volatility $\sqrt{1/C}=6.7342\%$.

**Step 4: the tangency portfolio at 3%.** The GMV mean, 6.10%, is above the riskless rate, so the tangency portfolio exists. The denominator is $A-Cr=6.837242$, and the weights are 20.51%, 91.23% and −11.74%. The portfolio's mean is 6.8500%, its volatility 7.5040% and its Sharpe ratio 0.5131, the same as $\sqrt{B-2Ar+Cr^2}$. Gold is shorted: its mean is only one point above cash, and it is positively correlated with both other sleeves, so the optimizer uses it as a hedge.

**Step 5: a frontier point at 7%.** The weights $g+0.07\,h$ are 23.13%, 92.17% and −15.30%, with volatility 7.8189%, matching the parabola. By two-fund separation the same portfolio is $\lambda=(0.07-0.061006)/(0.068500-0.061006)=1.2001$ in the tangency portfolio and −0.2001 in the GMV, and the mix reproduces the 23.13% equity weight. With cash available, 7% is reached more cheaply. Hold 1.0390 in the tangency portfolio, borrowing 3.90% at the riskless rate, for a volatility of 7.7963%, below the 7.8189% of the risky-only frontier.

**Step 6: sensitivity to the means.** Raise the equity mean by one point to 10%. The tangency portfolio becomes 23.76%, 88.64% and −12.40%. The equity weight rises 3.25 points and the bond weight falls 2.59 points. The response is mild because this $\Sigma$ is well conditioned. Power iteration gives eigenvalues 0.042000, 0.021051 and 0.004349, so the condition number is 9.6562. The point of the exercise is the scale of the inputs: a one-point error is small next to sampling error, since ten years of 20%-volatility returns leave a standard error of about 6.3 points on the mean (Lesson 2.39).

**Step 7: shrinking the covariance matrix.** Treat $\Sigma$ as a sample estimate and shrink it with a fixed $\delta=0.3$ toward $\bar m I_p$. The average variance is $\bar m=(0.04+0.0049+0.0225)/3=0.022467$. The eigenvalues become 0.036140, 0.021476 and 0.009785, each equal to $(1-\delta)\lambda_k+\delta\bar m$. The condition number falls to 3.6935, and the trace stays at 0.0674. The shrunk GMV portfolio is 15.67%, 62.34% and 21.99%, and the shrunk tangency portfolio is 38.34%, 64.95% and −3.29%. Read the bond line carefully, though. The target raised the bond's volatility from 7% to 10.0846%, and that rewrite of its risk, more than any noise reduction, cut its GMV weight by 24 points. Shrinking only the correlations toward their average of 0.2, with the same $\delta$, gives a GMV of 6.30%, 86.01% and 7.69% and a tangency portfolio of 19.87%, 90.13% and −10.00%. These barely move, because the three correlations already sit close to their mean. The shrinkage target is a modelling choice with consequences, and an estimated $\delta^*$ is optimal only relative to the target you chose.""",
        "workflow": r"""**Tools.** Never invert a covariance matrix explicitly in production; solve linear systems instead. scikit-learn implements the Ledoit–Wolf estimator with the same scaled-identity target, and cvxpy handles the constrained versions. The recipe below was checked with numpy 2.5, scikit-learn 1.9 and cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp
from sklearn.covariance import LedoitWolf, ShrunkCovariance

# X: T x n array of point-in-time returns; mu and rf in the same units as X.
lw = LedoitWolf().fit(X)                 # target: (trace(S) / n) * identity
S_lw, delta = lw.covariance_, lw.shrinkage_
S_fix = ShrunkCovariance(shrinkage=0.3).fit(X).covariance_   # fixed delta

one = np.ones(X.shape[1])
x1 = np.linalg.solve(S_lw, one)          # Sigma^{-1} 1
xm = np.linalg.solve(S_lw, mu)           # Sigma^{-1} mu
A, B, C = one @ xm, mu @ xm, one @ x1
w_gmv = x1 / C
w_tan = (xm - rf * x1) / (A - C * rf)    # valid only when A - C * rf > 0
print(np.linalg.cond(S_lw), delta)

w = cp.Variable(len(mu))                 # long-only frontier point
prob = cp.Problem(cp.Minimize(cp.quad_form(w, S_fix)),
                  [mu @ w == m_target, cp.sum(w) == 1, w >= 0])
prob.solve()
```

Both scikit-learn estimators demean the data and divide by $T$, not $T-1$. Keep returns, means and the riskless rate in one unit, monthly or annual, before you form $A$, $B$ and $C$.

**Diagnostics.**
- Check $A-Cr>0$ before you report a tangency portfolio. If the riskless rate is above the GMV mean, the formula silently returns the inefficient branch.
- Recompute each frontier point two ways, from $g+hm$ and from a two-fund mix, and compare its variance with the parabola. Agreement checks your inverse.
- Report `np.linalg.cond` of every covariance matrix you optimize with, and the eigenvalues before and after shrinkage.
- Bump each mean by ±1 point and each volatility by ±10% and report the largest weight change. A portfolio whose weights swing by tens of points under such bumps is a statement about the inputs, not about the assets.
- Compare the shrunk variances with the sample variances. If the target moved an asset's volatility by more than its own sampling error, the target, not the data, is setting your weights.

**Failure modes.**
- Feeding historical sample means into the tangency formula. The means are far noisier than the covariances, and the optimizer maximizes their errors.
- Using a scaled-identity target for a few heterogeneous asset classes, as in Step 7. Prefer shrinking correlations, or standardize the returns, shrink the correlation matrix, and scale back.
- Reading the in-sample frontier as attainable. Its volatilities are optimistic because the weights were fitted to the same estimates.
- Mixing units: annual means with a monthly covariance matrix changes $B$, $A$ and the tangency portfolio, not just their scale.

**When the model fails.** The closed form takes $\Sigma$ as known. Suppose a short sample had put the equity–gold correlation at 0.9 instead of 0.2, with every other input unchanged. The condition number rises from 9.6562 to 32.4411. The tangency formula still applies, because $A-Cr=8.5495>0$, but it now returns 116.91% equities, 137.42% bonds and −154.33% gold, a gross exposure of 4.0866 times capital. That is long equities and bonds against a large short in gold, the direction in which the noisy matrix sees the least risk. The one-point rise in the equity mean that moved the Step 6 weights by about three points now moves equities by 12.29 points and gold by −15.43. If the correlation of 0.2 is the truth, the damage is large: the portfolio plans a volatility of 10.5932% but carries 29.4958%, and its Sharpe ratio is 0.3253 instead of the planned 0.9057, well below the 0.5131 of the true tangency portfolio in Step 4. Two of the diagnostics above flag the problem before any trade: the condition number, which more than tripled, and the one-point bump, which moved a weight by more than fifteen points.

**What to report.** The estimation window and frequency, the covariance estimator with its target and intensity, the riskless rate, whether shorts were allowed, the GMV and tangency weights, the condition number, and the weight changes under the bumps above. None of this is a recommendation to hold any portfolio.""",
        "formula": 'w(m)=\\frac{B\\,\\Sigma^{-1}\\mathbf 1-A\\,\\Sigma^{-1}\\mu}{D}+\\frac{C\\,\\Sigma^{-1}\\mu-A\\,\\Sigma^{-1}\\mathbf 1}{D}\\,m,\\qquad \\sigma^2(m)=\\frac{Cm^2-2Am+B}{D},\\qquad w_T=\\frac{\\Sigma^{-1}(\\mu-r\\mathbf 1)}{A-Cr},\\qquad \\hat\\Sigma=(1-\\delta)S+\\delta\\,\\frac{\\operatorname{tr}S}{p}\\,I',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar multi-asset fund: IDX equities, SBN bonds, gold. Annual, decimals.
m1 = 0.09
m2 = 0.06
m3 = 0.04
v1 = 0.20
v2 = 0.07
v3 = 0.15
r12 = 0.1
r13 = 0.2
r23 = 0.3
rf = 0.03

def inv3(a11, a12, a13, a22, a23, a33):
    # Symmetric 3x3 inverse by cofactors: [det, i11, i12, i13, i22, i23, i33].
    c11 = a22 * a33 - a23 * a23
    c12 = a23 * a13 - a12 * a33
    c13 = a12 * a23 - a22 * a13
    c22 = a11 * a33 - a13 * a13
    c23 = a12 * a13 - a11 * a23
    c33 = a11 * a22 - a12 * a12
    det = a11 * c11 + a12 * c12 + a13 * c13
    return [det, c11 / det, c12 / det, c13 / det, c22 / det, c23 / det, c33 / det]

def mul(m, x1, x2, x3):
    # m = [det, i11, i12, i13, i22, i23, i33]; returns the matrix times x.
    return [m[1] * x1 + m[2] * x2 + m[3] * x3,
            m[2] * x1 + m[4] * x2 + m[5] * x3,
            m[3] * x1 + m[5] * x2 + m[6] * x3]

def pvar(s, w1, w2, w3):
    # s = [s11, s12, s13, s22, s23, s33]
    return (w1 * w1 * s[0] + w2 * w2 * s[3] + w3 * w3 * s[5]
            + 2 * (w1 * w2 * s[1] + w1 * w3 * s[2] + w2 * w3 * s[4]))

def pct(x):
    return f"{x * 100:.2f}"

# Step 1: covariance matrix and its inverse.
s11 = v1 * v1
s22 = v2 * v2
s33 = v3 * v3
s12 = r12 * v1 * v2
s13 = r13 * v1 * v3
s23 = r23 * v2 * v3
S = [s11, s12, s13, s22, s23, s33]
inv = inv3(s11, s12, s13, s22, s23, s33)
print("Covariance equity-bond:", f"{s12:.5f}")
print("Covariance bond-gold:", f"{s23:.5f}")
print("Determinant of Sigma:", f"{inv[0]:.4e}")
print("Inverse entry equity-equity:", f"{inv[1]:.4f}")
print("Inverse entry bond-bond:", f"{inv[4]:.4f}")
print("Inverse entry bond-gold:", f"{inv[5]:.4f}")

# Step 2: Merton's constants.
x1 = mul(inv, 1.0, 1.0, 1.0)
xm = mul(inv, m1, m2, m3)
A = xm[0] + xm[1] + xm[2]
B = m1 * xm[0] + m2 * xm[1] + m3 * xm[2]
C = x1[0] + x1[1] + x1[2]
D = B * C - A * A
print("Sigma^-1 1, equity:", f"{x1[0]:.4f}")
print("Sigma^-1 mu, equity:", f"{xm[0]:.6f}")
print("A:", f"{A:.4f}")
print("B:", f"{B:.6f}")
print("C:", f"{C:.4f}")
print("D:", f"{D:.4f}")

# Step 3: global minimum variance.
g1 = x1[0] / C
g2 = x1[1] / C
g3 = x1[2] / C
print("GMV weights percent:", pct(g1), pct(g2), pct(g3))
print("GMV equity weight percent:", pct(g1))
print("GMV bond weight percent:", pct(g2))
print("GMV mean percent:", f"{A / C * 100:.4f}")
print("GMV volatility percent:", f"{sqrt(1 / C) * 100:.4f}")

# Step 4: tangency portfolio at rf.
e1 = xm[0] - rf * x1[0]
e2 = xm[1] - rf * x1[1]
e3 = xm[2] - rf * x1[2]
den = e1 + e2 + e3
print("A - C rf:", f"{den:.6f}")
t1 = e1 / den
t2 = e2 / den
t3 = e3 / den
mt = t1 * m1 + t2 * m2 + t3 * m3
vt = sqrt(pvar(S, t1, t2, t3))
print("Tangency weights percent:", pct(t1), pct(t2), pct(t3))
print("Tangency gold weight percent:", pct(t3))
print("Tangency mean percent:", f"{mt * 100:.4f}")
print("Tangency volatility percent:", f"{vt * 100:.4f}")
print("Tangency Sharpe ratio:", f"{(mt - rf) / vt:.4f}")
print("Sharpe from B - 2Ar + Cr^2:", f"{sqrt(B - 2 * A * rf + C * rf * rf):.4f}")

# Step 5: a frontier point at a 7 percent target, three ways.
m = 0.07
f1 = (B * x1[0] - A * xm[0]) / D + (C * xm[0] - A * x1[0]) / D * m
f2 = (B * x1[1] - A * xm[1]) / D + (C * xm[1] - A * x1[1]) / D * m
f3 = (B * x1[2] - A * xm[2]) / D + (C * xm[2] - A * x1[2]) / D * m
print("Frontier weights at 7 percent:", pct(f1), pct(f2), pct(f3))
print("Frontier equity weight at 7 percent:", pct(f1))
print("Frontier volatility at 7 percent:", f"{sqrt(pvar(S, f1, f2, f3)) * 100:.4f}")
print("Volatility from the parabola:", f"{sqrt((C * m * m - 2 * A * m + B) / D) * 100:.4f}")
lam = (m - A / C) / (mt - A / C)
print("Two-fund weight on tangency:", f"{lam:.4f}")
print("Two-fund equity weight percent:", pct((1 - lam) * g1 + lam * t1))
k = (m - rf) / (mt - rf)
print("Weight in tangency with cash:", f"{k:.4f}")
print("Volatility with cash at 7 percent:", f"{k * vt * 100:.4f}")

# Step 6: raise the equity mean by one point (adds 0.01 times column 1 of the inverse).
p1 = xm[0] + 0.01 * inv[1] - rf * x1[0]
p2 = xm[1] + 0.01 * inv[2] - rf * x1[1]
p3 = xm[2] + 0.01 * inv[3] - rf * x1[2]
pd = p1 + p2 + p3
print("Perturbed tangency percent:", pct(p1 / pd), pct(p2 / pd), pct(p3 / pd))
print("Change in equity weight, points:", f"{(p1 / pd - t1) * 100:.2f}")
print("Change in bond weight, points:", f"{(p2 / pd - t2) * 100:.2f}")

# Eigenvalues: power iteration on Sigma and on its inverse; the middle one from the trace.
def top_eig(a, b, c, d, e, f):
    y1 = 1.0
    y2 = 0.5
    y3 = 0.25
    lam_k = 0.0
    for it in range(120):
        z1 = a * y1 + b * y2 + c * y3
        z2 = b * y1 + d * y2 + e * y3
        z3 = c * y1 + e * y2 + f * y3
        lam_k = (y1 * z1 + y2 * z2 + y3 * z3) / (y1 * y1 + y2 * y2 + y3 * y3)
        nz = sqrt(z1 * z1 + z2 * z2 + z3 * z3)
        y1 = z1 / nz
        y2 = z2 / nz
        y3 = z3 / nz
    return lam_k

def eigs(s):
    big = top_eig(s[0], s[1], s[2], s[3], s[4], s[5])
    iv = inv3(s[0], s[1], s[2], s[3], s[4], s[5])
    small = 1 / top_eig(iv[1], iv[2], iv[3], iv[4], iv[5], iv[6])
    mid = s[0] + s[3] + s[5] - big - small
    return [big, mid, small]

ev = eigs(S)
print("Eigenvalues of Sigma:", f"{ev[0]:.6f}", f"{ev[1]:.6f}", f"{ev[2]:.6f}")
print("Smallest eigenvalue of Sigma:", f"{ev[2]:.6f}")
print("Condition number of Sigma:", f"{ev[0] / ev[2]:.4f}")

# Step 7: shrinkage toward the scaled identity with a fixed delta.
delta = 0.3
mbar = (s11 + s22 + s33) / 3
h11 = (1 - delta) * s11 + delta * mbar
h22 = (1 - delta) * s22 + delta * mbar
h33 = (1 - delta) * s33 + delta * mbar
h12 = (1 - delta) * s12
h13 = (1 - delta) * s13
h23 = (1 - delta) * s23
H = [h11, h12, h13, h22, h23, h33]
print("Average variance mbar:", f"{mbar:.6f}")
print("Shrunk bond volatility percent:", f"{sqrt(h22) * 100:.4f}")
evh = eigs(H)
print("Shrunk eigenvalues:", f"{evh[0]:.6f}", f"{evh[1]:.6f}", f"{evh[2]:.6f}")
print("Shrunk smallest eigenvalue:", f"{evh[2]:.6f}")
print("Check 0.7 lambda + 0.3 mbar:", f"{(1 - delta) * ev[2] + delta * mbar:.6f}")
print("Shrunk condition number:", f"{evh[0] / evh[2]:.4f}")
print("Shrunk trace:", f"{h11 + h22 + h33:.4f}")
invh = inv3(h11, h12, h13, h22, h23, h33)
y1 = mul(invh, 1.0, 1.0, 1.0)
yc = y1[0] + y1[1] + y1[2]
print("Shrunk GMV percent:", pct(y1[0] / yc), pct(y1[1] / yc), pct(y1[2] / yc))
print("Shrunk GMV bond weight percent:", pct(y1[1] / yc))
ye = mul(invh, m1 - rf, m2 - rf, m3 - rf)
ys = ye[0] + ye[1] + ye[2]
print("Shrunk tangency percent:", pct(ye[0] / ys), pct(ye[1] / ys), pct(ye[2] / ys))
print("Shrunk tangency equity weight percent:", pct(ye[0] / ys))

# Alternative: keep the variances, shrink the correlations toward their average.
rbar = (r12 + r13 + r23) / 3
k12 = ((1 - delta) * r12 + delta * rbar) * v1 * v2
k13 = ((1 - delta) * r13 + delta * rbar) * v1 * v3
k23 = ((1 - delta) * r23 + delta * rbar) * v2 * v3
invc = inv3(s11, k12, k13, s22, k23, s33)
z1 = mul(invc, 1.0, 1.0, 1.0)
zc = z1[0] + z1[1] + z1[2]
print("Correlation-shrunk GMV percent:", pct(z1[0] / zc), pct(z1[1] / zc), pct(z1[2] / zc))
print("Correlation-shrunk GMV bond weight percent:", pct(z1[1] / zc))
ze = mul(invc, m1 - rf, m2 - rf, m3 - rf)
zs = ze[0] + ze[1] + ze[2]
print("Correlation-shrunk tangency percent:", pct(ze[0] / zs), pct(ze[1] / zs), pct(ze[2] / zs))

# When the model fails: a short sample puts the equity-gold correlation at 0.9 instead of 0.2.
n13 = 0.9 * v1 * v3
N = [s11, s12, n13, s22, s23, s33]
evn = eigs(N)
print("Near-singular condition number:", f"{evn[0] / evn[2]:.4f}")
invn = inv3(s11, s12, n13, s22, s23, s33)
ne = mul(invn, m1 - rf, m2 - rf, m3 - rf)
ns = ne[0] + ne[1] + ne[2]
n1 = ne[0] / ns
n2 = ne[1] / ns
n3 = ne[2] / ns
print("Near-singular A - C rf:", f"{ns:.4f}")
print("Near-singular tangency percent:", pct(n1), pct(n2), pct(n3))
print("Near-singular tangency equity weight percent:", pct(n1))
print("Near-singular tangency bond weight percent:", pct(n2))
print("Near-singular tangency gold weight percent:", pct(n3))
print("Near-singular gross exposure:", f"{abs(n1) + abs(n2) + abs(n3):.4f}")
nb = mul(invn, m1 + 0.01 - rf, m2 - rf, m3 - rf)
nbs = nb[0] + nb[1] + nb[2]
print("Near-singular equity weight change after the bump, points:", f"{(nb[0] / nbs - n1) * 100:.2f}")
print("Near-singular gold weight change after the bump, points:", f"{(nb[2] / nbs - n3) * 100:.2f}")
# Planned risk uses the noisy matrix; realized risk uses the matrix of Step 1.
nm = n1 * m1 + n2 * m2 + n3 * m3
nvp = sqrt(pvar(N, n1, n2, n3))
nvr = sqrt(pvar(S, n1, n2, n3))
print("Near-singular planned volatility percent:", f"{nvp * 100:.4f}")
print("Near-singular realized volatility percent:", f"{nvr * 100:.4f}")
print("Near-singular planned Sharpe ratio:", f"{(nm - rf) / nvp:.4f}")
print("Near-singular realized Sharpe ratio:", f"{(nm - rf) / nvr:.4f}")""",
        "expected": None,
        "task": "Cedar's committee revises the expected returns to 8% for equities, 5.5% for bonds and 4.5% for gold, keeps the volatilities (20%, 7%, 15%) and correlations (0.1, 0.2, 0.3), and uses a riskless rate of 2.5%. Compute A, B, C and D; the GMV weights, mean and volatility; the tangency weights and Sharpe ratio; and the frontier weights and volatility at a 6.5% target, with the two-fund weight on the tangency portfolio. Then shrink the covariance matrix with a fixed δ = 0.2 toward the scaled identity and recompute the GMV weights and the bond's volatility. Explain why the GMV portfolio is identical to the one in the worked example, and what drives the change in its bond weight after shrinkage.",
        "solution": "The covariance matrix and its inverse are unchanged, so C = 220.5131. With the new means, A = 12.4023, B = 0.721801 and D = BC − A² = 5.3497. The GMV weights are Σ⁻¹1/C = 7.40%, 86.53% and 6.07%, the same as before, with mean A/C = 5.6243% and volatility √(1/C) = 6.7342%. The tangency denominator is A − Cr = 12.4023 − 220.5131 × 0.025 = 6.8895 > 0, and the weights are 17.51%, 86.34% and −3.86%, with mean 5.9764%, volatility 7.1035% and Sharpe ratio √(B − 2Ar + Cr²) = √0.239507 = 0.4894. At a 6.5% target the frontier weights are 32.56%, 86.06% and −18.61%, with volatility 8.7726%; the two-fund weight is λ = (0.065 − 0.056243)/(0.059764 − 0.056243) = 2.4868 on the tangency portfolio and −1.4868 on the GMV, because the target lies far beyond the tangency mean. Shrinkage: the average variance is 0.022467, so the shrunk bond variance is 0.8 × 0.0049 + 0.2 × 0.022467 = 0.008413, a volatility of 9.17%, and the shrunk GMV is 13.07%, 68.99% and 17.95%. The GMV portfolio depends only on Σ, through Σ⁻¹1/C, so revising the means cannot move it. Its bond weight falls after shrinkage mainly because the scaled-identity target raises the bond's estimated volatility from 7% to 9.17%, not because the correlations changed; shrinking only the correlations would leave it near 86%.",
        "questions": [
            ('A three-asset universe has Merton constants A = 10, B = 0.8 and C = 200, with returns in annual decimals. What are the expected return and volatility of its global minimum-variance portfolio?', '5.00% and 7.07%', '5.00% and 0.50%', '8.00% and 7.07%', 'The GMV mean is A/C = 10/200 = 5.00%, and its variance is 1/C = 0.005, so its volatility is √0.005 = 7.07%. The figure 0.50% reports the variance as if it were a volatility. The figure 8.00% is B/A, the mean of the portfolio Σ⁻¹μ/A, which is another frontier portfolio, not the minimum-variance one.'),
            ('You shrink a sample covariance matrix S of p assets toward the scaled identity, (1 − δ)S + δ(tr S/p)I, with 0 < δ < 1. What happens to its eigenvectors and eigenvalues?', 'Eigenvectors stay fixed; each eigenvalue moves toward their mean', 'Eigenvalues stay fixed; the eigenvectors rotate toward the axes', 'Both change, and the trace falls by the factor (1 − δ) overall', 'Any vector v with Sv = λv also satisfies [(1 − δ)S + δm̄I]v = [(1 − δ)λ + δm̄]v, so the eigenvectors are unchanged and each eigenvalue moves linearly toward m̄ = tr S/p, the mean eigenvalue. The trace is (1 − δ)tr S + δ p m̄ = tr S, so it is preserved, not reduced. Rotation toward the axes would require a diagonal target that differs from a multiple of I.'),
            ('On an efficient frontier without a riskless asset, the GMV portfolio has an expected return of 5% and another frontier portfolio P has 8%. Which mix of the two gives the frontier portfolio with an expected return of 9.5%?', '150% in P and −50% in the GMV', '75% in P and 25% in the GMV', '119% in P and −19% in the GMV', "Frontier weights are affine in the target mean, so any two frontier portfolios span the frontier. The weight on P solves 5% + λ(8% − 5%) = 9.5%, so λ = 4.5/3 = 1.5 and the GMV weight is −0.5. The 75/25 mix inverts the ratio and returns only 7.25%. The 119% figure is 9.5/8, which ignores the GMV portfolio's own 5% return."),
            ('A universe has Merton constants A = 10, B = 0.8 and C = 200, and the riskless rate is 2%. What is the highest Sharpe ratio any portfolio of these assets can reach?', '0.69', '0.89', '0.55', "Since r = 2% is below the GMV mean A/C = 5%, the tangency portfolio exists, and its squared Sharpe ratio is B − 2Ar + Cr² = 0.8 − 0.4 + 0.08 = 0.48, so SR = 0.69. The figure 0.89 is √B, the answer only when the riskless rate is zero. The figure 0.55 is √(D/C) = √(60/200), the slope of the frontier's asymptote, which no portfolio attains."),
        ],
        "references": [
            ('Markowitz 1952 · Portfolio Selection', 'https://doi.org/10.1111/j.1540-6261.1952.tb01525.x'),
            ('Merton 1972 · An Analytic Derivation of the Efficient Portfolio Frontier', 'https://doi.org/10.2307/2329621'),
            ("Michaud 1989 · The Markowitz Optimization Enigma: Is 'Optimized' Optimal?", 'https://doi.org/10.2469/faj.v45.n1.31'),
            ('Ledoit & Wolf 2004 · A well-conditioned estimator for large-dimensional covariance matrices', 'https://doi.org/10.1016/S0047-259X(03)00096-4'),
        ],
        "terms": [
            ('Global minimum-variance portfolio', 'The fully invested portfolio with the lowest possible variance, Σ⁻¹1 divided by 1ᵀΣ⁻¹1. It uses the covariance matrix only, so errors in expected returns cannot move it.'),
            ('Two-fund separation', 'Every mean–variance frontier portfolio is a combination of any two distinct frontier portfolios, because the optimal weights are an affine function of the target return.'),
            ('Shrinkage intensity', 'The weight δ placed on a structured target when a sample covariance matrix is blended with it. Ledoit and Wolf estimate it from the data to minimize expected squared Frobenius loss for their chosen target.'),
        ],
    },
    {
        "id": '31.2',
        "part": 1,
        "title": 'Black–Litterman in practice: calibration, confidence and constraints',
        "objective": 'Calibrate a Black–Litterman allocation consistently, read a view against equilibrium, convert a stated confidence into Ω, avoid the τ and δ traps, and explain why long-only constraints act like covariance shrinkage.',
        "principle": r"""Lesson 2.39 derived the Black–Litterman posterior, showed that the tilt lies only along the rows of $P$, and showed that the posterior mean depends on $\tau$ and $\Omega$ only through $\Omega/\tau$. This lesson assumes those results and turns to the decisions a portfolio team makes when it runs the model (Black and Litterman 1992) on a real allocation: units, the reference portfolio, how confident a view is, which covariance and risk aversion enter the optimizer, and what happens once constraints are added.

**Equilibrium returns are a calibration, so units come first.** Reverse optimization sets $\pi=\delta\Sigma w_{\text{ref}}$. Here $\pi$ is a vector of expected **excess** returns over the same riskless rate and horizon as $\Sigma$, and $\delta=w_{\text{ref}}^\top\pi/w_{\text{ref}}^\top\Sigma w_{\text{ref}}$ is the reference portfolio's excess return per unit of variance. For a multi-asset fund the reference is usually its strategic benchmark rather than a world market portfolio. Then $\pi$ answers a narrow question: which expected returns would make that benchmark optimal for an unconstrained mean–variance investor with risk aversion $\delta$? Annual means with a monthly $\Sigma$, total returns mixed with excess returns, or a stale benchmark all give a prior that is consistent only with itself.

**What moves the weights is the disagreement, not the view.** For one view, the tilt is proportional to $Q-P\pi$. A view that sounds bullish ("equities will beat gold by three points") is bearish if equilibrium already implies a larger spread. Always print $P\pi$ next to $Q$.

**Under the usual default, $\tau$ drops out.** A common default, discussed in Lesson 2.39, sets $\Omega=\operatorname{diag}(\tau P\Sigma P^\top)$. Substitute it into the update form:
$$E[R]=\pi+\tau\Sigma P^\top\big(\tau P\Sigma P^\top+\tau\operatorname{diag}(P\Sigma P^\top)\big)^{-1}(Q-P\pi)=\pi+\Sigma P^\top\big(P\Sigma P^\top+\operatorname{diag}(P\Sigma P^\top)\big)^{-1}(Q-P\pi).$$
Every $\tau$ cancels. Under this default the posterior mean does not depend on $\tau$, and neither do weights computed as $w=(\delta\Sigma)^{-1}E[R]$. For those weights, tuning $\tau$ turns a knob that is not connected. It matters again if the optimizer uses the posterior covariance, as shown below.

**Confidence as a fraction of the full tilt.** A common confidence-to-$\Omega$ mapping starts from a single view. The weight tilt with finite $\Omega$, divided by the tilt as $\Omega\to0$, is
$$c=\frac{\tau P\Sigma P^\top}{\tau P\Sigma P^\top+\Omega}\qquad\Longleftrightarrow\qquad \Omega=\tau P\Sigma P^\top\,\frac{1-c}{c}.$$
A stated confidence $c$ between 0 and 1 therefore maps to one $\Omega$. The default above is exactly $c=\tfrac12$: prior and view get equal weight. This mapping makes the confidence auditable. It says how much of the most aggressive defensible tilt you are taking, and the record of the analyst's past forecast errors should support it.

**Which covariance goes into the optimizer.** The posterior uncertainty about the mean is $M^{-1}$, and some implementations optimize with $\Sigma_{\text{post}}=\Sigma+M^{-1}$. With no views $M^{-1}=\tau\Sigma$, so $\Sigma_{\text{post}}=(1+\tau)\Sigma$, and the same $\delta$ returns $w_{\text{ref}}/(1+\tau)$ instead of the reference portfolio. The model holds cash simply because $\tau$ was counted again in the risk model. If you use $\Sigma_{\text{post}}$, recompute $\pi$ from it, or report the cash as a deliberate choice. Because $M^{-1}$ scales with $\tau$, the weights then depend on $\tau$ even under the default $\Omega$: with the view of the worked example below, the equity weight is 46.41% at $\tau=0.05$ and 47.24% at $\tau=0.025$.

**Which risk aversion goes into the optimizer.** If $\pi$ was built with $\delta_\pi$ but the optimizer uses $\delta_{\text{opt}}$ with a budget constraint $\mathbf 1^\top w=1$, the first-order condition $w=\Sigma^{-1}(\pi-\eta\mathbf 1)/\delta_{\text{opt}}$ gives
$$w=a\,w_{\text{ref}}+(1-a)\,w_{\text{GMV}},\qquad a=\delta_\pi/\delta_{\text{opt}},$$
because $\Sigma^{-1}\pi=\delta_\pi w_{\text{ref}}$ and $\Sigma^{-1}\mathbf 1$ is proportional to the GMV portfolio of Lesson 31.1. With no views at all, an inconsistent $\delta$ already moves you toward minimum variance. Without the budget constraint, the missing $(1-a)$ goes to cash instead.

**Constraints break the closed form and act as shrinkage.** Mandates impose long-only limits and caps, so the posterior mean goes into a numerical optimizer, and the tilt is no longer confined to the view assets. Jagannathan and Ma (2003) showed what a nonnegativity constraint does for the minimum-variance problem. Write it as $\min\tfrac12 w^\top Sw$ subject to $\mathbf 1^\top w=1$ and $w\ge0$. The Karush–Kuhn–Tucker conditions are $Sw=\lambda_0\mathbf 1+\lambda$, with $\lambda\ge0$ and $\lambda_iw_i=0$. Define
$$\tilde S=S-\big(\lambda\mathbf 1^\top+\mathbf 1\lambda^\top\big).$$
Then $\tilde Sw=Sw-\lambda(\mathbf 1^\top w)-\mathbf 1(\lambda^\top w)=\lambda_0\mathbf 1$, because $\mathbf 1^\top w=1$ and $\lambda^\top w=0$. So the constrained portfolio is the unconstrained GMV of $\tilde S$. Each asset at its zero bound has all its covariances lowered by its multiplier, and its variance by twice the multiplier. The optimizer wanted to short that asset because its estimated covariances were high, and the constraint quietly shrinks them. Upper bounds work the other way and raise a capped asset's covariances. In their sample of U.S. stocks, constrained minimum-variance portfolios built from the plain sample covariance matrix performed about as well as those built from factor models or shrinkage estimators. The title of their paper puts it in one line: imposing the wrong constraints helps.

**Evidence.** Theoretical model: the Black–Litterman update and the Jagannathan–Ma identity evaluated at fictional inputs, including the failure case in the workflow. The finding that constrained minimum-variance portfolios built from the sample covariance matrix performed about as well as factor-model and shrinkage portfolios rests on historical observations of U.S. stocks reported by Jagannathan and Ma.""",
        "case": r"""The Cedar multi-asset fund uses the covariance matrix of Lesson 31.1: volatilities of 20%, 7% and 15% for IDX equities, SBN bonds and gold, with correlations of 0.1, 0.2 and 0.3. Its strategic benchmark is 50% equities, 35% bonds and 15% gold, with $\delta=2.5$ and $\tau=0.05$. All returns are annual excess returns over 3%.

**Step 1: reverse optimization.** $\Sigma w_{\text{ref}}=(0.021390,\ 0.0028875,\ 0.0074775)$, so $\pi=(5.3475\%,\ 0.7219\%,\ 1.8694\%)$. The benchmark has volatility 11.3257% and excess return 3.2068%, so its Sharpe ratio is 0.2831, and dividing its excess return by its variance recovers $\delta=2.5000$. Compare these with Cedar's own estimates from Lesson 31.1, which are 6%, 3% and 1% in excess of cash. The house expects 2.28 points more from bonds than the benchmark implies. Feeding the house means straight into an optimizer would give the 91% bond tangency portfolio of Lesson 31.1.

**Step 2: read the view against equilibrium.** The view is that equities beat gold by 3 points: $P=(1,0,-1)$ and $Q=0.03$. Equilibrium already implies $P\pi=3.4781\%$, so the disagreement is $Q-P\pi=-0.4781$ points. The view is bearish on equities relative to gold. The view variance is $P\Sigma P^\top=0.04+0.0225-2(0.006)=0.0505$.

**Step 3: the posterior under the default $\Omega$.** Set $\Omega=\tau P\Sigma P^\top=0.002525$. The update form gives posterior excess returns of 5.1865% for equities, 0.7302% for bonds and 1.9475% for gold. The posterior spread is 3.2391%, exactly halfway between 3.4781% and 3%. Rerun the calculation with $\tau=0.025$ and $\Omega=0.025\,P\Sigma P^\top$, and the equity posterior is again 5.1865%. As a cross-check, inverting the 3×3 precision matrix $(\tau\Sigma)^{-1}+P^\top\Omega^{-1}P$ by cofactors reproduces 5.1865%. The weights $(\delta\Sigma)^{-1}E[R]$ are 48.11%, 35.00% and 16.89%. Equities lose 1.89 points to gold, the bond keeps its benchmark weight, and the weights still sum to 1.0000 because the view is relative.

**Step 4: a stated confidence of 75%.** The mapping gives $\Omega=0.002525\times0.25/0.75=0.000842$. The equity weight becomes 47.16%, which is 75% of the full-confidence tilt of −3.7871 points, since 50 − 0.75 × 3.7871 = 47.16.

**Step 5: the posterior covariance with no views.** Optimizing $\pi$ with $(1+\tau)\Sigma$ and the same $\delta$ gives an equity weight of 47.62% and 4.76% in cash. Every benchmark weight is divided by 1.05, although nothing about the assets changed.

**Step 6: an inconsistent risk aversion.** Suppose the optimizer uses $\delta_{\text{opt}}=3.5$ with weights constrained to sum to one, and no views. The weights become 37.83%, 49.72% and 12.45%. With $a=2.5/3.5$, this is $a$ of the benchmark plus $(1-a)$ of the GMV portfolio (7.40% equities), and the mix reproduces 37.83%. The benchmark is no longer optimal under its own prior.

**Step 7: a constraint that shrinks.** Suppose a short, noisy sample had estimated the bond–gold correlation at 0.8 instead of 0.3. The unconstrained GMV portfolio is then 9.20% equities, 124.77% bonds and −33.97% gold. With long-only weights, gold is set to zero and the two-asset GMV gives 8.31% equities and 91.69% bonds. The Karush–Kuhn–Tucker check holds. Both free assets have $(Sw)_i=0.004609$, and gold's entry exceeds it by a multiplier $\lambda=0.003591\ge0$. Lower gold's covariances by $\lambda$ and its variance by twice $\lambda$, and the unconstrained GMV of the adjusted matrix is exactly 8.31%, 91.69% and 0.00%. In the adjusted matrix the bond–gold correlation is 0.5550 and gold's volatility is 12.3762%. The constraint has pulled the noisy 0.8 correlation part of the way back toward the 0.3 used elsewhere in this course.""",
        "workflow": r"""**Tools.** Keep the model in numpy, solve linear systems instead of inverting, and pass the posterior to cvxpy once the mandate adds constraints. The recipe below was checked with numpy 2.5 and cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp

# Sigma: n x n annual excess-return covariance; w_ref: benchmark weights;
# P: k x n pick matrix; Q: length-k view returns (excess, annual).
pi = delta * Sigma @ w_ref
k = P @ Sigma @ P.T
Omega = np.diag(np.diag(tau * k)) * (1 - conf) / conf   # conf = 0.5 gives the default
gain = np.linalg.solve(tau * k + Omega, Q - P @ pi)
mu_bl = pi + tau * Sigma @ P.T @ gain
w_bl = np.linalg.solve(delta * Sigma, mu_bl)            # unconstrained posterior weights

w = cp.Variable(len(pi))
cons = [cp.sum(w) == 1, w >= 0, w <= cap]
cp.Problem(cp.Maximize(mu_bl @ w - 0.5 * delta * cp.quad_form(w, Sigma)), cons).solve()
lam_floor, lam_cap = cons[1].dual_value, cons[2].dual_value   # shadow prices
```

The confidence line applies the single-view mapping row by row. With several overlapping views, the tilt fractions interact, so check them by solving with each view switched off in turn. For the Jagannathan–Ma check, minimize `0.5 * cp.quad_form(w, S)` subject to the budget and `w >= 0`, read `lam` from the dual of the nonnegativity constraint, and confirm that `np.linalg.solve(S - np.outer(lam, ones) - np.outer(ones, lam), ones)`, once normalized, reproduces the constrained weights.

**Diagnostics.**
- Print $P\pi$ beside every $Q$, along with the sign of $Q-P\pi$. A tilt that goes the "wrong" way is usually a view that is weaker than equilibrium.
- Set $Q=P\pi$ and confirm that the optimizer returns the benchmark. If it does not, $\delta$, the covariance or the constraints are inconsistent with the prior (Steps 5 and 6).
- Change $\tau$ under the default $\Omega$. If the posterior mean or the weights $w=(\delta\Sigma)^{-1}E[R]$ move, the code is not using the default you think it is. Weights optimized with $\Sigma+M^{-1}$ do move, because $M^{-1}$ scales with $\tau$.
- After constrained optimization, report which bounds bind and their multipliers. A large multiplier on a cap or floor means the mandate, not the view, is setting that weight.

**Failure modes.**
- Treating a calibrated $\pi$ as a forecast. It is the return vector that rationalizes the benchmark under the assumed $\Sigma$ and $\delta$.
- Stating confidence without a track record. Any confidence of 90% or more puts the weights close to the full-confidence ceiling, which may be large when $P\Sigma P^\top$ is small, as with two highly correlated assets.
- Double-counting evidence: two views built from the same signal, entered with a diagonal $\Omega$, as if their errors were independent.
- Reading the constrained weights as Black–Litterman weights. Once bounds bind, assets outside every view move too, through the multipliers.

**When the model fails.** A mis-set confidence does little harm when the view barely disagrees with equilibrium, as in Step 2. Suppose the analyst holds instead that gold will beat equities by 2 points: the same $P$ with $Q=-0.02$, a disagreement of −5.4781 points against $P\pi=3.4781\%$. Stated at 90% confidence, the view moves the weights to 10.95% equities, 35.00% bonds and 54.05% gold; at the default 50% they are 28.30%, 35.00% and 36.70%. The two settings make different claims. The standard deviation of the view's error, $\sqrt\Omega$, is 1.6750 points at 90% and 5.0249 at 50%. If equilibrium is right and the view carries no information, the 90% tilt costs 0.9627 points of certainty-equivalent return a year, against 0.2971 at 50%. If the view is exactly right, it earns 1.1766 points against 0.8914. The extra confidence therefore buys 0.2852 points when the view is right and costs 0.6656 when it carries no information. The check that would have caught the setting is the track record the failure modes call for, read against $\sqrt\Omega$. A claim that the view's error has a standard deviation of only 1.6750 points needs a long record across many views, because each year's realized spread scatters around its expectation with a standard deviation of 22.4722 points.

**What to report.** The benchmark and its date, $\delta$ and how it was set, $\tau$ and the $\Omega$ rule, each view's $Q$, $P\pi$ and confidence, the posterior means, the unconstrained and constrained weights, and the binding constraints with their multipliers. These are model outputs under stated assumptions, not recommendations.""",
        "formula": '\\pi=\\delta\\Sigma w_{\\text{ref}},\\qquad E[R]=\\pi+\\tau\\Sigma P^\\top(\\tau P\\Sigma P^\\top+\\Omega)^{-1}(Q-P\\pi),\\qquad \\Omega=\\tau P\\Sigma P^\\top\\frac{1-c}{c},\\qquad \\tilde S=S-(\\lambda\\mathbf 1^\\top+\\mathbf 1\\lambda^\\top)',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar multi-asset fund: IDX equities, SBN bonds, gold. Annual excess returns over 3%.
v1 = 0.20
v2 = 0.07
v3 = 0.15
s11 = v1 * v1
s22 = v2 * v2
s33 = v3 * v3
s12 = 0.1 * v1 * v2
s13 = 0.2 * v1 * v3
s23 = 0.3 * v2 * v3
wm1 = 0.50
wm2 = 0.35
wm3 = 0.15
delta = 2.5

def inv3(a11, a12, a13, a22, a23, a33):
    # Symmetric 3x3 inverse by cofactors: [det, i11, i12, i13, i22, i23, i33].
    c11 = a22 * a33 - a23 * a23
    c12 = a23 * a13 - a12 * a33
    c13 = a12 * a23 - a22 * a13
    c22 = a11 * a33 - a13 * a13
    c23 = a12 * a13 - a11 * a23
    c33 = a11 * a22 - a12 * a12
    det = a11 * c11 + a12 * c12 + a13 * c13
    return [det, c11 / det, c12 / det, c13 / det, c22 / det, c23 / det, c33 / det]

def mul(m, x1, x2, x3):
    return [m[1] * x1 + m[2] * x2 + m[3] * x3,
            m[2] * x1 + m[4] * x2 + m[5] * x3,
            m[3] * x1 + m[5] * x2 + m[6] * x3]

def pct(x):
    return f"{x * 100:.2f}"

inv = inv3(s11, s12, s13, s22, s23, s33)

# Step 1: reverse optimization.
q1 = s11 * wm1 + s12 * wm2 + s13 * wm3
q2 = s12 * wm1 + s22 * wm2 + s23 * wm3
q3 = s13 * wm1 + s23 * wm2 + s33 * wm3
pi1 = delta * q1
pi2 = delta * q2
pi3 = delta * q3
print("Implied excess return equity percent:", f"{pi1 * 100:.4f}")
print("Implied excess return bond percent:", f"{pi2 * 100:.4f}")
print("Implied excess return gold percent:", f"{pi3 * 100:.4f}")
vm = wm1 * q1 + wm2 * q2 + wm3 * q3
em = wm1 * pi1 + wm2 * pi2 + wm3 * pi3
print("Market volatility percent:", f"{sqrt(vm) * 100:.4f}")
print("Market excess return percent:", f"{em * 100:.4f}")
print("Market Sharpe ratio:", f"{em / sqrt(vm):.4f}")
print("Delta recovered:", f"{em / vm:.4f}")

# Step 2: the view "equity beats gold by 3 points": P = (1, 0, -1), Q = 0.03.
Q = 0.03
ppi = pi1 - pi3
psp = s11 + s33 - 2 * s13
print("Equilibrium spread P pi percent:", f"{ppi * 100:.4f}")
print("Disagreement Q - P pi percent:", f"{(Q - ppi) * 100:.4f}")
print("View variance P Sigma P':", f"{psp:.4f}")
sp1 = s11 - s13
sp2 = s12 - s23
sp3 = s13 - s33

def posterior(tau, omega):
    gain = tau * (Q - ppi) / (tau * psp + omega)
    return [pi1 + sp1 * gain, pi2 + sp2 * gain, pi3 + sp3 * gain]

def weights(er):
    x = mul(inv, er[0], er[1], er[2])
    return [x[0] / delta, x[1] / delta, x[2] / delta]

# Step 3: default omega = tau P Sigma P', two values of tau.
tau = 0.05
er = posterior(tau, tau * psp)
print("Posterior equity percent:", f"{er[0] * 100:.4f}")
print("Posterior bond percent:", f"{er[1] * 100:.4f}")
print("Posterior gold percent:", f"{er[2] * 100:.4f}")
print("Posterior spread percent:", f"{(er[0] - er[2]) * 100:.4f}")
er_b = posterior(0.025, 0.025 * psp)
print("Posterior equity with tau 0.025 percent:", f"{er_b[0] * 100:.4f}")

# Same posterior from the precision form, with an explicit 3x3 inverse.
om = tau * psp
it = inv3(tau * s11, tau * s12, tau * s13, tau * s22, tau * s23, tau * s33)
p11 = it[1] + 1 / om
p13 = it[3] - 1 / om
p33 = it[6] + 1 / om
b = mul(it, pi1, pi2, pi3)
mi = inv3(p11, it[2], p13, it[4], it[5], p33)
er2 = mul(mi, b[0] + Q / om, b[1], b[2] - Q / om)
print("Precision-form equity percent:", f"{er2[0] * 100:.4f}")

w = weights(er)
print("Posterior weights percent:", pct(w[0]), pct(w[1]), pct(w[2]))
print("Posterior equity weight percent:", pct(w[0]))
print("Posterior gold weight percent:", pct(w[2]))
print("Sum of posterior weights:", f"{w[0] + w[1] + w[2]:.4f}")

# Step 4: confidence c maps to omega = tau P Sigma P' (1 - c) / c.
c = 0.75
om75 = tau * psp * (1 - c) / c
w75 = weights(posterior(tau, om75))
print("Omega at 75 percent confidence:", f"{om75:.6f}")
print("Equity weight at 75 percent confidence:", pct(w75[0]))
print("Full-confidence tilt, points:", f"{(Q - ppi) / (delta * psp) * 100:.4f}")

# Step 5: optimizing with Sigma + M^-1 when there are no views: M^-1 = tau Sigma.
x0 = mul(inv, pi1, pi2, pi3)
k0 = 1 / (delta * (1 + tau))
print("No-view equity weight with posterior covariance:", pct(x0[0] * k0))
print("No-view cash with posterior covariance:", pct(1 - (x0[0] + x0[1] + x0[2]) * k0))

# Step 6: an optimizer with delta 3.5 and a budget constraint, no views.
d_opt = 3.5
x1 = mul(inv, 1.0, 1.0, 1.0)
C = x1[0] + x1[1] + x1[2]
eta = (x0[0] + x0[1] + x0[2] - d_opt) / C
u1 = (x0[0] - eta * x1[0]) / d_opt
u2 = (x0[1] - eta * x1[1]) / d_opt
u3 = (x0[2] - eta * x1[2]) / d_opt
print("Budget weights with delta 3.5 percent:", pct(u1), pct(u2), pct(u3))
print("Budget equity weight with delta 3.5 percent:", pct(u1))
a = delta / d_opt
print("Market-GMV mix check percent:", pct(a * wm1 + (1 - a) * x1[0] / C))

# Step 7: Jagannathan-Ma. A short-sample estimate puts bond-gold correlation at 0.8.
t23 = 0.8 * v2 * v3
jv = inv3(s11, s12, s13, s22, t23, s33)
y = mul(jv, 1.0, 1.0, 1.0)
yc = y[0] + y[1] + y[2]
print("Unconstrained GMV percent:", pct(y[0] / yc), pct(y[1] / yc), pct(y[2] / yc))
print("Unconstrained GMV gold weight percent:", pct(y[2] / yc))
# Long-only: gold is negative, so fix it at zero and solve the two-asset GMV.
we = (s22 - s12) / (s11 + s22 - 2 * s12)
wb = 1 - we
lam0 = s11 * we + s12 * wb
lam_g = s13 * we + t23 * wb - lam0
print("Long-only GMV equity weight percent:", pct(we))
print("Long-only GMV bond weight percent:", pct(wb))
print("Free-asset entries of S w:", f"{lam0:.6f}", f"{s12 * we + s22 * wb:.6f}")
print("Gold multiplier:", f"{lam_g:.6f}")
g13 = s13 - lam_g
g23 = t23 - lam_g
g33 = s33 - 2 * lam_g
gv = inv3(s11, s12, g13, s22, g23, g33)
z = mul(gv, 1.0, 1.0, 1.0)
zc = z[0] + z[1] + z[2]
print("Unconstrained GMV under adjusted matrix percent:", pct(z[0] / zc), pct(z[1] / zc), pct(z[2] / zc))
print("Adjusted bond-gold correlation:", f"{g23 / sqrt(s22 * g33):.4f}")
print("Adjusted gold volatility percent:", f"{sqrt(g33) * 100:.4f}")

# When the model fails: the view "gold beats equities by 2 points" (same P, Q = -0.02),
# stated at 90 percent confidence instead of the default 50 percent.
Qg = -0.02
print("Contrary view disagreement percent:", f"{(Qg - ppi) * 100:.4f}")

def contrary(cf):
    # Posterior weights, sqrt(Omega), and the certainty-equivalent change of the tilt t
    # when the true spread is P pi (no information) or Qg (view right): t (true - P pi) - delta/2 t^2 P Sigma P'.
    omc = tau * psp * (1 - cf) / cf
    gn = tau * (Qg - ppi) / (tau * psp + omc)
    wc = weights([pi1 + sp1 * gn, pi2 + sp2 * gn, pi3 + sp3 * gn])
    tl = wc[0] - wm1
    loss = 0.5 * delta * tl * tl * psp
    gain = tl * (Qg - ppi) - loss
    return [wc[0], wc[1], wc[2], sqrt(omc), loss, gain]

c90 = contrary(0.9)
c50 = contrary(0.5)
print("Confidence 90 weights percent:", pct(c90[0]), pct(c90[1]), pct(c90[2]))
print("Confidence 90 equity weight percent:", pct(c90[0]))
print("Confidence 90 gold weight percent:", pct(c90[2]))
print("Confidence 50 weights percent:", pct(c50[0]), pct(c50[1]), pct(c50[2]))
print("Confidence 50 equity weight percent:", pct(c50[0]))
print("Confidence 50 gold weight percent:", pct(c50[2]))
print("Confidence 90 sqrt(Omega) percent:", f"{c90[3] * 100:.4f}")
print("Confidence 50 sqrt(Omega) percent:", f"{c50[3] * 100:.4f}")
print("Confidence 90 loss if equilibrium is right, points:", f"{c90[4] * 100:.4f}")
print("Confidence 50 loss if equilibrium is right, points:", f"{c50[4] * 100:.4f}")
print("Confidence 90 gain if the view is right, points:", f"{c90[5] * 100:.4f}")
print("Confidence 50 gain if the view is right, points:", f"{c50[5] * 100:.4f}")
print("Extra gain from 90 percent if the view is right, points:", f"{(c90[5] - c50[5]) * 100:.4f}")
print("Extra loss from 90 percent if equilibrium is right, points:", f"{(c90[4] - c50[4]) * 100:.4f}")
print("Sd of a one-year realized spread percent:", f"{sqrt(psp) * 100:.4f}")""",
        "expected": None,
        "task": "A second fictional Cedar fund uses the same covariance matrix (volatilities 20%, 7% and 15%; correlations 0.1, 0.2 and 0.3) with a benchmark of 40% equities, 45% bonds and 15% gold, δ = 3 and τ = 0.05. Its analyst holds one absolute view: gold's excess return will be 3%, at 50% confidence. Compute π, P π and the disagreement, Ω, the posterior excess returns, the unconstrained posterior weights and their sum. Then, for the minimum-variance part, suppose a noisy sample puts the bond–gold correlation at 0.7: compute the unconstrained GMV, the long-only GMV, gold's multiplier and the bond–gold correlation implied by the adjusted matrix. Explain why only gold's weight changed and why the weights no longer sum to one.",
        "solution": "Σw_ref = (0.017530, 0.0032375, 0.0071925), so π = 3 × Σw_ref = (5.2590%, 0.971%, 2.1578%). The view has P = (0, 0, 1), so Pπ = 2.1578% and the disagreement is Q − Pπ = 3% − 2.1578% = +0.8422 points, bullish on gold. At 50% confidence Ω = τPΣPᵀ = 0.05 × 0.0225 = 0.001125. The posterior is π + ΣPᵀ(Q − Pπ)/(2 × 0.0225), because τ cancels, which gives 5.3713%, 1.0302% and 2.5789%. The weights (δΣ)⁻¹E[R] are 40.00%, 45.00% and 21.24%, summing to 106.24%. The tilt (τ/δ)(Q − Pπ)/(2τ × 0.0225) = 0.0624 lies along P = (0, 0, 1), so only gold's weight moves; an absolute view adds 6.24% of new exposure instead of moving it between assets, so the budget is not preserved, and a mandate that requires full investment must add the constraint and re-optimize. With a bond–gold correlation of 0.7, the unconstrained GMV is 9.38%, 111.50% and −20.88%. Long-only, gold goes to zero and the two-asset GMV is 8.31% equities and 91.69% bonds, as before, because gold no longer enters. Both free entries of Sw equal 0.004609, gold's entry is 0.007238, so λ = 0.002629 ≥ 0. Lowering gold's covariances by λ and its variance by 2λ gives an adjusted bond–gold correlation of (0.00735 − 0.002629)/√(0.0049 × 0.017243) = 0.5136: the constraint shrinks the noisy 0.7 toward lower values.",
        "questions": [
            ('Equilibrium returns imply that equities beat gold by 3.5 points a year. An analyst enters the view that equities will beat gold by 3 points, with Ω = τPΣPᵀ. Which way do the unconstrained Black–Litterman weights move from the benchmark?', 'Equity weight falls and gold weight rises', 'Equity weight rises and gold weight falls', 'Bond weight also falls, since bonds correlate with both', 'The tilt is proportional to Q − Pπ = 3 − 3.5 = −0.5 points, so the view is bearish on equities relative to what the benchmark already implies, and weight moves from equities to gold. The view sounds bullish on equities only in absolute terms. A view whose sign matches equilibrium still moves the weights unless Q equals Pπ exactly. The bond weight does not change: the unconstrained tilt lies along the view portfolio P, which holds no bonds (Lesson 2.39).'),
            ('A team uses the default Ω = diag(τPΣPᵀ) and halves τ from 0.05 to 0.025. What happens to the posterior mean and to the unconstrained weights w = (δΣ)⁻¹E[R]?', 'Nothing; τ cancels out of both of them', 'They move halfway back toward π and w_ref', 'They move twice as far toward the views Q', 'Substituting Ω = τ diag(PΣPᵀ) into π + τΣPᵀ(τPΣPᵀ + Ω)⁻¹(Q − Pπ) gives π + ΣPᵀ(PΣPᵀ + diag(PΣPᵀ))⁻¹(Q − Pπ), in which τ no longer appears. Halving τ changes the posterior only when Ω is held fixed, because the outputs depend on the ratio Ω/τ. Under this default that ratio stays constant. Weights optimized with Σ + M⁻¹ instead would change, because M⁻¹ scales with τ.'),
            ('A single relative view has τPΣPᵀ = 0.002. The analyst wants the weight tilt to be 80% of the full-confidence tilt. What Ω should be entered?', '0.0005', '0.0004', '0.0080', 'The tilt fraction is c = τPΣPᵀ/(τPΣPᵀ + Ω), so Ω = τPΣPᵀ(1 − c)/c = 0.002 × 0.2/0.8 = 0.0005. Check: 0.002/(0.002 + 0.0005) = 0.8. The value 0.0004 is 0.002 × (1 − c), which gives c = 0.833. The value 0.0080 inverts the ratio and gives c = 0.2, a much weaker view.'),
            ("A long-only minimum-variance problem, min ½wᵀSw with 1ᵀw = 1 and w ≥ 0, drives asset Z's weight to zero with multiplier 0.002. In the equivalent unconstrained problem of Jagannathan and Ma, how is S adjusted for Z?", "Z's covariances fall by 0.002, its variance by 0.004", "Z's covariances rise by 0.002, its variance by 0.004", "Only Z's variance changes, and it falls by 0.002", "With S̃ = S − (λ1ᵀ + 1λᵀ) and λ nonzero only for Z, each off-diagonal entry in Z's row and column falls by 0.002, and the diagonal entry falls by 0.002 + 0.002 = 0.004. Lower covariances make Z look like a better diversifier, which offsets the short position the optimizer wanted. Raising covariances is what an upper bound does, not a floor."),
        ],
        "references": [
            ('Black & Litterman 1992 · Global Portfolio Optimization', 'https://doi.org/10.2469/faj.v48.n5.28'),
            ('Jagannathan & Ma 2003 · Risk Reduction in Large Portfolios: Why Imposing the Wrong Constraints Helps', 'https://doi.org/10.1111/1540-6261.00580'),
        ],
        "terms": [
            ('Reverse optimization', 'Solving for the expected returns that would make a given reference portfolio optimal, π = δΣw, instead of estimating expected returns from history.'),
            ('View confidence', 'The fraction of the full-confidence weight tilt that a view is allowed to produce; under a common mapping for one view it fixes Ω = τPΣPᵀ(1 − c)/c, and the default Ω = τPΣPᵀ corresponds to one half.'),
            ('Constraint multiplier', "The shadow price of a binding portfolio bound. In a minimum-variance problem it equals the amount by which the bound effectively shrinks that asset's covariances."),
        ],
    },
    {
        "id": '31.3',
        "part": 1,
        "title": 'Risk parity and hierarchical risk parity',
        "objective": 'Decompose portfolio risk into contributions, solve an equal-risk or risk-budget portfolio with a convergent iteration, size the leverage it needs, and build a hierarchical risk parity allocation step by step.',
        "principle": r"""Lesson 5.39 separated volatility targeting from risk parity, warned that inverse-volatility weights are not equal-risk weights once correlations differ, and worked a three-asset example. This lesson derives the risk decomposition, solves the equal-risk problem with an iteration that provably converges, prices its leverage, and then builds the hierarchical alternative that never inverts a covariance matrix.

**Risk contributions.** Portfolio volatility $\sigma(w)=\sqrt{w^\top\Sigma w}$ is homogeneous of degree one in $w$, so Euler's theorem splits it exactly:
$$\sigma(w)=\sum_i w_i\frac{\partial\sigma}{\partial w_i}=\sum_i \frac{w_i(\Sigma w)_i}{\sigma},\qquad \text{RC}_i=\frac{w_i(\Sigma w)_i}{\sigma},\qquad p_i=\frac{w_i(\Sigma w)_i}{\sigma^2}=w_i\beta_i .$$
Here $(\Sigma w)_i/\sigma$ is the marginal contribution, the change in volatility per unit of weight added, and $\beta_i=(\Sigma w)_i/\sigma^2$ is the asset's beta to the portfolio. The shares $p_i$ sum to one, and an asset that hedges the rest has a negative share.

**Equal risk contribution.** Maillard, Roncalli and Teïletche (2010) define the equal-risk-contribution (ERC) portfolio as the long-only, fully invested $w$ with $w_i(\Sigma w)_i$ the same for every asset. Since $p_i=w_i\beta_i=1/n$, the weights satisfy $w_i\propto\beta_i^{-1}$: each weight is inversely proportional to the asset's beta to a portfolio that itself depends on $w$. Three properties matter in practice.
- **Inverse volatility is a special case.** If every pairwise correlation equals some $\rho$, zero included, put $w_i\propto\sigma_i^{-1}$, so that $\sigma_iw_i=k$. Then $(\Sigma w)_i=\sigma_i k\,[1+(n-1)\rho]$, and $w_i(\Sigma w)_i=k^2[1+(n-1)\rho]$ is the same for all $i$. With unequal correlations, the more correlated asset gets less than its inverse-volatility weight.
- **Volatility is bracketed.** The ERC portfolio is the minimum-variance portfolio subject to a diversification floor $\sum_i\ln w_i\ge c$ for a suitable $c$. With no floor the problem returns the GMV portfolio, and the tightest feasible floor forces equal weights, so $\sigma_{\text{GMV}}\le\sigma_{\text{ERC}}\le\sigma_{1/N}$.
- **It exists and is unique.** For budgets $b_i>0$, the function $f(y)=\tfrac12 y^\top\Sigma y-\sum_i b_i\ln y_i$ is strictly convex on $y>0$ and has one minimizer. Its first-order condition $(\Sigma y)_i=b_i/y_i$ says $y_i(\Sigma y)_i=b_i$, so $w=y/\mathbf 1^\top y$ has risk shares exactly $b_i$. This is risk budgeting, and equal budgets $b_i=1/n$ give the ERC portfolio.

**A convergent iteration.** Minimize $f$ one coordinate at a time. Holding the others fixed, the condition for $y_i$ is the quadratic $\Sigma_{ii}y_i^2+c_iy_i-b_i=0$, with $c_i=\sum_{j\ne i}\Sigma_{ij}y_j$, whose positive root is
$$y_i=\frac{-c_i+\sqrt{c_i^2+4\Sigma_{ii}b_i}}{2\Sigma_{ii}} .$$
Each step minimizes a smooth, strictly convex function exactly along one coordinate, so $f$ never increases, and cycling through the coordinates converges to the unique minimizer. The tempting shortcut of resetting $w_i\propto 1/\beta_i(w)$ and renormalizing is not guaranteed to converge and can oscillate. Newton's method on the first-order conditions also works, and converges in a few steps once it is close.

**Leverage and leverage aversion.** Equalizing risk puts most of the capital in the lowest-volatility assets, so an unlevered ERC portfolio usually has a lower expected return and lower volatility than an equity-heavy mix. To reach the same volatility it must borrow, or hold derivatives. Asness, Frazzini and Pedersen (2012) argue that many investors are unwilling or unable to use leverage. Those investors reach for return by overweighting risky assets, which lowers the risk-adjusted returns those assets offer. The argument explains why low-risk assets might be priced to pay more per unit of risk. Whether a levered portfolio collects that premium depends on the cost and the reliability of the borrowing.

**Hierarchical risk parity.** López de Prado (2016) allocates without inverting $\Sigma$, in four stages.
- **Distances.** Turn correlations into a metric, $d_{ij}=\sqrt{\tfrac12(1-\rho_{ij})}$. Then measure how differently two assets relate to all the others with $\tilde d_{ij}=\sqrt{\sum_k(d_{ki}-d_{kj})^2}$, the Euclidean distance between columns of $d$.
- **Single-linkage clustering on $\tilde d$.** Merge the closest pair. The distance from a cluster to anything else is the minimum over its members. Repeat until one cluster remains.
- **Quasi-diagonalization.** Reorder the assets by the leaves of the resulting tree, so that similar assets sit next to each other and the large covariances lie near the diagonal.
- **Recursive bisection.** Split the ordered list into two halves. Give each half the inverse-variance portfolio of its members and compute that portfolio's variance $V$. Allocate $\alpha=1-V_1/(V_1+V_2)$ to the first half and $(1-\alpha)$ to the second, then repeat inside each half until single assets remain.

The halving is by position in the ordered list, not along the branches of the tree, so the tree only sets the order. When both halves are single assets, $\alpha$ splits their capital in proportion to inverse variance; when only one half is a single asset, its variance is compared with the other half's cluster variance. HRP keeps every weight positive and works even when $\Sigma$ is singular. In the paper's Monte Carlo experiments it produced lower out-of-sample variance than the critical line algorithm, whose in-sample objective is minimum variance. It ignores expected returns, its tree can change when one correlation estimate moves, and single linkage tends to chain assets into long, unbalanced clusters.

**Evidence.** Theoretical model: Euler's decomposition, the ERC iteration and HRP evaluated at fictional inputs, including the failure case in the workflow. The out-of-sample variance comparison quoted from López de Prado (2016) comes from his Monte Carlo experiments, a synthetic experiment, not from market data.""",
        "case": r"""Cedar's three sleeves keep the inputs of Lesson 31.1: volatilities of 20%, 7% and 15% for IDX equities, SBN bonds and gold, correlations of 0.1, 0.2 and 0.3, expected returns of 9%, 6% and 4%, and a riskless rate of 3%.

**Step 1: inverse volatility.** The weights are proportional to 1/0.20, 1/0.07 and 1/0.15, giving 19.27%, 55.05% and 25.69%, with volatility 7.8967%. The risk shares are 30.95%, 33.33% and 35.71%, which are not equal. Gold correlates 0.2 and 0.3 with the other two sleeves while equities correlate 0.1 and 0.2, so gold contributes more than its volatility alone suggests.

**Step 2: ERC by coordinate descent.** Start from $y=(1,1,1)$ with $b_i=1/3$ and run 200 sweeps of the quadratic update. Normalizing gives weights of 20.1717%, 55.2773% and 24.5511%, and every risk share is 33.33%. The largest deviation from one third is 1.11e-16, machine precision. The betas to the portfolio are 1.6525, 0.6030 and 1.3577. Because each $w_i\beta_i=1/3$, every weight equals one third of the inverse beta: 1/(3 × 1.6525) = 20.17%. Compared with inverse volatility, gold lost 1.14 points and equities gained 0.90.

**Step 3: where ERC sits.** The ERC volatility of 7.9009% lies between the GMV's 6.7342% (Lesson 31.1) and the 9.9163% of equal weights, as the bracket predicts. Equal weights look diversified but are not: equities supply 53.56% of their risk, bonds 10.68% and gold 35.76%.

**Step 4: the leverage bill.** With Cedar's assumed means, the ERC portfolio expects 6.1141%, for a Sharpe ratio of 0.3941. A 60/40 equity–bond mix has volatility 12.5921% and a Sharpe ratio of 0.3812. To match the 60/40 volatility, ERC must be levered 1.5937 times, borrowing 59.37% of capital at the riskless rate. Its expected return then becomes 3% + 1.5937 × 3.1141% = 7.9631%, against 7.80% for 60/40. That comparison rests entirely on assumed means and on borrowing at 3%. It shows the mechanism, not a forecast.

**Step 5: HRP on four assets.** Add USD Treasuries with 5% volatility and correlations of −0.2 with equities, 0.5 with SBN and 0.25 with gold. The correlation distance SBN–UST is $\sqrt{0.5\times0.5}=0.500000$ and equity–UST is 0.774597. From all four columns of $d$, the $\tilde d$ matrix has these off-diagonal entries:
- equity–SBN 0.988469, equity–gold 0.912464 and equity–UST 1.108866;
- SBN–gold 0.845044, SBN–UST 0.714983 and gold–UST 0.882381.

Single linkage merges the tree in three steps:
- **First merge.** SBN and UST join, at 0.714983.
- **Second merge.** The bond cluster is 0.845044 from gold (the smaller of 0.845044 and 0.882381) and 0.988469 from equities, while equity–gold is 0.912464. Gold therefore joins the bond cluster, at 0.845044.
- **Third merge.** Equities join last, at 0.912464.

Following scipy's leaf convention, the quasi-diagonal order is equity, gold, SBN, UST.

The bisection splits that list into {equity, gold} and {SBN, UST}. Inside the left half, inverse variance gives equities 1 − 0.04/0.0625 = 36%, for a cluster variance of 0.017165. The right half has a cluster variance of 0.002438. The top split therefore gives $\alpha=1-0.017165/(0.017165+0.002438)=0.124386$ to the left half. The final weights are 4.48% equities, 7.96% gold, 29.58% SBN and 57.98% UST, with volatility 4.8885%. Plain inverse variance would give UST 59.39%. Notice that the tree joined gold to the bonds, yet the halving placed it with equities. The tree sets the order, and the split position does the rest.""",
        "workflow": r"""**Tools.** For risk budgeting, solve the convex program directly; for HRP, use scipy's clustering. The recipes below were checked with numpy 2.5, scipy 1.18 and cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.spatial.distance import pdist

b = np.ones(n) / n                          # risk budgets; equal shares give ERC
y = cp.Variable(n, pos=True)
cp.Problem(cp.Minimize(0.5 * cp.quad_form(y, Sigma) - b @ cp.log(y))).solve()
w = y.value / y.value.sum()
shares = w * (Sigma @ w) / (w @ Sigma @ w)  # check against b

def hrp(cov, corr):
    d = np.sqrt(0.5 * (1.0 - corr))                           # correlation distance
    order = list(leaves_list(linkage(pdist(d), "single")))    # pdist(d) is d-tilde
    w = np.ones(len(order))
    clusters = [order]
    while clusters:
        clusters = [c[i:j] for c in clusters
                    for i, j in ((0, len(c) // 2), (len(c) // 2, len(c))) if len(c) > 1]
        for left, right in zip(clusters[0::2], clusters[1::2]):
            var = []
            for c in (left, right):
                sub = cov[np.ix_(c, c)]
                ivp = 1.0 / np.diag(sub)
                ivp /= ivp.sum()
                var.append(ivp @ sub @ ivp)
            alpha = 1.0 - var[0] / (var[0] + var[1])
            w[left] *= alpha
            w[right] *= 1.0 - alpha
    return w, order
```

Pass `pdist(d)`, the condensed Euclidean distances between the columns of $d$, to `linkage`. That is the $\tilde d$ step. Passing the square matrix `d` itself gives the same tree, but scipy warns because a square matrix looks like a distance matrix. Interior-point solvers return ERC shares accurate to about five decimal places; polish with a few coordinate sweeps if you report more digits.

**Diagnostics.**
- Print the risk shares and their largest deviation from the budget, and check that the contributions sum to the portfolio volatility (Euler).
- Check the bracket $\sigma_{\text{GMV}}\le\sigma_{\text{ERC}}\le\sigma_{1/N}$. A violation means a bug or a covariance matrix that is not positive definite.
- For HRP, print the linkage matrix and the leaf order, then re-run with each correlation moved by ±0.05. If the order or the top split flips, the allocation rests on noise.
- Compare HRP with plain inverse variance. If they barely differ, as here, the clustering is adding little beyond the variances.

**Failure modes.**
- Calling inverse-volatility weights risk parity when correlations differ (Step 1).
- Levering a bond-heavy portfolio without modelling margin, financing costs and the cash needed when collateral is called. Leverage turns a covariance estimate into a funding commitment.
- Trusting equal risk shares out of sample. They are equal only under the covariance matrix that produced them, and correlations shift in stress.
- Single-linkage chaining. One asset with moderate correlation to everything can link clusters that have little in common, and the halving then mixes them.

**When the model fails.** HRP's weights depend on the leaf order, and the order can jump. Raise the SBN–gold correlation from 0.3 and keep every other input. At 0.49, SBN–UST is still the closest pair, at 0.722706 against 0.723947 for SBN–gold. The order is still equity, gold, SBN, UST, and the weights are exactly those of Step 5, because neither half's variance contains the SBN–gold covariance. The first merge flips at 0.4916. At 0.50, SBN and gold merge first, at 0.717007; UST joins them at 0.723462 and equities join last at 0.924930, so the order becomes equity, UST, SBN, gold. The merge distances hardly moved, but the halves changed: {equity, UST} against {SBN, gold}. UST rises from 57.98% to 68.05%, a jump of 10.07 points, while SBN falls to 22.74%, gold to 4.95% and equities to 4.25%. A move of 0.01 in one correlation moved a tenth of the fund's capital. The ±0.05 re-run in the diagnostics above catches this only near the threshold; from 0.3 it shows nothing. Add stress-sized moves, and print the margin between the first merge and its nearest rival, here 0.130061 at the Step 5 inputs, which shrinks to zero as the correlation approaches the threshold.

**What to report.** The covariance window and estimator, the risk budgets, the weights, the risk shares with their largest deviation, the volatility next to the GMV and equal-weight volatilities, the leverage and its financing assumptions, and, for HRP, the linkage matrix, the order and each split's $\alpha$. None of these is a recommendation.""",
        "formula": '\\text{RC}_i=\\frac{w_i(\\Sigma w)_i}{\\sqrt{w^\\top\\Sigma w}},\\qquad y_i\\leftarrow\\frac{-c_i+\\sqrt{c_i^2+4\\Sigma_{ii}b_i}}{2\\Sigma_{ii}},\\ \\ c_i=\\sum_{j\\ne i}\\Sigma_{ij}y_j,\\qquad d_{ij}=\\sqrt{\\tfrac12(1-\\rho_{ij})},\\qquad \\alpha=1-\\frac{V_1}{V_1+V_2}',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar multi-asset fund: IDX equities, SBN bonds, gold.
v = [0.20, 0.07, 0.15]
mu = [0.09, 0.06, 0.04]
rf = 0.03
rho = [[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]]
S = [[rho[0][0] * v[0] * v[0], rho[0][1] * v[0] * v[1], rho[0][2] * v[0] * v[2]],
     [rho[1][0] * v[1] * v[0], rho[1][1] * v[1] * v[1], rho[1][2] * v[1] * v[2]],
     [rho[2][0] * v[2] * v[0], rho[2][1] * v[2] * v[1], rho[2][2] * v[2] * v[2]]]

def sw(w, i):
    return S[i][0] * w[0] + S[i][1] * w[1] + S[i][2] * w[2]

def report(name, w):
    s0 = sw(w, 0)
    s1 = sw(w, 1)
    s2 = sw(w, 2)
    var = w[0] * s0 + w[1] * s1 + w[2] * s2
    print(name, "weights percent:", f"{w[0] * 100:.2f}", f"{w[1] * 100:.2f}", f"{w[2] * 100:.2f}")
    print(name, "risk shares percent:", f"{w[0] * s0 / var * 100:.2f}", f"{w[1] * s1 / var * 100:.2f}", f"{w[2] * s2 / var * 100:.2f}")
    print(name, "volatility percent:", f"{sqrt(var) * 100:.4f}")
    return sqrt(var)

# Step 1: inverse volatility.
k = 1 / v[0] + 1 / v[1] + 1 / v[2]
iv = [1 / v[0] / k, 1 / v[1] / k, 1 / v[2] / k]
vol_iv = report("Inverse-vol", iv)
print("Inverse-vol equity risk share percent:", f"{iv[0] * sw(iv, 0) / (vol_iv * vol_iv) * 100:.2f}")
print("Inverse-vol gold risk share percent:", f"{iv[2] * sw(iv, 2) / (vol_iv * vol_iv) * 100:.2f}")

# Step 2: equal risk contribution by cyclical coordinate descent on
# f(y) = 0.5 y'Sy - sum(b_i log y_i); each step solves S_ii y_i^2 + c_i y_i - b_i = 0.
b = [1 / 3, 1 / 3, 1 / 3]
y0 = 1.0
y1 = 1.0
y2 = 1.0
for sweep in range(200):
    c = S[0][1] * y1 + S[0][2] * y2
    y0 = (-c + sqrt(c * c + 4 * S[0][0] * b[0])) / (2 * S[0][0])
    c = S[1][0] * y0 + S[1][2] * y2
    y1 = (-c + sqrt(c * c + 4 * S[1][1] * b[1])) / (2 * S[1][1])
    c = S[2][0] * y0 + S[2][1] * y1
    y2 = (-c + sqrt(c * c + 4 * S[2][2] * b[2])) / (2 * S[2][2])
ty = y0 + y1 + y2
erc = [y0 / ty, y1 / ty, y2 / ty]
vol_erc = report("ERC", erc)
print("ERC equity weight percent:", f"{erc[0] * 100:.4f}")
print("ERC bond weight percent:", f"{erc[1] * 100:.4f}")
print("ERC gold weight percent:", f"{erc[2] * 100:.4f}")
var_erc = vol_erc * vol_erc
dev = 0.0
for i in range(3):
    dev = max(dev, abs(erc[i] * sw(erc, i) / var_erc - 1 / 3))
print("Largest risk-share deviation from one third:", f"{dev:.2e}")
beta = [sw(erc, 0) / var_erc, sw(erc, 1) / var_erc, sw(erc, 2) / var_erc]
print("ERC betas to the portfolio:", f"{beta[0]:.4f}", f"{beta[1]:.4f}", f"{beta[2]:.4f}")
print("ERC equity beta:", f"{beta[0]:.4f}")

# Step 3: the volatility bracket GMV <= ERC <= 1/N (GMV is 6.7342 percent, Lesson 31.1).
eq = [1 / 3, 1 / 3, 1 / 3]
vol_eq = report("Equal-weight", eq)
print("Equal-weight equity risk share percent:", f"{sw(eq, 0) / 3 / (vol_eq * vol_eq) * 100:.2f}")

# Step 4: leverage needed to reach a 60/40 portfolio's volatility.
m_erc = erc[0] * mu[0] + erc[1] * mu[1] + erc[2] * mu[2]
w64 = [0.6, 0.4, 0.0]
vol_64 = sqrt(w64[0] * sw(w64, 0) + w64[1] * sw(w64, 1))
m_64 = 0.6 * mu[0] + 0.4 * mu[1]
print("ERC expected return percent:", f"{m_erc * 100:.4f}")
print("ERC Sharpe ratio:", f"{(m_erc - rf) / vol_erc:.4f}")
print("60/40 volatility percent:", f"{vol_64 * 100:.4f}")
print("60/40 Sharpe ratio:", f"{(m_64 - rf) / vol_64:.4f}")
lev = vol_64 / vol_erc
print("Leverage to match 60/40 volatility:", f"{lev:.4f}")
print("Levered ERC expected return percent:", f"{(rf + lev * (m_erc - rf)) * 100:.4f}")

# Step 5: hierarchical risk parity on four assets (add USD Treasuries, vol 5%).
v4 = [0.20, 0.07, 0.15, 0.05]
r4 = [[1.0, 0.1, 0.2, -0.2], [0.1, 1.0, 0.3, 0.5], [0.2, 0.3, 1.0, 0.25], [-0.2, 0.5, 0.25, 1.0]]
names = ["equity", "SBN", "gold", "UST"]

def dist(i, j):
    return sqrt(0.5 * (1 - r4[i][j]))

def dtil(i, j):
    acc = 0.0
    for kk in range(4):
        acc += (dist(kk, i) - dist(kk, j)) ** 2
    return sqrt(acc)

print("Correlation distance SBN-UST:", f"{dist(1, 3):.6f}")
print("Correlation distance equity-UST:", f"{dist(0, 3):.6f}")
for i in range(4):
    print("d-tilde row", names[i], ":", f"{dtil(i, 0):.6f}", f"{dtil(i, 1):.6f}", f"{dtil(i, 2):.6f}", f"{dtil(i, 3):.6f}")

# Single linkage, first merge: the closest pair.
a = 0
bb = 1
best = dtil(0, 1)
for i in range(4):
    for j in range(4):
        if j > i:
            if dtil(i, j) < best:
                best = dtil(i, j)
                a = i
                bb = j
print("First merge:", names[a], "+", names[bb], f"at {best:.6f}")
print("First merge distance:", f"{best:.6f}")
# The two remaining singletons, in index order.
c1 = -1
c2 = -1
for kk in range(4):
    if kk != a:
        if kk != bb:
            if c1 < 0:
                c1 = kk
            else:
                c2 = kk
d_c1 = min(dtil(a, c1), dtil(bb, c1))
d_c2 = min(dtil(a, c2), dtil(bb, c2))
d_cc = dtil(c1, c2)
print("Cluster to", names[c1], ":", f"{d_c1:.6f}")
print("Cluster to", names[c2], ":", f"{d_c2:.6f}")
print("Between", names[c1], "and", names[c2], ":", f"{d_cc:.6f}")
# Leaf order follows scipy's convention: in each merge the lower cluster id comes first,
# and new clusters get ids 4, 5, 6, so a singleton joining a cluster is listed before it.
o0 = a
o1 = bb
o2 = c1
o3 = c2
second = d_cc
third = min(d_c1, d_c2)
if d_c1 < min(d_c2, d_cc):
    o0 = c2
    o1 = c1
    o2 = a
    o3 = bb
    second = d_c1
    third = min(d_c2, d_cc)
if d_c2 < min(d_c1, d_cc):
    o0 = c1
    o1 = c2
    o2 = a
    o3 = bb
    second = d_c2
    third = min(d_c1, d_cc)
print("Second merge distance:", f"{second:.6f}")
print("Third merge distance:", f"{third:.6f}")
print("Quasi-diagonal order:", names[o0], names[o1], names[o2], names[o3])

# Recursive bisection: halves of the ordered list, inverse-variance within each half.
def cov4(i, j):
    return r4[i][j] * v4[i] * v4[j]

def cluster_var(i, j):
    x = 1 / cov4(i, i)
    z = 1 / cov4(j, j)
    wi = x / (x + z)
    wj = z / (x + z)
    return wi * wi * cov4(i, i) + wj * wj * cov4(j, j) + 2 * wi * wj * cov4(i, j)

vl = cluster_var(o0, o1)
vr = cluster_var(o2, o3)
alpha = 1 - vl / (vl + vr)
print("Left cluster variance:", f"{vl:.6f}")
print("Right cluster variance:", f"{vr:.6f}")
print("Top split alpha:", f"{alpha:.6f}")
a_l = 1 - cov4(o0, o0) / (cov4(o0, o0) + cov4(o1, o1))
a_r = 1 - cov4(o2, o2) / (cov4(o2, o2) + cov4(o3, o3))
hw0 = alpha * a_l
hw1 = alpha * (1 - a_l)
hw2 = (1 - alpha) * a_r
hw3 = (1 - alpha) * (1 - a_r)
print("HRP weight", names[o0], "percent:", f"{hw0 * 100:.2f}")
print("HRP weight", names[o1], "percent:", f"{hw1 * 100:.2f}")
print("HRP weight", names[o2], "percent:", f"{hw2 * 100:.2f}")
print("HRP weight", names[o3], "percent:", f"{hw3 * 100:.2f}")

def weight_of(i):
    out = 0.0
    if o0 == i:
        out = hw0
    if o1 == i:
        out = hw1
    if o2 == i:
        out = hw2
    if o3 == i:
        out = hw3
    return out

hrp = [weight_of(0), weight_of(1), weight_of(2), weight_of(3)]
var_h = 0.0
for i in range(4):
    for j in range(4):
        var_h += hrp[i] * hrp[j] * cov4(i, j)
print("HRP equity weight percent:", f"{hrp[0] * 100:.2f}")
print("HRP SBN weight percent:", f"{hrp[1] * 100:.2f}")
print("HRP gold weight percent:", f"{hrp[2] * 100:.2f}")
print("HRP UST weight percent:", f"{hrp[3] * 100:.2f}")
print("HRP volatility percent:", f"{sqrt(var_h) * 100:.4f}")
tiv = 0.0
for i in range(4):
    tiv += 1 / cov4(i, i)
print("Inverse-variance UST weight percent:", f"{1 / cov4(3, 3) / tiv * 100:.2f}")

# When the model fails: raise the SBN-gold correlation from 0.3 and watch the first merge.
def rx(i, j, val):
    out = r4[i][j]
    if i == 1:
        if j == 2:
            out = val
    if i == 2:
        if j == 1:
            out = val
    return out

def dtx(i, j, val):
    acc = 0.0
    for kk in range(4):
        acc += (sqrt(0.5 * (1 - rx(kk, i, val))) - sqrt(0.5 * (1 - rx(kk, j, val)))) ** 2
    return sqrt(acc)

print("SBN-gold 0.49, d-tilde SBN-gold:", f"{dtx(1, 2, 0.49):.6f}")
print("SBN-gold 0.49, d-tilde SBN-UST:", f"{dtx(1, 3, 0.49):.6f}")
print("SBN-gold 0.50, d-tilde SBN-gold:", f"{dtx(1, 2, 0.5):.6f}")
print("SBN-gold 0.50, d-tilde SBN-UST:", f"{dtx(1, 3, 0.5):.6f}")
lo = 0.3
hi = 0.6
for it in range(40):
    mid = (lo + hi) / 2
    if dtx(1, 2, mid) > dtx(1, 3, mid):
        lo = mid
    else:
        hi = mid
print("SBN-gold correlation at which the first merge flips:", f"{(lo + hi) / 2:.4f}")
# At 0.50: SBN + gold first; UST joins them next; equities last. Leaf order: equity, UST, SBN, gold.
print("SBN-gold 0.50, UST to the SBN-gold cluster:", f"{min(dtx(1, 3, 0.5), dtx(2, 3, 0.5)):.6f}")
print("SBN-gold 0.50, equities to the other three:", f"{min(min(dtx(0, 1, 0.5), dtx(0, 2, 0.5)), dtx(0, 3, 0.5)):.6f}")

def hrp_split(o0, o1, o2, o3, val):
    # Bisection weights for a given leaf order, with the SBN-gold correlation set to val.
    def cvx(i, j):
        return rx(i, j, val) * v4[i] * v4[j]
    def cvar(i, j):
        wi = cvx(j, j) / (cvx(i, i) + cvx(j, j))
        wj = 1 - wi
        return wi * wi * cvx(i, i) + wj * wj * cvx(j, j) + 2 * wi * wj * cvx(i, j)
    al = 1 - cvar(o0, o1) / (cvar(o0, o1) + cvar(o2, o3))
    bl = cvx(o1, o1) / (cvx(o0, o0) + cvx(o1, o1))
    br = cvx(o3, o3) / (cvx(o2, o2) + cvx(o3, o3))
    return [al * bl, al * (1 - bl), (1 - al) * br, (1 - al) * (1 - br)]

w49 = hrp_split(0, 2, 1, 3, 0.49)
w50 = hrp_split(0, 3, 1, 2, 0.5)
print("SBN-gold 0.49, HRP UST weight percent:", f"{w49[3] * 100:.2f}")
print("SBN-gold 0.49, HRP SBN weight percent:", f"{w49[2] * 100:.2f}")
print("SBN-gold 0.50, HRP equity weight percent:", f"{w50[0] * 100:.2f}")
print("SBN-gold 0.50, HRP UST weight percent:", f"{w50[1] * 100:.2f}")
print("SBN-gold 0.50, HRP SBN weight percent:", f"{w50[2] * 100:.2f}")
print("SBN-gold 0.50, HRP gold weight percent:", f"{w50[3] * 100:.2f}")
print("Change in UST weight from the flip, points:", f"{(w50[1] - w49[3]) * 100:.2f}")
print("Gap between the first merge and SBN-gold at the Step 5 inputs:", f"{dtil(1, 2) - dtil(1, 3):.6f}")""",
        "expected": None,
        "task": "Cedar's committee wants a risk budget instead of equal risk: 50% of the variance from equities and 25% each from bonds and gold, with the same three-asset inputs (volatilities 20%, 7%, 15%; correlations 0.1, 0.2, 0.3). Use the coordinate update with b = (0.5, 0.25, 0.25) to find the weights, check the risk shares, and give the volatility. Then redo the four-asset HRP with USD Treasury correlations changed to −0.1 with equities, 0.6 with SBN and 0.2 with gold (UST volatility still 5%): give the three merge distances, the order, the top-split α and the weights. Explain why the risk-budget portfolio has more equity than the ERC portfolio, and why HRP's weights moved so little.",
        "solution": "Risk budget: 200 sweeps of y_i = (−c_i + √(c_i² + 4Σ_ii b_i))/(2Σ_ii) with b = (0.5, 0.25, 0.25), then normalizing, give weights of 27.53% equities, 50.53% bonds and 21.94% gold. Their variance shares are 50.00%, 25.00% and 25.00%, and the volatility is 8.4731%, above the ERC's 7.9009% because more of the budget sits in the most volatile asset. Equities get more weight because the committee gave them the larger budget, and the first-order condition y_i(Σy)_i = b_i then requires equities to carry half of the variance, yet only 27.53%, not 50%, because each unit of equity carries about 1.8 times the portfolio's average risk per unit. HRP: d(SBN, UST) = √(0.5 × 0.4) = 0.447214, and the d-tilde entries give a first merge of SBN–UST at 0.637716. Gold joins the bond cluster at 0.857780, which is below equity–gold at 0.904539 and equity–cluster at 0.994155, and equities join last at 0.904539. The order is still equity, gold, SBN, UST. The left cluster variance is again 0.017165; the right cluster's inverse-variance weights are 33.78% SBN and 66.22% UST, with variance 0.002595, so α = 1 − 0.017165/(0.017165 + 0.002595) = 0.131325. The weights are 4.73% equities, 8.40% gold, 29.35% SBN and 57.52% UST, with volatility 5.0389%. They barely move because the order did not change, and within each half HRP uses only variances; the correlation change enters only through the right cluster's variance, which rose from 0.002438 to 0.002595 and shifted about 0.7 points to the left half.",
        "questions": [
            ('Three assets have volatilities of 10%, 20% and 40%, and every pairwise correlation equals 0.4. What are the long-only equal-risk-contribution weights?', '57.1%, 28.6%, 14.3%', '76.2%, 19.0%, 4.8%', '33.3%, 33.3%, 33.3%', 'With equal correlations, ERC is inverse volatility: 1/0.1, 1/0.2 and 1/0.4 are 10, 5 and 2.5, which sum to 17.5, giving 57.1%, 28.6% and 14.3%. Each then contributes k²(1 + 2 × 0.4) to the variance. The weights 76.2%, 19.0% and 4.8% are inverse variance, which over-weights the low-volatility asset. Equal weights let the 40% asset dominate the risk.'),
            ("A portfolio holds two assets at 50% each, and Σw = (0.030, 0.010). What share of the portfolio's variance does each asset contribute?", '75% and 25%', '50% and 50%', '63% and 37%', 'The variance is wᵀΣw = 0.5 × 0.030 + 0.5 × 0.010 = 0.020. The shares are w_i(Σw)_i/σ² = 0.015/0.020 = 75% and 0.005/0.020 = 25%. Equal capital weights do not give equal risk. The 63/37 split compares the square roots of the contributions, which is not an additive decomposition; only the variance shares sum to one.'),
            ("In HRP's recursive bisection, the ordered list splits into a left half whose inverse-variance portfolio has variance 0.010 and a right half with variance 0.030. What fraction of capital goes to the left half?", '75%', '25%', '63%', 'The split is α = 1 − V_left/(V_left + V_right) = 1 − 0.010/0.040 = 0.75, so the lower-variance half gets 75%. The answer 25% inverts the rule and gives the riskier half more capital. The answer 63% uses volatilities instead of variances: 1 − 0.1/(0.1 + 0.1732) = 0.634.'),
            ('For a long-only universe, the global minimum-variance portfolio has volatility 6.0% and the equal-weight portfolio 10.0%. A colleague reports an unlevered ERC portfolio with volatility 11.2%. What should you conclude?', 'The ERC result or its inputs are wrong', 'It is plausible, because ERC often sits above 1/N', 'It is plausible if the assets are highly correlated', 'Maillard, Roncalli and Teïletche show that, for the same covariance matrix, σ_GMV ≤ σ_ERC ≤ σ_1/N, so an unlevered ERC volatility must lie between 6.0% and 10.0%. A reported 11.2% points to a solver error, a different covariance matrix or a matrix that is not positive definite. The bound holds for any valid covariance matrix, so high correlations do not break it, and ERC never sits above 1/N on the same inputs.'),
        ],
        "references": [
            ('Maillard, Roncalli & Teïletche 2010 · The Properties of Equally Weighted Risk Contribution Portfolios', 'https://doi.org/10.3905/jpm.2010.36.4.060'),
            ('López de Prado 2016 · Building Diversified Portfolios that Outperform Out of Sample', 'https://doi.org/10.3905/jpm.2016.42.4.059'),
            ('Asness, Frazzini & Pedersen 2012 · Leverage Aversion and Risk Parity', 'https://doi.org/10.2469/faj.v68.n1.1'),
        ],
        "terms": [
            ('Risk contribution', "An asset's weight times its marginal contribution to portfolio volatility, w_i(Σw)_i/σ. By Euler's theorem the contributions add up exactly to the portfolio's volatility."),
            ('Equal risk contribution portfolio', 'The long-only, fully invested portfolio in which every asset contributes the same amount of risk. Its volatility lies between those of the minimum-variance and equal-weight portfolios.'),
            ('Quasi-diagonalization', 'The HRP step that reorders assets by the leaves of a clustering tree, so that similar assets sit next to each other and the largest covariances lie near the diagonal.'),
        ],
    },
    {
        "id": '31.4',
        "part": 1,
        "title": 'Minimum variance, maximum diversification and the 1/N benchmark',
        "objective": 'Build long-only minimum-variance and maximum-diversification portfolios, measure their diversification ratio, effective number of positions and risk concentration, verify a long-only solution with its optimality conditions, and explain why 1/N is a hard benchmark to beat.',
        "principle": r"""Lessons 31.1 to 31.3 showed that expected returns are the least reliable input and that constraints and shrinkage change what an optimizer does. This lesson studies three allocations that use no expected returns at all: the minimum-variance portfolio, the maximum-diversification portfolio and equal weights. It asks what each one concentrates in and how to tell a concentrated portfolio from a diversified one.

**Minimum variance and where it concentrates.** The fully invested minimum-variance portfolio solves $\min w^\top\Sigma w$ subject to $\mathbf 1^\top w=1$, and with shorts allowed it is $\Sigma^{-1}\mathbf 1/C$ (Lesson 31.1). Its first-order condition says every asset has the same marginal variance: $(\Sigma w)_i=\sigma^2_{\text{GMV}}$ for all $i$. Two consequences follow. Each asset's risk share $w_i(\Sigma w)_i/\sigma^2$ equals its weight, so a portfolio with 86% in one asset also takes 86% of its risk from it. And the correlation of asset $i$ with the portfolio is $\sigma_{\text{GMV}}/\sigma_i$, so the lowest-volatility asset is the one most correlated with the portfolio. With a long-only constraint, write the problem as $\min\tfrac12w^\top\Sigma w$. The Karush–Kuhn–Tucker conditions then keep the equal marginal variance for held assets, any excluded asset has a marginal variance at least as large, and the gap is its multiplier (Lesson 31.2). With $w^\top\Sigma w$ as the objective instead, every multiplier doubles, so the gap is half the multiplier. This gives a certificate you can check. Drop the assets with negative weights and re-solve. Then confirm the primal condition, that every re-solved weight is non-negative, and the dual condition, that every excluded asset's marginal variance is at least the common value. Dropping all negative assets at once need not find the right set of held assets: if either check fails, drop or restore one asset at a time, or use a quadratic-programming solver. Clarke, de Silva and Thorley (2006) report that, in their U.S. sample since 1968, long-only minimum-variance portfolios had about three-fourths of the realized risk of the capitalization-weighted market, with higher average returns. Concentration in low-volatility assets, as in the worked example below, is the method working as designed, not a bug.

**The diversification ratio.** Choueifaty and Coignard (2008) measure diversification as
$$\text{DR}(w)=\frac{w^\top\sigma}{\sqrt{w^\top\Sigma w}},$$
the weighted average volatility divided by the portfolio volatility. For long-only weights $\text{DR}\ge1$, with equality only when the held assets are perfectly correlated. For $n$ uncorrelated assets held at inverse-volatility weights, $w_i\sigma_i=k$, so $\text{DR}=nk/\sqrt{nk^2}=\sqrt n$. That is why $\text{DR}^2$ is often read as an effective number of independent bets.

**The maximum-diversification portfolio (MDP).** DR does not change when $w$ is rescaled. Setting its gradient to zero gives $\Sigma w\propto\sigma$, so without constraints $w_{\text{MDP}}\propto\Sigma^{-1}\sigma$. Substitute $x=Dw$, with $D=\operatorname{diag}(\sigma)$ and $\Sigma=DRD$ for the correlation matrix $R$. Then $\text{DR}=\mathbf 1^\top x/\sqrt{x^\top Rx}$, and maximizing it is the minimum-variance problem on the correlation matrix:
$$x^\star\propto R^{-1}\mathbf 1,\qquad w_{\text{MDP}}\propto D^{-1}x^\star .$$
The long-only MDP is likewise the long-only GMV of $R$, rescaled. Three properties follow from $\Sigma w=\lambda\sigma$.
- **Equal correlation with the portfolio.** Every held asset has the same correlation with the MDP, equal to $\text{DR}^{-1}$. In the long-only problem, an excluded asset is at least as correlated with it as any held asset.
- **Risk shares.** The risk shares are $w_i\sigma_i/w^\top\sigma$, the volatility-weighted weights, which are the entries of $x^\star$.
- **A tangency portfolio.** If every asset had the same Sharpe ratio, so that $\mu-r\mathbf 1\propto\sigma$, the tangency portfolio $\Sigma^{-1}(\mu-r\mathbf 1)$ would be the MDP. The MDP therefore embeds a view: equal reward per unit of volatility.

**Two effective numbers.** Weights and risk tell different stories, so report both. The effective number of positions is $N_w=1/\sum_iw_i^2$. The effective number of risk contributors is $N_p=1/\sum_ip_i^2$, with $p_i$ the risk shares of Lesson 31.3. Equal weights maximize $N_w$ but can still take most of their risk from one asset.

**Why 1/N is hard to beat.** DeMiguel, Garlappi and Uppal (2009) compared 14 optimized allocation models with equal weights across seven empirical datasets. None was consistently better than 1/N out of sample in Sharpe ratio, certainty-equivalent return or turnover. Calibrated to U.S. equity data, they estimated that sample-based mean–variance needs an estimation window of around 3,000 months with 25 assets, and about 6,000 months with 50, to beat 1/N. A back-of-envelope heuristic, which is not their derivation, suggests why the window must be long. If the sample mean $\hat\mu$ of $T$ observations is normal with covariance $\Sigma/T$, then
$$E\big[\hat\mu^\top\Sigma^{-1}\hat\mu\big]=\theta^2+\frac{N}{T},\qquad \theta^2=\mu^\top\Sigma^{-1}\mu .$$
The squared Sharpe ratio the optimizer believes it can earn is inflated by $N/T$, the estimation noise. Until $N/T$ is small next to $\theta^2$, the optimizer is mostly fitting noise. With a true annual Sharpe ratio of 0.5, the monthly $\theta^2$ is about 0.02, so $N/T$ only falls below $\theta^2$ after about fifty times $N$ months.

**Evidence.** Theoretical model: the GMV, MDP and certificate calculations, including the failure case in the workflow, use fictional inputs, and the $N/T$ heuristic is a theoretical argument. Clarke, de Silva and Thorley's risk comparison and DeMiguel, Garlappi and Uppal's comparison of optimizers with 1/N rest on historical observations; the 3,000- and 6,000-month windows come from a model calibrated to U.S. equity data.""",
        "case": r"""Cedar's three sleeves keep the inputs of Lesson 31.1: volatilities of 20%, 7% and 15% for IDX equities, SBN bonds and gold, and correlations of 0.1, 0.2 and 0.3.

**Step 1: the minimum-variance portfolio.** $\Sigma^{-1}\mathbf 1$, normalized, gives 7.40%, 86.53% and 6.07%, with volatility 6.7342%. The risk shares are 7.40%, 86.53% and 6.07%, identical to the weights, as the first-order condition predicts. Both effective numbers are 1.3193, so this is close to a one-asset portfolio. The correlations of the three sleeves with the portfolio are 0.3367, 0.9620 and 0.4489, which equal $\sigma_{\text{GMV}}/\sigma_i$: for example, 6.7342/7 = 0.9620. The diversification ratio is only 1.2544. All weights are positive, so the long-only GMV is the same portfolio.

**Step 2: the maximum-diversification portfolio.** The minimum-variance weights of the correlation matrix are 37.23%, 34.04% and 28.72%. Dividing by the volatilities and renormalizing gives the MDP: 21.55%, 56.29% and 22.16%, with volatility 7.8827%. Its diversification ratio is 1.4683, the maximum attainable. Each sleeve's correlation with the MDP is 0.6811, which equals 1/1.4683. The risk shares, 37.23%, 34.04% and 28.72%, are exactly the correlation-matrix weights. The effective number of positions is 2.4249 and the effective number of risk contributors is 2.9671, so the MDP is the most balanced of the three in risk. Its smallest weight, 21.55%, is positive, so no constraint binds.

**Step 3: equal weights.** 1/N has the largest effective number of positions, 3.0000, but its risk shares are 53.56%, 10.68% and 35.76%, so only 2.3465 effective risk contributors. Its diversification ratio is 1.4118 and its volatility 9.9163%.

**Step 4: a long-only check that binds.** Add USD Treasuries, with 5% volatility and correlations of −0.2, 0.5 and 0.25 with equities, SBN and gold. Solving $\Sigma x=\mathbf 1$ by 400 Gauss–Seidel sweeps, which converge because $\Sigma$ is positive definite, gives an unconstrained GMV of 9.06%, 10.49%, −1.74% and 82.19%. Gold is shorted. For the long-only version, drop gold and re-solve on the other three assets: 8.80%, 9.87%, 0.00% and 81.33%. The certificate holds. The primal check passes, because all three re-solved weights are positive. The dual check passes too: the three held assets (equities, SBN and UST) all have marginal variance 0.002030, and gold's is 0.002364, so its multiplier is 0.000334 ≥ 0 and adding gold would raise variance. The long-only volatility is $\sqrt{0.002030}=4.5057\%$, because $w^\top\Sigma w=\sum_iw_i(\Sigma w)_i$ equals the common marginal variance. With 81.33% in the lowest-volatility asset, the effective number of positions is 1.4728.

**Step 5: how much history an optimizer needs.** An annual Sharpe ratio of 0.5 is a monthly $\theta^2=0.25/12=0.020833$. The noise term $N/T$ falls to that level only after 144 months with three assets, and 1,200 months with 25. Below those windows, most of the squared Sharpe ratio an optimizer sees comes from estimation error. This is a heuristic, not DeMiguel, Garlappi and Uppal's reasoning. It marks only where noise equals signal, while an optimizer needs noise well below signal, and their own estimated windows, quoted above, are longer still.""",
        "workflow": r"""**Tools.** Both long-only problems are quadratic programs, and the MDP is the GMV of the correlation matrix. The recipe below was checked with numpy 2.5 and cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp

sig = np.sqrt(np.diag(Sigma))
corr = Sigma / np.outer(sig, sig)

w = cp.Variable(n)
cp.Problem(cp.Minimize(cp.quad_form(w, Sigma)), [cp.sum(w) == 1, w >= 0]).solve()
w_gmv = w.value

x = cp.Variable(n)                                   # MDP: GMV of the correlation matrix,
cp.Problem(cp.Minimize(cp.quad_form(x, corr)), [cp.sum(x) == 1, x >= 0]).solve()
w_mdp = (x.value / sig) / (x.value / sig).sum()      # rescaled by 1 / volatility

def diversification_ratio(w):
    return w @ sig / np.sqrt(w @ Sigma @ w)
```

Solvers return tiny weights, on the order of 1e-20 (solver noise), for assets at their bound. Clip them to zero before reporting, and read the binding set from the dual values of `w >= 0`.

**Diagnostics.**
- Report $N_w$, $N_p$, DR and the largest single risk share for every candidate. A minimum-variance portfolio with $N_p$ near 1 is one asset with decorations.
- Check the optimality certificate: non-negative weights, equal marginal variance across held assets, and a marginal variance at least as high for each excluded asset.
- For the MDP, check that the held assets' correlations with the portfolio are equal and that each equals $\text{DR}^{-1}$.
- Re-estimate $\Sigma$ on a shifted window and recompute. The GMV's dominant holding can switch to another low-volatility asset when a volatility estimate moves a little.
- Compare out of sample against 1/N, on the same rebalancing dates and with the same costs, as Lesson 31.9 will require.

**Failure modes.**
- Treating low volatility as low risk. A GMV portfolio that is 80% one bond sleeve carries that sleeve's duration, credit and liquidity risk, which a covariance matrix of calm-period returns may not show.
- Reading a high DR as protection. DR is computed from the same correlations that rise in stress, so it can fall exactly when it matters.
- Forgetting that the MDP embeds a view: it is the tangency portfolio only if every asset offers the same Sharpe ratio.
- Comparing optimizers with 1/N in sample. The optimizer always wins there, because it was fitted to the same data.

**When the model fails.** A minimum-variance portfolio is only as good as the variance it trusts most. Keep the weights of Steps 1 to 3, but suppose the bond sleeve's true volatility is 14%, twice the estimate, with the correlations unchanged. The GMV, 86.53% in bonds, now has a volatility of 12.6699%, above 1/N at 11.1704% and the MDP at 10.9530%: the minimum-variance portfolio has become the riskiest of the three. Re-optimized on the true matrix, the GMV would hold 20.91%, 45.70% and 33.39%, with a volatility of 10.7919%. The ranking turns well before the volatility doubles. The estimated GMV is riskier than the MDP once the bond's true volatility passes 9.66%, and riskier than 1/N once it passes 11.72%. The diagnostics above give the warning in advance. An effective number of risk contributors of 1.3193 and a bond risk share of 86.53% say that the portfolio's risk rests on a single estimate, and re-estimating on a shifted or stressed window tests that estimate directly.

**What to report.** The estimation window, the weights, the volatility, DR, $N_w$, $N_p$, the largest risk share, the binding constraints with their multipliers, the turnover since the last rebalance and an out-of-sample comparison with 1/N. Do not present any of these as a recommendation.""",
        "formula": '\\text{DR}(w)=\\frac{w^\\top\\sigma}{\\sqrt{w^\\top\\Sigma w}},\\qquad w_{\\text{MDP}}\\propto\\Sigma^{-1}\\sigma=D^{-1}R^{-1}\\mathbf 1,\\qquad N_w=\\frac{1}{\\sum_i w_i^2},\\qquad N_p=\\frac{1}{\\sum_i p_i^2},\\qquad E\\big[\\hat\\mu^\\top\\Sigma^{-1}\\hat\\mu\\big]=\\theta^2+\\frac{N}{T}',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar multi-asset fund: IDX equities, SBN bonds, gold.
v = [0.20, 0.07, 0.15]
r12 = 0.1
r13 = 0.2
r23 = 0.3

def inv3(a11, a12, a13, a22, a23, a33):
    # Symmetric 3x3 inverse by cofactors: [det, i11, i12, i13, i22, i23, i33].
    c11 = a22 * a33 - a23 * a23
    c12 = a23 * a13 - a12 * a33
    c13 = a12 * a23 - a22 * a13
    c22 = a11 * a33 - a13 * a13
    c23 = a12 * a13 - a11 * a23
    c33 = a11 * a22 - a12 * a12
    det = a11 * c11 + a12 * c12 + a13 * c13
    return [det, c11 / det, c12 / det, c13 / det, c22 / det, c23 / det, c33 / det]

def rowsum(m):
    return [m[1] + m[2] + m[3], m[2] + m[4] + m[5], m[3] + m[5] + m[6]]

S = [[v[0] * v[0], r12 * v[0] * v[1], r13 * v[0] * v[2]],
     [r12 * v[0] * v[1], v[1] * v[1], r23 * v[1] * v[2]],
     [r13 * v[0] * v[2], r23 * v[1] * v[2], v[2] * v[2]]]

def describe(name, w):
    s = [S[0][0] * w[0] + S[0][1] * w[1] + S[0][2] * w[2],
         S[1][0] * w[0] + S[1][1] * w[1] + S[1][2] * w[2],
         S[2][0] * w[0] + S[2][1] * w[1] + S[2][2] * w[2]]
    var = w[0] * s[0] + w[1] * s[1] + w[2] * s[2]
    vol = sqrt(var)
    dr = (w[0] * v[0] + w[1] * v[1] + w[2] * v[2]) / vol
    hw = w[0] * w[0] + w[1] * w[1] + w[2] * w[2]
    p0 = w[0] * s[0] / var
    p1 = w[1] * s[1] / var
    p2 = w[2] * s[2] / var
    print(name, "weights percent:", f"{w[0] * 100:.2f}", f"{w[1] * 100:.2f}", f"{w[2] * 100:.2f}")
    print(name, "volatility percent:", f"{vol * 100:.4f}")
    print(name, "diversification ratio:", f"{dr:.4f}")
    print(name, "effective number of positions:", f"{1 / hw:.4f}")
    print(name, "risk shares percent:", f"{p0 * 100:.2f}", f"{p1 * 100:.2f}", f"{p2 * 100:.2f}")
    print(name, "effective number of risk contributors:", f"{1 / (p0 * p0 + p1 * p1 + p2 * p2):.4f}")
    print(name, "correlations with the portfolio:", f"{s[0] / (v[0] * vol):.4f}", f"{s[1] / (v[1] * vol):.4f}", f"{s[2] / (v[2] * vol):.4f}")
    print(name, "smallest weight percent:", f"{min(w[0], min(w[1], w[2])) * 100:.2f}")
    return dr

# Step 1: global minimum variance, Sigma^-1 1 normalized.
g = rowsum(inv3(S[0][0], S[0][1], S[0][2], S[1][1], S[1][2], S[2][2]))
tg = g[0] + g[1] + g[2]
describe("GMV", [g[0] / tg, g[1] / tg, g[2] / tg])

# Step 2: maximum diversification = GMV of the correlation matrix, rescaled by 1/vol.
x = rowsum(inv3(1.0, r12, r13, 1.0, r23, 1.0))
tx = x[0] + x[1] + x[2]
print("Correlation-matrix GMV percent:", f"{x[0] / tx * 100:.2f}", f"{x[1] / tx * 100:.2f}", f"{x[2] / tx * 100:.2f}")
m = [x[0] / v[0], x[1] / v[1], x[2] / v[2]]
tm = m[0] + m[1] + m[2]
dr_mdp = describe("MDP", [m[0] / tm, m[1] / tm, m[2] / tm])
print("One over MDP diversification ratio:", f"{1 / dr_mdp:.4f}")

# Step 3: equal weights.
describe("1/N", [1 / 3, 1 / 3, 1 / 3])

# Step 4: a fourth asset makes the long-only bound bind.
v4 = [0.20, 0.07, 0.15, 0.05]
r4 = [[1.0, 0.1, 0.2, -0.2], [0.1, 1.0, 0.3, 0.5], [0.2, 0.3, 1.0, 0.25], [-0.2, 0.5, 0.25, 1.0]]

def c4(i, j):
    return r4[i][j] * v4[i] * v4[j]

# Unconstrained GMV: solve Sigma x = 1 by Gauss-Seidel sweeps (Sigma is positive definite).
z0 = 0.0
z1 = 0.0
z2 = 0.0
z3 = 0.0
for sweep in range(400):
    z0 = (1 - c4(0, 1) * z1 - c4(0, 2) * z2 - c4(0, 3) * z3) / c4(0, 0)
    z1 = (1 - c4(1, 0) * z0 - c4(1, 2) * z2 - c4(1, 3) * z3) / c4(1, 1)
    z2 = (1 - c4(2, 0) * z0 - c4(2, 1) * z1 - c4(2, 3) * z3) / c4(2, 2)
    z3 = (1 - c4(3, 0) * z0 - c4(3, 1) * z1 - c4(3, 2) * z2) / c4(3, 3)
tz = z0 + z1 + z2 + z3
print("Four-asset GMV percent:", f"{z0 / tz * 100:.2f}", f"{z1 / tz * 100:.2f}", f"{z2 / tz * 100:.2f}", f"{z3 / tz * 100:.2f}")
print("Four-asset GMV gold weight percent:", f"{z2 / tz * 100:.2f}")
res = 1 - (c4(0, 0) * z0 + c4(0, 1) * z1 + c4(0, 2) * z2 + c4(0, 3) * z3)
print("Gauss-Seidel residual, first row:", f"{abs(res):.1e}")

# Long-only: drop gold, solve the three-asset GMV on equity, SBN, UST, then check the KKT condition.
k = rowsum(inv3(c4(0, 0), c4(0, 1), c4(0, 3), c4(1, 1), c4(1, 3), c4(3, 3)))
tk = k[0] + k[1] + k[2]
w0 = k[0] / tk
w1 = k[1] / tk
w3 = k[2] / tk
print("Long-only GMV percent:", f"{w0 * 100:.2f}", f"{w1 * 100:.2f}", "0.00", f"{w3 * 100:.2f}")
print("Long-only GMV UST weight percent:", f"{w3 * 100:.2f}")
lam0 = c4(0, 0) * w0 + c4(0, 1) * w1 + c4(0, 3) * w3
lam1 = c4(1, 0) * w0 + c4(1, 1) * w1 + c4(1, 3) * w3
lam3 = c4(3, 0) * w0 + c4(3, 1) * w1 + c4(3, 3) * w3
lamg = c4(2, 0) * w0 + c4(2, 1) * w1 + c4(2, 3) * w3
print("Marginal variance of held assets:", f"{lam0:.6f}", f"{lam1:.6f}", f"{lam3:.6f}")
print("Marginal variance of gold:", f"{lamg:.6f}")
print("Gold multiplier (must be >= 0):", f"{lamg - lam0:.6f}")
print("Long-only GMV volatility percent:", f"{sqrt(lam0) * 100:.4f}")
print("Long-only GMV effective number of positions:", f"{1 / (w0 * w0 + w1 * w1 + w3 * w3):.4f}")

# Step 5: how long a sample before mean noise N/T falls to the true squared Sharpe ratio?
theta2 = 0.5 * 0.5 / 12
print("Monthly squared Sharpe ratio:", f"{theta2:.6f}")
print("Months for N/T = theta^2 with N = 3:", f"{3 / theta2:.0f}")
print("Months for N/T = theta^2 with N = 25:", f"{25 / theta2:.0f}")

# When the model fails: the bond sleeve's true volatility is vb, not 7%; correlations unchanged.
def svar(w, vb):
    a = w[0] * v[0]
    b = w[1] * vb
    c = w[2] * v[2]
    return a * a + b * b + c * c + 2 * (r12 * a * b + r13 * a * c + r23 * b * c)

gw = [g[0] / tg, g[1] / tg, g[2] / tg]
mw = [m[0] / tm, m[1] / tm, m[2] / tm]
ew = [1 / 3, 1 / 3, 1 / 3]
print("Bond vol 14%, GMV volatility percent:", f"{sqrt(svar(gw, 0.14)) * 100:.4f}")
print("Bond vol 14%, MDP volatility percent:", f"{sqrt(svar(mw, 0.14)) * 100:.4f}")
print("Bond vol 14%, 1/N volatility percent:", f"{sqrt(svar(ew, 0.14)) * 100:.4f}")
gt = rowsum(inv3(v[0] * v[0], r12 * v[0] * 0.14, r13 * v[0] * v[2], 0.14 * 0.14, r23 * 0.14 * v[2], v[2] * v[2]))
tt = gt[0] + gt[1] + gt[2]
print("Bond vol 14%, re-optimized GMV percent:", f"{gt[0] / tt * 100:.2f}", f"{gt[1] / tt * 100:.2f}", f"{gt[2] / tt * 100:.2f}")
print("Bond vol 14%, re-optimized GMV bond weight percent:", f"{gt[1] / tt * 100:.2f}")
print("Bond vol 14%, re-optimized GMV volatility percent:", f"{sqrt(1 / tt) * 100:.4f}")

def crossing(other):
    # Bond volatility at which the estimated GMV becomes as risky as another portfolio (bisection).
    lo = 0.07
    hi = 0.2
    for it in range(40):
        mid = (lo + hi) / 2
        if svar(gw, mid) < svar(other, mid):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

print("Bond volatility at which the GMV matches the MDP percent:", f"{crossing(mw) * 100:.2f}")
print("Bond volatility at which the GMV matches 1/N percent:", f"{crossing(ew) * 100:.2f}")""",
        "expected": None,
        "task": "In a flight-to-quality regime, Cedar's risk team re-estimates the equity–bond correlation at −0.2 and keeps the other inputs (volatilities 20%, 7%, 15%; equity–gold 0.2; bond–gold 0.3). For the GMV, the MDP and 1/N, compute the weights, the volatility, the diversification ratio, the effective number of positions, the risk shares and the effective number of risk contributors, and check whether any long-only constraint binds. Then explain why the GMV risk shares equal its weights, why all three assets have the same correlation with the MDP, and which portfolio gained most from the negative correlation.",
        "solution": "GMV: Σ⁻¹1 normalized gives 15.09% equities, 84.16% bonds and 0.75% gold, with volatility 6.1032%, DR 1.4782 and an effective number of positions of 1.3677. Its risk shares are 15.09%, 84.16% and 0.75%, so the effective number of risk contributors is also 1.3677. All weights are positive, so the long-only GMV is the same, but gold is close to its bound. MDP: the correlation-matrix GMV gives risk shares of 42.33%, 40.93% and 16.74%, and rescaling by 1/σ gives weights of 23.31%, 64.40% and 12.29%. The volatility is 6.7433%, DR is 1.6332 (the maximum), N_w is 2.0655 and N_p is 2.6687, and every asset's correlation with the MDP is 0.6123 = 1/1.6332. 1/N: volatility 9.4340%, DR 1.4840, N_w 3, risk shares 53.93%, 6.55% and 39.51%, and N_p 2.2158. The GMV risk shares equal its weights because the first-order condition makes every marginal variance (Σw)_i equal to σ²_GMV, so w_i(Σw)_i/σ² = w_i. The MDP correlations are equal because Σw ∝ σ, so corr(i, MDP) = (Σw)_i/(σ_iσ_p) is the same for every i and equals 1/DR. The negative equity–bond correlation makes equities a hedge for bonds: the GMV doubles its equity weight to 15.09%. Which portfolio gained most depends on the measure. By diversification ratio it is the GMV, from 1.2544 to 1.4782 (+0.224, against +0.165 for the MDP and +0.072 for 1/N). By volatility it is the MDP, from 7.8827% to 6.7433% (−1.14 points, against −0.63 for the GMV and −0.48 for 1/N).",
        "questions": [
            ('A portfolio holds 50% in an asset with 20% volatility and 50% in one with 10% volatility, and their correlation is 0.25. What is its diversification ratio?', '1.22', '1.50', '0.82', "The weighted average volatility is 0.5 × 20% + 0.5 × 10% = 15%. The variance is 0.25 × 0.04 + 0.25 × 0.01 + 2 × 0.25 × 0.25 × 0.2 × 0.1 = 0.015, a volatility of 12.25%, so DR = 15/12.25 = 1.22. The figure 0.82 is the inverse ratio, and a long-only DR cannot be below 1. The figure 1.50 compares 15% with the 10% asset's volatility, not with the portfolio's."),
            ("In an unconstrained global minimum-variance portfolio, how does each asset's share of portfolio variance compare with its weight?", "It equals the asset's weight exactly", 'It equals one over the number of assets', "It is proportional to the asset's volatility", 'The GMV first-order condition makes every marginal variance equal: (Σw)_i = σ²_GMV for every i. The risk share is w_i(Σw)_i/σ²_GMV = w_i, so a GMV with 86% in one asset takes 86% of its risk from it. Equal risk shares describe the ERC portfolio of Lesson 31.3, not the GMV.'),
            ('An analyst estimates the mean vector of N = 10 assets from T monthly returns. The true monthly squared Sharpe ratio is θ² = 0.02. How many months are needed before the noise term N/T falls to a quarter of θ²?', '2,000 months', '500 months', '8,000 months', 'E[μ̂ᵀΣ⁻¹μ̂] = θ² + N/T, so the requirement is N/T = θ²/4 = 0.005, and T = 10/0.005 = 2,000 months, about 167 years. The figure 500 months makes N/T equal to θ² itself, where half the apparent squared Sharpe ratio is noise. The figure 8,000 months divides by θ²/16 instead of θ²/4.'),
            ("An unconstrained maximum-diversification portfolio has a diversification ratio of 1.6. What is the correlation between each asset's return and the portfolio's return?", '0.625', '0.391', '0.791', 'At the MDP, Σw = λσ, so corr(i, MDP) = (Σw)_i/(σ_iσ_p) = λ/σ_p for every asset. Since σ_p² = λ wᵀσ, this equals σ_p/(wᵀσ) = 1/DR = 1/1.6 = 0.625. The value 0.391 is 1/DR², and 0.791 is 1/√DR. Neither follows from the first-order condition.'),
        ],
        "references": [
            ('Clarke, de Silva & Thorley 2006 · Minimum-Variance Portfolios in the U.S. Equity Market', 'https://doi.org/10.3905/jpm.2006.661366'),
            ('Choueifaty & Coignard 2008 · Toward Maximum Diversification', 'https://doi.org/10.3905/JPM.2008.35.1.40'),
            ('DeMiguel, Garlappi & Uppal 2009 · Optimal Versus Naive Diversification: How Inefficient is the 1/N Portfolio Strategy?', 'https://doi.org/10.1093/rfs/hhm075'),
        ],
        "terms": [
            ('Diversification ratio', "The weighted average of asset volatilities divided by the portfolio's volatility. It is 1 for perfectly correlated holdings and grows as correlations fall."),
            ('Maximum-diversification portfolio', 'The portfolio with the highest diversification ratio. Without constraints its weights are proportional to Σ⁻¹σ, and every asset it holds has the same correlation with it.'),
            ('Effective number of positions', 'One over the sum of squared weights: the number of equal positions that would be as concentrated as the portfolio. Computed on risk shares instead of weights, it counts effective risk contributors.'),
        ],
    },
    {
        "id": '31.5',
        "part": 2,
        "title": 'The Kelly criterion in continuous time: multi-asset and fractional Kelly',
        "objective": 'Derive the continuous-time growth rate of a rebalanced portfolio, compute single- and multi-asset Kelly fractions, quantify what fractional Kelly trades away, and measure the growth lost when expected returns are overestimated.',
        "principle": r"""Lesson 5.4 introduced the binary-bet Kelly fraction $f^*=p-(1-p)/b$ and half Kelly, and it warned that the model's inputs matter more than its arithmetic. Its research extension summarized MacLean, Thorp and Ziemba on growth falling to the riskless rate at twice the Kelly wager. This lesson moves to continuous-time, multi-asset Kelly, derives the growth function behind that statement, and puts numbers on the cost of estimation error.

**The criterion.** Kelly (1956) studied a gambler who bets on the output of a noisy communication channel and reinvests the winnings. Maximizing the expected logarithm of wealth makes capital grow at an exponential rate equal to the channel's information rate. The general argument is the law of large numbers. With independent, identically distributed period returns $R_t(f)$ under a fixed betting rule $f$,
$$\frac1n\log\frac{W_n}{W_0}=\frac1n\sum_{t=1}^{n}\log\big(1+R_t(f)\big)\;\longrightarrow\;E\big[\log(1+R(f))\big],$$
so the rule that maximizes $E[\log(1+R)]$ maximizes the long-run growth rate of wealth with probability one. The median of wealth grows at that rate, the mean does not, and the long run can be very long.

**Continuous time.** Let risky prices follow geometric Brownian motion with expected returns $\mu$ and covariance $\Sigma$ per year. Hold fractions $f$ of wealth in them, keep the rest in cash at rate $r$, and rebalance continuously. Then $dW/W=[r+f^\top(\mu-r\mathbf 1)]\,dt+f^\top dZ$ with $\operatorname{Var}(f^\top dZ)=f^\top\Sigma f\,dt$, and Itô's lemma gives the drift of $\log W$:
$$g(f)=r+f^\top(\mu-r\mathbf 1)-\tfrac12 f^\top\Sigma f,\qquad f^*=\Sigma^{-1}(\mu-r\mathbf 1),\qquad g(f^*)=r+\tfrac12\theta^2 .$$
Here $\theta^2=(\mu-r\mathbf 1)^\top\Sigma^{-1}(\mu-r\mathbf 1)$ is the squared Sharpe ratio of the tangency portfolio from Lesson 31.1. The Kelly vector is that tangency portfolio scaled by $A-Cr$, so Kelly chooses the tangency mix and then sets its leverage. With one asset, $f^*=(\mu-r)/\sigma^2$: the Sharpe ratio divided by the volatility. Low-volatility assets with modest Sharpe ratios therefore get very large Kelly positions.

**Fractional Kelly.** Scaling to $f=cf^*$ gives
$$g(cf^*)=r+\big(c-\tfrac12c^2\big)\theta^2,\qquad \operatorname{sd}\big(d\log W\big)=c\,\theta\sqrt{dt}.$$
The share of the full-Kelly excess growth kept is $(2c-c^2)$. Half Kelly keeps 75% of the excess growth with half the volatility, and at $c=2$ the growth falls to exactly $r$; beyond that it is below cash. Growth is symmetric around $c=1$ (at $c=0.5$ and $c=1.5$ it is the same), but the volatility is three times higher at 1.5, so underbetting dominates overbetting. Every fractional Kelly portfolio holds the same risky mix plus cash or borrowing, so it lies on the capital market line. In this lognormal model, fraction $c$ is also the optimum of an investor with constant relative risk aversion $\gamma=1/c$, which Lesson 31.8 derives.

**Short-run risk.** Over $T$ years $\log(W_T/W_0)-rT$ is normal, with mean $(c-\tfrac12c^2)\theta^2T$ and standard deviation $c\theta\sqrt T$, so
$$P\big(W_T<W_0e^{rT}\big)=\Phi\big(-(1-\tfrac c2)\,\theta\sqrt T\big).$$
At full Kelly with $\theta=0.3$, the chance of being behind cash after ten years is about one in three.

**Estimation error.** Size $f$ from estimated means $\hat\mu=\mu+e$. Substituting $\hat f=\Sigma^{-1}(\hat\mu-r\mathbf 1)$ into the true growth function gives the exact loss
$$g(\hat f)=g(f^*)-\tfrac12\,e^\top\Sigma^{-1}e .$$
The loss is quadratic in the error and weighted by $\Sigma^{-1}$, the same amplification as in Lesson 31.1: errors along low-variance directions cost the most. For a fraction $c$ of the estimated Kelly vector, $g=r+c(\hat\mu-r\mathbf 1)^\top\Sigma^{-1}(\mu-r\mathbf 1)-\tfrac12c^2(\hat\mu-r\mathbf 1)^\top\Sigma^{-1}(\hat\mu-r\mathbf 1)$. When the means are overstated, a fraction below one recovers part of the loss.

**Good and bad properties.** MacLean, Thorp and Ziemba (2011) summarize the commonly cited good and bad properties of the criterion. The main good property is that Kelly maximizes the limiting exponential growth rate of wealth. The main bad property is that its suggested wagers may be very large, so it can be very risky in the short term; in continuous-time settings, growth falls to the riskless rate at twice the Kelly wager. Fractional Kelly gives up some growth to reduce that short-term risk. None of this makes Kelly sizing a source of return: it is an optimal response to inputs you have to estimate.

**Evidence.** Theoretical model: the continuous-time growth of rebalanced lognormal portfolios, evaluated at fictional inputs, including the failure case in the workflow. The properties quoted from MacLean, Thorp and Ziemba are theoretical results, not estimates from market data.""",
        "case": r"""Cedar's research desk sizes a position in IDX equities against cash, with an expected return of 9%, a riskless rate of 3% and volatility of 20%, and then repeats the exercise for the fund's three sleeves (Lesson 31.1 inputs). Returns are lognormal and rebalancing is continuous.

**Step 1: one asset.** The Sharpe ratio is 0.06/0.20 = 0.30 and the Kelly fraction is $f^*=0.06/0.04=1.5$, so 150% of wealth in equities, financed by borrowing half the capital. The growth rates are:
- **Half Kelly, $f=0.75$:** 6.3750% a year, with log-wealth volatility 15.00%. That keeps 0.7500 of the Kelly excess growth.
- **Full Kelly, $f=1.5$:** $g=3\%+1.5\times6\%-\tfrac12(1.5^2)(0.04)=7.5000\%$, with volatility 30.00%.
- **Double Kelly, $f=3$:** 3.0000%, exactly the riskless rate, with volatility 60.00%. That keeps 0.0000 of the excess growth.

The probability of trailing cash after ten years is $\Phi(-(1-c/2)\times0.3\times\sqrt{10})$. That gives 0.2384 at half Kelly, 0.3176 at full Kelly and 0.5000 at double Kelly. Even the growth-optimal position leaves almost a one-in-three chance of a decade behind a deposit.

**Step 2: a two-point overestimate.** Suppose the true mean is 7%, but the desk sized on 9%. The true Kelly fraction is 1.0000, worth 5.0000% a year. Full Kelly sized on 9% ($f=1.5$) earns only 4.5000%. The shortfall, 0.5000 points, matches $\tfrac12e^2/\sigma^2=\tfrac12(0.02^2)/0.04$. Half Kelly sized on 9% ($f=0.75$) earns 4.8750%, more than full Kelly does. Shrinking the bet partly undoes the error in the mean.

**Step 3: three assets.** $f^*=\Sigma^{-1}(\mu-r\mathbf 1)$ gives 140.21% equities, 623.79% bonds and −80.28% gold. The net exposure is 6.8372 times capital and the gross exposure 8.4427. Normalized, the mix is the tangency portfolio of Lesson 31.1: 20.51%, 91.23% and −11.74%. With $\theta^2=0.263235$, the Kelly growth is $g=3\%+\tfrac12(0.263235)=16.1617\%$, at a log-wealth volatility of 51.31%. Half Kelly gives 12.8713%. The bond sleeve's 7% volatility is what makes Kelly lever it more than six times. This is the "very large wagers" property in a realistic-looking allocation.

**Step 4: an error the optimizer cannot see.** Now overstate every mean by 2 points, as would happen if excess returns were computed against a riskless rate 2 points too low. The estimated Kelly net exposure jumps to 11.2475. Under the true means, full Kelly on the inflated inputs grows at 11.7515%, a loss of 4.4103 points from 16.1617%. That loss equals $\tfrac12(0.02)^2C$ with $C=\mathbf 1^\top\Sigma^{-1}\mathbf 1$, because a uniform error shifts the Kelly vector by $\Sigma^{-1}\mathbf 1$ times 0.02, and that shift is dominated by the low-variance bond. Half Kelly on the same inflated inputs grows at 15.1874%. The misstatement raised the net exposure by about 65%, and halving the position brought it to 5.62, close to the true 6.84.""",
        "workflow": r"""**Tools.** The unconstrained answer is one linear solve. Mandates add leverage and long-only limits, and fat tails call for the exact logarithm rather than the quadratic approximation. The recipes below were checked with numpy 2.5 and cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp

f_star = np.linalg.solve(Sigma, mu - rf)            # unconstrained continuous-time Kelly

f = cp.Variable(n)                                  # quadratic growth, leverage-capped
growth = rf + (mu - rf) @ f - 0.5 * cp.quad_form(f, Sigma)
cp.Problem(cp.Maximize(growth), [cp.sum(f) <= 1.5, f >= 0]).solve()

# Scenario Kelly: X is a T x n array of per-period excess returns,
# rf_m the per-period riskless rate; maximizes the sample mean of log growth.
g = cp.Variable(n)
cp.Problem(cp.Maximize(cp.sum(cp.log(1 + rf_m + X @ g)) / X.shape[0]),
           [cp.sum(g) <= 1.5, g >= 0]).solve()
```

The scenario version uses each period's actual return, so a single crash scenario in `X` caps the position automatically, because the logarithm of a non-positive wealth is undefined. The flip side is that it fits the sample: with a few hundred scenarios, its weights inherit the noise in the sample means (Lesson 31.4).

**Diagnostics.**
- Report $f^*$, its net and gross exposure, and $g$ at $c=0.5$, 1 and 2. If growth at your chosen $c$ is not well above $r$, the edge does not justify the leverage.
- Recompute $f^*$ with each mean moved by one standard error, and report the growth loss $\tfrac12e^\top\Sigma^{-1}e$ for each move.
- Check the units: $\mu$, $r$ and $\Sigma$ must share a horizon, and $\mu-r$ must be computed against the rate you can actually borrow at. A financing spread lowers the Kelly leverage.
- Report the probability of trailing cash over the investor's horizon, not only the long-run growth rate.

**Failure modes.**
- Treating $f^*$ as a target. It is the edge of a cliff: beyond twice $f^*$ growth is below cash, and the inputs are never known well enough to stand next to it.
- Applying the continuous-time formula to positions that gap or can lose more than the margin posted. In discrete time, a levered position can lose more than 100% of capital, and the logarithm then has no value.
- Ignoring correlation risk. Kelly leverage on assets believed to be independent multiplies the damage when they move together.
- Mixing up Kelly fractions and capital weights: 623.79% in bonds is a leverage decision that needs a financing source, margin rules and counterparties.

**When the model fails.** Kelly turns a low volatility into leverage, so an understated volatility oversizes the position just as an overstated mean does. Keep the means and correlations of Step 3, but suppose the bond sleeve's true volatility is 10.5% rather than 7%. The Kelly fractions sized on 7% then grow at only 4.4216% a year, not the 16.1617% the desk expects. The Kelly fractions for the true matrix hold 266.08% in bonds instead of 623.79% and would grow at 11.0472%. The position sized on 7% sits close to the cliff named in the failure modes: full Kelly grows no faster than cash once the bond's true volatility reaches 10.85%, an error of about half the estimate. Half Kelly on the same wrong inputs grows at 9.9363%, much closer to the true optimum, which is the practical case for fractional Kelly. The diagnostic that catches the error is the break-even volatility: report, for the position you hold, the bond volatility at which its growth falls to the riskless rate, 10.85% here, and ask whether the data can rule it out. A second check extends the list above from means to volatilities: recompute $g$ with each volatility raised by its standard error.

**What to report.** The inputs and their standard errors, the borrowing rate, $f^*$ with its net and gross exposure, the chosen fraction $c$ with its growth, volatility and probability of trailing cash over the horizon, and the growth loss under plausible errors in the means. These are model outputs, not advice to take any position.""",
        "formula": 'g(f)=r+f^\\top(\\mu-r\\mathbf 1)-\\tfrac12f^\\top\\Sigma f,\\qquad f^*=\\Sigma^{-1}(\\mu-r\\mathbf 1),\\qquad g(cf^*)=r+\\big(c-\\tfrac12c^2\\big)\\theta^2,\\qquad g(\\hat f)=g(f^*)-\\tfrac12e^\\top\\Sigma^{-1}e',
        "language": 'python',
        "code": r"""from math import sqrt, exp

# One lognormal asset (IDX equities) and cash, continuous rebalancing.
mu = 0.09
r = 0.03
s = 0.20

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def growth(f, m):
    # Expected log growth rate g(f) = r + f (m - r) - f^2 s^2 / 2.
    return r + f * (m - r) - 0.5 * f * f * s * s

# Step 1: the Kelly fraction and growth at half, full and double Kelly.
kelly = (mu - r) / (s * s)
sr = (mu - r) / s
print("Kelly fraction:", f"{kelly:.4f}")
print("Sharpe ratio:", f"{sr:.4f}")
years = 10
for c in [0.5, 1.0, 2.0]:
    f = c * kelly
    g = growth(f, mu)
    vol = f * s
    z = (g - r) / vol * sqrt(years)
    print("Multiple", c, "of Kelly: growth percent:", f"{g * 100:.4f}")
    print("Multiple", c, "of Kelly: log-wealth volatility percent:", f"{vol * 100:.2f}")
    print("Multiple", c, "of Kelly: share of Kelly excess growth:", f"{(g - r) / (growth(kelly, mu) - r):.4f}")
    print("Multiple", c, "of Kelly: P(trail cash after 10 years):", f"{phi(-z):.4f}")

# Step 2: the mean is overestimated by 2 points; the true mean is 7 percent.
true_mu = 0.07
print("True growth, full Kelly sized on 9 percent:", f"{growth(kelly, true_mu) * 100:.4f}")
print("True growth, half Kelly sized on 9 percent:", f"{growth(0.5 * kelly, true_mu) * 100:.4f}")
true_kelly = (true_mu - r) / (s * s)
print("True Kelly fraction:", f"{true_kelly:.4f}")
print("True optimal growth percent:", f"{growth(true_kelly, true_mu) * 100:.4f}")
print("Loss formula 0.5 e^2 / s^2, points:", f"{0.5 * 0.02 * 0.02 / (s * s) * 100:.4f}")

# Step 3: multi-asset Kelly for the Cedar fund, f* = Sigma^-1 (mu - r).
v1 = 0.20
v2 = 0.07
v3 = 0.15
m1 = 0.09
m2 = 0.06
m3 = 0.04
s11 = v1 * v1
s22 = v2 * v2
s33 = v3 * v3
s12 = 0.1 * v1 * v2
s13 = 0.2 * v1 * v3
s23 = 0.3 * v2 * v3

def inv3(a11, a12, a13, a22, a23, a33):
    # Symmetric 3x3 inverse by cofactors: [det, i11, i12, i13, i22, i23, i33].
    c11 = a22 * a33 - a23 * a23
    c12 = a23 * a13 - a12 * a33
    c13 = a12 * a23 - a22 * a13
    c22 = a11 * a33 - a13 * a13
    c23 = a12 * a13 - a11 * a23
    c33 = a11 * a22 - a12 * a12
    det = a11 * c11 + a12 * c12 + a13 * c13
    return [det, c11 / det, c12 / det, c13 / det, c22 / det, c23 / det, c33 / det]

def mul(m, x1, x2, x3):
    return [m[1] * x1 + m[2] * x2 + m[3] * x3,
            m[2] * x1 + m[4] * x2 + m[5] * x3,
            m[3] * x1 + m[5] * x2 + m[6] * x3]

def g3(f, t1, t2, t3):
    # Growth of fractions f under true means t: r + f'(t - r) - f' Sigma f / 2.
    q = (f[0] * f[0] * s11 + f[1] * f[1] * s22 + f[2] * f[2] * s33
         + 2 * (f[0] * f[1] * s12 + f[0] * f[2] * s13 + f[1] * f[2] * s23))
    return r + f[0] * (t1 - r) + f[1] * (t2 - r) + f[2] * (t3 - r) - 0.5 * q

inv = inv3(s11, s12, s13, s22, s23, s33)
fk = mul(inv, m1 - r, m2 - r, m3 - r)
lev = fk[0] + fk[1] + fk[2]
sr2 = fk[0] * (m1 - r) + fk[1] * (m2 - r) + fk[2] * (m3 - r)
print("Kelly fractions percent:", f"{fk[0] * 100:.2f}", f"{fk[1] * 100:.2f}", f"{fk[2] * 100:.2f}")
print("Kelly bond fraction percent:", f"{fk[1] * 100:.2f}")
print("Kelly net exposure (sum of fractions):", f"{lev:.4f}")
print("Kelly gross exposure (sum of absolute fractions):", f"{abs(fk[0]) + abs(fk[1]) + abs(fk[2]):.4f}")
print("Kelly mix as tangency weights percent:", f"{fk[0] / lev * 100:.2f}", f"{fk[1] / lev * 100:.2f}", f"{fk[2] / lev * 100:.2f}")
print("Squared tangency Sharpe ratio:", f"{sr2:.6f}")
print("Kelly growth percent:", f"{g3(fk, m1, m2, m3) * 100:.4f}")
print("Kelly log-wealth volatility percent:", f"{sqrt(sr2) * 100:.2f}")
half = [0.5 * fk[0], 0.5 * fk[1], 0.5 * fk[2]]
print("Half-Kelly growth percent:", f"{g3(half, m1, m2, m3) * 100:.4f}")

# Step 4: every mean overestimated by 2 points (for example, a riskless rate 2 points too low).
fe = mul(inv, m1 + 0.02 - r, m2 + 0.02 - r, m3 + 0.02 - r)
print("Kelly net exposure on inflated means:", f"{fe[0] + fe[1] + fe[2]:.4f}")
print("True growth, full Kelly on inflated means:", f"{g3(fe, m1, m2, m3) * 100:.4f}")
hfe = [0.5 * fe[0], 0.5 * fe[1], 0.5 * fe[2]]
print("True growth, half Kelly on inflated means:", f"{g3(hfe, m1, m2, m3) * 100:.4f}")
ones = mul(inv, 1.0, 1.0, 1.0)
C = ones[0] + ones[1] + ones[2]
print("Loss formula 0.5 e' Sigma^-1 e, points:", f"{0.5 * 0.02 * 0.02 * C * 100:.4f}")

# When the model fails: the bond sleeve's true volatility is vb, not 7%; means and correlations unchanged.
def gtrue(f, vb):
    a = f[0] * v1
    b = f[1] * vb
    c = f[2] * v3
    q = a * a + b * b + c * c + 2 * (0.1 * a * b + 0.2 * a * c + 0.3 * b * c)
    return r + f[0] * (m1 - r) + f[1] * (m2 - r) + f[2] * (m3 - r) - 0.5 * q

print("Bond vol 10.5%, true growth of full Kelly percent:", f"{gtrue(fk, 0.105) * 100:.4f}")
print("Bond vol 10.5%, true growth of half Kelly percent:", f"{gtrue(half, 0.105) * 100:.4f}")
tinv = inv3(s11, 0.1 * v1 * 0.105, s13, 0.105 * 0.105, 0.3 * 0.105 * v3, s33)
ft = mul(tinv, m1 - r, m2 - r, m3 - r)
print("Bond vol 10.5%, true Kelly fractions percent:", f"{ft[0] * 100:.2f}", f"{ft[1] * 100:.2f}", f"{ft[2] * 100:.2f}")
print("Bond vol 10.5%, true Kelly bond fraction percent:", f"{ft[1] * 100:.2f}")
print("Bond vol 10.5%, true optimal growth percent:", f"{gtrue(ft, 0.105) * 100:.4f}")
lo = 0.07
hi = 0.2
for it in range(40):
    mid = (lo + hi) / 2
    if gtrue(fk, mid) > r:
        lo = mid
    else:
        hi = mid
print("Bond volatility at which full Kelly grows at the riskless rate percent:", f"{(lo + hi) / 2 * 100:.2f}")""",
        "expected": None,
        "task": "Repeat the analysis for a fictional sleeve with expected return 10%, volatility 25% and a riskless rate of 4%. Compute the Kelly fraction and the growth rate at half, full and double Kelly, and the probability of trailing cash after ten years at half and full Kelly. Then suppose the true mean is 8%: compute the true growth of full and half Kelly sized on 10%, the true optimum and the loss formula. Finally, recompute the three-asset Cedar Kelly vector with a riskless rate of 4% (means 9%, 6%, 4%; Lesson 31.1 covariance), its net and gross exposure and its growth rate. Explain why gold's Kelly fraction is negative and why the exposures fell when the riskless rate rose.",
        "solution": "Single asset: f* = 0.06/0.0625 = 0.96 and the Sharpe ratio is 0.24. Growth is 4% + 0.48 × 6% − ½(0.48²)(0.0625) = 6.16% at half Kelly, 4% + 0.96 × 6% − ½(0.9216)(0.0625) = 6.88% at full Kelly and 4.00% at double Kelly. The probability of trailing cash after ten years is Φ(−0.75 × 0.24 × √10) = Φ(−0.569) = 0.2846 at half Kelly and Φ(−0.5 × 0.24 × √10) = Φ(−0.379) = 0.3522 at full Kelly. With a true mean of 8%, full Kelly sized on 10% earns 4% + 0.96 × 4% − 2.88% = 4.96%, and half Kelly earns 4% + 0.48 × 4% − 0.72% = 5.20%. The true optimum f = 0.04/0.0625 = 0.64 earns 5.28%, and the loss formula ½(0.02²)/0.0625 = 0.32 points matches the full-Kelly shortfall. Three assets at r = 4%: f* = Σ⁻¹μ − 0.04Σ⁻¹1 = (123.89%, 432.97%, −93.65%), a net exposure of 4.6321 and a gross exposure of 6.5052. θ² = B − 2Ar + Cr² = 0.148541, so g = 4% + ½ × 0.148541 = 11.43%. Gold's fraction is negative because its 4% mean is now no excess return at all, while it is positively correlated with both other sleeves: shorting it hedges them at no cost in expected return. The exposures fell because every excess return fell by one point, and the Kelly vector moves by −0.01 × Σ⁻¹1, which removes the most from the low-variance bond.",
        "questions": [
            ('A lognormal asset has expected return 8%, volatility 30%, and the riskless rate is 2%. What fraction of wealth does continuous-time Kelly put in it?', '66.7%', '20.0%', '88.9%', 'f* = (μ − r)/σ² = 0.06/0.09 = 0.667, so 66.7% of wealth. The figure 20.0% is the Sharpe ratio (μ − r)/σ = 0.06/0.30, which divides by the volatility only once. The figure 88.9% is μ/σ² = 0.08/0.09, which forgets to subtract the riskless rate.'),
            ('In the lognormal model, what share of the full-Kelly excess growth rate does a one-third Kelly position keep?', '55.6%', '33.3%', '11.1%', 'With f = c f*, the excess growth is (c − c²/2)θ², and full Kelly gives θ²/2, so the share kept is 2c − c² = 2/3 − 1/9 = 5/9 = 55.6%. The answer 33.3% assumes growth is linear in the bet size. The answer 11.1% is c², which is the share of the variance, not of the growth.'),
            ("An asset's true expected return is 7%, its volatility 20% and the riskless rate 3%. A desk believes the mean is 10% and holds the full Kelly fraction for that belief. How far below the true optimum is its growth rate?", '1.13 points', '2.25 points', '0.56 points', 'The desk holds 0.07/0.04 = 1.75, which grows at 3% + 1.75 × 4% − ½(1.75²)(0.04) = 3.875% under the true mean. The true optimum is f = 1, which grows at 5%, so the shortfall is 1.125 points, the same as ½e²/σ² = ½(0.03²)/0.04. The figure 2.25 omits the one half. The figure 0.56 halves the loss a second time.'),
            ('A lognormal asset has expected return 11%, volatility 20%, and the riskless rate is 3%. What is the expected log growth rate at twice the Kelly fraction?', '3.0%', '11.0%', '35.0%', 'f* = 0.08/0.04 = 2, so twice Kelly is f = 4, and g = 3% + 4 × 8% − ½(16)(0.04) = 3% + 32% − 32% = 3.0%, exactly the riskless rate. In general, g(2f*) = r + 2θ² − 2θ² = r. The figure 11.0% is the full-Kelly growth, 3% + 16% − 8%. The figure 35.0% is 3% + 32%, which ignores the variance drag ½f²σ².'),
        ],
        "references": [
            ('Kelly 1956 · A New Interpretation of Information Rate', 'https://doi.org/10.1002/j.1538-7305.1956.tb03809.x'),
            ('MacLean, Thorp & Ziemba 2011 · Good and Bad Properties of the Kelly Criterion', 'https://doi.org/10.1142/9789814293501_0039'),
        ],
        "terms": [
            ('Growth-optimal (Kelly) portfolio', 'The portfolio that maximizes the expected logarithm of wealth, and therefore the long-run growth rate. For lognormal assets it is Σ⁻¹(μ − r1), the tangency portfolio at a particular leverage.'),
            ('Fractional Kelly', 'Holding a fraction c of the Kelly portfolio and the rest in cash. It keeps a share 2c − c² of the excess growth with c times the volatility.'),
            ('Expected log growth rate', 'The drift of the logarithm of wealth, g = r + fᵀ(μ − r1) − ½fᵀΣf. The median of wealth grows at this rate, while the mean grows faster.'),
        ],
    },
    {
        "id": '31.6',
        "part": 2,
        "title": 'Transaction costs: no-trade regions and trading partially toward an aim',
        "objective": 'Add linear and quadratic trading costs to a mean–variance problem, derive the no-trade band and the Gârleanu–Pedersen partial-adjustment rate, compare dynamic, myopic and immediate rebalancing, and write a cost-aware rebalance as a convex program.',
        "principle": r"""Lessons 31.1 to 31.5 chose a target portfolio as if moving to it were free. It is not. Every rebalance pays commissions, half the bid–ask spread and, for larger orders, market impact, and an optimizer that ignores these costs churns: each re-estimate of $\mu$ and $\Sigma$ produces a new target and a new round of trades. This lesson adds costs to the objective and shows that two shapes of cost lead to two different rules: a band you do not trade inside, and a fixed fraction of the gap that you close each period.

**The cost-aware problem.** With current weights $w_0$ and new weights $w$, a one-period version is
$$\max_w\;\mu^\top w-\frac{\gamma}{2}w^\top\Sigma w-\kappa^\top|w-w_0|-\frac12(w-w_0)^\top\Lambda(w-w_0).$$
The linear term $\kappa_i|w_i-w_{0,i}|$ models proportional costs such as fees and half-spreads. The quadratic term models price impact that grows with trade size. Both terms are convex, so the problem stays a convex program, and constraints such as long-only, position caps or a turnover limit $\|w-w_0\|_1\le\tau$ keep it convex.

**Linear costs create a no-trade region.** For one asset with expected excess return $\mu$, variance $\sigma^2$ and proportional cost $\kappa$, the objective has a kink at $w_0$. Moving up pays a marginal $\kappa$, so it is worthwhile only while $\mu-\gamma\sigma^2w>\kappa$; moving down earns $\kappa$ less, so it is worthwhile only while $\gamma\sigma^2w-\mu>\kappa$. The optimum is
$$w^\star=\min\Big(\max\big(w_0,\;\underline w\big),\;\overline w\Big),\qquad \underline w=\frac{\mu-\kappa}{\gamma\sigma^2},\quad \overline w=\frac{\mu+\kappa}{\gamma\sigma^2}.$$
Inside the band $[\underline w,\overline w]$ you do nothing; outside it you trade to the nearest edge, not to the frictionless target $\mu/(\gamma\sigma^2)$. The band's half-width is $\kappa/(\gamma\sigma^2)$, so it widens with the cost and narrows with risk aversion and variance. With several assets and cash as the residual, the first-order conditions give a region of the same kind: the current portfolio is left untouched exactly when $|\mu_i-\gamma(\Sigma w_0)_i|\le\kappa_i$ for every asset, and each asset that is traded stops where its inequality binds. The band in this one-period problem charges the whole cost against one period of benefit; in a multi-period problem its width also depends on how long the position will be held.

**Quadratic costs create partial adjustment.** With only the quadratic term and $\Lambda=\lambda\Sigma$, the one-period optimum is $w=w_0+\frac{\gamma}{\gamma+\lambda}(m-w_0)$, where $m=(\gamma\Sigma)^{-1}\mu$ is the Markowitz portfolio. You close the fraction $\gamma/(\gamma+\lambda)$ of the gap and leave the rest for later. Small trades are cheap under a quadratic cost, so there is no band: you always trade, but never all the way.

**Gârleanu and Pedersen.** Gârleanu and Pedersen (2013) solve the infinite-horizon version in closed form. Returns are predictable by signals that decay at different speeds, trading costs are quadratic, and the investor maximizes the discounted sum of mean minus risk penalty, discounting at rate $\rho$, net of costs. Their solution has two parts. The investor trades partially toward an aim portfolio, and the aim portfolio is a weighted average of the current Markowitz portfolio and the Markowitz portfolios expected in the future. Persistent signals receive more weight in the aim than fast-decaying ones, because a position built on them keeps paying for longer. With $\Lambda=\lambda\Sigma$ the rule is
$$x_t=x_{t-1}+\frac{a}{\lambda}\big(\text{aim}_t-x_{t-1}\big),\qquad a=\frac{-\big(\gamma(1-\rho)+\lambda\rho\big)+\sqrt{\big(\gamma(1-\rho)+\lambda\rho\big)^2+4\gamma\lambda(1-\rho)^2}}{2(1-\rho)} .$$
When expected returns are constant, the aim is simply $m$. The trade rate $a/\lambda$ rises with risk aversion and falls with the cost. When the discount rate is small, as it is for monthly rebalancing, it is also higher than the one-period rate $\gamma/(\gamma+\lambda)$. A trade's benefit lasts for many periods, while its cost is paid once, and the myopic rule weighs that cost against a single period of benefit. The formula can be checked by value iteration: with a quadratic value function $V(y)=-\tfrac A2y^2+By$, the Bellman recursion converges to a trade rate equal to $A/(\lambda\sigma^2)$, which matches $a/\lambda$.

**Convex formulations and their limits.** Lobo, Fazel and Boyd (2007) show that linear transaction costs, together with bounds on variance and on shortfall probabilities, can be handled by convex optimization, so the globally optimal portfolio is computed quickly. A fixed fee per traded asset, or discount breakpoints, makes the problem non-convex. For that case they give a convex relaxation that bounds the optimum from above and a heuristic that solves a small number of convex problems, and they report that the gap between the two was small in their numerical experiments. In the self-financing form, costs come out of the budget: $\mathbf 1^\top w+\kappa^\top|w-w_0|\le1$, a convex constraint because $\kappa\ge0$.

**Turnover limits versus cost penalties.** A turnover cap is a blunt instrument: it limits how much you trade, not what you pay. A cost penalty prices each trade, so cheap, liquid assets move more than expensive ones. Many mandates use both: the penalty for day-to-day decisions and the cap as a hard backstop.

**Evidence.** Theoretical model: the no-trade band, partial adjustment and the Gârleanu–Pedersen rate evaluated at fictional inputs, including the decaying signal in the workflow. The small gap between the bound and the heuristic is what Lobo, Fazel and Boyd report from their numerical experiments, which this lesson does not reproduce.""",
        "case": r"""Cedar's IDX equity sleeve has an expected excess return of 6% a year and volatility of 20%. With risk aversion $\gamma=4$, its Markowitz weight is 0.06/(4 × 0.04) = 0.375. After a rally the sleeve sits at 60% of the fund. Work monthly: an excess return of 0.5% and a variance of 0.04/12 per month, a quadratic cost with $\lambda=10$ (so a trade of $\Delta x$ costs $\tfrac{\lambda}{2}\sigma^2\Delta x^2$), and a monthly discount rate of $\rho=0.25\%$.

**Step 1: the two adjustment rates.** The aim weight is 0.3750. The Gârleanu–Pedersen constant is $a=4.6245$, so the dynamic trade rate is $a/\lambda=0.4625$: close 46% of the gap each month, with a half-life of 1.12 months. The one-period rate $\gamma/(\gamma+\lambda)$ is only 0.2857, with a half-life of 2.06 months.

**Step 2: check the closed form.** Iterating the Bellman recursion 300 times on a quadratic value function gives a trade rate of 0.4625 and a resting weight of 0.3750. Both match the closed form and the aim.

**Step 3: what partial adjustment is worth.** Starting from 60%, compute the discounted objective of each policy (mean minus risk penalty minus cost, summed to infinity) and compare it with never trading:
- **Dynamic rate:** a gain of 1,342.72 basis points of discounted value.
- **Myopic rate:** 1,341.72 basis points.
- **Trading to 37.5% at once:** 1,338.19 basis points, a shortfall of 4.54 basis points against the dynamic rule.

Under the dynamic rule the weight is 0.4959 after one month and 0.4099 after three. The first month's trade costs 1.8044 basis points of wealth, while selling the whole 22.5 points at once costs 8.4375 basis points. Almost all of the value comes from moving at all. The exact rate matters less, because the objective is flat near its optimum, but trading everything at once is the worst of the three.

**Step 4: three assets.** Suppose the fund drifted to 60/30/10 in equities, SBN and gold, and its target is the equal-risk-contribution portfolio of Lesson 31.3 (20.17/55.28/24.55). With costs proportional to $\Sigma$, the same scalar rate applies to every asset: after one month the weights are 41.58%, 41.69% and 16.73%. They sum to 1.0000 because the step is a convex combination of two fully invested portfolios. The first month turns over 36.84% of the fund, against 79.66% for a full rebalance.

**Step 5: a proportional-cost band.** Now drop the quadratic cost and use one period of a year: expected excess return 6%, variance 0.04, $\gamma=4$, and a proportional cost of $\kappa=0.5\%$ of the amount traded. The frictionless target is 0.37500, and the band is $(0.06\mp0.005)/0.16$, which gives 0.34375 and 0.40625. A grid search over 801 weights confirms the rule. Starting from 25%, the optimum is 0.34375, the lower edge. From 38%, it is 0.38000: no trade. From 60%, it is 0.40625, the upper edge, so the sleeve is sold only down to the edge of the band.""",
        "workflow": r"""**Tools.** A cost-aware rebalance is a convex program as long as costs are linear or convex. The recipe below combines both cost types, a self-financing budget and a turnover cap; it was checked with cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp

w = cp.Variable(n)
trade = w - w0
objective = (mu @ w - gamma / 2 * cp.quad_form(w, Sigma)
             - kappa @ cp.abs(trade)                    # linear (proportional) costs
             - 0.5 * cp.quad_form(trade, Lam))          # quadratic (impact) costs
constraints = [cp.sum(w) + kappa @ cp.abs(trade) <= 1,  # costs are paid from the portfolio
               w >= 0,
               cp.norm1(trade) <= 0.20]                 # turnover limit
cp.Problem(cp.Maximize(objective), constraints).solve()
```

Any budget left after costs is held as cash at zero excess return. A fixed fee per traded asset needs a binary variable for each asset, which turns the problem into a mixed-integer program. The convex relaxation and the heuristic of Lobo, Fazel and Boyd are the alternatives when that is too slow.

**Calibration.**
- Estimate $\kappa$ from realized half-spreads and fees, by asset and by size bucket, not from a single headline commission.
- Estimate the quadratic coefficient from your own fills, comparing each order's average price with the price at decision time. A $\Lambda$ proportional to $\Sigma$ is a modeling convenience that gives a scalar trade rate; a diagonal $\Lambda$ fitted asset by asset is often closer to the data.
- Express all inputs per rebalancing period. A monthly decision that uses an annual variance with a per-trade proportional cost draws a band twelve times too narrow.

**Diagnostics.**
- Plot the realized turnover and cost against the frictionless turnover. A cost-aware rule should cut turnover sharply while giving up little of the frictionless objective.
- Check where each asset sits relative to its band: an asset that hits the same edge every month may have a biased $\mu$.
- Re-run the backtest with costs doubled and halved. Rankings that flip under that change are not robust.

**Failure modes.**
- Trading to the frictionless target and then subtracting costs in the backtest. The costs belong in the decision, not only in the accounting.
- Using one-period bands for a long-horizon investor without considering how long each position is held.
- Treating the turnover cap as a cost model. It blocks large trades but does not price small ones.
- Assuming the quoted spread is the whole cost. Orders larger than the displayed depth also pay impact.

**When the model fails.** The worked example holds expected returns constant, so the aim never moves. Suppose instead that the sleeve starts at its aim of 37.5% and a research signal adds 0.5% to this month's expected excess return, then halves every month. A rule that ignores costs in its decisions and trades to each month's Markowitz weight buys up to 75% at once and loses 18.77 basis points of discounted value against never trading. The dynamic rate of Step 1, aimed at each month's Markowitz weight as if the signal were permanent, buys to 54.84% in the first month and gains 3.32 basis points. Even the slower one-period rate does better, at 4.38. The best plan for this signal, from the Bellman recursion of Step 2 with the signal's decay included, buys only to 48.49% in the first month and gains 4.99. The dynamic rate gives up 33.4% of the attainable gain because its aim ignores how fast the signal fades, which is what Gârleanu and Pedersen's aim portfolio accounts for. The diagnostic is to compare the signal's half-life, one month here, with the trade half-life of 1.12 months. When the two are close, the position is bought and then sold back within months, paying impact both ways, and the remedy is a smaller aim, not faster trading.

**What to report.** The cost model and its calibration window, the trade rate or band per asset, the turnover and cost per rebalance, the frictionless and cost-aware objectives, and the backtest with costs at several multiples.""",
        "formula": '\\underline w=\\frac{\\mu-\\kappa}{\\gamma\\sigma^2},\\quad \\overline w=\\frac{\\mu+\\kappa}{\\gamma\\sigma^2},\\qquad x_t=x_{t-1}+\\frac a\\lambda(\\text{aim}_t-x_{t-1}),\\qquad a=\\frac{-(\\gamma(1-\\rho)+\\lambda\\rho)+\\sqrt{(\\gamma(1-\\rho)+\\lambda\\rho)^2+4\\gamma\\lambda(1-\\rho)^2}}{2(1-\\rho)}',
        "language": 'python',
        "code": r"""from math import sqrt, log

# Monthly inputs for the IDX equity sleeve, in fractions of wealth.
mu = 0.06 / 12          # expected excess return per month
s2 = 0.04 / 12          # variance per month (20% annual volatility)
gam = 4.0               # risk aversion
lam = 10.0              # quadratic cost: trading dx costs lam / 2 * s2 * dx^2
rho = 0.0025            # monthly discount rate
x0 = 0.60               # current weight after a rally

# Step 1: the aim (Markowitz) weight and the two adjustment rates.
aim = mu / (gam * s2)
q = gam * (1 - rho) + lam * rho
a = (-q + sqrt(q * q + 4 * gam * lam * (1 - rho) * (1 - rho))) / (2 * (1 - rho))
rate_gp = a / lam
rate_my = gam / (gam + lam)
print("Aim (Markowitz) weight:", f"{aim:.4f}")
print("Garleanu-Pedersen a:", f"{a:.4f}")
print("Dynamic trade rate a/lambda:", f"{rate_gp:.4f}")
print("Myopic trade rate gamma/(gamma+lambda):", f"{rate_my:.4f}")
print("Half-life in months, dynamic:", f"{log(0.5) / log(1 - rate_gp):.2f}")
print("Half-life in months, myopic:", f"{log(0.5) / log(1 - rate_my):.2f}")

# Step 2: check the closed form by value iteration on V(y) = -A/2 y^2 + B y.
G = gam * s2
L = lam * s2
A = 0.0
B = 0.0
c = 0.0
d = 0.0
for it in range(300):
    den = L + (1 - rho) * (G + A)
    c = L / den
    d = (1 - rho) * (mu + B) / den
    A = L * (1 - c)
    B = L * d
print("Value-iteration trade rate:", f"{1 - c:.4f}")
print("Value-iteration resting weight:", f"{d / (1 - c):.4f}")

# Step 3: discounted objective of four policies, relative to never trading.
def value(k):
    # 240 months of the policy, then the policy's resting weight held forever (a geometric tail).
    x = x0
    v = 0.0
    disc = 1.0
    for t in range(240):
        xn = x + k * (aim - x)
        v = v + disc * (1 - rho) * (mu * xn - G / 2 * xn * xn) - disc * L / 2 * (xn - x) * (xn - x)
        disc = disc * (1 - rho)
        x = xn
    return v + disc * (1 - rho) / rho * (mu * x - G / 2 * x * x)

v_none = value(0.0)
v_gp = value(rate_gp)
v_my = value(rate_my)
v_full = value(1.0)
print("Gain over never trading, bp, dynamic rate:", f"{(v_gp - v_none) * 10000:.2f}")
print("Gain over never trading, bp, myopic rate:", f"{(v_my - v_none) * 10000:.2f}")
print("Gain over never trading, bp, trade at once:", f"{(v_full - v_none) * 10000:.2f}")
print("Shortfall of trading at once versus dynamic, bp:", f"{(v_gp - v_full) * 10000:.2f}")
x1 = x0 + rate_gp * (aim - x0)
x3 = aim + (x0 - aim) * (1 - rate_gp) * (1 - rate_gp) * (1 - rate_gp)
print("Dynamic weight after 1 month:", f"{x1:.4f}")
print("Dynamic weight after 3 months:", f"{x3:.4f}")
print("First-month cost, bp of wealth, dynamic:", f"{L / 2 * (x1 - x0) * (x1 - x0) * 10000:.4f}")
print("Cost of trading at once, bp of wealth:", f"{L / 2 * (aim - x0) * (aim - x0) * 10000:.4f}")

# Step 4: three assets, costs proportional to Sigma, target = the ERC portfolio of Lesson 31.3.
w0 = [0.60, 0.30, 0.10]
tgt = [0.201717, 0.552773, 0.245511]
w1 = [w0[0] + rate_gp * (tgt[0] - w0[0]), w0[1] + rate_gp * (tgt[1] - w0[1]), w0[2] + rate_gp * (tgt[2] - w0[2])]
print("Three-asset weights after 1 month percent:", f"{w1[0] * 100:.2f}", f"{w1[1] * 100:.2f}", f"{w1[2] * 100:.2f}")
print("Three-asset weights sum:", f"{w1[0] + w1[1] + w1[2]:.4f}")
print("Three-asset first-month turnover percent:", f"{(abs(w1[0] - w0[0]) + abs(w1[1] - w0[1]) + abs(w1[2] - w0[2])) * 100:.2f}")
print("Three-asset full-rebalance turnover percent:", f"{(abs(tgt[0] - w0[0]) + abs(tgt[1] - w0[1]) + abs(tgt[2] - w0[2])) * 100:.2f}")

# Step 5: one-period no-trade band under a proportional cost (annual units), by grid search.
mua = 0.06
sa2 = 0.04
kap = 0.005
print("Frictionless target:", f"{mua / (gam * sa2):.5f}")
print("Band from first-order conditions:", f"{(mua - kap) / (gam * sa2):.5f}", f"{(mua + kap) / (gam * sa2):.5f}")

def best(start):
    bx = 0.0
    bv = -1.0
    for i in range(801):
        x = i * 0.00125
        v = mua * x - gam / 2 * sa2 * x * x - kap * abs(x - start)
        if v > bv:
            bv = v
            bx = x
    return bx

print("Grid optimum from 0.25:", f"{best(0.25):.5f}")
print("Grid optimum from 0.38:", f"{best(0.38):.5f}")
print("Grid optimum from 0.60:", f"{best(0.60):.5f}")

# When the model fails: expected returns are not constant. Start at the aim, 0.375, and let a
# signal add 0.5% to this month's expected excess return, halving every month.
# Optimal rule for this signal, from the Bellman recursion of Step 2 (A, B, c are its stationary values):
# x_t = c x_{t-1} + (1 - rho)(mu_t + B + beta s_{t+1}) / den, with B_t = B + beta s_t.
den = L + (1 - rho) * (G + A)
beta = L * (1 - rho) / (den - L * (1 - rho) * 0.5)

def signal_gain(k, plan):
    # Discounted objective over 240 months relative to holding 0.375 throughout.
    # plan 0: trade at rate k toward this month's Markowitz weight; plan 1: the optimal rule.
    x = aim
    v = 0.0
    disc = 1.0
    s = 0.005
    first = 0.0
    for t in range(240):
        mt = mu + s
        xn = x + k * (mt / G - x)
        if plan == 1:
            xn = c * x + (1 - rho) * (mt + B + beta * s * 0.5) / den
        if t == 0:
            first = xn
        v = v + disc * (1 - rho) * (mt * xn - G / 2 * xn * xn) - disc * L / 2 * (xn - x) * (xn - x)
        v = v - disc * (1 - rho) * (mt * aim - G / 2 * aim * aim)
        disc = disc * (1 - rho)
        x = xn
        s = s * 0.5
    return [v, first]

sg_chase = signal_gain(1.0, 0)
sg_dyn = signal_gain(rate_gp, 0)
sg_my = signal_gain(rate_my, 0)
sg_opt = signal_gain(0.0, 1)
print("Signal case, gain bp, trading to each month's Markowitz weight:", f"{sg_chase[0] * 10000:.2f}")
print("Signal case, gain bp, dynamic rate toward each month's Markowitz weight:", f"{sg_dyn[0] * 10000:.2f}")
print("Signal case, gain bp, one-period rate toward each month's Markowitz weight:", f"{sg_my[0] * 10000:.2f}")
print("Signal case, gain bp, optimal rule for the decaying signal:", f"{sg_opt[0] * 10000:.2f}")
print("Signal case, first-month weight, Markowitz:", f"{sg_chase[1]:.4f}")
print("Signal case, first-month weight, dynamic rate:", f"{sg_dyn[1]:.4f}")
print("Signal case, first-month weight, optimal rule:", f"{sg_opt[1]:.4f}")
print("Signal case, share of the attainable gain lost by the dynamic rate percent:", f"{(1 - sg_dyn[0] / sg_opt[0]) * 100:.1f}")""",
        "expected": None,
        "task": "Cedar's trading desk doubles its impact estimate to λ = 20, keeping γ = 4, ρ = 0.25% a month and the IDX sleeve's monthly inputs (excess return 0.5%, variance 0.04/12). Compute the Gârleanu–Pedersen constant a, the dynamic and one-period trade rates, the dynamic half-life and the weight after one month starting from 60%. Then apply the dynamic rate to a fund at 50/40/10 whose target is the ERC portfolio 20.17/55.28/24.55, and report the weights, the first-month turnover and the full-rebalance turnover. Finally, for a sleeve with expected excess return 5%, volatility 25%, γ = 3 and a proportional cost of 1%, compute the frictionless target and the no-trade band, and state what to do from 20%, 30% and 40%.",
        "solution": 'With λ = 20, γ(1−ρ) + λρ = 3.99 + 0.05 = 4.04, and a = (−4.04 + √(4.04² + 4 × 4 × 20 × 0.9975²))/(2 × 0.9975) = 7.1456. The dynamic trade rate is a/λ = 0.3573, against a one-period rate of 4/24 = 0.1667, and the half-life is ln 0.5/ln(1 − 0.3573) = 1.57 months. From 60%, the weight after one month is 0.60 + 0.3573 × (0.375 − 0.60) = 0.5196. Doubling the impact cost cut the rate from 0.4625 to 0.3573, by about a quarter rather than by half, because the dynamic investor still values the persistent benefit of each trade. Three assets: w₁ = w₀ + 0.3573 × (target − w₀) = 39.34%, 45.46% and 15.20%. The first-month turnover is 21.31% against 59.66% for a full rebalance. Band: the target is 0.05/(3 × 0.0625) = 0.2667, and the band is (0.05 ∓ 0.01)/0.1875 = [0.2133, 0.3200]. From 20%, buy up to 21.33%, the lower edge. From 30%, do nothing. From 40%, sell down to 32.00%, the upper edge, not to the 26.67% target.',
        "questions": [
            ('A sleeve has expected excess return 8%, volatility 25% and risk aversion γ = 2, and each unit traded costs 0.25%. It currently holds 70%. What does the one-period cost-aware rule do?', 'Sell to 66%', 'Sell to 64%', 'Hold at 70%', "The frictionless target is 0.08/(2 × 0.0625) = 64%, and the band's half-width is 0.0025/0.125 = 2 points, so the band is [62%, 66%]. The sleeve is above the band, so it sells to the nearest edge, 66%, not to the 64% target. Holding at 70% would be right only if 70% were inside the band."),
            ('With quadratic costs proportional to Σ and a small discount rate, why does the Gârleanu–Pedersen investor trade faster than the one-period rate γ/(γ + λ)?', "A trade's benefit lasts many periods, but its cost is paid once", 'It expects the aim to move away later, so it must hurry to catch up', 'Quadratic costs fall over time as the position gets smaller', 'The one-period rule weighs the cost of a trade against a single period of better risk and return. The dynamic investor knows the improved position keeps paying in later periods, so the same cost buys more benefit and the optimal rate is higher: 0.4625 against 0.2857 in the worked example. With constant expected returns the aim does not move, so anticipation cannot explain the faster rate, and the cost parameter λ does not change over time.'),
            ('A fund holds 70/20/10 and its target is 40/40/20. Costs are proportional to Σ, so one trade rate applies to all assets, and that rate is 0.4 per month. What is the equity weight after the first month?', '58%', '40%', '52%', 'Each weight moves the same fraction of its gap: 70% + 0.4 × (40% − 70%) = 58%. The other weights become 28% and 14%, and the total stays 100% because the step is a convex combination of two fully invested portfolios. The figure 40% is a full rebalance. The figure 52% applies the rate to the remaining gap instead, 70% − 0.6 × 30%.'),
            ('Which of these cost models makes a rebalancing problem non-convex, so that it can no longer be solved to global optimality by a standard convex solver?', 'A fixed fee charged whenever an asset is traded at all', 'A proportional fee on the absolute amount traded in each asset', 'A quadratic impact cost proportional to the covariance matrix', 'A fixed fee is zero for no trade and jumps to a constant for any trade, so the cost function is discontinuous and not convex. Lobo, Fazel and Boyd handle it with a convex relaxation that gives an upper bound and a heuristic that solves a few convex problems. A proportional fee is the convex function κ|Δw|, and a quadratic cost with a positive semidefinite matrix is convex too.'),
        ],
        "references": [
            ('Gârleanu & Pedersen 2013 · Dynamic Trading with Predictable Returns and Transaction Costs', 'https://doi.org/10.1111/jofi.12080'),
            ('Lobo, Fazel & Boyd 2007 · Portfolio optimization with linear and fixed transaction costs', 'https://doi.org/10.1007/s10479-006-0145-1'),
        ],
        "terms": [
            ('No-trade region', 'The set of current portfolios for which the cost-aware optimum is not to trade. With proportional costs it surrounds the frictionless target, and a portfolio outside it trades only to its edge.'),
            ('Aim portfolio', "In Gârleanu and Pedersen's model, the portfolio the investor trades toward: a weighted average of the current Markowitz portfolio and those expected in the future, with more weight on persistent signals."),
            ('Partial adjustment', 'Closing a fixed fraction of the gap between current and target weights each period. It is optimal under quadratic trading costs because the cost of a trade grows with the square of its size.'),
        ],
    },
    {
        "id": '31.7',
        "part": 2,
        "title": 'Robust portfolio optimization: uncertainty sets for expected returns',
        "objective": 'Build box and ellipsoidal uncertainty sets for expected returns, derive their robust counterparts, show when robust optimization is mean–variance with a higher risk aversion, calibrate the set from sampling error, and recognize when it becomes over-conservative.',
        "principle": r"""Lesson 31.1 showed that mean–variance optimization amplifies errors in expected returns: it overweights the assets whose means happen to be overestimated, the error maximization that Michaud (1989) described. Lessons 31.2 and 31.4 responded by changing the inputs (Black–Litterman) or dropping them (minimum variance). Robust optimization keeps the estimates but changes the question. Instead of optimizing for the point estimate $\hat\mu$, it asks which portfolio does best when the true $\mu$ is the worst one in a set of plausible values.

**Uncertainty sets.** Two shapes are common. A box set bounds each mean separately:
$$\mathcal U_{\text{box}}=\{\mu:\ |\mu_i-\hat\mu_i|\le\delta_i\ \text{for all } i\}.$$
An ellipsoidal set bounds them jointly, using the covariance $\Sigma_\mu$ of the estimation error:
$$\mathcal U_{\text{ell}}=\{\mu:\ (\mu-\hat\mu)^\top\Sigma_\mu^{-1}(\mu-\hat\mu)\le\kappa^2\}.$$
Throughout this lesson, $\Sigma$ is the annual covariance and $T$ is the length of the sample in years. For i.i.d. returns, the annualized sample mean then has error covariance $\Sigma_\mu=\Sigma/T$, whatever the observation frequency. With 60 monthly observations, $T=5$, so $\Sigma_\mu=\Sigma/5$ and an annual mean has standard error $\sigma/\sqrt5$. Choosing $\kappa$ is then standard statistics: for a normal estimate of $n$ means, the ellipsoid with $\kappa^2$ equal to the $\chi^2_n$ quantile at level $(1-\alpha)$ is a joint confidence region. With two assets the quantile has the closed form $-2\ln\alpha$.

**Robust counterparts.** For a fixed $w$, the worst case is a small optimization over $\mu$. Over the box, each mean moves against its position, so the worst-case mean is $\hat\mu^\top w-\delta^\top|w|$. Over the ellipsoid, the Cauchy–Schwarz inequality gives
$$\min_{\mu\in\mathcal U_{\text{ell}}}\mu^\top w=\hat\mu^\top w-\kappa\sqrt{w^\top\Sigma_\mu w},\qquad \mu_{\text{worst}}=\hat\mu-\kappa\frac{\Sigma_\mu w}{\sqrt{w^\top\Sigma_\mu w}} .$$
The robust mean–variance problem
$$\max_w\ \hat\mu^\top w-\kappa\big\|\Sigma_\mu^{1/2}w\big\|_2-\frac{\gamma}{2}w^\top\Sigma w$$
is a second-order cone program. Goldfarb and Iyengar (2003) work with their own uncertainty structures for the parameters of a factor model, including the mean returns and the factor loadings. They show that these structures correspond to confidence regions of the procedures used to estimate the parameters, and that the robust problems can be reformulated as second-order cone programs, which take about as much computation as convex quadratic programs. Ceria and Stubbs (2006) apply robust optimization to expected-return estimates to counter the effect of estimation error on mean–variance portfolios. Their main proposal is a less conservative uncertainty region, which assumes the estimates contain as many positive as negative errors, so that not every mean can be at its worst at once.

**When robust is just more risk-averse.** Suppose $\Sigma_\mu=\Sigma/T$. The penalty is then $(\kappa/\sqrt T)\,\sigma_p$, a multiple of the portfolio's own volatility. The first-order condition is $\hat\mu-\big(\gamma+\kappa/(\sqrt T\sigma_p)\big)\Sigma w=0$, the mean–variance condition with risk aversion
$$\gamma_{\text{eff}}=\gamma+\frac{\kappa}{\sqrt T\,\sigma_p}.$$
The robust portfolio therefore lies on the ordinary efficient frontier, further toward the minimum-variance end. The extra risk aversion is largest for low-volatility portfolios, so investors who differ in $\gamma$ end up much closer together than they did before. This is the link to shrinkage: like the Bayesian blending of Lesson 31.2, the robust penalty pulls weights away from what the point estimates favor, toward a portfolio that does not depend on them.

**When it is not.** Other sets change the shape of the answer, not just the point on the frontier. A diagonal $\Sigma_\mu$ penalizes positions in assets whose means are uncertain, whatever their correlations. A box set gives an $L_1$ penalty $\delta^\top|w|$, the same shape as the proportional cost of Lesson 31.6. As there, it creates a region around zero: with shorting allowed and no budget constraint, asset $i$ is held at exactly zero when $|\hat\mu_i-\gamma(\Sigma w)_i|\le\delta_i$ at the optimum. The box treats every mean as simultaneously at its worst. The box with half-widths $\kappa\sqrt{(\Sigma_\mu)_{ii}}$ is the smallest box that contains the ellipsoid, so its worst case is always at least as bad.

**Over-conservatism.** The worst case is taken over the whole set, so its size matters. A 95% interval for one mean is $\pm1.96$ standard errors, but a 95% joint ellipsoid for $n$ means has radius $\sqrt{\chi^2_n(0.95)}$: 2.45 for two assets and 5.60 for twenty. When $\Sigma_\mu$ is proportional to $\Sigma$, a growing radius raises $\gamma_{\text{eff}}$ and every robust portfolio converges to the fully invested minimum-variance portfolio, which ignores $\hat\mu$ entirely. Without a budget constraint the limit is all cash instead. Robust optimization of $\mu$ alone also takes $\Sigma$ as exact, so it does nothing about the errors in $\Sigma$ that Lesson 31.1 addressed with shrinkage. Choose $\kappa$ from an out-of-sample test, not only from a confidence level.

**Resampling, an alternative.** Another heuristic re-estimates the inputs on many samples simulated from $(\hat\mu,\hat\Sigma)$, optimizes each sample and averages the weights. The averaged weights are smoother than a single optimization, and averaging preserves convex constraints such as a budget or long-only limits. But the average is not the solution of any stated optimization problem, so there is no objective it is known to optimize. The robust counterpart, by contrast, is the exact solution of a stated worst-case problem.

**Evidence.** Theoretical model: the robust counterparts and the effective risk aversion evaluated at fictional inputs, including the failure case in the workflow. The sampling figures in the workflow come from a synthetic experiment, a Monte Carlo simulation of 4,000 samples with a stated seed.""",
        "case": r"""Cedar's investment committee chooses a fully invested split between IDX equities and SBN bonds from 60 months of data: estimated annual means 9% and 6%, volatilities 20% and 7%, correlation 0.1, and risk aversion $\gamma=4$. The covariance is treated as known, and the mean's error covariance is $\Sigma_\mu=\Sigma/5$.

**Step 1: how uncertain are the means?** The standard error of the equity mean is $\sigma_e/\sqrt5=8.94\%$, and that of the bond mean is 3.13%. Five years of data cannot distinguish a 9% equity mean from zero at conventional confidence. For reference, the minimum-variance portfolio holds 8.31% in equities.

**Step 2: nominal versus robust, $\kappa=1$.** A two-stage grid search over the equity weight gives a nominal optimum of 26.13%, and the closed form $((\hat\mu_e-\hat\mu_b)/\gamma+\sigma_b^2-\sigma_{eb})/(\sigma_e^2+\sigma_b^2-2\sigma_{eb})$ also gives 26.13%. The robust optimum is 15.13%, with volatility 6.9316%. The effective risk aversion is $\gamma_{\text{eff}}=4+1/(\sqrt5\times0.069316)=10.4518$. The nominal formula at that risk aversion gives 15.13% again, so the robust portfolio is a frontier portfolio. At the robust weights, the worst-case means are 4.33% for equities and 3.18% for bonds, and the worst-case portfolio mean is 3.35%. The objective values, in percent, are:
- **Nominal weights, nominal objective:** 5.5948, the value the committee would believe it is getting.
- **Robust weights, worst-case objective:** 2.3931.
- **Nominal weights, worst-case objective:** 2.1466. The nominal portfolio is worse in the worst case, as it must be.

**Step 3: other risk aversions.** At $\gamma=2$ the nominal equity weight is 43.94% and the robust one 16.82%. At $\gamma=8$ they are 17.22% and 13.22%. The nominal weights span 26.72 points across the two investors and the robust weights only 3.60. The penalty adds about the same amount to every investor's risk aversion, which is a large change for the least risk-averse investor and a small one for the most risk-averse.

**Step 4: a 95% joint ellipsoid.** With two means, $\kappa=\sqrt{-2\ln0.05}=2.4477$. The robust equity weight falls to 11.87%, close to the minimum-variance 8.31%.

**Step 5: other shapes.** With a diagonal $\Sigma_\mu$, which ignores the correlation between the two estimation errors, the robust weight is 16.39%. With a box of one standard error per asset, equity's worst-case mean is 9% − 8.94% = 0.06% and the bond's is 6% − 3.13% = 2.87%. The robust equity weight is 0.00%. The box drives equities out of the portfolio entirely, while the ellipsoid with $\kappa=1$ kept 15.13%.""",
        "workflow": r"""**Tools.** The ellipsoidal robust counterpart is one second-order cone constraint in cvxpy. The block below solves it and runs a sampling experiment on the Cedar pair. It was checked with cvxpy 1.9 and numpy 2.5:

```python
import numpy as np
import cvxpy as cp

def solve(mu_hat, kappa):
    L = np.linalg.cholesky(Sigma / T_years)               # Sigma_mu = L L'
    w = cp.Variable(n)
    worst_mean = mu_hat @ w - kappa * cp.norm(L.T @ w, 2)
    cp.Problem(cp.Maximize(worst_mean - gamma / 2 * cp.quad_form(w, Sigma)),
               [cp.sum(w) == 1]).solve()
    return w.value

def score(w):                                             # objective under the true means
    return mu_true @ w - gamma / 2 * w @ Sigma @ w

rng = np.random.default_rng(1)
C = np.linalg.cholesky(Sigma / 12)
nom, rob = [], []
for trial in range(4000):
    X = rng.standard_normal((60, n)) @ C.T + mu_true / 12      # 60 months of returns
    mu_hat = 12 * X.mean(axis=0)
    nom.append(solve(mu_hat, 0.0))
    rob.append(solve(mu_hat, kappa))
```

With the Cedar pair as the true model ($\gamma=4$, $\kappa=1$, five years), the nominal equity weight averaged 25.7% across the 4,000 samples, with a standard deviation of 55.1 points. The robust weight averaged 17.2%, with a standard deviation of 28.9 points. Scored under the true means, the nominal portfolios earned an average objective of 3.04% and the robust ones 4.82%, against 5.59% for the true optimum. This is one simulation under one true model, and it shows the mechanism rather than proving a general result.

**Calibration.**
- Build $\Sigma_\mu$ from the estimator you actually use. For a sample mean it is $\Sigma/T$; for a model forecast, use the standard error of the forecast mean, not the width of the prediction interval, which also contains next period's return noise.
- Set $\kappa$ by walk-forward testing over a grid, and report the chi-square confidence level that each $\kappa$ implies.
- If the means come from Black–Litterman, the posterior covariance of the mean ($M^{-1}$, the term some implementations add to $\Sigma$; Lesson 2.39 mentions it) is a natural $\Sigma_\mu$.

**Diagnostics.**
- Report $\gamma_{\text{eff}}$. If the set is proportional to $\Sigma$ and $\gamma_{\text{eff}}$ is several times $\gamma$, the robust problem is mostly a statement that the means carry little information.
- Compare the robust portfolio with the minimum-variance portfolio. If they are nearly equal, the set is so large that $\hat\mu$ no longer matters.
- Check the worst-case means for plausibility; a worst case in which every risky asset earns less than cash may be too pessimistic.

**Failure modes.**
- Using a box with wide per-asset bounds, which assumes every mean is simultaneously at its worst.
- Ignoring the uncertainty in $\Sigma$ while guarding heavily against errors in $\mu$.
- Calling a portfolio robust because it survived one uncertainty set. A different set, or a model error outside it, can still break it.

**When the model fails.** The worst case is taken over the set, not over the world. With two means, the ellipsoid with $\kappa=1$ is only a 39.35% joint confidence region, so the true means lie outside it with probability 0.6065. For a portfolio fixed in advance, the true mean falls below the worst-case mean with probability 0.1587, the chance that a standard normal variable exceeds one. Suppose the bond mean, not the equity mean, is the one that is wrong: its true value is two standard errors below the estimate, at −0.26%, a miss at a Mahalanobis distance of 2.0101, outside the set. The robust portfolio moved toward bonds, so it now earns a true mean of 1.14%, far below its worst-case mean of 3.35%, and an objective of 0.18%. The nominal portfolio earns 2.16% and 0.97%. Guarding against one set has added exposure to an error the set treated as implausible. The calibration list above names the first diagnostic: report the confidence level that each $\kappa$ implies. The second is a stress test: evaluate the chosen portfolio at means outside the set, one asset at a time, before relying on its worst case.

**What to report.** The uncertainty set and how it was calibrated, $\kappa$ with its implied confidence level, the nominal and robust weights, $\gamma_{\text{eff}}$ where it applies, the worst-case means and the out-of-sample comparison with nominal, minimum-variance and 1/N portfolios.""",
        "formula": '\\min_{\\mu\\in\\mathcal U_{\\text{ell}}}\\mu^\\top w=\\hat\\mu^\\top w-\\kappa\\sqrt{w^\\top\\Sigma_\\mu w},\\qquad \\min_{\\mu\\in\\mathcal U_{\\text{box}}}\\mu^\\top w=\\hat\\mu^\\top w-\\delta^\\top|w|,\\qquad \\gamma_{\\text{eff}}=\\gamma+\\frac{\\kappa}{\\sqrt T\\,\\sigma_p}\\ \\text{ when }\\Sigma_\\mu=\\Sigma/T',
        "language": 'python',
        "code": r"""from math import sqrt, log

# Cedar equity/bond pair, fully invested: weight we in IDX equities, 1 - we in SBN bonds.
m_e = 0.09
m_b = 0.06
v_e = 0.20
v_b = 0.07
s_ee = v_e * v_e
s_bb = v_b * v_b
s_eb = 0.1 * v_e * v_b
years = 5.0             # 60 monthly observations; Sigma is annual, so Sigma_mu = Sigma / 5

def obj(we, g, k, mode):
    # Worst-case mean minus risk penalty. mode 0: Sigma_mu = Sigma/5; 1: diagonal Sigma_mu; 2: box.
    wb = 1 - we
    var = we * we * s_ee + wb * wb * s_bb + 2 * we * wb * s_eb
    mean = we * m_e + wb * m_b
    pen = 0.0
    if mode == 0:
        pen = k * sqrt(var / years)
    if mode == 1:
        pen = k * sqrt((we * we * s_ee + wb * wb * s_bb) / years)
    if mode == 2:
        pen = k * (abs(we) * v_e + abs(wb) * v_b) / sqrt(years)
    return mean - pen - g / 2 * var

def search(g, k, mode):
    # Two-stage grid search over we in [-0.2, 0.6]: 301 coarse points, then 401 fine points.
    lo = -0.2
    hi = 0.6
    step = (hi - lo) / 300
    best = lo
    bv = obj(lo, g, k, mode)
    for i in range(301):
        x = lo + step * i
        v = obj(x, g, k, mode)
        if v > bv:
            bv = v
            best = x
    c = best
    for i in range(401):
        x = c - step + 2 * step * i / 400
        v = obj(x, g, k, mode)
        if v > bv:
            bv = v
            best = x
    return best

def vol(we):
    wb = 1 - we
    return sqrt(we * we * s_ee + wb * wb * s_bb + 2 * we * wb * s_eb)

def closed(g):
    # Fully invested two-asset mean-variance optimum.
    return ((m_e - m_b) / g + s_bb - s_eb) / (s_ee + s_bb - 2 * s_eb)

# Step 1: how uncertain are five-year sample means?
print("Standard error of equity mean percent:", f"{v_e / sqrt(years) * 100:.2f}")
print("Standard error of bond mean percent:", f"{v_b / sqrt(years) * 100:.2f}")
print("GMV equity weight percent:", f"{(s_bb - s_eb) / (s_ee + s_bb - 2 * s_eb) * 100:.2f}")

# Step 2: nominal versus robust at gamma = 4, kappa = 1.
wn = search(4.0, 0.0, 0)
wr = search(4.0, 1.0, 0)
print("Nominal equity weight percent, gamma 4:", f"{wn * 100:.2f}")
print("Closed-form nominal equity weight percent, gamma 4:", f"{closed(4.0) * 100:.2f}")
print("Robust equity weight percent, gamma 4:", f"{wr * 100:.2f}")
sp = vol(wr)
geff = 4.0 + 1.0 / (sqrt(years) * sp)
print("Robust portfolio volatility percent:", f"{sp * 100:.4f}")
print("Effective risk aversion:", f"{geff:.4f}")
print("Nominal equity weight at effective risk aversion percent:", f"{closed(geff) * 100:.2f}")
# Worst-case means: mu_hat - kappa * Sigma_mu w / sqrt(w' Sigma_mu w).
ge = (wr * s_ee + (1 - wr) * s_eb) / years
gb = (wr * s_eb + (1 - wr) * s_bb) / years
nrm = sp / sqrt(years)
print("Worst-case means percent:", f"{(m_e - ge / nrm) * 100:.2f}", f"{(m_b - gb / nrm) * 100:.2f}")
print("Worst-case portfolio mean percent:", f"{(wr * m_e + (1 - wr) * m_b - nrm) * 100:.2f}")
print("Nominal objective at nominal weights percent:", f"{obj(wn, 4.0, 0.0, 0) * 100:.4f}")
print("Robust objective at robust weights percent:", f"{obj(wr, 4.0, 1.0, 0) * 100:.4f}")
print("Robust objective at nominal weights percent:", f"{obj(wn, 4.0, 1.0, 0) * 100:.4f}")

# Step 3: risk aversion 2 and 8.
print("Nominal and robust equity percent, gamma 2:", f"{search(2.0, 0.0, 0) * 100:.2f}", f"{search(2.0, 1.0, 0) * 100:.2f}")
print("Nominal and robust equity percent, gamma 8:", f"{search(8.0, 0.0, 0) * 100:.2f}", f"{search(8.0, 1.0, 0) * 100:.2f}")

# Step 4: a 95% confidence ellipsoid for two means: kappa^2 = chi-square(2) quantile = -2 ln(0.05).
k95 = sqrt(-2 * log(0.05))
print("Kappa for a 95% ellipsoid, two assets:", f"{k95:.4f}")
print("Robust equity weight percent, 95% ellipsoid:", f"{search(4.0, k95, 0) * 100:.2f}")

# Step 5: other uncertainty sets at gamma = 4.
print("Robust equity weight percent, diagonal Sigma_mu:", f"{search(4.0, 1.0, 1) * 100:.2f}")
print("Robust equity weight percent, one-standard-error box:", f"{abs(search(4.0, 1.0, 2)) * 100:.2f}")

# When the model fails: the true bond mean is two standard errors below its estimate.
from math import exp

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

print("Joint confidence level of the kappa = 1 ellipsoid percent:", f"{(1 - exp(-0.5)) * 100:.2f}")
print("Probability the true means lie outside the kappa = 1 ellipsoid:", f"{exp(-0.5):.4f}")
print("Probability a fixed portfolio's true mean is below its worst case:", f"{phi(-1.0):.4f}")
miss = 2 * v_b / sqrt(years)
mb_true = m_b - miss
det = s_ee * s_bb - s_eb * s_eb
print("Bond-miss true bond mean percent:", f"{mb_true * 100:.2f}")
print("Bond-miss Mahalanobis distance:", f"{miss * sqrt(years * s_ee / det):.4f}")
tr_mean = wr * m_e + (1 - wr) * mb_true
tn_mean = wn * m_e + (1 - wn) * mb_true
print("Bond-miss true mean, robust weights percent:", f"{tr_mean * 100:.2f}")
print("Bond-miss true mean, nominal weights percent:", f"{tn_mean * 100:.2f}")
print("Bond-miss objective, robust weights percent:", f"{(tr_mean - 2.0 * vol(wr) * vol(wr)) * 100:.2f}")
print("Bond-miss objective, nominal weights percent:", f"{(tn_mean - 2.0 * vol(wn) * vol(wn)) * 100:.2f}")""",
        "expected": None,
        "task": "Cedar's committee extends its history to 120 months, so Σ_μ = Σ/10 with the same estimates (means 9% and 6%, volatilities 20% and 7%, correlation 0.1, γ = 4). Compute the standard errors of the two means, the nominal and robust (κ = 1) equity weights, the robust portfolio's volatility, the effective risk aversion and the worst-case portfolio mean, and confirm that the nominal formula at the effective risk aversion reproduces the robust weight. Repeat the robust weight for a 95% joint ellipsoid. Explain why the robust weights moved toward the nominal weight, and what happens as the history grows without limit.",
        "solution": 'The standard errors are 20%/√10 = 6.32% for equities and 7%/√10 = 2.21% for bonds. The nominal equity weight does not depend on the data length: 26.13%. The robust optimum with κ = 1 is 16.68%, with volatility 7.0027%. The effective risk aversion is 4 + 1/(√10 × 0.070027) = 8.5158, and the nominal formula at γ = 8.5158 gives ((0.03/8.5158) + 0.0035)/0.0421 = 16.68%, the same weight. The worst-case portfolio mean is 0.1668 × 9% + 0.8332 × 6% − 7.0027%/√10 = 6.50% − 2.21% = 4.29%. With κ = √(−2 ln 0.05) = 2.4477, the robust weight is 12.97%, against 11.87% with five years. The weights moved toward the nominal 26.13% because the penalty κσ_p/√T shrinks like one over the square root of the data length, so γ_eff falls from 10.45 to 8.52. As the history grows without limit, γ_eff tends to γ and the robust portfolio tends to the nominal one. That limit assumes the true means stay constant over the whole history, which a longer sample makes less plausible.',
        "questions": [
            ("A portfolio has an estimated mean of 7% and volatility of 10%. The means were estimated from four years of data, so Σ_μ = Σ/4, and the ellipsoid has κ = 1. What is the portfolio's worst-case mean?", '2.0%', '4.5%', '−3.0%', "The worst case is μ̂ᵀw − κ√(wᵀΣ_μw) = 7% − 1 × 10%/√4 = 7% − 5% = 2.0%. The answer 4.5% divides the volatility by 4 instead of by √4. The answer −3.0% subtracts the full portfolio volatility, which would be the error in a single year's return, not in a four-year average."),
            ('With Σ_μ = Σ/4, a risk aversion of γ = 3 and κ = 1, the robust portfolio has volatility 8%. What risk aversion would make an ordinary mean–variance investor choose the same portfolio?', '9.25', '6.25', '6.13', "The robust first-order condition is the mean–variance one with γ_eff = γ + κ/(√T σ_p) = 3 + 1/(2 × 0.08) = 3 + 6.25 = 9.25. The answer 6.25 is the added term alone, without the investor's own γ. The answer 6.13 uses T = 4 instead of √T = 2 in the denominator."),
            ('A single asset has an estimated excess return of 4%, volatility 20% and γ = 2. Its mean lies in a box of half-width 1.5%. What is the robust long position?', '31.25%', '50.00%', '68.75%', 'For a long position, the worst case lowers the mean to 4% − 1.5% = 2.5%, so the robust weight is 0.025/(2 × 0.04) = 31.25%. The answer 50.00% is the nominal weight, 0.04/0.08. The answer 68.75% raises the mean to 5.5%, the best case rather than the worst.'),
            ('A committee builds a 95% joint confidence ellipsoid for the means of 20 assets. About how many standard errors does its radius κ span, compared with 1.96 for a single mean?', 'About 5.6', 'About 2.0', 'About 0.4', 'The radius of a joint ellipsoid for n normal estimates is √χ²ₙ(0.95), which for n = 20 is √31.41 = 5.60. A joint region has to cover all 20 means at once, so it is far wider than a one-mean interval, and fully invested robust portfolios built on it collapse toward minimum variance. The answer 2.0 uses the single-mean interval, and 0.4 divides 1.96 by √20.'),
        ],
        "references": [
            ('Goldfarb & Iyengar 2003 · Robust Portfolio Selection Problems', 'https://doi.org/10.1287/moor.28.1.1.14260'),
            ('Ceria & Stubbs 2006 · Incorporating estimation errors into portfolio selection: Robust portfolio construction', 'https://doi.org/10.1057/palgrave.jam.2240207'),
            ("Michaud 1989 · The Markowitz Optimization Enigma: Is 'Optimized' Optimal?", 'https://doi.org/10.2469/faj.v45.n1.31'),
        ],
        "terms": [
            ('Uncertainty set', 'The set of parameter values, here expected returns, that a robust optimizer guards against. Box sets bound each mean separately; ellipsoidal sets bound them jointly using the covariance of the estimation error.'),
            ('Robust counterpart', 'The ordinary optimization problem obtained by replacing an uncertain objective with its worst case over the uncertainty set. For an ellipsoidal set on the means it adds the penalty κ√(wᵀΣ_μw).'),
            ('Effective risk aversion', 'The risk aversion at which an ordinary mean–variance investor would choose the robust portfolio. When Σ_μ is proportional to Σ it equals γ + κ/(√T σ_p).'),
        ],
    },
    {
        "id": '31.8',
        "part": 2,
        "title": 'Multi-period allocation: Merton, time diversification and receding horizons',
        "objective": "Derive Merton's constant-proportion rule, show by backward induction that a CRRA investor's allocation does not depend on the horizon when returns are i.i.d., explain why falling shortfall probabilities do not justify more risk, and plan trades with model predictive control.",
        "principle": r"""Every lesson so far has optimized one period at a time. Real investors rebalance again and again, and two questions follow. Should a long horizon change the allocation? And how should trades be planned when costs, constraints and forecasts link one period to the next?

**Merton's constant proportion.** Merton (1969) solved the lifetime consumption and portfolio problem in continuous time for a riskless asset at rate $r$ and one risky asset following geometric Brownian motion with constant $\mu$ and $\sigma$. With constant relative risk aversion (CRRA) $\gamma$, the optimal risky holding is a constant fraction of wealth. With several risky assets and constant $\mu$ and $\Sigma$, an extension Merton made in later work, the same argument gives a constant vector:
$$\text{one asset: } x^*=\frac{\mu-r}{\gamma\sigma^2},\qquad x^*=\frac{1}{\gamma}\,\Sigma^{-1}(\mu-r\mathbf 1).$$
The fraction does not depend on wealth, age or the horizon, and it separates from the consumption decision. It is the Kelly vector of Lesson 31.5 scaled by $\gamma^{-1}$: log utility ($\gamma=1$) is full Kelly, and $\gamma=2$ is half Kelly. Substituting $x^*$ into the expected utility gives a certainty-equivalent return of $r+\theta^2/(2\gamma)$, with $\theta^2$ the squared tangency Sharpe ratio.

**Why the horizon drops out.** Samuelson (1969) posed the same question in discrete time and solved it by dynamic programming. With isoelastic (CRRA) utility and independent, identically distributed returns, the optimal portfolio proportion is the same at every age. Backward induction shows why. Let terminal utility be $W^{1-\gamma}/(1-\gamma)$. One period before the end, wealth $W$ invested with fraction $x$ becomes $W\,(1+r+x(R-r))$, so
$$V_{T-1}(W)=W^{1-\gamma}\,\max_x\,E\!\left[\frac{(1+r+x(R-r))^{1-\gamma}}{1-\gamma}\right]=W^{1-\gamma}J .$$
The value function has the same shape as the utility function, scaled by a constant $J$. Repeating the step, every earlier period faces the same maximization, so it chooses the same $x$. The argument needs both ingredients: CRRA makes $V$ homogeneous in wealth, and i.i.d. returns keep $J$ independent of the state.

**The time-diversification fallacy.** Over $T$ years, the mean excess log return of a constant-proportion portfolio grows like $T$, while its standard deviation grows like $\sqrt T$. The probability of ending behind cash therefore falls with the horizon, and it is tempting to conclude that long-horizon investors should take more risk. Samuelson's result says a CRRA investor should not. The probability of a shortfall falls, but the size of the shortfalls that remain grows, and for a CRRA investor the trade-off leaves the optimal fraction unchanged. A shortfall probability is not an objective: it ignores how bad the bad outcomes are.

**When the horizon does matter.** The constant-proportion result fails as soon as its assumptions do. Horizon effects appear with predictable returns, stochastic interest rates, labor income, a minimum wealth or consumption floor, or utility that is not CRRA. With predictable returns, a long-horizon investor with $\gamma>1$ adds a hedging demand to the myopic portfolio, a position that pays off when future investment opportunities worsen. Log utility is the exception. Expected log wealth is a sum of one-period expected log returns, so a log investor stays myopic even when returns are predictable. This lesson does not derive hedging demands; the point is that any horizon effect must come from one of these sources, not from the horizon itself.

**Rebalancing to a constant proportion.** Holding the fraction $L$ constant requires trading after every move. If the risky asset returns $R$ and cash earns $r$, wealth becomes $W\big(1+r+L(R-r)\big)$ while the risky holding becomes $LW(1+R)$, so restoring the fraction $L$ takes a trade of
$$\Delta=L(L-1)\,(R-r)\,W .$$
For $L$ between 0 and 1 the trade has the opposite sign to the excess return $R-r$: the investor sells after rises and buys after falls. For leveraged ($L>1$) and inverse ($L<0$) positions it has the same sign: they buy after rises and sell after falls. That is why levered constant-proportion strategies add to market moves.

**Model predictive control.** Closed-form rules ignore costs, constraints and changing forecasts. Boyd and coauthors (2017) describe single-period optimization, in which each period's trades solve a convex problem that trades off expected return, risk, transaction cost and holding cost such as the borrowing cost of a short. Their multi-period version plans a sequence of trades over a horizon $H$ with estimates of future quantities, executes only the first trade, and re-plans at the next period with new information. The single-period method traces back to Markowitz, and the multi-period method to model predictive control. The paper deliberately does not address how the forecasts are made: the methods are presented as good ways to exploit predictions, however they are produced. Planning ahead matters most when costs are high or forecasts decay over time. In those cases a trade that looks attractive for one period may not repay its cost before the signal fades, the same logic as Gârleanu and Pedersen's aim portfolio in Lesson 31.6.

**Evidence.** Theoretical model: Merton's and Samuelson's results and the binomial trees, including the mean-reverting tree in the workflow, use fictional parameters. No figure in this lesson is estimated from market data.""",
        "case": r"""Cedar's long-horizon sleeve uses the IDX equity inputs of Lesson 31.5: an expected return of 9%, a riskless rate of 3% and volatility of 20%.

**Step 1: Merton fractions.** $x^*=0.06/(\gamma\times0.04)$ gives 0.7500 at $\gamma=2$, 0.3750 at $\gamma=4$ and 0.1875 at $\gamma=8$. The certainty-equivalent returns, $\text{CE}=3\%+0.09/(2\gamma)$, are 5.2500%, 4.1250% and 3.5625%. For all three sleeves at $\gamma=4$, $\tfrac14\Sigma^{-1}(\mu-r\mathbf 1)$ gives 35.05% equities, 155.95% bonds and −20.07% gold, a risky total of 1.7093 times capital. That is the Lesson 31.5 Kelly vector divided by four, and it still calls for leverage because the bond sleeve's volatility is so low.

**Step 2: one annual step on a tree.** Replace the diffusion with a binomial year: the equity sleeve returns +29% or −11% with equal probability, which keeps the 9% mean and 20% volatility. For CRRA utility the first-order condition has a closed form. Let $k=\big((0.29-0.03)/(0.03+0.11)\big)^{1/\gamma}$; then $x=1.03(k-1)/(0.26+0.14k)$. That gives 0.8289 at $\gamma=2$, 0.4071 at $\gamma=4$ and 0.2015 at $\gamma=8$. A golden-section search on expected utility confirms 0.4071 for $\gamma=4$. The fractions are close to Merton's but not equal: one annual step is not continuous rebalancing, and the binomial has bounded losses.

**Step 3: two periods by backward induction.** For $\gamma=4$, search over the first-year fraction, and for every candidate re-solve the second-year problem at both wealth nodes. The first-year fraction is 0.4071. Wealth after year one is 1.1359 or 0.9730. The second-year fraction is 0.4071 at both nodes, and the scaled values $V_2(W)\,W^3$ are −0.294661 at both, which is the homogeneity behind Samuelson's result. A two-year horizon chooses exactly the one-year allocation.

**Step 4: shortfall probability versus horizon.** At the Merton fraction 0.375, which is a quarter of the Kelly fraction 1.5, the probability of trailing cash is $\Phi(-(1-0.125)\times0.3\sqrt T)$. It is 0.3965 after 1 year, 0.2786 after 5 and 0.0947 after 25. Over the same horizons, the standard deviation of excess log wealth grows from 0.0750 to 0.1677 and 0.3750. The investor is less likely to trail cash at 25 years, but by a larger amount when it does, and the optimal fraction stays 0.375 at every horizon.

**Step 5: the rebalancing trade.** With cash at 3%, a +29% year is an excess return of 26% and a −11% year one of −14%. At fraction 0.375, the up year requires a trade of $\Delta/W=0.375\times(-0.625)\times0.26=-0.0609$ of starting wealth, a sale, and the down year a purchase of 0.0328. A levered investor at fraction 1.5 does the opposite: it buys 0.1950 after +29% and sells 0.1050 after −11%.""",
        "workflow": r"""**Tools.** A multi-period plan is one convex problem over a block of future weights. The function below plans $H$ periods with decaying return forecasts and proportional costs, and returns only the first trade. It was checked with cvxpy 1.9:

```python
import numpy as np
import cvxpy as cp

def mpc_trade(w_prev, mu_fc, Sigma, kappa, gamma, H):
    W = cp.Variable((H, n))                       # planned weights for the next H periods
    obj, cons, prev = 0, [], w_prev
    for t in range(H):
        z = W[t] - prev                           # planned trade in period t
        obj += mu_fc[t] @ W[t] - gamma / 2 * cp.quad_form(W[t], Sigma) - kappa @ cp.abs(z)
        cons += [cp.sum(W[t]) == 1, W[t] >= 0]
        prev = W[t]
    cp.Problem(cp.Maximize(obj), cons).solve()
    return W.value[0] - w_prev                    # execute only the first trade; re-plan next period
```

Here `mu_fc` is a list of $H$ per-period forecast vectors and `Sigma` is per period. Each period, call it with fresh forecasts and the actual post-trade weights. With $H=1$ it reduces to single-period optimization.

**Practice.**
- Choose $H$ to cover the life of the forecasts. A signal with a two-month half-life gains little from a twelve-month plan, while a slow valuation signal may need one.
- Discount or shrink distant forecasts. A plan is only as good as its weakest forecast, which is usually the most distant one.
- Use the same risk aversion in every period of the plan, unless one of the sources of horizon effects (a floor, income, predictable returns) is modeled explicitly.

**Diagnostics.**
- Backtest multi-period against single-period optimization with identical forecasts and costs. If they are close, the simpler method is easier to explain and audit.
- Record the planned trades, not only the executed ones. Plans that change sharply from one period to the next mean the forecasts are noisy.
- For any constant-proportion or target-leverage rule, compute the trade $L(L-1)(R-r)$ under a large move and compare it with the market's liquidity.

**Failure modes.**
- Treating planned trades as commitments. Only the first trade is executed; the rest exist to price the future consequences of today's trade.
- Raising risk because the horizon is long, using a falling shortfall probability as the reason.
- Running a levered or inverse constant-proportion rule without recognizing that it must buy after rises and sell after falls, in size, at the same time as other users of the same rule.

**When the model fails.** Samuelson's result needs returns that are independent from year to year. Keep the tree of Step 2, but let returns mean-revert: after an up year the chance of another up year is 0.4, and after a down year it is 0.6. Each year's return still has a mean of 9% and a volatility of 20%, so the one-period calculation of Step 2, which sees only each year's distribution, still holds 0.4071 every year. Backward induction with $\gamma=4$ instead gives a second-year fraction of 0.1386 after an up year and 0.6820 after a down year. The first-year fraction is 0.4693, which is 0.0621 above the one-period answer. That is a hedging demand: equities pay off in the state in which next year's prospects are worse. Most of the value lies elsewhere. Per unit of starting wealth, the two-year certainty-equivalent wealth is 1.0951 for the optimal policy and 1.0895 for holding 0.4071 in both years, a loss of 0.5595 points. Adapting the second-year fraction alone recovers all of it but 0.0279 points. The horizon matters only through the predictability, as the principle says. The diagnostic is the first-order autocorrelation of annual returns, −0.2000 in this tree, and it is weak evidence: with 50 independent annual returns its standard error is about 0.1414.

**What to report.** The utility or objective and the reason for its risk aversion, the planning horizon, the forecast decay assumptions, the executed and planned trades, the cost per rebalance, and a comparison with single-period optimization and with the constant-proportion rule.""",
        "formula": 'x^*=\\frac{1}{\\gamma}\\Sigma^{-1}(\\mu-r\\mathbf 1),\\qquad V_{T-1}(W)=W^{1-\\gamma}J,\\qquad \\text{CE}=r+\\frac{\\theta^2}{2\\gamma},\\qquad \\Delta=L(L-1)(R-r)W',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log

# Step 1: Merton's constant fraction (mu - r) / (gamma sigma^2) for IDX equities.
mu = 0.09
r = 0.03
s = 0.20
for g in [2, 4, 8]:
    frac = (mu - r) / (g * s * s)
    ce = r + (mu - r) * (mu - r) / (2 * g * s * s)
    print("Gamma", g, "Merton fraction:", f"{frac:.4f}")
    print("Gamma", g, "certainty-equivalent rate percent:", f"{ce * 100:.4f}")

# Three assets: (1/gamma) Sigma^-1 (mu - r), the Kelly vector of Lesson 31.5 scaled by 1/gamma.
def inv3(a11, a12, a13, a22, a23, a33):
    c11 = a22 * a33 - a23 * a23
    c12 = a23 * a13 - a12 * a33
    c13 = a12 * a23 - a22 * a13
    c22 = a11 * a33 - a13 * a13
    c23 = a12 * a13 - a11 * a23
    c33 = a11 * a22 - a12 * a12
    det = a11 * c11 + a12 * c12 + a13 * c13
    return [det, c11 / det, c12 / det, c13 / det, c22 / det, c23 / det, c33 / det]

m = inv3(0.04, 0.0014, 0.006, 0.0049, 0.00315, 0.0225)
e1 = 0.06
e2 = 0.03
e3 = 0.01
f1 = (m[1] * e1 + m[2] * e2 + m[3] * e3) / 4
f2 = (m[2] * e1 + m[4] * e2 + m[5] * e3) / 4
f3 = (m[3] * e1 + m[5] * e2 + m[6] * e3) / 4
print("Gamma 4 three-asset Merton weights percent:", f"{f1 * 100:.2f}", f"{f2 * 100:.2f}", f"{f3 * 100:.2f}")
print("Gamma 4 three-asset risky total:", f"{f1 + f2 + f3:.4f}")

# Step 2: one annual step on a binomial tree: +29% or -11% with equal probability (mean 9%, sd 20%).
up = 0.29
dn = -0.11
for g in [2, 4, 8]:
    k = exp(log((up - r) / (r - dn)) / g)
    x = (1 + r) * (k - 1) / ((up - r) + (r - dn) * k)
    print("Gamma", g, "one-period binomial fraction:", f"{x:.4f}")

def eu(x, w):
    # Expected CRRA utility, gamma = 4: u(W) = -1 / (3 W^3).
    a = w * (1 + r + x * (up - r))
    b = w * (1 + r + x * (dn - r))
    return 0.5 * (-1 / (3 * a * a * a)) + 0.5 * (-1 / (3 * b * b * b))

def best2(w):
    # Golden-section search for the second-period fraction at wealth w; returns [x, value].
    gr = 0.6180339887498949
    lo = 0.0
    hi = 2.0
    c = hi - gr * (hi - lo)
    d = lo + gr * (hi - lo)
    fc = eu(c, w)
    fd = eu(d, w)
    for it in range(60):
        if fc > fd:
            hi = d
            d = c
            fd = fc
            c = hi - gr * (hi - lo)
            fc = eu(c, w)
        else:
            lo = c
            c = d
            fc = fd
            d = lo + gr * (hi - lo)
            fd = eu(d, w)
    xm = (lo + hi) / 2
    return [xm, eu(xm, w)]

one = best2(1.0)
print("Gamma 4 one-period fraction by search:", f"{one[0]:.4f}")

# Step 3: two periods by backward induction; the first-period fraction is searched with the
# second-period problem re-solved at both wealth nodes for every candidate.
def v1(x1):
    wu = 1 + r + x1 * (up - r)
    wd = 1 + r + x1 * (dn - r)
    return 0.5 * best2(wu)[1] + 0.5 * best2(wd)[1]

gr = 0.6180339887498949
lo = 0.0
hi = 2.0
c = hi - gr * (hi - lo)
d = lo + gr * (hi - lo)
fc = v1(c)
fd = v1(d)
for it in range(50):
    if fc > fd:
        hi = d
        d = c
        fd = fc
        c = hi - gr * (hi - lo)
        fc = v1(c)
    else:
        lo = c
        c = d
        fc = fd
        d = lo + gr * (hi - lo)
        fd = v1(d)
x1 = (lo + hi) / 2
wu = 1 + r + x1 * (up - r)
wd = 1 + r + x1 * (dn - r)
bu = best2(wu)
bd = best2(wd)
print("Two-period first-period fraction:", f"{x1:.4f}")
print("Wealth after year 1, up and down:", f"{wu:.4f}", f"{wd:.4f}")
print("Second-period fraction after up:", f"{bu[0]:.4f}")
print("Second-period fraction after down:", f"{bd[0]:.4f}")
print("Scaled value V2(W) * W^3 after up and down:", f"{bu[1] * wu * wu * wu:.6f}", f"{bd[1] * wd * wd * wd:.6f}")

# Step 4: shortfall probability falls with the horizon; the optimal fraction does not change.
def phi(z0):
    sign = 1.0
    z = z0
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

theta = (mu - r) / s
cfrac = 0.375 / 1.5
for yrs in [1, 5, 25]:
    print("Horizon", yrs, "years: P(trail cash) at fraction 0.375:", f"{phi(-(1 - cfrac / 2) * theta * sqrt(yrs)):.4f}")
    print("Horizon", yrs, "years: sd of excess log wealth:", f"{0.375 * s * sqrt(yrs):.4f}")

# Step 5: the trade that keeps a constant proportion L after a risky return R, with cash at r,
# is L (L - 1) (R - r) of starting wealth.
for lev in [0.375, 1.5]:
    print("Fraction", lev, "trade after +29%, share of wealth:", f"{lev * (lev - 1) * (up - r):.4f}")
    print("Fraction", lev, "trade after -11%, share of wealth:", f"{lev * (lev - 1) * (dn - r):.4f}")

# When the model fails: returns mean-revert. Each year is still +29% or -11%, but after an up year
# the chance of another up year is 0.4, and after a down year 0.6. Gamma = 4, closed forms only.
def crra_frac(p, ja, jb):
    # Fraction maximizing p ja A^-3 + (1 - p) jb B^-3, A and B the up and down wealth relatives;
    # ja = jb = 1 is the one-period problem, and node values ja, jb give the first year.
    kk = exp(log(p * ja * (up - r) / ((1 - p) * jb * (r - dn))) / 4)
    return (1 + r) * (kk - 1) / ((up - r) + (r - dn) * kk)

def jval(p, x):
    # Scaled value of the last year: E[(1 + r + x (R - r))^-3] / (-3) with up-probability p.
    a = 1 + r + x * (up - r)
    b = 1 + r + x * (dn - r)
    return (p / (a * a * a) + (1 - p) / (b * b * b)) / (-3)

def ce2(x1v, xa, xb):
    # Two-year certainty-equivalent terminal wealth for first-year fraction x1v and second-year
    # fractions xa after an up year and xb after a down year.
    w_up = 1 + r + x1v * (up - r)
    w_dn = 1 + r + x1v * (dn - r)
    ev = 0.5 * jval(0.4, xa) / (w_up * w_up * w_up) + 0.5 * jval(0.6, xb) / (w_dn * w_dn * w_dn)
    return exp(log(-3 * ev) / (-3))

x_iid = crra_frac(0.5, 1.0, 1.0)
xa_mr = crra_frac(0.4, 1.0, 1.0)
xb_mr = crra_frac(0.6, 1.0, 1.0)
x1_mr = crra_frac(0.5, jval(0.4, xa_mr), jval(0.6, xb_mr))
print("Mean reversion, second-year fraction after an up year:", f"{xa_mr:.4f}")
print("Mean reversion, second-year fraction after a down year:", f"{xb_mr:.4f}")
print("Mean reversion, first-year fraction:", f"{x1_mr:.4f}")
print("Mean reversion, hedging demand:", f"{x1_mr - x_iid:.4f}")
ce_opt = ce2(x1_mr, xa_mr, xb_mr)
ce_const = ce2(x_iid, x_iid, x_iid)
ce_adapt = ce2(x_iid, xa_mr, xb_mr)
print("Mean reversion, two-year CE wealth, optimal policy:", f"{ce_opt:.4f}")
print("Mean reversion, two-year CE wealth, constant one-period fraction:", f"{ce_const:.4f}")
print("Mean reversion, loss of the constant fraction, points:", f"{(ce_opt - ce_const) * 100:.4f}")
print("Mean reversion, loss left after adapting only in year two, points:", f"{(ce_opt - ce_adapt) * 100:.4f}")
m_after_up = 0.4 * up + 0.6 * dn
m_after_dn = 0.6 * up + 0.4 * dn
cov12 = 0.5 * (up - mu) * (m_after_up - mu) + 0.5 * (dn - mu) * (m_after_dn - mu)
print("Mean reversion, first-order autocorrelation of annual returns:", f"{cov12 / (s * s):.4f}")
print("Standard error of an autocorrelation from 50 independent annual returns:", f"{1 / sqrt(50):.4f}")""",
        "expected": None,
        "task": "A fictional sleeve returns +25% or −5% each year with equal probability, the riskless rate is 2% and γ = 3. Compute the sleeve's mean and volatility, Merton's continuous-time fraction, and the one-period binomial fraction from the closed form. Explain why the two-period first-year fraction must equal the one-period fraction, and why the binomial and Merton answers differ. Then compute the rebalancing trade, as a share of starting wealth, that keeps the binomial fraction constant after an up year and after a down year, and say whether the rule buys or sells into each move.",
        "solution": "The mean is ½(25%) + ½(−5%) = 10% and the volatility ½(25% + 5%) = 15%. Merton's fraction is (0.10 − 0.02)/(3 × 0.0225) = 1.1852. For the binomial, k = (0.23/0.07)^(1/3) = 1.4867 and x = 1.02 × (1.4867 − 1)/(0.23 + 0.07 × 1.4867) = 1.4859. Wealth in the down state is 1.02 − 1.4859 × 0.07 = 0.916 of the start, still positive. With CRRA utility and i.i.d. returns, the second-year value function is W^(1−γ) times a constant, so the first-year problem has the same shape as the one-period problem and the same answer, 1.4859. The answers differ because Merton's formula assumes continuous rebalancing of a diffusion, while here the position is held for a whole year and the binomial's worst year is a 5% loss, so leverage is less dangerous than under a lognormal diffusion. The rebalancing trade is L(L − 1)(R − r): after the up year it is 1.4859 × 0.4859 × (0.25 − 0.02) = +0.1661 of starting wealth, a purchase. After the down year it is 1.4859 × 0.4859 × (−0.05 − 0.02) = −0.0505, a sale. Because the fraction exceeds one, the rule buys into rises and sells into falls.",
        "questions": [
            ("A risky asset has an expected excess return of 5% and volatility of 25%. What fraction of wealth does Merton's rule give an investor with γ = 2?", '40%', '10%', '80%', "Merton's fraction is (μ − r)/(γσ²) = 0.05/(2 × 0.0625) = 0.40. The answer 10% divides by γσ instead of γσ², and 80% omits γ, which gives the Kelly fraction 0.05/0.0625."),
            ("Returns are i.i.d. and both investors have CRRA utility with γ = 4 and no labor income. How should a 25-year-old's risky share compare with a 60-year-old's?", 'It should be the same', 'It should be higher, because shortfall risk falls with horizon', 'It should be lower, because a long horizon compounds losses', "Samuelson's backward induction shows that with CRRA utility and i.i.d. returns the value function is homogeneous in wealth, so every period solves the same problem and the risky share does not depend on age. A falling shortfall probability is offset by larger shortfalls when they happen. Horizon effects need another ingredient, such as labor income or predictable returns."),
            ('A 3× leveraged product with net assets of 100 tracks an index that falls 10% in one day. Ignoring interest for the day, what trade restores its 3× exposure at the close?', 'Sell 60', 'Sell 30', 'Buy 60', 'The trade is L(L − 1)RW = 3 × 2 × (−0.10) × 100 = −60. Check: exposure was 300, the fall cuts it to 270 and net assets to 70, so the target is 210, a sale of 60. Selling 30 computes LRW and omits the factor (L − 1), and buying would add to the exposure after a fall.'),
            ('In model predictive control for trading, what happens to the trades planned for periods 2 to H after the plan is solved?', 'They are discarded and re-planned next period with new forecasts', 'They are locked in, and each period only a new final period is added', 'They are averaged with the previous plan to smooth trading over time', "Only the first trade is executed. The later trades exist so that today's decision accounts for its future consequences, such as costs and fading signals. Next period the whole plan is solved again with updated weights and forecasts, which is what makes the method a receding horizon. Nothing is locked in and plans are not averaged; any smoothing of trades comes from the cost terms in the objective."),
        ],
        "references": [
            ('Merton 1969 · Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case', 'https://doi.org/10.2307/1926560'),
            ('Samuelson 1969 · Lifetime Portfolio Selection By Dynamic Stochastic Programming', 'https://doi.org/10.2307/1926559'),
            ('Boyd et al. 2017 · Multi-Period Trading via Convex Optimization', 'https://doi.org/10.1561/2400000023'),
        ],
        "terms": [
            ('Merton fraction', 'The constant share of wealth that a CRRA investor holds in risky assets under constant investment opportunities: Σ⁻¹(μ − r1)/γ, or (μ − r)/(γσ²) for one asset.'),
            ('Time diversification', 'The argument that a long horizon justifies more risk because the probability of a shortfall falls. For a CRRA investor with i.i.d. returns it fails, because the size of the remaining shortfalls grows.'),
            ('Model predictive control', 'Planning a sequence of trades over a horizon with forecasts, executing only the first trade and re-planning at the next period. It is also called a receding-horizon method.'),
        ],
    },
    {
        "id": '31.9',
        "part": 3,
        "title": 'Capstone: a constrained, cost-aware multi-asset optimizer',
        "objective": 'Combine covariance shrinkage, a Black–Litterman view, a quadratic turnover penalty, long-only limits and a regulatory single-issuer cap in one optimizer, solve it by projected gradient, certify the solution with its multipliers, and plan a walk-forward evaluation against 1/N and minimum variance.',
        "principle": r"""This capstone assembles the course into one rebalancing engine. Each stage answers a question raised in an earlier lesson.

**The pipeline.**
- **Risk model (Lesson 31.1).** Shrink the sample covariance before using it. For a few asset classes with very different volatilities, shrink the correlations toward their average and keep each asset's own volatility.
- **Expected returns (Lesson 31.2).** Start from equilibrium returns $\pi=\delta\Sigma w_{\text{ref}}$ and blend in views with explicit confidence, so that an optimizer without views reproduces the reference portfolio.
- **Benchmarks (Lessons 31.3 and 31.4).** Evaluate every candidate against 1/N and minimum variance, and report risk contributions, not just weights.
- **Costs (Lesson 31.6).** Penalize trades, so that a new estimate produces a partial move rather than a full rebalance.
- **Robustness and horizon (Lessons 31.7 and 31.8).** Keep the risk aversion fixed across horizons, and treat the weight on the means as something to test out of sample.
- **Constraints.** Mandates and regulations become hard constraints, and their multipliers say what each one costs.

**The problem.** With posterior means $\mu$, shrunk covariance $\Sigma$, current weights $w_0$ and a quadratic turnover penalty $\lambda_t$, the rebalance solves
$$\max_w\ \mu^\top w-\frac{\gamma}{2}w^\top\Sigma w-\frac{\lambda_t}{2}\|w-w_0\|_2^2\quad\text{s.t.}\quad \mathbf 1^\top w=1,\quad 0\le w_i\le u_i .$$
The objective is strictly concave and the feasible set is a capped simplex, so the solution is unique. With $\delta=\gamma$, no views, $\lambda_t=0$ and no binding bounds, the solution is $w_{\text{ref}}$ itself, which is a useful unit test.

**A regulatory constraint.** In Indonesia, OJK's regulation on mutual funds structured as collective investment contracts, POJK 23/POJK.04/2016, includes a single-issuer limit. Article 6(1)(d) bars a manager from letting the fund hold securities issued by one party worth more than 10% of its net asset value at any time. Article 6(1)(c) separately caps a holding of one listed company's equity at 5% of that company's paid-up capital. The regulation has been amended (by POJK 2/2020), so the consolidated current rules must be checked before any limit is relied on, including which holdings it covers. "At any time" changes the engineering. An optimizer that sets the issuer weight exactly at 10% complies only on the rebalancing date: a fall in the other assets, or a redemption paid from them, raises the issuer's share of NAV without any trade. The constraint in the optimizer should therefore be a buffer below the legal limit, $u_i<10\%$, and a daily monitor should check the actual percentage between rebalances.

**Projected gradient.** The problem is small enough for a general-purpose solver, but projected gradient makes every step visible. Take a gradient step and project back onto the feasible set:
$$w^{(k+1)}=\Pi\big(w^{(k)}+\eta\,\nabla f(w^{(k)})\big),\qquad \nabla f(w)=\mu-\gamma\Sigma w-\lambda_t(w-w_0).$$
With step size $\eta=1/L$, where $L=\gamma\lambda_{\max}(\Sigma)+\lambda_t$ is the gradient's Lipschitz constant, the iteration converges. Because the objective is strongly concave with modulus $m=\gamma\lambda_{\min}(\Sigma)+\lambda_t$, the squared distance to the optimum shrinks at least by the factor $(1-m/L)$ per step. The turnover penalty helps here: it raises $m$ and speeds convergence. The projection onto $\{\mathbf 1^\top w=1,\ 0\le w_i\le u_i\}$ has the form $\Pi(y)_i=\min(\max(y_i-\theta,0),u_i)$, where the scalar $\theta$ makes the weights sum to one. The sum is monotone in $\theta$, so bisection finds it.

**Certificates and shadow prices.** At the optimum, the Karush–Kuhn–Tucker conditions say that every asset strictly between its bounds has the same gradient, equal to the budget multiplier $\nu$. An asset at its cap has gradient $\nu+\lambda_i$, where $\lambda_i\ge0$ is the cap's multiplier, and an asset at zero has gradient at most $\nu$. Checking these conditions certifies the answer independently of the algorithm that produced it. The multiplier is also a price: relaxing the cap by $\epsilon$ raises the optimal objective by about $\lambda_i\epsilon$. That tells a committee what the safety buffer below the legal limit costs.

**Evaluation.** A single optimization proves nothing about performance. The engine has to run walk-forward: at each rebalancing date it uses only data available then, trades, pays costs and records the next period's return. The comparison is against 1/N and minimum variance on the same dates with the same costs, the test DeMiguel, Garlappi and Uppal applied in Lesson 31.4. Differences in Sharpe ratio between such strategies are usually small next to their sampling error, so report confidence intervals, not just point estimates.

**Evidence.** Theoretical model: every figure in the worked example and in the failure case in the workflow comes from fictional inputs, not from market data. The 10% single-issuer limit is quoted from the text of POJK 23/POJK.04/2016, and the case's treatment of the SBN and gold sleeves is an illustrative assumption, not a finding.""",
        "case": r"""Cedar's fund holds four sleeves: IDX equities, SBN bonds, gold and the bonds of one corporate issuer (CB), with volatilities of 20%, 7%, 15% and 8%. The first three keep the course correlations (0.1, 0.2, 0.3), and CB's correlations with them are 0.3, 0.6 and 0.1. The current weights are 45%, 35%, 10.2% and 9.8%, and the reference weights 40/40/10/10. The manager sets the CB cap at 9.5%, a buffer below the 10% rule. The case assumes, for illustration only, that the single-issuer limit applies to CB and not to the SBN sleeve of government securities or to the gold sleeve. This lesson does not establish how POJK 23 treats those holdings, and the actual treatment must be checked in the consolidated rules.

**Step 1: shrink.** The six correlations average 0.2667. Shrinking each one 30% toward that average, with volatilities unchanged, turns the SBN–CB correlation of 0.6 into 0.5000.

**Step 2: views.** With $\delta=2.5$, the equilibrium excess returns are 4.4910%, 0.8461%, 1.5720% and 0.9490%, a CB–SBN spread of only 0.1029%. The research desk's view is that CB will beat SBN by 1%, held at 50% confidence ($\Omega=\tau P\Sigma P^\top$, $\tau=0.05$). The posterior excess returns are 4.6909%, 0.6809%, 1.4740% and 1.2323%, and the spread is 0.5514%, exactly halfway from equilibrium to the view.

**Step 3: optimize.** With $\gamma=2.5$ and $\lambda_t=0.05$, the step size uses the largest eigenvalue of the shrunk covariance, 0.043177, found by power iteration. Sixty projected-gradient steps, each projection found by 40 bisections, give:
- **Without the cap:** 43.11%, 32.98%, 9.19% and 14.72%. CB at 14.72% would breach the rule.
- **With the 9.5% cap:** 44.29%, 35.75%, 10.46% and 9.50%.

**Step 4: certify.** The three uncapped sleeves all have gradient −0.001731, the budget multiplier. CB's gradient exceeds it by 0.004574, the cap's multiplier, which is positive as it must be for a binding upper bound. To first order, the half-point buffer costs 0.004574 × 0.005, or 0.2287 basis points of objective a year.

**Step 5: risk and checks.** The portfolio's volatility is 10.4391%. Its risk shares are 79.65% equities, 10.72% SBN, 6.27% gold and 3.36% CB: with 44% of the weight, equities carry almost four-fifths of the risk. Turnover is 2.02%, because the penalty keeps the trade small. The weights sum to 1.000000, the smallest is 9.50%, and CB is within 10% of NAV.

**Step 6: drift.** If CB is flat, a fall of 5.52% in the other sleeves lifts it to 10% of NAV. The same happens if CB outperforms the fund as a whole by 5.26%. Falls of that size happen, so the buffer protects the rule only between frequent checks and is not a substitute for monitoring.""",
        "workflow": r"""**Tools.** The same engine in cvxpy is three short functions, checked with cvxpy 1.9 against the worksheet's numbers:

```python
import numpy as np
import cvxpy as cp

def shrink_corr(S, delta):
    sd = np.sqrt(np.diag(S))
    C = S / np.outer(sd, sd)
    n = len(sd)
    rbar = (C.sum() - n) / (n * (n - 1))               # average off-diagonal correlation
    target = np.full((n, n), rbar)
    np.fill_diagonal(target, 1.0)
    return np.outer(sd, sd) * ((1 - delta) * C + delta * target)

def bl_posterior(S, w_ref, delta, tau, P, q, Omega):
    pi = delta * S @ w_ref
    A = P @ (tau * S) @ P.T + Omega
    return pi + tau * S @ P.T @ np.linalg.solve(A, q - P @ pi)

def rebalance(mu, S, w0, gamma, lt, caps):
    w = cp.Variable(len(mu))
    obj = mu @ w - gamma / 2 * cp.quad_form(w, S) - lt / 2 * cp.sum_squares(w - w0)
    cons = [cp.sum(w) == 1, w >= 0, w <= caps]
    cp.Problem(cp.Maximize(obj), cons).solve()
    return w.value, cons[2].dual_value                 # weights and the caps' shadow prices
```

Here `P` is a $k\times n$ array of view portfolios and `q` a length-$k$ array of view returns.

**Walk-forward evaluation.**
- At each month-end, estimate $\Sigma$ from a trailing window (for example 60 months) that ends at that date, shrink it, compute $\pi$ from that date's reference weights, and apply only views recorded before that date.
- Trade from the drifted weights, charge costs at a calibrated rate, and record the next month's return. Run 1/N and long-only minimum variance through the same loop with the same costs.
- Check the issuer limit daily on drifted weights, not only at month-ends, and count every day it would have been breached.

**Diagnostics.**
- Reproduce the reference portfolio with no views and no turnover penalty before trusting any other output.
- Certify each solution with its multipliers. A solver status of "optimal" is not a substitute.
- Report the out-of-sample Sharpe ratio, certainty-equivalent return, turnover and maximum drawdown for all three strategies, with bootstrap confidence intervals for the differences.

**Failure modes.**
- Look-ahead: estimating $\Sigma$ or setting views with data from after the rebalancing date.
- Setting the cap exactly at the legal limit, so drift alone produces a breach.
- Tuning $\delta$, $\tau$, the shrinkage and $\lambda_t$ on the whole sample and then reporting that sample's performance.
- Presenting a backtest as evidence that the engine will earn more than 1/N. It is evidence about one sample and one set of choices.

**When the model fails.** Every check in Step 4 can pass while the inputs disagree with each other. Suppose the optimizer is run with $\gamma=3.5$ while the equilibrium returns were calibrated with $\delta=2.5$. The capped rebalance becomes 37.24% equities, 41.75% SBN, 11.50% gold and 9.50% CB. Its certificate still holds: the three uncapped sleeves share the gradient −0.008623, and the cap's multiplier, 0.008103, is positive. The solution is optimal for the problem as stated; the problem itself is what is wrong. Only the first diagnostic catches it: rerun with no views, no turnover penalty and the cap removed, because the reference portfolio itself holds CB at 10%, above the 9.5% cap. The engine should then return 40/40/10/10. It returns 29.12% equities, 44.87% SBN, 9.07% gold and 16.93% CB, the mix derived in Lesson 31.2: five-sevenths of the reference portfolio plus two-sevenths of the minimum-variance portfolio, which holds 34.27% in CB. Without the cap, the mismatch alone, with no view at all, would put CB far past the 10% limit.""",
        "formula": '\\max_w\\ \\mu^\\top w-\\frac{\\gamma}{2}w^\\top\\Sigma w-\\frac{\\lambda_t}{2}\\|w-w_0\\|_2^2\\ \\ \\text{s.t.}\\ \\mathbf 1^\\top w=1,\\ 0\\le w\\le u;\\qquad w^{(k+1)}=\\Pi\\big(w^{(k)}+\\eta\\nabla f\\big),\\ \\ \\Pi(y)_i=\\min(\\max(y_i-\\theta,0),u_i)',
        "language": 'python',
        "code": r"""from math import sqrt

# Cedar fund: IDX equities, SBN bonds, gold, and one corporate issuer's bond (CB).
v = [0.20, 0.07, 0.15, 0.08]
c = [[1.0, 0.1, 0.2, 0.3], [0.1, 1.0, 0.3, 0.6], [0.2, 0.3, 1.0, 0.1], [0.3, 0.6, 0.1, 1.0]]
w0 = [0.45, 0.35, 0.102, 0.098]        # current weights
wref = [0.40, 0.40, 0.10, 0.10]        # reference (equilibrium) weights

# Step 1: shrink correlations 30% toward their average, keeping each asset's own volatility.
rbar = (c[0][1] + c[0][2] + c[0][3] + c[1][2] + c[1][3] + c[2][3]) / 6
dl = 0.3

def cov(i, j):
    if i == j:
        return v[i] * v[i]
    return ((1 - dl) * c[i][j] + dl * rbar) * v[i] * v[j]

S = [[cov(0, 0), cov(0, 1), cov(0, 2), cov(0, 3)],
     [cov(1, 0), cov(1, 1), cov(1, 2), cov(1, 3)],
     [cov(2, 0), cov(2, 1), cov(2, 2), cov(2, 3)],
     [cov(3, 0), cov(3, 1), cov(3, 2), cov(3, 3)]]
print("Average correlation:", f"{rbar:.4f}")
print("Shrunk SBN-CB correlation:", f"{(1 - dl) * c[1][3] + dl * rbar:.4f}")

def sv(w):
    return [S[0][0] * w[0] + S[0][1] * w[1] + S[0][2] * w[2] + S[0][3] * w[3],
            S[1][0] * w[0] + S[1][1] * w[1] + S[1][2] * w[2] + S[1][3] * w[3],
            S[2][0] * w[0] + S[2][1] * w[1] + S[2][2] * w[2] + S[2][3] * w[3],
            S[3][0] * w[0] + S[3][1] * w[1] + S[3][2] * w[2] + S[3][3] * w[3]]

# Step 2: Black-Litterman with one relative view, CB beats SBN by 1%, confidence 50%.
delta = 2.5
tau = 0.05
sr = sv(wref)
pi = [delta * sr[0], delta * sr[1], delta * sr[2], delta * sr[3]]
print("Equilibrium excess returns percent:", f"{pi[0] * 100:.4f}", f"{pi[1] * 100:.4f}", f"{pi[2] * 100:.4f}", f"{pi[3] * 100:.4f}")
sp = [S[0][3] - S[0][1], S[1][3] - S[1][1], S[2][3] - S[2][1], S[3][3] - S[3][1]]   # Sigma P'
psp = sp[3] - sp[1]                                                                 # P Sigma P'
omega = tau * psp
gap = 0.01 - (pi[3] - pi[1])
k = tau * gap / (tau * psp + omega)
mu = [pi[0] + k * sp[0], pi[1] + k * sp[1], pi[2] + k * sp[2], pi[3] + k * sp[3]]
print("Equilibrium CB-SBN spread percent:", f"{(pi[3] - pi[1]) * 100:.4f}")
print("Posterior excess returns percent:", f"{mu[0] * 100:.4f}", f"{mu[1] * 100:.4f}", f"{mu[2] * 100:.4f}", f"{mu[3] * 100:.4f}")
print("Posterior CB-SBN spread percent:", f"{(mu[3] - mu[1]) * 100:.4f}")

# Step 3: maximize mu'w - gamma/2 w'Sw - lt/2 |w - w0|^2 with sum w = 1, 0 <= w <= u,
# by projected gradient; the projection onto the capped simplex finds a shift by bisection.
gam = 2.5
lt = 0.05
# Step size 1/L, with L = gam * (largest eigenvalue of S) + lt from 40 power iterations.
e = [1.0, 1.0, 1.0, 1.0]
for it in range(40):
    y = sv(e)
    nrm = sqrt(y[0] * y[0] + y[1] * y[1] + y[2] * y[2] + y[3] * y[3])
    e = [y[0] / nrm, y[1] / nrm, y[2] / nrm, y[3] / nrm]
y = sv(e)
lmax = e[0] * y[0] + e[1] * y[1] + e[2] * y[2] + e[3] * y[3]
eta = 1 / (gam * lmax + lt)
print("Largest eigenvalue of the shrunk covariance:", f"{lmax:.6f}")

def clip(x, hi):
    return min(max(x, 0.0), hi)

def project(y, u3):
    lo = min(min(y[0], y[1]), min(y[2], y[3])) - 1
    hi = max(max(y[0], y[1]), max(y[2], y[3]))
    for it in range(40):
        mid = (lo + hi) / 2
        tot = clip(y[0] - mid, 1.0) + clip(y[1] - mid, 1.0) + clip(y[2] - mid, 1.0) + clip(y[3] - mid, u3)
        if tot > 1:
            lo = mid
        else:
            hi = mid
    mid = (lo + hi) / 2
    return [clip(y[0] - mid, 1.0), clip(y[1] - mid, 1.0), clip(y[2] - mid, 1.0), clip(y[3] - mid, u3)]

def grad(w):
    s = sv(w)
    return [mu[0] - gam * s[0] - lt * (w[0] - w0[0]), mu[1] - gam * s[1] - lt * (w[1] - w0[1]),
            mu[2] - gam * s[2] - lt * (w[2] - w0[2]), mu[3] - gam * s[3] - lt * (w[3] - w0[3])]

def solve(u3):
    w = project(w0, u3)
    for it in range(60):
        g = grad(w)
        w = project([w[0] + eta * g[0], w[1] + eta * g[1], w[2] + eta * g[2], w[3] + eta * g[3]], u3)
    return w

wf = solve(1.0)
print("Uncapped weights percent:", f"{wf[0] * 100:.2f}", f"{wf[1] * 100:.2f}", f"{wf[2] * 100:.2f}", f"{wf[3] * 100:.2f}")
print("Uncapped CB weight percent:", f"{wf[3] * 100:.2f}")
w = solve(0.095)
print("Capped weights percent:", f"{w[0] * 100:.2f}", f"{w[1] * 100:.2f}", f"{w[2] * 100:.2f}", f"{w[3] * 100:.2f}")
print("Capped equity weight percent:", f"{w[0] * 100:.2f}")

# Step 4: optimality certificate. Uncapped assets share one gradient (the budget multiplier);
# the capped asset's excess gradient is the cap's multiplier.
g = grad(w)
print("Gradients of uncapped assets:", f"{g[0]:.6f}", f"{g[1]:.6f}", f"{g[2]:.6f}")
print("Cap multiplier:", f"{g[3] - g[0]:.6f}")
print("First-order cost of the half-point buffer, bp of objective:", f"{(g[3] - g[0]) * 0.005 * 10000:.4f}")

# Step 5: risk, turnover and the constraint check.
s = sv(w)
var = w[0] * s[0] + w[1] * s[1] + w[2] * s[2] + w[3] * s[3]
print("Portfolio volatility percent:", f"{sqrt(var) * 100:.4f}")
print("Risk shares percent:", f"{w[0] * s[0] / var * 100:.2f}", f"{w[1] * s[1] / var * 100:.2f}", f"{w[2] * s[2] / var * 100:.2f}", f"{w[3] * s[3] / var * 100:.2f}")
print("Equity risk share percent:", f"{w[0] * s[0] / var * 100:.2f}")
print("Turnover percent:", f"{(abs(w[0] - w0[0]) + abs(w[1] - w0[1]) + abs(w[2] - w0[2]) + abs(w[3] - w0[3])) * 100:.2f}")
print("Sum of weights:", f"{w[0] + w[1] + w[2] + w[3]:.6f}")
print("Smallest weight percent:", f"{min(min(w[0], w[1]), min(w[2], w[3])) * 100:.2f}")
print("CB within 10% of NAV:", w[3] <= 0.10)

# Step 6: drift. With CB flat, how far must the rest fall before CB reaches 10% of NAV?
fall = 1 - (w[3] / 0.10 - w[3]) / (1 - w[3])
print("Fall in other assets that lifts CB to 10 percent:", f"{fall * 100:.2f}")
print("CB outperformance of the fund that lifts CB to 10 percent:", f"{(0.10 / w[3] - 1) * 100:.2f}")

# When the model fails: the optimizer runs with gamma = 3.5 while pi was calibrated with delta = 2.5.
# Exact solves instead of projected gradient: CB fixed at its cap, the other three free (active set).
def inv3(a11, a12, a13, a22, a23, a33):
    c11 = a22 * a33 - a23 * a23
    c12 = a23 * a13 - a12 * a33
    c13 = a12 * a23 - a22 * a13
    c22 = a11 * a33 - a13 * a13
    c23 = a12 * a13 - a11 * a23
    c33 = a11 * a22 - a12 * a12
    det = a11 * c11 + a12 * c12 + a13 * c13
    return [det, c11 / det, c12 / det, c13 / det, c22 / det, c23 / det, c33 / det]

def mul(m, x1, x2, x3):
    return [m[1] * x1 + m[2] * x2 + m[3] * x3, m[2] * x1 + m[4] * x2 + m[5] * x3, m[3] * x1 + m[5] * x2 + m[6] * x3]

g2 = 3.5
hi = inv3(g2 * S[0][0] + lt, g2 * S[0][1], g2 * S[0][2], g2 * S[1][1] + lt, g2 * S[1][2], g2 * S[2][2] + lt)
r1 = mul(hi, mu[0] + lt * w0[0] - g2 * S[0][3] * 0.095, mu[1] + lt * w0[1] - g2 * S[1][3] * 0.095, mu[2] + lt * w0[2] - g2 * S[2][3] * 0.095)
r2 = mul(hi, 1.0, 1.0, 1.0)
nu = (r1[0] + r1[1] + r1[2] - (1 - 0.095)) / (r2[0] + r2[1] + r2[2])
wg = [r1[0] - nu * r2[0], r1[1] - nu * r2[1], r1[2] - nu * r2[2], 0.095]
s3 = sv(wg)
gg = [mu[0] - g2 * s3[0] - lt * (wg[0] - w0[0]), mu[1] - g2 * s3[1] - lt * (wg[1] - w0[1]),
      mu[2] - g2 * s3[2] - lt * (wg[2] - w0[2]), mu[3] - g2 * s3[3] - lt * (wg[3] - w0[3])]
print("Gamma 3.5 capped weights percent:", f"{wg[0] * 100:.2f}", f"{wg[1] * 100:.2f}", f"{wg[2] * 100:.2f}", f"{wg[3] * 100:.2f}")
print("Gamma 3.5 capped equity weight percent:", f"{wg[0] * 100:.2f}")
print("Gamma 3.5 capped SBN weight percent:", f"{wg[1] * 100:.2f}")
print("Gamma 3.5 capped gold weight percent:", f"{wg[2] * 100:.2f}")
print("Gamma 3.5 gradients of uncapped assets:", f"{gg[0]:.6f}", f"{gg[1]:.6f}", f"{gg[2]:.6f}")
print("Gamma 3.5 equity gradient:", f"{gg[0]:.6f}")
print("Gamma 3.5 cap multiplier:", f"{gg[3] - gg[0]:.6f}")
# The unit test: no views, no turnover penalty, no cap. With S^-1 pi = delta wref, the budget-constrained
# optimum is (delta/gamma) wref + (1 - delta/gamma) GMV. GMV = S^-1 1 / (1' S^-1 1), by block elimination.
ia = inv3(S[0][0], S[0][1], S[0][2], S[1][1], S[1][2], S[2][2])
u1 = mul(ia, 1.0, 1.0, 1.0)
q1 = mul(ia, S[0][3], S[1][3], S[2][3])
yb = (1 - (S[0][3] * u1[0] + S[1][3] * u1[1] + S[2][3] * u1[2])) / (S[3][3] - (S[0][3] * q1[0] + S[1][3] * q1[1] + S[2][3] * q1[2]))
xg = [u1[0] - yb * q1[0], u1[1] - yb * q1[1], u1[2] - yb * q1[2], yb]
cg = xg[0] + xg[1] + xg[2] + xg[3]
a = delta / g2
ut = [a * wref[0] + (1 - a) * xg[0] / cg, a * wref[1] + (1 - a) * xg[1] / cg, a * wref[2] + (1 - a) * xg[2] / cg, a * wref[3] + (1 - a) * xg[3] / cg]
print("Four-asset GMV CB weight percent:", f"{xg[3] / cg * 100:.2f}")
print("No-view unit test at gamma 3.5, weights percent:", f"{ut[0] * 100:.2f}", f"{ut[1] * 100:.2f}", f"{ut[2] * 100:.2f}", f"{ut[3] * 100:.2f}")
print("No-view unit test at gamma 3.5, equity weight percent:", f"{ut[0] * 100:.2f}")
print("No-view unit test at gamma 3.5, CB weight percent:", f"{ut[3] * 100:.2f}")""",
        "expected": None,
        "task": r"""Build the rebalancing engine in Python on your own computer (numpy, scipy and cvxpy), on returns data you cite with source and dates or on synthetic data from a generator you document with its seed. Start with the worksheet: change the research view to "CB beats SBN by 1.5%" and lower the CB cap to 9.0%. Report the posterior excess returns and spread, the uncapped and capped weights, the cap's multiplier and the first-order cost of the now one-point buffer, the volatility and risk shares, the turnover, and the drift that would lift CB to 10% of NAV. Then build the full engine and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output.

1. **Data and timing.** Every series records its source, frequency and dates, and an automated check shows that each rebalance uses only data dated on or before its rebalancing date.
2. **Risk model.** The covariance is shrunk, the target and intensity are stated and justified (the Ledoit–Wolf formula, or a cross-validated choice), and the condition number before and after shrinkage is reported.
3. **Views.** With no views and no binding bounds, a unit test shows that the optimizer returns the reference weights. Each view records its date, portfolio, expected return and confidence, and the posterior is reported beside the equilibrium.
4. **Constraints and certificates.** Long-only, budget, the single-issuer cap with a stated buffer, and the turnover term are all enforced. Every solution is certified by its KKT conditions to within 1e-6, and the multiplier of each binding constraint is reported with its first-order cost.
5. **Costs.** The cost model and its calibration are stated, the rebalance is cost-aware, and turnover and costs per rebalance are reported, with the backtest rerun at half and double the costs.
6. **Walk-forward evaluation.** The engine, 1/N and long-only minimum variance run on the same dates with the same costs. Sharpe ratio, certainty-equivalent return, turnover and maximum drawdown are reported with bootstrap confidence intervals for the differences.
7. **Compliance monitoring.** The issuer weight is checked daily on drifted weights, the number of days above 10% is reported with and without the buffer, and a written rule says what the fund does when the buffer is crossed.
8. **Tests and README.** Tests cover the reference-weight check, the projection (sum and bounds), the KKT certificate and the timing check, and pass from a clean checkout. The README states the limitations, says how the project treats government securities and other holdings under the single-issuer limit and which rule text supports that treatment, says that the regulatory limit must be checked against the consolidated current rules, and says that nothing in the project is investment advice.""",
        "solution": "With the view at 1.5%, the posterior excess returns are 4.8023%, 0.5888%, 1.4194% and 1.3902%, and the CB–SBN spread is 0.8014%, again halfway between equilibrium (0.1029%) and the view. Without a cap the optimizer holds 43.69%, 30.94%, 8.43% and 16.94%, so the stronger view pushes CB further over the limit. With the 9.0% cap the weights are 45.48%, 35.15%, 10.36% and 9.00%. The cap's multiplier rises to 0.006961, so the one-point buffer costs about 0.006961 × 0.01, or 0.70 basis points of objective a year, to first order. The volatility is 10.6209%, the risk shares are 80.78%, 10.11%, 6.03% and 3.08%, and turnover from the current 45/35/10.2/9.8 is 1.60%. With CB flat, the other sleeves would have to fall by 10.99% to lift it to 10% of NAV, or CB would have to outperform the fund by 11.11%: twice the room the 9.5% cap left. A stronger view raised the multiplier, so the buffer's cost grows exactly when the view leans hardest on the capped asset. A full-marks submission contains a data file with provenance, a notebook with the weights, multipliers, risk shares, costs and walk-forward results for all three strategies with confidence intervals, the daily compliance log with its breach counts, a test suite that runs green, and a README with the limitations. Worked check of criterion 4 for the variant: the three uncapped sleeves share one gradient, and CB's gradient exceeds it by the multiplier, 0.006961 ≥ 0, so the solution is optimal for the stated problem.",
        "questions": [
            ('Project y = (0.50, 0.40, 0.30) onto the set of weights that sum to one, are non-negative and keep the third weight at most 0.20. What is the projection?', '45%, 35%, 20%', '43.3%, 33.3%, 23.3%', '40%, 40%, 20%', 'The projection subtracts one common shift θ and then clips to the bounds. With θ = 0.05 the weights are 0.45, 0.35 and min(0.25, 0.20) = 0.20, which sum to one, so that is the projection. The answer 43.3/33.3/23.3 is the projection without the cap, and 40/40/20 does not subtract a common shift from the first two weights.'),
            ('At the optimum, a binding single-issuer cap has multiplier 0.006, in units of the objective per unit of weight. About how much does raising the cap by half a percentage point add to the objective?', '0.3 basis points', '3 basis points', '0.03 basis points', 'To first order, the gain is the multiplier times the relaxation: 0.006 × 0.005 = 0.00003, or 0.3 basis points. The answer 3 basis points treats half a point as 0.05, and 0.03 basis points treats it as 0.0005. The estimate is first-order, and the true gain is slightly smaller because the multiplier falls as the cap is relaxed.'),
            ("A fund holds one issuer's bonds at 9% of NAV. If those bonds are flat, how far must the rest of the fund fall before the issuer reaches 10% of NAV?", '11.0%', '1.0%', '10.0%', "The issuer's share becomes 0.09/(0.09 + 0.91(1 − x)). Setting it to 0.10 gives 0.91(1 − x) = 0.81, so x = 10.99%. The answer 1.0% is the gap between the weights, not the market move that closes it. The answer 10.0% treats the weight as rising in proportion to the fall."),
            ('A long-only portfolio maximizes a concave objective under a budget constraint. At the optimum, assets strictly between their bounds have gradient −0.002, and one asset held at zero has gradient −0.004. Is the zero holding consistent with optimality?', 'Yes, because its gradient is below the budget multiplier', 'No, because every asset must have the same gradient', 'No, because a zero holding needs a gradient above it', 'In a maximization, the budget multiplier equals the common gradient of the interior assets, −0.002. An asset at its lower bound must have a gradient no higher than that, so that buying it would lower the objective; −0.004 satisfies this. Equal gradients are required only for assets strictly between their bounds, and a gradient above the multiplier would mean the asset should be bought.'),
        ],
        "references": [
            ('Otoritas Jasa Keuangan · POJK 23/POJK.04/2016 on KIK mutual funds', 'https://www.ojk.go.id/id/regulasi/Documents/Pages/POJK-tentang-Reksa-Dana-Berbentuk-Kontrak-Investasi-Kolektif/pojk%2023-2016.pdf'),
            ('Black & Litterman 1992 · Global Portfolio Optimization', 'https://doi.org/10.2469/faj.v48.n5.28'),
            ('DeMiguel, Garlappi & Uppal 2009 · Optimal Versus Naive Diversification: How Inefficient is the 1/N Portfolio Strategy?', 'https://doi.org/10.1093/rfs/hhm075'),
        ],
        "terms": [
            ('Projected gradient', 'An optimization method that takes a gradient step and then maps the result back to the nearest feasible point. With step 1/L on a strongly concave objective it converges at a linear rate.'),
            ('Shadow price', 'The multiplier of a binding constraint: the first-order change in the optimal objective per unit of relaxation. It tells a committee what a limit or a buffer costs.'),
            ('Compliance buffer', 'A portfolio limit set below a legal limit so that market moves and redemptions between rebalances do not push a holding over the legal limit.'),
        ],
    },
]

APPLICATIONS = [
    ('31.1', 'household', "Rani's long-term savings and next month's rent should not sit in the same risky assets. A mean–variance frontier can organize the long-term sleeve, but its inputs are estimates and the rent money stays outside the optimization.", 'For the long-term sleeve only, assume a fictional equity fund with expected return 9% and volatility 20%, a bond fund with 6% and 7%, a correlation of 0.1, and a deposit paying 3%. Find the tangency mix of the two funds, its Sharpe ratio, and the split between the tangency mix and the deposit that gives 5% volatility.', 'With Σ having variances 0.04 and 0.0049 and covariance 0.0014, Σ⁻¹(μ − r) is proportional to (0.000252, 0.001116), so the tangency mix is 18.42% equity and 81.58% bonds, with mean 6.553%, volatility 7.099% and Sharpe ratio 0.5005. For 5% volatility, hold 5/7.099 = 70.44% in the mix and 29.56% in the deposit, for an expected return of 3% + 0.7044 × 3.553% = 5.50%. The limitation: lowering the equity estimate from 9% to 8% moves the tangency mix to 15.23% equity, and none of these figures says how much volatility Rani can tolerate or when she will need the money; the horizon and the separate rent reserve come first.'),
    ('31.2', 'factors', "Kenneth French's documentation defines how the market, size and value factors are built. A desk that turns a factor-based belief into a Black–Litterman view must state what the factor is, and these U.S. research factors are not a substitute for an Indonesian market model.", "Cedar's analyst splits a fictional IDX equity sleeve into value and growth halves: volatilities 22% and 24%, correlation 0.8, benchmark 50/50, δ = 1.5 and τ = 0.05. The view, built from reading the factor definitions, is that value will beat growth by 2 points, at 50% confidence. Compute π, the disagreement and the posterior weights.", "Σw_ref = (0.04532, 0.04992), so π = (6.798%, 7.488%) and Pπ = −0.69 points; the disagreement is 2 − (−0.69) = 2.69 points. With PΣPᵀ = 0.0484 + 0.0576 − 2 × 0.04224 = 0.02152 and Ω = τPΣPᵀ, the tilt is (1/1.5) × 0.0269/(2 × 0.02152) = 0.4167, so the weights become 91.67% value and 8.33% growth. The posterior spread is 0.655 points, halfway between −0.69 and 2. The limitation: the two halves are so correlated that a modest view produces an extreme tilt, and the view's evidence describes U.S. factor portfolios, so its relevance to IDX stocks has to be shown, not assumed."),
    ('31.3', 'ldi', 'Risk parity reaches useful return levels only with leverage on low-volatility assets. The Bank of England describes how leveraged LDI funds faced collateral demands in 2022 and sold gilts under pressure, until a temporary purchase facility was set up.', "Cedar levers its ERC portfolio (20.17% equities, 55.28% bonds, 24.55% gold) 1.5937 times through a derivatives overlay, so the overlay adds 59.37% of NAV in the same proportions, and it holds a cash buffer of 2% of NAV. In a fictional stress, equities fall 10%, bonds fall 8% and gold rises 2%. Compute the portfolio return, the overlay's cash call and the shortfall.", 'The unlevered return is 0.2017 × (−10%) + 0.5528 × (−8%) + 0.2455 × 2% = −5.95%. The overlay of 0.5937 times NAV loses 0.5937 × 5.95% = 3.53% of NAV, which must be paid in cash, so the 2% buffer leaves a shortfall of 1.53% of NAV. The fund must sell assets in a falling market to meet it, and the total loss on NAV is 1.5937 × 5.95% = 9.48%. The limitation: the shock sizes here are invented, and the ERC weights came from a calm-period covariance matrix. As the LDI episode shows, forced sales by many holders of the same leveraged position can move prices further, which no single-fund calculation captures.'),
    ('31.4', 'factors', "A minimum-variance fund concentrates in low-beta, low-volatility holdings, so its lower risk may be mostly a lower market exposure. Kenneth French's factor documentation lets a desk ask whether a fund's returns reflect common exposures, and these U.S. research factors are not a substitute for an Indonesian market model.", "A fictional long-only minimum-variance IDX equity fund has annual volatility 11% and a market beta of 0.62, while its market index has volatility 16%. Over a fictional year the market's excess return was 6% and the fund's 4.5%. Split the fund's volatility into market and residual parts, and compute its CAPM alpha for the year.", "The market part of the volatility is 0.62 × 16% = 9.92%, so the residual volatility is √(0.11² − 0.0992²) = 4.75%, and the market explains 0.0992²/0.11² = 81% of the variance. The CAPM alpha is 4.5% − 0.62 × 6% = 0.78% for the year. The limitation: one year of alpha is noise next to a 4.75% residual volatility, and a single market factor cannot tell low-beta exposure from size, value or sector tilts. French's definitions describe U.S. portfolios, so an Indonesian version of each factor has to be built and validated before it is used."),
    ('31.5', 'ltcm', "The President's Working Group report on Long-Term Capital Management focuses on excessive leverage, on counterparties who extended credit without enough information, and on positions that looked diversified but moved together when liquidity disappeared. Kelly sizing turns a low volatility and an assumed independence directly into leverage.", 'A fictional relative-value desk runs two spread trades, each with expected excess return 1% a year and volatility 2%, which it believes are uncorrelated. Compute the Kelly fractions, the believed growth rate, and the true growth rate and volatility if the two trades are in fact correlated 0.8. Compare with the Kelly fractions for the true correlation.', "Believing ρ = 0, each Kelly fraction is 0.01/0.0004 = 25, a total exposure of 50 times capital, with a believed excess growth of ½ × 2 × 0.25 = 25% a year. With ρ = 0.8 the variance of the position is 0.0004 × (625 + 625 + 2 × 0.8 × 625) = 0.9, so the true excess growth is 50 × 1% − 0.45 = 5% with a log-wealth volatility of 94.9%. The true Kelly fractions are 0.01/(0.0004 × 1.8) = 13.89 each, for 13.9% excess growth. The limitation: even the corrected figures assume continuous rebalancing, lognormal returns and borrowing that is always available. The report's concern is leverage extended by counterparties without enough information, on positions that moved together when liquidity disappeared, and this calculation captures neither."),
    ('31.6', 'idx_matching', 'IDX matches regular-market orders by price and then time priority, trades shares in round lots of 100 and sets a price fraction (tick) by price band, from IDR 1 below IDR 200 up to IDR 25 at IDR 5,000 and above. A one-tick spread is therefore a proportional cost that depends heavily on the share price.', "A fictional low-priced IDX stock quotes a bid of IDR 150 and an ask of IDR 151, and a fictional high-priced one quotes IDR 8,000 and IDR 8,025, both one tick apart. Treat half the spread, measured against the mid price, as the proportional cost κ. For each stock, compute κ and the half-width of the one-period no-trade band for a sleeve with annual volatility 20% and γ = 4, assuming the sleeve is rebalanced once a year. Then compute how many lots IDR 250 million buys at the high-priced stock's ask.", "For the low-priced stock the mid is IDR 150.5 and half the spread is IDR 0.5, so κ = 0.5/150.5 = 0.332%. For the high-priced one the mid is IDR 8,012.5 and κ = 12.5/8,012.5 = 0.156%. With an annual variance and a cost paid per trade, κ/(γσ²) is the band for a one-year rebalance period. With γσ² = 0.16, the band half-widths are 0.332%/0.16 = 2.08 points and 0.156%/0.16 = 0.98 points, so the low-priced stock's band is more than twice as wide. At IDR 8,025 a lot of 100 shares costs IDR 802,500, so IDR 250 million buys 311 lots (IDR 249.58 million), and the residual stays in cash. The limitation: a quoted one-tick spread is a best case, larger orders exhaust the displayed depth and pay impact, and orders outside the auto-rejection range are rejected on entry. The tick bands here are as IDX publishes them, and the current regulation should be checked before relying on them."),
    ('31.7', 'forecasting', "The statsmodels forecasting examples update forecasts as new observations arrive and evaluate them out of sample, and a good fit to past data is only one input to an operational forecast. A robust allocation needs the uncertainty of the forecast mean, which is a different number from the width of a forecast's prediction interval.", "A fictional research analyst forecasts an expected excess return of 6% a year for Cedar's equity sleeve, which has volatility 20%, and the allocation uses γ = 4. The model reports a standard error of 3% for the forecast mean. A colleague proposes using the forecast's prediction standard deviation instead, √(0.20² + 0.03²). Compute the nominal weight and the robust weights with κ = 1 under each choice.", "The nominal weight is 0.06/(4 × 0.04) = 37.5%. With the 3% standard error, the worst-case mean is 3% and the robust weight is 0.03/0.16 = 18.75%. The prediction standard deviation is √0.0409 = 20.22%, which makes the worst-case mean 6% − 20.22% < 0, so the robust weight is zero. The prediction interval includes next year's return noise, which the risk term γσ² already charges, so using it double-counts risk. The limitation: the 3% standard error is itself a model output that assumes a correctly specified model, so rolling out-of-sample evaluation is still needed to check whether forecast errors are as small as the model claims."),
    ('31.8', 'vol_feb2018', 'The BIS account of 5 February 2018 describes leveraged and inverse volatility exchange-traded products that rebalance daily in VIX futures near the close and bought heavily into a rising market. The constant-proportion trade L(L − 1)(R − r)W, which over one day is close to L(L − 1)RW, is positive after a rise whenever L > 1 or L < 0.', "Two fictional products start a day with net assets of 100 each: an inverse product (L = −1) and a 2× product (L = 2) on the same VIX futures index. The index rises 50% during the day. Compute each product's net assets at the close and the futures trade each must make to restore its target exposure.", "The inverse product loses 50% and ends with net assets of 50. Its short exposure has grown to 150 against a target of 50, so it buys back 100, which matches L(L − 1)RW = (−1)(−2)(0.5)(100), with the day's interest ignored. The 2× product gains 100 and ends with 200. Its exposure is 300 against a target of 400, so it buys 100, matching 2 × 1 × 0.5 × 100. Together the two products buy 200 of futures, as much as their combined starting net assets, into a market that has already risen. The limitation: the arithmetic shows the direction and size of the rule's demand, but the actual flows on that day depended on product sizes, index methodology, timing and the liquidity available, which the BIS account, not this calculation, describes."),
    ('31.9', 'fund_limits', "POJK 23/POJK.04/2016 Article 6(1)(d) bars a KIK mutual fund's manager from letting the fund hold securities issued by one party worth more than 10% of NAV at any time. An optimizer that ignores the rule can produce a portfolio the fund is not allowed to hold, and one that meets it only on rebalancing days can still breach it between them.", "A fictional KIK fund has a NAV of Rp 500 billion and holds Rp 48 billion of one issuer's bonds. Investors redeem Rp 30 billion. Compute the issuer's share of NAV if the redemption is paid entirely by selling other holdings, the largest redemption that could be paid that way without exceeding 10%, and how much of the issuer's bonds must be sold to pay the Rp 30 billion pro rata.", "The issuer starts at 48/500 = 9.6% of NAV. Paying Rp 30 billion from other holdings leaves NAV at Rp 470 billion and the issuer at 48/470 = 10.21%, above the limit without any purchase. NAV may fall no lower than 48/0.10 = Rp 480 billion, so only Rp 20 billion can be paid from other holdings. Paying pro rata keeps the issuer at 9.6% and requires selling 9.6% × 30 = Rp 2.88 billion of its bonds. The limitation: this lesson cites only the 10% limit and the separate 5%-of-paid-up-capital limit, not any provision on breaches caused by redemptions or price moves or on how quickly they must be corrected. The consolidated current rules must be checked, and selling a single issuer's bonds quickly may itself be costly."),
]
