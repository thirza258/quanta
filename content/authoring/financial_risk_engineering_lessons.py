"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 39.1-39.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_financial_risk_engineering.py."""

LESSONS = [
    {
        "id": '39.1',
        "part": 1,
        "title": 'Counterparty exposure: EE, PFE, EPE and netting sets',
        "objective": 'Derive the closed-form expected exposure of a driftless trade, compute EE, PFE and EPE profiles on a stated grid, and measure what an enforceable netting set saves.',
        "principle": r"""Lesson 28.1 priced options, and Lesson 30.6 turned a credit spread into a default probability. Counterparty credit risk joins the two: a derivative can become a loan of random size. This lesson builds the exposure side; Lesson 39.2 adds the default side and prices the loss.

**Exposure.** Let $V(t)$ be the value to us, the Cedar desk, of all trades with one counterparty at time $t$, positive when the counterparty owes us, and let $C(t)$ be the collateral we hold. If the counterparty defaults at $t$, we lose the replacement cost of the trades less the collateral, so the exposure is
$$E(t)=\max\big(V(t)-C(t),\,0\big).$$
When $V(t)<0$ we owe the counterparty, and its default does not cancel our obligation, so exposure is one-sided. Lesson 39.2 uses the mirror image, the negative exposure, for DVA. Without collateral the current exposure is $\max(V(0),0)$; the risk lies in how $V$ moves before a default.

**Profiles.** Exposure is summarized at each future date $t$ by:
- the **expected exposure** $EE(t)=\mathbb{E}[E(t)]$;
- the **potential future exposure** $PFE_q(t)$, the $q$-quantile of $E(t)$, usually at 95% or 99%;
- the **expected positive exposure** $EPE=\frac{1}{T}\int_0^T EE(t)\,dt$, a time average over the life $T$ (capital rules average over the first year instead);
- the **effective EE**, the running maximum $\max_{s\le t}EE(s)$, and the **effective EPE**, its average over the first year.

In the Basel Framework's counterparty chapters (CRE50 to CRE53), the internal models method of CRE53 builds capital on effective EPE. The standardised approach of CRE52 also uses the label "PFE", but there it is a regulatory add-on times a multiplier, not a quantile, so the two must not be confused. The effective versions exist because of rollover: they stop a maturing short-dated trade, which will probably be replaced, from making exposure look as if it were falling.

**A closed form under stated assumptions.** Assume that the value is driftless and normal, $V(t)=V+\sigma W(t)$, with $W$ a standard Brownian motion and $\sigma$ an annual value volatility in currency units. Assume also no cash flows, amortisation or jumps before maturity (a bullet profile), and no collateral. Then $V(t)\sim N(V,s^2)$ with $s=\sigma\sqrt{t}$. Writing $d=V/s$ and substituting $V(t)=V+sz$,
$$EE(t)=\int_{-d}^{\infty}(V+s z)\,\varphi(z)\,dz=V\,\Phi(d)+s\,\varphi(d),$$
because $\int_{-d}^{\infty}\varphi(z)\,dz=\Phi(d)$ and $\int_{-d}^{\infty}z\,\varphi(z)\,dz=\varphi(d)$. With zero rates, this is the Bachelier (normal-model) price of a call on the trade value struck at zero: exposure behaves like an option on the trade value. Two corollaries follow.
- The negative exposure is $ENE(t)=\mathbb{E}[\max(-V(t),0)]=s\,\varphi(d)-V\,\Phi(-d)$, so $EE(t)-ENE(t)=V$ at every date. This is put–call parity for exposure.
- Because $\max(\cdot,0)$ is increasing, the quantile of $E(t)$ is the positive part of the quantile of $V(t)$: $PFE_q(t)=\max(V+z_q\,s,\,0)$, with $z_{0.95}=1.644854$.

For $V>0$, $EE(t)$ starts at $V$ and rises with $t$, eventually like $\sqrt{t}$. A bullet trade's exposure therefore rises until maturity and drops to zero after it.

**Netting sets.** A netting agreement lets the surviving party offset all trades under it on default and claim only the net amount. The netting-set exposure is then $E_N(t)=\max\big(\sum_j V_j(t)-C(t),\,0\big)$. Since $\max(a+b,0)\le\max(a,0)+\max(b,0)$, netting can only lower exposure. Suppose the trade values are jointly normal with volatilities $\sigma_j$ and correlations $\rho_{jk}$. Then the net value is normal with mean $\sum_j V_j$ and volatility $\sigma_N=\sqrt{\sum_{j,k}\rho_{jk}\sigma_j\sigma_k}$, and the same closed form applies to it. Negative correlation, offsetting current values, or both make the benefit large. Separate netting sets with one counterparty do not offset: the counterparty's exposure is the sum of its netting-set exposures, path by path.

**Evidence.** Every number in this lesson comes from a theoretical model, driftless normal trade values, applied to synthetic trades; none is calibrated or historical.""",
        "case": r"""The Cedar derivatives desk faces **Alder Bank** (credit spread 100 bp) under one netting agreement with no collateral. Amounts are in USD million. Trade A1 is worth $V=2$ to Cedar today with annual value volatility $\sigma=4$. Trade A2 is worth $-1.5$ with $\sigma=3$, and the two values have correlation $-0.6$. Both are three-year bullet trades.

**Step 1: the expected exposure of A1.** At $t=1$, $s=4$ and $d=2/4=0.5$, so
$$EE(1)=2\,\Phi(0.5)+4\,\varphi(0.5)=2(0.69146)+4(0.35207)=2.7912.$$
At $t=2$, $s=4\sqrt2=5.6569$ and $d=0.3536$, giving $EE(2)=3.3964$. At $t=3$, $s=6.9282$ and $d=0.2887$, giving $EE(3)=3.8783$. The profile rises because the dispersion term $s\,\varphi(d)$ grows faster than the term $V\,\Phi(d)$ shrinks.

**Step 2: the potential future exposure.** With $z_{0.95}=1.644854$, $PFE(1)=2+1.644854\times4=8.5794$. At years 2 and 3 it is 11.3047 and 13.3959. The 95% PFE is three to four times the EE: the tail, not the mean, sets credit limits.

**Step 3: EPE depends on the grid.** The average of the three year-end values is $(2.7912+3.3964+3.8783)/3=3.3553$. On a monthly grid, the average of 36 values is 3.0730, and the time integral, by the trapezoid rule over 360 steps starting from $EE(0)=2$, gives 3.0468. The annual grid samples EE only at year ends, where a rising profile is highest, so it sits 10.1% above the integral. The effective EPE on the monthly grid over the first year is 2.4211; because this EE never falls, the effective EE equals the EE.

**Step 4: netting A1 with A2.** The net value today is $V_N=2-1.5=0.50$, and its volatility is
$$\sigma_N=\sqrt{4^2+3^2+2(-0.6)(4)(3)}=\sqrt{10.6}=3.2558.$$
At $t=1$, $d=0.5/3.2558$, and the net EE is 1.5641. Without netting, Cedar would face the sum of the two trades' own exposures: A2 alone has $EE(1)=-1.5\,\Phi(-0.5)+3\,\varphi(0.5)=0.5934$, so the gross figure is $EE_{\text{gross}}(1)=2.7912+0.5934=3.3846$. The netting benefit at year 1 is 1.8204, or 53.8% of the gross exposure. Over the three years, the annual-grid EPE falls from 4.3718 gross to 2.0568 net. The net 95% PFE at year 1 is $PFE_N(1)=0.5+1.644854\times3.2558=5.8553$, against 8.5794 for A1 alone. Two features drive the benefit: A2's negative value offsets A1's today, and the negative correlation offsets their moves.

**Step 5: the Risk Lab's netting check.** The Risk Lab documents a hand-checked set of trades worth +100, −40 and +30. Without netting the exposure is 130; with netting it is 90. Without netting, Cedar would claim 130 and still owe the 40 in full; with enforceable netting, the 40 it owes offsets the claim.""",
        "workflow": r"""**Tools.** A production exposure engine simulates risk factors, reprices every trade on every path and date, and aggregates by netting set. For values that are directly simulated, numpy is enough. The recipe below simulates A1 and A2 on a monthly grid and checks the net profile against the closed form:

```python
import numpy as np
from scipy.stats import norm

V = np.array([2.0, -1.5])            # today's values, USD million
sig = np.array([4.0, 3.0])           # annual value volatilities
corr = np.array([[1.0, -0.6], [-0.6, 1.0]])
t = np.arange(1, 37) / 12            # monthly grid to 3 years
rng = np.random.default_rng(7)
L = np.linalg.cholesky(corr)
dW = rng.standard_normal((20000, t.size, 2)) @ L.T * np.sqrt(1 / 12)
W = np.cumsum(dW, axis=1)
vals = V + sig * W                   # shape (paths, dates, trades)
net = np.maximum(vals.sum(axis=2), 0.0)
gross = np.maximum(vals, 0.0).sum(axis=2)
ee_net, ee_gross = net.mean(axis=0), gross.mean(axis=0)
pfe_net = np.quantile(net, 0.95, axis=0)
s = np.sqrt(sig @ corr @ sig) * np.sqrt(t)
closed = 0.5 * norm.cdf(0.5 / s) + s * norm.pdf(0.5 / s)
se = net[:, 11].std(ddof=1) / np.sqrt(net.shape[0])
print(ee_net[11], closed[11], se)    # about 1.556 against 1.5641, standard error 0.015
```

Real books need repricing functions on each path: QuantLib pricers inside a scenario loop, or a vectorized pricer per product, with a calibrated risk-factor model in place of the stated volatilities used here.

**The Risk Lab.** Quanta's Risk Lab computes the same profiles in the `counterparty` section of a risk report. Enter A1 as a three-year `bullet` trade with value 2 and volatility 4. For the netting case, put A2 on a second factor and set `factor_correlation` to −0.6, because it defaults to 0. Two differences from the worksheet are expected. First, the lab averages EE on its own grid (12 steps a year by default, excluding $t=0$), so its EPE should be compared with the monthly 3.0730, not the annual 3.3553. Second, its 2,000 default paths carry simulation error: the standard deviation of A1's exposure at year 1 is about 2.98, so the standard error of $EE(1)$ is about 0.07.

**Diagnostics.**
- Reproduce the closed form on single uncollateralized trades before trusting the engine on a netting set, and report the gap in standard errors.
- Check that $EE(t)-ENE(t)$, without collateral, equals the paths' mean value, which is $V$ within simulation error. A gap far outside that error points to a sign or aggregation error.
- Check that the netting benefit is never negative, and that counterparty exposure sums netting sets path by path, not by adding their quantiles.
- State the PFE quantile rule (interpolated, or the $k$-th largest of $n$ paths) and rerun with more paths until the quantile is stable.
- Recompute EPE on a finer grid. If it moves by more than the simulation error, the grid is part of the answer.

**When the model fails.** Two failures in this example are larger than any simulation error. First, netting must be legally enforceable against this counterparty in its jurisdiction and its insolvency regime. If it is not, Cedar's year-1 exposure is the gross 3.3846, not 1.5641, more than twice as large, and the annual-grid EPE is 4.3718 instead of 2.0568. A netting assumption that fails in a default is worse than no assumption, because limits and capital were sized on the smaller number. Second, the profile must match the trade. Suppose A1 actually amortises linearly to zero over three years. Its EE is then 1.8608 at year 1, 1.1321 at year 2 and zero at maturity, and its annual-grid EPE is 0.9976 rather than the bullet model's 3.3553. A coupon swap, whose remaining payments shrink as it ages, has a hump-shaped profile that a bullet model with no cash flows does not see. Normal values also have thin tails, so a trade with jump risk can have a 99% PFE far above the normal model's $V+2.326\,s$.

**What to report.** State the grid, the measure (risk-neutral for pricing, real-world for limits), the PFE quantile and its estimator, the number of paths with standard errors, and the netting and collateral terms assumed for each netting set. Say which sets rest on a legal opinion on netting enforceability.""",
        "formula": 'E(t)=\\max\\big(V(t)-C(t),0\\big),\\qquad EE(t)=V\\,\\Phi(d)+\\sigma\\sqrt{t}\\,\\varphi(d),\\quad d=\\frac{V}{\\sigma\\sqrt{t}},\\qquad PFE_q(t)=\\max\\big(V+z_q\\sigma\\sqrt{t},0\\big),\\qquad \\sigma_N=\\sqrt{\\textstyle\\sum_{j,k}\\rho_{jk}\\sigma_j\\sigma_k}',
        "language": 'python',
        "code": r"""from math import sqrt, exp

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

# Expected exposure of a driftless normal value: E[max(V + s Z, 0)], s = sigma sqrt(t).
def ee(v, s, t):
    sd = s * sqrt(t)
    d = v / sd
    return v * Phi(d) + sd * dens(d)

# 95% PFE: the quantile of max(V(t), 0) is max of the value quantile and 0.
def pfe(v, s, t, z):
    return max(v + z * s * sqrt(t), 0.0)

z95 = 1.644854
v1 = 2.0
s1 = 4.0
v2 = -1.5
s2 = 3.0
rho = -0.6

e1 = ee(v1, s1, 1.0)
e2 = ee(v1, s1, 2.0)
e3 = ee(v1, s1, 3.0)
print("A1 EE year 1:", f"{e1:.4f}")
print("A1 EE year 2:", f"{e2:.4f}")
print("A1 EE year 3:", f"{e3:.4f}")
print("A1 PFE 95 year 1:", f"{pfe(v1, s1, 1.0, z95):.4f}")
print("A1 PFE 95 year 2:", f"{pfe(v1, s1, 2.0, z95):.4f}")
print("A1 PFE 95 year 3:", f"{pfe(v1, s1, 3.0, z95):.4f}")

# EPE is a time average, so it depends on the grid.
print("A1 EPE, annual grid:", f"{(e1 + e2 + e3) / 3:.4f}")
total = 0.0
for i in range(1, 37):
    total += ee(v1, s1, i / 12)
print("A1 EPE, monthly grid:", f"{total / 36:.4f}")
area = 0.5 * (max(v1, 0.0) + e3)
for i in range(1, 360):
    area += ee(v1, s1, i / 120)
epe_int = area / 120 / 3
print("A1 EPE, time integral:", f"{epe_int:.4f}")
print("Annual-grid EPE above the integral, percent:", f"{((e1 + e2 + e3) / 3 / epe_int - 1) * 100:.1f}")
running = 0.0
eff = 0.0
for i in range(1, 13):
    running = max(running, ee(v1, s1, i / 12))
    eff += running
print("A1 effective EPE, first year monthly:", f"{eff / 12:.4f}")

# Netting set A1 + A2: jointly normal values, so the net value is normal too.
s_net = sqrt(s1 * s1 + s2 * s2 + 2 * rho * s1 * s2)
v_net = v1 + v2
print("Net value today:", f"{v_net:.2f}")
print("Net value volatility:", f"{s_net:.4f}")
g1 = ee(v1, s1, 1.0) + ee(v2, s2, 1.0)
g2 = ee(v1, s1, 2.0) + ee(v2, s2, 2.0)
g3 = ee(v1, s1, 3.0) + ee(v2, s2, 3.0)
n1 = ee(v_net, s_net, 1.0)
n2 = ee(v_net, s_net, 2.0)
n3 = ee(v_net, s_net, 3.0)
print("A2 EE year 1:", f"{ee(v2, s2, 1.0):.4f}")
print("Gross EE year 1 (no netting):", f"{g1:.4f}")
print("Net EE year 1:", f"{n1:.4f}")
print("Netting benefit year 1:", f"{g1 - n1:.4f}")
print("Netting benefit year 1 percent:", f"{(g1 - n1) / g1 * 100:.1f}")
print("Gross EPE, annual grid:", f"{(g1 + g2 + g3) / 3:.4f}")
print("Net EPE, annual grid:", f"{(n1 + n2 + n3) / 3:.4f}")
print("Net PFE 95 year 1:", f"{pfe(v_net, s_net, 1.0, z95):.4f}")

# The Risk Lab's hand-checked example: trades of +100, -40 and +30.
print("Lab example, gross exposure:", max(100, 0) + max(-40, 0) + max(30, 0))
print("Lab example, net exposure:", max(100 - 40 + 30, 0))

# Failure checks: a bullet profile applied to an amortising trade.
a1 = (3 - 1) / 3 * e1
a2 = (3 - 2) / 3 * e2
print("A1 amortising EE year 1:", f"{a1:.4f}")
print("A1 amortising EE year 2:", f"{a2:.4f}")
print("A1 amortising EPE, annual grid:", f"{(a1 + a2 + 0.0) / 3:.4f}")""",
        "expected": None,
        "task": "Cedar adds a second trade with Cemara Pension under the same netting agreement, with no collateral. C1 is worth −1 to Cedar with annual value volatility 5; the new trade C2 is worth 1.8 with volatility 2.5; their values have correlation +0.3; both are three-year bullet trades (USD million, driftless normal values). (a) Compute the EE of C1 and of C2 at years 1, 2 and 3, and C1's 95% PFE at the same dates (z = 1.644854). (b) Compute the net value volatility and the netted EE at years 1 to 3. (c) Compute the gross and net EPE on the annual grid and the year-1 netting benefit in amount and percent. (d) Explain why the netting benefit is so much smaller than Alder's 53.8%, and compute the year-1 net EE had the correlation been −0.6.",
        "solution": "(a) C1 has d = −1/(5√t) = −0.2, −0.1414 and −0.1155, so EE = 1.5345, 2.3491 and 2.9779; its PFE = max(−1 + 1.644854 × 5√t, 0) = 7.2243, 10.6309 and 13.2449. Even a trade Cedar owes on becomes a sizable exposure within a year. C2 has EE = 2.1453, 2.4894 and 2.7746. (b) The net value is 0.8 and σ_N = √(25 + 6.25 + 2 × 0.3 × 5 × 2.5) = √38.75 = 6.2249, so the netted EE is 2.9039, 3.9265 and 4.7132. (c) The gross EE is 3.6797, 4.8385 and 5.7526, so the annual-grid EPE is 4.7569 gross and 3.8479 net. The year-1 benefit is 3.6797 − 2.9039 = 0.7759, or 21.1%. (d) The two values are positively correlated, so their moves rarely offset; the benefit comes mostly from C1's negative value today offsetting C2's positive value, and that offset is small relative to the volatilities. At correlation −0.6, σ_N = √(31.25 − 15) = √16.25 = 4.0311 and the year-1 net EE would be 2.0398. The annual grid also overstates the time-average EPE, because it samples a rising profile at its year-end highs.",
        "questions": [
            ('An uncollateralized trade is worth V = 1 to you today (USD million; positive means the counterparty owes you). Its value is driftless and normal with annual volatility σ = 2. What is its expected exposure at one year?', '1.40', '1.00', '1.80', "With d = V/(σ√t) = 0.5, EE = 1 × Φ(0.5) + 2 × φ(0.5) = 0.6915 + 0.7041 = 1.3956. The figure 1.00 is today's current exposure, which ignores how the value can move. The figure 1.80 is V + σφ(0) = 1 + 0.80, which treats the trade as if it were at the money (d = 0) and then adds the whole value on top."),
            ('Two trades with one counterparty, under an enforceable netting agreement, are driven by the same factor in opposite directions: one is worth 3 + 2W(t) and the other −3 − 2W(t). What is the expected exposure of the netting set at any future date?', 'Zero: the two values cancel on every path', 'Three: EE(+3) − EE(−3), by put–call parity', "Half the sum of the two trades' own EEs", 'The net value is (3 + 2W) + (−3 − 2W) = 0 on every path, so the netting-set exposure max(0, 0) is zero at every date. The figure of three is a true identity, EE(3) − EE(−3) = EE(3) − ENE(3) = 3, but it describes a difference of standalone exposures, not the exposure of the net value. Without netting, the gross exposure would be the full sum of the two standalone EEs, not half of it.'),
            ("A netting set's expected exposure on a quarterly grid over the first year is 1.0, 1.4, 1.2 and 1.1 (USD million). What is its effective EPE over that year?", '1.30', '1.18', '1.40', 'Effective EE is the running maximum of EE: 1.0, 1.4, 1.4 and 1.4. Its average over the year is 5.2/4 = 1.30. The figure 1.18 (1.175) is the plain EPE, the average of EE itself, which lets the dip after the peak lower the measure. The figure 1.40 is the peak effective EE, not an average.'),
            ('A trade is worth −2 to you today: you owe the counterparty. Its value is driftless and normal with annual volatility 5. Using z = 1.6449, what is its 95% potential future exposure at one year?', '6.22', '8.22', '10.22', "PFE = max(V + zσ√t, 0) = max(−2 + 1.6449 × 5, 0) = max(6.22, 0) = 6.22. The figure 8.22 ignores today's negative value, and 10.22 adds the size of the debt instead of subtracting it. A trade you owe on today can still become a large exposure."),
        ],
        "references": [
            ('Basel Committee on Banking Supervision · Basel Framework, CRE: counterparty credit risk chapters CRE50 to CRE53', 'https://www.bis.org/committees/bcbs/basel-framework/standard/cre'),
            ('Gibson 2005 · Measuring counterparty credit exposure to a margined counterparty (FEDS 2005-50)', 'https://www.federalreserve.gov/econres/feds/measuring-counterparty-credit-exposure-to-a-margined-counterparty.htm'),
            ('Canabarro 2023 · Counterparty credit risk, in Validation of Risk Management Models for Financial Institutions', 'https://doi.org/10.1017/9781108608602.009'),
        ],
        "terms": [
            ('Expected exposure (EE)', 'The average, over all scenarios, of what a counterparty would owe you at a future date if it defaulted then, counting negative values as zero.'),
            ('Potential future exposure (PFE)', 'A high quantile, such as 95%, of the future exposure at a date; it answers how large the exposure could plausibly become, and is used for credit limits.'),
            ('Netting set', 'The trades covered by one legally enforceable netting agreement; on default only their net value is claimed or owed.'),
        ],
    },
    {
        "id": '39.2',
        "part": 1,
        "title": 'Credit and debit valuation adjustments: CVA, DVA and the time grid',
        "objective": 'Derive CVA and DVA as discounted expected losses, compute them from exposure profiles and spread-implied default probabilities, and explain the grid, first-to-default and own-credit effects.',
        "principle": r"""Lesson 39.1 built exposure profiles, and Lesson 30.6 turned spreads into default probabilities. The credit valuation adjustment (CVA) combines them into a price.

**CVA as a discounted expected loss.** Let $\tau$ be the counterparty's default time, $R$ its recovery rate, $D(t)$ the stochastic discount factor and $E(t)$ the exposure of Lesson 39.1. If the counterparty defaults at $\tau\le T$, Cedar loses $(1-R)\,E(\tau)$. Under a risk-neutral measure $Q$ the price of that loss is
$$\text{CVA}=(1-R)\,\mathbb{E}^{Q}\big[\mathbf{1}\{\tau\le T\}\,D(\tau)\,E(\tau)\big].$$
Two assumptions make it computable. First, rates are deterministic, so $D(t)=DF(t)=e^{-rt}$. Second, default is independent of exposure: knowing that the counterparty defaults at $t$ does not change the distribution of $E(t)$. Conditioning on $\tau=t$ then gives
$$\text{CVA}=(1-R)\int_0^T EE(t)\,DF(t)\,dPD(t),\qquad PD(t)=Q(\tau\le t),$$
with $EE$ the risk-neutral expected exposure. Recovery is taken as a known fraction. The independence assumption is the one wrong-way risk breaks (Lesson 39.5).

**Discretisation.** On a grid $t_1<\dots<t_n$ the integral becomes
$$\text{CVA}\approx(1-R)\sum_i EE(t_i)\,\big[PD(t_i)-PD(t_{i-1})\big]\,DF(t_i).$$
The sum samples exposure at the end of each interval. A default in $(t_{i-1},t_i]$ happens on average before $t_i$, when a rising exposure is lower, so the end-point sum overstates the integral. The error shrinks as the step shrinks, and sampling at midpoints reduces it further.

**Default probabilities from spreads.** With a flat hazard rate $\lambda$, $PD(t)=1-e^{-\lambda t}$, and the credit triangle of Lesson 30.6 gives $\lambda=s/(1-R)$ for a spread $s$. Jarrow and Turnbull (1995) priced credit-risky claims in this way, with default as the first jump of a hazard process. These probabilities are risk-neutral. Spreads also price the premium investors demand for bearing default risk, so the implied probabilities are typically higher than historical default frequencies. That is right for a price, and wrong for a forecast of losses.

**DVA.** Cedar can default too. When it owes the counterparty, the negative exposure is $NE(t)=\max(C(t)-V(t),0)$, and its mean is $ENE(t)$. If Cedar defaults, the counterparty loses $(1-R_{\text{own}})\,NE$. The counterparty's CVA on Cedar is therefore Cedar's debit valuation adjustment:
$$\text{DVA}=(1-R_{\text{own}})\int_0^T ENE(t)\,DF(t)\,dPD_{\text{own}}(t).$$
Including both default risks, the trades are worth $V-\text{CVA}+\text{DVA}$ to Cedar. Duffie and Huang (1996) valued swaps when both parties can default, discounting at a rate that switches with which party is in the money; the bilateral adjustment applies the same idea to an exposure profile. In the driftless model, $EE(t)-ENE(t)=V$, so the two profiles are tied together.

**First to default.** The two integrals each count a default even in scenarios where the other party has already defaulted. After the first default, however, the trades are closed out and the second default no longer matters. A consistent bilateral adjustment weights each party's loss by the probability that the other party has survived until then (Brigo and Capponi 2008). With independent default times and flat hazards, the CVA term at $t$ is multiplied by Cedar's survival probability $e^{-\lambda_{\text{own}}t}$, which lowers both CVA and DVA.

**Valuation and capital.** The CVA here is a valuation adjustment. Regulatory capital for CVA risk is a separate calculation, set out in the Basel Framework's chapter MAR50, which this course does not reproduce.

**Evidence.** The CVA and DVA figures come from a theoretical model, driftless normal exposure with flat hazard rates and independent defaults, applied to synthetic trades and spreads; none is calibrated or historical.""",
        "case": r"""Trade A1 with Alder Bank is worth 2 (USD million) to Cedar, with annual value volatility 4, three-year bullet, uncollateralized. Lesson 39.1 gave its expected exposure: 2.7912, 3.3964 and 3.8783 at years 1, 2 and 3. Recovery is $R=0.4$ for both parties, the discount rate is 3% continuous, Alder's spread is 100 bp and Cedar's own spread is 200 bp.

**Step 1: default probabilities.** Alder's hazard rate is $\lambda=0.01/0.6=0.016667$. The cumulative default probabilities are $PD(1)=1-e^{-0.016667}=0.016529$, $PD(2)=0.032784$ and $PD(3)=0.048771$. The discount factors are 0.970446, 0.941765 and 0.913931.

**Step 2: the annual CVA.** The year-1 term is $(1-R)\,EE(1)\,PD(1)\,DF(1)=0.6\times2.7912\times0.016529\times0.970446=0.026862$. The year-2 term uses the increment $PD(2)-PD(1)=0.032784-0.016529$ and gives 0.031196, and the year-3 term gives 0.033999. Their sum is
$$\text{CVA}_{100}=0.0921.$$
At a 300 bp spread the same sum gives 0.2621. That is less than three times as much, because a higher hazard also lowers the chance of surviving to the later, larger exposures.

**Step 3: the grid.** The annual sum samples EE at year ends. On a monthly grid (36 terms) the CVA is 0.0853 at 100 bp and 0.2426 at 300 bp. A quarterly grid gives 0.0866 and a weekly grid 0.0848, so the answer converges as the step shrinks. The annual sum is 7.9% above the monthly one. Neither number is wrong; each belongs to its stated grid, and the finer grid is closer to the integral.

**Step 4: ENE and DVA.** The negative exposure profile is $ENE=0.7912$, 1.3964 and 1.8783, and $EE(2)-ENE(2)=2.0000=V$, as the parity requires. Cedar's own hazard is $\lambda_{\text{own}}=0.02/0.6=0.033333$, and the annual sum gives
$$\text{DVA}_{200}=0.0717.$$
On the monthly grid the DVA is 0.0569, so here the annual sum is 25.9% too high, more than three times the CVA's grid error. ENE starts at zero when $V>0$ and stays small for the first months, so end-of-year sampling misses those low early values badly.

**Step 5: the bilateral charge.** Computed from unrounded values, CVA − DVA is 0.0203, so Cedar values the trade at about $V-0.0203$.

**Step 6: first to default.** Weighting each Alder default by Cedar's survival lowers the CVA from 0.0921 to 0.0859. Weighting each Cedar default by Alder's survival lowers the DVA from 0.0717 to 0.0691. The unweighted figures also count defaults that happen after the other party has already defaulted, when the trades no longer exist.""",
        "workflow": r"""**Tools.** QuantLib holds the credit and discount curves as objects, so their conventions travel with them. The recipe below reprices Step 3's monthly CVA at 100 bp (QuantLib 1.44):

```python
import numpy as np
import QuantLib as ql
from scipy.stats import norm

today = ql.Date(24, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual365Fixed()
hazard = ql.FlatHazardRate(today, ql.QuoteHandle(ql.SimpleQuote(0.01 / 0.6)), dc)
disc = ql.FlatForward(today, 0.03, dc, ql.Continuous)
grid = np.arange(1, 37) / 12                     # the Risk Lab's default monthly grid
s = 4.0 * np.sqrt(grid)
ee = 2.0 * norm.cdf(2.0 / s) + s * norm.pdf(2.0 / s)
pd_prev, cva = 0.0, 0.0
for t, e in zip(grid, ee):
    pd = hazard.defaultProbability(float(t))
    cva += 0.6 * e * (pd - pd_prev) * disc.discount(float(t))
    pd_prev = pd
print(round(cva, 4))                             # 0.0853
```

With a term structure of CDS quotes, bootstrap the hazard curve with `ql.SpreadCdsHelper` objects and `ql.PiecewiseFlatHazardRate` instead of one flat rate. The exposure profile then comes from a simulation engine like the one in Lesson 39.1.

**The Risk Lab.** The Risk Lab's `counterparty` section computes unilateral CVA with the same formula and $\lambda=s/(1-R)$, but on its own grid (`steps_per_year` from 4 to 52, default 12). For A1 it should therefore show about 0.0853 at 100 bp and 0.2426 at 300 bp, plus simulation error, not the annual 0.0921 and 0.2621. Most of the gap is discretisation and the rest is simulation noise; neither is an error. The lab computes no DVA: the DVA figures in this lesson come from the worksheet only.

**Diagnostics.**
- Halve the grid step until the CVA moves by less than the simulation error, and report the grid used.
- Print the terms. The term for each period should be roughly EE × LGD × hazard × step × DF; a term out of line with its neighbours is usually a date or unit error.
- Check signs: CVA is a positive charge, DVA a positive benefit, and value is $V-\text{CVA}+\text{DVA}$.
- Recompute with a 1 bp spread bump. CVA should be nearly linear in the spread at low spreads; the sensitivity is the CS01 a desk hedges.
- Check that $EE(t)-ENE(t)$ on uncollateralized netting sets equals the paths' mean value, which is $V$ within simulation error.

**When the model fails.** DVA rewards a bank for becoming less creditworthy. Suppose Cedar's own spread widens from 200 bp to 600 bp while nothing else changes. Its DVA rises from 0.0717 to 0.1920, a gain of 0.1203 on a trade whose CVA is only 0.0921. The bilateral charge turns from 0.0203 to −0.1000, so Cedar would now value the trade above its default-free value. The gain is real only in the scenario in which Cedar defaults. It is also hard to hedge. Cedar cannot sell CDS protection on itself; buying back its own bonds is the theoretical hedge (Burgard and Kjaer 2011 make it part of their replication argument), but it is limited in practice, and proxies such as selling protection on correlated banks add risk of their own. A report that nets DVA against CVA should show the two separately and say how much of the result comes from the reporting firm's own spread. The second failure is the independence assumption. If Alder is more likely to default exactly when A1 is deep in the money, the CVA above is too low, and Lesson 39.5 measures by how much.

**What to report.** Give CVA and DVA separately, with the grid, the spreads and the recovery assumptions, and say whether first-to-default weighting is applied. Show the CS01 of each and how much of any period's change came from the firm's own spread.""",
        "formula": '\\text{CVA}=(1-R)\\sum_i EE(t_i)\\big[PD(t_i)-PD(t_{i-1})\\big]DF(t_i),\\qquad PD(t)=1-e^{-\\lambda t},\\ \\lambda=\\frac{s}{1-R},\\qquad \\text{DVA}=(1-R_{\\text{own}})\\sum_i ENE(t_i)\\big[PD_{\\text{own}}(t_i)-PD_{\\text{own}}(t_{i-1})\\big]DF(t_i)',
        "language": 'python',
        "code": r"""from math import sqrt, exp

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

def ee(v, s, t):
    sd = s * sqrt(t)
    d = v / sd
    return v * Phi(d) + sd * dens(d)

# ENE of value V is the EE of value -V.
def ene(v, s, t):
    return ee(-v, s, t)

R = 0.4
r = 0.03
v = 2.0
s = 4.0

# (1 - R) sum EE(t_i) [PD(t_i) - PD(t_i-1)] DF(t_i) on a grid of `steps` per year to 3 years.
# sign = 1 uses EE (CVA, counterparty spread); sign = -1 uses ENE (DVA, own spread).
# other > 0 weights each term by the other party's survival to t_i (first to default).
def adjust(sign, spread, steps, other):
    lam = spread / (1 - R)
    lam2 = other / (1 - R)
    total = 0.0
    prev = 0.0
    for i in range(1, 3 * steps + 1):
        t = i / steps
        pd = 1 - exp(-lam * t)
        total += (1 - R) * ee(sign * v, s, t) * (pd - prev) * exp(-r * t) * exp(-lam2 * t)
        prev = pd
    return total

lam = 0.01 / (1 - R)
print("Hazard rate at 100 bp:", f"{lam:.6f}")
prev = 0.0
for i in range(1, 4):
    pd = 1 - exp(-lam * i)
    term = (1 - R) * ee(v, s, i) * (pd - prev) * exp(-r * i)
    print("Year", i, "PD:", f"{pd:.6f}", "DF:", f"{exp(-r * i):.6f}", "CVA term:", f"{term:.6f}")
    prev = pd

c100 = adjust(1, 0.01, 1, 0.0)
c300 = adjust(1, 0.03, 1, 0.0)
m100 = adjust(1, 0.01, 12, 0.0)
m300 = adjust(1, 0.03, 12, 0.0)
print("CVA annual grid 100 bp:", f"{c100:.4f}")
print("CVA annual grid 300 bp:", f"{c300:.4f}")
print("CVA monthly grid 100 bp:", f"{m100:.4f}")
print("CVA monthly grid 300 bp:", f"{m300:.4f}")
print("CVA quarterly grid 100 bp:", f"{adjust(1, 0.01, 4, 0.0):.4f}")
print("CVA weekly grid 100 bp:", f"{adjust(1, 0.01, 52, 0.0):.4f}")
print("Annual above monthly, CVA 100 bp percent:", f"{(c100 / m100 - 1) * 100:.1f}")

print("ENE year 1:", f"{ene(v, s, 1.0):.4f}")
print("ENE year 2:", f"{ene(v, s, 2.0):.4f}")
print("ENE year 3:", f"{ene(v, s, 3.0):.4f}")
print("EE minus ENE year 2:", f"{ee(v, s, 2.0) - ene(v, s, 2.0):.4f}")
d200 = adjust(-1, 0.02, 1, 0.0)
md200 = adjust(-1, 0.02, 12, 0.0)
print("DVA annual grid own 200 bp:", f"{d200:.4f}")
print("DVA monthly grid own 200 bp:", f"{md200:.4f}")
print("Annual above monthly, DVA percent:", f"{(d200 / md200 - 1) * 100:.1f}")
print("Bilateral charge CVA minus DVA:", f"{c100 - d200:.4f}")

# First to default: each party's loss counts only if the other is still alive.
print("CVA with Cedar survival weight:", f"{adjust(1, 0.01, 1, 0.02):.4f}")
print("DVA with Alder survival weight:", f"{adjust(-1, 0.02, 1, 0.01):.4f}")

# Failure: Cedar's own spread widens to 600 bp.
d600 = adjust(-1, 0.06, 1, 0.0)
print("DVA annual grid own 600 bp:", f"{d600:.4f}")
print("DVA gain from Cedar's own widening:", f"{d600 - d200:.4f}")
print("Bilateral charge at own 600 bp:", f"{c100 - d600:.4f}")""",
        "expected": None,
        "task": "A new three-year bullet trade with Birch Plantations is worth 1 (USD million) to Cedar, with annual value volatility 3, uncollateralized. Birch's spread is 300 bp and Cedar's own spread 200 bp; recovery is 40% for both and the discount rate 3% continuous. (a) Compute EE and ENE at years 1, 2 and 3. (b) Compute CVA and DVA on the annual grid and on a quarterly grid, and the annual bilateral charge CVA − DVA. (c) Recompute the DVA if Cedar's own spread widens to 500 bp, and the new bilateral charge. (d) Explain why the grid matters more for DVA than for CVA here, and what the change in (c) says about reporting own-credit effects.",
        "solution": "(a) With d = 1/(3√t): EE = 1.7627, 2.2394 and 2.6112, and ENE = EE − 1 = 0.7627, 1.2394 and 1.6112. (b) Birch's hazard is 0.03/0.6 = 0.05 and Cedar's 0.02/0.6 = 0.033333. On the annual grid, CVA = 0.1719 and DVA = 0.0639; on a quarterly grid (12 terms), CVA = 0.1587 and DVA = 0.0543. The annual bilateral charge is 0.1719 − 0.0639 = 0.1081 (from unrounded values). (c) At 500 bp Cedar's hazard is 0.083333 and the annual DVA rises to 0.1468, so the bilateral charge falls to 0.0251: about 0.083 of value appears only because Cedar became less creditworthy. (d) The annual sum samples each profile at year ends. ENE starts at zero and stays small early, so year-end sampling overstates it proportionally more than EE, which starts at V = 1. The quarterly DVA is 15% lower than the annual one, against 8% for CVA. The own-credit gain in (c) is realised only if Cedar defaults, and it can be hedged only imperfectly (by buying back Cedar's own bonds, in theory), so a report should show it separately from the counterparty CVA.",
        "questions": [
            ("A netting set's expected exposure at one year is 10 (USD million), and default is counted only at year end. The counterparty's spread is 120 bp, recovery is 40%, rates are zero and exposure is independent of default. What is the one-period CVA?", '0.119', '0.198', '0.072', 'The hazard is λ = 0.012/0.6 = 0.02, so PD(1) = 1 − e^(−0.02) = 0.0198 and CVA = 0.6 × 10 × 0.0198 = 0.1188. The figure 0.198 forgets the loss given default (1 − R). The figure 0.072 uses the spread itself as the default probability, 0.6 × 10 × 0.012; the spread already equals λ(1 − R), so that applies the recovery twice.'),
            ("Cedar's own credit spread widens sharply while its counterparties' spreads and all trade values stay the same. What happens to Cedar's DVA, and why is the effect controversial?", 'It rises: a gain realised only if Cedar itself defaults', 'It falls: a weaker Cedar is less able to pay its debts', 'It is unchanged: DVA depends on counterparty spreads', "DVA is the counterparty's expected loss from Cedar's default, priced with Cedar's own default probabilities, so a wider own spread raises it and Cedar books a gain. The gain is controversial because it is realised only in Cedar's own default and is hard to hedge: Cedar cannot sell protection on itself, and buying back its own bonds is a limited hedge in practice. It does not fall: a weaker Cedar is more likely to default on what it owes, which is exactly what DVA counts. And it depends on Cedar's spread and the negative exposure, not on counterparty spreads."),
            ("A dealer's expected negative exposure to a counterparty is 0.5 at year 1 and 1.0 at year 2 (USD million). The dealer's own spread is 300 bp, its recovery 40% and rates are zero. What is the DVA on an annual grid with flat hazard λ = s/(1 − R)?", '0.042', '0.071', '0.027', "λ = 0.03/0.6 = 0.05, so PD(1) = 1 − e^(−0.05) = 0.0488 and PD(2) = 1 − e^(−0.10) = 0.0952, an increment of 0.0464. DVA = 0.6 × (0.5 × 0.0488 + 1.0 × 0.0464) = 0.6 × 0.0708 = 0.0425. The figure 0.071 omits the loss given default. The figure 0.027 uses the 3% spread as each year's default probability, 0.6 × 1.5 × 0.03."),
            ("Cedar's annual-grid CVA for a trade with a rising exposure profile is 0.300. A Risk Lab report on the same trade at 12 steps a year shows 0.279, and reruns with other seeds differ by about 0.003. What explains most of the gap?", 'Discretisation: year-end EE overstates a rising profile', "Simulation error in the lab's Monte Carlo exposure paths", "The lab nets Cedar's DVA against the counterparty CVA", 'The gap of 0.021 is seven times the seed-to-seed variation of about 0.003, so simulation noise cannot explain it. The lab reports unilateral CVA and computes no DVA. The annual sum samples EE at year ends, where a rising profile is highest, while a monthly grid samples it closer to where defaults actually fall; Step 3 found the annual sum 7.9% above the monthly one, and 0.300/0.279 is a similar 7.5%.'),
        ],
        "references": [
            ('Jarrow and Turnbull 1995 · Pricing derivatives on financial securities subject to credit risk', 'https://doi.org/10.1111/j.1540-6261.1995.tb05167.x'),
            ('Duffie and Huang 1996 · Swap rates and credit quality', 'https://doi.org/10.1111/j.1540-6261.1996.tb02712.x'),
            ('Brigo and Capponi 2008 · Bilateral counterparty risk valuation with stochastic dynamical models and application to credit default swaps', 'https://arxiv.org/abs/0812.3705'),
            ('Basel Committee on Banking Supervision · Basel Framework, MAR: chapter MAR50 on the credit valuation adjustment framework', 'https://www.bis.org/committees/bcbs/basel-framework/standard/mar'),
        ],
        "terms": [
            ('Credit valuation adjustment (CVA)', "The market price of the expected loss from a counterparty's default on a derivatives portfolio; the amount by which default risk lowers the portfolio's value."),
            ('Debit valuation adjustment (DVA)', "The mirror of CVA: the value to a firm of its own possible default on what it owes; it rises when the firm's own credit worsens."),
            ('First-to-default weighting', "Counting a party's default only if the other party has not already defaulted, because the first default closes out the trades."),
        ],
    },
    {
        "id": '39.3',
        "part": 1,
        "title": 'Funding valuation adjustment and the XVA family: FCA, FBA and the DVA overlap',
        "objective": 'Explain where funding costs come from, compute FCA, FBA and FVA from exposure profiles, show why FVA ignores volatility under one symmetric spread, and avoid double counting it with DVA.',
        "principle": r"""Lessons 39.1 and 39.2 priced default. This lesson prices funding: the cost of financing collateral that a desk must post when it hedges a trade that is not collateralized.

**Where funding cost comes from.** Cedar trades A1 with Alder without collateral and hedges its market risk with an opposite trade with a dealer under a collateral agreement: two-way daily variation margin with zero threshold. When A1 is worth $V(t)>0$ to Cedar, the hedge is worth $-V(t)$, so Cedar posts $V(t)$ in cash to the dealer while Alder posts nothing. Cedar borrows that cash at its unsecured rate $r+s_F$, and posted cash earns about the overnight rate $r$, so carrying the position costs $s_F\,V(t)$ a year. When $V(t)<0$, Cedar receives collateral on the hedge while owing Alder an amount that is not collateralized. If Cedar can use that cash to reduce its borrowing, it saves $s_F\,|V(t)|$ a year.

**FCA, FBA and FVA.** Taking expectations and discounting gives the funding cost adjustment (FCA), the funding benefit adjustment (FBA) and the funding valuation adjustment (FVA):
$$\text{FCA}=s_F\sum_i EE(t_i)\,\Delta t\,DF(t_i),\qquad \text{FBA}=s_F\sum_i ENE(t_i)\,\Delta t\,DF(t_i),\qquad \text{FVA}=\text{FBA}-\text{FCA}.$$
This is the Risk Lab's simplified convention: one flat spread for borrowing and lending, and no survival weighting. FVA is an adjustment to value, so a negative FVA is a net funding cost; CVA is stated as a positive charge, so the two signs differ. Fuller versions weight each term by both parties' survival and use separate borrowing and lending curves. Burgard and Kjaer (2011) derive the value of a derivative with bilateral default risk and funding costs from a hedging argument in which the bank's own bonds hedge its own default, and the funding and own-default terms interact there.

**A consequence of the parity.** In the driftless model without collateral, $EE(t)-ENE(t)=V$ (Lesson 39.1), so
$$\text{FVA}=-s_F\sum_i\big(EE(t_i)-ENE(t_i)\big)\,\Delta t\,DF(t_i)=-s_F\,V\sum_i\Delta t\,DF(t_i).$$
With one symmetric spread, FVA depends only on today's value, not on volatility: the two legs both grow with volatility, and their difference does not. More generally, with a symmetric spread FVA is the funding cost of the expected value $\mathbb{E}[V(t)]$. Only asymmetric spreads, collateral thresholds or default that depends on exposure make it depend on the spread of outcomes; survival weights applied equally to both legs do not.

**The overlap with DVA.** FBA is the benefit of using money Cedar owes. DVA (Lesson 39.2) is the value of possibly never paying it back. If Cedar's funding spread equals its credit spread, the two describe the same benefit. By the credit triangle $(1-R)\lambda=s$, DVA is close to $s\sum_i ENE(t_i)\,S_{\text{own}}(t_i)\,\Delta t\,DF(t_i)$, which is the FBA weighted by Cedar's survival probability $S_{\text{own}}$. Counting both counts one benefit twice. If the funding spread is smaller than the credit spread but is still pure compensation for the bank's own default risk, the funding benefit is contained in the DVA, and the double count is the whole FBA; if part of the funding spread pays for something else, such as liquidity, the overlap is only partial. A desk must choose a convention and state it: keep DVA and drop FBA, or keep FVA and drop DVA.

**The debate.** One side of the debate argued that funding costs should not enter a derivative's value, because the value of a trade should not depend on how its owner finances it. Burgard and Kjaer (2012) review the replication arguments on each side, and dealers include FVA in their prices. Andersen, Duffie and Song (2019) explain the cost. Financing an uncollateralized asset with unsecured debt makes the bank's existing debt safer, which transfers value from shareholders to creditors, so the funding cost is real for shareholders and dealer quotes adjust for it. They conclude that FVA belongs in those quotes but is not a component of the market value of the position, contrary to current valuation practice.

**The rest of the family.**
- ColVA values collateral terms that differ from the discounting assumption, such as collateral that earns a different rate or a choice of collateral currency.
- MVA is the cost of funding initial margin over the trade's life (Lesson 39.4).
- KVA is the cost of holding the capital the trade requires, at the return shareholders demand.

**Evidence.** All figures come from a theoretical model, driftless normal exposure with flat spreads, applied to synthetic trades. The 50 bp funding spread is an assumed desk rate, lower than Cedar's 200 bp credit spread, as it can be for a bank partly funded by deposits and secured borrowing; none of the numbers is calibrated or historical.""",
        "case": r"""Trade A1 is worth 2 (USD million) to Cedar, with annual value volatility 4, three-year bullet, uncollateralized, and hedged with a collateralized dealer trade. Lessons 39.1 and 39.2 gave $EE=2.7912$, 3.3964 and 3.8783 and $ENE=0.7912$, 1.3964 and 1.8783 at years 1 to 3, with discount factors 0.970446, 0.941765 and 0.913931. Cedar's treasury charges the desk $s_F=50$ bp. The annual grid has $\Delta t=1$.

**Step 1: the funding cost.**
$$\text{FCA}=0.005\,(2.7912\times0.970446+3.3964\times0.941765+3.8783\times0.913931)=0.0473.$$

**Step 2: the funding benefit.**
$$\text{FBA}=0.005\,(0.7912\times0.970446+1.3964\times0.941765+1.8783\times0.913931)=0.0190.$$

**Step 3: FVA and its shortcut.** $\text{FVA}=0.0190-0.0473=-0.0283$, a net funding cost. The shortcut from today's value gives $-0.005\times2\times(0.970446+0.941765+0.913931)=-0.0283$, the same number without any exposure profile.

**Step 4: volatility does not move FVA.** At volatility 6 instead of 4, FCA rises to 0.0621 and FBA to 0.0338, but FVA stays at −0.0283. Both legs carry the same option value, and it cancels.

**Step 5: the lab's grid.** On a monthly grid the figures are FCA 0.0438, FBA 0.0152 and FVA −0.0287. The legs move by 0.0035 and 0.0038 because of the grid, while FVA moves by only 0.0004, because the shortcut depends only on the sum of $\Delta t\,DF(t_i)$ over the grid.

**Step 6: the overlap.** Lesson 39.2 found CVA 0.0921 and DVA 0.0717. An FBA computed at a funding spread equal to Cedar's own 200 bp credit spread is 0.0760, and the DVA is 0.9437 of it. The remaining gap comes from the survival weighting the DVA carries and the FBA does not. The two numbers price nearly the same benefit.

**Step 7: three totals.** In value terms, and computed from unrounded values, adding everything gives $-\text{CVA}+\text{DVA}+\text{FBA}-\text{FCA}=-0.0486$. Keeping DVA and dropping FBA gives −0.0676. Keeping FVA and dropping DVA gives −0.1203. Assume, as this course does, that the 50 bp Cedar pays on marginal funding is compensation for its own default risk, part of its 200 bp credit spread. Then the first total counts the benefit of owing money twice; the other two are consistent conventions that differ in whether Cedar's own default is allowed to count as a benefit.""",
        "workflow": r"""**Tools.** FVA reuses the exposure engine; what changes is the funding model. The recipe below adds what the worksheet leaves out, separate borrowing and lending spreads and survival weighting, on the Risk Lab's monthly grid:

```python
import numpy as np
from scipy.stats import norm

t = np.arange(1, 37) / 12
dt = 1 / 12
df = np.exp(-0.03 * t)
s = 4.0 * np.sqrt(t)
ee = 2.0 * norm.cdf(2.0 / s) + s * norm.pdf(2.0 / s)
ene = ee - 2.0                                          # parity without collateral
surv = np.exp(-(0.01 / 0.6) * t) * np.exp(-(0.02 / 0.6) * t)   # both parties alive at t
s_borrow, s_lend = 0.005, 0.001                         # borrow at 50 bp, lend at 10 bp
fca = s_borrow * np.sum(ee * dt * df * surv)
fba = s_lend * np.sum(ene * dt * df * surv)
print(round(fca, 4), round(fba, 4), round(fba - fca, 4))   # 0.0403 0.0028 -0.0376
```

In production the spreads come from the treasury's funds-transfer-pricing curve, and the exposure from the same simulation that feeds CVA, so that the CVA, DVA and FVA lines use one set of paths.

**The Risk Lab.** The Risk Lab's `counterparty` section computes FCA, FBA and FVA when you set `funding.spread_bps`, here 50. Its formula is the annual one above with $\Delta t=1/12$ on its default grid, so for A1 expect about 0.0438, 0.0152 and −0.0287, plus simulation error, rather than the annual 0.0473, 0.0190 and −0.0283. The difference from the annual figures is discretisation. The FVA line is noisy as well: on simulated paths EE − ENE is the paths' mean value, not exactly V, so the lab's FVA differs from the shortcut. With the report's default seed of 7, A1's FVA comes out at about −0.0267, and other seeds give values from about −0.027 to −0.031. The lab's own documentation notes that its FBA overlaps with a DVA that it does not compute, and that it has no survival weighting and no separate borrowing and lending spreads.

**Diagnostics.**
- Check the shortcut on the same paths: with one symmetric spread and no collateral, FBA − FCA equals $-s_F\sum_i\overline{V(t_i)}\,\Delta t\,DF(t_i)$ exactly, where $\overline{V(t_i)}$ is the paths' mean value. Against $-s_F\,V\sum\Delta t\,DF$ the gap is simulation noise, which grows with volatility; only a gap in the same-path identity points to an error, such as EE and ENE taken from different paths or grids.
- Bump volatility on the same paths. Under a symmetric spread without collateral, FVA should move only by the noise term, which scales with the volatility multiplier; if FCA and FBA do not move, the profiles are stale.
- Write the convention down, for example "CVA and DVA with FCA only" or "CVA and FVA, no DVA", and check that no report line adds DVA and FBA together.
- Reconcile the funding spread with the treasury's transfer-pricing curve and with Cedar's CDS spread, and explain the difference.

**When the model fails.** Two simplifications break the numbers. The first is double counting. The total that includes DVA and FBA together, −0.0486, is 0.0190 less negative than the consistent DVA convention, −0.0676: exactly the FBA, counted on top of a DVA that already prices the same benefit, given that the 50 bp funding spread is part of Cedar's credit spread. On a large book that difference is reported profit with nothing behind it. The second is the symmetric spread. A desk that holds surplus cash cannot earn its borrowing spread on that cash. If borrowing costs 50 bp but surplus cash earns only 10 bp, the FBA falls from 0.0190 to 0.0038 and the FVA from −0.0283 to −0.0435. The symmetric model understated the cost by 0.0152, and in this asymmetric model the FVA depends on volatility again, because the option value that volatility adds to both legs is charged at 50 bp but credited at only 10 bp. The capstone, Lesson 39.9, shows the consequence for stress testing: a symmetric-spread FVA computed in closed form does not move under a volatility shock, and on simulated paths it moves only by noise, so a "stressed" FVA line can be unchanged by construction.

**What to report.** Give FCA and FBA separately with the spreads used and their source, state the convention that avoids the DVA overlap, and say whether survival weighting and asymmetric spreads are modelled. Label MVA, KVA and ColVA as included or excluded rather than leaving them out silently.""",
        "formula": '\\text{FCA}=s_F\\sum_i EE(t_i)\\,\\Delta t\\,DF(t_i),\\qquad \\text{FBA}=s_F\\sum_i ENE(t_i)\\,\\Delta t\\,DF(t_i),\\qquad \\text{FVA}=\\text{FBA}-\\text{FCA}=-s_F\\,V\\sum_i\\Delta t\\,DF(t_i)\\ \\ \\text{(symmetric spread, no collateral)}',
        "language": 'python',
        "code": r"""from math import sqrt, exp

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

def ee(v, s, t):
    sd = s * sqrt(t)
    d = v / sd
    return v * Phi(d) + sd * dens(d)

R = 0.4
r = 0.03

# Funding adjustment on a grid of `steps` per year to 3 years: spread x sum of profile x dt x DF.
# sign = 1 funds the positive exposure (FCA); sign = -1 uses the negative exposure (FBA).
def fund(sign, v, s, sf, steps):
    total = 0.0
    for i in range(1, 3 * steps + 1):
        t = i / steps
        total += sf * ee(sign * v, s, t) * (1 / steps) * exp(-r * t)
    return total

# CVA (sign 1, counterparty spread) or DVA (sign -1, own spread), annual grid.
def credit(sign, v, s, spread):
    lam = spread / (1 - R)
    total = 0.0
    prev = 0.0
    for i in range(1, 4):
        pd = 1 - exp(-lam * i)
        total += (1 - R) * ee(sign * v, s, i) * (pd - prev) * exp(-r * i)
        prev = pd
    return total

v = 2.0
s = 4.0
sf = 0.005
fca = fund(1, v, s, sf, 1)
fba = fund(-1, v, s, sf, 1)
print("FCA annual grid 50 bp:", f"{fca:.4f}")
print("FBA annual grid 50 bp:", f"{fba:.4f}")
print("FVA annual grid 50 bp:", f"{fba - fca:.4f}")
print("FVA from today's value alone:", f"{-sf * v * (exp(-r) + exp(-2 * r) + exp(-3 * r)):.4f}")
mfca = fund(1, v, s, sf, 12)
mfba = fund(-1, v, s, sf, 12)
print("FCA monthly grid 50 bp:", f"{mfca:.4f}")
print("FBA monthly grid 50 bp:", f"{mfba:.4f}")
print("FVA monthly grid 50 bp:", f"{mfba - mfca:.4f}")
print("FCA at volatility 6:", f"{fund(1, v, 6.0, sf, 1):.4f}")
print("FBA at volatility 6:", f"{fund(-1, v, 6.0, sf, 1):.4f}")
print("FVA at volatility 6:", f"{fund(-1, v, 6.0, sf, 1) - fund(1, v, 6.0, sf, 1):.4f}")

# The overlap: DVA and an FBA computed at Cedar's own 200 bp.
cva = credit(1, v, s, 0.01)
dva = credit(-1, v, s, 0.02)
fba200 = fund(-1, v, s, 0.02, 1)
print("CVA annual grid 100 bp:", f"{cva:.4f}")
print("DVA annual grid own 200 bp:", f"{dva:.4f}")
print("FBA at a 200 bp funding spread:", f"{fba200:.4f}")
print("DVA as a share of that FBA:", f"{dva / fba200:.4f}")

# Totals in value terms: -CVA + DVA + FBA - FCA.
print("Total with DVA and FBA both:", f"{-cva + dva + fba - fca:.4f}")
print("Total keeping DVA, dropping FBA:", f"{-cva + dva - fca:.4f}")
print("Total keeping FVA, dropping DVA:", f"{-cva + fba - fca:.4f}")

# Asymmetric spreads: borrow at 50 bp, but surplus cash earns only 10 bp.
lend = fund(-1, v, s, 0.001, 1)
print("FBA at a 10 bp lending spread:", f"{lend:.4f}")
print("FVA with asymmetric spreads:", f"{lend - fca:.4f}")""",
        "expected": None,
        "task": "Cemara trade C1 is worth −1 (USD million) to Cedar, with annual value volatility 5, three-year bullet, uncollateralized and hedged with a collateralized dealer trade. Use a 60 bp funding spread, a 3% discount rate and the annual grid. (a) Compute EE, ENE, FCA, FBA and FVA, and check FVA against the shortcut from today's value. (b) Recompute FBA and FVA if surplus cash earns only 20 bp over the discount rate while borrowing still costs 60 bp. (c) Compute Cedar's DVA at its own 200 bp spread (recovery 40%) and an FBA at a 200 bp funding spread, and explain what adding both would do. (d) Explain why the sign of C1's FVA flips in (b).",
        "solution": '(a) With d = −1/(5√t), EE = 1.5345, 2.3491 and 2.9779, and ENE = EE + 1 = 2.5345, 3.3491 and 3.9779. FCA = 0.006 × (1.5345 × 0.970446 + 2.3491 × 0.941765 + 2.9779 × 0.913931) = 0.0385 and FBA = 0.0555, so FVA = +0.0170. The shortcut gives −0.006 × (−1) × (0.970446 + 0.941765 + 0.913931) = 0.0170: a net funding benefit, because Cedar owes Cemara and holds the hedge collateral. (b) At a 20 bp lending spread, FBA = 0.0185 and FVA = 0.0185 − 0.0385 = −0.0200, a net cost. (c) DVA = 0.1753 and the FBA at 200 bp is 0.1850; the DVA is about 95% of it, the gap being survival weighting. Both price the benefit of owing Cemara money, so adding both would count about 0.175 twice; keep one. (d) With one symmetric spread, FVA depends only on V = −1 and is a benefit. With asymmetric spreads, the large expected negative exposure is credited at only 20 bp while the positive exposure still costs 60 bp, so the cost of the upside outweighs the reduced benefit of the downside.',
        "questions": [
            ('An uncollateralized, hedged trade has EE of 4 and 5 and ENE of 1 and 1.5 at years 1 and 2 (USD million). Discount factors are 0.97 and 0.94, the funding spread is 60 bp for borrowing and lending, and Δt = 1. What is the FVA?', '−0.037', '−0.051', '−0.066', 'FCA = 0.006 × (4 × 0.97 + 5 × 0.94) = 0.006 × 8.58 = 0.0515, and FBA = 0.006 × (1 × 0.97 + 1.5 × 0.94) = 0.006 × 2.38 = 0.0143. FVA = FBA − FCA = −0.0372. The figure −0.051 is the FCA alone, which ignores the funding benefit. The figure −0.066 adds the benefit to the cost instead of subtracting it.'),
            ("For an uncollateralized trade with a driftless value, one symmetric funding spread and no survival weighting, why does a doubling of the value's volatility leave FVA unchanged?", 'EE − ENE = V at every date, so FBA − FCA depends only on V', 'Funding costs are charged on notional, and notional is fixed', 'Higher volatility raises FCA but cuts FBA by the same amount', 'With E = max(V, 0) and NE = max(−V, 0), EE − ENE = E[V(t)] = V for a driftless value, so FVA = −s_F V ΣΔt DF. Both FCA and FBA rise with volatility by the same option value, which cancels; FBA does not fall. Funding is charged on the exposure profile, not on notional.'),
            ('A desk reports CVA 0.10, DVA 0.06, FCA 0.05 and FBA 0.06 on one portfolio, and its funding spread equals its own credit spread. Using the convention that keeps DVA and drops the overlapping FBA, what is the total adjustment to value?', '−0.09', '−0.03', '−0.15', 'Value adjustment = −CVA + DVA − FCA = −0.10 + 0.06 − 0.05 = −0.09. The figure −0.03 adds FBA as well, counting the benefit of owing money twice when the funding spread is the own credit spread. The figure −0.15 drops both DVA and FBA, which ignores the benefit altogether.'),
            ('A dealer must post about 2 (USD million) of initial margin for three years on a hedge and funds it at 50 bp over a 3% continuous discount rate. Which adjustment is this, and about how large is it on an annual grid?', 'MVA, about 0.028', 'KVA, about 0.028', 'MVA, about 0.010', "Funding initial margin is the margin valuation adjustment: MVA ≈ 0.005 × 2 × (e^(−0.03) + e^(−0.06) + e^(−0.09)) = 0.01 × 2.826 = 0.0283. KVA is the cost of holding regulatory capital at the shareholders' hurdle rate, not the cost of funding posted margin. The figure 0.010 is one year's cost, 0.005 × 2, without summing over the three years."),
        ],
        "references": [
            ('Andersen, Duffie and Song 2019 · Funding value adjustments', 'https://doi.org/10.1111/jofi.12739'),
            ('Burgard and Kjaer 2011 · Partial differential equation representations of derivatives with bilateral counterparty risk and funding costs', 'https://doi.org/10.21314/jcr.2011.131'),
            ('Burgard and Kjaer 2012 · The FVA debate: in theory and practice', 'https://doi.org/10.2139/ssrn.2157634'),
        ],
        "terms": [
            ('Funding valuation adjustment (FVA)', 'The value of the cost, net of the benefit, of financing the collateral a desk posts or receives when it hedges an uncollateralized trade with a collateralized one; negative means a net cost.'),
            ('DVA–FBA overlap', "When a bank's funding spread compensates for its own default risk, the funding benefit of owing money is part of what DVA already prices, so the two should not both be counted."),
            ('MVA and KVA', "The margin valuation adjustment is the cost of funding initial margin over a trade's life; the capital valuation adjustment is the cost of holding the capital the trade requires."),
        ],
    },
    {
        "id": '39.4',
        "part": 1,
        "title": 'Collateral and initial margin: VM, the margin period of risk and SIMM-style IM',
        "objective": 'Compute exposure under variation margin with a margin period of risk, size a 99% ten-day initial margin and the exposure it leaves, aggregate weighted sensitivities SIMM-style, and explain how margin turns credit risk into liquidity risk.',
        "principle": r"""Lesson 39.1 measured exposure without collateral, and it grew like $\sqrt{t}$. Collateral changes the shape of the problem: what remains is the move in value between the last margin payment and the close-out after a default.

**Variation margin.** Under a collateral agreement, the party that is out of the money posts variation margin (VM). With a threshold $H$, the collateral required on value $v$ is $\max(v-H,0)$, and a transfer is made only when it is at least the minimum transfer amount (MTA). In an agreement the MTA applies to the transfer, the collateral required less the collateral already held; the Risk Lab applies it to the whole requirement $\max(v-H,0)$, a simplification. With a zero threshold, daily two-way VM keeps the collateral balance equal to the value at the last successful call. The BCBS-IOSCO margin standard requires covered entities to exchange the full amount of VM (a zero threshold) regularly, for example daily, and caps the MTA at EUR 500,000.

**The margin period of risk.** After a counterparty stops paying, the surviving party needs time to notice, call, dispute, declare a default and replace the trades. Over this margin period of risk (MPOR) $\delta$, usually taken as 10 business days, the value moves while the collateral does not. With two-way zero-threshold VM, the collateral at close-out equals $V(t-\delta)$, so
$$E(t)=\max\big(V(t)-V(t-\delta),\,0\big).$$
In the driftless normal model the increment is $N(0,\sigma^2\delta)$, and the Lesson 39.1 formula with $V=0$ gives $EE=\sigma\sqrt{\delta}\,\varphi(0)=0.3989\,\sigma\sqrt{\delta}$ at every date. Margin turns a $\sqrt{t}$ exposure into a $\sqrt{\delta}$ exposure, a ratio of $\sqrt{\delta/t}$. Gibson (2005) found, under his baseline assumptions, that margining cut counterparty exposure by more than 80%, and that EPE depends on the margin terms and on the current value of the portfolio.

**One-way and two-way.** Under two-way VM, Cedar also posts collateral when it is out of the money. If the value moves in Cedar's favour during the MPOR, Cedar has posted more than it owes, and the excess is lost to the defaulter, so two-way EE is the full $\mathbb{E}[\max(\Delta V,0)]$. Under one-way VM, in which only the counterparty posts, Cedar holds no collateral when $V(t-\delta)\le0$, but it has posted none either; its exposure is then only $\max(V(t),0)$, which is small. One-way EE is therefore lower.

**Initial margin.** Initial margin (IM) is posted on top of VM to cover the MPOR move itself. The BCBS-IOSCO standard asks for IM consistent with a one-tailed 99% confidence interval over a 10-day horizon, calibrated to a period that includes financial stress. It also lets parties agree an IM threshold of up to EUR 50 million at group level, and it requires IM to be exchanged gross and segregated or otherwise protected. In the normal model, $IM=z_{0.99}\,\sigma\sqrt{\delta}$ with $z_{0.99}=2.326348$. What remains is
$$EE=\mathbb{E}\big[\max(\Delta V-IM,0)\big]=\sigma\sqrt{\delta}\,\big[\varphi(k)-k\,(1-\Phi(k))\big],\qquad k=\frac{IM}{\sigma\sqrt{\delta}},$$
from $\int_k^{\infty}(z-k)\,\varphi(z)\,dz=\varphi(k)-k\,(1-\Phi(k))$.

**SIMM's structure.** Dealers compute IM with the ISDA Standard Initial Margin Model (SIMM), an industry methodology, not a regulation; version 2.9+2606 became effective on 5 December 2026. SIMM works from sensitivities, not from simulated values. Each sensitivity $s_k$ is multiplied by a risk weight $RW_k$, and by a concentration factor for large positions, to give a weighted sensitivity $WS_k$. Within a bucket these are aggregated with prescribed correlations, in simplified form $K=\sqrt{\sum_k WS_k^2+\sum_{k\ne l}\rho_{kl}WS_kWS_l}$, which is the shape of the interest-rate case for tenors on one curve; other risk classes add concentration terms to the cross products, and buckets are then aggregated in turn. There are six risk classes: interest rate, credit qualifying, credit non-qualifying, equity, commodity and FX. The margin for each risk class is the sum of a delta, a vega and a curvature margin, plus a base-correlation margin in credit qualifying. Risk classes are combined within each of four product classes, and the total SIMM is the sum of the four product-class amounts. The calibrated risk weights and correlations are in the methodology document; this lesson uses invented ones.

**Evidence.** The exposure and margin figures come from a theoretical model, driftless normal value changes, applied to a synthetic trade; the risk weights and correlation in the aggregation step are invented for illustration, not SIMM parameters.""",
        "case": r"""Cedar and a dealer trade a new swap worth 0 today, with value volatility $\sigma=4$ (USD million a year), under a two-way agreement: daily VM with zero threshold and zero MTA, and an MPOR of 10 business days, $\delta=10/252$ year.

**Step 1: the MPOR volatility.** It is $\sigma\sqrt{\delta}=4\sqrt{10/252}=0.7968$.

**Step 2: what VM achieves.** Without margin, the year-1 exposure is $EE(1)=\sigma\,\varphi(0)=1.5958$. With two-way VM it is $EE=\sigma\sqrt{\delta}\,\varphi(0)=0.796819\times0.398942=0.3179$ at every date, a reduction of 80.1% at year 1. If only the dealer posted (one-way VM), the year-1 EE would be 0.1749: about half the time Cedar is out of the money, holds no collateral and is owed little.

**Step 3: initial margin.** The 99% ten-day IM is $IM=2.326348\times0.796819=1.8537$. With $k=2.326348$, the exposure left after VM and IM is
$$EE=0.7968\,\big[\varphi(2.3263)-2.3263\,(1-\Phi(2.3263))\big]=0.0027.$$
IM removes almost all of the remaining exposure, as long as the model's volatility is right.

**Step 4: a SIMM-style aggregation, with invented parameters.** The swap book's net sensitivities are 0.012 per basis point at the 2-year tenor and −0.008 at the 10-year tenor (USD million). With invented risk weights of 50 and 45 basis points, the weighted sensitivities are 0.6000 and −0.3600. With an invented tenor correlation of 0.7,
$$K=\sqrt{0.6^2+0.36^2+2(0.7)(0.6)(-0.36)}=\sqrt{0.1872}=0.4327.$$
Adding the absolute values would give 0.9600, and assuming zero correlation 0.6997. The hedge between the opposite-signed tenors lowers the margin only through the positive correlation; at zero correlation the signs would not matter. That is how a sensitivity-based IM rewards hedged books.

**Step 5: thresholds and transfer amounts.** The Risk Lab documents a netting set worth 90 to Cedar. With $H=20$ and MTA 5, a call of 70 is made and the exposure is 20. With $H=88$, the call of 2 is below the MTA, so nothing is called and the exposure stays 90. With $H=20$, MTA 5 and an independent amount of 10, the exposure is 10.""",
        "workflow": r"""**Tools.** An IM model is a quantile model, so its weak point is the tail. The recipe below compares the normal 99% IM with a fat-tailed MPOR move of the same variance, and then aggregates two weighted sensitivities with the invented parameters of Step 4:

```python
import numpy as np
from scipy.stats import norm, t as student

rng = np.random.default_rng(3)
sigma, days, n = 4.0, 10, 400_000
s_m = sigma * np.sqrt(days / 252)
im = norm.ppf(0.99) * s_m                        # normal 99% IM, 1.8537
dv_normal = rng.standard_normal(n) * s_m
nu = 4                                           # fat tails, same variance
dv_fat = student.rvs(nu, size=n, random_state=rng) * s_m * np.sqrt((nu - 2) / nu)
for dv in (dv_normal, dv_fat):
    print(round(np.maximum(dv - im, 0).mean(), 4), round((dv > im).mean(), 4))
# normal: 0.0027 0.0101   Student t(4): 0.0114 0.0149

ws = np.array([0.012, -0.008]) * np.array([50, 45])   # sensitivities x INVENTED risk weights
rho = np.array([[1.0, 0.7], [0.7, 1.0]])              # INVENTED correlation
print(round(float(np.sqrt(ws @ rho @ ws)), 4))         # 0.4327
```

With the same variance, the fat-tailed move breaches the normal IM in 1.49% of draws instead of 1.01%, and the exposure left after IM is four times larger. A production SIMM calculation takes the risk weights, correlations and concentration thresholds from the ISDA methodology document for the version in force, and computes delta, vega and curvature sensitivities in a standard format for every trade.

**The Risk Lab.** The Risk Lab's collateral model is one-way VM, in which the counterparty posts and Cedar never does, with a threshold, an MTA, an independent amount and an MPOR in trading days. The MPOR may not exceed one time step, so a 10-day MPOR needs at most 25 steps a year. For the swap above, with a zero threshold, its year-1 EE should be close to the worksheet's one-way 0.1749, plus simulation error, and below the two-way 0.3179. The lab has no IM model and no two-way margin. An IM computed here can be entered as a fixed independent amount, which the lab treats as collateral the counterparty has posted.

**Diagnostics.**
- Reproduce $EE=\varphi(0)\,\sigma\sqrt{\delta}$ for a zero-threshold, two-way, driftless case before adding thresholds and lags.
- Backtest IM: count the MPOR moves that exceed it, as Lesson 2.40 counts VaR exceedances, over non-overlapping 10-day windows.
- Check that a threshold or MTA can only raise exposure, and that an independent amount can only lower it.
- Recompute IM in a stressed calibration and compare it with today's calibration. The gap is the margin call that stress would bring.

**When the model fails.** Three failures sit inside these numbers. First, volatility can double during the MPOR, after IM was set. IM is still 1.8537, but the exposure left after it rises from 0.0027 to 0.0964, 36 times as much. If the dealer's IM model then recalibrates, IM rises to 3.7074, an extra call of 1.8537 that arrives exactly when markets are stressed. That is procyclicality: margin meant to contain credit risk creates a liquidity need. Liability-driven investment funds met the variation-margin form of the same problem in 2022, when a fast rise in yields brought calls on their hedges. Second, the simplest classical model assumes all trade payments stop when the MPOR starts. Andersen, Pykhtin and Sokol (2017) show that more realistic assumptions about what happens during the MPOR give significantly higher exposure. One mechanism is easy to see: the surviving party may keep paying scheduled flows while the defaulter has stopped paying and posting. If Cedar pays a cash flow of 1 during the MPOR and the margin does not follow, the year-1 EE rises from 0.3179 to 1.0399 with VM only, and from 0.0027 to 0.0578 with IM. Third, the normal quantile understates fat tails, as the recipe shows. Calibrating IM to a stress period, as the standard requires, addresses the first and third failures partly; nothing in a 10-day quantile addresses the second.

**What to report.** State the agreement's terms (one-way or two-way, thresholds, MTA, independent amount, eligible collateral), the MPOR and why, the IM model and its calibration window, and IM backtest results. Report the stressed IM next to today's IM, and say which payments the exposure model lets through during the MPOR.""",
        "formula": 'E(t)=\\max\\big(V(t)-V(t-\\delta)-IM,\\,0\\big),\\qquad EE_{\\text{VM}}=\\sigma\\sqrt{\\delta}\\,\\varphi(0),\\qquad IM=z_{0.99}\\,\\sigma\\sqrt{\\delta},\\qquad EE_{\\text{IM}}=\\sigma\\sqrt{\\delta}\\,\\big[\\varphi(k)-k(1-\\Phi(k))\\big],\\qquad K=\\sqrt{\\textstyle\\sum_k WS_k^2+\\sum_{k\\neq l}\\rho_{kl}WS_kWS_l}',
        "language": 'python',
        "code": r"""from math import sqrt, exp

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

# E[max(m + s Z, 0)] for a normal shock with mean m and standard deviation s.
def call0(m, s):
    return m * Phi(m / s) + s * dens(m / s)

sigma = 4.0
mpor = 10 / 252
z99 = 2.326348
s_m = sigma * sqrt(mpor)
print("Value volatility over the MPOR:", f"{s_m:.4f}")
print("EE at year 1 without margin:", f"{sigma * dens(0.0):.4f}")
ee_vm = s_m * dens(0.0)
print("EE with two-way daily VM:", f"{ee_vm:.4f}")
print("Reduction from VM percent:", f"{(1 - ee_vm / (sigma * dens(0.0))) * 100:.1f}")

# One-way VM (the counterparty posts, Cedar never does): no collateral when V(t - MPOR) <= 0.
s_u = sigma * sqrt(1 - mpor)
low = 0.0
h = 0.01
for i in range(600):
    u = -6.0 + (i + 0.5) * h
    low += call0(u, s_m) * dens(u / s_u) / s_u * h
print("EE with one-way VM at year 1:", f"{0.5 * ee_vm + low:.4f}")

# Initial margin: the 99% quantile of the MPOR value change.
im = z99 * s_m
print("IM at 99 percent over 10 days:", f"{im:.4f}")
print("EE after VM and IM:", f"{call0(-im, s_m):.4f}")

# Failure 1: volatility doubles during the MPOR; the IM was set before.
print("EE after IM, volatility doubled:", f"{call0(-im, 2 * s_m):.4f}")
im2 = z99 * 2 * s_m
print("Recalibrated IM:", f"{im2:.4f}")
print("Extra IM call:", f"{im2 - im:.4f}")

# Failure 2: Cedar pays a cash flow of 1 during the MPOR and the margin does not follow.
print("EE with a payment of 1, VM only:", f"{call0(1.0, s_m):.4f}")
print("EE with a payment of 1, VM and IM:", f"{call0(1.0 - im, s_m):.4f}")

# SIMM-style aggregation with INVENTED risk weights and correlation (not SIMM parameters).
ws1 = 0.012 * 50
ws2 = -0.008 * 45
rho = 0.7
print("Weighted sensitivity 2y:", f"{ws1:.4f}")
print("Weighted sensitivity 10y:", f"{ws2:.4f}")
print("Aggregated margin, correlation 0.7:", f"{sqrt(ws1 * ws1 + ws2 * ws2 + 2 * rho * ws1 * ws2):.4f}")
print("Sum of absolute weighted sensitivities:", f"{abs(ws1) + abs(ws2):.4f}")
print("Aggregated margin, correlation 0:", f"{sqrt(ws1 * ws1 + ws2 * ws2):.4f}")

# Threshold and MTA: the Risk Lab's table for a net value of 90.
def vm(v, thr, mta):
    call = max(v - thr, 0)
    if call < mta:
        call = 0
    return call

print("Exposure, H 20 MTA 5:", 90 - vm(90, 20, 5))
print("Exposure, H 88 MTA 5:", 90 - vm(90, 88, 5))
print("Exposure, H 20 MTA 5 IA 10:", max(90 - vm(90, 20, 5) - 10, 0))""",
        "expected": None,
        "task": "A second swap with the dealer is worth 0 today with value volatility 6 (USD million a year), under two-way daily VM with zero threshold, and the dealer's documented dispute process implies an MPOR of 15 business days (δ = 15/252). (a) Compute the MPOR volatility, the two-way VM exposure, and its reduction against the unmargined year-1 EE. (b) Compute the 99% IM (z = 2.326348) and the exposure left after it. (c) Volatility rises by half during the MPOR, after IM was set: recompute the exposure left, the recalibrated IM and the extra call. (d) Aggregate weighted sensitivities of 0.5 and 0.4 with an invented correlation of 0.4, and compare with their sum. Explain why a longer MPOR raises both the exposure and the IM, and why that IM rise arrives at a bad time if stress is what lengthens the MPOR.",
        "solution": '(a) σ√δ = 6√(15/252) = 1.4639, so the two-way VM exposure is 1.4639 × 0.3989 = 0.5840 at every date, against 6 × 0.3989 = 2.3937 unmargined at year 1, a reduction of 75.6%. (b) IM = 2.326348 × 1.4639 = 3.4054, and the exposure left is 1.4639 × [φ(2.3263) − 2.3263 × 0.01] = 0.0050. (c) With volatility × 1.5 the MPOR standard deviation is 2.1958, k = 3.4054/2.1958 = 1.5509, and the exposure left rises to 0.0572, more than eleven times as much. A recalibrated IM is 5.1081, an extra call of 1.7027. (d) K = √(0.25 + 0.16 + 2 × 0.4 × 0.5 × 0.4) = √0.57 = 0.7550, against 0.9 summed: same-sign sensitivities diversify only through a correlation below 1. Both the VM exposure and the IM scale with √δ, so going from 10 to 15 days raises each by √1.5 = 1.22 times. Stress is what lengthens the MPOR, through disputes and slower close-outs, and stress is also when volatility rises, so the extra IM is called just when funding is hardest to find.',
        "questions": [
            ('A swap worth 0 today has driftless normal value changes with annual volatility 9 (USD million). It is under two-way daily variation margin with zero threshold, and the margin period of risk is 7 business days (δ = 7/252). What is its expected exposure at any future date?', '0.60', '1.50', '3.59', 'The MPOR volatility is 9√(7/252) = 9 × 0.1667 = 1.50, and with two-way VM the exposure is the positive part of the MPOR move, so EE = 1.50 × φ(0) = 1.50 × 0.3989 = 0.60. The figure 1.50 is the MPOR standard deviation itself, not the mean of its positive part. The figure 3.59 is the unmargined year-1 EE, 9 × 0.3989.'),
            ('Why does a one-way collateral agreement, in which only the counterparty posts, give Cedar a lower expected exposure than a two-way agreement with the same zero threshold and MPOR?', 'Under two-way terms Cedar can lose collateral it posted', 'One-way terms require independent amounts on every trade', 'One-way terms make the counterparty post more when it owes', 'Under two-way VM, Cedar posts when it is out of the money; if the value then moves in its favour during the MPOR, Cedar has posted more than it owes, and the excess is lost in the default. Under one-way terms Cedar never posts, so in those states it is owed little and loses nothing. Independent amounts are not implied by the one-way design, and the counterparty posts the same variation margin under both agreements when it owes; the difference lies entirely in what Cedar posts.'),
            ("Over the margin period of risk, a netting set's value change is normal with mean 0 and standard deviation 2 (USD million). Initial margin is set at the 99% quantile, z = 2.326, on top of zero-threshold VM. What expected exposure remains?", '0.007', '0.020', '0.042', 'IM = 2.326 × 2 = 4.652, so k = 2.326 and EE = 2 × [φ(2.326) − 2.326 × (1 − Φ(2.326))] = 2 × (0.02665 − 0.02326) = 0.0068. The figure 0.020 multiplies the 1% breach probability by the standard deviation, which is not the expected excess. The figure 0.042 is the remaining exposure for a 95% IM (k = 1.645), not a 99% one.'),
            ('Two weighted sensitivities in one bucket are 0.8 and −0.6 (USD million), and their correlation is 0.5. What is the aggregated margin K = √(ΣWS² + 2ρ·WS₁·WS₂)?', '0.72', '1.40', '1.00', 'K = √(0.64 + 0.36 + 2 × 0.5 × 0.8 × (−0.6)) = √(1.00 − 0.48) = √0.52 = 0.721. The figure 1.40 adds absolute values and ignores the hedge. The figure 1.00 assumes zero correlation, √(0.64 + 0.36), and so gives no credit for the offsetting signs.'),
        ],
        "references": [
            ('BCBS and IOSCO 2020 · Margin requirements for non-centrally cleared derivatives', 'https://www.bis.org/publications/202004-standards-margin-requirements-non-centrally-cleared-derivatives.pdf'),
            ('ISDA 2026 · ISDA SIMM Methodology, version 2.9+2606 (an industry methodology, not a regulation)', 'https://www.isda.org/a/ZYxiE/ISDA-SIMM_v2.92606_PUBLIC.pdf'),
            ('Andersen, Pykhtin and Sokol 2017 · Rethinking the margin period of risk', 'https://doi.org/10.21314/jcr.2016.218'),
            ('Gibson 2005 · Measuring counterparty credit exposure to a margined counterparty (FEDS 2005-50)', 'https://www.federalreserve.gov/econres/feds/measuring-counterparty-credit-exposure-to-a-margined-counterparty.htm'),
        ],
        "terms": [
            ('Margin period of risk (MPOR)', 'The time between the last margin payment a defaulting counterparty makes and the close-out of its trades; collateral is frozen while the value keeps moving.'),
            ('Initial margin (IM)', 'Collateral posted on top of variation margin to cover a large move in value over the margin period of risk, typically a 99% ten-day quantile.'),
            ('Threshold and minimum transfer amount', 'The threshold is the exposure left uncollateralized by agreement; the minimum transfer amount is the smallest call that will be made.'),
        ],
    },
    {
        "id": '39.5',
        "part": 2,
        "title": 'Wrong-way risk: when exposure and default move together',
        "objective": "Model the dependence between exposure and default with a one-factor Gaussian copula, derive the expected exposure given default, compare it with the worst-case bound and the Risk Lab's tail scenario, and report wrong-way risk as a range.",
        "principle": r"""Lesson 39.2 priced CVA under one assumption that made it simple: default is independent of exposure. Wrong-way risk is the failure of that assumption in the costly direction. The exposure tends to be large exactly when the counterparty is most likely to default.

**General, specific and right-way risk.**
- **General wrong-way risk** arises when exposure and the counterparty's credit quality depend on the same market factors. A trade whose value to Cedar rises when commodity prices fall, faced with a commodity producer whose revenue falls at the same time, is an example.
- **Specific wrong-way risk** arises from the structure of the trade itself: protection bought on a name closely tied to the seller, a put on the counterparty's own shares, or collateral issued by the counterparty.
- **Right-way risk** is the opposite. A producer that sells its output forward owes Cedar most when prices are high, which is also when its revenue is strong.

The Basel Framework's chapter CRE53, on internal models for counterparty credit risk, addresses wrong-way risk.

**CVA without independence.** The CVA integral of Lesson 39.2 becomes
$$\text{CVA}=(1-R)\int_0^T\mathbb{E}\big[E(t)\,\big|\,\tau=t\big]\,DF(t)\,dPD(t),$$
so the expected exposure must be computed conditional on default. Everything turns on how the default time and the value are joined.

**A one-factor Gaussian copula.** Take a one-period version: default by year 1, exposure measured at year 1. Let a latent variable $Z\sim N(0,1)$ drive default, with default when $Z\le k$ and $k=\Phi^{-1}(PD)$, so that the default probability is unchanged. Write the value as $V(1)=V+\sigma W$ with $W\sim N(0,1)$ and $\text{corr}(W,-Z)=\rho$, that is $W=-\rho Z+\sqrt{1-\rho^2}\,\varepsilon$. A positive $\rho$ makes the value high when $Z$ is low, which is when default happens. For a normal variable truncated above at $k$, $\mathbb{E}[Z\mid Z\le k]=-h$ and $\text{Var}(Z\mid Z\le k)=1-h(h+k)$, with $h=\varphi(k)/\Phi(k)$. Therefore
$$\mathbb{E}[V(1)\mid\text{default}]=V+\sigma\rho h,\qquad \text{SD}[V(1)\mid\text{default}]=\sigma\sqrt{1-\rho^2h(h+k)}.$$
The conditional distribution is not normal: it mixes normals over the truncated $Z$. A normal with these two moments gives a moment-matched EE, $m\,\Phi(m/s)+s\,\varphi(m/s)$, which is an approximation. The exact conditional EE integrates the normal-model call over the default region:
$$EE_{\text{def}}=\frac{1}{\Phi(k)}\int_{-\infty}^{k}\Big[(V-\sigma\rho z)\,\Phi\Big(\tfrac{V-\sigma\rho z}{\sigma\sqrt{1-\rho^2}}\Big)+\sigma\sqrt{1-\rho^2}\,\varphi\Big(\tfrac{V-\sigma\rho z}{\sigma\sqrt{1-\rho^2}}\Big)\Big]\varphi(z)\,dz.$$

**Hazard-rate dependence.** Hull and White (2012) take another route. They let the hazard rate depend on the simulated value of the portfolio, for example $\lambda(t)=\exp\big(a(t)+b\,V(t)\big)$, where $a(t)$ is fitted so that the model still reproduces the counterparty's credit spreads and $b>0$ expresses wrong-way risk. The two models embody different dependence structures, so the same intuition about "how wrong-way" gives different numbers in each.

**Bounds.** If the marginal laws of exposure and default time are known but their dependence is not, the worst case puts default on the largest exposures. For one period with a normal value, defaults then occur in the top $PD$ share of values, and the expected exposure given default is $V+\sigma h$ whenever those values are positive. Glasserman and Yang (2018) bound CVA over all dependence structures consistent with given marginals, and show how to tighten the bounds by penalizing dependence far from a reference model.

**Evidence.** All figures come from a theoretical model, a Gaussian copula applied to a synthetic trade; the correlation is an assumption, not an estimate, and nothing here is calibrated or historical.""",
        "case": r"""Cedar's trade B1 with **Birch Plantations** is a three-year trade worth $V=2$ (USD million) with value volatility $\sigma=4$ a year. This lesson takes its first year as the one period: default by year 1 and exposure at year 1. Its value to Cedar rises when commodity prices fall, the move that also cuts Birch's revenue, so a positive $\rho$ is plausible. Birch's spread is 300 bp, so its hazard is $\lambda=0.03/0.6=0.05$.

**Step 1: the default threshold.** $PD=1-e^{-0.05}=0.048771$. The runtime has no inverse normal, so $k=-1.656893$ is entered as a literal and checked: $\Phi(k)=0.048771$. Then $h=\varphi(k)/\Phi(k)=2.0731$.

**Step 2: the conditional moments at $\rho=0.5$.** The conditional mean is $V+\sigma\rho h=2+4(0.5)(2.0731)=6.1462$. The conditional standard deviation is $\sigma\sqrt{1-\rho^2h(h+k)}=4\sqrt{1-0.25\times2.0731\times(2.0731-1.6569)}=3.5424$: knowing that Birch defaulted moves the value up and narrows it a little.

**Step 3: expected exposure given default.** The unconditional EE is 2.7912, the Lesson 39.1 figure. Given default, the moment-matched EE is 6.2056, and Simpson's rule on the exact integral, with 200 intervals, gives 6.2046. The ratio to the unconditional EE is 2.223. The moment-matching error, 0.0010, is far smaller than the effect being measured.

**Step 4: right-way risk.** At $\rho=-0.5$ the moment-matched EE given default is 0.5918 and the exact one 0.5901. The exposure is small when Birch fails.

**Step 5: the worst case and the lab's scenario.** If Birch defaulted exactly in the 4.88% of scenarios with the highest values, the EE given default would be $V+\sigma h=2+4\times2.0731=10.2924$. The Risk Lab's wrong-way scenario instead averages the worst 10% of exposures, and its closed-form analogue here is $V+\sigma\,\varphi(1.2816)/0.1=2+4\times1.75498=9.0199$. The two differ because the lab fixes the share of paths in which default happens, not the dependence. A 10% tail is wider than Birch's 4.88% default probability, so it is not the bound for this counterparty.

**Step 6: what it does to CVA.** The year-1 CVA term, $(1-R)\times PD\times EE\times DF(1)$, is 0.0793 under independence, 0.1762 at $\rho=0.5$ and 0.2923 in the worst case.""",
        "workflow": r"""**Tools.** A copula model is easy to simulate, and a simulation checks the quadrature. The recipe draws the latent default variable and the value jointly and conditions on default:

```python
import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(11)
n, rho = 2_000_000, 0.5
k = norm.ppf(1 - np.exp(-0.05))                     # default threshold, -1.6569
z = rng.standard_normal(n)
w = -rho * z + np.sqrt(1 - rho**2) * rng.standard_normal(n)
exposure = np.maximum(2.0 + 4.0 * w, 0.0)
default = z <= k
print(round(default.mean(), 4), round(exposure[default].mean(), 2), round(exposure.mean(), 2))
# 0.0489 6.2 2.79
```

The default frequency reproduces the 4.88% marginal, and the conditional mean exposure matches the exact 6.2046 within simulation error. Only about 97,500 of the two million draws default, so conditional estimates need many paths or importance sampling. In a full exposure engine, the copula correlates each counterparty's default driver with the risk factors of its trades at every date, and the CVA sum uses the conditional EE date by date. The Hull and White approach instead weights each path's default probability by $\exp(b\,V(t))$ and rescales so that the spreads are still matched.

**The Risk Lab.** The Risk Lab's wrong-way figure is a scenario, not a model. It assumes the counterparty defaults only in the worst `tail` share of paths at each date (10% by default), takes the mean exposure of those paths as EE, and can multiply the spread. It shows how much adverse dependence could matter at a chosen severity; it does not estimate the dependence. The lab reports this as a wrong-way CVA and a peak wrong-way EE over the trade's life, not as a year-1 figure; for the three-year B1 the peak falls at maturity. To compare with this lesson, enter a one-year version of B1 (`maturity_years` 1), so that the peak is the year-1 value. Its numbers will then differ from this lesson's copula: a peak wrong-way EE of about 9.02, before simulation error, against 6.21 at $\rho=0.5$. Setting `tail` to Birch's one-year default probability, 0.0488, brings it close to the worst-case 10.29.

**Diagnostics.**
- Check that $\rho=0$ reproduces the independent EE and CVA exactly, and that the simulated default frequency matches the marginal PD.
- Compare the moment-matched and exact conditional EE; if they differ materially, use the exact integral or simulation.
- Check that every conditional EE lies below the worst-case bound for the same marginals.
- Report how CVA changes per 0.1 of $\rho$, as a sensitivity rather than a point estimate.

**When the model fails.** The correlation is not identified. Birch has never defaulted, and a single counterparty can default only once, so its own history cannot pin down $\rho$. Proxies, such as the correlation between Birch's spread and commodity prices, measure co-movement in normal times, not dependence at default. Yet the answer depends on $\rho$ almost entirely. The expected exposure given default is 0.5918, 2.7912 and 6.2056 at $\rho=-0.5$, 0 and 0.5, a factor of ten across a range of correlations that the data cannot rule out, and the year-1 CVA term runs from 0.0793 under independence to 0.2923 in the worst case. The honest output is a range with the worst case beside it, and a limit set on the range, not on the independent number. Specific wrong-way risk is worse still. If Birch posts its own shares as collateral, no correlation of market factors captures the fact that the collateral loses its value in the very event it protects against. Such trades need separate treatment, not a higher $\rho$.

**What to report.** Give CVA under independence, at a stated range of $\rho$, and at the worst-case bound. Name the model (copula or hazard-rate dependence) and the source of the assumed $\rho$, and flag trades with specific wrong-way risk separately.""",
        "formula": 'k=\\Phi^{-1}(PD),\\quad h=\\frac{\\varphi(k)}{\\Phi(k)},\\qquad \\mathbb{E}[V(1)\\mid\\text{def}]=V+\\sigma\\rho h,\\qquad \\text{SD}[V(1)\\mid\\text{def}]=\\sigma\\sqrt{1-\\rho^2h(h+k)},\\qquad EE_{\\text{def}}\\le V+\\sigma h\\ \\ \\text{if}\\ V-\\sigma k\\ge0',
        "language": 'python',
        "code": r"""from math import sqrt, exp

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

# E[max(m + s Z, 0)]
def call0(m, s):
    return m * Phi(m / s) + s * dens(m / s)

v = 2.0
s = 4.0
lam = 0.05
pd = 1 - exp(-lam)
k = -1.656893          # inverse normal of pd, given as a literal (the runtime has none)
print("PD by year 1:", f"{pd:.6f}")
print("Phi(k) check:", f"{Phi(k):.6f}")
h = dens(k) / Phi(k)
print("Inverse Mills ratio h:", f"{h:.4f}")

# Value at year 1 is V + s W, with corr(W, -Z) = rho; default when Z <= k.
# Moment-matched conditional normal, then the exact conditional EE by Simpson's rule.
def ee_mm(rho):
    m = v + s * rho * h
    sd = s * sqrt(1 - rho * rho * h * (h + k))
    return call0(m, sd)

def ee_exact(rho):
    n = 200
    step = (k + 8.0) / n
    total = 0.0
    for i in range(n + 1):
        z = -8.0 + i * step
        w = 2.0
        if i % 2 == 1:
            w = 4.0
        if i == 0:
            w = 1.0
        if i == n:
            w = 1.0
        total += w * call0(v - s * rho * z, s * sqrt(1 - rho * rho)) * dens(z)
    return total * step / 3 / Phi(k)

rho = 0.5
print("Conditional mean, rho 0.5:", f"{v + s * rho * h:.4f}")
print("Conditional SD, rho 0.5:", f"{s * sqrt(1 - rho * rho * h * (h + k)):.4f}")
ee0 = call0(v, s)
ee_up = ee_mm(0.5)
print("EE unconditional:", f"{ee0:.4f}")
print("EE given default, rho 0.5, moment-matched:", f"{ee_up:.4f}")
print("EE given default, rho 0.5, exact:", f"{ee_exact(0.5):.4f}")
print("Wrong-way ratio, rho 0.5:", f"{ee_up / ee0:.3f}")
print("EE given default, rho -0.5, moment-matched:", f"{ee_mm(-0.5):.4f}")
print("EE given default, rho -0.5, exact:", f"{ee_exact(-0.5):.4f}")

# Bounds and the lab's scenario.
print("Perfect dependence bound:", f"{v + s * h:.4f}")
z90 = 1.281552
print("Mean of the worst 10 percent of exposures:", f"{v + s * dens(z90) / 0.1:.4f}")

# First-year CVA term at 300 bp, recovery 0.4, 3 percent discounting.
df = exp(-0.03)
print("Year-1 CVA term, independent:", f"{0.6 * pd * ee0 * df:.4f}")
print("Year-1 CVA term, rho 0.5:", f"{0.6 * pd * ee_up * df:.4f}")
print("Year-1 CVA term, worst case:", f"{0.6 * pd * (v + s * h) * df:.4f}")""",
        "expected": None,
        "task": "Cedar's trade C3 with Cemara Pension is worth 0.5 (USD million) with value volatility 5 over one year; Cemara's spread is 150 bp and recovery 40%, so its hazard is 0.025. (a) Compute the one-year PD and the threshold k (use k = −1.965294, and check Φ(k)), and h. (b) Compute the moment-matched EE given default at ρ = −0.3, 0, 0.3, 0.5 and 0.6, and the exact value at ρ = 0.6 by quadrature or simulation. (c) Compute the worst-case EE given default and the mean of the worst 10% of exposures. (d) Compute the year-1 CVA term (3% discounting) under independence, at ρ = 0.6 and in the worst case. Explain why the wrong-way ratio at ρ = 0.5 is larger here than Birch's 2.223 at the same ρ, and what range you would report.",
        "solution": "(a) PD = 1 − e^(−0.025) = 0.024690, Φ(−1.965294) = 0.024690, and h = φ(k)/Φ(k) = 2.3425. (b) The conditional mean is 0.5 + 5ρ(2.3425) and the SD 5√(1 − ρ²h(h + k)), with h(h + k) = 0.8836. The moment-matched EE given default is 0.7726 at ρ = −0.3, 2.2547 at ρ = 0 (the unconditional EE), 4.5540 at ρ = 0.3, 6.5043 at ρ = 0.5 and 7.5831 at ρ = 0.6; the exact value at ρ = 0.6 is 7.5812. (c) The worst case is 0.5 + 5 × 2.3425 = 12.2126, and the mean of the worst 10% of exposures is 0.5 + 5 × 1.7550 = 9.2749. (d) The year-1 CVA term 0.6 × 0.024690 × EE × e^(−0.03) is 0.0324 under independence, 0.1090 at ρ = 0.6 and 0.1756 in the worst case. At ρ = 0.5 the ratio is 6.5043/2.2547 = 2.88, against Birch's 2.22 at the same ρ, for two reasons. Default is rarer (2.47% against 4.88%), so conditioning on it shifts Z further (h = 2.34 against 2.07). And today's value is small relative to the volatility, so the unconditional EE is low and the shift raises it proportionally more. At ρ = 0.6 the ratio reaches 3.36. Report the CVA term across ρ from −0.3 to 0.6, from 0.0111 at ρ = −0.3 to 0.1090 at ρ = 0.6, with the worst case of 0.1756 beside it.",
        "questions": [
            ("In a one-factor Gaussian copula, a trade's value at one year is V + σW with V = 0 and σ = 5, and corr(W, −Z) = 0.4, where default occurs when Z ≤ k. Given h = φ(k)/Φ(k) = 2.0, what is the expected value of the trade conditional on default?", '4.0', '2.0', '0.0', 'Conditional on Z ≤ k, E[Z] = −h, so E[W] = −ρE[Z] = ρh = 0.4 × 2.0 = 0.8, and the conditional mean value is 0 + 5 × 0.8 = 4.0. The figure 2.0 is σρ, which leaves out how far the truncation moves Z. The figure 0.0 is the unconditional mean, which is correct only under independence.'),
            ("Cedar buys a put option on Alder Bank's own shares from Alder Bank itself. How should this exposure be classified?", 'Specific wrong-way risk, tied to Alder itself', 'General wrong-way risk, through equity markets', 'Right-way risk, since the put pays in stress', "The put is worth most when Alder's share price collapses, which is exactly when Alder is likely to default, and the link comes from the trade's own structure, so it is specific wrong-way risk. General wrong-way risk works through shared market factors, which understates the link here. It is not right-way risk: paying off in Alder's distress is precisely what makes the exposure large when the payer fails."),
            ("A counterparty's one-year default probability is 10%, so k = −1.2816 and φ(k) = 0.1755. A trade's value at one year is normal with mean 1 and standard deviation 3. If default happened exactly in the 10% of scenarios with the highest trade values, what would the expected exposure given default be?", '6.27', '1.76', '4.84', 'With defaults in the top 10% of values, E[value | default] = 1 + 3 × φ(1.2816)/0.10 = 1 + 3 × 1.755 = 6.27, and all those values are positive, so this is the EE given default: the worst-case bound. The figure 1.76 is the unconditional EE, 1 × Φ(1/3) + 3 × φ(1/3), the independent case. The figure 4.84 is the 90% quantile, 1 + 3 × 1.2816, the edge of the tail rather than its mean.'),
            ("For a one-year version of Birch's trade, the Risk Lab's wrong-way scenario with a 10% tail gives a peak wrong-way expected exposure of about 9.02, while a Gaussian copula with ρ = 0.5 gives 6.21 at year 1. Why do the two differ?", 'The lab fixes the default paths; the copula fixes ρ', "The lab's monthly grid misstates year-1 exposure", "The copula leaves out Birch's spread, unlike the lab", "The lab assumes default happens only in the worst 10% of paths and averages their exposure, so it fixes the share of defaulting paths at a chosen severity. The copula fixes a correlation and keeps the 4.88% default probability, which gives a milder conditional exposure at ρ = 0.5. The grid does not affect a year-1 figure, and the copula does use Birch's spread, through k = Φ⁻¹(PD)."),
        ],
        "references": [
            ('Hull and White 2012 · CVA and wrong-way risk', 'https://doi.org/10.2469/faj.v68.n5.6'),
            ('Glasserman and Yang 2018 · Bounding wrong-way risk in CVA calculation', 'https://doi.org/10.1111/mafi.12141'),
            ('Basel Committee on Banking Supervision · Basel Framework, CRE: chapter CRE53 on internal models for counterparty credit risk', 'https://www.bis.org/committees/bcbs/basel-framework/standard/cre'),
        ],
        "terms": [
            ('Wrong-way risk', 'The tendency of exposure to a counterparty to be large when that counterparty is likely to default; general when shared market factors drive both, specific when the trade itself links them.'),
            ('Right-way risk', 'The opposite dependence: exposure tends to be small when the counterparty is weak, as with a producer that sells its output forward.'),
            ('Gaussian copula', "A way to join two distributions, here default and trade value, by correlating normal variables that drive each, while leaving each one's own distribution unchanged."),
        ],
    },
    {
        "id": '39.6',
        "part": 2,
        "title": "Liquidity risk: funding spirals, the LCR's caps and survival horizons",
        "objective": 'Build a liquidity coverage ratio from haircuts, caps, run-off rates and the inflow cap, compute a survival horizon from dated flows, and explain why the two can disagree and how margin spirals drain liquidity.',
        "principle": r"""Lesson 18.4 introduced the liquidity coverage ratio, and Lesson 22.7 separated a liquidity failure from a solvency failure. Lesson 39.4 showed margin calls turning credit risk into a demand for cash. This lesson builds the regulatory ratio piece by piece, shows what it cannot see, and adds the measure that sees timing.

**Two kinds of liquidity.** Market liquidity is the ease of selling an asset without moving its price. Funding liquidity is the ease of borrowing against it. Brunnermeier and Pedersen (2009) show that, under certain conditions, the two reinforce each other. When traders' funding tightens they sell, which lowers prices and market liquidity. Lower prices cause losses that tighten funding further, the loss spiral. More volatile prices raise margins, which tightens funding again, the margin spiral. Under those conditions, margins that rise with volatility are destabilizing for exactly this reason.

**The LCR.** The Basel Committee's 2013 liquidity coverage ratio compares a stock of high-quality liquid assets (HQLA) with net cash outflows over a 30-calendar-day stress scenario:
$$\text{LCR}=\frac{\text{HQLA}}{\text{Outflows}-\min(\text{Inflows},\,0.75\times\text{Outflows})}.$$
The ratio should be at least 100% in normal times, and a bank may draw on its stock during stress. Its pieces are these.
- **HQLA.** Level 1 assets, such as cash, central bank reserves and qualifying sovereign securities, take no haircut. Level 2A assets take a 15% haircut. Level 2B assets take larger ones, such as 50% for qualifying corporate debt and 25% for qualifying residential mortgage-backed securities. After haircuts, Level 2 may be at most 40% of the stock and Level 2B at most 15%.
- **The caps.** The standard's Annex 1 enforces them with two adjustments, using adjusted amounts: after haircuts, and after unwinding short-term secured funding, secured lending and collateral swap transactions that exchange HQLA. With no such transactions, as in this lesson, the adjusted amounts are simply the post-haircut amounts:
$$A_{15}=\max\Big(L_{2B}-\tfrac{15}{85}(L_1+L_{2A}),\ L_{2B}-\tfrac{15}{60}L_1,\ 0\Big),\qquad A_{40}=\max\Big(L_{2A}+L_{2B}-A_{15}-\tfrac{2}{3}L_1,\ 0\Big),$$
and $\text{HQLA}=L_1+L_{2A}+L_{2B}-A_{15}-A_{40}$.
- **Outflows.** Run-off rates are applied to balances. Stable retail deposits usually take 5% (3% where supervisors allow it under further criteria), less stable retail deposits at least 10%, and unsecured wholesale funding from financial institutions that is not held for operational purposes 100%. For derivatives, the outflow includes the largest absolute net 30-day collateral flow realised during the preceding 24 months, the standard's look-back for margin calls.
- **Inflows.** Inflows can offset at most 75% of outflows, so the stock must always cover at least a quarter of them.

**What the ratio does not see.** The LCR nets flows over 30 days and says nothing about when they fall. A survival horizon does. Given daily outflows $O_d$ and inflows $I_d$, it is the number of days before the cumulative net outflow first exceeds the liquid stock:
$$SH=\min\Big\{n:\ \sum_{d\le n}(O_d-I_d)>\text{HQLA}\Big\}-1.$$
The first breach is what counts: inflows that arrive later do not undo it, however large they are.

**Contingency funding.** Supervisory guidance asks for more than a ratio. The Basel Committee's 2008 Principles for Sound Liquidity Risk Management and Supervision call for a liquidity risk tolerance, a cushion of liquid assets, severe stress scenarios, management of intraday liquidity and collateral, and a robust, operational contingency funding plan. They note that in the 2007–08 turmoil such plans were not always linked to stress-test results. In the United States, SR 10-6, the interagency policy statement on funding and liquidity risk management, stresses cash-flow projections, diversified funding, stress testing, a cushion of liquid assets and a formal contingency funding plan. An addendum in 2023 reinforced that depository institutions should maintain actionable contingency funding plans.

**Evidence.** The numbers come from a theoretical construction: the standard's formula applied to a synthetic balance sheet. The run-off rates are the standard's parameters, not estimates of how any bank's depositors behave.""",
        "case": r"""Cedar Bank, the desk's fictional parent, holds Level 1 assets of 60, Level 2A securities of 30 and qualifying Level 2B corporate bonds of 20 (market values, USD million). Its stressed balances are 400 of stable retail deposits, 300 of less stable retail deposits and 70 of non-operational wholesale funding from financial firms. Contractual inflows over the next 30 days are 50.

**Step 1: the stock of HQLA.** The haircuts leave $L_{2A}=30\times0.85=25.50$ and $L_{2B}=20\times0.5=10.00$. Both cap adjustments are zero: $L_{2B}-\tfrac{15}{85}(L_1+L_{2A})=10-15.09<0$ and $L_{2B}-\tfrac{15}{60}L_1=10-15<0$, so $A_{15}=0$, and $L_{2A}+L_{2B}=35.5$ is below $\tfrac23L_1=40$, so $A_{40}=0$. The stock is 95.50. Level 2 is 37.2% of it and Level 2B 10.5%, inside the 40% and 15% caps.

**Step 2: outflows.** $\text{Outflows}=400\times5\%+300\times10\%+70\times100\%=20+30+70=120.00$. The wholesale funding from financial firms is the smallest balance and the largest outflow.

**Step 3: inflows and the ratio.** The inflow cap is three quarters of outflows, 90, so all 50 count. Net cash outflows are 70.00, and $\text{LCR}=95.5/70=136.4\%$.

**Step 4: a survival horizon.** Now give the same flows dates. Stressed outflows are front-loaded at 25, 30, 20, 15 and 10 on days 1 to 5. The remaining 20 of outflows and all 50 of inflows fall later in the month. The cumulative outflow is 25, 55, 75, 90 and then 100.00 on day 5, above the stock of 95.50. The survival horizon is 4 days, and the shortfall on day 5 is 4.50. The 20 still to come and the late inflows leave the 30-day net at 70 and the LCR at 136.4%.

**Step 5: a margin spiral in miniature.** A trading affiliate has capital of 10 and borrows against a position at a 10% margin, so it can hold 100.00. The price falls 2%: it loses 2, its capital is 8, and the position is worth 98. At an unchanged 10% margin, it can hold only 80, a forced sale of 18.00. If the lender also raises the margin to 12.5% because volatility rose, it can hold only 64, a forced sale of 34.00. The margin channel nearly doubles the selling, and that selling is what pushes the price down further.""",
        "workflow": r"""**Tools.** A liquidity ladder is a dated table, and pandas handles it well. The recipe below rebuilds Step 4 with the remaining outflows spread over the month and the inflows arriving from day 11, then computes both measures:

```python
import pandas as pd

days = pd.RangeIndex(1, 31, name="day")
out = pd.Series(0.0, index=days)
out.loc[1:5] = [25.0, 30.0, 20.0, 15.0, 10.0]          # front-loaded stressed outflows
out.loc[6:30] = 20.0 / 25                              # the remaining 20, spread out
inflow = pd.Series(0.0, index=days)
inflow.loc[11:30] = 50.0 / 20                          # inflows arrive late
stock = 95.5
net_cum = (out - inflow).cumsum()
first_breach = net_cum[net_cum > stock].index.min()
print(first_breach - 1)                                # survival horizon: 4 days
lcr = stock / (out.sum() - min(inflow.sum(), 0.75 * out.sum()))
print(round(lcr * 100, 1))                             # 136.4
```

A real ladder runs by currency and by legal entity, includes intraday needs, and dates contingent flows such as margin calls with the help of the exposure engine of Lessons 39.1 and 39.4.

**The Risk Lab.** The Risk Lab's liquidity section measures market liquidity: liquidity-adjusted VaR, days to liquidate at a participation cap, and market impact. It has no LCR, no dated funding ladder and no survival horizon. Those come from the worksheet or from your own computer.

**Diagnostics.**
- Recompute the stock with the Annex 1 adjustments every time; a stock that breaches a cap silently overstates the ratio.
- Check that every asset counted is unencumbered and under the treasury's control, and that it can actually be sold or repoed in the stated time.
- Compute the LCR by significant currency and by entity, and test how much of it rests on the inflow cap.
- Run the ladder under several timing profiles and report the shortest survival horizon, not the average.
- Compare deposit concentration with the run-off categories, as Lesson 18.4 did.

**When the model fails.** The ratio can pass while the bank fails. In Step 4, Cedar Bank reports an LCR of 136.4% and still runs out of liquid assets on day 5: cumulative outflows reach 100 against a stock of 95.50, a shortfall of 4.50. The 20 of outflows still to come and all 50 of inflows arrive later in the month, so the 30-day net outflow stays at 70 and the ratio never notices. Three assumptions make it worse in practice. First, run-off rates are standard parameters; concentrated, uninsured depositors who talk to each other can leave faster than any category assumes. Second, the stock is valued as if it could be sold at its post-haircut value, but in the margin spiral of Step 5 everyone sells the same assets at once. Third, the LCR's derivatives look-back uses the past 24 months, so a book whose margin risk has grown recently is understated. A contingency funding plan should be sized on the dated ladder under the harshest profile, and it should say which actions raise cash on which day.

**What to report.** Give the LCR with every component: haircuts, cap adjustments, outflows by category, inflows and whether the cap binds. Add the survival horizon under at least two timing profiles, and the contingency actions with their lead times.""",
        "formula": '\\text{LCR}=\\frac{L_1+L_{2A}+L_{2B}-A_{15}-A_{40}}{O-\\min(I,\\,0.75\\,O)},\\qquad A_{15}=\\max\\big(L_{2B}-\\tfrac{15}{85}(L_1+L_{2A}),\\,L_{2B}-\\tfrac{15}{60}L_1,\\,0\\big),\\qquad A_{40}=\\max\\big(L_{2A}+L_{2B}-A_{15}-\\tfrac23L_1,\\,0\\big),\\qquad SH=\\min\\Big\\{n:\\sum_{d\\le n}(O_d-I_d)>\\text{HQLA}\\Big\\}-1',
        "language": 'python',
        "code": r"""# Stock of HQLA after haircuts, with the Basel LCR Annex 1 caps (no secured funding to unwind).
def hqla(l1, l2a, l2b):
    adj15 = max(l2b - 15 / 85 * (l1 + l2a), l2b - 15 / 60 * l1, 0.0)
    adj40 = max(l2a + l2b - adj15 - 2 / 3 * l1, 0.0)
    return l1 + l2a + l2b - adj15 - adj40

l1 = 60.0
l2a = 30.0 * (1 - 0.15)
l2b = 20.0 * (1 - 0.50)
stock = hqla(l1, l2a, l2b)
print("Level 2A after haircut:", f"{l2a:.2f}")
print("Level 2B after haircut:", f"{l2b:.2f}")
print("Stock of HQLA:", f"{stock:.2f}")
print("Level 2 share of the stock percent:", f"{(l2a + l2b) / stock * 100:.1f}")
print("Level 2B share of the stock percent:", f"{l2b / stock * 100:.1f}")

# Thirty-day stressed flows.
outflows = 400 * 0.05 + 300 * 0.10 + 70 * 1.00
inflows = min(50.0, 0.75 * outflows)
net = outflows - inflows
print("Total outflows:", f"{outflows:.2f}")
print("Inflows after the 75 percent cap:", f"{inflows:.2f}")
print("Net cash outflows:", f"{net:.2f}")
print("LCR percent:", f"{stock / net * 100:.1f}")

# Survival horizon: the same flows, front-loaded (outflows on days 1-5, inflows after day 5).
daily = [25.0, 30.0, 20.0, 15.0, 10.0]
cum = 0.0
survive = 0
gap = 0.0
breached = 0
for d in range(5):
    cum += daily[d]
    if breached == 0:
        if cum > stock:
            breached = 1
            gap = cum - stock
        else:
            survive = d + 1
print("Cumulative outflow by day 5:", f"{cum:.2f}")
print("Survival horizon in days:", survive)
print("Shortfall on day 5:", f"{gap:.2f}")
print("Outflows still to come after day 5:", f"{outflows - cum:.2f}")

# A margin spiral: capital 10 supports a position of capital / margin.
cap = 10.0
pos0 = cap / 0.10
loss = 0.02 * pos0
cap1 = cap - loss
held = pos0 * 0.98
print("Position before the shock:", f"{pos0:.2f}")
print("Forced sale, loss only:", f"{held - cap1 / 0.10:.2f}")
print("Forced sale, loss and margin to 12.5 percent:", f"{held - cap1 / 0.125:.2f}")""",
        "expected": None,
        "task": 'A second fictional subsidiary holds Level 1 assets of 40, Level 2A securities of 30 and Level 2B corporate bonds of 30 (market values, USD million). Its stressed balances are stable retail deposits of 500, less stable retail deposits of 200 and non-operational wholesale funding from financial institutions of 30. Its largest net 30-day derivative collateral outflow in the past 24 months was 12, and contractual inflows are 80. (a) Apply the haircuts and the Annex 1 caps to compute the stock of HQLA. (b) Compute outflows, capped inflows, net outflows and the LCR, with and without the derivatives look-back. (c) Outflows of 30, 20, 15 and 10 fall on days 1 to 4, the remaining 12 later, and all inflows after day 10: compute the survival horizon. (d) Explain how a ratio above 300% can coexist with a survival horizon of a few days, and which number a contingency funding plan should be built on.',
        "solution": '(a) After haircuts, Level 2A is 25.5 and Level 2B is 15. The 15% cap adjustment is max(15 − 15/85 × 65.5, 15 − 15/60 × 40, 0) = max(3.44, 5, 0) = 5. The 40% cap adjustment is max(25.5 + 15 − 5 − 2/3 × 40, 0) = 8.83. HQLA = 40 + 25.5 + 15 − 5 − 8.83 = 66.67, against 80.5 without the caps; Level 2 is now exactly 40% of the stock and Level 2B exactly 15%. (b) Outflows are 25 + 20 + 30 + 12 = 87. Inflows are capped at 0.75 × 87 = 65.25, below the 80 contracted, so net outflows are 21.75 and the LCR is 66.67/21.75 = 306.5%. Without the look-back, outflows are 75, inflows are capped at 56.25 and the LCR is 355.6%. (c) Cumulative outflows are 30, 50, 65 and 75. The stock covers the first three days (65 ≤ 66.67) but not the fourth, so the survival horizon is 3 days. (d) The LCR lets inflows offset up to 75% of outflows whenever in the month they arrive, and it nets the whole 30 days; here the inflows are large and late. The survival horizon uses the dates. A contingency funding plan should be built on the dated ladder: it must show which actions raise enough cash by day 4, such as drawing committed lines, borrowing against the 13.83 of post-haircut assets that the caps exclude from the stock, or using central bank facilities.',
        "questions": [
            ('A bank holds Level 1 assets of 50, Level 2A securities of 20 and qualifying Level 2B corporate bonds of 10 (market values). Haircuts are 0%, 15% and 50%. What is its stock of HQLA after haircuts and the 40% and 15% caps?', '72.0', '80.0', '68.5', 'After haircuts the amounts are 50, 17 and 5, a total of 72.0. Level 2 is 22/72 = 30.6% and Level 2B is 5/72 = 6.9%, so neither cap binds. The figure 80.0 ignores the haircuts. The figure 68.5 swaps them, applying 50% to Level 2A and 15% to Level 2B.'),
            ("A bank's LCR is 140%, yet a dated cash-flow ladder shows its liquid assets running out on day 6 of a stress. How can both be true?", 'The LCR nets 30 days of flows and ignores when they fall', 'The ladder applies the 75% inflow cap, while the LCR does not', 'The LCR counts Level 2 assets that the ladder excludes', 'The LCR compares the stock with net outflows over the whole 30 days, so outflows concentrated in the first week and inflows arriving later net out. The ladder dates each flow and finds the day the stock is exhausted. The 75% inflow cap belongs to the LCR, not to a ladder, and both measures can use the same stock of assets.'),
            ('A bank has HQLA of 60, stressed 30-day outflows of 200 and contractual inflows of 180. What is its LCR?', '120%', '300%', '30%', 'Inflows are capped at 0.75 × 200 = 150, so net outflows are 200 − 150 = 50 and the LCR is 60/50 = 120%. The figure 300% ignores the cap (60/20). The figure 30% divides by gross outflows and ignores inflows altogether. The cap guarantees that the stock covers at least a quarter of outflows.'),
            ("A bank's liquid stock is 50. Its stressed net outflows on days 1 to 5 are 12, 15, 10, 8 and 9, and nothing arrives in that time. What is its survival horizon?", '4 days', '5 days', '3 days', 'Cumulative net outflows are 12, 27, 37, 45 and 54. The stock of 50 covers the first four days (45 ≤ 50) but not the fifth (54 > 50), so the survival horizon is 4 days. Five days would require the stock to cover 54. Three days stops one day early: after day 4 the bank still has 5 left.'),
        ],
        "references": [
            ('Brunnermeier and Pedersen 2009 · Market liquidity and funding liquidity', 'https://doi.org/10.1093/rfs/hhn098'),
            ('Basel Committee on Banking Supervision 2013 · Basel III: the liquidity coverage ratio and liquidity risk monitoring tools', 'https://www.bis.org/publications/201301-standards-basel-iii-liquidity-coverage-ratio-and-liquidity-risk-monitoring-tools.pdf'),
            ('Basel Committee on Banking Supervision 2008 · Principles for sound liquidity risk management and supervision', 'https://www.bis.org/publications/200809-guidelines-principles-sound-liquidity-risk-management-and-supervision'),
            ('Federal Reserve SR 10-6 (revised 1 August 2023) · Interagency policy statement on funding and liquidity risk management', 'https://www.federalreserve.gov/boarddocs/srletters/2010/sr1006.htm'),
        ],
        "terms": [
            ('High-quality liquid assets (HQLA)', 'Assets that can be turned into cash quickly at little loss even in stress, counted after haircuts and within caps on the lower-quality levels.'),
            ('Survival horizon', "The number of days a bank's liquid assets can cover its cumulative stressed net outflows, flow by flow and day by day."),
            ('Liquidity spiral', 'The feedback in which funding strains force sales, sales lower prices and raise margins, and both strain funding further.'),
        ],
    },
    {
        "id": '39.7',
        "part": 2,
        "title": 'Stress and reverse stress testing: plausibility and breaking scenarios',
        "objective": "Measure a scenario's plausibility by its Mahalanobis distance, derive the most plausible scenario that breaks a linear book, search a nonlinear book numerically, and set the work inside a stress-testing governance framework.",
        "principle": r"""Lesson 2.26 framed stress testing as historical replay, hypothetical scenarios and reverse stress tests, and showed where square-root-of-time scaling fails. This lesson turns reverse stress testing into a calculation and adds the governance that makes any stress test usable.

**Frameworks.** The Basel Committee's 2018 Stress testing principles replaced its 2009 principles. They are set deliberately at a high level and cover the core elements of a framework: objectives, governance, policies, processes, methodology, resources and documentation. In the United States, SR 12-7 (2012) is supervisory guidance for banking organizations with more than USD 10 billion in total consolidated assets. It sets five principles. A framework should be tailored to the organization's exposures, activities and risks; use several conceptually sound approaches; be forward-looking and flexible; produce results that are clear, actionable, well supported and used in decisions; and sit under strong governance and internal controls. The guidance names reverse stress testing among the approaches to consider, and asks firms to evaluate how capital and liquidity interact.

**Severity needs plausibility.** A forward scenario fixes shocks and computes a loss. Any loss can be produced by a large enough shock, so a scenario is informative only if its plausibility is stated. Let $s$ be a vector of standardized risk-factor moves with correlation matrix $\Sigma$, modelled as normal. The density falls with the Mahalanobis distance
$$d(s)=\sqrt{s^\top\Sigma^{-1}s},$$
so $d$ ranks scenarios by plausibility. For $n$ factors $d^2$ is chi-squared with $n$ degrees of freedom; in two dimensions, the chance of a scenario at least as far out as $r$, in any direction, is $e^{-r^2/2}$. That chance depends on the number of factors: the same distance of 4.59 corresponds to odds of $p=2.7\times10^{-5}$ with two factors but 0.021 with ten. Breuer et al. (2009) call this dimensional dependence and build their measure to avoid it, so lead with the distance itself and, for a linear book, with the chance that the loss reaches $L$, which does not depend on the factor count. They also make plausibility operational: they define a region of plausible scenarios from the risk-factor distribution and search it systematically for the worst loss.

**Reverse stress as an optimization.** Reverse the question: among scenarios that lose $L$, which is the most plausible?
$$\min_s\ s^\top\Sigma^{-1}s\quad\text{subject to}\quad \ell(s)=L.$$
For a linear loss $\ell(s)=a^\top s$, the first-order condition is $\Sigma^{-1}s=\tfrac{\mu}{2}\,a$, so $s$ is proportional to $\Sigma a$. Imposing $a^\top s=L$ fixes the scale:
$$s^*=\frac{L\,\Sigma a}{a^\top\Sigma a},\qquad d(s^*)=\frac{L}{\sqrt{a^\top\Sigma a}}.$$
Here $a^\top\Sigma a$ is the variance of the loss, so the distance is the number of loss standard deviations needed to reach $L$. The breaking scenario points along $\Sigma a$, not along $a$. Breuer et al. (2009) give the reason: given a move in one factor, the most plausible move of the others is their conditional mean, which for standardized normal factors is the correlation times that move. A correlated factor therefore comes along with the stressed one, and the scenario tilts toward it.

**Nonlinear books.** When the loss is nonlinear, the surface $\ell(s)=L$ is curved. The problem must then be solved numerically, and it can have several local minima, each a distinct way to break the book; all of them must be found and reported. A linearization at zero sees only the slope and can miss the curvature entirely. Plausibility itself also rests on a model. Glasserman, Kang and Kang (2015) select stress scenarios by empirical likelihood, judging which scenario of a given severity is most likely from historical data rather than from a normal distribution.

**Evidence.** All numbers come from a theoretical model, a normal distribution of standardized factors, applied to a synthetic book; the correlations are assumptions, and none of the scenarios is a historical replay.""",
        "case": r"""Cedar's desk summarizes its book by two standardized weekly risk factors: $x$, a credit-spread factor, and $y$, a volatility factor, each with unit standard deviation. To first order the book loses $\ell=3x+2y$ (USD million). In stress the two factors have correlation 0.5. The desk asks for the most plausible scenario that costs $L=20$, its loss limit.

**Step 1: the ingredients.** $\Sigma a=(3+0.5\times2,\ 0.5\times3+2)=(4.0000,\ 3.5000)$ and $a^\top\Sigma a=3\times4+2\times3.5=19.0000$.

**Step 2: the breaking scenario.** $s^*=\frac{20}{19}(4,\,3.5)=(4.2105,\ 3.6842)$. Its loss is 20.0000 by construction, and its distance is $d(s^*)=20/\sqrt{19}=4.5883$, which the explicit inverse confirms from the scenario itself. The scenario is not "all credit": the volatility factor carries almost as much of the move as the credit factor, because given a credit move the most plausible volatility move is half of it, its conditional mean at a correlation of 0.5.

**Step 3: how plausible.** In two dimensions the chance of a scenario at least this far out, in any direction, is $e^{-4.5883^2/2}=2.682\times10^{-5}$; its base-10 logarithm is −4.5715. That is not the chance of losing 20. The loss $a^\top s$ is normal with standard deviation $\sqrt{19}$, so it reaches 20 with probability $P(a^\top s\ge20)=1-\Phi(4.5883)=2.2\times10^{-6}$, about twelve times less. The region beyond the ellipse surrounds it on every side, while losses of 20 or more occupy only the half-plane beyond the tangent line at the breaking scenario. Either way, the distance turns a scenario into a statement of odds that a board can act on.

**Step 4: a forward scenario for comparison.** The hypothetical scenario "both factors at +3" sounds severe, yet it loses only 15.0000 at a distance of 3.4641. A scenario list without distances cannot say whether it is severe enough or too severe.

**Step 5: a convex book.** Suppose the true loss is $\ell=x+y+0.8x^2$. A linearization at zero sees $a=(1,1)$ and puts the breaking scenario at $(10.0000,\ 10.0000)$, at distance 11.5470; the true loss there is 100.0000, five times the limit. Scanning $x$ from −7 to 7 in steps of 0.01, with $y=20-x-0.8x^2$ so that the loss is exactly 20, finds the most plausible breaking scenario at $x=4.10$, $y=2.4520$, at distance 4.1262. A second local minimum breaks the book with both factors falling: $x=-5.96$, $y=-2.4573$, at distance 5.9905, where the convex term alone creates the loss.

**Step 6: a calm-period correlation.** With a calm-period correlation of −0.5 instead of 0.5, the linear book's breaking scenario becomes $(5.7143,\ 1.4286)$ at distance 7.5593, with a chance of $p=3.905\times10^{-13}$ (base-10 logarithm −12.4084). Under the stressed correlation of 0.5, that same scenario sits at distance 5.9476, and the true breaking scenario is at 4.5883.""",
        "workflow": r"""**Tools.** For a nonlinear book, the reverse stress test is a constrained optimization. `scipy.optimize.minimize` with an equality constraint solves it; start it near each place where the book could break:

```python
import numpy as np
from scipy.optimize import minimize

sigma = np.array([[1.0, 0.5], [0.5, 1.0]])
inv = np.linalg.inv(sigma)
loss = lambda s: s[0] + s[1] + 0.8 * s[0] ** 2
cons = {"type": "eq", "fun": lambda s: loss(s) - 20.0}
for start in ([3.0, 3.0], [-5.0, -3.0]):             # one start near each local minimum
    res = minimize(lambda s: s @ inv @ s, x0=np.array(start), constraints=[cons], method="SLSQP")
    print(np.round(res.x, 3), round(float(np.sqrt(res.fun)), 4))
# [4.103 2.433] 4.1261    [-5.956 -2.422] 5.9904
```

The continuous optima agree with the worksheet's grid to the grid's resolution. With many factors, replace the grid by multi-start optimization, and replace the normal distance by a fatter-tailed or empirical measure of plausibility where the data support one. The loss function should be the full revaluation of the book, not a sensitivity summary, wherever positions are nonlinear.

**The Risk Lab.** The Risk Lab runs forward hypothetical scenarios: instantaneous shocks to equity, rates, credit spreads, commodities, FX, volatility, correlation and market liquidity, applied together. It refuses historical scenarios, because it holds no validated historical data and does not invent historical shock sizes. It has no reverse stress test. The breaking scenarios and distances in this lesson come from the worksheet; you can then translate a breaking scenario's factor moves into the lab's shock units, such as basis points of spread and a volatility multiplier, and enter them as a forward scenario to see their effect on the rest of a risk report.

**Diagnostics.**
- Check that each breaking scenario reproduces the target loss in a full revaluation, not only in the approximation that found it.
- Search for every local minimum: rerun the optimizer from several starting points, and report each one with its distance.
- Recompute the distances under calm and stressed correlations, and report both.
- Report the distance first and, for a linear book, the chance that the loss reaches the threshold. Give chi-squared odds ($e^{-d^2/2}$ in two dimensions) only with the number of factors stated, because they change with it, and say what model the odds assume.
- Record who chose the scenarios, the loss threshold and the correlations, and when they were last challenged, as the governance frameworks ask.

**When the model fails.** Two failures in this lesson are large. The first is linearization. For the convex book, the slope at zero puts the breaking scenario at distance 11.5470, so far out that the desk would call it impossible: a scenario that far out has a chance near $e^{-66.7}$. The true surface breaks at distance 4.1262, at $(4.10,\ 2.4520)$, and the linear model's own scenario $(10,\ 10)$ would actually lose 100, five times the limit. The model did not merely misjudge the odds; it pointed at the wrong scenario. A second local minimum, with both factors falling, breaks the book at 5.9905 and is invisible to any linear analysis. The second failure is the correlation. Estimated in a calm period at −0.5, the correlation makes the linear book look as if breaking it needed a scenario at distance 7.5593, one with a chance of $p=3.905\times10^{-13}$ of lying that far out. Under the stressed correlation of 0.5 the breaking scenario is at 4.5883, with $p=2.682\times10^{-5}$, more than seven orders of magnitude more likely. This lesson assumes the correlation is higher in stress; if that is right, the calm estimate fails exactly when the test matters. Whether measured crisis correlations really rise needs care, as Lesson 3.31 discussed, which is one more reason to report the distance under both.

**What to report.** For each breaking scenario, give the factor moves, the loss under full revaluation, the distance and implied odds with the model behind them, and the correlations used. State how many starting points were searched and how many local minima were found, and how the scenarios connect to capital and liquidity actions.""",
        "formula": 'd(s)=\\sqrt{s^\\top\\Sigma^{-1}s},\\qquad \\min_s s^\\top\\Sigma^{-1}s\\ \\ \\text{s.t.}\\ \\ \\ell(s)=L,\\qquad s^*=\\frac{L\\,\\Sigma a}{a^\\top\\Sigma a},\\quad d(s^*)=\\frac{L}{\\sqrt{a^\\top\\Sigma a}}\\ \\ \\text{for}\\ \\ell(s)=a^\\top s',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log

# Two standardized factors with correlation rho; Mahalanobis distance by the explicit 2x2 inverse.
def dist(x, y, rho):
    return sqrt((x * x - 2 * rho * x * y + y * y) / (1 - rho * rho))

# Linear book: loss = a1 x + a2 y. Most plausible scenario that loses L: s* = L Sigma a / (a' Sigma a).
def reverse(a1, a2, rho, loss):
    sa1 = a1 + rho * a2
    sa2 = rho * a1 + a2
    q = a1 * sa1 + a2 * sa2
    return [loss * sa1 / q, loss * sa2 / q, q, loss / sqrt(q)]

rho = 0.5
r = reverse(3.0, 2.0, rho, 20.0)
print("Sigma a, first component:", f"{1 * 3.0 + rho * 2.0:.4f}")
print("Sigma a, second component:", f"{rho * 3.0 + 1 * 2.0:.4f}")
print("a' Sigma a:", f"{r[2]:.4f}")
print("Breaking scenario x:", f"{r[0]:.4f}")
print("Breaking scenario y:", f"{r[1]:.4f}")
print("Loss at the breaking scenario:", f"{3 * r[0] + 2 * r[1]:.4f}")
print("Mahalanobis distance:", f"{r[3]:.4f}")
print("Distance check from the scenario:", f"{dist(r[0], r[1], rho):.4f}")
print("Chance of a scenario at least this far out:", f"{exp(-r[3] * r[3] / 2):.3e}")
print("Chance, base-10 logarithm:", f"{-r[3] * r[3] / 2 / log(10):.4f}")

# The chance that the loss itself reaches 20: a' s is normal with variance a' Sigma a.
def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

print("Chance the loss reaches 20:", f"{1 - Phi(r[3]):.1e}")

# A forward hypothetical scenario for comparison: both factors at +3.
print("Loss at (3, 3):", f"{3 * 3.0 + 2 * 3.0:.4f}")
print("Distance of (3, 3):", f"{dist(3.0, 3.0, rho):.4f}")

# Failure 1: a convex book, loss = x + y + 0.8 x^2, linearized at zero.
lin = reverse(1.0, 1.0, rho, 20.0)
print("Linearized breaking scenario x:", f"{lin[0]:.4f}")
print("Linearized distance:", f"{lin[3]:.4f}")
print("True loss at the linearized scenario:", f"{lin[0] + lin[1] + 0.8 * lin[0] * lin[0]:.4f}")

# Grid on the true loss surface: for each x, y = 20 - x - 0.8 x^2 puts the loss exactly at 20.
best = 1000.0
bx = 0.0
by = 0.0
nbest = 1000.0
nx = 0.0
ny = 0.0
for i in range(1401):
    x = -7.0 + i * 0.01
    y = 20.0 - x - 0.8 * x * x
    d = dist(x, y, rho)
    if d < best:
        best = d
        bx = x
        by = y
    if x < 0:
        if d < nbest:
            nbest = d
            nx = x
            ny = y
print("Grid breaking scenario x:", f"{bx:.2f}")
print("Grid breaking scenario y:", f"{by:.4f}")
print("Grid distance:", f"{best:.4f}")
print("Second minimum x:", f"{nx:.2f}")
print("Second minimum y:", f"{ny:.4f}")
print("Second minimum distance:", f"{nbest:.4f}")

# Failure 2: a calm-period correlation of -0.5 for the linear book.
calm = reverse(3.0, 2.0, -0.5, 20.0)
print("Calm-correlation scenario x:", f"{calm[0]:.4f}")
print("Calm-correlation scenario y:", f"{calm[1]:.4f}")
print("Calm-correlation distance:", f"{calm[3]:.4f}")
print("Calm-correlation chance:", f"{exp(-calm[3] * calm[3] / 2):.3e}")
print("Calm-correlation chance, base-10 logarithm:", f"{-calm[3] * calm[3] / 2 / log(10):.4f}")
print("Calm scenario's distance under correlation 0.5:", f"{dist(calm[0], calm[1], rho):.4f}")""",
        "expected": None,
        "task": "A second desk's book loses ℓ = 2x + 4y (USD million) in two standardized factors with a stressed correlation of 0.3, and its loss limit is 25. (a) Compute Σa, aᵀΣa, the most plausible breaking scenario and its Mahalanobis distance. (b) Suppose the true loss is 2x + 4y + 0.5y². Scan y from −15 to 10 in steps of 0.01, setting x = (25 − 4y − 0.5y²)/2, and find the breaking scenario and distance on each side of y = 0. Compare with the linearized distance. (c) Recompute the linear book's distance with a calm-period correlation of −0.2. (d) Explain which of the three distances a board should see and why.",
        "solution": '(a) Σa = (2 + 0.3 × 4, 0.3 × 2 + 4) = (3.2, 4.6) and aᵀΣa = 2 × 3.2 + 4 × 4.6 = 24.8. The breaking scenario is s* = (25/24.8)(3.2, 4.6) = (3.2258, 4.6371) at distance 25/√24.8 = 5.0201. (b) The linearization at zero has the same slope (2, 4), so it reports the same 5.0201. On the true surface the scan finds the most plausible breaking scenario at y = 3.64, x = 1.9076, at distance 3.7391: the convexity in y makes breaking easier than the linear model says. On the negative side, the most plausible breaking scenario is at y = −12.32, x = −0.8056, at distance 12.6871, where the convex term alone produces the loss; it is far less plausible, but it is a distinct way to break the book. (c) With correlation −0.2, aᵀΣa = 4 + 16 − 2 × 0.2 × 8 = 16.8, and the distance is 25/√16.8 = 6.0994. (d) The board should see the nonlinear, stressed-correlation figure of 3.7391, because it uses the full loss and the correlation assumed for stress. The other two figures overstate the distance and so understate the risk; they belong in the report as sensitivities.',
        "questions": [
            ('A book loses ℓ = 2x + y in two independent standardized factors. Which scenario is the most plausible one that loses 10?', '(4.0, 2.0)', '(5.0, 0.0)', '(3.33, 3.33)', 'With Σ = I, s* = L·a/(aᵀa) = 10 × (2, 1)/5 = (4, 2), at distance √20 = 4.47. The scenario (5, 0) also loses 10, but its distance is 5.00, so it is less plausible. The equal shocks (3.33, 3.33) lose 10 at distance 4.71. Spreading the move in proportion to the sensitivities minimizes the distance.'),
            ('Why can linearizing a convex book at zero make its reverse stress test badly wrong?', 'It ignores curvature, so it can point at a far, wrong scenario', 'It overweights curvature, so every breaking scenario looks near', 'It changes the correlation matrix that defines the distances', 'A linearization keeps only the slope at zero. For a convex loss, large moves lose more than the slope says, so the true surface breaks much nearer the origin, and possibly in directions the slope never suggests, such as both factors falling. The distance definition and the correlation matrix are unchanged; it is the loss surface that is wrong.'),
            ('A book loses ℓ = x + y in two standardized factors with correlation 0.8. What is the Mahalanobis distance of the most plausible scenario that loses 6?', '3.16', '4.24', '9.49', 'aᵀΣa = 1 + 1 + 2 × 0.8 = 3.6, so d = 6/√3.6 = 3.16, at the scenario (3, 3). The figure 4.24 assumes independence, 6/√2. The figure 9.49 uses a correlation of −0.8, 6/√0.4. With strongly positive correlation the factors move together, so a joint move of 3 each is quite plausible.'),
            ('In a model with two standardized, jointly normal risk factors, what is the chance that a scenario lies at a Mahalanobis distance of at least 3, in any direction?', '1.1%', '0.27%', '0.13%', 'In two dimensions d² is chi-squared with 2 degrees of freedom, so P(d ≥ 3) = e^(−9/2) = 0.0111, about 1.1%. The figure 0.27% is the one-dimensional chance of a move beyond 3 standard deviations in either direction, and 0.13% the one-sided version; both understate how often a two-factor scenario lands that far out.'),
        ],
        "references": [
            ('Basel Committee on Banking Supervision 2018 · Stress testing principles', 'https://www.bis.org/publications/201810-guidelines-stress-testing-principles'),
            ('Federal Reserve SR 12-7 · Supervisory guidance on stress testing for banking organizations with more than USD 10 billion in total consolidated assets', 'https://www.federalreserve.gov/supervisionreg/srletters/sr1207.htm'),
            ('Breuer et al. 2009 · How to find plausible, severe, and useful stress scenarios', 'https://www.ijcb.org/journal/v5n3/how-find-plausible-severe-and-useful-stress-scenarios'),
            ('Glasserman, Kang and Kang 2015 · Stress scenario selection by empirical likelihood', 'https://doi.org/10.1080/14697688.2014.926019'),
        ],
        "terms": [
            ('Reverse stress test', 'A stress test that starts from an unacceptable outcome, such as a loss limit, and searches for the scenarios that would cause it.'),
            ('Mahalanobis distance', 'A measure of how far a scenario lies from the centre of the risk-factor distribution, in standard deviations that account for correlations.'),
            ('Breaking scenario', 'The most plausible combination of risk-factor moves that produces a given loss; a nonlinear book can have several.'),
        ],
    },
    {
        "id": '39.8',
        "part": 2,
        "title": 'Model risk management and validation of an exposure model under SR 26-2',
        "objective": 'Classify an exposure and CVA model under SR 26-2, validate it by benchmarking, sensitivity analysis and a backtest, and explain why agreeing implementations say nothing about wrong assumptions.',
        "principle": r"""Lesson 3.31 used SR 26-2 as a template for a validation memo. This lesson applies the guidance to the exposure and CVA model of Lessons 39.1 and 39.2: classify the model, challenge it, and test it against outcomes.

**What SR 26-2 is.** The Federal Reserve, the OCC and the FDIC issued it on 17 April 2026. It supersedes and replaces SR 11-7 (2011) and SR 21-8 (2021). The cover letter says the agencies clarified model risk management principles and emphasized a risk-based approach, tailored to a banking organization's model risk profile and to the size and complexity of its operations. The letter expects the guidance to be most relevant to banking organizations with more than USD 30 billion in total assets. The guidance sets no enforceable standards, and it says that non-compliance will not result in supervisory criticism, although a footnote adds that supervisory action may still follow violations of law or unsafe or unsound practices that stem from weak model risk management. In this course it is a discipline to borrow, not a compliance claim.

**What counts as a model.** SR 26-2 defines a model as a complex quantitative method, system or approach that applies statistical, economic or financial theories to process input data into quantitative estimates. It excludes simple arithmetic calculations, such as those in spreadsheets, and deterministic rule-based processes with no such theory behind them, and it leaves generative and agentic AI models out of its scope. Cedar's exposure engine is a model. The spreadsheet that adds its CVA lines by counterparty is not, although it still needs controls.

**Risk and materiality.** The guidance describes model risk as the potential for adverse financial consequences from decisions based on model output. It is influenced by a model's inherent risk, its exposure, its purpose and its use. Inherent risk reflects the assumptions, the complexity, the quality of inputs and data constraints. Purpose, together with exposure, determines materiality, and models that help meet regulatory requirements or manage financial risk exposures are generally of greater risk. A firm may deem some models immaterial and then mainly identify and monitor them. It should also consider aggregate risk: models that share assumptions, data or methods can fail together. Tiering rules are the firm's own design; the guidance does not prescribe them.

**Effective challenge and validation.** Effective challenge is critical analysis by objective experts who evaluate model risk and effect appropriate changes, from development through monitoring; it needs the expertise, the independence, and the organizational standing and influence to effect change. Validation has three components.
- **Conceptual soundness:** assess and document the design, including key modelling choices, assumptions, qualitative judgments and data selection, as well as construction and developmental testing; benchmarking to other models may be more practical than evaluating theory.
- **Outcomes analysis:** compare model outputs with real-world outcomes, for example by back-testing or outlier analysis. Persistent deviations outside the firm's performance thresholds may warrant adjustment, recalibration or redevelopment.
- **Ongoing monitoring:** check that the model still performs as expected as products, exposures, activities, clients, data relevance and market conditions change. A model that does not may warrant overlays, adjustment or redevelopment.

The guidance also covers a model inventory with enough information to understand risks individually and in aggregate, documentation, and vendor and third-party models, which still need validation and monitoring. It does not set a fixed annual review cycle.

**Testing outcomes.** For an exposure model, the outcome is the realized change in a netting set's value. With one-day forecasts of the $q$-quantile on non-overlapping days, a correct model produces exceedances that are independent Bernoulli($p$) draws with $p=1-q$, and the Kupiec test of Lesson 2.40 applies:
$$LR=-2\ln\big[(1-p)^{n-x}p^{x}\big]+2\ln\big[(1-\hat p)^{n-x}\hat p^{x}\big],\qquad \hat p=x/n,$$
which is approximately $\chi^2_1$ under a correct model. Longer horizons measured every day overlap, which makes the exceedances dependent, so the $\chi^2_1$ cutoff no longer applies. If a normal model's quantile $z_q\sigma_m$ is exceeded at a rate $\hat p$, it sits at $\Phi^{-1}(1-\hat p)$ true standard deviations, so the volatility is understated by a factor of about $z_q/\Phi^{-1}(1-\hat p)$.

**Model uncertainty as a number.** Cont (2006) measures model uncertainty by the range of values that a set of plausible models, each consistent with market prices, assigns to an instrument. Glasserman and Xu (2014) bound a risk measure over all models within a relative-entropy distance of a baseline model. Both turn "the model may be wrong" into a figure that a validation report can carry.

**Evidence.** The closed form is a theoretical model; the 200-draw simulation is a synthetic experiment with a stated seed; and the 27 backtest exceedances are a synthetic outcome invented for the exercise, not historical observations.""",
        "case": r"""Cedar's independent model risk team validates the exposure model of Lesson 39.1, a driftless normal value with $\sigma=4$ for trade A1 ($V=2$), which feeds CVA and PFE limits.

**Step 1: classification.** The engine applies financial theory to inputs to produce estimates, so it is a model. Its purpose, valuation adjustments and credit limits, concerns financial risk exposures, and its exposure covers every uncollateralized netting set. Cedar's own tiering policy therefore puts it in the highest tier. The spreadsheet that sums CVA by counterparty is simple arithmetic: it is not a model, but it is reconciled every month.

**Step 2: benchmark the implementation.** The closed form gives $EE(1)=2.7912$. An independent simulation with 200 normal draws, from a linear congruential generator with seed 39 and the Box–Muller transform, gives 2.9276 with a standard error of 0.1980. The theoretical standard error for 200 draws is 0.2104. The gap is 0.689 standard errors, so the code reproduces its formula.

**Step 3: sensitivity.** With volatility 25% lower or higher, $EE(1)$ is 2.4534 or 3.1522, and the CVA at 100 bp on the annual grid is 0.0783 or 0.1063, against 0.0921 at $\sigma=4$. The output moves roughly linearly with volatility, with an elasticity of about 0.5 for EE and 0.6 for CVA, so $\sigma$ is the assumption to test.

**Step 4: outcomes analysis.** Over 250 non-overlapping days, the model's one-day 95% quantile of the netting set's value change was exceeded 27 times, against 12.5 expected. Then
$$LR=-2\ln\big[0.95^{223}\,0.05^{27}\big]+2\ln\big[0.892^{223}\,0.108^{27}\big]=13.4897,$$
far above the 5% critical value of 3.8415, with a p-value of 0.00024. The binomial z-score is 4.2078. The model is rejected.

**Step 5: what the rejection implies.** An exceedance rate of 10.8% means the model's 95% quantile sits at $z=1.237235$ true standard deviations (check: $\Phi(1.237235)=0.8920$). The volatility is therefore understated by a factor of $z_{0.95}/z=1.644854/1.237235=1.3295$. If the same understatement holds at longer horizons, scaling $\sigma$ by that factor makes $EE(1)$ 3.2698 and the CVA 0.1109 instead of 0.0921. The validation team records the finding, recommends an interim overlay on volatility while the model is redeveloped, and sets a monitoring trigger on the rolling exceedance count.""",
        "workflow": r"""**Tools.** The outcomes tests need nothing beyond scipy. The recipe below reproduces Step 4 and adds the exact one-sided binomial test, which does not rely on the $\chi^2$ approximation:

```python
import numpy as np
from scipy.stats import binomtest, chi2

n, x, p = 250, 27, 0.05
pi_hat = x / n
lr = -2 * ((n - x) * np.log(1 - p) + x * np.log(p)) + 2 * ((n - x) * np.log(1 - pi_hat) + x * np.log(pi_hat))
print(round(lr, 4), round(chi2.sf(lr, 1), 5))                        # 13.4897 0.00024
print(round(binomtest(x, n, p, alternative="greater").pvalue, 5))    # 0.00016
```

Add Christoffersen's independence test from Lesson 2.40 to check whether exceedances cluster. For multi-day horizons, use non-overlapping windows, or a test that allows for the overlap. Keep the validation record in the model inventory: the model's purpose, tier, owner, validator, findings, overlays and monitoring triggers.

**The Risk Lab.** The Risk Lab's documentation lists the same benchmark check as Step 2 among its tests: with one uncollateralized trade, its simulated EE must match the closed form within simulation error. It performs no outcomes analysis, because it ships no realized market data. Steps 4 and 5 are worksheet work, or work on your own data.

**Diagnostics.**
- **Implementation:** benchmark against an independent implementation, written by someone else, with a different random generator, and report gaps in standard errors.
- **Conceptual soundness:** list each assumption (driftless, normal, constant volatility, bullet profile, independence of default) with its effect and the evidence for it.
- **Sensitivity:** move each input by a stated amount and rank the inputs by their effect on the outputs that matter, here CVA and the 95% PFE.
- **Outcomes:** use one-day, non-overlapping exceedance counts with the Kupiec test; add an independence test; state the power, that is, how large a misspecification the sample could detect.
- **Monitoring:** set triggers, such as a rolling 250-day exceedance count above a threshold, and say what happens when one fires.

**When the model fails.** The backtest rejects the model, with a Kupiec statistic of 13.4897 against a critical value of 3.8415, although the simulation matched the closed form to within 0.689 standard errors (a standard error of about 0.20 on an EE of 2.79). The two checks answer different questions. The benchmark shows that the code computes the formula; it cannot show that the formula describes the world, because both implementations share the same assumption of a normal value with volatility 4. Two programs that agree on a wrong assumption are wrong together. The outcomes test is the only one that touches reality, and it says the volatility is too low by a factor of about 1.33, which means a CVA of 0.1109 rather than 0.0921, 20% more than the model reports. A passed backtest is weaker evidence than a failed one: with 250 observations, when the true volatility is 15% above the model's, the model's 95% quantile is exceeded 7.6% of the time, and the Kupiec test rejects it in only about 45% of samples, as the assignment illustrates. And had the team tested daily against a one-year PFE, overlapping windows would have made the exceedances dependent and the $\chi^2_1$ cutoff meaningless.

**What to report.** A validation report gives the model's purpose and tier, the assumptions and their evidence, the benchmark results with standard errors, the sensitivity ranking, the outcomes tests with sample, horizon and power, the findings with severities, any overlays and their size, and the monitoring triggers. It should say that it applies SR 26-2 as a framework, not that the firm complies with it.""",
        "formula": 'LR=-2\\ln\\big[(1-p)^{n-x}p^{x}\\big]+2\\ln\\big[(1-\\hat p)^{n-x}\\hat p^{x}\\big]\\ \\sim\\ \\chi^2_1,\\qquad \\hat p=\\frac{x}{n},\\qquad \\frac{\\sigma_{\\text{true}}}{\\sigma_{\\text{model}}}\\approx\\frac{z_q}{\\Phi^{-1}(1-\\hat p)},\\qquad \\text{SE}=\\frac{s_E}{\\sqrt{N}}',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log, cos, pi

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

def ee(v, s, t):
    sd = s * sqrt(t)
    d = v / sd
    return v * Phi(d) + sd * dens(d)

def cva(v, s, spread):
    lam = spread / 0.6
    total = 0.0
    prev = 0.0
    for i in range(1, 4):
        pd = 1 - exp(-lam * i)
        total += 0.6 * ee(v, s, i) * (pd - prev) * exp(-0.03 * i)
        prev = pd
    return total

v = 2.0
s = 4.0

# 1. Benchmark: the closed form against an independent simulation (LCG, seed 39, Box-Muller).
closed = ee(v, s, 1.0)
state = 39
total = 0.0
total2 = 0.0
n = 200
for i in range(n):
    state = (1103515245 * state + 12345) % 2147483648
    u1 = (state + 0.5) / 2147483648
    state = (1103515245 * state + 12345) % 2147483648
    u2 = (state + 0.5) / 2147483648
    z = sqrt(-2 * log(u1)) * cos(2 * pi * u2)
    e = max(v + s * z, 0.0)
    total += e
    total2 += e * e
mean = total / n
sd = sqrt((total2 - n * mean * mean) / (n - 1))
se = sd / sqrt(n)
print("EE year 1, closed form:", f"{closed:.4f}")
print("EE year 1, 200-draw simulation:", f"{mean:.4f}")
print("Simulation standard error:", f"{se:.4f}")
print("Gap in standard errors:", f"{(mean - closed) / se:.3f}")
d = v / s
second = (v * v + s * s) * Phi(d) + v * s * dens(d)
print("Theoretical standard error, 200 draws:", f"{sqrt((second - closed * closed) / n):.4f}")

# 2. Sensitivity of EE and CVA (100 bp, annual grid) to volatility +/- 25 percent.
print("EE year 1 at volatility 3:", f"{ee(v, 3.0, 1.0):.4f}")
print("EE year 1 at volatility 5:", f"{ee(v, 5.0, 1.0):.4f}")
print("CVA at volatility 3:", f"{cva(v, 3.0, 0.01):.4f}")
print("CVA at volatility 4:", f"{cva(v, 4.0, 0.01):.4f}")
print("CVA at volatility 5:", f"{cva(v, 5.0, 0.01):.4f}")

# 3. Outcomes analysis: 250 non-overlapping one-day forecasts of the 95% quantile, 27 exceedances.
obs = 250
hits = 27
p = 0.05
rate = hits / obs
lr = -2 * ((obs - hits) * log(1 - p) + hits * log(p)) + 2 * ((obs - hits) * log(1 - rate) + hits * log(rate))
print("Expected exceedances:", f"{obs * p:.1f}")
print("Kupiec statistic:", f"{lr:.4f}")
print("Chi-squared 1 critical value at 5 percent:", 3.8415)
print("Kupiec p-value:", f"{2 * (1 - Phi(sqrt(lr))):.5f}")
print("Binomial z-score:", f"{(hits - obs * p) / sqrt(obs * p * (1 - p)):.4f}")

# 4. What the exceedance rate implies: the model's 95% quantile sits at z = 1.237235 of the truth.
z_obs = 1.237235       # inverse normal of 1 - 27/250, given as a literal
print("Phi(z_obs) check:", f"{Phi(z_obs):.4f}")
ratio = 1.644854 / z_obs
print("Implied volatility understatement factor:", f"{ratio:.4f}")
print("EE year 1 with scaled volatility:", f"{ee(v, s * ratio, 1.0):.4f}")
print("CVA with scaled volatility:", f"{cva(v, s * ratio, 0.01):.4f}")""",
        "expected": None,
        "task": "Validate the netting-set model for Alder (A1 and A2 netted: value 0.5, net volatility √10.6 = 3.2558, USD million). (a) Compute the closed-form EE at year 1, and benchmark it against 200 draws from the same generator as the worksheet (seed 39, Box–Muller): report the simulated mean, its standard error and the gap in standard errors. (b) Compute the year-1 EE with the net volatility 25% lower and 25% higher. (c) Over 250 non-overlapping days the model's one-day 95% quantile was exceeded 19 times: compute the Kupiec statistic and the binomial z-score, and decide at 5%. (d) The inverse normal of 1 − 19/250 is 1.432503: compute the implied volatility understatement factor, and explain what the test's verdict does and does not establish.",
        "solution": '(a) With d = 0.5/3.2558, the closed-form EE is 1.5641. The 200 draws give exposures max(0.5 + 3.2558z, 0) with mean 1.6140 and standard error 0.1376, so the gap is 0.362 standard errors: the implementation reproduces the formula. (b) At net volatility 2.4419 the EE is 1.2445; at 4.0697 it is 1.8858. (c) LR = −2 ln(0.95^231 × 0.05^19) + 2 ln(0.924^231 × 0.076^19) = 3.0905, below 3.8415 (p = 0.079), and the binomial z-score is (19 − 12.5)/√11.875 = 1.8862. The model is not rejected at 5%. (d) The factor is 1.644854/1.432503 = 1.1482: the exceedance rate is consistent with volatility understated by about 15%. Not rejecting is not acceptance. With 250 observations the test has little power against a misspecification of this size, so the verdict establishes only that the data do not contradict the model strongly; the validator should keep monitoring, widen the sample, and add an independence test.',
        "questions": [
            ("A model's one-day 99% quantile forecast is exceeded on 7 of 250 non-overlapping days. What is the Kupiec likelihood-ratio statistic, and what is the decision at the 5% level (critical value 3.84)?", '5.50, rejected at 5%', '5.50, not rejected at 5%', '2.75, not rejected at 5%', 'LR = −2 ln(0.99^243 × 0.01^7) + 2 ln(0.972^243 × 0.028^7) = 5.50, which exceeds 3.84, so the model is rejected: 7 exceedances against 2.5 expected is too many. Keeping the statistic but not rejecting compares it with the wrong side of the cutoff. The figure 2.75 halves the statistic by dropping the factor 2 in front of the log-likelihood difference. The traffic-light zones of Lesson 2.40 would put 7 exceedances in the yellow zone: a different rule, with its own verdict.'),
            ('Under SR 26-2, what two factors together determine how material a model is?', 'Its purpose and its exposure', 'Its complexity and its data quality', 'Its vendor status and its age', "The guidance says that model purpose, together with model exposure, determines materiality; models used for regulatory requirements or to manage financial risk exposures are generally of greater risk. Complexity and data quality are part of a model's inherent risk, a different concept. Whether a model comes from a vendor changes how it is validated, not how material it is."),
            ('A Monte Carlo engine with 400 paths reports an expected exposure of 3.24 for a trade whose closed-form EE is 2.79. The simulated exposure has a standard deviation of 2.98. What should the validator conclude?', 'The gap is about 3 standard errors: investigate the code', 'The gap is under 1 standard error: the code is consistent', 'The gap is 16% of EE, within a 20% tolerance: accept it', 'The standard error is 2.98/√400 = 0.149, so the gap of 0.45 is about 3.0 standard errors, too large to be simulation noise. Treating it as under one standard error confuses the standard deviation of the exposure with the standard error of its mean. A fixed percentage tolerance ignores how many paths were run.'),
            ("Which of the following is a model under SR 26-2's definition?", 'A Monte Carlo exposure engine based on financial theory', 'A spreadsheet that sums CVA lines by counterparty', 'A generative AI assistant that drafts validation memos', 'SR 26-2 defines a model as a complex quantitative method that applies statistical, economic or financial theory to process inputs into estimates, which describes the exposure engine. It excludes simple arithmetic such as spreadsheet sums, and it leaves generative and agentic AI models out of its scope; both still need controls of their own.'),
        ],
        "references": [
            ('Federal Reserve SR 26-2 (17 April 2026) · Revised guidance on model risk management', 'https://www.federalreserve.gov/supervisionreg/srletters/sr2602.htm'),
            ('Federal Reserve, FDIC and OCC 2026 · Supervisory guidance on model risk management (SR 26-2 attachment)', 'https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf'),
            ('Cont 2006 · Model uncertainty and its impact on the pricing of derivative instruments', 'https://doi.org/10.1111/j.1467-9965.2006.00281.x'),
            ('Glasserman and Xu 2014 · Robust risk measurement and model risk', 'https://doi.org/10.1080/14697688.2013.822989'),
        ],
        "terms": [
            ('Effective challenge', 'Critical analysis of a model by objective, independent experts with the standing and influence to effect appropriate changes to it.'),
            ('Outcomes analysis', "Comparing a model's outputs with what actually happened, for example by counting how often a forecast quantile is exceeded."),
            ('Model materiality', 'How much a model matters, judged under SR 26-2 by its purpose together with its exposure.'),
        ],
    },
    {
        "id": '39.9',
        "part": 3,
        "title": 'Capstone: an XVA and stress report for a fictional derivatives book',
        "objective": 'Assemble exposure, CVA, DVA, FVA, wrong-way, stress, reverse-stress and liquidity results for a derivatives book into one report whose every number carries its model, grid, convention and evidence label.',
        "principle": r"""The capstone puts the course's pieces in one pipeline and asks for a report that someone who did not build the models could check. Each stage has a formula, an assumption that can fail, and a convention that must be stated.

**The pipeline.**
- **Exposure (Lesson 39.1).** For each netting set, $EE(t)=V\Phi(d)+\sigma\sqrt t\,\varphi(d)$ under driftless normal values, with $ENE=EE-V$. Netting is applied only where it is enforceable, and counterparties sum their netting sets path by path.
- **CVA and DVA (Lesson 39.2).** $(1-R)\sum_i EE(t_i)\,\Delta PD(t_i)\,DF(t_i)$ with $\lambda=s/(1-R)$, and the mirror sum on ENE at the firm's own spread. The grid is part of the answer.
- **FVA (Lesson 39.3).** $\text{FBA}-\text{FCA}$ with a stated spread. When the funding spread is compensation for the firm's own default risk, the funding benefit is contained in DVA, so the report must choose between a DVA convention and an FVA convention.
- **Collateral (Lesson 39.4).** VM leaves the margin-period move, and IM covers its 99% quantile. Margin calls are a liquidity need.
- **Wrong-way risk (Lesson 39.5).** A copula ties default to value. Because the correlation is not identified, the report gives a range over it, with the most extreme copula case and a bound that holds outside any copula beside it.
- **Stress and reverse stress (Lesson 39.7).** Forward scenarios with stated plausibility, and the most plausible breaking scenario, $s^*=L\Sigma a/(a^\top\Sigma a)$.
- **Liquidity (Lesson 39.6).** Margin calls under stress are dated against the cash available when they fall due.
- **Validation (Lesson 39.8).** Benchmarks, sensitivities and outcomes tests, with limitations and monitoring triggers.

**Conventions to state.** CVA is a positive charge; DVA and FBA are benefits; FVA is an adjustment to value, negative for a cost. The total adjustment to value is $-\text{CVA}+\text{DVA}-\text{FCA}$ under the DVA convention, or $-\text{CVA}+\text{FBA}-\text{FCA}$ under the FVA convention. Every figure names its grid: the worksheet uses an annual grid, and the Risk Lab a monthly one by default.

**The funding debate in the report.** Andersen, Duffie and Song (2019) explain funding costs as a transfer from shareholders to creditors, which is why dealer quotes adjust for them. They conclude that FVA belongs in those quotes but is not a component of the market value of the position, contrary to current valuation practice. A report should say which view its numbers take, and where an FVA line appears, whether it is a price adjustment or a valuation one.

**Governance.** The Basel Committee's 2018 stress testing principles cover a framework's objectives, governance, policies, processes, methodology, resources and documentation. SR 26-2 describes effective challenge, outcomes analysis and ongoing monitoring as sound practice for models. A report borrows that discipline. It does not claim regulatory compliance, and it labels every number as theoretical, synthetic or lab-simulated.

**Evidence.** The worksheet's figures come from theoretical models applied to a synthetic book; a Risk Lab comparison, where used, adds lab-simulated figures with simulation error; nothing in the capstone is calibrated or historical.""",
        "case": r"""The Cedar desk's book, in USD million, holds five uncollateralized trades in three netting sets. **Alder Bank** (spread 100 bp) holds A1 and A2, which net to a value of 0.5 with volatility $\sqrt{10.6}=3.2558$. **Birch Plantations** (300 bp) holds B1, with value 2 and volatility 4. **Cemara Pension** (150 bp) holds C1 (value −1, volatility 5) and C2 (value 1.8, volatility 2.5) with correlation 0.3, the netting set of Lesson 39.1's assignment: it nets to 0.8 with volatility 6.2249. All trades are three-year bullets. Recovery is 40%, discounting 3% and Cedar's own spread 200 bp. Its funding spread is 50 bp, taken to be the part of its credit spread that it pays on marginal funding. Everything is on the annual grid.

**Base case.** CVA is 0.0563 for Alder, 0.2621 for Birch and 0.1559 for Cemara, a total of 0.4743. DVA is 0.0827, 0.0717 and 0.1620, a total of 0.3164. FVA is −0.0071, −0.0283 and −0.0113, a total of −0.0466 (FCA 0.1303, FBA 0.0837). The 95% PFE at year 3 is 9.7756, 13.3959 and 18.5347. Under the DVA convention the total adjustment to value is −0.2882; under the FVA convention it is −0.5210. Adding everything gives −0.2045, which counts the funding benefit twice under the stated funding assumption. The choice of convention moves the answer by more than the whole CVA of Alder and Cemara together.

**A benchmark.** For Cemara's netting set the closed-form EE at year 1 is 2.9039; 200 draws from the generator of Lesson 39.8 give 2.9932, a gap of 0.344 standard errors.

**Stress case.** All counterparty spreads rise by 200 bp and every volatility rises by half. CVA becomes 0.2295, 0.5441 and 0.4977, a total of 1.2714, more than two and a half times the base; the volatility shock alone would take it to 0.6498. DVA rises to 0.5111, although Cedar's own spread is unchanged, because the larger volatility raises the negative exposures. FCA rises to 0.1817 and FBA to 0.1351, while FVA stays at −0.0466. The adjustment falls to −0.9421 under the DVA convention and to −1.3180 under the FVA convention: losses of 0.6538 and 0.7971. To give the scenario a plausibility, place it in the two standardized factors of the reverse stress below, with assumed scales of 50 bp of spread and a 12.5% rise in volatility per standard deviation. It is then the point (4, 4), at Mahalanobis distance 4.6188.

**Wrong-way range for Birch.** A per-date Gaussian copula, moment-matched as in Lesson 39.5, puts default in year $i$ when the latent variable falls between the thresholds $k_{i-1}$ and $k_i$ ($k_3=-1.083506$, checked by $\Phi(k_3)=0.139292=PD(3)$). Birch's CVA is 0.0806 at $\rho=-0.5$, 0.2621 at $\rho=0$, 0.5039 at $\rho=0.5$ and 0.8106 at $\rho=1$. A per-date bound, which puts each year's defaults on the highest values of that year, holds whatever the dependence structure and gives 1.0581. The range, more than thirteenfold, is wider than the effect of the whole stress scenario on Birch.

**Reverse stress.** As in Lesson 39.7, the desk summarizes the book's first-order market loss in the two factors as $\ell=3x+2y$, with a stressed correlation of 0.5. The most plausible scenario that costs the limit of 20 is $(4.2105,\ 3.6842)$, at distance 4.5883. The forward scenario (4, 4) also costs 20.0000 in this linear model, and at 4.6188 it is slightly less plausible, as the definition of the most plausible breaking scenario requires.

**Liquidity.** Cedar hedges the book with collateralized dealer trades whose value mirrors it, with volatility $\sqrt{10.6+16+38.75}=8.0839$, treating the three counterparties' factors as independent. With a 10-day margin period the 99% IM is 3.7463, and with volatility up by half it is 5.6194. The stressed call is the IM increase plus a 99% ten-day VM move at the stressed volatility, 7.4925 in all. If the IM increase falls due on day 1 and the VM move arrives evenly over ten days, the 5 of available cash lasts 5 days. By day 10 the shortfall is 2.4925, which needs 2.9324 of Level 2A securities repoed at a 15% haircut. The credit stress and the liquidity stress arrive together.""",
        "workflow": r"""**Tools on your own computer.** Build the report in a notebook or a small package. Use numpy for the exposure paths (Lesson 39.1), QuantLib's hazard and discount curves for CVA and DVA (Lesson 39.2), the funding legs of Lesson 39.3, scipy for the copula integrals, the IM quantiles and the reverse-stress optimization (Lessons 39.4, 39.5 and 39.7), and pandas for the liquidity ladder (Lesson 39.6). Run every closed-form check of Lesson 39.8 against the simulation before you trust it, and keep one script that regenerates every number in the report from its inputs and a seed.

**A Risk Lab comparison.** The Risk Lab's `counterparty` section can rebuild the credit lines of the book. The lab has one correlation shared by all its factors, so it cannot hold both Alder's −0.6 and Cemara's 0.3. Enter each netting set as one netted trade on its own factor instead: Alder (value 0.5, volatility 3.2558), Birch (2, 4) and Cemara (0.8, 6.2249). The default `factor_correlation` of 0 is then harmless, because each counterparty's results depend only on its own trades. Set `funding.spread_bps` to 50 for FCA, FBA and FVA. A hypothetical scenario with `credit_spreads_bps` 200 and `volatility` 1.5 applies the stress. Expect four differences, and say so in the report.
- **The grid.** On the lab's monthly grid the closed-form CVA is lower than the annual sums, by different amounts per counterparty: 0.0496 for Alder (11.9% below), 0.2426 for Birch (7.5% below) and 0.1367 for Cemara (12.3% below), a total of 0.4289, 9.6% below. The funding legs move too: FCA 0.1169 and FBA 0.0696, so FVA is −0.0473 against the annual −0.0466.
- **Simulation noise.** With the report's default seed of 7 and 2,000 paths, the lab's total FVA comes out at about −0.0439 and moves to about −0.0423 under the stress. On simulated paths EE − ENE is the paths' mean value rather than exactly V, and a volatility shock scales that noise. Compare each profile's EE − ENE with today's value to see it; the move is noise, not a funding effect.
- **DVA.** The lab computes none.
- **Wrong-way risk.** Its wrong-way figure is a tail scenario, not the copula range above.

**What to compare in the report.** Show each counterparty's CVA, DVA and FVA on both grids, the totals under both conventions, the stress deltas line by line, the wrong-way range and bound, the breaking scenario with its distance and odds, and the dated margin calls with the actions that would cover them.

**When the model fails.** FVA is −0.0466 in the base case and −0.0466 under the stress. The volatility shock raised FCA from 0.1303 to 0.1817 and FBA from 0.0837 to 0.1351, and in closed form the two moves cancel exactly. That is because, with one symmetric flat spread on uncollateralized trades, FVA depends only on today's values: $-0.005\times(0.5+2+0.8)\times(e^{-0.03}+e^{-0.06}+e^{-0.09})=-0.0466$. In a simulation it moves only by noise. A report that shows this line as "stress-tested" has tested nothing about funding. To stress funding, shock the funding spread itself, model separate borrowing and lending spreads, or add collateral thresholds, each of which makes FVA respond. The same kind of check applies to every line: ask which inputs a figure can respond to before calling it stressed. DVA, for instance, rose under a stress that left Cedar's own credit unchanged.

**What to report.** Follow the rubric in the task, and put the limitations next to the numbers they limit.""",
        "formula": '\\text{Adj}_{\\text{DVA conv.}}=-\\text{CVA}+\\text{DVA}-\\text{FCA},\\qquad \\text{Adj}_{\\text{FVA conv.}}=-\\text{CVA}+\\text{FBA}-\\text{FCA},\\qquad \\text{FVA}=-s_F\\sum_j V_j\\sum_i\\Delta t\\,DF(t_i)\\ \\ \\text{(symmetric, uncollateralized)},\\qquad s^*=\\frac{L\\,\\Sigma a}{a^\\top\\Sigma a}',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log, cos, pi

def Phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

def call0(m, s):
    return m * Phi(m / s) + s * dens(m / s)

R = 0.4
r = 0.03
own = 0.02
sf = 0.005

# Grid of `steps` per year to 3 years. kind 1: CVA (EE, given spread); kind -1: DVA (ENE, own spread).
def credit(v, s, spread, kind, steps):
    lam = spread / (1 - R)
    total = 0.0
    prev = 0.0
    for i in range(1, 3 * steps + 1):
        t = i / steps
        pd = 1 - exp(-lam * t)
        total += (1 - R) * call0(kind * v, s * sqrt(t)) * (pd - prev) * exp(-r * t)
        prev = pd
    return total

def funding(v, s, kind, steps):
    total = 0.0
    for i in range(1, 3 * steps + 1):
        t = i / steps
        total += sf * call0(kind * v, s * sqrt(t)) * exp(-r * t) / steps
    return total

# The book, netted by counterparty: Alder (A1 + A2), Birch (B1), Cemara (C1 + C2, correlation 0.3).
vals = [0.5, 2.0, 0.8]
vols = [sqrt(10.6), 4.0, sqrt(25 + 6.25 + 2 * 0.3 * 5 * 2.5)]
spreads = [0.01, 0.03, 0.015]
names = ["Alder", "Birch", "Cemara"]
print("Cemara net value volatility:", f"{vols[2]:.4f}")

def run(label, volx, dspread, detail):
    cva = 0.0
    dva = 0.0
    fca = 0.0
    fba = 0.0
    for j in range(3):
        c = credit(vals[j], vols[j] * volx, spreads[j] + dspread, 1, 1)
        d = credit(vals[j], vols[j] * volx, own, -1, 1)
        f1 = funding(vals[j], vols[j] * volx, 1, 1)
        f2 = funding(vals[j], vols[j] * volx, -1, 1)
        print(label, names[j], "CVA:", f"{c:.4f}")
        if detail == 1:
            print(label, names[j], "DVA:", f"{d:.4f}")
            print(label, names[j], "FVA:", f"{f2 - f1:.4f}")
            print(label, names[j], "PFE 95 year 3:", f"{vals[j] + 1.644854 * vols[j] * sqrt(3):.4f}")
        cva += c
        dva += d
        fca += f1
        fba += f2
    print(label, "total CVA:", f"{cva:.4f}")
    print(label, "total DVA:", f"{dva:.4f}")
    print(label, "total FCA:", f"{fca:.4f}")
    print(label, "total FBA:", f"{fba:.4f}")
    print(label, "total FVA:", f"{fba - fca:.4f}")
    print(label, "adjustment, DVA convention:", f"{-cva + dva - fca:.4f}")
    print(label, "adjustment, FVA convention:", f"{-cva + fba - fca:.4f}")
    print(label, "adjustment, double-counted:", f"{-cva + dva + fba - fca:.4f}")
    return [-cva + dva - fca, -cva + fba - fca]

base = run("Base", 1.0, 0.0, 1)
stress = run("Stress", 1.5, 0.02, 0)
print("Stress loss, DVA convention:", f"{base[0] - stress[0]:.4f}")
print("Stress loss, FVA convention:", f"{base[1] - stress[1]:.4f}")
print("Volatility-only total CVA:", f"{credit(vals[0], 1.5 * vols[0], spreads[0], 1, 1) + credit(vals[1], 1.5 * vols[1], spreads[1], 1, 1) + credit(vals[2], 1.5 * vols[2], spreads[2], 1, 1):.4f}")

# Benchmark (Lesson 39.8): Cemara's netted EE at year 1 against 200 LCG draws, seed 39.
state = 39
s1 = 0.0
s2 = 0.0
for i in range(200):
    state = (1103515245 * state + 12345) % 2147483648
    u1 = (state + 0.5) / 2147483648
    state = (1103515245 * state + 12345) % 2147483648
    u2 = (state + 0.5) / 2147483648
    e = max(vals[2] + vols[2] * sqrt(-2 * log(u1)) * cos(2 * pi * u2), 0.0)
    s1 += e
    s2 += e * e
closed = call0(vals[2], vols[2])
se = sqrt((s2 - 200 * (s1 / 200) ** 2) / 199) / sqrt(200)
print("Cemara EE year 1, closed form:", f"{closed:.4f}")
print("Cemara EE year 1, 200 draws:", f"{s1 / 200:.4f}")
print("Benchmark gap in standard errors:", f"{(s1 / 200 - closed) / se:.3f}")

# The Risk Lab's default grid is monthly: the same base figures on 36 points.
annual = 0.0
monthly = 0.0
for j in range(3):
    a = credit(vals[j], vols[j], spreads[j], 1, 1)
    m = credit(vals[j], vols[j], spreads[j], 1, 12)
    annual += a
    monthly += m
    print("Monthly-grid", names[j], "CVA:", f"{m:.4f}", "below annual percent:", f"{(1 - m / a) * 100:.1f}")
print("Monthly-grid total CVA:", f"{monthly:.4f}")
print("Monthly-grid total below annual percent:", f"{(1 - monthly / annual) * 100:.1f}")
mfca = funding(vals[0], vols[0], 1, 12) + funding(vals[1], vols[1], 1, 12) + funding(vals[2], vols[2], 1, 12)
mfba = funding(vals[0], vols[0], -1, 12) + funding(vals[1], vols[1], -1, 12) + funding(vals[2], vols[2], -1, 12)
print("Monthly-grid total FCA:", f"{mfca:.4f}")
print("Monthly-grid total FBA:", f"{mfba:.4f}")
print("Monthly-grid total FVA:", f"{mfba - mfca:.4f}")

# Wrong-way range for Birch: per-date Gaussian copula, moment-matched (Lesson 39.5).
# Default in year i when Z lies in (k[i-1], k[i]], k[i] = inverse normal of PD(i) at 300 bp.
ks = [-1.656893, -1.309618, -1.083506]
print("Phi(k) check year 3:", f"{Phi(ks[2]):.6f}")

def birch_wwr(rho):
    total = 0.0
    prev = 0.0
    pa = 0.0
    apa = 0.0
    for i in range(3):
        b = ks[i]
        mass = Phi(b) - prev
        ez = (pa - dens(b)) / mass
        vz = 1 + (apa - b * dens(b)) / mass - ez * ez
        sd = 4.0 * sqrt(i + 1)
        m = 2.0 - sd * rho * ez
        total += (1 - R) * call0(m, sd * sqrt(rho * rho * vz + 1 - rho * rho)) * mass * exp(-r * (i + 1))
        prev = Phi(b)
        pa = dens(b)
        apa = b * dens(b)
    return total

print("Birch CVA, rho -0.5:", f"{birch_wwr(-0.5):.4f}")
print("Birch CVA, rho 0:", f"{birch_wwr(0.0):.4f}")
print("Birch CVA, rho 0.5:", f"{birch_wwr(0.5):.4f}")
print("Birch CVA, rho 1:", f"{birch_wwr(1.0):.4f}")
# Per-date bound: each year's defaults on the top share of that year's values; zs[i] = inverse normal of 1 - dPD(i).
zs = [1.656893, 1.680891, 1.704654]
bound = 0.0
prev = 0.0
for i in range(3):
    mass = (1 - exp(-0.05 * (i + 1))) - prev
    bound += (1 - R) * (2.0 + 4.0 * sqrt(i + 1) * dens(zs[i]) / mass) * mass * exp(-r * (i + 1))
    prev = prev + mass
print("Birch CVA, per-date bound:", f"{bound:.4f}")

# Forward and reverse stress in two standardized factors (Lesson 39.7), correlation 0.5.
# Assumed scales: one standard deviation is 50 bp of spread (x) and a 12.5% rise in volatility (y).
print("Forward stress distance:", f"{sqrt((16.0 - 16.0 + 16.0) / 0.75):.4f}")
print("Forward stress linear loss:", f"{3 * 4.0 + 2 * 4.0:.4f}")
q = 3 * (3 + 0.5 * 2) + 2 * (0.5 * 3 + 2)
print("Breaking scenario x:", f"{20 * (3 + 0.5 * 2) / q:.4f}")
print("Breaking scenario y:", f"{20 * (0.5 * 3 + 2) / q:.4f}")
print("Breaking distance:", f"{20 / sqrt(q):.4f}")

# Liquidity (Lessons 39.4 and 39.6): the collateralized hedges mirror the book.
s_hedge = sqrt(10.6 + 16.0 + 38.75)
im0 = 2.326348 * s_hedge * sqrt(10 / 252)
im1 = 1.5 * im0
print("Hedge book volatility:", f"{s_hedge:.4f}")
print("IM base:", f"{im0:.4f}")
print("IM stressed:", f"{im1:.4f}")
print("Margin call, IM increase plus stressed 99% ten-day VM:", f"{(im1 - im0) + im1:.4f}")
# Dated: the IM increase falls due on day 1, the VM move arrives evenly over days 1-10; cash is 5.
days = 0
breach = 0
for d in range(1, 11):
    cum = (im1 - im0) + im1 * d / 10
    if breach == 0:
        if cum > 5.0:
            breach = 1
        else:
            days = d
print("Days the cash of 5 lasts:", days)
print("Shortfall by day 10:", f"{(im1 - im0) + im1 - 5.0:.4f}")
print("Level 2A to repo at a 15% haircut:", f"{((im1 - im0) + im1 - 5.0) / 0.85:.4f}")""",
        "expected": None,
        "task": "Capstone project: write an XVA and stress report for a fictional derivatives book of at least three counterparties and five trades, of your own design, using your own computer and, where it applies, a Risk Lab counterparty report for comparison. Give every trade a value, a value volatility and a maturity, every counterparty a spread and recovery, and state the netting and collateral terms. Compute exposure profiles, CVA, DVA and FVA, a wrong-way range for the counterparty you judge most exposed, at least one forward stress and one reverse stress, and the liquidity effect of margin calls on your hedges. The report is self-assessed against this rubric; each criterion is worth up to 3 points (24 in total). (1) Book, netting and collateral terms stated: full marks when every netting set's enforceability, collateral agreement, threshold, MTA and MPOR are written down and justified. (2) Exposure profiles with a closed-form or benchmark check: full marks when EE, ENE and PFE are shown on a stated grid with a closed-form or independent benchmark and the gap in standard errors. (3) CVA, DVA and FVA with sign conventions and the overlap stated: full marks when each is shown by counterparty, the grid is named, and one convention avoids counting DVA and FBA together. (4) Wrong-way risk assessed with a range: full marks when CVA is given across a stated range of dependence, with the method named and its limits stated. (5) Forward and reverse stress with plausibility: full marks when each scenario has its shocks, its loss and a plausibility measure, and every local minimum of the reverse stress is searched for. (6) Liquidity effect of margin calls: full marks when stressed margin calls are dated against available cash and the actions that would cover a shortfall are named. (7) Validation section: full marks when limitations, sensitivities, an outcomes test or a plan for one, and monitoring triggers are given. (8) Labels and claims: full marks when every number is labelled theoretical, synthetic or lab-simulated and the report makes no claim of regulatory compliance.",
        "solution": "A reference solution for the worksheet's five-trade book scores 24 of 24 as follows. (1) Three netting sets: Alder (A1, A2), Birch (B1) and Cemara (C1, C2), each assumed enforceable on the strength of a legal opinion, which the report names as a dependency, and each uncollateralized. The hedges are under two-way daily VM with zero threshold and zero MTA, a 10-day MPOR, and 99% ten-day IM. (2) EE and ENE come from the closed form on the annual grid, for example Birch's EE of 2.7912, 3.3964 and 3.8783 with ENE = EE − 2. The 95% PFE at year 3 is 9.7756, 13.3959 and 18.5347. Cemara's year-1 EE of 2.9039 is benchmarked against 200 draws (2.9932), a gap of 0.344 standard errors. (3) By counterparty, CVA is 0.0563, 0.2621 and 0.1559 (total 0.4743), DVA 0.0827, 0.0717 and 0.1620 (0.3164), and FVA −0.0071, −0.0283 and −0.0113 (−0.0466), all on the annual grid. The report adopts the DVA convention, −0.2882, shows the FVA convention, −0.5210, and rejects −0.2045 as double counting, because the 50 bp funding spread is taken as part of Cedar's credit spread. It also gives the monthly-grid figures for the lab comparison. (4) Birch's CVA is 0.0806, 0.2621 and 0.5039 at ρ = −0.5, 0 and 0.5, 0.8106 at ρ = 1, and 1.0581 at the per-date bound. The method is a moment-matched per-date Gaussian copula, and its limits are an unidentified ρ and a static dependence. (5) The forward stress, spreads +200 bp and volatility × 1.5, costs 0.6538 under the DVA convention (0.7971 under the FVA convention), at distance 4.6188 under the stated factor scales. The reverse stress breaks the limit of 20 at (4.2105, 3.6842), at distance 4.5883; under a normal model the loss itself reaches 20 with a chance of about 2.2 × 10⁻⁶. The loss is linear, so there is one minimum; a nonlinear book would need a multi-start search. (6) The IM increase of 1.8731 falls due on day 1 and the stressed VM of 5.6194 over days 1 to 10, so the 5 of cash lasts 5 days and the shortfall reaches 2.4925 by day 10. It is covered before day 6 by repoing 2.9324 of Level 2A securities at a 15% haircut or by drawing a committed line. (7) The limitations are driftless normal values, flat hazards, a symmetric funding spread, independence outside the wrong-way analysis and a static copula. Sensitivities: volatility × 1.5 alone raises CVA from 0.4743 to 0.6498, and the ρ range is given above. The outcomes test is a one-day, non-overlapping exceedance count with the Kupiec test of Lesson 39.8, with a trigger at 20 or more exceedances of the 95% quantile in 250 days, where Kupiec rejects at 5%. (8) Every figure is labelled theoretical or synthetic, any lab figure lab-simulated, and the report states that it applies SR 26-2 and the Basel stress testing principles as frameworks, without claiming compliance.",
        "questions": [
            ("An uncollateralized book has trade values of 0.5, 2 and −1 (USD million), driftless normal values, and one symmetric funding spread of 50 bp. Discount factors at years 1, 2 and 3 sum to 2.826, and Δt = 1. What is the book's FVA?", '−0.021', '−0.049', '−0.028', 'With one symmetric spread, no collateral and driftless values, FVA = −s_F × ΣV × ΣΔt·DF = −0.005 × 1.5 × 2.826 = −0.0212. The figure −0.049 uses the sum of absolute values, 3.5, as if negative values cost funding too. The figure −0.028 is the trade worth 2 alone, −0.005 × 2 × 2.826.'),
            ("A stress raises every trade's volatility by half. In a report built on one symmetric funding spread and uncollateralized trades, the closed-form FVA line does not change. What should the report say about it?", 'It is unchanged by construction, so funding was not stressed', 'Funding risk is well hedged, so the book is robust to stress', 'The stress was too mild to move funding costs at this size', "With symmetric spreads and no collateral, FCA − FBA = s_F·ΣV·ΣΔt·DF depends only on today's values, so a volatility shock moves FCA and FBA equally and leaves FVA where it was; a simulation would move it only by noise. The unchanged line therefore says nothing about funding risk or hedging, and a larger volatility shock would not move it either; a funding-spread shock or asymmetric spreads would."),
            ("In the capstone's stress, counterparty spreads rise by 200 bp and volatilities by half, while Cedar's own spread stays at 200 bp. Why does Cedar's DVA rise from 0.3164 to 0.5111?", 'Higher volatility raises the expected negative exposures', "Wider counterparty spreads raise Cedar's own default risk", 'Wider counterparty spreads raise the negative exposures', "DVA is the sum of ENE × LGD × own default probability × DF. The own spread is unchanged, so the rise comes from ENE, which grows with volatility just as EE does. Counterparty spreads enter CVA, not DVA, and they change neither Cedar's own default probability nor the exposure profiles in this model. A report should flag that this DVA gain comes from volatility rather than from any change in Cedar's own credit."),
            ("A hedge book's 99% ten-day initial margin is 3.33 when its value volatility is 7.18 a year. Under a normal IM model, how much extra IM is called when volatility rises by half?", '1.66', '4.99', '3.33', 'IM is proportional to volatility, IM = 2.326 × σ × √(10/252), so a 50% rise in σ raises IM to 1.5 × 3.33 = 4.99, an extra call of 1.66. The figure 4.99 is the new IM level, not the call. The figure 3.33 would be the call for a doubling of volatility. In a stress, this call arrives together with the VM call.'),
        ],
        "references": [
            ('Federal Reserve, FDIC and OCC 2026 · Supervisory guidance on model risk management (SR 26-2 attachment)', 'https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf'),
            ('Basel Committee on Banking Supervision 2018 · Stress testing principles', 'https://www.bis.org/publications/201810-guidelines-stress-testing-principles'),
            ('Andersen, Duffie and Song 2019 · Funding value adjustments', 'https://doi.org/10.1111/jofi.12739'),
        ],
        "terms": [
            ('XVA', "The family of valuation adjustments, CVA, DVA, FVA, MVA, KVA and ColVA, that move a derivative's default-free value toward the value a dealer reports or charges."),
            ('Model overlay', "A documented, temporary adjustment to a model's input or output, such as scaling a volatility, made while a known weakness is fixed."),
            ('Liquidity shortfall', 'The amount by which the cash needed under stress, such as margin calls, exceeds the cash and liquid assets available when it falls due.'),
        ],
    },
]

APPLICATIONS = [
    ('39.1', 'lehman', "The FCIC report describes Lehman Brothers' September 2008 bankruptcy. When a dealer of that size fails, what each derivatives counterparty loses is its exposure at that moment, and that depends on whether its trades net under an enforceable agreement.", 'A fictional fund, Pinus Partners, holds three uncollateralized trades with a defaulted dealer, worth +12, −7 and +4 (USD million) to the fund at close-out. Compute its claim with and without enforceable netting, and its loss at an assumed 40% recovery.', 'With netting, the claim is 12 − 7 + 4 = 9 and the loss is 0.6 × 9 = 5.4. Without netting, the fund claims 12 + 4 = 16 on the trades it is owed, must still pay the 7 it owes in full, and loses 0.6 × 16 = 9.6. The limitation: close-out values in a stressed market depend on replacement quotes and disputes, and recovery stays unknown long after the default, so the 40% is an assumption, not a figure from the case.'),
    ('39.2', 'lehman', "The FCIC report describes Lehman Brothers' leverage, its repo financing and its September 2008 bankruptcy. For a dealer's counterparties, a weakening dealer shows up first in its credit spread, which drives the default probabilities inside their CVA.", 'A fictional fund faces a weakening dealer with expected exposure of 5, 6 and 6.5 (USD million) at years 1, 2 and 3. Using recovery 40%, a 3% discount rate and flat hazard λ = s/(1 − R), compute the annual-grid CVA at a dealer spread of 150 bp and again at 600 bp.', 'At 150 bp, λ = 0.025 and the default increments are 0.0247, 0.0241 and 0.0235, so CVA = 0.6 × (5 × 0.0247 × 0.9704 + 6 × 0.0241 × 0.9418 + 6.5 × 0.0235 × 0.9139) = 0.2372. At 600 bp, λ = 0.1 and the increments are 0.0952, 0.0861 and 0.0779, so CVA = 0.8467. The limitation: spread-implied probabilities treat the whole spread as default risk under a flat hazard, while a real failure is a sudden jump that a smoothly widening spread may not price in time.'),
    ('39.3', 'sofr_transition', "The ARRC's closing report records that all USD LIBOR panel settings ceased after 30 June 2023 and that swaps moved to SOFR. FVA is a funding spread over a benchmark rate, so a spread quoted over one benchmark is not the same number over another.", "A fictional treasury quotes Cedar's unsecured funding at 80 bp over a term benchmark that, in this exercise, averages 25 bp above the overnight rate Cedar discounts with. Using A1's EE profile (2.7912, 3.3964, 3.8783) and discount factors at 3%, compute the FCA with the spread as quoted and with the spread restated over the overnight rate.", 'The sum of EE times discount factors is 9.4518, so the FCA is 0.008 × 9.4518 = 0.0756 with the spread as quoted and 0.0105 × 9.4518 = 0.0992 once it is restated as 105 bp over the overnight discount rate; the quoted spread understates the cost by 0.0236. The limitation: the basis between a term benchmark and an overnight rate is not constant, so a 25 bp average hides how the cost moves when that basis widens in stress.'),
    ('39.4', 'ldi', 'The Bank of England describes forced gilt selling by liability-driven investment funds in 2022. Their hedges were collateralized, so a fast rise in yields became an immediate demand for cash: the margin mechanics of this lesson, seen from the side that posts.', 'A fictional pension fund holds receive-fixed swap and repo positions with a combined sensitivity of GBP 0.5 million per basis point, under daily VM. Yields rise 120 basis points over a few days. It holds GBP 40 million of cash and money-market assets. Compute the VM it must post and the shortfall.', "The VM call is 0.5 × 120 = GBP 60 million, so after posting the GBP 40 million buffer the fund is GBP 20 million short and must sell bonds or other assets within days. The limitation: this treats the yield move as given, while forced sales by many funds at once push yields up further and enlarge the next call, the feedback the Bank of England's case study describes and this static calculation leaves out."),
    ('39.5', 'ltcm', "The President's Working Group report on LTCM describes counterparties that extended credit with too little information and positions that moved together when liquidity disappeared. When the same market moves drive a counterparty's losses and the exposure to it, dependence of this kind is general wrong-way risk.", 'A fictional bank faces a leveraged fund, Larch Capital, with a one-year default probability of 10% (k = −1.2816, h = 1.7550). A trade is worth 1 (USD million) to the bank with value volatility 6. Compute the EE unconditionally, given default at ρ = 0.6 (moment-matched), and in the worst case.', "Unconditionally, EE = 1 × Φ(1/6) + 6 × φ(1/6) = 2.9268. At ρ = 0.6 the conditional mean is 1 + 6 × 0.6 × 1.7550 = 7.3179 and the SD 6√(1 − 0.36 × 1.7550 × 0.4734) = 5.023, so the moment-matched EE given default is 7.4803, about 2.6 times larger. The worst case is 1 + 6 × 1.7550 = 11.5299. The limitation: a fund's leverage and forced selling make dependence strongest in exactly the states that no fitted correlation describes, so the copula figure is a scenario, not an estimate."),
    ('39.6', 'svb', "The Federal Reserve's review of Silicon Valley Bank identified concentrated funding, interest-rate exposure and weak liquidity-risk management, and depositor withdrawals accelerated before the bank closed on 10 March 2023. Standard run-off rates say little when concentrated depositors move together.", 'A fictional bank holds HQLA of 150 and long-duration securities whose market value is 15% below book. It has 900 of uninsured deposits concentrated in one industry. Compute its shortfall if 25% of the uninsured deposits leave in one day, and the book value of securities it must sell and the loss it realises.', 'The withdrawal is 0.25 × 900 = 225, so after using the 150 of HQLA the bank is 75 short. Selling securities at 85% of book raises 75 only from 75/0.85 = 88.2 of book value, realising a loss of 13.2 that reduces capital. The limitation: this assumes the securities can be sold at their marked value within the day, while a forced sale at scale moves prices; the 25% one-day outflow is an assumption, not a figure from the review.'),
    ('39.7', 'vol_feb2018', 'The BIS Quarterly Review of March 2018 describes how leveraged and inverse volatility products bought VIX futures heavily into a rising market on 5 February 2018, and one inverse product, XIV, fell 84% and was then terminated. A reverse stress test asks in advance what move would end a product like that.', "A fictional inverse volatility product loses 1% for each 1% daily rise in its futures index and is terminated after an 80% one-day loss. In calm data the index's daily volatility is 4%; in a stressed calibration it is 15%. Find the breaking move and its size in standard deviations under each calibration.", 'The breaking move is an 80% one-day rise in the index. Under the calm calibration that is 80/4 = 20 standard deviations, which a normal model treats as impossible; under the stressed calibration it is 80/15 = 5.3 standard deviations, rare but conceivable. The limitation: a normal distance is a poor guide for a product whose own rebalancing buys into the move, because that feedback makes the tail fatter than any calibration of daily volatility shows.'),
    ('39.8', 'barings', "Presenting the Board of Banking Supervision report in July 1995, the Chancellor said Barings' losses came from unauthorised, concealed trading in Singapore, and that control failures had kept the position hidden. Independent marking, limits and reconciliation are the controls that model validation relies on.", 'A fictional desk reports a flat position: 4,000 index futures long on an exchange and 4,000 short in an internal account that nobody outside the desk reconciles. Each contract gains or loses USD 25 per index point. If the internal account does not exist, what does a 1,000-point fall cost, and what would have revealed it?', 'If the internal short does not exist, the true position is 4,000 contracts long, so a 1,000-point fall costs 4,000 × 25 × 1,000 = USD 100 million, against a reported loss of zero. A daily reconciliation of the internal account against exchange statements and cash, by staff independent of the desk, would have revealed it. The limitation: no validation of a pricing or exposure model can find a position that is missing from its inputs, so model risk management rests on these data and control checks rather than replacing them.'),
    ('39.9', 'reporting', 'The GIPS standards emphasize fair representation and full disclosure of investment performance. An XVA report can borrow that discipline by stating its grid, conventions, inputs and limitations, so that a reader who did not build the models can tell a methodology change from a change in risk.', "A fictional quarterly report shows Birch's CVA falling from 0.2621 to 0.2426 (USD million) although Birch's spread, the trades and the market inputs did not change. Between the quarters, the desk switched from an annual to a monthly grid. Quantify the change and say what the report should disclose.", 'The fall is 0.2621 − 0.2426 = 0.0195, about 7.5%, and all of it comes from the grid: the annual sum samples a rising exposure at year ends. The report should disclose the methodology change, restate the prior quarter on the new grid (0.2426), and show a change of zero from risk. The limitation: borrowing the GIPS discipline of disclosure does not make an XVA report GIPS-compliant or verified, since those standards concern investment performance presentation.'),
]
