"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 30.1-30.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_fixed_income.py."""

LESSONS = [
    {
        "id": '30.1',
        "part": 1,
        "title": 'Bond mathematics: spot, par and forward curves, yields and accrued interest',
        "objective": 'Price a coupon bond off a spot curve, explain how its yield blends the spot rates, link par yields to forwards, and quote clean and dirty prices under a stated day count.',
        "principle": r"""Lesson 2.33 bootstrapped spot rates from par yields, derived 1y1y and 2y1y forwards, priced a coupon bond off the curve and solved its yield by bisection. This lesson keeps that machinery and adds what a desk needs before any model: exact conventions, the precise link between a yield and the spot curve, the identity that ties par yields to forwards, and the clean and dirty prices that settle a trade between coupon dates.

**Discount factors are the primitive; rates are quotes of them.** The discount factor $d(t)$ is today's price of one unit paid at time $t$. A spot (zero) rate is only a way of quoting it, and the quote depends on the compounding convention:
$$d(t)=(1+s_1)^{-t}=\Big(1+\tfrac{s_2}{2}\Big)^{-2t}=e^{-z\,t},$$
where $s_1$ is annually compounded, $s_2$ semiannually compounded and $z$ continuously compounded. The conversions are $z=\ln(1+s_1)$ and $s_2=2\big[(1+s_1)^{1/2}-1\big]$. The time $t$ itself comes from a day-count convention. A rate quoted without its compounding and day count is not a number you can use.

**Price on the curve, yield as one number.** A bond with cash flows $CF_k$ at times $t_k$ is worth $P=\sum_k CF_k\,d(t_k)$. Its yield to maturity $y$ is the single rate that reproduces that price, $P=\sum_k CF_k(1+y)^{-t_k}$, so it is the bond's internal rate of return. As Lesson 2.33 showed, it is earned only if the bond is held to maturity and every coupon is reinvested at $y$. How does $y$ relate to the spot rates? Expand each discount factor to first order around the yield: $(1+s_k)^{-t_k}\approx(1+y)^{-t_k}\big[1-t_k(s_k-y)/(1+y)\big]$. Both expressions price the bond, so the first-order terms must cancel, which gives
$$y\;\approx\;\frac{\sum_k t_k\,PV_k\,s_k}{\sum_k t_k\,PV_k},\qquad PV_k=CF_k\,d(t_k).$$
The yield is approximately a weighted average of the spot rates, with weights proportional to time multiplied by present value, the Macaulay-duration weights of Lesson 30.2. This explains the **coupon effect**. On a rising curve a high-coupon bond puts more weight on early, low spot rates, so its yield is lower than that of a low-coupon bond of the same maturity, even though both are priced off the same curve. A zero-coupon bond has one weight, and its yield equals its spot rate. Two bonds' yields therefore cannot be compared as if they measured the same thing.

**Par yields are averages of forwards.** The one-period forward from $t-1$ to $t$ satisfies $d_{t-1}/d_t=1+f_{t-1,1}$, so $d_t\,f_{t-1,1}=d_{t-1}-d_t$. Summing from $t=1$ to $T$, with $d_0=1$, telescopes to $d_0-d_T=1-d_T$. The annual par yield $y_T=(1-d_T)/\sum_{t\le T}d_t$ is therefore exactly
$$y_T=\frac{\sum_{t=1}^{T}d_t\,f_{t-1,1}}{\sum_{t=1}^{T}d_t},$$
a discount-factor-weighted average of the one-period forwards, with $f_{0,1}=s_1$. The spot rate, by contrast, is a geometric average of the same forwards with equal weights. Because the par yield leans on the early forwards, on a rising curve it lies below the spot rate of the same maturity, which in turn lies below the last forward. On a falling curve the order reverses.

**Price is convex in yield.** Each term $CF_k(1+y)^{-t_k}$ is a decreasing, convex function of $y$, so their sum is as well. A fall in yield raises the price by more than an equal rise lowers it. Lesson 30.2 turns this into duration and convexity.

**Accrued interest, dirty and clean prices.** Between coupon dates the buyer pays the **dirty** (full) price, the present value of all remaining cash flows. The seller has earned part of the next coupon, the **accrued interest**
$$AI=C\times\frac{\text{days from last coupon to settlement}}{\text{days in the coupon period}},$$
where the bond's day-count convention defines both counts. Markets quote the **clean** price, the dirty price minus $AI$, because the dirty price drops by a whole coupon on the payment date while the clean price has no such jump. Two conventions show the mechanics:
- **Actual/actual (ICMA):** count calendar days in both the numerator and the denominator, so for an annual coupon the period has 365 or 366 days (a semiannual period has 181 to 184).
- **30/360 (bond basis):** use $N=360(Y_2-Y_1)+30(M_2-M_1)+(D_2-D_1)$, after setting a day 31 to 30 (the end date only when the start date is already 30).

Under the usual yield convention, a settlement a fraction $w$ of the way through an annual period discounts the remaining flows at exponents $k-w$. Hence $P_{\text{dirty}}=P_{\text{last coupon}}(y)\,(1+y)^{w}$, where $w$ is the accrual fraction under the bond's own day count. The convention belongs to the bond's terms, not to the analyst.

**Evidence.** Theoretical: the pricing and par-yield identities follow exactly from discounting, the link between a yield and the spot rates is a first-order approximation, and day counts are definitions taken from a bond's terms. The curve, the bond, the settlement dates and the day-count error analysed below are synthetic, so the figures illustrate the mechanics rather than any market. What the official U.S. par curve is, and how BIS-reporting central banks fit their curves, rests on the cited Treasury and BIS documents.""",
        "case": r"""Cedar Capital's rates desk marks the "Cedar curve" with annually compounded spot rates of $s_1=3.00\%$, $s_2=3.50\%$ and $s_3=4.00\%$ at whole-year maturities. It holds a fictional 3-year bond, face 100, paying a 5% coupon once a year on 15 March, valued just after the 15 March 2026 coupon.

**Step 1: discount factors and the curve price.** The discount factors are $d_1=1/1.03=0.970874$, $d_2=1/1.035^2=0.933511$ and $d_3=1/1.04^3=0.888996$. The price is
$$P=5(0.970874)+5(0.933511)+105(0.888996)=102.8665.$$
The same $d_3$ quoted with continuous compounding is $\ln 1.04=3.9221\%$, and with semiannual compounding it is 3.9608%. These are three quotes of one number. Discounting all three flows at a flat 4.00% gives 102.7751, not the curve price.

**Step 2: the yield, and why it is none of the spot rates.** Bisection on $\sum_k CF_k(1+y)^{-k}=102.8665$ gives $y=3.9677\%$. This lies below the 3-year spot rate of 4.00% and above the 1- and 2-year rates. The duration-weighted average of the spot rates from the Principle is 3.9676%, within 0.01 basis point of the exact yield. Most of the weight sits on the final flow of 105.

**Step 3: the coupon effect.** On the same curve, a 3-year zero priced at $P=100\,d_3=88.8996$ yields exactly 4.0000%. A 10% coupon bond priced at 116.8334 yields 3.9409%. A bond whose coupon equals the par yield prices at 100 and yields 3.9738%. All four sit on one curve, and the higher the coupon, the lower the yield.

**Step 4: forwards and the par yield.** The 1y1y forward is $d_1/d_2-1=4.0024\%$ and the 2y1y forward is $d_2/d_3-1=5.0073\%$. The 3-year par yield is
$$y_3=\frac{1-0.888996}{0.970874+0.933511+0.888996}=3.9738\%,$$
and the discount-factor-weighted average of the forwards 3.00%, 4.0024% and 5.0073% reproduces 3.9738% exactly. As the Principle predicts on a rising curve, the par yield (3.9738%) lies below the spot rate (4.00%), which lies below the last forward (5.0073%).

**Step 5: curvature.** At the bond's yield, a 100bp rise lowers the price by 2.7785 and a 100bp fall raises it by 2.8857. The gap of 0.1072 is convexity at work.

**Step 6: settlement between coupons.** The desk sells the bond for settlement on 10 August 2026, with its yield unchanged at 3.9677%.
- **Actual/actual (ICMA):** 148 actual days have passed in a 365-day coupon period, so $w=148/365=0.405479$. The accrued interest is $AI=5\times0.405479=2.0274$. The dirty price is $P_{\text{dirty}}=102.8665\times1.039677^{0.405479}=104.5024$, and the clean price is $P_{\text{clean}}=104.5024-2.0274=102.4750$.
- **30/360 (bond basis), had the bond been written that way:** the count is $N=30\times5+(10-15)=145$ days, so $w=145/360$. The accrued interest is 2.0139, the dirty price is 104.4914 and the clean price is 102.4775.

Both conventions give the same economics: the dirty price rose from 102.8665 because time passed, and the clean price fell from 102.8665 toward 100. That fall is pull-to-par at a constant yield for a bond priced above par. A clean price taken from one convention and an accrued amount taken from the other would be off by 0.0135 per 100 face, or USD 6,750 on USD 50 million face.""",
        "workflow": r"""**Tools.** QuantLib carries the conventions as objects, so they cannot be dropped silently. The recipe below reproduces Step 6 (QuantLib 1.44):

```python
import QuantLib as ql

settle = ql.Date(10, 8, 2026)
ql.Settings.instance().evaluationDate = settle
schedule = ql.Schedule(ql.Date(15, 3, 2026), ql.Date(15, 3, 2029), ql.Period(ql.Annual),
                       ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                       ql.DateGeneration.Backward, False)
dc = ql.ActualActual(ql.ActualActual.ISMA, schedule)
bond = ql.FixedRateBond(0, 100.0, schedule, [0.05], dc)
y = 0.0396768
print(bond.accruedAmount(settle))                                   # 2.0274
print(bond.dirtyPrice(y, dc, ql.Compounded, ql.Annual, settle))     # 104.5024
print(bond.cleanPrice(y, dc, ql.Compounded, ql.Annual, settle))     # 102.4750
print(bond.bondYield(ql.BondPrice(102.47496, ql.BondPrice.Clean),
                     dc, ql.Compounded, ql.Annual, settle))         # 0.039677
```

Use `ql.Thirty360(ql.Thirty360.BondBasis)` for a 30/360 bond. Real schedules also need the issuer's calendar, business-day rule and settlement lag. Without QuantLib, write the cash-flow times yourself and solve the yield with `scipy.optimize.brentq`, which needs a bracket on which price minus target changes sign; widen the lower end below zero for markets with negative yields. Python's `datetime.date` subtraction gives actual day counts.

**Diagnostics.**
- Reprice every input instrument from your discount factors before pricing anything else. A curve that misses its own inputs will misprice every bond built on it.
- Convert every rate to a discount factor before comparing it with another rate. A 4.00% annual rate against a 3.92% continuous rate is no difference at all.
- Check that accrued interest is zero on a coupon date and close to one coupon just before it. Check that the clean price is continuous across the coupon date while the dirty price drops by the coupon.
- Recompute the yield from your own computed price. A round trip that misses by more than solver tolerance means the exponents or the day count disagree.

**Failure modes.**
- Discounting a bond at another bond's yield. Because of the coupon effect, yields of different bonds are not discount rates.
- Booking a clean price as if it were dirty in P&L, or the reverse. The error is the accrued interest, which grows through the period.
- Using a 365-day period inside a leap-year coupon period, or accruing a 30/360 bond on actual days.
- Reading a yield spread between two bonds as a credit or liquidity signal when part of it is the coupon effect.

**When the model fails.** Every figure in Step 6 assumes the day count written into the bond's terms. Suppose a settlement system set up for money-market instruments accrues this actual/actual bond on actual/360 instead. For settlement on 10 August 2026 it computes accrued interest of 5 × 148/360 = 2.0556 instead of 2.0274. The trade is agreed at the quoted clean price of 102.4750, so the invoice becomes 104.5306 instead of 104.5024: the buyer pays 0.0282 per 100 too much, USD 14,079 on USD 50 million face, for interest the seller never earned. The quoted price gives no warning, because the whole error sits in the accrued amount added to it. The coupon-date check in the diagnostics above catches it at once. The day before the 15 March 2027 coupon, actual/360 accrues 5 × 364/360 = 5.0556, more than the whole coupon of 5, while actual/actual accrues 4.9863. A bond that pays a fixed 5 per period must accrue exactly one coupon by the payment date, so an accrual above 5 before it shows that the day count is not the bond's.

**What an official par curve gives you.** The U.S. Treasury's official curve is a par yield curve. It is built from indicative bid-side quotes for the most recently auctioned securities and, since December 2021, fitted with a monotone convex method so that the curve reprices those inputs. You get par yields at standard tenors. You do not get discount factors, spot rates or forwards: you must bootstrap them yourself (Lesson 30.3), and what you get between tenors depends on your interpolation. Treasury does not publish its code, so an independent rebuild must state its own inputs and checks. Nor does the curve price any particular older bond, whose coupon, and hence whose yield, differs (Step 3). The central banks that report zero-coupon curves to the BIS, documented in BIS Papers No 25 (2005), in most cases adopted the Nelson–Siegel model or its Svensson extension, the subject of Lesson 30.4.

**What to report.** For every price, state the curve date, compounding, day count, settlement date, clean or dirty, and the face amount. Give yields together with the price they were solved from.""",
        "formula": 'P=\\sum_{k}CF_k\\,d(t_k),\\qquad y\\approx\\frac{\\sum_k t_k\\,PV_k\\,s_k}{\\sum_k t_k\\,PV_k},\\qquad y_T=\\frac{1-d_T}{\\sum_{t\\le T}d_t}=\\frac{\\sum_{t\\le T}d_t\\,f_{t-1,1}}{\\sum_{t\\le T}d_t},\\qquad P_{\\text{dirty}}=P_{\\text{clean}}+C\\,w',
        "language": 'python',
        "code": r"""from math import log

# Cedar curve: spot rates, annual compounding, whole-year maturities.
s1 = 0.03
s2 = 0.035
s3 = 0.04
d1 = 1 / (1 + s1)
d2 = 1 / (1 + s2) ** 2
d3 = 1 / (1 + s3) ** 3
print("Discount factor 1y:", f"{d1:.6f}")
print("Discount factor 2y:", f"{d2:.6f}")
print("Discount factor 3y:", f"{d3:.6f}")
print("3y spot, continuous compounding percent:", f"{log(1 + s3) * 100:.4f}")
print("3y spot, semiannual compounding percent:", f"{2 * ((1 + s3) ** 0.5 - 1) * 100:.4f}")

# A 3-year bond, face 100, 5 percent annual coupon.
cpn = 5.0
price = cpn * d1 + cpn * d2 + (100 + cpn) * d3
print("Bond price on the spot curve:", f"{price:.4f}")

def price_at(y, c):
    return c / (1 + y) + c / (1 + y) ** 2 + (100 + c) / (1 + y) ** 3

print("Bond price at a flat 4 percent:", f"{price_at(0.04, cpn):.4f}")

def solve_yield(p, c):
    lo = -0.05
    hi = 0.30
    for i in range(80):
        mid = (lo + hi) / 2
        if price_at(mid, c) > p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

ytm = solve_yield(price, cpn)
print("Yield to maturity percent:", f"{ytm * 100:.4f}")

# First-order link: yield ~ spot rates weighted by time x present value.
pv1 = cpn * d1
pv2 = cpn * d2
pv3 = (100 + cpn) * d3
blend = (1 * pv1 * s1 + 2 * pv2 * s2 + 3 * pv3 * s3) / (1 * pv1 + 2 * pv2 + 3 * pv3)
print("Duration-weighted spot average percent:", f"{blend * 100:.4f}")

# Coupon effect on one curve.
p_zero = 100 * d3
p_ten = 10 * d1 + 10 * d2 + 110 * d3
print("Price of the 3y zero:", f"{p_zero:.4f}")
print("Yield of the 3y zero percent:", f"{solve_yield(p_zero, 0.0) * 100:.4f}")
print("Price of the 10 percent bond:", f"{p_ten:.4f}")
print("Yield of the 10 percent bond percent:", f"{solve_yield(p_ten, 10.0) * 100:.4f}")

# Forwards and the par yield.
f11 = d1 / d2 - 1
f21 = d2 / d3 - 1
par3 = (1 - d3) / (d1 + d2 + d3)
par_fwd = (d1 * s1 + d2 * f11 + d3 * f21) / (d1 + d2 + d3)
print("Forward 1y1y percent:", f"{f11 * 100:.4f}")
print("Forward 2y1y percent:", f"{f21 * 100:.4f}")
print("Par yield 3y percent:", f"{par3 * 100:.4f}")
print("Par yield as weighted forwards percent:", f"{par_fwd * 100:.4f}")

# Curvature at the yield.
up = price_at(ytm + 0.01, cpn) - price
down = price_at(ytm - 0.01, cpn) - price
print("Price change for +100bp:", f"{up:.4f}")
print("Price change for -100bp:", f"{down:.4f}")

# Day counts: days since 1970-01-01, integer arithmetic only.
def day_number(y, m, d):
    yy = y
    if m <= 2:
        yy = y - 1
    era = yy // 400
    yoe = yy - era * 400
    mp = (m + 9) % 12
    doy = (153 * mp + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468

def days_30_360(y1, m1, dd1, y2, m2, dd2):
    a = dd1
    b = dd2
    if a == 31:
        a = 30
    if b == 31:
        if a == 30:
            b = 30
    return 360 * (y2 - y1) + 30 * (m2 - m1) + (b - a)

act_days = day_number(2026, 8, 10) - day_number(2026, 3, 15)
period_days = day_number(2027, 3, 15) - day_number(2026, 3, 15)
print("Actual days accrued:", act_days)
print("Actual days in the coupon period:", period_days)
w = act_days / period_days
ai = cpn * w
dirty = price * (1 + ytm) ** w
print("Accrual fraction ACT/ACT:", f"{w:.6f}")
print("Accrued interest ACT/ACT:", f"{ai:.4f}")
print("Dirty price ACT/ACT:", f"{dirty:.4f}")
print("Clean price ACT/ACT:", f"{dirty - ai:.4f}")

days30 = days_30_360(2026, 3, 15, 2026, 8, 10)
w30 = days30 / 360
ai30 = cpn * w30
dirty30 = price * (1 + ytm) ** w30
print("30/360 days accrued:", days30)
print("Accrued interest 30/360:", f"{ai30:.4f}")
print("Dirty price 30/360:", f"{dirty30:.4f}")
print("Clean price 30/360:", f"{dirty30 - ai30:.4f}")
print("Accrued difference between conventions:", f"{ai - ai30:.4f}")

# When the model fails: a system accrues this ACT/ACT bond on actual/360.
ai360 = cpn * act_days / 360
print("Accrued interest, wrong ACT/360 basis:", f"{ai360:.4f}")
print("Invoice at the quoted clean price, wrong ACT/360 accrued:", f"{round(dirty - ai, 4) + ai360:.4f}")
print("Invoice overcharge per 100:", f"{ai360 - ai:.4f}")
print("Invoice overcharge on USD 50m face:", f"{(ai360 - ai) * 500000:.0f}")
print("Days accrued the day before the next coupon:", period_days - 1)
print("Accrued the day before the next coupon, ACT/360:", f"{cpn * (period_days - 1) / 360:.4f}")
print("Accrued the day before the next coupon, ACT/ACT:", f"{cpn * (period_days - 1) / period_days:.4f}")""",
        "expected": None,
        "task": 'The desk marks a steeper fictional curve: annually compounded spot rates of 4.00%, 4.50% and 5.00% at one, two and three years. A 3-year bond pays an 8% annual coupon on 15 March, face 100, and is valued just after the 15 March 2026 coupon. Compute its price, its yield to maturity, the duration-weighted average of the spot rates, the 3-year par yield, and the 1y1y and 2y1y forwards. Then, with the yield unchanged, compute the accrued interest and the dirty and clean prices for settlement on 1 October 2026 under actual/actual (ICMA), and the accrued interest had the bond been 30/360. Explain why the yield lies below the 3-year spot rate, and why the clean price fell while the dirty price rose.',
        "solution": "Discount factors: 1/1.04 = 0.961538, 1/1.045^2 = 0.915730, 1/1.05^3 = 0.863838. Price = 8(0.961538) + 8(0.915730) + 108(0.863838) = 108.3126. Bisection gives a yield of 4.9504%; the duration-weighted spot average is 4.9503%, within 0.01bp. Par yield = (1 − 0.863838)/(0.961538 + 0.915730 + 0.863838) = 4.9674%. Forwards: 1y1y = 0.961538/0.915730 − 1 = 5.0024% and 2y1y = 0.915730/0.863838 − 1 = 6.0072%. From 15 March to 1 October 2026 there are 200 actual days in a 365-day period, so w = 0.547945, the accrued interest is 8 × 0.547945 = 4.3836, the dirty price is 108.3126 × 1.049504^0.547945 = 111.2185 and the clean price is 106.8350. On 30/360 the count is 30 × 7 + (1 − 15) = 196 days, so the accrued interest would be 8 × 196/360 = 4.3556. The yield lies below the 3-year spot rate because the 8% coupons put weight on the 1- and 2-year spot rates, which are lower on this rising curve; a 3-year zero would yield exactly 5.00%. The dirty price rose because 200 days of the yield accrued on the full value. The clean price fell from 108.3126 toward 100 because, at a constant yield, a premium bond's quoted price pulls to par as its above-market coupons are used up.",
        "questions": [
            ('A bond pays a 6% annual coupon (6 per 100 face) on 1 April, and its terms specify 30/360 bond basis. For settlement on 16 June of the same year, what accrued interest does the buyer pay per 100 face?', '1.2500', '1.2667', '1.2493', 'Under 30/360 bond basis the count is 30 × (6 − 4) + (16 − 1) = 75 days, so the accrued interest is 6 × 75/360 = 1.2500. The figure 1.2667 uses 76 actual days over 360 (actual/360), and 1.2493 uses 76/365 (actual/actual in a 365-day period). Both apply a convention the bond does not have.'),
            ('Two 5-year bonds from the same issuer are priced off the same upward-sloping spot curve. One pays a 2% coupon and the other a 9% coupon. Which has the higher yield to maturity, and why?', 'The 2% bond: its value sits in the last flow, at the highest spot rate', 'The 9% bond: its larger coupons are reinvested at the higher later rates', 'Neither: both yields equal the 5-year spot rate, the last payment date', "A yield is approximately a time × present-value weighted average of the spot rates. The 2% bond puts nearly all its weight on year 5, where the spot rate is highest, while the 9% bond spreads weight onto the lower early spot rates. Reinvestment assumptions do not enter, because the yield is solved from the price alone. Only a zero-coupon bond's yield equals the 5-year spot rate; on a rising curve both coupon bonds yield less than it, by different amounts, and that difference is the coupon effect."),
            ('Annual discount factors are 0.97, 0.93 and 0.88 for one, two and three years. What is the 3-year par yield for an annual-coupon bond?', '4.32%', '4.35%', '5.68%', 'Par yield = (1 − 0.88)/(0.97 + 0.93 + 0.88) = 0.12/2.78 = 4.3165%. The figure 4.35% is the 3-year spot rate, 0.88^(−1/3) − 1 = 4.3532%. The figure 5.68% is the 2y1y forward, 0.93/0.88 − 1. On a rising curve the order is par yield < spot rate < last forward, because the par yield is a discount-factor-weighted average of the forwards 3.09%, 4.30% and 5.68%.'),
            ('A 3-year spot rate is 4.00% with annual compounding. What is the same discount factor quoted as a continuously compounded rate?', '3.92%', '3.96%', '4.08%', 'One discount factor, 1.04^(−3), gives z = ln(1.04) = 3.9221% under continuous compounding. The figure 3.96% is the semiannual quote, 2 × (1.04^0.5 − 1) = 3.9608%. The figure 4.08% is e^0.04 − 1, which converts in the wrong direction: it treats 4.00% as continuous and asks for the annual equivalent.'),
        ],
        "references": [
            ('U.S. Department of the Treasury 2025 · Treasury yield curve methodology', 'https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology'),
            ('Bank for International Settlements 2005 · Zero-coupon yield curves: technical documentation (BIS Papers No 25)', 'https://www.bis.org/publ/bppdf/bispap25.htm'),
        ],
        "terms": [
            ('Dirty price', 'The full amount a buyer pays for a bond: the present value of all remaining cash flows, including the part of the next coupon already earned by the seller.'),
            ('Accrued interest', "The share of the current coupon earned since the last payment date, measured with the bond's day-count convention. The clean price quoted on screens is the dirty price minus this amount."),
            ('Par yield', 'The coupon rate at which a bond of a given maturity would price at exactly 100 on the curve; it equals a discount-factor-weighted average of the one-period forward rates.'),
        ],
    },
    {
        "id": '30.2',
        "part": 1,
        "title": 'Duration, convexity, DV01 and key-rate risk',
        "objective": 'Compute Macaulay, modified and effective duration, convexity, DV01 and key-rate DV01s for a bond, and judge when the second-order Taylor approximation can be trusted.',
        "principle": r"""Lesson 30.1 showed that price is a decreasing, convex function of yield. This lesson measures that function: its slope (duration), its curvature (convexity), and how its slope splits across the maturities of the curve (key-rate durations).

**Yield durations.** Take a bond with $m$ payments a year, cash flows $CF_k$ at times $t_k=k/m$, and a yield $y$ compounded $m$ times a year, so that $P(y)=\sum_k CF_k(1+y/m)^{-k}$. Write $PV_k=CF_k(1+y/m)^{-k}$. Then:
- **Macaulay duration** is the present-value-weighted average time to payment, $D_{\text{mac}}=\sum_k t_k\,PV_k/P$, in years.
- **Modified duration** is the price's relative slope, $D_{\text{mod}}=-P'(y)/P=D_{\text{mac}}/(1+y/m)$. A change of 0.01 in $y$ moves the price by about $D_{\text{mod}}$ percent.
- **Convexity** is the relative curvature, $C=P''(y)/P=\sum_k t_k\,(t_k+1/m)\,PV_k\big/\big[P\,(1+y/m)^2\big]$, in years squared. The term $t_k+1/m$ comes from differentiating $(1+y/m)^{-k}$ twice, so the formula depends on the compounding frequency. A convexity figure is meaningless without the frequency of the yield it was taken against.
- **DV01** (PV01, or the price value of a basis point) is the price change for a 1bp move, $\text{DV01}=D_{\text{mod}}\times P\times0.0001$, here per 100 face. Unlike durations, DV01s add across positions, which is why desks set limits and hedges in DV01.

Each of these measures a shift in the bond's own yield. Across bonds with different yields, a shift in "the yield" means a different curve move for each bond. Lesson 30.8 replaces the yield with a shift of the whole spot curve (Fisher–Weil).

**The Taylor approximation and its failures.** Expanding to second order,
$$\frac{\Delta P}{P}\approx-D_{\text{mod}}\,\Delta y+\tfrac12\,C\,(\Delta y)^2.$$
The error is of order $(\Delta y)^3$, so it is negligible for a few basis points and material for a few hundred. With positive convexity the duration-only estimate is too pessimistic in both directions: it overstates the loss when yields rise and understates the gain when they fall. Two situations break the approximation outright:
- **Large moves.** The cubic term grows quickly. Reprice the bond in full for stress scenarios rather than extrapolating a Taylor polynomial.
- **Cash flows that depend on rates.** A callable bond is likely to be called when yields fall, which caps its price. A mortgage-backed security prepays faster when rates fall and slower when they rise. Their cash flows are not fixed, so the yield formulas do not apply. Their curvature can be negative over some range, with gains smaller than losses for equal moves.

**Effective duration and convexity.** For such instruments, and as a check on any analytic formula, bump the curve and reprice with the full model, letting cash flows respond:
$$D_{\text{eff}}=\frac{P_--P_+}{2P\,h},\qquad C_{\text{eff}}=\frac{P_-+P_+-2P}{P\,h^2},$$
where $P_\pm$ are the prices after shifts of $\pm h$. For fixed cash flows these reproduce the analytic values. For a callable bond they are the only meaningful numbers, and they are only as good as the prepayment or exercise model inside the repricing.

**Key-rate durations (Ho 1992).** One number cannot describe exposure to a curve that twists. Choose key maturities $\kappa_1<\dots<\kappa_J$. The $j$-th key-rate shift is a tent: one basis point at $\kappa_j$, falling linearly to zero at the neighbouring keys, and flat beyond the first and last keys. The tents sum to one at every maturity, so a parallel 1bp shift is exactly the sum of the $J$ key-rate shifts. To first order, the key-rate DV01s therefore add up to the parallel DV01. Any curve scenario specified at the keys maps to a P&L estimate,
$$\Delta P\approx-\sum_j \text{KRDV01}_j\,\Delta r_j\ (\text{in bp}),$$
and a hedge that offsets each bucket is protected against any curve move that is linear between keys. Bucket results depend on which rate is bumped (zero, par or forward), on its compounding, and on the key grid. Report all three choices.

**Level, slope and curvature (Litterman and Scheinkman 1991).** Applying principal components to the covariance of yield changes at several maturities, Litterman and Scheinkman found that three factors explain most of the variation in Treasury bond returns. They named the factors by their shapes:
- **level** moves all maturities in the same direction by similar amounts;
- **steepness** moves short and long maturities in opposite directions;
- **curvature** moves the middle against both ends.

A portfolio's exposure to a factor is the dot product of its key-rate DV01 vector with the factor's loadings at the same keys. A position that is DV01-neutral has no level exposure but can still be long steepness. Factor shapes and their share of variance are estimates from a sample, and they change across rate regimes.

**Evidence.** Theoretical: duration, convexity, DV01 and key-rate DV01s are derivatives of a pricing formula, and the Taylor errors follow from it. The note, the curves, the hedge and the scenarios below are synthetic. The level, slope and curvature factors are historical observations: Litterman and Scheinkman (1991) estimated them from Treasury data, and their shapes are sample estimates.""",
        "case": r"""Cedar Capital's rates desk holds USD 10 million face of a fictional 5-year note with a 6% coupon paid semiannually (3 per 100 every six months). It is valued on a coupon date, so there is no accrued interest, at a yield of 5.00% compounded semiannually.

**Step 1: price and durations.** Discounting the ten flows with $d_k=1.025^{-k}$ gives a price of 104.3760. The Macaulay duration is 4.4084 years. Modified duration is $D_{\text{mod}}=4.4084/1.025=4.3009$. Convexity is 22.079 years squared, measured against the semiannually compounded yield.
$$\text{DV01}=4.3009\times104.3760\times0.0001=0.044891\ \text{per 100 face},$$
which is USD 4,489 per basis point on USD 10 million face.

**Step 2: Taylor against full repricing.**
- **+100bp:** the actual change is $-4.3760$. Duration alone predicts $-4.4891$, and adding convexity gives $-4.3739$.
- **−100bp:** the actual change is $+4.6066$. Duration alone predicts $+4.4891$, and with convexity the estimate is $+4.6043$.
- **+300bp:** the actual change is $-12.4869$. Duration alone predicts $-13.4673$, and with convexity $-12.4302$.
- **−300bp:** the actual change is $+14.5666$. Duration alone predicts $+13.4673$, and with convexity $+14.5043$.

At 100bp the convexity term removes almost all the error: the residual is about 0.002 per 100. At 300bp the duration-only error is close to 1 point, and even with convexity the residual is about 0.06 per 100, or USD 6,000 on the position. That residual is the cubic term at work. The duration-only estimate is too pessimistic on both sides, as positive convexity implies.

**Step 3: effective measures.** Repricing at $\pm1$bp gives an effective duration of 4.3009 and an effective convexity of 22.079, the analytic values. The cash flows are fixed, so the bump measures the same derivative. For a callable bond the two would differ, and only the bumped numbers would be meaningful.

**Step 4: key-rate DV01s.** Place keys at 1, 2, 3 and 5 years on a flat 5.00% zero curve (semiannual compounding, which reproduces the price above) and bump each tent by 1bp, using central differences. Per 100 face, the key-rate DV01s are:
- 0.000625 at 1 year;
- 0.001058 at 2 years;
- 0.002471 at 3 years;
- 0.040737 at 5 years.

Their sum is 0.044891, the parallel DV01. Of that total, 90.7% sits in the 5-year bucket, because the principal is repaid there. The flows at 3.5, 4 and 4.5 years are split between the 3- and 5-year tents.

**Step 5: a steepener.** Lower the 2-year key rate by 10bp and raise the 5-year key rate by 10bp. The key-rate estimate is $-(0.001058\times(-10)+0.040737\times10)=-0.3968$ per 100. A full reprice on the shifted curve gives $-0.3957$, or $-$USD 39,572 on the position. A hedge sized only on parallel DV01, such as shorting enough 2-year notes to offset USD 4,489 per bp, would leave this position heavily exposed to the steepener, because the hedge's DV01 sits in the 2-year bucket and the bond's sits in the 5-year one.""",
        "workflow": r"""**QuantLib.** `BondFunctions` computes yield-based risk from an `InterestRate` that carries the day count, compounding and frequency (QuantLib 1.44):

```python
import QuantLib as ql

today = ql.Date(15, 6, 2026)
ql.Settings.instance().evaluationDate = today
schedule = ql.Schedule(today, ql.Date(15, 6, 2031), ql.Period(ql.Semiannual),
                       ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                       ql.DateGeneration.Backward, False)
dc = ql.ActualActual(ql.ActualActual.ISMA, schedule)
bond = ql.FixedRateBond(0, 100.0, schedule, [0.06], dc)
rate = ql.InterestRate(0.05, dc, ql.Compounded, ql.Semiannual)
ql.BondFunctions.cleanPrice(bond, rate)                          # 104.3760
ql.BondFunctions.duration(bond, rate, ql.Duration.Macaulay)      # 4.4084
ql.BondFunctions.duration(bond, rate, ql.Duration.Modified)      # 4.3009
ql.BondFunctions.convexity(bond, rate)                           # 22.079
ql.BondFunctions.basisPointValue(bond, rate)                     # -0.044879
```

Note the last line. QuantLib's basis-point value is the second-order Taylor estimate of the price change for a 1bp rise in yield: $-D_{\text{mod}}P\times10^{-4}+\tfrac12CP\times10^{-8}=-0.044891+0.000012=-0.044879$, which agrees with a full 1bp reprice to eight decimals. It is negative for a long position, and it includes the convexity term. The central-difference DV01 of 0.044891 is $D_{\text{mod}}P\times10^{-4}$, quoted as a positive number, because the convexity terms of the up and down bumps cancel. State the sign and the bump with every DV01.

For key rates, wrap a base curve in `ql.PiecewiseZeroSpreadedTermStructure(base_handle, [ql.QuoteHandle(q) for q in quotes], key_dates)`. Attach a `ql.DiscountingBondEngine` and move one `ql.SimpleQuote` at a time by $\pm1$bp. Those spreads are added to continuously compounded zero rates, so on this bond they sum to 0.046013, which is 1.025 times the semiannual figure. Both numbers are right; they measure different bumps.

**Factors.** With a matrix `dy` of daily yield changes (rows are days, columns are key maturities), `vals, vecs = np.linalg.eigh(np.cov(dy, rowvar=False))` returns eigenvalues in ascending order. The last three columns of `vecs` are the candidate level, slope and curvature loadings. Their signs are arbitrary, so normalize each, for example so that the level loading sums to a positive number.

**Diagnostics.**
- The key-rate DV01s must sum to the parallel DV01 to within the bump's second-order error. If they do not, the tents do not sum to one, or the curve's interpolation is moving points you did not bump.
- Use central differences and check that the results are stable from 1bp to 10bp. For instruments with embedded options, too small a bump picks up the model's numerical noise, and too large a bump picks up curvature.
- For every stress scenario, compare the Taylor estimate with a full reprice. Report the full reprice whenever the gap matters.
- Recompute DV01 at the stressed level. After a 300bp rise this bond's duration is lower, and a hedge sized at the old DV01 is now too large.

**Failure modes.**
- Quoting convexity without its units and compounding, or mixing per-100 and per-position DV01.
- Hedging a callable or prepayable position with its yield duration.
- Treating DV01 neutrality as curve neutrality (Step 5).
- Assuming the factor shapes estimated in one rate regime hold in the next.

**When the model fails.** A DV01 hedge assumes that every yield moves by the same amount, and Step 5's warning can be made exact. Hedge the note with a 2-year zero-coupon bond on the same flat curve, whose DV01 is 0.017677 per 100 face, by shorting USD 25.3950 million face of it, so that the hedge offsets the position's USD 4,489 per basis point. The book's total DV01 is now zero. Under Step 5's steepener the note loses USD 39,572, and the hedge loses another USD 44,946, because the 2-year rate fell 10bp and the desk is short the 2-year bond. The hedged book loses USD 84,517, 2.14 times the unhedged loss. It is not flat: it is short USD 4,383 per basis point in the 2-year bucket and long USD 4,074 in the 5-year bucket, a position that gains when the curve flattens and loses when it steepens. The total DV01 hides that, and the key-rate profile of the hedged book shows it at once. A hedge instrument in the 5-year bucket would have removed most of it, and one hedge per bucket would have removed it to first order.

**What to report.** Give price, modified and effective duration, convexity with units, DV01 per 100 face and per position with its sign convention, and key-rate DV01s with the key grid, bumped rate and compounding. Add a full-reprice stress table for the moves your limits cover.""",
        "formula": 'D_{\\text{mod}}=\\frac{D_{\\text{mac}}}{1+y/m},\\qquad C=\\frac{1}{P}\\frac{\\partial^2P}{\\partial y^2},\\qquad \\frac{\\Delta P}{P}\\approx-D_{\\text{mod}}\\,\\Delta y+\\tfrac12C(\\Delta y)^2,\\qquad \\text{DV01}=D_{\\text{mod}}\\,P\\times10^{-4}=\\sum_j\\text{KRDV01}_j',
        "language": 'python',
        "code": r"""# A 5-year note, face 100, 6 percent coupon paid semiannually (3 per period).
# Yield 5 percent with semiannual compounding; valued on a coupon date.
y = 0.05
cpn = 3.0
n = 10

def flow(k):
    if k == n:
        return cpn + 100
    return cpn

def price_y(yy):
    total = 0.0
    for k in range(1, n + 1):
        total += flow(k) / (1 + yy / 2) ** k
    return total

p = price_y(y)
print("Price per 100:", f"{p:.4f}")

mac = 0.0
cx = 0.0
for k in range(1, n + 1):
    pv = flow(k) / (1 + y / 2) ** k
    mac += (k / 2) * pv
    cx += (k / 2) * ((k + 1) / 2) * pv
mac = mac / p
mod = mac / (1 + y / 2)
conv = cx / p / (1 + y / 2) ** 2
dv01 = mod * p * 0.0001
print("Macaulay duration years:", f"{mac:.4f}")
print("Modified duration:", f"{mod:.4f}")
print("Convexity years squared:", f"{conv:.3f}")
print("DV01 per 100 face:", f"{dv01:.6f}")
face = 10000000
print("DV01 on USD 10m face:", f"{dv01 / 100 * face:.0f}")

# Taylor approximation against full repricing.
def report(bp):
    dy = bp / 10000
    actual = price_y(y + dy) - p
    first = -mod * p * dy
    second = first + 0.5 * conv * p * dy * dy
    print("Move", bp, "bp, actual change:", f"{actual:.4f}")
    print("Move", bp, "bp, duration only:", f"{first:.4f}")
    print("Move", bp, "bp, duration plus convexity:", f"{second:.4f}")

report(100)
report(-100)
report(300)
report(-300)

# Effective duration and convexity by bump-and-reprice (1bp).
h = 0.0001
p_dn = price_y(y - h)
p_up = price_y(y + h)
print("Effective duration:", f"{(p_dn - p_up) / (2 * p * h):.4f}")
print("Effective convexity:", f"{(p_dn + p_up - 2 * p) / (p * h * h):.3f}")

# Key-rate DV01s: tent-shaped 1bp bumps of a flat 5 percent zero curve
# (semiannual compounding) at key maturities 1, 2, 3 and 5 years.
keys = [1.0, 2.0, 3.0, 5.0]

def tent(i, t):
    last = len(keys) - 1
    if i == 0:
        if t <= keys[0]:
            return 1.0
        if t < keys[1]:
            return (keys[1] - t) / (keys[1] - keys[0])
        return 0.0
    if i == last:
        if t >= keys[last]:
            return 1.0
        if t > keys[last - 1]:
            return (t - keys[last - 1]) / (keys[last] - keys[last - 1])
        return 0.0
    if t > keys[i - 1]:
        if t <= keys[i]:
            return (t - keys[i - 1]) / (keys[i] - keys[i - 1])
    if t > keys[i]:
        if t < keys[i + 1]:
            return (keys[i + 1] - t) / (keys[i + 1] - keys[i])
    return 0.0

def price_shift(b0, b1, b2, b3):
    total = 0.0
    for k in range(1, n + 1):
        t = k / 2
        bump = b0 * tent(0, t) + b1 * tent(1, t) + b2 * tent(2, t) + b3 * tent(3, t)
        z = y + bump / 10000
        total += flow(k) / (1 + z / 2) ** k
    return total

kr1 = (price_shift(-1, 0, 0, 0) - price_shift(1, 0, 0, 0)) / 2
kr2 = (price_shift(0, -1, 0, 0) - price_shift(0, 1, 0, 0)) / 2
kr3 = (price_shift(0, 0, -1, 0) - price_shift(0, 0, 1, 0)) / 2
kr5 = (price_shift(0, 0, 0, -1) - price_shift(0, 0, 0, 1)) / 2
print("Key-rate DV01 1y:", f"{kr1:.6f}")
print("Key-rate DV01 2y:", f"{kr2:.6f}")
print("Key-rate DV01 3y:", f"{kr3:.6f}")
print("Key-rate DV01 5y:", f"{kr5:.6f}")
print("Sum of key-rate DV01s:", f"{kr1 + kr2 + kr3 + kr5:.6f}")

# Steepener: 2y key rate -10bp, 5y key rate +10bp.
approx = -(kr2 * -10 + kr5 * 10)
full = price_shift(0, -10, 0, 10) - p
print("Steepener, key-rate estimate per 100:", f"{approx:.4f}")
print("Steepener, full reprice per 100:", f"{full:.4f}")
print("Steepener, full reprice on USD 10m:", f"{full / 100 * face:.0f}")
print("Share of DV01 in the 5y bucket percent:", f"{kr5 / (kr1 + kr2 + kr3 + kr5) * 100:.1f}")

# When the model fails: a DV01-neutral hedge with a 2-year zero, under the same steepener.
pz = 100 / (1 + y / 2) ** 4
dvz = 2 / (1 + y / 2) * pz * 0.0001
hedge_face = dv01 / dvz * face
print("2y zero DV01 per 100 face:", f"{dvz:.6f}")
print("Short face of the 2y zero for a DV01-neutral hedge, USD million:", f"{hedge_face / 1000000:.4f}")
hedge_pnl = -(100 / (1 + (y - 0.001) / 2) ** 4 - pz) / 100 * hedge_face
book_pnl = full / 100 * face + hedge_pnl
print("Steepener, P&L of the short 2y zero:", f"{hedge_pnl:.0f}")
print("Steepener, P&L of the hedged book:", f"{book_pnl:.0f}")
print("Hedged loss over unhedged loss:", f"{book_pnl / (full / 100 * face):.2f}")
print("Hedged book, 2y bucket DV01 in USD per bp:", f"{(kr2 * face - dvz * hedge_face) / 100:.0f}")
print("Hedged book, 5y bucket DV01 in USD per bp:", f"{kr5 * face / 100:.0f}")""",
        "expected": None,
        "task": 'The desk now prices a fictional 7-year note with a 4% coupon paid semiannually, at a 6.00% yield compounded semiannually, on a coupon date. Compute its price, Macaulay and modified duration, convexity and DV01 per 100 face. Compare the actual price change for ±200bp with the duration-only and the duration-plus-convexity estimates. Then compute key-rate DV01s with keys at 2, 5 and 7 years on a flat 6.00% zero curve (semiannual compounding, tent bumps of 1bp, central differences) and check that they sum to the DV01. Explain why the duration-only error is larger for the fall than for the rise, and why this discount note has a smaller share of its DV01 outside the 7-year bucket than a 6% par note of the same maturity would.',
        "solution": "The price is 88.7039. Macaulay duration is 6.1113 years, modified duration is 6.1113/1.03 = 5.9333, and convexity is 41.229 years squared. DV01 = 5.9333 × 88.7039 × 0.0001 = 0.052630 per 100. For +200bp the actual change is −9.8302 against −10.5261 from duration alone and −9.7946 with convexity. For −200bp the actual change is +11.2961 against +10.5261 and +11.2575. Duration alone misses by 0.696 on the rise and 0.770 on the fall; with convexity the residuals shrink to −0.036 and +0.039. The key-rate DV01s are 0.002155 (2y), 0.003400 (5y) and 0.047075 (7y), which sum to 0.052630. The duration-only error is the convexity term plus higher-order terms. For a bond with positive cash flows the third derivative of price is negative, so the cubic term adds to the gain when yields fall and offsets part of the convexity term when they rise; the fall therefore leaves the larger error. On the second point: the 2- and 5-year buckets carry (0.002155 + 0.003400)/0.052630 = 10.6% of this note's DV01. The same calculation for a 6% par note gives 14.8%, because larger coupons put more present value, and so more DV01, on the early cash flows. A hedge placed only at 7 years is therefore closer for the discount note, but it is exact for neither when the curve twists.",
        "questions": [
            ('A position holds USD 20 million face of a bond priced at 98.50 per 100 with modified duration 7.2. What is its DV01 in USD per basis point?', 'USD 14,184', 'USD 14,400', 'USD 141,840', 'DV01 = D_mod × market value × 0.0001 = 7.2 × (0.985 × 20,000,000) × 0.0001 = USD 14,184. The figure USD 14,400 applies duration to face value instead of market value. USD 141,840 uses 0.001 (10bp) instead of 0.0001 for one basis point.'),
            ("A bond has modified duration 6.0 and convexity 50 (years squared, against its own yield's compounding). Using the second-order approximation, what is its percentage price change if its yield rises by 200bp?", '−11.0%', '−12.0%', '−13.0%', 'ΔP/P ≈ −6.0 × 0.02 + 0.5 × 50 × 0.02² = −0.12 + 0.01 = −11.0%. The figure −12.0% is duration alone and ignores convexity. The figure −13.0% subtracts the convexity term instead of adding it; positive convexity always improves on the linear estimate, whichever way yields move.'),
            ("A book's key-rate DV01s (USD per bp, positive = gains when that rate falls) are 1,000 at 2 years, 3,000 at 5 years and 6,000 at 10 years. The curve steepens: 2-year −20bp, 5-year unchanged, 10-year +20bp. What is the approximate P&L?", '−USD 100,000', 'USD 0, since the moves offset', '−USD 140,000', 'ΔP ≈ −Σ KRDV01 × Δr = −(1,000 × (−20) + 3,000 × 0 + 6,000 × 20) = 20,000 − 120,000 = −USD 100,000. The moves cancel only for a book with equal DV01 at both ends, which this book does not have. −USD 140,000 adds the 2-year term with the wrong sign, treating the fall in the 2-year rate as a loss.'),
            ('A callable corporate bond and a non-callable bond have the same yield-based modified duration today. Rates fall by 150bp. Why does the callable bond typically gain less?', 'Calls become likely, capping price and shortening its cash flows', 'Its convexity is higher, so the Taylor estimate overstates gains', 'Its DV01 is measured per 100 face rather than per position', "When rates fall, the issuer is more likely to call at the call price. That caps the bond's value and replaces long cash flows with an early redemption, so effective duration falls and convexity can turn negative. The yield-based duration assumes fixed cash flows and misses this. Higher positive convexity would make it gain more, not less, and the DV01 units are a reporting choice with no effect on value."),
        ],
        "references": [
            ('Ho 1992 · Key Rate Durations: Measures of Interest Rate Risks', 'https://doi.org/10.3905/jfi.1992.408049'),
            ('Litterman & Scheinkman 1991 · Common Factors Affecting Bond Returns', 'https://doi.org/10.3905/jfi.1991.692347'),
            ('Redington 1952 · Review of the Principles of Life-office Valuations', 'https://doi.org/10.1017/S0020268100052811'),
        ],
        "terms": [
            ('DV01', "The change in a position's value for a one-basis-point change in rates. It is quoted per 100 face or per position, and a sign convention must be stated; DV01s add across positions."),
            ('Key-rate duration', 'Sensitivity to a tent-shaped rate shift centred on one key maturity. The tents sum to a parallel shift, so key-rate DV01s add up to the total DV01.'),
            ('Negative convexity', 'A price curve that bends the wrong way: gains for falling rates are smaller than losses for rising rates of equal size. Callable bonds and mortgage-backed securities can show it.'),
        ],
    },
    {
        "id": '30.3',
        "part": 1,
        "title": 'Bootstrapping zero curves and choosing the interpolation',
        "objective": 'Bootstrap discount factors from deposit and par quotes, compare interpolation on zero rates, log discount factors and monotone convex forwards, and use the forward curve to diagnose a bad curve.',
        "principle": r"""Lesson 2.33 bootstrapped three annual par yields whose coupon dates fell exactly on the curve's nodes, so every step had a closed form and no interpolation was needed. A production curve has none of that luck. Its quotes come with different conventions, some cash flows fall between quoted maturities, and pricing needs a discount factor on every date. The bootstrap and the interpolation therefore become one object, and the forward curve is how you check it.

**Each quote is one equation in discount factors.**
- **Deposit:** a simple rate $r$ over an accrual fraction $\tau$ (actual days over 360 for an ACT/360 quote) gives $d(T)=1/(1+r\tau)$.
- **Par bond or par swap:** with fixed-leg accrual fractions $\tau_i$ and payment dates $t_1,\dots,t_n=T$, a par rate $y$ satisfies $y\sum_i\tau_i\,d(t_i)+d(T)=1$. Lesson 30.7 shows that the same equation holds for a single-curve par swap.
- **Zero-coupon bond at price $Z$ per unit face:** $d(T)=Z$.

Sort the instruments by maturity and make each maturity a node. If every earlier payment date is already a node, each equation has one unknown and solves in closed form, as in Lesson 2.33.

**Off-node cash flows couple the bootstrap to the interpolation.** Suppose a semiannual bond pays at 2.5 years but the nodes are at 2 and 3 years. Then $d(2.5)$ is an interpolation between $d(2)$, which is known, and $d(3)$, which is the unknown being solved. The equation for $d(3)$ is now nonlinear and needs a one-dimensional root search. Change the interpolation and the bootstrapped node values change too. QuantLib's piecewise curves run this iteration internally, which is why the interpolation is a template parameter of the curve rather than a setting applied after it is built.

**Interpolation choices.** Write $z(t)$ for the continuously compounded zero rate, so $\ln d(t)=-z(t)\,t$. The instantaneous forward is
$$f(t)=-\frac{d\ln d(t)}{dt}=z(t)+t\,z'(t).$$
Each choice of what to interpolate implies a forward curve.
- **Linear on log discount factors.** Within each interval, $\ln d$ is linear, so $f$ is constant: the forwards are piecewise flat, equal to $\ln(d_i/d_{i+1})/(t_{i+1}-t_i)$. This is local, and forwards stay positive whenever the node discount factors decline. The forward jumps at each node.
- **Linear on zero rates.** With slope $g_i$ on $[t_i,t_{i+1}]$, $f(t)=z_i+g_i(2t-t_i)$, so the forward rises at twice the zero curve's slope within the interval. At a node $t_i$ it jumps by $t_i(g_i-g_{i-1})$. If the zero curve flattens at a node, the forward drops there, and the jump is multiplied by $t_i$, so it grows with maturity. On a concave curve the result is a sawtooth.
- **Cubic splines on zero rates.** Smooth, but not local: a change in one quote moves the curve everywhere, and the spline can overshoot into negative or oscillating forwards.
- **Monotone convex (Hagan and West 2006).** Hagan and West assess methods by whether forwards are positive and continuous, whether the method is local, and whether the hedges it implies are stable. Their monotone convex method builds the instantaneous forward curve directly. Each interval's forward integrates to the bootstrapped discrete forward, so the inputs reprice. The forwards are continuous at the nodes, and positivity and monotonicity are preserved where the discrete forwards allow. The U.S. Treasury has fitted its par yield curve with a monotone convex method since December 2021.

**Why the forward curve is the diagnostic.** A zero rate is an average of forwards, $z(t)=\frac1t\int_0^t f(u)\,du$. Averaging hides interpolation artefacts, and differentiation exposes them; Lesson 2.33 showed that a small error in a long spot rate is multiplied in the forward. A zero curve that looks smooth can still misprice anything that depends on forwards: a forward rate agreement, a floating leg (Lesson 30.7), a forward-starting swap or a cash flow between nodes. It also generates key-rate hedges (Lesson 30.2) that flip sign from one bucket to the next.

**The checks, in order.**
- Reprice every input instrument to within 1e-8 per 100 of face. Failing this check means the curve is wrong, whatever it looks like.
- Check that node-to-node forwards are positive (unless the market itself has negative rates) and plausible. They do not depend on the interpolation when the nodes are payment dates, so a sawtooth there points to a bad or stale quote, not to the method.
- Plot instantaneous or 1-month forwards on a daily grid and look for jumps and sawtooth patterns the quotes do not justify.
- Test locality: bump each quote by 1bp and see which parts of the curve move.

**Evidence.** Theoretical: the bootstrap equations and the forward curve each interpolation implies are exact algebra, and the assessment of methods follows Hagan and West (2006). The quotes, the curves built from them and the later 5-year quote used below are synthetic. That the Treasury fits its par curve with a monotone convex method rests on its published methodology.""",
        "case": r"""Cedar Capital's rates desk builds its curve from four quotes: a 1-year zero at 3.00% (annual compounding) and annual-coupon par yields of 3.50%, 3.95% and 4.25% at 2, 3 and 4 years. Each accrual period is exactly one year.

**Step 1: bootstrap.** The discount factors are $d_1=1/1.03=0.970874$ and $d_2=(1-0.035\times0.970874)/1.035=0.933352$, then $d_3=0.889642$ and $d_4=0.845334$ by the same rule. Each par bond reprices to 100.00000000. The 1-year point quoted the way a money market would quote it, as an ACT/360 deposit over 365 days, is $(1/d_1-1)\times360/365=2.9589\%$. That is the same discount factor under another convention, and a curve builder that read 2.9589 as an annual zero rate would misprice everything beyond it.

**Step 2: zero rates and node forwards.** The annually compounded zero rates are 3.0000%, 3.5088%, 3.9748% and 4.2901%. Continuously compounded, the 2-, 3- and 4-year rates are 3.4486%, 3.8979% and 4.2006%. The one-year forwards between nodes are 4.0201% (1y to 2y), 4.9132% (2y to 3y) and 5.2415% (3y to 4y). The smallest node forward is the 3.0000% first year, so all are positive and rising. No interpolation has been used yet.

**Step 3: interpolate between nodes.** Two methods agree at every node and differ between them.
- **Linear on continuous zero rates:** at 2.5 years the zero rate is 3.6733% and the discount factor is 0.912259; at 3.5 years the discount factor is 0.867862.
- **Linear on log discount factors:** at 2.5 years the discount factor is 0.911235 (zero rate 3.7182%); at 3.5 years it is 0.867205.

The one-year forward from 2.5 to 3.5 years, compounded annually, is $f=0.912259/0.867862-1=5.1157\%$ under linear zeros and $f=0.911235/0.867205-1=5.0772\%$ under log-linear discount factors. The gap is 3.85bp. On a payment of USD 1 million due at 2.5 years, the present values differ by USD 1,024. Both curves reprice all four inputs exactly.

**Step 4: the forward curves.** All instantaneous forwards in this step are continuously compounded. Under linear zeros, the instantaneous forward rises from 4.3471% just after 2 years to 5.2455% just before 3 years, then drops to 4.8060% just after 3 years. That is a fall of 43.95bp, on a curve whose node forwards are all rising. The cause is the slope of the zero curve, which falls from 0.4492% a year on the 2-to-3-year interval to 0.3027% on the next, and the jump formula multiplies that change by $t_i=3$. Under log-linear discount factors the forward is flat at 4.7963% on the 2-to-3-year interval and steps up to 5.1088% on the next. These are the annually compounded node forwards of 4.9132% and 5.2415% restated in continuous compounding. That is cruder, but it never contradicts the ordering of the node forwards.

**Step 5: reading it.** The node forwards in Step 2 come from the quotes alone. Everything in Steps 3 and 4 is a modelling choice that the quotes do not constrain. An instrument whose cash flows sit at the nodes is priced identically by both curves. A semiannual bond, a forward rate agreement from 2.5 to 3.5 years, or any off-node payment is priced differently. The desk should therefore choose the interpolation before it sees which answer it prefers, and report it with every price.""",
        "workflow": r"""**QuantLib.** Build a piecewise curve from rate helpers and pick the interpolation by class. The recipe reproduces Steps 1 and 3 (QuantLib 1.44), using 30/360 so that each period is exactly one year:

```python
import QuantLib as ql

today = ql.Date(15, 6, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Thirty360(ql.Thirty360.BondBasis)
helpers = []
for years, coupon in [(1, 0.03), (2, 0.035), (3, 0.0395), (4, 0.0425)]:
    sched = ql.Schedule(today, today + ql.Period(years, ql.Years), ql.Period(ql.Annual),
                        ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                        ql.DateGeneration.Backward, False)
    helpers.append(ql.FixedRateBondHelper(ql.QuoteHandle(ql.SimpleQuote(100.0)), 0, 100.0,
                                          sched, [coupon], dc))
for cls in (ql.PiecewiseLinearZero, ql.PiecewiseLogLinearDiscount, ql.PiecewiseConvexMonotoneForward):
    curve = cls(today, helpers, dc)
    print(cls.__name__, curve.discount(2.5),
          curve.forwardRate(2.5, 3.5, ql.Compounded, ql.Annual).rate())
```

The first two lines of output reproduce 0.912259 with 5.1157% and 0.911235 with 5.0772%. QuantLib's monotone convex curve, with its default settings, gives 0.911880 and 5.1207%, and its instantaneous forward is continuous at 3 years. That makes three defensible curves and three forward prices for the same quotes. A 1-year par bond with a 3% coupon stands in for the 1-year zero. Production curves use `ql.DepositRateHelper` for money-market quotes and `ql.SwapRateHelper` for swaps, each with its own calendar, day count and settlement lag.

**Without QuantLib.** `numpy.interp` on log discount factors gives a transparent baseline. `scipy.interpolate.PchipInterpolator` is local and preserves the monotonicity of whatever you interpolate. Applied to zero rates, that does not guarantee positive forwards: on a falling zero curve, $f=z+t\,z'$ can turn negative. Applied to $-\ln d(t)$, which rises between nodes when the node forwards are positive, it keeps the instantaneous forwards non-negative. `scipy.interpolate.CubicSpline` is smooth and global; check its forwards before trusting it. With off-node instruments, wrap each node in `scipy.optimize.brentq` and reprice the instrument through the interpolation inside the objective.

**Diagnostics to automate.**
- **Repricing.** Every input should reprice to within 1e-8 per 100. Make this a unit test, not a chart.
- **Forwards.** Compute instantaneous and 1-month forwards on a daily grid. Flag any negative value and any jump at a node larger than a tolerance you set from the bid–ask spread of the quotes.
- **Locality.** Bump each quote by 1bp and record which nodes and intervals move. A local method should move only the neighbouring intervals.
- **Day one against day two.** Rebuild yesterday's curve with today's code. A change in the forwards that no quote explains is a code or data change.

**Failure modes.**
- Reading a money-market rate as an annual zero rate, or a semiannual par yield as an annual one.
- Interpolating zero rates linearly and reading the resulting sawtooth forwards as a market view.
- A global spline that turns one stale quote into oscillations along the whole curve.
- Extrapolating flat zeros beyond the last quote without saying so. Flat zeros imply flat forwards there, which is a strong assumption for 30-year cash flows.

**When the model fails.** Every check above concerns the quoted range; beyond the last quote the curve is assumption only. Suppose a 5-year par quote of 4.45% arrives later, the quote that Lesson 30.9 adds to the Cedar set, and use it as a hold-out. Holding the continuously compounded 4-year zero rate of 4.2006% flat gives a 5-year discount factor of 0.810560 and an implied 5-year par yield of 4.2573%, 19.27bp below the quote, and it overvalues a payment of USD 1 million due in 5 years by USD 8,209. Holding the last forward flat instead gives 4.4293%, a miss of 2.07bp. Both rules reprice all four inputs exactly, so the repricing test cannot tell them apart. The warning was visible before the quote arrived. With log-linear discount factors inside the quotes, the forward on the last interval is 5.1088%, and flat zeros beyond 4 years drop it to 4.2006%, a fall of 90.82bp on a curve whose node forwards had risen at every step. Extending the forward plot past the last node is the diagnostic that would have caught it.

**What to report.** List the quote set with times and sources, the instrument conventions, the interpolation and extrapolation rules, the repricing errors, the minimum forward, and the largest forward jump at a node. When you rebuild an official curve, as in the Treasury case, list every choice that the publisher's description leaves open.""",
        "formula": "1=y_T\\sum_{i}\\tau_i\\,d(t_i)+d(T),\\qquad f(t)=-\\frac{d\\ln d(t)}{dt}=z(t)+t\\,z'(t),\\qquad \\Delta f(t_i)=t_i\\,(g_i-g_{i-1})\\ \\text{(linear zeros)}",
        "language": 'python',
        "code": r"""from math import log, exp

# Cedar curve quotes: a 1-year zero (annual compounding) and annual-coupon
# par yields at 2, 3 and 4 years. Accrual periods are exactly one year.
z1 = 0.03
p2 = 0.035
p3 = 0.0395
p4 = 0.0425

# Bootstrap: each par bond adds one unknown discount factor.
d1 = 1 / (1 + z1)
d2 = (1 - p2 * d1) / (1 + p2)
d3 = (1 - p3 * (d1 + d2)) / (1 + p3)
d4 = (1 - p4 * (d1 + d2 + d3)) / (1 + p4)
print("Discount factor 1y:", f"{d1:.6f}")
print("Discount factor 2y:", f"{d2:.6f}")
print("Discount factor 3y:", f"{d3:.6f}")
print("Discount factor 4y:", f"{d4:.6f}")

# Check 1: every input reprices exactly.
print("Repriced 2y par bond:", f"{100 * (p2 * (d1 + d2) + d2):.8f}")
print("Repriced 3y par bond:", f"{100 * (p3 * (d1 + d2 + d3) + d3):.8f}")
print("Repriced 4y par bond:", f"{100 * (p4 * (d1 + d2 + d3 + d4) + d4):.8f}")

# The same 1-year discount factor as an ACT/360 money-market quote over 365 days.
print("1y deposit-equivalent rate ACT/360 percent:", f"{(1 / d1 - 1) * 360 / 365 * 100:.4f}")

# Zero rates: annual and continuous compounding.
z2a = d2 ** (-1 / 2) - 1
z3a = d3 ** (-1 / 3) - 1
z4a = d4 ** (-1 / 4) - 1
c1 = -log(d1)
c2 = -log(d2) / 2
c3 = -log(d3) / 3
c4 = -log(d4) / 4
print("Zero 2y annual percent:", f"{z2a * 100:.4f}")
print("Zero 3y annual percent:", f"{z3a * 100:.4f}")
print("Zero 4y annual percent:", f"{z4a * 100:.4f}")
print("Zero 2y continuous percent:", f"{c2 * 100:.4f}")
print("Zero 3y continuous percent:", f"{c3 * 100:.4f}")
print("Zero 4y continuous percent:", f"{c4 * 100:.4f}")

# Check 2: node-to-node one-year forwards (annual compounding) are positive.
f12 = d1 / d2 - 1
f23 = d2 / d3 - 1
f34 = d3 / d4 - 1
print("Forward 1y-2y percent:", f"{f12 * 100:.4f}")
print("Forward 2y-3y percent:", f"{f23 * 100:.4f}")
print("Forward 3y-4y percent:", f"{f34 * 100:.4f}")
print("Smallest node forward percent:", f"{min(z1, f12, f23, f34) * 100:.4f}")

# Interpolation A: linear in t on continuously compounded zero rates.
za25 = (c2 + c3) / 2
za35 = (c3 + c4) / 2
dfa25 = exp(-za25 * 2.5)
dfa35 = exp(-za35 * 3.5)
# Interpolation B: linear in t on log discount factors.
dfb25 = exp((log(d2) + log(d3)) / 2)
dfb35 = exp((log(d3) + log(d4)) / 2)
print("DF 2.5y, linear zero:", f"{dfa25:.6f}")
print("DF 2.5y, linear log DF:", f"{dfb25:.6f}")
print("DF 3.5y, linear zero:", f"{dfa35:.6f}")
print("DF 3.5y, linear log DF:", f"{dfb35:.6f}")
print("Zero 2.5y continuous, linear zero percent:", f"{za25 * 100:.4f}")
print("Zero 2.5y continuous, linear log DF percent:", f"{-log(dfb25) / 2.5 * 100:.4f}")

fa = dfa25 / dfa35 - 1
fb = dfb25 / dfb35 - 1
print("Forward 2.5y-3.5y annual, linear zero percent:", f"{fa * 100:.4f}")
print("Forward 2.5y-3.5y annual, linear log DF percent:", f"{fb * 100:.4f}")
print("Forward gap, bp:", f"{(fa - fb) * 10000:.2f}")
print("PV gap on 1m paid at 2.5y:", f"{1000000 * (dfa25 - dfb25):.0f}")

# Instantaneous forwards f(t) = z(t) + t z'(t), continuous compounding.
print("Linear zero: forward just after 2y percent:", f"{(c2 + 2 * (c3 - c2)) * 100:.4f}")
print("Linear zero: forward just before 3y percent:", f"{(c3 + 3 * (c3 - c2)) * 100:.4f}")
print("Linear zero: forward just after 3y percent:", f"{(c3 + 3 * (c4 - c3)) * 100:.4f}")
print("Linear log DF: forward on 2y-3y percent:", f"{log(d2 / d3) * 100:.4f}")
print("Linear log DF: forward on 3y-4y percent:", f"{log(d3 / d4) * 100:.4f}")
print("Linear zero: forward drop at 3y, bp:", f"{((c3 + 3 * (c3 - c2)) - (c3 + 3 * (c4 - c3))) * 10000:.2f}")
print("Zero-curve slope 2y-3y, percent per year:", f"{(c3 - c2) * 100:.4f}")
print("Zero-curve slope 3y-4y, percent per year:", f"{(c4 - c3) * 100:.4f}")

# When the model fails: extrapolating past the last quote. A 5-year par quote of 4.45%
# (the quote Lesson 30.9 adds to the Cedar set) arrives later and serves as a hold-out.
dz5 = exp(-c4 * 5)
df5 = d4 * exp(-log(d3 / d4))
dq5 = (1 - 0.0445 * (d1 + d2 + d3 + d4)) / 1.0445
par_z = (1 - dz5) / (d1 + d2 + d3 + d4 + dz5)
par_f = (1 - df5) / (d1 + d2 + d3 + d4 + df5)
print("Flat-zero extrapolation: 5y discount factor:", f"{dz5:.6f}")
print("Flat-zero extrapolation: implied 5y par yield percent:", f"{par_z * 100:.4f}")
print("Flat-zero extrapolation: miss against the 4.45% quote, bp:", f"{(0.0445 - par_z) * 10000:.2f}")
print("Flat-zero extrapolation: overvaluation of 1m paid at 5y:", f"{1000000 * (dz5 - dq5):.0f}")
print("Flat-forward extrapolation: implied 5y par yield percent:", f"{par_f * 100:.4f}")
print("Flat-forward extrapolation: miss against the 4.45% quote, bp:", f"{(0.0445 - par_f) * 10000:.2f}")
print("Flat-zero extrapolation: forward drop at 4y, bp:", f"{(log(d3 / d4) - c4) * 10000:.2f}")""",
        "expected": None,
        "task": "On a later day the desk's quotes are a 1-year zero at 4.00% (annual compounding) and annual-coupon par yields of 4.40%, 4.60% and 4.70% at 2, 3 and 4 years. Bootstrap the four discount factors, the annual zero rates and the node-to-node one-year forwards, and confirm that the inputs reprice. Then compute the 3.5-year discount factor and the annually compounded 2.5y-to-3.5y forward under linear interpolation of continuous zero rates and under linear interpolation of log discount factors. Under linear zeros, find the instantaneous forward just before and just after 3 years. Explain which interpolation you would use to value a payment at 3.5 years, given what the node forwards look like.",
        "solution": "Bootstrap: d1 = 1/1.04 = 0.961538, d2 = (1 − 0.044 × 0.961538)/1.044 = 0.917330, d3 = (1 − 0.046 × 1.878868)/1.046 = 0.873396 and d4 = (1 − 0.047 × 2.752264)/1.047 = 0.831560. All three par bonds reprice to 100. The annual zero rates are 4.0000%, 4.4088%, 4.6156% and 4.7193%. The node forwards are 4.8193% (1y to 2y), 5.0302% (2y to 3y) and 5.0310% (3y to 4y): flat beyond 2 years. At 3.5 years, linear zeros give a discount factor of 0.852432 and log-linear discount factors give 0.852221. The 2.5y-to-3.5y forward is 5.0565% under linear zeros and 5.0306% under log-linear discount factors, a gap of 2.6bp. Under linear zeros the continuously compounded instantaneous forward is 5.1056% just before 3 years and 4.8094% just after, a drop of about 30bp, because the continuous zero curve's slope falls at 3 years. Under log-linear discount factors the continuously compounded forwards are 4.9078% and 4.9085% on the two intervals, the annual node forwards of 5.0302% and 5.0310% restated: almost flat. For a 3.5-year payment, use the log-linear (or a monotone convex) curve. The quotes say forwards are flat beyond 2 years, and the linear-zero sawtooth is an artefact of the method, not information. Whichever you choose, state it, because the payment's value depends on it by about 0.02 per 100 at 3.5 years.",
        "questions": [
            ('Annual discount factors are 0.97 at 1 year and 0.93 at 2 years. The 3-year annual-coupon par yield is 4.00%. What is the bootstrapped 3-year discount factor?', '0.8885', '0.8890', '0.9240', 'The par condition 1 = 0.04 × (0.97 + 0.93 + d3) + d3 gives d3 = (1 − 0.04 × 1.90)/1.04 = 0.924/1.04 = 0.8885. The figure 0.8890 is 1/1.04³, which treats the par yield as a 3-year spot rate. The figure 0.9240 forgets to divide by 1 + 0.04, which accounts for the final coupon paid together with the principal.'),
            ('A curve is built by interpolating log discount factors linearly in time between nodes. What does that imply for the instantaneous forward curve?', 'Flat forwards within each interval, with jumps at the nodes', 'Forwards linear in time and continuous at every node', 'Constant zero rates within each interval, jumping at nodes', 'If ln d(t) is linear on an interval, its derivative, the negative of the instantaneous forward, is constant there. The forward is therefore flat within each interval and generally jumps at the nodes. Continuous forwards need a method such as monotone convex. Zero rates are not constant under this method, because z(t) = −ln d(t)/t still varies with t.'),
            ('Discount factors are 0.93 at 2 years and 0.88 at 3 years. Using linear interpolation of log discount factors, what is the discount factor at 2.5 years?', '0.9047', '0.9061', '0.9050', 'Linear in ln d at the midpoint gives the geometric mean: √(0.93 × 0.88) = 0.9047. The figure 0.9061 interpolates continuous zero rates instead: z2 = 3.6286%, z3 = 4.2612%, midpoint 3.9449%, and exp(−0.039449 × 2.5) = 0.9061. The figure 0.9050 averages the discount factors themselves, which is a third method. The methods agree at the nodes and differ only between them.'),
            ('A curve built from annual par quotes, with a node at every coupon date, reprices all its inputs exactly. Its node-to-node one-year forwards are 4.6%, 5.4%, 4.2% and 5.6%. What is the most likely cause?', 'A bad or stale input quote, since node forwards ignore the interpolation', 'Log-linear discount factors, which make instantaneous forwards jump at each node', 'Nothing: exact repricing shows the forwards are economically sensible', 'When every payment date is a node, the node forwards d(t−1)/d(t) − 1 come from the quotes alone, so no interpolation choice can cause this pattern. It points to an input problem, such as one stale or mistyped par yield. Interpolation shapes the forwards only between nodes: log-linear discount factors do make instantaneous forwards jump at nodes, but node-to-node forwards still come from the quotes. Exact repricing is necessary but not sufficient, because a wrong quote is also repriced exactly.'),
        ],
        "references": [
            ('Hagan & West 2006 · Interpolation Methods for Curve Construction', 'https://doi.org/10.1080/13504860500396032'),
            ('U.S. Department of the Treasury 2025 · Treasury yield curve methodology', 'https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology'),
        ],
        "terms": [
            ('Bootstrapping', 'Solving for discount factors one maturity at a time, so that each input instrument is priced exactly by the curve built so far.'),
            ('Instantaneous forward rate', "The rate for borrowing over an infinitesimally short period starting at a future date, equal to the negative slope of the log discount factor. It is the curve's most sensitive diagnostic."),
            ('Monotone convex interpolation', "Hagan and West's method of building a continuous forward curve that reproduces the bootstrapped discrete forwards and keeps them positive and monotone where the inputs allow."),
        ],
    },
    {
        "id": '30.4',
        "part": 1,
        "title": 'Nelson–Siegel and Svensson: smooth parametric yield curves',
        "objective": 'Fit a Nelson–Siegel curve by least squares for a fixed decay parameter, choose the decay by a profile search, interpret the three factors, and recognize over-fitting and unstable extrapolation.',
        "principle": r"""Lesson 30.3 built an exact curve. It reprices every input, but its forwards inherit every quote's noise, and between nodes the answer is whatever the interpolation says. A parametric curve makes the opposite trade. A few parameters describe the whole maturity range, the forwards are smooth by construction, and no input is repriced exactly. Lesson 2.33 named the Nelson–Siegel and Svensson families; this lesson fits them.

**The model.** Nelson and Siegel (1987) specified the instantaneous forward rate as
$$f(\tau)=\beta_0+\beta_1e^{-\lambda\tau}+\beta_2\,\lambda\tau\,e^{-\lambda\tau}.$$
Averaging it over $[0,\tau]$ gives the zero yield. In the factor form popularized by Diebold and Li (2006),
$$y(\tau)=\beta_0+\beta_1\,\frac{1-e^{-\lambda\tau}}{\lambda\tau}+\beta_2\Big(\frac{1-e^{-\lambda\tau}}{\lambda\tau}-e^{-\lambda\tau}\Big),$$
where $y(\tau)$ is the continuously compounded zero yield for maturity $\tau$ in years and $\lambda$ is a decay rate per year. Write $L_1(x)=(1-e^{-x})/x$ and $L_2(x)=L_1(x)-e^{-x}$, with $x=\lambda\tau$.

**What each parameter does.**
- **Level, $\beta_0$.** Its loading is 1 at every maturity, and $y(\infty)=\beta_0$.
- **Slope, $\beta_1$.** $L_1$ falls from 1 at $\tau=0$ toward 0, so $y(0)=\beta_0+\beta_1$ is the fitted instantaneous short rate. The long-minus-short spread is $-\beta_1$, so a rising curve has $\beta_1<0$.
- **Curvature, $\beta_2$.** $L_2$ is zero at both ends and peaks where $x\,e^{-x}\,(x+1)=1-e^{-x}$, that is, at $x=\lambda\tau\approx1.7933$. A positive $\beta_2$ adds a hump near maturity $\tau^*=1.7933/\lambda$, and a negative one adds a trough.
- **Decay, $\lambda$.** It sets where the hump sits and how quickly the slope loading fades. A small $\lambda$ makes $L_1$ and $L_2$ decay slowly. Over the observed maturities the two then look alike, so the regression matrix is ill-conditioned: $\beta_1$ and $\beta_2$ take large offsetting values, and small data changes swing them. A large $\lambda$ makes both loadings die quickly, leaving the long end to $\beta_0$ alone.

**Limits.** The model has one hump, a flat long end and three linear parameters. It cannot produce two turning points or a long end that bends down and then up again. Nothing in the functional form forces the fitted curve to be free of arbitrage among the bonds it prices. It is a statistical description of the curve, not a pricing model.

**Fitting.** For a fixed $\lambda$ the model is linear in $\beta=(\beta_0,\beta_1,\beta_2)$. Stack the loadings into a matrix $X$ with one row per maturity and three columns, and solve the normal equations
$$X^\top X\,\beta=X^\top y.$$
Then choose $\lambda$ by a one-dimensional search on the resulting root-mean-square error. This is a profile likelihood under Gaussian errors, and it reduces a nonlinear four-parameter fit to a grid or a bounded scalar search. Fitting to bond prices instead of zero yields is nonlinear in every parameter. A common choice there is to weight each bond's price error by the inverse of its duration, which turns price errors into approximate yield errors.

**Svensson's second hump.** Svensson (1994) adds a second curvature term, $\beta_3\,L_2(\lambda_2\tau)$, with its own decay. That gives six parameters, more flexibility at the long end, and an objective with several local minima in $(\lambda_1,\lambda_2)$. With six parameters and six maturities, a Svensson fit has no residual degrees of freedom. Its in-sample RMSE, small or not, then says nothing about the model and everything about the data count.

**The dynamic reading (Diebold and Li 2006).** Fix $\lambda$ across dates. Diebold and Li chose it so that the curvature loading peaks at a maturity of 30 months. Then estimate $\beta_t$ by OLS each month: Diebold and Li used monthly yields, with maturity in months and $\lambda=0.0609$. The three coefficient series play the roles of the level, slope and curvature components of Lesson 30.2. Forecasting each with a simple autoregression gives yield-curve forecasts, which Diebold and Li compared with standard benchmarks.

**Who publishes such curves.** BIS Papers No 25 (2005) documents the zero-coupon curves that central banks report to the BIS: in most cases the contributing central banks adopted the Nelson–Siegel approach or the Svensson extension. The Federal Reserve Board publishes daily Svensson parameters for an off-the-run Treasury coupon curve from 1980 onward, using the Gürkaynak, Sack and Wright (2007) method, with Nelson–Siegel before 1980, when there were too few securities to fit Svensson.

**Smooth is not exact.** A fitted curve leaves a residual at every input. Those residuals mix noise, liquidity, coupon effects (Lesson 30.1) and the model's rigidity. Use the smooth curve for smooth objects: macro analysis, extrapolation with care, and rich/cheap screens that you treat as hypotheses. Use the exact curve of Lesson 30.3 for pricing and hedging the inputs themselves.

**Evidence.** Synthetic: the Nelson–Siegel model is a statistical description fitted here to six fictional zero yields, so the betas, residuals and RMSEs, and the refit below, describe the method rather than a market; the shapes of the loadings are exact properties of the formula. The dynamic reading rests on Diebold and Li's (2006) study of monthly yields, and which curves central banks and the Federal Reserve publish rests on BIS Papers No 25 and the Federal Reserve Board's data page.""",
        "case": r"""Cedar Capital's rupiah desk observes six fictional government zero yields, continuously compounded: 5.90%, 6.32%, 6.53%, 6.77%, 6.78% and 6.86% at 1, 2, 3, 5, 7 and 10 years. The yields are illustrative, and the lesson does not describe how any Indonesian pricing agency builds its curves.

**Step 1: fit with $\lambda=0.6$.** For each maturity compute $L_1(0.6\tau)$ and $L_2(0.6\tau)$, accumulate the sums in $X^\top X$ and $X^\top y$, and solve the 3×3 system by Cramer's rule. The estimates are $\beta_0=6.8803\%$, $\beta_1=-1.7127\%$ and $\beta_2=1.5260\%$.

**Step 2: read the factors.** The fitted long-end level is 6.8803%. The fitted instantaneous short rate is $\beta_0+\beta_1=5.1676\%$. That is an extrapolation below the 1-year point, not an observed rate. The negative $\beta_1$ says the curve rises from short to long, with a spread of 1.7127 percentage points. The positive $\beta_2$ adds a hump. With $\lambda=0.6$ the curvature loading peaks at $\lambda\tau=1.7933$, a maturity of 2.989 years, which is where the observed curve bends from steep to flat.

**Step 3: residuals.** The fitted yields are 5.9024%, 6.3119%, 6.5415%, 6.7452%, 6.8136% and 6.8455%. The residuals (observed minus fitted) are $-0.24$, 0.81, $-1.15$, 2.48, $-3.36$ and 1.45bp, and the RMSE is 1.897bp. The largest miss is at 7 years. On 100 face of a 7-year zero, the observed yield prices at 62.2134 and the fitted yield at 62.0672: the market price is 0.1462 per 100 above the curve's value, so the bond looks rich against the smooth curve. Whether that richness is a mispricing or a liquidity premium is a question the fit cannot answer.

**Step 4: profile over $\lambda$.** Refit the betas for each $\lambda$ on the grid:
- $\lambda=0.3$: RMSE 3.591bp, fitted 30-year yield 6.4649%, fitted short rate 5.4171%;
- $\lambda=0.45$: RMSE 2.382bp, 30-year 6.7628%, short rate 5.2829%;
- $\lambda=0.6$: RMSE 1.897bp, 30-year 6.8699%, short rate 5.1676%;
- $\lambda=0.9$: RMSE 2.018bp, 30-year 6.9403%, short rate 4.9947%.

The best grid value is $\lambda=0.6$. Notice what the RMSE does not tell you. Inside the data the four RMSEs all lie between 1.9 and 3.6bp, yet the fitted 30-year yields span 47.5bp and the fitted short rates span 42.2bp. Outside the observed maturities the answer is the model's assumption, not the data's. If you report a 30-year rate from this fit, report its sensitivity to $\lambda$ with it.

**Step 5: why not Svensson here?** Svensson has six parameters and there are six yields, so no residual degrees of freedom are left to judge the fit. On these data a search over $(\lambda_1,\lambda_2)$ does not even fit exactly: its best solution sits at the edge of the search range, with implausible betas. Whatever RMSE Svensson reaches here cannot show that it is the better model, and a smaller 7-year residual would reflect the extra parameters, not information about the bond's richness. With six points, the three-factor model is the more honest description.""",
        "workflow": r"""**Fit with numpy and scipy.** For a fixed $\lambda$, solve least squares with `np.linalg.lstsq`; never invert $X^\top X$ explicitly. Choose $\lambda$ with a bounded scalar search:

```python
import numpy as np
from scipy import optimize

tau = np.array([1, 2, 3, 5, 7, 10], dtype=float)
y = np.array([5.90, 6.32, 6.53, 6.77, 6.78, 6.86])          # percent, continuous

def loadings(lam, t):
    x = lam * t
    l1 = (1 - np.exp(-x)) / x
    return np.column_stack([np.ones_like(t), l1, l1 - np.exp(-x)])

def profile_rmse(lam):
    X = loadings(lam, tau)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return np.sqrt(np.mean((y - X @ beta) ** 2))

res = optimize.minimize_scalar(profile_rmse, bounds=(0.05, 3.0), method="bounded")
beta, *_ = np.linalg.lstsq(loadings(res.x, tau), y, rcond=None)
# res.x = 0.670, beta = [6.9190, -1.7984, 1.3434], RMSE 1.859bp
print(np.linalg.cond(loadings(0.6, tau)), np.linalg.cond(loadings(0.05, tau)))   # 25.3, 786.3
```

The continuous optimum, $\lambda=0.670$, sits between the grid points, and it improves the RMSE by only 0.04bp while moving $\beta_2$ by 0.18 percentage points. That is the flat ridge in $\lambda$ that makes day-to-day refits unstable. One remedy is to fix $\lambda$, as Diebold and Li did. The condition number of $X$ rises from about 25 at $\lambda=0.6$ to about 786 at $\lambda=0.05$, which is the ill-conditioning described above.

For Svensson, use `scipy.optimize.least_squares` with bounds such as $\lambda_1,\lambda_2>0$ and $\beta_0>0$. Start it from a grid of $(\lambda_1,\lambda_2)$ pairs and keep the best solution, because single starts land in local minima. QuantLib fits both families to bond prices with `ql.FittedBondDiscountCurve` and `ql.NelsonSiegelFitting()` or `ql.SvenssonFitting()`.

**Public data to practise on.** The Federal Reserve Board's nominal yield curve page publishes the daily Svensson parameters and the fitted yields as a CSV. Fit Nelson–Siegel to one day's published zero-coupon yields and compare it with the published Svensson curve. The gap at the long end shows what the second hump buys, and the gap at the short end shows how far the extrapolation can move.

**Diagnostics.**
- Plot the residuals against maturity. They should look like noise. A run of same-signed residuals at the long end means the model's shape, not the data, is binding.
- Refit on consecutive days. Parameters that jump while yields barely move signal ill-conditioning or a flat ridge in $\lambda$.
- Report the extrapolated yields at short and long maturities for every $\lambda$ you considered, as in Step 4.
- Check the economic signs: $\beta_0>0$, a short rate $\beta_0+\beta_1$ near the policy rate, and forwards $f(\tau)$ that stay positive.
- Validate out of sample. Drop one maturity, refit, and predict it; the leave-one-out error is a fairer RMSE than the in-sample one.

**Failure modes.**
- Fitting par yields or coupon-bond yields as if they were zero yields. This mixes the coupon effect into the factors.
- Fitting Svensson to a handful of points and reading a small in-sample RMSE as evidence of a better model.
- Trading residuals as arbitrage without checking liquidity, coupon and issue-age effects.
- Using a fitted 30-year rate to discount liabilities without disclosing that it is an extrapolation.

**When the model fails.** The profile search assumes that the RMSE singles out one $\lambda$. On these data it barely does: at $\lambda=0.9$ the RMSE is only 0.12bp above its value at 0.6. Raise the 10-year yield by 3bp, to 6.89%, a change smaller than the fit's own 7-year residual, and refit on the grid. The best $\lambda$ jumps to 0.9, with an RMSE of 2.184bp against 2.348bp at 0.6. The curvature coefficient $\beta_2$ halves, from 1.5260% to 0.7580%, the hump moves from 2.989 to 1.993 years, and the fitted 30-year yield rises 9.8bp, to 6.9676%, more than three times the input change. A desk that read $\beta_2$ as the market's curvature would report a large move in a factor the data barely changed. With $\lambda$ held at 0.6, the same input change moves $\beta_2$ only to 1.3849% and the 30-year yield by 3.8bp. Refitting on consecutive days catches this, because the parameters jump while the yields barely move; the flat RMSE profile of Step 4 was the warning, and fixing $\lambda$, as Diebold and Li did, is the remedy.

**What to report.** Give the yield definition and compounding, the inputs and their weights, $\lambda$ and how it was chosen, the betas, the RMSE and the largest residual, and the extrapolation range across plausible values of $\lambda$.""",
        "formula": 'y(\\tau)=\\beta_0+\\beta_1\\frac{1-e^{-\\lambda\\tau}}{\\lambda\\tau}+\\beta_2\\left(\\frac{1-e^{-\\lambda\\tau}}{\\lambda\\tau}-e^{-\\lambda\\tau}\\right),\\qquad X^\\top X\\,\\hat\\beta=X^\\top y',
        "language": 'python',
        "code": r"""from math import exp, sqrt

# Six fictional rupiah government zero yields, percent, continuous compounding.
taus = [1.0, 2.0, 3.0, 5.0, 7.0, 10.0]
ys = [5.90, 6.32, 6.53, 6.77, 6.78, 6.86]

def slope_load(lam, t):
    a = lam * t
    return (1 - exp(-a)) / a

def curve_load(lam, t):
    a = lam * t
    return (1 - exp(-a)) / a - exp(-a)

def det3(a11, a12, a13, a21, a22, a23, a31, a32, a33):
    return a11 * (a22 * a33 - a23 * a32) - a12 * (a21 * a33 - a23 * a31) + a13 * (a21 * a32 - a22 * a31)

def ns(b0, b1, b2, lam, t):
    return b0 + b1 * slope_load(lam, t) + b2 * curve_load(lam, t)

# OLS for fixed lambda: solve the 3x3 normal equations X'X b = X'y by Cramer's rule.
def fit(lam):
    s1 = 0.0
    s2 = 0.0
    s11 = 0.0
    s12 = 0.0
    s22 = 0.0
    r0 = 0.0
    r1 = 0.0
    r2 = 0.0
    for i in range(6):
        l1 = slope_load(lam, taus[i])
        l2 = curve_load(lam, taus[i])
        s1 += l1
        s2 += l2
        s11 += l1 * l1
        s12 += l1 * l2
        s22 += l2 * l2
        r0 += ys[i]
        r1 += ys[i] * l1
        r2 += ys[i] * l2
    n = 6.0
    det = det3(n, s1, s2, s1, s11, s12, s2, s12, s22)
    b0 = det3(r0, s1, s2, r1, s11, s12, r2, s12, s22) / det
    b1 = det3(n, r0, s2, s1, r1, s12, s2, r2, s22) / det
    b2 = det3(n, s1, r0, s1, s11, r1, s2, s12, r2) / det
    sse = 0.0
    for i in range(6):
        e = ys[i] - ns(b0, b1, b2, lam, taus[i])
        sse += e * e
    return [b0, b1, b2, sqrt(sse / 6) * 100]

lam = 0.6
b = fit(lam)
print("beta0 (long-end level) percent:", f"{b[0]:.4f}")
print("beta1 (slope) percent:", f"{b[1]:.4f}")
print("beta2 (curvature) percent:", f"{b[2]:.4f}")
print("Fitted short rate beta0+beta1 percent:", f"{b[0] + b[1]:.4f}")
for i in range(6):
    fitted = ns(b[0], b[1], b[2], lam, taus[i])
    print("Maturity", int(taus[i]), "y, fitted percent:", f"{fitted:.4f}")
    print("Maturity", int(taus[i]), "y, residual bp:", f"{(ys[i] - fitted) * 100:.2f}")
print("RMSE at lambda 0.6, bp:", f"{b[3]:.3f}")

# The 7-year residual as a price error on 100 face of a 7-year zero.
fit7 = ns(b[0], b[1], b[2], lam, 7.0)
p_obs = 100 * exp(-ys[4] / 100 * 7)
p_fit = 100 * exp(-fit7 / 100 * 7)
print("7y zero price at observed yield:", f"{p_obs:.4f}")
print("7y zero price at fitted yield:", f"{p_fit:.4f}")
print("7y pricing error, fitted minus observed:", f"{p_fit - p_obs:.4f}")

# One-dimensional grid over lambda; report RMSE and the 30-year extrapolation.
grid = [0.3, 0.45, 0.6, 0.9]
best = 0.0
best_rmse = 1000.0
for g in grid:
    r = fit(g)
    print("lambda", g, "RMSE bp:", f"{r[3]:.3f}")
    print("lambda", g, "fitted 30y percent:", f"{ns(r[0], r[1], r[2], g, 30.0):.4f}")
    print("lambda", g, "fitted short rate percent:", f"{r[0] + r[1]:.4f}")
    if r[3] < best_rmse:
        best_rmse = r[3]
        best = g
print("Best lambda on the grid:", best)
r_lo = fit(0.3)
r_hi = fit(0.9)
print("30y extrapolation range across the grid, bp:", f"{(ns(r_hi[0], r_hi[1], r_hi[2], 0.9, 30.0) - ns(r_lo[0], r_lo[1], r_lo[2], 0.3, 30.0)) * 100:.1f}")
print("Short-rate range across the grid, bp:", f"{((r_lo[0] + r_lo[1]) - (r_hi[0] + r_hi[1])) * 100:.1f}")

# Where the curvature loading peaks: lambda * tau = 1.7933 (bisection on its derivative).
def dload(x):
    return exp(-x) / x - (1 - exp(-x)) / (x * x) + exp(-x)

lo = 0.5
hi = 5.0
for i in range(60):
    mid = (lo + hi) / 2
    if dload(mid) > 0:
        lo = mid
    else:
        hi = mid
print("Curvature loading peaks at lambda*tau:", f"{lo:.4f}")
print("Peak maturity at lambda 0.6, years:", f"{lo / 0.6:.3f}")

# When the model fails: the 10-year yield rises 3bp, to 6.89 percent, and lambda is re-chosen.
# fit() kept the original yields, so this refit takes the yields as an argument.
def fit_to(lam, yy):
    s1 = 0.0
    s2 = 0.0
    s11 = 0.0
    s12 = 0.0
    s22 = 0.0
    r0 = 0.0
    r1 = 0.0
    r2 = 0.0
    for i in range(6):
        l1 = slope_load(lam, taus[i])
        l2 = curve_load(lam, taus[i])
        s1 += l1
        s2 += l2
        s11 += l1 * l1
        s12 += l1 * l2
        s22 += l2 * l2
        r0 += yy[i]
        r1 += yy[i] * l1
        r2 += yy[i] * l2
    det = det3(6.0, s1, s2, s1, s11, s12, s2, s12, s22)
    b0 = det3(r0, s1, s2, r1, s11, s12, r2, s12, s22) / det
    b1 = det3(6.0, r0, s2, s1, r1, s12, s2, r2, s22) / det
    b2 = det3(6.0, s1, r0, s1, s11, r1, s2, s12, r2) / det
    sse = 0.0
    for i in range(6):
        e = yy[i] - ns(b0, b1, b2, lam, taus[i])
        sse += e * e
    return [b0, b1, b2, sqrt(sse / 6) * 100]

ys2 = [5.90, 6.32, 6.53, 6.77, 6.78, 6.89]
print("Base RMSE gap, lambda 0.9 minus 0.6, bp:", f"{fit(0.9)[3] - fit(0.6)[3]:.3f}")
best2 = 0.0
best2_rmse = 1000.0
for g in grid:
    r = fit_to(g, ys2)
    if r[3] < best2_rmse:
        best2_rmse = r[3]
        best2 = g
f2 = fit_to(best2, ys2)
f6 = fit_to(0.6, ys2)
base30 = ns(b[0], b[1], b[2], 0.6, 30.0)
print("10y yield up 3bp: best lambda on the grid:", best2)
print("10y yield up 3bp: RMSE at lambda 0.6, bp:", f"{f6[3]:.3f}")
print("10y yield up 3bp: RMSE at the best lambda, bp:", f"{f2[3]:.3f}")
print("10y yield up 3bp: beta2 at the best lambda, percent:", f"{f2[2]:.4f}")
print("10y yield up 3bp: hump maturity at the best lambda, years:", f"{lo / best2:.3f}")
print("10y yield up 3bp: fitted 30y at the best lambda, percent:", f"{ns(f2[0], f2[1], f2[2], best2, 30.0):.4f}")
print("10y yield up 3bp: change in the fitted 30y, bp:", f"{(ns(f2[0], f2[1], f2[2], best2, 30.0) - base30) * 100:.1f}")
print("10y yield up 3bp, lambda fixed at 0.6: beta2 percent:", f"{f6[2]:.4f}")
print("10y yield up 3bp, lambda fixed at 0.6: change in the fitted 30y, bp:", f"{(ns(f6[0], f6[1], f6[2], 0.6, 30.0) - base30) * 100:.1f}")""",
        "expected": None,
        "task": "After a policy-rate rise, the desk's six fictional zero yields (percent, continuous compounding) are 6.90, 6.74, 6.66, 6.60, 6.63 and 6.66 at 1, 2, 3, 5, 7 and 10 years. Refit the Nelson–Siegel model for λ = 0.3, 0.45, 0.6 and 0.9. For each, report the RMSE in basis points, the fitted short rate and the fitted 30-year yield. Pick the best λ on the grid, give its betas, and interpret the sign of each. Then say how wide the range of 30-year extrapolations is across the grid, and what you would write next to a 30-year rate taken from this fit.",
        "solution": 'The grid results are as follows. λ = 0.3: RMSE 1.176bp, short rate 7.1084%, 30-year 6.9823%. λ = 0.45: RMSE 0.540bp, short rate 7.1832%, 30-year 6.7982%. λ = 0.6: RMSE 0.797bp, short rate 7.2551%, 30-year 6.7210%. λ = 0.9: RMSE 1.624bp, short rate 7.3906%, 30-year 6.6574%. The best grid value is λ = 0.45, with β0 = 6.8741%, β1 = 0.3092% and β2 = −1.3329%. A positive β1 means the fitted short rate (β0 + β1 = 7.1832%) is above the long-end level, so the front of the curve is inverted. A negative β2 adds a trough; at λ = 0.45 the curvature loading peaks near 1.7933/0.45 = 3.99 years, close to where the observed yields bottom out (6.60% at 5 years). The 30-year extrapolations range from 6.6574% to 6.9823%, a spread of 32.5bp, although the in-sample RMSEs all lie between 0.5 and 1.7bp. A 30-year rate from this fit should be labelled as an extrapolation 20 years beyond the data, reported with that range, and not used to discount long liabilities without a long-maturity input.',
        "questions": [
            ('A Nelson–Siegel fit gives β0 = 7.0%, β1 = −2.0% and β2 = 1.0%. What does it imply for the fitted yield as maturity goes to zero and as maturity goes to infinity?', '5.0% at the short end and 7.0% at the long end', '7.0% at the short end and 5.0% at the long end', '6.0% at the short end and 7.0% at the long end', 'As τ → 0 the slope loading tends to 1 and the curvature loading to 0, so y(0) = β0 + β1 = 7.0 − 2.0 = 5.0%. As τ → ∞ both loadings tend to 0, so y(∞) = β0 = 7.0%. The 6.0% option adds β2 at the short end, but the curvature loading is zero at both ends. The reversed option confuses the limits.'),
            ('With maturity in years, β0 = 6.9%, β1 = −1.7%, β2 = 1.5% and λ = 0.6, what is the Nelson–Siegel zero yield at τ = 5?', '6.76%', '6.36%', '6.84%', 'λτ = 3, so the slope loading is (1 − e^−3)/3 = 0.31674 and the curvature loading is 0.31674 − e^−3 = 0.26695. Then y = 6.9 − 1.7 × 0.31674 + 1.5 × 0.26695 = 6.76%. The figure 6.36% drops the curvature term. The figure 6.84% uses the slope loading for the curvature term, forgetting to subtract e^−λτ.'),
            ("An analyst fits the six-parameter Svensson model to six zero yields and reports an in-sample RMSE of 1.2bp, calling the model clearly better than Nelson–Siegel's 1.9bp. What is the right response?", 'The fit has no residual degrees of freedom: six parameters, six points', 'Accept it once the RMSE is corrected for degrees of freedom, √(n/(n − k))', 'Compare the two by their 30-year yields, which test the fit out of sample', "With six parameters and six yields, n − k = 0, so nothing is left over to judge the fit, and the in-sample RMSE cannot rank the models however small it is. Compare them out of sample instead, for example by leaving one maturity out and refitting. The degrees-of-freedom correction √(n/(n − k)) divides by zero here, so it cannot rescue the comparison. A 30-year yield has no observation behind it, so comparing extrapolations measures the models' assumptions, not their fit."),
            ('In a Nelson–Siegel curve with maturity in years and λ = 0.6, at about what maturity does the curvature loading reach its peak?', 'About 3.0 years', 'About 1.7 years', 'About 1.1 years', 'The curvature loading (1 − e^−x)/x − e^−x peaks at x = λτ ≈ 1.7933, so τ ≈ 1.7933/0.6 = 2.99 years. The figure 1.7 years is 1/λ, the decay time of e^−λτ, not the peak. The figure 1.1 years multiplies 1.7933 by λ instead of dividing.'),
        ],
        "references": [
            ('Nelson & Siegel 1987 · Parsimonious Modeling of Yield Curves', 'https://doi.org/10.1086/296409'),
            ('Svensson 1994 · Estimating and Interpreting Forward Interest Rates: Sweden 1992–1994 (NBER w4871)', 'https://doi.org/10.3386/w4871'),
            ('Diebold & Li 2006 · Forecasting the term structure of government bond yields', 'https://doi.org/10.1016/j.jeconom.2005.03.005'),
            ('Federal Reserve Board · Nominal yield curve data (Gürkaynak, Sack and Wright method)', 'https://www.federalreserve.gov/data/nominal-yield-curve.htm'),
        ],
        "terms": [
            ('Nelson–Siegel curve', 'A three-factor formula for zero yields by maturity, with level, slope and curvature coefficients and one decay parameter; it is smooth but does not reprice each input exactly.'),
            ('Profile search', 'Fixing a nonlinear parameter such as λ, estimating the linear ones exactly, and then searching over the fixed parameter for the best fit.'),
            ('Extrapolation risk', 'The sensitivity of a fitted value outside the observed maturities to modelling choices that the data cannot pin down.'),
        ],
    },
    {
        "id": '30.5',
        "part": 2,
        "title": 'Short-rate models: Vasicek, CIR and Hull–White',
        "objective": "Price zero-coupon bonds in the Vasicek and CIR models, compute mean reversion, negative-rate probabilities and the Feller condition, and explain why Hull–White's fitted drift makes it the pricing model.",
        "principle": r"""Lessons 30.1 to 30.4 described today's curve. A short-rate model describes how the curve can move. It gives consistent prices for claims on future rates, such as the callable bonds of Lesson 30.2, caps and swaptions, and it doubles as a scenario generator. Lesson 3.17 measured mean reversion as the half-life of an AR(1) spread; here the same Ornstein–Uhlenbeck drift prices bonds.

**The pricing identity.** Let $r(t)$ be the instantaneous short rate. Under the risk-neutral measure $Q$, a zero-coupon bond paying 1 at $T$ is worth
$$P(t,T)=\mathrm E^Q_t\Big[\exp\Big(-\int_t^T r(s)\,ds\Big)\Big].$$
A model specifies the dynamics of $r$ under $Q$, and every bond price follows.

**Vasicek (1977).** The short rate follows $dr=a(b-r)\,dt+\sigma\,dW$, with $a>0$ the speed of mean reversion, $b$ the long-run mean and $\sigma$ the volatility in rate units per $\sqrt{\text{year}}$. This is an Ornstein–Uhlenbeck process, so $r(t)$ given $r(0)$ is normal with
$$\mathrm E[r(t)]=r_0e^{-at}+b(1-e^{-at}),\qquad \mathrm{Var}[r(t)]=\frac{\sigma^2}{2a}\big(1-e^{-2at}\big).$$
A shock to $r$ decays by half in $\ln2/a$ years. The integral $\int r\,ds$ is also normal, and $\mathrm E[e^{-X}]=e^{-\mu+v/2}$ for normal $X$, so the bond price is exponential-affine in $r$. With $\tau=T-t$,
$$P(t,T)=A(\tau)\,e^{-B(\tau)\,r(t)},\qquad B(\tau)=\frac{1-e^{-a\tau}}{a},$$
$$\ln A(\tau)=\frac{\big(B(\tau)-\tau\big)\big(a^2b-\sigma^2/2\big)}{a^2}-\frac{\sigma^2B(\tau)^2}{4a}.$$
The continuously compounded yield $-\ln P/\tau$ is affine in $r$ with loading $B(\tau)/\tau<1$. Mean reversion makes long yields respond less than one-for-one to the short rate. As $\tau\to\infty$ the yield tends to $b-\sigma^2/(2a^2)$, below $b$ because of convexity. Because $r$ is normal, it can be negative with positive probability. Check that negative-rate probability against what the market allows.

**Cox, Ingersoll and Ross (1985).** Here $dr=a(b-r)\,dt+\sigma\sqrt r\,dW$. Volatility shrinks as the rate falls, and the transition density is a scaled noncentral chi-square. If the **Feller condition** $\sigma^2\le2ab$ holds, the rate stays strictly positive; if it fails, the rate can reach zero. The bond price is again exponential-affine, with $\gamma=\sqrt{a^2+2\sigma^2}$:
$$B(\tau)=\frac{2(e^{\gamma\tau}-1)}{(\gamma+a)(e^{\gamma\tau}-1)+2\gamma},\qquad A(\tau)=\left[\frac{2\gamma\,e^{(a+\gamma)\tau/2}}{(\gamma+a)(e^{\gamma\tau}-1)+2\gamma}\right]^{2ab/\sigma^2}.$$
CIR's $\sigma$ has different units from Vasicek's. To compare the two at today's rate, match the instantaneous volatility, $\sigma_{\text{CIR}}\sqrt{r_0}=\sigma_{\text{Vas}}$.

**Why neither is used to price traded derivatives.** With three or four constants, each model generates a family of curves, and today's market curve is generally not in it. A Vasicek model that misprices the zero-coupon bonds will misprice every option on them, and the hedge instruments will not reprice either.

**Hull and White (1990).** Replace the constant target with a deterministic function: $dr=\big(\theta(t)-a\,r\big)dt+\sigma\,dW$. Choose
$$\theta(t)=\frac{\partial f^M(0,t)}{\partial t}+a\,f^M(0,t)+\frac{\sigma^2}{2a}\big(1-e^{-2at}\big),$$
where $f^M(0,t)$ is today's market instantaneous forward curve. Then every model discount factor $P(0,T)$ equals the market's by construction, and
$$P(t,T)=\frac{P^M(0,T)}{P^M(0,t)}\exp\Big(B(\tau)f^M(0,t)-\frac{\sigma^2}{4a}\big(1-e^{-2at}\big)B(\tau)^2-B(\tau)\,r(t)\Big),$$
with Vasicek's $B$. The remaining parameters, $a$ and $\sigma$, are calibrated to option prices such as caps or swaptions. Note the derivative of the forward curve in $\theta$. A sawtooth forward curve from Lesson 30.3 becomes a spiky drift, so Hull–White inherits every interpolation artefact. In the Heath–Jarrow–Morton (1992) framework, which models the whole forward curve, Hull–White is the case with forward-rate volatility $\sigma e^{-a(T-t)}$.

**Risk-neutral against real-world parameters.** Prices identify $Q$ parameters. A time series of short rates identifies the real-world ($P$) dynamics. In Vasicek with a constant market price of risk $\lambda$ (writing $dW^Q=dW^P+\lambda\,dt$), the speed and volatility are the same under both measures and the mean shifts to $b^Q=b^P-\lambda\sigma/a$. Use $Q$ parameters to price, and $P$ parameters to forecast or to compute value-at-risk. A $Q$-probability, such as the chance of a negative rate below, is a pricing quantity, not a forecast.

**Evidence.** Theoretical: the bond prices, the distributions of the short rate and the Feller condition follow from the models' stochastic differential equations. The parameters of the worked example and of the failure analysis below are assumed values, not estimates from market data, and the Monte Carlo check is a synthetic experiment with a fixed generator seed. The Cedar zero rates used for comparison are the synthetic curve of Lesson 30.3.""",
        "case": r"""Cedar Capital's rates desk calibrates a short-rate model with $a=0.3$, $b=5\%$, $\sigma=1\%$ and $r_0=3\%$, and reads all four as risk-neutral parameters. Yields are continuously compounded.

**Step 1: mean reversion.** A shock to the short rate halves in $\ln2/0.3=2.3105$ years.

**Step 2: the Vasicek 5-year bond.** The loading is $B(5)=(1-e^{-1.5})/0.3=2.589566$. Then $\ln A(5)$ follows from the formula, and the bond price is $P(0,5)=0.820839$, a yield of 3.9486%. The 5-year yield's loading on the short rate is $B(5)/5=0.5179$: a 10bp move in $r$ moves the 5-year yield by about 5.2bp. The model's long yield tends to $b-\sigma^2/(2a^2)=4.9444\%$.

**Step 3: negative rates under Vasicek.** One year ahead, $r(1)$ is normal with mean $m_1=0.03e^{-0.3}+0.05(1-e^{-0.3})=3.5184\%$ and standard deviation $s_1=0.01\sqrt{(1-e^{-0.6})/0.6}=0.8672\%$. The $Q$-probability that $r(1)<0$ is $\Phi(-3.5184/0.8672)$, or 24.8 per million: negligible at these parameters. Double $\sigma$ and it becomes 2.125%, which is no longer negligible for an option struck near zero.

**Step 4: CIR at the same local volatility.** Matching $\sigma_{\text{CIR}}\sqrt{0.03}=0.01$ gives $\sigma_{\text{CIR}}=0.057735$. Then $\gamma=\sqrt{0.09+2\times0.057735^2}=0.310913$, $B(5)=2.572390$ and $P(0,5)=0.820975$, a yield of 3.9452%. That is 0.33bp below Vasicek. The Feller ratio $\kappa=2ab/\sigma^2_{\text{CIR}}$ is 9.00, comfortably above 1, so the CIR rate stays positive. At matched local volatility the two models agree on the 5-year bond to a third of a basis point. They differ in the tails: CIR's volatility falls with the rate, so it gives lower prices for options that pay off when rates fall toward zero.

**Step 5: can Vasicek price off the Cedar curve?** Compare its yields with the continuously compounded zero rates of Lesson 30.3 (2.9559%, 3.4486%, 3.8979% and 4.2006%). Vasicek minus Cedar is $+31.5$bp at 1 year, $+4.3$bp at 2 years, $-22.5$bp at 3 years and $-37.7$bp at 4 years. The model's curve is too high at the short end and too low at the long end. A swaption priced in this model would sit on bonds that the model itself misprices by tens of basis points. Hull–White's $\theta(t)$ removes exactly these errors, leaving $a$ and $\sigma$ free to match option prices.

**Step 6: a Monte Carlo check.** Simulate 400 Euler paths with 12 monthly steps. The normals come from a linear congruential generator and Box–Muller, two normals per pair of uniforms. The simulated mean of $r(1)$ is 3.5363% against the exact 3.5184%, with a standard error of 4.36bp, so the gap is $-0.41$ standard errors. Even without noise, the 12-step Euler recursion has mean 3.5240%, a discretization bias of about 0.56bp, well inside the sampling error. A single annual Euler step would give 3.6000%, a bias of 8.2bp. For Vasicek, sample the exact normal transition instead and the bias disappears.""",
        "workflow": r"""**QuantLib.** The short-rate models carry closed-form bond prices (QuantLib 1.44). Note that the CIR constructor takes `(r0, theta, k, sigma)`, with the long-run mean before the speed:

```python
import QuantLib as ql

vas = ql.Vasicek(0.03, 0.3, 0.05, 0.01)                 # r0, a, b, sigma
cir = ql.CoxIngersollRoss(0.03, 0.05, 0.3, 0.01 / 0.03 ** 0.5)   # r0, theta, k, sigma
print(vas.discountBond(0.0, 5.0, 0.03))                 # 0.820839
print(cir.discountBond(0.0, 5.0, 0.03))                 # 0.820975

today = ql.Date(15, 6, 2026)
ql.Settings.instance().evaluationDate = today
curve = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.04, ql.Actual365Fixed()))
hw = ql.HullWhite(curve, 0.3, 0.01)                     # theta(t) fitted to the curve
print(hw.discountBond(0.0, 5.0, 0.04), curve.discount(5.0))   # equal
```

To calibrate Hull–White, build `ql.SwaptionHelper` objects from market volatilities, price them with `ql.JamshidianSwaptionEngine(hw)` or `ql.TreeSwaptionEngine(hw, 200)`, and call `hw.calibrate(helpers, ql.LevenbergMarquardt(), ql.EndCriteria(1000, 100, 1e-8, 1e-8, 1e-8))`. Simulate with `ql.HullWhiteProcess`.

**Real-world estimation.** The exact Vasicek discretization is an AR(1): $r_{t+\Delta}=c+\phi\,r_t+\varepsilon_t$, with $\phi=e^{-a\Delta}$. Fit it with `statsmodels.tsa.ar_model.AutoReg(r, lags=1).fit()`. Then $a=-\ln\phi/\Delta$ and $b=c/(1-\phi)$, and $\sigma$ follows from the residual variance divided by $(1-e^{-2a\Delta})/(2a)$. The estimate of $a$ is strongly biased upward in short samples, because the least-squares AR coefficient is biased toward zero in small samples, and Lesson 3.17 showed how sensitive the half-life is when the coefficient is near one. Report a confidence interval for the half-life, not just a point.

**Simulation.**
- For Vasicek and Hull–White, sample the exact Gaussian transition.
- For CIR, sample the exact noncentral chi-square transition with `scipy.stats.ncx2`, or use a full-truncation Euler scheme. A plain Euler step can push $r$ negative, and then $\sqrt r$ is undefined.
- Generate normals with `np.random.default_rng(seed).standard_normal`, and report the seed and the standard error.

**Diagnostics.**
- Reprice today's curve. Hull–White must match it to rounding error, and Vasicek and CIR will not; report the error by maturity, as in Step 5.
- Compare closed-form bond prices with a Monte Carlo of $\exp(-\int r)$, as a test of your implementation.
- Check the Feller ratio for CIR, and the negative-rate probability for Gaussian models at the horizons and strikes you price.
- Plot $\theta(t)$ for Hull–White. Spikes come from the forward curve, not from the model.
- Recalibrate on consecutive days. Parameters that jump while prices barely move mean the calibration is poorly identified.

**Failure modes.**
- Pricing with parameters estimated from a time series, which are $P$ parameters, or forecasting with calibrated $Q$ parameters.
- Treating Vasicek or CIR prices as consistent with a market curve they do not fit.
- Running Euler with coarse steps and reading the discretization bias as a model result (Step 6).
- Feeding Hull–White an interpolated forward curve with jumps.

**When the model fails.** Every figure above depends on the speed $a$, a parameter that short samples pin down poorly. With a constant market price of risk, $a$ is the same under $P$ and $Q$, so the short-sample bias described above reaches prices as well as forecasts. Suppose the true speed is 0.1 rather than 0.3, with $b$, $\sigma$ and $r_0$ unchanged: a half-life of 6.9315 years, not 2.3105. The 5-year bond is then worth 0.843791, a yield of 3.3970%, so the model's 3.9486% is 55.2bp too high: the rate climbs from 3% toward 5% far more slowly than the model assumes. The 5-year yield's loading on the short rate is 0.7869, not 0.5179, so a hedge sized with the model's loading covers only 65.8% of a short-rate move. The $Q$-probability that $r(1)<0$ rises from 24.8 per million to about 0.040%, roughly 400 per million, and the long-yield limit falls from 4.9444% to 4.5000%, because the convexity term $\sigma^2/(2a^2)$ grows ninefold. Two checks would have caught it: a confidence interval for the half-life, as the workflow asks, and a regression of changes in the 5-year yield on changes in the short rate, whose slope estimates $B(5)/5$ directly.

**What to report.** State the measure, the parameters and how they were obtained, the fit to today's curve, the negative-rate probability or Feller ratio, and the simulation scheme, path count, seed and standard error.""",
        "formula": 'P(t,T)=A(\\tau)e^{-B(\\tau)r(t)},\\qquad B_{\\text{Vas}}(\\tau)=\\frac{1-e^{-a\\tau}}{a},\\qquad B_{\\text{CIR}}(\\tau)=\\frac{2(e^{\\gamma\\tau}-1)}{(\\gamma+a)(e^{\\gamma\\tau}-1)+2\\gamma},\\ \\gamma=\\sqrt{a^2+2\\sigma^2}',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp, cos, sin, pi

# Short-rate parameters, read as risk-neutral (Q) parameters.
a = 0.3
b = 0.05
sigma = 0.01
r0 = 0.03
tau = 5.0

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

print("Half-life of a rate shock, years:", f"{log(2) / a:.4f}")

# Vasicek zero-coupon bond: P = A exp(-B r).
def vasicek_price(r, T):
    B = (1 - exp(-a * T)) / a
    lnA = (B - T) * (a * a * b - sigma * sigma / 2) / (a * a) - sigma * sigma * B * B / (4 * a)
    return exp(lnA - B * r)

Bv = (1 - exp(-a * tau)) / a
pv5 = vasicek_price(r0, tau)
print("Vasicek B(5):", f"{Bv:.6f}")
print("Vasicek 5y zero price:", f"{pv5:.6f}")
print("Vasicek 5y yield, continuous, percent:", f"{-log(pv5) / tau * 100:.4f}")
print("Vasicek 5y yield loading on r, B/tau:", f"{Bv / tau:.4f}")
print("Vasicek long yield limit percent:", f"{(b - sigma * sigma / (2 * a * a)) * 100:.4f}")

# Distribution of r(1) under Vasicek: normal.
m1 = r0 * exp(-a) + b * (1 - exp(-a))
sd1 = sigma * sqrt((1 - exp(-2 * a)) / (2 * a))
print("Vasicek mean of r(1) percent:", f"{m1 * 100:.4f}")
print("Vasicek sd of r(1) percent:", f"{sd1 * 100:.4f}")
print("Q-probability r(1) < 0, per million:", f"{phi(-m1 / sd1) * 1000000:.1f}")
print("Same with sigma doubled, percent:", f"{phi(-m1 / (2 * sd1)) * 100:.3f}")

# CIR with the same instantaneous volatility at r0: sigma_c * sqrt(r0) = sigma.
sc = sigma / sqrt(r0)
gam = sqrt(a * a + 2 * sc * sc)
eg = exp(gam * tau)
den = (gam + a) * (eg - 1) + 2 * gam
Bc = 2 * (eg - 1) / den
Ac = exp(2 * a * b / (sc * sc) * log(2 * gam * exp((a + gam) * tau / 2) / den))
pc5 = Ac * exp(-Bc * r0)
print("CIR sigma:", f"{sc:.6f}")
print("CIR gamma:", f"{gam:.6f}")
print("CIR B(5):", f"{Bc:.6f}")
print("CIR 5y zero price:", f"{pc5:.6f}")
print("CIR 5y yield, continuous, percent:", f"{-log(pc5) / tau * 100:.4f}")
print("CIR minus Vasicek 5y yield, bp:", f"{(log(pv5) - log(pc5)) / tau * 10000:.2f}")
print("Feller ratio 2ab / sigma_c^2:", f"{2 * a * b / (sc * sc):.2f}")

# Vasicek cannot match an arbitrary curve: its yields against the Cedar curve
# of Lesson 30.3 (continuous zero rates 2.9559, 3.4486, 3.8979, 4.2006 percent).
cedar = [2.9559, 3.4486, 3.8979, 4.2006]
for T in range(1, 5):
    yv = -log(vasicek_price(r0, T)) / T * 100
    print("Vasicek minus Cedar zero at", T, "y, bp:", f"{(yv - cedar[T - 1]) * 100:.1f}")

# Monte Carlo check of E[r(1)]: Euler scheme, 12 monthly steps, 400 paths,
# normals from an LCG and Box-Muller (two normals per pair of uniforms).
state = 20261209
dt = 1.0 / 12
sdt = sqrt(dt)
total = 0.0
total2 = 0.0
npaths = 400
for p in range(npaths // 2):
    ra = r0
    rb = r0
    for k in range(12):
        state = (1103515245 * state + 12345) % 2147483648
        u1 = (state + 0.5) / 2147483648
        state = (1103515245 * state + 12345) % 2147483648
        u2 = (state + 0.5) / 2147483648
        rad = sqrt(-2 * log(u1))
        ra = ra + a * (b - ra) * dt + sigma * sdt * rad * cos(2 * pi * u2)
        rb = rb + a * (b - rb) * dt + sigma * sdt * rad * sin(2 * pi * u2)
    total += ra + rb
    total2 += ra * ra + rb * rb
mc_mean = total / npaths
mc_sd = sqrt(total2 / npaths - mc_mean * mc_mean)
print("Euler Monte Carlo mean of r(1) percent:", f"{mc_mean * 100:.4f}")
print("Monte Carlo standard error, bp:", f"{mc_sd / sqrt(npaths) * 10000:.2f}")
print("Exact minus Monte Carlo, in standard errors:", f"{(m1 - mc_mean) / (mc_sd / sqrt(npaths)):.2f}")
shrink = (1 - a * dt) ** 12
print("Euler 12-step mean without noise percent:", f"{(r0 * shrink + b * (1 - shrink)) * 100:.4f}")
print("Euler one-step-per-year mean percent:", f"{(r0 + a * (b - r0)) * 100:.4f}")

# When the model fails: the speed a is wrong. True a = 0.1; b, sigma and r0 unchanged.
at = 0.1
Bt = (1 - exp(-at * tau)) / at
lnAt = (Bt - tau) * (at * at * b - sigma * sigma / 2) / (at * at) - sigma * sigma * Bt * Bt / (4 * at)
pt5 = exp(lnAt - Bt * r0)
mt = r0 * exp(-at) + b * (1 - exp(-at))
st = sigma * sqrt((1 - exp(-2 * at)) / (2 * at))
print("True a = 0.1: half-life, years:", f"{log(2) / at:.4f}")
print("True a = 0.1: 5y zero price:", f"{pt5:.6f}")
print("True a = 0.1: 5y yield, continuous, percent:", f"{-log(pt5) / tau * 100:.4f}")
print("Model a = 0.3 minus true 5y yield, bp:", f"{(log(pt5) - log(pv5)) / tau * 10000:.1f}")
print("True a = 0.1: 5y yield loading on r, B/tau:", f"{Bt / tau:.4f}")
print("Share of a short-rate move covered by the a = 0.3 loading, percent:", f"{Bv / Bt * 100:.1f}")
print("True a = 0.1: Q-probability r(1) < 0, percent:", f"{phi(-mt / st) * 100:.3f}")
print("True a = 0.1: long yield limit percent:", f"{(b - sigma * sigma / (2 * at * at)) * 100:.4f}")
print("Convexity term, true over model:", f"{(a * a) / (at * at):.1f}")""",
        "expected": None,
        "task": "A second calibration, for a period when rates were above their long-run level, gives a = 0.15, b = 4.5%, σ = 1.2% and r0 = 5.5%, again read as risk-neutral parameters. Compute the half-life, the Vasicek 5-year zero price and continuously compounded yield, the yield's loading B(5)/5 and the long-yield limit. Compute the mean and standard deviation of r(1) and the Q-probability that r(1) < 0. Then compute the CIR price with σ chosen to match the same instantaneous volatility at r0, and the Feller ratio. Interpret the sign of the curve's slope, and explain why a risk manager should not read the negative-rate probability as a forecast.",
        "solution": 'Half-life = ln 2/0.15 = 4.6210 years. B(5) = (1 − e^−0.75)/0.15 = 3.517556, and the Vasicek price is P(0,5) = 0.772285, a yield of 5.1680%. The loading B(5)/5 is 0.7035: slower mean reversion makes the 5-year yield follow the short rate more closely than the 0.5179 of the lesson. The long-yield limit is b − σ²/(2a²) = 4.5% − 0.0144%/0.045 = 4.1800%. One year ahead r(1) has mean 0.055e^−0.15 + 0.045(1 − e^−0.15) = 5.3607% and standard deviation 0.012√((1 − e^−0.3)/0.3) = 1.1154%, so P(r(1) < 0) = Φ(−4.806), about 0.77 per million. For CIR, σ = 0.012/√0.055 = 0.051168 and γ = 0.166542, giving B(5) = 3.491310 and P(0,5) = 0.772229, a yield of 5.1695%, 0.15bp above Vasicek. The Feller ratio is 2 × 0.15 × 0.045/0.051168² = 5.16, so the CIR rate stays positive. The curve slopes down, from a 5.5% short rate toward a 4.18% long limit, because r0 is above b and the rate is expected to revert downward. The negative-rate probability is computed under Q from parameters fitted to prices. It includes risk premia and is a pricing input, not a real-world forecast. A forecast needs parameters estimated under P from rate history, and even then the Gaussian tails and constant parameters are assumptions.',
        "questions": [
            ('In the Vasicek model with mean-reversion speed a = 0.5 per year, what is B(τ) for τ = 2 years, the loading of −ln P(0, 2) on the short rate?', '1.2642', '2.0000', '0.6321', 'B(τ) = (1 − e^−aτ)/a = (1 − e^−1)/0.5 = 0.63212/0.5 = 1.2642. The figure 2.0000 is τ itself, the limit as a → 0, with no mean reversion. The figure 0.6321 forgets to divide by a. Because B < τ, the 2-year yield moves by only 1.2642/2 = 0.63 of a short-rate move.'),
            ('A CIR model has a = 0.2, b = 0.04 and σ = 0.15. Does it satisfy the Feller condition?', 'No: 2ab = 0.016 is below σ² = 0.0225', 'Yes: 2ab = 0.016 is above σ²/2 = 0.01125', 'Yes: b and a are both positive, which is enough', 'The Feller condition is 2ab ≥ σ². Here 2 × 0.2 × 0.04 = 0.016 and σ² = 0.0225, so it fails and the rate can reach zero. The σ²/2 comparison uses the wrong threshold. Positive a and b keep the drift pulling toward b, but they do not stop the diffusion from reaching zero when σ is large.'),
            ("Under a Vasicek model, r(1) is normal with mean 1.0% and standard deviation 0.8% under the model's measure. What probability does the model assign to r(1) < 0?", '10.6%', '21.1%', '0.0%', 'P(r(1) < 0) = Φ((0 − 1.0)/0.8) = Φ(−1.25) = 10.6%. The figure 21.1% doubles it, as for a two-sided test. The figure 0.0% applies CIR-style reasoning that rates cannot be negative, but a Gaussian short rate has support on the whole real line.'),
            ('A desk prices a 5-year swaption. Why does it use Hull–White rather than Vasicek with the same a and σ?', "Hull–White's θ(t) makes it reprice today's discount curve exactly", 'Hull–White rules out negative rates, which Vasicek does not', 'Hull–White has stochastic volatility, so it fits the volatility smile', "Hull–White chooses the deterministic drift θ(t) from today's forward curve, so every model zero-coupon price equals the market's and the swaption sits on correctly priced bonds. Hull–White is Gaussian like Vasicek, so negative rates remain possible. Its volatility is deterministic, so a single σ does not fit a smile."),
        ],
        "references": [
            ('Vasicek 1977 · An equilibrium characterization of the term structure', 'https://doi.org/10.1016/0304-405X(77)90016-2'),
            ('Cox, Ingersoll & Ross 1985 · A Theory of the Term Structure of Interest Rates', 'https://doi.org/10.2307/1911242'),
            ('Hull & White 1990 · Pricing Interest-Rate-Derivative Securities', 'https://doi.org/10.1093/rfs/3.4.573'),
            ('Heath, Jarrow & Morton 1992 · Bond Pricing and the Term Structure of Interest Rates: A New Methodology for Contingent Claims Valuation', 'https://doi.org/10.2307/2951677'),
        ],
        "terms": [
            ('Mean reversion', 'A drift that pulls the short rate toward a long-run level; with speed a, a shock decays by half in ln 2/a years.'),
            ('Feller condition', 'In the CIR model, the requirement 2ab ≥ σ² under which the short rate stays strictly positive.'),
            ('Risk-neutral parameters', 'Model parameters implied by market prices. They embed risk premia, so probabilities computed with them are pricing quantities, not forecasts.'),
        ],
    },
    {
        "id": '30.6',
        "part": 2,
        "title": 'Credit spreads, hazard rates and the Merton model',
        "objective": 'Convert a credit spread into a hazard rate and default probability, price a risky bond under three recovery conventions, and value equity and debt in the Merton model, separating risk-neutral from real-world default probabilities.',
        "principle": r"""Lessons 30.1 to 30.5 priced promises that are kept. A corporate bond's promise may not be. A credit model has to say when default happens, what the holder recovers, and how both enter the price. Two families answer differently: reduced-form models treat default as a surprise arriving at a rate, and structural models derive it from the firm's balance sheet.

**Reduced form: the hazard rate.** Let the default time $\tau$ be the first jump of a process with intensity $\lambda(t)$ under the risk-neutral measure $Q$. The survival probability is
$$S(t)=Q(\tau>t)=\exp\Big(-\int_0^t\lambda(u)\,du\Big),$$
and with a flat hazard the cumulative default probability to $t$ is $F(t)=1-e^{-\lambda t}$. Jarrow and Turnbull (1995) priced credit-risky claims in this way. Default is not explained by fundamentals; $\lambda$ is calibrated to market spreads.

**The credit triangle.** Take a contract that pays a continuous premium $s$ until default and, at default, pays the loss $L=1-R$ per unit of par, with flat $r$ and $\lambda$. The premium leg is worth $s\int_0^Te^{-(r+\lambda)t}dt$, and the protection leg $(1-R)\lambda\int_0^Te^{-(r+\lambda)t}dt$. Setting them equal gives
$$s=\lambda\,(1-R),$$
exactly, for this idealized contract. For a bond spread the relation is an approximation, and how good it is depends on the recovery convention.

**Three recovery conventions.** With coupons $CF_k$ paid only if the issuer survives to $t_k$:
- **Recovery of market value** (Duffie and Singleton 1999): at default the bond loses a fraction $L=1-R$ of its value just before default. The price then equals the default-free formula with an adjusted discount rate, $P=\sum_kCF_k\,e^{-(r+\lambda L)t_k}$ for flat rates. The continuously compounded spread is exactly $\lambda L$.
- **Recovery of par:** at default the holder receives $R$ per unit of face, which is closer to a bankruptcy claim on principal. With default at rate $\lambda$ and recovery paid at the default time,
$$P=\sum_kCF_k\,e^{-(r+\lambda)t_k}+100R\,\frac{\lambda}{r+\lambda}\Big(1-e^{-(r+\lambda)T}\Big).$$
- **Recovery of treasury** (the Jarrow–Turnbull assumption): at default the holder receives $R$ times the default-free value of the remaining flows, so $P=\sum_kCF_k\,d(t_k)\,\big[S(t_k)+R\,(1-S(t_k))\big]$.

With the same $\lambda$ and $R$ the three give different prices. Recovery of par recovers a fixed 100R, so it is worth less than recovery of market value for a bond trading above par, and more for a deep-discount bond. A hazard calibrated under one convention and reused under another is simply a different model.

**Structural: Merton (1974).** The firm's asset value follows $dV=\mu V\,dt+\sigma_VV\,dW$. The firm owes zero-coupon debt with face $D$ due at $T$, and default happens if $V_T<D$. Equity holders receive $\max(V_T-D,0)$, so equity is a call on the assets:
$$E=V\,N(d_1)-De^{-rT}N(d_2),\qquad d_1=\frac{\ln(V/D)+(r+\tfrac12\sigma_V^2)T}{\sigma_V\sqrt T},\qquad d_2=d_1-\sigma_V\sqrt T.$$
Debt is worth $V-E$, which equals default-free debt minus a put on the assets, $De^{-rT}-\text{Put}(V,D)$. Its yield is $-\ln[(V-E)/D]/T$ and its spread is that yield minus $r$. The risk-neutral default probability is $N(-d_2)$, and $d_2$ is the risk-neutral distance to default in standard deviations. Replacing $r$ with the asset drift $\mu$ gives the real-world distance to default and probability. Because $\mu>r$ for a risky firm, the real-world probability is lower: the gap is the default risk premium. In practice $V$ and $\sigma_V$ are not observed. They are solved from two equations, the equity price and $\sigma_EE=N(d_1)\,\sigma_VV$.

**Where Merton fails.** A diffusion cannot jump across the default barrier, so a healthy firm's spread tends to zero at short maturities, which observed short-dated spreads contradict. Debt has one maturity. Default is triggered only at $T$. Recovery is whatever the assets are worth, typically a high fraction of $D$. Extensions add jumps, early-default barriers and debt structures; the reduced form avoids the problem by fitting $\lambda$ directly.

**What spreads contain.** Longstaff, Mithal and Neis (2005) used credit default swap premia to measure the default component of corporate bond spreads. They found that default risk accounts for the majority of the spread, and that the non-default remainder is related to measures of bond-specific illiquidity. Two consequences follow. A hazard rate backed out of a bond spread with the triangle overstates the pure default intensity. And even a clean default intensity is a $Q$ quantity that includes a risk premium, so it overstates the real-world default frequency.

**Evidence.** Theoretical: the hazard-rate algebra, the credit triangle, the three recovery conventions and the Merton formulas follow from their stated models. The spreads, recovery rates, bond and firm in the worked example, and the short-dated quote below, are synthetic. That default risk explains the majority of corporate spreads, with the rest related to illiquidity, rests on Longstaff, Mithal and Neis's (2005) historical CDS and bond data.""",
        "case": r"""Cedar Capital's credit desk works through three fictional problems. Rates are continuously compounded throughout.

**Step 1: from spread to probability.** An issuer's 5-year spread is 200bp, and the desk assumes 40% recovery. The credit triangle gives $\lambda=0.02/0.6=3.3333\%$ a year. Five-year survival is $e^{-5\lambda}=0.846482$, a cumulative risk-neutral default probability of 15.35%. The one-year default probability is 3.28%.

**Step 2: a risky bond under three conventions.** Price the issuer's fictional 5-year bond, which pays an annual 7% coupon, with that hazard against a flat 4% risk-free rate. Without default risk it would be worth 112.9650. With default risk:
- **Recovery of market value:** discounting at $r+\lambda L=4\%+2\%$ gives 103.4216, a yield of 6.0000% and a spread of exactly 200.0bp.
- **Recovery of par**, paid at the default time: 103.1246, a spread of 206.5bp.
- **Recovery of treasury:** 103.7121, a spread of 193.6bp.
- **Zero recovery:** for reference, 97.5435.

The three conventions span 13bp of spread from one hazard rate and one recovery rate. The bond trades above par, so recovering a fixed 40 per 100 is worth less than recovering 40% of a value near 103. That is why recovery of par gives the lowest price. A desk that backs $\lambda$ out of a CDS spread, which settles on par, and then prices bonds under recovery of market value has quietly changed model by about 6bp.

**Step 3: Merton.** A fictional firm has assets $V=100$, zero-coupon debt with face $D=80$ due in one year, asset volatility 25% and $r=3\%$. Then $d_1=[\ln1.25+(0.03+0.03125)]/0.25=1.1376$ and $d_2=0.8876$. Equity is worth $E=100\,N(1.1376)-80e^{-0.03}N(0.8876)=24.1472$, so debt is worth 75.8528. The debt yields 5.3232%, a spread of 232.3bp. The risk-neutral default probability is $N(-0.8876)=18.74\%$.

**Step 4: what the structural model implies.** Debt equals default-free debt of 77.6356 minus a put worth 1.7828. Dividing the put by the discounted face and by the default probability gives an implied loss given default of 12.3%. That is far from the 60% assumed in Step 1. In Merton, default happens when assets end just below the debt, so the recovery is high, and that is one reason the model's spreads are hard to match to the market with plausible inputs.

**Step 5: risk-neutral against real-world.** With an asset drift of 8% instead of $r$, the distance to default becomes 1.0876 and the real-world default probability 13.84%, against 18.74% under $Q$. The 18.74% prices the debt; it is not a forecast. A credit-risk report that quotes it as the chance of default overstates the frequency by about a third in this example, and more where risk premia are larger.""",
        "workflow": r"""**QuantLib.** Hazard curves and risky bonds are built in (QuantLib 1.44). This recipe reprices Step 2's recovery-of-par bond:

```python
import QuantLib as ql

today = ql.Date(15, 6, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Thirty360(ql.Thirty360.BondBasis)
disc = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.04, dc, ql.Continuous))
hazard = ql.DefaultProbabilityTermStructureHandle(
    ql.FlatHazardRate(today, ql.QuoteHandle(ql.SimpleQuote(0.02 / 0.6)), dc))
sched = ql.Schedule(today, today + ql.Period(5, ql.Years), ql.Period(ql.Annual),
                    ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                    ql.DateGeneration.Backward, False)
bond = ql.FixedRateBond(0, 100.0, sched, [0.07], dc)
bond.setPricingEngine(ql.RiskyBondEngine(hazard, 0.40, disc))
print(bond.NPV())                           # 103.1241
print(hazard.survivalProbability(5.0))      # 0.846482
```

QuantLib returns 103.1241 against the closed form's 103.1246, because the engine discretizes default timing within each coupon period. To build a hazard term structure from a CDS curve, pass `ql.SpreadCdsHelper` objects to `ql.PiecewiseFlatHazardRate`, and price single contracts with `ql.CreditDefaultSwap` and `ql.MidPointCdsEngine`. Standard CDS contracts carry fixed coupons and upfront payments, so read the contract terms before converting quotes.

**Merton calibration.** Solve for $V$ and $\sigma_V$ from the equity value and equity volatility with `scipy.optimize.least_squares` on the two residuals, $E_{\text{model}}-E$ and $N(d_1)\sigma_VV-\sigma_EE$. Use `scipy.stats.norm.cdf`, start from $V=E+D$ and $\sigma_V=\sigma_EE/(E+D)$, and bound both away from zero.

**Diagnostics.**
- Bootstrap hazards from the full CDS term structure and compare them with the triangle. Large gaps mean the flat-hazard shortcut is too crude for the maturity.
- Use the same recovery convention in calibration and pricing, and report the convention next to every hazard rate.
- Check that the hazard term structure is non-negative. A negative implied hazard means inconsistent quotes or a convention mismatch.
- For Merton, check the implied recovery and the short-maturity spread against market levels before trusting any probability.
- Label every probability as $Q$ or $P$.

**Failure modes.**
- Reading a risk-neutral probability, or a hazard backed out of spreads, as a forecast default frequency.
- Treating the whole bond spread as default compensation, when Longstaff, Mithal and Neis attribute part of it to illiquidity.
- Mixing recovery conventions between instruments (Step 2).
- Using Merton for short-dated debt or for firms whose funding can be withdrawn before any single maturity.

**When the model fails.** In Merton the assets follow a diffusion, which cannot jump below the debt, so the model's spread depends on maturity in a way a flat hazard rate does not. Keep the firm of Step 3 and change one input, the maturity of its debt. With the debt due in three months, the spread falls from 232.3bp to 71.4bp, and with the debt due in one month it is about 2bp. The three-month risk-neutral default probability is 3.73%, far from negligible, but the implied loss given default falls to 4.8%, because over a short horizon the assets can end only slightly below the debt. A reduced-form model with a flat hazard keeps the spread the same at every maturity, exactly so under recovery of market value. Suppose this firm's one-month paper is quoted at 200bp. Merton, with the inputs that priced the one-year debt, misses it by about 198bp and treats one-month default protection as nearly free. The check in the diagnostics above, comparing the short-maturity spread and the implied recovery with market levels, exposes the problem before any probability is used.

**What to report.** Give the spread and its source (bond, CDS or model), the recovery convention and rate, the hazard term structure, the survival curve, and both $Q$ and $P$ default probabilities with their assumptions. For structural models, add the implied asset value, asset volatility and implied recovery.""",
        "formula": 's\\approx\\lambda(1-R),\\qquad S(t)=e^{-\\lambda t},\\qquad P_{\\text{RMV}}=\\sum_kCF_k\\,e^{-(r+\\lambda(1-R))t_k},\\qquad E=V\\,N(d_1)-De^{-rT}N(d_2),\\ \\ PD^Q=N(-d_2)',
        "language": 'python',
        "code": r"""from math import sqrt, log, exp

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

# Part A: the credit triangle. 5-year spread 200bp, recovery 40 percent.
spread = 0.02
rec = 0.40
lam = spread / (1 - rec)
print("Hazard rate percent per year:", f"{lam * 100:.4f}")
print("5y survival probability:", f"{exp(-5 * lam):.6f}")
print("5y cumulative default probability percent:", f"{(1 - exp(-5 * lam)) * 100:.2f}")
print("1y default probability percent:", f"{(1 - exp(-lam)) * 100:.2f}")

# Part B: a 5-year 7 percent annual-coupon bond, flat risk-free rate 4 percent
# (continuous compounding), flat hazard from Part A, three recovery conventions.
r = 0.04
cpn = 7.0

def flow(k):
    if k == 5:
        return cpn + 100
    return cpn

rf = 0.0
p_rmv = 0.0
p_rt = 0.0
p_zero = 0.0
for k in range(1, 6):
    d = exp(-r * k)
    s_now = exp(-lam * k)
    rf += flow(k) * d
    # Recovery of market value (Duffie-Singleton): discount at r + lam * (1 - R).
    p_rmv += flow(k) * exp(-(r + lam * (1 - rec)) * k)
    # Recovery of treasury (Jarrow-Turnbull): R times the default-free value of each flow.
    p_rt += flow(k) * d * (s_now + rec * (1 - s_now))
    p_zero += flow(k) * d * s_now

def cont_yield(price):
    lo = -0.2
    hi = 0.5
    for i in range(70):
        mid = (lo + hi) / 2
        v = 0.0
        for k in range(1, 6):
            v += flow(k) * exp(-mid * k)
        if v > price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

# Recovery of par: R x 100 paid at the default time, which arrives at rate lam.
p_rp = p_zero + rec * 100 * lam / (r + lam) * (1 - exp(-(r + lam) * 5))
y_rf = cont_yield(rf)
print("Risk-free price:", f"{rf:.4f}")
print("Price, recovery of market value:", f"{p_rmv:.4f}")
print("Price, recovery of par:", f"{p_rp:.4f}")
print("Price, recovery of treasury:", f"{p_rt:.4f}")
print("Price, zero recovery:", f"{p_zero:.4f}")
print("Yield, recovery of market value, percent:", f"{cont_yield(p_rmv) * 100:.4f}")
print("Spread, recovery of market value, bp:", f"{(cont_yield(p_rmv) - y_rf) * 10000:.1f}")
print("Spread, recovery of par, bp:", f"{(cont_yield(p_rp) - y_rf) * 10000:.1f}")
print("Spread, recovery of treasury, bp:", f"{(cont_yield(p_rt) - y_rf) * 10000:.1f}")

# Part C: Merton (1974). Assets 100, zero-coupon debt face 80 due in 1 year,
# asset volatility 25 percent, risk-free rate 3 percent (continuous).
V = 100.0
D = 80.0
sv = 0.25
rr = 0.03
T = 1.0
d1 = (log(V / D) + (rr + sv * sv / 2) * T) / (sv * sqrt(T))
d2 = d1 - sv * sqrt(T)
equity = V * phi(d1) - D * exp(-rr * T) * phi(d2)
debt = V - equity
y_debt = -log(debt / D) / T
pd_q = phi(-d2)
print("Merton d1:", f"{d1:.4f}")
print("Merton d2 (risk-neutral distance to default):", f"{d2:.4f}")
print("Equity value:", f"{equity:.4f}")
print("Debt value:", f"{debt:.4f}")
print("Debt yield percent:", f"{y_debt * 100:.4f}")
print("Merton credit spread, bp:", f"{(y_debt - rr) * 10000:.1f}")
print("Risk-neutral default probability percent:", f"{pd_q * 100:.2f}")
put = D * exp(-rr * T) - debt
print("Default-free debt value:", f"{D * exp(-rr * T):.4f}")
print("Implied put on the assets:", f"{put:.4f}")
print("Implied loss given default percent:", f"{put / (D * exp(-rr * T) * pd_q) * 100:.1f}")
mu = 0.08
d2p = (log(V / D) + (mu - sv * sv / 2) * T) / (sv * sqrt(T))
print("Real-world distance to default, drift 8 percent:", f"{d2p:.4f}")
print("Real-world default probability percent:", f"{phi(-d2p) * 100:.2f}")

# When the model fails: the same firm with its debt due in 3 months, then in 1 month.
def merton_short(TT):
    a1 = (log(V / D) + (rr + sv * sv / 2) * TT) / (sv * sqrt(TT))
    a2 = a1 - sv * sqrt(TT)
    eq = V * phi(a1) - D * exp(-rr * TT) * phi(a2)
    loss = (D * exp(-rr * TT) - (V - eq)) / (D * exp(-rr * TT) * phi(-a2))
    return [(-log((V - eq) / D) / TT - rr) * 10000, phi(-a2), loss]

ms3 = merton_short(0.25)
ms1 = merton_short(1 / 12)
print("Merton spread, debt due in 3 months, bp:", f"{ms3[0]:.1f}")
print("Merton default probability over 3 months, percent:", f"{ms3[1] * 100:.2f}")
print("Merton implied loss given default, 3 months, percent:", f"{ms3[2] * 100:.1f}")
print("Merton spread, debt due in 1 month, bp:", f"{ms1[0]:.0f}")
print("Miss against a 1-month quote of 200bp, bp:", f"{200 - ms1[0]:.0f}")""",
        "expected": None,
        "task": "A second fictional issuer has a 5-year spread of 300bp, and the desk assumes 25% recovery. With a flat 3.5% risk-free rate (continuous compounding), compute the hazard rate and the 5-year cumulative default probability. Price its 5-year bond, which pays a 2% annual coupon, under recovery of market value, recovery of par (paid at default) and recovery of treasury, and give each spread over the risk-free yield. Then value a firm in the Merton model with V = 100, D = 70 due in 2 years, asset volatility 30% and r = 3.5%: equity, debt, the annualized spread, the risk-neutral default probability, and the real-world probability with an asset drift of 7%. Explain why the ordering of the recovery-of-par and recovery-of-market-value spreads is the reverse of the lesson's 7% bond.",
        "solution": "λ = 0.03/0.75 = 4.00% a year. Five-year survival is e^−0.2 = 0.818731, so the cumulative default probability is 18.13%. The default-free price of the 2% bond is 92.9600. Recovery of market value discounts at 3.5% + 4% × 0.75 = 6.5%, giving 80.5159 and a spread of 300.0bp. Recovery of par gives 76.7591 (the zero-recovery value) + 25 × 0.04/0.075 × (1 − e^−0.375) = 80.9286, a spread of 289.3bp. Recovery of treasury gives 80.8093, a spread of 292.4bp. Merton: d1 = [ln(100/70) + (0.035 + 0.045) × 2]/(0.3√2) = 1.2178 and d2 = 0.7936. Equity = 100N(1.2178) − 70e^−0.07 N(0.7936) = 37.5173, so debt = 62.4827, with a yield of −ln(62.4827/70)/2 = 5.6802% and a spread of 218.0bp. The risk-neutral default probability is N(−0.7936) = 21.37%. With μ = 7% the real-world distance to default is [ln(100/70) + (0.07 − 0.045) × 2]/(0.3√2) = 0.9585, a probability of 16.89%. The ordering reverses because this bond trades far below par. Recovery of market value recovers 25% of a value near 80, about 20 per 100, while recovery of par recovers a fixed 25 per 100. The par convention is therefore worth more, so its price is higher and its spread lower. For the lesson's 7% bond, trading near 103, the comparison went the other way.",
        "questions": [
            ('A 3-year CDS spread is 150bp and the assumed recovery rate is 40%. Using the credit triangle with a flat hazard, what is the hazard rate?', '2.50% per year', '1.50% per year', '0.90% per year', 'λ = s/(1 − R) = 0.015/0.60 = 2.50% a year, so the 3-year cumulative default probability is 1 − e^−0.075 = 7.2%. The figure 1.50% ignores recovery and treats the spread as the hazard. The figure 0.90% multiplies by (1 − R) instead of dividing.'),
            ('Under recovery of market value (Duffie–Singleton) with flat hazard λ, loss fraction L = 1 − R and flat risk-free rate r, how is a risky bond priced?', 'Discount the promised flows at the adjusted rate r + λL', 'Discount the promised flows at r, then multiply by e^(−λT)', 'Discount at r, then add R times the face value at maturity', 'With recovery of market value, the price satisfies the default-free pricing equation with the short rate replaced by r + λL, so each promised flow is discounted at that adjusted rate. Multiplying by e^(−λT) applies a single survival probability to every flow and ignores recovery. Adding R times the face mixes in recovery of par with the wrong timing.'),
            ('In the Merton model a firm has assets V = 120, zero-coupon debt with face 100 due in 1 year, asset volatility 20% and r = 2% (continuous). What is the risk-neutral default probability?', '18.1%', '13.3%', '81.9%', 'd1 = [ln 1.2 + (0.02 + 0.02)]/0.2 = 1.1116 and d2 = d1 − 0.2 = 0.9116, so PD = N(−0.9116) = 18.1%. The figure 13.3% is N(−d1), which uses the wrong standard deviation shift. The figure 81.9% is N(d2), the risk-neutral probability that the firm survives.'),
            ("A bond's spread implies, through the credit triangle, a 5-year default probability of 12%. A colleague reports 12% as the expected default frequency for the risk committee. What is the main problem?", 'It is a risk-neutral figure that includes risk and liquidity premia', 'The triangle is exact for bonds, so 12% understates the real risk', 'The spread should be divided by R, not by 1 − R, so 12% is too high', 'A hazard backed out of a market spread is a Q quantity. It includes the default risk premium and, as Longstaff, Mithal and Neis found, a non-default component related to illiquidity, so it overstates the real-world frequency. The triangle is exact only for an idealized CDS and is approximate for bonds. The triangle is λ ≈ s/(1 − R) because the spread pays for the loss given default, 1 − R, not for the recovery, so the 12% was computed the right way and the problem is its measure.'),
        ],
        "references": [
            ('Merton 1974 · On the Pricing of Corporate Debt: The Risk Structure of Interest Rates', 'https://doi.org/10.1111/j.1540-6261.1974.tb03058.x'),
            ('Jarrow & Turnbull 1995 · Pricing Derivatives on Financial Securities Subject to Credit Risk', 'https://doi.org/10.1111/j.1540-6261.1995.tb05167.x'),
            ('Duffie & Singleton 1999 · Modeling Term Structures of Defaultable Bonds', 'https://doi.org/10.1093/rfs/12.4.687'),
            ('Longstaff, Mithal & Neis 2005 · Corporate Yield Spreads: Default Risk or Liquidity? New Evidence from the Credit Default Swap Market', 'https://doi.org/10.1111/j.1540-6261.2005.00797.x'),
        ],
        "terms": [
            ('Hazard rate', 'The instantaneous rate at which default arrives, given survival so far; with a flat hazard λ the survival probability to time t is e^(−λt).'),
            ('Credit triangle', 'The relation spread ≈ hazard × (1 − recovery), exact for an idealized CDS with a flat hazard and approximate for bonds.'),
            ('Distance to default', 'In the Merton model, the number of standard deviations by which expected log assets at the horizon exceed the debt face; under Q it equals d2.'),
        ],
    },
    {
        "id": '30.7',
        "part": 2,
        "title": 'Interest-rate swaps: par rates, valuation, DV01 and overnight compounding',
        "objective": 'Price a single-curve par swap from discount factors, value an off-market swap and its DV01, compound an overnight rate in arrears, and explain when one curve is not enough.',
        "principle": r"""Lesson 30.3 built discount factors from par bonds. A plain interest-rate swap is priced with the same algebra, and today most swap floating legs pay a compounded overnight rate rather than a forward-looking bank rate. This lesson values swaps on the Cedar curve and states the conventions that make the numbers mean something.

**The two legs.** A fixed-for-floating swap with notional $N$ exchanges, on dates $t_1,\dots,t_n=T$:
- a **fixed leg**: $N\,K\,\tau_i$ at each $t_i$, where $K$ is the fixed rate and $\tau_i$ the accrual fraction under the fixed leg's day count;
- a **floating leg**: $N\,F_i\,\tau_i'$, where $F_i$ is the floating rate for period $i$, set in advance for a term rate or compounded in arrears for an overnight rate.

**Single-curve valuation.** Assume one curve both projects the floating rates and discounts every cash flow. Then the floating rate for period $i$ prices as the forward implied by the curve, $F_i\tau_i'=d(t_{i-1})/d(t_i)-1$, and the floating leg telescopes:
$$PV_{\text{float}}=N\sum_i d(t_i)\Big(\frac{d(t_{i-1})}{d(t_i)}-1\Big)=N\big(d(t_0)-d(T)\big).$$
At the start date, $d(t_0)=1$. The same result holds when the floating leg compounds the overnight rate daily, with no lookback or payment delay: each day's growth factor is a one-day forward, and the product telescopes in the same way. Writing $A=\sum_i\tau_i\,d(t_i)$ for the **annuity**, the fixed leg is worth $NKA$. The **par swap rate** sets the two legs equal:
$$S=\frac{1-d(T)}{\sum_i\tau_i\,d(t_i)}.$$
This is the par-yield formula of Lessons 2.33 and 30.1. Under a single curve, a par swap and a par bond with the same schedule have the same rate, and by the identity in Lesson 30.1, $S$ is the discount-factor-weighted average of the period forwards.

**Off-market swaps.** A swap struck at $K$ that receives fixed is worth
$$V_{\text{rec}}=N\,A\,(K-S).$$
It is the rate difference times the annuity. A receive-fixed swap behaves like a long fixed-rate bond financed at the floating rate: it gains when rates fall.

**Swap DV01.** Two numbers are called DV01, and they differ.
- **Annuity DV01**, $N\,A\times0.0001$: the value change for a 1bp move in the swap's own par rate, holding the annuity fixed. This is the sensitivity that matters to a trader quoting in rate.
- **Curve DV01:** bump every curve input by 1bp, rebuild the curve, and revalue. For an off-market swap, $dV=N\big[(K-S)\,dA-A\,dS\big]$, so the change in the annuity adds a term proportional to $K-S$. Key-rate DV01s (Lesson 30.2) split the curve DV01 by input.

**Compounding in arrears.** A floating leg on SOFR or INDONIA does not know its rate at the start of the period. It compounds the daily rates over the period:
$$R_{\text{comp}}=\Big[\prod_{i}\Big(1+\frac{r_i\,n_i}{B}\Big)-1\Big]\frac{B}{D_c},$$
where $r_i$ is the rate published for business day $i$, $n_i$ the number of calendar days it applies (three for a Friday before a weekend), $B$ the day-count base and $D_c$ the calendar days in the period. With positive rates, compounding makes the result slightly higher than the day-weighted simple average. A rate compounded this way is observed in arrears: the payment is known only at the end of the period, unlike a rate set in advance. The ARRC's SOFR transition material distinguishes in-arrears from in-advance conventions and simple from compound averages, and the New York Fed publishes daily compounded SOFR averages and a SOFR Index for computing compounded rates over custom periods. Which base $B$ applies is a term of the contract and of the benchmark's own publication. The worked examples state their own bases, actual/360 for the SOFR-style week and actual/365 for the rupiah week, as conventions of the examples only, not as statements of either administrator's rule.

**The benchmark transition.** The Alternative Reference Rates Committee, convened by the Federal Reserve and the New York Fed, guided the move from USD LIBOR to SOFR, and its closing report records that all USD LIBOR panel settings ceased after 30 June 2023. A swap that referenced a forward-looking bank rate had to be re-specified on an overnight rate compounded over the interest period. In Indonesia, Bank Indonesia publishes INDONIA, the volume-weighted average rate of unsecured overnight rupiah interbank lending reported by banks, every business day since 1 August 2018. It also publishes compounded INDONIA averages and an INDONIA index, which let a floating leg accrue a rate observed in arrears.

**When one curve is not enough.** The single-curve result needs the curve that projects the floating rates and the curve that discounts the cash flows to be the same. If they differ, the floating leg no longer telescopes, and the par rate becomes $S=\sum_i\tau_iP_d(t_i)F_i\big/\sum_i\tau_iP_d(t_i)$, with forwards $F_i$ from the projection curve and discount factors $P_d$ from the discount curve. Which discount curve applies is itself a convention that can change: the ARRC records that the clearing houses CME and LCH converted discounting and price alignment interest on cleared USD swaps from EFFR to SOFR. Treat the single-curve numbers below as exact only when projection and discounting use the same curve.

**Evidence.** Theoretical: the single-curve par rate, the off-market value and the telescoping floating leg are exact algebra under the stated assumptions. The curve, the swap, the daily rates, the day-count bases of the examples and the term-rate basis below are synthetic. The LIBOR cessation, SOFR, INDONIA and the clearing houses' change of discounting are historical facts recorded in the cited ARRC and Bank Indonesia documents.""",
        "case": r"""Cedar Capital's rates desk treats the Cedar discount factors of Lesson 30.3 (0.970874, 0.933352, 0.889642 and 0.845334 at 1 to 4 years) as a single overnight-index curve, with annual fixed payments and accrual fractions of exactly one year.

**Step 1: the 4-year par swap rate.** The annuity is the sum of the discount factors, $A=3.639202$. The par rate is $S=(1-0.845334)/3.639202=4.2500\%$, exactly the 4-year par bond yield the curve was built from. That is the consistency check promised in Lesson 30.3: under one curve and one schedule, the swap and the bond quote the same rate. Weighting the four one-year forwards by their discount factors gives the same 4.2500%.

**Step 2: an off-market swap.** The desk receives a fixed 4.00% annually on USD 10 million and pays floating. The fixed leg is worth $NKA=0.04\times3.639202\times10{,}000{,}000=1{,}455{,}680.80$ and the floating leg $(1-0.845334)\times10{,}000{,}000=1{,}546{,}660.85$, so the swap is worth $-$USD 90,980.05 to the receiver. The shortcut $N\,A\,(K-S)=10{,}000{,}000\times3.639202\times(-0.0025)$ gives the same $-90{,}980.05$. The desk receives 25bp less than the market's par rate on an annuity worth 3.64 years.

**Step 3: two DV01s.** The annuity DV01 is $NA\times10^{-4}=3.639202\times10{,}000{,}000\times0.0001$, or USD 3,639.20 per basis point of the swap rate. Bumping all four input quotes by 1bp and rebootstrapping gives a curve DV01 of USD 3,617.68, and a value change of $-$USD 3,616.83 for the up move. The gap of about USD 21 is the $(K-S)\,dA$ term. Higher rates shrink the annuity, which reduces the cost of being 25bp below market. For a par swap the two DV01s would agree to first order.

**Step 4: a compounded SOFR-style week.** A floating period runs from Monday 2 March to Monday 9 March 2026, seven calendar days. The fictional overnight rates are 4.30%, 4.31%, 4.29% and 4.32% from Monday to Thursday, and 4.35% on Friday, which applies for three days. On actual/360, the convention this example states, the growth factor is
$$\Big(1+\tfrac{0.0430}{360}\Big)\Big(1+\tfrac{0.0431}{360}\Big)\Big(1+\tfrac{0.0429}{360}\Big)\Big(1+\tfrac{0.0432}{360}\Big)\Big(1+\tfrac{0.0435\times3}{360}\Big)=1.000841093.$$
The compounded rate is $(1.000841093-1)\times360/7=4.3256\%$, against a day-weighted simple average of 4.3243%. The compounding effect is 0.133bp over one week, and the interest on USD 10 million is USD 8,410.93. Over a 3-month or 1-year period the effect grows roughly in proportion to the period's length.

**Step 5: an INDONIA-style week.** Same calendar, fictional rupiah rates of 5.90%, 5.92%, 5.88%, 5.91% and 5.95%, with actual/365 as the example's convention. The compounded rate is 5.9253% against a simple average of 5.9229%. On Rp 100 billion the week's interest is Rp 113,636,375. Before a real contract, read the benchmark's published methodology and the contract's terms for the base, the observation period and the treatment of holidays.""",
        "workflow": r"""**QuantLib (1.44).** The recipe rebuilds the Cedar curve of Lesson 30.3 and values Step 2's swap as a SOFR overnight-indexed swap on that single curve:

```python
import QuantLib as ql

today = ql.Date(15, 6, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Thirty360(ql.Thirty360.BondBasis)

def schedule(years):
    return ql.Schedule(today, today + ql.Period(years, ql.Years), ql.Period(ql.Annual),
                       ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                       ql.DateGeneration.Backward, False)

helpers = [ql.FixedRateBondHelper(ql.QuoteHandle(ql.SimpleQuote(100.0)), 0, 100.0,
                                  schedule(years), [coupon], dc)
           for years, coupon in [(1, 0.03), (2, 0.035), (3, 0.0395), (4, 0.0425)]]
curve = ql.PiecewiseLogLinearDiscount(today, helpers, dc)
curve.enableExtrapolation()          # the last SOFR fixing runs past 15 June 2030
handle = ql.YieldTermStructureHandle(curve)

sofr = ql.Sofr(handle)               # projects SOFR off the same curve: single-curve
swap = ql.OvernightIndexedSwap(ql.Swap.Receiver, 10_000_000, schedule(4), 0.04, dc, sofr)
swap.setPricingEngine(ql.DiscountingSwapEngine(handle))
print(f"{swap.fairRate():.6%}", f"{swap.NPV():.2f}", f"{swap.fixedLegBPS():.2f}")
```

It prints a fair rate of 4.250000%, a value of −90980.23 and a fixed-leg BPS of 3639.20. The fair rate and the BPS match Steps 1 and 3. The value differs from Step 2's −USD 90,980.05 by USD 0.18, because QuantLib compounds SOFR over the business days of its SOFR fixing calendar, on actual/360. The swap ends on Saturday 15 June 2030, so the last fixing, on Friday 14 June, runs to Monday 17 June. The compounding period then ends two days after the accrual period and past the curve's last node, which is why the recipe calls `curve.enableExtrapolation()`; without it, valuation fails on that fixing. Holidays in the fixing calendar move the fixings in the same way. Check each class's signature in the installed version's documentation before relying on default arguments; calendars, fixing lags and payment lags change the numbers.

**Without QuantLib.** Compute $A$ and $S$ from discount factors with numpy. Compute compounded rates with `np.prod(1 + r * n / basis)`, using a business-day calendar to generate the $n_i$; `pandas.bdate_range` with a holiday list does this. Compare your compounded rate with the administrator's published compounded average or index for the same dates, as a test of your calendar and conventions.

**Diagnostics.**
- A par swap must value to zero on the curve that produced its rate. Rebuild and check after every change.
- Under a single curve, the swap rate at each input maturity must equal the input par rate (Step 1). A difference means mismatched schedules, day counts or interpolation.
- Report both the annuity DV01 and the curve DV01, and explain the gap for off-market trades (Step 3).
- For compounded legs, check the weekend and holiday day weights. A Friday counted once instead of three times understates the accrual by two days of interest.

**Failure modes.**
- Treating an overnight-compounded leg as if its rate were known at the start of the period.
- Applying the single-curve formula when the projection curve and the discount curve differ.
- Mixing day-count bases between legs without saying so: take each leg's day count from the contract and state it separately.
- Reading the INDONIA or SOFR conventions of a worked example as the benchmark's official rule.

**When the model fails.** The single-curve answer assumes that the rate the floating leg pays is the rate the curve discounts at. Suppose instead that the swap's floating leg paid a fictional term rate whose forwards sit 15bp above the overnight forwards in every year, with every cash flow still discounted on the overnight curve. The floating leg is then worth USD 1,601,248.88, not USD 1,546,660.85. The par rate on the term index is 4.4000%, not 4.2500%, and the receive-fixed 4% swap is worth −USD 145,568.08 instead of −USD 90,980.05. The single-curve model overstates the receiver's value by USD 54,588.03, 15.0 times the annuity DV01: a first-order error, not a rounding issue. None of the single-curve checks flags it, because the curve still reprices its overnight inputs and an overnight par swap still values to zero. What catches it is repricing a quoted par swap on the floating leg's own index: at a market rate of 4.40%, the single-curve model values that swap at USD 54,588.03 instead of zero, so the forwards must come from a projection curve built from that index's own quotes.

**What to report.** Give the curve and its date, each leg's schedule, day count, payment and compounding conventions, the par rate, the value, the annuity and curve DV01s with signs, and the key-rate DV01s. For a floating period in progress, also report the accrued compounded rate to date.""",
        "formula": 'S=\\frac{1-d(T)}{\\sum_i\\tau_i\\,d(t_i)},\\qquad V_{\\text{rec}}=N\\,A\\,(K-S),\\qquad R_{\\text{comp}}=\\Big[\\prod_i\\Big(1+\\frac{r_i n_i}{B}\\Big)-1\\Big]\\frac{B}{D_c}',
        "language": 'python',
        "code": r"""# Single-curve swap valuation on the Cedar discount factors of Lesson 30.3.
def bootstrap(shift):
    z1 = 0.03 + shift
    p2 = 0.035 + shift
    p3 = 0.0395 + shift
    p4 = 0.0425 + shift
    d1 = 1 / (1 + z1)
    d2 = (1 - p2 * d1) / (1 + p2)
    d3 = (1 - p3 * (d1 + d2)) / (1 + p3)
    d4 = (1 - p4 * (d1 + d2 + d3)) / (1 + p4)
    return [d1, d2, d3, d4]

d = bootstrap(0.0)
annuity = d[0] + d[1] + d[2] + d[3]
par = (1 - d[3]) / annuity
print("Annuity, sum of discount factors:", f"{annuity:.6f}")
print("4y par swap rate percent:", f"{par * 100:.4f}")

# Par swap rate as a discount-factor-weighted average of 1y forwards.
fwd_avg = (d[0] * (1 / d[0] - 1) + d[1] * (d[0] / d[1] - 1) + d[2] * (d[1] / d[2] - 1) + d[3] * (d[2] / d[3] - 1)) / annuity
print("Weighted average of forwards percent:", f"{fwd_avg * 100:.4f}")

# Receive fixed 4 percent annually, pay floating, notional 10 million.
notional = 10000000
k = 0.04
fixed_leg = k * annuity * notional
float_leg = (1 - d[3]) * notional
print("Fixed leg PV:", f"{fixed_leg:.2f}")
print("Floating leg PV:", f"{float_leg:.2f}")
print("Receive-fixed swap value:", f"{fixed_leg - float_leg:.2f}")
print("Value from (K - S) x annuity x N:", f"{(k - par) * annuity * notional:.2f}")
print("Annuity DV01 per bp of swap rate:", f"{annuity * notional * 0.0001:.2f}")

# Curve DV01: bump every input quote by 1bp, rebootstrap, revalue.
def swap_value(dd):
    return (k * (dd[0] + dd[1] + dd[2] + dd[3]) - (1 - dd[3])) * notional

v_up = swap_value(bootstrap(0.0001))
v_dn = swap_value(bootstrap(-0.0001))
print("Curve DV01, central difference:", f"{(v_dn - v_up) / 2:.2f}")
print("Value change for +1bp on all quotes:", f"{v_up - (fixed_leg - float_leg):.2f}")

# Compounding in arrears: Monday 2 March to Monday 9 March 2026 (7 calendar days).
# Friday's rate applies for 3 calendar days. Fictional daily rates, percent.
days = [1, 1, 1, 1, 3]
sofr = [4.30, 4.31, 4.29, 4.32, 4.35]

def compound(rates, basis):
    growth = 1.0
    weighted = 0.0
    for i in range(5):
        growth = growth * (1 + rates[i] / 100 * days[i] / basis)
        weighted += rates[i] * days[i]
    return [growth, (growth - 1) * basis / 7 * 100, weighted / 7]

c = compound(sofr, 360)
print("SOFR-style growth factor:", f"{c[0]:.9f}")
print("SOFR-style compounded rate ACT/360 percent:", f"{c[1]:.4f}")
print("Day-weighted simple average percent:", f"{c[2]:.4f}")
print("Compounding effect, bp:", f"{(c[1] - c[2]) * 100:.3f}")
print("Interest on USD 10m for the week:", f"{(c[0] - 1) * notional:.2f}")

# The same mechanics for an INDONIA-style rupiah rate; ACT/365 is this example's convention.
indo = [5.90, 5.92, 5.88, 5.91, 5.95]
ci = compound(indo, 365)
print("INDONIA-style compounded rate ACT/365 percent:", f"{ci[1]:.4f}")
print("INDONIA-style simple average percent:", f"{ci[2]:.4f}")
print("Interest on Rp 100 billion for the week, Rp:", f"{(ci[0] - 1) * 100000000000:.0f}")

# When the model fails: the floating leg pays a fictional term rate whose forwards sit
# 15bp above the overnight forwards; every cash flow is still discounted on the overnight curve.
basis = 0.0015
float_term = float_leg + basis * annuity * notional
print("Term-rate floating leg PV:", f"{float_term:.2f}")
print("Par rate on the term index percent:", f"{float_term / notional / annuity * 100:.4f}")
print("Receive-fixed swap value on the term index:", f"{fixed_leg - float_term:.2f}")
print("Single-curve overstatement of the receiver's value:", f"{float_term - float_leg:.2f}")
print("Overstatement in annuity DV01s:", f"{(float_term - float_leg) / (annuity * notional * 0.0001):.1f}")
print("Single-curve value of a 4.40% receive-fixed par swap on the term index:", f"{(0.044 - par) * annuity * notional:.2f}")""",
        "expected": None,
        "task": "Use the later-day curve from Lesson 30.3's assignment: a 1-year zero at 4.00% and annual par yields of 4.40%, 4.60% and 4.70% at 2, 3 and 4 years. Compute the annuity and the 4-year single-curve par swap rate. Value a swap that receives a fixed 4.50% annually on USD 25 million. Give its annuity DV01, and its curve DV01 from bumping all four quotes by 1bp and rebootstrapping. Then compound a SOFR-style week, Monday to Monday, with fictional daily rates of 3.62%, 3.60%, 3.61% and 3.63% (Monday to Thursday) and 3.66% on Friday, on actual/360, and compute the interest on USD 25 million. Explain why the curve DV01 is below the annuity DV01 for this swap, and what would change if the swap's floating leg referenced a rate other than the one used to discount it.",
        "solution": 'The discount factors are 0.961538, 0.917330, 0.873396 and 0.831560, so A = 3.583824 and S = (1 − 0.831560)/3.583824 = 4.7000%, equal to the 4-year par input. Receiving 4.50% is 20bp below market: V = 25,000,000 × 3.583824 × (0.045 − 0.047) = −USD 179,191.22. The fixed leg is worth USD 4,031,802.41 and the floating leg USD 4,210,993.63. The annuity DV01 is 3.583824 × 25,000,000 × 0.0001 = USD 8,959.56. The curve DV01 from rebootstrapping is USD 8,917.62. The week compounds to (1.000706850 − 1) × 360/7 = 3.6352% against a simple average of 3.6343%, and the interest on USD 25 million is USD 17,671.24. The curve DV01 is lower because the swap is off-market: when rates rise, the annuity shrinks, which reduces the cost of receiving 20bp below the par rate. That is the (K − S) dA term, worth about USD 42 per bp here. If the floating leg referenced a different rate from the discount rate, the floating leg would no longer telescope to N(1 − d(T)). Its forwards would come from a projection curve for that index, its cash flows would be discounted on the discount curve, and the par rate would be Σ τ P_d F / Σ τ P_d. The single-curve answers above would then be approximations whose error depends on the spread between the two curves.',
        "questions": [
            ('Annual discount factors on a single curve are 0.97, 0.93 and 0.89 for 1, 2 and 3 years. What is the 3-year par swap rate with annual fixed payments and accrual fractions of one?', '3.94%', '3.96%', '4.49%', 'S = (1 − 0.89)/(0.97 + 0.93 + 0.89) = 0.11/2.79 = 3.94%. The figure 3.96% is the 3-year spot rate, 0.89^(−1/3) − 1, which weights only the final date. The figure 4.49% is the 2y1y forward, 0.93/0.89 − 1. The par swap rate averages all three forwards with discount-factor weights, so on a rising curve it lies below both.'),
            ('A swap receives a fixed 3.00% on USD 50 million. The current par rate for its remaining term is 3.40% and its annuity is 4.5. What is it worth to the fixed receiver?', '−USD 900,000', '+USD 900,000', '−USD 200,000', "V = N × A × (K − S) = 50,000,000 × 4.5 × (0.030 − 0.034) = −USD 900,000. The receiver is paid 40bp less than the market rate for 4.5 years of annuity value. The positive figure has the sign reversed. The figure −USD 200,000 is one year's rate gap on the notional, without discounting or the remaining term."),
            ("A floating leg compounds a daily overnight rate on actual/360. Friday's published rate is 5.00%, and Saturday and Sunday have no publication. How does Friday's rate enter the growth factor?", 'Once, as 1 + 0.05 × 3/360 for three days', 'Three times, as (1 + 0.05/360) cubed', 'Once, as 1 + 0.05/360, with no weekend accrual', "The lesson's compounding formula applies each published rate once, weighted by the calendar days it covers, so Friday contributes 1 + 0.05 × 3/360. Cubing a one-day factor compounds over days with no published rate, which that formula does not do; the difference is tiny but it is a different number. Ignoring the weekend loses two days of interest."),
            ("A swap's floating leg is projected on one curve, and all its cash flows are discounted on a different curve. Which single-curve result no longer holds?", 'The floating leg is worth N(1 − d(T)) on the discount curve', 'The fixed leg is worth N × K × A, with A from the discount curve', 'A swap struck at its own fair rate is worth zero on these curves', "The telescoping step needs each period's forward to come from the discount curve itself. With a separate projection curve the floating leg is worth N Σ τ P_d F, not N(1 − d(T)), so the par rate becomes Σ τ P_d F / Σ τ P_d. The fixed leg is still N × K times the annuity on the discount curve, and a swap struck at its fair rate is worth zero by the definition of that rate."),
        ],
        "references": [
            ('Alternative Reference Rates Committee 2023 · Closing report', 'https://www.newyorkfed.org/medialibrary/Microsites/arrc/files/2023/ARRC-Closing-Report.pdf'),
            ('Alternative Reference Rates Committee · SOFR transition', 'https://www.newyorkfed.org/arrc/sofr-transition'),
            ('Bank Indonesia · INDONIA, Compounded INDONIA, INDONIA Index and JIBOR', 'https://www.bi.go.id/en/fungsi-utama/moneter/indonia-jibor/default.aspx'),
        ],
        "terms": [
            ('Par swap rate', 'The fixed rate that makes a swap worth zero at inception; under a single curve it equals (1 − d(T)) divided by the annuity.'),
            ('Annuity', "The present value of receiving one unit of rate per year on the fixed leg's schedule, the sum of accrual fractions times discount factors; it converts a rate difference into value."),
            ('Compounding in arrears', "Accruing a floating leg by compounding each day's published overnight rate over the period, so that the payment is known only at its end."),
        ],
    },
    {
        "id": '30.8',
        "part": 2,
        "title": 'Immunization: Redington, Fisher–Weil, twists and collateral',
        "objective": "Immunize a liability with two zero-coupon bonds under Redington's conditions, measure the surplus under parallel shifts and twists, and explain why duration matching does not protect against curve reshaping or collateral calls.",
        "principle": r"""Lesson 30.2 measured a bond's sensitivity to rates. An institution with fixed liabilities, such as a pension fund, an insurer or a bank's term deposits, cares about the difference between two such sensitivities: assets minus liabilities. Immunization chooses the assets so that this difference, the **surplus**, is protected against rate changes.

**Redington's conditions (1952).** Let $A(y)$ and $L(y)$ be the present values of assets and liabilities at a flat yield $y$, and $S=A-L$ the surplus. Redington, an actuary writing about life-office valuation, observed that a small parallel change $\Delta y$ leaves the surplus at least unchanged if three conditions hold:
- **Present values match:** $A=L$.
- **Durations match:** $D_A=D_L$, so the first-order term $-(D_AA-D_LL)\Delta y$ vanishes. With equal values, matching dollar durations is the same as matching DV01s.
- **Asset convexity at least liability convexity:** $C_A\ge C_L$, so the second-order term $\tfrac12(C_AA-C_LL)(\Delta y)^2$ is non-negative.

Then $\Delta S\approx\tfrac12A\,(C_A-C_L)(\Delta y)^2\ge0$ for small moves in either direction. With zero-coupon assets around a single liability of maturity $T$, the convexity condition becomes a dispersion condition. If the assets' Macaulay durations straddle $T$, their weighted spread $\sum_iw_i(t_i-T)^2$ is positive, and this is what makes $C_A>C_L$. A **barbell** of short and long bonds has more dispersion, and therefore more convexity, than a **bullet** near $T$.

**Fisher and Weil (1971).** Redington used a single flat yield. Fisher and Weil defined duration against a parallel shift of the whole continuously compounded spot curve. With spot rates $z(t)$, a flow's present value is $CF\,e^{-z(t)t}$, and a shift $\varepsilon$ multiplies it by $e^{-\varepsilon t}$. The Fisher–Weil duration is $\sum_kt_k\,PV_k/\sum_kPV_k$, with each $PV_k$ taken on the spot curve. On a non-flat curve this differs from a yield-based duration, and immunization should use it: match present values on the curve and Fisher–Weil durations. Fisher and Weil showed that a portfolio whose duration in this sense equals the investment horizon guarantees at least the return implied by the initial curve when the curve shifts in parallel.

**Cash-flow matching against immunization.** Buying a zero-coupon bond that matures on the liability date with the liability's face (**dedication**) removes rate risk entirely, at whatever price that bond trades. Immunization uses whatever bonds are available and cheapest, and it pays for that freedom with three exposures.
- **Rebalancing drift.** After rates move, the assets' duration no longer equals the liability's, so the portfolio must be rebalanced. Coupon-bearing portfolios also drift as time passes, because their durations fall more slowly than calendar time.
- **Non-parallel shifts.** Redington and Fisher–Weil protect against one shape of move. Under a twist, the short asset and the long asset move differently from the liability. The surplus change is then first order, not second order, and its sign depends on the twist. The convexity "gain" in a parallel shift is the other side of this exposure: the more dispersed the assets, the larger both are. Key-rate DV01s (Ho 1992, Lesson 30.2) show the mismatch, and principal components (Litterman and Scheinkman 1991) suggest which twists to stress.
- **Liquidity and collateral.** Immunization is a statement about values. If the duration comes from derivatives or repo, such as receive-fixed swaps or leveraged government bond holdings, a rise in rates creates a hedge loss that must be paid in cash as collateral now. The offsetting fall in the value of the liabilities produces no cash. The Bank of England has described forced gilt selling by liability-driven investment funds, and a temporary purchase facility, during the 2022 disruption. A hedge that was correct in value terms can still require urgent cash.

**A caution on the parallel-shift "gain".** Under Redington's conditions a matched book gains from every parallel move. If curves only ever moved in parallel, a free lunch would exist, which is a hint that the model of curve moves is incomplete, not that the gain is real money. The convexity advantage is paid for by exposure to reshaping, and in markets it is priced into the yields of convex bonds.

**Evidence.** Theoretical: Redington's conditions, Fisher–Weil duration and the surplus expansions follow from discounting on a curve. The liability, the bonds, the curves and the scenarios in the worked example and below are synthetic. The account of forced gilt selling in 2022 is a historical observation, taken from the Bank of England's description.""",
        "case": r"""A fictional Indonesian pension plan owes Rp 10 billion in 7 years. Cedar Capital immunizes it on a flat 6% curve (annual compounding) using 3-year and 10-year zero-coupon government bonds.

**Step 1: weights.** The liability is worth $PV_L=10\text{ billion}/1.06^7$, or Rp 6,650,571,136. For zeros, Macaulay duration is the maturity, so the present-value weights solve $w_3\cdot3+w_{10}\cdot10=7$ with $w_3+w_{10}=1$. That gives $w_{10}=4/7=0.571429$ and $w_3=0.428571$. The plan invests Rp 2,850,244,773 in the 3-year zero (face Rp 3,394,687,128) and Rp 3,800,326,364 in the 10-year zero (face Rp 6,805,805,714).

**Step 2: Redington's convexity condition.** With convexity $t(t+1)/1.06^2$ for a zero, the assets' convexity is 60.5198 against the liability's 49.8398. The dispersion of asset maturities around 7 is $\tfrac37\times16+\tfrac47\times9=12.0000$ years squared, positive as the straddle requires. The DV01s match: Rp 806,673 for the 3-year zero plus Rp 3,585,214 for the 10-year zero equals the liability's Rp 4,391,887 per basis point.

**Step 3: parallel shifts.** After a 100bp rise to 7% the surplus is +Rp 3,304,994. After a 100bp fall to 5% it is +Rp 3,819,404. Both are positive, as Redington predicts, and both are close to the convexity estimate $\tfrac12(60.5198-49.8398)\times6{,}650{,}571{,}136\times0.01^2$, or Rp 3,551,391. The gain is about 5bp of the liability's value: small, and it is the reward for the exposure in Step 4.

**Step 4: a twist.** Let the curve twist linearly in maturity: $-50$bp at 3 years and $+50$bp at 10 years, which is +7.14bp at the liability's 7 years. The surplus becomes $-$Rp 102,693,063, about 1.5% of the liability. The long asset loses far more than the liability, and the short asset's gain does not make up the difference. The reverse twist gives +Rp 112,588,956. The key-rate DV01s of Step 2 predict $-$Rp 107,556,407, with the remaining gap due to convexity. A twist of this size is a first-order event for this book, while a 100bp parallel shift is a second-order one.

**Step 5: drift.** After the 100bp rise the 10-year zero has fallen more than the 3-year zero, so the assets' Macaulay duration is 6.8868 against the liability's 7. To stay immunized the plan must sell some of the 3-year zero and buy more of the 10-year zero, a trade it has to fund in the market at the new prices.

**Step 6: Fisher–Weil on a rising curve.** Suppose the spot curve is instead 5.0% at 3 years, 6.0% at 7 years and 6.5% at 10 years (annual compounding). For zeros the Fisher–Weil duration is still the maturity, so the present-value weights are unchanged. The face amounts change, though: Rp 3,299,514,605 at 3 years and Rp 7,133,734,997 at 10 years. Each is the weight times the liability's present value, grown at that bond's own spot rate. Immunizing with one flat yield would have bought the wrong faces.""",
        "workflow": r"""**Solve holdings as a constrained least-squares problem.** With more candidate bonds, or with key-rate targets, immunization is a small optimization. Choose non-negative face amounts so that the assets match the liability's PV and each of its DV01s as closely as possible. With as many independent conditions as bonds the match is exact; with more conditions than bonds it is a least-squares compromise, and the misses are the residual exposures to report.

```python
import numpy as np
from scipy import optimize

def immunize(B, target):
    # B: one row per condition (PV, then DV01s), one column per candidate bond, per unit face.
    # target: the liability's PV and DV01s. Returns non-negative faces and relative misses.
    scaled = B / target[:, None]                  # each condition relative to its target
    res = optimize.lsq_linear(scaled, np.ones(len(target)), bounds=(0, np.inf))
    return res.x, B @ res.x / target - 1

y = 0.06                                          # Step 1: zeros at 3 and 10 years
B = np.array([[(1 + y) ** -3, (1 + y) ** -10],
              [3 / (1 + y) * (1 + y) ** -3 * 1e-4, 10 / (1 + y) * (1 + y) ** -10 * 1e-4]])
target = np.array([1e10 / (1 + y) ** 7, 7 / (1 + y) * 1e10 / (1 + y) ** 7 * 1e-4])
faces, miss = immunize(B, target)                 # faces 3.3947e9 and 6.8058e9, misses ~ 0
```

To match key rates, add one row per key-rate DV01, filled from your curve (Lesson 30.3) with tent bumps (Lesson 30.2), and add candidate bonds until the misses are acceptable. cvxpy expresses the same problem with extra constraints, such as issue limits or a cost objective. Check any solution by full repricing under each scenario.

**Stress, don't just match.** Run at least a parallel shift of $\pm100$bp and $\pm200$bp, a steepener and a flattener pivoting at the liability's maturity, and a curvature move. Size the twists from the first three principal components of your own history of curve changes. Report the surplus under each, by full repricing.

**Diagnostics.**
- Check the PV, DV01 and convexity conditions numerically after every trade and every day.
- Track the duration gap through time and set a rebalancing band; record the cost of each rebalance.
- Compare the key-rate DV01 profile of assets and liabilities bucket by bucket. A matched total with mismatched buckets is the twist exposure of Step 4.
- Model liquidity explicitly when the hedge uses swaps, futures or repo. Estimate the collateral call under each stress and compare it with the cash and liquid assets available within the call's deadline.

**Failure modes.**
- Treating the parallel-shift convexity gain as profit (Step 3) while ignoring the twist exposure it implies (Step 4).
- Immunizing with a single yield on a sloped curve: the wrong faces (Step 6).
- Forgetting that the liability's own measurement can change. If the discount rate is set by a rule or a regulator, immunize against that rate, not against the market curve you prefer.
- Hedging with leveraged instruments without a liquidity buffer for collateral calls.

**When the model fails.** Redington's conditions protect the surplus against parallel moves only, and a barbell is exposed to a change in curvature, the middle of the curve moving against both ends as in Lesson 30.2's curvature factor. Let the 3- and 10-year rates rise by 20bp while the 7-year rate falls by 20bp. The surplus becomes −Rp 175,542,951, a loss of 2.64% of the liability's present value and 53.1 times the gain from a 100bp parallel rise. The key-rate estimate of −Rp 175,675,464 is close, because this is a first-order loss: the assets' DV01 sits in the 3- and 10-year buckets (Rp 806,673 and Rp 3,585,214 per basis point), and the liability's entire Rp 4,391,887 sits at 7 years, where the assets have none. Matching total DV01 hid that mismatch. The bucket-by-bucket comparison in the diagnostics shows it before any trade, and dedication, a 7-year zero with the liability's face, would leave the surplus unchanged under this move and every other.

**What to report.** Give the liability's PV, duration, convexity and key-rate profile, the same for the assets, the surplus under each stress, the rebalancing rule, and, for derivative overlays, the cash needed under each stress alongside the cash available.""",
        "formula": 'A=L,\\qquad D_A=D_L,\\qquad C_A\\ge C_L\\quad\\Longrightarrow\\quad \\Delta S\\approx\\tfrac12A\\,(C_A-C_L)(\\Delta y)^2\\ge0;\\qquad D_{FW}=\\frac{\\sum_kt_k\\,CF_k\\,e^{-z(t_k)t_k}}{\\sum_kCF_k\\,e^{-z(t_k)t_k}}',
        "language": 'python',
        "code": r"""# Liability: Rp 10 billion due in 7 years. Flat curve 6 percent, annual compounding.
L = 10000000000.0
y = 0.06
pv_l = L / (1 + y) ** 7
print("Liability PV, Rp:", f"{pv_l:.0f}")

# Redington with a 3-year and a 10-year zero: match PV and Macaulay duration 7.
# w3 * 3 + w10 * 10 = 7 and w3 + w10 = 1.
w10 = (7 - 3) / (10 - 3)
w3 = 1 - w10
pv3 = w3 * pv_l
pv10 = w10 * pv_l
f3 = pv3 * (1 + y) ** 3
f10 = pv10 * (1 + y) ** 10
print("PV weight in the 3y zero:", f"{w3:.6f}")
print("PV weight in the 10y zero:", f"{w10:.6f}")
print("PV in the 3y zero, Rp:", f"{pv3:.0f}")
print("PV in the 10y zero, Rp:", f"{pv10:.0f}")
print("Face of the 3y zero, Rp:", f"{f3:.0f}")
print("Face of the 10y zero, Rp:", f"{f10:.0f}")

# Convexity (years squared, annual compounding): t(t+1)/(1+y)^2 for a zero.
conv_a = (w3 * 3 * 4 + w10 * 10 * 11) / (1 + y) ** 2
conv_l = 7 * 8 / (1 + y) ** 2
print("Asset convexity:", f"{conv_a:.4f}")
print("Liability convexity:", f"{conv_l:.4f}")
print("Dispersion of asset times around 7, years squared:", f"{w3 * 16 + w10 * 9:.4f}")

# DV01s (Rp per bp): modified duration x PV x 0.0001.
dv3 = 3 / (1 + y) * pv3 * 0.0001
dv10 = 10 / (1 + y) * pv10 * 0.0001
dvl = 7 / (1 + y) * pv_l * 0.0001
print("DV01 of the 3y zero, Rp:", f"{dv3:.0f}")
print("DV01 of the 10y zero, Rp:", f"{dv10:.0f}")
print("DV01 of the liability, Rp:", f"{dvl:.0f}")

def surplus(s3, s7, s10):
    a = f3 / (1 + y + s3) ** 3 + f10 / (1 + y + s10) ** 10
    return a - L / (1 + y + s7) ** 7

print("Surplus after +100bp parallel, Rp:", f"{surplus(0.01, 0.01, 0.01):.0f}")
print("Surplus after -100bp parallel, Rp:", f"{surplus(-0.01, -0.01, -0.01):.0f}")
print("Convexity estimate for 100bp, Rp:", f"{0.5 * (conv_a - conv_l) * pv_l * 0.0001:.0f}")

# Twist, linear in maturity: -50bp at 3y, +50bp at 10y, so +7.14bp at 7y.
def twist(t):
    return -0.005 + (t - 3) / 7 * 0.01

print("Twist shift at 7y, bp:", f"{twist(7) * 10000:.2f}")
print("Surplus after the twist, Rp:", f"{surplus(twist(3), twist(7), twist(10)):.0f}")
print("Surplus after the reverse twist, Rp:", f"{surplus(-twist(3), -twist(7), -twist(10)):.0f}")
krd_est = -(dv3 * twist(3) * 10000 + dv10 * twist(10) * 10000) + dvl * twist(7) * 10000
print("Key-rate DV01 estimate of the twist, Rp:", f"{krd_est:.0f}")

# Drift: after a 100bp rise the asset duration no longer matches.
p3 = f3 / (1 + y + 0.01) ** 3
p10 = f10 / (1 + y + 0.01) ** 10
print("Asset Macaulay duration after +100bp:", f"{(3 * p3 + 10 * p10) / (p3 + p10):.4f}")

# Fisher-Weil on a rising curve: spot 5.0 (3y), 6.0 (7y), 6.5 (10y) percent, annual.
s3 = 0.05
s7 = 0.06
s10 = 0.065
pv_l2 = L / (1 + s7) ** 7
g3 = w3 * pv_l2 * (1 + s3) ** 3
g10 = w10 * pv_l2 * (1 + s10) ** 10
print("Fisher-Weil face of the 3y zero, Rp:", f"{g3:.0f}")
print("Fisher-Weil face of the 10y zero, Rp:", f"{g10:.0f}")

# When the model fails: a curvature move. The 3- and 10-year rates rise 20bp,
# the 7-year rate falls 20bp.
fly = surplus(0.002, -0.002, 0.002)
print("Surplus after the curvature move, Rp:", f"{fly:.0f}")
print("Curvature-move loss, percent of the liability PV:", f"{-fly / pv_l * 100:.2f}")
print("Curvature-move loss over the +100bp parallel gain:", f"{-fly / surplus(0.01, 0.01, 0.01):.1f}")
print("Key-rate DV01 estimate of the curvature move, Rp:", f"{-(dv3 + dv10) * 20 - dvl * 20:.0f}")""",
        "expected": None,
        "task": "A second fictional plan owes Rp 25 billion in 6 years. Immunize it on a flat 7% curve (annual compounding) with 2-year and 12-year zeros. Compute the liability's present value, the present-value weights, the amounts invested and the face amounts, and the asset and liability convexities. Compute the surplus after parallel shifts of ±100bp, and after a twist that is linear in maturity, with −50bp at 2 years and +50bp at 12 years. Compare the result with the lesson's 3-year and 10-year barbell, and explain what the wider barbell buys and what it costs.",
        "solution": "The liability is worth 25 billion/1.07^6 = Rp 16,658,555,595. The weights solve 2w2 + 12w12 = 6, so w12 = 0.4 and w2 = 0.6: Rp 9,995,133,357 in the 2-year zero (face Rp 11,443,428,181) and Rp 6,663,422,238 in the 12-year zero (face Rp 15,007,303,518). The asset convexity is (0.6 × 2 × 3 + 0.4 × 12 × 13)/1.07² = 57.6470 against the liability's 6 × 7/1.07² = 36.6844, and the dispersion of maturities around 6 is 0.6 × 16 + 0.4 × 36 = 24 years squared. After +100bp the surplus is +Rp 16,261,252; after −100bp it is +Rp 18,766,910. The twist is −10bp at the liability's 6 years and gives a surplus of −Rp 362,191,339, about 2.2% of the liability, against 1.5% for the lesson's barbell. The wider barbell buys more convexity, so the parallel-shift gains are larger relative to the liability (about 10bp against 5bp). It costs more twist exposure, because the 12-year bond carries the long end's move with no offsetting liability cash flow near it. The protection is against the move that matters least and the exposure is to the move that matters most, which is why a bullet near the liability's maturity, or key-rate matching, is often preferred.",
        "questions": [
            ('A liability has Macaulay duration 5 years. You immunize it on a flat curve with a 2-year zero and an 8-year zero. What share of the asset present value goes into the 8-year zero?', '50%', '62.5%', '37.5%', "Matching duration gives 2(1 − w) + 8w = 5, so w = (5 − 2)/(8 − 2) = 0.5. The figure 62.5% is 5/8, which weights by the ratio of durations instead of solving the matching equation. The figure 37.5% is 3/8, a similar slip. With both zeros straddling 5 years, the dispersion is 0.5 × 9 + 0.5 × 9 = 9 years squared, so Redington's convexity condition holds."),
            ("A portfolio matches the present value and duration of a liability, but its convexity is lower than the liability's. What happens to the surplus after a parallel shift of ±100bp?", 'It falls for both a rise and a fall in rates', 'It rises for both moves, as for any matched book', 'It is unchanged, because duration is matched', "With matched PV and duration, ΔS ≈ ½A(C_A − C_L)(Δy)², which is negative for either sign of Δy when C_A < C_L. That is why Redington's third condition requires asset convexity at least equal to the liability's. Matched duration removes only the first-order term, so the surplus is not unchanged. Gains in both directions need the opposite convexity ordering."),
            ('An immunized book has DV01s (Rp per bp) of 800,000 for its 3-year asset and 3,600,000 for its 10-year asset, against 4,400,000 for its 7-year liability. The curve twists: 3-year −50bp, 7-year +7bp, 10-year +50bp. What is the approximate change in surplus?', 'About −Rp 109 million', 'About −Rp 140 million', 'About +Rp 109 million', "Assets: −(800,000 × (−50) + 3,600,000 × 50) = 40m − 180m = −Rp 140 million. The liability falls by 4,400,000 × 7 = Rp 30.8 million, which helps the surplus. Net: −140 + 30.8 = −Rp 109.2 million. The figure −Rp 140 million ignores the liability's move, and the positive figure has the sign reversed. Matched total DV01 does not protect against this twist."),
            ('A pension fund hedges its liabilities with receive-fixed swaps. Rates rise sharply: the swaps lose value, and the liabilities fall in value by about the same amount. Why might the fund still be forced to sell assets?', 'The swap loss is a collateral call due in cash now; the liability gain gives no cash', 'Rising rates increase the present value of the liabilities, widening the deficit', 'The swap DV01 exceeds the liability DV01, so the hedge loses more than the liabilities gain', "Derivative hedges are marked to market and collateralized, so a hedge loss must be paid in cash within the call's deadline. The fall in the value of the liabilities produces no cash. That mismatch between value and cash drove the forced gilt selling the Bank of England described in 2022. Rising rates lower, not raise, the liabilities' present value. The stem says the two values move by about the same amount, so a DV01 mismatch is not the cause."),
        ],
        "references": [
            ('Redington 1952 · Review of the Principles of Life-office Valuations', 'https://doi.org/10.1017/S0020268100052811'),
            ('Fisher & Weil 1971 · Coping with the Risk of Interest-Rate Fluctuations: Returns to Bondholders from Naive and Optimal Strategies', 'https://doi.org/10.1086/295402'),
            ('Ho 1992 · Key Rate Durations: Measures of Interest Rate Risks', 'https://doi.org/10.3905/jfi.1992.408049'),
        ],
        "terms": [
            ('Immunization', "Choosing assets so that the surplus over a liability is protected against small parallel rate changes: matched present value, matched duration and asset convexity at least the liability's."),
            ('Fisher–Weil duration', 'Duration measured against a parallel shift of the continuously compounded spot curve, with each cash flow discounted at its own spot rate.'),
            ('Barbell', 'A portfolio concentrated in short and long maturities around a target; it has more convexity than a bullet of the same duration, and more exposure to twists.'),
        ],
    },
    {
        "id": '30.9',
        "part": 3,
        "title": 'Capstone: a yield-curve construction and bond valuation platform',
        "objective": 'Join bootstrapping, Nelson–Siegel fitting, pricing, DV01, key-rate risk and scenarios into one tested pipeline, and know what each check proves and what it cannot.',
        "principle": r"""The course built its tools one at a time: bond arithmetic (30.1), duration and key-rate risk (30.2), bootstrapping (30.3), Nelson–Siegel fitting (30.4), short-rate models (30.5), credit (30.6), swaps (30.7) and immunization (30.8). A platform joins the first four and the scenario logic of 30.8 into one pipeline: quotes, then curves, then prices, then risk, then scenarios. The capstone asks you to build it so that every stage can be checked on its own. Five design rules carry most of the weight.

**Conventions travel with the numbers.** Every quote carries its instrument type, coupon frequency, compounding, day count, settlement and source. Most curve errors are convention errors: an annual par yield read as semiannual, a money-market rate read as a zero rate, or a continuous zero compared with an annual one. In this capstone, quotes are annual-coupon par yields with whole-year accruals (30/360 on anniversary dates), zero rates are continuously compounded, and forwards are quoted with annual compounding. Each printed figure says which.

**Two curves, two jobs.** The bootstrapped curve reprices every input exactly, so it is the curve for pricing and hedging instruments like the inputs. Between nodes it inherits the interpolation choice of Lesson 30.3: here, log-linear discount factors, which give flat forwards. The Nelson–Siegel curve is smooth and has four parameters. It is the curve for analysis, relative value and an explicit view on the long end, and it does not reprice the inputs. Its residuals are the measure of what it gives up. The U.S. Treasury builds its par curve to reprice its inputs with a monotone convex method, while the BIS documentation of central-bank zero-coupon curves reports that most use Nelson–Siegel or Svensson. Both choices are defensible for their purpose, and neither is correct for every purpose.

**Risk is defined by the bump.** A DV01 is a derivative with respect to a chosen risk factor. Moving every continuously compounded zero rate by 1bp, moving every par quote by 1bp and rebootstrapping, and moving one Nelson–Siegel parameter are three different questions with three different answers. An analytic DV01 and a bump-and-reprice DV01 must agree when they refer to the same factor. When they refer to different factors, a difference is expected, and the platform should explain it rather than hide it.

**Key rates partition the parallel move.** Tent functions at the key maturities, with the end tents extended flat, sum to one at every maturity (Lesson 30.2), so the key-rate DV01s must sum to the parallel DV01. That is a free consistency test. A sum that misses points to a gap in the tents, an extrapolation rule that differs between the two calculations, or a cash flow priced off the wrong curve.

**Report full repricing; use first-order numbers as checks.** Scenario results come from repricing every cash flow on the shifted curve. The DV01 and key-rate estimates sit beside them, and the gap between the two is the second-order term. A large gap means the scenario is large relative to the linear approximation, or the portfolio's first-order exposures offset each other, so convexity dominates the outcome.

Short-rate models, credit spreads, swaps and liabilities plug into the same skeleton. A model curve from Lesson 30.5 can be compared with the bootstrap like the Nelson–Siegel curve here. A hazard-rate curve from Lesson 30.6 adds a second discounting layer, a swap from Lesson 30.7 is two legs priced on the curve, and a liability from Lesson 30.8 is a negative position in the same portfolio.

**Evidence.** Theoretical and synthetic: the bootstrap, the pricing and the risk measures are exact consequences of discounting, and the Nelson–Siegel curve is a statistical model fitted to the bootstrapped zeros. Every input, from the quotes and the portfolio to the mistyped quote below, is synthetic. How the Treasury and the BIS-reporting central banks build their curves rests on their published documents.""",
        "case": r"""Cedar Capital rebuilds its curve end to end. The Treasury case shows the standard: the publisher describes its inputs and method, but not its code, so an independent rebuild has to state its own inputs, interpolation and checks. The quotes below are illustrative, not Treasury output.

**Step 1: bootstrap and test.** The quotes extend Lesson 30.3's Cedar set: a 1-year zero at 3.00% (annual compounding) and annual-coupon par yields of 3.50%, 3.95%, 4.25%, 4.45%, 4.70% and 4.90% at 2, 3, 4, 5, 7 and 10 years. The 1- to 5-year discount factors follow by direct substitution. At 7 and 10 years the par condition includes the interpolated discount factors at 6, 8 and 9 years, so the worksheet solves each of those nodes by Newton's method on $c\sum_k d(k)+d(T)=1$. The 5-, 7- and 10-year discount factors are 0.802351, 0.721571 and 0.614348. The continuously compounded zero rates rise from 2.9559% at 1 year to 4.8719% at 10 years. All seven inputs reprice within 1e-8 per 100 of face, which is the first unit test. The annual forwards run from 3.0000% to 5.5087%, all positive, and they are flat between the 5-, 7- and 10-year nodes by construction.

**Step 2: Nelson–Siegel fit.** The fit uses the seven node zeros (continuous, percent), with ordinary least squares for fixed $\lambda$ as in Lesson 30.4, and a grid of $\lambda$ from 0.1 to 2.0 in steps of 0.1. The RMSE is 1.801bp at $\lambda=0.3$ and 2.445bp at $\lambda=0.6$, and the grid's best value is $\lambda=1.3$ with an RMSE of 0.568bp. The RMSE has two valleys, near 0.3 and near 1.3, with a ridge between them. A local optimizer started at Lesson 30.4's value of 0.6 could stop in either valley, which is why the platform scans a grid first. At $\lambda=1.3$, $\beta_0=5.3310$, $\beta_1=-2.3624$ and $\beta_2=-3.6727$ (percent). The fitted short rate $\beta_0+\beta_1$ is 2.9687%. The lowest instantaneous forward out to 30 years (continuous) is 2.7617%, positive. The NS forward rises towards $\beta_0=5.3310\%$ at the long end. The bootstrap's highest forward is 5.5087% with annual compounding, which is 5.3623% continuously compounded, so compare like with like: the smooth curve sits about 3bp lower at the long end, and any 30-year price inherits that choice and the extrapolation rule.

**Step 3: price a portfolio on both curves.** The portfolio holds three annual-coupon bonds: a 3-year 5% bond (USD 10 million face), a 5-year 6% bond (USD 10 million) and a 10-year 4% bond (USD 5 million). Valued on a coupon date, so clean and dirty prices coincide, their prices on the bootstrap curve are 102.9336, 106.8844 and 92.9166, and the portfolio is worth USD 25,627,626.60. On the NS curve the prices differ by +2.36, −2.11 and +3.09 cents per 100 of face, so the portfolio is worth USD 1,788.59 more. A few cents per 100 is roughly half a basis point of yield, consistent with the fit's RMSE. For a bond that is not an input, this difference is a direct measure of model risk.

**Step 4: risk.** The analytic DV01 for a parallel shift in continuous zero rates is $\sum_k t_k\,CF_k\,d(t_k)\times10^{-4}$, summed over all bonds: USD 11,601.0079. A central-difference bump of $\pm1$bp gives USD 11,601.0087. The two agree to within a thousandth of a dollar, and the gap is the cubic term of the central difference, $\sum_k t_k^3CF_kd(t_k)h^3/6$. Bumping every par quote by 1bp and rebootstrapping gives USD 11,245.85, a ratio of 0.9694. This is not a bug. A 1bp move in an annually compounded par yield moves each continuous zero rate by slightly less than 1bp, so the two DV01s answer different questions. The key-rate DV01s, with tents at 2, 5 and 10 years flat beyond the end keys, are USD 2,469.65, 5,719.09 and 3,412.27. Their sum, USD 11,601.01, equals the parallel DV01: the second unit test.

**Step 5: scenarios.** A parallel rise of 100bp changes the portfolio by −USD 1,127,127.06 and a fall of 100bp by +USD 1,194,691.92. The DV01 estimate is −USD 1,160,100.79 for the rise, and the same amount with a positive sign for the fall. The repriced changes are both more favourable than that, by different amounts, and the difference is convexity. A twist of −25bp at 2 years to +25bp at 10 years, linear in maturity and flat outside, moves the 5-year key by −6.25bp. Full repricing gives +USD 13,424.54 against a key-rate estimate of +USD 12,178.63. The first-order terms largely offset, so the always-positive second-order term is about a tenth of the total.""",
        "workflow": r"""**Structure the code as modules with tests.** One workable layout is a single package with:
- `conventions` (day counts, schedules, compounding conversions);
- `quotes` (loading, with source and timestamp for every row);
- `bootstrap` and `interpolation` (log-linear discount factors, linear zeros, monotone convex);
- `parametric` (NS and NSS, with a grid over $\lambda$ before any local refinement);
- `pricer`, `risk` (analytic, bump and key-rate) and `scenarios`;
- `tests` and a `README`.

Keep the curve object immutable, and write each scenario as a function that returns a new curve. Bumps then cannot leak into the base case.

**Cross-check with QuantLib (1.44).** The recipe below rebuilds the bootstrap curve and the 10-year bond's price, and it fits a Nelson–Siegel curve to the same bonds' prices:

```python
import QuantLib as ql

today = ql.Date(15, 6, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Thirty360(ql.Thirty360.BondBasis)

def schedule(years):
    return ql.Schedule(today, today + ql.Period(years, ql.Years), ql.Period(ql.Annual),
                       ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                       ql.DateGeneration.Backward, False)

quotes = [(1, 0.03), (2, 0.035), (3, 0.0395), (4, 0.0425), (5, 0.0445), (7, 0.047), (10, 0.049)]
helpers = [ql.FixedRateBondHelper(ql.QuoteHandle(ql.SimpleQuote(100.0)), 0, 100.0,
                                  schedule(y), [c], dc) for y, c in quotes]
curve = ql.PiecewiseLogLinearDiscount(today, helpers, dc)
handle = ql.YieldTermStructureHandle(curve)
print([round(curve.discount(float(t)), 6) for t in range(1, 11)])

bond = ql.FixedRateBond(0, 100.0, schedule(10), [0.04], dc)
bond.setPricingEngine(ql.DiscountingBondEngine(handle))
print(bond.cleanPrice())

bonds = [ql.FixedRateBond(0, 100.0, schedule(y), [c], dc) for y, c in quotes]
fit_helpers = [ql.BondHelper(ql.QuoteHandle(ql.SimpleQuote(100.0)), b) for b in bonds]
ns = ql.FittedBondDiscountCurve(today, fit_helpers, dc, ql.NelsonSiegelFitting())
print(list(ns.fitResults().solution()))
```

The first two printed results match Steps 1 and 3 to the printed decimals. The fitted curve is a different estimator: it minimizes weighted price errors rather than zero-rate errors. With its default settings, it settled at a decay parameter near 0.26, close to the lesser valley of Step 2, and its discount factors differ from the bootstrap's by up to about 0.001 (at 7 years). Fit from several starting values and compare before you trust a single run.

**Tests to automate.** Each of these is a few lines of `pytest`:
- inputs reprice within 1e-8 per 100;
- discount factors decrease and forwards are positive on a fine grid;
- key-rate DV01s sum to the parallel DV01;
- analytic and bump DV01s agree within the cubic term;
- a par bond prices at 100 on its own curve;
- rebuilding from the same inputs gives identical output.

Add a regression test that stores today's curve and fails when tomorrow's code changes it without a change in inputs.

**Failure modes.**
- Reporting the NS curve's price for an input bond as if it were a market price.
- Choosing $\lambda$ with one local optimizer run.
- Mixing par-quote DV01s from one system with zero-rate DV01s from another in a single hedge ratio.
- Extrapolating flat zeros past 10 years without saying so.
- Trusting a twist estimate from key rates when the first-order terms offset.

**When the model fails.** The pipeline's tests check the curve against its own inputs, so a wrong input can pass them. Suppose the 7-year quote is typed as 4.07% instead of 4.70%. The bootstrap still reprices all seven inputs within 1e-8 per 100, and every forward is still positive: the lowest, from 5 to 7 years, is 2.9711%. The portfolio's value moves by only −USD 3,502.68, because only the 10-year bond has cash flows beyond 5 years and the unchanged 10-year quote still anchors its value. Yet the curve is badly wrong where the portfolio does not look: a 7-year bond with a 4.70% coupon, which should price at par, prices at 103.7658, and the forward from 7 to 10 years is 7.4174%. The check that catches it is the forward-jump report that criterion 3 of the rubric asks for. The forward falls 238.60bp at the 5-year node and then jumps 444.63bp at the 7-year node, against 5.97bp there on the correct curve: the sawtooth that Lesson 30.3 traced to a bad quote. The repricing test, the positivity test and the portfolio's value all missed it.

**What to report.** List the inputs with sources and conventions, the interpolation and extrapolation rules, the repricing errors, the minimum forward, the NS parameters with the RMSE profile over $\lambda$, the prices on both curves, the DV01s with the factor each refers to, the key-rate profile, and each scenario by full repricing beside its first-order estimate.""",
        "formula": 'c\\sum_{k=1}^{T}d(k)+d(T)=1,\\qquad \\text{DV01}=10^{-4}\\sum_k t_k\\,CF_k\\,d(t_k),\\qquad \\sum_j \\text{KRD}_j=\\text{DV01}_{\\text{parallel}}',
        "language": 'python',
        "code": r"""import numpy as np
from math import exp, log, sqrt

# Quotes: a 1y zero at 3.00% and annual-coupon par yields at 2-10y, percent, annual
# compounding, whole-year accruals (30/360 with anniversary dates).
mats = [1, 2, 3, 4, 5, 7, 10]
quotes = [3.00, 3.50, 3.95, 4.25, 4.45, 4.70, 4.90]
idx = np.array(range(10))

def setv(v, i, x):
    return np.where(idx == i, x, v)

# Log-linear discount factors between nodes, i.e. flat forwards.
def fill(dlo, x, k, n):
    return exp(((n - k) * log(dlo) + k * log(x)) / n)

# Newton on the par condition when the node's earlier years are interpolated.
def solve_gap(c, s_prev, dlo, n):
    x = dlo
    for it in range(30):
        s = 0.0
        ds = 0.0
        for k in range(1, n + 1):
            v = fill(dlo, x, k, n)
            s += v
            ds += k / n * v / x
        x = x - (c * (s_prev + s) + x - 1) / (c * ds + 1)
    return x

def bootstrap(shift):
    d = setv(idx * 0.0, 0, 1 / (1 + quotes[0] / 100 + shift))
    for j in range(1, 5):
        c = quotes[j] / 100 + shift
        d = setv(d, j, (1 - c * sum(d[0:j])) / (1 + c))
    d7 = solve_gap(quotes[5] / 100 + shift, sum(d[0:5]), d[4], 2)
    d = setv(setv(d, 5, fill(d[4], d7, 1, 2)), 6, d7)
    d10 = solve_gap(quotes[6] / 100 + shift, sum(d[0:7]), d7, 3)
    d = setv(setv(d, 7, fill(d7, d10, 1, 3)), 8, fill(d7, d10, 2, 3))
    return setv(d, 9, d10)

# Module 1: bootstrap, repricing test, forwards.
d = bootstrap(0.0)
worst = 0.0
for j in range(7):
    m = mats[j]
    c = quotes[j] / 100
    worst = max(worst, abs((c * sum(d[0:m]) + d[m - 1] - 1) * 100))
print("All inputs reprice within 1e-8 per 100:", worst < 0.00000001)
fmin = 100.0
fmax = -100.0
prev = 1.0
for k in range(10):
    f = (prev / d[k] - 1) * 100
    fmin = min(fmin, f)
    fmax = max(fmax, f)
    prev = d[k]
    print("Year", k + 1, "discount factor:", f"{d[k]:.6f}")
    print("Year", k + 1, "zero rate, continuous, percent:", f"{-log(d[k]) / (k + 1) * 100:.4f}")
print("Lowest 1y forward, annual, percent:", f"{fmin:.4f}")
print("Highest 1y forward, annual, percent:", f"{fmax:.4f}")
print("Highest 1y forward, continuous, percent:", f"{log(1 + fmax / 100) * 100:.4f}")

# Module 2: Nelson-Siegel fit to the seven node zeros (continuous, percent).
def slope_load(lam, t):
    return (1 - exp(-lam * t)) / (lam * t)

def curve_load(lam, t):
    return slope_load(lam, t) - exp(-lam * t)

def det3(a11, a12, a13, a21, a22, a23, a31, a32, a33):
    return a11 * (a22 * a33 - a23 * a32) - a12 * (a21 * a33 - a23 * a31) + a13 * (a21 * a32 - a22 * a31)

def node_zero(i):
    return -log(d[mats[i] - 1]) / mats[i] * 100

def fit(lam):
    s1 = 0.0
    s2 = 0.0
    s11 = 0.0
    s12 = 0.0
    s22 = 0.0
    r0 = 0.0
    r1 = 0.0
    r2 = 0.0
    for i in range(7):
        l1 = slope_load(lam, mats[i])
        l2 = curve_load(lam, mats[i])
        y = node_zero(i)
        s1 += l1
        s2 += l2
        s11 += l1 * l1
        s12 += l1 * l2
        s22 += l2 * l2
        r0 += y
        r1 += y * l1
        r2 += y * l2
    det = det3(7.0, s1, s2, s1, s11, s12, s2, s12, s22)
    b0 = det3(r0, s1, s2, r1, s11, s12, r2, s12, s22) / det
    b1 = det3(7.0, r0, s2, s1, r1, s12, s2, r2, s22) / det
    b2 = det3(7.0, s1, r0, s1, s11, r1, s2, s12, r2) / det
    sse = 0.0
    for i in range(7):
        e = node_zero(i) - (b0 + b1 * slope_load(lam, mats[i]) + b2 * curve_load(lam, mats[i]))
        sse += e * e
    return [b0, b1, b2, sqrt(sse / 7) * 100]

print("NS RMSE at lambda 0.3, bp:", f"{fit(0.3)[3]:.3f}")
print("NS RMSE at lambda 0.6, bp:", f"{fit(0.6)[3]:.3f}")
lam = 0.1
best_rmse = 1000.0
for k in range(20):
    r = fit(0.1 * (k + 1))
    if r[3] < best_rmse:
        best_rmse = r[3]
        lam = 0.1 * (k + 1)
b = fit(lam)
print("Best lambda on the grid 0.1 to 2.0:", round(lam, 1))
print("NS RMSE at the best lambda, bp:", f"{b[3]:.3f}")
print("beta0 (long-end level) percent:", f"{b[0]:.4f}")
print("beta1 (slope) percent:", f"{b[1]:.4f}")
print("beta2 (curvature) percent:", f"{b[2]:.4f}")
print("NS short rate beta0+beta1 percent:", f"{b[0] + b[1]:.4f}")
nsfmin = 100.0
for k in range(600):
    t = 0.05 * (k + 1)
    nsfmin = min(nsfmin, b[0] + b[1] * exp(-lam * t) + b[2] * lam * t * exp(-lam * t))
print("Lowest NS instantaneous forward to 30y, percent:", f"{nsfmin:.4f}")
dns = idx * 0.0
for k in range(10):
    t = k + 1
    dns = setv(dns, k, exp(-(b[0] + b[1] * slope_load(lam, t) + b[2] * curve_load(lam, t)) / 100 * t))

# Module 3: pricer with scenario shifts to continuous zero rates.
# kind 0 none, 1 parallel, 2-4 key-rate tents at 2, 5, 10y, 5 twist (-size at 2y, +size at 10y).
def shift(kind, size, t):
    w = 0.0
    if kind == 1:
        w = 1.0
    if kind == 2:
        w = min(1.0, max(0.0, (5 - t) / 3))
    if kind == 3:
        w = max(0.0, min((t - 2) / 3, (10 - t) / 5))
    if kind == 4:
        w = min(1.0, max(0.0, (t - 5) / 5))
    if kind == 5:
        w = min(1.0, max(-1.0, (t - 6) / 4))
    return w * size

def bond_price(dd, m, c, kind, size):
    pv = 0.0
    for k in range(1, m + 1):
        cf = c
        if k == m:
            cf = c + 100
        pv += cf * dd[k - 1] * exp(-shift(kind, size, k) * k)
    return pv

bm = [3, 5, 10]
bc = [5.0, 6.0, 4.0]
bf = [10000000, 10000000, 5000000]

def portfolio(dd, kind, size):
    v = 0.0
    for j in range(3):
        v += bond_price(dd, bm[j], bc[j], kind, size) * bf[j] / 100
    return v

for j in range(3):
    pb = bond_price(d, bm[j], bc[j], 0, 0.0)
    pn = bond_price(dns, bm[j], bc[j], 0, 0.0)
    print("Bond", bm[j], "y price, bootstrap curve:", f"{pb:.4f}")
    print("Bond", bm[j], "y price, NS minus bootstrap, cents per 100:", f"{(pn - pb) * 100:.2f}")
v0 = portfolio(d, 0, 0.0)
print("Portfolio value, bootstrap curve:", f"{v0:.2f}")
print("Portfolio value, NS minus bootstrap:", f"{portfolio(dns, 0, 0.0) - v0:.2f}")

# Module 4: risk. Analytic DV01 for a parallel move in continuous zeros, then bumps.
an = 0.0
for j in range(3):
    for k in range(1, bm[j] + 1):
        cf = bc[j]
        if k == bm[j]:
            cf = bc[j] + 100
        an += k * cf * d[k - 1] * bf[j] / 100 * 0.0001
print("Analytic DV01, parallel zero shift:", f"{an:.4f}")
print("Bump-and-reprice DV01, parallel zero shift:", f"{(portfolio(d, 1, -0.0001) - portfolio(d, 1, 0.0001)) / 2:.4f}")
qdv = (portfolio(bootstrap(-0.0001), 0, 0.0) - portfolio(bootstrap(0.0001), 0, 0.0)) / 2
print("DV01 to a 1bp bump of every par quote:", f"{qdv:.2f}")
print("Ratio of quote DV01 to zero DV01:", f"{qdv / an:.4f}")

def krd(kind):
    return (portfolio(d, kind, -0.0001) - portfolio(d, kind, 0.0001)) / 2

kr2 = krd(2)
kr5 = krd(3)
kr10 = krd(4)
print("Key-rate DV01 at 2y:", f"{kr2:.2f}")
print("Key-rate DV01 at 5y:", f"{kr5:.2f}")
print("Key-rate DV01 at 10y:", f"{kr10:.2f}")
print("Sum of key-rate DV01s:", f"{kr2 + kr5 + kr10:.2f}")

# Module 5: scenarios by full repricing, against the first-order estimates.
print("Value change, +100bp parallel:", f"{portfolio(d, 1, 0.01) - v0:.2f}")
print("Value change, -100bp parallel:", f"{portfolio(d, 1, -0.01) - v0:.2f}")
print("DV01 estimate for +100bp:", f"{-an * 100:.2f}")
print("Value change, twist -25bp at 2y to +25bp at 10y:", f"{portfolio(d, 5, 0.0025) - v0:.2f}")
print("Key-rate estimate of the twist:", f"{-(kr2 * -25 + kr5 * -6.25 + kr10 * 25):.2f}")

# When the model fails: the 7-year quote typed as 4.07 instead of 4.70. The 1- to 5-year
# factors do not change, so rebuild the 7- and 10-year nodes from them.
t7 = solve_gap(0.0407, sum(d[0:5]), d[4], 2)
dt = setv(setv(d, 5, fill(d[4], t7, 1, 2)), 6, t7)
t10 = solve_gap(quotes[6] / 100, sum(dt[0:7]), t7, 3)
dt = setv(setv(setv(dt, 7, fill(t7, t10, 1, 3)), 8, fill(t7, t10, 2, 3)), 9, t10)
typo = [3.00, 3.50, 3.95, 4.25, 4.45, 4.07, 4.90]
worst_t = 0.0
for j in range(7):
    worst_t = max(worst_t, abs((typo[j] / 100 * sum(dt[0:mats[j]]) + dt[mats[j] - 1] - 1) * 100))
fmin_t = 100.0
prev = 1.0
for k in range(10):
    fmin_t = min(fmin_t, (prev / dt[k] - 1) * 100)
    prev = dt[k]
print("Mistyped 7y quote, inputs reprice within 1e-8 per 100:", worst_t < 0.00000001)
print("Mistyped 7y quote, lowest 1y forward, annual, percent:", f"{fmin_t:.4f}")
print("Mistyped 7y quote, forward 7y-10y, annual, percent:", f"{(dt[6] / dt[7] - 1) * 100:.4f}")
print("Mistyped 7y quote, portfolio value change:", f"{portfolio(dt, 0, 0.0) - v0:.2f}")
print("Mistyped 7y quote, price of a 7y bond with a 4.70% coupon:", f"{bond_price(dt, 7, 4.70, 0, 0.0):.4f}")
print("Mistyped 7y quote, forward jump at the 5y node, bp:", f"{((dt[4] / dt[5] - 1) - (dt[3] / dt[4] - 1)) * 10000:.2f}")
print("Mistyped 7y quote, forward jump at the 7y node, bp:", f"{((dt[6] / dt[7] - 1) - (dt[5] / dt[6] - 1)) * 10000:.2f}")
print("Correct curve, forward jump at the 7y node, bp:", f"{((d[6] / d[7] - 1) - (d[5] / d[6] - 1)) * 10000:.2f}")""",
        "expected": None,
        "task": r"""Build the platform in Python on your own computer (numpy and scipy, optionally QuantLib), with a quotes file of your own construction or public par yields cited with source and date. Start by changing the worksheet's 10-year quote from 4.90% to 5.00%. Recompute the discount factors, the 10-year bond's price, the portfolio's analytic and bump DV01s and the key-rate DV01s, and the NS grid, and say what a single quote change did to your choice of $\lambda$. Then build the full platform and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output.

1. **Conventions.** Every input records instrument, coupon frequency, compounding, day count, settlement and source; every printed rate states its compounding.
2. **Exact bootstrap.** All inputs reprice within 1e-8 per 100 of face, checked by an automated test for at least two interpolation methods.
3. **Forward sanity.** Forwards on a fine grid are all positive, and the largest jump at a node is reported and explained.
4. **Parametric fit.** NS (and optionally NSS) is fitted with a grid over the decay parameter, the RMSE profile is shown, and the residual at every input is reported in basis points.
5. **Pricing.** Bond prices on both curves agree with QuantLib or a hand calculation to 1e-6 per 100, and the differences between curves are reported in cents per 100.
6. **Risk.** Analytic and bump-and-reprice DV01s agree to within the size of the cubic term; key-rate DV01s sum to the parallel DV01; the par-quote DV01 is reported and the difference explained.
7. **Scenarios.** Parallel ±100bp, a twist and a curvature move are reported by full repricing beside their first-order estimates.
8. **Tests and README.** A test suite covering criteria 2, 3, 5 and 6 passes from a clean checkout, and the README states the limitations: a single curve, no credit or optionality, no bid–ask, the interpolation and extrapolation choices, and the timing of the quotes.""",
        "solution": 'With the 10-year quote at 5.00%, the 1- to 7-year discount factors are unchanged, and the 8-, 9- and 10-year factors become 0.681241, 0.643166 and 0.607218. The 7- to 10-year annual forwards rise from 5.5087% to 5.9201%, a jump of about 47bp at the 7-year node. The 10-year bond is worth 92.1444, and the portfolio USD 25,589,014.88. The analytic DV01 is USD 11,562.6029 and the bump DV01 USD 11,562.6037. The key-rate DV01s are USD 2,469.65, 5,718.74 and 3,374.22, summing to USD 11,562.60; the 5-year key moves slightly because its tent covers the 8- and 9-year cash flows. The NS grid changes shape: the RMSE is now lowest at λ = 0.7 (2.568bp) on a flat valley from 0.5 to 0.8, and λ = 1.3 gives 3.389bp. One quote moved the chosen λ from 1.3 to 0.7 and raised the best-fit RMSE from 0.568bp to 2.568bp. A decay parameter chosen once and frozen is therefore a model assumption to monitor, not a constant. A full-marks submission contains a quotes file with provenance, a README listing the conventions and limitations, a test suite that runs green, a notebook with the curves, forwards, residuals, RMSE profile, prices on both curves, the DV01 and key-rate tables and the scenario results, and a short paragraph explaining each difference between estimates. Worked check of criterion 2 for the variant: the 10-year par condition is 5.00 × (sum of the ten discount factors) + 100 × d(10) = 5.00 × 7.855639 + 100 × 0.607218 = 39.278196 + 60.721804 = 100.000000. The unrounded residual is about 3e-14 per 100, far inside the 1e-8 tolerance. Worked check of criterion 6: the bump DV01 exceeds the analytic DV01 by USD 0.0008, which equals the cubic term Σ t³ CF d(t) h³/6 with h = 1bp. The difference is the approximation error the theory predicts, not a coding error.',
        "questions": [
            ("A platform's analytic DV01 for a parallel shift in continuously compounded zero rates is USD 50,000. Bumping every annually compounded par quote by 1bp and rebootstrapping gives USD 48,500. What is the most likely explanation?", 'The two DV01s measure different risk factors, so a gap is expected', 'The bootstrap fails to reprice its own inputs and must be debugged first', 'The 1bp bump is too large, so only the analytic value can be trusted', "A 1bp move in annual par yields moves each continuous zero rate by slightly less than 1bp, so the par-quote DV01 is smaller, about 3% here, as in the lesson's 0.9694 ratio. Both numbers are right for their own question. A repricing failure would show in the repricing test, not as a uniform 3% gap. A bump that is too large would move the central difference only by the tiny cubic term."),
            ('Key-rate DV01s with tents at 2, 5 and 10 years are USD 3,000, 6,500 and 4,000, and the parallel DV01 computed separately is USD 14,800, both computed by bumping the same continuously compounded zero rates. What does this indicate?', 'An error: tents that sum to one must give key rates summing to 14,800', 'Nothing: key-rate DV01s are not expected to add up to the parallel DV01', 'Convexity: the difference is the second-order term of the parallel shift', 'The key-rate DV01s sum to 13,500, not 14,800. Because the tents sum to one at every maturity, the sum of key-rate bumps is the parallel bump, so the totals must agree up to rounding. A gap of USD 1,300 points to tents that leave some maturities uncovered, such as no flat extension before 2 years or beyond 10 years, or to a cash flow priced off a different curve. Convexity cannot explain it, because both figures are first-order 1bp sensitivities.'),
            ("A Nelson–Siegel fit's RMSE over the decay parameter λ is 1.8bp at 0.3, 2.4bp at 0.6 and 0.6bp at 1.3. A colleague runs a local optimizer starting at λ = 0.6 and reports λ = 0.31. What should the platform do?", 'Scan a grid over λ first, then refine from the best grid point', 'Accept λ = 0.31, because the optimizer converged to a minimum of the RMSE', "Fix λ = 0.6, because it is the value used in the earlier lesson's fit", 'The RMSE has two valleys, and a local optimizer finds the one downhill from its start. The grid shows λ ≈ 1.3 fits three times better. Convergence proves only a local minimum. Fixing λ at an earlier value ignores that a single quote change can move the best λ, as in the assignment, where it moves from 1.3 to 0.7.'),
            ("A portfolio's DV01-based estimate for a twist is +USD 12,000, and full repricing gives +USD 13,400. Which statement is correct?", 'Report the repricing figure; the gap is the second-order term', 'Report the DV01 estimate; the 1,400 gap is curve-fitting error', 'Report the average of the two figures as the best available estimate', 'Full repricing is exact for the scenario as defined. The first-order estimate is a diagnostic, and the gap of USD 1,400 is the convexity term, which is positive for a portfolio of option-free bonds. No curve is refitted in a scenario: the same curve is shifted and every cash flow repriced, so the gap is not a fitting error. Averaging mixes an exact figure with an approximation.'),
        ],
        "references": [
            ('QuantLib · A free/open-source library for quantitative finance', 'https://www.quantlib.org/'),
            ('Hagan & West 2006 · Interpolation Methods for Curve Construction', 'https://doi.org/10.1080/13504860500396032'),
            ('Nelson & Siegel 1987 · Parsimonious Modeling of Yield Curves', 'https://doi.org/10.1086/296409'),
            ('Bank for International Settlements 2005 · Zero-coupon yield curves: technical documentation (BIS Papers No 25)', 'https://www.bis.org/publ/bppdf/bispap25.htm'),
        ],
        "terms": [
            ('Risk factor', 'The quantity a sensitivity is taken against, such as continuous zero rates, par quotes or model parameters; a DV01 is meaningful only with its factor named.'),
            ('Repricing test', "An automated check that a bootstrapped curve returns each input instrument's quoted price within a stated tolerance."),
            ('Full repricing', 'Valuing every cash flow again on the shifted curve, rather than estimating the change from first- or second-order sensitivities.'),
        ],
    },
]

APPLICATIONS = [
    ('30.1', 'treasury_curve', "Treasury's official curve is a par yield curve, fitted with a monotone convex method so that it reprices its inputs. A desk that needs discount factors, spot rates or forwards has to derive them itself and state the conventions it used.", 'A fictional published curve shows par yields of 4.20%, 4.00% and 3.90% at one, two and three years; treat them as annual-coupon par yields for this exercise. Bootstrap the discount factors and the 3-year spot rate, then price a 3-year 6% annual-coupon bond on the curve and at a flat 3.90%.', 'Bootstrapping gives d1 = 1/1.042 = 0.959693, d2 = (1 − 0.04 × 0.959693)/1.04 = 0.924627 and d3 = (1 − 0.039 × (0.959693 + 0.924627))/1.039 = 0.891734, so the 3-year spot rate is 3.8935%. That is below the 3.90% par yield, as it must be on an inverted curve. The bond is worth 6(0.959693) + 6(0.924627) + 106(0.891734) = 105.8297 on the curve and 105.8388 at a flat 3.90%. The limitation: a real published curve gives par yields only at its standard tenors and does not publish its fitting code, so a rebuilt spot rate depends on your own compounding and interpolation choices, and it prices no particular older bond exactly.'),
    ('30.2', 'svb', "The Federal Reserve's review of SVB identified interest-rate exposure alongside concentrated funding and weak liquidity-risk management. DV01 is how a desk puts a sign and a size on the first of these for a fixed-rate securities book.", "A fictional bank holds USD 8 billion of fixed-rate securities with modified duration 6.0 and convexity 50, funded by deposits it treats as repricing overnight. Compute the securities' DV01 and the approximate change in their value if rates rise by 200bp in parallel.", 'DV01 = 8,000,000,000 × 6.0 × 0.0001 = USD 4.8 million per basis point. Assets are long duration and the funding is short, so the bank loses when rates rise. To first order a 200bp rise costs 200 × 4.8 = USD 960 million; convexity gives back 0.5 × 50 × 0.02² × 8 billion = USD 80 million, so the estimate is about USD 880 million. The limitation: DV01 measures a change in value, not in cash. It says nothing about how quickly depositors withdraw, and the overnight-repricing assumption for deposits is a behavioural model, not a contract term.'),
    ('30.3', 'treasury_curve', 'Treasury fits its official par curve with a monotone convex method so that the curve reprices its inputs, and it does not publish its code. A desk that rebuilds such a curve needs the same repricing test and must state its own interpolation.', 'A fictional published curve shows par yields of 4.10%, 3.90% and 3.80% at one, two and three years; treat them as annual-coupon par yields for this exercise. Bootstrap the discount factors, check that the inputs reprice, and compute the node-to-node one-year forwards and the 3-year zero rate.', "The discount factors are d1 = 1/1.041 = 0.960615, d2 = (1 − 0.039 × 0.960615)/1.039 = 0.926406 and d3 = (1 − 0.038 × 1.887021)/1.038 = 0.894309, and each par bond reprices to 100. The forwards are 4.1000%, 3.6926% and 3.5890%: positive, and falling on this inverted curve. The 3-year zero rate is 3.7936%. The limitation: these annual-coupon nodes are a simplification. An official curve is fitted to quotes with their own conventions and interpolated by its publisher's method, so a rebuild matches it at the inputs but can differ between tenors."),
    ('30.4', 'treasury_curve', 'Treasury fits its official par curve with a monotone convex method so that the curve reprices its inputs. A Nelson–Siegel fit makes the opposite trade: three linear parameters, smooth forwards, and a residual at every input.', "A fictional Nelson–Siegel fit to a published curve has β0 = 4.60%, β1 = −0.40%, β2 = −0.80% and λ = 0.5, with maturity in years and continuously compounded zero yields. The exact curve's 5-year zero yield is 4.05%. Compute the fitted 5-year yield and the price gap on 100 face of a 5-year zero.", "At τ = 5, λτ = 2.5, so the slope loading is (1 − e^−2.5)/2.5 = 0.36717 and the curvature loading is 0.36717 − 0.08208 = 0.28508. The fitted yield is 4.60 − 0.40 × 0.36717 − 0.80 × 0.28508 = 4.2251%. A 5-year zero is worth 100e^−0.211253 = 80.9569 on the fit and 100e^−0.2025 = 81.6686 on the exact curve, a gap of −0.7118 per 100. The limitation: a gap of 17.5bp says the smooth model is not the right tool for repricing this input. It says nothing about whether the exact curve's quote is tradable."),
    ('30.5', 'svb', "The Federal Reserve's review of SVB identified interest-rate exposure as one of the bank's weaknesses. A real-world short-rate model turns that exposure from a single shock into a distribution of outcomes, but only as far as its assumptions hold.", "A fictional bank's risk team estimates Vasicek parameters from a period of low rates: a = 0.2, b = 4%, σ = 1.5% and r0 = 1%, all real-world (P) parameters. Compute the mean and standard deviation of the short rate in one year, and the probability that it is above 3%, a 200bp rise.", 'r(1) has mean 0.01e^−0.2 + 0.04(1 − e^−0.2) = 1.5438% and standard deviation 0.015√((1 − e^−0.4)/0.4) = 1.3618%. P(r(1) > 3%) = 1 − Φ((3 − 1.5438)/1.3618) = 1 − Φ(1.0693) = 14.25%. The same model gives a 12.8% chance of a negative rate, a sign that a Gaussian model fitted near zero misplaces its tails. The limitation: parameters estimated in a calm, low-rate sample treat a tightening cycle as a rare draw from a stable process. Such a model also says nothing about deposit outflows or the liquidity of the securities.'),
    ('30.6', 'lehman', "The Financial Crisis Inquiry Commission's report describes Lehman Brothers' leverage and repo financing before its 2008 bankruptcy. The Merton model shows why leverage makes default probability so sensitive to the asset value, and also what the model leaves out.", 'A fictional dealer has assets of 100 and one-year zero-coupon debt with face 96, asset volatility 5% and a risk-free rate of 3% (continuous). Compute the risk-neutral distance to default, the default probability and the debt spread. Then repeat with assets down 4% to 96.', 'At V = 100, d1 = [ln(100/96) + 0.03 + 0.00125]/0.05 = 1.4414, d2 = 1.3914, the default probability is N(−1.3914) = 8.20% and the debt spread is 18.3bp. At V = 96, d2 = 0.5750, the probability is 28.26% and the spread is 86.0bp. A 4% fall in assets more than triples the default probability, because book equity V − D of about 4 per 100 of assets absorbs very little (Merton equity, which adds the option value, is 7.01). The limitation: Merton assumes the debt can be held until one maturity date. Short-term repo funding can be withdrawn at any time, so a liquidity run can force default while assets still exceed the debt, which the model cannot represent.'),
    ('30.7', 'indonia', 'Bank Indonesia publishes INDONIA daily, together with compounded INDONIA averages and an INDONIA index, so that a rupiah floating leg can accrue a rate observed in arrears rather than one fixed in advance.', "A fictional rupiah loan of Rp 50 billion has a weekly interest period from Monday to the next Monday. The daily INDONIA-style rates are 6.10%, 6.12%, 6.15% and 6.11% from Monday to Thursday and 6.08% on Friday, which applies for three days; use actual/365 as this exercise's convention. Compute the compounded rate and the week's interest.", "The growth factor is (1 + 0.0610/365)(1 + 0.0612/365)(1 + 0.0615/365)(1 + 0.0611/365)(1 + 0.0608 × 3/365) = 1.0011709. The compounded rate is 0.0011709 × 365/7 = 6.1055%, against a day-weighted average of 6.1029%, and the interest is about Rp 58,545,745. The limitation: the day-count base, the observation period and the holiday rules here are assumptions of the exercise. A real contract must take them from its own terms and from Bank Indonesia's published methodology for the compounded averages and the index."),
    ('30.8', 'ldi', "The Bank of England describes forced gilt selling by liability-driven investment funds during the 2022 disruption. A hedge that immunizes a pension's liabilities in value terms can still demand cash when its leveraged positions face collateral calls.", 'A fictional pension fund hedges with receive-fixed swaps whose DV01 is GBP 2.0 million per basis point, and it holds GBP 250 million of cash and liquid assets for collateral. Long rates rise by 150bp within days. Estimate the collateral call to first order and compare it with the buffer.', 'To first order the swaps lose 2.0 million × 150 = GBP 300 million, which must be posted as collateral. That exceeds the GBP 250 million buffer by GBP 50 million, so the fund must sell other assets, possibly the same long bonds whose prices are falling. The liabilities fell in value by a similar amount, so the funding position improved, but that gain produces no cash. The limitation: a first-order DV01 estimate ignores convexity, the speed of the move and the feedback from many funds selling the same bonds at once, which is what turned the 2022 move into a spiral.'),
    ('30.9', 'treasury_curve', 'The U.S. Treasury publishes how it builds its daily par yield curve, a monotone convex fit to on-the-run securities that reprices the inputs, but not its code. An independent rebuild must state its own inputs, interpolation and checks.', "A fictional analyst rebuilds a par curve from five quotes at 1, 3, 5, 7 and 10 years and wants to show it matches the publisher's method. Her test file checks that the curve reprices the five inputs within 1e-8 per 100 of face. Her published curve also shows a 2-year par yield of 3.62% where the publisher shows 3.60%. Which tests would catch the gap, and what else should her report state?", "The repricing test passes by construction, because it checks only the inputs, so it cannot catch a 2bp difference at a maturity the analyst interpolated. Two further tests would: a comparison of her par yields at the publisher's reported maturities against the published values, with a stated tolerance, and a check that the interpolation method is the one described (monotone convex, not log-linear discount factors). Her report should list the quotes used (bid side, which securities, which time of day), the conventions, and every choice the published description leaves open. The limitation: without the publisher's code and exact input prices, agreement can be shown only to a tolerance, and a remaining gap may come from the inputs rather than the method."),
]
