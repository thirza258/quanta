"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 41.1-41.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_commodity_quant.py."""

LESSONS = [
    {
        "id": '41.1',
        "part": 1,
        "title": 'Futures pricing and the cost of carry',
        "objective": 'Price a commodity futures curve from spot, financing, storage and convenience yield, replicate the cash-and-carry bound, and explain why the reverse trade does not bind for a consumption good.',
        "principle": r"""Lesson 20.2 treated commodity hedging from a producer's side, and Lesson 28.7 priced options on forward interest rates with Black-76. Neither asked where the futures price itself comes from. For a storable commodity the answer is a replication argument with one asymmetry: anyone who can rent a tank can carry the good forward in time, but almost nobody can carry it backward.

**Contracts and conventions.** A futures contract costs nothing to enter, is marked to market every day, and calls for delivery of a stated grade at a stated place within a delivery window. A forward contract settles once, at delivery. Cox, Ingersoll and Ross (1981) showed that the two prices are equal when interest rates are deterministic. When the futures price moves with interest rates, daily settlement matters: with positive correlation the futures price is above the forward price, because gains arrive when they can be reinvested at high rates and losses when they can be financed at low ones. For contracts of a few months the gap is usually small, and this course treats the two prices as equal unless it says otherwise. Black (1976) took the futures price itself as the state variable, since a futures position is worth zero when it is opened.

The course's conventions: rates are continuously compounded, $T$ is in years, and prices are in USD per barrel. The storage cost $u$ is a proportional rate **paid in kind**: the tank operator keeps a fraction of the oil, so a stored quantity $q$ shrinks to $q\,e^{-uT}$. That assumption makes the replication below exact; a cash fee changes the algebra but not the logic.

**The cash-and-carry bound.** To deliver one barrel at $T$, buy $e^{uT}$ barrels now at spot $S_0$, borrow their cost $S_0e^{uT}$ at rate $r$, store them, and sell one futures at $F_0(T)$. At $T$ exactly one barrel is left. Deliver it, receive $F_0(T)$ and repay $S_0e^{(r+u)T}$. The position costs nothing today and carries no price risk, so its payoff $F_0(T)-S_0e^{(r+u)T}$ cannot be positive in equilibrium:
$$F_0(T)\le S_0\,e^{(r+u)T}.$$
The right side is the **full-carry** price. The bound binds only for someone who can borrow at $r$ and store at $u$ for the whole period. It is an arbitrage bound conditional on access to a tank. If storage is instead a cash fee with present value $U$ per barrel, the bound reads $F_0(T)\le (S_0+U)\,e^{rT}$.

**Why the reverse trade is soft.** The mirror trade, reverse cash-and-carry, sells barrels now, lends the proceeds, saves the storage and buys the oil back through the futures. It earns $S_0e^{(r+u)T}-F_0(T)$ per barrel of delivery-date inventory, but only for someone holding idle barrels. A financial asset can be borrowed and sold short, so for an asset held mainly as an investment both bounds bind and the futures price sits at full carry. A barrel in a refinery's tank is not idle. It keeps the plant running, protects against a supply interruption and lets the holder meet an unexpected order. Brennan (1958) built this into the supply of storage. In the standard reading of his model, the price of storage, the spread between futures and spot, equals the marginal physical cost of storage plus a risk premium minus a marginal convenience yield that is large when stocks are scarce.

Summarize that benefit as a continuous yield $y$ that accrues in kind to whoever holds the physical good. Carrying the good forward then costs the net carry $r+u-y$, and
$$F_0(T)=S_0\,e^{(r+u-y)T}.$$
For a holder whose benefit is $y$, releasing inventory gains $S_0e^{(r+u-y)T}-F_0(T)$. The lower side of the curve is therefore set by the convenience yield of the marginal holder, a number nobody observes or can lock in. Lesson 41.2 estimates it from prices.

**Reading the formula.** The net carry sets the slope of the curve. A positive net carry gives a curve that rises with maturity (contango) and a negative one a falling curve (backwardation), the subject of Lesson 41.3. The log form needs positive prices; Lesson 41.7 deals with the day that assumption failed.

**Evidence.** Theoretical model: the bound follows from no-arbitrage under the stated access to financing and storage. The Cedar prices and quotes are fictional.""",
        "case": r"""Cedar Capital's commodity desk marks its fictional crude, Cedar blend (CDR), at a spot price of $S_0=80$ USD per barrel. The desk funds at $r=5\%$, rents tank space at $u=3\%$ a year paid in kind, and uses a convenience yield of $y=4\%$, so the net carry is $r+u-y=4\%$.

**Step 1: the model curve.** The formula gives $F_0(T)=80\,e^{0.04\,T}$: 80.27 at one month, 80.80 at three months, 81.62 at six months and 83.26 at twelve months. Full carry, with $y=0$, is 83.26 at six months and 86.66 at twelve. The same 83.26 appearing twice is a coincidence of these inputs, because $(r+u)\times 0.5$ and $(r+u-y)\times 1$ are both 0.04.

**Step 2: a quote above full carry.** A broker shows the six-month contract at 86.00, above the full-carry bound of 83.26. To deliver one barrel, the desk buys $e^{0.03\times 0.5}=1.015113$ barrels, borrows their cost of 81.209 and stores them; the tank's fee leaves exactly one barrel at delivery. At delivery the desk receives 86.00 and repays the loan with interest, $L\,e^{rT}=81.209\times e^{0.025}=83.265$, a profit of 2.735 per barrel. That profit arrives at delivery; discounted at $r$ for six months its present value is 2.668. On 500,000 barrels it is USD 1.37 million at delivery.

**Step 3: what the arbitrage assumes.** The trade breaks even at the storage rate $u^{*}$ that solves $S_0\,e^{(r+u^{*})T}=86$, so $u^{*}=\ln(86/80)/0.5-0.05=9.46\%$. The profit is riskless only if the desk has locked a tank below 9.46% a year for the full six months before it sells the futures.

**Step 4: a quote below the model curve.** Now suppose the six-month quote is 80.50, below the model price of 81.62. A holder of idle stock would sell the 1.015113 barrels that would otherwise shrink to one barrel by delivery, lend the 81.209 and buy one barrel back through the futures, gaining 83.265 − 80.50 = 2.765 per barrel at delivery. A refiner that values its barrels at the 4% convenience yield gains only 81.616 − 80.50 = 1.116. Any holder whose convenience yield exceeds
$$y^{*}=0.08-2\ln(80.50/80)=6.75\%$$
gains nothing by releasing inventory. Whether 80.50 is too low depends on who owns the barrels, which is why the lower side of the curve is not a hard arbitrage.

**Step 5: storage as a cash fee.** At a spot price of 80, a 3% proportional rate is USD 2.40 per barrel a year, or USD 0.20 a month. Paid monthly in advance for six months, the fees have a present value of $U=1.188$, and the cash form of the bound gives $(S_0+U)\,e^{rT}=81.188\times e^{0.025}=83.24$, within 0.02 of the proportional 83.26. The two conventions agree here only because the fee was set to match; a tank quoted at a fixed fee becomes relatively cheaper as the oil price rises.""",
        "workflow": r"""**Tools.** Start from settlement prices for each listed expiry, a physical spot assessment for the same grade and location, a financing curve, and storage quotes. Tank leases are usually quoted as a cash fee per barrel per month, so convert them before comparing, and keep the cash form of the bound when the fee is large relative to the price. A minimal implied-carry screen in numpy and scipy:

```python
import numpy as np
from scipy.optimize import brentq

S, r, u_storage = 80.0, 0.05, 0.03
T = np.array([1 / 12, 0.25, 0.5, 1.0])
F = np.array([80.27, 80.80, 86.00, 83.26])
carry = np.log(F / S) / T                     # implied net carry r + u - y
above_full_carry = carry > r + u_storage      # flags the 6-month quote
u_star = brentq(lambda u: S * np.exp((r + u) * 0.5) - 86.0, 0.0, 1.0)   # 0.0946

fee = 0.20                                    # USD per barrel per month, paid in advance
t_pay = np.arange(6) / 12
U = fee * np.exp(-r * t_pay).sum()            # 1.188
bound_cash = (S + U) * np.exp(r * 0.5)        # 83.24
```

**Diagnostics.**
- Compute the implied net carry $\ln(F/S)/T$ for every expiry and compare it with $r+u$ for storage you can actually rent. A quote above full carry is either an opportunity or a sign that your $S$, $u$ or $r$ is wrong for your desk.
- Check that spot and futures refer to the same grade, location and timing. A spot assessment at another hub is not the price at which you can buy barrels to deliver against the contract.
- Check the sign of every price before taking logs, and keep the level basis $F-S$ for quotes at or below zero.
- State whether a profit is measured at delivery or in present value.

**Failure modes.**
- Financing above $r$: initial margin, haircuts and a funding spread raise your own full-carry level, so the bound you can enforce is looser than the textbook one.
- Storage that is full, already booked, or far from the delivery point.
- Delivery options: the short side chooses grade and timing within the contract's rules, so the futures can track the cheapest deliverable rather than your barrel.
- Treating forward and futures prices as equal at long maturities when the commodity price moves with interest rates.

**When the model fails.** The 9.46% breakeven of Step 3 is the whole risk. Suppose the desk sold the six-month futures at 86.00 without locking storage, and the tank market tightens until the only space costs 20% a year. Full carry becomes $S_0\,e^{(r+u)T}=80\times e^{0.25\times 0.5}=90.652$, and the same trade loses 4.652 per barrel at delivery, USD 2.33 million on 500,000 barrels. The arbitrage of Step 2 assumed a tank at 3%; without one it was a short position in storage capacity. Storage tends to become scarce when a market is oversupplied, which is exactly when traders count on the full-carry bound to cap the contango.

**What to report.** For every curve, state the spot source, the financing rate, the storage terms and who can access them, the compounding and the units. Report profits at delivery and in present value, and give the breakeven storage and financing rates for any trade you call an arbitrage.""",
        "formula": 'F_0(T)=S_0\\,e^{(r+u-y)T},\\qquad F_0(T)\\le S_0\\,e^{(r+u)T},\\qquad u^{*}=\\frac{\\ln(F_0/S_0)}{T}-r',
        "language": 'python',
        "code": r"""from math import exp, log

# Cedar blend (CDR), fictional. USD per barrel, continuous rates, T in years.
S = 80.0
r = 0.05
u = 0.03
y = 0.04

def carry_price(spot, rate, storage, conv, T):
    return spot * exp((rate + storage - conv) * T)

print("Futures 1m:", f"{carry_price(S, r, u, y, 1 / 12):.2f}")
print("Futures 3m:", f"{carry_price(S, r, u, y, 0.25):.2f}")
print("Futures 6m:", f"{carry_price(S, r, u, y, 0.5):.2f}")
print("Futures 12m:", f"{carry_price(S, r, u, y, 1.0):.2f}")
print("Full carry 6m:", f"{carry_price(S, r, u, 0.0, 0.5):.2f}")
print("Full carry 12m:", f"{carry_price(S, r, u, 0.0, 1.0):.2f}")

# Step 2: cash and carry against a 6-month quote of 86.
T = 0.5
quote = 86.0
barrels = exp(u * T)
loan = S * barrels
repay = loan * exp(r * T)
profit = quote - repay
print("Barrels bought per barrel delivered:", f"{barrels:.6f}")
print("Loan today:", f"{loan:.3f}")
print("Loan repayment at delivery:", f"{repay:.3f}")
print("Profit at delivery per barrel:", f"{profit:.3f}")
print("Profit in present value per barrel:", f"{profit * exp(-r * T):.3f}")
print("Profit on 500,000 barrels at delivery (USD million):", f"{profit * 500000 / 1000000:.2f}")

# Step 3: breakeven storage rate.
u_star = log(quote / S) / T - r
print("Breakeven storage rate percent:", f"{u_star * 100:.2f}")

# Step 4: a quote below the model curve.
low = 80.5
idle_gain = carry_price(S, r, u, 0.0, T) - low
refiner_gain = carry_price(S, r, u, y, T) - low
y_star = r + u - log(low / S) / T
print("Idle holder gain at delivery:", f"{idle_gain:.3f}")
print("Model price 6m, three decimals:", f"{carry_price(S, r, u, y, T):.3f}")
print("Refiner gain at delivery:", f"{refiner_gain:.3f}")
print("Threshold convenience yield percent:", f"{y_star * 100:.2f}")

# Step 5: storage as a cash fee of 0.20 per barrel per month, paid in advance.
fee = 0.20
pv_fees = 0.0
for k in range(6):
    pv_fees += fee * exp(-r * k / 12)
print("Proportional storage in USD per barrel a year:", f"{u * S:.2f}")
print("Proportional storage in USD per barrel a month:", f"{u * S / 12:.2f}")
print("Present value of six monthly fees:", f"{pv_fees:.3f}")
print("Spot plus fee present value:", f"{S + pv_fees:.3f}")
print("Cash-fee full-carry bound 6m:", f"{(S + pv_fees) * exp(r * T):.2f}")
print("Proportional minus cash-fee bound:", f"{carry_price(S, r, u, 0.0, T) - (S + pv_fees) * exp(r * T):.2f}")

# When the model fails: storage costs 20 percent a year.
fc_tight = carry_price(S, r, 0.20, 0.0, T)
loss = quote - fc_tight
print("Full carry 6m with 20 percent storage:", f"{fc_tight:.3f}")
print("Trade result at delivery per barrel:", f"{loss:.3f}")
print("Trade result on 500,000 barrels (USD million):", f"{loss * 500000 / 1000000:.2f}")""",
        "expected": None,
        "task": 'A fictional metal trades at a spot price of USD 72 per unit. Financing is 4.5%, storage 2.5% a year paid in kind, and the convenience yield 3.5%, all continuously compounded. (a) Compute the model futures prices at 3, 6, 9 and 12 months. (b) A dealer quotes the 9-month contract at 77.00. Compute the full-carry bound, the cash-and-carry profit per unit at delivery and in present value, and the breakeven storage rate. (c) Recompute the result if the only storage available costs 15% a year. (d) A second dealer quotes the 9-month contract at 73.00. Explain why a desk that holds no inventory cannot treat this quote as an arbitrage, and compute the convenience yield above which a holder would keep its stock.',
        "solution": "(a) The net carry is 4.5% + 2.5% − 3.5% = 3.5%, so F = 72·e^{0.035T}: 72.63 (3m), 73.27 (6m), 73.92 (9m) and 74.56 (12m). (b) Full carry at 9 months is 72·e^{0.07 × 0.75} = 75.881. Buying e^{0.025 × 0.75} units per unit delivered and selling at 77.00 earns 77.00 − 75.881 = 1.119 per unit at delivery, or 1.119·e^{−0.045 × 0.75} = 1.082 in present value. The breakeven storage rate is ln(77/72)/0.75 − 0.045 = 4.45% a year. (c) With 15% storage, full carry is 72·e^{0.195 × 0.75} = 83.339, so the same trade loses 6.339 per unit at delivery: the profit in (b) was conditional on renting storage below 4.45%. (d) A quote below the model price can be exploited only by someone who sells physical stock now and buys it back through the futures. A desk with no inventory would have to borrow the metal, and holders who value having it on hand will not lend it for less than their convenience yield. The holder's threshold is r + u − ln(73/72)/0.75 = 7.0% − 1.84% = 5.16%: a holder whose convenience yield exceeds 5.16% keeps its stock, so the quote can persist without any arbitrage.",
        "questions": [
            ('A metal trades at USD 60 per unit spot. Financing is 4% and storage 2% a year, both continuously compounded, with storage paid in kind and no convenience yield. What is the full-carry upper bound for a 9-month futures price?', '62.76', '61.83', '62.70', 'Full carry is S·e^{(r+u)T} = 60·e^{0.06 × 0.75} = 60·e^{0.045} = 62.76. The figure 61.83 is 60·e^{0.04 × 0.75}, which leaves out storage, so it understates what it costs to carry the metal. The figure 62.70 is 60 × (1 + 0.06 × 0.75), simple interest, which contradicts the stated continuous compounding.'),
            ('Why does the reverse cash-and-carry trade fail to hold a crude oil futures price up at full carry?', 'Holders who need the barrels for operations will not release them for a small gain', 'Exchange rules limit how far below the current spot price a futures contract may trade', 'Storage fees are paid in kind, so selling barrels saves little of the carrying cost', "The reverse trade requires selling physical barrels now and buying them back through the futures. Only idle inventory can do that, and a refiner's barrels earn a convenience yield (continuity of supply), so the futures price can sit below full carry by that yield without any arbitrage. No exchange rule limits how far a futures price may sit below spot: backwardated curves are common. Paying storage in kind does not stop a seller from saving it; selling barrels avoids the whole storage fee whichever way it is paid."),
            ('A desk can buy a metal at USD 9,000 per tonne, fund at 4% and sell 1-year futures at USD 9,600. With continuous compounding and storage as a proportional rate paid in kind, what is the highest storage rate at which the cash-and-carry still breaks even?', '2.45%', '6.45%', '2.67%', 'Break-even requires 9,000·e^{(0.04+u)} = 9,600, so u = ln(9,600/9,000) − 0.04 = 6.454% − 4.000% = 2.45%. The figure 6.45% forgets that the purchase is financed at 4%. The figure 2.67% uses simple returns, 9,600/9,000 − 1 − 0.04, which is inconsistent with continuous compounding.'),
            ("Interest rates are stochastic, and a commodity's futures price is strongly positively correlated with short-term interest rates. Compared with a forward contract for the same delivery date, the futures price should be:", 'Higher, because daily gains tend to arrive when reinvestment rates are high', 'Lower, because daily losses tend to be financed when borrowing rates are high', 'Equal, because both contracts deliver the same barrel on the same delivery date', 'Cox, Ingersoll and Ross (1981) show that forward and futures prices coincide when rates are deterministic, and differ when the futures price covaries with interest rates. With daily settlement, a long futures position collects gains when rates are high and pays losses when rates are low, which makes it more valuable than the forward; the futures price must therefore be higher to keep its value at zero. Saying the futures price is lower gets the timing backwards: with positive correlation, losses come when rates are low, so they are cheap to finance. Delivering the same barrel makes the prices equal only when the timing of the daily cash flows does not matter, as when rates are deterministic.'),
        ],
        "references": [
            ('Cox, Ingersoll & Ross 1981 · The relation between forward prices and futures prices', 'https://doi.org/10.1016/0304-405X(81)90002-7'),
            ('Brennan 1958 (reprinted 1976) · The supply of storage', 'https://doi.org/10.1007/978-1-349-02693-7_5'),
            ('Black 1976 · The pricing of commodity contracts', 'https://doi.org/10.1016/0304-405X(76)90024-6'),
        ],
        "terms": [
            ('Cost of carry', 'The net cost of holding a commodity until a future date: financing plus storage, minus the convenience yield earned by holding it. Continuously compounded, it sets the slope of the futures curve.'),
            ('Full carry', 'The futures price at which buying the good, storing it and delivering it exactly breaks even, S·e^{(r+u)T}. A higher futures price offers a cash-and-carry profit to anyone who has access to storage.'),
            ('Convenience yield', 'The benefit, expressed as a yield, of holding the physical good rather than a futures contract, for example keeping a plant running through a supply disruption.'),
        ],
    },
    {
        "id": '41.2',
        "part": 1,
        "title": 'Convenience yield and the theory of storage',
        "objective": 'Back out an implied convenience yield from futures quotes, derive why it is the shadow price of nonnegative inventory, and test its link to inventory without mistaking a residual for a measurement.',
        "principle": r"""Lesson 41.1 defined the convenience yield $y$ as whatever makes $F_0(T)=S_0e^{(r+u-y)T}$ hold. This lesson asks what determines it, how to read it off prices, and why the number you read off is a residual that absorbs every error in your other inputs.

**Implied convenience yield.** Solving the carry formula for $y$ gives
$$y(T)=r+u-\frac{\ln\big(F_0(T)/S_0\big)}{T}.$$
It is an average over $[0,T]$, so yields implied by different expiries differ. The forward convenience yield between $T_1$ and $T_2$ is $\big(y(T_2)T_2-y(T_1)T_1\big)/(T_2-T_1)$. The number inherits the compounding convention, the day count behind $T$, and whatever storage cost you assumed.

**Where the yield comes from.** The theory of storage, met through Brennan's supply of storage in Lesson 41.1, holds that stocks held by producers and merchants earn a return in convenience, the ability to meet demand without delay, and that this marginal return falls as stocks grow. Fama and French (1987) tested the theory on commodity futures and found evidence that the basis varies with interest rates and with seasonals in convenience yields. Gorton, Hayashi and Rouwenhorst (2012) found across a broad cross-section of commodity futures that the convenience yield is a decreasing, nonlinear function of inventories, and that futures risk premiums vary with the state of inventories, tending to be higher when stocks are low.

**Derivation: storage with nonnegative inventory.** Equilibrium models make the convenience yield an output instead of an input. Let competitive storers carry stock from $t$ to $t+\Delta$, financing at $r$, paying storage $u$ in kind, and selling forward at the futures price $F_t(\Delta)$. Storing enough today to deliver one unit later earns
$$\pi_t=F_t(\Delta)-S_t\,e^{(r+u)\Delta}.$$
If $\pi_t>0$, storers buy spot until it is not, so $\pi_t\le 0$ always. If $\pi_t<0$, nobody wants to hold stock, and holders sell it today. They can sell only what they have: aggregate inventory $I_t$ carried out of $t$ cannot be negative, because nobody can borrow next year's harvest. Hence the complementary slackness condition
$$F_t(\Delta)\le S_t\,e^{(r+u)\Delta},\qquad \pi_t\,I_t=0.$$
Read it in two states. While stocks are positive, storage is marginal, the curve sits at full carry and the implied $y$ is zero. When a shortage is severe enough that the market consumes its stocks today, $I_t=0$, the spot price rises above the futures price discounted at $r+u$, and $y>0$ is the shadow price of the constraint $I_t\ge 0$. Deaton and Laroque (1992) used this structure to explain why commodity prices show occasional sharp spikes: storage can smooth a shortage only while stocks remain. Routledge, Seppi and Spatt (2000) derived whole equilibrium forward curves from it; there the convenience yield arises from the nonnegativity constraint, as the value of being able to sell stock into a shortage.

In this frictionless form the implied $y$ is zero or positive, with a kink at the stock-out. Observed yields are positive even at comfortable inventory because the model leaves out heterogeneous holders (a refinery's barrel is worth more to the refinery than to a trader) and stocks spread across grades and locations. The empirical regularity is a smooth, decreasing, nonlinear relation between $y$ and inventory rather than a kink.

**What the number absorbs.** Because $y$ is computed as a residual, its partial derivative with respect to the assumed storage rate is exactly one, and with respect to $r$ also one. Assume too low a storage cost and $y$ comes out too low; assume a 3% cost when the marginal tank costs far more, and $y$ can come out negative. A negative implied $y$ is a statement about your inputs. It is not a measurement that holding oil is inconvenient.

**Evidence.** Synthetic: the quotes and the inventory table in the worked example are fictional, built to show the shape the theory predicts. The empirical regularities are those reported in the cited studies.""",
        "case": r"""Cedar Capital's desk keeps the Lesson 41.1 inputs for its fictional crude, Cedar blend (CDR): spot $S_0=80$, financing $r=5\%$ and storage $u=3\%$, continuously compounded, with $T$ in years.

**Step 1: two quotes, two yields.** Suppose the 12-month contract is quoted at 76. Then $y=0.08-\ln(76/80)=0.08+0.0513$, or 13.13%: a backwardated curve and a high convenience yield. A quote of 92 instead gives $y=0.08-\ln(92/80)=-5.98\%$. That quote is above the 12-month full-carry price of 86.66, so with a 3% storage cost it cannot be an equilibrium. The smallest storage cost that makes the quote consistent with $y\ge 0$ is $\ln(92/80)-0.05=8.98\%$.

**Step 2: a synthetic inventory table.** The desk pairs implied yields with days of cover (inventory divided by daily use) for six fictional months: 20, 25, 30, 35, 40 and 45 days against yields of 13%, 9%, 6%, 3.5%, 2% and 1%. The least-squares line by hand uses
$$\bar x=32.5,\quad \bar y=0.0575,\quad S_{xx}=\sum(x-\bar x)^2=437.5,\quad S_{xy}=\sum(x-\bar x)(y-\bar y)=-2.0875.$$
The slope is $S_{xy}/S_{xx}=-0.00477$ per day of cover and the intercept is $\bar y-\text{slope}\times\bar x=0.2126$. Each extra day of cover lowers the fitted yield by about 0.48 percentage points, and $R^2$ is 0.950.

**Step 3: the residuals.** The residuals are 0.0129, −0.0033, −0.0094, −0.0106, −0.0017 and 0.0121: positive at both ends and negative in the middle. That U shape is the curvature the theory of storage predicts, and a straight line cannot fit it. A log-linear fit, least squares of $\ln y$ on days of cover, gives $y=1.140\,e^{-0.1021\,x}$. It keeps every fitted yield positive and lowers the sum of squared residuals, measured in yield units, from 0.000527 to 0.000378.

**Step 4: one-for-one sensitivity.** Recompute the quote of 76 with a 6% storage cost instead of 3%: the implied yield moves from 13.13% to 16.13%, exactly three percentage points. Nothing about the oil changed; only an assumption did.""",
        "workflow": r"""**Tools.** In practice you pair each implied yield with an inventory measure of the same date and the same market. statsmodels fits both functional forms; with overlapping or autocorrelated monthly data, use the Newey–West errors of Lesson 3.11:

```python
import numpy as np
import statsmodels.api as sm

cover = np.array([20, 25, 30, 35, 40, 45.0])
y_impl = np.array([0.13, 0.09, 0.06, 0.035, 0.02, 0.01])
X = sm.add_constant(cover)
lin = sm.OLS(y_impl, X).fit()                  # params [0.2126, -0.00477]
loglin = sm.OLS(np.log(y_impl), X).fit()       # needs every implied y > 0
print(lin.params, np.exp(loglin.params[0]), loglin.params[1])
# On real monthly data: sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
```

**Diagnostics.**
- Compute implied yields for every expiry, not one, and look at the forward convenience yields between them. A single 12-month number hides where along the curve the scarcity sits.
- Report the derivative of $y$ with respect to each input: one for $u$ and $r$, and $T^{-1}$ times the log error in $S_0$. A spot assessment that is 1% off moves a 3-month implied yield by 3.98 percentage points.
- Plot residuals against inventory. A U shape means the linear form is wrong, whatever its $R^2$.
- Use inventory figures as first published on each date. Inventory statistics are revised, and a fit on revised data borrows information nobody had at the time.
- Before taking $\ln y$, check the sign of every implied yield. Negative values are input problems to investigate, not observations to drop.

**Failure modes.**
- Treating implied $y$ as data rather than as a residual of the assumed $r$, $u$ and $S_0$.
- Mixing locations: a yield computed from a hub futures price and a spot assessment at another port measures freight and quality as well as convenience.
- Ignoring that low inventory, high $y$ and backwardation arrive together, so a regression of returns on the curve slope also loads on inventory.

**When the model fails.** The implied yield is a residual, and three numbers show what that means. First, assuming 6% storage instead of 3% moves the yield at a quote of 76 from 13.13% to 16.13%, one for one. Second, the quote of 92 gives −5.98%. That does not mean holders pay to avoid oil. It means storage costs at least 8.98% at the margin, or is not available at all, or the quote is wrong. Third, the fitted line extrapolates badly. At 60 days of cover it predicts $y=0.21257-0.004771\times 60=-7.37\%$, while the log-linear fit predicts 0.25%. The table contains no month above 45 days, so neither number is an estimate. Each is the functional form speaking, and only one respects the theory's lower bound of zero.

**What to report.** The assumed $r$, $u$ and spot source, with the sensitivity of $y$ to each; the inventory measure and its vintage; the functional form and its residual plot; and the range of inventory over which the fit was estimated.""",
        "formula": 'y(T)=r+u-\\frac{\\ln\\big(F_0(T)/S_0\\big)}{T},\\qquad F_t(\\Delta)\\le S_t\\,e^{(r+u)\\Delta},\\qquad \\big(F_t(\\Delta)-S_t\\,e^{(r+u)\\Delta}\\big)\\,I_t=0',
        "language": 'python',
        "code": r"""from math import exp, log

# Cedar blend (CDR), fictional. Continuous rates, T in years.
S = 80.0
r = 0.05
u = 0.03

def implied_y(F, spot, rate, storage, T):
    return rate + storage - log(F / spot) / T

print("Implied y at quote 76 percent:", f"{implied_y(76.0, S, r, u, 1.0) * 100:.2f}")
print("Implied y at quote 92 percent:", f"{implied_y(92.0, S, r, u, 1.0) * 100:.2f}")
print("Log term at quote 76:", f"{-log(76.0 / S):.4f}")
print("Full carry 12m:", f"{S * exp(r + u):.2f}")
print("Smallest storage cost for quote 92 percent:", f"{(log(92.0 / S) - r) * 100:.2f}")

# Synthetic inventory table: days of cover against implied yield.
xs = [20.0, 25.0, 30.0, 35.0, 40.0, 45.0]
ys = [0.13, 0.09, 0.06, 0.035, 0.02, 0.01]
n = len(xs)
xbar = sum(xs) / n
ybar = sum(ys) / n
sxx = 0.0
sxy = 0.0
syy = 0.0
for i in range(n):
    sxx += (xs[i] - xbar) ** 2
    sxy += (xs[i] - xbar) * (ys[i] - ybar)
    syy += (ys[i] - ybar) ** 2
slope = sxy / sxx
icpt = ybar - slope * xbar
print("Mean days of cover:", f"{xbar:.1f}")
print("Mean implied y:", f"{ybar:.4f}")
print("Sxx:", f"{sxx:.1f}")
print("Sxy:", f"{sxy:.4f}")
print("Slope per day:", f"{slope:.5f}")
print("Slope in percentage points per day:", f"{-slope * 100:.2f}")
print("Intercept:", f"{icpt:.4f}")

ssr = 0.0
for i in range(n):
    res = ys[i] - (icpt + slope * xs[i])
    ssr += res ** 2
    print(f"Residual at {xs[i]:.0f} days:", f"{res:.4f}")
print("R squared:", f"{1 - ssr / syy:.3f}")
print("Sum of squared residuals, linear:", f"{ssr:.6f}")

# Log-linear fit: ln y = alpha + beta x.
lbar = 0.0
for i in range(n):
    lbar += log(ys[i]) / n
sxl = 0.0
for i in range(n):
    sxl += (xs[i] - xbar) * (log(ys[i]) - lbar)
beta = sxl / sxx
alpha = lbar - beta * xbar
ssr_log = 0.0
for i in range(n):
    ssr_log += (ys[i] - exp(alpha + beta * xs[i])) ** 2
print("Log-linear scale:", f"{exp(alpha):.3f}")
print("Log-linear decay per day:", f"{-beta:.4f}")
print("Sum of squared residuals, log-linear:", f"{ssr_log:.6f}")

# One-for-one sensitivity to the storage assumption.
print("Implied y at quote 76 with 6 percent storage:", f"{implied_y(76.0, S, r, 0.06, 1.0) * 100:.2f}")
print("Shift in 3-month implied y for a 1 percent spot error, points:", f"{log(1.01) / 0.25 * 100:.2f}")

# When the model fails: extrapolate to 60 days of cover.
print("Linear prediction at 60 days percent:", f"{(icpt + slope * 60) * 100:.2f}")
print("Log-linear prediction at 60 days percent:", f"{exp(alpha + beta * 60) * 100:.2f}")""",
        "expected": None,
        "task": 'Keep S = 80, r = 5% and u = 3% (continuous). (a) Compute the implied 12-month convenience yields for quotes of 78 and 88, and the smallest storage cost consistent with a nonnegative yield at 88. (b) A new synthetic table pairs days of cover 15, 20, 25, 30, 35 and 40 with implied yields 16%, 11%, 7.5%, 5%, 3.5% and 2.5%. Fit the least-squares line and the log-linear model ln y = α + βx. (c) Predict the yield at 55 days of cover with each fit, and explain why neither prediction is an estimate. (d) Explain what a negative implied yield tells you about your inputs.',
        "solution": "(a) y = 0.08 − ln(78/80) = 10.53% and y = 0.08 − ln(88/80) = −1.53%. The quote of 88 is above full carry (86.66); a nonnegative yield needs storage of at least ln(88/80) − 0.05 = 4.53%. (b) The means are 27.5 days and 0.0758; S_xx = 437.5, so the line is y = 0.2212 − 0.005286x, with residuals +0.0181, −0.0055, −0.0140, −0.0126, −0.0012 and +0.0152: the same U shape as in the lesson. The log-linear fit gives y = 0.4888·e^{−0.0750x}. (c) At 55 days the line predicts −6.95% and the log-linear fit 0.79%. The data stop at 40 days, so both numbers come from the assumed functional form, not from evidence; only the log-linear form respects the lower bound of zero that the storage model implies. (d) A negative implied yield means the quote is above full carry for the assumed storage cost: either storage at the margin costs more than assumed or is unavailable, financing costs more than r, the spot price refers to another grade or location, or the quote is stale. Holding the good is not 'negatively convenient'; the residual has absorbed an input error.",
        "questions": [
            ('A commodity trades at USD 50 spot and its 6-month futures at USD 49.00. Financing is 4% and storage 2% a year, both continuously compounded. What is the implied convenience yield?', '10.04%', '10.00%', '8.02%', 'y = r + u − ln(F/S)/T = 0.06 − ln(49/50)/0.5 = 0.06 + 0.0404 = 10.04%. The figure 10.00% replaces the log return with the simple return (50 − 49)/50 = 2%, which is inconsistent with continuous compounding. The figure 8.02% forgets to divide the log term by T = 0.5, so it is not an annual rate.'),
            ('An analyst finds a negative implied convenience yield for a crude contract. What is the most defensible reading?', 'The assumed storage cost is below what storage actually costs at the margin', 'Holders are paying to keep the barrels, so physical stocks must be very low today', 'The curve is in steep backwardation, so the reverse carry trade is riskless', 'A negative implied yield means F > S·e^{(r+u)T} for the assumed u: the quote is above full carry. Either storage costs more at the margin than assumed (or is unavailable), financing is dearer, or the inputs refer to different grades or places. Low stocks produce a high, positive yield and backwardation, the opposite of this case, and a quote above full carry invites cash-and-carry, not reverse carry.'),
            ('The implied convenience yield, an average from today, is 4.00% for the 6-month contract and 6.00% for the 12-month contract. What is the forward convenience yield between six and twelve months?', '8.00%', '2.00%', '5.00%', 'The forward yield is (y(T2)T2 − y(T1)T1)/(T2 − T1) = (0.06 × 1 − 0.04 × 0.5)/0.5 = 0.04/0.5 = 8.00%. The figure 2.00% is the difference between the two averages, which ignores that each is an average over a different period. The figure 5.00% is their simple mean; the 12-month average is a time-weighted mean of the first six months (4.00%) and the forward period, so the forward must be 8.00%.'),
            ('In a competitive storage model where inventory cannot be negative, when can the futures price sit strictly below full carry, F < S·e^{(r+u)Δ}?', 'Only when inventories are exhausted, so nobody holds stock to sell today', 'Only when inventories are large, so storers bid the spot price up today', 'Only when interest rates exceed storage costs, so carrying is unprofitable', 'If F were below full carry while someone held stock, that holder would sell spot and buy forward, so competition enforces equality whenever inventory is positive. Strict inequality is possible only at a stock-out, when the constraint I ≥ 0 binds and the convenience yield is its shadow price. Large inventories push the curve toward full carry, not below it. The level of interest rates relative to storage costs sets where full carry lies, not whether the curve can sit below it.'),
        ],
        "references": [
            ('Deaton & Laroque 1992 · On the behaviour of commodity prices', 'https://doi.org/10.2307/2297923'),
            ('Fama & French 1987 · Commodity futures prices: some evidence on forecast power, premiums, and the theory of storage', 'https://doi.org/10.1086/296385'),
            ('Gorton, Hayashi & Rouwenhorst 2012 · The fundamentals of commodity futures returns', 'https://doi.org/10.1093/rof/rfs019'),
            ('Routledge, Seppi & Spatt 2000 · Equilibrium forward curves for commodities', 'https://doi.org/10.1111/0022-1082.00248'),
        ],
        "terms": [
            ('Implied convenience yield', 'The yield that makes the cost-of-carry formula match a quoted futures price, r + u − ln(F/S)/T. It is a residual, so it absorbs any error in the assumed financing, storage or spot price.'),
            ('Days of cover', 'Inventory divided by average daily use: how long stocks would last without new supply. Low cover usually comes with a high convenience yield and a backwardated curve.'),
            ('Theory of storage', 'The view that the spread between futures and spot reflects financing, storage and the convenience of holding stocks, so it depends on how large inventories are.'),
        ],
    },
    {
        "id": '41.3',
        "part": 1,
        "title": 'Futures curves, contango, backwardation and roll yield',
        "objective": 'Decompose the return of a rolled, fully collateralized futures position exactly into spot change, roll and collateral, and explain why roll yield is neither cash nor a forecast.',
        "principle": r"""Lesson 41.1 priced the futures curve and Lesson 41.2 read the convenience yield off it. This lesson asks what a holder of futures actually earns. The answer is not the change in the spot price, and the popular name for the difference, roll yield, is easy to misread.

**Shapes and words.** The curve is in **contango** when futures prices rise with maturity, a positive net carry $r+u-y$, and in **backwardation** when they fall. A curve can be both, rising at the front and falling further out. The basis of a contract is $F-S$; this lesson uses the log basis $b=\ln(F/S)$, which equals $(r+u-y)\,\tau$ under the carry model, with $\tau$ the contract's remaining life.

**What a fully collateralized position earns.** Hold cash $V$ in bills earning $r$ and a long futures position with notional $V$. Over a period in which the number of contracts is fixed, the futures gain is $V\,\Delta F/F$ and the cash earns interest, so
$$R_{\text{total}}=\underbrace{\frac{\Delta F}{F}}_{\text{excess return}}+\underbrace{\big(e^{r\Delta t}-1\big)}_{\text{collateral}}.$$
The futures price return is called the **excess return** because it is the return on a position that costs nothing. Over many periods the total compounds; it does not add.

**The identity.** For a contract held from date $s$ to date $t$, with log bases $b_s=\ln(F_s/S_s)$ and $b_t=\ln(F_t/S_t)$,
$$\ln\frac{F_t}{F_s}=\ln\frac{S_t}{S_s}+\big(b_t-b_s\big).$$
The futures log return is the spot log return plus the change in the contract's log basis. If the contract is held to expiry, $b_t=0$ because the futures price converges to spot. A strategy that buys the front contract at each roll date $t_m$ and holds it to expiry therefore earns, summing over $M$ rolls,
$$\ln\frac{V^{\text{ex}}_T}{V^{\text{ex}}_0}=\ln\frac{S_T}{S_0}-\sum_{m=1}^{M}b_{t_m},$$
where $V^{\text{ex}}$ is the value of the zero-cost position. The second term is what is called roll yield: negative in contango, where each $b_{t_m}>0$, and positive in backwardation. The decomposition is exact in logs and only approximate in simple returns.

**Roll yield is not cash.** On a roll date the expiring contract is sold and the next one bought at market prices. Both legs are worth zero, and nothing is received or paid beyond the day's ordinary settlement. What changes is the number of barrels: a position worth $V$ holds $V/F_{\text{old}}$ barrels before the roll and $V/F_{\text{new}}$ after. The roll term records that, if spot does not move, each contract drifts down to spot in contango and up to spot in backwardation.

**Roll yield is not a forecast.** The identity is accounting. Suppose the futures price is an unbiased forecast of the spot price at expiry, $F_s=E_s[S_t]$. Then the expected simple excess return to expiry is $E_s[S_t]/F_s-1=0$, whatever the slope of the curve: a contango that costs $b_s$ is offset on average by an expected rise in spot. A long position earns a positive expected excess return only if the futures price sits below the expected spot price, which is a risk premium, not a property of the curve's shape.

**The debate.** Erb and Harvey (2006) reported that the average excess return of individual commodity futures was about zero over their sample, while characteristics such as the term structure of futures prices had historically been rewarded with above-average returns. Gorton and Rouwenhorst (2006) built an equally weighted index of commodity futures and found an excess return comparable to the equity premium, with negative correlation to stocks and bonds over their sample. Bessembinder (2018) argued that no roll-yield cash flow occurs when a position is rolled, but that the roll yield does contain useful information: it explains when futures gains exceed or fall short of spot-price changes, and for storable assets it reflects the benefits to the marginal holder of a spot position. The point that the slope matters for expected returns only through a risk premium is this lesson's own reading of the identity, made in the previous paragraph.

**Evidence.** Synthetic: the spot path and the curve in the worked example are constructed. The identity is exact accounting; the empirical findings are those reported in the cited studies.""",
        "case": r"""Cedar Capital's desk studies a stylized year for a fictional crude, separate from the Cedar blend curve of Lesson 41.1. Spot stays at 80 all year, and at every monthly roll the 1-month contract trades 1% above spot, at 80.80. The desk buys the 1-month contract, holds it to expiry, and rolls 12 times. Collateral earns $r=5\%$, continuously compounded.

**Step 1: one month.** A contract bought at 80.80 converges to the spot price of 80, a futures price return of 80/80.80 − 1 = −0.990%. In logs it is −0.995%, exactly the identity's $\ln(S_t/S_s)-b_s=0-\ln 1.01$.

**Step 2: twelve months.** Rolling twelve times gives $(1/1.01)^{12}-1$, or −11.26%. In logs the parts add exactly: spot contributes 0.00% and the roll term $-12\ln 1.01$ contributes −11.94%.

**Step 3: where the loss shows up.** Start with USD 10 million of notional, a position of 123,762 barrels in the first contract. Each roll is a zero-value exchange, so on a roll date the position keeps its value and holds fewer barrels of the next contract. Without collateral the position is worth USD 8.874 million after twelve months, and the thirteenth contract holds 109,833 barrels. No cash changed hands on any roll date; the curve converted value into fewer barrels.

**Step 4: adding collateral.** Collateral earns $e^{0.05/12}-1=0.4175\%$ a month.
- If the notional is reset at each roll and the futures result is credited at month end, each month returns −0.9901% + 0.4175% = −0.5726%, and twelve months compound to −6.66%.
- If the notional is reset continuously, logs add exactly: −11.94% + 5.00% = −6.94% in logs, a simple return of −6.71%.
- The shortcut of adding the simple annual figures, −11.26% + 5.00% = −6.26%, is off by 40 basis points, because simple returns do not add across months.

The two exact constructions differ by 5 basis points, which come from when the collateral earns interest on the futures loss. The log interaction term between the monthly futures and collateral returns is 0.05 percentage points.

**Step 5: the mirror image.** Keep spot flat at 80, but let spot stand 1% above the 1-month contract at every roll, so the contract trades at 80/1.01 = 79.21. The futures price return becomes $(1.01)^{12}-1$, or +12.68%, before collateral. With an unchanged spot price, backwardation pays and contango costs, by construction.""",
        "workflow": r"""**Tools.** Compute returns contract by contract from settlement prices, using the contract actually held overnight, and only then chain them. A back-adjusted continuous price series is fine for charts, but percentage changes taken from a difference-adjusted series are wrong, and the adjusted levels can even turn negative. A minimal rolled-return builder in pandas:

```python
import numpy as np
import pandas as pd

dates = pd.bdate_range("2026-01-02", periods=6)
settle = pd.DataFrame({"FEB": [80.8, 80.6, 80.4, 80.2, 80.0, np.nan],
                       "MAR": [81.6, 81.4, 81.2, 81.0, 80.8, 80.6]}, index=dates)
held = pd.Series(["FEB", "FEB", "FEB", "MAR", "MAR", "MAR"], index=dates)  # held at each close

def rolled_excess_returns(settle, held):
    # daily return of the contract held overnight, priced on its own settlements
    rets = []
    for prev, today in zip(settle.index[:-1], settle.index[1:]):
        contract = held[prev]
        rets.append(settle.at[today, contract] / settle.at[prev, contract] - 1.0)
    return pd.Series(rets, index=settle.index[1:])

excess = rolled_excess_returns(settle, held)
rf_daily = np.exp(0.05 / 252) - 1
total_index = (1 + excess + rf_daily).cumprod()     # daily reset of the notional
```

**Diagnostics.**
- Check that the decomposition adds up: the sum of daily log futures returns must equal the log spot change plus the sum of the basis changes of the contracts held. A gap means a contract was mislabelled on a roll date.
- State the collateral rate, its compounding and the reset frequency of the notional. Step 4 shows that these choices move the annual total by 5 basis points, and the shortcut by 40.
- Compare the excess return with a spot index over the same dates. In logs the gap is the sum of the basis changes of the contracts held: minus the sum of entry bases when each is held to expiry, exit minus entry bases otherwise.
- Watch liquidity near expiry. A roll date chosen after open interest has moved to the next contract trades at prices that are not representative.

**Failure modes.**
- Treating roll yield as income, or as a guaranteed drag that a strategy can harvest.
- Benchmarking a futures fund against a spot price index.
- Percentage returns computed from a difference-adjusted series.
- Reading the slope of today's curve as a forecast of the position's return.

**When the model fails.** The rule "contango loses money" assumes spot does not move. Keep the 1% contango of the worked example but let spot rise 20% over the year. The futures price relative becomes 1.20 × 0.8874 = 1.0649, a gain of 6.49% before collateral; in logs, 18.23% − 11.94% = 6.29%. The position lost the full roll term and still made money, because spot moved more than the curve implied. The reverse happens in backwardation: with the 1% backwardation of Step 5 and a 20% fall in spot, the relative is 0.80 × 1.1268 = 0.9015, a loss of 9.85% despite the positive roll term. The shape of the curve alone does not forecast the return; it only tells you which spot move would leave the position flat.

**What to report.** The contract months and roll rule, the collateral convention and reset frequency, the decomposition into spot, roll, collateral and interaction terms that sums to the total, and a comparison against a benchmark with a published roll rule.""",
        "formula": '\\ln\\frac{F_t}{F_s}=\\ln\\frac{S_t}{S_s}+\\big(b_t-b_s\\big),\\qquad \\ln\\frac{V^{\\text{ex}}_T}{V^{\\text{ex}}_0}=\\ln\\frac{S_T}{S_0}-\\sum_{m=1}^{M}b_{t_m},\\qquad R_{\\text{total}}=\\frac{\\Delta F}{F}+\\big(e^{r\\Delta t}-1\\big)',
        "language": 'python',
        "code": r"""from math import exp, log

# Stylized year: spot flat at 80, the 1-month contract 1 percent above spot at every roll.
spot = 80.0
contango = 0.01
r = 0.05
F_entry = spot * (1 + contango)
month_ret = spot / F_entry - 1
print("Entry futures price:", f"{F_entry:.2f}")
print("One-month futures return percent:", f"{month_ret * 100:.3f}")
print("One-month futures return percent, four decimals:", f"{month_ret * 100:.4f}")
print("One-month log return percent:", f"{log(spot / F_entry) * 100:.3f}")

gross = 1.0
log_roll = 0.0
for m in range(12):
    gross = gross * (1 + month_ret)
    log_roll += -log(1 + contango)
print("Twelve-month futures price return percent:", f"{(gross - 1) * 100:.2f}")
print("Twelve-month futures price relative:", f"{gross:.4f}")
print("Log roll term percent:", f"{log_roll * 100:.2f}")

# Barrels: start with USD 10 million of notional, no collateral.
V0 = 10000000.0
print("Barrels in the first contract:", f"{V0 / F_entry:.0f}")
print("Value after twelve months (USD million):", f"{V0 * gross / 1000000:.3f}")
print("Barrels in the thirteenth contract:", f"{V0 * gross / F_entry:.0f}")

# Collateral at 5 percent continuous.
rf_m = exp(r / 12) - 1
total_m = month_ret + rf_m
monthly_reset = 1.0
for m in range(12):
    monthly_reset = monthly_reset * (1 + total_m)
cont_log = log_roll + r
print("Monthly collateral return percent:", f"{rf_m * 100:.4f}")
print("Monthly total return percent:", f"{total_m * 100:.4f}")
print("Total, monthly reset percent:", f"{(monthly_reset - 1) * 100:.2f}")
print("Total log, continuous reset percent:", f"{cont_log * 100:.2f}")
print("Total, continuous reset percent:", f"{(exp(cont_log) - 1) * 100:.2f}")
print("Shortcut sum percent:", f"{(gross - 1 + r) * 100:.2f}")
print("Log interaction term, points:", f"{(log(monthly_reset) - cont_log) * 100:.2f}")
print("Monthly reset minus continuous reset, basis points:", f"{(monthly_reset - exp(cont_log)) * 10000:.0f}")
print("Shortcut minus monthly reset, basis points:", f"{(gross - 1 + r - (monthly_reset - 1)) * 10000:.0f}")

# Mirror image: 1 percent backwardation at every roll.
print("Backwardated entry price:", f"{spot / (1 + contango):.2f}")
back = 1.0
for m in range(12):
    back = back * (1 + contango)
print("Twelve-month return in backwardation percent:", f"{(back - 1) * 100:.2f}")
print("Twelve-month relative in backwardation:", f"{back:.4f}")

# When the model fails: spot moves 20 percent.
print("Price relative, spot up 20 percent:", f"{1.2 * gross:.4f}")
print("Return, spot up 20 percent:", f"{(1.2 * gross - 1) * 100:.2f}")
print("Log spot change, up 20 percent:", f"{log(1.2) * 100:.2f}")
print("Log return, spot up 20 percent:", f"{(log(1.2) + log_roll) * 100:.2f}")
print("Price relative, backwardation and spot down 20 percent:", f"{0.8 * back:.4f}")
print("Return, backwardation and spot down 20 percent:", f"{(0.8 * back - 1) * 100:.2f}")""",
        "expected": None,
        "task": "A fictional product's spot price stays at 70 for a year, and at every monthly roll the 1-month contract trades 1.5% above spot. Collateral earns 4% a year, continuously compounded. (a) Compute the one-month and twelve-month futures price returns of rolling the front contract, and the log roll term. (b) Starting from USD 5 million of notional, compute the barrels held in the first and the thirteenth contract. (c) Compute the total return with the notional reset monthly, with it reset continuously, and by the shortcut of adding simple annual figures. (d) Repeat the futures price return if spot instead rises 15% over the year, and compute the spot rise that would leave the excess return at zero. Explain what this says about using the curve's slope as a forecast.",
        "solution": "(a) Each contract is bought at 71.05 and converges to 70: 70/71.05 − 1 = −1.478% a month, so twelve rolls give (1/1.015)^12 − 1 = −16.36%; the log roll term is −12·ln 1.015 = −17.87%. (b) USD 5 million buys 5,000,000/71.05 = 70,373 barrels of the first contract; after twelve rolls the position is worth 5 million × 0.8364 and holds 58,859 barrels of the thirteenth. No cash was paid on any roll date. (c) Monthly collateral is e^{0.04/12} − 1 = 0.3339%, so each month returns −1.4778% + 0.3339% = −1.1439%, compounding to −12.90%. With continuous reset, the logs add: −17.87% + 4.00% = −13.87%, a simple return of −12.95%. The shortcut −16.36% + 4.00% = −12.36% overstates the result by about 54 basis points. (d) With spot up 15%, the relative is 1.15 × 0.8364 = 0.9618, a futures price return of −3.82% (log −3.89%). The excess return is zero only if spot rises 1.015^12 − 1 = 19.56%. The slope says how far spot must move for the position to break even; it does not say whether spot will move that far. Under an unbiased futures price the expected excess return is zero whatever the slope, so any expected gain or loss is a risk premium, not the curve's shape.",
        "questions": [
            ('Spot stays at 50 for six months. At each monthly roll the front contract trades 2% above spot and converges to spot at expiry. What is the six-month simple futures price return of rolling the front contract, before collateral?', '−11.20%', '−12.00%', '−11.88%', 'Each month returns 1/1.02 − 1, so six months give (1/1.02)^6 − 1 = 0.8880 − 1 = −11.20%. The figure −12.00% adds six simple monthly losses of 2%, which ignores compounding and also treats 2% above spot as a 2% loss. The figure −11.88% is the log roll term −6·ln 1.02, a log return reported as if it were a simple one.'),
            ('A fully collateralized long futures position rolls from the expiring contract into the next one while the curve is in contango. What happens on the roll date?', 'The position keeps its value and holds fewer barrels of the next contract', 'The position pays the calendar spread in cash to the clearing house that day', 'The position books the roll yield as income, so its collateral balance rises', "Selling the expiring contract and buying the next at market prices is a zero-value exchange, so the position's value is unchanged; because the next contract is dearer in contango, the same value buys fewer barrels (V/F_new < V/F_old). No spread is paid in cash on the roll date: futures cost nothing to enter. Roll yield is an accounting term for the convergence of each contract toward spot, not a cash receipt; in contango it is negative in any case."),
            ("Over a year, spot rises from 60 to 66, the log bases paid at the monthly rolls sum to 6.00%, and collateral earns 4% a year, continuously compounded, with the notional reset continuously. What is the position's simple total return?", '7.82%', '7.53%', '3.59%', 'In logs the parts add: ln(66/60) − 0.0600 + 0.0400 = 0.0953 − 0.0600 + 0.0400 = 0.0753, so the simple total return is e^{0.0753} − 1 = 7.82%. The figure 7.53% is the log total reported as a simple return. The figure 3.59% is e^{0.0953 − 0.06} − 1, the excess return alone, which leaves out the collateral interest.'),
            ("A researcher claims that a backwardated curve guarantees a positive expected return to a long futures position. Under which condition is the expected excess return zero whatever the curve's slope?", 'When the futures price is an unbiased forecast of the spot price at expiry', "When the curve's slope equals the cost of carry, so the basis is explained", 'When the position is rolled at expiry, so it never holds an early contract', 'If F_s = E_s[S_t], the expected simple excess return to expiry is E_s[S_t]/F_s − 1 = 0, so backwardation is offset on average by an expected fall in spot. A slope equal to the cost of carry is true by definition once the convenience yield is backed out of prices, and it says nothing about expected returns. Rolling at expiry changes which contracts are held, not whether the futures price is biased.'),
        ],
        "references": [
            ('Erb & Harvey 2006 · The strategic and tactical value of commodity futures', 'https://doi.org/10.2469/faj.v62.n2.4084'),
            ('Gorton & Rouwenhorst 2006 · Facts and fantasies about commodity futures', 'https://doi.org/10.2469/faj.v62.n2.4083'),
            ('Bessembinder 2018 · The “roll yield” myth', 'https://doi.org/10.2469/faj.v74.n2.5'),
        ],
        "terms": [
            ('Roll yield', "The part of a rolled futures position's return that comes from each contract converging toward spot: minus the sum of the log bases at the roll dates. It is an accounting term, not a cash flow."),
            ('Excess return', 'The return on a futures position that costs nothing to enter, the futures price return alone. Adding the interest on fully posted collateral gives the total return.'),
            ('Contango and backwardation', 'A futures curve is in contango when prices rise with maturity and in backwardation when they fall; one curve can show both at different maturities.'),
        ],
    },
    {
        "id": '41.4',
        "part": 1,
        "title": 'Calendar spreads and inter-commodity spreads',
        "objective": "Bound a calendar spread by storage, compute a 3-2-1 crack spread in consistent units, derive and price the Margrabe exchange option on two futures, and stress a spread position at the near contract's expiry.",
        "principle": r"""Lessons 3.2, 3.17 and 5.38 treated spreads statistically, as cointegrated pairs and error-correcting residuals. This lesson treats commodity spreads economically. Each one is a position on a physical activity, storage for a calendar spread and processing for a crack spread, and that activity, not a regression, says when the spread is bounded and when it is not.

**Calendar spreads are positions on storage.** A calendar spread is long one expiry and short another. Taking delivery on the near contract at $T_1$, storing, and redelivering against the far contract at $T_2$ is the cash-and-carry of Lesson 41.1 shifted in time, so
$$F(T_2)\le F(T_1)\,e^{(r+u)(T_2-T_1)}.$$
Contango is capped by the cost of carrying the good from $T_1$ to $T_2$, but only for someone who can take delivery and has storage at the delivery point for the whole interval. No trade caps backwardation, because nobody can deliver at $T_1$ a barrel that will exist only at $T_2$. Under the carry model the log spread is $\ln\big(F(T_2)/F(T_1)\big)=(r+u-\bar y)(T_2-T_1)$, where $\bar y$ is the forward convenience yield between the dates (Lesson 41.2). A position long the near contract and short the far gains when near-dated barrels become scarce, and loses when they have nowhere to go.

**Inter-commodity spreads are positions on processing.** A refinery turns crude into products. Crude is quoted in USD per barrel and the products here in USD per gallon, with 42 gallons to the barrel. The 3-2-1 crack spread stands for a refinery that turns three barrels of crude into two barrels of gasoline and one of heating oil:
$$C_{321}=\frac{2\times 42\,P_g+42\,P_h-3\,P_c}{3}\quad\text{USD per barrel of crude}.$$
It is the 2:1 weighted average of the single-product cracks. It measures a gross margin before operating costs, and its ratio is a convention, not any refinery's actual yield. Girma and Paulson (1999) studied trading rules on petroleum futures spreads and reported risk-arbitrage opportunities in their sample. Treat such results as hypotheses to retest out of sample with costs.

**Derivation: the exchange option.** A refinery that can idle when its margin is negative owns an option on the spread. With zero strike, it is an option to exchange one asset for another. Let two futures prices be driftless lognormal under the risk-neutral measure $\mathbb{Q}$, $dF_i/F_i=\sigma_i\,dW_i$ with $dW_1\,dW_2=\rho\,dt$, and let the rate $r$ be deterministic. The payoff $(F_1(T)-F_2(T))^+$ is worth
$$V=e^{-rT}\,E^{\mathbb{Q}}\big[F_2(T)\,(X_T-1)^+\big],\qquad X=F_1/F_2.$$
Because $F_2$ is a positive $\mathbb{Q}$-martingale, $F_2(T)/F_2(0)$ defines a new measure $\mathbb{Q}^2$, and $V=e^{-rT}F_2(0)\,E^{\mathbb{Q}^2}[(X_T-1)^+]$. Under $\mathbb{Q}^2$ the ratio $X$ is a martingale, since $F_1=XF_2$ is a $\mathbb{Q}$-martingale, and its volatility is that of $\ln F_1-\ln F_2$:
$$\sigma=\sqrt{\sigma_1^2+\sigma_2^2-2\rho\sigma_1\sigma_2}.$$
The expectation is a Black call with forward $X_0$ and strike one. Multiplying back gives
$$V=e^{-rT}\big[F_1N(d_1)-F_2N(d_2)\big],\qquad d_{1,2}=\frac{\ln(F_1/F_2)\pm\tfrac12\sigma^2T}{\sigma\sqrt{T}}.$$
Margrabe (1978) derived the formula for two traded assets that pay no dividends. There the discount factor disappears, because each asset's spot price is the discounted value of its forward, $S_i=e^{-rT}F_i$; for futures, which cost nothing to hold, it stays. The rate enters only through discounting, and the value rises as correlation falls, because the spread then moves more. With a nonzero strike, such as an option on a crack spread above a processing cost, there is no closed form under joint lognormality. Carmona and Durrleman (2003) survey pricing and hedging methods for spread options, approximations among them, and their limits; Kirk's formula, which QuantLib implements, is one such approximation.

**Evidence.** Synthetic: the Cedar prices, volatilities and correlations are fictional. The WTI spread figures in the failure analysis are historical, from an interim CFTC staff report.""",
        "case": r"""Cedar Capital's desk runs three spread books on fictional Cedar products: crude (CDR) in USD per barrel, and gasoline and heating oil in USD per gallon. Rates are continuously compounded at $r=5\%$, with storage at $u=3\%$ as in Lesson 41.1.

**Step 1: a calendar spread and its cap.** On the Lesson 41.1 curve the 1-month contract is at 80.267 and the 2-month at 80.535, so the near-minus-far spread is −0.268: contango. Taking delivery at one month and storing for a month at full carry multiplies the price by $e^{0.08/12}$, so the 2-month price cannot exceed 80.804, and the widest contango storage permits is −0.537. If the only tank costs 20% a year, the cap widens to −1.690. If no tank is available, there is no cap at all.

**Step 2: the 3-2-1 crack.** With gasoline at 2.40 and heating oil at 2.60 USD per gallon and crude at 80 USD per barrel,
$$C_{321}=\frac{2(2.40)(42)+(2.60)(42)-3(80)}{3}=\frac{201.6+109.2-240}{3}=23.60\ \text{USD per barrel}.$$
The single-product cracks are 20.80 for gasoline and 29.20 for heating oil, and 23.60 is their 2:1 average.

**Step 3: an exchange option on the margin.** The desk values the right to receive products worth $F_1=100$ per barrel and pay for crude at $F_2=80$ in six months, with volatilities of 30% and 35%.
- With $\rho=0.8$, $\sigma=\sqrt{0.09+0.1225-2(0.8)(0.30)(0.35)}=21.10\%$, $d_1=1.5705$ and $d_2=1.4214$. The value is $e^{-0.025}\,[100\,N(1.5705)-80\,N(1.4214)]=19.890$. The hedge per unit is $e^{-rT}N(d_1)=0.9186$ of product futures and $-e^{-rT}N(d_2)=-0.8996$ of crude futures.
- With $\rho=0.3$, $\sigma=38.67\%$, $d_1=0.9529$, $d_2=0.6795$, and the value is 22.277.

Both values exceed the discounted intrinsic value, $e^{-0.025}\times 20=19.506$. The time value is 0.384 at high correlation and 2.771 at low correlation, about seven times as much. For a spread option, a correlation estimate is a volatility estimate.""",
        "workflow": r"""**Tools.** QuantLib prices a spread option on two futures with Kirk's approximation, which reduces to Margrabe's formula at zero strike. The recipe reproduces Step 3 (QuantLib 1.44):

```python
import QuantLib as ql

today = ql.Date(2, 1, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Thirty360(ql.Thirty360.BondBasis)
expiry = ql.Date(2, 7, 2026)                      # 0.5 years on 30/360
rate = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.05, dc, ql.Continuous))

def black_process(futures, vol):
    return ql.BlackProcess(ql.QuoteHandle(ql.SimpleQuote(futures)), rate,
                           ql.BlackVolTermStructureHandle(
                               ql.BlackConstantVol(today, ql.NullCalendar(), vol, dc)))

payoff = ql.SpreadBasketPayoff(ql.PlainVanillaPayoff(ql.Option.Call, 0.0))
option = ql.BasketOption(payoff, ql.EuropeanExercise(expiry))
option.setPricingEngine(ql.KirkEngine(black_process(100.0, 0.30), black_process(80.0, 0.35), 0.8))
print(option.NPV())                               # 19.890
```

Set the strike to a processing cost to price a crack-spread option; the result is then an approximation, and Carmona and Durrleman (2003) survey the alternatives and their limits.

**Diagnostics.**
- Convert every leg to one unit before adding: 42 gallons per barrel, and the lot size of each contract.
- Check that a spread option's value lies between the discounted intrinsic value $e^{-rT}(F_1-F_2)^+$ and $e^{-rT}F_1$.
- Estimate correlation from returns at the horizon you hedge, and recompute it in stressed windows. Step 3 shows how much value depends on it.
- For a calendar spread, know the near contract's last trading day and delivery terms, and whether you can take delivery and store.

**Failure modes.**
- Treating a calendar spread as a hedged, low-risk residual because its legs are highly correlated in calm markets.
- Assuming the full-carry cap holds when storage at the delivery point is full or out of reach.
- Using a fixed 3-2-1 ratio as if it were a refinery's actual product yield.
- Pricing a crack option with Margrabe's formula after folding a nonzero strike into one leg, without saying so.

**When the model fails.** A calendar spread is not a safe residual. The CFTC staff interim report on trading around 20 April 2020 records that on that day, the May 2020 WTI contract's penultimate trading day, the contract opened the session at USD 17.73 a barrel, after closing at USD 18.27 on Friday 17 April, and settled at minus USD 37.63, while all other expirations settled at positive prices. The May–June spread widened from the previous trading day's closing spread of minus USD 6.76 to minus USD 58.06. Staff describe an oversupplied market, a fall in demand, concern about storage capacity and several market-structure factors, and state that the report does not identify the root cause of the price move. Consider a fictional desk long 50 lots of that spread (long May, short June), 1,000 barrels a lot, sized with a calm-period daily standard deviation of USD 0.40 per barrel. The move of 51.30 per barrel costs it USD 2.565 million, a 128-standard-deviation day for its risk model; the short-spread side gains the same amount. Near expiry, the near leg behaves like an outright position in barrels that someone must take delivery of, and the full-carry cap of Step 1 protects only those with storage to deliver into.

**What to report.** Units and lot sizes, each leg's delivery terms and last trading day, the storage you can actually access, the correlation and its estimation window, how a spread option's strike was treated, and a stress of the spread at the near contract's expiry.""",
        "formula": 'F(T_2)\\le F(T_1)\\,e^{(r+u)(T_2-T_1)},\\qquad C_{321}=\\frac{2\\times 42\\,P_g+42\\,P_h-3\\,P_c}{3},\\qquad V=e^{-rT}\\big[F_1N(d_1)-F_2N(d_2)\\big],\\quad \\sigma^2=\\sigma_1^2+\\sigma_2^2-2\\rho\\sigma_1\\sigma_2',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

r = 0.05
u = 0.03

# Step 1: calendar spread on the Lesson 41.1 curve (S = 80, net carry 4 percent).
f1 = 80.0 * exp(0.04 / 12)
f2 = 80.0 * exp(0.04 * 2 / 12)
cap = f1 * exp((r + u) / 12)
print("Futures 1m:", f"{f1:.3f}")
print("Futures 2m:", f"{f2:.3f}")
print("Calendar spread near minus far:", f"{f1 - f2:.3f}")
print("Full-carry cap on the 2m price:", f"{cap:.3f}")
print("Widest contango with 3 percent storage:", f"{f1 - cap:.3f}")
print("Widest contango with 20 percent storage:", f"{f1 - f1 * exp((r + 0.20) / 12):.3f}")

# Step 2: 3-2-1 crack, 42 gallons per barrel.
pg = 2.40
ph = 2.60
pc = 80.0
crack = (2 * pg * 42 + ph * 42 - 3 * pc) / 3
print("Gasoline leg, two barrels:", f"{2 * pg * 42:.1f}")
print("Heating oil leg, one barrel:", f"{ph * 42:.1f}")
print("3-2-1 crack per barrel:", f"{crack:.2f}")
print("Gasoline crack per barrel:", f"{pg * 42 - pc:.2f}")
print("Heating oil crack per barrel:", f"{ph * 42 - pc:.2f}")

# Step 3: Margrabe exchange option on two futures.
def margrabe(F1, F2, s1, s2, rho, T, rate):
    s = sqrt(s1 * s1 + s2 * s2 - 2 * rho * s1 * s2)
    d1 = (log(F1 / F2) + 0.5 * s * s * T) / (s * sqrt(T))
    d2 = d1 - s * sqrt(T)
    disc = exp(-rate * T)
    return [s, d1, d2, disc * (F1 * phi(d1) - F2 * phi(d2)), disc * phi(d1), disc * phi(d2)]

hi = margrabe(100.0, 80.0, 0.30, 0.35, 0.8, 0.5, r)
lo = margrabe(100.0, 80.0, 0.30, 0.35, 0.3, 0.5, r)
intrinsic = exp(-r * 0.5) * 20.0
print("Spread volatility, rho 0.8, percent:", f"{hi[0] * 100:.2f}")
print("d1, rho 0.8:", f"{hi[1]:.4f}")
print("d2, rho 0.8:", f"{hi[2]:.4f}")
print("Exchange option, rho 0.8:", f"{hi[3]:.3f}")
print("Product futures hedge, rho 0.8:", f"{hi[4]:.4f}")
print("Crude futures hedge, rho 0.8:", f"{-hi[5]:.4f}")
print("Spread volatility, rho 0.3, percent:", f"{lo[0] * 100:.2f}")
print("d1, rho 0.3:", f"{lo[1]:.4f}")
print("d2, rho 0.3:", f"{lo[2]:.4f}")
print("Exchange option, rho 0.3:", f"{lo[3]:.3f}")
print("Discounted intrinsic value:", f"{intrinsic:.3f}")
print("Time value, rho 0.8:", f"{hi[3] - intrinsic:.3f}")
print("Time value, rho 0.3:", f"{lo[3] - intrinsic:.3f}")
print("Ratio of time values:", f"{(lo[3] - intrinsic) / (hi[3] - intrinsic):.1f}")

# When the model fails: the spread move in the CFTC staff report, on a fictional position.
lots = 50
barrels_per_lot = 1000
move = -58.06 - (-6.76)
print("Spread change per barrel:", f"{move:.2f}")
print("Long-spread result (USD million):", f"{lots * barrels_per_lot * move / 1000000:.3f}")
print("Move in calm-period standard deviations:", f"{-move / 0.40:.0f}")""",
        "expected": None,
        "task": "Use r = 4% (continuous) throughout. (a) Gasoline trades at 2.25 and heating oil at 2.45 USD per gallon, crude at 75 USD per barrel. Compute the 3-2-1 crack spread and the two single-product cracks. (b) Price the exchange option that receives F1 = 90 and pays F2 = 85 in three months, with volatilities 35% and 40%, for correlations 0.7 and 0.2, and compare each with the discounted intrinsic value. (c) A near contract trades at 60. Compute the widest one-month contango that full carry permits with storage at 3% and at 25% a year. (d) A fictional desk is long 30 lots of a near/far calendar spread, 1,000 barrels a lot, and the spread moves from −1.20 to −15.00 per barrel at the near contract's expiry. Compute the result, and explain why high correlation between the legs did not protect the position.",
        "solution": '(a) Crack = (2 × 2.25 × 42 + 2.45 × 42 − 3 × 75)/3 = (189.0 + 102.9 − 225)/3 = 22.30 USD per barrel; the single cracks are 42 × 2.25 − 75 = 19.50 and 42 × 2.45 − 75 = 27.90. (b) With ρ = 0.7, σ = √(0.1225 + 0.16 − 2 × 0.7 × 0.35 × 0.40) = 29.41%, d1 = 0.4622, d2 = 0.3152, and V = e^{−0.01}[90N(0.4622) − 85N(0.3152)] = 7.931. With ρ = 0.2, σ = 47.59% and V = 10.914. The discounted intrinsic value is e^{−0.01} × 5 = 4.950, so the time value is 2.981 at high correlation and 5.964 at low correlation. (c) The cap is 60 × (e^{(0.04+0.03)/12} − 1) = 0.351 per barrel with 3% storage and 60 × (e^{(0.04+0.25)/12} − 1) = 1.468 with 25%; without storage there is no cap. (d) The spread falls by 13.80, so the long-spread position loses 30 × 1,000 × 13.80 = USD 414,000. Correlation measured in calm markets describes ordinary days; at expiry the near leg carries a delivery obligation the far leg does not, so the two legs can separate, and the storage cap protects only holders who can take delivery and store.',
        "questions": [
            ('Gasoline trades at 2.10 and heating oil at 2.30 USD per gallon, and crude at 70 USD per barrel (42 gallons per barrel). What is the 3-2-1 crack spread per barrel of crude?', '21.00', '18.20', '26.60', 'Crack = (2 × 2.10 × 42 + 2.30 × 42 − 3 × 70)/3 = (176.4 + 96.6 − 210)/3 = 63.0/3 = 21.00. The figure 18.20 is the gasoline crack alone, 42 × 2.10 − 70, and 26.60 is the heating oil crack alone, 42 × 2.30 − 70; the 3-2-1 spread is their 2:1 weighted average.'),
            ('Why is a contango calendar spread bounded by carrying costs while a backwardated one is not?', 'A storer can take near delivery and redeliver later, but cannot borrow future barrels', 'Exchanges set tighter daily price limits on contango spreads than on backwardated ones', 'Backwardation reflects a risk premium, and arbitrage cannot remove a risk premium', 'Taking delivery at T1, storing and redelivering at T2 caps F(T2) at F(T1)·e^{(r+u)(T2−T1)} for anyone with storage. The reverse would need barrels at T1 that exist only at T2, so nothing caps backwardation. Exchange price limits are not the source of the bound. A risk premium may be part of a backwardated curve, but the reason nothing caps backwardation is that carrying runs only forward in time: profiting from it requires holding inventory, whose convenience yield is exactly what the curve prices.'),
            ('Two futures trade at 50 each. Their volatilities are 30% and 30%, their correlation 0.5, the horizon one year, and the interest rate zero. What is the value of the option to exchange the second futures for the first?', '5.96', '8.40', '11.79', 'σ = √(0.09 + 0.09 − 2 × 0.5 × 0.09) = 30%, so d1 = 0.15 and d2 = −0.15, and V = 50[N(0.15) − N(−0.15)] = 50 × 0.1192 = 5.96. The figure 8.40 ignores the correlation, using σ = √0.18 = 42.4%. The figure 11.79 adds the volatilities to 60%, which is correct only for perfectly negative correlation.'),
            ("A desk is long the front-month and short the second-month crude futures, sized on calm daily moves. Close to the front month's last trading day, storage at the delivery point fills up. What is the main risk?", 'Holders who cannot take delivery must sell the front contract, so the spread can collapse', 'The two legs offset each other, so only the carry earned on the far leg remains at risk now', 'The far contract converges to spot first, so the short second-month leg loses money', 'Near expiry, the front contract carries a delivery obligation; longs without storage must sell, and the full-carry cap protects only those who can store, so the near leg can fall far below the far leg. Calm-period correlation does not make the legs offset in that state. The front contract, not the far one, converges to spot first.'),
        ],
        "references": [
            ('Margrabe 1978 · The value of an option to exchange one asset for another', 'https://doi.org/10.1111/j.1540-6261.1978.tb03397.x'),
            ('Carmona & Durrleman 2003 · Pricing and hedging spread options', 'https://doi.org/10.1137/S0036144503424798'),
            ('Girma & Paulson 1999 · Risk arbitrage opportunities in petroleum futures spreads', 'https://doi.org/10.1002/(SICI)1096-9934(199912)19:8%3C931::AID-FUT5%3E3.0.CO;2-L'),
            ('CFTC staff 2020 · Interim staff report: trading in NYMEX WTI crude oil futures around April 20, 2020', 'https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download'),
        ],
        "terms": [
            ('Calendar spread', 'A position long one futures expiry and short another of the same commodity. It is a position on storage and timing: full carry caps contango for those who can store, and nothing caps backwardation.'),
            ('Crack spread', 'The value of refined products minus the crude they are made from, per barrel of crude. The 3-2-1 convention assumes three barrels of crude yield two of gasoline and one of heating oil.'),
            ('Exchange option', "An option to give one asset and receive another, valued by Margrabe's formula with the volatility of the ratio of the two prices."),
        ],
    },
    {
        "id": '41.5',
        "part": 2,
        "title": 'Seasonality models for commodity prices',
        "objective": 'Fit a harmonic seasonal to monthly commodity prices from the normal equations, report its standard errors against a dummy model, and explain why a seasonal forecast is not a trading signal once the futures curve prices it.',
        "principle": r"""Lesson 3.13 separated deterministic trends from stochastic ones, and Lesson 3.14 forecast with ARIMA models. Commodity prices add a component neither lesson needed: a seasonal driven by weather, harvests and driving or heating demand. This lesson fits it, measures how well it is estimated, and asks what it is worth once the futures curve has priced it.

**The model.** Write a monthly price, or its logarithm, as a deterministic seasonal plus a stochastic part,
$$y_t=a+\sum_{k=1}^{K}\Big[b_k\cos\big(\omega k(t-1)\big)+c_k\sin\big(\omega k(t-1)\big)\Big]+x_t,\qquad \omega=\frac{2\pi}{12},$$
with $t=1$ for January. One harmonic ($K=1$) gives a smooth annual cycle with amplitude $A=\sqrt{b_1^2+c_1^2}$; its peak falls at the angle $\theta^{*}$ with $\cos\theta^{*}=b_1/A$ and $\sin\theta^{*}=c_1/A$, between calendar months in general; the tangent condition alone would also pick out the trough. Sørensen (2002) modelled agricultural futures with a deterministic seasonal component in the log spot price plus a non-stationary and a stationary stochastic factor, in the spirit of the Schwartz–Smith model of Lesson 41.6, with the latent factors estimated from futures prices by the Kalman filter of Lesson 3.38.

**Derivation: the normal equations under orthogonality.** Ordinary least squares solves $(X'X)\hat\beta=X'y$. Over a whole number of years, $n=12m$ months, the regressors are orthogonal. The sums of $\cos\big(\omega(t-1)\big)$, of $\sin\big(\omega(t-1)\big)$ and of their product are all zero, and the sums of their squares are each $n/2$. So $X'X=\mathrm{diag}(n,\,n/2,\,n/2)$ and the estimates separate:
$$\hat a=\frac{1}{n}\sum_t y_t,\qquad \hat b_1=\frac{2}{n}\sum_t y_t\cos\big(\omega(t-1)\big),\qquad \hat c_1=\frac{2}{n}\sum_t y_t\sin\big(\omega(t-1)\big).$$
With independent residuals of variance $\sigma^2$, their variances are the diagonal of $\sigma^2(X'X)^{-1}$, that is $\sigma^2/n$ for $\hat a$ and $\sigma^2/(n/2)$ for each harmonic coefficient. Estimate $\sigma^2$ by $s^2=\text{SSR}/(n-3)$. The fitted value for a month at angle $\theta$ has variance $s^2\big(1/n+(2/n)(\cos^2\theta+\sin^2\theta)\big)=3s^2/n$, the same for every month. A forecast of a new observation must also carry that month's own disturbance, so its variance is $s^2(1+3/n)$. On a sample that is not a whole number of years the shortcut fails and you need the full regression.

**Dummies or harmonics.** Twelve monthly dummies span the same space as a constant plus all harmonics up to $k=6$. They are the saturated seasonal model, and one harmonic is a restriction of it that an $F$-test can check. The dummies estimate each month from $m$ observations, so a monthly fitted value has standard error $\sigma/\sqrt{m}$, against $\sigma\sqrt{3/n}$ for one harmonic. With two years of data, that is $\sigma\times 0.707$ against $\sigma\times 0.354$. Harmonics buy precision with smoothness; a seasonal with a sharp one-month spike needs more of them.

**Seasonality is priced in the curve.** A predictable seasonal is public information, so it is in the futures price: under the pricing measure $F_t(T)=E^{\mathbb{Q}}_t[S_T]$. Buying the January contract in July earns the seasonal rise only if the January price does not already reflect it. For a storable good, the theory of storage of Lesson 41.2 also caps the spot seasonal: if storage were ample, storers would buy in summer and sell winter futures until the expected rise fell to the carry cost. A spot seasonal far larger than carry is therefore evidence of limited storage or deliverability. Girma and Paulson (1998) reported seasonal patterns in petroleum futures spreads; treat such findings as hypotheses to test out of sample, not as rules.

**Evidence.** Synthetic: the 24 monthly prices are generated from known coefficients plus a fixed list of disturbances, so the estimates can be compared with the truth. The warm-winter print in the failure analysis is a constructed scenario.""",
        "case": r"""Cedar Capital's desk models a fictional regional gas price in USD per MMBtu, monthly, over two full years ($n=24$, January to December twice). The data are generated as $y_t=3+0.6\cos\big(\omega(t-1)\big)+0.2\sin\big(\omega(t-1)\big)+\varepsilon_t$, where $\varepsilon_t$ is a fixed list of 24 irregular disturbances between −0.08 and 0.08, listed in the worksheet. The truth is therefore known: $a=3$, $b_1=0.6$, $c_1=0.2$ and amplitude 0.632.

**Step 1: estimates from three sums.** The orthogonal normal equations give $\hat a=3.0008$, $\hat b_1=0.6070$ and $\hat c_1=0.2028$, each within 0.01 of the truth. The fitted amplitude is 0.640.

**Step 2: standard errors.** The residual sum of squares is 0.05170, so $s=\sqrt{0.05170/21}=0.0496$. The standard errors are $s/\sqrt{24}=0.0101$ for $\hat a$ and $s/\sqrt{12}=0.0143$ for each harmonic coefficient. The $t$-statistics of 42.4 for $\hat b_1$ and 14.2 for $\hat c_1$ leave no doubt that the seasonal exists. That is a statement about this synthetic sample, whose disturbances are small.

**Step 3: shape and forecast.** Evaluating the fitted seasonal at each month, the peak is in February (+0.6271) and the trough in August (−0.6271). The fitted January value, which is also the point forecast for next January, is $\hat a+\hat b_1=3.608$, and July is 2.394. The fitted January value has standard error $s\sqrt{3/24}=0.0175$. A forecast of next January's price also carries that month's disturbance, so its standard error is $s\sqrt{1+3/24}=0.0526$, three times larger.

**Step 4: against dummies.** Twelve monthly dummies fit the same data with a residual sum of squares of 0.02730, and the January dummy estimate is 3.645. The test of one harmonic against the dummies gives $F=1.19$ on (9, 12) degrees of freedom, below the 5% critical value of 2.80, so the nine extra parameters are not needed. Using the harmonic model's $s$, a dummy's fitted January value has standard error $s/\sqrt{2}=0.0351$, twice the harmonic's 0.0175.

**Step 5: what the curve already knows.** Suppose the January futures trades at 3.608 in July, equal to the forecast. Buying it then has an expected gain of zero: the whole seasonal rise is in the price. The spot rise from July to January, 1.214, is not available either without storage. At $r=5\%$ and storage of 3%, carrying July gas to January at full carry would cost the July price times $e^{0.08\times 0.5}$, giving 2.492, so a storer with ample capacity would earn 1.116 per MMBtu. A spot seasonal that large survives only if storage capacity is limited.""",
        "workflow": r"""**Tools.** statsmodels builds Fourier terms and fits them by least squares; the recipe reproduces Steps 1 to 3 (statsmodels 0.15):

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.deterministic import DeterministicProcess
from statsmodels.stats.diagnostic import acorr_ljungbox

eps = np.array([0.06, -0.03, 0.08, -0.05, 0.01, -0.07, 0.04, 0.02, -0.06, 0.05, -0.02, -0.04,
                0.03, 0.07, -0.08, 0.00, 0.05, -0.01, -0.03, 0.06, -0.05, 0.02, -0.04, 0.01])
idx = pd.period_range("2025-01", periods=24, freq="M")
w = 2 * np.pi * np.arange(24) / 12
price = pd.Series(3 + 0.6 * np.cos(w) + 0.2 * np.sin(w) + eps, index=idx)

dp = DeterministicProcess(idx, constant=True, fourier=1, period=12)
fit = sm.OLS(price, dp.in_sample()).fit()            # const, sin(1,12), cos(1,12)
print(fit.params, fit.bse)                            # 3.0008, 0.2028, 0.6070
print(acorr_ljungbox(fit.resid, lags=[6]))            # p = 0.049: residual autocorrelation
hac = sm.OLS(price, dp.in_sample()).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
print(hac.bse)                                        # cosine se 0.0076 against 0.0143
jan_forecast = fit.predict(dp.out_of_sample(steps=12)).iloc[0]   # 3.608
```

For a seasonal that drifts over time, `sm.tsa.UnobservedComponents` with `freq_seasonal=[{"period": 12, "harmonics": 1}]` makes the harmonic coefficients stochastic and estimates them with the Kalman filter.

**Diagnostics.**
- Fit on whole years, or use the full regression; the three-sum shortcut is exact only when the regressors are orthogonal.
- Test residual autocorrelation (Ljung–Box). In this sample the recipe's test at six lags gives p = 0.049, from residuals that alternate in sign (lag-1 autocorrelation −0.54). Negative autocorrelation at that lag suggests that the independent-error standard errors are too large here: Newey–West errors with three lags (Lesson 3.11) are 0.0076 against 0.0143 for the cosine coefficient, although HAC errors from 24 observations are themselves imprecise. Positive autocorrelation, the more common case in prices, makes them too small.
- Compare one harmonic with monthly dummies by an $F$-test, and add a second harmonic before concluding the seasonal is smooth.
- Evaluate forecasts out of sample with a rolling window (Lessons 2.18 and 3.15), not by in-sample fit.
- Put the fitted seasonal next to the futures strip. A gap between them is either a risk premium, a storage constraint, or a model error, and only out-of-sample evidence separates the three.

**Failure modes.**
- Reading tiny standard errors from a calm sample as precision about next winter.
- Treating a seasonal forecast as a trading signal when the futures price already contains it.
- Ignoring that weather shocks are fat-tailed and rare in a two-year sample.

**When the model fails.** The January forecast is 3.608. Suppose a warm winter arrives and January prints 2.60. The error is −1.008, larger than the whole fitted amplitude of 0.640, about 20 residual standard deviations and 19.1 forecast standard errors. The residuals in the estimation sample came from ordinary months, so $s=0.0496$ says nothing about weather. A desk that bought the January futures in July at 3.608 because the seasonal pointed up loses 1.008 per MMBtu. It also had no expected gain to start with, since the strip already sat at the forecast. The seasonal model described the average year correctly and the year that mattered not at all.

**What to report.** The sample length in whole years, the coefficients with standard errors and the residual diagnostics, the test against dummies, an out-of-sample error, and the futures strip compared with the fitted seasonal.""",
        "formula": '\\hat a=\\frac{1}{n}\\sum_t y_t,\\qquad \\hat b_1=\\frac{2}{n}\\sum_t y_t\\cos\\big(\\omega(t-1)\\big),\\qquad \\hat c_1=\\frac{2}{n}\\sum_t y_t\\sin\\big(\\omega(t-1)\\big),\\qquad \\operatorname{se}(\\hat b_1)=s\\sqrt{2/n}',
        "language": 'python',
        "code": r"""from math import cos, sin, sqrt, pi, exp

# Two full years of fictional monthly gas prices, USD per MMBtu, t = 1 is January.
eps = [0.06, -0.03, 0.08, -0.05, 0.01, -0.07, 0.04, 0.02, -0.06, 0.05, -0.02, -0.04,
       0.03, 0.07, -0.08, 0.00, 0.05, -0.01, -0.03, 0.06, -0.05, 0.02, -0.04, 0.01]
n = 24
w = 2 * pi / 12
sy = 0.0
syc = 0.0
sys = 0.0
for i in range(n):
    yv = 3 + 0.6 * cos(w * i) + 0.2 * sin(w * i) + eps[i]
    sy += yv
    syc += yv * cos(w * i)
    sys += yv * sin(w * i)
a = sy / n
b1 = 2 * syc / n
c1 = 2 * sys / n
print("Estimated level:", f"{a:.4f}")
print("Estimated cosine coefficient:", f"{b1:.4f}")
print("Estimated sine coefficient:", f"{c1:.4f}")
print("True amplitude:", f"{sqrt(0.6 ** 2 + 0.2 ** 2):.3f}")
print("Fitted amplitude:", f"{sqrt(b1 * b1 + c1 * c1):.3f}")

# Residuals and standard errors.
ssr = 0.0
for i in range(n):
    yv = 3 + 0.6 * cos(w * i) + 0.2 * sin(w * i) + eps[i]
    ssr += (yv - a - b1 * cos(w * i) - c1 * sin(w * i)) ** 2
s = sqrt(ssr / (n - 3))
se_a = s / sqrt(n)
se_b = s * sqrt(2 / n)
print("Residual sum of squares, harmonic:", f"{ssr:.5f}")
print("Residual standard deviation:", f"{s:.4f}")
print("Standard error of level:", f"{se_a:.4f}")
print("Standard error of each harmonic coefficient:", f"{se_b:.4f}")
print("t statistic, cosine:", f"{b1 / se_b:.1f}")
print("t statistic, sine:", f"{c1 / se_b:.1f}")
num = 0.0
prev = 0.0
for i in range(n):
    yv = 3 + 0.6 * cos(w * i) + 0.2 * sin(w * i) + eps[i]
    res_i = yv - a - b1 * cos(w * i) - c1 * sin(w * i)
    if i > 0:
        num += res_i * prev
    prev = res_i
print("Lag-1 residual autocorrelation:", f"{num / ssr:.2f}")

# Shape: evaluate the fitted seasonal at each calendar month.
peak = -1.0
peak_month = 0
trough = 1.0
trough_month = 0
for k in range(12):
    val = b1 * cos(w * k) + c1 * sin(w * k)
    if val > peak:
        peak = val
        peak_month = k + 1
    if val < trough:
        trough = val
        trough_month = k + 1
print("Peak month number:", peak_month)
print("Peak seasonal deviation:", f"{peak:.4f}")
print("Trough month number:", trough_month)
print("Trough seasonal deviation:", f"{trough:.4f}")
jan = a + b1
jul = a - b1
print("January forecast:", f"{jan:.3f}")
print("July fitted value:", f"{jul:.3f}")
print("Standard error of the fitted January value:", f"{s * sqrt(3 / n):.4f}")
print("Standard error of a January forecast:", f"{s * sqrt(1 + 3 / n):.4f}")

# Monthly dummies: each month's mean of two observations.
ssr_d = 0.0
jan_d = 0.0
for k in range(12):
    y1 = 3 + 0.6 * cos(w * k) + 0.2 * sin(w * k) + eps[k]
    y2 = 3 + 0.6 * cos(w * (k + 12)) + 0.2 * sin(w * (k + 12)) + eps[k + 12]
    mean_k = (y1 + y2) / 2
    ssr_d += (y1 - mean_k) ** 2 + (y2 - mean_k) ** 2
    if k == 0:
        jan_d = mean_k
F_stat = ((ssr - ssr_d) / 9) / (ssr_d / 12)
print("Residual sum of squares, dummies:", f"{ssr_d:.5f}")
print("January dummy estimate:", f"{jan_d:.3f}")
print("F statistic, harmonic against dummies:", f"{F_stat:.2f}")
print("5 percent critical value of F(9, 12), from tables:", f"{2.80:.2f}")
print("Dummy fitted January standard error at the harmonic s:", f"{s / sqrt(2):.4f}")

# What the curve already knows: storage from July to January.
print("July-to-January seasonal rise:", f"{jan - jul:.3f}")
carry_jan = jul * exp((0.05 + 0.03) * 0.5)
print("Full-carry January price from July:", f"{carry_jan:.3f}")
print("Storer gain with ample capacity:", f"{jan - carry_jan:.3f}")

# When the model fails: a warm January.
warm = 2.60
print("Warm-January forecast error:", f"{warm - jan:.3f}")
print("Error in residual standard deviations:", f"{(warm - jan) / s:.1f}")
print("Error in forecast standard errors:", f"{(warm - jan) / (s * sqrt(1 + 3 / n)):.1f}")""",
        "expected": None,
        "task": "Another fictional price series has n = 24 monthly observations covering two full years, with t = 1 in January. Its sums are Σy = 61.2, Σy·cos(ω(t−1)) = 4.8 and Σy·sin(ω(t−1)) = 3.6, where ω = 2π/12, and the residual sum of squares of the one-harmonic fit is 0.0546. (a) Compute the level, the two harmonic coefficients and the amplitude. (b) Compute the residual standard deviation and the standard errors of the level and of each harmonic coefficient. (c) Compute the January forecast, the standard error of the fitted January value, the standard error of a forecast of next January's price, and the fitted-value standard error a monthly-dummy model would give at the same s. (d) A mild January prints 2.10; compute the forecast error in price units, in residual standard deviations and in forecast standard errors. (e) The January futures trades at your forecast in July, when the fitted July value applies; with r = 5% and storage at 3% a year, compute the full-carry January price from July and explain what the gap says about storage and about buying the futures.",
        "solution": "(a) â = 61.2/24 = 2.55, b̂1 = 2 × 4.8/24 = 0.40 and ĉ1 = 2 × 3.6/24 = 0.30; the amplitude is √(0.16 + 0.09) = 0.50. (b) s = √(0.0546/21) = 0.0510; se(â) = 0.0510/√24 = 0.0104 and se(b̂1) = se(ĉ1) = 0.0510/√12 = 0.0147. (c) The January forecast is â + b̂1 = 2.95. The fitted January value has standard error s√(3/24) = 0.0180, and a forecast of next January's price has standard error s√(1 + 3/24) = 0.0541, three times larger because it includes that month's disturbance. A dummy model's January mean of two observations would have a fitted-value standard error of s/√2 = 0.0361 at the same s, twice the harmonic's. (d) The error is 2.10 − 2.95 = −0.85, larger than the amplitude of 0.50, about 17 residual standard deviations and 16 forecast standard errors: the sample's residuals contain no weather shock of that size. (e) The fitted July value is â − b̂1 = 2.15, so full carry to January is 2.15 × e^{0.08 × 0.5} = 2.238, while the seasonal says 2.95. With ample storage, storers would buy in July and sell January futures until the gap closed, so a seasonal this large implies limited storage. Buying the January futures at 2.95 has an expected gain of zero, because the futures price already contains the forecast; the position carries the full weather risk of part (d).",
        "questions": [
            ('A monthly series covers two full years (n = 24) with t = 1 in January and ω = 2π/12. Its sums are Σy·cos(ω(t−1)) = 9.6 and Σy·sin(ω(t−1)) = 2.4. What is the amplitude of the one-harmonic seasonal?', '0.82', '1.00', '0.41', 'Orthogonality gives b̂ = (2/24) × 9.6 = 0.80 and ĉ = (2/24) × 2.4 = 0.20, so A = √(0.64 + 0.04) = 0.82. The figure 1.00 adds the coefficients instead of combining them in quadrature. The figure 0.41 divides the sums by n instead of n/2, forgetting that Σcos² = n/2.'),
            ('With 24 months of data, why does one annual harmonic give a more precise January estimate than twelve monthly dummies?', 'Each dummy rests on two observations, while the harmonic pools all 24 months', 'Dummies cannot represent a seasonal peak that falls between two calendar months', 'Dummies force the seasonal pattern to be symmetric around its annual mean level', "A dummy's January value is the mean of two Januaries, with standard error σ/√2 = 0.707σ, while the one-harmonic fit uses all 24 observations and has standard error σ√(3/24) = 0.354σ. Dummies are the most flexible seasonal model and can represent any monthly pattern, peaked or asymmetric; their cost is variance, not a restriction on shape."),
            ("In July, spot gas is 2.40, storing it until January would cost 0.10 but storage capacity is fully booked, and the January futures trades at 3.60, exactly the seasonal model's forecast of January spot. Assuming no risk premium, what is the expected gain from buying the January futures in July and holding it to expiry?", '0.00', '1.20', '1.10', 'The futures price already equals the expected January price, so the expected gain is 3.60 − 3.60 = 0.00. The figure 1.20 is the spot seasonal rise from July to January, which a futures buyer does not earn because the rise is in the price. The figure 1.10 is 3.60 − 2.40 − 0.10, what a storer with capacity could lock in by buying spot and selling the futures; a futures buyer earns nothing of it.'),
            ("A storable product's spot price is expected to rise from 2.00 now to 3.00 in six months. Storage is plentiful at 3% a year and financing costs 5%, both continuous. What does the theory of storage imply?", 'Storers would buy now and sell forward until the rise fell to carry, about 4% of spot', 'The expected rise is a risk premium that holders of long futures will earn on average', 'The rise is consistent with ample storage because seasonal demand is predictable', "Full carry for six months is e^{0.08 × 0.5} − 1 = 4.08% of spot, about 0.08 at today's 2.00, so with plentiful storage anyone could buy now, store and sell forward far above carry; competition would raise spot and lower the forward until the expected rise fell to that carry cost. A risk premium cannot explain a gain a storer can lock in. Predictable demand is exactly what storage arbitrages away when capacity is ample."),
        ],
        "references": [
            ('Sørensen 2002 · Modeling seasonality in agricultural commodity futures', 'https://doi.org/10.1002/fut.10017'),
            ('Girma & Paulson 1998 · Seasonality in petroleum futures spreads', 'https://doi.org/10.1002/(SICI)1096-9934(199808)18:5%3C581::AID-FUT5%3E3.0.CO;2-1'),
        ],
        "terms": [
            ('Harmonic seasonal', 'A seasonal pattern written as sine and cosine terms at the annual frequency and its multiples. One harmonic gives a smooth cycle with an amplitude and a peak date.'),
            ('Seasonal dummies', "One indicator per calendar month. They fit any monthly pattern, but each month is estimated only from that month's observations."),
        ],
    },
    {
        "id": '41.6',
        "part": 2,
        "title": 'Mean-reverting commodity models: Schwartz one-factor and Gibson–Schwartz',
        "objective": 'Derive futures curves for the Schwartz one-factor and Gibson–Schwartz two-factor models from the lognormal moments, compare the futures volatility each implies by maturity, and quantify the risk a one-factor hedge leaves unseen.',
        "principle": r"""Lesson 30.5 solved the Vasicek model for interest rates: an Ornstein–Uhlenbeck process with its speed of mean reversion and half-life. Commodity prices have a supply-side reason to revert: high prices bring in new supply, and low prices shut it in. This lesson writes that reversion into the futures curve, first with one factor and then with a stochastic convenience yield, and shows the feature that separates the two models: how much risk each leaves in long-dated contracts.

**One factor.** Schwartz (1997) modelled the log spot price $X=\ln S$ as an Ornstein–Uhlenbeck process. Under the pricing measure,
$$dX=\kappa(\alpha^{*}-X)\,dt+\sigma\,dW,$$
where $\kappa$ is the speed, $\alpha^{*}$ the long-run log level under the pricing measure (it already contains the market price of risk) and $\sigma$ the volatility. As in Lesson 30.5, $X_T$ is normal with mean $e^{-\kappa T}X_0+(1-e^{-\kappa T})\alpha^{*}$ and variance $\sigma^2(1-e^{-2\kappa T})/(2\kappa)$.

*Derivation.* The futures price is the pricing-measure expectation of $S_T=e^{X_T}$, and for a normal variable $E[e^{X}]=\exp(\text{mean}+\tfrac12\text{variance})$. Hence
$$F(T)=\exp\Big(e^{-\kappa T}\ln S+(1-e^{-\kappa T})\alpha^{*}+\frac{\sigma^2}{4\kappa}\big(1-e^{-2\kappa T}\big)\Big).$$
Short contracts follow spot, and long contracts converge to $\exp\big(\alpha^{*}+\sigma^2/(4\kappa)\big)$ whatever spot does. A spot shock moves $\ln F(T)$ with weight $e^{-\kappa T}$, so a contract of maturity $T$ has volatility $\sigma e^{-\kappa T}$: volatility rises as expiry approaches, the pattern that Lesson 41.7 calls the Samuelson hypothesis.

**Two factors.** Gibson and Schwartz (1990) made the net convenience yield $\delta$ a second, mean-reverting factor. It is the convenience yield net of storage, so in Lesson 41.1's notation $\delta=y-u$. Under the pricing measure,
$$\frac{dS}{S}=(r-\delta)\,dt+\sigma_1\,dW_1,\qquad d\delta=\kappa(\hat\alpha-\delta)\,dt+\sigma_2\,dW_2,\qquad dW_1\,dW_2=\rho\,dt,$$
where $\hat\alpha=\alpha-\lambda/\kappa$ is the long-run convenience yield adjusted by the market price $\lambda$ of convenience-yield risk. The spot equation has no reversion term; only $\delta$ reverts, and with $\rho>0$ part of each spot move reverses through $\delta$. A spot shock brings an expected convenience-yield shock of $\rho\sigma_2/\sigma_1$ times its size, which lowers the log price by $\kappa^{-1}$ times that as it decays, so the permanent share of a spot move is $\big(1-\rho\sigma_2/(\kappa\sigma_1)\big)$.

*Derivation, by the same route.* Integrating the second equation gives $\int_0^T\delta\,dt=\hat\alpha T+(\delta_0-\hat\alpha)B(T)+\sigma_2\int_0^T B(T-s)\,dW_2(s)$ with $B(\tau)=(1-e^{-\kappa\tau})/\kappa$. So $\ln S_T$ is normal with mean $\ln S_0+(r-\tfrac12\sigma_1^2-\hat\alpha)T-(\delta_0-\hat\alpha)B(T)$ and variance $\sigma_1^2T+\sigma_2^2\int_0^T B^2-2\rho\sigma_1\sigma_2\int_0^T B$. The integrals are $\int_0^T B=(T-B)/\kappa$ and $\int_0^T B^2=\big[T-2B+(1-e^{-2\kappa T})/(2\kappa)\big]/\kappa^2$. Exponentiating the mean plus half the variance gives the closed form presented in Schwartz (1997), $F=S\exp\big(-\delta B(T)+A(T)\big)$, where
$$A(T)=\Big(r-\hat\alpha+\frac{\sigma_2^2}{2\kappa^2}-\frac{\sigma_1\sigma_2\rho}{\kappa}\Big)T+\frac{\sigma_2^2\big(1-e^{-2\kappa T}\big)}{4\kappa^3}+\Big(\hat\alpha\kappa+\sigma_1\sigma_2\rho-\frac{\sigma_2^2}{\kappa}\Big)\frac{1-e^{-\kappa T}}{\kappa^2}.$$
The log futures price loads $\sigma_1$ on the spot shock and $-\sigma_2B(T)$ on the convenience-yield shock, so
$$\sigma_F(T)^2=\sigma_1^2+\sigma_2^2B(T)^2-2\rho\sigma_1\sigma_2B(T).$$
As $T$ grows, $B(T)\to 1/\kappa$ and the volatility settles at a positive limit. With $\rho>0$ a convenience-yield shock partly offsets a spot shock, and the volatility is lowest, at $\sigma_1\sqrt{1-\rho^2}$, where $B(T)=\rho\sigma_1/\sigma_2$, provided that value is below $\kappa^{-1}$.

**Interpretation and estimation.** Schwartz and Smith (2000) wrote the log price as a short-term deviation that reverts to zero plus a long-term level that follows a random walk with drift, and showed that this model is equivalent to Gibson–Schwartz with easier-to-read factors. The factors are not observed. Schwartz (1997) estimated them from futures prices with the Kalman filter of Lesson 3.38, treating each futures price as a noisy observation of the closed form.

**Evidence.** Theoretical model with illustrative parameters; nothing in this lesson is calibrated to a market.""",
        "case": r"""Cedar Capital's desk compares the two models on its fictional crude, Cedar blend (CDR), at a spot price of $S=80$. The parameters are illustrative.

**Step 1: one factor.** With $\kappa=1.2$, $\alpha^{*}=\ln 75$ and $\sigma=35\%$, the formula gives $F=79.58$ at three months, 78.27 at one year and 77.07 at three years. The curve falls toward its limit of 76.94, and a deviation from the long-run level has a half-life of $\ln 2/\kappa=0.58$ years.

**Step 2: two factors.** Take $\delta_0=0.01$, the CDR convenience yield of 4% minus storage of 3%, with $\kappa=1.5$, $\hat\alpha=0.06$, $\sigma_1=35\%$, $\sigma_2=40\%$, $\rho=0.6$ and $r=5\%$. The closed form gives $F=80.47$, 79.91 and 75.61 at the same maturities. With $\delta$ frozen at 0.01, the carry formula of Lesson 41.1 would give 80.80, 83.26 and 90.20. The expected rise of $\delta$ toward 6% bends the curve down: beyond a few years, $\ln F$ falls by 3.04% a year, the coefficient of $T$ in $A(T)$.

**Step 3: the moments check.** At three years $B=0.6593$ and $A=-0.0499$. The same price comes from the derivation: $\ln S_3$ has mean 4.2012 and variance 0.2486 under the pricing measure, and $\exp(4.2012+0.2486/2)=75.61$.

**Step 4: futures volatility by maturity.**
- One factor, $\sigma e^{-\kappa T}$: 25.93% at three months, 10.54% at one year and 0.96% at three years.
- Two factors: 30.73%, 28.00% and 28.51%. The minimum, $\sigma_1\sqrt{1-\rho^2}=28.00\%$, falls near one year, and the limit for very long maturities is 28.57%. At these inputs the permanent share of a spot move is $\big(1-\rho\sigma_2/(\kappa\sigma_1)\big)=54\%$.

The two models price the three-year contract within 2% of each other, at 77.07 and 75.61. They disagree about its risk by a factor of about 30.""",
        "workflow": r"""**Tools.** A single day's curve can be fitted for the state and the drift parameters with `scipy.optimize.least_squares`, holding the volatilities fixed:

```python
import numpy as np
from scipy.optimize import least_squares

def gs_futures(S, delta, T, kappa, alpha_hat, s1, s2, rho, r):
    B = (1 - np.exp(-kappa * T)) / kappa
    A = ((r - alpha_hat + 0.5 * s2**2 / kappa**2 - s1 * s2 * rho / kappa) * T
         + 0.25 * s2**2 * (1 - np.exp(-2 * kappa * T)) / kappa**3
         + (alpha_hat * kappa + s1 * s2 * rho - s2**2 / kappa) * (1 - np.exp(-kappa * T)) / kappa**2)
    return S * np.exp(-delta * B + A)

T = np.array([0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0])
quotes = gs_futures(80.0, 0.01, T, 1.5, 0.06, 0.35, 0.40, 0.6, 0.05)   # synthetic, noise-free

def resid(p):
    delta, kappa, alpha_hat = p
    return np.log(gs_futures(80.0, delta, T, kappa, alpha_hat, 0.35, 0.40, 0.6, 0.05)) - np.log(quotes)

fit = least_squares(resid, x0=[0.02, 2.0, 0.05], method="lm", xtol=1e-15, ftol=1e-15, gtol=1e-15)
print(fit.x)                                    # [0.01, 1.5, 0.06]
```

Started from `x0=[0.0, 1.0, 0.03]` instead, the same fit (SciPy 1.18) stops at $\kappa=1.26$ and $\hat\alpha=0.064$, within 0.4 basis points of every quote. One day's curve barely identifies the speed. In practice the models are estimated on a panel of curves over time by maximum likelihood with the Kalman filter, for example as a custom state-space model on `statsmodels.tsa.statespace.mlemodel.MLEModel`, and the volatility parameters are checked against option-implied volatilities.

**Diagnostics.**
- Fit errors by maturity, in log price, against the bid–ask spread of each contract.
- Parameter stability across estimation windows; a speed that halves between windows is not a structural constant.
- The model's futures volatility by maturity against realized and option-implied volatility of each contract.
- $\hat\alpha$ and $\alpha^{*}$ are pricing-measure quantities. They contain risk premiums and are not forecasts of where spot will go.

**Failure modes.**
- Hedging long-dated exposure with a one-factor model whose long-dated volatility is close to zero by construction.
- Extrapolating the curve far beyond the longest liquid contract.
- Treating the filtered convenience yield as an observed series.

**When the model fails.** The one-factor model forces the volatility of a contract to $\sigma e^{-\kappa T}$: 25.93% at three months, 10.54% at one year and 0.96% at three years. With these inputs the two-factor model keeps 28.51% at three years. Suppose the desk holds a three-year exposure of 1 million barrels and decides not to hedge it, because the one-factor model says it is almost riskless. Its one-day 95% value at risk, $z\,\sigma_F\,F\,N/\sqrt{252}$ with $z=1.6448536$, is USD 76,373 under the one-factor model and USD 2,233,521 under the two-factor model, 29 times larger. Nothing in the two price curves warns about this: the two parameter sets give three-year prices within 2% of each other and one-year prices within 2.1%. The risk lives in an assumption, that every shock to spot is temporary, which the curve alone cannot test.

**What to report.** The model and its parameters with estimation window and method, fit errors by maturity, the implied futures volatility by maturity against market evidence, and the hedge and value at risk under each candidate model.""",
        "formula": 'F_{1}(T)=\\exp\\Big(e^{-\\kappa T}\\ln S+(1-e^{-\\kappa T})\\alpha^{*}+\\tfrac{\\sigma^2}{4\\kappa}(1-e^{-2\\kappa T})\\Big),\\qquad F_{2}(T)=S\\,e^{-\\delta B(T)+A(T)},\\qquad \\sigma_F^2=\\sigma_1^2+\\sigma_2^2B^2-2\\rho\\sigma_1\\sigma_2B',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

S = 80.0

# One factor (Schwartz 1997, model 1), pricing-measure parameters.
k1 = 1.2
astar = log(75.0)
sig = 0.35

def one_factor(T):
    m = exp(-k1 * T) * log(S) + (1 - exp(-k1 * T)) * astar + sig * sig * (1 - exp(-2 * k1 * T)) / (4 * k1)
    return exp(m)

print("One-factor futures 3m:", f"{one_factor(0.25):.2f}")
print("One-factor futures 1y:", f"{one_factor(1.0):.2f}")
print("One-factor futures 3y:", f"{one_factor(3.0):.2f}")
print("One-factor long-run limit:", f"{exp(astar + sig * sig / (4 * k1)):.2f}")
print("Half-life in years:", f"{log(2) / k1:.2f}")

# Two factors (Gibson-Schwartz; closed form from Schwartz 1997, model 2).
d0 = 0.01
k = 1.5
ah = 0.06
s1 = 0.35
s2 = 0.40
rho = 0.6
r = 0.05

def B(T):
    return (1 - exp(-k * T)) / k

def A(T):
    term1 = (r - ah + 0.5 * s2 * s2 / (k * k) - s1 * s2 * rho / k) * T
    term2 = 0.25 * s2 * s2 * (1 - exp(-2 * k * T)) / (k * k * k)
    term3 = (ah * k + s1 * s2 * rho - s2 * s2 / k) * (1 - exp(-k * T)) / (k * k)
    return term1 + term2 + term3

def two_factor(T):
    return S * exp(-d0 * B(T) + A(T))

print("Two-factor futures 3m:", f"{two_factor(0.25):.2f}")
print("Two-factor futures 1y:", f"{two_factor(1.0):.2f}")
print("Two-factor futures 3y:", f"{two_factor(3.0):.2f}")
print("Carry with frozen delta 3m:", f"{S * exp((r - d0) * 0.25):.2f}")
print("Carry with frozen delta 1y:", f"{S * exp((r - d0) * 1.0):.2f}")
print("Carry with frozen delta 3y:", f"{S * exp((r - d0) * 3.0):.2f}")
print("Long-run decline of ln F per year percent:", f"{-(r - ah + 0.5 * s2 * s2 / (k * k) - s1 * s2 * rho / k) * 100:.2f}")

# Moments check at three years.
T = 3.0
b3 = B(T)
mean = log(S) + (r - 0.5 * s1 * s1 - ah) * T - (d0 - ah) * b3
intB = (T - b3) / k
intB2 = (T - 2 * b3 + (1 - exp(-2 * k * T)) / (2 * k)) / (k * k)
var = s1 * s1 * T + s2 * s2 * intB2 - 2 * rho * s1 * s2 * intB
print("B at 3y:", f"{b3:.4f}")
print("A at 3y:", f"{A(T):.4f}")
print("Mean of ln S at 3y:", f"{mean:.4f}")
print("Variance of ln S at 3y:", f"{var:.4f}")
print("Futures 3y from moments:", f"{exp(mean + 0.5 * var):.2f}")

# Futures volatility by maturity.
def vol_two(T):
    bb = B(T)
    return sqrt(s1 * s1 + s2 * s2 * bb * bb - 2 * rho * s1 * s2 * bb)

print("One-factor volatility 3m percent:", f"{sig * exp(-k1 * 0.25) * 100:.2f}")
print("One-factor volatility 1y percent:", f"{sig * exp(-k1 * 1.0) * 100:.2f}")
print("One-factor volatility 3y percent:", f"{sig * exp(-k1 * 3.0) * 100:.2f}")
print("Two-factor volatility 3m percent:", f"{vol_two(0.25) * 100:.2f}")
print("Two-factor volatility 1y percent:", f"{vol_two(1.0) * 100:.2f}")
print("Two-factor volatility 3y percent:", f"{vol_two(3.0) * 100:.2f}")
print("Two-factor minimum volatility percent:", f"{s1 * sqrt(1 - rho * rho) * 100:.2f}")
print("Two-factor long-maturity limit percent:", f"{sqrt(s1 * s1 + s2 * s2 / (k * k) - 2 * rho * s1 * s2 / k) * 100:.2f}")
print("Ratio of three-year volatilities:", f"{vol_two(3.0) / (sig * exp(-k1 * 3.0)):.1f}")
print("Three-year price gap between models percent:", f"{(one_factor(3.0) / two_factor(3.0) - 1) * 100:.2f}")
print("One-year price gap between models percent:", f"{(two_factor(1.0) / one_factor(1.0) - 1) * 100:.2f}")
print("Permanent share of a spot move percent:", f"{(1 - rho * s2 / (k * s1)) * 100:.0f}")

# When the model fails: one-day 95 percent VaR on a 3-year exposure of 1 million barrels.
z95 = 1.6448536
barrels = 1000000.0
var1 = z95 * sig * exp(-k1 * 3.0) * one_factor(3.0) * barrels / sqrt(252)
var2 = z95 * vol_two(3.0) * two_factor(3.0) * barrels / sqrt(252)
print("95 percent normal quantile used:", f"{z95:.7f}")
print("One-day 95 percent VaR, one factor (USD):", f"{var1:.0f}")
print("One-day 95 percent VaR, two factors (USD):", f"{var2:.0f}")
print("Ratio of VaRs:", f"{var2 / var1:.0f}")""",
        "expected": None,
        "task": 'Spot is 80. (a) For the one-factor model with κ = 0.9, α* = ln 70 and σ = 30%, compute the futures prices and futures volatilities at 0.5, 2 and 5 years. (b) For the two-factor model with δ0 = 0.02, κ = 1.2, α̂ = 0.05, σ1 = 30%, σ2 = 35%, ρ = 0.5 and r = 4%, compute the same quantities. (c) A desk holds a five-year exposure of 500,000 barrels. Compute its one-day 95% value at risk (z = 1.6448536, 252 days) under each model. (d) Suppose both models had been fitted to the same quoted strip with small pricing errors. Explain why such a fit could not tell you which value at risk to believe, and what evidence could.',
        "solution": '(a) One factor: F = 77.36, 73.32 and 71.88 at 0.5, 2 and 5 years, with volatilities σe^{−κT} = 19.13%, 4.96% and 0.33%. (b) Two factors: F = 80.20, 78.93 and 76.27, with volatilities 26.05%, 28.42% and 29.56%; the volatility stays near its long-maturity limit instead of vanishing. (c) VaR = 1.6448536 × σ_F × F × 500,000/√252: about USD 12,411 under the one-factor model (0.33% × 71.88) and USD 1,167,919 under the two-factor model (29.56% × 76.27), roughly 94 times larger. (d) A futures curve is a set of pricing-measure expectations, and both models can produce nearly the same expectations while assuming different dynamics: in the one-factor model every spot shock decays, while in the two-factor model the spot equation has no reversion term, so part of every spot shock is permanent. The curve on one day says nothing about how it moves. The evidence is in the time series and in options: the realized volatility of long-dated contracts and how it varies with maturity, the option-implied volatility term structure, and a Kalman-filter estimation on a panel of curves that tests whether long-dated prices move with spot.',
        "questions": [
            ('In the Schwartz one-factor model with σ = 40% and κ = 0.8, what is the volatility of a futures contract with two years to expiry?', '8.08%', '19.95%', '40.00%', 'A spot shock moves ln F(T) with weight e^{−κT}, so σ_F = 0.40 × e^{−1.6} = 0.40 × 0.2019 = 8.08%. The figure 19.95% uses the average weight (1 − e^{−κT})/(κT) = 0.4988, which belongs to a different quantity. The figure 40.00% ignores mean reversion; it would be right only for a contract about to expire.'),
            ('In the Gibson–Schwartz model, how does the market price of convenience-yield risk λ enter the futures pricing formula?', 'It shifts the long-run convenience yield used for pricing from α to α − λ/κ', 'It adds λ/κ to the spot volatility σ1 used when pricing every futures contract', 'It changes the speed of mean reversion κ under the pricing measure into κ − λ', "Under the pricing measure the convenience-yield drift is κ(α − δ) − λ = κ(α − λ/κ − δ), so λ only replaces α with α̂ = α − λ/κ. Volatilities are the same under both measures, so σ1 is unchanged. A constant market price of risk shifts the drift's level, not its slope in δ, so κ is unchanged."),
            ('In the Schwartz one-factor model, spot is 50, α* = ln 45, κ = 2, σ = 30%, and the maturity is one year. What is the futures price?', '46.15', '45.65', '45.68', 'ln F = e^{−2} ln 50 + (1 − e^{−2}) ln 45 + 0.09 × (1 − e^{−4})/8 = 0.5294 + 3.2915 + 0.0110 = 3.8320, so F = 46.15. The figure 45.65 drops the variance term σ²(1 − e^{−2κT})/(4κ), which comes from E[e^X] = exp(mean + variance/2). The figure 45.68 reverts the price level rather than its log, 45 + 5e^{−2}, which is not the model.'),
            ('With ρ > 0, why does the Gibson–Schwartz model keep long-dated futures volatility high when the one-factor model drives it toward zero?', 'Its spot equation has no reversion term, so part of every shock never decays', 'Its convenience yield follows a random walk, so convenience-yield shocks never decay', "Positive correlation adds the two factors' variances together at long maturities", 'In Gibson–Schwartz the spot equation has no reversion term. The convenience yield reverts, and with ρ > 0 it reverses part of each spot move, leaving a permanent share of 1 − ρσ2/(κσ1). Its loading −σ2B(T) saturates at −σ2/κ, so σ_F² tends to σ1² + σ2²/κ² − 2ρσ1σ2/κ, a positive limit. The convenience yield mean-reverts; it does not follow a random walk. Positive correlation subtracts the covariance term 2ρσ1σ2B rather than adding variance, so it lowers futures volatility.'),
        ],
        "references": [
            ('Gibson & Schwartz 1990 · Stochastic convenience yield and the pricing of oil contingent claims', 'https://doi.org/10.1111/j.1540-6261.1990.tb05114.x'),
            ('Schwartz 1997 · The stochastic behavior of commodity prices: implications for valuation and hedging', 'https://doi.org/10.1111/j.1540-6261.1997.tb02721.x'),
            ('Schwartz & Smith 2000 · Short-term variations and long-term dynamics in commodity prices', 'https://doi.org/10.1287/mnsc.46.7.893.12034'),
        ],
        "terms": [
            ('Stochastic convenience yield', 'A convenience yield modelled as a random, mean-reverting factor rather than a constant; in the Gibson–Schwartz model it is the second state variable next to spot.'),
            ('Futures volatility term structure', 'How the volatility of futures returns varies with time to expiry. In the one-factor model near contracts are more volatile than distant ones; with a stochastic convenience yield the volatility can fall and then rise with maturity.'),
            ('Market price of risk', "The adjustment that turns a factor's real-world drift into its pricing-measure drift. In these models it shifts the long-run level used for pricing."),
        ],
    },
    {
        "id": '41.7',
        "part": 2,
        "title": 'Commodity options with Black-76, and negative prices',
        "objective": 'Price commodity futures options with Black-76 and Bachelier, derive the Bachelier formula, convert between lognormal and normal volatility, and explain what each model can and cannot represent when prices approach or cross zero.',
        "principle": r"""Lesson 28.7 applied Black-76 to options on forward interest rates, introduced the Bachelier model with its normal volatility, and noted that Black cannot price at zero or negative rates. This lesson derives the Bachelier price and covers what is specific to commodities: volatility that depends on time to expiry, and futures prices that can reach zero or go below it, where Black-76 has no answer.

**Black-76 on a futures price.** Black (1976) priced options on futures by treating the futures price as a driftless lognormal variable under the pricing measure, since a futures position costs nothing to enter:
$$C=e^{-rT}\big[F\,N(d_1)-K\,N(d_2)\big],\qquad d_{1,2}=\frac{\ln(F/K)\pm\tfrac12\sigma^2T}{\sigma\sqrt T}.$$
Four conventions matter. The discount factor runs to the option's payment date, taken here as $T$. The volatility $\sigma$ is lognormal, a fraction of the price per square-root year. A commodity option can expire before its underlying futures contract stops trading, so check both dates. And the formulas are for European exercise; listed options on futures can be American-style, for which they are approximations and put–call parity gives only bounds.

**Volatility and time to expiry.** In the one-factor model of Lesson 41.6, a contract with time to expiry $\tau$ has volatility $\sigma e^{-\kappa\tau}$, so near contracts move more than distant ones. This pattern is known as the Samuelson hypothesis. An option on a contract close to expiry then needs a higher volatility than an option on a distant contract, and one volatility for all expiries misprices both. Bessembinder, Coughenour, Seguin and Smoller (1996) found that support for the hypothesis varies by market and is strongest where spot prices mean-revert. In practice every expiry gets its own implied volatility.

**Where Black-76 stops.** The formula needs $F>0$ and $K\ge 0$, because $\ln(F/K)$ must exist; $K=0$ is a limit, where the put is worth zero and the call $e^{-rT}F$. As $F\to 0$ at a fixed $\sigma$, the dollar volatility $F\sigma$ vanishes, so the model cannot describe a price near zero that still moves by dollars a day. Zero and negative prices are not unlikely states in this model; they do not exist in it.

**Derivation: the Bachelier price.** Let the futures price follow an arithmetic Brownian motion under the pricing measure, $F_T=F+\sigma_N W_T$, with $\sigma_N$ in USD per barrel per square-root year. Write $s=\sigma_N\sqrt T$ and let $z$ be standard normal. Then
$$C=e^{-rT}\int_{-\infty}^{\infty}\big(F-K+s\,z\big)^{+}\varphi(z)\,dz=e^{-rT}\Big[(F-K)\,\Phi(d)+s\,\varphi(d)\Big],\qquad d=\frac{F-K}{s},$$
because the integrand is positive only for $z>-d$ and $\int_{-d}^{\infty}z\,\varphi(z)\,dz=\varphi(d)$. For European options, put–call parity, $C-P=e^{-rT}(F-K)$, holds for either sign of $F$ and $K$. At the money, Black's price is $e^{-rT}F\big(2N(\tfrac12\sigma\sqrt T)-1\big)$, proportional to $F$ and close to $e^{-rT}F\sigma\sqrt T\,\varphi(0)$ when $\sigma\sqrt T$ is small, while Bachelier's is $e^{-rT}\sigma_N\sqrt T\,\varphi(0)$, which does not depend on $F$. The two agree near the money when $\sigma_N\approx F\sigma$, the at-the-money case of Lesson 28.7's rule $\sigma_N\approx\sigma\sqrt{FK}$. Choi, Kwak, Tee and Wang (2022) collect the Bachelier formulas, Greeks and volatility conversions for readers who know Black–Scholes.

**What a normal model does not give you.** Bachelier assigns positive probability to negative prices and prices options there. It has no storage, no delivery and no economic reason for a price to fall below zero. The probability it puts on negative prices is a by-product of the volatility input, not a forecast.

**Evidence.** Theoretical model: Cedar's option prices are computed from assumed inputs. The 20 April 2020 settlement in the failure analysis is historical, from an interim CFTC staff report.""",
        "case": r"""Cedar Capital's options desk prices three-month European options on its fictional crude futures, with $r=5\%$, so the discount factor is $e^{-0.0125}=0.98758$.

**Step 1: at the money.** Take $F=K=20$ and $T=0.25$. Black-76 with $\sigma=60\%$ has $d_1=0.15$ and $d_2=-0.15$, and the call is worth 2.355. Bachelier with $\sigma_N=12$ USD per barrel per square-root year has $s=\sigma_N\sqrt T=6$ and $d=0$, so the call is $e^{-rT}\times 6\times\varphi(0)=2.364$. At the money the put equals the call in both models. The prices nearly agree because $F\sigma=20\times 0.60=12=\sigma_N$. The Black call's delta is $e^{-rT}N(d_1)=0.5527$.

**Step 2: a negative futures price.** Now take $F=-5$ and $K=0$. Black-76 is undefined, because $\ln(F/K)$ does not exist. Bachelier gives $d=-5/6=-0.8333$, a call worth
$$e^{-rT}\big[(-5)\,\Phi(-0.8333)+6\,\varphi(-0.8333)\big]=0.671,$$
and a put worth 5.609. The call still has value: there is a chance the futures price ends above zero. Parity checks out: $C-P=-4.938$, which equals $e^{-rT}(F-K)=0.98758\times(-5)$. The call's delta is $e^{-rT}\Phi(d)=0.1998$.

**Step 3: how likely is a negative price?** Under Black-76, never. Under Bachelier, starting from $F=20$ with $s=6$, the pricing-measure probability that the futures price ends below zero is $\Phi(-20/6)=0.04\%$. That number comes from the volatility input alone. The model contains no storage, so it cannot say whether full tanks make negative prices more likely.""",
        "workflow": r"""**Tools.** QuantLib has both formulas, with the standard deviation $\sigma\sqrt T$ and the discount factor as inputs; the recipe reproduces Steps 1 and 2 (QuantLib 1.44):

```python
import numpy as np
import QuantLib as ql

T, r = 0.25, 0.05
disc = np.exp(-r * T)
black_atm = ql.blackFormula(ql.Option.Call, 20.0, 20.0, 0.60 * np.sqrt(T), disc)          # 2.355
bach_atm = ql.bachelierBlackFormula(ql.Option.Call, 20.0, 20.0, 12.0 * np.sqrt(T), disc)  # 2.364
bach_call = ql.bachelierBlackFormula(ql.Option.Call, 0.0, -5.0, 12.0 * np.sqrt(T), disc)  # 0.671
bach_put = ql.bachelierBlackFormula(ql.Option.Put, 0.0, -5.0, 12.0 * np.sqrt(T), disc)    # 5.609
sigma_n = ql.bachelierBlackFormulaImpliedVol(ql.Option.Call, 20.0, 20.0, T, black_atm, disc)  # 11.96
try:
    ql.blackFormula(ql.Option.Call, 0.0, -5.0, 0.60 * np.sqrt(T), disc)
except RuntimeError as err:
    print("Black-76 rejects a negative forward:", err)
```

The argument order is option type, strike, forward, standard deviation, discount. `blackFormula` also takes a displacement, which gives a shifted lognormal model for prices above minus the shift; the shift is a modelling choice that has to be justified.

**Diagnostics.**
- Check the sign of $F$ and $K$ before calling a lognormal formula, and decide in advance which model takes over below a threshold.
- Fit implied volatility by expiry, not one number for the whole book; the Samuelson pattern makes front-month volatility higher.
- Convert volatilities near the money with $\sigma_N\approx F\sigma$, and recheck the conversion as $F$ moves. A fixed lognormal volatility implies a dollar volatility that shrinks with the price.
- Verify put–call parity for every European quote; it holds in both models and for any sign of the price, while American options satisfy only bounds.

**Failure modes.**
- Flooring prices at a small positive number to keep Black-76 running, which silently misprices puts.
- Reading Bachelier's probability of a negative price as a forecast.
- Marking options on the front contract with a volatility calibrated to deferred contracts.

**When the model fails.** Keep $\sigma_N=12$ and $\sigma=60\%$, and move to $F=K=1$, still at the money. Bachelier still gives 2.364, while Black gives 0.118, a gap of 20 times. Black's dollar volatility is now $F\sigma=0.60$, while Bachelier's is still 12; which one is right is not something either model can tell you. The CFTC staff interim report records that on 20 April 2020, its penultimate trading day, the May 2020 WTI futures contract opened the session at USD 17.73 a barrel, after closing at USD 18.27 on Friday 17 April, and settled at minus USD 37.63, while all other expirations settled at positive prices. Staff do not identify a root cause. Black-76 cannot represent that state at any volatility. Bachelier can price options in it, but from $F=20$ it assigns a negative price a probability of 0.04%, a number set by $F$, $\sigma_N$ and $T$ alone; the model has no storage mechanism that could raise it. Representing a state is not the same as predicting it.

**What to report.** The model used at each price level and the switching rule, implied volatility by expiry and its units, parity checks, and option values stressed at zero and negative futures prices.""",
        "formula": 'C_{\\text{Black}}=e^{-rT}\\big[F\\,N(d_1)-K\\,N(d_2)\\big],\\qquad C_{\\text{Bach}}=e^{-rT}\\Big[(F-K)\\,\\Phi(d)+\\sigma_N\\sqrt T\\,\\varphi(d)\\Big],\\quad d=\\frac{F-K}{\\sigma_N\\sqrt T},\\qquad C-P=e^{-rT}(F-K)',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt, pi

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def density(x):
    return exp(-0.5 * x * x) / sqrt(2 * pi)

def black_call(F, K, T, r, vol):
    d1 = (log(F / K) + 0.5 * vol * vol * T) / (vol * sqrt(T))
    d2 = d1 - vol * sqrt(T)
    return exp(-r * T) * (F * phi(d1) - K * phi(d2))

def bach_call(F, K, T, r, vol_n):
    s = vol_n * sqrt(T)
    d = (F - K) / s
    return exp(-r * T) * ((F - K) * phi(d) + s * density(d))

def bach_put(F, K, T, r, vol_n):
    s = vol_n * sqrt(T)
    d = (F - K) / s
    return exp(-r * T) * ((K - F) * phi(-d) + s * density(d))

T = 0.25
r = 0.05
print("Discount factor:", f"{exp(-r * T):.5f}")

# Step 1: at the money, F = K = 20.
print("Black d1 at the money:", f"{(0.5 * 0.36 * T) / (0.6 * sqrt(T)):.2f}")
print("Black call, F = K = 20:", f"{black_call(20.0, 20.0, T, r, 0.60):.3f}")
print("Bachelier call, F = K = 20:", f"{bach_call(20.0, 20.0, T, r, 12.0):.3f}")
print("Bachelier put, F = K = 20:", f"{bach_put(20.0, 20.0, T, r, 12.0):.3f}")
print("Dollar volatility F times sigma at F = 20:", f"{20.0 * 0.60:.1f}")
print("Black call delta at the money:", f"{exp(-r * T) * phi(0.15):.4f}")

# Step 2: F = -5, K = 0 (Black-76 undefined).
c_neg = bach_call(-5.0, 0.0, T, r, 12.0)
p_neg = bach_put(-5.0, 0.0, T, r, 12.0)
print("Bachelier d, F = -5:", f"{-5.0 / (12.0 * sqrt(T)):.4f}")
print("Bachelier call, F = -5, K = 0:", f"{c_neg:.3f}")
print("Bachelier put, F = -5, K = 0:", f"{p_neg:.3f}")
print("Call minus put:", f"{c_neg - p_neg:.3f}")
print("Discounted forward minus strike:", f"{exp(-r * T) * (-5.0):.3f}")
print("Bachelier call delta, F = -5:", f"{exp(-r * T) * phi(-5.0 / (12.0 * sqrt(T))):.4f}")

# Step 3: probability of a negative price from F = 20.
print("Bachelier probability of F below zero percent:", f"{phi(-20.0 / (12.0 * sqrt(T))) * 100:.2f}")

# When the model fails: F = K = 1 with the same volatility inputs.
b1 = black_call(1.0, 1.0, T, r, 0.60)
n1 = bach_call(1.0, 1.0, T, r, 12.0)
print("Black call, F = K = 1:", f"{b1:.3f}")
print("Bachelier call, F = K = 1:", f"{n1:.3f}")
print("Bachelier over Black at F = 1:", f"{n1 / b1:.1f}")
print("Dollar volatility F times sigma at F = 1:", f"{1.0 * 0.60:.2f}")""",
        "expected": None,
        "task": 'Use T = 0.5 years and r = 4% (continuous). (a) Price an at-the-money call with F = K = 25 under Black-76 with σ = 50% and under Bachelier with σN = 12.5 USD per unit per square-root year, and explain why they nearly agree. (b) With F = −3 and K = 2, price the Bachelier call and put and verify put–call parity. (c) Keep both volatilities and move to F = K = 2; compute both prices and their ratio. (d) Compute the Bachelier pricing-measure probability that the futures price ends below zero, starting from F = 25. Explain what this probability does and does not tell a risk manager.',
        "solution": "(a) The discount factor is e^{−0.02} = 0.98020. Black-76: d1 = 0.5 × 0.5 × √0.5 = 0.1768, call = 3.438. Bachelier: s = 12.5 × √0.5 = 8.839, d = 0, call = 0.98020 × 8.839 × 0.39894 = 3.456. They nearly agree because Fσ = 25 × 0.50 = 12.5 = σN, so both models give the same dollar volatility near the money. (b) Bachelier with d = (−3 − 2)/8.839 = −0.5657: call = 1.545 and put = 6.446. Parity: C − P = −4.901 = e^{−0.02} × (−3 − 2). Black-76 is undefined because F < 0. (c) At F = K = 2, Black gives 0.275 (proportional to F at the money), while Bachelier still gives 3.456, 12.6 times more: Black's dollar volatility has fallen to 2 × 0.50 = 1.0 while Bachelier's stays 12.5. (d) Φ(−25/8.839) = 0.23%. It is a pricing-measure probability implied by a constant normal volatility; it is not a forecast. It contains no information about storage, delivery or market structure, so it can understate or overstate the chance of a negative settlement, and a risk manager should stress nonpositive prices explicitly rather than rely on it.",
        "questions": [
            ('A futures trades at 30. Price a 3-month at-the-money call under Bachelier with σN = 9 USD per unit per square-root year and a zero interest rate.', '1.80', '0.90', '2.25', 'At the money d = 0, so C = σN√T × φ(0) = 9 × 0.5 × 0.3989 = 1.80. The figure 0.90 scales by T = 0.25 instead of √T. The figure 2.25 is σN√T/2, which replaces φ(0) = 0.3989 with one half.'),
            ('Why can the Black-76 formula not price an option when the futures price is negative?', 'It models the log of the futures price, which does not exist below zero', 'Its volatility input would have to turn negative to match a negative price', 'Put–call parity fails below zero, so no option price would be unique there', 'Black-76 assumes the futures price is lognormal, so its formula contains ln(F/K), which is undefined for F ≤ 0; the model has no such states at all. A volatility is a standard deviation and is never negative in either model. Put–call parity, C − P = e^{−rT}(F − K), is a no-arbitrage identity that holds for any sign of F.'),
            ('A futures trades at −2. Price a Bachelier put struck at 1, with σN = 8 USD per unit per square-root year, three months to expiry and a zero interest rate.', '3.52', '3.00', '0.52', 's = 8 × 0.5 = 4 and d = (−2 − 1)/4 = −0.75, so P = (K − F)Φ(0.75) + sφ(0.75) = 3 × 0.7734 + 4 × 0.3011 = 3.52. The figure 3.00 is the intrinsic value, which leaves out time value. The figure 0.52 is the call; parity confirms C = P + (F − K) = 3.52 − 3 = 0.52.'),
            ('At F = 40 a Black-76 model and a Bachelier model give the same price for an at-the-money option. Each model keeps its own volatility input while the futures price falls to 10, and the option is again at the money. How do the two prices now compare?', "Black's price is a quarter of Bachelier's", 'The two prices are still exactly equal', "Bachelier's price is a quarter of Black's", "At the money, Black's price e^{−rT}F(2N(σ√T/2) − 1) is proportional to F at a fixed σ, so it falls to a quarter of its old value, while Bachelier's e^{−rT}σN√Tφ(0) does not depend on F. Since the two started equal, Black's price is now a quarter of Bachelier's. They would stay equal only if the lognormal volatility rose fourfold to keep Fσ = σN."),
        ],
        "references": [
            ('Black 1976 · The pricing of commodity contracts', 'https://doi.org/10.1016/0304-405X(76)90024-6'),
            ("Choi, Kwak, Tee & Wang 2022 · A Black–Scholes user's guide to the Bachelier model", 'https://doi.org/10.1002/fut.22315'),
            ('Bessembinder, Coughenour, Seguin & Smoller 1996 · Is there a term structure of futures volatilities? Reevaluating the Samuelson hypothesis', 'https://doi.org/10.3905/jod.1996.407967'),
            ('CFTC staff 2020 · Interim staff report: trading in NYMEX WTI crude oil futures around April 20, 2020', 'https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download'),
        ],
        "terms": [
            ('Normal (Bachelier) volatility', 'The standard deviation of price changes in price units per square-root year, for example USD per barrel. Near the money it is roughly the lognormal volatility times the price.'),
            ('Samuelson hypothesis', 'The proposition that a futures contract becomes more volatile as its expiry approaches; mean reversion in spot prices produces it.'),
            ('Black-76', 'The lognormal option formula for forwards and futures. It requires a positive forward price and a nonnegative strike, with a zero strike as a limiting case.'),
        ],
    },
    {
        "id": '41.8',
        "part": 2,
        "title": 'Commodity index investing and the financialization debate',
        "objective": 'Build and decompose the return of a generic, labelled commodity index from its constituents, explain what a multi-day roll does, and show why regressions of returns on index flows can mislead without controlling for demand.',
        "principle": r"""Lesson 41.3 decomposed the return of one rolled futures position. A commodity index is a portfolio of such positions with published weights and a published roll schedule, and from the mid-2000s money tracking such indices grew large enough to start a debate: did index buying move commodity prices? This lesson builds a generic index, decomposes its return exactly, and then looks at why that debate is hard to settle with regressions.

**A generic index model.** The Cedar Commodity Index used here is fictional, and its rules are a generic construction, not the methodology of any real index. It holds constituents $i$ with target weights $w_i$, reset at the start of each period; each constituent is a front-month futures position, rolled into the next contract over five days; and the index is fully collateralized by bills. Over one period, constituent $i$ has a spot return $s_i$ and a futures return $R_i$. Define its roll component $b_i$ by $(1+s_i)(1+b_i)=1+R_i$: the futures price relative divided by the spot price relative, the simple-return version of the log identity of Lesson 41.3. Then the index excess return is $\sum_i w_iR_i$, and the total return adds the collateral return for the period.

**An exact decomposition.** Expanding the product,
$$\sum_i w_iR_i=\underbrace{\sum_i w_is_i}_{\text{spot}}+\underbrace{\sum_i w_ib_i}_{\text{roll}}+\underbrace{\sum_i w_is_ib_i}_{\text{cross}}.$$
The cross term is small but not zero, and it belongs to the constituents. A shortcut that multiplies index-level spot and roll figures, $(1+\sum w_is_i)(1+\sum w_ib_i)-1$, puts the wrong cross term in, so its total does not match the index.

**What a multi-day roll does.** On each roll day the index sells a slice of the front contract and buys the next one. Each exchange is at market prices and is worth zero. It converts front barrels into next-month barrels at the ratio $F_{\text{front}}/F_{\text{next}}$, so in contango the index ends up with fewer barrels. The average spread paid over the roll summarizes the prices of that conversion; it is not a cash cost charged on the roll date. Spreading the roll over several days makes the index less dependent on one day's spread, but a published schedule is public information that other traders can see in advance.

**The debate.** Tang and Xiong (2012) found that since the early 2000s the futures prices of non-energy commodities in the United States became increasingly correlated with oil, and that the rise was stronger for commodities included in major indices than for those left out, which they read as evidence of financialization. Irwin and Sanders (2012) and Hamilton and Wu (2015) tested whether the positions of index traders predict futures returns and found little evidence that they do. Cheng and Xiong (2014) set the bubble question aside, review how financial investors affect risk sharing and information discovery, and argue that financialization has substantially changed commodity markets through these channels.

**Derivation: why a flow regression can mislead.** Suppose returns depend on net index inflows $N$ and on a demand variable $D$, $R=\beta N+\gamma D+e$, with $e$ uncorrelated with both. An analyst who regresses $R$ on $N$ alone estimates
$$\operatorname{plim}\hat\beta_{\text{short}}=\beta+\gamma\,\frac{\operatorname{Cov}(N,D)}{\operatorname{Var}(N)}.$$
This is the omitted-variable bias of Lesson 3.12. Suppose investors buy when demand news is good, so that $\operatorname{Cov}(N,D)>0$; then a positive slope can appear even when $\beta=0$. Adding $D$ removes the bias only if $D$ is measured well. Otherwise you need variation in flows that is unrelated to demand, such as a mechanical rebalancing rule, used as an instrument in the manner of Lesson 3.24. Comovement alone does not show that flows move prices; the cited tests ask whether positions predict returns.

**Evidence.** Synthetic: the index constituents, roll prices and flow data are constructed. The findings of the debate are those reported in the cited studies.""",
        "case": r"""Cedar Capital's research desk builds the fictional Cedar Commodity Index from three constituents with target weights 0.5 (crude), 0.3 (a metal) and 0.2 (a grain). Over one stylized year, the constituents' spot returns are 6%, 2% and 2%, and their roll components are −10%, −4% and −9%: all three curves are in contango. Collateral earns 5.00% over the year.

**Step 1: constituent futures returns.** From $(1+s_i)(1+b_i)=1+R_i$: crude returns 1.06 × 0.90 − 1 = −4.60%, the metal −2.08% and the grain −7.18%.

**Step 2: the index and its exact decomposition.** The index excess return is 0.5 × (−4.60%) + 0.3 × (−2.08%) + 0.2 × (−7.18%) = −4.36%. It splits into spot +4.00%, roll −8.00% and a cross term of −0.36%, and the three parts add exactly to −4.36%.

**Step 3: total return.** The year is treated as a single period: weights and notional are set once at the start, and the futures result and collateral interest are credited at year end, so the simple parts add. With monthly resets you would compound as in Lesson 41.3. Adding collateral gives a total return of −4.36% + 5.00% = 0.64%. The index-level shortcut, $(1.04)(0.92)-1+0.05$, gives 0.68%. The 4 basis points of difference come from computing the cross term on index-level figures (−0.32%) instead of on the constituents (−0.36%).

**Step 4: a five-day roll.** The index rolls its crude position 20% a day. Front-month prices on the five days are 80, 80.5, 81, 81.5 and 82, and next-month prices 81, 81.4, 82.2, 82.3 and 83.2, so the daily spreads are 1.0, 0.9, 1.2, 0.8 and 1.2. The average spread is 1.02, against 1.00 had the whole position rolled on day 1 and 1.20 on day 5. In barrels, which is what the roll changes, 1,000 front-month barrels become 987.57 next-month barrels over five days, 987.65 if rolled on day 1 and 985.58 if rolled on day 5. No cash was paid; the index kept its value and holds fewer barrels.""",
        "workflow": r"""**Tools.** Build an index from contract-level returns with pandas, as in Lesson 41.3, and keep the spot, roll and cross terms per constituent. To test a flow hypothesis, run the regression with and without the demand control in statsmodels; the recipe uses the synthetic data of the failure analysis below:

```python
import numpy as np
import statsmodels.api as sm

D = np.array([-2, -2, -1, -1, 1, 1, 2, 2], dtype=float)       # demand news
u = np.array([0.5, -0.5] * 4)                                 # flow noise
e = np.array([0.3, 0.3, -0.3, -0.3, -0.3, -0.3, 0.3, 0.3])    # return noise
inflow = D + u
ret = 2.0 * D + e                                             # flows have no effect

short = sm.OLS(ret, sm.add_constant(inflow)).fit()
long = sm.OLS(ret, sm.add_constant(np.column_stack([inflow, D]))).fit()
print(short.params[1])      # 1.818: the flow slope without the control
print(np.round(long.params[1:], 6) + 0.0)   # [0. 2.]: no flow effect once demand is in
```

**Diagnostics.**
- Check that constituent returns, weights and collateral reproduce the published index level to rounding before attributing anything.
- Report the cross term separately; do not fold it silently into spot or roll.
- Measure roll effects in barrels as well as in average spread, since the spread is in price units and the price level moves during the roll.
- In flow studies, ask what else moves both flows and prices: demand news, the dollar, risk appetite. Then test with lagged flows, controls and, if available, an instrument.

**Failure modes.**
- Attributing an index's return to "roll yield" without the cross term or the collateral.
- Treating a published roll schedule as costless because no cash changes hands.
- Reading a strong correlation between flows and returns as a price impact.
- Describing a real index's rules from memory; use its own methodology document.

**When the model fails.** Correlation is not causation, and the synthetic data above make the point exactly. Demand news is $D=(-2,-2,-1,-1,1,1,2,2)$, flow noise $u$ alternates $\pm 0.5$, and return noise is $e=(0.3,0.3,-0.3,-0.3,-0.3,-0.3,0.3,0.3)$, all mutually orthogonal. Inflows are $N=D+u$ and returns $R=2D+e$, so by construction flows have no effect on returns. The regression of returns on inflows alone has slope $\sum NR/\sum N^2=40/22=1.818$, and the correlation is 0.949. Adding demand makes the inflow coefficient exactly 0 and demand's exactly 2. The bias formula gives the same number: $\beta+\gamma\times 20/22=0+2\times 20/22=1.818$. An analyst who omits demand would conclude that each unit of inflow raises returns by 1.8 units, and would blame the index for a price move that demand caused.

**What to report.** The index rules used, labelled as generic or taken from a cited methodology; the per-constituent decomposition into spot, roll, cross and collateral; roll effects in barrels; and, for any flow claim, the controls, the identification strategy and the regression with and without them.""",
        "formula": '1+R_i=(1+s_i)(1+b_i),\\qquad \\sum_i w_iR_i=\\sum_i w_is_i+\\sum_i w_ib_i+\\sum_i w_is_ib_i,\\qquad \\operatorname{plim}\\hat\\beta_{\\text{short}}=\\beta+\\gamma\\,\\frac{\\operatorname{Cov}(N,D)}{\\operatorname{Var}(N)}',
        "language": 'python',
        "code": r"""# Fictional Cedar Commodity Index, generic rules. Simple returns over one stylized year.
w = [0.5, 0.3, 0.2]
spot = [0.06, 0.02, 0.02]
roll = [-0.10, -0.04, -0.09]
names = ["crude", "metal", "grain"]
excess = 0.0
spot_part = 0.0
roll_part = 0.0
cross_part = 0.0
for i in range(3):
    R = (1 + spot[i]) * (1 + roll[i]) - 1
    print("Futures return percent,", names[i] + ":", f"{R * 100:.2f}")
    excess += w[i] * R
    spot_part += w[i] * spot[i]
    roll_part += w[i] * roll[i]
    cross_part += w[i] * spot[i] * roll[i]
collateral = 0.05
print("Index excess return percent:", f"{excess * 100:.2f}")
print("Spot part percent:", f"{spot_part * 100:.2f}")
print("Roll part percent:", f"{roll_part * 100:.2f}")
print("Cross term percent:", f"{cross_part * 100:.2f}")
print("Parts sum percent:", f"{(spot_part + roll_part + cross_part) * 100:.2f}")
print("Total return percent:", f"{(excess + collateral) * 100:.2f}")
shortcut = (1 + spot_part) * (1 + roll_part) - 1 + collateral
print("Index-level shortcut percent:", f"{shortcut * 100:.2f}")
print("Index-level cross term percent:", f"{spot_part * roll_part * 100:.2f}")
print("Shortcut minus total, basis points:", f"{(shortcut - excess - collateral) * 10000:.0f}")

# Five-day roll, 20 percent a day.
front = [80.0, 80.5, 81.0, 81.5, 82.0]
nxt = [81.0, 81.4, 82.2, 82.3, 83.2]
spread_sum = 0.0
barrels = 0.0
for d in range(5):
    spread_sum += nxt[d] - front[d]
    barrels += 200.0 * front[d] / nxt[d]
print("Average roll spread:", f"{spread_sum / 5:.2f}")
print("Spread if rolled on day 1:", f"{nxt[0] - front[0]:.2f}")
print("Spread if rolled on day 5:", f"{nxt[4] - front[4]:.2f}")
print("Next-month barrels per 1,000, five-day roll:", f"{barrels:.2f}")
print("Next-month barrels per 1,000, day 1:", f"{1000.0 * front[0] / nxt[0]:.2f}")
print("Next-month barrels per 1,000, day 5:", f"{1000.0 * front[4] / nxt[4]:.2f}")

# When the model fails: omitted demand.
D = [-2.0, -2.0, -1.0, -1.0, 1.0, 1.0, 2.0, 2.0]
u = [0.5, -0.5, 0.5, -0.5, 0.5, -0.5, 0.5, -0.5]
e = [0.3, 0.3, -0.3, -0.3, -0.3, -0.3, 0.3, 0.3]
sII = 0.0
sIR = 0.0
sDD = 0.0
sID = 0.0
sDR = 0.0
sRR = 0.0
for t in range(8):
    I = D[t] + u[t]
    Rt = 2.0 * D[t] + e[t]
    sII += I * I
    sIR += I * Rt
    sDD += D[t] * D[t]
    sID += I * D[t]
    sDR += D[t] * Rt
    sRR += Rt * Rt
# All series have mean zero, so sums of products are the moment matrices.
slope_short = sIR / sII
det = sII * sDD - sID * sID
b_flow = (sIR * sDD - sDR * sID) / det
b_demand = (sII * sDR - sID * sIR) / det
print("Sum of N times R:", f"{sIR:.1f}")
print("Sum of N squared:", f"{sII:.1f}")
print("Short-regression flow slope:", f"{slope_short:.3f}")
print("Correlation of flows and returns:", f"{sIR / (sII * sRR) ** 0.5:.3f}")
print("Long-regression flow coefficient:", f"{abs(b_flow):.3f}")
print("Long-regression demand coefficient:", f"{b_demand:.3f}")
print("Bias formula:", f"{0.0 + 2.0 * sID / sII:.3f}")""",
        "expected": None,
        "task": "A fictional index has three constituents with weights 0.4, 0.4 and 0.2. Over a year their spot returns are −5%, +3% and +10%, their roll components +2%, −6% and −3%, and collateral earns 4.00%. (a) Compute each constituent's futures return, the index excess return, its spot, roll and cross parts, and the total return; compare with the index-level shortcut. (b) The index rolls a position 20% a day; front-month prices are 60, 60.4, 60.2, 61 and 61.5 and next-month prices 60.9, 61.1, 61.3, 61.6 and 62.4. Compute the average roll spread and the next-month barrels per 1,000 front-month barrels for the five-day roll and for rolling everything on day 1 or on day 5. (c) In a flow study, the true model is R = 0.5N + 1.5D + e with e uncorrelated with N and D, where N = D + u is net inflow, ΣD² = 20, Σu² = 5 and ΣDu = 0 (all series demeaned). Compute the slope of the regression of R on N alone, and explain what an analyst would wrongly conclude.",
        "solution": "(a) Constituent futures returns: 0.95 × 1.02 − 1 = −3.10%, 1.03 × 0.94 − 1 = −3.18% and 1.10 × 0.97 − 1 = +6.70%. Index excess return: 0.4(−3.10%) + 0.4(−3.18%) + 0.2(6.70%) = −1.172%; spot part +1.20%, roll part −2.20%, cross term −0.172%, which add to −1.172%. Total return: −1.172% + 4.00% = 2.828%. The shortcut (1.012)(0.978) − 1 + 0.04 = 2.974% is off by about 15 basis points because the index-level cross term (−0.026%) is far from the constituents' (−0.172%): here spot and roll move in opposite directions across constituents. (b) Daily spreads are 0.9, 0.7, 1.1, 0.6 and 0.9, so the average is 0.84, against 0.90 on day 1 and 0.90 on day 5. In barrels: 986.33 next-month barrels for the five-day roll, 985.22 on day 1 and 985.58 on day 5. No cash is paid in any case; spreading the roll happened to convert at better ratios on this path. (c) ΣND = ΣD² + ΣDu = 20 and ΣN² = 20 + 5 = 25, so the short slope is 0.5 + 1.5 × 20/25 = 1.70. The analyst would conclude that a unit of inflow raises returns by 1.7 units, more than three times the true direct effect of 0.5, because inflows carry demand news that the regression attributes to the flows.",
        "questions": [
            ('An index holds two constituents with weights 0.6 and 0.4. Their spot returns are 5% and −2%, and their roll components −8% and +3%, with 1 + R = (1 + s)(1 + b). What is the index excess return?', '−1.66%', '−1.48%', '−1.40%', 'Constituent returns are 1.05 × 0.92 − 1 = −3.40% and 0.98 × 1.03 − 1 = +0.94%, so the index return is 0.6 × (−3.40%) + 0.4 × 0.94% = −2.04% + 0.376% = −1.66%. The figure −1.48% multiplies index-level parts, (1 + 2.2%)(1 − 3.6%) − 1, which puts in the wrong cross term. The figure −1.40% adds spot (+2.2%) and roll (−3.6%) and drops the cross term (−0.264%) altogether.'),
            ('An index rolls 1,000 front-month barrels into the next contract, 200 barrels a day over five days. The front and next-month prices on the five days are (70.0, 70.7), (70.2, 70.8), (70.5, 71.3), (70.4, 71.0) and (70.8, 71.6). How many next-month barrels does the index hold after the roll?', '990.16', '990.00', '988.83', "Each day's 200 barrels convert at the ratio of the two prices: 200 × (70.0/70.7 + 70.2/70.8 + 70.5/71.3 + 70.4/71.0 + 70.8/71.6) = 990.16 barrels; the roll is a zero-value exchange, so value is kept and barrels fall. The figure 990.00 applies the average spread of 0.70 as a fraction of 70 to the whole position, which ignores that each day's ratio differs. The figure 988.83 rolls all 1,000 barrels at the day-5 prices."),
            ('Returns follow R = βN + γD + e with β = 0 and γ = 3, where N is net index inflow and D is demand news, and e is uncorrelated with both. In the sample, Cov(N, D)/Var(N) = 0.4. What slope does a regression of R on N alone estimate?', '1.20', '0.00', '3.00', "Omitted-variable bias gives β + γ·Cov(N, D)/Var(N) = 0 + 3 × 0.4 = 1.20. The figure 0.00 is the true flow effect, which the short regression cannot recover while demand is omitted. The figure 3.00 is demand's coefficient, which the short regression would report only if inflows were the same thing as demand news."),
            ('Tang and Xiong (2012) found that, since the early 2000s, US non-energy commodity futures became more correlated with oil, more so for commodities included in major indices. How do the tests in Irwin and Sanders (2012) and Hamilton and Wu (2015) differ from that comovement evidence?', 'They ask whether index positions predict returns, and found little evidence they do', 'They reuse the comovement data and reach the same conclusion about index investment', 'They study spot prices rather than futures, so index positions do not enter their tests', 'Rising comovement shows that indexed commodities started moving together; it does not show that index buying caused price moves. Irwin and Sanders and Hamilton and Wu test predictive relations between index positions and subsequent futures returns and report little evidence of such effects. They do not repeat the comovement analysis, and they reach a different conclusion; their tests use futures returns, which is where index investors hold their positions.'),
        ],
        "references": [
            ('Tang & Xiong 2012 · Index investment and the financialization of commodities', 'https://doi.org/10.2469/faj.v68.n6.5'),
            ('Irwin & Sanders 2012 · Testing the Masters Hypothesis in commodity futures markets', 'https://doi.org/10.1016/j.eneco.2011.10.008'),
            ('Hamilton & Wu 2015 · Effects of index-fund investing on commodity futures prices', 'https://doi.org/10.1111/iere.12099'),
            ('Cheng & Xiong 2014 · Financialization of commodity markets', 'https://doi.org/10.1146/annurev-financial-110613-034432'),
        ],
        "terms": [
            ('Commodity index', 'A rules-based portfolio of commodity futures with stated weights, a roll schedule and a collateral convention; its total return adds collateral interest to the futures returns.'),
            ('Financialization', "The growth of financial investors' positions in commodity futures and the hypothesis that it changed how commodity prices behave."),
            ('Omitted-variable bias', 'The bias in a regression slope when a left-out variable affects the outcome and is correlated with the included regressor.'),
        ],
    },
    {
        "id": '41.9',
        "part": 3,
        "title": 'Capstone: a futures-curve trading and risk study',
        "objective": 'Carry out and report a futures-curve study that reads convenience yields off a quoted strip, decomposes rolled returns exactly, stresses a calendar spread and an option book at nonpositive prices, and states what kind of evidence each number is.',
        "principle": r"""The capstone joins the course into one study of a commodity futures curve. Each earlier lesson supplies one link, and the study is only as strong as its weakest one.

- **Carry and storage (Lessons 41.1 and 41.2).** The quoted strip implies a convenience yield at every maturity once you fix financing and storage. Those yields are residuals, so their sensitivity to the storage assumption is part of the result.
- **Curve shape and returns (Lesson 41.3).** A rolled position earns spot change plus roll plus collateral. The decomposition is exact in logs; simple-return shortcuts do not add up.
- **Spreads (Lesson 41.4).** Calendar spreads are positions on storage. Full carry caps contango only for those who can store, and nothing caps backwardation or a disorderly expiry.
- **Seasonality and factor models (Lessons 41.5 and 41.6).** A model that fits the curve may still misstate its risk, so fit and dynamics must be judged separately, out of sample.
- **Options and negative prices (Lesson 41.7).** Black-76 cannot represent nonpositive prices. Bachelier can, but a normal model does not predict them.
- **Indices and causation (Lesson 41.8).** Return attribution needs the cross term, and claims about flows need identification, not correlation.

**Why one constant convenience yield is not enough.** If $y$ were constant, every quoted contract would imply the same number. A quoted strip that implies different yields at different maturities says that the market expects scarcity to change over time. That is what the two-factor model of Lesson 41.6 builds in, and what a single-number carry model cannot.

**What counts as evidence here.** A study mixes theoretical results (the carry bound, the option formulas), synthetic experiments (constructed curves and positions), calibrated models (parameters fitted to data you cite) and historical observations (dated facts from a cited source). Each number in the report should say which of these it is. None of them is a claim that a strategy earns money.

**Evidence.** Synthetic: the Cedar strip, the rolled-return scenario and the positions are constructed. The calendar-spread move used in the stress is historical, from an interim CFTC staff report that does not identify a root cause. The option prices are theoretical-model outputs.""",
        "case": r"""Cedar Capital's desk runs the worksheet on a quoted strip for its fictional crude, Cedar blend (CDR): spot $S=80$, futures 81.5 at three months, 82.4 at six months and 82.0 at twelve months, with $r=5\%$ and storage $u=3\%$, continuously compounded.

**Step 1: convenience yields by maturity.** With $y(T)=0.08-\ln(F/S)/T$, the strip implies 0.57% at three months, 2.09% at six and 5.53% at twelve. The forward convenience yields are 3.61% between three and six months and 8.97% between six and twelve. The curve is in contango to six months and in backwardation from six to twelve: humped. The market prices scarcity later in the year.

**Step 2: one constant yield cannot fit.** The smooth Lesson 41.1 curve with $y=4\%$ gives 80.80, 81.62 and 83.26, missing the quotes by +0.70, +0.78 and −1.26. The best single constant, fitted by least squares on log prices, is $y=4.64\%$, and it still misses by +0.82, +1.04 and −0.73 per barrel, far outside any normal bid–ask spread. The term structure of convenience yield is part of the data; a stochastic, mean-reverting convenience yield, as in the two-factor model presented in Schwartz (1997), is one way to model it.

**Step 3: a rolled return that adds up.** No cash changes hands at the rolls; as Bessembinder (2018) stresses, the roll yield is not a cash flow. In a stylized year, spot rises 5%, the front contract trades 1% above spot at each of 12 monthly rolls, and collateral earns 5%. In logs the parts add exactly: spot +4.88%, roll −11.94%, futures −7.06%, collateral +5.00%, total −2.06%. As simple returns, the futures price return is −6.82% and the total −2.04%. With the notional reset monthly and spot rising smoothly, the total is −2.01%. The shortcut of adding simple figures, −6.82% + 5% = −1.82%, overstates the result by about 20 basis points; and a "basis part" of −11.82%, found by subtracting the 5% spot rise from −6.82%, silently absorbs a cross term.

**Step 4: a calendar-spread stress.** The desk is long 100 lots of a front–second spread, 1,000 barrels a lot, sized with a calm-period daily standard deviation of USD 0.40 per barrel. Apply a move of the size the CFTC staff interim report records for the May–June WTI spread on 20 April 2020, from minus USD 6.76 to minus USD 58.06. The loss is 100 × 1,000 × 51.30 = USD 5.13 million, a 128-standard-deviation day for the sizing model. The short-spread side gains the same amount.

**Step 5: a put book across price levels.** With $T=0.25$, Black-76 at 60% and Bachelier at $\sigma_N=12$:
- $F=1$, $K=20$: Black 18.764 and Bachelier 18.765, both close to the discounted intrinsic value of 18.764, so deep in the money the models agree.
- $F=1$, $K=0$: Black-76 values a put struck at zero at exactly 0, because it has no states at or below zero (the worksheet shows 0.000 at $K=0.01$); Bachelier values it at 1.903, because it allows the price to fall below zero.
- $F=-5$, $K=20$: only Bachelier works, at 24.689.

The models separate exactly where a stress needs them.""",
        "workflow": r"""**Tools.** On your own computer: pandas for contract-level settlement data and roll calendars; statsmodels for seasonal regressions and state-space estimation; scipy for curve fitting and distributions; QuantLib for Black-76, Bachelier and spread options. A skeleton for the curve and return part:

```python
import numpy as np

S, r, u = 80.0, 0.05, 0.03
T = np.array([0.25, 0.5, 1.0])
F = np.array([81.5, 82.4, 82.0])
y_impl = r + u - np.log(F / S) / T                             # 0.0057, 0.0209, 0.0553
y_fwd = np.diff(y_impl * T) / np.diff(T)                       # 0.0361, 0.0897
c = (T @ np.log(F / S)) / (T @ T)                              # best constant net carry
y_const = r + u - c                                            # 0.0464
log_parts = {"spot": np.log(1.05), "roll": -12 * np.log(1.01), "collateral": 0.05}
total_simple = np.expm1(sum(log_parts.values()))               # -0.0204
```

**Protocol.**
- Define the contracts: exchange, grade, unit, lot size, last trading day and delivery terms, and the roll rule. Cite the data source and its retrieval date, or document a synthetic generator.
- Build rolled returns contract by contract (Lesson 41.3) and check that spot, roll, collateral and cross terms sum to the total.
- State financing and storage, and show how implied convenience yields move when storage doubles.
- Fit one seasonal (Lesson 41.5) or factor model (Lesson 41.6). Report parameters with standard errors, and evaluate forecasts or hedges out of sample with a rolling window.
- Test one calendar-spread rule out of sample with transaction costs, margin and the liquidity of each contract near expiry. Report the result whatever its sign.
- Stress storage capacity, a liquidity drought at expiry and nonpositive prices, and price options at each stressed level with a model that can represent it.

**When the model fails.** Two failures are built into the worksheet. First, the smooth carry model says 83.26 at twelve months while the strip says 82.0, so a single constant convenience yield cannot fit both ends: implied yields run from 0.57% to 5.53%, and the best constant still misses by more than a dollar at six months. A trade signal built on the smooth curve would read model error as mispricing. Second, a spread position sized on a calm-period standard deviation of 0.40 per barrel loses USD 5.13 million on a move of the 20 April 2020 size, 128 standard deviations. The CFTC report is an interim staff view that describes an oversupplied market, a fall in demand, storage-capacity concerns and market-structure factors without identifying a root cause, so the stress uses the size of the move, not a story about why it happened.

**What to report.** A short paper: data and definitions, method, results with the decomposition tables, out-of-sample evidence, stresses, a failure analysis with numbers, and a statement of the evidence type behind every figure. Make no claim that any rule is profitable; report what was tested, on which sample, and with which costs.""",
        "formula": 'y(T)=r+u-\\frac{\\ln\\big(F(T)/S\\big)}{T},\\qquad \\ln\\frac{V_T}{V_0}=\\ln\\frac{S_T}{S_0}-\\sum_{m}b_{t_m}+rT,\\qquad P_{\\text{Bach}}=e^{-rT}\\Big[(K-F)\\,\\Phi(-d)+\\sigma_N\\sqrt T\\,\\varphi(d)\\Big]',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt, pi

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def density(x):
    return exp(-0.5 * x * x) / sqrt(2 * pi)

S = 80.0
r = 0.05
u = 0.03
Ts = [0.25, 0.5, 1.0]
Fs = [81.5, 82.4, 82.0]
labels = ["3m", "6m", "12m"]

# Step 1: implied convenience yields and forward yields.
y3 = r + u - log(Fs[0] / S) / Ts[0]
y6 = r + u - log(Fs[1] / S) / Ts[1]
y12 = r + u - log(Fs[2] / S) / Ts[2]
print("Implied y 3m percent:", f"{y3 * 100:.2f}")
print("Implied y 6m percent:", f"{y6 * 100:.2f}")
print("Implied y 12m percent:", f"{y12 * 100:.2f}")
print("Forward y 3m-6m percent:", f"{(y6 * 0.5 - y3 * 0.25) / 0.25 * 100:.2f}")
print("Forward y 6m-12m percent:", f"{(y12 * 1.0 - y6 * 0.5) / 0.5 * 100:.2f}")

# Step 2: smooth carry curve (y = 4 percent) and the best constant y.
stl = 0.0
stt = 0.0
for i in range(3):
    base = S * exp((r + u - 0.04) * Ts[i])
    print("Smooth curve " + labels[i] + ":", f"{base:.2f}")
    print("Quote minus smooth curve " + labels[i] + ":", f"{Fs[i] - base:.2f}")
    stl += Ts[i] * log(Fs[i] / S)
    stt += Ts[i] * Ts[i]
c = stl / stt
print("Best constant y percent:", f"{(r + u - c) * 100:.2f}")
for i in range(3):
    print("Quote minus best constant fit " + labels[i] + ":", f"{Fs[i] - S * exp(c * Ts[i]):.2f}")

# Step 3: rolled return, spot +5 percent, 1 percent contango at 12 rolls, collateral 5 percent.
spot_log = log(1.05)
roll_log = -12 * log(1.01)
fut_log = spot_log + roll_log
tot_log = fut_log + r
print("Spot part, log percent:", f"{spot_log * 100:.2f}")
print("Roll part, log percent:", f"{roll_log * 100:.2f}")
print("Futures return, log percent:", f"{fut_log * 100:.2f}")
print("Total return, log percent:", f"{tot_log * 100:.2f}")
print("Futures price return, simple percent:", f"{(exp(fut_log) - 1) * 100:.2f}")
print("Total return, simple percent:", f"{(exp(tot_log) - 1) * 100:.2f}")
m_ret = exp(spot_log / 12) / 1.01 - 1
rf_m = exp(r / 12) - 1
reset = 1.0
for k in range(12):
    reset = reset * (1 + m_ret + rf_m)
print("Total return, monthly reset percent:", f"{(reset - 1) * 100:.2f}")
print("Shortcut total percent:", f"{(exp(fut_log) - 1 + 0.05) * 100:.2f}")
print("Shortcut basis part percent:", f"{(exp(fut_log) - 1 - 0.05) * 100:.2f}")
print("Shortcut minus simple total, basis points:", f"{(exp(fut_log) - 1 + 0.05 - (exp(tot_log) - 1)) * 10000:.0f}")

# Step 4: calendar-spread stress of the 20 April 2020 size on a fictional position.
move = -58.06 - (-6.76)
loss = 100 * 1000 * move
print("Spread move per barrel:", f"{move:.2f}")
print("Long-spread result (USD million):", f"{loss / 1000000:.2f}")
print("Move in calm-period standard deviations:", f"{-move / 0.40:.0f}")

# Step 5: puts under Black-76 (60 percent) and Bachelier (12 per square-root year).
T = 0.25
disc = exp(-r * T)

def black_put(F, K, vol):
    d1 = (log(F / K) + 0.5 * vol * vol * T) / (vol * sqrt(T))
    d2 = d1 - vol * sqrt(T)
    return disc * (K * phi(-d2) - F * phi(-d1))

def bach_put(F, K, vol_n):
    s = vol_n * sqrt(T)
    d = (F - K) / s
    return disc * ((K - F) * phi(-d) + s * density(d))

print("Black put, F = 1, K = 20:", f"{black_put(1.0, 20.0, 0.60):.3f}")
print("Bachelier put, F = 1, K = 20:", f"{bach_put(1.0, 20.0, 12.0):.3f}")
print("Discounted intrinsic, F = 1, K = 20:", f"{disc * 19.0:.3f}")
print("Black put, F = 1, K = 0.01:", f"{black_put(1.0, 0.01, 0.60):.3f}")
print("Bachelier put, F = 1, K = 0:", f"{bach_put(1.0, 0.0, 12.0):.3f}")
print("Bachelier put, F = -5, K = 20:", f"{bach_put(-5.0, 20.0, 12.0):.3f}")""",
        "expected": None,
        "task": 'Capstone project. On your own computer, using cited exchange data (state the source and retrieval date) or a documented synthetic curve, carry out a futures-curve trading and risk study of one storable commodity and write it up as a short research report. (a) Build continuous and rolled return series contract by contract, without back-adjustment errors. (b) Compute implied convenience yields by maturity under stated financing and storage assumptions. (c) Fit one seasonal or mean-reverting model and evaluate it out of sample. (d) Test one calendar-spread rule out of sample with transaction costs and margin. (e) Stress storage, liquidity near expiry and a nonpositive futures price, including option values under a model that can represent it. (f) Write a failure analysis. Self-assess against this rubric. (1) Contracts and data: full marks for contract specifications, units, lot sizes, roll rule and data provenance stated precisely enough for someone else to rebuild the series. (2) Return decomposition: full marks when spot, roll, collateral and any cross or interaction term sum exactly to the reported total, with the convention stated. (3) Storage and convenience yield: full marks when financing and storage assumptions are explicit and the implied yields are shown with their sensitivity to those assumptions. (4) Model and validation: full marks for parameters with standard errors and an honest out-of-sample evaluation on data not used for fitting. (5) Costs and liquidity: full marks when transaction costs, margin and liquidity near expiry are included and their effect on the spread rule is reported. (6) Stress: full marks for stresses that include storage scarcity and a nonpositive price, with options valued by a model that can represent that price. (7) Failure analysis: full marks for at least one concrete failure worked through with numbers. (8) Evidence and claims: full marks when every figure is labelled theoretical, calibrated, synthetic or historical and the report makes no profitability claim.',
        "solution": "A full-marks report on the Cedar strip would look like this. (1) Contracts: CDR futures, fictional, 1,000 barrels a lot, USD per barrel, front contract rolled monthly, synthetic data documented in the worksheet. (2) Decomposition: in logs, spot +4.88%, roll −11.94% and collateral +5.00% sum to −2.06%, a simple total of −2.04%; with a monthly reset the total is −2.01%, and the report says which convention it uses and why the shortcut (−1.82%) does not add up. (3) Convenience yields: 0.57%, 2.09% and 5.53% at 3, 6 and 12 months, with forward yields of 3.61% and 8.97%; each moves one for one with the storage assumption, and the best constant yield (4.64%) misses quotes by up to 1.04 per barrel, so the report uses a term structure. (4) Model: for example a two-factor model fitted to a panel of curves, with standard errors and rolling out-of-sample pricing errors, or a harmonic seasonal with its test against dummies. (5) Costs: the spread rule's result reported after costs and margin, with roll dates chosen before open interest migrates. (6) Stress: the long-spread position of 100 lots loses USD 5.13 million in a move of the 20 April 2020 size; puts are valued at nonpositive prices with Bachelier (24.689 at F = −5, K = 20) because Black-76 cannot represent them, and the report notes that Bachelier assigns probability to negative prices without predicting them. (7) Failure analysis: the smooth y = 4% carry curve misprices the 12-month contract by 1.26, the best constant yield (4.64%) still misses the 6-month contract by 1.04, and calm-period sizing makes the stress a 128-standard-deviation day. (8) Evidence: the strip, positions and model parameters are synthetic or theoretical; the spread move is historical, from an interim CFTC staff report that does not identify a root cause; no figure is presented as a forecast of profit.",
        "questions": [
            ('A commodity trades at 60 spot and its 6-month futures at 61.2. Financing is 4% and storage 2% a year, continuously compounded. What convenience yield does the quote imply?', '2.04%', '4.02%', '−3.96%', 'y = r + u − ln(F/S)/T = 0.06 − ln(1.02)/0.5 = 0.06 − 0.0396 = 2.04%. The figure 4.02% forgets to annualize the log term (0.06 − 0.0198). The figure −3.96% keeps only −ln(F/S)/T and drops financing and storage, which the futures premium has to cover.'),
            ('Spot is 50 and futures trade at 49 (3 months), 49.5 (6 months) and 51 (12 months). How is the curve best described?', 'Backwardated at the front and in contango from three months onward', 'In contango throughout, because the 12-month price is above the spot', 'Backwardated throughout, because the 3-month price is below the spot', 'The 3-month price is below spot, so the front is backwardated; from 3 to 6 to 12 months prices rise (49 → 49.5 → 51), which is contango. Comparing only the 12-month price with spot hides the dip at the front, and comparing only the 3-month price hides the rise further out: the shape is defined maturity by maturity.'),
            ('Over a year, spot rises 10%, spot stands 0.5% above the front contract at each of 12 monthly rolls, the contract converges to spot at expiry, and collateral earns 4% continuously, with the notional reset continuously. What is the simple total return?', '21.55%', '20.00%', '16.78%', 'In logs: ln 1.10 + 12 ln 1.005 + 0.04 = 0.0953 + 0.0599 + 0.0400 = 0.1952, so the simple total return is e^{0.1952} − 1 = 21.55%. The figure 20.00% adds simple percentages (10% + 6% + 4%), which do not add across months or components. The figure 16.78% is the excess return alone, e^{0.0953 + 0.0599} − 1, without collateral.'),
            ('A fictional desk is short 60 lots of a front–second calendar spread (short the front, long the second), 1,000 barrels a lot. The spread, front minus second, moves from −2.00 to −30.00 per barrel. What is the result?', 'A gain of USD 1.68 million', 'A loss of USD 1.68 million', 'A gain of USD 1.80 million', 'The spread falls by 28.00 per barrel; a short-spread position gains when the spread falls, so the result is 60 × 1,000 × 28.00 = USD 1.68 million. Calling it a loss is the long-spread side. The figure 1.80 million uses the final level of 30.00 rather than the change of 28.00.'),
        ],
        "references": [
            ('Schwartz 1997 · The stochastic behavior of commodity prices: implications for valuation and hedging', 'https://doi.org/10.1111/j.1540-6261.1997.tb02721.x'),
            ('Bessembinder 2018 · The “roll yield” myth', 'https://doi.org/10.2469/faj.v74.n2.5'),
            ('CFTC staff 2020 · Interim staff report: trading in NYMEX WTI crude oil futures around April 20, 2020', 'https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download'),
        ],
        "terms": [
            ('Forward convenience yield', 'The convenience yield implied for a period between two futures maturities, (y(T2)T2 − y(T1)T1)/(T2 − T1). Rising forward yields mean the market prices scarcity later.'),
            ('Humped curve', 'A futures curve that rises with maturity at the front and falls further out, or the reverse; a single constant carry rate cannot fit it.'),
        ],
    },
]

APPLICATIONS = [
    ('41.1', 'negative_prices', "CME's test-environment guidance for zero and negative prices in certain energy contracts shows that a price field cannot be assumed positive. The cost-of-carry formula is usually computed in logs, so a carry screen has to check the instrument's price definition before it takes ln(F/S).", 'A fictional near-expiry contract is quoted at USD 0.40 a barrel while the spot assessment is USD 2.00, with 0.05 years to expiry. Compute the implied annualized net carry ln(F/S)/T and the level basis F − S. Then say what the screen should do with a quote of −1.00.', 'The implied net carry is ln(0.40/2.00)/0.05 = −1.609/0.05 = −32.19, that is −3,219% a year, and the level basis is −1.60 per barrel. A rate that large means the log form has lost its meaning near zero. At −1.00 the logarithm is undefined, so the screen should report the level basis of −3.00 and flag the quote rather than reject it or crash. The limitation: the cost-of-carry model gives no price at which storage-constrained holders clear the market, and the CME advisory concerns test systems, not settlement prices.'),
    ('41.2', 'alfred', 'ALFRED keeps each vintage of an economic series, so a researcher can use the value that was known on a decision date. Inventory statistics are revised too, and a convenience-yield model fitted on revised inventory overstates how well the curve could have been explained in real time.', "A fictional first release put Cedar's regional stocks at 28 days of cover; the revision published two months later says 32 days. Using the lesson's fitted line, y = 0.21257 − 0.004771 × cover, compute the convenience yield predicted from each vintage and the difference between them.", 'The first release predicts 0.21257 − 0.004771 × 28 = 7.90%, the revised figure 0.21257 − 0.004771 × 32 = 5.99%, so the revision alone moves the prediction by 1.91 percentage points, larger than any residual of the fit. A backtest run on revised inventory would have used the lower number two months before anyone could see it. The limitation: the line was fitted on synthetic data, so the size of the revision effect is illustrative, and the cited ALFRED help page documents vintage keeping; it is not a source for this inventory series.'),
    ('41.3', 'factors', "Kenneth French's documentation defines how each equity factor is built, so a fund's return can be compared with a stated construction. A commodity fund needs the same discipline: its benchmark must state its roll rule and collateral convention before an excess return means anything.", "A fictional commodity fund reports a 12-month total return of 1.50%. Its stated benchmark rolls the front contract monthly; over the year spot rose 8%, the log bases at the rolls summed to 10.00%, and collateral earned 4.5% continuously, with the notional reset continuously. Compute the benchmark's excess and total returns and the fund's return relative to it.", "In logs, the benchmark's futures return is ln 1.08 − 0.1000 = 7.70% − 10.00% = −2.30%, a simple excess return of −2.28%. Adding collateral gives −2.30% + 4.50% = 2.20% in logs, a total return of 2.22%, so the fund trailed its benchmark by 0.72 percentage points. The limitation: French's library defines equity factors, not commodity benchmarks, so the roll rule and collateral convention here are assumptions that a real audit would take from the benchmark's own methodology."),
    ('41.4', 'wti_april_2020', "The CFTC staff interim report records that the May–June WTI spread widened from minus USD 6.76 at the previous close to minus USD 58.06 on 20 April 2020, one day before the May contract's last trading day. A spread sized on calm-period moves measures ordinary days, not the expiry of a physically delivered contract on a day like 20 April 2020.", 'A fictional desk holds 40 lots of a front–second calendar spread, 1,000 barrels a lot, long the front. It sized the position so that a three-standard-deviation day costs at most USD 150,000, using a calm-period daily standard deviation of USD 1.25 per barrel. Apply the spread move in the report and compute the loss and the move in standard deviations.', "The spread fell by 51.30 per barrel, so the position loses 40 × 1,000 × 51.30 = USD 2.052 million, against a three-standard-deviation budget of 3 × 1.25 × 40,000 = USD 150,000; the move is 41 calm-period standard deviations. A short-spread position would have gained the same amount. The limitation: the report is an interim staff view that does not identify the root cause, the position and its sizing are fictional, and one day's move says nothing about how often such moves occur."),
    ('41.5', 'forecasting', 'The statsmodels forecasting examples update a model as each new observation arrives and evaluate it out of sample. A seasonal model fitted on a rolling window changes every month, and one unusual winter can move all of its coefficients.', 'The desk keeps a 24-month rolling window. When the next January (2.60, a warm month) arrives, the oldest observation, the first January at 3.66, drops out. Using the orthogonal formulas, compute how the level, the cosine coefficient and the sine coefficient change, and how much the January forecast falls.', 'The two Januaries share the same angle, so only the sums change: the level moves by (2.60 − 3.66)/24 = −0.0442, the cosine coefficient by 2 × (−1.06) × cos 0/24 = −0.0883, and the sine coefficient not at all, because sin 0 = 0. The January forecast falls by 0.1325. The limitation: one warm month shifts a deterministic seasonal that is supposed to be stable, so the rolling fit mixes weather with seasonality, and the statsmodels examples document the updating workflow, not this commodity model.'),
    ('41.6', 'ltcm', "The President's Working Group report on Long-Term Capital Management focuses on excessive leverage and on positions that looked diversified but moved together when liquidity disappeared. A model that declares a long-dated position nearly riskless invites exactly that leverage, because the capital it asks for is tiny.", "A fictional fund holds a three-year commodity exposure of 2 million barrels and sets its capital at the ten-day 99% value at risk, z = 2.3263, scaling one-day volatility by √(10/252). Using the lesson's three-year prices and volatilities, compute the capital under the one-factor model (0.9563%, 77.07) and under the two-factor model (28.51%, 75.61).", 'Capital = 2.3263 × σ_F × F × 2,000,000 × √(10/252): about USD 0.68 million under the one-factor model and USD 19.98 million under the two-factor model, 29 times more. A fund sizing capital with the first number would run about 29 times the leverage the second model allows on the same position. The limitation: both sets of parameters are illustrative and uncalibrated, and the LTCM report concerns leverage and counterparty risk management in fixed-income relative value, not commodity term-structure models.'),
    ('41.7', 'wti_april_2020', 'The CFTC staff interim report records that the May 2020 WTI contract settled at minus USD 37.63 on 20 April 2020, one day before its last trading day. A pricing system built on Black-76 cannot take that input, and a common patch, flooring the price at a small positive number, changes the answer for every put.', 'A fictional desk is long 100 puts on a futures contract, 1,000 barrels each, struck at USD 5, with one trading day (1/252 year) to expiry and a zero rate. The futures settles at −37.63. Compare a Bachelier mark with σN = 150 USD per barrel per square-root year against a Black-76 mark (σ = 60%) on a price floored at USD 0.01.', 'Bachelier: s = 150 × √(1/252) = 9.449 and d = −42.63/9.449 = −4.51, so the put is worth 42.63 per barrel, essentially its intrinsic value. The floored Black-76 mark is 5 − 0.01 = 4.99. The floor undervalues each put by 37.64 per barrel, USD 3.764 million on the position. The limitation: the normal volatility is an assumption, the result stays close to intrinsic value only for σN up to a few hundred, and the report is an interim staff view that does not say how any firm marked its options or identify the root cause of the price move.'),
    ('41.8', 'causal', "The training evaluation has to separate the program's effect from selection and from differences that already existed between shops. A study of index flows faces the same problem: flows and prices both respond to demand news, so a regression of returns on flows mixes the two unless demand is controlled or flows are instrumented.", "A fictional analyst regresses monthly commodity returns on index inflows and finds a slope of 1.5. In the same sample, a measured demand indicator D has Cov(N, D)/Var(N) = 0.6, where N is net inflow, and in the long regression on both inflows and demand, demand's coefficient is 2.0. Use the omitted-variable bias formula to recover the direct flow effect.", 'The short slope equals β + γ·δ, so 1.5 = β + 2.0 × 0.6 and β = 1.5 − 1.2 = 0.3, a fifth of the naive estimate; most of the apparent flow effect was demand. The limitation: the correction is only as good as the demand measure, any part of demand that D misses still biases β, and the World Bank text is about program evaluation in general, not commodity markets, so the numbers here are fictional.'),
    ('41.9', 'negative_prices', "CME published test-environment guidance for zero and negative prices and strikes in certain energy contracts. A study's own pipeline faces the same test: every step that takes a logarithm or assumes a positive price must either switch method or fail loudly when a nonpositive price arrives.", "Run the capstone worksheet's steps on a fictional stressed strip in which the front futures is −5 with spot assessed at 1, and the desk holds a put struck at 20 and the long-spread position of 100 lots. List which computations break, and compute the results that still exist: the level basis, the Bachelier put (σN = 12, T = 0.25, r = 5%) and the spread result for a fictional move from −5.00 to −45.00.", 'Implied convenience yield, log decomposition and Black-76 all take logarithms of a nonpositive price and must be switched off. What remains: the level basis is −5 − 1 = −6.00 per barrel, the Bachelier put is worth 24.689, and the long-spread position loses 100 × 1,000 × 40.00 = USD 4.00 million. A pipeline that silently drops rows with nonpositive prices would report none of these. The limitation: the CME advisory concerns test environments and message formats, not settlement prices or how any firm values positions, and the stressed strip here is fictional.'),
]
