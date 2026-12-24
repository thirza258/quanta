"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 28.1-28.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_derivatives_risk.py."""

LESSONS = [
    {
        "id": '28.1',
        "part": 1,
        "title": 'Black–Scholes–Merton pricing, the Greeks and implied volatility',
        "objective": 'Derive the Black–Scholes–Merton price from a delta hedge, compute and check the five Greeks in stated units, and recover implied volatility from a quoted price.',
        "principle": r"""Lesson 2.34 priced options by simulation and benchmarked a call spread against a Black–Scholes formula it did not derive, and Lesson 2.26 asked stress tests to reprice options in full. This lesson derives that formula, turns its sensitivities into a risk report and inverts it for implied volatility. Every later lesson in this course speaks this language.

**The model and its assumptions.** The stock follows geometric Brownian motion, $dS_t=(\mu-q)S_t\,dt+\sigma S_t\,dW_t$, where $q$ is a continuous dividend yield paid to holders. The volatility $\sigma$ and the continuously compounded rate $r$ are constant and known. Trading is continuous, with no costs, no margin and no limits on short sales, and shares are infinitely divisible. None of these holds exactly; the course spends its later lessons on what breaks when each one fails.

**Replication.** Let $V(S,t)$ be the value of a European option. Hold the option and sell $\Delta$ shares. Itô's lemma gives $dV=(V_t+\tfrac12\sigma^2S^2V_{SS})\,dt+V_S\,dS$. The short shares lose $\Delta\,dS$ and owe the dividend $q\Delta S\,dt$. Choosing $\Delta=V_S$ cancels $dS$, the only random term, so the hedged position $\Pi=V-\Delta S$ is riskless over $dt$. To rule out arbitrage it must earn $r$, so $d\Pi=r\Pi\,dt$. Rearranging gives the pricing equation
$$V_t+\tfrac12\sigma^2S^2V_{SS}+(r-q)SV_S-rV=0.$$
The drift $\mu$ has disappeared. Two traders who disagree about the stock's expected return still agree on the option's price, because the price is the cost of running the hedge, not a forecast. The Feynman–Kac theorem writes the solution as a discounted expectation under the risk-neutral measure $\mathbb{Q}$, under which the stock grows at $r-q$:
$$V_0=e^{-rT}\,\mathbb{E}^{\mathbb{Q}}\big[\text{payoff}(S_T)\big],\qquad S_T=S_0\,e^{(r-q-\frac12\sigma^2)T+\sigma\sqrt{T}Z}.$$
This is the expectation that Lesson 2.34 simulated.

**The closed form.** For the call payoff $\max(S_T-K,0)$ the expectation splits into two lognormal integrals:
$$C=Se^{-qT}N(d_1)-Ke^{-rT}N(d_2),\qquad d_{1,2}=\frac{\ln(S/K)+(r-q\pm\tfrac12\sigma^2)T}{\sigma\sqrt{T}}.$$
The put is $P=Ke^{-rT}N(-d_2)-Se^{-qT}N(-d_1)$. Black and Scholes (1973) derived the no-dividend case, and Merton (1973) extended it, including to a continuous dividend yield. Here $N(d_2)$ is the risk-neutral probability that the call is exercised, and $Se^{-qT}N(d_1)$ is the present value of receiving the stock in those states.

**Put–call parity.** $C-P=Se^{-qT}-Ke^{-rT}$ needs no model at all. A long call and a short put pay $S_T-K$ in every state. That is a forward position, replicated statically by holding $e^{-qT}$ shares with dividends reinvested and borrowing $Ke^{-rT}$. A pricer that breaks parity has a bug. A market quote that breaks it after costs is stale, hard to borrow against, or an arbitrage.

**The Greeks.** Write $n(\cdot)$ for the standard normal density. The identity $Se^{-qT}n(d_1)=Ke^{-rT}n(d_2)$ keeps the derivatives short.
- **Delta:** $\Delta_C=e^{-qT}N(d_1)$ and $\Delta_P=\Delta_C-e^{-qT}$.
- **Gamma:** $\Gamma=e^{-qT}n(d_1)/(S\sigma\sqrt{T})$, the same for a call and a put.
- **Vega:** $\nu=Se^{-qT}n(d_1)\sqrt{T}$, also the same for both.
- **Theta,** $\partial V/\partial t$ per year: $\Theta_C=-\dfrac{Se^{-qT}n(d_1)\sigma}{2\sqrt{T}}-rKe^{-rT}N(d_2)+qSe^{-qT}N(d_1)$. For the put, flip the signs of the last two terms and use $N(-d_2)$ and $N(-d_1)$.
- **Rho:** $\rho_C=KTe^{-rT}N(d_2)$ and $\rho_P=-KTe^{-rT}N(-d_2)$.

These are derivatives per unit of $S$, per 1.00 of volatility, per year and per 1.00 of rate. Desks quote vega per volatility point (divide by 100), theta per calendar day (divide by 365) or per trading day (divide by 252), and rho per 1% of rate. State which.

**Theta pays for gamma.** Substitute the Greeks into the pricing equation: $\Theta+\tfrac12\sigma^2S^2\Gamma+(r-q)S\Delta-rV=0$ holds for every European option and every portfolio of them. With $r=q=0$ it reads $\Theta=-\tfrac12\sigma^2S^2\Gamma$. Over a short interval, a delta-hedged option earns about $\tfrac12\Gamma S^2\big[(\delta S/S)^2-\sigma^2\delta t\big]$, where $\delta S$ is the stock's move. A short-option book collects theta and wins when realized moves are smaller than $\sigma$ implies. When they are larger, it loses, and the loss grows with the square of the move. Lesson 28.8 adds this term up over a hedging horizon.

**Implied volatility.** Every input except $\sigma$ is observable, and the price rises strictly with $\sigma$ because vega is positive. A call quote strictly inside the no-arbitrage bounds $\max(Se^{-qT}-Ke^{-rT},0)<C<Se^{-qT}$ therefore maps to exactly one implied volatility $\sigma_{\text{imp}}$. Newton's update $\sigma_{n+1}=\sigma_n-\big(C(\sigma_n)-C_{\text{mkt}}\big)/\nu(\sigma_n)$ converges quadratically near the root. It fails where vega is tiny, deep in or out of the money or close to expiry, because a small price error then demands a huge step. Bisection on a bracket cannot fail; it is only slower. When implied volatility differs across strikes, the constant-$\sigma$ assumption is wrong somewhere; Lessons 28.3 and 28.4 model that smile.

**Evidence.** Theoretical model: every figure in the worked example is the Black–Scholes–Merton formula evaluated at fictional inputs, and the fat-tailed market in the workflow is a synthetic example constructed for illustration. Nothing here is estimated from market data.""",
        "case": r"""Cedar Capital's options desk marks a European call and put on its running underlying: $S=100$, strike $K=105$, $T=0.5$ years, $\sigma=20\%$, $r=3\%$ continuously compounded and no dividend yield.

**Step 1: the two standardized distances.** The log-moneyness is $\ln(100/105)=-0.048790$ and the drift term is $(0.03+0.02)\times0.5=0.025$. The volatility over the life is $\sigma\sqrt{T}=0.141421$, so $d_1=(-0.048790+0.025)/0.141421=-0.1682$ and $d_2=-0.1682-0.1414=-0.3096$. The normal probabilities are $N(d_1)=0.4332$ and $N(d_2)=0.3784$.

**Step 2: prices and parity.** The call is $C=100(0.4332)-105e^{-0.015}(0.3784)=4.178$, and the put is 7.615, both to three decimals. Parity requires $C-P=100-105e^{-0.015}=-3.4368$, and the two prices agree. In the worksheet the gap is below one part in a trillion, because parity is an identity and the two prices share one normal CDF.

**Step 3: the Greeks.**
- Call delta is 0.4332 and put delta is −0.5668; their difference is $e^{-qT}=1$.
- Gamma is 0.02781 per point of $S$.
- Vega is 0.2781 per volatility point.
- Call theta is −6.7369 per year, or −0.0185 per calendar day. Put theta is −3.6338 per year: the put loses less to time because the present value of the strike it may receive, $Ke^{-rT}$, rises as expiry approaches.
- Call rho is 0.1957 per 1% of rate, and put rho is −0.3215.

**Step 4: the pricing equation, term by term.** Theta is −6.7369. The gamma term $\tfrac12\sigma^2S^2\Gamma$ is 5.5626, the drift term $(r-q)S\Delta$ is 1.2996, and $rV$ is 0.1253. The sum $-6.7369+5.5626+1.2996-0.1253$ is 0.0000. Most of the time decay pays for gamma, as the Principle predicts.

**Step 5: implied volatility from a quote.** A broker quotes the call at 5.00, above the 4.178 model value. Newton's method from 20% goes to 22.9544% after one step and to 22.9447% after the second, where it stays. Repricing at 22.9447% returns 5.0000. A quote 0.82 above the model value is about three volatility points, because vega is 0.28 per point.

**Step 6: the Greeks as a risk report.** Suppose the desk has sold 10,000 of these calls. The book's delta is −4,332 shares, its gamma is −278 shares per point and its vega is −2,781 per volatility point. Compare the delta-gamma estimate with full repricing at the same volatility and time.
- **Spot falls 10 points:** full repricing gives a gain of 30,081, while delta-gamma estimates 29,414.
- **Spot rises 10 points:** full repricing gives a loss of 56,785, while delta-gamma estimates 57,227.

The loss on the rise is almost twice the gain on the equal fall: that asymmetry is short gamma. The quadratic estimate misses by about 2% even here, because gamma itself changes as $S$ moves. This is why Lesson 2.26 asked for full repricing in stress scenarios.""",
        "workflow": r"""**Tools.** In plain Python, `scipy.stats.norm.cdf` gives the normal CDF, and `scipy.optimize.brentq` solves for implied volatility on a bracket, which is safer than raw Newton:

```python
import numpy as np
from scipy.stats import norm
from scipy.optimize import brentq

def bsm_call(S, K, T, vol, r, q):
    d1 = (np.log(S / K) + (r - q + 0.5 * vol**2) * T) / (vol * np.sqrt(T))
    d2 = d1 - vol * np.sqrt(T)
    return S * np.exp(-q * T) * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)

iv = brentq(lambda v: bsm_call(100.0, 105.0, 0.5, v, 0.03, 0.0) - 5.00, 1e-4, 4.0)
print(bsm_call(100.0, 105.0, 0.5, 0.20, 0.03, 0.0), iv)   # 4.1783 0.229447
```

QuantLib carries dates, day counts and compounding as objects. Here the expiry is a date, so $T$ is 182/365 under Actual/365 Fixed rather than exactly 0.5, and the figures differ slightly from the example:

```python
import QuantLib as ql

today = ql.Date(9, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual365Fixed()
spot = ql.QuoteHandle(ql.SimpleQuote(100.0))
rates = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.03, dc))   # continuous by default
divs = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.0, dc))
vols = ql.BlackVolTermStructureHandle(ql.BlackConstantVol(today, ql.NullCalendar(), 0.20, dc))
process = ql.BlackScholesMertonProcess(spot, divs, rates, vols)

option = ql.EuropeanOption(ql.PlainVanillaPayoff(ql.Option.Call, 105.0),
                           ql.EuropeanExercise(ql.Date(9, 6, 2027)))
option.setPricingEngine(ql.AnalyticEuropeanEngine(process))
print(option.NPV(), option.delta(), option.gamma())
print(option.vega() / 100, option.thetaPerDay(), option.rho() / 100)
print(option.impliedVolatility(5.00, process))
```

**Diagnostics.**
- Check parity on every strike and expiry before using a chain. A parity break in your own pricer is a bug. In market quotes, it usually means stale prices, a wrong dividend or borrow-rate input, or American exercise.
- Check analytic Greeks against bump-and-reprice using central differences. Gamma needs a larger bump than delta, because a second difference divides rounding error by the bump squared.
- Check that the pricing-equation residual is zero to rounding at several spots. This catches sign and unit errors in theta.
- Before solving for implied volatility, test the quote against the bounds. After solving, reprice at the answer and check you recover the quote.

**Failure modes.**
- **Unit slips.** Vega per 1.00 is a hundred times vega per point. Theta per year is 365 times theta per calendar day. A 3% annually compounded rate is $\ln 1.03=2.956\%$ continuously compounded.
- **Discrete dividends.** A single stock pays discrete dividends, not a yield. A yield is a reasonable approximation for an index, but a single stock needs its dividends modeled explicitly, and early exercise matters for American calls just before an ex-date.
- **Local Greeks.** Delta and gamma describe small moves at a fixed volatility. Step 6 showed the error for a 10-point move, and a crash usually brings a volatility jump as well.
- **Constant $\sigma$.** Real smiles make Greeks depend on how volatility moves with spot: sticky strike or sticky delta (Lesson 28.3).

**When the model fails.** The formula assumes one lognormal distribution with a known $\sigma$. Construct a market with fatter tails: the volatility for the next six months is drawn once, at the start, and is 14.14% with risk-neutral probability 0.75 or 31.62% with probability 0.25, so the average variance is still 0.04, the square of 20%. Each price in this market is the probability-weighted average of two Black–Scholes–Merton prices. The 105 call is worth 3.7852, so the case's 4.178 at 20% overstates it by 0.3931. The wings go the other way: the 80 put is worth 0.3824 against a formula price of 0.2383 at 20%, and the 125 call 0.6429 against 0.4894. A desk that sells those wings at the formula price sells them too cheaply. The diagnostic is the one that ends the Principle: solve for implied volatility strike by strike. This market quotes 22.08% at 80, 18.52% at 100 and 21.35% at 125, a smile that no single $\sigma$ can produce. A risk report built on one $\sigma$ inherits the error, because it computes the Greeks of the wings at the wrong volatility. Lessons 28.3 and 28.4 model the smile instead.

**What to report.** Report each price with all of its inputs: spot, strike, $T$ with its day count, $r$ with its compounding, $q$, and the source of $\sigma$. Give the Greeks in named units, and give position totals beside full-revaluation scenarios. Show implied volatility with the quote and the bracket it was solved on.""",
        "formula": 'C=Se^{-qT}N(d_1)-Ke^{-rT}N(d_2),\\quad d_{1,2}=\\frac{\\ln(S/K)+(r-q\\pm\\frac12\\sigma^2)T}{\\sigma\\sqrt{T}},\\quad C-P=Se^{-qT}-Ke^{-rT},\\quad \\Theta+\\tfrac12\\sigma^2S^2\\Gamma+(r-q)S\\Delta-rV=0',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp

# Normal CDF: Abramowitz-Stegun 26.2.17 (error below 7.5e-8); the density is exact.
def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def pdf(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

def d_one(s, k, t, vol, r, q):
    return (log(s / k) + (r - q + 0.5 * vol * vol) * t) / (vol * sqrt(t))

def call_price(s, k, t, vol, r, q):
    d1 = d_one(s, k, t, vol, r, q)
    d2 = d1 - vol * sqrt(t)
    return s * exp(-q * t) * phi(d1) - k * exp(-r * t) * phi(d2)

def put_price(s, k, t, vol, r, q):
    d1 = d_one(s, k, t, vol, r, q)
    d2 = d1 - vol * sqrt(t)
    return k * exp(-r * t) * phi(-d2) - s * exp(-q * t) * phi(-d1)

# Cedar Capital options desk. Rates are continuously compounded; T is in years.
S = 100.0
K = 105.0
T = 0.5
vol = 0.20
r = 0.03
q = 0.0

d1 = d_one(S, K, T, vol, r, q)
d2 = d1 - vol * sqrt(T)
print("d1:", f"{d1:.4f}")
print("d2:", f"{d2:.4f}")
print("N(d1):", f"{phi(d1):.4f}")
print("N(d2):", f"{phi(d2):.4f}")
c = call_price(S, K, T, vol, r, q)
p = put_price(S, K, T, vol, r, q)
print("Call price:", f"{c:.3f}")
print("Put price:", f"{p:.3f}")
fwd_gap = S * exp(-q * T) - K * exp(-r * T)
print("Parity right side:", f"{fwd_gap:.4f}")
print("Parity holds to 1e-12:", abs(c - p - fwd_gap) < 1e-12)

# Greeks: per unit of S, per 1.00 of volatility, per year, per 1.00 of rate.
eq = exp(-q * T)
er = exp(-r * T)
delta_c = eq * phi(d1)
delta_p = delta_c - eq
gamma = eq * pdf(d1) / (S * vol * sqrt(T))
vega = S * eq * pdf(d1) * sqrt(T)
theta_c = -S * eq * pdf(d1) * vol / (2 * sqrt(T)) - r * K * er * phi(d2) + q * S * eq * phi(d1)
theta_p = -S * eq * pdf(d1) * vol / (2 * sqrt(T)) + r * K * er * phi(-d2) - q * S * eq * phi(-d1)
rho_c = K * T * er * phi(d2)
rho_p = -K * T * er * phi(-d2)
print("Call delta:", f"{delta_c:.4f}")
print("Put delta:", f"{delta_p:.4f}")
print("Gamma:", f"{gamma:.5f}")
print("Vega per vol point:", f"{vega / 100:.4f}")
print("Call theta per year:", f"{theta_c:.4f}")
print("Call theta per calendar day:", f"{theta_c / 365:.4f}")
print("Put theta per year:", f"{theta_p:.4f}")
print("Call rho per 1% rate:", f"{rho_c / 100:.4f}")
print("Put rho per 1% rate:", f"{rho_p / 100:.4f}")

# The pricing equation, term by term, at today's spot.
gamma_term = 0.5 * vol * vol * S * S * gamma
drift_term = (r - q) * S * delta_c
print("Gamma term:", f"{gamma_term:.4f}")
print("Drift term:", f"{drift_term:.4f}")
print("Discount term rV:", f"{r * c:.4f}")
print("PDE residual:", f"{theta_c + gamma_term + drift_term - r * c:.4f}")

# Implied volatility from a quoted call price: Newton's method from 20%.
quote = 5.00
iv = 0.20
for i in range(4):
    dd = d_one(S, K, T, iv, r, q)
    step = (call_price(S, K, T, iv, r, q) - quote) / (S * eq * pdf(dd) * sqrt(T))
    iv = iv - step
    print(f"Newton iterate {i + 1} percent:", f"{iv * 100:.4f}")
print("Implied volatility percent:", f"{iv * 100:.4f}")
print("Repriced at implied vol:", f"{call_price(S, K, T, iv, r, q):.4f}")

# Risk view: the desk is short 10,000 calls. Delta-gamma estimate against full repricing.
n = -10000
print("Book delta in shares:", f"{n * delta_c:.0f}")
print("Book gamma per point:", f"{n * gamma:.0f}")
print("Book vega per vol point:", f"{n * vega / 100:.0f}")
for move in [-10.0, 10.0]:
    full = n * (call_price(S + move, K, T, vol, r, q) - c)
    approx = n * (delta_c * move + 0.5 * gamma * move * move)
    print(f"Full repricing P&L for {move:+.0f}:", f"{full:.0f}")
    print(f"Delta-gamma P&L for {move:+.0f}:", f"{approx:.0f}")

# When the model fails: a fat-tailed market. The volatility for the six months is drawn once, at the
# start: sqrt(0.02) with probability 0.75 or sqrt(0.10) with probability 0.25 (average variance 0.04).
def mix_price(k, cp):
    lo = sqrt(0.02)
    hi = sqrt(0.10)
    if cp > 0:
        return 0.75 * call_price(S, k, T, lo, r, q) + 0.25 * call_price(S, k, T, hi, r, q)
    return 0.75 * put_price(S, k, T, lo, r, q) + 0.25 * put_price(S, k, T, hi, r, q)

# Black-Scholes implied volatility of a call (cp = 1) or put (cp = -1) price, by bisection.
def implied(price, k, cp):
    lo = 0.01
    hi = 1.0
    for i in range(50):
        mid = 0.5 * (lo + hi)
        model = call_price(S, k, T, mid, r, q)
        if cp < 0:
            model = put_price(S, k, T, mid, r, q)
        if model > price:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)

c105 = mix_price(105.0, 1)
p80 = mix_price(80.0, -1)
c125 = mix_price(125.0, 1)
print("Fat tails: 105 call worth:", f"{c105:.4f}")
print("Fat tails: BSM 105 call at 20% minus true value:", f"{call_price(S, 105.0, T, 0.20, r, q) - c105:.4f}")
print("Fat tails: 80 put worth:", f"{p80:.4f}")
print("Fat tails: BSM 80 put at 20%:", f"{put_price(S, 80.0, T, 0.20, r, q):.4f}")
print("Fat tails: 125 call worth:", f"{c125:.4f}")
print("Fat tails: BSM 125 call at 20%:", f"{call_price(S, 125.0, T, 0.20, r, q):.4f}")
print("Fat tails: implied vol K=80 percent:", f"{implied(p80, 80.0, -1) * 100:.2f}")
print("Fat tails: implied vol K=100 percent:", f"{implied(mix_price(100.0, 1), 100.0, 1) * 100:.2f}")
print("Fat tails: implied vol K=125 percent:", f"{implied(c125, 125.0, 1) * 100:.2f}")""",
        "expected": None,
        "task": "Cedar's desk now marks an index option with a dividend yield: S = 100, K = 95, T = 0.75 years, σ = 25%, r = 3% and q = 2%, both continuously compounded. Compute d1, d2, the call and put prices, and check put–call parity. Compute the call and put deltas, gamma, vega per volatility point, call theta per year and per calendar day, and call rho per 1%. Verify that Θ + ½σ²S²Γ + (r − q)SΔ − rV = 0 term by term. Then recover the implied volatility from a call quote of 12.00. Finally, explain why the call delta minus the put delta is no longer 1, and what the theta–gamma identity says a delta-hedged long call position must earn to break even.",
        "solution": "d1 = [ln(100/95) + (0.03 − 0.02 + 0.03125) × 0.75]/(0.25√0.75) = (0.051293 + 0.030938)/0.216506 = 0.3798, and d2 = 0.3798 − 0.2165 = 0.1633. The call is 100e^(−0.015)N(0.3798) − 95e^(−0.0225)N(0.1633) = 11.3632, and the put is 5.7383. Parity: C − P = 5.6248 = 100e^(−0.015) − 95e^(−0.0225) = 98.5112 − 92.8864. Greeks: call delta e^(−0.015)N(d1) = 0.6383, put delta −0.3468, gamma 0.01689, vega 0.3167 per volatility point, call theta −5.5752 per year (−0.0153 per calendar day), call rho 0.3935 per 1%. Pricing equation: −5.5752 + ½(0.0625)(10,000)(0.01689) + (0.01)(100)(0.6383) − 0.03(11.3632) = −5.5752 + 5.2778 + 0.6383 − 0.3409 = 0.0000. Bisection or Newton on a quote of 12.00 gives an implied volatility of 27.0065%. The deltas differ by e^(−qT) = 0.9851, not 1: the call-minus-put position is a forward on a dividend-paying stock, and it replicates with e^(−qT) shares because reinvested dividends grow that holding to one share by expiry. The identity says that theta, net of the drift and financing terms, is −5.5752 + 0.6383 − 0.3409 = −5.2778 a year at the current spot, so the hedged long call loses 5.2778 a year, exactly ½σ²S²Γ. It breaks even only if the realized variance of the stock's returns matches the 25% volatility it was priced at, since the gamma term ½σ²S²Γ is what moves of that size pay back.",
        "questions": [
            ('A European call and put share K = 100 and T = 1 year. The stock trades at 100 and pays a continuous dividend yield of 2%; r = 5% continuously compounded. The call costs 10.00. What must the put cost by put–call parity?', '7.1030', '5.1229', '7.2182', 'Parity gives P = C − Se^(−qT) + Ke^(−rT) = 10 − 100e^(−0.02) + 100e^(−0.05) = 10 − 98.0199 + 95.1229 = 7.1030. The figure 5.1229 ignores the dividend and uses S instead of Se^(−qT). The figure 7.2182 discounts the strike at 5% annual compounding, 100/1.05 = 95.2381, although the rate is continuously compounded.'),
            ('With r = q = 0, a delta-hedged option has gamma 0.03 at S = 100 and is priced at σ = 25%. By the theta–gamma identity, what is its theta per calendar day (365-day year)?', '−0.0257', '−0.0514', '−0.1027', 'With r = q = 0 the pricing equation reduces to Θ = −½σ²S²Γ = −0.5 × 0.0625 × 10,000 × 0.03 = −9.375 per year, or −9.375/365 = −0.0257 per calendar day. The figure −0.0514 drops the ½. The figure −0.1027 uses σ instead of σ², which is −37.5/365.'),
            ("A desk holds 1,000 long calls on a stock at 50. Each call has delta 0.60 and gamma 0.02. The stock jumps to 53 before the desk can rehedge. What is the delta-gamma estimate of the book's gain?", '1,890', '1,800', '1,980', 'The estimate is n(Δ δS + ½Γ δS²) = 1,000 × (0.60 × 3 + 0.5 × 0.02 × 9) = 1,000 × (1.80 + 0.09) = 1,890. The figure 1,800 keeps only the delta term and misses the convexity a long-gamma book earns on any move. The figure 1,980 forgets the ½ on the gamma term.'),
            ("Newton's method for implied volatility jumps to a negative volatility on a one-week call far out of the money. What is the most likely cause, and the standard fix?", 'Vega is close to zero there; bracket the root and use bisection or Brent', 'Implied volatility is not unique there, so the smaller root must be taken', 'The quote breaks put–call parity, so the option cannot have a volatility', "The call price rises strictly in σ, so any quote inside the no-arbitrage bounds has exactly one implied volatility, and uniqueness is not the issue. For short-dated far out-of-the-money options vega is tiny, so the Newton step (price error)/vega becomes huge and overshoots. A bracketing method such as bisection or scipy.optimize.brentq cannot leave its bracket. Parity relates a call to a put and says nothing about a lone call quote's solvability."),
        ],
        "references": [
            ('Black and Scholes 1973 · The pricing of options and corporate liabilities (Journal of Political Economy)', 'https://doi.org/10.1086/260062'),
            ('Merton 1973 · Theory of rational option pricing (Bell Journal of Economics)', 'https://doi.org/10.2307/3003143'),
        ],
        "terms": [
            ('Delta hedge', "Holding the number of shares that cancels an option's first-order exposure to the stock price, rebalanced as that number changes. Under the Black–Scholes–Merton assumptions it makes the combined position riskless over each short interval."),
            ('Implied volatility', "The single volatility that, entered into a pricing model, reproduces an option's market price. It is a quote of the price, not a forecast, and it changes with the strike and expiry."),
            ('Gamma', 'The rate at which delta changes as the underlying price moves. A short-gamma book loses more on large moves than a delta hedge covers, and it is paid for that risk through theta.'),
        ],
    },
    {
        "id": '28.2',
        "part": 1,
        "title": 'Binomial and trinomial trees: American exercise, convergence and extrapolation',
        "objective": 'Build CRR and trinomial trees, price European and American puts by backward induction, diagnose odd–even convergence, and extrapolate a tree price safely.',
        "principle": r"""Lesson 28.1 priced European options in closed form. Most exercise rights are not European, though, and a lattice is the simplest tool that handles them exactly. The same lattice delivers the Greeks for free and shows what discretization does to a price.

**The Cox–Ross–Rubinstein tree.** Split $[0,T]$ into $N$ steps of $\Delta t=T/N$. In each step the stock moves from $S$ to $uS$ or $dS$. Cox, Ross and Rubinstein (1979) chose
$$u=e^{\sigma\sqrt{\Delta t}},\qquad d=1/u,\qquad p=\frac{e^{(r-q)\Delta t}-d}{u-d}.$$
Setting $d=1/u$ makes the tree recombine: an up move followed by a down move returns to the same node, so step $i$ has $i+1$ nodes rather than $2^i$. The log-variance per step is $\sigma^2\Delta t$ to leading order. The probability $p$ comes from replication, not from a forecast. In one step, holding $\Delta=(V_u-V_d)/\big(S(u-d)\big)$ shares plus a bond reproduces both outcomes. Pricing that portfolio gives $V=e^{-r\Delta t}\big[pV_u+(1-p)V_d\big]$, with the $p$ above. No arbitrage requires $d<e^{(r-q)\Delta t}<u$, that is $0<p<1$. In CRR form this holds when $\sigma\sqrt{\Delta t}>|r-q|\,\Delta t$, so it can fail only on very coarse steps with a large carry. Check it anyway. Under $p$ the terminal log price is a sum of $N$ independent steps. By the central limit theorem it becomes normal with variance $\sigma^2T$, and the tree price converges to Black–Scholes–Merton.

**Backward induction and early exercise.** Set terminal values to the payoff, then step back:
$$V_{i,j}=\max\Big\{h(S_{i,j}),\;e^{-r\Delta t}\big[pV_{i+1,j+1}+(1-p)V_{i+1,j}\big]\Big\}.$$
Here $h$ is the exercise value, and for a European option the max is simply dropped. The max is the holder's optimal-stopping decision at each node. Shreve's binomial volume (2004) shows that the result is the supremum, over all exercise strategies, of the discounted risk-neutral expected payoff. For a put, the nodes where exercise wins lie below a boundary $S^*(t)$, which rises toward $K$ as expiry approaches. Exercising early gives up the option's remaining time value and gains interest on the strike received sooner. An American call on a stock with no dividends is never exercised early, because $C\ge S-Ke^{-r(T-t)}>S-K$ when $r>0$. The tree also gives the Greeks: $\Delta\approx(V_{1,1}-V_{1,0})/(S_0u-S_0d)$, and gamma follows from the three nodes at step 2.

**Convergence is not monotone.** The pricing error is $O(1/N)$, but its sign depends on where the strike sits among the terminal nodes. With $S_0=K$, an even $N$ puts a node exactly on the strike, and an odd $N$ puts the strike midway between two nodes. The error then alternates in sign as $N$ goes up by one, while within each parity it shrinks smoothly, roughly as $c/N$. For a general strike the pattern is irregular, because the strike's position relative to the nodes changes with $N$.

**Richardson extrapolation.** If $P(N)=P+c/N+o(1/N)$, then
$$P_{\text{R}}=2P(2N)-P(N)=P+o(1/N).$$
The assumption carries all the weight. Extrapolating between an even and an odd $N$ combines two different error branches and can be worse than either input. Before trusting $P_{\text{R}}$, look at a short sequence of $N$ and confirm the $c/N$ pattern. American options add error from the exercise boundary falling between nodes. Extrapolation still helps when that error behaves smoothly along the chosen sequence, and the check is the same.

**Trinomial trees.** Let the log price move by $+\Delta x$, $0$ or $-\Delta x$ in each step, with probabilities chosen so that the step's mean is $\nu\Delta t$ and its second moment is $\sigma^2\Delta t+\nu^2\Delta t^2$, where $\nu=r-q-\tfrac12\sigma^2$:
$$p_u=\tfrac12\Big[\tfrac{\sigma^2\Delta t+\nu^2\Delta t^2}{\Delta x^2}+\tfrac{\nu\Delta t}{\Delta x}\Big],\quad p_d=\tfrac12\Big[\tfrac{\sigma^2\Delta t+\nu^2\Delta t^2}{\Delta x^2}-\tfrac{\nu\Delta t}{\Delta x}\Big],\quad p_m=1-\tfrac{\sigma^2\Delta t+\nu^2\Delta t^2}{\Delta x^2}.$$
Write $\Delta x=\lambda\sigma\sqrt{\Delta t}$. Boyle (1988) used a three-jump lattice with a stretch parameter of this kind and extended it to two state variables. The usual choice $\lambda=\sqrt3$ gives $p_m\approx\tfrac23$. All three probabilities must be non-negative. In particular $p_m\ge0$ needs $\Delta x^2\ge\sigma^2\Delta t+\nu^2\Delta t^2$, so $\lambda$ must be at least about 1. A trinomial tree is an explicit finite-difference scheme written as a lattice. A negative probability is that scheme's instability, and errors are then amplified rather than damped. The extra branch adds freedom rather than raw accuracy: you can place nodes on a barrier or strike, and mean-revert a short rate. Hull and White (1994) built their single-factor short-rate trees this way, which is the subject of Lesson 30.5.

**Evidence.** Theoretical model: the trees are numerical approximations to the Black–Scholes–Merton model, evaluated at fictional inputs and checked against its closed form and against finer trees, and the unstable tree in the workflow is a synthetic numerical experiment. No figure comes from market data.""",
        "case": r"""Cedar Capital's options desk prices a one-year at-the-money put: $S=K=100$, $T=1$, $\sigma=25\%$, $r=3\%$ continuously compounded and no dividends. The closed-form European value from Lesson 28.1 is 8.3930.

**Step 1: tree parameters.** With $N=50$, $\Delta t=0.02$, so $u=e^{0.25\sqrt{0.02}}=1.035988$ and $d=0.965262$. Then $p=(e^{0.0006}-d)/(u-d)=0.499648$. It sits just below one half because the log drift $r-\tfrac12\sigma^2=-0.00125$ is slightly negative.

**Step 2: the European put and the odd–even pattern.** At $N=50$ the tree gives 8.3438, an error of −0.0492. At $N=49$ it gives 8.4416, an error of +0.0485. Each step count lands on a different side of the true value. Averaging the two gives 8.3927, within 0.0003.

**Step 3: Richardson, done right and done wrong.** Along even step counts the strike stays on a node. The tree gives 8.2908 at $N=24$ and 8.3418 at $N=48$, so $P_{\text{R}}=2(8.3418)-8.2908$ extrapolates to 8.3927. That removes 99% of the $N=48$ error. Extrapolating across parities instead, $2P(50)-P(25)$, gives 8.1993. That is worse than either input, because $P(25)$ sits on the other error branch.

**Step 4: the American put.** With the max taken at every node, $N=50$ gives 8.6481. Its early-exercise premium over the $N=50$ European tree is 0.3043. Along the same even sequence, $N=24$ gives 8.6190 and $N=48$ gives 8.6470, so Richardson gives 8.6749. Against the closed-form European value this is a premium of 0.2819. The difference between 0.3043 and 0.2819 shows that the American and European trees' errors do not cancel exactly, even on one grid.

**Step 5: what the tree knows beyond the price.** At $t=0.5$ the tree exercises at every node where the stock is at or below 72.75: that is the discrete early-exercise boundary halfway through the option's life. The American put's delta from the step-1 nodes is −0.4234, against −0.4037 for the European tree. The right to exercise early makes the American put more sensitive to the stock.

**Step 6: the trinomial tree.** With $N=30$ and $\lambda=\sqrt3$, $\Delta x=0.079057$, and the probabilities are $p_u=0.166403$, $p_m=0.666666$ and $p_d=0.166930$, all positive. The European put is 8.3117, an error of −0.0813, and the American put is 8.5962. With 30 steps and the strike on a node, the trinomial tree is no more accurate than the 50-step binomial tree. Its advantages are where it can place nodes and how it extends to more factors. Squeeze the spacing to $\lambda=0.9$ and the middle probability becomes −0.2346. That tree is unstable and must be rejected before it prices anything.""",
        "workflow": r"""**Tools.** A vectorized numpy tree is fast enough for a benchmark run with thousands of steps:

```python
import numpy as np

def crr_put(S, K, T, vol, r, N, american=True):
    dt = T / N
    u = np.exp(vol * np.sqrt(dt))
    d = 1 / u
    p = (np.exp(r * dt) - d) / (u - d)
    disc = np.exp(-r * dt)
    j = np.arange(N + 1)
    v = np.maximum(K - S * u ** (2 * j - N), 0.0)
    for i in range(N - 1, -1, -1):
        v = disc * (p * v[1:] + (1 - p) * v[:-1])
        if american:
            v = np.maximum(v, K - S * u ** (2 * np.arange(i + 1) - i))
    return v[0]

print(crr_put(100.0, 100.0, 1.0, 0.25, 0.03, 20000))   # 8.6748, a benchmark for Step 4
```

The 20,000-step value agrees with the Step 4 extrapolation to 0.0001. In QuantLib, build the `process` of Lesson 28.1 with a 25% volatility, and set `expiry = today + 365` so that $T$ is exactly one year under Actual/365 Fixed. Give a 100-strike put an `ql.AmericanExercise(today, expiry)` and price it with `ql.BinomialVanillaEngine(process, "crr", 50)`. It returns 8.6483, not Step 4's 8.6481, because QuantLib's `"crr"` sets the up probability from the log drift, $\tfrac12+\tfrac12(r-\tfrac12\sigma^2)\Delta t/(\sigma\sqrt{\Delta t})$, rather than from the exact one-step forward. `ql.FdBlackScholesVanillaEngine(process, 200, 200)` is a finite-difference engine, with 200 time steps and 200 price nodes, that plays the trinomial tree's role in production.

**Diagnostics.**
- Check $0<p<1$, or for a trinomial tree all three probabilities, before pricing. Reject the tree rather than clipping a negative probability.
- Price the European version on the same tree and compare it with the closed form. Its error tells you the grid error you are carrying into the American price.
- Run a sequence such as $N$, twice $N$ and four times $N$ within one parity. Extrapolate only if successive differences halve.
- Check that the American value is at least the European value and at least the intrinsic value, and that the exercise boundary moves monotonically toward the strike as expiry nears.

**Failure modes.**
- **Mixing parities** in an extrapolation or a convergence plot (Step 3).
- **Discrete cash dividends.** Subtracting the dividend from every node after the ex-date stops the tree recombining. The usual fix is to build the tree on the stock price minus the present value of the dividends, or to accept a non-recombining step.
- **Barriers between nodes.** A barrier that does not lie on a node gives large, erratic errors; Lesson 28.5 corrects for discrete monitoring.
- **Cost.** A tree costs $O(N^2)$. For American options on many strikes, a finite-difference solver or a vectorized tree is cheaper than refining a loop.

**When the model fails.** Step 6 rejected the $\lambda=0.9$ tree before it priced anything. Price it anyway. With 30 steps the European put comes out at −8,146.71, with 31 steps at 11,602.16, and with 60 steps at −418,625,770. The negative middle probability is the cause. One backward step multiplies a pattern that alternates up and down from node to node by $e^{-r\Delta t}(2p_m-1)$, here −1.4677, so over 30 steps the jagged part of the put's payoff grows by a factor of 99,735 instead of being damped. Refining the grid makes the answer worse, which is the signature of instability; discretization error shrinks as $N$ grows. The American version hides the failure. Its max with the exercise value floors the 30-step price at 0.0000, which passes the checks that an American put is worth at least the European and at least its intrinsic value, and the 31-step price is 669.65. The probability check catches the failure before any pricing. So do a refinement sequence, whose prices should settle toward one value, and the European closed form, which the tree should approach.

**What to report.** Give the tree type, $N$, the probabilities and the convergence evidence: two or three step counts of one parity and the extrapolated value. Give the early-exercise premium against the closed-form European, and the delta and gamma read from the tree.""",
        "formula": 'u=e^{\\sigma\\sqrt{\\Delta t}},\\quad d=\\frac1u,\\quad p=\\frac{e^{(r-q)\\Delta t}-d}{u-d},\\quad V_{i,j}=\\max\\Big\\{h(S_{i,j}),\\,e^{-r\\Delta t}\\big[pV_{i+1,j+1}+(1-p)V_{i+1,j}\\big]\\Big\\},\\quad P_{\\text{R}}=2P(2N)-P(N)',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp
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

def bs_put(s, k, t, vol, r):
    d1 = (log(s / k) + (r + 0.5 * vol * vol) * t) / (vol * sqrt(t))
    d2 = d1 - vol * sqrt(t)
    return k * exp(-r * t) * phi(-d2) - s * phi(-d1)

# CRR tree for a put. Returns [price, exercise boundary at step n/2, delta at time 0].
def crr_put(s0, k, t, vol, r, n, american):
    dt = t / n
    u = exp(vol * sqrt(dt))
    d = 1 / u
    p = (exp(r * dt) - d) / (u - d)
    disc = exp(-r * dt)
    idx = np.array(range(n + 1))
    st = idx * 0.0
    for j in range(n + 1):
        st = np.where(idx == j, s0 * exp((2 * j - n) * vol * sqrt(dt)), st)
    v = np.where(k - st > 0, k - st, 0.0)
    boundary = 0.0
    delta = 0.0
    for step in range(n):
        i = n - 1 - step
        v = np.array(v[1:]) * (p * disc) + np.array(v[:i + 1]) * ((1 - p) * disc)
        st = np.array(st[:i + 1]) * u
        if american:
            ex = k - st
            if i == n // 2:
                boundary = max(np.where(ex > v, st, 0.0))
            v = np.where(ex > v, ex, v)
        if i == 1:
            delta = (v[1] - v[0]) / (s0 * u - s0 * d)
    return [v[0], boundary, delta]

# Log-space trinomial tree: dx = lam * vol * sqrt(dt), first two moments matched.
def tri_put(s0, k, t, vol, r, n, lam, american):
    dt = t / n
    dx = lam * vol * sqrt(dt)
    nu = r - 0.5 * vol * vol
    a = (vol * vol * dt + nu * nu * dt * dt) / (dx * dx)
    b = nu * dt / dx
    pu = 0.5 * (a + b)
    pd = 0.5 * (a - b)
    pm = 1 - a
    disc = exp(-r * dt)
    m = 2 * n + 1
    idx = np.array(range(m))
    st = idx * 0.0
    for j in range(m):
        st = np.where(idx == j, s0 * exp((j - n) * dx), st)
    v = np.where(k - st > 0, k - st, 0.0)
    for step in range(n):
        w = len(v)
        v = np.array(v[2:]) * (pu * disc) + np.array(v[1:w - 1]) * (pm * disc) + np.array(v[:w - 2]) * (pd * disc)
        st = np.array(st[1:w - 1])
        if american:
            v = np.where(k - st > v, k - st, v)
    return [v[0], pu, pm, pd, dx]

# Cedar Capital options desk: an at-the-money put; rates continuously compounded.
S = 100.0
K = 100.0
T = 1.0
vol = 0.25
r = 0.03
N = 50
dt = T / N
u = exp(vol * sqrt(dt))
d = 1 / u
p = (exp(r * dt) - d) / (u - d)
print("Up factor u:", f"{u:.6f}")
print("Down factor d:", f"{d:.6f}")
print("Risk-neutral up probability p:", f"{p:.6f}")

bs = bs_put(S, K, T, vol, r)
e50 = crr_put(S, K, T, vol, r, 50, False)
e49 = crr_put(S, K, T, vol, r, 49, False)
print("Black-Scholes put:", f"{bs:.4f}")
print("CRR European put N=50:", f"{e50[0]:.4f}")
print("Error N=50:", f"{e50[0] - bs:.4f}")
print("CRR European put N=49:", f"{e49[0]:.4f}")
print("Error N=49:", f"{e49[0] - bs:.4f}")
print("Average of N=49 and N=50:", f"{0.5 * (e49[0] + e50[0]):.4f}")

# Richardson extrapolation within one parity, and across parities.
e24 = crr_put(S, K, T, vol, r, 24, False)
e48 = crr_put(S, K, T, vol, r, 48, False)
e25 = crr_put(S, K, T, vol, r, 25, False)
print("CRR European put N=24:", f"{e24[0]:.4f}")
print("CRR European put N=48:", f"{e48[0]:.4f}")
print("Richardson 2P(48) - P(24):", f"{2 * e48[0] - e24[0]:.4f}")
print("Richardson across parities 2P(50) - P(25):", f"{2 * e50[0] - e25[0]:.4f}")

# American put: the max of exercise and continuation at every node.
a50 = crr_put(S, K, T, vol, r, 50, True)
a24 = crr_put(S, K, T, vol, r, 24, True)
a48 = crr_put(S, K, T, vol, r, 48, True)
print("CRR American put N=50:", f"{a50[0]:.4f}")
print("Early-exercise premium at N=50:", f"{a50[0] - e50[0]:.4f}")
print("CRR American put N=24:", f"{a24[0]:.4f}")
print("CRR American put N=48:", f"{a48[0]:.4f}")
print("Richardson American put:", f"{2 * a48[0] - a24[0]:.4f}")
print("Early-exercise premium, Richardson:", f"{2 * a48[0] - a24[0] - bs:.4f}")
print("Exercise boundary at t=0.5:", f"{a50[1]:.2f}")
print("American put delta:", f"{a50[2]:.4f}")
print("European put delta from tree:", f"{e50[2]:.4f}")

# Trinomial tree, N = 30, lambda = sqrt(3); then the stability check for lambda = 0.9.
tri = tri_put(S, K, T, vol, r, 30, sqrt(3.0), False)
tri_am = tri_put(S, K, T, vol, r, 30, sqrt(3.0), True)
print("Trinomial dx:", f"{tri[4]:.6f}")
print("Trinomial p_up:", f"{tri[1]:.6f}")
print("Trinomial p_mid:", f"{tri[2]:.6f}")
print("Trinomial p_down:", f"{tri[3]:.6f}")
print("Trinomial European put N=30:", f"{tri[0]:.4f}")
print("Trinomial error N=30:", f"{tri[0] - bs:.4f}")
print("Trinomial American put N=30:", f"{tri_am[0]:.4f}")
dtt = T / 30
nu = r - 0.5 * vol * vol
print("p_mid with lambda 0.9:", f"{1 - (vol * vol * dtt + nu * nu * dtt * dtt) / (0.81 * vol * vol * dtt):.4f}")

# When the model fails: price the lambda = 0.9 tree anyway, and refine it.
bad30 = tri_put(S, K, T, vol, r, 30, 0.9, False)
bad31 = tri_put(S, K, T, vol, r, 31, 0.9, False)
bad60 = tri_put(S, K, T, vol, r, 60, 0.9, False)
print("Unstable tree European put N=30:", f"{bad30[0]:.2f}")
print("Unstable tree European put N=31:", f"{bad31[0]:.2f}")
print("Unstable tree European put N=60:", f"{bad60[0]:.0f}")
print("Unstable tree American put N=30:", f"{tri_put(S, K, T, vol, r, 30, 0.9, True)[0]:.4f}")
print("Unstable tree American put N=31:", f"{tri_put(S, K, T, vol, r, 31, 0.9, True)[0]:.2f}")
# One backward step maps the alternating pattern (-1)^j to exp(-r dt) (2 p_mid - 1) (-1)^j.
amp = exp(-r * dtt) * (2 * bad30[2] - 1)
print("Alternating-pattern factor per step:", f"{amp:.4f}")
print("Alternating-pattern growth over 30 steps:", f"{abs(amp) ** 30:.0f}")""",
        "expected": None,
        "task": 'Reprice with a shorter, more volatile and higher-rate setting: S = K = 100, T = 0.5 years, σ = 30%, r = 5% continuously compounded, no dividends. Report u, d and p for N = 50; the European put at N = 49 and N = 50 against Black–Scholes; the Richardson value from N = 24 and N = 48; the American put at N = 50, its Richardson value and the early-exercise premium against the closed-form European; the exercise boundary at t = 0.25; and the trinomial European and American puts at N = 30 with λ = √3. Then explain why the premium depends on r, and why an American call on this stock would carry no premium at all.',
        "solution": 'Δt = 0.01, so u = e^(0.03) = 1.030455, d = 0.970446 and p = (e^(0.0005) − d)/(u − d) = 0.500835. The Black–Scholes put is 7.1659. The CRR European put is 7.1240 at N = 50 (error −0.0419) and 7.2073 at N = 49 (error +0.0414); their average is 7.1657. Within the even parity, N = 24 gives 7.0789 and N = 48 gives 7.1222, so Richardson gives 2(7.1222) − 7.0789 = 7.1656. The American put is 7.3710 at N = 50; N = 24 gives 7.3464 and N = 48 gives 7.3701, so Richardson gives 7.3938, an early-exercise premium of 7.3938 − 7.1659 = 0.2280 against the closed form (0.2471 against the N = 50 European tree). At t = 0.25 the tree exercises at nodes at or below 76.34. The trinomial tree gives 7.0965 for the European and 7.3271 for the American put. The premium depends on r because exercising a put early delivers the strike sooner: the holder gains interest on K and gives up the remaining time value of the put, so higher rates push the boundary up and enlarge the premium. For a call on a stock with no dividends the comparison runs the other way: exercising pays K early and forfeits interest on it, and C ≥ S − Ke^(−rT) > S − K, so the call is always worth more alive and its American and European prices coincide.',
        "questions": [
            ('A CRR tree uses σ = 20%, Δt = 0.25 years, r = 4% continuously compounded and no dividends. What is the risk-neutral up probability p?', '0.5252', '0.5000', '0.4748', 'Here u = e^(0.2 × 0.5) = 1.105171 and d = 1/u = 0.904837, so p = (e^(0.01) − 0.904837)/(1.105171 − 0.904837) = 0.105213/0.200334 = 0.5252. The figure 0.5000 ignores the drift that no arbitrage builds into p. The figure 0.4748 is 1 − p, the down probability.'),
            ('A two-step tree starts at S = 100 with u = 1.1, d = 0.9 and a growth factor of 1.02 per step, so p = 0.6. What is the American put with K = 100?', '4.1522', '3.3833', '4.2400', 'Terminal puts are 0, 1 and 19 at 121, 99 and 81. At the up node (110), continuation is (0.6 × 0 + 0.4 × 1)/1.02 = 0.3922. At the down node (90), continuation is (0.6 × 1 + 0.4 × 19)/1.02 = 8.0392, below the exercise value 10, so the holder exercises. Today: (0.6 × 0.3922 + 0.4 × 10)/1.02 = 4.1522. The figure 3.3833 is the European put, which keeps 8.0392 at the down node, and 4.2400 forgets to discount.'),
            ('A tree with the strike on a node gives 5.120 at N = 40 and 5.180 at N = 80, and successive differences confirm an error close to c/N. What is the Richardson estimate?', '5.240', '5.150', '5.210', 'With P(N) = P + c/N, the extrapolation 2P(2N) − P(N) = 2(5.180) − 5.120 = 5.240 cancels the c/N term. The average 5.150 assumes the two errors have opposite signs, which is the odd–even case, not this one. The figure 5.210 adds only half of the last difference of 0.060, but under c/N the error remaining at N = 80 equals that whole difference.'),
            ('A CRR price for an at-the-money European put sits above Black–Scholes at N = 49 and N = 51 but below it at N = 50. What causes this, and what is a sound fix?', 'The strike lies on a node for even N only; extrapolate within one parity', 'The up probability exceeds one for odd N; switch to a trinomial tree', 'Rounding error grows with N; repeat the backward pass in higher precision', 'With S0 = K, an even N places a terminal node exactly on the strike and an odd N places the strike midway between two nodes, so the error alternates in sign. Within one parity it falls smoothly like c/N, so averaging N and N + 1 or extrapolating within one parity removes most of it. The probability p does not depend on parity and stays in (0, 1), and rounding error at N = 50 is many orders of magnitude smaller than the effect.'),
        ],
        "references": [
            ('Cox, Ross and Rubinstein 1979 · Option pricing: a simplified approach (Journal of Financial Economics)', 'https://doi.org/10.1016/0304-405X(79)90015-1'),
            ('Boyle 1988 · A lattice framework for option pricing with two state variables (JFQA)', 'https://doi.org/10.2307/2331019'),
            ('Hull and White 1994 · Numerical procedures for implementing term structure models I: single-factor models (Journal of Derivatives)', 'https://doi.org/10.3905/jod.1994.407902'),
            ('Shreve 2004 · Stochastic Calculus for Finance I: The Binomial Asset Pricing Model (Springer)', 'https://doi.org/10.1007/978-0-387-22527-2'),
        ],
        "terms": [
            ('Risk-neutral probability', 'The weight on an up move that makes a tree price every asset by discounting its expected value at the risk-free rate. It comes from replication, not from a forecast of how often prices rise.'),
            ('Early-exercise boundary', 'The stock price at each date below which exercising an American put is optimal. It rises toward the strike as expiry approaches.'),
            ('Richardson extrapolation', 'Combining prices from two grid sizes so that the leading error term cancels. It is valid only when the error really follows the assumed pattern, such as c/N within one parity.'),
        ],
    },
    {
        "id": '28.3',
        "part": 1,
        "title": 'Local and stochastic volatility: Dupire, Heston and smile dynamics',
        "objective": "Extract a local-volatility function from call prices with Dupire's formula, simulate Heston with full truncation, and explain why models that fit the same smile hedge differently.",
        "principle": r"""Lesson 28.1 assumed one constant $\sigma$ and noted that implied volatility usually differs across strikes. For equity indices, out-of-the-money puts trade at higher implied volatilities than out-of-the-money calls: the volatility skew. This lesson replaces the constant in two ways. Local volatility makes $\sigma$ a deterministic function of spot and time. Stochastic volatility gives it a random process of its own.

**Why a smile exists.** A smile says that the risk-neutral distribution of $\ln S_T$ is not normal. A result of Breeden and Litzenberger, set out in Gatheral (2006), is that $\partial^2C/\partial K^2=e^{-rT}f(K)$, where $f$ is the risk-neutral density of $S_T$. Call prices across strikes therefore are that density, and implied volatility is only a way of quoting it. Fat tails lift both wings of the smile. Crash risk priced into puts, and volatility that tends to rise when prices fall, tilt it into a skew.

**Dupire's local volatility.** Suppose $dS_t=(r-q)S_t\,dt+\sigma_{\text{loc}}(S_t,t)\,S_t\,dW_t$. Dupire showed, in the derivation Gatheral (2006) presents, that if call prices $C(K,T)$ are known for every strike and expiry, exactly one such function reproduces all of them:
$$\sigma_{\text{loc}}^2(K,T)=\frac{\partial_TC+(r-q)K\,\partial_KC+qC}{\tfrac12K^2\,\partial_{KK}C}.$$
With $r=q=0$ this is the calendar slope divided by the convexity. The denominator is proportional to the risk-neutral density at $K$. The numerator, in forward terms, is the value of extending a call's life. Gatheral (2006) derives the formula from the forward Kolmogorov equation and rewrites it in implied total variance, a form that is better behaved numerically. Two no-arbitrage conditions are built in: the numerator must be non-negative (calendar) and the denominator positive (butterfly). Lesson 28.4 checks both on a fitted surface. Because the formula differentiates prices twice, applying it to raw quotes amplifies their noise. Fit a smooth, arbitrage-free surface first. Near the money and for short expiries, implied volatility is roughly an average of local volatility between spot and strike. The local skew is therefore about twice as steep as the implied skew, a rule of thumb that Gatheral's book derives.

**Heston's stochastic volatility.** Heston (1993) let the variance follow its own mean-reverting process:
$$dS_t=(r-q)S_t\,dt+\sqrt{v_t}\,S_t\,dW^1_t,\qquad dv_t=\kappa(\theta-v_t)\,dt+\xi\sqrt{v_t}\,dW^2_t,\qquad dW^1_t\,dW^2_t=\rho\,dt.$$
- $v_0$ is today's variance and $\theta$ the long-run variance.
- $\kappa$ is the speed of mean reversion.
- $\xi$ is the volatility of variance, which mainly controls the smile's curvature.
- $\rho$ is the correlation between spot and variance shocks. A negative $\rho$ makes falling prices coincide with rising variance, which fattens the left tail and creates a downward skew.

The **Feller condition** $2\kappa\theta\ge\xi^2$ keeps $v_t$ strictly positive. Equity calibrations often violate it, so variance can reach zero and a simulation must cope. Heston showed that the characteristic function of $\ln S_T$ has a closed exponential-affine form. A European call is then $C=Se^{-qT}P_1-Ke^{-rT}P_2$, where each $P_j$ comes from a one-dimensional Fourier integral of that function. Because pricing is that fast, Heston is calibrated with the integral and simulated only for path-dependent payoffs. A plain Euler step can turn the variance negative. **Full truncation** uses $v^+=\max(v,0)$ in both the drift and the diffusion of the next step, while letting the stored $v$ itself go negative.

**Smile dynamics: sticky strike against sticky moneyness.** A smile is a snapshot, but a hedge needs to know how the smile moves when spot moves.
- **Sticky strike.** Each strike keeps its implied volatility, and delta is the Black–Scholes delta at that volatility.
- **Sticky moneyness**, often called sticky delta. The smile moves with spot, so the volatility at a fixed $K/F$ is fixed. Delta becomes $\Delta_{\text{BS}}+\nu\,\partial\sigma/\partial S$.

The model decides which rule applies. A critique by Hagan and coauthors, discussed in Gatheral (2006), is that a local-volatility model predicts the smile shifts in the opposite direction to the underlying, which makes its hedges unstable; that argument motivates SABR in Lesson 28.4. In Heston the skew comes from the variance process, so the smile travels with spot, much as under sticky moneyness. The two models can match today's vanilla prices and still disagree about the **forward smile**. A local-volatility smile flattens as time passes, while a stochastic-volatility smile keeps regenerating its skew. They therefore price forward-starting options and barriers (Lesson 28.5) differently and give different deltas. Fitting today's vanillas does not identify the dynamics.

**Evidence.** Mixed. The statement that out-of-the-money index puts trade at higher implied volatilities than out-of-the-money calls is a historical observation. The smile in Steps 1 to 3 of the example is synthetic, built from a chosen function. The Heston prices come from a synthetic experiment, a seeded Monte Carlo run, compared with the theoretical model's semi-analytic prices recorded from QuantLib, and the quote errors in the workflow are synthetic too. No parameter is calibrated to market data.""",
        "case": r"""Cedar Capital's options desk keeps the running underlying, $S=100$ and $r=3\%$ continuously compounded with no dividends, and studies two smiles: a fitted one, and one generated by a model.

**Step 1: a known smile.** The desk's fitted surface is $\sigma(y)=0.20-0.10\,y+0.10\,y^2$, where $y=\ln(K/F_T)$ and $F_T=Se^{rT}$. At $T=0.5$ it gives implied volatilities of 21.35%, 20.15% and 19.26% at strikes 90, 100 and 110. Call prices on a grid come from Black–Scholes at these volatilities, so they are free of arbitrage by construction.

**Step 2: Dupire by finite differences.** Use central differences with $\Delta K=1$ and $\Delta T=0.01$.
- **At $K=100$:** $\partial C/\partial T=7.2008$ and $\partial^2C/\partial K^2=0.0277$, which give a local volatility of 20.1%.
- **At $K=90$:** $\partial C/\partial T=6.2208$ and $\partial^2C/\partial K^2=0.0198$, which give 22.7%.
- **At $K=110$:** $\partial C/\partial T=5.6347$ and $\partial^2C/\partial K^2=0.0230$, which give 18.4%.

From 90 to 110 the local volatility falls by 2.03 times as much as the implied volatility does, as the rule of thumb predicts. The worksheet reports local volatility to one decimal only. The second difference amplifies the normal-CDF approximation's error to about 0.005 volatility points.

**Step 3: the same smile, two deltas.** For the $K=100$, $T=0.5$ call, the sticky-strike delta is 0.5701. Under sticky moneyness, a one-point rise in spot moves this strike's forward moneyness enough to raise its implied volatility, and the delta becomes 0.5987. On 10,000 calls the two hedges differ by 286 shares, from one smile and two assumptions about how it moves.

**Step 4: Heston and the Feller check.** The model has $v_0=\theta=0.04$ (20% volatility), $\kappa=2$, $\xi=0.5$, $\rho=-0.7$ and $T=1$. The Feller check fails: $2\kappa\theta=0.1600$, below $\xi^2=0.2500$. The worksheet runs 200 antithetic pairs, 400 paths, over 12 monthly full-truncation Euler steps, with the guided runtime's LCG and Box–Muller. Of the 4,800 path-steps, 694 end with negative stored variance. Without truncation, the next square root would fail.

**Step 5: prices and the smile they imply.** The simulated calls are 16.50, 9.55 and 4.40 at strikes 90, 100 and 110, with a standard error of 0.39 at the money from the pair averages. Their implied volatilities are 23.50%, 20.34% and 17.70%, a downward skew as $\rho<0$ predicts. The semi-analytic Heston prices, recorded from QuantLib, imply 21.15%, 18.75% and 16.58%. The at-the-money estimate sits 1.57 standard errors above the reference. That is ordinary noise for 400 paths, plus a small Euler bias. Even so, one standard error on price is about one volatility point here, so 400 paths show the sign of the skew but not its size. Note also that with $v_0=\theta$ the at-the-money implied volatility is 18.75%, below the 20% that $\sqrt{\theta}$ suggests. When variance is random, the average volatility along a path is below the square root of the average variance.""",
        "workflow": r"""**Tools.** QuantLib prices Heston with the characteristic-function integral. The recorded references in the worksheet came from this recipe (QuantLib 1.44):

```python
import QuantLib as ql

today = ql.Date(9, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual365Fixed()
rates = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.03, dc))
divs = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.0, dc))
spot = ql.QuoteHandle(ql.SimpleQuote(100.0))
process = ql.HestonProcess(rates, divs, spot, 0.04, 2.0, 0.04, 0.5, -0.7)   # v0, kappa, theta, xi, rho
engine = ql.AnalyticHestonEngine(ql.HestonModel(process))
call = ql.EuropeanOption(ql.PlainVanillaPayoff(ql.Option.Call, 100.0),
                         ql.EuropeanExercise(today + 365))
call.setPricingEngine(engine)
print(call.NPV())   # 8.9294
```

To calibrate, build one `ql.HestonModelHelper` per quoted option and call `model.calibrate(helpers, ql.LevenbergMarquardt(), ql.EndCriteria(500, 50, 1e-8, 1e-8, 1e-8))`. For local volatility, `ql.LocalVolSurface(black_vol_handle, rates, divs, spot)` applies Dupire to a Black volatility surface you have already smoothed. Outside QuantLib, simulate with `rng = np.random.default_rng(seed)` and vectorize across paths. The guided runtime's LCG is a teaching device, not a generator for production.

**Diagnostics.**
- **Separate noise from bias.** Price a vanilla by simulation and compare it with the semi-analytic value. Then halve the step and quadruple the paths. With 2,000,000 paths outside the sandbox, the 12-step scheme gives about 9.01 at $K=100$ against 8.93 semi-analytic. The Euler bias is about 0.08, a fifth of the worksheet's standard error, and it shrinks as the steps get finer.
- **Report the negative-variance fraction.** A large fraction is a warning that the scheme, not the model, shapes the tails. Variance schemes that sample closer to the exact square-root transition, instead of taking Euler steps, are less exposed to a failed Feller condition.
- **Check the Dupire inputs.** Before taking a square root, check that the numerator is non-negative and the denominator positive on every grid point. Reprice the input vanillas under the extracted local volatility with a PDE or Monte Carlo.
- **Check the calibration.** Track Heston parameters from day to day. Large swings with a similar fit mean the parameters are weakly identified, so hedges built on them will be unstable too.

**Failure modes.**
- **Dupire on raw quotes.** Bid–ask noise divided by $\Delta K^2$ swamps the convexity in the wings and gives negative or explosive local variances.
- **Extrapolating the surface** beyond the last liquid strike, where the formula is driven by an assumption rather than by data.
- **Treating a vanilla fit as a model of dynamics.** Exotic prices and deltas inherit the forward smile, which today's vanilla prices do not pin down.
- **Reading a few hundred paths as a smile.** As Step 5 showed, the implied volatility of a simulated price carries an error of about the standard error divided by vega.

**When the model fails.** Dupire's formula assumes the call prices are exact and smooth. Change one input: let the six-month 100-strike price be 0.01 too high, an error of 0.036 volatility points. The second difference at $K=100$ falls from 0.0277 to 0.0077, and the local volatility there jumps from 20.1% to about 38%. An error of 0.01 the other way gives 15.3%. An error of 0.014 turns the second difference negative, −0.0003, which is a butterfly arbitrage, and no local volatility exists at that strike. A strike step of $\Delta K=5$ divides the effect of the same 0.01 error by 25, so the local volatility moves only from 20.2% to 20.5%. The coarser step has a cost of its own: it moves the error-free value from 20.1% to 20.2%. The positivity check on the denominator catches the 0.014 error but misses the 0.01 one, whose convexity is distorted but still positive. Comparing each strike with its neighbours catches both: one bad quote makes the local volatility zigzag from strike to strike, which a smooth smile never does. The cure is the Principle's: fit a smooth, arbitrage-free surface first, then differentiate it.

**What to report.** State the surface source and smoothing method, the local-volatility grid and any clipping, and the Heston parameters with the calibration error and Feller check. For simulations, give the paths, steps, scheme, seed, standard error and the bias measured against the semi-analytic price.""",
        "formula": '\\sigma_{\\text{loc}}^2(K,T)=\\frac{\\partial_TC+(r-q)K\\,\\partial_KC+qC}{\\tfrac12K^2\\,\\partial_{KK}C},\\qquad dv_t=\\kappa(\\theta-v_t)\\,dt+\\xi\\sqrt{v_t}\\,dW^2_t,\\quad dW^1_t\\,dW^2_t=\\rho\\,dt,\\quad 2\\kappa\\theta\\ge\\xi^2',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, sin, pi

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

def bs_call(s, k, t, vol, r):
    d1 = (log(s / k) + (r + 0.5 * vol * vol) * t) / (vol * sqrt(t))
    return s * phi(d1) - k * exp(-r * t) * phi(d1 - vol * sqrt(t))

def implied_vol(price, s, k, t, r):
    lo = 0.01
    hi = 1.0
    for i in range(40):
        mid = 0.5 * (lo + hi)
        if bs_call(s, k, t, mid, r) > price:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)

S = 100.0
r = 0.03

# Part 1. A known implied smile: sigma(y) = 0.20 - 0.10 y + 0.10 y^2, with y = ln(K / F_T).
def smile_vol(s, k, t):
    y = log(k / (s * exp(r * t)))
    return 0.20 - 0.10 * y + 0.10 * y * y

def grid_call(k, t):
    return bs_call(S, k, t, smile_vol(S, k, t), r)

# Dupire by central differences at T = 0.5, with dK = 1 and dT = 0.01.
t0 = 0.5
hk = 1.0
ht = 0.01
n_k = 0
for k in [90.0, 100.0, 110.0]:
    c_t = (grid_call(k, t0 + ht) - grid_call(k, t0 - ht)) / (2 * ht)
    c_k = (grid_call(k + hk, t0) - grid_call(k - hk, t0)) / (2 * hk)
    c_kk = (grid_call(k + hk, t0) - 2 * grid_call(k, t0) + grid_call(k - hk, t0)) / (hk * hk)
    local = sqrt((c_t + r * k * c_k) / (0.5 * k * k * c_kk))
    print(f"K={k:.0f} implied vol percent:", f"{smile_vol(S, k, t0) * 100:.2f}")
    print(f"K={k:.0f} dC/dT:", f"{c_t:.4f}")
    print(f"K={k:.0f} d2C/dK2:", f"{c_kk:.4f}")
    print(f"K={k:.0f} local vol percent:", f"{local * 100:.1f}")
    if n_k == 0:
        local90 = local
    if n_k == 2:
        local110 = local
    n_k += 1
implied_skew = smile_vol(S, 110.0, t0) - smile_vol(S, 90.0, t0)
print("Local skew over implied skew:", f"{(local110 - local90) / implied_skew:.2f}")

# Same smile, two deltas for the K = 100, T = 0.5 call.
vol_atm = smile_vol(S, 100.0, t0)
d1 = (log(S / 100.0) + (r + 0.5 * vol_atm * vol_atm) * t0) / (vol_atm * sqrt(t0))
vega = S * 0.3989422804014327 * exp(-0.5 * d1 * d1) * sqrt(t0)
y_atm = log(100.0 / (S * exp(r * t0)))
dvol_ds = -(-0.10 + 0.20 * y_atm) / S
print("Sticky-strike delta:", f"{phi(d1):.4f}")
print("Sticky-moneyness delta:", f"{phi(d1) + vega * dvol_ds:.4f}")
print("Hedge gap on 10,000 calls (shares):", f"{10000 * vega * dvol_ds:.0f}")

# Part 2. Heston by full-truncation Euler: 200 antithetic pairs, 12 monthly steps, T = 1.
v0 = 0.04
kappa = 2.0
theta = 0.04
xi = 0.5
rho = -0.7
print("Feller 2 kappa theta:", f"{2 * kappa * theta:.4f}")
print("Feller xi squared:", f"{xi * xi:.4f}")
T = 1.0
nstep = 12
npair = 200
dt = T / nstep
rc = sqrt(1 - rho * rho)
mudt = r * dt
hdt = 0.5 * dt
kdt = kappa * dt
twopi = 2.0 * pi
disc = exp(-r * T)
state = 2026
sum90 = 0.0
sum100 = 0.0
sq100 = 0.0
sum110 = 0.0
neg = 0
for i in range(npair):
    xa = 0.0
    va = v0
    xb = 0.0
    vb = v0
    for j in range(nstep):
        state = (1103515245 * state + 12345) % 2147483648
        u1 = (state + 0.5) / 2147483648
        state = (1103515245 * state + 12345) % 2147483648
        rad = sqrt(-2.0 * log(u1))
        ang = twopi * (state + 0.5) / 2147483648
        z1 = rad * cos(ang)
        w = rho * z1 + rc * rad * sin(ang)
        vp = max(va, 0.0)
        sv = sqrt(vp * dt)
        xa += mudt - hdt * vp + sv * z1
        va += kdt * (theta - vp) + xi * sv * w
        vp = max(vb, 0.0)
        sv = sqrt(vp * dt)
        xb += mudt - hdt * vp - sv * z1
        vb += kdt * (theta - vp) - xi * sv * w
        if va < 0:
            neg += 1
        if vb < 0:
            neg += 1
    sa = S * exp(xa)
    sb = S * exp(xb)
    sum90 += 0.5 * disc * (max(sa - 90.0, 0.0) + max(sb - 90.0, 0.0))
    pair = 0.5 * disc * (max(sa - 100.0, 0.0) + max(sb - 100.0, 0.0))
    sum100 += pair
    sq100 += pair * pair
    sum110 += 0.5 * disc * (max(sa - 110.0, 0.0) + max(sb - 110.0, 0.0))

price100 = sum100 / npair
se100 = sqrt((sq100 - npair * price100 * price100) / (npair - 1)) / sqrt(npair)
price90 = sum90 / npair
price110 = sum110 / npair
print("Variance steps below zero:", neg)
print("Heston MC call K=90:", f"{price90:.2f}")
print("Heston MC call K=100:", f"{price100:.2f}")
print("Standard error K=100:", f"{se100:.2f}")
print("Heston MC call K=110:", f"{price110:.2f}")
print("MC implied vol K=90 percent:", f"{implied_vol(price90, S, 90.0, T, r) * 100:.2f}")
print("MC implied vol K=100 percent:", f"{implied_vol(price100, S, 100.0, T, r) * 100:.2f}")
print("MC implied vol K=110 percent:", f"{implied_vol(price110, S, 110.0, T, r) * 100:.2f}")

# Recorded semi-analytic Heston prices (QuantLib 1.44 AnalyticHestonEngine, same inputs).
ref90 = 15.7717
ref100 = 8.9294
ref110 = 3.9785
print("Semi-analytic implied vol K=90 percent:", f"{implied_vol(ref90, S, 90.0, T, r) * 100:.2f}")
print("Semi-analytic implied vol K=100 percent:", f"{implied_vol(ref100, S, 100.0, T, r) * 100:.2f}")
print("Semi-analytic implied vol K=110 percent:", f"{implied_vol(ref110, S, 110.0, T, r) * 100:.2f}")
print("MC minus reference at K=100 in standard errors:", f"{(price100 - ref100) / se100:.2f}")

# When the model fails: one quote error at K = 100 (T = 0.5), and a wider strike step.
def dupire_err(k, err, step):
    c_t = (grid_call(k, t0 + ht) - grid_call(k, t0 - ht)) / (2 * ht)
    c_k = (grid_call(k + step, t0) - grid_call(k - step, t0)) / (2 * step)
    c_kk = (grid_call(k + step, t0) - 2 * (grid_call(k, t0) + err) + grid_call(k - step, t0)) / (step * step)
    num = c_t + r * k * c_k
    vol_loc = -1.0
    if c_kk > 0:
        if num > 0:
            vol_loc = sqrt(num / (0.5 * k * k * c_kk))
    return [c_kk, vol_loc]

up1 = dupire_err(100.0, 0.01, 1.0)
dn1 = dupire_err(100.0, -0.01, 1.0)
up14 = dupire_err(100.0, 0.014, 1.0)
wide0 = dupire_err(100.0, 0.0, 5.0)
wide1 = dupire_err(100.0, 0.01, 5.0)
print("Quote error 0.01 in vol points:", f"{0.01 / (vega / 100):.3f}")
print("Error +0.01: d2C/dK2:", f"{up1[0]:.4f}")
# A second difference of 0.0077 magnifies the normal-CDF approximation's error, so print whole percent.
print("Error +0.01: local vol percent:", f"{up1[1] * 100:.0f}")
print("Error -0.01: local vol percent:", f"{dn1[1] * 100:.1f}")
print("Error +0.014: d2C/dK2:", f"{up14[0]:.4f}")
print("Strike step 5, no error: local vol percent:", f"{wide0[1] * 100:.1f}")
print("Strike step 5, error +0.01: local vol percent:", f"{wide1[1] * 100:.1f}")""",
        "expected": None,
        "task": "Change two inputs and rerun the worksheet with the same seed. The desk's fitted smile becomes σ(y) = 0.25 − 0.20y + 0.10y² (still with y = ln(K/F_T) and T = 0.5), and the Heston volatility of variance falls to ξ = 0.3, with every other input unchanged. Report the implied and local volatilities at K = 90, 100 and 110 and the local-to-implied skew ratio; the sticky-strike and sticky-moneyness deltas at K = 100; the Feller check and the number of negative variance steps; and the Monte Carlo prices, their implied volatilities and the at-the-money standard error. The semi-analytic Heston references for ξ = 0.3 are 15.7504, 9.2425 and 4.5840. Then explain what lowering ξ did to the Heston smile, and why the negative-variance count fell but did not reach zero.",
        "solution": "Implied volatilities are 27.55%, 25.30% and 23.46%; Dupire gives local volatilities of 30.0%, 25.3% and 21.8%, and the skew ratio is 2.00. At K = 100 the sticky-strike delta is 0.5688 and the sticky-moneyness delta is 0.6252, because the steeper smile makes ∂σ/∂S = 0.00203 per point, twice the case's. Feller now holds: 2κθ = 0.16 is above ξ² = 0.09. The negative variance steps fall from 694 to 83. The simulated calls are 16.20, 9.51 (standard error 0.39) and 4.85, with implied volatilities of 22.55%, 20.25% and 18.85%. The references imply 21.08%, 19.56% and 18.17%, so the simulated at-the-money price is 0.68 standard errors above its reference. Lowering ξ makes variance less random. The skew from 90 to 110 shrinks from 4.56 to 2.91 volatility points in the references, and the at-the-money volatility rises from 18.75% toward √θ = 20%, because less randomness in variance means less gap between average volatility and the square root of average variance. The negative steps do not vanish: the Feller condition is a statement about the continuous process, while an Euler step adds a finite Gaussian shock that can overshoot zero whenever v is small.",
        "questions": [
            ("With r = q = 0, a smooth call surface has ∂C/∂T = 4.0 and ∂²C/∂K² = 0.02 at K = 100. What local volatility does Dupire's formula give there?", '20.0%', '14.1%', '28.3%', 'With r = q = 0, σ²_loc = ∂_T C / (½K² ∂_KK C) = 4.0/(0.5 × 10,000 × 0.02) = 4.0/100 = 0.04, so σ_loc = 20.0%. The figure 14.1% drops the ½ from the denominator, giving 4/200 = 0.02. The figure 28.3% makes the opposite error and doubles the variance to 0.08, as if the denominator were ¼K² ∂_KK C.'),
            ('A Heston calibration returns κ = 1.5, θ = 0.05 and ξ = 0.4. Which statement about the Feller condition is correct?', 'It fails, since 0.15 < 0.16, so variance can touch zero', 'It holds, since 0.15 > 0.08, so variance stays positive', 'It fails, so the model has no closed-form call price', 'Feller requires 2κθ ≥ ξ²: here 2 × 1.5 × 0.05 = 0.15 against 0.4² = 0.16, so it fails and the variance process can reach zero. Comparing 0.15 with ξ²/2 = 0.08 misstates the condition. The semi-analytic Heston price does not depend on Feller; the characteristic-function formula still applies, but a simulation scheme must handle zero variance.'),
            ("A call has a sticky-strike delta of 0.55 and a vega of 0.25 per volatility point. Under sticky moneyness, a one-point rise in spot raises this strike's implied volatility by 0.12 volatility points. What is the sticky-moneyness delta?", '0.58', '0.52', '0.55', "Sticky-moneyness delta = Δ_BS + vega × ∂σ/∂S = 0.55 + 0.25 × 0.12 = 0.58. The figure 0.52 subtracts the smile term, as if volatility fell when spot rose, and 0.55 ignores the smile's motion altogether, which is the sticky-strike answer to a different question."),
            ('A local-volatility model and a Heston model are both calibrated closely to the same surface of European option prices. What follows?', "They agree on today's vanillas but can differ on deltas and on barrier prices", 'They agree on barrier prices, since a barrier is priced off the same vanilla surface', 'They agree on deltas, since each delta is the slope of the same calibrated price', "Dupire's construction fits every strike and expiry, and Heston can be close, so both reproduce today's vanillas. What they do not share is the dynamics: local volatility's forward smile flattens while Heston regenerates its skew, so path-dependent prices such as barriers and forward starts differ. A barrier depends on the paths, which today's vanilla surface does not pin down. A delta depends on how each model moves the smile when spot moves, not only on today's prices, so the two models' deltas differ too."),
        ],
        "references": [
            ('Heston 1993 · A closed-form solution for options with stochastic volatility with applications to bond and currency options (Review of Financial Studies)', 'https://doi.org/10.1093/rfs/6.2.327'),
            ("Gatheral 2006 · The Volatility Surface: A Practitioner's Guide (Wiley)", 'https://doi.org/10.1002/9781119202073'),
        ],
        "terms": [
            ('Local volatility', "A volatility that depends only on the current price and time, chosen so that the model reproduces every quoted European option price. Dupire's formula computes it from the slopes and curvature of the call-price surface."),
            ('Feller condition', 'The inequality 2κθ ≥ ξ² for a square-root variance process. When it holds, variance stays strictly positive; when it fails, variance can touch zero and simulation schemes must handle it.'),
            ('Sticky moneyness', "The assumption that implied volatility stays fixed at a given strike-to-forward ratio as the underlying moves, so the smile travels with spot. Its delta adds vega times the smile's slope to the Black–Scholes delta."),
        ],
    },
    {
        "id": '28.4',
        "part": 1,
        "title": 'SABR, SVI and static-arbitrage checks on a volatility surface',
        "objective": "Compute SABR implied volatilities with Hagan's formula and Obłój's correction, fit the roles of SABR and SVI parameters, and test a surface for butterfly and calendar arbitrage.",
        "principle": r"""Lesson 28.3 modeled the smile through dynamics. A desk also needs a fast, parametric smile, to interpolate between quotes, to feed risk systems and to check for arbitrage before anything is priced off it. SABR and SVI are the two standard choices, and they answer different questions.

**SABR dynamics.** Hagan, Kumar, Lesniewski and Woodward (2002) model a forward $F$, which has no drift under its own pricing measure, with a stochastic volatility:
$$dF_t=\alpha_tF_t^{\beta}\,dW^1_t,\qquad d\alpha_t=\nu\,\alpha_t\,dW^2_t,\qquad dW^1_t\,dW^2_t=\rho\,dt.$$
- **$\beta\in[0,1]$, the backbone.** With $\beta=1$ the forward is lognormal, and with $\beta=0$ it is normal. Desks often fix $\beta$ by convention, because in a single slice $\beta$ and $\rho$ both produce skew and are hard to separate.
- **$\alpha$, the volatility level,** in units of $F^{1-\beta}$. To leading order the at-the-money volatility is $\alpha/F^{1-\beta}$.
- **$\rho$, the spot–volatility correlation,** which mainly sets the skew.
- **$\nu$, the volatility of volatility,** which mainly sets the curvature.

**Hagan's approximation.** A singular-perturbation expansion gives the Black implied volatility in closed form. With $x=\ln(F/K)$, $z=\tfrac{\nu}{\alpha}(FK)^{\frac{1-\beta}{2}}x$ and $\chi(z)=\ln\!\big[(\sqrt{1-2\rho z+z^2}+z-\rho)/(1-\rho)\big]$, their equation (2.17a) is
$$\sigma_B=\frac{\alpha}{(FK)^{\frac{1-\beta}{2}}\Big[1+\tfrac{(1-\beta)^2}{24}x^2+\tfrac{(1-\beta)^4}{1920}x^4\Big]}\,\frac{z}{\chi(z)}\Big[1+\Big(\tfrac{(1-\beta)^2\alpha^2}{24(FK)^{1-\beta}}+\tfrac{\rho\beta\nu\alpha}{4(FK)^{\frac{1-\beta}{2}}}+\tfrac{2-3\rho^2}{24}\nu^2\Big)T\Big],$$
where $z/\chi(z)=1$ at the money. Obłój (2008) compared the leading, maturity-independent term of Hagan's general expansion with the rigorous small-time limit of Berestycki, Busca and Florent (2004). For $\beta<1$ the two disagree, and Hagan's general form is inconsistent as $\beta\to1$. Obłój's corrected volatility keeps Hagan's time correction but replaces the leading term:
$$\sigma_B^{\text{corr}}=\frac{\nu x}{\chi(\hat z)}\Big[1+(\cdots)\,T\Big],\qquad \hat z=\frac{\nu}{\alpha}\,\frac{F^{1-\beta}-K^{1-\beta}}{1-\beta}.$$
His footnote 4 notes that the simplified formula above, Hagan's (2.17a), does not share the $\beta\to1$ inconsistency. His numerical tests compare the correction with Hagan's general formula (A.65), not with (2.17a). Against the general formula, the corrected term removed the negative prices it can give at low strikes and long maturities, or pushed them to lower strikes. Against the simplified formula used here, the correction need not help. Both are short-maturity expansions. Treat their wings at long maturities as suspect, and check them.

**SVI.** Gatheral's stochastic-volatility-inspired parameterization describes one expiry's total implied variance $w(k)=\sigma_{\text{imp}}^2(k)\,T$ as a function of log forward moneyness $k=\ln(K/F_T)$:
$$w(k)=a+b\Big\{\rho\,(k-m)+\sqrt{(k-m)^2+\sigma^2}\Big\}.$$
Here $a$ sets the level, $b$ the steepness of the wings, $\rho$ their asymmetry, $m$ a horizontal shift and $\sigma$ the roundness at the vertex. The wings are straight lines in $k$ with slopes $b(1-\rho)$ on the left and $b(1+\rho)$ on the right. Total variance must stay non-negative, so the minimum, $a+b\sigma\sqrt{1-\rho^2}$, must be at least zero.

**Static arbitrage.** A surface is usable only if no static portfolio of its options earns money for nothing.
- **Butterfly arbitrage** within an expiry: call prices must be convex in strike, which means the risk-neutral density is non-negative. Gatheral and Jacquier (2014) show that a slice is free of butterfly arbitrage exactly when, together with a technical condition in the right wing,
$$g(k)=\Big(1-\frac{k\,w'}{2w}\Big)^2-\frac{w'^2}{4}\Big(\frac1w+\frac14\Big)+\frac{w''}{2}\ \ge 0\quad\text{for all }k.$$
The density of $k$ is $g(k)\,e^{-d_-^2/2}/\sqrt{2\pi w}$, with $d_-=-k/\sqrt{w}-\sqrt{w}/2$. So $g$ is the density up to a positive factor, and it can be computed from the fitted parameters without pricing a single option.
- **Calendar arbitrage** across expiries: at each fixed forward moneyness $k$, total variance must not decrease with maturity, so $\partial_Tw(k,T)\ge0$. Otherwise a longer-dated option would be worth less than a shorter one on the same terms.

Gatheral and Jacquier also give a surface parameterization (SSVI), with explicit conditions on its parameters that rule out both kinds of arbitrage.

**Evidence.** Theoretical models: Hagan's expansion and SVI are evaluated at fictional parameters, not calibrated to market quotes, and the arbitrage checks are exact consequences of the theory. The comparison of two SABR fits in the workflow is a synthetic experiment.""",
        "case": r"""Cedar Capital's options desk marks a one-year smile on a forward of $F=100$ and checks every slice before risk systems may use it. Prices below are undiscounted forward prices, per 100 of forward.

**Step 1: a SABR smile.** With $T=1$, $\beta=0.5$, $\alpha=2.0$, $\rho=-0.3$ and $\nu=0.4$, Hagan's formula gives 23.13%, 21.47%, 20.18%, 19.24% and 18.62% at strikes 80, 90, 100, 110 and 120. At the money, the leading term is $\alpha/F^{0.5}=20\%$. The time correction multiplies it by $1+0.00895$: three terms, 0.00042 from the backbone, −0.00300 from $\rho\nu$ and 0.01153 from $\nu^2$.

**Step 2: Obłój's correction.** At $K=80$ the corrected formula gives 23.1270% against Hagan's 23.1259%, a difference of 0.001 volatility points. For a one-year smile on these parameters the correction does not matter; it was derived for, and matters in, the regions where the expansion strains.

**Step 3: what each parameter does.** Measure skew as $\sigma(90)-\sigma(110)$ and curvature as $\sigma(90)+\sigma(110)-2\sigma(100)$, both in volatility points.
- **Base:** skew 2.23, curvature 0.35.
- **$\rho=0$:** skew 1.04, curvature 0.33. The correlation drives the skew and leaves the curvature almost unchanged. What skew remains comes from the backbone $\beta=0.5$.
- **$\nu=0.2$:** skew 1.61, curvature 0.15. Halving the volatility of volatility more than halves the curvature, and it trims the skew too, because the skew term involves the product $\rho\nu$.

**Step 4: the long-maturity, low-strike limit.** Keep the parameters but set $T=10$. The butterfly $C(10)-2C(15)+C(20)$ costs −0.0514 under Hagan's formula and −0.0518 under the corrected one. Both imply a negative density near $K=15$. The correction does not help here, as expected: Obłój's gains were measured against Hagan's general formula, not the simplified one. At $K=30$ the butterfly is positive again, 0.0169. On these inputs neither expansion is valid in the far left wing, and a check catches it.

**Step 5: an SVI slice that passes.** The desk's one-year SVI slice has $a=0.02$, $b=0.1$, $\rho=-0.4$, $m=0.05$ and $\sigma=0.2$. Its minimum total variance is 0.03833, which is positive. At $k=-0.4$, 0 and 0.4, the total variances are 0.0872, 0.0426 and 0.0463, which are implied volatilities of 29.54%, 20.64% and 21.52%. On a grid of $k$ from −1 to 1 in steps of 0.05, the smallest $g(k)$ is 0.3211, so there is no butterfly arbitrage on the grid.

**Step 6: a slice that fails.** A hypothetical slice fitted to a few upside quotes has $a=0.03$, $b=0.25$, $\rho=0.9$, $m=0.1$ and $\sigma=0.08$. Its $g(k)$ falls to −0.1196 at $k=0.30$. Pricing confirms it. Butterflies with 5-point wings cost −0.0145 at $K=130$, −0.0116 at 140 and −0.0061 at 150, though 0.0710 at 120. The passing slice gives 0.1260, 0.0584 and 0.0281 at the same strikes. A negative butterfly pays you to own a payoff that is never negative, so the slice must be refitted with constraints before use.

**Step 7: a calendar check.** A six-month slice ($a=0.01$, $b=0.15$, $\rho=-0.9$, $m=0$, $\sigma=0.1$) is compared with the one-year slice at the same forward moneyness. At $k=0$ and $k=0.4$ total variance rises with maturity, from 0.0250 to 0.0426 and from 0.0178 to 0.0463. At $k=-0.4$ it falls, from 0.1258 to 0.0872. The six-month put wing is too rich relative to the one-year: a calendar arbitrage in the left wing that no single-slice check can see.""",
        "workflow": r"""**Tools.** QuantLib implements Hagan's formula. Note the argument order, with $\nu$ before $\rho$:

```python
import QuantLib as ql
vol = ql.sabrVolatility(90.0, 100.0, 1.0, 2.0, 0.5, 0.4, -0.3)   # strike, forward, T, alpha, beta, nu, rho
print(vol)   # 0.214670, Step 1
```

Fit SVI with `scipy.optimize.least_squares` on total variance, not on volatility, with bounds $b\ge0$, $|\rho|<1$ and $\sigma>0$, and weights that reflect bid–ask widths. Then evaluate $g(k)$ on a fine grid that reaches well into both wings. For SABR, calibrate $\alpha$, $\rho$ and $\nu$ per expiry with $\beta$ fixed, and invert the at-the-money relation for $\alpha$ so that the at-the-money quote is matched exactly.

**Diagnostics.**
- **$g(k)$ on a grid** for every SVI slice. Butterflies on a strike grid for any other parameterization, including SABR in the wings.
- **Calendar check:** total variance non-decreasing in maturity at each fixed $k$, using forward moneyness rather than strike, so that rates and dividends do not create false alarms.
- **Repricing:** the fitted surface must reproduce the input quotes within their bid–ask spreads. Report the worst miss, not the average.
- **Stability:** refit on yesterday's quotes and compare the parameters. Large jumps for a similar fit mean the parameters are weakly identified, as with $\beta$ and $\rho$ in SABR.

**Failure modes.**
- **Fitting vols with equal weights.** Wing quotes are wide and noisy; equal weights let them bend the at-the-money region.
- **Extrapolating past the last strike** with an expansion, as in Step 4, or with an unconstrained SVI wing.
- **Checking slices but not the surface.** Step 7's arbitrage is invisible to any single-slice check.
- **Low or negative rates.** Lognormal SABR cannot price strikes at or below zero. Shifted or normal SABR variants exist for that case (Lesson 28.7 meets normal volatility quotes).
- **Treating an arbitrage-free fit as a model.** SABR and SVI describe today's surface. How it moves when spot moves is the question of Lesson 28.3.

**When the model fails.** The case fixed $\beta=0.5$ by convention, and one smile cannot test that choice. Refit the same smile with $\beta=1$. Matching the at-the-money volatility and the 90–110 skew exactly, with $\nu$ unchanged, gives $\rho=-0.5590$ and $\alpha=0.2026$, and at the five strikes from 80 to 120 the two smiles differ by at most 0.22 volatility points. The risk numbers still differ. Bumping the forward with $\alpha$ held fixed gives the 100-strike option a delta of 0.5442 under $\beta=0.5$ and 0.5843 under $\beta=1$. With $\alpha$ fixed, a fall of the forward to 90 moves the at-the-money volatility to 21.27% under one fit and leaves it at 20.18% under the other. The model itself says $\alpha$ should move too: its shocks are correlated with the forward's, so when the forward moves by $\delta F$, $\alpha$ is expected to move by about $\rho\nu\,\delta F/F^{\beta}$. Moving $\alpha$ that way brings the two deltas to 0.4963 and 0.4970, and the two volatilities at 90 to 22.54% and 22.38%. A fixed-$\alpha$ delta therefore reports the $\beta$ convention as much as the market. The diagnostic is to compute delta both ways, and under more than one $\beta$. A hedge that changes with $\beta$ while the smile does not is resting on a parameter that today's quotes cannot identify.

**What to report.** Give the parameters per expiry, the fitting weights, the worst repricing error, the minimum of $g(k)$ and the grid it was taken on, the calendar check across expiries, and any strikes where an expansion was overridden or clipped.""",
        "formula": '\\sigma_B=\\frac{\\alpha}{(FK)^{\\frac{1-\\beta}{2}}\\big[1+\\frac{(1-\\beta)^2}{24}x^2+\\frac{(1-\\beta)^4}{1920}x^4\\big]}\\,\\frac{z}{\\chi(z)}\\Big[1+\\Big(\\tfrac{(1-\\beta)^2\\alpha^2}{24(FK)^{1-\\beta}}+\\tfrac{\\rho\\beta\\nu\\alpha}{4(FK)^{\\frac{1-\\beta}{2}}}+\\tfrac{2-3\\rho^2}{24}\\nu^2\\Big)T\\Big],\\quad w(k)=a+b\\big\\{\\rho(k-m)+\\sqrt{(k-m)^2+\\sigma^2}\\big\\},\\quad g(k)\\ge0,\\quad \\partial_Tw\\ge0',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp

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

# Undiscounted Black call on a forward f, with total variance w = vol^2 T.
def black_w(f, k, w):
    sd = sqrt(w)
    d1 = (log(f / k) + 0.5 * w) / sd
    return f * phi(d1) - k * phi(d1 - sd)

# Hagan et al. (2002) lognormal SABR approximation, eq. (2.17a).
def sabr_hagan(f, k, t, alpha, beta, rho, nu):
    x = log(f / k)
    fk = (f * k) ** ((1 - beta) / 2)
    z = nu / alpha * fk * x
    ratio = 1.0
    if abs(z) > 1e-12:
        ratio = z / log((sqrt(1 - 2 * rho * z + z * z) + z - rho) / (1 - rho))
    lead = alpha / (fk * (1 + (1 - beta) ** 2 / 24 * x * x + (1 - beta) ** 4 / 1920 * x ** 4))
    corr = (1 - beta) ** 2 / 24 * alpha * alpha / (fk * fk) + 0.25 * rho * beta * nu * alpha / fk + (2 - 3 * rho * rho) / 24 * nu * nu
    return lead * ratio * (1 + corr * t)

# Oblój (2008): replace the leading term by nu x / chi(z), z = nu (f^(1-b) - k^(1-b)) / (alpha (1-b)).
def sabr_obloj(f, k, t, alpha, beta, rho, nu):
    x = log(f / k)
    fk = (f * k) ** ((1 - beta) / 2)
    lead = alpha * k ** (beta - 1)
    if abs(x) > 1e-12:
        z = nu / alpha * (f ** (1 - beta) - k ** (1 - beta)) / (1 - beta)
        lead = nu * x / log((sqrt(1 - 2 * rho * z + z * z) + z - rho) / (1 - rho))
    corr = (1 - beta) ** 2 / 24 * alpha * alpha / (fk * fk) + 0.25 * rho * nu * alpha * beta / fk + (2 - 3 * rho * rho) / 24 * nu * nu
    return lead * (1 + corr * t)

F = 100.0
T = 1.0
beta = 0.5
alpha = 2.0
rho = -0.3
nu = 0.4
for k in [80.0, 90.0, 100.0, 110.0, 120.0]:
    print(f"SABR vol K={k:.0f} percent:", f"{sabr_hagan(F, k, T, alpha, beta, rho, nu) * 100:.2f}")
print("Hagan vol K=80, 4 decimals:", f"{sabr_hagan(F, 80.0, T, alpha, beta, rho, nu) * 100:.4f}")
print("Corrected vol K=80, 4 decimals:", f"{sabr_obloj(F, 80.0, T, alpha, beta, rho, nu) * 100:.4f}")

# Parameter roles: skew = vol(90) - vol(110); curvature = vol(90) + vol(110) - 2 vol(100).
def shape(rh, vv):
    a = sabr_hagan(F, 90.0, T, alpha, beta, rh, vv)
    b = sabr_hagan(F, 100.0, T, alpha, beta, rh, vv)
    c = sabr_hagan(F, 110.0, T, alpha, beta, rh, vv)
    return [100 * (a - c), 100 * (a + c - 2 * b)]
base = shape(rho, nu)
flat = shape(0.0, nu)
calm = shape(rho, 0.2)
print("Skew, base:", f"{base[0]:.2f}")
print("Curvature, base:", f"{base[1]:.2f}")
print("Skew, rho = 0:", f"{flat[0]:.2f}")
print("Curvature, rho = 0:", f"{flat[1]:.2f}")
print("Skew, nu = 0.2:", f"{calm[0]:.2f}")
print("Curvature, nu = 0.2:", f"{calm[1]:.2f}")

# Low strikes, long maturity: butterflies C(K-5) - 2C(K) + C(K+5) at T = 10.
def sabr_fly(k, t, corrected):
    vols = [0.0, 0.0, 0.0]
    if corrected:
        vols = [sabr_obloj(F, k - 5, t, alpha, beta, rho, nu), sabr_obloj(F, k, t, alpha, beta, rho, nu), sabr_obloj(F, k + 5, t, alpha, beta, rho, nu)]
    else:
        vols = [sabr_hagan(F, k - 5, t, alpha, beta, rho, nu), sabr_hagan(F, k, t, alpha, beta, rho, nu), sabr_hagan(F, k + 5, t, alpha, beta, rho, nu)]
    return black_w(F, k - 5, vols[0] ** 2 * t) - 2 * black_w(F, k, vols[1] ** 2 * t) + black_w(F, k + 5, vols[2] ** 2 * t)
print("T=10 butterfly at K=15, Hagan:", f"{sabr_fly(15.0, 10.0, False):.4f}")
print("T=10 butterfly at K=15, corrected:", f"{sabr_fly(15.0, 10.0, True):.4f}")
print("T=10 butterfly at K=30, Hagan:", f"{sabr_fly(30.0, 10.0, False):.4f}")

# SVI raw slice: w(k) = a + b (rho (k - m) + sqrt((k - m)^2 + s^2)), k = ln(K/F), total variance.
def svi(k, p):
    return p[0] + p[1] * (p[2] * (k - p[3]) + sqrt((k - p[3]) ** 2 + p[4] ** 2))

def svi_g(k, p):
    root = sqrt((k - p[3]) ** 2 + p[4] ** 2)
    w = svi(k, p)
    w1 = p[1] * (p[2] + (k - p[3]) / root)
    w2 = p[1] * p[4] * p[4] / root ** 3
    return (1 - k * w1 / (2 * w)) ** 2 - w1 * w1 / 4 * (1 / w + 0.25) + w2 / 2

good = [0.02, 0.1, -0.4, 0.05, 0.2]
bad = [0.03, 0.25, 0.9, 0.1, 0.08]
print("Good slice minimum total variance:", f"{good[0] + good[1] * good[4] * sqrt(1 - good[2] ** 2):.5f}")
for k in [-0.4, 0.0, 0.4]:
    print(f"Good slice k={k:.1f} total variance:", f"{svi(k, good):.4f}")
    print(f"Good slice k={k:.1f} vol percent:", f"{sqrt(svi(k, good) / T) * 100:.2f}")
g_good = 10.0
g_bad = 10.0
k_bad = 0.0
for i in range(41):
    k = -1.0 + 0.05 * i
    g_good = min(g_good, svi_g(k, good))
    gb = svi_g(k, bad)
    if gb < g_bad:
        g_bad = gb
        k_bad = k
print("Good slice min g on [-1, 1]:", f"{g_good:.4f}")
print("Bad slice min g on [-1, 1]:", f"{g_bad:.4f}")
print("Bad slice k at min g:", f"{k_bad:.2f}")
for kk in [120.0, 130.0, 140.0, 150.0]:
    fly_bad = black_w(F, kk - 5, svi(log((kk - 5) / F), bad)) - 2 * black_w(F, kk, svi(log(kk / F), bad)) + black_w(F, kk + 5, svi(log((kk + 5) / F), bad))
    fly_good = black_w(F, kk - 5, svi(log((kk - 5) / F), good)) - 2 * black_w(F, kk, svi(log(kk / F), good)) + black_w(F, kk + 5, svi(log((kk + 5) / F), good))
    print(f"Butterfly K={kk:.0f}, bad slice:", f"{fly_bad:.4f}")
    print(f"Butterfly K={kk:.0f}, good slice:", f"{fly_good:.4f}")

# Calendar check: total variance must not fall from T = 0.5 to T = 1 at any k.
short = [0.01, 0.15, -0.9, 0.0, 0.1]
for k in [-0.4, 0.0, 0.4]:
    print(f"Total variance k={k:.1f}, T=0.5:", f"{svi(k, short):.4f}")
    print(f"Total variance k={k:.1f}, T=1:", f"{svi(k, good):.4f}")

# When the model fails: refit the same smile with beta = 1, matching the at-the-money vol and the
# 90-110 skew with nu unchanged. At beta = 1 the at-the-money equation is quadratic in alpha.
atm0 = sabr_hagan(F, F, T, alpha, beta, rho, nu)
skew0 = sabr_hagan(F, 90.0, T, alpha, beta, rho, nu) - sabr_hagan(F, 110.0, T, alpha, beta, rho, nu)

def alpha_beta1(rh):
    qa = 0.25 * rh * nu * T
    qb = 1 + (2 - 3 * rh * rh) / 24 * nu * nu * T
    return 2 * atm0 / (qb + sqrt(qb * qb + 4 * qa * atm0))

lo = -0.99
hi = 0.5
for i in range(50):
    mid = 0.5 * (lo + hi)
    a_mid = alpha_beta1(mid)
    if sabr_hagan(F, 90.0, T, a_mid, 1.0, mid, nu) - sabr_hagan(F, 110.0, T, a_mid, 1.0, mid, nu) > skew0:
        lo = mid
    else:
        hi = mid
rho1 = 0.5 * (lo + hi)
alpha1 = alpha_beta1(rho1)
gap_max = 0.0
for k in [80.0, 90.0, 100.0, 110.0, 120.0]:
    gap_max = max(gap_max, abs(sabr_hagan(F, k, T, alpha1, 1.0, rho1, nu) - sabr_hagan(F, k, T, alpha, beta, rho, nu)))
print("Beta 1 refit rho:", f"{rho1:.4f}")
print("Beta 1 refit alpha:", f"{alpha1:.4f}")
print("Largest vol gap K=80 to 120, points:", f"{gap_max * 100:.2f}")

# Delta of the undiscounted 100-strike call by central bumps of the forward (h = 0.5, so 2h = 1).
# Fixed alpha, or alpha moved by rho nu dF / F^beta, its expected change given the move in F.
def sabr_delta(a, b, rh, comove):
    da = 0.0
    if comove:
        da = rh * nu * 0.5 / F ** b
    v_up = sabr_hagan(F + 0.5, 100.0, T, a + da, b, rh, nu)
    v_dn = sabr_hagan(F - 0.5, 100.0, T, a - da, b, rh, nu)
    return black_w(F + 0.5, 100.0, v_up * v_up * T) - black_w(F - 0.5, 100.0, v_dn * v_dn * T)

print("Fixed-alpha delta K=100, beta 0.5:", f"{sabr_delta(alpha, beta, rho, False):.4f}")
print("Fixed-alpha delta K=100, beta 1:", f"{sabr_delta(alpha1, 1.0, rho1, False):.4f}")
print("Co-moved delta K=100, beta 0.5:", f"{sabr_delta(alpha, beta, rho, True):.4f}")
print("Co-moved delta K=100, beta 1:", f"{sabr_delta(alpha1, 1.0, rho1, True):.4f}")
print("ATM vol at F=90, alpha fixed, beta 0.5:", f"{sabr_hagan(90.0, 90.0, T, alpha, beta, rho, nu) * 100:.2f}")
print("ATM vol at F=90, alpha fixed, beta 1:", f"{sabr_hagan(90.0, 90.0, T, alpha1, 1.0, rho1, nu) * 100:.2f}")
print("ATM vol at F=90, alpha co-moved, beta 0.5:", f"{sabr_hagan(90.0, 90.0, T, alpha - rho * nu * 10.0 / F ** beta, beta, rho, nu) * 100:.2f}")
print("ATM vol at F=90, alpha co-moved, beta 1:", f"{sabr_hagan(90.0, 90.0, T, alpha1 - rho1 * nu * 10.0 / F, 1.0, rho1, nu) * 100:.2f}")""",
        "expected": None,
        "task": "The desk refits after a sell-off. SABR becomes α = 2.0, β = 0.5, ρ = −0.5 and ν = 0.6 on F = 100 and T = 1. Report Hagan's volatilities at strikes 80 to 120, the corrected volatility at 80, the skew and curvature, and the T = 10 butterflies at K = 15 and K = 30 under both formulas. The one-year SVI slice becomes a = 0.02, b = 0.15, ρ = −0.6, m = 0 and σ = 0.15. Report its minimum total variance, its total variances and volatilities at k = −0.4, 0 and 0.4, and the smallest g(k) on the same grid. Then repeat the calendar check against the unchanged six-month slice. Explain why the long-dated SABR wing got worse, and say what you would change to remove the calendar arbitrage.",
        "solution": "SABR gives 25.33%, 22.53%, 20.23%, 18.53% and 17.49% at strikes 80 to 120. The corrected volatility at 80 is 25.3322% against Hagan's 25.3299%, still only 0.002 points apart. Skew is 4.00 and curvature 0.59 volatility points, both larger than in the case, because ρ is more negative and ν larger. At T = 10 the butterfly at K = 15 costs −0.2056 under Hagan's formula and −0.2137 under the corrected one, and at K = 30 it is still negative: −0.0760 and −0.0719. The SVI slice has minimum total variance 0.02 + 0.15 × 0.15 × √(1 − 0.36) = 0.0380. Its total variances are 0.1201, 0.0425 and 0.0481 at k = −0.4, 0 and 0.4, which are volatilities of 34.65%, 20.62% and 21.93%. Its smallest g on the grid is 0.2404, so it is free of butterfly arbitrage there. Against the six-month slice, total variance still falls at k = −0.4, from 0.1258 to 0.1201, while it rises at k = 0 (0.0250 to 0.0425) and at k = 0.4 (0.0178 to 0.0481), so the left-wing calendar arbitrage remains, though smaller. The long-dated SABR wing got worse because a larger ν and a more negative ρ make the expansion's error grow faster with ν²T and with distance from the money. The negative-density region therefore spreads to higher strikes, out to K = 30. To remove the calendar arbitrage, fit the two slices jointly with the constraint w(k, 1) ≥ w(k, 0.5) at every k, for example with an SSVI surface. Alternatively, lower the six-month slice's left wing (b or ρ) until its total variance at k = −0.4 is below the one-year value.",
        "questions": [
            ('A SABR smile has α = 0.8, β = 0.7 and a forward of F = 100. Ignoring the time correction, what is its at-the-money implied volatility?', '20.1%', '3.18%', '8.00%', 'To leading order the at-the-money volatility is α/F^(1−β) = 0.8/100^0.3 = 0.8/3.981 = 20.1%. The figure 3.18% divides by F^β = 100^0.7 = 25.12 instead. The figure 8.00% divides by √F, which is right only when β = 0.5.'),
            ('At k = 0, a three-month SVI slice has total variance 0.012, and the six-month slice from the same fit has 0.010. What does this show?', 'Calendar arbitrage: total variance must not fall as maturity rises', 'No arbitrage: it is implied volatility that must rise with maturity', 'Butterfly arbitrage: the density at the money must be negative', 'Calendar no-arbitrage requires total variance w = σ²T to be non-decreasing in T at fixed forward moneyness. Here it falls from 0.012 to 0.010, so the longer option is too cheap relative to the shorter one. Implied volatility may fall with T as long as total variance w rises. Here it falls from √(0.012/0.25) = 21.9% to √(0.010/0.5) = 14.1%, which is too far, because w falls. A butterfly check concerns convexity within one slice, which this comparison does not test.'),
            ('At k = 0.5, an SVI slice has w = 0.05, w′ = 0.3 and w″ = 0. What is the Gatheral–Jacquier g(k) there, and what does it imply?', '−0.2056: butterfly arbitrage near that strike', '0.2500: no butterfly arbitrage near that strike', '0.7056: no butterfly arbitrage near that strike', 'g = (1 − k w′/(2w))² − (w′²/4)(1/w + 1/4) + w″/2 = (1 − 0.5 × 0.3/0.1)² − 0.0225 × 20.25 + 0 = 0.25 − 0.4556 = −0.2056. A negative g means a negative risk-neutral density, so butterflies around that strike have negative prices. The figure 0.2500 keeps only the first term, and 0.7056 adds the middle term instead of subtracting it.'),
            ("Undiscounted calls on one expiry are quoted at 7.10, 4.20 and 1.20 for strikes 95, 100 and 105. What is the butterfly's price, and what follows?", '−0.10: buy it and collect 0.10 for a payoff that is never negative', '+0.10: an ordinary butterfly, so the three quotes are consistent', '−0.10: sell it, because a negative price means the payoff is negative', 'The butterfly C(95) − 2C(100) + C(105) = 7.10 − 8.40 + 1.20 = −0.10. Its payoff at expiry is a tent that is never negative, so buying it at −0.10 means being paid 0.10 today for a non-negative payoff: a static arbitrage, which means call prices are not convex in strike. The price is −0.10, not +0.10, and a negative price does not make the payoff negative.'),
        ],
        "references": [
            ('Obłój 2008 · Fine-tune your smile: correction to Hagan et al. (arXiv 0708.0998)', 'https://arxiv.org/abs/0708.0998'),
            ('Gatheral and Jacquier 2014 · Arbitrage-free SVI volatility surfaces (Quantitative Finance)', 'https://doi.org/10.1080/14697688.2013.819986'),
        ],
        "terms": [
            ('Total implied variance', 'Implied volatility squared times time to expiry. It must not decrease with maturity at a fixed forward moneyness, and SVI models it directly.'),
            ('Butterfly arbitrage', 'A violation of convexity of call prices in strike: a long butterfly with a payoff that is never negative trades at a negative price. It is equivalent to a negative risk-neutral density.'),
            ('Calendar arbitrage', 'A surface in which a longer-dated option costs less than a shorter-dated one on the same forward moneyness, shown by total variance falling as maturity rises.'),
        ],
    },
    {
        "id": '28.5',
        "part": 2,
        "title": 'Barrier, Asian and digital options: closed forms, monitoring and Greeks',
        "objective": 'Price a down-and-out call in closed form, correct it for discrete monitoring, price a geometric Asian option, and explain why digital and barrier Greeks become unhedgeable near a discontinuity.',
        "principle": r"""Lessons 28.1 and 28.2 priced payoffs that depend only on the final price or on an exercise decision. Exotic options depend on the path, through the minimum, the average or a single crossing. Under Black–Scholes–Merton several have closed forms. These serve as prices, as benchmarks for simulation (Lesson 28.6) and as a way to see where hedging becomes impossible in practice.

**The barrier family.** A knock-out dies, and a knock-in comes alive, the first time the price touches a barrier $H$. With up or down, in or out, and call or put there are eight single-barrier types, and a rebate may be paid on knock-out. **In–out parity:** a knock-in plus the matching knock-out, with the same strike, barrier, monitoring and no rebate, equals the vanilla option, because on every path exactly one of them is alive at expiry. A barrier is **regular** when it sits where the payoff is already zero, like a down barrier below a call's strike. It is **reverse** when it sits where the payoff is positive, like an up-and-out call with $H>K$. There, the payoff jumps from $H-K$ to zero at the barrier.

**The down-and-out call.** Merton (1973) priced a down-and-out call by solving the pricing equation of Lesson 28.1 with the boundary condition $V(H,t)=0$. The **method of images** gives the answer in one line. Let $\lambda=(r-q+\tfrac12\sigma^2)/\sigma^2$. If $V(S,t)$ solves the pricing equation, so does $(H/S)^{2\lambda-2}\,V(H^2/S,t)$. The reflected term equals $V(H,t)$ at $S=H$, so subtracting it from the vanilla call makes the price vanish on the barrier. For $H\le K$,
$$C_{\text{do}}(S)=C(S)-\Big(\frac{H}{S}\Big)^{2\lambda-2}C\Big(\frac{H^2}{S}\Big),$$
where $C$ is the vanilla call with the same strike and expiry. The subtracted term is therefore the down-and-in call. Written out,
$$C_{\text{di}}=Se^{-qT}\Big(\frac HS\Big)^{2\lambda}N(y)-Ke^{-rT}\Big(\frac HS\Big)^{2\lambda-2}N(y-\sigma\sqrt T),\qquad y=\frac{\ln\big(H^2/(SK)\big)}{\sigma\sqrt T}+\lambda\sigma\sqrt T.$$
The image $H^2/S$ is the spot reflected across the barrier in log space, and the weight corrects for the drift.

**Discrete monitoring.** Contracts check the barrier at specified times, such as daily closes or fixings. A path can cross the barrier and come back between two observations, so a discretely monitored knock-out is worth more than a continuous one, and a knock-in less. Broadie, Glasserman and Kou (1997) showed that, with $m$ monitoring dates $\Delta t$ apart, the discrete price equals the continuous price at a shifted barrier, up to an error that vanishes faster than $1/\sqrt m$:
$$H_{\text{adj}}=H\,e^{\pm\beta\sigma\sqrt{\Delta t}},\qquad \beta=-\zeta(\tfrac12)/\sqrt{2\pi}\approx0.5826,$$
where $\zeta$ is the Riemann zeta function. The barrier moves away from spot: up for an up barrier, down for a down barrier. The correction is cheap.

**Asian options.** An Asian call pays $\max(A-K,0)$, where $A$ is the arithmetic average of $n$ fixings. That average has no closed-form distribution under geometric Brownian motion. The geometric average $G=\big(\prod_iS_{t_i}\big)^{1/n}$ does, because the sum of the logs is normal. With equally spaced fixings $t_i=iT/n$ and $\nu=r-q-\tfrac12\sigma^2$,
$$\mu_G=\ln S+\nu T\frac{n+1}{2n},\qquad \sigma_G^2=\sigma^2T\frac{(n+1)(2n+1)}{6n^2},$$
and the call is $e^{-rT}\big[e^{\mu_G+\sigma_G^2/2}N(d_1)-KN(d_1-\sigma_G)\big]$, with $d_1=(\mu_G-\ln K+\sigma_G^2)/\sigma_G$. Because $G\le A$ on every path, the geometric call is a lower bound for the arithmetic one. It is also highly correlated with it, which makes it a natural control variate. Glasserman (2003) presents this use, which he credits to Kemna and Vorst; Lesson 2.34 introduced the idea and Lesson 28.6 applies it. Averaging lowers the effective volatility toward $\sigma/\sqrt3$ as $n$ grows.

**Digitals and pin risk.** A cash-or-nothing call pays 1 if $S_T>K$. Its price is $e^{-rT}N(d_2)$ and its delta is $e^{-rT}n(d_2)/(S\sigma\sqrt T)$. At the strike, delta grows like $1/\sqrt{T-t}$ as expiry approaches. The hedge swings between almost nothing and a large position each time spot crosses the strike. That is **pin risk**, and it cannot be hedged in size. The standard response is to price and hedge a tight call spread in place of the jump, which caps delta at the inverse of the spread's width.

**Barrier Greeks.** For a regular knock-out, value falls continuously to zero at the barrier. Delta stays bounded, though it is larger than the vanilla's, and gamma turns negative near the barrier. For a reverse barrier the payoff is discontinuous at the barrier. Close to expiry and near the barrier, its delta and gamma behave like a digital's: unbounded, and impossible to execute. Barrier risk is therefore reported with the distance to the barrier in volatility units, $\ln(S/H)/(\sigma\sqrt{T-t})$, and with gap scenarios that jump through the barrier.

**Evidence.** Theoretical model: the closed forms and the monitoring shift are results under Black–Scholes–Merton dynamics, evaluated at fictional inputs, and the shift is an asymptotic approximation that the workflow checks against a synthetic simulation. The gap scenario in the workflow is hypothetical.""",
        "case": r"""Cedar Capital's options desk is asked to quote a one-year down-and-out call: $S=K=100$, barrier $H=90$, $T=1$, $\sigma=25\%$, $r=3\%$ continuously compounded and no dividends.

**Step 1: the vanilla and $\lambda$.** The vanilla call is 11.3485. Here $\lambda=(0.03+0.03125)/0.0625=0.9800$, so the image weight's exponent is $2\lambda-2=-0.04$.

**Step 2: the knock-in by images, and the knock-out by parity.** The reflected spot is $H^2/S=81.00$, where the vanilla call is worth 3.0324. The weight $(0.9)^{-0.04}$ is 1.0042, so the image term is 3.0453. The explicit formula for the down-and-in call gives the same 3.0453. In–out parity then gives the down-and-out call: $11.3485-3.0453=8.3032$. The knock-out feature removes 27% of the vanilla's value.

**Step 3: daily and weekly monitoring.** The term sheet says the barrier is checked at each daily close, so take $\Delta t=1/252$. The adjusted barrier is $90e^{-0.5826\times0.25/\sqrt{252}}=89.1780$, and the down-and-out call is worth 8.6911, 0.39 more than under continuous monitoring. By parity the daily down-and-in call is 2.6573. With weekly checks, $\Delta t=1/52$, the barrier recedes to 88.2004 and the knock-out is worth 9.1035. Quoting the continuous price for a daily-monitored contract would undersell it by about 4.5%.

**Step 4: delta near the barrier.** With central bumps of 0.5:
- **At $S=91$:** the knock-out's delta is 0.849, against 0.447 for the vanilla.
- **At $S=100$:** the knock-out's delta is 0.819, against 0.597 for the vanilla.

Near the barrier the knock-out gains twice: from the call's own delta, and from moving away from extinction. This barrier is regular, so delta stays bounded.

**Step 5: a digital near expiry.** At the money, a digital call paying 1 costs 0.4833 with a year to go and has delta 0.0155. With one trading day left ($T=1/252$) it costs 0.4998, and its delta is 0.2533, sixteen times larger, all of it concentrated within a few points of the strike. On a digital that pays 1 million, that is a hedge of about 253,000 shares, which turns over almost completely as the close crosses the strike.

**Step 6: the geometric Asian.** With 12 monthly fixings, the log of the geometric average has mean 4.604493 and standard deviation 0.153329, about 61% of the 25% volatility. The geometric Asian call is 6.5194, against 11.3485 for the vanilla. Averaging lowers both the effective volatility and the effective forward, and the price falls with them. Lesson 28.6 uses this exact price as the control for the arithmetic Asian.""",
        "workflow": r"""**Tools.** QuantLib has the analytic barrier engine. This recipe reproduces Step 2, with a 365-day expiry so that $T$ is exactly one year under Actual/365 Fixed:

```python
import QuantLib as ql

today = ql.Date(9, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual365Fixed()
spot = ql.QuoteHandle(ql.SimpleQuote(100.0))
rates = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.03, dc))
divs = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.0, dc))
vols = ql.BlackVolTermStructureHandle(ql.BlackConstantVol(today, ql.NullCalendar(), 0.25, dc))
process = ql.BlackScholesMertonProcess(spot, divs, rates, vols)

payoff = ql.PlainVanillaPayoff(ql.Option.Call, 100.0)
exercise = ql.EuropeanExercise(today + 365)
for barrier in (90.0, 89.1780):            # continuous, then the daily-monitoring shift
    down_out = ql.BarrierOption(ql.Barrier.DownOut, barrier, 0.0, payoff, exercise)
    down_out.setPricingEngine(ql.AnalyticBarrierEngine(process))
    print(barrier, down_out.NPV())        # 8.3032, then 8.6911
```

The second argument is the barrier and the third the rebate. For Asian options, `ql.DiscreteAveragingAsianOption(ql.Average.Geometric, 1.0, 0, fixing_dates, payoff, exercise)` with `ql.AnalyticDiscreteGeometricAveragePriceAsianEngine(process)` prices the geometric case on actual fixing dates, so its $T$ and spacing follow the calendar.

**Diagnostics.**
- **In–out parity** on every barrier pair. Any gap is a bug or a rebate mismatch.
- **Limits.** As $H\to0$ the knock-out tends to the vanilla. At $S=H$ it is zero. As $\sigma\to0$ it tends to the discounted forward intrinsic value if the forward path stays above $H$.
- **The monitoring correction against simulation.** A numpy run with 1,000,000 paths and 252 daily checks gives 8.70, with a standard error of 0.02, against 8.69 from the shifted barrier and 8.30 from continuous monitoring. Run such a check once per product type. Do not take the correction on faith near the barrier, where it is least accurate.
- **Greek profiles.** Plot delta and gamma against spot and time to expiry. For reverse barriers and digitals, report the largest hedge the book could need within a day.

**Failure modes.**
- **Pricing a daily-monitored contract with a continuous formula** (Step 3), or applying the shift in the wrong direction.
- **Trusting the shift near the barrier.** The correction is an asymptotic result, and its error grows when spot is within one or two daily standard deviations of the barrier.
- **Ignoring the smile.** A barrier depends on the forward smile and the dynamics, not only today's vanillas (Lesson 28.3). A flat-volatility barrier price is a benchmark, not a mark.
- **Hedging a digital or reverse barrier with its own delta into expiry** instead of overhedging with a call spread or a shifted barrier.
- **Gaps.** Prices can jump through a barrier with no trade at the level, and a stop placed at the barrier then fills worse.

**When the model fails.** The images formula prices a hedge that can trade at every price on the way to the barrier. Shortly after the trade the index stands at 92, where the continuously monitored knock-out of Step 2 is worth 1.6978 and has a delta of 0.8415. The desk has sold it and holds 0.8415 shares per option. If the index drifts down and the desk unwinds at the barrier, its liability of 1.6978 disappears while the shares lose 2 × 0.8415, and the position nets 0.0148, almost nothing, as the model promises. Now let the index close at 92 and open at 85 after overnight news. The option is knocked out, the shares lose 7 × 0.8415, and each option costs the desk 4.1927 net, 2.47 times its value the evening before. At the model's 25% volatility, a one-day fall of that size is a move of −5.03 standard deviations. Even a fall that large would, in the model, pass through every price in between, where the hedge can be cut. Delta gave no warning, because it is bounded and smooth near this regular barrier. The diagnostic is the gap scenario the Principle recommends: revalue the book at a price through the barrier, and size the position so that the gap loss stays within its limit.

**What to report.** Give the contract's monitoring definition and data source, the continuous and corrected prices, parity checks, the distance to the barrier in volatility units, and the worst one-day hedge size under a gap through the barrier.""",
        "formula": 'C_{\\text{do}}(S)=C(S)-\\Big(\\frac HS\\Big)^{2\\lambda-2}C\\Big(\\frac{H^2}{S}\\Big),\\quad \\lambda=\\frac{r-q+\\frac12\\sigma^2}{\\sigma^2},\\qquad H_{\\text{adj}}=He^{\\pm0.5826\\,\\sigma\\sqrt{\\Delta t}},\\qquad \\sigma_G^2=\\sigma^2T\\frac{(n+1)(2n+1)}{6n^2}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp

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

def bs_call(s, k, t, vol, r):
    d1 = (log(s / k) + (r + 0.5 * vol * vol) * t) / (vol * sqrt(t))
    return s * phi(d1) - k * exp(-r * t) * phi(d1 - vol * sqrt(t))

# Down-and-in call for H <= K, continuous monitoring, no dividends.
def down_in_call(s, k, h, t, vol, r):
    lam = (r + 0.5 * vol * vol) / (vol * vol)
    y = log(h * h / (s * k)) / (vol * sqrt(t)) + lam * vol * sqrt(t)
    ratio = h / s
    return s * exp(2 * lam * log(ratio)) * phi(y) - k * exp(-r * t) * exp((2 * lam - 2) * log(ratio)) * phi(y - vol * sqrt(t))

def down_out_call(s, k, h, t, vol, r):
    return bs_call(s, k, t, vol, r) - down_in_call(s, k, h, t, vol, r)

# Cedar Capital options desk; rates continuously compounded, T in years.
S = 100.0
K = 100.0
H = 90.0
T = 1.0
vol = 0.25
r = 0.03
lam = (r + 0.5 * vol * vol) / (vol * vol)
vanilla = bs_call(S, K, T, vol, r)
c_in = down_in_call(S, K, H, T, vol, r)
c_out = vanilla - c_in
print("lambda:", f"{lam:.4f}")
print("Vanilla call:", f"{vanilla:.4f}")
print("Down-and-in call:", f"{c_in:.4f}")
print("Down-and-out call:", f"{c_out:.4f}")
image = exp((2 * lam - 2) * log(H / S)) * bs_call(H * H / S, K, T, vol, r)
print("Reflected spot H^2/S:", f"{H * H / S:.2f}")
print("Call at the reflected spot:", f"{bs_call(H * H / S, K, T, vol, r):.4f}")
print("Image weight (H/S)^(2 lambda - 2):", f"{exp((2 * lam - 2) * log(H / S)):.4f}")
print("Image term, equal to the down-and-in call:", f"{image:.4f}")

# Broadie-Glasserman-Kou: a discretely monitored down barrier acts like H exp(-0.5826 vol sqrt(dt)).
beta = 0.5826
h_daily = H * exp(-beta * vol * sqrt(1.0 / 252))
h_weekly = H * exp(-beta * vol * sqrt(1.0 / 52))
out_daily = down_out_call(S, K, h_daily, T, vol, r)
print("Adjusted barrier, daily monitoring:", f"{h_daily:.4f}")
print("Down-and-out call, daily monitoring:", f"{out_daily:.4f}")
print("Down-and-in call, daily monitoring:", f"{vanilla - out_daily:.4f}")
print("Adjusted barrier, weekly monitoring:", f"{h_weekly:.4f}")
print("Down-and-out call, weekly monitoring:", f"{down_out_call(S, K, h_weekly, T, vol, r):.4f}")

# Deltas near the barrier, by central bumps of 0.5.
for spot in [91.0, 100.0]:
    d_out = (down_out_call(spot + 0.5, K, H, T, vol, r) - down_out_call(spot - 0.5, K, H, T, vol, r)) / 1.0
    d_van = (bs_call(spot + 0.5, K, T, vol, r) - bs_call(spot - 0.5, K, T, vol, r)) / 1.0
    print(f"Down-and-out delta at S={spot:.0f}:", f"{d_out:.3f}")
    print(f"Vanilla delta at S={spot:.0f}:", f"{d_van:.3f}")

# Digital (cash-or-nothing) call paying 1: price and delta, one year and one day before expiry.
def digital(tt):
    d2 = (log(S / K) + (r - 0.5 * vol * vol) * tt) / (vol * sqrt(tt))
    price = exp(-r * tt) * phi(d2)
    delta = exp(-r * tt) * 0.3989422804014327 * exp(-0.5 * d2 * d2) / (S * vol * sqrt(tt))
    return [price, delta]
year = digital(1.0)
day = digital(1.0 / 252)
print("Digital price, one year left:", f"{year[0]:.4f}")
print("Digital delta, one year left:", f"{year[1]:.4f}")
print("Digital price, one day left:", f"{day[0]:.4f}")
print("Digital delta, one day left:", f"{day[1]:.4f}")

# Geometric-average Asian call on n = 12 equally spaced fixings (Lesson 28.6 uses it as a control).
n = 12
nu = r - 0.5 * vol * vol
mu_g = log(S) + nu * T * (n + 1) / (2 * n)
var_g = vol * vol * T * (n + 1) * (2 * n + 1) / (6 * n * n)
sd_g = sqrt(var_g)
d1 = (mu_g - log(K) + var_g) / sd_g
geo = exp(-r * T) * (exp(mu_g + 0.5 * var_g) * phi(d1) - K * phi(d1 - sd_g))
print("Geometric average log mean:", f"{mu_g:.6f}")
print("Geometric average volatility:", f"{sd_g:.6f}")
print("Geometric Asian call, 12 fixings:", f"{geo:.4f}")

# When the model fails: the desk is short the continuous knock-out two points above the barrier
# (S = 92 for H = 90), delta-hedged, and the price gaps to five points below the barrier (85).
s_up = H + 2.0
s_gap = H - 5.0
v_up = down_out_call(s_up, K, H, T, vol, r)
d_up = (down_out_call(s_up + 0.5, K, H, T, vol, r) - down_out_call(s_up - 0.5, K, H, T, vol, r)) / 1.0
print("Gap scenario: knock-out at S = H + 2:", f"{v_up:.4f}")
print("Gap scenario: delta at S = H + 2:", f"{d_up:.4f}")
print("Gap scenario: unwind at the barrier, P&L per option:", f"{v_up - (s_up - H) * d_up:.4f}")
print("Gap scenario: gap to S = H - 5, P&L per option:", f"{v_up - (s_up - s_gap) * d_up:.4f}")
print("Gap scenario: gap loss over the option's value:", f"{((s_up - s_gap) * d_up - v_up) / v_up:.2f}")
print("Gap scenario: one-day move in standard deviations:", f"{log(s_gap / s_up) / (vol / sqrt(252)):.2f}")""",
        "expected": None,
        "task": "Quote a tighter, lower-volatility structure: S = K = 100, H = 95, T = 1, σ = 20%, r = 3% continuously compounded, no dividends. Compute λ, the vanilla call, the down-and-in and down-and-out calls under continuous monitoring, the adjusted barrier and both prices under daily monitoring (Δt = 1/252), the down-and-out delta at S = 96 with central bumps of 0.5, the digital call's price and delta with one year and with one trading day left, and the geometric Asian call on 12 monthly fixings. Then explain why the daily-monitoring adjustment is worth relatively more here than in the case, and what the delta at S = 96 tells a hedger.",
        "solution": "λ = (0.03 + 0.02)/0.04 = 1.2500. The vanilla call is 9.4134. The down-and-in call is 4.4312, so the down-and-out call is 9.4134 − 4.4312 = 4.9822. With daily monitoring the barrier moves to 95e^(−0.5826 × 0.2/√252) = 94.3052. The down-and-out call becomes 5.4867, and the down-and-in call 9.4134 − 5.4867 = 3.9267. The down-and-out delta at S = 96 is 1.015, above 1: one point further from the barrier adds more than a point of value, because it raises the survival probability as well as the payoff. The digital costs 0.5046 with delta 0.0193 with a year to go, and 0.5012 with delta 0.3166 with one trading day left. The geometric Asian call is 5.4353; the log-average has standard deviation 0.122663. The monitoring adjustment adds 0.50, or 10% of the continuous knock-out price, against 0.39 (5%) in the case. With the barrier only 5% below spot and a lower volatility, many paths spend time near the barrier, and those are exactly the paths that discrete monitoring lets survive. For a hedger, a delta above 1 means the position is long more shares' worth of exposure than a share. Near the barrier, both delta and gamma change fast, and a gap through 95 would lose the whole option value at once, which no delta hedge covers.",
        "questions": [
            ('A vanilla call is worth 9.80. A down-and-out call with the same strike, expiry and barrier monitoring, and no rebate, is worth 6.35. What is the matching down-and-in call worth?', '3.45', '6.35', '16.15', 'In–out parity: down-and-in + down-and-out = vanilla, because on every path exactly one of the two is alive at expiry. So the knock-in is 9.80 − 6.35 = 3.45. The figure 6.35 assumes the two barrier options are equal. The figure 16.15 adds the vanilla and the knock-out instead of subtracting.'),
            ('An up-and-out call has barrier H = 120, σ = 30%, and the barrier is checked at each daily close (Δt = 1/252). Which continuous barrier approximates it?', '121.33', '118.69', '120.00', 'The Broadie–Glasserman–Kou shift moves the barrier away from spot: for an up barrier, H e^(+0.5826 σ √Δt) = 120 × e^(0.5826 × 0.3 × 0.062994) = 120 × e^(0.011010) = 121.33. The figure 118.69 moves the barrier toward spot, which is the down-barrier direction. The figure 120.00 ignores discrete monitoring and so undervalues the knock-out.'),
            ("With r = q = 0 and a 5% volatility, what are a down-and-out call's λ and its image weight (H/S)^(2λ−2) when S = 100 and H = 80?", 'λ = 0.5000; weight 1.2500', 'λ = 0.5000; weight 0.8000', 'λ = 1.0000; weight 1.0000', 'λ = (r − q + ½σ²)/σ² = 0.5 when r = q, whatever the volatility. Then 2λ − 2 = −1, so the weight is (0.8)^(−1) = 1.2500, and the down-and-in call is 1.25 × C(64), with H²/S = 64. The weight 0.8000 uses an exponent of +1 instead of −1. λ = 1 would need r − q = σ²/2, which does not hold here.'),
            ("Why is a digital call's delta at the strike much larger one day before expiry than one year before?", "Its delta scales like 1/√(T − t), so the payoff's jump is all near spot", 'Its price nears 1 as expiry approaches, so its delta must rise toward 1', 'Its discount factor rises toward 1 as expiry nears, raising its delta', 'Delta is e^(−rτ) n(d₂)/(Sσ√τ). At the strike, n(d₂) stays near 0.399 while √τ shrinks, so delta grows like 1/√τ: the whole jump in the payoff sits within a tiny distance of spot. At the money the price tends to about 0.5, not 1, and the discount factor changes far too little to matter.'),
        ],
        "references": [
            ('Broadie, Glasserman and Kou 1997 · A continuity correction for discrete barrier options (Mathematical Finance)', 'https://doi.org/10.1111/1467-9965.00035'),
            ('Merton 1973 · Theory of rational option pricing (Bell Journal of Economics)', 'https://doi.org/10.2307/3003143'),
            ('Glasserman 2003 · Monte Carlo Methods in Financial Engineering (Springer)', 'https://doi.org/10.1007/978-0-387-21617-1'),
        ],
        "terms": [
            ('In–out parity', 'A knock-in option plus the matching knock-out option equals the vanilla option, because on every path exactly one of them is alive at expiry.'),
            ('Discrete monitoring correction', 'Shifting a barrier away from spot by a factor of e^(0.5826σ√Δt) so that a continuous-barrier formula approximates a contract checked only every Δt years.'),
            ('Pin risk', 'The hedging problem of a payoff with a jump at the strike: close to expiry its delta becomes very large and flips as spot crosses the strike.'),
        ],
    },
    {
        "id": '28.6',
        "part": 2,
        "title": 'Monte Carlo pricing: exact paths, control variates, Greeks and American exercise',
        "objective": 'Price a path-dependent option by simulation with a stated error, cut that error with a closed-form control, estimate delta by pathwise and likelihood-ratio methods, and explain the bias of Longstaff–Schwartz.',
        "principle": r"""Lesson 2.34 measured Monte Carlo error and reduced it with antithetic and control variates on a single-date payoff. Lesson 28.5 gave closed forms for some path-dependent options. This lesson simulates the rest: averages, barriers and early exercise. Boyle (1977) first applied simulation to option pricing, and Glasserman (2003) is the standard reference for everything here.

**What is being estimated.** The price is $V=e^{-rT}\,\mathbb{E}^{\mathbb{Q}}\big[f(S_{t_1},\dots,S_{t_n})\big]$ under the risk-neutral dynamics of Lesson 28.1. A simulation draws paths at the dates the payoff needs, averages the discounted payoffs and reports the standard error $s/\sqrt N$. Two separate errors must be kept apart. **Variance** shrinks like $1/\sqrt N$ and is measured by the standard error. **Bias** comes from the scheme or the monitoring grid. More paths do not reduce it, and the standard error does not show it.

**Exact paths before discretized ones.** Geometric Brownian motion can be sampled exactly at any date:
$$\ln S_{t+\Delta t}=\ln S_t+\big(r-q-\tfrac12\sigma^2\big)\Delta t+\sigma\sqrt{\Delta t}\,Z.$$
That leaves no bias at the fixing dates, however coarse the grid. An Euler step, $S_{t+\Delta t}=S_t\big(1+(r-q)\Delta t+\sigma\sqrt{\Delta t}\,Z\big)$, has a bias of order $\Delta t$ in prices, and it can even produce a negative price after a large negative $Z$. Use Euler only where no exact scheme exists, as for Heston in Lesson 28.3, and then measure its bias by halving the step.

**Control variates for exotics.** The arithmetic-average Asian call has no closed form, but the geometric one does (Lesson 28.5). On the same paths the two payoffs move almost together. The controlled estimator
$$\hat V_{\text{cv}}=\bar Y+c\,(\bar X-\mu_X),\qquad c^*=-\frac{\operatorname{Cov}(Y,X)}{\operatorname{Var}(X)}$$
keeps the mean and multiplies the variance by $1-\rho^2$, as Lesson 2.34 showed. With $\rho$ near 0.9995, the variance falls by a factor of about a thousand. For barriers the matching idea is **conditioning**. Between two simulated dates, a GBM path conditioned on its endpoints is a Brownian bridge in log space. For a down barrier below both endpoints, the probability that it crossed in between is
$$p=\exp\!\Big(-\frac{2\ln(S_i/H)\,\ln(S_{i+1}/H)}{\sigma^2\Delta t}\Big).$$
Multiplying each path's payoff by $\prod_i(1-p_i)$ prices continuous monitoring from a coarse grid without the bias that Lesson 28.5 corrected.

**Greeks by simulation.**
- **Bump and revalue** with common random numbers: reuse the same draws for $S_0\pm h$, so that the noise largely cancels in the difference.
- **Pathwise:** differentiate the payoff along each path. For a call, $\partial S_T/\partial S_0=S_T/S_0$, so the delta estimator is $e^{-rT}\mathbf 1\{S_T>K\}\,S_T/S_0$. It is unbiased when the payoff is continuous in the path, and it fails for digitals, whose derivative is zero almost everywhere.
- **Likelihood ratio:** differentiate the density instead of the payoff. For delta under GBM the weight is $W_T/(S_0\sigma T)$, where $W_T=\sqrt{\Delta t}\sum_iZ_i$, so the estimator is $e^{-rT}f(S_T)\,W_T/(S_0\sigma T)$. It handles discontinuous payoffs, at the price of a larger variance.

Adjoint (reverse-mode) differentiation of the whole simulation applies the pathwise method to every input at once.

**American exercise: Longstaff–Schwartz.** A simulation runs forward in time, but exercise decisions are made backward. Longstaff and Schwartz (2001) bridged the two with regression. At each exercise date, starting from the last, take the paths that are in the money. Regress the discounted cash flows those paths actually realize later on a few basis functions of the current state, such as $1$, $S$ and $S^2$. The fitted value estimates the continuation value. Exercise where the immediate payoff exceeds it, and replace that path's future cash flows with the exercise value. Any exercise rule is feasible but suboptimal, so valuing the rule on fresh paths gives a **low-biased** estimate. Fitting and valuing on the same paths lets the regression peek at the future and can push the estimate up. Duality methods turn a rule into a **high-biased** estimate, and the two bounds together bracket the price (Glasserman 2003). The basis, the number of exercise dates and the in-sample choice all move the answer, so report them.

**Evidence.** Synthetic experiment: every simulated figure in the worksheet comes from a seeded run of the guided runtime's generator, benchmarked against the theoretical model's closed forms from Lessons 28.1 and 28.5, and the long runs quoted in the workflow are larger synthetic experiments. Nothing is estimated from market data.""",
        "case": r"""Cedar Capital's options desk is asked for a one-year arithmetic-average Asian call: $S=K=100$, $\sigma=25\%$, $r=3\%$ continuously compounded, no dividends, with 12 monthly fixings. The guided runtime allows 500 paths with 12 exact log steps. The draws come from the runtime's LCG with seed 28, through Box–Muller, each pair feeding two consecutive months.

**Step 1: what is known exactly.** The European call is 11.3485, with delta 0.5968. The geometric Asian call on the same 12 fixings is 6.5194 (Lesson 28.5).

**Step 2: the plain estimate.** Averaging 500 discounted arithmetic payoffs gives 6.5360 with a standard error of 0.4682. The 95% interval runs from 5.6183 to 7.4537, almost two points wide, which is useless for a quote.

**Step 3: the geometric control.** On the same paths the simulated geometric Asian averages 6.2443, which is 0.2751 below its exact value: this sample of paths is low. The estimated coefficient is −1.0412 and the correlation between the two payoffs is 0.9995. The controlled estimate is $6.5360-1.0412\,(6.2443-6.5194)\approx6.8225$, with a standard error of 0.0141. The variance falls by a factor of about 1,102. That is what some 551,000 plain paths would buy, from the same 500 paths and one closed-form price.

**Step 4: exact against Euler.** The European call priced from the same draws is 11.2041 with exact log steps and 11.1716 with Euler steps. Path by path, Euler minus exact averages −0.0325 with a standard error of 0.0409. Even with identical draws, the two schemes' payoffs differ by a noisy amount on each path, so 500 paths cannot tell this gap from zero. Only the exact scheme is free of bias at the fixing dates, but measuring Euler's bias takes a far larger run. Both lie within about 0.2 standard errors of 11.3485, since the European estimate's standard error is 0.8351. This payoff has no control here, so its error is large.

**Step 5: two estimates of delta.** The pathwise estimator averages 0.568 with a standard error of 0.0278, 1.0 standard error from the exact 0.5968. The likelihood-ratio estimator, from the same paths, gives 0.6217 with a standard error of 0.0705. Its variance is about 6.4 times larger. The payoff is continuous, so the pathwise method is the right choice. The likelihood ratio earns its noise only where the pathwise method fails, as for a digital.""",
        "workflow": r"""**Tools.** Vectorize across paths in numpy with `rng = np.random.default_rng(seed)`, and record the seed, the generator and the library version (Lesson 2.34). For low-discrepancy sampling, `scipy.stats.qmc.Sobol` with scrambling, combined with a Brownian-bridge ordering of the time steps, often cuts error further on smooth payoffs; randomize it to keep an error estimate. For Greeks across many inputs, write the pricer in PyTorch or JAX and let automatic differentiation run the pathwise method in reverse mode. A Longstaff–Schwartz put in numpy:

```python
import numpy as np

def lsm_put(S, K, T, vol, r, steps=50, paths=100_000, seed=1):
    rng = np.random.default_rng(seed)
    dt = T / steps
    z = rng.standard_normal((paths, steps))
    s = S * np.exp(np.cumsum((r - 0.5 * vol**2) * dt + vol * np.sqrt(dt) * z, axis=1))
    cash = np.maximum(K - s[:, -1], 0.0)                 # value if held to expiry
    for t in range(steps - 2, -1, -1):
        cash *= np.exp(-r * dt)                          # discount one step back
        itm = K - s[:, t] > 0
        basis = np.vander(s[itm, t] / K, 3)              # x^2, x, 1 on in-the-money paths
        coef, *_ = np.linalg.lstsq(basis, cash[itm], rcond=None)
        exercise = (K - s[itm, t]) > basis @ coef
        idx = np.flatnonzero(itm)[exercise]
        cash[idx] = K - s[idx, t]
    return np.exp(-r * dt) * cash.mean()

print(lsm_put(100.0, 100.0, 1.0, 0.25, 0.03))   # 8.60 with seed 1
```

Over five seeds this averages about 8.63, below the 8.6748 tree value of Lesson 28.2. Fifty exercise dates are fewer than continuous exercise, and a regression rule is suboptimal. The snippet fits and values on the same paths. For a strict lower bound, keep each date's coefficients and apply them to a fresh set of paths.

**Diagnostics.**
- **Check against a long run.** A 4,000,000-path numpy run of the same controlled estimator gives 6.8182, so the case's 6.8225 sits 0.3 standard errors from it.
- **Price a payoff with a known answer** in the same engine, such as the European and the geometric Asian, every time the engine runs.
- **Separate bias from variance.** Halve the step and double the paths independently. A change larger than the standard errors is bias. Bias can hide below the noise. A 20,000,000-path numpy run, outside the sandbox, puts the 12-step Euler bias for the case's European call at +0.0087 with a standard error of 0.0002. That is real, but a fifth of the 0.0409 standard error of the case's 500-path gap, and of the opposite sign to it.
- **Check the control variate.** Report its correlation, coefficient and variance reduction factor. A factor near one means the control is barely correlated with the payoff, because the factor depends only on that correlation. A wrong control mean does not show up in the factor: it shifts the estimate by the coefficient times the error in the mean, so check the control's simulated average against its closed-form value.
- **For Longstaff–Schwartz,** vary the basis and the number of paths. Report in-sample and out-of-sample values, and an upper bound if one is available.

**Failure modes.**
- **A control mean from the wrong contract.** The geometric control needs its exact discrete-fixing price; a continuous-average formula would bias the result.
- **Pathwise Greeks on discontinuous payoffs.** The pathwise delta of a digital is zero, and for a barrier it misses the change in the knock-out probability. Pathwise gamma fails even for a vanilla call, whose delta jumps at the strike.
- **Reporting a standard error for a biased scheme** as if it measured total error.
- **Too few paths per regression.** Deep in-the-money and far out-of-the-money exercise dates have few relevant paths, and their regressions are noisy.

**When the model fails.** The exact scheme is exact only at the dates it simulates. Use the case's 500 paths to price a one-year down-and-out call with strike 100 and a continuously monitored barrier at 90, checking the barrier only at the 12 monthly fixings. The estimate is 9.8047 with a standard error of 0.8347, 1.80 standard errors above the closed form of 8.3032 from Lesson 28.5, so a three-standard-error test passes. The estimate is still biased: a path can cross 90 and come back between two fixings, and the grid counts it as alive. Weighting each path by the Brownian-bridge survival factor of the Principle gives 8.5889, with a standard error of 0.8053, 0.35 standard errors from the closed form. On the same paths the two estimates differ by 1.2158 with a standard error of only 0.2029, or 5.99 standard errors, because common paths cancel most of the noise. The grid has in effect priced a monthly barrier, for which Lesson 28.5's shift gives 9.7674. More paths would shrink every standard error and leave the gap. A paired comparison on common paths catches the bias at once. A known answer in the same engine catches it once enough paths shrink the standard error well below the gap, and the standard error on its own never does.

**What to report.** Give the estimate with its standard error and 95% interval, the number of paths and steps, the scheme, the generator and seed, the variance reduction used and its factor, and a benchmark priced in the same run.""",
        "formula": '\\hat V=\\frac{e^{-rT}}{N}\\sum_{j=1}^{N}f\\big(S^{(j)}\\big)\\pm1.96\\,\\frac{s}{\\sqrt N},\\qquad \\hat V_{\\text{cv}}=\\bar Y+c^*(\\bar X-\\mu_X),\\qquad \\widehat{\\Delta}_{\\text{pw}}=e^{-rT}\\,\\mathbf 1\\{S_T>K\\}\\frac{S_T}{S_0},\\qquad \\widehat{\\Delta}_{\\text{lr}}=e^{-rT}f(S_T)\\frac{W_T}{S_0\\sigma T}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, sin, pi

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

# Cedar Capital options desk; rates continuously compounded, T in years.
S = 100.0
K = 100.0
T = 1.0
vol = 0.25
r = 0.03
n = 12
dt = T / n
disc = exp(-r * T)
nu = r - 0.5 * vol * vol

# Exact benchmarks: the European call and the geometric Asian call on 12 fixings (Lesson 28.5).
d1 = (log(S / K) + (r + 0.5 * vol * vol) * T) / (vol * sqrt(T))
bs = S * phi(d1) - K * disc * phi(d1 - vol * sqrt(T))
mu_g = log(S) + nu * T * (n + 1) / (2 * n)
var_g = vol * vol * T * (n + 1) * (2 * n + 1) / (6 * n * n)
g1 = (mu_g - log(K) + var_g) / sqrt(var_g)
geo_exact = disc * (exp(mu_g + 0.5 * var_g) * phi(g1) - K * phi(g1 - sqrt(var_g)))
print("Black-Scholes call:", f"{bs:.4f}")
print("Black-Scholes delta:", f"{phi(d1):.4f}")
print("Geometric Asian, exact:", f"{geo_exact:.4f}")

# Simulation: 500 paths x 12 monthly steps; each Box-Muller pair drives two consecutive steps.
npath = 500
state = 28
drift = nu * dt
step_sd = vol * sqrt(dt)
growth = 1 + r * dt
sy = 0.0
syy = 0.0
sx = 0.0
sxx = 0.0
sxy = 0.0
se_sum = 0.0
gd_sum = 0.0
gd_sq = 0.0
eu_sum = 0.0
eu_sq = 0.0
pw_sum = 0.0
pw_sq = 0.0
lr_sum = 0.0
lr_sq = 0.0
# When the model fails (see the end): a down-and-out call, barrier 90, on the same paths.
H = 90.0
lnH = log(H)
cb = -2.0 / (vol * vol * dt)
kn_sum = 0.0
kn_sq = 0.0
kb_sum = 0.0
kb_sq = 0.0
kd_sum = 0.0
kd_sq = 0.0
for p in range(npath):
    x = log(S)
    s_euler = S
    a_sum = 0.0
    g_sum = 0.0
    w = 0.0
    alive = 1.0
    surv = 1.0
    e0 = x - lnH
    for i in range(n // 2):
        state = (1103515245 * state + 12345) % 2147483648
        u1 = (state + 0.5) / 2147483648
        state = (1103515245 * state + 12345) % 2147483648
        rad = sqrt(-2.0 * log(u1))
        ang = 2.0 * pi * (state + 0.5) / 2147483648
        z1 = rad * cos(ang)
        z2 = rad * sin(ang)
        x1 = x + drift + step_sd * z1
        x = x1 + drift + step_sd * z2
        a_sum += exp(x1) + exp(x)
        g_sum += x1 + x
        w += z1 + z2
        s_euler = s_euler * (growth + step_sd * z1) * (growth + step_sd * z2)
        # Barrier at the two fixings, and the bridge probability of no crossing in between:
        # e0, e1, e2 are the log distances above the barrier at the three dates.
        if alive > 0:
            e1 = x1 - lnH
            e2 = x - lnH
            if e1 > 0:
                if e2 > 0:
                    surv = surv * (1 - exp(cb * e0 * e1)) * (1 - exp(cb * e1 * e2))
                    e0 = e2
                else:
                    alive = 0.0
                    surv = 0.0
            else:
                alive = 0.0
                surv = 0.0
    st = exp(x)
    y = disc * max(a_sum / n - K, 0.0)
    xg = disc * max(exp(g_sum / n) - K, 0.0)
    sy += y
    syy += y * y
    sx += xg
    sxx += xg * xg
    sxy += xg * y
    eu = disc * max(st - K, 0.0)
    eu_sum += eu
    eu_sq += eu * eu
    gd = disc * max(s_euler - K, 0.0) - eu
    se_sum += eu + gd
    gd_sum += gd
    gd_sq += gd * gd
    pw = 0.0
    if st > K:
        pw = disc * st / S
    pw_sum += pw
    pw_sq += pw * pw
    lr = eu * w * sqrt(dt) / (S * vol * T)
    lr_sum += lr
    lr_sq += lr * lr
    kn = eu * alive
    kb = eu * surv
    kn_sum += kn
    kn_sq += kn * kn
    kb_sum += kb
    kb_sq += kb * kb
    kd_sum += kn - kb
    kd_sq += (kn - kb) * (kn - kb)

m = npath
mean_y = sy / m
var_y = (syy - m * mean_y * mean_y) / (m - 1)
mean_x = sx / m
var_x = (sxx - m * mean_x * mean_x) / (m - 1)
cov_xy = (sxy - m * mean_x * mean_y) / (m - 1)
coef = -cov_xy / var_x
rho = cov_xy / sqrt(var_x * var_y)
cv = mean_y + coef * (mean_x - geo_exact)
var_cv = var_y * (1 - rho * rho)
print("Arithmetic Asian, plain estimate:", f"{mean_y:.4f}")
print("Plain standard error:", f"{sqrt(var_y / m):.4f}")
print("Plain 95% interval low:", f"{mean_y - 1.96 * sqrt(var_y / m):.4f}")
print("Plain 95% interval high:", f"{mean_y + 1.96 * sqrt(var_y / m):.4f}")
print("Geometric Asian, simulated:", f"{mean_x:.4f}")
print("Control coefficient:", f"{coef:.4f}")
print("Correlation arithmetic-geometric:", f"{rho:.4f}")
print("Arithmetic Asian, control variate:", f"{cv:.4f}")
print("Control-variate standard error:", f"{sqrt(var_cv / m):.4f}")
print("Variance reduction factor:", f"{var_y / var_cv:.0f}")
eu_mean = eu_sum / m
print("European call, exact scheme:", f"{eu_mean:.4f}")
print("European call standard error:", f"{sqrt((eu_sq - m * eu_mean * eu_mean) / (m - 1) / m):.4f}")
print("European call, Euler scheme:", f"{se_sum / m:.4f}")
gd_mean = gd_sum / m
print("Euler minus exact:", f"{gd_mean:.4f}")
print("Euler minus exact, standard error:", f"{sqrt((gd_sq - m * gd_mean * gd_mean) / (m - 1) / m):.4f}")
pw_mean = pw_sum / m
lr_mean = lr_sum / m
print("Pathwise delta:", f"{pw_mean:.3f}")
print("Pathwise delta standard error:", f"{sqrt((pw_sq - m * pw_mean * pw_mean) / (m - 1) / m):.4f}")
print("Likelihood-ratio delta:", f"{lr_mean:.4f}")
print("Likelihood-ratio delta standard error:", f"{sqrt((lr_sq - m * lr_mean * lr_mean) / (m - 1) / m):.4f}")

# When the model fails: the continuous barrier checked only at the 12 fixings, against the bridge.
def down_in(s, k, h):
    lam = (r + 0.5 * vol * vol) / (vol * vol)
    y = log(h * h / (s * k)) / (vol * sqrt(T)) + lam * vol * sqrt(T)
    return s * exp(2 * lam * log(h / s)) * phi(y) - k * disc * exp((2 * lam - 2) * log(h / s)) * phi(y - vol * sqrt(T))

ko_closed = bs - down_in(S, K, H)
kn_mean = kn_sum / m
kb_mean = kb_sum / m
kd_mean = kd_sum / m
se_kn = sqrt((kn_sq - m * kn_mean * kn_mean) / (m - 1) / m)
se_kb = sqrt((kb_sq - m * kb_mean * kb_mean) / (m - 1) / m)
se_kd = sqrt((kd_sq - m * kd_mean * kd_mean) / (m - 1) / m)
print("Down-and-out, barrier checked at 12 fixings:", f"{kn_mean:.4f}")
print("Down-and-out, 12 fixings, standard error:", f"{se_kn:.4f}")
print("Down-and-out, Brownian-bridge correction:", f"{kb_mean:.4f}")
print("Down-and-out, bridge, standard error:", f"{se_kb:.4f}")
print("Down-and-out, closed form, continuous:", f"{ko_closed:.4f}")
print("Fixings estimate minus closed form, in standard errors:", f"{(kn_mean - ko_closed) / se_kn:.2f}")
print("Bridge estimate minus closed form, in standard errors:", f"{(kb_mean - ko_closed) / se_kb:.2f}")
print("Fixings minus bridge, same paths:", f"{kd_mean:.4f}")
print("Fixings minus bridge, standard error:", f"{se_kd:.4f}")
print("Fixings minus bridge, in standard errors:", f"{kd_mean / se_kd:.2f}")
print("Closed form at the monthly shifted barrier:", f"{bs - down_in(S, K, H * exp(-0.5826 * vol * sqrt(dt))):.4f}")""",
        "expected": None,
        "task": 'Rerun the worksheet for an out-of-the-money, higher-volatility Asian: K = 105 and σ = 30%, with S = 100, T = 1, r = 3% continuously compounded, 12 monthly fixings, 500 paths and the same seed 28. Report the Black–Scholes call and delta, the exact geometric Asian, the plain arithmetic estimate with its standard error, the controlled estimate with its standard error, the correlation and variance reduction factor, the European call under the exact and Euler schemes with the standard error of their difference, and both delta estimates with their standard errors. A 4,000,000-path controlled run outside the sandbox gives 5.8705 for this contract. Is your controlled estimate consistent with it? Explain why the variance reduction factor changed, and say which delta estimator you would report.',
        "solution": 'The Black–Scholes call is 11.1117 with delta 0.5348, and the exact geometric Asian is 5.4973. The plain estimate is 5.6628 with a standard error of 0.4991. The simulated geometric Asian is 5.3010, so this sample is again low, and the control coefficient is −1.0600. The controlled estimate is 5.8709 with a standard error of 0.0191, 0.02 standard errors from the 5.8705 reference, so it is consistent. The correlation is 0.9993 and the variance reduction factor is 685, against 1,102 in the case. The reduction factor is 1/(1 − ρ²), so a small fall in ρ near 1 costs a lot. Higher volatility widens the gap between the arithmetic and geometric averages, and an out-of-the-money strike adds paths where one payoff is positive and the other zero. The European call is 11.1431 under the exact scheme and 11.1094 under Euler, from the same draws, and the standard error of 0.9564 covers both against 11.1117. Euler minus exact is −0.0337 with a standard error of 0.0553, so 500 paths cannot separate it from noise; a 20,000,000-path run outside the sandbox puts the Euler bias for this contract at +0.0003 with a standard error of 0.0003, too small to matter here. The pathwise delta is 0.499 with a standard error of 0.0294, 1.2 standard errors from 0.5348. The likelihood-ratio delta is 0.5640 with a standard error of 0.0695. Report the pathwise estimate: the payoff is continuous, and its variance is about 5.6 times smaller.',
        "questions": [
            ('A payoff and its control variate have correlation 0.99. With the optimal coefficient, by what factor does the variance of the estimate fall?', '50.3', '100.0', '1.98', 'The controlled variance is Var(Y)(1 − ρ²), so the factor is 1/(1 − 0.99²) = 1/0.0199 = 50.3. The figure 100.0 is 1/(1 − ρ), which forgets to square the correlation. The figure 1.98 is 2ρ, which has no role in the formula.'),
            ('A desk needs the delta of a digital call that pays 1 if S_T > K. Which simulation estimator works without smoothing the payoff?', 'Likelihood ratio, since it differentiates the density and not the payoff', "Pathwise, because the indicator's derivative is zero away from the strike", 'Pathwise with common random numbers, which cancel the noise from the jump', "The digital's payoff is flat except at the strike, so its pathwise derivative is zero on almost every path, and the pathwise estimate is zero: it is biased. A derivative that is zero away from the strike therefore gives a delta of zero, though the true delta is positive. Common random numbers reduce the noise of a bump-and-revalue difference, but they cannot repair a pathwise derivative that is zero. The likelihood-ratio method moves the derivative onto the density, multiplying the payoff by W_T/(S₀σT), which handles the jump. Its variance is larger, which is why the pathwise method is preferred where it applies."),
            ('A Longstaff–Schwartz pricer fits its regressions on 100,000 paths, then applies the fitted exercise rule to 100,000 fresh paths. What does the second number estimate?', 'A lower bound, since any rule it can apply is suboptimal', 'An upper bound, since regression overstates continuation', 'The exact price, since the two sets of paths are independent', "On fresh paths the fitted rule is a feasible exercise policy that cannot see the future. No feasible policy beats the optimal one, so the estimate is biased low, apart from sampling error. Valuing on the fitting paths can bias the estimate up, because the regression has seen those paths' futures. Independence of the paths removes that look-ahead, not the rule's suboptimality."),
            ('An Euler-scheme price is 8.95 with a standard error of 0.04. Quadrupling the paths gives 8.94 with a standard error of 0.02. Keeping those paths and halving the time step gives 8.86, again with a standard error of 0.02. What is the main source of error?', 'Bias from the time step, which more paths cannot remove', 'Sampling error, since its standard error is the larger one', 'Neither, since both estimates agree within two errors', 'More paths moved the estimate by 0.01, well within its standard error. Halving the step moved it by 0.08, nearly three standard errors of the difference. An Euler price error shrinks in proportion to the step, so halving the step again should move the price by about another 0.04. The standard error does not measure that bias at all, and more paths only sharpen a biased answer.'),
        ],
        "references": [
            ('Boyle 1977 · Options: a Monte Carlo approach (Journal of Financial Economics)', 'https://doi.org/10.1016/0304-405X(77)90005-8'),
            ('Longstaff and Schwartz 2001 · Valuing American options by simulation: a simple least-squares approach (Review of Financial Studies)', 'https://doi.org/10.1093/rfs/14.1.113'),
            ('Glasserman 2003 · Monte Carlo Methods in Financial Engineering (Springer)', 'https://doi.org/10.1007/978-0-387-21617-1'),
        ],
        "terms": [
            ('Pathwise estimator', 'A simulation Greek that differentiates the discounted payoff along each simulated path; unbiased when the payoff is continuous in the path, and wrong for digitals.'),
            ('Likelihood-ratio estimator', 'A simulation Greek that differentiates the probability density instead of the payoff, so it handles discontinuous payoffs at the cost of larger variance.'),
            ('Low-biased estimator', 'An estimate whose expected value lies below the true price, such as the value of a feasible but suboptimal exercise rule applied to fresh paths.'),
        ],
    },
    {
        "id": '28.7',
        "part": 2,
        "title": 'Caps, floors and swaptions: Black-76, the annuity and normal volatility',
        "objective": 'Price caplets, floors and a payer swaption with Black-76 under the right numeraire, convert between lognormal and normal volatility, and explain what changes when the floating rate is overnight SOFR compounded in arrears.',
        "principle": r"""Equity options in Lessons 28.1 to 28.6 have one underlying price. An interest-rate option pays on a rate, and every rate is a ratio of discount factors. The Fixed Income course (30.x) builds the curve and its discount factors; this lesson takes them as given and prices options on them.

**Forward rates and day counts.** For an accrual period from $T_{i-1}$ to $T_i$ with year fraction $\tau_i$, set by the contract's day count, the simple forward rate implied by the curve is
$$F_i=\frac1{\tau_i}\Big(\frac{P(0,T_{i-1})}{P(0,T_i)}-1\Big).$$
Here $P(0,T)$ is the discount factor. Under ACT/360, a 365-day year accrues $\tau=365/360$, so the day count changes every cash flow by about 1.4%. Always state the compounding of the zero rates, the day count of each leg, and the time measure used for option expiry.

**Caplets and Black-76.** A caplet on notional $N$ pays $N\tau_i\max(L_i-K,0)$ at $T_i$, where $L_i$ is the rate fixed at $T_{i-1}$. Use the zero-coupon bond maturing at $T_i$ as numeraire. Under its measure the forward $F_i$ is a martingale, and the payment date's discounting factors out. If $F_i$ is lognormal with volatility $\sigma_i$, Black's (1976) formula for options on forwards gives
$$\text{Caplet}_i=N\tau_iP(0,T_i)\big[F_iN(d_1)-KN(d_2)\big],\qquad d_{1,2}=\frac{\ln(F_i/K)\pm\frac12\sigma_i^2T_{i-1}}{\sigma_i\sqrt{T_{i-1}}}.$$
Two times appear, and mixing them up is the commonest error: **the fixing time $T_{i-1}$ sets the variance, and the payment time $T_i$ sets the discount factor.** A floorlet swaps $N(\cdot)$ for $N(-\cdot)$ with the signs reversed. A cap is a sum of caplets, usually excluding the first period, whose rate is already known. Markets quote one flat volatility per cap. Desks strip caplet volatilities from those quotes, and Brigo and Mercurio (2006) develop the models that tie them together.

**Parity.** On every path, a caplet minus a floorlet with the same strike pays $N\tau_i(L_i-K)$, the payoff of a forward rate agreement. So cap minus floor equals a forward-starting payer swap: $\sum_iN\tau_iP(0,T_i)(F_i-K)$.

**Swaps and the annuity.** A swap's fixed leg pays $K\tau_j$ at each date $T_j$, so its value is $NK\,A$, where the **annuity** is
$$A=\sum_j\tau_jP(0,T_j).$$
When one curve both projects and discounts the floating rate, as for a swap on SOFR discounted on the SOFR curve, the floating leg from $T_0$ to $T_n$ is worth $N\big(P(0,T_0)-P(0,T_n)\big)$. The **forward swap rate** is the fixed rate that sets the two legs equal: $S=\big(P(0,T_0)-P(0,T_n)\big)/A$.

**Swaptions.** A payer swaption gives the right at $T_0$ to enter a swap paying fixed $K$. At expiry it is worth $N\,A(T_0)\max(S(T_0)-K,0)$. Use the annuity as the numeraire. Under its measure $S$ is a martingale, and with lognormal $S$,
$$\text{Payer}=N\,A\big[SN(d_1)-KN(d_2)\big],\qquad d_{1,2}=\frac{\ln(S/K)\pm\frac12\sigma^2T_0}{\sigma\sqrt{T_0}}.$$
A receiver uses the put form, and payer minus receiver is the forward payer swap, $NA(S-K)$. A cap on the same periods and strike is worth at least the payer swaption. At expiry, each caplet is worth at least its own forward rate agreement and at least zero, and a sum of such floors is at least the floor of the sum, which is the swaption's payoff. A portfolio of options is worth at least an option on the portfolio.

**Normal volatility.** Black's model makes rate changes proportional to the rate level. It cannot price an option when the forward or the strike is zero or negative. Bachelier's model instead takes $dF=\sigma_N\,dW$:
$$\text{Payer}=N\,A\big[(S-K)N(d)+\sigma_N\sqrt{T_0}\,n(d)\big],\qquad d=\frac{S-K}{\sigma_N\sqrt{T_0}},$$
where $n$ is the normal density. $\sigma_N$ is in rate units per $\sqrt{\text{year}}$ and is quoted in basis points. Near zero and negative rates, the Bachelier model avoids Black's restriction, and so does a shifted Black model, which adds a constant to $F$ and $K$. Near the money, $\sigma_N\approx\sigma_B\sqrt{FK}$; for anything that matters, solve for the normal volatility that reproduces the price. The two models also imply different dynamics: at a fixed $\sigma_B$ an at-the-money premium shrinks in proportion to the rate, while at a fixed $\sigma_N$ it does not.

**Backward-looking rates.** A SOFR swap's floating payment uses the overnight rate compounded over the period:
$$R=\Big[\prod_k\big(1+r_k\delta_k/360\big)-1\Big]\frac{360}{D},$$
where $r_k$ is the rate for business day $k$, $\delta_k$ the calendar days it applies (three over a weekend), and $D$ the days in the period. $R$ is known only when the period ends. A caplet on it is therefore exposed to rate moves during the accrual period as well as before it. How much variance that adds depends on the model for the overnight rate, and this lesson does not price it. Step 7 only shows how sensitive the value is to the time over which variance accrues.

**Evidence.** Theoretical models: Black-76 and Bachelier are evaluated on a fictional curve with fictional volatilities, and nothing is calibrated to market quotes. The rate fall in the workflow is a hypothetical scenario.""",
        "case": r"""Cedar Capital's rates desk prices a cap and a swaption for a client hedging a four-year floating-rate exposure. The notional is USD 10,000,000. Zero rates are continuously compounded on ACT/365 year fractions: 3.00% at one year, 3.40% at two, 3.70% at three and 3.90% at four. Both the caplets and the swap accrue on ACT/360 over annual periods, so each period's $\tau$ is $365/360=1.013889$; leap years and business-day adjustments are ignored. Option expiries are measured in ACT/365 years.

**Step 1: discount factors and forwards.** The discount factors are 0.970446, 0.934260, 0.894939 and 0.855559. The forward rates for the periods from one to two, two to three and three to four years are 3.8201%, 4.3336% and 4.5397%.

**Step 2: the cap.** Take a 4% cap on those three periods, with caplet volatilities of 26%, 25% and 24%. Each caplet uses its fixing time, one, two or three years, in $d_1$, and the discount factor of its payment date, two, three or four years. The caplets are worth 30,382.19, 69,526.91 and 87,154.45. The first is out of the money and the other two are in it. The cap is worth 187,063.55.

**Step 3: parity.** The matching 4% floor is 127,018.81. Cap minus floor is 60,044.74, which is exactly the value of a forward-starting payer swap at 4% on the same periods. A difference here would mean inconsistent vols, discounting or accruals between the two legs of the check.

**Step 4: the 1y×3y payer swaption.** The swap starts in one year and pays fixed at two, three and four years. The annuity is $1.013889\times(0.934260+0.894939+0.855559)=2.722047$, and the forward swap rate is $(0.970446-0.855559)/2.722047=4.2206\%$. At a 25% Black volatility, the 4% payer swaption is 143,862.52, or 143.9 basis points of notional. The receiver is 83,817.77, and payer minus receiver is again 60,044.74. The cap costs 43,201.03 more than the swaption on the same periods. The swaption pays only if the swap as a whole is in the money at one year, while the cap pays period by period.

**Step 5: the normal volatility.** Bisection finds the Bachelier volatility that reproduces 143,862.52: 102.47 basis points a year. The rule $\sigma_B\sqrt{FK}$ gives 102.72. The cruder $\sigma_BF$ gives 105.51, and at that volatility the Bachelier price would be 147,099.77, which overstates the swaption by 3,237.25.

**Step 6: why the model choice matters.** If the forward swap rate fell to 1% and each model's volatility stayed fixed, the at-the-money premium per unit of annuity would be 9.95 basis points under Black at 25%, and 40.88 under Bachelier at 102.47 basis points. The two models agree today and disagree by a factor of four after the move. For a forward of −0.20%, Black cannot be evaluated at all. A floorlet struck at 0% with an 80-basis-point normal volatility and one year to fixing is worth 42.91 basis points per unit of accrual and discount factor.

**Step 7: a backward-looking sensitivity.** If the last period's rate were compounded SOFR, it would not be known until year four. As a sensitivity, not a pricing model, letting that caplet's variance run all the way to four years raises it from 87,154.45 to 96,038.64. The time over which variance accrues is worth about 10% of this caplet.""",
        "workflow": r"""**Tools.** QuantLib exposes both formulas directly. These calls reproduce the third caplet, the swaption and its normal volatility:

```python
import math
import QuantLib as ql

tau = 365 / 360
P1, P2, P3, P4 = (math.exp(-z * t) for z, t in [(0.030, 1), (0.034, 2), (0.037, 3), (0.039, 4)])
F3 = (P3 / P4 - 1) / tau
caplet = 1e7 * tau * ql.blackFormula(ql.Option.Call, 0.04, F3, 0.24 * math.sqrt(3.0), P4)   # 87154.45

A = tau * (P2 + P3 + P4)
S = (P1 - P4) / A
payer = 1e7 * ql.blackFormula(ql.Option.Call, 0.04, S, 0.25 * math.sqrt(1.0), A)           # 143862.52
price = ql.blackFormula(ql.Option.Call, 0.04, S, 0.25, 1.0)
normal_vol = ql.bachelierBlackFormulaImpliedVol(ql.Option.Call, 0.04, S, 1.0, price)       # 0.0102466
print(caplet, payer, normal_vol)
```

The fourth argument of `blackFormula` is the standard deviation $\sigma\sqrt T$, not the volatility, and the fifth is the discount factor or annuity. For real schedules, calendars and SOFR compounding, build `ql.Cap` or `ql.Swaption` instruments with `ql.Sofr` and price them with `ql.BlackCapFloorEngine`, `ql.BachelierCapFloorEngine`, `ql.BlackSwaptionEngine` or `ql.BachelierSwaptionEngine`.

**Diagnostics.**
- **Cap–floor and payer–receiver parity** to the cent, on the same curve and accruals.
- **Cap at least the swaption** on the same periods and strike.
- **Reprice the input quotes:** each cap's flat volatility, and the swaption cube's points, back to their quoted premiums.
- **Volatility type in the quote.** Check whether the market quotes lognormal, shifted lognormal with which shift, or normal vol, and in what units.
- **Bump the curve and the volatilities separately,** and report delta in basis points and vega per basis point of normal volatility.

**Failure modes.**
- **The variance on the payment time,** or discounting to the fixing date.
- **Wrong accruals:** ACT/360 against 30/360, or a period's $\tau$ taken as exactly one.
- **A lognormal model at low or negative rates,** or reading a normal-vol quote as lognormal.
- **Dual curves:** projecting a rate on one curve while discounting on another without saying so.
- **Pricing a compounded-in-arrears caplet as if its rate fixed at the start,** which ignores the rate moves during the accrual period.

**When the model fails.** Black-76 assumes the forward's percentage volatility stays fixed when the rate level moves. Suppose instead the market holds the normal volatility at the matched 102.47 basis points, and soon after the trade the forward swap rate falls 100 basis points to 3.2206%, with the annuity held fixed for simplicity. The payer swaption is then worth 35,915.74. A desk that keeps its Black volatility at 25% marks it at 25,930.20, 27.8% too low, and only a Black volatility of 28.59% reproduces the market price. The hedge was off before the move. The Black delta, $N(d_1)$, is 0.6330 and the Bachelier delta, $N(d)$, is 0.5852. Multiplied by the notional and the annuity, the two hedges differ by 129.95 per basis point of the forward swap rate. Both models reproduce today's premium, so the disagreement is about dynamics, and today's price cannot settle it. The diagnostic is the history of quotes: track both volatility types as rates move. A Black volatility that climbs as rates fall while the normal volatility stays roughly flat says the market is behaving more like Bachelier, and the marks and hedges should follow it.

**What to report.** Give the curve source and date, compounding and day counts, each leg's schedule, the volatility type, units and source, the price with its parity checks, and the rate and volatility sensitivities.""",
        "formula": '\\text{Caplet}=N\\tau P(0,T_i)\\big[FN(d_1)-KN(d_2)\\big],\\ d_{1,2}=\\frac{\\ln\\frac FK\\pm\\frac12\\sigma^2T_{i-1}}{\\sigma\\sqrt{T_{i-1}}};\\quad A=\\sum_j\\tau_jP(0,T_j),\\ S=\\frac{P(0,T_0)-P(0,T_n)}{A};\\quad \\text{Payer}_{\\text{N}}=NA\\big[(S-K)N(d)+\\sigma_N\\sqrt{T_0}\\,n(d)\\big]',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp

# Normal CDF from its series 1/2 + n(x)(x + x^3/3 + x^5/(3*5) + ...): all terms share a sign,
# so 100 terms give double precision for |x| <= 8. Beyond that it returns 0 or 1.
def phi(x):
    if x > 8.0:
        return 1.0
    if x < -8.0:
        return 0.0
    x2 = x * x
    term = x
    total = x
    for k in range(100):
        term = term * x2 / (2 * k + 3)
        total += term
    return 0.5 + total * 0.3989422804014327 * exp(-0.5 * x2)

def dens(x):
    return 0.3989422804014327 * exp(-0.5 * x * x)

# Black-76 on a forward f, strike k, expiry t, lognormal vol v; cp = 1 call, -1 put. Undiscounted.
def black(f, k, t, v, cp):
    d1 = (log(f / k) + 0.5 * v * v * t) / (v * sqrt(t))
    d2 = d1 - v * sqrt(t)
    return cp * (f * phi(cp * d1) - k * phi(cp * d2))

# Bachelier on a forward f with normal vol vn (rate units per sqrt year). Undiscounted.
def bachelier(f, k, t, vn, cp):
    d = (f - k) / (vn * sqrt(t))
    return cp * (f - k) * phi(cp * d) + vn * sqrt(t) * dens(d)

# Curve: continuously compounded zero rates (ACT/365 years) at 1, 2, 3 and 4 years.
P1 = exp(-0.030 * 1)
P2 = exp(-0.034 * 2)
P3 = exp(-0.037 * 3)
P4 = exp(-0.039 * 4)
tau = 365 / 360            # each annual period accrues ACT/360
notional = 10000000.0
K = 0.04
print("Discount factor 1y:", f"{P1:.6f}")
print("Discount factor 2y:", f"{P2:.6f}")
print("Discount factor 3y:", f"{P3:.6f}")
print("Discount factor 4y:", f"{P4:.6f}")

# Simple forward rates for the periods 1-2, 2-3 and 3-4 years.
F1 = (P1 / P2 - 1) / tau
F2 = (P2 / P3 - 1) / tau
F3 = (P3 / P4 - 1) / tau
print("Forward 1y-2y, percent:", f"{100 * F1:.4f}")
print("Forward 2y-3y, percent:", f"{100 * F2:.4f}")
print("Forward 3y-4y, percent:", f"{100 * F3:.4f}")

# Caplets: d1 uses the fixing time; the payoff is discounted from the payment date.
cap1 = notional * tau * P2 * black(F1, K, 1.0, 0.26, 1)
cap2 = notional * tau * P3 * black(F2, K, 2.0, 0.25, 1)
cap3 = notional * tau * P4 * black(F3, K, 3.0, 0.24, 1)
cap = cap1 + cap2 + cap3
floor = notional * tau * (P2 * black(F1, K, 1.0, 0.26, -1) + P3 * black(F2, K, 2.0, 0.25, -1) + P4 * black(F3, K, 3.0, 0.24, -1))
swap = notional * tau * (P2 * (F1 - K) + P3 * (F2 - K) + P4 * (F3 - K))
print("Caplet 1y-2y:", f"{cap1:.2f}")
print("Caplet 2y-3y:", f"{cap2:.2f}")
print("Caplet 3y-4y:", f"{cap3:.2f}")
print("Cap:", f"{cap:.2f}")
# Bound for a backward-looking rate: let the last caplet's variance run to its payment date.
print("Caplet 3y-4y, variance to 4y:", f"{notional * tau * P4 * black(F3, K, 4.0, 0.24, 1):.2f}")
print("Floor:", f"{floor:.2f}")
print("Forward payer swap at 4%:", f"{swap:.2f}")
print("Cap minus floor:", f"{cap - floor:.2f}")

# 1y x 3y payer swaption: annuity, forward swap rate, Black-76 at 25%.
A = tau * (P2 + P3 + P4)
S = (P1 - P4) / A
payer = notional * A * black(S, K, 1.0, 0.25, 1)
receiver = notional * A * black(S, K, 1.0, 0.25, -1)
print("Annuity:", f"{A:.6f}")
print("Forward swap rate, percent:", f"{100 * S:.4f}")
print("Payer swaption, Black 25%:", f"{payer:.2f}")
print("Receiver swaption, Black 25%:", f"{receiver:.2f}")
print("Payer minus receiver:", f"{payer - receiver:.2f}")

# The normal vol that reproduces the Black price, by 60 bisection steps.
target = payer / (notional * A)
lo = 0.0001
hi = 0.05
for i in range(60):
    mid = 0.5 * (lo + hi)
    if bachelier(S, K, 1.0, mid, 1) > target:
        hi = mid
    else:
        lo = mid
vn = 0.5 * (lo + hi)
print("Matching normal vol, bp:", f"{10000 * vn:.2f}")
print("Rule sigma*sqrt(FK), bp:", f"{10000 * 0.25 * sqrt(S * K):.2f}")
print("Rule sigma*F, bp:", f"{10000 * 0.25 * S:.2f}")
print("Payer swaption, Bachelier matched:", f"{notional * A * bachelier(S, K, 1.0, vn, 1):.2f}")
print("Payer swaption, Bachelier at sigma*F:", f"{notional * A * bachelier(S, K, 1.0, 0.25 * S, 1):.2f}")

# If the forward swap rate falls to 1%, at-the-money premiums per unit annuity, in bp.
print("ATM at 1%, Black 25%, bp:", f"{10000 * black(0.01, 0.01, 1.0, 0.25, 1):.2f}")
print("ATM at 1%, Bachelier matched, bp:", f"{10000 * bachelier(0.01, 0.01, 1.0, vn, 1):.2f}")

# A negative forward: Black cannot take log(F/K); Bachelier can. Floorlet, F = -0.20%, K = 0, 80 bp vol.
print("Floorlet at F=-0.20%, Bachelier, bp:", f"{10000 * bachelier(-0.002, 0.0, 1.0, 0.008, -1):.2f}")

# When the model fails: the market holds the normal vol at vn while the forward swap rate falls
# 100 bp soon after the trade (annuity held fixed). Black's mark at 25%, and the Black vol that matches.
S_low = S - 0.01
payer_n = notional * A * bachelier(S_low, K, 1.0, vn, 1)
payer_b = notional * A * black(S_low, K, 1.0, 0.25, 1)
lo = 0.01
hi = 1.0
for i in range(40):
    mid = 0.5 * (lo + hi)
    if notional * A * black(S_low, K, 1.0, mid, 1) > payer_n:
        hi = mid
    else:
        lo = mid
print("Forward swap rate after the fall, percent:", f"{100 * S_low:.4f}")
print("Payer after the fall, normal vol held:", f"{payer_n:.2f}")
print("Payer after the fall, Black vol held at 25%:", f"{payer_b:.2f}")
print("Black mark too low by, percent:", f"{100 * (payer_n - payer_b) / payer_n:.1f}")
print("Black vol that matches, percent:", f"{50 * (lo + hi):.2f}")
# Deltas per unit of forward swap rate: N(d1) under Black, N(d) under Bachelier.
delta_b = phi((log(S / K) + 0.5 * 0.25 * 0.25) / 0.25)
delta_n = phi((S - K) / vn)
print("Black delta of the payer:", f"{delta_b:.4f}")
print("Bachelier delta of the payer:", f"{delta_n:.4f}")
print("Hedge gap per basis point:", f"{notional * A * (delta_b - delta_n) * 0.0001:.2f}")""",
        "expected": None,
        "task": 'Reprice the case at a 4.50% strike, keeping the curve, the ACT/360 accruals, the caplet volatilities of 26%, 25% and 24%, and the 25% swaption volatility. Report the three caplets, the cap and floor, and the forward payer swap at 4.50%, and check cap–floor parity. Then report the payer and receiver swaptions and check their parity, the matching normal volatility, both quick conversion rules, and the Bachelier price at σ_B·F. Finally give the last caplet with its variance run to four years. Explain why the σ_B·F rule now errs in the opposite direction from the case, and why the cap still exceeds the payer swaption although the swap is out of the money.',
        "solution": "The forwards are unchanged at 3.8201%, 4.3336% and 4.5397%, so only the third caplet is in the money at 4.50%. The caplets are 16,321.94, 49,000.44 and 66,292.61, and the cap is 131,614.99. The floor is 207,672.59. The forward payer swap at 4.50% is worth −76,057.59, and cap minus floor gives the same −76,057.59. The swaption's annuity and forward swap rate do not depend on the strike: 2.722047 and 4.2206%. The payer swaption is 83,877.53 and the receiver 159,935.13, and payer minus receiver is again −76,057.59. The matching normal volatility is 108.69 basis points. The rule σ_B√(FK) gives 108.95, while σ_B·F gives 105.51, and at that volatility the Bachelier payer is 80,547.95, 3,329.58 too low. In the case the strike was below the forward and σ_B·F overstated the normal volatility. Here the strike is above it, √(FK) exceeds F, and σ_B·F understates it. Run to four years, the last caplet's variance raises it from 66,292.61 to 76,099.83. The cap, at 131,614.99, still exceeds the payer swaption, at 83,877.53. A swap that is out of the money today can end in the money, and each caplet pays whenever its own period's rate ends above 4.50%, even if the swap as a whole does not.",
        "questions": [
            ("A caplet's rate fixes at 2 years and the payment is made at 3 years. In Black-76, which times set the variance and the discounting?", 'The variance runs to 2 years, and the payoff is discounted from 3 years', 'The variance runs to 3 years, and the payoff is discounted from 2 years', 'Both run to 2 years, since the payoff is known once the rate is fixed', 'The forward stops moving when the rate fixes, so the variance is σ² × 2. The cash is paid a year later, so the payoff is discounted with P(0, 3). Discounting from the fixing date ignores the year between knowing the amount and receiving it; running the variance to 3 years adds uncertainty the rate no longer has.'),
            ('Discount factors are P(0,1) = 0.97, P(0,2) = 0.94 and P(0,3) = 0.91, with annual accruals of exactly one year. On one curve, what is the forward swap rate of a swap from year 1 to year 3?', '3.24%', '3.00%', '6.00%', "The annuity is 0.94 + 0.91 = 1.85, and the floating leg is worth P(0,1) − P(0,3) = 0.06. So S = 0.06/1.85 = 3.24%. The figure 3.00% divides by the number of payments instead of the annuity, which ignores discounting. The figure 6.00% is the floating leg's value without dividing by the annuity at all."),
            ('A cap and a payer swaption cover the same three annual periods, at the same strike. Which must be worth at least as much?', 'The cap, since a portfolio of options is worth at least an option on the portfolio', 'The swaption, since it exercises on the entire swap and not one period at a time', 'Neither, because it depends on whether the swap is in or out of the money today', "At the swaption's expiry, each caplet is worth at least its forward rate agreement and at least zero. The sum of those is at least the positive part of their sum, which is the swaption's payoff. The ordering holds whatever the moneyness today; moneyness changes the size of the gap, as the case and the task show."),
            ('A one-year option on a 2.00% forward rate, struck at 2.00%, is quoted at a lognormal volatility of 30%. What is its normal volatility, approximately?', 'About 60 basis points a year', 'About 30 basis points a year', 'About 600 basis points a year', 'Near the money, σ_N ≈ σ_B√(FK) = 0.30 × 0.02 = 0.006, or 60 basis points a year, slightly less after the small correction for σ²T. The figure 30 basis points halves the rate level. The figure 600 basis points treats 2.00% as 0.2, which mixes units.'),
        ],
        "references": [
            ('Black 1976 · The pricing of commodity contracts (Journal of Financial Economics)', 'https://doi.org/10.1016/0304-405X(76)90024-6'),
            ('Brigo and Mercurio 2006 · Interest Rate Models: Theory and Practice, 2nd edition (Springer)', 'https://doi.org/10.1007/978-3-540-34604-3'),
            ('Alternative Reference Rates Committee · SOFR transition (Federal Reserve Bank of New York)', 'https://www.newyorkfed.org/arrc/sofr-transition'),
        ],
        "terms": [
            ('Annuity', "The value of receiving each fixed-leg accrual fraction at its payment date, the sum of τⱼ P(0, Tⱼ); it converts a swap rate into money and serves as the swaption's numeraire."),
            ('Forward swap rate', "The fixed rate that makes a forward-starting swap worth zero today: the floating leg's value divided by the annuity."),
            ('Normal volatility', "The volatility of a rate's absolute changes, in basis points per square root of a year, used by the Bachelier model and valid at zero and negative rates."),
        ],
    },
    {
        "id": '28.8',
        "part": 2,
        "title": 'Delta and gamma hedging: rebalancing, P&L attribution, costs and VaR',
        "objective": "Simulate a discretely rebalanced delta hedge, explain its P&L by gamma and realized volatility, price the cost of rebalancing with Leland's volatility, and measure what a gamma hedge and a delta-gamma VaR do and do not capture.",
        "principle": r"""Lesson 28.1 derived the Black–Scholes–Merton price from a hedge that rebalances continuously, at no cost, under a known volatility. A desk can do none of those things. It rebalances at discrete times, pays to trade, and only learns the volatility afterwards. This lesson measures what each gap costs.

**Where the hedged P&L comes from.** Take a short call, delta-hedged with the stock and financed at $r$. Over one step of length $\Delta t$, expand the option's value to second order and use the pricing equation of Lesson 28.1 to replace theta. The hedge cancels the first-order term, and what remains is
$$\delta\text{P\&L}_i\approx\tfrac12\Gamma_iS_i^2\big(\sigma_{\text{imp}}^2\Delta t-R_i^2\big),\qquad R_i=\frac{S_{i+1}-S_i}{S_i}.$$
Theta pays the hedger $\tfrac12\Gamma S^2\sigma_{\text{imp}}^2\Delta t$ for each step, and the realized squared return costs $\tfrac12\Gamma S^2R_i^2$. Summed over the life of the option, a hedged short option is short **realized variance against implied variance, weighted by dollar gamma** $\Gamma S^2$. It loses when the market moves more than the volatility it was sold at, and most where gamma is largest: near the strike, close to expiry. A long option position has the opposite sign. This sum is the **gamma attribution**, the core of a daily P&L explain.

**Hedging noise.** Even when realized volatility equals implied over the life of the option, each $R_i^2$ differs from $\sigma^2\Delta t$. So a discrete hedge leaves an error with mean near zero and a spread that falls with the square root of the number of rebalances: four times as many trades roughly halves the standard deviation. Rebalancing more often never removes the exposure to realized volatility; it only removes the noise around it.

**Transaction costs.** Each rebalance trades $|\Delta_{i+1}-\Delta_i|$ shares. The shares traded per step scale like $\Gamma S\sigma\sqrt{\Delta t}$, so with a proportional cost rate $k$ the cost per step scales like $k\,\Gamma S^2\sigma\sqrt{\Delta t}$, and total cost over $N$ steps grows like $\sqrt N$ while the hedging error falls like $1/\sqrt N$. Leland (1985) folded the cost into the price. With $k$ the **round-trip** cost as a fraction of the value traded, the writer of a call or put delta-hedges with, and charges, an adjusted volatility
$$\sigma_L^2=\sigma^2\Big(1+\sqrt{\tfrac2\pi}\,\frac{k}{\sigma\sqrt{\Delta t}}\Big).$$
A hedger with a long option position uses the minus sign, since costs then reduce what the option is worth to them. The adjustment grows as $\Delta t$ shrinks: rebalancing more often is paid for in volatility points. With the proportional rate $k$ held constant, Leland's replication error does not vanish as rebalancing becomes continuous. Treat $\sigma_L$ as a pricing adjustment, not a guarantee.

**Gamma hedging.** The stock has no gamma, so only another option can reduce the book's gamma. To neutralize $\Gamma_{\text{book}}$ with an option of gamma $\Gamma_2$, buy $n_2=-\Gamma_{\text{book}}/\Gamma_2$ of it, then reset delta with the stock. Under Black–Scholes–Merton, vega equals $\Gamma S^2\sigma T$. A gamma hedge with an option of a different maturity therefore leaves vega behind: per unit of gamma, longer options carry more vega. **Gamma-neutral is not vega-neutral.** Neutralizing both needs two options, and the residual risk moves to the term structure and skew of volatility.

**Delta–gamma VaR.** For small moves,
$$\Delta V\approx\Delta\,\delta S+\tfrac12\Gamma\,\delta S^2+\Theta\,\delta t+\mathcal V\,\delta\sigma.$$
A delta-normal VaR keeps only the first term. It reports zero risk for a delta-hedged short-gamma book, whose loss is $\tfrac12|\Gamma|\delta S^2$ whichever way the price moves. For a pure quadratic loss, the 99% quantile of $|\delta S|$ is two-sided: $2.576\,\sigma_{\text{day}}S$, not $2.326$. Books with both delta and gamma need simulation or a moment-based approximation, and full revaluation is the check on all of them. Stress scenarios (Lesson 2.26) cover the large moves where the quadratic is wrong.

**Better deltas.** The model delta assumes volatility stays put when the price moves. Hull and White (2017) note that, because price and volatility moves are correlated, the usual delta does not minimize the variance of the hedged position. They determine a model for this minimum-variance delta empirically, test it on S&P 500 options and report that it improves on stochastic-volatility models, with further results for the S&P 100, the Dow Jones, individual stocks, and commodity and interest-rate ETFs. Deep hedging (Buehler, Gonon, Teichmann and Wood 2019) goes further. It learns a hedging strategy under frictions such as transaction costs, market impact, liquidity constraints and risk limits, optimizing a convex risk measure, in a structure that does not depend on specific market dynamics. Its illustrations use a simulated Heston market with transaction costs.

**Evidence.** Mixed. The hedging results come from a synthetic experiment, 100 seeded paths simulated at the implied volatility, and the Leland and delta–gamma figures are theoretical formulas evaluated at fictional inputs. The fat-tailed returns in the workflow are a synthetic assumption. Hull and White's results rest on historical observations of option prices, as reported in their study.""",
        "case": r"""Cedar Capital's desk is short a three-month at-the-money call: $S=K=100$, $T=0.25$, implied volatility 20%, $r=3\%$ continuously compounded, and no dividends. It delta-hedges with the stock at 20 equal intervals, $\Delta t=0.0125$ years or about every three trading days. All P&L figures are present values per option at the start. Paths are simulated at the implied volatility with the runtime's LCG, seed 219.

**Step 1: the starting position.** The call sells for 4.3576. Its delta is 0.5497, its gamma 0.039584, and its vega 0.1979 per volatility point.

**Step 2: one path in detail.** On the first path the stock ends at 113.5014. Its realized volatility, $\sqrt{\sum R_i^2/T}$ from simple returns, is 24.17%, above the 20% the call was sold at. The 20-rebalance hedge loses 1.3875. The gamma attribution, summed step by step, predicts −1.4032, so realized against implied volatility explains the loss to within 0.016. The 5-rebalance hedge on the same path loses only 0.7678. With few rebalances, the timing of each trade against the path's moves adds noise of its own, and on this path the noise happened to help.

**Step 3: hedging noise across 100 paths.** At 20 rebalances the hedged P&L has mean 0.0448 and standard deviation 0.7849. At 5 rebalances it has mean 0.1625 and standard deviation 1.4065. Both means are within 1.2 standard errors of zero. The ratio of the standard deviations is 1.792, against the theoretical 2 for four times as many trades.

**Step 4: the cost of rebalancing.** With a round-trip cost of $k=0.5\%$, or 0.25% each way, the average present value of rebalancing costs is 0.3535 at 20 rebalances and 0.1506 at 5. Quadrupling the trades multiplies the cost by 2.3, close to the $\sqrt4=2$ the scaling predicts. Leland's volatility is 21.71% for 20 rebalances and 20.87% for 5, which adds 0.3387 and 0.1728 to the price. At 20 rebalances that matches the simulated cost closely. At 5 it is less accurate, because the formula is asymptotic in small $\Delta t$ and the simulated hedger uses the unadjusted delta. Going from 5 to 20 rebalances nearly halves the risk, for about 0.20 per option in extra cost.

**Step 5: delta–gamma VaR of a book.** Scale up to 10,000 short calls, delta-hedged. The one-day 99% move is $2.5758\times0.20\times100/\sqrt{252}=3.2452$ in either direction. A delta-normal VaR says zero. The delta–gamma loss is $\tfrac12\times10{,}000\times0.039584\times3.2452^2=2{,}084.40$. Full revaluation, a day later, gives −1,645.66 for the rise and −1,771.28 for the fall. One day of time decay, 375.69, offsets part of the loss, and gamma shrinks as the price moves away from the strike.

**Step 6: a gamma hedge.** Neutralize gamma with the six-month 105 call of Lesson 28.1, whose gamma is 0.027813. That takes 14,232 calls, and resetting delta leaves a short stock position of 668 shares. The full-revaluation P&L for the 99% move is now +23.18 up and −36.62 down. But vega has gone from −1,979.2 per point to +1,979.2. The hedge option's maturity is twice the book's, so by $\text{vega}=\Gamma S^2\sigma T$ it carries twice the vega per unit of gamma. The book has swapped gamma risk for an equal and opposite volatility position.""",
        "workflow": r"""**Tools.** Build the hedge simulator in vectorized numpy: one array of paths, deltas from the pricer of Lesson 28.1, and the P&L as discounted hedge gains minus the discounted payoff, as in `independent()` below. Record a daily P&L explain with columns for delta, gamma, theta, vega and an unexplained residual. A large or trending residual means the model or the data is wrong. QuantLib's `ql.BlackCalculator` and the pricing engines of Lesson 28.1 supply consistent Greeks across a book.

**Diagnostics.**
- **P&L explain.** Compare the gamma-and-theta attribution with the realized hedged P&L each day. In Step 2 they agree to 0.016 over the option's life, with 20 rebalances.
- **Check against a long run.** A 200,000-path numpy run of the case gives standard deviations of 0.752 and 1.448, a ratio of 1.93, with both means within 0.002 of zero. Simulated at a realized 25% while the price and hedge use 20%, the same run gives a mean P&L of −0.987, against 0.990 from repricing the call at 25%: underpricing volatility costs the same whether it shows up in the price or in the hedge.
- **Realized against implied.** Track the realized volatility of the underlying over each option's life against the volatility it was traded at. That gap, weighted by dollar gamma, is the expected P&L.
- **Costs against the Leland adjustment** at the desk's actual rebalancing frequency and cost per trade.
- **VaR against full revaluation** for the actual book, and against historical and hypothetical stresses (Lesson 2.26).
- **Second-order exposures after any hedge:** check vega by maturity, and skew, after a gamma hedge.

**Failure modes.**
- **Treating a delta-hedged book as riskless.** It is short or long realized volatility.
- **Rebalancing on a fixed clock through a gap.** An overnight move cannot be hedged at intermediate prices, and the whole $\tfrac12\Gamma\,\delta S^2$ is realized at once.
- **Gamma-neutral books with large vega or skew exposure,** as in Step 6.
- **Ignoring liquidity.** A hedge that is cheap for one desk can move the market when many hedgers run the same rule.
- **Delta-normal VaR on option books,** and delta–gamma VaR for moves where the quadratic fails.

**When the model fails.** Step 5 took the one-day move to be normal. Suppose instead that daily returns follow a Student t distribution with 4 degrees of freedom, scaled to the same 20% volatility. This is an assumption for illustration, not a claim about any market. The t's 99.5% quantile is 4.6041 and its standard deviation is $\sqrt2$, so the 99% two-sided move becomes 4.1017 points instead of 3.2452. The delta–gamma loss rises from 2,084.40 to 3,329.70, and full revaluation gives −2,821.57 for the rise and −3,053.21 for the fall, against −1,645.66 and −1,771.28 under the normal. The normal 99% move is also exceeded more often than the model promises: with probability 2.19% under the t, about 5.5 days in 252 instead of 2.5. The diagnostic is a backtest that counts the days on which the underlying moves by more than that day's 99% move and compares the count with 1% of the days tested. Counting the book's losses against the 2,084.40 VaR would understate the problem, because full revaluation at the normal 99% move loses less than that. The gap between 5.5 and 2.5 a year is small enough that several years of data are needed to tell them apart reliably, so stress scenarios (Lesson 2.26) have to cover the tail in the meantime.

**What to report.** Give the hedging rule and frequency, the realized and implied volatility, the P&L attribution with its residual, trading costs against the Leland estimate, delta–gamma and full-revaluation VaR, and the vega and gap exposure left after hedging.""",
        "formula": '\\delta\\text{P\\&L}_i\\approx\\tfrac12\\Gamma_iS_i^2\\big(\\sigma_{\\text{imp}}^2\\Delta t-R_i^2\\big)\\ \\text{(short option)},\\qquad \\sigma_L^2=\\sigma^2\\Big(1+\\sqrt{\\tfrac2\\pi}\\frac{k}{\\sigma\\sqrt{\\Delta t}}\\Big),\\qquad \\Delta V\\approx\\Delta\\,\\delta S+\\tfrac12\\Gamma\\,\\delta S^2+\\Theta\\,\\delta t',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, sin, pi

# Normal CDF: Hart's double-precision rational approximation (agrees with exact values to about 1e-16).
def phi(x):
    z = x
    if z < 0:
        z = -z
    if z > 37.0:
        tail = 0.0
    else:
        e = exp(-0.5 * z * z)
        if z < 7.07106781186547:
            num = ((((((0.0352624965998911 * z + 0.700383064443688) * z + 6.37396220353165) * z + 33.912866078383) * z + 112.079291497871) * z + 221.213596169931) * z + 220.206867912376)
            den = (((((((0.0883883476483184 * z + 1.75566716318264) * z + 16.064177579207) * z + 86.7807322029461) * z + 296.564248779674) * z + 637.333633378831) * z + 793.826512519948) * z + 440.413735824752)
            tail = e * num / den
        else:
            tail = e / (z + 1 / (z + 2 / (z + 3 / (z + 4 / (z + 0.65))))) / 2.506628274631
    if x > 0:
        return 1.0 - tail
    return tail

# Cedar Capital is short one 3-month at-the-money call and delta-hedges it with the stock.
# Rates continuously compounded; volatility per sqrt(year); time in years.
S0 = 100.0
K = 100.0
T = 0.25
vol = 0.20
r = 0.03
n = 20
dt = T / n
kappa = 0.0025             # one-way cost, so the round-trip cost k is 0.5%

def call(s, tau, v, k):
    sq = v * sqrt(tau)
    d1 = (log(s / k) + (r + 0.5 * v * v) * tau) / sq
    nd = 0.3989422804014327 * exp(-0.5 * d1 * d1)
    return [s * phi(d1) - k * exp(-r * tau) * phi(d1 - sq), phi(d1), nd / (s * sq), s * nd * sqrt(tau) / 100]

g0 = call(S0, T, vol, K)
premium = g0[0]
print("Call premium:", f"{premium:.4f}")
print("Delta:", f"{g0[1]:.4f}")
print("Gamma:", f"{g0[2]:.6f}")
print("Vega per vol point:", f"{g0[3]:.4f}")

lnK = log(K)
carry = r + 0.5 * vol * vol
drift = (r - 0.5 * vol * vol) * dt
step_sd = vol * sqrt(dt)
grow = exp(r * dt)
back = exp(-r * dt)
disc_T = exp(-r * T)

# Paths: x is the log price; each Box-Muller pair drives two consecutive steps.
# The 20-rebalance hedge trades on every date; the 5-rebalance hedge on every 4th date of the same path.
npath = 100
state = 219
s1 = 0.0
s2 = 0.0
f1 = 0.0
f2 = 0.0
c20_sum = 0.0
c5_sum = 0.0
for p in range(npath):
    x = log(S0)
    s = S0
    d20 = g0[1]
    d5 = g0[1]
    b20 = premium - d20 * S0
    b5 = b20
    c20 = 0.0
    c5 = 0.0
    disc = 1.0
    attr = 0.0
    rsq = 0.0
    gm = g0[2]
    for i in range(n):
        if i % 2 == 0:
            state = (1103515245 * state + 12345) % 2147483648
            u1 = (state + 0.5) / 2147483648
            state = (1103515245 * state + 12345) % 2147483648
            rad = sqrt(-2.0 * log(u1))
            ang = 2.0 * pi * (state + 0.5) / 2147483648
            z = rad * cos(ang)
            spare = rad * sin(ang)
        else:
            z = spare
        x += drift + step_sd * z
        s_new = exp(x)
        if p == 0:
            ret = s_new / s - 1
            attr += disc * 0.5 * gm * s * s * (vol * vol * dt - ret * ret)
            rsq += ret * ret
        s = s_new
        b20 *= grow
        b5 *= grow
        disc *= back
        if i < n - 1:
            tau = T - (i + 1) * dt
            sq = vol * sqrt(tau)
            d1 = (x - lnK + carry * tau) / sq
            dl = phi(d1)
            gm = 0.3989422804014327 * exp(-0.5 * d1 * d1) / (s * sq)
            trade = dl - d20
            c20 += abs(trade) * s * disc
            b20 -= trade * s
            d20 = dl
            if i % 4 == 3:
                trade = dl - d5
                c5 += abs(trade) * s * disc
                b5 -= trade * s
                d5 = dl
    pay = max(s - K, 0.0)
    pnl20 = (b20 + d20 * s - pay) * disc_T
    pnl5 = (b5 + d5 * s - pay) * disc_T
    if p == 0:
        print("Path 1 final price:", f"{s:.4f}")
        print("Path 1 realized vol:", f"{sqrt(rsq / T):.4f}")
        print("Path 1 P&L, 20 rebalances:", f"{pnl20:.4f}")
        print("Path 1 gamma attribution:", f"{attr:.4f}")
        print("Path 1 P&L, 5 rebalances:", f"{pnl5:.4f}")
    s1 += pnl20
    s2 += pnl20 * pnl20
    f1 += pnl5
    f2 += pnl5 * pnl5
    c20_sum += kappa * c20
    c5_sum += kappa * c5

m = npath
mean20 = s1 / m
sd20 = sqrt((s2 - m * mean20 * mean20) / (m - 1))
mean5 = f1 / m
sd5 = sqrt((f2 - m * mean5 * mean5) / (m - 1))
print("Mean P&L, 20 rebalances:", f"{mean20:.4f}")
print("SD of P&L, 20 rebalances:", f"{sd20:.4f}")
print("Mean P&L, 5 rebalances:", f"{mean5:.4f}")
print("SD of P&L, 5 rebalances:", f"{sd5:.4f}")
print("SD ratio, 5 against 20:", f"{sd5 / sd20:.3f}")
print("Mean trading cost, 20 rebalances:", f"{c20_sum / m:.4f}")
print("Mean trading cost, 5 rebalances:", f"{c5_sum / m:.4f}")

# Leland: sigma_L^2 = sigma^2 (1 + sqrt(2/pi) k / (sigma sqrt(dt))), k the round-trip cost.
k_rt = 2 * kappa
vol_l20 = vol * sqrt(1 + sqrt(2 / pi) * k_rt / (vol * sqrt(T / 20)))
vol_l5 = vol * sqrt(1 + sqrt(2 / pi) * k_rt / (vol * sqrt(T / 5)))
print("Leland vol, 20 rebalances:", f"{vol_l20:.4f}")
print("Leland add-on, 20 rebalances:", f"{call(S0, T, vol_l20, K)[0] - premium:.4f}")
print("Leland vol, 5 rebalances:", f"{vol_l5:.4f}")
print("Leland add-on, 5 rebalances:", f"{call(S0, T, vol_l5, K)[0] - premium:.4f}")

# Delta-gamma VaR of a book short 10,000 calls, delta-hedged: 1 day, 99%, two-sided move for a quadratic.
book = 10000.0
move = 2.5758293035489 * vol * S0 / sqrt(252)
t1 = T - 1.0 / 252
dg_loss = 0.5 * book * g0[2] * move * move
up = -book * (call(S0 + move, t1, vol, K)[0] - premium) + book * g0[1] * move
down = -book * (call(S0 - move, t1, vol, K)[0] - premium) - book * g0[1] * move
print("One-day 99% move:", f"{move:.4f}")
print("Delta-gamma loss:", f"{dg_loss:.2f}")
print("One day of time decay on the book:", f"{-book * (call(S0, t1, vol, K)[0] - premium):.2f}")
print("Full revaluation P&L, up:", f"{up:.2f}")
print("Full revaluation P&L, down:", f"{down:.2f}")

# Gamma hedge with the 6-month 105 call of Lesson 28.1, then re-hedge delta with stock.
h = call(S0, 0.5, vol, 105.0)
n2 = book * g0[2] / h[2]
stock = book * g0[1] - n2 * h[1]
print("Hedge call gamma:", f"{h[2]:.6f}")
print("Hedge calls bought:", f"{n2:.0f}")
print("Stock position after gamma hedge:", f"{stock:.0f}")
print("Book vega before, per point:", f"{-book * g0[3]:.1f}")
print("Book vega after, per point:", f"{-book * g0[3] + n2 * h[3]:.1f}")
h_up = call(S0 + move, 0.5 - 1.0 / 252, vol, 105.0)[0] - h[0]
h_down = call(S0 - move, 0.5 - 1.0 / 252, vol, 105.0)[0] - h[0]
print("Gamma-hedged P&L, up:", f"{-book * (call(S0 + move, t1, vol, K)[0] - premium) + n2 * h_up + stock * move:.2f}")
print("Gamma-hedged P&L, down:", f"{-book * (call(S0 - move, t1, vol, K)[0] - premium) + n2 * h_down - stock * move:.2f}")

# An overnight gap from 100 to 108 for the delta-hedged short book, one day later.
gap = call(108.0, t1, vol, K)
print("Gap: new delta:", f"{gap[1]:.4f}")
print("Gap: shares to buy:", f"{book * (gap[1] - g0[1]):.0f}")
print("Gap: gamma estimate of shares:", f"{book * g0[2] * 8.0:.0f}")
print("Gap: full revaluation P&L:", f"{-book * (gap[0] - premium) + book * g0[1] * 8.0:.2f}")
print("Gap: delta-gamma P&L:", f"{-0.5 * book * g0[2] * 64.0:.2f}")

# When the model fails: daily returns are Student t with 4 degrees of freedom, scaled to the same
# 20% volatility. Its CDF is closed-form: F(t) = 1/2 + t / (2 sqrt(4 + t^2)) (1 + 2 / (4 + t^2)).
def t4_cdf(tv):
    return 0.5 + tv / (2 * sqrt(4 + tv * tv)) * (1 + 2 / (4 + tv * tv))

lo = 0.0
hi = 20.0
for i in range(60):
    mid = 0.5 * (lo + hi)
    if t4_cdf(mid) > 0.995:
        hi = mid
    else:
        lo = mid
q995 = 0.5 * (lo + hi)
scale = sqrt(2.0 / 4.0)          # a t(4) variable has variance 4 / (4 - 2) = 2
move_t = q995 * scale * vol * S0 / sqrt(252)
up_t = -book * (call(S0 + move_t, t1, vol, K)[0] - premium) + book * g0[1] * move_t
down_t = -book * (call(S0 - move_t, t1, vol, K)[0] - premium) - book * g0[1] * move_t
p_exceed = 2 * (1 - t4_cdf(2.5758293035489 / scale))
print("t(4) 99.5% quantile:", f"{q995:.4f}")
print("One-day 99% move under t(4):", f"{move_t:.4f}")
print("Delta-gamma loss under t(4):", f"{0.5 * book * g0[2] * move_t * move_t:.2f}")
print("Full revaluation P&L under t(4), up:", f"{up_t:.2f}")
print("Full revaluation P&L under t(4), down:", f"{down_t:.2f}")
print("Chance a t(4) day exceeds the normal 99% move, percent:", f"{100 * p_exceed:.2f}")
print("Expected exceedances per 252 days, t(4):", f"{252 * p_exceed:.1f}")
print("Expected exceedances per 252 days, normal:", f"{252 * 0.01:.1f}")""",
        "expected": None,
        "task": "Rerun the worksheet with the implied volatility, and the volatility used to simulate the paths, both raised to 25%, keeping everything else: S = K = 100, T = 0.25, r = 3% continuously compounded, 20 and 5 rebalances, seed 219, 100 paths, a 0.5% round-trip cost, and the six-month 105 call as the gamma hedge. Report the premium and Greeks; path 1's final price, realized volatility, hedged P&L and attribution; the mean and standard deviation of the hedged P&L at both frequencies; the mean costs and the Leland volatilities and add-ons; the delta-gamma loss and both full revaluations; the gamma hedge and the vega before and after it; and the gap to 108. Explain why the trading cost barely changes while the delta-gamma loss rises by a quarter.",
        "solution": "The call costs 5.3474, with delta 0.5487, gamma 0.031677 and vega 0.1980 per point. Path 1 is driven by the same draws, so it ends higher, at 116.7504, with realized volatility 30.25%. The 20-rebalance hedge loses 1.7748 against an attribution of −1.7944, and the 5-rebalance hedge loses 0.9408. Across the 100 paths the P&L has mean 0.0495 and standard deviation 0.9835 at 20 rebalances, and mean 0.2000 and standard deviation 1.7605 at 5, a ratio of 1.790. The mean costs are 0.3551 and 0.1511, almost the same as at 20%. Leland's volatility is 26.72% and 25.88%, adding 0.3414 and 0.1736 to the price. The one-day 99% move is 4.0565, the delta-gamma loss 2,606.30, and full revaluation gives −2,068.61 up and −2,237.45 down. The gamma hedge takes 14,111 of the 105 calls and a short stock position of 990, and moves vega from −1,979.8 to +1,979.8 per point. After it, the P&L for the 99% move is +20.36 up and −39.18 down. On the gap to 108 the delta rises to 0.7710, so the desk must buy 2,223 shares against a gamma estimate of 2,534, and it loses 8,928.43 against a delta-gamma estimate of 10,136.58. The trading cost barely changes because each rebalance trades about ΓSσ√Δt shares, and gamma falls in proportion as volatility rises. The delta-gamma loss is ½Γ(2.576σS√(1/252))², which grows like Γσ², so it rises by the factor 25/20 = 1.25.",
        "questions": [
            ('A delta-hedged short call has gamma 0.04 at S = 100, and its implied volatility is 20%. Over one trading day (Δt = 1/252) the stock moves by 2%. What is the approximate hedged P&L for that day?', '−0.0483', '+0.0483', '−0.0800', "½ΓS²(σ²Δt − R²) = ½ × 0.04 × 10,000 × (0.04/252 − 0.0004) = 200 × (0.000159 − 0.0004) = −0.0483. The move was larger than the day's implied variance allows, so the short-gamma position loses. The figure −0.0800 forgets the theta the position earns, and +0.0483 has the sign of a long option."),
            ("Volatility is 20%, rebalancing is weekly (Δt = 1/52), and the round-trip cost is k = 1%. What volatility should the writer of a call use under Leland's adjustment?", '22.70%', '16.88%', '21.39%', "The adjustment term is √(2/π) × 0.01/(0.20 × √(1/52)) = 0.2877, so σ_L = 0.20 × √1.2877 = 22.70% for the writer, who must cover costs. The figure 16.88% uses the minus sign, which applies to an option holder. The figure 21.39% plugs in the one-way cost of 0.5%, but Leland's k is the round-trip cost."),
            ('A desk short three-month options makes its book gamma-neutral by buying one-year options. Under Black–Scholes–Merton, what vega position is left?', 'Long vega, since longer options carry more vega per unit of gamma', 'Zero vega, since a gamma-neutral book is also neutral to volatility', 'Short vega, since the book is still short all of its 3-month options', 'Vega equals ΓS²σT, so per unit of gamma a one-year option carries four times the vega of a three-month option. Buying enough one-year gamma to offset the short three-month gamma buys more vega than the book is short. Neutralizing both gamma and vega needs two different options.'),
            ("A delta-hedged book has gamma −500 per point, and the daily standard deviation of the underlying's move is 1.5 points. What is its one-day 99% delta-gamma loss?", '3,732', '3,044', '0', 'The loss is ½ × 500 × δS², whichever way the price moves, so the 99% quantile of |δS| is two-sided: 2.576 × 1.5 = 3.864, and the loss is 250 × 3.864² = 3,732. The figure 3,044 uses the one-sided 2.326. Zero is the delta-normal answer, which ignores gamma entirely.'),
        ],
        "references": [
            ('Leland 1985 · Option pricing and replication with transactions costs (Journal of Finance)', 'https://doi.org/10.1111/j.1540-6261.1985.tb02383.x'),
            ('Hull and White 2017 · Optimal delta hedging for options (Journal of Banking & Finance)', 'https://doi.org/10.1016/j.jbankfin.2017.05.006'),
            ('Buehler, Gonon, Teichmann and Wood 2019 · Deep hedging (Quantitative Finance)', 'https://doi.org/10.1080/14697688.2019.1571683'),
        ],
        "terms": [
            ('Gamma attribution', "The part of a hedged option's P&L explained by ½ΓS² times the gap between implied variance and the squared realized return, summed over the hedging steps."),
            ('Leland volatility', 'A volatility raised (for the option writer) or lowered (for the holder) to price the proportional transaction costs of rebalancing at a fixed interval.'),
            ('Delta-gamma VaR', "A value-at-risk that approximates the position's P&L by its delta and gamma terms, so it sees the loss of a delta-hedged short-gamma book that a delta-only VaR misses."),
        ],
    },
    {
        "id": '28.9',
        "part": 3,
        "title": 'Capstone: an options pricing and hedging engine',
        "objective": 'Join closed-form, tree and simulation pricers, Greeks, implied volatility and a hedging simulator into one tested engine, and judge each result against the error its method is known to have.',
        "principle": r"""The course built its tools one at a time. Lesson 28.1 covered the Black–Scholes–Merton price and Greeks, 28.2 trees and early exercise, and 28.3 local and stochastic volatility. Lesson 28.4 fitted smiles and checked them for arbitrage, 28.5 priced barriers, Asians and digitals, and 28.6 priced by simulation. Lesson 28.7 moved to rate options, and 28.8 hedged discretely, with costs. An engine joins them into one pipeline: market data, then calibration, then prices by more than one method, then Greeks, then hedging and risk, then a report. The capstone asks you to build it so that every stage can be checked on its own. Five design rules carry most of the weight.

**Conventions travel with the numbers.** Every input carries its units and conventions: continuously compounded rates and dividend yield, the time measure (ACT/365 years here), volatility per $\sqrt{\text{year}}$, and vega per volatility point. Most pricing disagreements between two systems are convention disagreements: a 365-day year against 360, an annual yield read as continuous, a vega per unit read as per point. QuantLib, for example, returns vega per unit of volatility.

**Every method has a known error, and agreement is judged against it.** A closed form is exact for its model. A CRR tree with $N$ steps converges like $N^{-1}$ and oscillates between odd and even $N$ as the strike moves relative to the nodes (Lesson 28.2). Averaging neighbours or Richardson extrapolation removes most of that error. A Monte Carlo price carries a standard error, and agreement means a gap of a few standard errors, not a gap below a fixed number. A central-difference Greek with bump $h$ has a truncation error of order $h^2$; for delta it is about $\tfrac{h^2}{6}\,\partial^3C/\partial S^3$. A test whose tolerance is not derived from the method's error either passes bugs or fails correct code.

**Invariants that hold in every model.** Some identities hold whatever the volatility model. Put–call parity, $C-P=Se^{-qT}-Ke^{-rT}$, holds to machine precision. So do the price bounds $\max(Se^{-qT}-Ke^{-rT},0)\le C\le Se^{-qT}$, monotonicity and convexity in strike, in–out parity for barriers (Lesson 28.5), and cap–floor parity (Lesson 28.7). In maturity, the model-free statement is about total implied variance at a fixed forward moneyness, which cannot fall as maturity rises (Lesson 28.4). Prices themselves need not rise: with $S=100$, $r=3\%$, $q=1\%$ and $\sigma=25\%$, a 150-strike put falls from 48.36 to 45.14 between six months and five years, and a 20-strike call from 79.80 to 77.92. For European calls, a rising price is guaranteed when $q=0$ and $r\ge0$, but not in general. They are the cheapest tests an engine can run, and a failure is always a bug or a data error, never model risk.

**Price and hedge are separate questions.** Methods that agree on the price can still leave a large hedging error. With discrete rebalancing, the spread of the hedged P&L, from Lesson 28.8, is often larger than any difference between pricing methods. A report states both, and the costs of the hedge with them.

**Independent valuation and limits.** An engine is a control as much as a calculator. An independent price verification reprices each position with market data the trader does not choose, compares the trader's mark, and translates any gap into the units the market quotes. For options that unit is implied volatility, because a price gap within Monte Carlo noise can still be a gap of half a volatility point. Limits on delta, gamma, vega and stress loss, and the reconciliation of positions with the exchange and the custodian, complete the control. The verification is useful only if it is independent of the desk whose book it checks.

**Evidence.** Theoretical model and synthetic experiments: the closed form and the tree evaluate the Black–Scholes–Merton model at fictional inputs, and the simulation and the hedge are seeded synthetic experiments. The realized-volatility failure in the workflow is a theoretical calculation under an assumed volatility.""",
        "case": r"""Cedar Capital's independent price verification team checks a desk's mark on a six-month at-the-money index call: $S=K=100$, $T=0.5$, $\sigma=25\%$ from the team's own volatility source, $r=3\%$ and a dividend yield of $q=1\%$, both continuously compounded. The worksheet prices the call three ways, checks the Greeks two ways and summarizes a hedge.

**Step 1: the closed form and its invariants.** The BSM call is 7.479356 and the put 6.489302. Put–call parity, $C-P=100e^{-0.005}-100e^{-0.015}$, holds with a printed gap of 0.000 in units of $10^{-12}$. The analytic delta is 0.554846, gamma 0.022220, and vega 0.277754 per volatility point.

**Step 2: Greeks by bump and reprice.** Central differences with a one-point spot bump give delta 0.554779 and gamma 0.022215. A one-point volatility bump gives vega 0.277753. The delta differs from the analytic value by 0.000067, the size of the $h^2$ truncation term, so a test for this bump should allow about $10^{-4}$, not $10^{-8}$.

**Step 3: the tree.** With $N=50$, the up probability is $p=(e^{(r-q)\Delta t}-d)/(u-d)=0.497750$. The tree gives 7.444525, 0.034831 below the closed form. With $N=51$ it gives 7.513277, and the average of the two is 7.478901, within 0.0005 of the closed form. In volatility terms the $N=50$ price implies 24.8746%, 0.13 points low. The tree's delta from its first step is 0.554617.

**Step 4: the simulation.** Exact terminal sampling with 3,000 antithetic pairs (seed 2895) gives 7.6264 with a standard error of 0.1206. That is 1.22 standard errors above the closed form, so it passes a three-standard-error test. The standard error is 1.6% of the price. To verify a mark to 0.01 by simulation alone would take about 436,000 pairs, which is why the closed form and the tree, not the simulation, anchor the check for a European payoff.

**Step 5: the desk's mark.** The desk marks the call at 7.62, citing its own simulation. The engine's closed form says 7.4794, the tree average agrees to 0.0005, and the engine's own simulation agrees to 1.22 standard errors. The desk's 7.62 is also within simulation noise of the closed form: 1.17 standard errors at this run's 0.1206. But the volatility implied by 7.62 is 25.5064%, half a volatility point above the team's 25% source. The gap is a market-data question, not a model question: which volatility is right for this strike and expiry? Reporting it as half a volatility point makes that visible. Reported as "within Monte Carlo noise", it would hide it.

**Step 6: the hedge.** Short the call at the BSM price and delta-hedge at 10 equal dates over 100 paths (seed 2896), reinvesting dividends in the stock. The hedged P&L has mean 0.0168 and standard deviation 1.7541, or 23% of the premium. With a 0.5% round-trip cost the mean trading cost is 0.2277. Leland's volatility for this frequency is 25.8767%, which adds 0.2435 to the price, close to the simulated cost. The hedging uncertainty is more than ten times the gap between any two pricing methods.""",
        "workflow": r"""**Tools.** Build the engine as a small Python package with numpy and scipy, and use QuantLib as an external cross-check. This recipe reproduces Steps 1 and 3:

```python
import QuantLib as ql

today = ql.Date(9, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual360()                      # a 180-day expiry gives T = 0.5 exactly
spot = ql.QuoteHandle(ql.SimpleQuote(100.0))
rates = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.03, dc))
divs = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.01, dc))
vols = ql.BlackVolTermStructureHandle(ql.BlackConstantVol(today, ql.NullCalendar(), 0.25, dc))
process = ql.BlackScholesMertonProcess(spot, divs, rates, vols)
option = ql.VanillaOption(ql.PlainVanillaPayoff(ql.Option.Call, 100.0), ql.EuropeanExercise(today + 180))

option.setPricingEngine(ql.AnalyticEuropeanEngine(process))
print(option.NPV(), option.delta(), option.gamma(), option.vega() / 100)   # 7.4794 0.5548 0.0222 0.2778
option.setPricingEngine(ql.BinomialVanillaEngine(process, "crr", 50))
print(option.NPV())                                                         # 7.444482
```

QuantLib's `"crr"` tree gives 7.444482, not the worksheet's 7.444525. It sets the up probability from the log drift, $\tfrac12+\tfrac12(r-q-\tfrac12\sigma^2)\Delta t/(\sigma\sqrt{\Delta t})=0.4977500$, rather than from the exact one-step forward, which gives the worksheet's 0.4977503. Both converge to the same limit. A cross-check between libraries must allow for such differences, or replicate the same scheme. `ql.MCEuropeanEngine(process, "pseudorandom", timeSteps=1, antitheticVariate=True, requiredSamples=100000, seed=42)` adds a simulation price, with `option.errorEstimate()` as its standard error.

**Diagnostics.**
- **Invariant tests** run on every build: parity, bounds, monotonicity and convexity in strike, and in–out and cap–floor parity.
- **Convergence plots:** the tree error against $N$ on log axes, showing the odd–even oscillation; the simulation error against paths, showing the $N^{-1/2}$ slope.
- **Greeks:** analytic against bump-and-reprice over a grid of spots and expiries, with the tolerance set from the bump size.
- **Surface checks:** butterfly and calendar arbitrage on any fitted smile (Lesson 28.4).
- **Marks in volatility units:** every independent price difference converted to implied volatility, and compared with the spread between volatility sources.

**Failure modes.**
- **Tolerances set by convenience:** a $10^{-8}$ test on a bumped Greek, or a fixed 0.01 test on a noisy simulation.
- **Cross-library comparisons that ignore conventions or schemes,** as with the two CRR probabilities above.
- **Trusting one method:** a tree that is wrong near a barrier, or a simulation with a biased scheme (Lesson 28.6).
- **Reporting the price without the hedging error and its cost.**
- **An independent check that uses the desk's own data,** which verifies only the arithmetic.

**When the model fails.** The case's methods agree because they share one model and one input: the closed form, the tree and the simulation all price at 25%. Suppose the index then realizes 30% over the six months. The desk sold the call for 7.4794 and hedges at 25%, but at 30% the call is worth 8.8673. On paths with the risk-neutral drift $r-q$, the discounted gains from any hedge average zero, so the expected hedged P&L is exactly the difference, −1.3880 per option, whatever the rebalancing schedule; the hedge changes only the spread around it. That loss is 18.6% of the premium, 39.8 times the tree's error at $N=50$ and 11.5 Monte Carlo standard errors. Every pricing test in Steps 1 to 4 still passes, from parity and the bumped Greeks to the tree against the closed form and the simulation within three standard errors, because each compares one model with itself at the same volatility. The diagnostics that catch the failure work on the input. Track realized against implied volatility over each option's life, and read the daily P&L explain of Lesson 28.8, whose gamma term shows the loss building as realized moves outrun the volatility the hedge assumes.

**What to report.** Give the inputs with sources and conventions, the prices from each method with their error estimates, the invariant tests and their tolerances, the Greeks two ways, the mark difference in price and in volatility points, the hedging error distribution and costs, and the limitations.""",
        "formula": 'C-P=Se^{-qT}-Ke^{-rT},\\qquad p=\\frac{e^{(r-q)\\Delta t}-d}{u-d},\\ u=e^{\\sigma\\sqrt{\\Delta t}},\\ d=u^{-1},\\qquad \\frac{C(S+h)-C(S-h)}{2h}=\\Delta+\\frac{h^2}{6}\\frac{\\partial^3C}{\\partial S^3}+O(h^4),\\qquad \\hat C\\pm3\\,\\frac{s}{\\sqrt N}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, sin, pi
import numpy as np

# Normal CDF: Hart's double-precision rational approximation (agrees with exact values to about 1e-16).
def phi(x):
    z = x
    if z < 0:
        z = -z
    if z > 37.0:
        tail = 0.0
    else:
        e = exp(-0.5 * z * z)
        if z < 7.07106781186547:
            num = ((((((0.0352624965998911 * z + 0.700383064443688) * z + 6.37396220353165) * z + 33.912866078383) * z + 112.079291497871) * z + 221.213596169931) * z + 220.206867912376)
            den = (((((((0.0883883476483184 * z + 1.75566716318264) * z + 16.064177579207) * z + 86.7807322029461) * z + 296.564248779674) * z + 637.333633378831) * z + 793.826512519948) * z + 440.413735824752)
            tail = e * num / den
        else:
            tail = e / (z + 1 / (z + 2 / (z + 3 / (z + 4 / (z + 0.65))))) / 2.506628274631
    if x > 0:
        return 1.0 - tail
    return tail

# Cedar Capital's independent price verification: a 6-month at-the-money call on an index.
# Rates and dividend yield continuously compounded; volatility per sqrt(year); time in years (ACT/365).
S = 100.0
K = 100.0
T = 0.5
vol = 0.25
r = 0.03
q = 0.01

def bsm(s, k, t, v):
    sq = v * sqrt(t)
    d1 = (log(s / k) + (r - q + 0.5 * v * v) * t) / sq
    nd = 0.3989422804014327 * exp(-0.5 * d1 * d1)
    call = s * exp(-q * t) * phi(d1) - k * exp(-r * t) * phi(d1 - sq)
    put = k * exp(-r * t) * phi(sq - d1) - s * exp(-q * t) * phi(-d1)
    delta = exp(-q * t) * phi(d1)
    gamma = exp(-q * t) * nd / (s * sq)
    vega = s * exp(-q * t) * nd * sqrt(t) / 100
    return [call, put, delta, gamma, vega]

g = bsm(S, K, T, vol)
print("BSM call:", f"{g[0]:.6f}")
print("BSM put:", f"{g[1]:.6f}")
print("Parity gap, in units of 1e-12:", f"{(g[0] - g[1] - S * exp(-q * T) + K * exp(-r * T)) * 1e12:.3f}")
print("Analytic delta:", f"{g[2]:.6f}")
print("Analytic gamma:", f"{g[3]:.6f}")
print("Analytic vega per point:", f"{g[4]:.6f}")

# Bump-and-reprice Greeks: central differences, 1 point in spot and 1 volatility point.
h = 1.0
up = bsm(S + h, K, T, vol)[0]
dn = bsm(S - h, K, T, vol)[0]
print("Bump delta:", f"{(up - dn) / (2 * h):.6f}")
print("Bump gamma:", f"{(up - 2 * g[0] + dn) / (h * h):.6f}")
print("Bump vega per point:", f"{(bsm(S, K, T, vol + 0.01)[0] - bsm(S, K, T, vol - 0.01)[0]) / 2:.6f}")

# CRR tree with dividend yield: u = exp(vol sqrt(dt)), d = 1/u, p = (exp((r - q) dt) - d) / (u - d).
def crr_call(s0, k, t, v, n):
    dt = t / n
    u = exp(v * sqrt(dt))
    d = 1 / u
    p = (exp((r - q) * dt) - d) / (u - d)
    disc = exp(-r * dt)
    idx = np.array(range(n + 1))
    st = idx * 0.0
    for j in range(n + 1):
        st = np.where(idx == j, s0 * exp((2 * j - n) * v * sqrt(dt)), st)
    val = np.where(st - k > 0, st - k, 0.0)
    delta = 0.0
    for step in range(n):
        i = n - 1 - step
        val = np.array(val[1:]) * (p * disc) + np.array(val[:i + 1]) * ((1 - p) * disc)
        if i == 1:
            delta = (val[1] - val[0]) / (s0 * u - s0 * d)
    return [val[0], delta, p]

t50 = crr_call(S, K, T, vol, 50)
t51 = crr_call(S, K, T, vol, 51)
print("CRR up probability, N=50:", f"{t50[2]:.6f}")
print("CRR call, N=50:", f"{t50[0]:.6f}")
print("CRR call, N=51:", f"{t51[0]:.6f}")
print("CRR average of N=50 and 51:", f"{0.5 * (t50[0] + t51[0]):.6f}")
print("CRR error, N=50:", f"{t50[0] - g[0]:.6f}")
print("CRR delta, N=50:", f"{t50[1]:.6f}")

# The volatility that the N=50 tree price implies under BSM, by 50 bisection steps.
lo = 0.05
hi = 0.60
for i in range(50):
    mid = 0.5 * (lo + hi)
    if bsm(S, K, T, mid)[0] > t50[0]:
        hi = mid
    else:
        lo = mid
print("Vol implied by the tree price, percent:", f"{50 * (lo + hi):.4f}")

# The volatility implied by a trader's mark of 7.62.
lo = 0.05
hi = 0.60
for i in range(50):
    mid = 0.5 * (lo + hi)
    if bsm(S, K, T, mid)[0] > 7.62:
        hi = mid
    else:
        lo = mid
print("Vol implied by a 7.62 mark, percent:", f"{50 * (lo + hi):.4f}")

# Monte Carlo: exact terminal sampling, 3,000 antithetic pairs from the LCG (seed 2895), Box-Muller.
state = 2895
pairs = 3000
drift = (r - q - 0.5 * vol * vol) * T
sd = vol * sqrt(T)
disc = exp(-r * T)
total = 0.0
total_sq = 0.0
for j in range(pairs // 2):
    state = (1103515245 * state + 12345) % 2147483648
    u1 = (state + 0.5) / 2147483648
    state = (1103515245 * state + 12345) % 2147483648
    rad = sqrt(-2.0 * log(u1))
    ang = 2.0 * pi * (state + 0.5) / 2147483648
    za = rad * cos(ang)
    zb = rad * sin(ang)
    ya = 0.5 * disc * (max(S * exp(drift + sd * za) - K, 0.0) + max(S * exp(drift - sd * za) - K, 0.0))
    yb = 0.5 * disc * (max(S * exp(drift + sd * zb) - K, 0.0) + max(S * exp(drift - sd * zb) - K, 0.0))
    total += ya + yb
    total_sq += ya * ya + yb * yb
mc = total / pairs
se = sqrt((total_sq - pairs * mc * mc) / (pairs - 1) / pairs)
print("MC call, antithetic:", f"{mc:.4f}")
print("MC standard error:", f"{se:.4f}")
print("MC minus BSM in standard errors:", f"{(mc - g[0]) / se:.2f}")

# Hedging summary: short the call at the BSM price, delta-hedge at 10 equal dates, 100 paths at 25%,
# seed 2896, dividends reinvested in the stock, 0.5% round-trip cost (0.25% each way).
nh = 10
dth = T / nh
grow = exp(r * dth)
back = exp(-r * dth)
gq = exp(q * dth)
hdrift = (r - q - 0.5 * vol * vol) * dth
hsd = vol * sqrt(dth)
npath = 100
state = 2896
p1 = 0.0
p2 = 0.0
csum = 0.0
for p in range(npath):
    x = log(S)
    s = S
    held = g[2]
    cash = g[0] - held * S
    cost = 0.0
    dsc = 1.0
    for i in range(nh):
        if i % 2 == 0:
            state = (1103515245 * state + 12345) % 2147483648
            u1 = (state + 0.5) / 2147483648
            state = (1103515245 * state + 12345) % 2147483648
            rad = sqrt(-2.0 * log(u1))
            ang = 2.0 * pi * (state + 0.5) / 2147483648
            z = rad * cos(ang)
            spare = rad * sin(ang)
        else:
            z = spare
        x += hdrift + hsd * z
        s = exp(x)
        cash *= grow
        held *= gq
        dsc *= back
        if i < nh - 1:
            tau = T - (i + 1) * dth
            d1 = (x - log(K) + (r - q + 0.5 * vol * vol) * tau) / (vol * sqrt(tau))
            dl = exp(-q * tau) * phi(d1)
            trade = dl - held
            cost += abs(trade) * s * dsc
            cash -= trade * s
            held = dl
    pnl = (cash + held * s - max(s - K, 0.0)) * exp(-r * T)
    p1 += pnl
    p2 += pnl * pnl
    csum += 0.0025 * cost
hmean = p1 / npath
print("Hedged P&L mean, 10 rebalances:", f"{hmean:.4f}")
print("Hedged P&L SD, 10 rebalances:", f"{sqrt((p2 - npath * hmean * hmean) / (npath - 1)):.4f}")
print("Mean trading cost:", f"{csum / npath:.4f}")
vol_l = vol * sqrt(1 + sqrt(2 / pi) * 0.005 / (vol * sqrt(dth)))
print("Leland vol, percent:", f"{100 * vol_l:.4f}")
print("Leland add-on:", f"{bsm(S, K, T, vol_l)[0] - g[0]:.4f}")

# When the model fails: the index realizes 30% while the engine priced and hedged at 25%. On paths
# with the risk-neutral drift r - q, discounted hedge gains average zero for any hedge, so the
# expected hedged P&L of the short call is exactly the price at 25% minus the price at 30%.
c30 = bsm(S, K, T, 0.30)[0]
loss = c30 - g[0]
print("BSM call at 30%:", f"{c30:.4f}")
print("Expected hedged P&L at 30% realized:", f"{-loss:.4f}")
print("Expected loss over the premium, percent:", f"{100 * loss / g[0]:.1f}")
print("Expected loss over the N=50 tree error:", f"{loss / abs(t50[0] - g[0]):.1f}")
print("Expected loss in MC standard errors:", f"{loss / se:.1f}")""",
        "expected": None,
        "task": r"""Build the engine in Python on your own computer (numpy and scipy, optionally QuantLib). Start by changing the worksheet's strike from 100 to 110 and rerunning it. Report the BSM call and put, the analytic and bumped Greeks, the CRR prices for N = 50 and 51 and their average, the volatility the N = 50 price implies, the Monte Carlo price and its standard error, and the hedging summary. Check put–call parity by hand, and explain why the average of N = 50 and 51 is less accurate than at the money. Then build the full engine and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output.

1. **Conventions.** Every input records its units and conventions: compounding of rates and dividend yield, the time measure, volatility per square root of a year, and vega per point. Every printed figure says which, and conversions to and from any library (QuantLib's vega per unit, for example) are tested.
2. **Invariants.** Put–call parity holds within 1e-10 across a grid of at least five strikes and three expiries. Price bounds, monotonicity and convexity in strike, and non-decreasing total implied variance in maturity at fixed forward moneyness are checked by automated tests, with prices rising in maturity tested only for calls with q = 0 and r ≥ 0.
3. **Trees.** The CRR error against N, for N from 10 to 1,000, is plotted on log axes, showing the odd–even oscillation and the 1/N trend. A smoothed or Richardson estimate is reported, and an American put shows a positive early-exercise premium.
4. **Simulation.** Monte Carlo prices lie within three standard errors of the closed form at five strikes. The standard error against paths shows the slope of minus one half, and one variance-reduction method is reported with its variance reduction factor.
5. **Greeks and implied volatility.** Analytic and bump-and-reprice delta, gamma and vega agree over a grid within a tolerance derived from the bump size. The implied-volatility solver recovers the input volatility to 1e-8 at every strike where vega is not negligible.
6. **Smile and exotics.** A SABR or SVI fit to a smile, either constructed or from a cited public source with its date, passes butterfly and calendar checks. A down-and-out barrier pricer satisfies in–out parity, and its shifted-barrier price agrees with a daily-monitoring simulation within three standard errors.
7. **Hedging.** The hedged P&L distribution is reported at three or more rebalancing frequencies, with mean, standard deviation, trading costs at a stated cost per trade, the Leland comparison, and the residual of a gamma attribution.
8. **Tests and README.** A test suite covering criteria 2 to 7 passes from a clean checkout. The README states the limitations: constant volatility outside the smile module, no jumps, a continuous dividend yield, European exercise in the simulator, no liquidity or market impact, and the rule that marks use market data independent of the desk.""",
        "solution": "At K = 110 the BSM call is 3.723010 and the put 12.584075. Parity holds: C − P = −8.861065, and Se^(−qT) − Ke^(−rT) = 99.501248 − 108.362313 = −8.861065. The analytic delta is 0.344988, gamma 0.020776 and vega 0.259705 per point. The bumped values are 0.345030, 0.020771 and 0.259660. The bumped delta now lies above the analytic one, because the third derivative in spot is positive out of the money. The CRR tree gives 3.709423 at N = 50 and 3.749181 at N = 51. The up probability is unchanged at 0.497750. The average, 3.729302, is 0.0063 above the closed form, against 0.0005 at the money. The N = 50 price implies a volatility of 24.9477%. Monte Carlo gives 3.8205 with a standard error of 0.1040, 0.94 standard errors above the closed form. The hedged P&L has mean −0.0329 and standard deviation 1.5623, the mean trading cost is 0.2058, and Leland's volatility, which does not depend on the strike, stays at 25.8767% and adds 0.2285. Averaging works at the money because the strike then sits on a node for even N and midway between nodes for odd N, so the two errors are nearly equal and opposite. At 110, ln(1.1) sits 0.91 of the way between log-price nodes for N = 50 and 0.43 of the way for N = 51, so the errors do not cancel. Smoothing the payoff at the strike or Richardson extrapolation on a fixed node position fixes that. A full-marks submission contains a package with the pricers, Greeks, implied-volatility solver, smile fit, barrier pricer and hedging simulator. It has a test suite that runs green, a notebook with the convergence plots, Greek comparisons, surface checks and hedging tables, and a README with the conventions, limitations and the independent-data rule. Worked check of criterion 2 for the variant: the parity residual above is about 1e-14.",
        "questions": [
            ('A Monte Carlo price is 7.63 with a standard error of 0.12, and the closed form is 7.48. What does a three-standard-error test conclude?', 'Consistent: the gap is 1.25 standard errors', 'Inconsistent: the gap of 0.15 exceeds the tolerance 0.01', 'Inconsistent: the gap of 0.15 exceeds one standard error', "The gap is 0.15/0.12 = 1.25 standard errors, well inside three, so the simulation agrees with the closed form. A fixed 0.01 tolerance ignores the method's known error, and one standard error is too tight: a correct simulation lands outside it about a third of the time."),
            ('A CRR tree prices an at-the-money call at 7.4445 with N = 50 steps and at 7.5133 with N = 51; the closed form is 7.4794. Why do the two trees fall on opposite sides?', 'The strike sits on a node for even N and between nodes for odd N', 'The up probability p moves above and below one half as N alternates', 'Monte Carlo noise inside the tree changes with the number of steps', "At the money the strike is a node when N is even and falls midway between nodes when N is odd, so the payoff's kink is sampled differently and the errors alternate in sign. Here p is just below one half for both trees (0.497750 and 0.497772), and a tree has no sampling noise."),
            ('A central-difference delta with a one-point spot bump differs from the analytic delta by −0.000067. Roughly what difference should a half-point bump give?', '−0.000017', '−0.000034', '−0.000067', 'The truncation error of a central difference is (h²/6)∂³C/∂S³, so halving h divides it by four: −0.000067/4 ≈ −0.000017. The figure −0.000034 assumes an error proportional to h, as for a one-sided difference. An unchanged error would mean the gap is not truncation at all, but a bug or a precision problem.'),
            ('A desk marks a long call position with its own simulation at a volatility it chose. What should an independent valuation replace first?', 'The volatility input, using quotes from a source the desk does not control', 'The pricing method, with the closed form, since simulation adds error to the mark', 'The model, with stochastic volatility, since constant-volatility BSM ignores the smile', "The volatility drives the mark, and the desk chose it. Case Step 5 shows the closed form and the desk's simulation agreeing within noise, so swapping methods changes little: the half-point gap is in the input. A richer model still needs volatility inputs, and if the desk supplies them the check is not independent."),
        ],
        "references": [
            ('QuantLib · A free/open-source library for quantitative finance', 'https://www.quantlib.org/'),
            ('Black and Scholes 1973 · The pricing of options and corporate liabilities (Journal of Political Economy)', 'https://doi.org/10.1086/260062'),
            ('Cox, Ross and Rubinstein 1979 · Option pricing: a simplified approach (Journal of Financial Economics)', 'https://doi.org/10.1016/0304-405X(79)90015-1'),
            ('Leland 1985 · Option pricing and replication with transactions costs (Journal of Finance)', 'https://doi.org/10.1111/j.1540-6261.1985.tb02383.x'),
        ],
        "terms": [
            ('Independent price verification', "Repricing a desk's positions with market data and models the desk does not control, and reporting each difference in the units the market quotes."),
            ('Invariant test', 'A check of an identity that holds in every model, such as put–call parity or convexity in strike; a failure is always a bug or a data error.'),
            ('Truncation error', 'The error a finite-difference Greek makes because the bump has a finite size; for a central difference it shrinks with the square of the bump.'),
        ],
    },
]

APPLICATIONS = [
    ('28.1', 'barings', "The Chancellor's summary of the 1995 report attributes Barings' losses to unauthorised and concealed trading, kept hidden by serious control failures. Greeks and full revaluation make an option book's risk visible, but only when someone independent of the trader computes them from a complete position record.", "A fictional hidden book is short 20,000 calls and 20,000 puts, all struck at 100 with T = 0.25 years, on an underlying at 100. Volatility is 18% and r = 3% continuously compounded, with no dividends. Compute the premium collected, the book's delta, gamma, vega per volatility point and theta per calendar day. Then compute the full-revaluation loss one day later if the underlying falls to 92 and volatility rises to 30%.", 'The call is worth 3.9619 and the put 3.2147, so the book collected 20,000 × 7.1765 = 143,530. Its delta is −2,042 shares, its gamma −1,759 per point and its vega −7,913 per volatility point. It earns 785 a calendar day in theta while the market is quiet. Revalued at S = 92, σ = 30% and T = 0.25 − 1/365, the book loses 112,704, which is 79% of all the premium in one day. The volatility jump alone, at an unchanged spot, costs 93,713. A delta-gamma-vega estimate puts the loss at 134,896, overstating it because gamma and vega shrink as the options move into and out of the money. The limitation: these numbers describe a book that a controller can see. At Barings the failure was concealment and weak control, not a pricing formula, and no Greek report helps if the position never reaches it.'),
    ('28.2', 'negative_prices', 'CME published test guidance for zero and negative prices and strikes in certain energy contracts. A CRR tree cannot follow it there, because every node is a positive multiple of the starting price. A product that can trade below zero needs an arithmetic tree, in which moves are added rather than multiplied.', 'A fictional energy futures contract trades at 4.00, with an absolute (normal) volatility of 8.00 price units per year. Under the risk-neutral measure the futures price has no drift. Build a 4-step arithmetic binomial tree over T = 0.25 years, with moves of ±σ√Δt and up probability one half. Price a put struck at 0, discounting at r = 3% continuously compounded, and compare the result with the Bachelier closed form.', 'Here Δt = 0.0625, so each move is 8 × 0.25 = 2.00. The terminal prices are −4, 0, 4, 8 and 12, with probabilities 1/16, 4/16, 6/16, 4/16 and 1/16. Only the −4 node pays, so the put is 4 × (1/16) × e^(−0.0075) = 0.2481. A lognormal tree prices the same put at exactly zero. The Bachelier formula, with d = (F − K)/(σ√T) = 1, gives e^(−rT)[(K − F)N(−d) + σ√T n(d)] = 0.9925 × (−0.6346 + 0.9679) = 0.3308, so four steps capture only three-quarters of the value. The limitation: a normal model lets prices fall without any floor, and its volatility is in price units, so it cannot be calibrated from percentage volatilities without a conversion. Physical limits such as storage are outside any such tree.'),
    ('28.3', 'vol_feb2018', 'The BIS describes leveraged and inverse volatility products that rebalanced daily in VIX futures and bought heavily into a rising market on 5 February 2018, when XIV fell 84%. A constant-volatility model has no parameter for how fast volatility itself can move; that risk is the volatility of variance, ξ in Heston.', "Two fictional products track a VIX futures index. An inverse product (−1× daily) has a net asset value of 100 million and a leveraged product (+2× daily) has 50 million, both rebalanced at the close. The futures rise 80% in one day. Compute each product's new net asset value, the futures notional each must buy at the close to restore its target exposure, and the total.", "The inverse product loses 80% of 100 million, leaving 20 million. Its short exposure has grown to −180 million against a new target of −20 million, so it must buy 160 million of futures. The leveraged product gains 2 × 80% × 50 = 80 million, reaching 130 million. Its exposure is 180 million against a target of 260 million, so it buys 80 million. Together they buy 240 million into a market that has just risen 80%, and the purchase is set by formula, not by price. The limitation: this arithmetic ignores the products' actual terms, fees, the price impact of the purchases themselves and any intraday move. The BIS account describes the direction of the flows, not these magnitudes."),
    ('28.4', 'oracle', 'Like a collateral price, a volatility quote needs its units, timestamp and identity checked before a contract uses it. A volatility feed also needs a static-arbitrage test, because each quote can look reasonable while the set of them implies negative probabilities.', 'A fictional collateral system reads a three-month volatility feed for an underlying with forward 100. The feed reports implied volatilities of 20%, 30% and 20% at strikes 90, 100 and 110. Price the undiscounted Black calls at T = 0.25, compute the butterfly C(90) − 2C(100) + C(110), and decide whether the system should accept the feed.', 'The calls are 10.7124, 5.9785 and 0.9539, so the butterfly is 10.7124 − 11.9571 + 0.9539 = −0.2907. A butterfly with a non-negative payoff cannot have a negative price, so the feed implies a negative density around 100. The system should reject the update and keep the last good surface, logging why. A unit check should run first as well: a value of 30 arriving where 0.30 is expected is the cheaper failure to catch. The limitation: three strikes test convexity at only one point. A feed that passes this check can still contain arbitrage between or beyond the quoted strikes, or across expiries, so the fuller checks of this lesson remain necessary.'),
    ('28.5', 'flash_crash', "The CFTC and SEC examined the rapid market disruption of 6 May 2010, including changing liquidity and execution dynamics. A knock-out's fate in such a day depends on its monitoring definition: a barrier checked continuously can be breached by a brief dislocation that a barrier checked at the close never sees.", 'Two months into a fictional one-year down-and-out call (K = 100, H = 90, σ = 25%, r = 3%), the underlying trades briefly at 89.5 during a disrupted session and closes at 97. Value the option with 10 months left if the barrier is monitored continuously, and if it is monitored at daily closes, using the shifted barrier. Compare both with the vanilla.', 'Under continuous monitoring the touch at 89.5 knocked the option out, and it is worth zero. Under daily-close monitoring the close of 97 kept it alive. The shifted barrier is 90e^(−0.5826 × 0.25/√252) = 89.1780, so the option is worth 5.9470 with T = 10/12; with the unshifted barrier it would be 5.5334, and the vanilla is 8.5734. The same price path therefore means a total loss or a 5.95 position, depending on a clause in the term sheet. The limitation: the correction assumes geometric Brownian motion between closes. It says nothing about which price source the contract uses, or whether prints during a disrupted session are valid, which the documentation, not the model, must settle.'),
    ('28.6', 'parallel', "OpenMP specifies how independent work is shared across threads and how results are reduced. A Monte Carlo run is that kind of work, and the case's rule applies directly: each batch of paths needs a stable identity, a reproducible input stream and a deterministic collection rule.", "Cedar's desk splits the 500-path Asian run of this lesson across five workers of 100 paths each. A fictional configuration bug gives every worker seed 28, so all five simulate the first 100 paths of the stream. Compute what the pooled run reports, and compare it with the honest 500-path run and the 6.8182 reference.", 'Five copies of the first 100 paths give a controlled estimate of 6.8792, with a reported standard error of 0.0162, so it looks 3.8 standard errors from the 6.8182 reference. The data hold only 100 distinct paths, whose true standard error is 0.0365, and against that the estimate is 1.7 standard errors off. The duplicated run therefore understated its error by more than half. The honest run, with one seed and five disjoint blocks, gives 6.8225 ± 0.0141, and its five block estimates range from 6.7545 to 6.8792. The fix is to give each worker its own identified block of one stream, or independent streams by design, and to reduce in a fixed order. Duplicate streams leave the mean plausible, so the check has to be on the inputs.'),
    ('28.7', 'sofr_transition', "The ARRC's closing report records that USD LIBOR panel settings ceased after 30 June 2023, and swaps and many other contracts moved to SOFR. Where a contract uses SOFR compounded over the interest period, the rate is known only when the period ends.", "A fictional loan's interest period runs for seven calendar days, Monday to Monday, with illustrative daily SOFR fixings of 4.30%, 4.32%, 4.31%, 4.35% and 4.40% for Monday to Friday. Friday's rate applies for three days. Compute the compounded rate on ACT/360, the interest on USD 10,000,000, and the payoff of a 4.30% caplet on that period. Then say when each amount becomes known.", "The growth factor is the product of 1 + rδ/360 over the five fixings, with δ equal to 1, 1, 1, 1 and 3. That gives interest of 8,469.29 and a compounded rate of 4.3556% over the seven days, against a simple day-weighted average of 4.3543%. The caplet pays 10,000,000 × 7/360 × (4.3556% − 4.30%) = 108.18. Had the period used a rate fixed on the first Monday, such as that day's 4.30%, the caplet's payoff would have been known, and zero, at the start of the period. On compounded SOFR, its payoff depends on every fixing up to Friday, so the amount is known only at the end of the period. That is why the caplet carries volatility through the whole period, as in Step 7. The exact dates and conventions in the formula must be read from each contract's documentation."),
    ('28.8', 'vol_feb2018', 'The BIS describes how products that rebalance daily near the close bought heavily into a rising market on 5 February 2018. A delta hedger who is short gamma follows the same kind of rule: buy after the price rises, sell after it falls, in amounts set by gamma rather than by price.', "The case's fictional book is short 10,000 three-month calls at the money, delta-hedged with 5,497 shares, with implied volatility 20%. Overnight the underlying gaps from 100 to 108, and a day passes. Compute the book's new delta per option, the shares it must buy at the open, the gamma estimate of that trade, and the loss by full revaluation and by the delta-gamma formula.", "The call's delta rises from 0.5497 to 0.8159, so the desk must buy 2,661 shares at the open, into a price that has already risen 8%. The gamma estimate, 10,000 × 0.039584 × 8 = 3,167, overstates the trade because gamma falls as the call moves into the money. By full revaluation the book loses 11,081.99, including a day of time decay, against 12,666.81 from the delta-gamma formula. None of the loss could be hedged, because there were no trades between 100 and 108. The general lesson is that hedging rules which buy into rises can concentrate demand exactly when prices have jumped. The limitation: the BIS account concerns VIX futures products, not equity options, and these numbers illustrate the mechanism only."),
    ('28.9', 'barings', "The Chancellor's summary of the 1995 report attributes Barings' losses to unauthorised and concealed trading, kept hidden by serious control failures and not detected by auditors, supervisors or regulators. Independent marking, limits and reconciliation are the controls an engine like this one supports.", "A fictional trader reports a long position of 20,000 of the case's calls, marked at 7.62 each, and a book vega of 5,000 per volatility point against a limit of 6,000. The exchange's records, reconciled independently, show 40,000 calls. Using the engine's price and Greeks at the 25% independent volatility, compute the reported value, the independent value of the true position, the mark difference on the reported position, the true vega and delta, and the limit check.", "The reported value is 20,000 × 7.62 = 152,400. The independent value of the reconciled 40,000 calls is 40,000 × 7.479356 = 299,174.24. On the reported position alone, the mark is 2,812.88 above the independent price, about half a volatility point. The vega of the reported 20,000 calls is already 5,555.09 per point, not 5,000, and the true position's vega is 11,110.17, almost twice the 6,000 limit. Its delta is 22,193.85 shares. Each control catches a different failure. Independent marking catches the volatility input, the Greek recomputation catches the misstated risk, and only reconciliation with the exchange catches the 20,000 calls the trader did not report. The limitation: these positions and limits are illustrative. The verified summary does not describe Barings' trading at this level of detail."),
]
