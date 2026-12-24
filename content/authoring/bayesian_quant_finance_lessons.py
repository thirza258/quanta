"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 36.1-36.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_bayesian_quant_finance.py."""

LESSONS = [
    {
        "id": '36.1',
        "part": 1,
        "title": 'Conjugate models: default rates, mean returns and the predictive',
        "objective": 'Derive Beta–binomial and normal–normal posteriors and predictives, quote credible bounds for a zero-default loan book under several priors, and show how default correlation changes the answer.',
        "principle": r"""Lesson 2.9 updated one probability with Bayes' rule, Lesson 2.35 derived the normal–normal posterior and used it to shrink six fund alphas, and Lesson 3.33 built likelihoods and their asymptotic standard errors. This course keeps the likelihood but changes the output. A Bayesian analysis returns a whole distribution for the unknowns, and the decisions in later lessons are taken from the **predictive distribution** of future data, not from a point estimate.

**Four objects.** For an unknown parameter $\theta$ and data $y$,
$$p(\theta\mid y)=\frac{p(y\mid\theta)\,p(\theta)}{\int p(y\mid\theta')\,p(\theta')\,d\theta'},\qquad p(\tilde y\mid y)=\int p(\tilde y\mid\theta)\,p(\theta\mid y)\,d\theta .$$
The prior $p(\theta)$ states what is believed before the data, the likelihood $p(y\mid\theta)$ is the model of Lesson 3.33, the posterior combines them, and the predictive averages the model for new data $\tilde y$ over the posterior. The denominator, the marginal likelihood, does not depend on $\theta$ and only normalizes. A prior is **conjugate** to a likelihood when the posterior stays in the prior's family, so that updating changes only its parameters.

**Beta–binomial for a default rate.** Let $n$ borrowers be exchangeable, each defaulting within a year with the same probability $p$, independently given $p$. With $k$ defaults the likelihood is $p^k(1-p)^{n-k}$. A Beta$(a,b)$ prior has density proportional to $p^{a-1}(1-p)^{b-1}$. Their product is proportional to $p^{a+k-1}(1-p)^{b+n-k-1}$, so the posterior is Beta$(a+k,\,b+n-k)$. The prior acts like $a$ earlier defaults and $b$ earlier survivals, and the posterior mean
$$E[p\mid y]=\frac{a+k}{a+b+n}=\frac{a+b}{a+b+n}\cdot\frac{a}{a+b}+\frac{n}{a+b+n}\cdot\frac{k}{n}$$
is a weighted average of the prior mean and the observed rate, with weight $n/(a+b+n)$ on the data.

**Credible bounds.** A 95% upper credible bound $u$ solves $P(p\le u\mid y)=0.95$. In general it needs the Beta quantile function. With $a=1$ and $k=0$, however, the posterior is Beta$(1,\,b+n)$, whose distribution function is $1-(1-u)^{b+n}$, so
$$u=1-0.05^{1/(b+n)}\approx\frac{3}{b+n},$$
because $-\ln 0.05\approx 3.0$; the approximation is the "rule of three". The Jeffreys prior Beta$(1/2,1/2)$, built from the Fisher information by a rule that gives the same answer under any reparameterization of $p$, has no closed-form bound, and its posterior density is infinite at $p=0$. The substitution $p=\sin^2 u$ removes the singularity: since $dp=2\sin u\cos u\,du$, a Beta$(1/2,\beta)$ density becomes proportional to $\cos^{2\beta-1}u$ on $(0,\pi/2)$, which a midpoint grid integrates accurately.

**The predictive count.** For $m$ future loans with the same $p$, the chance of a year without defaults is $E[(1-p)^m\mid y]$. Under a Beta$(a',b')$ posterior this equals $B(a',\,b'+m)/B(a',\,b')$, where $B$ is the beta function, and for $a'=1$ it simplifies to $b'/(b'+m)$. Because $(1-p)^m$ is convex in $p$, Jensen's inequality makes the predictive probability of a clean year larger than the plug-in value $(1-\hat p)^m$ at the posterior mean $\hat p=a'/(a'+b')$. The predictive count is also overdispersed relative to a binomial with $p=\hat p$: uncertainty about $p$ adds weight both to near-zero rates and to bad years.

**Normal–normal for a mean return.** With monthly returns $y_t\sim N(\mu,\sigma^2)$, $\sigma$ known, and a prior $\mu\sim N(m_0,s_0^2)$, the algebra of Lesson 2.35 gives a normal posterior $N(m_T,v_T)$ whose precision is $1/s_0^2+T/\sigma^2$. The prior is worth $\sigma^2/s_0^2$ months of data. The new objects are predictive. Next month's return is $N(m_T,\,\sigma^2+v_T)$, and the sum of the next $H$ monthly returns has predictive variance
$$H\sigma^2+H^2v_T$$
by the law of total variance: given $\mu$, the sum has variance $H\sigma^2$, and its conditional mean $H\mu$ varies with variance $H^2v_T$. Parameter uncertainty is negligible over a month and can dominate over a decade.

**Low-default portfolios.** A book with no defaults has a maximum likelihood estimate of zero, which no credit committee accepts as a probability. Kiefer (2009) argues for a Bayesian estimate with a prior elicited from experts. Pluto and Tasche (2005) take a conservative frequentist route, upper confidence bounds, and show how correlation between borrowers widens them. Both make the same point: with zero defaults the assumptions carry most of the answer, so they have to be stated. In the fund setting, Pástor and Stambaugh (2002) estimate alphas with explicit priors about pricing models and show that returns on passive assets outside the benchmark can sharpen those estimates.""",
        "case": r"""The Cedar fund-of-funds runs a fictional book of 80 small loans, and none defaulted last year. Its risk committee wants a one-year probability of default, a conservative bound and the chance of another clean year. The same desk asks how much a three-year record says about Komodo, one of its six funds.

**Step 1: three priors, one dataset.** With $k=0$ and $n=80$:
- **Uniform Beta(1,1):** the posterior is Beta(1, 81), with mean $1/82=1.220\%$ and 95% bound $1-0.05^{1/81}=3.631\%$.
- **Jeffreys Beta(1/2,1/2):** the posterior is Beta(0.5, 80.5), with mean $0.5/81=0.617\%$.
- **Beta(1,49):** a prior mean of 2% worth 50 loan-years of experience. The posterior is Beta(1, 129), with mean $1/130=0.769\%$ and bound $1-0.05^{1/129}=2.296\%$.

The rule of three, $3/(b+n)$ with $b+n=81$, gives 3.704%, close to the exact 3.631%. The posterior means differ by a factor of two across defensible priors, because zero defaults carry little information about how small $p$ is.

**Step 2: the Jeffreys bound by grid.** Under $p=\sin^2u$ the posterior density is proportional to $\cos^{160}u$. A midpoint grid of 1,000 cells on $(0,\,0.5)$, beyond which the density is below $10^{-9}$ of its peak, locates the 95% point of $u$ by linear interpolation inside its cell, and $\sin^2$ of that point is 2.365%. The Jeffreys bound lands close to the Beta(1,49) bound for a different reason: half a pseudo-default rather than 49 pseudo-survivals.

**Step 3: the next 80 loans.** Under Beta(1,81) the predictive probability of no default is $81/161=0.5031$. Plugging in the posterior mean gives $(81/82)^{80}=0.3747$. Both forecasts expect $80/82=0.9756$ defaults, but the predictive variance of the count is 1.8810 against a binomial 0.9637, so it puts more weight on a clean year and on bad years alike. Before the data, the prior predictive probability of zero defaults was $1/81=0.0123$ under the uniform prior and $49/129=0.3798$ under Beta(1,49). The uniform prior made every count from 0 to 80 equally likely, an implausible statement about a loan book. A prior that is flat in $p$ is not uninformative about the data.

**Step 4: Komodo's mean return.** Komodo's 36 monthly excess returns average 1.0%, with known monthly volatility $\sigma=4.0\%$. The desk's prior for the mean is $N(0.2\%,\,0.5\%^2)$, skeptical of large alphas and worth $16/0.25=64.0$ months of data. The data precision is $36/16=2.25$ and the prior precision is 4, so $v_T=1/6.25$ and the data receive weight 0.36. The posterior mean is $0.36\times1.0+0.64\times0.2=0.488\%$, with standard deviation 0.400%, and $P(\mu>0\mid y)=\Phi(1.22)=0.8888$. A flat prior would give $\Phi(1.50)=0.9332$. The predictive standard deviation of next month's return is $\sqrt{16+0.16}=4.0200\%$, essentially $\sigma$. For the sum of the next 120 monthly returns it is $\sqrt{120\times16+120^2\times0.16}=64.99\%$, against 43.82% if $\mu$ were known: over a decade, estimation risk contributes more variance than the monthly noise.

**Evidence.** Theoretical models (Beta–binomial, normal–normal and, below, a one-factor default model) applied to a synthetic loan book and fictional fund returns. No historical default or return data are used.""",
        "workflow": r"""**Tools.** Conjugate results need only `scipy.stats`. The recipe reproduces Steps 1 and 3 (SciPy 1.11 or later):

```python
from scipy import stats

n, k = 80, 0
for a, b in [(1, 1), (0.5, 0.5), (1, 49)]:
    post = stats.beta(a + k, b + n - k)
    print(a, b, post.mean(), post.ppf(0.95))      # (1, 1): 0.0122, 0.03631
pred = stats.betabinom(80, 1 + k, 1 + n - k)       # next 80 loans, Beta(1, 81) posterior
print(pred.pmf(0), pred.mean(), pred.var())        # 0.5031, 0.9756, 1.881
```

A model without a conjugate prior, such as the one-factor model below, needs numerical integration over the factor, and with more parameters a sampler; Lessons 36.2 and 36.3 build the samplers. For one parameter, quadrature is enough:

```python
import numpy as np
from scipy import integrate, stats

rho = 0.2

def clean_year(p):
    c = stats.norm.ppf(p)
    f = lambda z: stats.norm.sf((c - np.sqrt(rho) * z) / np.sqrt(1 - rho)) ** 80 * stats.norm.pdf(z)
    return integrate.quad(f, -10, 10)[0]

Z = integrate.quad(clean_year, 0, 0.25)[0]
print(integrate.quad(lambda p: p * clean_year(p), 0, 0.25)[0] / Z)   # about 0.0408
```

**Diagnostics.**
- Report the posterior under at least two priors that a reasonable reviewer could hold. If a decision changes between them, the data have not settled it.
- Run a prior predictive check: draw parameters from the prior, simulate data, and ask whether the implied default counts or returns are plausible. The uniform prior fails it here.
- State the prior's worth in observations: $a+b$ loan-years for a Beta prior, $\sigma^2/s_0^2$ months for the normal prior. Komodo's prior is worth 64 months against 36 observed, and a prior that outweighs the data has to be defended explicitly.
- For a horizon longer than a month, use the predictive variance $H\sigma^2+H^2v_T$, not $H\sigma^2$.

**When the model fails.** The Beta–binomial assumes that borrowers default independently given $p$. Real defaults cluster, because a recession raises every borrower's default probability at once. In the one-factor (Vasicek) model, borrower $i$ defaults when $\sqrt{\rho}\,Z+\sqrt{1-\rho}\,\varepsilon_i<c$, with a common factor $Z$ and idiosyncratic $\varepsilon_i$, all standard normal, and $p=\Phi(c)$. Given $Z=z$, defaults are independent with probability $q(z)=\Phi\big((c-\sqrt{\rho}\,z)/\sqrt{1-\rho}\big)$, so the chance of a clean year is the average of $(1-q(z))^{80}$ over $z$. With asset correlation $\rho=0.2$ and a true $p$ of 10%, that chance is 6.22%, against $0.9^{80}=0.0218\%$ under independence: a good year for the common factor can hide a bad book. Put a uniform prior on $p$ over $(0,\,25\%)$ and integrate on a grid in $c$ (40 cells, with 20 factor points). The same zero defaults now give a posterior mean of 4.08% and a 95% bound of 13.4%, against 1.22% and 3.63% under independence. Because the likelihood falls slowly in $p$, the prior's upper limit matters: capping it at 10% gives 2.91% and 8.2%. One year of zero defaults cannot distinguish a safe book of independent borrowers from a riskier correlated one, because the year is a single draw of $Z$. Report the correlation assumption and the prior range with the number, or pool evidence across years and peer books.

**What to report.** The prior and why it was chosen, with its worth in observations; the likelihood's independence or correlation assumption; the posterior mean and a stated bound; the predictive probability that the decision actually uses; and a prior-sensitivity row. Never quote a bound without the prior that produced it.""",
        "formula": "p\\mid k\\sim\\text{Beta}(a+k,\\;b+n-k),\\qquad u_{95}=1-0.05^{1/(b+n)}\\ \\ (a=1,\\ k=0),\\qquad P(\\tilde k=0\\mid y)=\\frac{B(a',\\,b'+m)}{B(a',\\,b')},\\qquad \\operatorname{Var}\\Big(\\sum_{h\\le H}\\tilde y_h\\,\\Big|\\,y\\Big)=H\\sigma^2+H^2v_T",
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, sin, cos, pi
import numpy as np

# Normal CDF: Abramowitz-Stegun 26.2.17 (error below 7.5e-8).
def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def npdf(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

# Cedar loan book: k defaults among n borrowers in one year.
n = 80
k = 0

# Step 1: Beta(a, b) prior -> Beta(a + k, b + n - k) posterior.
def post_mean(a, b):
    return (a + k) / (a + b + n)

def upper95_a1(b):
    # Only for a = 1 and k = 0: the posterior CDF is 1 - (1 - u)^(b + n).
    return 1 - exp(log(0.05) / (b + n))

print("Posterior mean, uniform Beta(1,1), percent:", f"{post_mean(1, 1) * 100:.3f}")
print("Posterior mean, Jeffreys Beta(0.5,0.5), percent:", f"{post_mean(0.5, 0.5) * 100:.3f}")
print("Posterior mean, Beta(1,49), percent:", f"{post_mean(1, 49) * 100:.3f}")
print("95% upper bound, uniform, percent:", f"{upper95_a1(1) * 100:.3f}")
print("95% upper bound, Beta(1,49), percent:", f"{upper95_a1(49) * 100:.3f}")
print("Rule-of-three bound 3/(n+1), percent:", f"{3 / (n + 1) * 100:.3f}")

# Step 2: Jeffreys posterior Beta(0.5, 80.5). With p = sin(u)^2 its density in u
# is proportional to cos(u)^160, which is smooth at u = 0.
m = 1000
h = 0.5 / m   # cos(u)^160 < 1e-9 beyond u = 0.5
total = 0.0
for j in range(m):
    u = (j + 0.5) * h
    total += exp(160 * log(cos(u))) * h
cum = 0.0
u95 = 0.0
found = 0
for j in range(m):
    u = (j + 0.5) * h
    piece = exp(160 * log(cos(u))) * h
    if found == 0:
        if cum + piece >= 0.95 * total:
            u95 = j * h + h * (0.95 * total - cum) / piece
            found = 1
    cum += piece
print("95% upper bound, Jeffreys, percent:", f"{sin(u95) ** 2 * 100:.3f}")

# Step 3: predictive for the next 80 loans under Beta(1, 81).
# Beta-binomial: P(0 of m) = B(a, b + m) / B(a, b) = b / (b + m) when a = 1.
print("Predictive P(0 defaults in next 80):", f"{81 / 161:.4f}")
print("Plug-in P(0 defaults) at the posterior mean:", f"{exp(80 * log(81 / 82)):.4f}")
print("Expected defaults next year:", f"{80 / 82:.4f}")
ap = 1.0
bp = 81.0
mm = 80
print("Predictive variance of the count:", f"{mm * ap * bp * (ap + bp + mm) / ((ap + bp) ** 2 * (ap + bp + 1)):.4f}")
print("Binomial variance at the posterior mean:", f"{mm * (1 / 82) * (81 / 82):.4f}")
print("Prior predictive P(0 of 80), uniform prior:", f"{1 / 81:.4f}")
print("Prior predictive P(0 of 80), Beta(1,49):", f"{49 / 129:.4f}")

# Step 4: normal-normal for Komodo's mean monthly excess return (percent), sigma known.
m0 = 0.2
s0 = 0.5
months = 36
ybar = 1.0
sig = 4.0
prec = 1 / s0 ** 2 + months / sig ** 2
v = 1 / prec
mpost = (m0 / s0 ** 2 + months * ybar / sig ** 2) * v
print("Prior worth, months:", f"{sig ** 2 / s0 ** 2:.1f}")
print("Weight on the data:", f"{(months / sig ** 2) * v:.4f}")
print("Posterior mean of mu, percent:", f"{mpost:.4f}")
print("Posterior sd of mu, percent:", f"{sqrt(v):.4f}")
print("Posterior z, skeptical prior:", f"{mpost / sqrt(v):.2f}")
print("P(mu > 0), skeptical prior:", f"{phi(mpost / sqrt(v)):.4f}")
print("Posterior z, flat prior:", f"{ybar / (sig / sqrt(months)):.2f}")
print("P(mu > 0), flat prior:", f"{phi(ybar / (sig / sqrt(months))):.4f}")
print("Predictive sd of next month, percent:", f"{sqrt(sig ** 2 + v):.4f}")
H = 120
print("Predictive sd of a 120-month sum, percent:", f"{sqrt(H * sig ** 2 + H * H * v):.2f}")
print("Plug-in sd of a 120-month sum, percent:", f"{sqrt(H * sig ** 2):.2f}")

# Step 5 (failure): one-factor defaults, asset correlation rho, uniform prior on p in (0, pmax).
# Grid over the threshold c = PhiInverse(p): p = Phi(c) and dp = npdf(c) dc.
rho = 0.2
sr = sqrt(rho)
s1 = sqrt(1 - rho)
nz = 20
dz = 10.0 / nz
zi = np.array(range(nz))
zs = (zi + 0.5) * dz - 5.0
zw = zi * 0.0
for i in range(nz):
    zw = np.where(zi == i, npdf(zs[i]) * dz, zw)

def zero_default_lik(c):
    # P(no default among n | c): average (1 - q(z))^n over the factor z ~ N(0, 1).
    acc = 0.0
    for i in range(nz):
        q = phi((c - sr * zs[i]) / s1)
        acc += zw[i] * exp(n * log(1 - q))
    return acc

def inv_phi(p):
    lo = -8.0
    hi = 8.0
    for i in range(45):
        mid = 0.5 * (lo + hi)
        if phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)

def one_factor(pmax):
    cmin = -5.0
    cells = 40
    hc = (inv_phi(pmax) - cmin) / cells
    idx = np.array(range(cells))
    wv = idx * 0.0
    wsum = 0.0
    msum = 0.0
    for j in range(cells):
        c = cmin + (j + 0.5) * hc
        w = npdf(c) * hc * zero_default_lik(c)
        wv = np.where(idx == j, w, wv)
        wsum += w
        msum += w * phi(c)
    cum = 0.0
    c95 = 0.0
    found = 0
    for j in range(cells):
        if found == 0:
            if cum + wv[j] >= 0.95 * wsum:
                c95 = cmin + j * hc + hc * (0.95 * wsum - cum) / wv[j]
                found = 1
        cum += wv[j]
    return [msum / wsum, phi(c95)]

print("P(0 of 80) at p = 10%, independent, percent:", f"{exp(n * log(0.9)) * 100:.4f}")
print("P(0 of 80) at p = 10%, rho = 0.2, percent:", f"{zero_default_lik(inv_phi(0.10)) * 100:.2f}")
r25 = one_factor(0.25)
print("One-factor posterior mean, prior to 25%, percent:", f"{r25[0] * 100:.2f}")
print("One-factor 95% bound, prior to 25%, percent:", f"{r25[1] * 100:.1f}")
r10 = one_factor(0.10)
print("One-factor posterior mean, prior to 10%, percent:", f"{r10[0] * 100:.2f}")
print("One-factor 95% bound, prior to 10%, percent:", f"{r10[1] * 100:.1f}")
""",
        "expected": None,
        "task": 'The Cedar loan book grows to 120 borrowers and records one default in the next year. (a) Treat the new year as a fresh book: using only its data (one default in 120) with each of the Beta(1,1) and Beta(1,49) priors, give the posterior, its mean and the 95% upper credible bound. For a Beta(2, β) posterior the probability above u is (1 − u)^β (1 + βu), so solve (1 − u)^β (1 + βu) = 0.05 by bisection in the worksheet. (b) Under the uniform-prior posterior, give the predictive probability of no default among the next 120 loans and compare it with the plug-in value at the posterior mean. (c) Explain why a one-factor model with positive asset correlation would widen the bound, and why one year of data cannot measure that correlation.',
        "solution": "(a) Beta(1,1) gives the posterior Beta(2, 120), with mean 2/122 = 1.639%; bisection on (1 − u)^120 (1 + 120u) = 0.05 gives a 95% bound of 3.860%. Beta(1,49) gives Beta(2, 168), with mean 2/170 = 1.176% and bound 2.776%. (b) Under Beta(2, 120), P(no default in 120) = B(2, 240)/B(2, 120) = (120 × 121)/(240 × 241) = 0.2510, against the plug-in (1 − 2/122)^120 = 0.1376. The predictive value is larger because averaging the convex function (1 − p)^120 over the posterior gives weight to low default rates. (c) With correlation, a year with one default is also likely under a high p when the common factor was benign, so the likelihood falls slowly in p and the posterior keeps mass at higher rates; the bound widens and depends on the prior's upper limit. One year is one draw of the common factor, so it carries almost no information about ρ, which has to come from a longer history, peer books or a stated assumption. Updating sequentially instead, from last year's posteriors Beta(1, 81) and Beta(1, 129), would give Beta(2, 200) and Beta(2, 248), with means 0.990% and 0.800% and bounds 2.338% and 1.891%, because the clean year of 80 loans would then count as well.",
        "questions": [
            ('A book of 59 exchangeable borrowers records no defaults in a year. With a uniform Beta(1,1) prior on the default probability, what is the 95% upper credible bound?', '4.87%', '5.08%', '1.64%', "The posterior is Beta(1, 60), whose distribution function is 1 − (1 − u)^60, so u = 1 − 0.05^(1/60) = 4.87%. The figure 5.08% is the rule of three applied as 3/59, an approximation that also drops the prior's pseudo-observation. The figure 1.64% is the posterior mean 1/61, a centre of the posterior, not a bound."),
            ('Under a uniform Beta(1,1) prior on a default rate, what does the prior predictive distribution say about the number of defaults among 80 borrowers?', 'Every count from 0 to 80 is equally likely, each with probability 1/81', 'Counts near 40 are most likely, as in a binomial with p fixed at 0.5', 'Zero defaults is most likely, because the prior carries no information', 'The prior predictive averages the binomial over the prior: C(80, k) B(k + 1, 81 − k) = 1/81 for every k. A binomial with p fixed at 0.5 would peak at 40, but averaging over a uniform p flattens it completely. A prior that is flat in p is therefore informative about counts, and for a low-default book it is implausible, which a prior predictive check reveals.'),
            ("A fund's mean monthly return has the posterior N(0.5%, 0.3%²), and the volatility of its monthly return is known to be 3.0%. What is the predictive standard deviation of next month's return?", '3.015%', '3.000%', '3.300%', 'The predictive variance adds the return variance and the posterior variance of the mean: 3.0² + 0.3² = 9.09, so the standard deviation is 3.015%. The figure 3.000% ignores parameter uncertainty, as a plug-in forecast does. The figure 3.300% adds standard deviations instead of variances.'),
            ("A desk's prior for a default rate is Beta(2, 198), a 1% mean worth 200 loan-years. A new book of 100 loans shows no defaults in a year. What is the posterior mean default rate?", '0.67%', '1.00%', '0.34%', 'The posterior is Beta(2 + 0, 198 + 100) = Beta(2, 298), with mean 2/300 = 0.67%. The figure 1.00% is the prior mean, which ignores the 100 clean loan-years. The figure 0.34% is the posterior mode, 1/298, which lies below the mean because the Beta posterior is skewed to the right.'),
        ],
        "references": [
            ('Kiefer 2009 · Default estimation for low-default portfolios', 'https://doi.org/10.1016/j.jempfin.2008.03.004'),
            ('Pluto & Tasche 2005 · Estimating probabilities of default for low default portfolios (arXiv)', 'https://arxiv.org/abs/cond-mat/0411699'),
            ('Pástor & Stambaugh 2002 · Mutual fund performance and seemingly unrelated assets', 'https://doi.org/10.1016/S0304-405X(02)00064-8'),
        ],
        "terms": [
            ('Conjugate prior', 'A prior whose family is preserved by the likelihood, so that updating changes only its parameters. The Beta prior is conjugate to binomial default counts.'),
            ('Posterior predictive distribution', 'The distribution of future data averaged over the posterior of the parameters. It carries both the randomness of outcomes and the uncertainty about the parameters.'),
            ('Credible bound', 'A value that the parameter lies below with a stated posterior probability, given the prior and the data. Because it depends on the prior, it must be quoted with it.'),
        ],
    },
    {
        "id": '36.2',
        "part": 1,
        "title": 'Markov chain Monte Carlo: Metropolis–Hastings and Gibbs sampling',
        "objective": 'Derive why Metropolis–Hastings and Gibbs chains have the posterior as their stationary distribution, tune a random-walk proposal, and report effective sample size and Monte Carlo error honestly.',
        "principle": r"""Lesson 36.1 relied on conjugacy or on a one-dimensional grid. Neither scales: a 100-point grid in ten parameters has $10^{20}$ cells. **Markov chain Monte Carlo** (MCMC) builds a Markov chain whose stationary distribution is the posterior $\pi(\theta)=p(\theta\mid y)$ and replaces each posterior integral by an average along the chain. Lesson 2.34 measured the error of independent Monte Carlo draws; MCMC draws are dependent, and that dependence is what this lesson learns to measure.

**Metropolis–Hastings.** From the current state $x$, propose $y\sim q(y\mid x)$ and accept it with probability
$$\alpha(x,y)=\min\Big\{1,\ \frac{\pi(y)\,q(x\mid y)}{\pi(x)\,q(y\mid x)}\Big\};$$
otherwise stay at $x$. For $y\ne x$ the transition density is $K(x,y)=q(y\mid x)\,\alpha(x,y)$, so
$$\pi(x)K(x,y)=\min\{\pi(x)q(y\mid x),\ \pi(y)q(x\mid y)\}=\pi(y)K(y,x).$$
The middle expression is symmetric in $x$ and $y$. This is **detailed balance**. A proposal can also be rejected, so the chain stays at $y$ with probability $r(y)=1-\int K(y,x)\,dx$. Integrating both sides over $x$ and adding that mass gives $\int\pi(x)K(x,y)\,dx+\pi(y)\,r(y)=\pi(y)\int K(y,x)\,dx+\pi(y)\,r(y)=\pi(y)$: if the chain is distributed as $\pi$ now, it stays so. Only the ratio $\pi(y)/\pi(x)$ enters, so the marginal likelihood cancels and an unnormalized posterior suffices. Metropolis et al. (1953) used a symmetric proposal, for which the $q$ terms cancel; Hastings (1970) allowed asymmetric ones. Stationarity alone is not enough: the chain must also be able to reach every region of the posterior (irreducibility), and the ergodic theorem then makes chain averages converge to posterior expectations.

**The random-walk trade-off.** With $y=x+s\,Z$, $Z\sim N(0,1)$, a small step is almost always accepted but barely moves, and a large step is rarely accepted. For a standard normal target the stationary acceptance rate can be computed. By the symmetry of the proposal, the expected acceptance equals $2\,P(|Y|<|X|)$ with $X\sim N(0,1)$ and $Y=X+sZ$. Now $|Y|<|X|$ exactly when $U=Y-X$ and $V=Y+X$ have opposite signs; $U$ and $V$ are jointly normal with correlation $s/\sqrt{4+s^2}$, and the orthant probability of a bivariate normal gives
$$\bar\alpha(s)=\frac{2}{\pi}\arctan\frac{2}{s}.$$
Both extremes produce strongly autocorrelated chains, so the proposal scale is a tuning parameter with an interior best value.

**Gibbs sampling.** Split $\theta$ into blocks and draw each block from its **full conditional** given the others. Each such draw is a Metropolis–Hastings step whose proposal is the full conditional itself, and its acceptance probability is exactly one. Gelfand and Smith (1990) brought the method into Bayesian computation, and Casella and George (1992) explain why it works. For normal returns with independent priors $\mu\sim N(m_0,\tau^2)$ and $\sigma^2$ scaled inverse chi-square with $\nu_0$ degrees of freedom and scale $s_0^2$, the joint posterior has no standard form, but both conditionals do:
$$\mu\mid\sigma^2,y\sim N\!\Big(\frac{m_0/\tau^2+n\bar y/\sigma^2}{1/\tau^2+n/\sigma^2},\ \frac{1}{1/\tau^2+n/\sigma^2}\Big),\qquad \sigma^2\mid\mu,y\sim\frac{\nu_0s_0^2+\sum_t(y_t-\mu)^2}{\chi^2_{\nu_0+n}}.$$
The second follows from multiplying the prior kernel $(\sigma^2)^{-\nu_0/2-1}e^{-\nu_0s_0^2/(2\sigma^2)}$ by the likelihood kernel $(\sigma^2)^{-n/2}e^{-\sum(y_t-\mu)^2/(2\sigma^2)}$. A chi-square variable with an even number $2k$ of degrees of freedom is $-2\ln(u_1\cdots u_k)$ for independent uniforms, because $-2\ln u$ is exponential with mean 2.

**Burn-in, autocorrelation and Monte Carlo error.** Early draws still remember the starting point and are discarded as **burn-in**. For the rest, the chain average $\bar\theta$ of $N$ draws has variance close to $\sigma_\theta^2/N_{\text{eff}}$, where
$$N_{\text{eff}}=\frac{N}{1+2\sum_{k\ge1}\rho_k}=N\,\frac{1-\rho_1}{1+\rho_1}\ \ \text{for an AR(1) chain},$$
$\rho_k$ is the lag-$k$ autocorrelation, and the **Monte Carlo standard error** (MCSE) is $\sigma_\theta/\sqrt{N_{\text{eff}}}$. The AR(1) shortcut uses only the lag-1 autocorrelation and understates the error when the autocorrelations decay more slowly than geometrically. Lesson 36.3 introduces the estimators that ArviZ reports, which sum many lags and compare several chains.""",
        "case": r"""The Cedar desk tests its samplers on targets whose answer is known before using them on anything else. The worksheet draws uniforms from a linear congruential generator, $\text{state}\leftarrow(1103515245\cdot\text{state}+12345)\bmod 2^{31}$ with $u=(\text{state}+0.5)/2^{31}$ (the multiplier and increment of the ANSI C example generator), takes two uniforms per proposal (Box–Muller) and one for each accept test, and keeps running sums instead of stored chains.

**Step 1: three proposal scales on a standard normal.** Each chain runs 500 steps from 0 with seed 777.
- **Proposal sd 0.1:** acceptance 0.988, against the stationary 0.968. Lag-1 autocorrelation is 0.969, so the AR(1) effective sample size is $500\times0.031/1.969\approx7.9$ and the MCSE of the mean is 0.138.
- **Proposal sd 2.4:** acceptance 0.476 (stationary 0.442), autocorrelation 0.569, effective size 137.4 and MCSE 0.073.
- **Proposal sd 25:** acceptance 0.068 (stationary 0.051), autocorrelation 0.877, effective size 32.9 and MCSE 0.175.

The chain means, −0.104, −0.024 and −0.071, are all within about one MCSE of the true 0, but only the middle scale earns a useful effective size from its 500 draws. The near-perfect acceptance of the smallest step is a symptom, not a success.

**Step 2: a Gibbs sampler for Garuda's returns.** Garuda, one of the six funds, reported twelve monthly returns (%): 1.2, 0.4, −0.6, 2.1, 0.9, −1.1, 1.5, 0.2, −9.8, 1.8, 0.7 and 1.1. Their mean is −0.1333 and the sum of squared deviations is 111.4467, of which the −9.8 month alone contributes 93.4444. The priors are $\mu\sim N(0,10^2)$ and $\sigma^2$ scaled inverse chi-square with $\nu_0=4$ and $s_0^2=4$. Each iteration draws $\sigma^2$ given $\mu$, using $\chi^2_{16}=-2\ln$ of a product of eight uniforms, then $\mu$ given $\sigma^2$. The run starts at $\mu=0$ with seed 2024, makes 300 iterations and drops the first 50.
- **Mean $\mu$:** the 250 kept draws give a posterior mean of −0.048, with MCSE 0.060 and effective size 218.
- **Variance $\sigma^2$:** posterior mean 9.823, with MCSE 0.269 and effective size 226.

**Step 3: check against quadrature.** Integrating $\sigma^2$ out analytically leaves a one-dimensional posterior for $\mu$, proportional to $e^{-\mu^2/200}\,(\nu_0s_0^2+\sum_t(y_t-\mu)^2)^{-(\nu_0+n)/2}$, and $E[\sigma^2\mid\mu,y]=(\nu_0s_0^2+\sum_t(y_t-\mu)^2)/(\nu_0+n-2)$. A 400-point grid gives exact posterior means of −0.132 for $\mu$ and 9.796 for $\sigma^2$. Both Gibbs estimates lie within two MCSEs of these values: the gap for $\mu$ is 0.084, or 1.4 MCSEs, which is ordinary simulation noise. The variance estimate is dominated by one month, because a normal likelihood can absorb a crash only by widening every month; Lesson 36.6 returns to this point.

**Evidence.** Synthetic experiments: each target is chosen so that the right answer is known (a standard normal, a two-mode mixture, an exact quadrature value), and the twelve returns are fictional.""",
        "workflow": r"""**Tools.** In practice nobody hand-codes a sampler for a model like Garuda's. PyMC writes the model and samples it; ArviZ summarizes the draws. The recipe below fits the same model with PyMC's default sampler (NUTS, the subject of Lesson 36.3) and with random-walk Metropolis (tested with PyMC 6.5 and ArviZ 1.4):

```python
import numpy as np
import pymc as pm
import arviz as az

y = np.array([1.2, 0.4, -0.6, 2.1, 0.9, -1.1, 1.5, 0.2, -9.8, 1.8, 0.7, 1.1])
with pm.Model() as model:
    mu = pm.Normal("mu", mu=0.0, sigma=10.0)
    sigma2 = pm.InverseGamma("sigma2", alpha=2.0, beta=8.0)   # scaled inv-chi-square(4, 4)
    pm.Normal("y", mu=mu, sigma=pm.math.sqrt(sigma2), observed=y)
    idata = pm.sample(draws=2000, tune=1000, chains=4, random_seed=2024)
    rw = pm.sample(draws=2000, tune=1000, chains=4, step=pm.Metropolis(), random_seed=2024)
print(az.summary(idata, var_names=["mu", "sigma2"]))   # mean, sd, mcse_mean, ess_bulk, r_hat
print(az.summary(rw, var_names=["mu", "sigma2"]))
```

A scaled inverse chi-square with $\nu_0$ degrees of freedom and scale $s_0^2$ is an inverse gamma with shape $\nu_0/2$ and scale $\nu_0s_0^2/2$, hence `alpha=2.0, beta=8.0`. PyMC's `Metropolis` step tunes its proposal scale during the `tune` draws, which are then discarded like a burn-in. A hand-written Gibbs sampler in numpy, as in the worksheet, is still worth having for models whose full conditionals are standard, because each iteration is cheap and has no tuning.

**Diagnostics.**
- Compare the acceptance rate with the scale of the moves. Acceptance near one with a small step, or near zero with a large one, both mean a high autocorrelation.
- Report the effective sample size and the MCSE for every quantity you publish, and run long enough that the MCSE is small relative to the posterior standard deviation. ArviZ's `az.ess` and `az.mcse` compute both from many lags.
- Validate a sampler on a target with a known answer before trusting it on a new model, as Step 3 does.
- Trace plots (`az.plot_trace`) show burn-in drift and stuck periods that summary numbers hide.

**When the model fails.** The theory guarantees convergence as the number of steps grows, not in 500 steps. Take a two-mode target, $0.5\,N(-3,0.5^2)+0.5\,N(3,0.5^2)$, whose mean is 0 and whose modes are separated by twelve standard deviations of each component. Start at 3 with proposal sd 0.5 and seed 12345. Over 500 steps the acceptance rate is 0.668, a healthy-looking value, and the chain mean is 3.006. Every draw is above zero (share 1.000), and the AR(1) effective size of 52.6 gives a naive MCSE of 0.066, so the chain reports $3.006\pm0.066$ for a quantity whose true value is 0. Nothing in the single chain's own output signals the failure, because the chain is mixing well within the one mode it has found. With proposal sd 6.0 the chain jumps between the modes: acceptance falls to 0.202, the mean is 0.586, the share above zero is 0.598, and the MCSE of 0.414 now honestly reflects how few crossings 500 steps contain. Posteriors with separated modes arise in finance from regime-switching models (Lesson 3.37), whose regime labels can swap, and from likelihoods with several local optima. The defence is several chains from dispersed starting points, compared with the diagnostics of Lesson 36.3.

**What to report.** The sampler and its settings (proposal scale or tuning length), the seed, the number of iterations and the burn-in, the acceptance rate, and for each published quantity its posterior mean, effective sample size and MCSE, with the library versions.""",
        "formula": '\\alpha(x,y)=\\min\\Big\\{1,\\ \\frac{\\pi(y)\\,q(x\\mid y)}{\\pi(x)\\,q(y\\mid x)}\\Big\\},\\qquad \\pi(x)K(x,y)=\\pi(y)K(y,x),\\qquad \\bar\\alpha(s)=\\frac{2}{\\pi}\\arctan\\frac{2}{s},\\qquad N_{\\text{eff}}=\\frac{N}{1+2\\sum_{k\\ge1}\\rho_k}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, pi

M = 2147483648

# Exact stationary acceptance for a N(0, 1) target and N(0, s^2) proposals: (2/pi) atan(2/s).
def atan_small(a):
    # integral of 1/(1 + t^2) from 0 to a, for 0 <= a <= 1 (midpoint rule)
    h = a / 200
    acc = 0.0
    for i in range(200):
        t = (i + 0.5) * h
        acc += h / (1 + t * t)
    return acc

def atan(a):
    if a > 1:
        return pi / 2 - atan_small(1 / a)
    return atan_small(a)

# Random-walk Metropolis with the LCG state <- (1103515245 state + 12345) mod 2^31: per step, two uniforms for the
# Box-Muller proposal and one for the accept test. Target 0 is N(0, 1);
# target 1 is 0.5 N(-3, 0.5^2) + 0.5 N(3, 0.5^2). Running sums only, no stored chain.
def chain(kind, x0, step, seed, n):
    state = seed
    x = x0
    dx = exp(-2 * (x + 3) * (x + 3)) + exp(-2 * (x - 3) * (x - 3))
    acc = 0
    s1 = 0.0
    s2 = 0.0
    lag = 0.0
    pos = 0
    first = 0.0
    prev = 0.0
    for t in range(n):
        state = (1103515245 * state + 12345) % M
        u1 = (state + 0.5) / M
        state = (1103515245 * state + 12345) % M
        u2 = (state + 0.5) / M
        state = (1103515245 * state + 12345) % M
        u3 = (state + 0.5) / M
        y = x + step * sqrt(-2 * log(u1)) * cos(2 * pi * u2)
        if kind == 0:
            if log(u3) < 0.5 * (x * x - y * y):
                x = y
                acc += 1
        else:
            dy = exp(-2 * (y + 3) * (y + 3)) + exp(-2 * (y - 3) * (y - 3))
            if u3 * dx < dy:
                x = y
                dx = dy
                acc += 1
        if t == 0:
            first = x
        else:
            lag += x * prev
        prev = x
        s1 += x
        s2 += x * x
        if x > 0:
            pos += 1
    mean = s1 / n
    var = s2 / n - mean * mean
    # lag-1 autocorrelation about the chain mean
    num = lag - mean * ((s1 - first) + (s1 - x)) + (n - 1) * mean * mean
    r1 = num / (n * var)
    ess = n * (1 - r1) / (1 + r1)
    return [acc / n, mean, sqrt(var), r1, ess, pos / n]

print("Step 1: N(0,1) target, 500 steps from 0, seed 777")
for s in [0.1, 2.4, 25.0]:
    r = chain(0, 0.0, s, 777, 500)
    print(f"Acceptance, proposal sd {s}:", f"{r[0]:.3f}")
    print(f"Stationary acceptance (2/pi)atan(2/s), sd {s}:", f"{2 / pi * atan(2 / s):.3f}")
    print(f"Chain mean, sd {s}:", f"{r[1]:.3f}")
    print(f"Lag-1 autocorrelation, sd {s}:", f"{r[3]:.3f}")
    print(f"AR(1) effective sample size, sd {s}:", f"{r[4]:.1f}")
    print(f"MCSE of the mean, sd {s}:", f"{r[2] / sqrt(r[4]):.3f}")

print("Failure: two-mode target, 500 steps from 3, seed 12345")
for s in [0.5, 6.0]:
    r = chain(1, 3.0, s, 12345, 500)
    print(f"Two-mode acceptance, sd {s}:", f"{r[0]:.3f}")
    print(f"Two-mode chain mean, sd {s}:", f"{r[1]:.3f}")
    print(f"Two-mode share above zero, sd {s}:", f"{r[5]:.3f}")
    print(f"Two-mode AR(1) ESS, sd {s}:", f"{r[4]:.1f}")
    print(f"Two-mode naive MCSE, sd {s}:", f"{r[2] / sqrt(r[4]):.3f}")

# Step 2: Gibbs sampler for Garuda's 12 monthly returns (percent).
# Priors: mu ~ N(0, 10^2); sigma^2 ~ scaled inverse chi-square (nu0 = 4, s0^2 = 4).
y = [1.2, 0.4, -0.6, 2.1, 0.9, -1.1, 1.5, 0.2, -9.8, 1.8, 0.7, 1.1]
nobs = len(y)
ybar = sum(y) / nobs
sbar = 0.0
for v in y:
    sbar += (v - ybar) * (v - ybar)
nu0 = 4
s02 = 4.0
tau2 = 100.0
print("Sample mean:", f"{ybar:.4f}")
print("Sum of squared deviations:", f"{sbar:.4f}")
print("Crash month's squared deviation:", f"{(-9.8 - ybar) * (-9.8 - ybar):.4f}")

def summarize(s1, s2, lag, first, last, n):
    # mean, MCSE and AR(1) effective sample size from running sums
    mean = s1 / n
    var = s2 / n - mean * mean
    r1 = (lag - mean * ((s1 - first) + (s1 - last)) + (n - 1) * mean * mean) / (n * var)
    ess = n * (1 - r1) / (1 + r1)
    return [mean, sqrt(var / ess), ess]

def gibbs(seed, iters, burn):
    state = seed
    mu = 0.0
    kept = 0
    m1 = 0.0
    m2 = 0.0
    mlag = 0.0
    mfirst = 0.0
    mprev = 0.0
    v1 = 0.0
    v2 = 0.0
    vlag = 0.0
    vfirst = 0.0
    vprev = 0.0
    for it in range(iters):
        # sigma^2 | mu, y = (nu0 s0^2 + S(mu)) / chi-square(16); chi-square(16) = -2 log(product of 8 uniforms)
        prod = 1.0
        for i in range(8):
            state = (1103515245 * state + 12345) % M
            prod = prod * (state + 0.5) / M
        sig2 = (nu0 * s02 + sbar + nobs * (mu - ybar) * (mu - ybar)) / (-2 * log(prod))
        # mu | sigma^2, y ~ N(mean, 1 / precision)
        prec = 1 / tau2 + nobs / sig2
        state = (1103515245 * state + 12345) % M
        u1 = (state + 0.5) / M
        state = (1103515245 * state + 12345) % M
        u2 = (state + 0.5) / M
        mu = (nobs * ybar / sig2) / prec + sqrt(-2 * log(u1)) * cos(2 * pi * u2) / sqrt(prec)
        if it >= burn:
            if kept == 0:
                mfirst = mu
                vfirst = sig2
            else:
                mlag += mu * mprev
                vlag += sig2 * vprev
            mprev = mu
            vprev = sig2
            kept += 1
            m1 += mu
            m2 += mu * mu
            v1 += sig2
            v2 += sig2 * sig2
    a = summarize(m1, m2, mlag, mfirst, mprev, kept)
    b = summarize(v1, v2, vlag, vfirst, vprev, kept)
    return [a[0], a[1], a[2], b[0], b[1], b[2]]

g = gibbs(2024, 300, 50)
print("Gibbs posterior mean of mu:", f"{g[0]:.3f}")
print("Gibbs MCSE for mu:", f"{g[1]:.3f}")
print("Gibbs ESS for mu:", f"{g[2]:.0f}")
print("Gibbs posterior mean of sigma^2:", f"{g[3]:.3f}")
print("Gibbs MCSE for sigma^2:", f"{g[4]:.3f}")
print("Gibbs ESS for sigma^2:", f"{g[5]:.0f}")

# Check: integrate sigma^2 out analytically, then a 1-D grid over mu.
# p(mu | y) is proportional to exp(-mu^2 / 200) (nu0 s0^2 + S(mu))^(-(nu0 + n)/2),
# and E[sigma^2 | mu, y] = (nu0 s0^2 + S(mu)) / (nu0 + n - 2).
wsum = 0.0
msum = 0.0
vsum = 0.0
for j in range(400):
    m = -8.0 + (j + 0.5) * 0.04
    a = nu0 * s02 + sbar + nobs * (m - ybar) * (m - ybar)
    w = exp(-m * m / (2 * tau2) - 0.5 * (nu0 + nobs) * log(a))
    wsum += w
    msum += w * m
    vsum += w * a / (nu0 + nobs - 2)
print("Quadrature posterior mean of mu:", f"{msum / wsum:.3f}")
print("Quadrature posterior mean of sigma^2:", f"{vsum / wsum:.3f}")
print("Gibbs gap for mu:", f"{abs(g[0] - msum / wsum):.3f}")
print("Gibbs gap for mu in MCSEs:", f"{abs(g[0] - msum / wsum) / g[1]:.1f}")
""",
        "expected": None,
        "task": "Rerun Step 1 with proposal standard deviations 0.5, 1.0 and 5.0 (seed 777, 500 steps from 0). For each, report the acceptance rate, the stationary acceptance (2/π)arctan(2/s), the lag-1 autocorrelation, the AR(1) effective sample size and the MCSE of the mean, and say which scale you would use. Then remove the −9.8 crash month from Garuda's returns and compute the quadrature posterior means of μ and σ² from the remaining eleven returns under the same priors (the grid in Step 3 needs only ν0 + n = 15 in place of 16). Explain why one month moves the posterior mean of σ² so much, and what a Student-t likelihood would change.",
        "solution": "Proposal sd 0.5: acceptance 0.870 (stationary 0.844), lag-1 autocorrelation 0.850, effective size 40.5, MCSE 0.118. Sd 1.0: acceptance 0.714 (0.705), autocorrelation 0.768, effective size 65.7, MCSE 0.113. Sd 5.0: acceptance 0.236 (0.242), autocorrelation 0.759, effective size 68.6, MCSE 0.115. None beats the sd 2.4 chain of Step 1 (effective size 137.4). With 500 steps the effective sizes are themselves noisy, so choose a scale near 2.4 and run longer rather than reading small differences. Without the crash month the eleven returns have mean 0.7455 and a sum of squared deviations of 9.5073; the quadrature posterior means are 0.744 for μ and 2.125 for σ², against −0.132 and 9.796 with the crash. One observation moves the variance by a factor of 4.6 because the normal likelihood penalizes a deviation of 9.7 points quadratically, and the only way to make that month plausible is to widen σ for every month. A Student-t likelihood with few degrees of freedom has heavier tails, so it can treat the crash as a tail draw while σ² stays near the calm months' level. Whether that is the better model is an empirical question for the predictive checks of Lesson 36.6.",
        "questions": [
            ('A chain of 4,000 draws behaves like an AR(1) process with lag-1 autocorrelation 0.8. What is its effective sample size for the mean?', '444', '800', '2,222', 'For an AR(1) chain the effective size is N(1 − ρ)/(1 + ρ) = 4,000 × 0.2/1.8 = 444. The figure 800 multiplies by 1 − ρ but forgets that positive autocorrelation also inflates the variance through the 1 + ρ term. The figure 2,222 divides by 1 + ρ only, which ignores the shrinking of new information per draw.'),
            ('Why can Metropolis–Hastings sample a posterior known only up to its normalizing constant?', 'The constant cancels in the ratio π(y)/π(x) that sets the acceptance chance', 'The constant is estimated from the acceptance rate once burn-in has ended', 'Each accepted draw is reweighted by the constant after the chain has run', 'The acceptance probability depends on the target only through π(y)/π(x), so any constant multiplying the posterior cancels, and the marginal likelihood is never needed. The acceptance rate measures how often moves succeed and says nothing about the constant. Draws from Metropolis–Hastings are used unweighted; reweighting belongs to importance sampling.'),
            ('A random-walk Metropolis sampler with N(0, s²) proposals targets a N(0, 1) posterior, with s = 2. What stationary acceptance rate should you expect?', '0.50', '0.44', '0.68', 'The stationary acceptance for this pair is (2/π) arctan(2/s) = (2/π) arctan(1) = (2/π)(π/4) = 0.50. The figure 0.44 is the rate at s = 2.4, a different step. The figure 0.68 is the probability that a standard normal draw lies within one standard deviation of zero, which is not an acceptance probability.'),
            ('In a Gibbs sampler for normal returns with prior ν0 = 6 and s0² = 2, and n = 10 observations, the current μ gives a sum of squared residuals of 28. The next σ² is drawn as (ν0 s0² + 28)/X. What is X, and what is the conditional mean of σ²?', 'Chi-square with 16 df; mean 2.857', 'Chi-square with 10 df; mean 4.000', 'Chi-square with 16 df; mean 2.500', "The full conditional has ν0 + n = 16 degrees of freedom, and the mean of (ν0 s0² + S)/χ²_ν is (ν0 s0² + S)/(ν − 2) = (12 + 28)/14 = 2.857. Using 10 degrees of freedom drops the prior's contribution. Dividing 40 by 16 gives 2.500, the reciprocal of the mean of 1/σ², not the mean of σ²; the inverse chi-square needs ν − 2 in the denominator."),
        ],
        "references": [
            ('Metropolis et al. 1953 · Equation of state calculations by fast computing machines', 'https://doi.org/10.1063/1.1699114'),
            ('Hastings 1970 · Monte Carlo sampling methods using Markov chains and their applications', 'https://doi.org/10.1093/biomet/57.1.97'),
            ('Gelfand & Smith 1990 · Sampling-based approaches to calculating marginal densities', 'https://doi.org/10.1080/01621459.1990.10476213'),
            ('Casella & George 1992 · Explaining the Gibbs sampler', 'https://doi.org/10.1080/00031305.1992.10475878'),
        ],
        "terms": [
            ('Detailed balance', 'The condition that, under the target distribution, the probability flow from any state to another equals the flow back. It makes the target a stationary distribution of the chain.'),
            ('Effective sample size', 'The number of independent draws that would estimate a posterior mean as precisely as the autocorrelated chain does. Strong autocorrelation makes it much smaller than the number of draws.'),
            ('Monte Carlo standard error', 'The standard error of a chain average as an estimate of the posterior expectation: the posterior standard deviation divided by the square root of the effective sample size. It measures simulation noise, not posterior uncertainty.'),
        ],
    },
    {
        "id": '36.3',
        "part": 1,
        "title": 'Hamiltonian Monte Carlo and convergence diagnostics',
        "objective": 'Explain how Hamiltonian Monte Carlo uses gradients and why its step size has a stability limit, then read R-hat, bulk and tail effective sample sizes and divergences, and say what none of them can prove.',
        "principle": r"""Lesson 36.2's random walk explores by diffusion: crossing a posterior of width $D$ with steps of size $s$ takes on the order of $(D/s)^2$ steps, and larger steps are rejected. **Hamiltonian Monte Carlo** (HMC) uses the gradient of the log posterior to make long, directed moves that are still accepted with high probability. It was introduced in lattice physics as hybrid Monte Carlo (Duane et al. 1987).

**The Hamiltonian.** Treat the parameter as a position $q$, add an auxiliary momentum $p\sim N(0,I)$, and define
$$H(q,p)=U(q)+\tfrac12\,p^\top p,\qquad U(q)=-\log\pi(q),$$
where $\pi$ is the unnormalized posterior. The joint density $e^{-H}$ has the posterior as its $q$-marginal. Hamilton's equations, $\dot q=p$ and $\dot p=-\nabla U(q)$, move the pair along a contour of $H$. The exact flow conserves $H$, preserves volume and is reversible, so a proposal taken from it would always be accepted.

**Leapfrog and the Metropolis correction.** The flow is approximated by $L$ leapfrog steps of size $\varepsilon$:
$$p\leftarrow p-\tfrac{\varepsilon}{2}\nabla U(q),\qquad q\leftarrow q+\varepsilon\,p,\qquad p\leftarrow p-\tfrac{\varepsilon}{2}\nabla U(q).$$
Each step preserves volume and is reversible once the final momentum is negated, but it conserves $H$ only approximately. Accepting the end point with probability $\min\{1,e^{-\Delta H}\}$, where $\Delta H$ is the energy error, makes the chain exact for the posterior. Each iteration draws a fresh momentum, so the chain moves between energy levels.

**The stability limit.** For a normal target with standard deviation $\sigma$, $U(q)=q^2/(2\sigma^2)$ and one leapfrog step is the linear map
$$\begin{pmatrix}q'\\p'\end{pmatrix}=\begin{pmatrix}1-\tfrac{a}{2}&\varepsilon\\-\tfrac{\varepsilon}{\sigma^2}\big(1-\tfrac{a}{4}\big)&1-\tfrac{a}{2}\end{pmatrix}\begin{pmatrix}q\\p\end{pmatrix},\qquad a=\frac{\varepsilon^2}{\sigma^2}.$$
Its determinant is 1 and its trace is $2-a$. The eigenvalues lie on the unit circle, and the energy error stays bounded, only when $|2-a|<2$, that is $\varepsilon<2\sigma$. Beyond that, one eigenvalue exceeds 1 in modulus and the trajectory explodes. In a multivariate posterior the narrowest direction therefore sets the step size for all directions, which is why HMC needs a well-scaled parameterization (and a mass matrix, which PyMC and Stan adapt during warm-up).

**Tuning and NUTS.** HMC has two tuning parameters, $\varepsilon$ and $L$. Too short a path diffuses like a random walk; too long a path can loop back toward its start and waste gradient evaluations. The no-U-turn sampler (NUTS) of Hoffman and Gelman (2014) builds each trajectory by repeated doubling until it starts to turn back on itself, samples a point from it in a way that keeps the posterior exact, and adapts $\varepsilon$ during warm-up to a target acceptance statistic. Betancourt (2017) gives the geometric picture.

**Convergence diagnostics.** No diagnostic proves convergence; each one can only reveal a failure.
- **R-hat.** Run $m$ chains from dispersed starting points and split each in half, giving sequences of length $n$. With $W$ the average within-sequence variance and $B$ equal to $n$ times the variance of the sequence means, $\widehat{\text{var}}^+=\frac{n-1}{n}W+\frac1nB$ and $\hat R=\sqrt{\widehat{\text{var}}^+/W}$. It exceeds 1 when the sequences disagree. Splitting also catches a chain that drifts. [Gelman and Rubin (1992)](https://doi.org/10.1214/ss/1177011136) proposed the unsplit form.
- **Rank normalization.** Vehtari et al. (2021) replace the pooled draws by normal scores of their ranks before computing $\hat R$, which keeps it valid for heavy tails, and also compute it on folded draws $|\theta-\text{median}|$ to detect chains that differ in scale. They recommend $\hat R<1.01$ and at least 400 effective draws for four chains.
- **Bulk and tail ESS.** Bulk-ESS is the effective sample size of the rank-normalized draws and measures precision near the centre. Tail-ESS is the smaller of the effective sizes for the 5% and 95% quantiles, and matters for intervals and risk measures.
- **Divergences.** When the energy error along a trajectory blows up, the sampler flags a divergent transition (PyMC's default threshold is 1,000). Divergences cluster where curvature changes sharply, as in the neck of the funnel that a hierarchical model with a small group scale $\tau$ creates. The sampler cannot enter that region, and the estimates are biased even if R-hat looks fine. The standard remedy is the **non-centred parameterization**: write $\theta_i=\mu+\tau z_i$ with $z_i\sim N(0,1)$, so that the sampler explores a well-scaled $z$.""",
        "case": r"""Before the Cedar desk lets NUTS loose on its fund models (Lesson 36.4), it checks the two facts that matter most: how the leapfrog behaves near its stability limit, and what R-hat does and does not detect.

**Step 1: leapfrog on a narrow normal.** Take $\sigma=0.1$, start at $q_0=0.1$ (one standard deviation) with momentum $p_0=1$, so $H_0=0.5+0.5=1.0$, and run 20 leapfrog steps. The stability limit is $2\sigma=0.20$.
- **Step 0.05:** the energy error after 20 steps is 0.0324 and never exceeds 0.0333 along the path, so the proposal is accepted with probability $e^{-0.0324}=0.9681$.
- **Step 0.1:** the energy error after one step is 0.1562, after two −0.0938, and after twenty again −0.0938, so the proposal is accepted with probability 1.0000. Here $\varepsilon/\sigma=1$, the trace of the leapfrog map is 1, and each step is a rotation by 60 degrees in rescaled coordinates. After six steps the state is back at $(q,p)=(0.1000,\,1.0000)$, and after twenty it sits exactly where it was after two, at $(0.0500,\,-1.2500)$. Eighteen of the twenty gradient evaluations went around in circles. A fixed path length can resonate with the target like this, which is one reason samplers jitter the path length or, like NUTS, stop at a U-turn.
- **Step 0.19:** still stable, but close to the limit. The energy error ends at −0.3115 yet reaches 4.6230 along the way: the end point is accepted, but such a sampler is fragile.
- **Steps 0.21 and 0.25:** beyond the limit. After 20 steps the energy error is $10^{10.73}$ and $10^{22.42}$, the acceptance probability is zero, and a production sampler would report a divergent transition.

**Step 2: R-hat on chains that do converge.** Four random-walk Metropolis chains target a standard normal with proposal sd 2.4 (the best scale of Lesson 36.2), start at −3, −1, 1 and 3, use seeds 1 to 4, and run 500 steps each. The classic R-hat from the four whole chains is 1.001, and the split R-hat from eight half-chains of 250 draws is 1.006. The worksheet computes R-hat on the raw draws, not on rank-normalized ones, and labels it accordingly. The pooled mean is 0.028, against a true 0. Both values are below 1.01, and here that is correct, because the target has one mode and every chain explores it.

**Evidence.** Synthetic experiments: a normal target whose leapfrog map is known in closed form, and Metropolis chains on targets whose true moments are known.""",
        "workflow": r"""**Tools.** PyMC runs NUTS by default, and ArviZ computes rank-normalized R-hat, bulk and tail ESS and divergence counts. The recipe fits the six-fund model of Lesson 36.4 in its non-centred form (tested with PyMC 6.5 and ArviZ 1.4):

```python
import numpy as np
import pymc as pm
import arviz as az

alpha_hat = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6])   # fund alpha estimates, percent
se = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0])
with pm.Model() as noncentred:
    mu = pm.Normal("mu", mu=0.0, sigma=5.0)
    tau = pm.HalfNormal("tau", sigma=5.0)
    z = pm.Normal("z", mu=0.0, sigma=1.0, shape=6)
    alpha = pm.Deterministic("alpha", mu + tau * z)
    pm.Normal("obs", mu=alpha, sigma=se, observed=alpha_hat)
    idata = pm.sample(draws=2000, tune=2000, chains=4, target_accept=0.9, random_seed=36)
print(az.summary(idata, var_names=["mu", "tau", "alpha"]))   # r_hat, ess_bulk, ess_tail
print(int(idata.sample_stats["diverging"].sum()))           # divergent transitions
print(az.ess(idata, var_names=["tau"], method="tail"))
```

The centred version replaces `z` and `alpha` by `alpha = pm.Normal("alpha", mu=mu, sigma=tau, shape=6)`. In a test run with PyMC 6.5 it reported hundreds of divergent transitions and R-hat warnings, while the non-centred version reported none; exact counts depend on the seed and the version. Raising `target_accept` shrinks the step size and can remove a few divergences, but a funnel calls for reparameterization, not a smaller step.

**Diagnostics.**
- Run at least four chains from dispersed starting points, and report rank-normalized split R-hat, bulk-ESS and tail-ESS for every parameter, not only the ones of interest.
- Treat any divergence as a warning about geometry. Locate it with `az.plot_pair(idata, var_names=["tau", "z"], visuals={"divergence": True})` before deciding what to change (ArviZ 0.x spelled this `divergences=True`).
- Check the adapted step size and how often trajectories hit the maximum tree depth (`idata.sample_stats["reached_max_treedepth"]`); frequent hits mean that the path length, not the step size, is the bottleneck.
- Rank plots (`az.plot_rank`) show chains that disagree more clearly than trace plots do.

**When the model fails.** R-hat compares chains with one another, so chains that agree on a wrong answer pass. Return to the two-mode target of Lesson 36.2, $0.5\,N(-3,0.5^2)+0.5\,N(3,0.5^2)$, whose true mean is 0. Four chains with proposal sd 0.5, all started at 3 with seeds 1 to 4, give a classic R-hat of 1.002 and a split R-hat of 1.013, with a pooled mean of 3.046. All four chains are wrong in the same way. The split value sits just above the 1.01 threshold only because of noise within the mode; longer chains that stayed in that mode would push it toward 1. Now let chains 3 and 4 start at −3 instead. Because the target is symmetric and so is the Gaussian proposal, a chain started at −3 and driven by sign-flipped proposals is the exact mirror image of the original chain, so the worksheet reuses chains 3 and 4 mirrored. The classic R-hat is then 7.191 and the split R-hat 6.734. The pooled mean of −0.021 is close to the true 0, but only because two chains started in each mode: no chain ever crossed between them, so the weights of the modes come from the choice of starting points, not from the posterior. Dispersed starts reveal a multimodal posterior; they do not fix it. A passing diagnostic is evidence against some failures, never proof of convergence.

**What to report.** The sampler, number of chains, warm-up and kept draws, the target acceptance and adapted step size, rank-normalized split R-hat with bulk- and tail-ESS per parameter, the number of divergences and maximum-tree-depth hits, the parameterization (centred or not), and how the starting points were dispersed.""",
        "formula": 'H(q,p)=U(q)+\\tfrac12 p^\\top p,\\qquad \\alpha=\\min\\{1,e^{-\\Delta H}\\},\\qquad \\varepsilon<2\\sigma\\ \\text{(normal target)},\\qquad \\hat R=\\sqrt{\\frac{\\frac{n-1}{n}W+\\frac1nB}{W}}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, pi

# Part 1: leapfrog on U(q) = q^2 / (2 sd^2), K(p) = p^2 / 2, sd = 0.1, from q = 0.1, p = 1.
sd = 0.1

def energy(q, p):
    return q * q / (2 * sd * sd) + p * p / 2

def leapfrog(q0, p0, eps, steps):
    q = q0
    p = p0
    h0 = energy(q, p)
    worst = 0.0
    for i in range(steps):
        p = p - 0.5 * eps * q / (sd * sd)
        q = q + eps * p
        p = p - 0.5 * eps * q / (sd * sd)
        err = energy(q, p) - h0
        if abs(err) > worst:
            worst = abs(err)
    return [q, p, energy(q, p) - h0, worst]

print("Stability limit 2 x sd:", f"{2 * sd:.2f}")
for eps in [0.05, 0.1, 0.19]:
    r = leapfrog(0.1, 1.0, eps, 20)
    print(f"Energy error after 20 steps, step {eps}:", f"{r[2]:.4f}")
    print(f"Largest energy error on the path, step {eps}:", f"{r[3]:.4f}")
    print(f"Acceptance probability, step {eps}:", f"{min(1.0, exp(-r[2])):.4f}")
for eps in [0.21, 0.25]:
    r = leapfrog(0.1, 1.0, eps, 20)
    print(f"log10 of the energy error after 20 steps, step {eps}:", f"{log(abs(r[2])) / log(10):.2f}")
r = leapfrog(0.1, 1.0, 0.1, 1)
print("Energy error after 1 step, step 0.1:", f"{r[2]:.4f}")
r = leapfrog(0.1, 1.0, 0.1, 2)
print("Energy error after 2 steps, step 0.1:", f"{r[2]:.4f}")
print("Position after 2 steps, step 0.1:", f"{r[0]:.4f}")
print("Momentum after 2 steps, step 0.1:", f"{r[1]:.4f}")
r = leapfrog(0.1, 1.0, 0.1, 6)
print("Position after 6 steps, step 0.1:", f"{r[0]:.4f}")
print("Momentum after 6 steps, step 0.1:", f"{r[1]:.4f}")
r = leapfrog(0.1, 1.0, 0.1, 20)
print("Position after 20 steps, step 0.1:", f"{r[0]:.4f}")
print("Momentum after 20 steps, step 0.1:", f"{r[1]:.4f}")

# Part 2: random-walk Metropolis chains (LCG and Box-Muller as in Lesson 36.2).
# Each chain returns sums and sums of squares for its first and second halves.
M = 2147483648

def chain(kind, x0, step, seed, n):
    state = seed
    x = x0
    dx = exp(-2 * (x + 3) * (x + 3)) + exp(-2 * (x - 3) * (x - 3))
    half = n // 2
    a1 = 0.0
    a2 = 0.0
    b1 = 0.0
    b2 = 0.0
    for t in range(n):
        state = (1103515245 * state + 12345) % M
        u1 = (state + 0.5) / M
        state = (1103515245 * state + 12345) % M
        u2 = (state + 0.5) / M
        state = (1103515245 * state + 12345) % M
        u3 = (state + 0.5) / M
        y = x + step * sqrt(-2 * log(u1)) * cos(2 * pi * u2)
        if kind == 0:
            if log(u3) < 0.5 * (x * x - y * y):
                x = y
        else:
            dy = exp(-2 * (y + 3) * (y + 3)) + exp(-2 * (y - 3) * (y - 3))
            if u3 * dx < dy:
                x = y
                dx = dy
        if t < half:
            a1 += x
            a2 += x * x
        else:
            b1 += x
            b2 += x * x
    return [a1, a2, b1, b2]

def rhat(sums, sqs, n):
    # Gelman-Rubin potential scale reduction from m sequences of length n.
    m = len(sums)
    grand = 0.0
    for j in range(m):
        grand += sums[j] / n / m
    b = 0.0
    w = 0.0
    for j in range(m):
        mean = sums[j] / n
        b += n * (mean - grand) * (mean - grand) / (m - 1)
        w += (sqs[j] - n * mean * mean) / (n - 1) / m
    return sqrt(((n - 1) / n * w + b / n) / w)

def report(name, c1, c2, c3, c4):
    whole = rhat([c1[0] + c1[2], c2[0] + c2[2], c3[0] + c3[2], c4[0] + c4[2]],
                 [c1[1] + c1[3], c2[1] + c2[3], c3[1] + c3[3], c4[1] + c4[3]], 500)
    split = rhat([c1[0], c1[2], c2[0], c2[2], c3[0], c3[2], c4[0], c4[2]],
                 [c1[1], c1[3], c2[1], c2[3], c3[1], c3[3], c4[1], c4[3]], 250)
    pooled = (c1[0] + c1[2] + c2[0] + c2[2] + c3[0] + c3[2] + c4[0] + c4[2]) / 2000
    print(f"Classic R-hat, {name}:", f"{whole:.3f}")
    print(f"Split R-hat (not rank-normalized), {name}:", f"{split:.3f}")
    print(f"Pooled mean, {name}:", f"{pooled:.3f}")

n1 = chain(0, -3.0, 2.4, 1, 500)
n2 = chain(0, -1.0, 2.4, 2, 500)
n3 = chain(0, 1.0, 2.4, 3, 500)
n4 = chain(0, 3.0, 2.4, 4, 500)
report("N(0,1) target", n1, n2, n3, n4)

# Failure: the two-mode target of Lesson 36.2, proposal sd 0.5.
t1 = chain(1, 3.0, 0.5, 1, 500)
t2 = chain(1, 3.0, 0.5, 2, 500)
t3 = chain(1, 3.0, 0.5, 3, 500)
t4 = chain(1, 3.0, 0.5, 4, 500)
report("two-mode, all start at 3", t1, t2, t3, t4)
# Chains 3 and 4 mirrored: started at -3 with sign-flipped proposals (the target is symmetric).
m3 = [-t3[0], t3[1], -t3[2], t3[3]]
m4 = [-t4[0], t4[1], -t4[2], t4[3]]
report("two-mode, two start at -3", t1, t2, m3, m4)
""",
        "expected": None,
        "task": 'Repeat Step 1 for a wider target, σ = 0.2, starting at q0 = 0.4 with p0 = 0.5, for 20 leapfrog steps of size 0.1, 0.3 and 0.45. Report H0, the final energy error, the largest energy error along the path and the acceptance probability, and say which step sizes are stable. Then rerun Step 2 with proposal sd 0.5 instead of 2.4 (same starts, seeds and length) and report the classic and split R-hat. Explain why the two R-hat versions disagree here, and why neither would detect the two-mode failure if every chain started in the same mode.',
        "solution": 'H0 = 0.4²/(2 × 0.04) + 0.5²/2 = 2.125, and the stability limit is 2σ = 0.40. Step 0.1: final energy error −0.0148, largest 0.1249 along the path, acceptance probability 1. Step 0.3: final −0.7455, largest 1.1247, acceptance 1; it is stable but swings widely. Step 0.45 exceeds the limit: after 20 steps the energy error is about 10^16.42, the acceptance probability is zero, and a production sampler would flag a divergence. With proposal sd 0.5 the classic R-hat is 1.000 but the split R-hat is 1.020, above 1.01; the pooled mean is 0.152. The small step makes each chain drift slowly, so the two halves of a chain disagree even though the four whole-chain means happen to lie close together. Splitting detects the within-chain drift that the whole-chain version averages away. Neither version can see a mode that no chain visited, because both compare chains, or halves of chains, that explore the same region. Dispersed starting points are the cheapest way to expose a second mode; much longer runs, tempering or mode-jumping proposals can also find it.',
        "questions": [
            ('For a normal target with standard deviation 0.4, what is the stability limit of the leapfrog integrator, the step size below which trajectories stay bounded?', '0.80', '0.40', '0.16', 'One leapfrog step on a normal target has trace 2 − ε²/σ², and the trajectory is stable only if |2 − ε²/σ²| < 2, that is ε < 2σ = 0.80; at exactly 0.80 the map is degenerate and trajectories grow linearly, so the limit itself is not a usable step. The figure 0.40 is σ itself, a safe step but not the limit. The figure 0.16 is the variance σ², which has the wrong units for a step size.'),
            ('Four sequences of 100 draws each have within-sequence variances averaging W = 1.0, and their four means have a sample variance of 0.05, so B = 100 × 0.05. What is R-hat = √(((n − 1)/n · W + B/n)/W)?', '1.020', '1.025', '1.040', "B = n × 0.05 = 5.0, so the pooled estimate is (99/100) × 1.0 + 5.0/100 = 1.04 and R-hat = √(1.04/1.0) = 1.020. The figure 1.025 drops the (n − 1)/n factor and gives √1.05. The figure 1.040 forgets the square root: it is the variance ratio, not the scale reduction. Gelman and Rubin's original 1992 version, which inflates the between-sequence term by (m + 1)/m, would give 1.026, which is why the formula is fixed in the question."),
            ('A hierarchical model of 40 fund alphas, sampled with NUTS, reports R-hat below 1.01 for every parameter but 37 divergent transitions, all at small values of the group scale τ. What should the analyst do next?', 'Rewrite the alphas in non-centred form and refit the model', 'Accept the fit, since an R-hat below 1.01 shows convergence', 'Drop the 37 divergent draws and summarize all the others', 'Divergences at small τ are the signature of a funnel: the sampler cannot enter the neck, so the posterior of τ and the alphas is biased toward larger τ, whatever R-hat says. Writing alpha_i = mu + tau × z_i removes the funnel. R-hat only compares chains that all failed to enter the same region. Deleting divergent draws does not restore the missing region, it hides the warning.'),
            ('Four chains, all started near one mode of a posterior that has two well-separated modes, give a split R-hat of 1.003 and a bulk-ESS of 1,900. What can be concluded?', 'Nothing about the other mode: R-hat compares only the chains run', 'The posterior is unimodal, or else R-hat would be above 1.01', 'The chains converged, but tail-ESS must be checked before use', 'R-hat and ESS measure agreement and precision among the chains that were run. If none visited the second mode, both diagnostics describe one mode well and say nothing about the other. In the two-mode example, four wrong chains gave a classic R-hat of 1.002 and a split R-hat of 1.013; the split value exceeded 1.01 only through noise within the mode and would fall toward 1 with longer runs. R-hat above 1.01 is not guaranteed for a multimodal posterior, and checking tail-ESS does not address a missing mode.'),
        ],
        "references": [
            ('Duane et al. 1987 · Hybrid Monte Carlo', 'https://doi.org/10.1016/0370-2693(87)91197-X'),
            ('Hoffman & Gelman 2014 · The No-U-Turn Sampler: adaptively setting path lengths in Hamiltonian Monte Carlo', 'https://jmlr.org/papers/v15/hoffman14a.html'),
            ('Vehtari et al. 2021 · Rank-normalization, folding, and localization: an improved R-hat for assessing convergence of MCMC', 'https://doi.org/10.1214/20-BA1221'),
            ('Betancourt 2017 · A conceptual introduction to Hamiltonian Monte Carlo (arXiv)', 'https://arxiv.org/abs/1701.02434'),
        ],
        "terms": [
            ('Leapfrog integrator', "The step-by-step approximation to Hamilton's equations used in HMC: a half step in momentum, a full step in position and another half step in momentum. It preserves volume and is reversible, but conserves energy only approximately."),
            ('Divergent transition', 'An HMC trajectory whose energy error blows up, usually because the step size is too large for the local curvature of the posterior. It marks a region the sampler cannot explore, so estimates may be biased.'),
            ('R-hat', 'The potential scale reduction factor: the square root of the ratio of a pooled variance estimate to the average within-chain variance. Values near 1 mean the chains agree; they do not prove that the chains found the whole posterior.'),
        ],
    },
    {
        "id": '36.4',
        "part": 1,
        "title": 'Hierarchical models and partial pooling of fund alphas',
        "objective": 'Integrate the group spread out of a normal hierarchical model on a grid, compute partially pooled fund alphas with honest uncertainty, and recognize when exchangeability fails.',
        "principle": r"""Lesson 2.35 estimated the spread of true alphas from the cross-section and plugged that estimate in, the empirical-Bayes shortcut behind the James–Stein estimator. With six funds the spread is estimated very imprecisely, and plugging in a point value treats it as known: the shrinkage looks more certain than it is, and an estimate near zero collapses every fund onto the grand mean. A **hierarchical model** puts a prior on the spread and integrates over it, so the data decide how much pooling they support.

**The model.** For $J$ funds with alpha estimates $\hat\alpha_j$ and known standard errors $s_j$ (from each fund's factor regression, Lesson 3.21),
$$\hat\alpha_j\mid\alpha_j\sim N(\alpha_j,s_j^2),\qquad \alpha_j\mid\mu,\tau\sim N(\mu,\tau^2),\qquad p(\mu,\tau)\propto p(\tau).$$
The second line encodes **exchangeability**: before seeing the data, nothing distinguishes one fund from another, so their alphas are modelled as draws from one population with mean $\mu$ and spread $\tau$. De Finetti's theorem makes this more than a convenience: an infinitely exchangeable sequence can always be written as conditionally independent given some hyperparameter. Exchangeability is nevertheless a modelling claim about the funds, and it can be false.

**Integrating out the group mean.** Marginally, $\hat\alpha_j\mid\mu,\tau\sim N(\mu,\,s_j^2+\tau^2)$. With a flat prior on $\mu$, completing the square in $\mu$ gives the marginal posterior of $\tau$, the setup Rubin (1981) used for parallel experiments:
$$p(\tau\mid\hat\alpha)\propto p(\tau)\,V_\mu^{1/2}\prod_{j}\big(s_j^2+\tau^2\big)^{-1/2}\exp\!\Big(-\frac{(\hat\alpha_j-\hat\mu)^2}{2(s_j^2+\tau^2)}\Big),\qquad \hat\mu=V_\mu\sum_j\frac{\hat\alpha_j}{s_j^2+\tau^2},\qquad V_\mu^{-1}=\sum_j\frac{1}{s_j^2+\tau^2}.$$
Given $\tau$, $\mu\sim N(\hat\mu,V_\mu)$, and each alpha is normal with precision $1/s_j^2+1/\tau^2$. Averaging over $\mu$ gives
$$E[\alpha_j\mid\tau,\hat\alpha]=V_j\Big(\frac{\hat\alpha_j}{s_j^2}+\frac{\hat\mu}{\tau^2}\Big),\qquad \operatorname{Var}(\alpha_j\mid\tau,\hat\alpha)=V_j+\Big(\frac{V_j}{\tau^2}\Big)^2V_\mu,\qquad V_j=\Big(\frac1{s_j^2}+\frac1{\tau^2}\Big)^{-1}.$$
The second variance term is the uncertainty about the group mean, and it is the one most often omitted. The last step averages these conditional moments over the posterior of $\tau$, here on a grid. Averaging over $\tau$ is not the same as plugging in the posterior mean of $\tau$, because the conditional moments are nonlinear in $\tau$.

**Partial pooling between two limits.** As $\tau\to0$ every alpha collapses to the precision-weighted mean (**complete pooling**); as $\tau\to\infty$ each alpha keeps its own estimate (**no pooling**). In between, fund $j$ moves toward $\hat\mu$ by the factor $B_j=s_j^2/(s_j^2+\tau^2)$, so noisy funds move more. Jones and Shanken (2005) apply this logic to mutual funds, letting investors learn about one fund's alpha from the alphas of others, which pulls extreme estimates toward the cross-section. Baks, Metrick and Wachter (2001) show how prior beliefs about managerial skill translate into the decision to hold an actively managed fund.

**Priors for the spread.** An inverse-gamma prior with tiny parameters on $\tau^2$, once a common default, is not uninformative. Gelman (2006) shows that when the data are consistent with a small $\tau$ the posterior depends strongly on the arbitrary parameter. He recommends a uniform prior on $\tau$ itself, and, when the groups are few, a weakly informative half-Cauchy prior with a scale tied to the problem; a half-normal serves only with a very large scale, as a proper stand-in for the uniform. A uniform prior is proper only on a bounded range, and then the bound is part of the model and must be reported.""",
        "case": r"""The Cedar fund-of-funds holds six funds whose annual alpha estimates, in percent, are 4.8 (Komodo), 3.1 (Banyan), 1.9 (Garuda), 0.6 (Merapi), −0.4 (Toba) and −1.6 (Rinjani), with standard errors 3.0, 1.5, 2.5, 1.0, 2.0 and 3.0.

**Step 1: the two limits.** Complete pooling gives the precision-weighted mean $\sum_j(\hat\alpha_j/s_j^2)/\sum_j(1/s_j^2)=1.222$. No pooling keeps the six raw estimates, which spread from −1.6 to 4.8.

**Step 2: the posterior of the spread.** A uniform prior on $\tau$ over (0, 10) and a grid of 400 cell midpoints give a posterior mean of $\tau$ of 1.69, a grid mode of 0.31 (accurate to the cell width of 0.025), and $P(\tau<1)=0.389$. The posterior is strongly skewed: the single most probable spread is close to zero, but the data cannot exclude a spread of three or four points.

**Step 3: partially pooled alphas.** Averaging the conditional moments over the grid gives:
- **Komodo:** 4.8 becomes 2.12, with posterior sd 1.83.
- **Banyan:** 3.1 becomes 2.08 (sd 1.26).
- **Garuda:** 1.9 becomes 1.47 (sd 1.51).
- **Merapi:** 0.6 becomes 0.90 (sd 0.88).
- **Toba:** −0.4 becomes 0.70 (sd 1.40).
- **Rinjani:** −1.6 becomes 0.62 (sd 1.75).

Komodo, the noisiest of the leaders, closes 0.749 of its gap to the complete-pooling value, while Merapi, with standard error 1.0, closes only 0.478. The ranking survives, but Komodo's lead over Banyan shrinks from 1.7 points to 0.04, because Banyan's standard error is half as large.

**Step 4: what the plug-in shortcut would have said.** Plugging in the grid mode of $\tau$ puts every alpha close to the grand mean: Komodo 1.27 and Rinjani 1.21. Plugging in the posterior mean of $\tau$ moves Banyan to 2.33 instead of 2.08. Neither plug-in matches the full posterior, because the conditional means are nonlinear in $\tau$ and the posterior of $\tau$ is skewed.

**Evidence.** A calibrated model on fictional data: the alphas and standard errors are invented but sized like annual alpha estimates from a few years of monthly returns, and the grid computation is exact up to the grid.""",
        "workflow": r"""**Tools.** With more than one hyperparameter, or with fund-level regressions instead of known standard errors, the grid gives way to a sampler. The recipe fits the same model in PyMC, non-centred as Lesson 36.3 recommends, with the grid's uniform prior and its bound stated (tested with PyMC 6.5 and ArviZ 1.4):

```python
import numpy as np
import pymc as pm
import arviz as az

alpha_hat = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6])
se = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0])
with pm.Model() as funds:
    mu = pm.Normal("mu", mu=0.0, sigma=100.0)          # close to a flat prior on mu
    tau = pm.Uniform("tau", lower=0.0, upper=10.0)     # the grid's prior, bound stated
    z = pm.Normal("z", mu=0.0, sigma=1.0, shape=6)
    alpha = pm.Deterministic("alpha", mu + tau * z)
    pm.Normal("obs", mu=alpha, sigma=se, observed=alpha_hat)
    idata = pm.sample(draws=4000, tune=2000, chains=4, target_accept=0.95, random_seed=36)
print(az.summary(idata, var_names=["tau", "alpha"]))
```

Its posterior means agree with the grid to within their Monte Carlo standard errors. The frequentist counterpart is a random-effects meta-analysis: `statsmodels.stats.meta_analysis.combine_effects(alpha_hat, se**2, method_re="chi2")` returns the DerSimonian–Laird moment estimate of $\tau^2$, and `method_re="iterated"` the Paule–Mandel estimate. For these six funds the first is slightly below zero and the second is exactly zero. Either one, plugged in, means complete pooling, while the posterior above keeps $P(\tau>1)$ at about 0.61.

**Diagnostics.**
- Plot the posterior of $\tau$ and report its mean, its mode and a tail probability, because its shape drives every pooled estimate.
- Compare partial pooling with no pooling and complete pooling for every fund, and say which funds move most and why: their standard errors, not their ranks.
- Refit with a second prior on $\tau$, such as a half-Cauchy with scale 1, and report any decision that changes.
- Before pooling, check standardized deviations $(\hat\alpha_j-\hat\mu)/\sqrt{s_j^2+\tau^2}$ for funds that do not belong to the group.

**When the model fails.** Exchangeability is the assumption that does the work, and one misfiled product breaks it. Suppose a capital-protected note with an estimated alpha of −14 and a standard error of 0.5 is filed among the six funds by mistake. Its precision dominates: complete pooling falls from 1.222 to −8.798. To reconcile a group mean that the precise outlier drags down with the six funds spread around 1, the model raises the spread: the posterior mean of $\tau$ jumps from 1.69 to 6.84, with a grid mode near 6.3. The other six are then barely shrunk, and toward a lower centre: Komodo 3.75, Banyan 2.88, Garuda 1.51, Merapi 0.56, Toba −0.46 and Rinjani −1.51. Their spread widens from 2.12…0.62 to 3.75…−1.51, so the best funds look better and the worst look worse than under the exchangeable group. Worse, the answer now depends on an arbitrary choice: with the uniform prior's bound moved from 10 to 30, the posterior mean of $\tau$ rises to 8.17 and Komodo to 3.90, because the posterior of $\tau$ has acquired a long right tail. A second, quieter failure appears in Step 4: a plug-in analysis would take the mode near zero and pool almost completely. The remedies are to check group membership before pooling, to split the funds into groups that are plausibly exchangeable or regress the alphas on fund characteristics, or to give the alphas a heavier-tailed population distribution so that one outlier cannot inflate the spread for all.

**What to report.** The likelihood and the known standard errors, the population model and why the funds are exchangeable, the prior on $\tau$ with its bound or scale, the posterior of $\tau$, the partially pooled alphas with their standard deviations next to the raw and complete-pooling values, and the sensitivity to a second prior and to excluding any suspect fund.""",
        "formula": 'p(\\tau\\mid\\hat\\alpha)\\propto p(\\tau)\\,V_\\mu^{1/2}\\prod_j(s_j^2+\\tau^2)^{-1/2}e^{-\\frac{(\\hat\\alpha_j-\\hat\\mu)^2}{2(s_j^2+\\tau^2)}},\\qquad E[\\alpha_j\\mid\\tau,\\hat\\alpha]=V_j\\Big(\\frac{\\hat\\alpha_j}{s_j^2}+\\frac{\\hat\\mu}{\\tau^2}\\Big),\\qquad \\operatorname{Var}(\\alpha_j\\mid\\tau,\\hat\\alpha)=V_j+\\Big(\\frac{V_j}{\\tau^2}\\Big)^2V_\\mu',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp
import numpy as np

# Six Cedar funds: annual alpha estimates and standard errors (percent).
alpha_hat = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6])
se = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0])

def hierarchical(y, s, tmax, cells):
    # Grid over tau with a uniform prior; mu integrated out under a flat prior.
    # log p(tau | y) = 0.5 log V_mu - 0.5 sum log(s_j^2 + tau^2) - 0.5 sum (y_j - mu_hat)^2 / (s_j^2 + tau^2)
    s2 = s * s
    nfund = len(y)
    h = tmax / cells
    wsum = 0.0
    tsum = 0.0
    below1 = 0.0
    best = -1e50
    mode = 0.0
    m1 = y * 0.0
    m2 = y * 0.0
    for k in range(cells):
        t = (k + 0.5) * h
        w = 1 / (s2 + t * t)
        v_mu = 1 / sum(w)
        mu_hat = sum(w * y) * v_mu
        prod = 1.0
        for j in range(nfund):
            prod = prod * (s2[j] + t * t)
        lp = 0.5 * log(v_mu) - 0.5 * log(prod) - 0.5 * sum(w * (y - mu_hat) * (y - mu_hat))
        if lp > best:
            best = lp
            mode = t
        wt = exp(lp)
        # alpha_j | tau, y: mean (y_j / s_j^2 + mu_hat / tau^2) V_j, variance V_j + (V_j / tau^2)^2 V_mu
        vj = 1 / (1 / s2 + 1 / (t * t))
        th = (y / s2 + mu_hat / (t * t)) * vj
        var = vj + (vj / (t * t)) * (vj / (t * t)) * v_mu
        wsum += wt
        tsum += wt * t
        if t < 1:
            below1 += wt
        m1 = m1 + th * wt
        m2 = m2 + (var + th * th) * wt
    mean = m1 / wsum
    sd = np.sqrt(m2 / wsum - mean * mean)
    return [tsum / wsum, mode, below1 / wsum, mean, sd]

r = hierarchical(alpha_hat, se, 10.0, 400)
print("Posterior mean of tau:", f"{r[0]:.2f}")
print("Grid mode of tau:", f"{r[1]:.2f}")
print("P(tau < 1):", f"{r[2]:.3f}")
print("P(tau > 1):", f"{1 - r[2]:.3f}")
names = ["Komodo", "Banyan", "Garuda", "Merapi", "Toba", "Rinjani"]
for j in range(6):
    print(f"{names[j]} raw alpha {alpha_hat[j]:.1f}, partially pooled mean:", f"{r[3][j]:.2f}")
    print(f"{names[j]} posterior sd:", f"{r[4][j]:.2f}")
def plug_in(y, s, t):
    # alpha_j | tau, y with tau fixed at t (the empirical-Bayes shortcut of Lesson 2.35)
    s2 = s * s
    w = 1 / (s2 + t * t)
    mu_hat = sum(w * y) / sum(w)
    return (y / s2 + mu_hat / (t * t)) / (1 / s2 + 1 / (t * t))

pm = plug_in(alpha_hat, se, r[1])
print("Plug-in at the grid mode, Komodo:", f"{pm[0]:.2f}")
print("Plug-in at the grid mode, Rinjani:", f"{pm[5]:.2f}")
pe = plug_in(alpha_hat, se, r[0])
print("Plug-in at the posterior mean of tau, Banyan:", f"{pe[1]:.2f}")
w0 = 1 / (se * se)
print("Complete pooling (precision-weighted mean):", f"{sum(w0 * alpha_hat) / sum(w0):.3f}")
print("Shrinkage of Komodo, share of the gap closed:", f"{(4.8 - r[3][0]) / (4.8 - sum(w0 * alpha_hat) / sum(w0)):.3f}")
print("Shrinkage of Merapi, share of the gap closed:", f"{(r[3][3] - 0.6) / (sum(w0 * alpha_hat) / sum(w0) - 0.6):.3f}")

# Failure: a mislabelled product (alpha -14, se 0.5) joins the group.
y7 = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6, -14.0])
s7 = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0, 0.5])
f10 = hierarchical(y7, s7, 10.0, 200)
print("With the outlier, posterior mean of tau, grid to 10:", f"{f10[0]:.2f}")
print("With the outlier, grid mode of tau, grid to 10:", f"{f10[1]:.1f}")
for j in range(6):
    print(f"With the outlier, {names[j]} mean, grid to 10:", f"{f10[3][j]:.2f}")
f30 = hierarchical(y7, s7, 30.0, 300)
print("With the outlier, posterior mean of tau, grid to 30:", f"{f30[0]:.2f}")
print("With the outlier, Komodo mean, grid to 30:", f"{f30[3][0]:.2f}")
w7 = 1 / (s7 * s7)
print("With the outlier, complete pooling:", f"{sum(w7 * y7) / sum(w7):.3f}")
""",
        "expected": None,
        "task": "Toba's track record lengthens: its alpha estimate becomes −0.8 with a standard error of 1.0, and the other five funds are unchanged. On the same grid (uniform prior on τ over (0, 10), 400 cells), recompute complete pooling, the posterior mean and grid mode of τ, P(τ < 1), and the six partially pooled alphas with their posterior standard deviations. Explain why Toba now moves less than before, and why the other funds' pooled estimates change although their own data did not.",
        "solution": "Complete pooling falls to 0.650, because Toba's lower estimate now carries four times the precision. The posterior mean of τ rises to 1.97, the grid mode to 1.16 and P(τ < 1) falls to 0.287: a precise estimate of −0.8 sitting below a group centred near 1 is evidence that true alphas do differ. The pooled alphas are Komodo 2.020 (sd 2.00), Banyan 2.005 (1.36), Garuda 1.255 (1.62), Merapi 0.691 (0.86), Toba −0.196 (0.96) and Rinjani 0.232 (1.80). Toba keeps much more of its own estimate, moving from −0.8 to −0.196 where before it moved from −0.4 to 0.70, because its shrinkage factor s²/(s² + τ²) falls when its standard error halves and because the larger τ weakens pooling for every fund. The other funds change for two reasons: the centre they shrink toward moves down with Toba's more precise estimate, and the larger posterior spread lets each of them keep more of its own estimate. In a hierarchical model every fund's data inform every other fund's estimate.",
        "questions": [
            ('Conditional on τ = 1.5 and a group-mean estimate of 1.0, a fund has an alpha estimate of 5.0 with standard error 3.0. Ignoring uncertainty in the group mean, what is its partially pooled alpha?', '1.80', '2.33', '4.20', 'The shrinkage factor is B = s²/(s² + τ²) = 9/(9 + 2.25) = 0.8, so the pooled alpha is 0.2 × 5.0 + 0.8 × 1.0 = 1.80. The figure 2.33 weights by standard deviations instead of variances, B = 3/(3 + 1.5). The figure 4.20 applies the factor the wrong way round, keeping 80% of the noisy estimate instead of 20%.'),
            ('The marginal posterior of the group spread τ for six funds has its mode at 0.3 but a mean of 1.7. Why integrate over τ instead of plugging in the mode?', 'The mode would pool almost completely and hide how uncertain τ is', 'The mode is biased upward when there are only six funds in the group', 'Plugging in any value of τ makes the posterior of μ improper and unusable', 'With a skewed posterior for τ, the mode near zero sets every shrinkage factor close to one and pools almost completely, while values of three or four points remain plausible. Integrating averages the pooled estimates over all supported values of τ and widens their intervals accordingly. The mode is not biased upward here; if anything it sits low. Fixing τ leaves the posterior of μ proper, normal with variance V_μ.'),
            ("Given τ, a fund's conditional posterior variance with the group mean held fixed is V_j = 2.0, the spread is τ² = 4.0 and the group mean has posterior variance V_μ = 0.5. What is the fund's posterior variance once the group-mean uncertainty is included?", '2.125', '2.000', '2.500', "Averaging over the group mean adds (V_j/τ²)² V_μ = (2.0/4.0)² × 0.5 = 0.125, so the variance is 2.0 + 0.125 = 2.125. The figure 2.000 omits the group-mean term, the common mistake. The figure 2.500 adds V_μ without the factor (V_j/τ²)², which is the share of the group mean in the fund's estimate, squared."),
            ('A model of eight funds whose alpha estimates barely differ puts an inverse-gamma(0.001, 0.001) prior on τ². What is the main risk?', 'The posterior near τ = 0 depends heavily on the arbitrary 0.001', 'The prior is improper, so no posterior for τ can be computed at all', 'The prior forces τ to be large, so every fund is left unpooled', "When the data are consistent with a small spread, the likelihood is flat near τ = 0 and the inverse-gamma prior's behaviour there, set by the arbitrary 0.001, dominates the posterior, as Gelman (2006) showed. The inverse-gamma(0.001, 0.001) prior is proper, so a posterior exists. It does not force τ to be large; its problem is a strong and arbitrary pull in the region where the data are uninformative."),
        ],
        "references": [
            ('Rubin 1981 · Estimation in parallel randomized experiments', 'https://doi.org/10.3102/10769986006004377'),
            ('Gelman 2006 · Prior distributions for variance parameters in hierarchical models', 'https://doi.org/10.1214/06-BA117A'),
            ('Jones & Shanken 2005 · Mutual fund performance with learning across funds', 'https://doi.org/10.1016/j.jfineco.2004.08.009'),
            ('Baks, Metrick & Wachter 2001 · Should investors avoid all actively managed mutual funds? A study in Bayesian performance evaluation', 'https://doi.org/10.1111/0022-1082.00319'),
        ],
        "terms": [
            ('Partial pooling', "Estimating each group's parameter as a compromise between its own data and the group average, with the compromise set by the estimated spread between groups. Complete pooling and no pooling are its two limits."),
            ('Exchangeability', "The assumption that the joint distribution of the groups' parameters is unchanged when the groups are relabelled: before seeing the data, nothing distinguishes one fund from another."),
            ('Hyperparameter', 'A parameter of the prior, such as the group mean and spread of fund alphas, that a hierarchical model estimates from the data instead of fixing in advance.'),
        ],
    },
    {
        "id": '36.5',
        "part": 2,
        "title": 'Bayesian regression with shrinkage priors: ridge, lasso and horseshoe',
        "objective": 'Read ridge as a normal prior and lasso as a Laplace posterior mode, compute posterior means under Laplace and horseshoe priors, and judge when a sparsity prior is the wrong prior.',
        "principle": r"""Lesson 2.19 introduced ridge and lasso as penalized least squares tuned by validation, and Lesson 7.9 used ridge as a baseline in a stock-ML pipeline. Read as priors, the penalties acquire a probabilistic meaning: each implies a posterior with uncertainty, and the posterior mean and the posterior mode can behave very differently.

**Setup.** Take $y=X\beta+\varepsilon$ with $\varepsilon\sim N(0,\sigma^2I)$. To isolate what each prior does, assume an orthonormal design, $X^\top X=I$, and $\sigma=1$. Then the OLS estimates $\hat\beta_j=(X^\top y)_j\sim N(\beta_j,1)$ are independent, and with a prior that is independent across coefficients each posterior depends only on its own $\hat\beta_j$. Correlated designs couple the coefficients, but the shapes below survive.

**Ridge is a normal prior.** With $\beta_j\sim N(0,\tau^2)$ the posterior is $N\big(\tfrac{\tau^2}{1+\tau^2}\hat\beta_j,\ \tfrac{\tau^2}{1+\tau^2}\big)$. In general the posterior mean minimizes $\lVert y-X\beta\rVert^2+(\sigma^2/\tau^2)\lVert\beta\rVert^2$, which is ridge regression (Hoerl and Kennard 1970) with penalty $\sigma^2/\tau^2$. Mean and mode coincide, every coefficient shrinks by the same factor, and none becomes zero.

**Lasso is a posterior mode.** With a Laplace prior $p(\beta_j)=\tfrac{\lambda}{2}e^{-\lambda|\beta_j|}$, the log posterior is $-\tfrac12(\hat\beta_j-\beta_j)^2-\lambda|\beta_j|$ plus a constant. Its maximum is soft-thresholding, $\operatorname{sign}(\hat\beta_j)\,(|\hat\beta_j|-\lambda)_+$, the lasso of [Tibshirani (1996)](https://doi.org/10.1111/j.2517-6161.1996.tb02080.x). The posterior mean is a different object. Splitting the posterior at zero into two truncated normals, centred at $\hat\beta_j-\lambda$ and $\hat\beta_j+\lambda$, the density terms of the two truncated means cancel and
$$E[\beta_j\mid\hat\beta_j]=\hat\beta_j-\lambda\,\frac{w_+-w_-}{w_++w_-},\qquad w_\pm=e^{\mp\lambda\hat\beta_j}\,\Phi(\pm\hat\beta_j-\lambda).$$
It is never exactly zero, and for a large $\hat\beta_j$ it equals $\hat\beta_j-\lambda$: a constant bias that does not shrink as the estimate grows. Park and Casella (2008) build the full Bayesian lasso, with a prior on $\lambda$ and a Gibbs sampler. The sparsity of the lasso is a property of the mode, not of the posterior.

**The horseshoe.** Carvalho, Polson and Scott (2010) give each coefficient its own scale:
$$\beta_j\mid\lambda_j,\tau\sim N(0,\tau^2\lambda_j^2),\qquad \lambda_j\sim C^+(0,1).$$
Given $\lambda_j$, the posterior mean is $(1-\kappa_j)\hat\beta_j$ with **shrinkage weight** $\kappa_j=1/(1+\tau^2\lambda_j^2)$, so $E[\beta_j\mid\hat\beta_j]=(1-E[\kappa_j\mid\hat\beta_j])\,\hat\beta_j$. With $\tau=1$ the prior of $\kappa_j$ is Beta(1/2, 1/2), a density with poles at 0 (keep the signal) and 1 (remove it), whose shape gives the prior its name. The global scale $\tau$ sets how sparse the model is expected to be; the heavy Cauchy tail of the local scale lets a large signal escape shrinkage almost entirely. For computation, $\lambda_j=\tan u$ with $u$ uniform on $(0,\pi/2)$ has exactly the half-Cauchy distribution, and given $u$ the estimate is marginally $\hat\beta_j\sim N(0,\,1+\tau^2\tan^2u)$. A one-dimensional grid in $u$ therefore gives the posterior mean, and averaging that normal density over $u$ gives the marginal likelihood of $\tau$.

**Dense or sparse?** A sparsity prior encodes the belief that a few predictors matter. Giannone, Lenza and Primiceri (2021) let the data choose between sparse and dense models in prediction problems from macroeconomics, microeconomics and finance, and find that the posterior typically does not concentrate on a small set of predictors: in their applications, sparsity is mostly an illusion. Which prior is right is an empirical question about the problem, not a default.""",
        "case": r"""The Cedar desk regresses next-month fund returns on six standardized predictors, orthonormalized so that the OLS estimates are independent with unit standard error. In those units the estimates are 3.0, 1.2, 0.8, −0.5, 0.3 and −2.5.

**Step 1: ridge with $\tau=1$.** The factor $\tau^2/(1+\tau^2)$ is one half, so the posterior means are 1.50, 0.60, 0.40, −0.25, 0.15 and −1.25, each with posterior sd 0.7071. Strong and weak signals lose the same share.

**Step 2: lasso mode with $\lambda=1$.** Soft-thresholding gives 2.00, 0.20, 0.00, 0.00, 0.00 and −1.50. Three coefficients are exactly zero, and the two large ones lose a full unit each.

**Step 3: Laplace posterior mean with $\lambda=1$.** A 400-cell grid over $\beta$ on (−10, 10), with the kink at zero on a cell edge, gives 2.03, 0.62, 0.39, −0.24, 0.14 and −1.57. None is zero. The three coefficients the mode removed keep almost half of their OLS values, and the two large ones sit close to the mode.

**Step 4: horseshoe with $\tau=1$.** A 200-cell grid in $u$ gives 2.21, 0.48, 0.29, −0.17, 0.10 and −1.59. The share of the OLS estimate that survives grows with the signal: 0.337 for the estimate of 0.3 and 0.737 for the estimate of 3.0.

**Step 5: a large signal.** For an OLS estimate of 6, ridge reports 3.00, the lasso mode 5.00, the Laplace mean 5.00 and the horseshoe 5.66. Ridge halves it, the Laplace prior subtracts a fixed $\lambda$, and only the horseshoe lets a strong signal through nearly intact. That property, robustness in the tails, is the case for the horseshoe when a few large effects are expected among many null ones.

**Evidence.** A theoretical model evaluated on synthetic estimates: the orthonormal design and unit noise are assumptions chosen to make each prior's effect visible, not features of any dataset.""",
        "workflow": r"""**Tools.** For a real, correlated design the coefficients must be sampled jointly. The recipe fits a horseshoe regression in PyMC, non-centred as Lesson 36.3 recommends, on simulated data (tested with PyMC 6.5 and scikit-learn 1.10):

```python
import numpy as np
import pymc as pm
import arviz as az
from sklearn.linear_model import Lasso, Ridge

rng = np.random.default_rng(36)
X = rng.standard_normal((120, 6))
y = X @ np.array([0.3, 0.0, 0.0, 0.0, 0.0, -0.25]) + rng.standard_normal(120)
with pm.Model() as horseshoe:
    tau = pm.HalfCauchy("tau", beta=1.0)
    lam = pm.HalfCauchy("lam", beta=1.0, shape=6)
    z = pm.Normal("z", mu=0.0, sigma=1.0, shape=6)
    beta = pm.Deterministic("beta", z * tau * lam)
    sigma = pm.HalfNormal("sigma", sigma=1.0)
    pm.Normal("obs", mu=X @ beta, sigma=sigma, observed=y)
    idata = pm.sample(chains=4, target_accept=0.99, random_seed=36)
print(az.summary(idata, var_names=["tau", "beta"]))
print(Ridge(alpha=1.0, fit_intercept=False).fit(X, y).coef_)        # posterior mean for sigma^2 / tau^2 = 1
print(Lasso(alpha=1.0 / 120, fit_intercept=False).fit(X, y).coef_)  # posterior mode for lambda * sigma^2 / n
```

scikit-learn's `Ridge(alpha)` minimizes $\lVert y-Xw\rVert^2+\alpha\lVert w\rVert^2$, so $\alpha=\sigma^2/\tau^2$. `Lasso(alpha)` minimizes $\lVert y-Xw\rVert^2/(2n)+\alpha\lVert w\rVert_1$, so a Laplace rate $\lambda$ corresponds to $\alpha=\lambda\sigma^2/n$. Both fit an unpenalized intercept by default, so `fit_intercept=False` keeps them comparable with the intercept-free PyMC model. The plain horseshoe's funnel-like geometry often produces divergences even at a high `target_accept`. [Piironen and Vehtari (2017)](https://doi.org/10.1214/17-EJS1337SI) add a slab that bounds the largest coefficients (the regularized horseshoe) and tie the global scale to a prior guess $p_0$ of the number of relevant predictors among $D$: $\tau_0=\frac{p_0}{D-p_0}\,\frac{\sigma}{\sqrt n}$.

**Diagnostics.**
- Report posterior means and intervals, not modes, unless the decision really is to drop variables; a lasso zero is not evidence that a coefficient is zero.
- Check the divergence count and the effective sample size of $\tau$ and of each $\lambda_j$; heavy-tailed scales mix slowly.
- Plot the posterior shrinkage weights $\kappa_j$, or the kept shares $1-\kappa_j$; a coefficient whose weight is bimodal is one the data cannot classify.
- Compare the sparse fit with a ridge fit out of sample (Lesson 36.6) before believing that sparsity is real.

**When the model fails.** The horseshoe's answers depend on the global scale, and the data say little about it. With $\tau=0.3$ instead of 1, the six estimates become 1.71, 0.23, 0.13, −0.08, 0.05 and −1.02: the OLS estimate of 3.0 falls from 2.21 to 1.71, and −2.5 from −1.59 to −1.02, while a very large signal of 6 still comes through at 5.63. Yet the log marginal likelihood is −12.638 at $\tau=1$ and −12.875 at $\tau=0.3$, a difference of only 0.24 log points: the six estimates barely distinguish the two scales, so the choice of $\tau$ is a prior decision that moves the second-largest effect by more than half a unit. The deeper failure is a dense truth. Suppose every predictor carried a modest real effect near 0.8. With $\tau=0.3$ the horseshoe keeps a share of only 0.165 of an estimate of 0.8, so a model in which many small effects add up to a useful forecast is reported as nearly empty. A ridge prior would keep half of each. The remedy is to state the expected number of relevant predictors before fitting, to compare sparse and dense priors out of sample, and to report how the forecast, not only the coefficient list, changes between them.

**What to report.** The prior family and its scales with their justification, posterior means and intervals for every coefficient, the posterior of the global scale, sampler diagnostics, and an out-of-sample comparison with a dense alternative.""",
        "formula": '\\text{ridge: }E[\\beta_j\\mid\\hat\\beta_j]=\\frac{\\tau^2}{1+\\tau^2}\\hat\\beta_j,\\qquad \\text{Laplace: }E[\\beta_j\\mid\\hat\\beta_j]=\\hat\\beta_j-\\lambda\\frac{w_+-w_-}{w_++w_-},\\qquad \\text{horseshoe: }E[\\beta_j\\mid\\hat\\beta_j]=\\big(1-E[\\kappa_j\\mid\\hat\\beta_j]\\big)\\hat\\beta_j,\\ \\ \\kappa_j=\\frac{1}{1+\\tau^2\\lambda_j^2}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, sin, cos, pi

# Orthonormal design, unit noise: each OLS estimate y_j ~ N(beta_j, 1) separately.
ols = [3.0, 1.2, 0.8, -0.5, 0.3, -2.5]

def show(name, values):
    for j in range(6):
        print(f"{name}, OLS {ols[j]}:", f"{values[j]:.2f}")

# Ridge: beta_j ~ N(0, tau^2) gives the posterior mean tau^2 / (1 + tau^2) * y_j.
tau_r = 1.0
f = tau_r * tau_r / (1 + tau_r * tau_r)
show("Ridge posterior mean (tau = 1)", [f * ols[0], f * ols[1], f * ols[2], f * ols[3], f * ols[4], f * ols[5]])
print("Ridge posterior sd (tau = 1):", f"{sqrt(f):.4f}")

# Lasso: the posterior mode under a Laplace prior is soft-thresholding at lambda.
lam = 1.0

def soft(y):
    if y > lam:
        return y - lam
    if y < -lam:
        return y + lam
    return 0.0

show("Lasso MAP (lambda = 1)", [soft(ols[0]), soft(ols[1]), soft(ols[2]), soft(ols[3]), soft(ols[4]), soft(ols[5])])

# Laplace posterior mean: quadrature over beta on (-10, 10); the kink at 0 sits on a cell edge.
def laplace_mean(y):
    h = 20.0 / 400
    num = 0.0
    den = 0.0
    for k in range(400):
        b = -10.0 + (k + 0.5) * h
        w = exp(-0.5 * (y - b) * (y - b) - lam * abs(b))
        num += w * b
        den += w
    return num / den

show("Laplace posterior mean (lambda = 1)", [laplace_mean(ols[0]), laplace_mean(ols[1]), laplace_mean(ols[2]),
                                           laplace_mean(ols[3]), laplace_mean(ols[4]), laplace_mean(ols[5])])

# Horseshoe: beta_j | lambda_j ~ N(0, tau^2 lambda_j^2), lambda_j half-Cauchy(0, 1).
# With lambda = tan(u), u is uniform on (0, pi/2). Given u, y_j ~ N(0, v) with v = 1 + tau^2 tan(u)^2,
# and E[beta_j | y_j, u] = (1 - kappa) y_j with kappa = 1 / v.
def horseshoe(y, tau):
    h = (pi / 2) / 200
    num = 0.0
    den = 0.0
    for k in range(200):
        u = (k + 0.5) * h
        lt = sin(u) / cos(u)
        v = 1 + tau * tau * lt * lt
        w = exp(-y * y / (2 * v)) / sqrt(v)
        num += w * (1 - 1 / v)
        den += w
    return [y * num / den, num / den, den * 0.3989422804014327 / 200]

def hs_all(tau):
    a = horseshoe(ols[0], tau)
    b = horseshoe(ols[1], tau)
    c = horseshoe(ols[2], tau)
    d = horseshoe(ols[3], tau)
    e = horseshoe(ols[4], tau)
    g = horseshoe(ols[5], tau)
    return [[a[0], b[0], c[0], d[0], e[0], g[0]], [a[1], b[1], c[1], d[1], e[1], g[1]],
            log(a[2]) + log(b[2]) + log(c[2]) + log(d[2]) + log(e[2]) + log(g[2])]

hs1 = hs_all(1.0)
show("Horseshoe posterior mean (tau = 1)", hs1[0])
print("Horseshoe share kept, OLS 3.0 (tau = 1):", f"{hs1[1][0]:.3f}")
print("Horseshoe share kept, OLS 0.3 (tau = 1):", f"{hs1[1][4]:.3f}")

# A large signal: y = 6.
print("Large signal y = 6, ridge:", f"{f * 6.0:.2f}")
print("Large signal y = 6, lasso MAP:", f"{soft(6.0):.2f}")
print("Large signal y = 6, Laplace mean:", f"{laplace_mean(6.0):.2f}")
print("Large signal y = 6, horseshoe tau = 1:", f"{horseshoe(6.0, 1.0)[0]:.2f}")

# Failure: a smaller global scale.
hs3 = hs_all(0.3)
show("Horseshoe posterior mean (tau = 0.3)", hs3[0])
print("Horseshoe share kept, OLS 0.8 (tau = 0.3):", f"{hs3[1][2]:.3f}")
print("Large signal y = 6, horseshoe tau = 0.3:", f"{horseshoe(6.0, 0.3)[0]:.2f}")
print("Log marginal likelihood, tau = 1:", f"{hs1[2]:.3f}")
print("Log marginal likelihood, tau = 0.3:", f"{hs3[2]:.3f}")
""",
        "expected": None,
        "task": "The desk's next regression, in the same orthonormalized units, gives OLS estimates 2.2, −1.6, 0.9, 0.4, −0.2 and 4.0. Compute the ridge posterior means with τ = 0.5, the lasso mode and the Laplace posterior mean with λ = 0.5, and the horseshoe posterior means with τ = 0.5 (change the inputs in the worksheet). For each method, say which coefficients it effectively removes and which it keeps nearly intact, and explain which prior you would defend if the desk believed that only one or two predictors matter.",
        "solution": 'Ridge with τ = 0.5 multiplies every estimate by 0.25/1.25 = 0.2: 0.44, −0.32, 0.18, 0.08, −0.04 and 0.80. The lasso mode with λ = 0.5 subtracts 0.5 from each magnitude and stops at zero: 1.70, −1.10, 0.40, 0.00, 0.00 and 3.50. The Laplace posterior mean with λ = 0.5 is 1.73, −1.19, 0.63, 0.27, −0.14 and 3.50: close to the mode for large estimates, but no coefficient is zero. The horseshoe with τ = 0.5 gives 0.95, −0.51, 0.22, 0.09, −0.04 and 3.35. Ridge removes nothing but cuts the strong signal of 4.0 to 0.80; the lasso mode removes the two smallest exactly; the Laplace mean removes none; the horseshoe shrinks the four smaller estimates hard while keeping 84% of the largest. If the desk truly believed that one or two predictors matter, the horseshoe expresses that belief best: it keeps large effects and suppresses small ones without fixing a threshold. The belief itself should be tested out of sample against a dense prior, because a horseshoe with a small global scale would also suppress a genuine set of modest effects.',
        "questions": [
            ("With an orthonormal design and unit noise, a coefficient's OLS estimate is 2.4. Under the ridge prior β ~ N(0, τ²) with τ = 2, what is its posterior mean?", '1.92', '1.60', '1.20', 'The posterior mean is τ²/(1 + τ²) × 2.4 = (4/5) × 2.4 = 1.92. The figure 1.60 uses τ/(1 + τ) = 2/3, confusing the standard deviation with the variance. The figure 1.20 halves the estimate, which is the factor for τ = 1, not τ = 2.'),
            ('Why is the posterior mean under a Laplace prior never exactly zero, while the lasso estimate often is?', 'The lasso is the posterior mode; the mean averages a density with no mass point at zero', 'The posterior mean uses a larger λ than the lasso, which weakens its shrinkage toward zero', 'The posterior mean smooths away the kink of the Laplace prior at zero before averaging it', 'The lasso maximizes the posterior, and the kink of the Laplace prior makes the maximum sit exactly at zero for small estimates. The posterior itself is a continuous density with no point mass at zero, so its mean is an average over positive and negative values and is not zero unless the estimate is. The same λ enters both, and nothing smooths the kink: the mean is computed from the exact posterior.'),
            ('Under a horseshoe prior, a coefficient with OLS estimate 4.0 (orthonormal design, unit noise) has posterior expected shrinkage weight E[κ | data] = 0.25. What is its posterior mean?', '3.00', '1.00', '3.75', "The posterior mean is (1 − E[κ]) × 4.0 = 0.75 × 4.0 = 3.00, because κ is the share pulled toward zero. The figure 1.00 multiplies by κ instead of 1 − κ. The figure 3.75 subtracts κ from the estimate as if it were a fixed shift like the Laplace prior's λ."),
            ("scikit-learn's Lasso minimizes ‖y − Xw‖²/(2n) + α‖w‖₁. Which α gives the posterior mode of a regression with Laplace rate λ = 20, noise variance σ² = 0.0004 and n = 250 observations?", '0.000032', '0.008000', '0.080000', 'The log posterior is −‖y − Xw‖²/(2σ²) − λ‖w‖₁. Multiplying by σ²/n gives the scikit-learn objective with α = λσ²/n = 20 × 0.0004/250 = 0.000032. The figure 0.008 is λσ², which forgets the division by n. The figure 0.08 is λ/n, which forgets the noise variance.'),
        ],
        "references": [
            ('Hoerl & Kennard 1970 · Ridge regression: biased estimation for nonorthogonal problems', 'https://doi.org/10.1080/00401706.1970.10488634'),
            ('Park & Casella 2008 · The Bayesian lasso', 'https://doi.org/10.1198/016214508000000337'),
            ('Carvalho, Polson & Scott 2010 · The horseshoe estimator for sparse signals', 'https://doi.org/10.1093/biomet/asq017'),
            ('Giannone, Lenza & Primiceri 2021 · Economic predictions with big data: the illusion of sparsity', 'https://doi.org/10.3982/ECTA17842'),
        ],
        "terms": [
            ('Shrinkage weight', "In a scale-mixture prior, the share by which the posterior mean pulls an estimate toward zero given the coefficient's local scale; one minus the weight is the share of the estimate that survives."),
            ('Posterior mode (MAP)', 'The parameter value with the highest posterior density. Penalized estimators such as the lasso are posterior modes, which can differ sharply from posterior means.'),
            ('Global–local prior', 'A prior that scales each coefficient by a shared global factor and its own local factor, so that the model can be sparse overall while individual large effects escape shrinkage.'),
        ],
    },
    {
        "id": '36.6',
        "part": 2,
        "title": 'Posterior predictive checks and model comparison with WAIC and PSIS-LOO',
        "objective": 'Check a fitted model against its own replicated data, estimate out-of-sample predictive accuracy with WAIC and leave-one-out cross-validation, and judge a model comparison by its pointwise standard error.',
        "principle": r"""Lessons 36.1 to 36.5 fitted models. This lesson asks two further questions. Can the fitted model reproduce the data it was fitted to (a **posterior predictive check**)? And which of several models can be expected to predict new data better (**predictive model comparison**)? Both are answered with the posterior predictive distribution of Lesson 36.1.

**Posterior predictive checks.** Draw replicated datasets $y^{\text{rep}}\sim p(y^{\text{rep}}\mid y)=\int p(y^{\text{rep}}\mid\theta)\,p(\theta\mid y)\,d\theta$, choose a discrepancy $T$ that matters for the decision, and compute the posterior predictive tail probability $P\big(T(y^{\text{rep}})\le T(y)\mid y\big)$. For a return model the minimum, the maximum drawdown or the count of large losses test the left tail that a risk decision depends on. A probability near 0 or 1 says that the model cannot reproduce that feature of the data (Gelman, Meng and Stern 1996). Because the data are used twice, once to fit and once to check, these probabilities are not calibrated like frequentist p-values: they are diagnostics, not tests.

**What predictive comparison estimates.** The target is the expected log predictive density for new observations, $\text{elpd}=\sum_i E_{\tilde y_i}\big[\log p(\tilde y_i\mid y)\big]$. Its in-sample counterpart, the log pointwise predictive density
$$\text{lppd}=\sum_i\log E_{\theta\mid y}\big[p(y_i\mid\theta)\big],$$
is optimistic, because each $y_i$ helped fit the posterior that predicts it.

**WAIC.** Watanabe (2010) corrects the optimism with a penalty equal to the posterior variance of the pointwise log-likelihood,
$$\text{elpd}_{\text{WAIC}}=\text{lppd}-p_{\text{WAIC}},\qquad p_{\text{WAIC}}=\sum_i\operatorname{Var}_{\theta\mid y}\big[\log p(y_i\mid\theta)\big],$$
and shows that it is asymptotically equivalent to Bayesian leave-one-out cross-validation. For normal data with known $\sigma$ and a posterior $\mu\mid y\sim N(m,v)$, both pieces have closed forms. The predictive for one observation is $N(m,\sigma^2+v)$, so $\text{lppd}_i=\log N(y_i;\,m,\,\sigma^2+v)$. The log-likelihood is $-(y_i-\mu)^2/(2\sigma^2)$ plus a constant, and $d=y_i-\mu$ is normal with mean $y_i-m$ and variance $v$, so $\operatorname{Var}(d^2)=2v^2+4(y_i-m)^2v$ and
$$p_{\text{WAIC},i}=\frac{(y_i-m)^2\,v+v^2/2}{\sigma^4}.$$
An observation far from the posterior mean earns a large penalty: it is one the fit is fragile to.

**Leave-one-out cross-validation.** $\text{elpd}_{\text{LOO}}=\sum_i\log p(y_i\mid y_{-i})$ refits without each observation in turn. In a conjugate model the refit is a formula. In general it is estimated from the full-data draws by importance sampling, $p(y_i\mid y_{-i})=1/E_{\theta\mid y}\big[1/p(y_i\mid\theta)\big]$, whose weights $1/p(y_i\mid\theta_s)$ can have infinite variance precisely when $y_i$ is influential. Pareto-smoothed importance sampling (PSIS; Vehtari et al. 2024) fits a generalized Pareto distribution to the largest weights and replaces them by smoothed values. The fitted shape $\hat k$ is a diagnostic: the estimate is reliable when $\hat k$ is below a threshold that depends on the number of draws $S$, $1-1/\log_{10}S$, and never above 0.7. Vehtari, Gelman and Gabry (2017) describe the workflow and flag WAIC as unreliable when any pointwise $p_{\text{WAIC},i}$ exceeds 0.4.

**Comparing models.** A difference in elpd is a sum of pointwise differences $d_i$, so its standard error is $\sqrt{n\,\widehat{\operatorname{Var}}(d_i)}$, with the variance taken over the $n$ pointwise differences (ArviZ divides by $n$; dividing by $n-1$ gives a slightly larger value). A difference smaller than about two standard errors is not a clear preference, and a difference produced by one observation is a statement about that observation.""",
        "case": r"""The desk compares two models for Garuda's twelve monthly returns from Lesson 36.2 (1.2, 0.4, −0.6, 2.1, 0.9, −1.1, 1.5, 0.2, −9.8, 1.8, 0.7 and 1.1, in percent). Both are normal with a known standard deviation and the prior $\mu\sim N(0,10^2)$: model A has $\sigma=2$, model B has $\sigma=4$.

**Step 1: posteriors.** Model A gives $\mu\mid y\sim N(-0.1329,\,0.3322)$ and model B gives $N(-0.1316,\,1.3158)$. The means agree; model B is four times less certain about $\mu$ because its noise is twice as large.

**Step 2: WAIC and exact LOO.**
- **Model A:** lppd −32.686, $p_{\text{WAIC}}$ 2.355, $\text{elpd}_{\text{WAIC}}$ −35.042 and exact $\text{elpd}_{\text{LOO}}$ −35.058.
- **Model B:** lppd −31.355, $p_{\text{WAIC}}$ 0.613, $\text{elpd}_{\text{WAIC}}$ −31.968 and exact $\text{elpd}_{\text{LOO}}$ −31.972.

WAIC and exact LOO agree to within 0.02 in both models. With one parameter and a weak prior, the penalty of a well-specified model is close to 1. Model A's 2.355 is the first sign that something is wrong, and model B's 0.613 says that its noise level is too wide for most months.

**Step 3: a posterior predictive check on the worst month.** With $T(y)=\min_i y_i=-9.8$, integrating over the posterior of $\mu$ gives $P(\min y^{\text{rep}}\le-9.8\mid y)=0.00002$ under model A and 0.11067 under model B. Model A essentially never produces a month like the crash; model B produces one in about one replicated year in nine.

**Step 4: the comparison.** The pointwise LOO differences, model B minus model A, sum to 3.085 with a standard error of 9.004 (9.404 with an $n-1$ divisor). With twelve months and one dominant month, the standard error is itself imprecise. Model B has the higher estimate, but the difference is about a third of its standard error.

**Evidence.** A synthetic experiment: fictional returns and two textbook models whose predictive quantities have closed forms, so every figure is exact rather than simulated.""",
        "workflow": r"""**Tools.** ArviZ computes PSIS-LOO and model comparisons from the pointwise log-likelihood, which PyMC has to be asked for (tested with PyMC 6.5 and ArviZ 1.4):

```python
import numpy as np
import pymc as pm
import arviz as az

y = np.array([1.2, 0.4, -0.6, 2.1, 0.9, -1.1, 1.5, 0.2, -9.8, 1.8, 0.7, 1.1])
fits, loos = {}, {}
for name, sd in [("A", 2.0), ("B", 4.0)]:
    with pm.Model():
        mu = pm.Normal("mu", mu=0.0, sigma=10.0)
        pm.Normal("y", mu=mu, sigma=sd, observed=y)
        idata = pm.sample(draws=2000, chains=4, random_seed=36)
        pm.compute_log_likelihood(idata)
        pm.sample_posterior_predictive(idata, extend_inferencedata=True, random_seed=36)
    fits[name], loos[name] = idata, az.loo(idata, pointwise=True)
    print(name, loos[name], np.round(np.asarray(loos[name].pareto_k), 2))   # one k-hat per month
d = np.asarray(loos["B"].elpd_i) - np.asarray(loos["A"].elpd_i)
print(d.sum(), np.sqrt(len(d) * d.var()))                     # difference and its standard error
yrep = fits["A"].posterior_predictive["y"].values.reshape(-1, 12)
print((yrep.min(axis=1) <= y.min()).mean())                   # PPC on the minimum
```

ArviZ 1.x has no WAIC function; with ArviZ 0.x, `az.waic(idata)` computes it. From the pointwise log-likelihood array $L$ of shape draws × observations, $\text{lppd}_i$ is the log of the column mean of $e^{L}$ (use `scipy.special.logsumexp`) and $p_{\text{WAIC},i}$ is the column variance. In a test run with seed 36, ArviZ reported $\hat k$ of 0.46 for the crash month under model A and at most 0.17 for every other month, and PSIS-LOO came within 0.05 of the exact values above. Across reruns the crash month's $\hat k$ varies and can approach 0.7, so read it every time.

**Diagnostics.**
- Choose the discrepancy before looking: for a risk model, the minimum, the largest drawdown and the number of losses beyond a threshold.
- Read the pointwise $\hat k$ and $p_{\text{WAIC},i}$ values, not only the totals, and name the observations that exceed 0.7 or 0.4.
- Report every elpd difference with its standard error, and list the observations that contribute most to it.
- For a forecasting model, compare by leave-future-out validation, refitting on data up to month $t$ and scoring month $t+1$.

**When the model fails.** The crash month dominates everything. Under model A it contributes 1.944 of the total penalty of 2.355, far above the 0.4 warning level, and its LOO term of −14.395 is two log points below its in-sample term of −12.438; under model B it still contributes 0.484, also above 0.4. In the comparison, the crash month alone contributes 8.864 to the difference of 3.085, and the other eleven months contribute −5.779: on every ordinary month the narrower model A predicts better, and model B "wins" only because it can absorb one month. With a standard error of 9.004, the honest conclusion is that the comparison is undecided and driven by a single observation. Neither model is right. A Student-t likelihood, or a mixture with a crash component, could fit the calm months as tightly as model A while giving the crash a plausible probability, and the comparison should be repeated with it. One more caution applies to time series: leave-one-out lets the months after the crash inform the prediction of the months before it, so for forecasting, leave-future-out validation is the relevant estimate.

**What to report.** The discrepancies checked and their posterior predictive probabilities, $\text{elpd}_{\text{LOO}}$ (and WAIC if used) for every model with standard errors, every pairwise difference with its standard error, the pointwise $\hat k$ values above the threshold, and the observations that drive the comparison.""",
        "formula": '\\text{lppd}=\\sum_i\\log E_{\\theta\\mid y}[p(y_i\\mid\\theta)],\\qquad \\text{elpd}_{\\text{WAIC}}=\\text{lppd}-\\sum_i\\operatorname{Var}_{\\theta\\mid y}[\\log p(y_i\\mid\\theta)],\\qquad \\text{elpd}_{\\text{LOO}}=\\sum_i\\log p(y_i\\mid y_{-i}),\\qquad \\text{se}(\\Delta)=\\sqrt{n\\,\\widehat{\\operatorname{Var}}(d_i)}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, pi

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def log_npdf(x, mean, var):
    return -0.5 * log(2 * pi * var) - 0.5 * (x - mean) * (x - mean) / var

# Garuda's twelve monthly returns (percent), from Lesson 36.2.
y = [1.2, 0.4, -0.6, 2.1, 0.9, -1.1, 1.5, 0.2, -9.8, 1.8, 0.7, 1.1]
n = len(y)
total = sum(y)
tau2 = 100.0   # prior mu ~ N(0, 10^2); sigma known

def evaluate(sig):
    s2 = sig * sig
    v = 1 / (1 / tau2 + n / s2)
    m = v * total / s2
    v_loo = 1 / (1 / tau2 + (n - 1) / s2)
    lppd = 0.0
    pwaic = 0.0
    loo = 0.0
    crash = [0.0, 0.0, 0.0]
    for i in range(n):
        li = log_npdf(y[i], m, s2 + v)
        pi_ = ((y[i] - m) * (y[i] - m) * v + v * v / 2) / (s2 * s2)
        m_loo = v_loo * (total - y[i]) / s2
        oi = log_npdf(y[i], m_loo, s2 + v_loo)
        lppd += li
        pwaic += pi_
        loo += oi
        if i == 8:
            crash = [li, pi_, oi]
    return [m, v, lppd, pwaic, lppd - pwaic, loo, crash]

def pointwise_loo(sig, i):
    s2 = sig * sig
    v_loo = 1 / (1 / tau2 + (n - 1) / s2)
    return log_npdf(y[i], v_loo * (total - y[i]) / s2, s2 + v_loo)

def ppc_min(sig, m, v):
    # P(min of 12 replicated returns <= observed min | y), integrating over mu ~ N(m, v).
    h = 16 * sqrt(v) / 200
    acc = 0.0
    for k in range(200):
        mu = m - 8 * sqrt(v) + (k + 0.5) * h
        q = phi((min(y) - mu) / sig)
        w = exp(-0.5 * (mu - m) * (mu - m) / v) / sqrt(2 * pi * v) * h
        acc += w * (1 - exp(n * log(1 - q)))
    return acc

for sig in [2.0, 4.0]:
    r = evaluate(sig)
    print(f"sigma {sig}: posterior mean of mu:", f"{r[0]:.4f}")
    print(f"sigma {sig}: posterior variance of mu:", f"{r[1]:.4f}")
    print(f"sigma {sig}: lppd:", f"{r[2]:.3f}")
    print(f"sigma {sig}: p_WAIC:", f"{r[3]:.3f}")
    print(f"sigma {sig}: elpd_WAIC:", f"{r[4]:.3f}")
    print(f"sigma {sig}: exact elpd_LOO:", f"{r[5]:.3f}")
    print(f"sigma {sig}: crash month in-sample lppd term:", f"{r[6][0]:.3f}")
    print(f"sigma {sig}: crash month p_WAIC term:", f"{r[6][1]:.3f}")
    print(f"sigma {sig}: crash month LOO term:", f"{r[6][2]:.3f}")
    print(f"sigma {sig}: PPC P(min <= -9.8):", f"{ppc_min(sig, r[0], r[1]):.5f}")

# Model comparison from pointwise LOO differences (sigma 4 minus sigma 2).
dsum = 0.0
dsq = 0.0
others = 0.0
for i in range(n):
    d = pointwise_loo(4.0, i) - pointwise_loo(2.0, i)
    dsum += d
    dsq += d * d
    if i != 8:
        others += d
dmean = dsum / n
print("LOO difference, sigma 4 minus sigma 2:", f"{dsum:.3f}")
print("Standard error of the difference:", f"{sqrt(n * (dsq / n - dmean * dmean)):.3f}")
print("Standard error with an n - 1 divisor:", f"{sqrt(n * (dsq - n * dmean * dmean) / (n - 1)):.3f}")
print("Crash month's share of the difference:", f"{dsum - others:.3f}")
print("Other eleven months' share:", f"{others:.3f}")
""",
        "expected": None,
        "task": "Replace the crash month's −9.8 by a milder −5.0 and compare model A (σ = 2) with a new model C (σ = 3), keeping the prior μ ~ N(0, 10²). For each model report lppd, p_WAIC, elpd_WAIC, exact elpd_LOO and the posterior predictive probability that the minimum of twelve replicated months is at or below −5.0. Then report the LOO difference (C minus A) with its standard error, and the part of the difference contributed by the −5.0 month. Explain whether the conclusion now depends on one observation, and which discrepancy you would add to the check for a risk report.",
        "solution": "Model A: lppd −24.413, p_WAIC 0.867 (of which the −5.0 month contributes 0.579, above the 0.4 warning), elpd_WAIC −25.280, exact elpd_LOO −25.286, and P(min y_rep ≤ −5.0 | y) = 0.0648. Model C: lppd −26.728, p_WAIC 0.407, elpd_WAIC −27.134, exact elpd_LOO −27.137 and a tail probability of 0.4016. The LOO difference C minus A is −1.851 with a standard error of 1.950: the −5.0 month contributes +1.696 in C's favour and the other eleven months −3.547. Model A now has the higher estimate, but the difference is within one standard error, so the comparison is still undecided. One month no longer reverses the ranking, yet it still moves the difference by about half as much as the eleven others combined, and it still triggers the WAIC warning for model A. A tail probability of 0.0648 is borderline: model A rarely produces such a month. For a risk report add a discrepancy that counts months below a loss threshold, for example below −3%, and the largest two-month drawdown, because a model can pass on the single minimum and still understate how often large losses occur.",
        "questions": [
            ('In a normal model with known σ = 2, the posterior for μ has variance v = 0.25, and one observation lies 3.0 from the posterior mean. What is its pointwise WAIC penalty?', '0.143', '0.141', '0.570', 'The penalty is ((y_i − m)² v + v²/2)/σ⁴ = (9 × 0.25 + 0.03125)/16 = 2.28125/16 = 0.143. The figure 0.141 drops the v²/2 term, which comes from the variance of the squared normal deviation. The figure 0.570 divides by σ² = 4 instead of σ⁴ = 16.'),
            ("Model B's elpd_LOO exceeds model A's by 14.0, the standard error of the difference is 4.0, and no single observation contributes more than 2.0 of the difference. What is the right conclusion?", 'Model B is expected to predict better; the gap is 3.5 standard errors', 'The comparison is undecided, since one observation could still reverse it', 'Model A is preferable, since a smaller penalty means a simpler model', "The difference is 14.0/4.0 = 3.5 standard errors, and because no observation contributes more than 2.0, removing the largest contributor would still leave a gap of at least 12.0: B's better expected predictive accuracy does not hinge on one month. An undecided verdict fits a gap smaller than about two standard errors or one driven by a single point, neither of which holds here. A smaller penalty does not make a model preferable on its own, because elpd already subtracts it."),
            ('Over 50 months, the pointwise elpd differences between two models have a population variance of 0.32. What is the standard error of the total elpd difference?', '4.00', '0.08', '16.0', 'The total is a sum of 50 pointwise differences, so its standard error is √(n × Var(d_i)) = √(50 × 0.32) = √16 = 4.00. The figure 0.08 is √(0.32/50), the standard error of the mean difference, not of the sum that elpd reports. The figure 16.0 is the variance of the sum, before taking the square root.'),
            ('PSIS-LOO on 4,000 draws for a 120-month model reports a Pareto k̂ of 0.95 for one month and values below 0.5 for all the others. What should the analyst do?', "Compute that month's LOO term by an exact refit, or switch to K-fold", 'Nothing, since one bad month among 120 cannot move the total much', 'Delete that month from the data and report the remaining LOO total', 'A k̂ above 0.7 means the importance weights for that month have such heavy tails that its PSIS estimate is unreliable, and an influential month can move the total substantially. Refitting without it gives its LOO term exactly; K-fold cross-validation avoids importance sampling altogether. Deleting the month changes the data and hides the observation the model handles worst.'),
        ],
        "references": [
            ('Gelman, Meng & Stern 1996 · Posterior predictive assessment of model fitness via realized discrepancies', 'https://www3.stat.sinica.edu.tw/statistica/j6n4/j6n41/j6n41.htm'),
            ('Watanabe 2010 · Asymptotic equivalence of Bayes cross validation and widely applicable information criterion in singular learning theory', 'https://jmlr.org/papers/v11/watanabe10a.html'),
            ('Vehtari, Gelman & Gabry 2017 · Practical Bayesian model evaluation using leave-one-out cross-validation and WAIC', 'https://doi.org/10.1007/s11222-016-9696-4'),
            ('Vehtari et al. 2024 · Pareto smoothed importance sampling', 'https://jmlr.org/papers/v25/19-556.html'),
        ],
        "terms": [
            ('Posterior predictive check', 'A comparison of a statistic of the observed data with its distribution over datasets replicated from the fitted model; a value in the far tail shows a feature of the data the model cannot reproduce.'),
            ('Expected log predictive density (elpd)', 'The expected log probability a model assigns to new observations, the target that WAIC and leave-one-out cross-validation estimate; higher is better.'),
            ('Pareto k̂', "The fitted shape of a generalized Pareto distribution for the largest importance weights in PSIS-LOO. Values above about 0.7 mean that observation's leave-one-out estimate is unreliable."),
        ],
    },
    {
        "id": '36.7',
        "part": 2,
        "title": 'Bayesian portfolio choice under parameter uncertainty',
        "objective": 'Choose portfolio weights from the posterior predictive distribution instead of plugging in estimates, quantify the expected cost of estimation error, and show how a confident prior can steer the allocation.',
        "principle": r"""Lesson 31.1 computed mean–variance weights from estimated means and showed how sensitive they are, Lesson 31.7 protected them with uncertainty sets, and Lessons 2.39 and 31.2 blended equilibrium returns with views. This lesson asks the Bayesian question directly: what should an investor hold who knows the expected returns only through a posterior?

**Decide under the predictive distribution.** The expected utility of weights $w$ is taken over the predictive distribution of next period's excess returns,
$$p(r_{T+1}\mid\text{data})=\int p(r_{T+1}\mid\mu)\,p(\mu\mid\text{data})\,d\mu,$$
not over $p(r_{T+1}\mid\hat\mu)$. Plugging in $\hat\mu$, the certainty-equivalence shortcut, treats an estimate as the truth. With exponential utility and a normal predictive distribution $N(m_*,S_*)$, expected utility is maximized by $w=S_*^{-1}m_*/\gamma$, the mean–variance rule with the predictive moments and risk aversion $\gamma$; any weight not in the risky funds sits in the riskless asset.

**Known covariance, diffuse prior.** If $\Sigma$ is known and the prior on $\mu$ is flat, the posterior after $T$ periods is $\mu\mid\text{data}\sim N(\hat\mu,\Sigma/T)$, and the predictive distribution is $N\big(\hat\mu,\ \Sigma(1+1/T)\big)$: the parameter uncertainty adds $\Sigma/T$ to the return covariance. The weights become $\frac{T}{T+1}$ times the plug-in weights. Estimation risk shrinks the risky position but leaves the mix among risky assets unchanged. Klein and Bawa (1976) showed how the predictive distribution accounts for estimation risk in portfolio choice.

**An informative prior changes the mix.** With the conjugate prior $\mu\sim N(\mu_0,\Sigma/\kappa_0)$, worth $\kappa_0$ periods of data,
$$\mu\mid\text{data}\sim N\Big(\frac{\kappa_0\mu_0+T\hat\mu}{\kappa_0+T},\ \frac{\Sigma}{\kappa_0+T}\Big),\qquad r_{T+1}\mid\text{data}\sim N\Big(\frac{\kappa_0\mu_0+T\hat\mu}{\kappa_0+T},\ \Sigma\Big(1+\frac{1}{\kappa_0+T}\Big)\Big).$$
The posterior mean moves each asset's expected return toward its prior value by the share $\kappa_0/(\kappa_0+T)$, so the relative weights change. Black–Litterman uses the same algebra with a prior centred on equilibrium returns and views added as extra observations.

**What estimation error costs.** Let $U(w)=w^\top\mu-\frac{\gamma}{2}w^\top\Sigma w$ be the certainty equivalent under the true parameters, maximized at $U^*=\mu^\top\Sigma^{-1}\mu/(2\gamma)$. The plug-in rule $\hat w=\Sigma^{-1}\hat\mu/\gamma$ with $\hat\mu\sim N(\mu,\Sigma/T)$ has
$$E[U(\hat w)]=\frac{E[\hat\mu]^\top\Sigma^{-1}\mu}{\gamma}-\frac{E[\hat\mu^\top\Sigma^{-1}\hat\mu]}{2\gamma}=U^*-\frac{N}{2\gamma T},$$
because $E[\hat\mu^\top\Sigma^{-1}\hat\mu]=\mu^\top\Sigma^{-1}\mu+\operatorname{tr}(\Sigma^{-1}\Sigma)/T=\mu^\top\Sigma^{-1}\mu+N/T$. The expected loss grows with the number of assets $N$ and falls only with the length $T$ of the sample. Kan and Zhou (2007) derive this and the corresponding losses when $\Sigma$ is estimated too, which are larger; when $N/(2\gamma T)$ exceeds $U^*$, the plug-in portfolio is expected to do worse than holding only the riskless asset. Kandel and Stambaugh (1996) apply the predictive approach to return predictability, and Avramov and Zhou (2010) survey Bayesian portfolio analysis.

**Unknown covariance.** If $\Sigma$ is also uncertain, the predictive distribution is multivariate Student-t. Mean–variance analysis then uses its covariance, which exceeds the sample covariance by more when $N/T$ is larger, while exponential utility is no longer defined, because a Student-t has no moment generating function. The worksheet keeps $\Sigma$ known so that every step has a closed form.""",
        "case": r"""The Cedar desk considers two funds with monthly excess returns. Their covariance is taken as known, $\Sigma=\begin{pmatrix}0.0025&0.0006\\0.0006&0.0016\end{pmatrix}$, their sample means over $T=24$ months are 1.2% and 0.4%, and the desk's risk aversion is $\gamma=3$.

**Step 1: plug-in weights.** $\Sigma^{-1}\hat\mu/\gamma$ gives 1.5385 in fund 1 and 0.2564 in fund 2, a total risky weight of 1.7949: the plug-in investor borrows 79% of capital to hold mostly fund 1.

**Step 2: the diffuse-prior predictive.** With predictive covariance $\Sigma(1+1/24)$ the weights are $\tfrac{24}{25}$ of the plug-in ones, 1.4769 and 0.2462. The mix is unchanged.

**Step 3: an informative prior.** The desk's prior is $\mu_0=(0.6\%,\,0.5\%)$ with $\kappa_0=60$, worth five years of data. The posterior means are 0.7714% and 0.4714%, the prior carrying a share of $60/84=0.7143$. With predictive covariance $\Sigma(1+1/84)$ the weights are 0.8610 and 0.6477, a far less concentrated and less levered portfolio.

**Step 4: the cost of plugging in.** Suppose the sample means were the true means. The certainty equivalent of the true optimum is $U^*=0.9744\%$ a month, but with $N=2$ and $T=24$ the expected loss of the plug-in rule is $2/(2\times3\times24)=1.3889\%$, so its expected certainty equivalent is −0.4145% a month, worse than holding cash. A simulation that draws 2,000 sample-mean vectors from $N(\mu,\Sigma/24)$ (LCG seed 36, Box–Muller with both normals, a Cholesky factor by hand) and scores each plug-in portfolio on the true parameters gives −0.3736%, with a Monte Carlo standard error of 0.0305, within 1.4 standard errors of the formula. With six funds and 60 months the formula gives a loss of 1.6667% a month.

**Evidence.** A theoretical model: the covariance is assumed known, the returns are fictional, and the simulation in Step 4 checks the closed-form loss rather than any historical performance.""",
        "workflow": r"""**Tools.** With known $\Sigma$ everything is closed-form `numpy`. With an estimated $\Sigma$, constraints or non-normal returns, draw from the predictive distribution, for example with `pm.sample_posterior_predictive` after fitting the return model in PyMC, and optimize expected utility over the draws. The recipe uses conjugate predictive draws and adds a 75% cap per fund, which binds on fund 1 only (SciPy 1.11 or later):

```python
import numpy as np
from scipy.optimize import minimize

rng = np.random.default_rng(36)
Sigma = np.array([[0.0025, 0.0006], [0.0006, 0.0016]])
post_mean = np.array([0.0077143, 0.0047143])
draws = rng.multivariate_normal(post_mean, Sigma * (1 + 1 / 84), size=400_000)   # predictive draws
m, S = draws.mean(axis=0), np.cov(draws, rowvar=False)
print(np.linalg.solve(S, m) / 3.0)                     # about 0.86 and 0.65, up to simulation noise
res = minimize(lambda w: -(w @ m - 1.5 * w @ S @ w), x0=np.zeros(2), bounds=[(0.0, 0.75)] * 2)
print(res.x)                                           # fund 1 at its 75% cap, fund 2 up to about 0.7
```

**Diagnostics.**
- Compute $N/(2\gamma T)$ for your universe before trusting any plug-in weights; if it is comparable to the certainty equivalent you hope to earn, estimation error dominates.
- Report the prior's worth $\kappa_0$ against the sample length $T$, and the share $\kappa_0/(\kappa_0+T)$ that the prior carries in each posterior mean.
- Show the weights under a weaker prior (for example $\kappa_0=12$) and under the diffuse prior, and name any decision that changes.
- Check for prior–data conflict: under the prior, $\hat\mu\sim N\big(\mu_0,\ \Sigma(1/\kappa_0+1/T)\big)$, so a large squared Mahalanobis distance between $\hat\mu$ and $\mu_0$, a chi-square statistic with $N$ degrees of freedom, means the two disagree.

**When the model fails.** A Bayesian portfolio is only as good as its prior, and a confident prior can point the wrong way. Keep $\kappa_0=60$ but take the prior $\mu_0=(0.5\%,\,1.0\%)$, which ranks the funds in the opposite order to the data. The posterior means become 0.7000% and 0.8286%, still 71% prior, and the weights become 0.5637 and 1.4945: the portfolio is now concentrated in fund 2, the fund whose sample mean of 0.4% is the lower of the two. Worse, the data cannot raise an alarm. The squared Mahalanobis distance between the sample means and the prior means is 1.0305, a chi-square statistic on two degrees of freedom with a prior predictive tail probability of 0.597, because 24 months are too few to contradict a prior worth 60. A passing conflict check is no evidence that the prior is right when the data are weak. The remedies are to set $\kappa_0$ from the documented track record of the prior's source, not from conviction, to report the allocation under the diffuse prior next to it, and to cap what any prior can do with position limits such as the 10% single-issuer rule.

**What to report.** The return model and whether $\Sigma$ was treated as known, the prior and its worth $\kappa_0$, the posterior and predictive means, the weights under the predictive, plug-in and diffuse alternatives, the expected estimation-risk loss for the universe, and any binding constraints.""",
        "formula": 'w=\\frac{1}{\\gamma}S_*^{-1}m_*,\\qquad m_*=\\frac{\\kappa_0\\mu_0+T\\hat\\mu}{\\kappa_0+T},\\quad S_*=\\Sigma\\Big(1+\\frac{1}{\\kappa_0+T}\\Big),\\qquad E[U(\\hat w_{\\text{plug-in}})]=U^*-\\frac{N}{2\\gamma T}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, sin, pi

# Two Cedar funds: monthly excess returns, known covariance, T = 24 months.
s11 = 0.0025
s12 = 0.0006
s22 = 0.0016
det = s11 * s22 - s12 * s12
i11 = s22 / det
i12 = -s12 / det
i22 = s11 / det
m1 = 0.012
m2 = 0.004
T = 24
gamma = 3.0

def weights(a, b, scale):
    # w = Sigma^-1 mu / (gamma * scale), scale = predictive variance multiplier
    return [(i11 * a + i12 * b) / (gamma * scale), (i12 * a + i22 * b) / (gamma * scale)]

w = weights(m1, m2, 1.0)
print("Plug-in weight, fund 1:", f"{w[0]:.4f}")
print("Plug-in weight, fund 2:", f"{w[1]:.4f}")
print("Plug-in total risky weight:", f"{w[0] + w[1]:.4f}")

wd = weights(m1, m2, 1 + 1 / T)
print("Diffuse-prior predictive weight, fund 1:", f"{wd[0]:.4f}")
print("Diffuse-prior predictive weight, fund 2:", f"{wd[1]:.4f}")

def informative(p1, p2, k0):
    # prior mu ~ N(mu0, Sigma / k0): posterior mean (k0 mu0 + T mean) / (k0 + T), cov Sigma / (k0 + T)
    a = (k0 * p1 + T * m1) / (k0 + T)
    b = (k0 * p2 + T * m2) / (k0 + T)
    return [a, b, weights(a, b, 1 + 1 / (k0 + T))]

r = informative(0.006, 0.005, 60)
print("Posterior mean, fund 1, percent:", f"{r[0] * 100:.4f}")
print("Posterior mean, fund 2, percent:", f"{r[1] * 100:.4f}")
print("Informative-prior weight, fund 1:", f"{r[2][0]:.4f}")
print("Informative-prior weight, fund 2:", f"{r[2][1]:.4f}")
print("Prior share of the posterior mean, 60/84:", f"{60 / 84:.4f}")

# Estimation risk of the plug-in rule with known Sigma (Kan-Zhou): expected CE loss N / (2 gamma T).
quad = m1 * (i11 * m1 + i12 * m2) + m2 * (i12 * m1 + i22 * m2)
ce_star = quad / (2 * gamma)
print("Certainty equivalent of the true optimum, percent per month:", f"{ce_star * 100:.4f}")
print("Expected loss N/(2 gamma T), N = 2, T = 24, percent:", f"{2 / (2 * gamma * T) * 100:.4f}")
print("Expected CE of the plug-in rule, percent per month:", f"{(ce_star - 2 / (2 * gamma * T)) * 100:.4f}")
print("Expected loss N/(2 gamma T), N = 6, T = 60, percent:", f"{6 / (2 * gamma * 60) * 100:.4f}")

# Simulation check: draw sample means from N(mu, Sigma / T), form plug-in weights, score them on the truth.
state = 36
l11 = sqrt(s11 / T)
l21 = s12 / T / l11
l22 = sqrt(s22 / T - l21 * l21)
M = 2147483648
total = 0.0
total2 = 0.0
for k in range(2000):
    state = (1103515245 * state + 12345) % M
    u1 = (state + 0.5) / M
    state = (1103515245 * state + 12345) % M
    u2 = (state + 0.5) / M
    rr = sqrt(-2 * log(u1))
    z1 = rr * cos(2 * pi * u2)
    z2 = rr * sin(2 * pi * u2)
    a = m1 + l11 * z1
    b = m2 + l21 * z1 + l22 * z2
    wa = (i11 * a + i12 * b) / gamma
    wb = (i12 * a + i22 * b) / gamma
    ce = wa * m1 + wb * m2 - 0.5 * gamma * (wa * wa * s11 + 2 * wa * wb * s12 + wb * wb * s22)
    total += ce
    total2 += ce * ce
sim = total / 2000
print("Simulated CE of the plug-in rule, 2,000 draws, percent:", f"{sim * 100:.4f}")
print("Monte Carlo standard error, percent:", f"{sqrt((total2 / 2000 - sim * sim) / 2000) * 100:.4f}")

# Failure: a confident prior pointing the wrong way.
f = informative(0.005, 0.010, 60)
print("Wrong-prior posterior mean, fund 1, percent:", f"{f[0] * 100:.4f}")
print("Wrong-prior posterior mean, fund 2, percent:", f"{f[1] * 100:.4f}")
print("Wrong-prior weight, fund 1:", f"{f[2][0]:.4f}")
print("Wrong-prior weight, fund 2:", f"{f[2][1]:.4f}")

# Prior-data conflict check: under the prior, the sample mean ~ N(mu0, Sigma (1/k0 + 1/T)).
d1 = m1 - 0.005
d2 = m2 - 0.010
dist = (d1 * (i11 * d1 + i12 * d2) + d2 * (i12 * d1 + i22 * d2)) / (1 / 60 + 1 / T)
print("Prior-data squared Mahalanobis distance (chi-square, 2 df):", f"{dist:.4f}")
print("Prior predictive tail probability:", f"{exp(-dist / 2):.3f}")
""",
        "expected": None,
        "task": "The two funds' record lengthens to T = 60 months with the same sample means (1.2% and 0.4%), the same known Σ and γ = 3. Recompute the plug-in weights, the diffuse-prior predictive weights, and the weights under the desk's prior μ0 = (0.6%, 0.5%) with κ0 = 60, together with the prior's share of the posterior mean. Recompute the expected loss N/(2γT) and the plug-in rule's expected certainty equivalent, taking the sample means as the truth. Then redo the wrong prior μ0 = (0.5%, 1.0%) with κ0 = 60, and explain how the longer record changes the role of the prior and of estimation risk.",
        "solution": "The plug-in weights do not depend on T: 1.5385 and 0.2564. The diffuse predictive multiplies them by 60/61, giving 1.5132 and 0.2522. With the prior (0.6%, 0.5%) and κ0 = 60, the posterior means are (60 × 0.6 + 60 × 1.2)/120 = 0.90% and (60 × 0.5 + 60 × 0.4)/120 = 0.45%, the prior's share falls from 0.7143 to 60/120 = 0.5, and the predictive weights with covariance Σ(1 + 1/120) are 1.0626 and 0.5313. The expected loss of the plug-in rule falls to 2/(2 × 3 × 60) = 0.5556% a month, so its expected certainty equivalent is 0.9744 − 0.5556 = 0.4188% a month, now better than cash. Under the wrong prior the posterior means are 0.85% and 0.70% and the weights 0.8537 and 1.1261: fund 2 still receives the larger weight, but less of it than with 24 months (1.4945). A longer record shrinks both the prior's influence and the cost of estimation error, which falls like 1/T. The prior still matters at T = 60 because it is worth as much as the data; its effect fades only when T is large relative to κ0.",
        "questions": [
            ('With a known covariance and a flat prior, plug-in mean–variance weights estimated from T = 35 months are 0.90 and 0.30. What are the weights that maximize expected utility under the predictive distribution?', '0.875 and 0.292', '0.900 and 0.300', '0.926 and 0.309', 'The predictive covariance is Σ(1 + 1/T), so the weights are multiplied by T/(T + 1) = 35/36: 0.90 × 35/36 = 0.875 and 0.30 × 35/36 = 0.292. Keeping 0.90 and 0.30 ignores the parameter uncertainty. Multiplying by 36/35 inverts the factor and makes the investor more aggressive, not less.'),
            ('With a known covariance, what is the expected certainty-equivalent loss of plug-in mean–variance weights for N = 10 assets, T = 120 months and risk aversion γ = 5?', '0.83% a month', '1.67% a month', '0.08% a month', 'The loss is N/(2γT) = 10/(2 × 5 × 120) = 0.00833, or 0.83% a month. The figure 1.67% drops the factor 2 that comes from the quadratic utility. The figure 0.08% forgets to multiply by the number of assets, yet the loss grows linearly with N because every estimated mean adds its own error.'),
            ('With a known covariance and a flat prior, why does parameter uncertainty scale the risky weights without changing their mix?', 'The predictive covariance Σ(1 + 1/T) is a scalar multiple of Σ', 'The posterior mean shrinks each expected return toward zero equally', 'Expected utility depends only on the mean, which the prior leaves alone', 'With a flat prior the posterior mean equals the sample mean, and the predictive covariance adds Σ/T to Σ, so the predictive weights Σ⁻¹μ̂/(γ(1 + 1/T)) are the plug-in weights times one number. The posterior mean is not shrunk under a flat prior. Expected utility depends on the predictive variance too, and it is the variance that changes here.'),
            ("A desk's prior for a fund's mean monthly excess return is 0.5%, worth κ0 = 36 months. Its 12-month sample mean is 2.0%. With a known variance and the conjugate normal prior, what is the posterior mean?", '0.875%', '1.625%', '1.250%', "The posterior mean is (κ0 μ0 + T μ̂)/(κ0 + T) = (36 × 0.5 + 12 × 2.0)/48 = 42/48 = 0.875%. The figure 1.625% swaps the weights, giving the 12 months of data the prior's 36. The figure 1.250% is the simple average of the two means, which treats a 36-month prior and 12 months of data as equally informative."),
        ],
        "references": [
            ('Klein & Bawa 1976 · The effect of estimation risk on optimal portfolio choice', 'https://doi.org/10.1016/0304-405X(76)90004-0'),
            ('Kan & Zhou 2007 · Optimal portfolio choice with parameter uncertainty', 'https://doi.org/10.1017/S0022109000004129'),
            ('Avramov & Zhou 2010 · Bayesian portfolio analysis', 'https://doi.org/10.1146/annurev-financial-120209-133947'),
            ('Kandel & Stambaugh 1996 · On the predictability of stock returns: an asset-allocation perspective', 'https://doi.org/10.1111/j.1540-6261.1996.tb02689.x'),
        ],
        "terms": [
            ('Predictive distribution of returns', "The distribution of next period's returns averaged over the posterior of their parameters; deciding under it accounts for estimation risk instead of treating estimates as known."),
            ('Estimation risk', 'The loss in expected utility caused by choosing weights from estimated rather than true parameters; with a known covariance it is N/(2γT) for plug-in mean–variance weights.'),
            ('Prior–data conflict', 'Disagreement between the prior and the data larger than both uncertainties allow; when the data are weak, its absence is no evidence that the prior is right.'),
        ],
    },
    {
        "id": '36.8',
        "part": 2,
        "title": 'Dynamic linear models: online updating, discounting and model averaging',
        "objective": 'Run a dynamic linear model that learns its observation variance online, replace the state variance by a discount factor, and compare discounts by one-step predictive likelihood without looking ahead.',
        "principle": r"""Lesson 3.38 ran the Kalman filter for a time-varying beta with the two variances fixed by the analyst or estimated by maximum likelihood on the full sample. Bayesian dynamic linear models (DLMs), as developed by West and Harrison, change three things. The observation variance is learned online with a conjugate prior, so forecasts are Student-t. The state variance is replaced by a **discount factor**. And competing models are compared, or averaged, by their one-step predictive densities, which are available in real time.

**The local-level model with unknown variance.** The observation is $y_t=\theta_t+\nu_t$ with $\nu_t\sim N(0,V)$, and the level follows a random walk. Write $\phi=1/V$. At time $t-1$ the posterior is conjugate: $\phi\sim\text{Gamma}(n_{t-1}/2,\ n_{t-1}S_{t-1}/2)$, where $S_{t-1}$ is a point estimate of $V$ and $n_{t-1}$ its degrees of freedom, and given $\phi$ the level is normal with mean $m_{t-1}$. Integrating $\phi$ out, the level is Student-t with $n_{t-1}$ degrees of freedom, location $m_{t-1}$ and scale $\sqrt{C_{t-1}}$. One period then runs:
$$R_t=\frac{C_{t-1}}{\delta},\quad f_t=m_{t-1},\quad Q_t=R_t+S_{t-1},\quad y_t\mid D_{t-1}\sim T_{n_{t-1}}\big(f_t,\ Q_t\big),$$
$$e_t=y_t-f_t,\quad A_t=\frac{R_t}{Q_t},\quad n_t=n_{t-1}+1,\quad S_t=S_{t-1}+\frac{S_{t-1}}{n_t}\Big(\frac{e_t^2}{Q_t}-1\Big),\quad m_t=m_{t-1}+A_te_t,\quad C_t=\frac{S_t}{S_{t-1}}\big(R_t-A_t^2Q_t\big).$$
Here $D_{t-1}$ is the information up to $t-1$. The variance estimate moves up when the standardized squared forecast error $e_t^2/Q_t$ exceeds 1 and down when it falls short, and its weight shrinks like $1/n_t$. The forecast is Student-t because $V$ is unknown: heavy-tailed while $n$ is small, close to normal later. With $n_0=1$ the first forecast is Cauchy, so it has a scale but no finite variance.

**Discounting instead of a state variance.** Rather than choosing a state variance, set $R_t=C_{t-1}/\delta$ with $0<\delta\le1$: each period the level's precision is multiplied by $\delta$, so old information fades geometrically. With $\delta=1$ the level is constant and $m_t$ is a running mean that counts the prior mean $m_0$ as one observation, because $C_0/S_0=1$. For $\delta<1$ and a known variance, the adaptive coefficient $A_t$ converges to $1-\delta$, so in the long run the update is an exponentially weighted moving average with weight $1-\delta$ on the newest observation. A discount is easier to elicit than a variance, because it is unit-free.

**Predictive likelihood as the score.** The joint density of the data factorizes into one-step forecasts, $p(y_1,\dots,y_T)=\prod_tp(y_t\mid D_{t-1})$, so the cumulative log predictive density is the model's log marginal likelihood, accumulated in time order without ever using a future observation. For candidate discounts $\delta_k$ with prior weights $p(\delta_k)$,
$$p(\delta_k\mid D_t)\propto p(\delta_k)\exp\Big(\sum_{s\le t}\log p(y_s\mid D_{s-1},\delta_k)\Big).$$
Raftery, Kárný and Ettler (2010) add a forgetting factor to these model weights (dynamic model averaging), so that the weights can move quickly after a change instead of being anchored by a long history. The Student-t density needs $r_\nu=\Gamma\big(\frac{\nu+1}{2}\big)/\Gamma\big(\frac{\nu}{2}\big)$; for integer $\nu$, $r_1=1/\sqrt\pi$ and $r_{\nu+1}=(\nu/2)/r_\nu$, from $\Gamma(x+1)=x\,\Gamma(x)$.

**Smoothing and sampling the path.** The filter gives the level at each date given data up to that date. The whole path given all data is drawn by forward filtering, backward sampling (Carter and Kohn 1994; Frühwirth-Schnatter 1994): run the filter forward, draw the last state, then step backward, drawing each state given the next one and the filtered moments. Inside a Gibbs sampler (Lesson 36.2) this updates all states at once, which mixes far better than updating them one at a time.""",
        "case": r"""The desk tracks a fictional monthly spread, in percentage points, between a rupiah money-market fund's yield and its reference rate. After a policy change the spread jumps: the ten observations are 0.5, 0.8, 0.2, 0.6, 0.4, 3.1, 2.7, 3.3, 2.9 and 3.2. The prior is $m_0=0$, $C_0=1$, $n_0=1$ and $S_0=1$, and three discounts compete: 1.0, 0.9 and 0.7.

**Step 1: the first forecast.** With one degree of freedom the first predictive is Cauchy, centred at 0 with scale $\sqrt{C_0/\delta+S_0}$, which is 1.4142 for $\delta=1$. Its variance is infinite, so only its scale is reported.

**Step 2: cumulative log predictive densities.** Over the ten months the totals are −20.125 for $\delta=1.0$, −19.207 for 0.9 and −17.226 for 0.7. The jump month alone scores −6.204, −6.079 and −5.709: all three models are surprised, and the static model most.

**Step 3: what each model believes at the end.**
- **Discount 1.0:** final level 1.6091, variance estimate $S=1.8554$, next-month predictive scale 1.4227.
- **Discount 0.9:** level 1.9927, $S=1.4894$, scale 1.3155.
- **Discount 0.7:** level 2.6743, $S=0.8843$, scale 1.1274.

The static model averages the old and new regimes and explains the jump as noise, so its variance estimate is the largest. The fast-forgetting model tracks the new level, near 3, and keeps a smaller variance.

**Step 4: model probabilities over time.** With equal prior weights, the probabilities after five months are 0.384, 0.352 and 0.264 for discounts 1.0, 0.9 and 0.7, so the calm months favour the static model. After ten months they are 0.046, 0.116 and 0.838: the break has moved the evidence to fast forgetting.

**Evidence.** A synthetic experiment: the spread series is fictional, built with one deliberate break, and every figure follows from the conjugate recursions.""",
        "workflow": r"""**Tools.** The discount DLM is a dozen lines of numpy, as in the worksheet, with `scipy.stats.t.logpdf(y, df=n, loc=f, scale=np.sqrt(Q))` for the predictive density. The frequentist counterpart estimates fixed variances by maximum likelihood (statsmodels 0.14 or later):

```python
import numpy as np
import statsmodels.api as sm

y = np.array([0.5, 0.8, 0.2, 0.6, 0.4, 3.1, 2.7, 3.3, 2.9, 3.2])
res = sm.tsa.UnobservedComponents(y, level="llevel").fit(disp=False)
print(res.params)               # sigma2.irregular, sigma2.level
print(res.filtered_state[0])    # level using data up to each month
print(res.smoothed_state[0])    # level using all ten months
```

Its two variances are estimated from all ten months, including the months after the break, so even its filtered states use parameters fitted with hindsight. For a full Bayesian treatment with unknown variances, write the level as `pm.GaussianRandomWalk` in PyMC and sample it, or code forward filtering, backward sampling inside a Gibbs sampler.

**Diagnostics.**
- Plot the standardized forecast errors $e_t/\sqrt{Q_t}$. Under the model they behave like Student-t draws; a run of large errors of one sign signals a level shift the discount is too slow to absorb.
- Track the cumulative log predictive of each candidate discount over time, not only its final value, and record the date at which the ranking changes.
- Report forecast scales, not variances, while the degrees of freedom are small.
- West and Harrison also describe monitoring and intervention: when a forecast error is extreme, temporarily lower the discount, or widen $R_t$, instead of waiting for the filter to catch up.

**When the model fails.** The best discount depends on whether there was a break, and that is known only afterwards. On a calm series with the same first five months, 0.5, 0.8, 0.2, 0.6, 0.4, 0.9, 0.3, 0.7, 0.5 and 0.6, the ranking reverses: the cumulative log predictives are −6.456 for $\delta=1.0$, −6.582 for 0.9 and −7.179 for 0.7, and the model probabilities are 0.423 for the static model against 0.205 for fast forgetting. A desk that picks $\delta=0.7$ because it won on the break series over all ten months has used information from after the break. At month five, before the jump, the same data favoured $\delta=1.0$ (0.384 against 0.264). Fixing the discount on a full sample, or tuning variances by maximum likelihood on it, is look-ahead, and the backtest of the resulting filter will be too good. The honest alternatives are to carry the model probabilities forward in real time and average the forecasts with them, with a forgetting factor as in dynamic model averaging, or to fix the discount from a calibration period that ends before the evaluation period starts.

**What to report.** The prior $(m_0,C_0,n_0,S_0)$, the candidate discounts and their prior weights, one-step forecasts with Student-t scales, the cumulative log predictive of each model through time, and the model probabilities at each decision date, computed only from data available on that date.""",
        "formula": 'R_t=\\frac{C_{t-1}}{\\delta},\\quad y_t\\mid D_{t-1}\\sim T_{n_{t-1}}\\big(m_{t-1},\\,R_t+S_{t-1}\\big),\\quad S_t=S_{t-1}+\\frac{S_{t-1}}{n_t}\\Big(\\frac{e_t^2}{Q_t}-1\\Big),\\qquad p(\\delta_k\\mid D_t)\\propto p(\\delta_k)\\prod_{s\\le t}p(y_s\\mid D_{s-1},\\delta_k)',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, pi

# Local-level DLM with unknown observation variance and a discount factor (West-Harrison).
# Prior: m0 = 0, C0 = 1, n0 = 1, S0 = 1. The discount delta sets R_t = C_{t-1} / delta.
def run_dlm(y, delta, upto):
    m = 0.0
    c = 1.0
    nu = 1.0
    s = 1.0
    r = 1 / sqrt(pi)   # Gamma((nu + 1)/2) / Gamma(nu/2) for nu = 1
    total = 0.0
    jump = 0.0
    for t in range(upto):
        big_r = c / delta
        f = m
        q = big_r + s
        e = y[t] - f
        # one-step predictive: Student-t, nu degrees of freedom, location f, scale sqrt(q)
        lp = log(r) - 0.5 * log(nu * pi) - 0.5 * (nu + 1) * log(1 + e * e / (nu * q)) - 0.5 * log(q)
        total += lp
        if t == 5:
            jump = lp
        a = big_r / q
        s_new = s + (s / (nu + 1)) * (e * e / q - 1)
        m = m + a * e
        c = (s_new / s) * (big_r - a * a * q)
        r = (nu / 2) / r   # Gamma ratio for nu + 1, from Gamma(x + 1) = x Gamma(x)
        nu = nu + 1
        s = s_new
    return [total, m, s, jump, c, nu]

def model_probs(a, b, c):
    top = max(a, max(b, c))
    wa = exp(a - top)
    wb = exp(b - top)
    wc = exp(c - top)
    return [wa / (wa + wb + wc), wb / (wa + wb + wc), wc / (wa + wb + wc)]

brk = [0.5, 0.8, 0.2, 0.6, 0.4, 3.1, 2.7, 3.3, 2.9, 3.2]
calm = [0.5, 0.8, 0.2, 0.6, 0.4, 0.9, 0.3, 0.7, 0.5, 0.6]

print("First predictive (Cauchy) scale, discount 1.0:", f"{sqrt(1.0 / 1.0 + 1.0):.4f}")
b1 = run_dlm(brk, 1.0, 10)
b9 = run_dlm(brk, 0.9, 10)
b7 = run_dlm(brk, 0.7, 10)
for item in [[1.0, b1], [0.9, b9], [0.7, b7]]:
    d = item[0]
    r = item[1]
    print(f"Break series, discount {d}: cumulative log predictive:", f"{r[0]:.3f}")
    print(f"Break series, discount {d}: log predictive of the jump month:", f"{r[3]:.3f}")
    print(f"Break series, discount {d}: final level estimate:", f"{r[1]:.4f}")
    print(f"Break series, discount {d}: final variance estimate S:", f"{r[2]:.4f}")
    print(f"Break series, discount {d}: next-month predictive scale:", f"{sqrt(r[4] / d + r[2]):.4f}")

e1 = run_dlm(brk, 1.0, 5)
e9 = run_dlm(brk, 0.9, 5)
e7 = run_dlm(brk, 0.7, 5)
p5 = model_probs(e1[0], e9[0], e7[0])
p10 = model_probs(b1[0], b9[0], b7[0])
print("After five months, P(discount 1.0):", f"{p5[0]:.3f}")
print("After five months, P(discount 0.9):", f"{p5[1]:.3f}")
print("After five months, P(discount 0.7):", f"{p5[2]:.3f}")
print("After ten months, P(discount 1.0):", f"{p10[0]:.3f}")
print("After ten months, P(discount 0.9):", f"{p10[1]:.3f}")
print("After ten months, P(discount 0.7):", f"{p10[2]:.3f}")

# Failure: the same comparison on a series without a break.
c1 = run_dlm(calm, 1.0, 10)
c9 = run_dlm(calm, 0.9, 10)
c7 = run_dlm(calm, 0.7, 10)
print("Calm series, discount 1.0: cumulative log predictive:", f"{c1[0]:.3f}")
print("Calm series, discount 0.9: cumulative log predictive:", f"{c9[0]:.3f}")
print("Calm series, discount 0.7: cumulative log predictive:", f"{c7[0]:.3f}")
pc = model_probs(c1[0], c9[0], c7[0])
print("Calm series, P(discount 1.0):", f"{pc[0]:.3f}")
print("Calm series, P(discount 0.7):", f"{pc[2]:.3f}")
""",
        "expected": None,
        "task": "Run the same three discounts (1.0, 0.9 and 0.7) and the same prior on a series with a smaller break: 0.5, 0.8, 0.2, 0.6, 0.4, 1.4, 1.2, 1.5, 1.1 and 1.3. Report each model's cumulative log predictive density, its log predictive for the sixth month, its final level and variance estimate, and the model probabilities after ten months with equal prior weights. Explain whether a desk watching in real time would have had good reason to switch to fast forgetting, and what that implies for choosing a discount.",
        "solution": 'The cumulative log predictives are −10.638 for δ = 1.0, −10.122 for 0.9 and −9.436 for 0.7, and the sixth month scores −1.933, −1.867 and −1.728. The final levels are 0.8182, 0.9454 and 1.1548 against a new level near 1.3, with variance estimates 0.3306, 0.2855 and 0.2145. The model probabilities after ten months are 0.167, 0.279 and 0.554. Fast forgetting still wins, but by much less than after the large break: over the ten months its likelihood ratio against the static model is e^(10.638 − 9.436) = 3.3, the net of a 0.376 log-point lead for the static model at month five and a 4.8-fold swing in favour of fast forgetting over the five months after the break. A desk watching in real time would see the probabilities move gradually and could not be confident of a break until several months after it. A discount chosen with hindsight would again look better than it was; the defensible procedure is to average the models with weights updated month by month, or to fix the candidate set and its prior weights before the evaluation period begins.',
        "questions": [
            ('In a discount DLM, the previous level variance is C = 0.20, the discount is δ = 0.8 and the variance estimate is S = 0.5. What is the adaptive coefficient A = R/Q for the next observation?', '0.333', '0.286', '0.250', 'R = C/δ = 0.20/0.8 = 0.25 and Q = R + S = 0.75, so A = 0.25/0.75 = 0.333. The figure 0.286 forgets the discount and uses 0.20/(0.20 + 0.5). The figure 0.250 is R itself, the prior variance of the level, not the share of the forecast error that the level absorbs.'),
            ('Why is the one-step forecast of a DLM with unknown observation variance Student-t rather than normal?', 'The unknown variance is integrated out under its gamma posterior', 'The level follows a random walk, which has heavy-tailed increments', 'The discount factor inflates the variance by a random amount each period', "Given the precision φ = 1/V, the forecast is normal; averaging a normal over a gamma distribution for its precision gives a Student-t with the gamma's degrees of freedom. The random-walk increments are normal in this model, so they do not create heavy tails. The discount factor inflates the level's variance by the fixed factor 1/δ, not by a random amount."),
            ('A Student-t density needs r_ν = Γ((ν + 1)/2)/Γ(ν/2). Using r_1 = 1/√π and r_(ν+1) = (ν/2)/r_ν, what is r_3 = Γ(2)/Γ(3/2)?', '1.1284', '0.8862', '0.5642', 'r_1 = 1/√π = 0.5642, r_2 = (1/2)/0.5642 = 0.8862 and r_3 = (2/2)/0.8862 = 1.1284, which equals Γ(2)/Γ(1.5) = 1/(0.5√π). The figure 0.8862 stops one step early at r_2, and 0.5642 is the starting value r_1.'),
            ('Two dynamic models have cumulative one-step log predictive densities of −50.0 and −52.3 over the same months, and equal prior probabilities. What is the posterior probability of the first model?', '0.909', '0.511', '0.995', 'Posterior odds equal the ratio of predictive likelihoods, exp(−50.0 + 52.3) = e^2.3 = 9.97, so the probability is 9.97/10.97 = 0.909. The figure 0.511 divides one log score by the sum of both, which has no probabilistic meaning. The figure 0.995 uses base-10 logarithms, 1/(1 + 10^−2.3), although log densities are natural logarithms.'),
        ],
        "references": [
            ('West & Harrison 1989 · Bayesian forecasting and dynamic models', 'https://doi.org/10.1007/978-1-4757-9365-9'),
            ('Carter & Kohn 1994 · On Gibbs sampling for state space models', 'https://doi.org/10.1093/biomet/81.3.541'),
            ('Frühwirth-Schnatter 1994 · Data augmentation and dynamic linear models', 'https://doi.org/10.1111/j.1467-9892.1994.tb00184.x'),
            ('Raftery, Kárný & Ettler 2010 · Online prediction under model uncertainty via dynamic model averaging', 'https://doi.org/10.1198/TECH.2009.08104'),
        ],
        "terms": [
            ('Discount factor', "In a dynamic linear model, the share of the state's precision carried from one period to the next. It replaces a state variance and makes old information fade geometrically."),
            ('One-step predictive density', "The density of the next observation given all data so far. Its running product over time is the model's marginal likelihood, computed without using future data."),
            ('Forward filtering, backward sampling', 'An algorithm that runs the Kalman filter forward and then draws the whole state path backward from its joint posterior, so that a Gibbs sampler can update all states at once.'),
        ],
    },
    {
        "id": '36.9',
        "part": 3,
        "title": 'Capstone: a Bayesian research report on a fund universe',
        "objective": 'Combine partial pooling, posterior probabilities, predictive checks, prior sensitivity and an estimation-risk-aware allocation into one reproducible Bayesian report on a fund universe, and show where it breaks.',
        "principle": r"""The capstone assembles the course into the report a fund-of-funds committee would read. Each piece comes from an earlier lesson: conjugate updating and predictive distributions (36.1), sampling and its diagnostics (36.2 and 36.3), partial pooling (36.4), shrinkage priors (36.5), predictive checks and model comparison (36.6), allocation under the predictive distribution (36.7) and updating as new data arrive (36.8). Gabry et al. (2019) illustrate much of the same sequence as a Bayesian workflow, with a visual check at each stage: prior predictive checks, MCMC diagnostics, posterior predictive checks and model comparison by LOO. The prior-sensitivity step below is standard practice added to it.

**The model.** Fund $j$ has an annual alpha estimate $\hat\alpha_j$ from a factor regression, with standard error $s_j=\omega_j/\sqrt{T_j}$, where $\omega_j$ is its residual volatility and $T_j$ its track record in years. The hierarchical model of Lesson 36.4 pools the true alphas, $\alpha_j\sim N(\mu,\tau^2)$, with a flat prior on $\mu$ and a stated prior on $\tau$. Jones and Shanken (2005) show why learning across funds matters for exactly this problem.

**Quantities the report needs.**
- **The posterior of the spread $\tau$**, on a grid, because its shape drives every pooled estimate.
- **Pooled alphas and their standard deviations**, averaged over $\tau$, with the group-mean term in the variance.
- **The probability that each alpha is positive**, $P(\alpha_j>0\mid\hat\alpha)=\sum_\tau p(\tau\mid\hat\alpha)\,\Phi\big(E[\alpha_j\mid\tau,\hat\alpha]/\text{sd}(\alpha_j\mid\tau,\hat\alpha)\big)$. Averaging over $\tau$ matters: $\Phi$ of the marginal mean over the marginal standard deviation is a different and wrong number, because the marginal posterior is a mixture, not a normal.
- **Checks**: posterior predictive tail probabilities for replicated estimates, $\hat\alpha_j^{\text{rep}}\mid\tau,\hat\alpha\sim N\big(E[\alpha_j\mid\tau,\hat\alpha],\ \operatorname{Var}(\alpha_j\mid\tau,\hat\alpha)+s_j^2\big)$, and the same predictive for a new member of the group, $N(\hat\mu,\ V_\mu+\tau^2+s_{\text{new}}^2)$, which asks whether a candidate fund looks like the others before it is pooled with them.
- **A prior-sensitivity row**: the same quantities under a second reasonable prior on $\tau$, here a half-Cauchy with scale 1, which Gelman (2006) discusses as an alternative to a uniform prior.

**An allocation that respects estimation risk.** Suppose each fund has unit beta to the benchmark, its residual returns are independent across funds, and the committee holds the rest of the portfolio in a passive core of directly held index constituents. The six active returns then have predictive mean $E[\alpha\mid\hat\alpha]$ and predictive covariance $\operatorname{diag}(\omega^2)+\operatorname{Cov}(\alpha\mid\hat\alpha)$, the second term being Lesson 36.7's parameter uncertainty. The pooled alphas are correlated a posteriori even though the residuals are not, because every alpha is pulled toward the same uncertain group mean: given $\tau$, $\operatorname{Cov}(\alpha_i,\alpha_j\mid\tau,\hat\alpha)=(V_i/\tau^2)(V_j/\tau^2)\,V_\mu$ for $i\ne j$, and averaging over $\tau$ adds the covariance of the conditional means. The weights solve
$$\max_{0\le w_j\le c}\ w^\top E[\alpha\mid\hat\alpha]-\frac{\gamma}{2}\,w^\top\big(\operatorname{diag}(\omega^2)+\operatorname{Cov}(\alpha\mid\hat\alpha)\big)\,w,$$
a convex quadratic with box constraints, which cyclic coordinate descent solves to any accuracy. Dropping the off-diagonal terms gives the separable rule $w_j=\min\{c,\max\{0,\,E[\alpha_j\mid\hat\alpha]/(\gamma(\omega_j^2+\operatorname{Var}(\alpha_j\mid\hat\alpha)))\}\}$, a convenient approximation whose error the worksheet reports. The cap $c=10\%$ of net asset value mirrors the single-issuer limit for Indonesian KIK mutual funds discussed in Lesson 36.7.""",
        "case": r"""The Cedar fund-of-funds reviews its six funds. The alpha estimates (%, annual) are 4.8, 3.1, 1.9, 0.6, −0.4 and −1.6 for Komodo, Banyan, Garuda, Merapi, Toba and Rinjani; their residual volatilities are 6.0, 3.0, 5.0, 3.0, 4.0 and 6.0, and all have four-year records except Merapi's nine years, which reproduces the standard errors of Lesson 36.4 (for Merapi, $3.0/\sqrt9=1.00$). The prior on $\tau$ is uniform on (0, 10) and the grid has 200 cells. Risk aversion is $\gamma=1$ with returns in percent, which is $\gamma=100$ on decimal returns, about 33 times the investor of Lesson 36.7: the committee penalizes active risk against its benchmark far more heavily than total risk. With $\gamma=3$ on decimal returns, the uncapped rule would put 163% of NAV in Komodo alone.

**Step 1: the spread.** The posterior mean of $\tau$ is 1.69 and $P(\tau<1)=0.389$, as in Lesson 36.4.

**Step 2: pooled alphas and the probability of skill.**
- **Komodo:** pooled alpha 2.12 (sd 1.83), $P(\alpha>0)=0.921$.
- **Banyan:** 2.08 (sd 1.26), 0.969.
- **Garuda:** 1.47 (sd 1.51), 0.863.
- **Merapi:** 0.90 (sd 0.88), 0.847.
- **Toba:** 0.70 (sd 1.40), 0.731.
- **Rinjani:** 0.62 (sd 1.75), 0.707.

Banyan has a slightly lower pooled alpha than Komodo but the higher probability of a positive alpha, because its standard error is half as large.

**Step 3: the allocation.** The posterior correlations between the pooled alphas run from 0.016 (Komodo and Rinjani) to 0.355 (Komodo and Banyan). Solving the capped problem with the full predictive covariance gives, in percent of NAV, 5.06 (Komodo), 10.00 (Banyan, 18.95 without the cap), 4.96 (Garuda), 8.71 (Merapi), 3.54 (Toba) and 1.37 (Rinjani), a total of 33.64; the passive core holds the rest. The separable approximation gives 5.39, 10.00, 5.38, 9.18, 3.92 and 1.60, a total of 35.47: it overweights every uncapped fund, because alphas that share an uncertain group mean diversify each other less than independent bets would. A plug-in rule that uses the raw estimates and ignores parameter uncertainty puts 10.00, 10.00, 7.60, 6.67, 0.00 and 0.00, a total of 34.27: it caps Komodo on the strength of one noisy estimate and drops Toba and Rinjani entirely.

**Step 4: checks.** The posterior predictive probability that a replicated Komodo estimate is at least 4.8 is 0.218, and that a replicated Rinjani estimate is at most −1.6 is 0.256: the model reproduces the extremes of the cross-section. A candidate seventh member with an estimate of −14 and standard error 0.5 would have a predictive probability of only 0.0007 under the six-fund group.

**Step 5: prior sensitivity.** Under a half-Cauchy(0, 1) prior on $\tau$, the posterior mean of $\tau$ falls to 0.83, pooling strengthens, and the pooled alphas of Komodo and Banyan become 1.60 and 1.68, while Rinjani's rises to 1.00. The order of the two leaders flips. The report must say that the data do not settle which of them is better.

**Evidence.** A calibrated model on fictional data: the estimates, volatilities and track records are invented but sized like real fund statistics, and every figure is an exact grid computation.""",
        "workflow": r"""**Tools.** The full report runs on your own computer: PyMC for the hierarchical model (non-centred, Lesson 36.3), ArviZ for diagnostics and PSIS-LOO, and numpy for the allocation. A skeleton (tested with PyMC 6.5 and ArviZ 1.4):

```python
import numpy as np
import pymc as pm
import arviz as az

alpha_hat = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6])
se = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0])
with pm.Model() as funds:
    mu = pm.Normal("mu", mu=0.0, sigma=100.0)
    tau = pm.Uniform("tau", lower=0.0, upper=10.0)
    z = pm.Normal("z", mu=0.0, sigma=1.0, shape=6)
    alpha = pm.Deterministic("alpha", mu + tau * z)
    pm.Normal("obs", mu=alpha, sigma=se, observed=alpha_hat)
    prior = pm.sample_prior_predictive(random_seed=36)
    idata = pm.sample(draws=4000, tune=2000, chains=4, target_accept=0.95, random_seed=36)
    pm.compute_log_likelihood(idata)
print(az.summary(idata, var_names=["mu", "tau", "alpha"]))     # r_hat, ess_bulk, ess_tail
print((idata.posterior["alpha"] > 0).mean(dim=("chain", "draw")).values)
print(az.loo(idata, pointwise=True))
```

Fit the half-Cauchy alternative by replacing the `tau` line with `pm.HalfCauchy("tau", beta=1.0)`, and fit the no-pooling and complete-pooling models for comparison. In a test run with seed 36, PSIS flagged one of the six funds with $\hat k$ above 0.7, and most funds sat close to the threshold, so the count changes with the seed: with a single estimate per fund, leaving that estimate out changes the fund's own posterior sharply. Refit the model without each fund in turn (exact leave-one-out, six fits) before reporting the comparison; ArviZ's `az.reloo` and `az.loo_kfold` automate such refits once the model is wrapped in a sampling wrapper.

**Diagnostics.** Report rank-normalized R-hat, bulk and tail ESS and the divergence count for every parameter block; the prior predictive spread of alphas next to what is plausible for the fund category; posterior predictive tail probabilities for the extreme funds and for any candidate member; and the decisions that change between the two priors.

**When the model fails.** Re-run the worksheet with the mislabelled capital-protected note of Lesson 36.4 (estimate −14, standard error 0.5) added to the group. The posterior mean of $\tau$ rises from 1.69 to 6.84, and the other six are barely shrunk, toward a lower centre: Komodo's pooled alpha becomes 3.75 instead of 2.12, and Rinjani's −1.51 instead of 0.62. The best funds look better and the worst look worse than under the exchangeable group. The allocation follows: Komodo's weight rises from 5.06% to 8.51%, Merapi's falls from 8.71% to 5.54%, Toba's goes to 0.00%, and the total in the six funds falls to 28.89%. One misfiled product, by a large margin the most precisely estimated, has rewritten the whole report. The new-member check of Step 4 would have caught it: under the six-fund posterior, an estimate of −14 has a predictive probability of 0.0007. Sampling diagnostics would not have caught it, because the sampler can fit a wrong model perfectly well. The report should run membership checks before pooling and state which funds were excluded and why.

**What to report.** Question, data sources and dates, and the evidence type; the model and priors with a prior predictive check; computational diagnostics; pooled, unpooled and completely pooled alphas with standard deviations and probabilities of a positive alpha; posterior predictive checks; LOO with Pareto $\hat k$; the prior-sensitivity row; the allocation with its assumptions and caps; the failure analysis; seeds and library versions. A pooled alpha is a statement about the past under a model, not a forecast or a recommendation.""",
        "formula": 'P(\\alpha_j>0\\mid\\hat\\alpha)=\\sum_\\tau p(\\tau\\mid\\hat\\alpha)\\,\\Phi\\Big(\\frac{E[\\alpha_j\\mid\\tau,\\hat\\alpha]}{\\text{sd}(\\alpha_j\\mid\\tau,\\hat\\alpha)}\\Big),\\qquad w=\\arg\\max_{0\\le w_j\\le c}\\ w^\\top E[\\alpha\\mid\\hat\\alpha]-\\frac{\\gamma}{2}\\,w^\\top\\big(\\operatorname{diag}(\\omega^2)+\\operatorname{Cov}(\\alpha\\mid\\hat\\alpha)\\big)w',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp
import numpy as np

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

names = ["Komodo", "Banyan", "Garuda", "Merapi", "Toba", "Rinjani"]
alpha_hat = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6])   # annual alpha estimates, percent
se = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0])
omega = np.array([6.0, 3.0, 5.0, 3.0, 4.0, 6.0])          # residual volatility, percent a year
years = np.array([4.0, 4.0, 4.0, 9.0, 4.0, 4.0])          # track records: se = omega / sqrt(years)
idx6 = np.array(range(6))
print("Check se = omega / sqrt(years), Merapi:", f"{omega[3] / sqrt(years[3]):.2f}")

def hier(y, s, prior, full, cells):
    # Grid posterior for tau on (0, 10); prior 0 = uniform, 1 = half-Cauchy(0, 1).
    # Also accumulates E[alpha alpha'] for the first six funds: given tau, alphas share mu, so
    # Cov(alpha_i, alpha_j | tau) = delta_ij V_i + (V_i / tau^2)(V_j / tau^2) V_mu.
    s2 = s * s
    nf = len(y)
    h = 10.0 / cells
    wsum = 0.0
    tsum = 0.0
    below1 = 0.0
    m1 = y * 0.0
    m2 = y * 0.0
    p0 = idx6 * 0.0
    top = 0.0
    bottom = 0.0
    newf = 0.0
    dg = idx6 * 0.0
    r0 = idx6 * 0.0
    r1 = idx6 * 0.0
    r2 = idx6 * 0.0
    r3 = idx6 * 0.0
    r4 = idx6 * 0.0
    r5 = idx6 * 0.0
    for k in range(cells):
        t = (k + 0.5) * h
        w = 1 / (s2 + t * t)
        v_mu = 1 / sum(w)
        mu_hat = sum(w * y) * v_mu
        prod = 1.0
        for j in range(nf):
            prod = prod * (s2[j] + t * t)
        lp = 0.5 * log(v_mu) - 0.5 * log(prod) - 0.5 * sum(w * (y - mu_hat) * (y - mu_hat))
        if prior == 1:
            lp = lp - log(1 + t * t)
        wt = exp(lp)
        vj = 1 / (1 / s2 + 1 / (t * t))
        th = (y / s2 + mu_hat / (t * t)) * vj
        var = vj + (vj / (t * t)) * (vj / (t * t)) * v_mu
        wsum += wt
        tsum += wt * t
        if t < 1:
            below1 += wt
        m1 = m1 + th * wt
        m2 = m2 + (var + th * th) * wt
        if full >= 1:
            c6 = np.array((vj / (t * t))[0:6]) * sqrt(v_mu)
            t6 = np.array(th[0:6])
            dg = dg + np.array(vj[0:6]) * wt
            cw = c6 * wt
            tw = t6 * wt
            r0 = r0 + cw * c6[0] + tw * t6[0]
            r1 = r1 + cw * c6[1] + tw * t6[1]
            r2 = r2 + cw * c6[2] + tw * t6[2]
            r3 = r3 + cw * c6[3] + tw * t6[3]
            r4 = r4 + cw * c6[4] + tw * t6[4]
            r5 = r5 + cw * c6[5] + tw * t6[5]
        if full == 2:
            pz = np.array([phi(th[0] / sqrt(var[0])), phi(th[1] / sqrt(var[1])), phi(th[2] / sqrt(var[2])),
                           phi(th[3] / sqrt(var[3])), phi(th[4] / sqrt(var[4])), phi(th[5] / sqrt(var[5]))])
            p0 = p0 + pz * wt
            # posterior predictive for a replicated estimate: N(th_j, var_j + s_j^2)
            top += wt * (1 - phi((4.8 - th[0]) / sqrt(var[0] + s2[0])))
            bottom += wt * phi((-1.6 - th[5]) / sqrt(var[5] + s2[5]))
            # a new member with standard error 0.5: N(mu_hat, V_mu + tau^2 + 0.25)
            newf += wt * phi((-14.0 - mu_hat) / sqrt(v_mu + t * t + 0.25))
    mean = m1 / wsum
    sd = np.sqrt(m2 / wsum - mean * mean)
    rows = [r0 / wsum, r1 / wsum, r2 / wsum, r3 / wsum, r4 / wsum, r5 / wsum]
    return [tsum / wsum, below1 / wsum, mean, sd, p0 / wsum, top / wsum, bottom / wsum, newf / wsum, rows, dg / wsum]

def covariance(r):
    # posterior covariance rows of the six alphas: E[alpha alpha'] - mean mean'
    m6 = np.array(r[2][0:6])
    out = [idx6 * 0.0, idx6 * 0.0, idx6 * 0.0, idx6 * 0.0, idx6 * 0.0, idx6 * 0.0]
    c0 = r[8][0] + np.where(idx6 == 0, r[9][0], 0.0) - m6 * m6[0]
    c1 = r[8][1] + np.where(idx6 == 1, r[9][1], 0.0) - m6 * m6[1]
    c2 = r[8][2] + np.where(idx6 == 2, r[9][2], 0.0) - m6 * m6[2]
    c3 = r[8][3] + np.where(idx6 == 3, r[9][3], 0.0) - m6 * m6[3]
    c4 = r[8][4] + np.where(idx6 == 4, r[9][4], 0.0) - m6 * m6[4]
    c5 = r[8][5] + np.where(idx6 == 5, r[9][5], 0.0) - m6 * m6[5]
    return [c0, c1, c2, c3, c4, c5]

def solve_capped(m6, cov, cap):
    # maximize w'm - 0.5 w'(diag(omega^2) + Cov) w with 0 <= w <= cap (gamma = 1, percent units),
    # by cyclic coordinate descent, which is exact for a box-constrained convex quadratic.
    srow = [cov[0] + np.where(idx6 == 0, omega[0] * omega[0], 0.0), cov[1] + np.where(idx6 == 1, omega[1] * omega[1], 0.0),
            cov[2] + np.where(idx6 == 2, omega[2] * omega[2], 0.0), cov[3] + np.where(idx6 == 3, omega[3] * omega[3], 0.0),
            cov[4] + np.where(idx6 == 4, omega[4] * omega[4], 0.0), cov[5] + np.where(idx6 == 5, omega[5] * omega[5], 0.0)]
    w = idx6 * 0.0
    for sweep in range(30):
        for i in range(6):
            row = srow[i]
            rest = sum(row * w) - row[i] * w[i]
            new = (m6[i] - rest) / row[i]
            if new < 0:
                new = 0.0
            if new > cap:
                new = cap
            w = np.where(idx6 == i, new, w)
    return w

r = hier(alpha_hat, se, 0, 2, 200)
rp = r
print("Posterior mean of tau:", f"{r[0]:.2f}")
print("P(tau < 1):", f"{r[1]:.3f}")
cov = covariance(r)
print("Posterior correlation, Komodo and Banyan alphas:", f"{cov[0][1] / sqrt(cov[0][0] * cov[1][1]):.3f}")
print("Posterior correlation, Komodo and Rinjani alphas:", f"{cov[0][5] / sqrt(cov[0][0] * cov[5][5]):.3f}")
m6 = r[2]
wq = solve_capped(m6, cov, 0.10)
wsep = m6 / (omega * omega + r[3] * r[3])
wsep = np.where(wsep < 0, 0.0, wsep)
wsep = np.where(wsep > 0.10, 0.10, wsep)
wplug = alpha_hat / (omega * omega)
wplug = np.where(wplug < 0, 0.0, wplug)
wplug = np.where(wplug > 0.10, 0.10, wplug)
for j in range(6):
    print(f"{names[j]} pooled alpha:", f"{r[2][j]:.2f}")
    print(f"{names[j]} posterior sd:", f"{r[3][j]:.2f}")
    print(f"{names[j]} P(alpha > 0):", f"{rp[4][j]:.3f}")
    print(f"{names[j]} weight, predictive, percent of NAV:", f"{wq[j] * 100:.2f}")
    print(f"{names[j]} weight, separable approximation, percent:", f"{wsep[j] * 100:.2f}")
    print(f"{names[j]} weight, plug-in, percent of NAV:", f"{wplug[j] * 100:.2f}")
wu = solve_capped(m6, cov, 1.0)
print("Banyan weight without the cap, percent:", f"{wu[1] * 100:.2f}")
# Unconstrained weights scale with 1/gamma: gamma = 3 on decimal returns is 0.03 per percent.
print("Komodo weight with no cap at gamma = 3 on decimal returns, percent:", f"{wu[0] * 100 / 0.03:.0f}")
print("Total in the six funds, predictive, percent:", f"{sum(wq) * 100:.2f}")
print("Total in the six funds, separable approximation, percent:", f"{sum(wsep) * 100:.2f}")
print("Total in the six funds, plug-in, percent:", f"{sum(wplug) * 100:.2f}")
print("PPC: P(replicated Komodo estimate >= 4.8):", f"{rp[5]:.3f}")
print("PPC: P(replicated Rinjani estimate <= -1.6):", f"{rp[6]:.3f}")
print("New member check: P(estimate <= -14 | six funds):", f"{rp[7]:.4f}")

hc = hier(alpha_hat, se, 1, 0, 100)
print("Half-Cauchy prior: posterior mean of tau:", f"{hc[0]:.2f}")
print("Half-Cauchy prior: Komodo pooled alpha:", f"{hc[2][0]:.2f}")
print("Half-Cauchy prior: Banyan pooled alpha:", f"{hc[2][1]:.2f}")
print("Half-Cauchy prior: Rinjani pooled alpha:", f"{hc[2][5]:.2f}")

# Failure: the mislabelled product joins the group.
y7 = np.array([4.8, 3.1, 1.9, 0.6, -0.4, -1.6, -14.0])
s7 = np.array([3.0, 1.5, 2.5, 1.0, 2.0, 3.0, 0.5])
f = hier(y7, s7, 0, 1, 100)
print("With the outlier: posterior mean of tau:", f"{f[0]:.2f}")
print("With the outlier: Komodo pooled alpha:", f"{f[2][0]:.2f}")
print("With the outlier: Rinjani pooled alpha:", f"{f[2][5]:.2f}")
wf = solve_capped(np.array(f[2][0:6]), covariance(f), 0.10)
print("With the outlier: Komodo weight, percent:", f"{wf[0] * 100:.2f}")
print("With the outlier: Merapi weight, percent:", f"{wf[3] * 100:.2f}")
print("With the outlier: Toba weight, percent:", f"{wf[4] * 100:.2f}")
print("With the outlier: total in the six funds, percent:", f"{sum(wf) * 100:.2f}")
""",
        "expected": None,
        "task": r"""Build the Bayesian fund report on your own computer with PyMC (or Stan) and ArviZ, for a fund panel whose returns you cite with source and dates, or for a synthetic panel from a generator you document with its seed. Start with the worksheet: Komodo's record lengthens to nine years, so its standard error falls to 2.0, and its revised alpha estimate is 3.6. Recompute the posterior mean of τ and P(τ < 1), the six pooled alphas with standard deviations and probabilities of a positive alpha, the capped predictive allocation, the posterior predictive probability that a replicated Komodo estimate is at least 3.6, and the half-Cauchy sensitivity row; say what changed and why. Then build the full report and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or output.

1. **Question, data and evidence.** The question, the funds, the factor model behind each alpha, the data sources and dates, and the evidence type (historical, synthetic or calibrated) are stated.
2. **Priors.** Each prior is justified, and a prior predictive check shows that the implied spread of true alphas is plausible for the fund category.
3. **Computation.** Rank-normalized R-hat, bulk-ESS, tail-ESS and the divergence count are reported for every parameter block, with the parameterization and the seeds.
4. **Pooling.** Partial pooling is compared with no pooling and complete pooling for every fund, and the funds that move most are explained by their standard errors.
5. **Posterior predictive checks.** At least one check targets a tail statistic, such as the most extreme fund or a candidate member, and its tail probability is reported.
6. **Model comparison.** PSIS-LOO, or a chronological equivalent for time-ordered data, is reported with the Pareto k̂ values and the standard error of every difference.
7. **Sensitivity.** Results under at least two priors on τ are shown, and every decision that changes (a ranking, a sign, a weight at its cap) is named.
8. **Failure analysis and reproducibility.** A failure section shows one way the model breaks with numbers, seeds and library versions are recorded, and no claim of skill goes beyond the posterior.""",
        "solution": "With Komodo at 3.6 ± 2.0 the posterior mean of τ falls slightly to 1.59 and P(τ < 1) rises to 0.406, because the cross-section is now less dispersed. The pooled alphas are Komodo 2.10 (sd 1.43), Banyan 2.09 (1.22), Garuda 1.50 (1.46), Merapi 0.94 (0.88), Toba 0.77 (1.38) and Rinjani 0.71 (1.71), and the probabilities of a positive alpha are 0.955, 0.973, 0.874, 0.858, 0.750 and 0.729. Komodo's pooled alpha barely moves, because its lower estimate is offset by a precision that lets it keep more of that estimate, but its posterior sd falls from 1.83 to 1.43 and its probability of a positive alpha rises from 0.921 to 0.955. With the full predictive covariance the capped weights are 5.25, 10.00 (Banyan, 19.29 without the cap), 5.14, 9.15, 3.92 and 1.58 percent of NAV, a total of 35.03. The predictive probability that a replicated Komodo estimate is at least 3.6 is 0.265, so the model reproduces it. Under the half-Cauchy(0, 1) prior, τ has posterior mean 0.81 and Komodo and Banyan are pooled to 1.70 and 1.73: the leaders' order still depends on the prior. A full-marks submission contains a data file with provenance, a notebook with the prior predictive check, the diagnostics table, the three pooling regimes side by side, the predictive checks, the LOO table with k̂ values, the two-prior comparison with the changed decisions named, the allocation with its caps and assumptions, and a failure section such as the mislabelled-member rerun. It records seeds and versions and states that pooled alphas describe past performance under a model and are not investment advice.",
        "questions": [
            ("On a two-point grid for τ, the posterior weights are 0.6 and 0.4. Given the first value a fund's alpha is N(1.0, 1.0²); given the second it is N(2.0, 2.0²). What is the posterior probability that the alpha is positive?", '0.841', '0.815', '0.919', 'Average the conditional probabilities: 0.6 × Φ(1.0/1.0) + 0.4 × Φ(2.0/2.0) = Φ(1) = 0.841. The figure 0.815 applies Φ to the marginal mean 1.4 over the marginal sd 1.562, treating a mixture as if it were normal. The figure 0.919 is Φ(1.4), which uses the marginal mean but ignores the posterior spread altogether.'),
            ("A fund's pooled alpha is 1.5% a year with posterior sd 1.0%, its residual volatility is 4.0%, γ = 1 in percent units and the cap is 10% of NAV. Treating the fund on its own, ignoring the posterior correlation of its alpha with other funds' alphas, what weight does the predictive rule give?", '8.82%', '9.38%', '10.00%', 'The predictive variance adds parameter uncertainty to residual risk: 4.0² + 1.0² = 17, so the weight is 1.5/17 = 8.82%, below the cap. The figure 9.38% uses 1.5/16 and ignores the posterior variance of alpha. The figure 10.00% is the cap, which binds only when the unconstrained weight exceeds it. Inside a portfolio of pooled funds, positive posterior correlation with the other alphas would lower the weight a little further.'),
            ('A hierarchical fund model shows R-hat of 1.00 and no divergences. A candidate new fund with an estimate of −14% and standard error 0.5 has a posterior predictive probability of 0.0007 under the existing group. What should the analyst do?', "Check the fund's classification before pooling it with the group", 'Pool it, since the sampling diagnostics show the fit has converged', 'Replace the prior on τ, since the tail value shows the prior is wrong', "A predictive probability of 0.0007 says the candidate does not look like a member of the group, which is a question about exchangeability, so its classification must be checked before it is pooled. Sampling diagnostics measure whether the sampler explored the model's posterior, not whether the model fits. The prior on τ concerns the spread among members; it does not make a non-member exchangeable."),
            ("Under a uniform prior on the group spread, fund A's pooled alpha (2.12) exceeds fund B's (2.08); under a half-Cauchy(0, 1) prior, A's is 1.60 and B's is 1.68. What should the report conclude about A and B?", 'Their ranking depends on the prior and is not settled by the data', 'B ranks higher, since the half-Cauchy prior is a recommended default', 'A ranks higher, since the uniform prior is the less informative one', 'When a reasonable change of prior reverses a ranking, the data do not discriminate between the two funds, and the report must say so instead of choosing the prior that gives the preferred answer. A recommended default does not make a conclusion data-driven. A uniform prior on a bounded range is not uninformative either: its bound and shape are choices.'),
        ],
        "references": [
            ('Gabry et al. 2019 · Visualization in Bayesian workflow', 'https://doi.org/10.1111/rssa.12378'),
            ('Jones & Shanken 2005 · Mutual fund performance with learning across funds', 'https://doi.org/10.1016/j.jfineco.2004.08.009'),
            ('Vehtari, Gelman & Gabry 2017 · Practical Bayesian model evaluation using leave-one-out cross-validation and WAIC', 'https://doi.org/10.1007/s11222-016-9696-4'),
            ('PyMC developers · PyMC: probabilistic programming in Python (documentation)', 'https://www.pymc.io/'),
        ],
        "terms": [
            ('Bayesian workflow', 'The iterative sequence of prior checks, fitting, computational diagnostics, posterior predictive checks, model comparison and sensitivity analysis that turns a fitted model into a defensible result.'),
            ('Prior sensitivity analysis', 'Refitting a model under alternative reasonable priors and reporting which conclusions change. A conclusion that flips between them is not settled by the data.'),
            ('Probability of positive alpha', "The posterior probability that a fund's true alpha exceeds zero, averaged over the uncertainty in the group spread. It describes past performance under the model and is not a forecast of returns."),
        ],
    },
]

APPLICATIONS = [
    ('36.1', 'calibration', 'A default probability is a probability forecast, and calibration asks whether such forecasts match observed frequencies. For a zero-default book the forecast rests mostly on the prior and the independence assumption, so the threshold decision it feeds needs both stated.', 'A fictional desk monitors 120 counterparties and saw no defaults last year. Under a uniform prior, compute the posterior mean, the 95% upper bound and the predictive probability of at least one default among 120 counterparties next year, and compare that probability with the plug-in value.', 'The posterior is Beta(1, 121): its mean is 1/122 = 0.820% and its bound 1 − 0.05^(1/121) = 2.445%. The predictive probability of at least one default is 1 − 121/241 = 0.4979, against 1 − (121/122)^120 = 0.6276 at the plug-in mean, so a decision rule set on the plug-in value would overstate the chance of a year with a default. The limitation: calibration can only be checked across many books or years, and one clean year gives almost no evidence on whether the forecast was well calibrated.'),
    ('36.2', 'model_release', 'A saved model has to reproduce its training-time behavior, and an MCMC estimate depends on the seed, the sampler settings and the library versions as well as on the data. A posterior that cannot be regenerated cannot be audited.', "A fictional research note reports a posterior mean beta of 1.020 from 4,000 draws with an effective sample size of 400 and a posterior standard deviation of 0.40. A reviewer reruns the model with another seed and gets 1.070. Compute each run's MCSE and the standard error of the difference, and decide whether the gap is consistent with simulation noise.", "Each run has MCSE 0.40/√400 = 0.020, so the difference of two independent runs has standard error 0.020 × √2 = 0.028. The gap of 0.050 is 1.77 standard errors, consistent with simulation noise at the 5% level, although large enough to justify a longer run before publishing three decimals. The limitation: the MCSE is valid only if the chain mixes, and a chain stuck in one mode reports a small MCSE, as the two-mode example's 0.066 showed, so the release must record seeds, settings and versions and run several chains from dispersed starts."),
    ('36.3', 'ml_pipeline', "A stock-ranking model has to survive next month's data. A sampler that passed its diagnostics on last month's data can fail when new data change the posterior's geometry, so the diagnostics belong in the pipeline and must be recomputed at every refit.", 'A fictional team refits a hierarchical model of 50 stock betas every month. Last month the run had 0 divergences and a largest R-hat of 1.004. This month five newly listed stocks with six months of data each were added, and the run shows 120 divergences in 4,000 draws and a largest R-hat of 1.03. Compute the divergence rate, name the most plausible cause, and say what the pipeline should do.', "The divergence rate is 120/4,000 = 3.0%, and R-hat now exceeds 1.01, so the run fails both checks. The five new stocks' own returns barely constrain their betas, so in the centred form each of those betas is governed by the group scale and forms a funnel with it; the pipeline should block the release, refit in non-centred form and compare the old 50 betas before and after. The limitation: zero divergences after reparameterizing removes one known failure but does not prove the model right, and whether new listings are exchangeable with established stocks still needs its own check."),
    ('36.4', 'factors', "Fund alphas measured against published factor definitions are estimates with standard errors, and funds that share a benchmark and a strategy can learn from each other's estimates. Partial pooling makes that learning explicit and states how much of each alpha survives.", 'A fictional desk estimates three-factor alphas of 6.0, 2.0, 1.0 and −1.0 percent a year for four equity funds, with standard errors 4.0, 1.0, 1.5 and 2.0. Conditional on τ = 1.0, compute the group-mean estimate and the partially pooled alpha of the first fund, ignoring the uncertainty in the group mean.', "The weights 1/(s² + τ²) are 0.0588, 0.5000, 0.3077 and 0.2000, so the group-mean estimate is 1.4606/1.0665 = 1.370. The first fund's shrinkage factor is 16/17 = 0.941, so its pooled alpha is 0.059 × 6.0 + 0.941 × 1.370 = 1.642, down from 6.0. The limitation: the alphas depend on which factor model defines them, U.S. research factors are no substitute for a local market model, and conditioning on one value of τ understates the uncertainty that a full hierarchical posterior would carry."),
    ('36.5', 'ml_pipeline', "A shrinkage prior's scale is a hyperparameter like any other. Choosing it with the test months in view leaks the future into the model, so the scale has to be learned on training data only and then frozen.", 'A fictional team fits a horseshoe regression to 200 training months and must choose the global scale. The log marginal likelihoods on the training months are −310.4 for τ = 0.1, −308.9 for τ = 0.3 and −309.6 for τ = 1.0. Which τ does empirical Bayes choose, by how many log points does it beat the runner-up, and what must happen before the test months are scored?', 'Empirical Bayes chooses τ = 0.3, which beats τ = 1.0 by 0.7 log points, a likelihood ratio of about e^0.7 = 2.0, and τ = 0.1 by 1.5. The scale is then frozen with the rest of the pipeline, and only afterwards are the test months scored once. The limitation: a 0.7 log-point edge is weak evidence, so the forecast should be reported under both τ = 0.3 and τ = 1.0, and a scale learned from 200 months says nothing about whether the future has many small effects rather than a few large ones.'),
    ('36.6', 'calibration', "A model's predictive probabilities must be checked against outcomes before a decision threshold is set on them. A posterior predictive check does this for the tail of a return model, where risk decisions live.", 'A fictional risk model, fitted to 60 months, gives a posterior predictive probability of 0.0001 for a monthly loss at least as large as the worst month in the sample. If the model were right, how many such months would you expect in 60, what is the chance of seeing at least one, and what does the observed month imply?', "The expected count is 60 × 0.0001 = 0.006, and the chance of at least one is 1 − 0.9999^60 = 0.006, so a correctly specified model would almost never produce the month that was observed. The model's left tail is too thin, and any threshold set on its loss probabilities would be miscalibrated in exactly the region that matters. The limitation: the probability was computed after seeing the data, which makes it a diagnostic rather than a test, and one extreme month cannot tell a heavier-tailed distribution from a regime change."),
    ('36.7', 'fund_limits', "A Bayesian allocation can still produce weights that a regulated fund may not hold. OJK's rule for KIK mutual funds caps securities of one issuer at 10% of net asset value at any time, so the predictive optimum has to be solved with that constraint, not trimmed afterwards.", "A fictional Indonesian equity fund's predictive mean–variance solution, before constraints, puts 14% of NAV in issuer A, 12% in issuer B and 6% in issuer C, with the rest in a diversified basket. Which weights breach the single-issuer cap, how much NAV must move, and why is re-solving better than trimming?", 'Issuers A and B breach the 10% cap by 4 and 2 percentage points, so 6% of NAV must move; C at 6% is within the limit. Trimming A and B to 10% and parking 6% in cash ignores correlations, whereas re-solving the predictive problem with the cap as a constraint can shift weight to issuers or to the basket that hedge what was cut. The limitation: the cap applies at any time, so a weight set at 10% can drift above it as prices move, and the consolidated current regulation must be checked before relying on the limit.'),
    ('36.8', 'bi_rate', 'Bank Indonesia raised the BI-Rate by 25 basis points to 6.25% at its April 2024 meeting. A dated policy decision is a candidate break for any rupiah series, and one-step predictive scores measure in real time whether the data support a faster-adapting model after it.', 'A fictional desk tracks a rupiah deposit spread with two DLMs, discounts 1.0 and 0.8. Over the 24 months before the decision their cumulative log predictives are −30.2 and −31.0. In the three months after it, the monthly log predictives are −2.9, −2.4 and −2.2 for discount 1.0, and −2.1, −1.5 and −1.3 for discount 0.8. With equal prior weights, compute the probability of the faster model before and after the decision.', 'Before the decision the difference is −31.0 − (−30.2) = −0.8, so P(δ = 0.8) = 1/(1 + e^0.8) = 0.310. After three months the totals are −37.7 and −35.9, a difference of +1.8 in favour of the faster model, so P(δ = 0.8) = 1/(1 + e^−1.8) = 0.858. The limitation: three months of fictional data are thin evidence, a dated decision does not prove that this spread broke, other events may coincide, and the probabilities depend on which discounts were admitted as candidates.'),
    ('36.9', 'factors', "The report's alphas come from regressions on published factor definitions, so each pooled alpha and probability of skill is conditional on that factor model. Partial pooling sharpens the estimates; it cannot repair a factor model that misses a common exposure.", "A fictional desk summarizes the posterior of fund X's alpha on a three-point grid for τ (0.5, 1.5 and 3.0) with posterior weights 0.5, 0.3 and 0.2. Given each value of τ, the pooled alpha is 0.8, 1.6 and 2.6 percent, with conditional standard deviations 0.6, 1.0 and 1.5. Compute the posterior mean alpha and the probability that it is positive.", 'The posterior mean is 0.5 × 0.8 + 0.3 × 1.6 + 0.2 × 2.6 = 1.40%. The probability of a positive alpha averages the conditional probabilities: 0.5 × Φ(1.333) + 0.3 × Φ(1.6) + 0.2 × Φ(1.733) = 0.454 + 0.284 + 0.192 = 0.930. The limitation: both numbers are conditional on the factor model behind the alphas, U.S. research factors are not a substitute for a local market model, and a three-point grid is far too coarse for a real report.'),
]
