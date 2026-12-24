"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 40.1-40.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_fx_international.py."""

LESSONS = [
    {
        "id": '40.1',
        "part": 1,
        "title": 'FX market structure: spot, forwards, swaps, NDFs and quoting conventions',
        "objective": 'Quote and cross exchange rates under a stated base/quote convention, derive forward points from money-market rates, and settle an outright forward, an FX swap, an offshore NDF and an onshore DNDF in the right currency.',
        "principle": r"""Lesson 8.12 traced how a move in USD/IDR reaches importers, exporters, borrowers and their hedges, and Lesson 2.33 built discount factors and forward rates from a term structure. This lesson supplies the instruments and the conventions that every later lesson in the course relies on. Most errors in FX are not modelling errors. They come from a quote read in the wrong direction, a day count taken from the wrong currency, or a contract settled in the wrong currency.

**Scale.** The BIS Triennial Central Bank Survey release of 30 September 2025 reported FX turnover of USD 9.6 trillion a day in April 2025, up 28% from 2022. The US dollar was on one side of 89% of all trades, and FX swaps remained the most traded instrument, at about USD 4 trillion a day. Later BIS publications can revise survey totals slightly, so cite the release you use.

**Quotes.** A pair is written BASE/QUOTE, and its price $S$ is the number of units of the quote currency paid for one unit of the base. USD/IDR at 16,000 means IDR 16,000 per US dollar. A dealer shows a bid (where the dealer buys the base) and an ask (where it sells the base). A cross rate between two non-dollar currencies is built through the dollar. For VLD/IDR, rupiah per Vela dollar, selling one VLD means buying dollars at the USD/VLD ask and selling them at the USD/IDR bid, so
$$\text{bid}_{\text{VLD/IDR}}=\frac{\text{bid}_{\text{USD/IDR}}}{\text{ask}_{\text{USD/VLD}}},\qquad \text{ask}_{\text{VLD/IDR}}=\frac{\text{ask}_{\text{USD/IDR}}}{\text{bid}_{\text{USD/VLD}}}.$$
Each leg costs its own spread, so the cross is wider than either leg; in relative terms its spread is roughly the sum of the two.

**Value dates.** A spot trade settles on the spot date, two business days after the trade for most pairs (USD/CAD is a common exception at one day). The date must be a business day in both currencies' settlement calendars. A forward's value date is counted from the spot date, not from the trade date.

**Outright forwards by replication.** To deliver one unit of base at time $\tau$ without risk, borrow $S/(1+r_B\tau)$ units of quote, buy $(1+r_B\tau)^{-1}$ units of base spot, and deposit them at the base rate $r_B$. At $\tau$ the deposit pays one unit of base, and the loan costs $S(1+r_Q\tau)/(1+r_B\tau)$ units of quote. Any other forward price is an arbitrage, before costs and limits, so
$$F=S\,\frac{1+r_Q\,\tau_Q}{1+r_B\,\tau_B}.$$
Each $\tau$ comes from that currency's own money-market day count: ACT/360 for the dollar and many other currencies, ACT/365 for sterling, for example. In this course the fictional money-market rates are simple, ACT/360, unless a lesson says otherwise. The **forward points** are $F-S$, quoted in the pair's smallest price unit; for USD/IDR they are a number of rupiah. Under covered parity, when the quote currency pays the higher rate the points are positive and the base trades at a forward premium. The first-order approximation $F-S\approx S(r_Q-r_B)\tau$ slightly overstates them because it ignores the divisor $(1+r_B\tau)$.

**FX swaps.** An FX swap combines a near leg (usually spot) and a far leg (a forward) in opposite directions on the same base amount. Selling dollars spot and buying them back forward is borrowing the quote currency and lending dollars, each leg collateralising the other. Its price is the points, which net the two interest amounts. Lesson 40.2 shows that this "synthetic" borrowing need not cost the same as borrowing directly.

**Non-deliverable forwards.** Where a currency is not freely convertible offshore, an NDF settles only the difference between the contract rate $K$ and a fixing $X$, paid in a convertible currency. A buyer of base notional $N$ receives $N(X-K)$ in quote currency, which converted at the fixing is $N(X-K)/X$ dollars when the base is USD. Schmittmann and Teng (2020) study the offshore NDF markets for Asian currencies. Onshore, Bank Indonesia's regulation PADG 24/11/PADG/2022 on domestic NDFs (DNDF), as published in 2022, defines a DNDF as a forward against rupiah whose settlement is the difference between the reference rate and the agreed rate. It requires settlement in rupiah and the Jakarta Interbank Spot Dollar Rate (JISDOR) as the USD/IDR reference rate. Above a threshold the bank must ensure an underlying transaction, with the DNDF's amount and tenor no larger than the underlying's; interbank deals are exempt. Check the current regulation before relying on any of these terms.

**Evidence.** The instrument arithmetic is a theoretical replication argument applied to synthetic Cedar quotes; the turnover figures are historical observations from the BIS release.""",
        "case": r"""Cedar Capital's FX desk, whose home currency is the rupiah, shows USD/IDR at 16,000/16,010 and USD/VLD at 1.5000/1.5004. Its 3-month money-market rates are 6% for IDR and 4% for USD (one rate per currency, simple, ACT/360). The 3-month date falls 90 days after spot, so $\tau=90/360=0.25$.

**Step 1: forward points.** A client sells USD forward to Cedar, so the desk starts from its spot bid of 16,000:
$$F=16{,}000\times\frac{1+0.06\times0.25}{1+0.04\times0.25}=16{,}000\times\frac{1.015}{1.01}=16{,}079.21.$$
The forward points are 79.21 rupiah. The shortcut $S(r_Q-r_B)\tau$ gives 80.00, which is 0.79 rupiah too high. Rupiah pays the higher rate, so the dollar trades at a forward premium.

**Step 2: a cross rate.** A client wants to sell Vela dollars for rupiah. Selling VLD buys dollars at the USD/VLD ask of 1.5004, and those dollars sell at 16,000, so the VLD/IDR bid is 16,000/1.5004 = 10,663.82. Buying VLD costs 16,010 rupiah per dollar and yields 1.5000 VLD per dollar, so the ask is 16,010/1.5000 = 10,673.33. The cross spread is 9.51 rupiah, or 8.91 basis points of the mid. The two legs cost 6.25 basis points (USD/IDR) and 2.67 basis points (USD/VLD); unrounded, they sum to the same 8.91.

**Step 3: an FX swap.** A corporate client sells USD 10 million to Cedar spot at 16,000 and buys it back for value in 90 days at 16,079.21. The near leg pays the client IDR 160,000,000,000; the far leg costs it IDR 160,792,079,208. The difference, IDR 792,079,208, is the swap's cost. It is exactly the rupiah interest on IDR 160 billion for 90 days (IDR 2,400,000,000) minus the dollar interest on USD 10 million (USD 100,000, worth IDR 1,607,920,792 at the forward rate). The client has borrowed rupiah and lent dollars.

**Step 4: an offshore NDF.** An offshore fund buys a USD 5 million 3-month NDF at 16,200. On the fixing date the reference rate is 16,450. The rupiah difference is 5,000,000 × (16,450 − 16,200) = IDR 1,250,000,000, and the fund receives it in dollars at the fixing:
$$\text{USD settlement}=\frac{5{,}000{,}000\times(16{,}450-16{,}200)}{16{,}450}=75{,}987.84\ \text{dollars}.$$
No rupiah and no notional change hands.

**Step 5: an onshore DNDF.** An Indonesian importer with a documented USD 5 million payment due in three months buys a DNDF from Cedar at 16,200 against JISDOR. With the same fixing of 16,450, Cedar pays the importer IDR 1,250,000,000 in rupiah. The economic gain is the same as in Step 4, but the settlement currency and the documentation differ; for the DNDF, PADG Article 23(1) names JISDOR as the reference rate.

**Step 6: what the hedge does not do.** The importer still has to buy USD 5 million to pay its supplier. Its bank sells at 16,480, so the dollars cost IDR 82,400,000,000. Net of the DNDF receipt, the cost is IDR 81,150,000,000, an effective 16,230 rather than the contract's 16,200. The gap of IDR 150,000,000 is the difference between the bank's rate and the fixing on USD 5 million. The workflow below returns to it.""",
        "workflow": r"""**Tools.** QuantLib carries calendars and day counts as objects. This recipe (QuantLib 1.44) finds the spot and 3-month dates for a trade on 24 December 2026 and recomputes the points; Christmas and the weekend push the spot date to 29 December:

```python
import QuantLib as ql

trade = ql.Date(24, 12, 2026)
cal = ql.JointCalendar(ql.UnitedStates(ql.UnitedStates.FederalReserve), ql.Indonesia())
spot_date = cal.advance(trade, ql.Period(2, ql.Days))
fwd_date = cal.advance(spot_date, ql.Period(3, ql.Months), ql.ModifiedFollowing, True)
tau = ql.Actual360().yearFraction(spot_date, fwd_date)
S, r_idr, r_usd = 16000.0, 0.06, 0.04
F = S * (1 + r_idr * tau) / (1 + r_usd * tau)
print(spot_date, fwd_date, round(tau, 6), round(F - S, 2))   # December 29th, 2026 March 29th, 2027 0.25 79.21
```

`ql.Indonesia()` is QuantLib's exchange calendar; a production system uses the settlement calendars its confirmations name. Dealers quote points directly, so in practice you also run the formula backwards: the implied rupiah rate in a quoted forward is $r_Q=\big[(F/S)(1+r_B\tau)-1\big]/\tau$, and Lesson 40.2 compares it with the rupiah rate you can actually borrow at.

**Diagnostics.**
- State every rate as BASE/QUOTE and check one sanity number: a USD/IDR quote near 0.0000625 is IDR/USD inverted.
- The sign of the points must match the sign of the rate differential once the cross-currency basis $b$ is added to the non-dollar currency's rate (Lesson 40.2): $r_Q+b-r_B$ for a pair quoted USD/XXX, $r_Q-(r_B+b)$ for one quoted XXX/USD. A sign that disagrees with the plain differential $r_Q-r_B$ means either a swapped pair, rate or day count, or a basis larger than the differential.
- Recompute every cross from its two legs at the correct sides. A cross built from two legs that comes out tighter than the sum of their relative spreads was computed from stale or wrong sides; a directly traded cross can be tighter.
- For every NDF, record the settlement currency, the reference rate, its source and fixing date, and the notional currency.

**When the model fails.** Two failures matter here. The first is operational rather than a failure of the formula: a booking system that divides by the contract rate instead of the fixing computes the fund's Step 4 receipt as 5,000,000 × 250/16,200 = USD 77,160.49, overstating it by USD 1,172.65. The difference was converted at the wrong rate; reconcile every NDF settlement with the counterparty's figure before releasing payment. The second is a failure of the hedge model itself: an NDF or DNDF hedges a rate, not a delivery. In Step 6 the importer bought its dollars at 16,480 while the contract fixed at 16,450, so a hedge that looked perfect on paper left IDR 150,000,000 unhedged. The residual is basis risk between the reference rate and the rate at which the firm actually trades. It grows when markets are stressed and the bank's spread widens, which is exactly when a hedge is most needed. Mitigate it by executing the physical purchase at or near the reference fixing, or by sizing the expected basis into the budget.

**What to report.** For every FX trade, report the pair and its direction, the trade, spot and value dates, the calendars, each currency's day count, the near and far amounts in both currencies, the settlement currency, and for an NDF the fixing source and date.""",
        "formula": 'F=S\\,\\frac{1+r_Q\\,\\tau_Q}{1+r_B\\,\\tau_B},\\qquad \\text{points}=F-S,\\qquad \\text{NDF}_{\\text{USD}}=\\frac{N\\,(X-K)}{X},\\qquad \\text{DNDF}_{\\text{IDR}}=N\\,(X-K)',
        "language": 'python',
        "code": r"""# Cedar FX desk. USD/IDR 16000/16010, USD/VLD 1.5000/1.5004.
# Money-market rates simple, ACT/360. 90 days, so tau = 0.25.
s_bid = 16000.0
s_ask = 16010.0
v_bid = 1.5000
v_ask = 1.5004
r_idr = 0.06
r_usd = 0.04
tau = 90 / 360

fwd = s_bid * (1 + r_idr * tau) / (1 + r_usd * tau)
print("3-month forward USD/IDR:", round(fwd, 2))
print("Forward points:", round(fwd - s_bid, 2))
print("Shortcut points:", round(s_bid * (r_idr - r_usd) * tau, 2))
print("Shortcut overstatement:", round(s_bid * (r_idr - r_usd) * tau - (fwd - s_bid), 2))

# Cross rate VLD/IDR through the dollar, at the right sides.
x_bid = s_bid / v_ask
x_ask = s_ask / v_bid
x_mid = (x_bid + x_ask) / 2
print("VLD/IDR bid:", round(x_bid, 2))
print("VLD/IDR ask:", round(x_ask, 2))
print("Cross spread IDR:", round(x_ask - x_bid, 2))
print("Cross spread bp:", round((x_ask - x_bid) / x_mid * 10000, 2))
print("USD/IDR spread bp:", round((s_ask - s_bid) / ((s_ask + s_bid) / 2) * 10000, 2))
print("USD/VLD spread bp:", round((v_ask - v_bid) / ((v_ask + v_bid) / 2) * 10000, 2))
leg_sum = (s_ask - s_bid) / ((s_ask + s_bid) / 2) + (v_ask - v_bid) / ((v_ask + v_bid) / 2)
print("Sum of leg spreads bp:", round(leg_sum * 10000, 2))

# FX swap: client sells USD 10 million spot, buys it back in 90 days.
n_swap = 10000000.0
near_idr = n_swap * s_bid
far_idr = n_swap * fwd
idr_interest = near_idr * r_idr * tau
usd_interest_idr = n_swap * r_usd * tau * fwd
print("Swap near leg IDR:", round(near_idr))
print("Swap far leg IDR:", round(far_idr))
print("Swap cost IDR:", round(far_idr - near_idr))
print("IDR interest:", round(idr_interest))
print("USD interest USD:", round(n_swap * r_usd * tau))
print("USD interest at the forward, IDR:", round(usd_interest_idr))

# NDF and DNDF: USD 5 million bought at 16200, fixing 16450.
n = 5000000.0
k = 16200.0
x = 16450.0
ndf_usd = n * (x - k) / x
dndf_idr = n * (x - k)
print("NDF settlement USD:", round(ndf_usd, 2))
print("DNDF settlement IDR:", round(dndf_idr))

# Failure 1: converting at the contract rate instead of the fixing.
wrong = n * (x - k) / k
print("Booked at contract rate USD:", round(wrong, 2))
print("Booking error USD:", round(wrong - ndf_usd, 2))

# Failure 2: the importer buys its dollars at 16480, not at the fixing.
bank = 16480.0
cost = n * bank
net = cost - dndf_idr
print("Dollar purchase IDR:", round(cost))
print("Net cost after DNDF IDR:", round(net))
print("Effective rate:", round(net / n, 2))
print("Residual vs contract IDR:", round(net - n * k))""",
        "expected": None,
        "task": "Cedar's 6-month USD/IDR desk faces new fictional quotes: spot 15,800/15,812, IDR 7.00% and USD 4.50% simple, ACT/360, and 182 days to the forward date. (1) Compute the 6-month forward and forward points off the spot bid, and the first-order shortcut. (2) USD/ORN is quoted 1.4000/1.4002; compute the ORN/IDR bid and ask (rupiah per Orin franc). (3) A fund sells a USD 3 million offshore NDF at 16,050 and the fixing is 15,900; compute its settlement in dollars, who pays it, and the error if the booking system divided by the contract rate. (4) An exporter sold a USD 3 million DNDF at 16,050 to hedge a receivable, fixing 15,900, and its bank buys its dollars at 15,870. Compute its net rupiah proceeds and the residual against the contract rate, and explain where the residual comes from.",
        "solution": "(1) tau = 182/360 = 0.505556. F = 15,800 × (1 + 0.07 × 0.505556)/(1 + 0.045 × 0.505556) = 15,800 × 1.035389/1.022750 = 15,995.25, so the points are 195.25. The shortcut 15,800 × 0.025 × 0.505556 = 199.69 is 4.44 rupiah too high because it ignores the divisor 1.022750. (2) ORN/IDR bid = 15,800/1.4002 = 11,284.10; ask = 15,812/1.4000 = 11,294.29. (3) The fund sold dollars at 16,050 and the fixing is lower, so it gains: 3,000,000 × (16,050 − 15,900)/15,900 = USD 28,301.89, paid by the counterparty to the fund. Dividing by the contract rate gives 450,000,000/16,050 = USD 28,037.38, understating the receipt by USD 264.50. (4) The exporter receives 3,000,000 × 150 = IDR 450,000,000 from the DNDF and sells its USD 3 million to its bank for IDR 47,610,000,000, a total of IDR 48,060,000,000, or an effective 16,020 per dollar. Against the contract's 16,050 (IDR 48,150,000,000) the residual is IDR 90,000,000, which is 3,000,000 × (15,900 − 15,870): the bank bought the dollars 30 rupiah below the fixing. The DNDF hedged the reference rate, not the rate at which the exporter actually traded.",
        "questions": [
            ('USD/ORN is quoted 1.4000/1.4002 and USD/VLD 2.1000/2.1003. At what VLD/ORN rate (Orin francs per Vela dollar) can a client sell Vela dollars to the dealer?', '0.66657', '0.66667', '0.66676', "Selling one VLD buys 1/2.1003 dollars at the USD/VLD ask, and those dollars sell at the USD/ORN bid of 1.4000, so the bid is 1.4000/2.1003 = 0.66657. The figure 0.66667 divides the two bids, 1.4000/2.1000, and gives the client the dealer's side of the USD/VLD spread. The figure 0.66676 is the ask, 1.4002/2.1000, the rate at which the client would buy VLD."),
            ('A fund sold a USD 2 million offshore USD/IDR NDF at 16,300. The fixing is 16,100. What is the settlement?', 'USD 24,844.72, received by the fund', 'USD 24,539.88, received by the fund', 'USD 24,539.88, paid by the fund', "The fund sold dollars at 16,300 and the fixing is lower, so it gains. The rupiah difference is 2,000,000 × 200 = IDR 400,000,000, converted at the fixing: 400,000,000/16,100 = USD 24,844.72. Dividing by the contract rate, 400,000,000/16,300 = USD 24,539.88, uses the wrong conversion rate, and 'paid by the fund' is the buyer's side of the trade; 'USD 24,539.88, paid by the fund' makes both mistakes."),
            ('USD/IDR spot is 15,600. The IDR rate is 6.50% and the USD rate 5.00%, both simple ACT/360, and the forward date is 180 days after spot. What are the forward points?', '114.15', '117.00', '−113.32', 'tau = 180/360 = 0.5. F = 15,600 × (1 + 0.065 × 0.5)/(1 + 0.05 × 0.5) = 15,600 × 1.0325/1.025 = 15,714.15, so the points are 114.15. The figure 117.00 is the shortcut 15,600 × 0.015 × 0.5, which ignores the divisor 1.025. The figure −113.32 swaps the two rates, which also gets the sign wrong: the quote currency pays more, so the points are positive.'),
            ("Under Bank Indonesia's PADG 24/11/PADG/2022 as published in 2022, how does a USD/IDR domestic NDF (DNDF) settle?", 'Net, in rupiah, against JISDOR', 'Gross, in dollars, at the agreed rate', 'Net, in dollars, against JISDOR', 'The regulation, as published in 2022, defines a DNDF as a forward against rupiah whose settlement is the difference between the reference rate and the agreed rate. It requires settlement in rupiah and names JISDOR as the USD/IDR reference rate. Gross delivery of dollars describes a deliverable forward, and net settlement in dollars contradicts the rupiah settlement that Article 14 requires; it is how an offshore NDF settles. Check the current regulation before relying on these terms.'),
        ],
        "references": [
            ('BIS 2025 · Triennial Central Bank Survey: global FX trading hits USD 9.6 trillion per day in April 2025 (media release, 30 September 2025)', 'https://www.bis.org/media-releases/20250930-global-fx-trading-hits-96-trillion-day-april-2025-and-otc-interest-rate-derivatives-surge-79'),
            ('Schmittmann and Teng 2020 · Offshore currency markets: non-deliverable forwards (NDFs) in Asia (IMF Working Paper)', 'https://doi.org/10.5089/9781513556321.001'),
            ('Bank Indonesia 2022 · PADG 24/11/PADG/2022 on domestic non-deliverable forward transactions', 'https://www.bi.go.id/en/publikasi/peraturan/Documents/PADG-241122.pdf'),
            ('Bank Indonesia · JISDOR reference rate', 'https://www.bi.go.id/en/fungsi-utama/moneter/informasi-kurs/default.aspx'),
        ],
        "terms": [
            ('Forward points', "The forward price minus the spot price, quoted in the pair's smallest price unit. They reflect the interest-rate differential between the two currencies over the forward period."),
            ('Non-deliverable forward (NDF)', 'A forward that settles only the difference between the contract rate and a fixing, paid in one currency, so no exchange of the two currencies takes place.'),
            ('Value date', "The date on which the currencies of a trade are actually exchanged; it must be a business day in both currencies' settlement calendars."),
        ],
    },
    {
        "id": '40.2',
        "part": 1,
        "title": 'Covered interest parity, synthetic dollar rates and the cross-currency basis',
        "objective": 'Derive the covered-parity forward by replication, extract the cross-currency basis and the synthetic dollar rate from market quotes, and test whether a parity gap is an arbitrage once funding access and balance-sheet costs are charged.',
        "principle": r"""Lesson 40.1 priced an outright forward by borrowing in one currency and depositing in the other. That argument is covered interest parity (CIP): with the exchange rate locked by the forward, the two money markets must offer the same return. Lesson 2.33 wrote the same logic with discount factors. This lesson asks what happens when market forwards do not equal the parity value, how to measure the gap, and why it can stay open.

**The parity condition.** Take USD/ORN, quoted as Orin francs per dollar, so USD is the base and ORN the quote. With discount factors $P_{\text{USD}}(\tau)$ and $P_{\text{ORN}}(\tau)$ for the two currencies, delivering one dollar at $\tau$ costs $S\,P_{\text{USD}}(\tau)$ francs today, and paying $F$ francs at $\tau$ costs $F\,P_{\text{ORN}}(\tau)$. Equating the two gives $F=S\,P_{\text{USD}}(\tau)/P_{\text{ORN}}(\tau)$; with simple ACT/360 rates,
$$F_{\text{CIP}}=S\,\frac{1+r_{\text{ORN}}\,\tau}{1+r_{\text{USD}}\,\tau}.$$
Nothing here forecasts the future spot rate. The forward is the price of a replicating portfolio, which is why the parity is "covered": the currency risk is hedged.

**Two synthetic rates.** Borrow $S$ francs at $r_{\text{ORN}}$, sell them spot for one dollar, and buy back the $S(1+r_{\text{ORN}}\tau)$ francs you owe at the forward. You have borrowed a dollar, and the synthetic dollar rate is
$$r^{\text{syn}}_{\text{USD}}=\frac{1}{\tau}\Big[\frac{S}{F}\,(1+r_{\text{ORN}}\,\tau)-1\Big].$$
Under parity it equals $r_{\text{USD}}$. Reversing the legs gives a synthetic franc rate, which under parity equals $r_{\text{ORN}}$.

**The basis.** Market forwards are written with a cross-currency basis $b$ added to the non-dollar currency's rate, here ORN, which is the quote currency because the pair is quoted as francs per dollar:
$$\frac{F}{S}=\frac{1+(r_{\text{ORN}}+b)\,\tau}{1+r_{\text{USD}}\,\tau}.$$
This follows the convention of Du, Tepper and Verdelhan (2018); for a pair quoted with the non-dollar currency as base, such as EUR/USD, the basis is added to the base currency's rate instead. Substituting into the synthetic rate gives the exact gap
$$r^{\text{syn}}_{\text{USD}}-r_{\text{USD}}=-b\,\frac{1+r_{\text{USD}}\tau}{1+(r_{\text{ORN}}+b)\tau}\approx-b.$$
A negative basis means that borrowing dollars through the swap costs more than borrowing them directly, and that borrowing francs through the swap costs less. For a holder of cheap dollar funding, a negative basis looks like free money: borrow dollars, swap them into francs, deposit the francs, and sell them forward.

**Why the gap persists.** In a frictionless model any trader with access to both rates and unlimited balance sheet would close it. Three frictions explain why measured bases have stayed away from zero.
- **Balance-sheet cost.** The trade borrows dollars and lends francs, so it expands the balance sheet, and capital rules charge for size even when the position is riskless. Du, Tepper and Verdelhan document persistent deviations for major currencies after the 2008 crisis, which widen at quarter-ends when banks report their balance sheets, and relate them to the cost of bank balance sheets.
- **Hedging demand.** Borio, McCauley, McGuire and Sushko (2016) argue that strong demand for dollar hedges through FX swaps, from investors and banks holding dollar assets, meets limited arbitrage capital, so the basis prices the imbalance.
- **Funding access.** Rime, Schrimpf and Syrstad (2022) stress that funding costs differ across banks and currency areas, so whether a gap is an arbitrage depends on the rates an institution actually pays. Measured with marginal funding costs and risk-free investment instruments, parity holds fairly well; a few high-rated banks do have arbitrage opportunities, and those trades are difficult to scale.

The basis is also defined only relative to the two rates in the formula. Measured against a secured overnight-indexed dollar rate it is a different number from the one measured against an unsecured term rate, so a basis quoted without its rates is not a usable number.

**Evidence.** The parity condition and the arbitrage arithmetic are a theoretical no-arbitrage model applied to synthetic Cedar quotes; the persistence of real bases is a historical finding of the studies cited.""",
        "case": r"""Cedar's FX desk sees USD/ORN spot at 1.6160 francs per dollar. Ninety-day money-market rates are 4.00% for dollars and 0.50% for francs, simple ACT/360, so $\tau=0.25$. A dealer quotes the 90-day outright at 1.6010, forward points of −150.00 pips (one pip is 0.0001).

**Step 1: the parity forward.**
$$F_{\text{CIP}}=1.6160\times\frac{1+0.005\times0.25}{1+0.04\times0.25}=1.6160\times\frac{1.00125}{1.01}=1.6020,$$
forward points of −140.00 pips. The market forward is 10.00 pips below parity.

**Step 2: the implied basis.** Solving the basis equation for $b$,
$$b=\frac{1}{\tau}\Big[\frac{F}{S}(1+r_{\text{USD}}\tau)-1\Big]-r_{\text{ORN}}=\frac{1}{0.25}\Big[\frac{1.6010}{1.6160}\times1.01-1\Big]-0.005=-0.25\%.$$
The basis is −25.00 basis points. A franc borrower who swaps out of dollars pays a synthetic 0.25% instead of 0.50%.

**Step 3: the synthetic dollar rate.**
$$r^{\text{syn}}_{\text{USD}}=\frac{1}{0.25}\Big[\frac{1.6160}{1.6010}\times1.00125-1\Big]=4.2523\%,$$
25.23 basis points above the direct 4.00%. The exact gap formula, 0.0025 × 1.01/1.000625, gives the same 25.23. The gap is slightly larger than $|b|$ because the basis is a rate on the franc leg, and restating it as a dollar rate scales it by the ratio of the two growth factors, 1.01/1.000625.

**Step 4: the apparent arbitrage.** A bank that borrows dollars at exactly 4.00% runs the trade on USD 100 million:
- borrow USD 100,000,000 for 90 days and owe USD 101,000,000;
- sell the dollars spot for ORN 161,600,000 and deposit them at 0.50%, which returns ORN 161,802,000;
- sell those francs forward today at 1.6010 for USD 101,063,086 at maturity.

The gross gain is USD 63,086 at day 90, with no exchange-rate risk: every rate is locked at the start.

**Step 5: funding access.** A second bank pays 4.30% for 90-day dollar funding. It owes USD 101,075,000 and receives the same USD 101,063,086, so the same trade loses USD 11,914. For this bank the synthetic dollar rate, 4.2523%, is below its own funding cost, and there is nothing to arbitrage. The basis measures a gap between benchmark rates, not an opportunity open to everyone.

**Step 6: the balance sheet.** Even the first bank must ask what the trade does to its balance sheet. The workflow below charges for it.""",
        "workflow": r"""**Tools.** Desks extract the basis by building the foreign curve implied by FX swap points from a known dollar curve and comparing it with the foreign currency's own deposit or overnight-indexed curve. QuantLib's `FxSwapRateHelper` does this. The recipe below (QuantLib 1.44) recovers Step 2's synthetic franc rate of 0.25%, which is $r_{\text{ORN}}+b$:

```python
import QuantLib as ql

today = ql.Date(24, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual360()
usd = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.04, dc, ql.Simple, ql.Annual))
spot = ql.QuoteHandle(ql.SimpleQuote(1.6160))            # ORN per USD
points = ql.QuoteHandle(ql.SimpleQuote(1.6010 - 1.6160))  # outright minus spot
helper = ql.FxSwapRateHelper(points, spot, ql.Period(3, ql.Months), 0, ql.NullCalendar(),
                             ql.Unadjusted, False, True, usd)
orn = ql.PiecewiseLogLinearDiscount(today, [helper], dc)
end = helper.latestDate()
tau = dc.yearFraction(today, end)
print(round((1 / orn.discount(end) - 1) / tau * 1e4, 2))  # 25.0 bp implied ORN rate
```

The argument `True` says that the dollar, the base currency, is the collateral currency whose curve is known. With several tenors, pass one helper per quote; the implied curve minus the franc's own curve is the basis term structure. Beyond one year the basis is quoted directly, as the spread on cross-currency basis swaps.

**Diagnostics.**
- Name both rates behind every basis figure, with their day counts and value dates, and use the same value dates for the deposits and the forward.
- Check the sign on a toy case: if the outright sits below parity in a pair quoted as foreign currency per dollar, the basis must come out negative.
- Watch contracts that span a quarter-end or year-end. A one-week basis that jumps when the maturity crosses the reporting date reflects balance-sheet cost, not news.
- Recompute the "arbitrage" with the funding rate the institution actually pays, and with the bid and offer sides of each leg, before calling it free money.

**When the model fails.** The no-arbitrage model says the USD 63,086 of Step 4 should be competed away at once. It is not, because the trade consumes balance sheet. Suppose the bank allocates capital of 3% of notional, USD 3,000,000, and requires a return of 12% a year on that capital over and above the funding cost already in the P&L. The 90-day charge is 100,000,000 × 0.03 × 0.12 × 0.25 = USD 90,000, larger than the gross gain of USD 63,086. After the charge the trade loses USD 26,914, so the parity gap stays open. The basis would have to reach −35.66 basis points, a synthetic-rate gap of 36 basis points a year, before the trade cleared this hurdle. The conclusion turns on the definition of the hurdle. If the 12% were an all-in cost of equity, the USD 3,000,000 of equity would replace 4% borrowing and save USD 30,000, and the trade would earn USD 93,086 against USD 90,000, a marginal pass. A desk that reports an arbitrage without stating its capital charge and its definition has not shown one.

**What to report.** Report the basis with its tenor, the two benchmark rates and their day counts, the sign convention, the funding rate used for any trade P&L, the capital charge and its definition, and whether the period crosses a reporting date.""",
        "formula": 'F_{\\text{CIP}}=S\\,\\frac{1+r_{\\text{ORN}}\\tau}{1+r_{\\text{USD}}\\tau},\\qquad \\frac{F}{S}=\\frac{1+(r_{\\text{ORN}}+b)\\tau}{1+r_{\\text{USD}}\\tau},\\qquad r^{\\text{syn}}_{\\text{USD}}-r_{\\text{USD}}=-b\\,\\frac{1+r_{\\text{USD}}\\tau}{1+(r_{\\text{ORN}}+b)\\tau}',
        "language": 'python',
        "code": r"""# USD/ORN, quoted as francs per dollar. Simple rates, ACT/360, 90 days.
s = 1.6160
f_mkt = 1.6010
r_usd = 0.04
r_orn = 0.005
tau = 90 / 360

f_cip = s * (1 + r_orn * tau) / (1 + r_usd * tau)
print("CIP forward:", round(f_cip, 6))
print("CIP forward points pips:", round((f_cip - s) * 10000, 2))
print("Market forward points pips:", round((f_mkt - s) * 10000, 2))
print("Market minus CIP pips:", round((f_mkt - f_cip) * 10000, 2))

b = ((f_mkt / s) * (1 + r_usd * tau) - 1) / tau - r_orn
print("Implied basis bp:", round(b * 10000, 2))
print("Synthetic franc rate percent:", round((r_orn + b) * 100, 4))

syn = ((s / f_mkt) * (1 + r_orn * tau) - 1) / tau
print("Synthetic dollar rate percent:", round(syn * 100, 4))
print("Synthetic minus direct bp:", round((syn - r_usd) * 10000, 2))
gap = -b * (1 + r_usd * tau) / (1 + (r_orn + b) * tau)
print("Exact gap formula bp:", round(gap * 10000, 2))

# The apparent arbitrage on USD 100 million.
n = 100000000.0
owe = n * (1 + r_usd * tau)
francs = n * s
deposit = francs * (1 + r_orn * tau)
back = deposit / f_mkt
print("Dollar loan repayment:", round(owe))
print("Francs from spot sale:", round(francs))
print("Franc deposit at maturity:", round(deposit))
print("Dollars from forward sale:", round(back))
print("Gross gain USD:", round(back - owe))

# A bank that pays 4.30 percent for dollars.
owe_hi = n * (1 + 0.043 * tau)
print("Repayment at 4.30 percent:", round(owe_hi))
print("Gain at 4.30 percent USD:", round(back - owe_hi))

# Balance-sheet charge: 3 percent capital, 12 percent a year over funding.
charge = n * 0.03 * 0.12 * tau
print("Capital charge USD:", round(charge))
print("Gain after charge USD:", round(back - owe - charge))
print("Saved interest on equity USD:", round(n * 0.03 * r_usd * tau))
print("All-in variant: gain plus saved interest USD:", round(back - owe + n * 0.03 * r_usd * tau))

# Basis at which the trade just clears the charge (bisection on b).
lo = -0.01
hi = 0.0
for i in range(60):
    mid = (lo + hi) / 2
    g = -mid * (1 + r_usd * tau) / (1 + (r_orn + mid) * tau)
    if g > 0.0036:
        lo = mid
    else:
        hi = mid
print("Break-even basis bp:", round((lo + hi) / 2 * 10000, 2))""",
        "expected": None,
        "task": "A new fictional snapshot for USD/VLD, quoted as Vela dollars per US dollar: spot 2.0000, 180-day USD rate 4.00% and VLD rate 6.00%, simple ACT/360, and a dealer outright of 2.0180. (1) Compute the CIP forward and the market's distance from it in pips. (2) Extract the basis with the Du–Tepper–Verdelhan sign and the synthetic dollar rate. (3) A bank borrows USD 50 million at exactly 4.00% and runs the trade that the sign of the basis suggests; compute its gross gain at day 180. (4) Charge capital of 3% of notional at 12% a year over funding and decide whether the trade clears. Explain in two sentences why a bank paying 4.20% for dollars would see no trade at all.",
        "solution": '(1) tau = 0.5. F_CIP = 2.0000 × 1.03/1.02 = 2.019608, so the market (2.0180) is 16.08 pips below parity. (2) b = [(2.0180/2.0000) × 1.02 − 1]/0.5 − 0.06 = (1.009 × 1.02 − 1)/0.5 − 0.06 = (1.02918 − 1)/0.5 − 0.06 = 0.05836 − 0.06 = −0.164%, or −16.40 basis points. The synthetic dollar rate is [(2.0000/2.0180) × 1.03 − 1]/0.5 = 4.1625%, 16.25 basis points above 4.00%. (3) The basis is negative, so lending dollars synthetically pays more than borrowing them: borrow USD 50,000,000 (owe 51,000,000), sell spot for VLD 100,000,000, deposit to VLD 103,000,000, sell forward at 2.0180 for USD 51,040,634. The gross gain is USD 40,634. (4) The charge is 50,000,000 × 0.03 × 0.12 × 0.5 = USD 90,000, so the trade loses USD 49,366 after it and does not clear. A bank paying 4.20% owes USD 51,050,000, more than the USD 51,040,634 the synthetic leg returns, so it would lose USD 9,366 before any capital charge. For it the synthetic dollar rate of 4.1625% is below its own funding cost, so the basis is no arbitrage.',
        "questions": [
            ('USD/VLD spot is 2.0000 Vela dollars per US dollar. The 180-day USD rate is 4.00% and the VLD rate 6.00%, simple ACT/360, and there is no basis. What is the covered-parity forward?', '2.019608', '2.020000', '1.980583', 'tau = 180/360 = 0.5, so F = 2.0000 × (1 + 0.06 × 0.5)/(1 + 0.04 × 0.5) = 2.0000 × 1.03/1.02 = 2.019608. The figure 2.020000 is the shortcut S × (1 + (r_VLD − r_USD)tau), which ignores the divisor 1.02. The figure 1.980583 swaps the two rates and puts the forward on the wrong side of spot: the quote currency pays more, so the forward is above spot.'),
            ('USD/ORN spot is 1.2000 francs per dollar and the 90-day outright is 1.1880. The 90-day USD rate is 4.00% and the ORN rate 0.50%, simple ACT/360. What is the cross-currency basis under the Du–Tepper–Verdelhan convention, with the basis added to the franc rate?', '−54 basis points', '−50 basis points', '+50 basis points', 'b = [(F/S)(1 + r_USD tau) − 1]/tau − r_ORN = [(1.1880/1.2000) × 1.01 − 1]/0.25 − 0.005 = (0.9999 − 1)/0.25 − 0.005 = −0.0004 − 0.005 = −0.54%. The figure −50 is the first-order shortcut (F/S − 1)/tau − (r_ORN − r_USD) = −0.04 + 0.035, which drops the factor 1.01. The figure +50 is that shortcut with the sign reversed as well: the outright is below parity, which in this quoting direction means a negative basis.'),
            ('A bank can lend dollars synthetically at a rate 20 basis points a year above the rate at which it borrows them, on USD 200 million for 90 days (tau = 0.25). Its policy allocates capital of 4% of notional and requires 10% a year on that capital over funding. Should the trade go ahead?', 'No: the USD 200,000 capital charge exceeds the USD 100,000 gain', 'Yes: the USD 100,000 gain is riskless, so the charge does not apply', 'Yes: the USD 400,000 yearly gain exceeds the USD 200,000 charge', "The 90-day gain is 200,000,000 × 0.0020 × 0.25 = USD 100,000. The 90-day charge is 200,000,000 × 0.04 × 0.10 × 0.25 = USD 200,000, so the trade loses USD 100,000 after the charge. Capital rules charge for balance-sheet size even when the position carries no market risk, so 'riskless' does not remove the charge. Comparing the yearly gain of USD 400,000 with a 90-day charge mixes two horizons; on a yearly basis the charge is USD 800,000."),
            ('The USD/ORN cross-currency basis is −40 basis points under the Du–Tepper–Verdelhan convention (added to the franc rate), with USD/ORN quoted as francs per dollar. Which statement is correct?', 'Borrowing dollars by swapping out of francs costs more than borrowing them directly', 'Borrowing francs by swapping out of dollars costs more than borrowing them directly', 'The outright forward is above its covered-parity value at the deposit rates', 'With F/S = (1 + (r_ORN + b)tau)/(1 + r_USD tau) and b < 0, the synthetic dollar rate exceeds the direct dollar rate by about 40 basis points, so dollars obtained through the swap are dearer. The same quote makes francs obtained through the swap cheaper, at about r_ORN − 0.40%, so the statement that swapped francs cost more reverses the sign. A negative basis puts the outright below, not above, its parity value.'),
        ],
        "references": [
            ('Du, Tepper and Verdelhan 2018 · Deviations from covered interest rate parity (Journal of Finance)', 'https://doi.org/10.1111/jofi.12620'),
            ('Borio, McCauley, McGuire and Sushko 2016 · Covered interest parity lost: understanding the cross-currency basis (BIS Quarterly Review)', 'https://www.bis.org/publications/qr-201609/covered-interest-parity-lost-understanding-cross-currency-basis'),
            ('Rime, Schrimpf and Syrstad 2022 · Covered interest parity arbitrage (Review of Financial Studies)', 'https://doi.org/10.1093/rfs/hhac026'),
        ],
        "terms": [
            ('Covered interest parity', 'The no-arbitrage condition that a hedged deposit in one currency earns the same as a deposit in the other, which fixes the forward rate from the spot rate and the two interest rates.'),
            ('Cross-currency basis', "The spread added to the non-dollar currency's interest rate that makes covered parity match the market forward. A negative basis means dollars borrowed through FX swaps cost more than dollars borrowed directly."),
            ('Synthetic dollar rate', 'The dollar interest rate you obtain by borrowing or lending another currency and hedging the exchange rate with spot and forward trades.'),
        ],
    },
    {
        "id": '40.3',
        "part": 1,
        "title": 'Uncovered interest parity, the forward premium puzzle and carry-trade crashes',
        "objective": "State uncovered interest parity as an expectation rather than an arbitrage, test it with a Fama regression against the right null, and measure a carry trade's return, skew and drawdown with and without its worst month.",
        "principle": r"""Lesson 40.2 showed that covered parity ties the forward to the two interest rates by replication. Remove the forward, leave the position open, and parity becomes a forecast. Uncovered interest parity (UIP) says that the higher-rate currency is expected to depreciate by exactly the rate differential, so that an unhedged deposit earns the same in expectation in either currency. Lesson 3.36 showed how predictive regressions with persistent regressors mislead; the forward premium is such a regressor.

**UIP is not an arbitrage.** Write $s_t$ for the log price of one Vela dollar in Orin francs, $i_t$ and $i^*_t$ for the annual franc and Vela rates, and $\tau$ for the length of the period in years. UIP states
$$\mathbb{E}_t[s_{t+1}]-s_t=(i_t-i^*_t)\,\tau .$$
No portfolio enforces it: the unhedged position keeps its currency risk, so investors who demand a premium for that risk can leave expected returns unequal for as long as the premium lasts. UIP holds when investors are risk neutral, or when currency risk carries no premium.

**The Fama regression.** Covered parity makes the log forward premium equal to the rate differential over the period, $f_t-s_t\approx(i_t-i^*_t)\,\tau$. Fama (1984) regressed the realised change on it:
$$\Delta s_{t+1}=a+\beta\,(f_t-s_t)+\varepsilon_{t+1}.$$
UIP with rational expectations implies $a=0$ and $\beta=1$. The slope he found was negative for major currencies: high-rate currencies tended, if anything, to appreciate. This is the **forward premium puzzle**. Fama also showed what a negative slope requires. Split the premium into expected depreciation and a risk premium, $f_t-s_t=q_t+p_t$ with $q_t=\mathbb{E}_t[\Delta s_{t+1}]$. Then $\beta=\operatorname{cov}(q,\,q+p)/\operatorname{var}(q+p)$, and $\beta<0$ needs $\operatorname{cov}(q,p)<-\operatorname{var}(q)$. That in turn implies $\operatorname{var}(p)>\operatorname{var}(q)$: the risk premium must move more than expected depreciation, and in the opposite direction. The test of UIP is against $\beta=1$, not against zero, and a slope can be "significantly negative" while the more important rejection is how far it sits below one.

**The carry trade.** Borrow the low-rate currency, convert, and deposit in the high-rate one, unhedged. Borrowing francs at $i$ and lending Vela dollars at $i^*$, the excess return over a period of length $\tau$ is, to first order,
$$x_{t+1}\approx(i^*_t-i_t)\,\tau+\Delta s_{t+1},$$
the carry plus the Vela dollar's move against the franc. Because the position is funded by borrowing, $x$ is already an excess return, and its mean over its volatility is a Sharpe ratio. If UIP held, the expected spot move would cancel the carry and $\mathbb{E}[x]=0$. The forward premium puzzle says it does not cancel on average.

**Crash risk.** The average hides the shape. Brunnermeier, Nagel and Pedersen (2008) show that carry-trade returns are negatively skewed: high-rate currencies tend to fall abruptly, and the crashes coincide with episodes in which speculators unwind positions as funding liquidity dries up. Lustig, Roussanov and Verdelhan (2011) identify a slope factor in exchange rates that accounts for most of the cross-sectional difference in average excess returns between high- and low-interest-rate currencies, and they relate it to changes in global equity market volatility. That is a risk-based reading of the premium rather than a free lunch. Measured over a calm window, a carry strategy looks smooth. Its risk sits in the months the window does not contain.

**Summary statistics, defined.** With $n$ monthly returns, the annualised mean is twelve times the monthly mean. The annualised volatility is $\sqrt{12}$ times the sample standard deviation (divide by $n-1$). Skewness is the moment coefficient $g_1=m_3/m_2^{3/2}$, where $m_k$ is the $k$-th central moment computed with divisor $n$. Report which definitions you use, because small samples make them differ.

**Evidence.** All returns and regression data here are synthetic; the negative Fama slope and the negative skew of carry returns are historical findings of the studies cited, and this sample was constructed to display them, so it is not evidence for them.""",
        "case": r"""Cedar's research desk tests a one-pair carry trade: borrow Orin francs at 0.5% and deposit in Vela dollars at 6%, unhedged, rolled monthly. The monthly carry is a twelfth of the 5.5-point differential, 0.4583%. The Vela dollar's monthly moves against the franc over a fictional year are +1.2%, −1.8%, +2.1%, +0.6%, −1.1%, +1.5%, +1.9%, −0.8%, +0.9%, +1.4%, +0.4% and, in the last month, −9.0%.

**Step 1: the calm eleven months.** Adding the carry to each move, the mean monthly excess return is 1.0311%, so the annualised mean is 12.37%. The sample volatility is 4.45% a year, and the Sharpe ratio is 2.78. The compounded return over the eleven months is 11.85%, the worst drawdown is 1.34%, and the skewness is −0.65.

**Step 2: the full year.** The twelfth month returns −9.0% + 0.4583% = −8.54%. Over all twelve months the annualised mean falls to 2.80% and the volatility rises to 10.47%, so the Sharpe ratio is 0.27. The skewness is −2.21. The compounded return is 2.30%, and the drawdown equals the whole crash month, 8.54%.

**Step 3: how surprising was the crash?** Measured against the calm months' mean and monthly standard deviation, the crash month lies 7.46 standard deviations below the mean. A normal model fitted to the calm months treats a move that far out as practically impossible. Its 99% one-month value at risk, the loss exceeded once in a hundred months, is 1.96%, less than a quarter of the loss that actually came.

**Step 4: a Fama regression.** The desk also runs the Fama regression on six fictional annual observations for another pair, with forward premiums $f-s$ of −2%, −1%, 0%, 1%, 2% and 3% and subsequent spot changes of +2.2%, −0.4%, +1.0%, −1.3%, −0.6% and −2.1%. Ordinary least squares gives a slope of −0.697 with a standard error of 0.230 and an intercept of 0.15%. Against the UIP null $\beta=1$ the t-statistic is
$$t=\frac{-0.697-1}{0.230}=-7.37,$$
far beyond the 5% critical value of 2.78 for four degrees of freedom. Against $\beta=0$ the t-statistic is only −3.03. The economically relevant rejection is the first one: the high-premium years were followed by moves in the wrong direction for UIP.""",
        "workflow": r"""**Tools.** With a monthly return series in pandas, the statistics above take a few lines. Note that the default skewness in scipy is $g_1$, while pandas reports the bias-adjusted version:

```python
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

fx = pd.Series([0.012, -0.018, 0.021, 0.006, -0.011, 0.015, 0.019, -0.008, 0.009, 0.014, 0.004, -0.09])
x = fx + (0.06 - 0.005) / 12
mean, vol = 12 * x.mean(), np.sqrt(12) * x.std(ddof=1)
print(round(mean, 4), round(vol, 4), round(mean / vol, 2))            # 0.028 0.1047 0.27
print(round(stats.skew(x), 2), round(x.skew(), 2))                   # -2.21 (g1), -2.54 (adjusted)
wealth = (1 + x).cumprod()
print(round((wealth / wealth.cummax() - 1).min(), 4))                 # -0.0854

prem = np.array([-0.02, -0.01, 0.0, 0.01, 0.02, 0.03])
ds = np.array([0.022, -0.004, 0.010, -0.013, -0.006, -0.021])
fit = sm.OLS(ds, sm.add_constant(prem)).fit()
print(fit.t_test("x1 = 1"))                                           # t = -7.37 against UIP
```

On real data, use non-overlapping horizons or HAC standard errors (`fit = sm.OLS(...).fit(cov_type="HAC", cov_kwds={"maxlags": k})`) when the return horizon is longer than the sampling interval, and remember from Lesson 3.36 that a persistent forward premium biases the slope in small samples.

**Diagnostics.**
- Report results with and without the worst month, and over rolling windows that do and do not contain it; a carry backtest whose ranking flips with the sample's start or end date is a statement about one month.
- Use the n−1 volatility and say which skewness you report; with twelve observations the two skewness definitions differ by 15%.
- Test UIP against a slope of one. Quote the intercept too: a carry return can come from the intercept even when the slope equals one.
- Charge bid–ask spreads on every roll and use the rate you can actually borrow at in the funding currency.

**When the model fails.** The failure here is not the Fama regression; it is a risk model fitted to a calm window. Over the first eleven months the strategy shows a 12.37% annualised mean, 4.45% volatility and a Sharpe ratio of 2.78. One month later the same strategy shows 2.80%, 10.47% and 0.27, and the compounded return has fallen from 11.85% to 2.30%. The calm-window volatility is 0.42 times the full-year figure, less than half of it. A normal value-at-risk built on the calm months said a monthly loss beyond 1.96% would occur once in a hundred months, and placed the realised 8.54% loss 7.46 standard deviations out. This is what negative skew means in practice: the sample that looks best is the one that has not yet seen its crash. Size carry positions on stress losses (Lesson 2.26), not on calm volatility, and report skewness, drawdown and the result excluding and including the worst month.

**What to report.** Report the currency pair and funding currency, the rate source for the carry, the roll frequency and costs, annualised mean, volatility, Sharpe ratio, skewness with its definition, maximum drawdown, the worst month, and the Fama slope with its standard error and the null it is tested against.""",
        "formula": '\\mathbb{E}_t[\\Delta s_{t+1}]=(i_t-i^*_t)\\,\\tau,\\qquad \\Delta s_{t+1}=a+\\beta\\,(f_t-s_t)+\\varepsilon_{t+1},\\ \\ H_0:\\beta=1,\\qquad x_{t+1}\\approx(i^*_t-i_t)\\,\\tau+\\Delta s_{t+1}',
        "language": 'python',
        "code": r"""from math import sqrt

# Monthly moves of the Vela dollar against the Orin franc (synthetic).
fx = [0.012, -0.018, 0.021, 0.006, -0.011, 0.015, 0.019, -0.008, 0.009, 0.014, 0.004, -0.09]
carry = (0.06 - 0.005) / 12
print("Monthly carry percent:", f"{carry * 100:.4f}")

def stats_for(n):
    total = 0.0
    for i in range(n):
        total += fx[i] + carry
    m = total / n
    ss = 0.0
    s3 = 0.0
    wealth = 1.0
    peak = 1.0
    worst = 0.0
    for i in range(n):
        d = fx[i] + carry - m
        ss += d * d
        s3 += d * d * d
        wealth = wealth * (1 + fx[i] + carry)
        if wealth > peak:
            peak = wealth
        if wealth / peak - 1 < worst:
            worst = wealth / peak - 1
    sd = sqrt(ss / (n - 1))
    m2 = ss / n
    g1 = (s3 / n) / (m2 * sqrt(m2))
    return [m, sd, g1, wealth - 1, worst]

calm = stats_for(11)
full = stats_for(12)
print("Calm monthly mean percent:", f"{calm[0] * 100:.4f}")
print("Calm annual mean percent:", f"{calm[0] * 12 * 100:.2f}")
print("Calm annual volatility percent:", f"{calm[1] * sqrt(12) * 100:.2f}")
print("Calm Sharpe ratio:", f"{calm[0] * 12 / (calm[1] * sqrt(12)):.2f}")
print("Calm compounded return percent:", f"{calm[3] * 100:.2f}")
print("Calm max drawdown percent:", f"{-calm[4] * 100:.2f}")
print("Calm skewness g1:", f"{calm[2]:.2f}")
print("Crash month return percent:", f"{(fx[11] + carry) * 100:.2f}")
print("Full annual mean percent:", f"{full[0] * 12 * 100:.2f}")
print("Full annual volatility percent:", f"{full[1] * sqrt(12) * 100:.2f}")
print("Full Sharpe ratio:", f"{full[0] * 12 / (full[1] * sqrt(12)):.2f}")
print("Full skewness g1:", f"{full[2]:.2f}")
print("Full compounded return percent:", f"{full[3] * 100:.2f}")
print("Full max drawdown percent:", f"{-full[4] * 100:.2f}")
print("Calm over full volatility:", f"{calm[1] / full[1]:.2f}")

# How surprising was the crash under a normal model fitted to the calm months?
z = (fx[11] + carry - calm[0]) / calm[1]
print("Crash z-score vs calm months:", f"{z:.2f}")
print("Calm 99 percent VaR percent:", f"{(2.326348 * calm[1] - calm[0]) * 100:.2f}")

# Fama regression on six annual observations.
x = [-0.02, -0.01, 0.0, 0.01, 0.02, 0.03]
y = [0.022, -0.004, 0.010, -0.013, -0.006, -0.021]
mx = sum(x) / 6
my = sum(y) / 6
sxy = 0.0
sxx = 0.0
for i in range(6):
    sxy += (x[i] - mx) * (y[i] - my)
    sxx += (x[i] - mx) * (x[i] - mx)
beta = sxy / sxx
alpha = my - beta * mx
ssr = 0.0
for i in range(6):
    e = y[i] - alpha - beta * x[i]
    ssr += e * e
se = sqrt(ssr / 4 / sxx)
print("Fama slope:", f"{beta:.3f}")
print("Fama intercept percent:", f"{alpha * 100:.2f}")
print("Slope standard error:", f"{se:.3f}")
print("t against slope 1:", f"{(beta - 1) / se:.2f}")
print("t against slope 0:", f"{beta / se:.2f}")""",
        "expected": None,
        "task": "Cedar tests a second fictional pair: borrow at 1.0%, lend at 7.0%, so the monthly carry is 0.5%. The high-rate currency's monthly moves are +0.8%, +1.1%, −0.6%, +1.3%, +0.2%, −0.4%, +0.9%, +1.0%, −0.3%, +0.7%, −7.5% and +0.6% (the crash is in month 11). (1) Compute the annualised mean, sample volatility and Sharpe ratio over all twelve months, the g1 skewness and the compounded return. (2) Repeat without month 11. (3) A Fama regression on six annual observations for the same pair gives a slope of 0.40 with a standard error of 0.25; test UIP at 5% with the two-sided critical value of 2.78 for four degrees of freedom. Explain why a slope of 0.40 and a profitable carry history can coexist.",
        "solution": 'Adding the 0.5% carry, the monthly returns are 1.3, 1.6, −0.1, 1.8, 0.7, 0.1, 1.4, 1.5, 0.2, 1.2, −7.0 and 1.1%. (1) Their mean is 0.3167% a month, an annualised 3.80%. The sample standard deviation is 2.3874% a month, an annualised 8.27%, so the Sharpe ratio is 0.46. The g1 skewness is −2.66 and the compounded return is 3.53%. (2) Without month 11 the mean is 0.9818% a month (11.78% a year), the volatility is 2.27% a year, the Sharpe ratio is 5.19, and the eleven months compound to 11.32%. One month turns a Sharpe ratio above 5 into one below 0.5. (3) t = (0.40 − 1)/0.25 = −2.40, inside ±2.78, so UIP is not rejected at 5% with these six observations, although the point estimate says only 40% of the rate differential was offset by depreciation. A slope below one leaves part of the carry unoffset on average, so a carry history can be profitable; the returns can still be dominated by rare crashes, and a test with four degrees of freedom has little power to distinguish a slope of 0.4 from 1.',
        "questions": [
            ("A carry trade borrows francs at 1% and deposits in Vela dollars at 7%, rolled monthly. In one month the Vela dollar falls 0.8% against the franc. To first order, what is the month's excess return?", '−0.30%', '+1.30%', '−0.80%', "The monthly carry is (7% − 1%)/12 = 0.50%, and the Vela dollar's fall subtracts 0.80%, so the excess return is 0.50% − 0.80% = −0.30%. The figure +1.30% adds the currency move with the wrong sign, and −0.80% ignores the carry that the position earns."),
            ('A Fama regression of annual spot changes on the forward premium gives a slope of −0.5 with a standard error of 0.25. Which reading is correct?', 't = −6.0 against a slope of 1, so UIP is rejected', 't = −2.0 against a slope of 0, so UIP is rejected', 't = −2.0 against a slope of 0, so UIP survives', 'UIP implies a slope of one, so the test statistic is (−0.5 − 1)/0.25 = −6.0, a clear rejection. Testing against zero, (−0.5 − 0)/0.25 = −2.0, asks whether the forward premium predicts anything at all, which is a different hypothesis; whatever its outcome, it does not test UIP.'),
            ('A strategy earns +1.0% in each of eleven months and −8.0% in the twelfth. What is its compounded twelve-month return?', '2.64%', '3.00%', '11.57%', 'Compounding gives 1.01^11 × 0.92 − 1 = 1.115668 × 0.92 − 1 = 2.64%. The figure 3.00% is the arithmetic sum, 11 × 1% − 8%, which ignores compounding. The figure 11.57% is 1.01^11 − 1, the return before the crash month: a backtest that stops one month early.'),
            ('What did Brunnermeier, Nagel and Pedersen (2008) document about carry-trade returns?', 'Negative skew, with crashes when speculators unwind as funding dries up', 'Negative skew, with crashes timed by central-bank rate announcements', 'No skew, but fat tails that a normal model fitted to calm months misses', 'They show that carry returns are negatively skewed: high-rate currencies tend to crash, and they link the crashes to speculators unwinding positions when funding liquidity dries up. Tying the crashes to rate announcements substitutes a trigger they do not document, and a symmetric fat-tailed distribution would not produce the asymmetry that is the point of their paper: losses arrive in sudden falls, gains slowly.'),
        ],
        "references": [
            ('Fama 1984 · Forward and spot exchange rates (Journal of Monetary Economics)', 'https://doi.org/10.1016/0304-3932(84)90046-1'),
            ('Brunnermeier, Nagel and Pedersen 2008 · Carry trades and currency crashes (NBER Macroeconomics Annual)', 'https://doi.org/10.1086/593088'),
            ('Lustig, Roussanov and Verdelhan 2011 · Common risk factors in currency markets (Review of Financial Studies)', 'https://doi.org/10.1093/rfs/hhr068'),
        ],
        "terms": [
            ('Uncovered interest parity', 'The hypothesis that a high-interest currency is expected to depreciate by the interest differential, so that unhedged deposits earn the same expected return in either currency. It is an expectation, not an arbitrage.'),
            ('Forward premium puzzle', 'The finding that regressions of exchange-rate changes on the forward premium give slopes well below one, often negative, instead of the slope of one that uncovered parity implies.'),
            ('Carry trade', 'Borrowing a low-interest currency to invest in a high-interest one without hedging the exchange rate, earning the rate differential plus or minus the currency move.'),
        ],
    },
    {
        "id": '40.4',
        "part": 1,
        "title": 'Purchasing power parity, real exchange rates and the half-life of deviations',
        "objective": 'Compute a PPP rate and a real exchange rate from price levels, turn an AR(1) persistence estimate into a half-life and an expected correction, split that correction between the nominal rate and inflation, and explain why PPP is a weak short-horizon signal and a hard hypothesis to test.',
        "principle": r"""Lesson 40.3 showed that interest differentials do not predict currency moves the way uncovered parity says. Purchasing power parity (PPP) is the other classic anchor: goods prices, not interest rates, pin down the exchange rate. Lesson 3.13 introduced unit-root tests and Lesson 3.17 turned an adjustment speed into a half-life. Here both meet the oldest question in international finance.

**The law of one price.** If a traded good costs $P_i$ rupiah at home and $P_i^*$ dollars abroad, arbitrage pushes $P_i$ toward $S\,P_i^*$, with $S$ in rupiah per dollar. Transport costs, tariffs and distribution margins open a band inside which the gap can sit without any profitable trade.

**Absolute and relative PPP.** Apply the law to whole baskets and you get **absolute PPP**, $S_{\text{PPP}}=P/P^*$: the exchange rate equals the ratio of national price levels. It needs comparable baskets in both countries, which price indices do not provide, since an index only measures changes from its own base year. **Relative PPP** asks less: the exchange rate moves with the inflation differential, $\Delta s=\pi-\pi^*$ in logs.

**The real exchange rate.** Define
$$q=\frac{S\,P^*}{P},\qquad \ln q=s+p^*-p,$$
the price of the foreign basket in units of the home basket. Absolute PPP says $q=1$, relative PPP says $q$ is constant. A value of $q$ above one means the foreign basket is dearer once converted, so the home currency is cheap in real terms. Writing $x_t=\ln q_t$ minus its long-run level, the workhorse model is an AR(1),
$$x_{t+1}=\phi\,x_t+\varepsilon_{t+1},\qquad 0<\phi<1,$$
so a deviation decays geometrically. Its **half-life** solves $\phi^h=\tfrac12$, giving $h=\ln 0.5/\ln\phi$, and the expected correction over $k$ periods is $x_t(1-\phi^k)$. Because $\Delta\ln q=\Delta s+\pi^*-\pi$, the same real correction can come through the nominal rate or through inflation: $\mathbb{E}[\Delta s]=\mathbb{E}[\Delta\ln q]+(\pi-\pi^*)$.

**Why PPP fails in the short run and in levels.** The surveys by Froot and Rogoff (1994) and Taylor and Taylor (2004) describe deviations from PPP that are large and die out only over years. Several mechanisms contribute.
- **Non-traded goods.** Housing, haircuts and most services are in the baskets but cannot be shipped, so arbitrage does not reach them.
- **Productivity.** In the Balassa–Samuelson argument, fast productivity growth in traded goods raises wages and with them the price of non-traded goods. Countries with high productivity in traded goods therefore have higher price levels, and their real exchange rates drift instead of reverting to one.
- **Sticky prices and volatile nominal rates.** Goods prices adjust slowly while the nominal exchange rate moves daily, so nominal shocks become real ones for a while.
- **Trade costs and different baskets.** These create bands of inaction and level gaps that no arbitrage closes.

**A hard hypothesis to test.** With monthly persistence near one, a sample of a few decades contains only a handful of half-lives. The OLS estimate of $\phi$ has a standard error of roughly $\sqrt{(1-\phi^2)/T}$ for $T$ observations, so the expected Dickey–Fuller t-statistic is about $(\phi-1)/\sqrt{(1-\phi^2)/T}$. Comparing it with the 5% critical value of about −2.86 shows how much data a test needs before it can tell slow reversion from a random walk. Failing to reject a unit root in a short sample says more about the test than about PPP. This low power is why researchers turned to century-long data and panels of countries, which the surveys discuss.

**Evidence.** The basket prices, rates and inflation figures are synthetic, and the persistence of 0.985 a month is an illustrative value, not an estimate; the slow decay of real deviations is a historical finding of the surveys cited.""",
        "case": r"""Cedar's research desk compares a fictional consumption basket that costs IDR 1,200,000 in Jakarta with a matched basket that costs USD 100 in the United States. Spot USD/IDR is 16,000.

**Step 1: the PPP rate and the real exchange rate.** Absolute PPP gives $S_{\text{PPP}}=1{,}200{,}000/100=12{,}000$ rupiah per dollar. At the market rate the US basket costs 16,000 × 100 = IDR 1,600,000, so
$$q=\frac{16{,}000\times100}{1{,}200{,}000}=1.3333,\qquad \ln q=0.2877.$$
The rupiah is cheap in real terms: the foreign basket costs a third more once converted. The desk treats the whole log gap as a deviation from a long-run level of zero, which is itself an assumption (see the Principle on productivity).

**Step 2: half-life.** With an illustrative monthly persistence of $\phi=0.985$, the half-life is
$$h=\frac{\ln 0.5}{\ln 0.985}=45.86\text{ months}=3.82\text{ years}.$$

**Step 3: the expected one-year correction.** Over twelve months the expected fall in $\ln q$ is $x_0(1-\phi^{12})$ with $x_0=0.2877$ and $\phi=0.985$, which is 0.0477, so the expected log gap a year from now is 0.2400. Most of the gap is expected to remain.

**Step 4: through the exchange rate or through prices?** Suppose rupiah inflation is 3% and dollar inflation 2% a year. Relative PPP alone predicts the rupiah to weaken by about 1% a year. Adding the expected real correction, the expected change in $s$ is $-0.0477+0.01=-0.0377$ in logs, so the spot rate implied by the expected log change, the median under normal shocks rather than the mean, is 16,000 × exp(−0.0377) = 15,408 in a year. The same real correction would arrive with no move in $S$ at all if rupiah inflation exceeded dollar inflation by 4.77 points.

**Step 5: can the data tell?** If the true monthly persistence is 0.985, the standard error of its estimate from 360 months (30 years) is about 0.0091, and the expected t-statistic against a unit root is −1.65, nowhere near −2.86. For the expected t-statistic to reach the critical value, the sample would need about 1,082 months, or 90.2 years. A simulation in the workflow confirms the point.

**Step 6: how sensitive is the signal to persistence?** At $\phi=0.995$, a value the same data could not distinguish from 0.985, the half-life is 138.28 months (11.52 years) and the expected one-year correction shrinks to 0.0168.""",
        "workflow": r"""**Tools.** statsmodels estimates the AR(1) and runs the unit-root tests. The recipe below (statsmodels 0.15) simulates 500 samples of 30 years from the case's model, with monthly shocks scaled to an 8% annual volatility, and counts how often an augmented Dickey–Fuller test rejects a unit root at 5%:

```python
import numpy as np
from statsmodels.tsa.ar_model import AutoReg
from statsmodels.tsa.stattools import adfuller

rng = np.random.default_rng(40)
phi, months, reps = 0.985, 360, 500
rejections = 0
for _ in range(reps):
    e = rng.normal(0.0, 0.08 / np.sqrt(12), months)
    x = np.empty(months)
    x[0] = 0.2877
    for t in range(1, months):
        x[t] = phi * x[t - 1] + e[t]
    pvalue = adfuller(x, maxlag=0, regression="c", autolag=None, result_object=False)[1]
    rejections += pvalue < 0.05
print(rejections / reps)                                    # 0.174

fit = AutoReg(x, lags=1, trend="c").fit()
rho = fit.params[1]
print(round(rho, 4), round(np.log(0.5) / np.log(rho), 1))   # 0.9802 34.7 (last sample)
```

The test rejects in only 17.4% of the samples although the series is stationary by construction, and the last sample's half-life estimate, 34.7 months, is a quarter shorter than the true 45.9. On real data, pair the test with `kpss` from the same module (its null is stationarity), allow for breaks (Lesson 3.37), and prefer long spans or panels.

**Diagnostics.**
- Absolute PPP needs matched baskets, such as international price-comparison data; with indices, only relative PPP is testable, and the "level" of $q$ depends on the base year.
- Use the price data that existed at each decision date. Seasonally adjusted price indices and national-accounts deflators are revised, and indices are rebased to new base years, so a backtest on revised or rebased data uses information nobody had.
- Report the half-life with a confidence interval. The interval for $\phi$ maps to a very wide, skewed interval for $h$.
- Separate the nominal and inflation channels before turning a real misalignment into an exchange-rate forecast.

**When the model fails.** Treat Step 3 as a one-year trading signal and it fails on arithmetic alone. The expected correction of 0.0477, or 4.8 log points, sits inside an assumed annual volatility of 8% for the real rate: the ratio is 0.60. Under a normal model for the year's shock, the probability that the real rate moves the other way is $\Phi(-0.60)$, or 27.5%, so more than one year in four the "cheap" rupiah gets cheaper. Taking the volatility from the AR(1) itself, with monthly shocks of $\sigma_m=0.08/\sqrt{12}$, gives a twelve-month forecast standard deviation of 7.38%, a ratio of 0.65 and a probability of 25.9%; the conclusion does not change. The signal also rests on a persistence nobody can pin down: at 0.995 the half-life is 138 months and the expected correction falls to 1.7%. Taylor and Taylor (2004) also review nonlinear models in which large deviations revert faster than small ones; for a gap as large as 0.29 a linear AR(1) may understate the pull, which changes the expected correction but not the noise around it. A position that bets on the correction by holding rupiah against dollars also earns or pays the interest differential, which uncovered parity says is offset by expected depreciation, so the PPP signal has to be judged net of carry (Lesson 40.3). PPP is a slow anchor for long-horizon valuation, not a timing tool.

**What to report.** Report the baskets or indices and their base year, the data vintages, the persistence estimate with its interval, the half-life, the expected correction over your horizon, how it splits between the nominal rate and inflation, and the probability of an adverse move under a stated volatility.""",
        "formula": 'S_{\\text{PPP}}=\\frac{P}{P^*},\\qquad q=\\frac{S\\,P^*}{P},\\qquad h=\\frac{\\ln 0.5}{\\ln\\phi},\\qquad \\mathbb{E}_t[x_{t+k}]=\\phi^k x_t,\\qquad \\mathbb{E}[\\Delta s]=\\mathbb{E}[\\Delta\\ln q]+(\\pi-\\pi^*)',
        "language": 'python',
        "code": r"""from math import log, exp, sqrt

def phi_cdf(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

p_home = 1200000.0
p_us = 100.0
spot = 16000.0
s_ppp = p_home / p_us
q = spot * p_us / p_home
gap = log(q)
print("PPP rate IDR per USD:", f"{s_ppp:.2f}")
print("Real exchange rate q:", f"{q:.4f}")
print("US basket in rupiah:", f"{spot * p_us:.0f}")
print("Log real gap:", f"{gap:.4f}")

rho = 0.985
hl = log(0.5) / log(rho)
print("Half-life months:", f"{hl:.2f}")
print("Half-life years:", f"{hl / 12:.2f}")
closure = gap * (1 - rho ** 12)
print("Expected one-year correction:", f"{closure:.4f}")
print("Expected log gap in a year:", f"{gap - closure:.4f}")

# Split the real correction between the nominal rate and inflation.
infl_idr = 0.03
infl_usd = 0.02
ds = -closure + (infl_idr - infl_usd)
print("Expected log change in USD/IDR:", f"{ds:.4f}")
print("Spot implied by the expected log change:", f"{spot * exp(ds):.0f}")

# The signal against an 8 percent annual volatility.
vol = 0.08
ratio = closure / vol
print("Correction over volatility:", f"{ratio:.2f}")
print("Probability of an adverse move:", f"{phi_cdf(-ratio):.4f}")

# The same signal with the AR(1)'s own twelve-month forecast volatility.
sm = vol / sqrt(12)
sd12 = sm * sqrt((1 - rho ** 24) / (1 - rho * rho))
print("AR(1) twelve-month forecast sd:", f"{sd12:.4f}")
print("Correction over AR(1) sd:", f"{closure / sd12:.2f}")
print("Probability of an adverse move, AR(1) sd:", f"{phi_cdf(-closure / sd12):.4f}")

# Sensitivity to persistence.
rho2 = 0.995
hl2 = log(0.5) / log(rho2)
print("Half-life at 0.995, months:", f"{hl2:.2f}")
print("Half-life at 0.995, years:", f"{hl2 / 12:.2f}")
print("One-year correction at 0.995:", f"{gap * (1 - rho2 ** 12):.4f}")

# Rough power check: expected Dickey-Fuller t-statistic.
months = 360
se = sqrt((1 - rho * rho) / months)
print("Standard error of rho, 360 months:", f"{se:.4f}")
print("Expected DF t-statistic:", f"{(rho - 1) / se:.2f}")
need = (2.86 / (1 - rho)) * (2.86 / (1 - rho)) * (1 - rho * rho)
print("Months needed to reach -2.86:", f"{need:.0f}")
print("Years needed:", f"{need / 12:.1f}")""",
        "expected": None,
        "task": 'A fictional basket costs IDR 950,000 at home and USD 70 abroad, and USD/IDR is 15,200. (1) Compute the PPP rate, the real exchange rate and the log gap. (2) With an illustrative monthly persistence of 0.98, compute the half-life and the expected one-year correction. (3) With rupiah inflation of 4% and dollar inflation of 2.5%, compute the expected log change in USD/IDR and the spot rate it implies in a year. (4) With an annual volatility of 9%, compute the probability of an adverse real move under a normal model. (5) Recompute the half-life and one-year correction at a persistence of 0.99, and say what the comparison implies for using PPP as a one-year signal.',
        "solution": "(1) S_PPP = 950,000/70 = 13,571.43 rupiah per dollar; q = 15,200 × 70/950,000 = 1.1200; ln q = 0.1133. (2) h = ln 0.5/ln 0.98 = 34.31 months (2.86 years). The expected one-year correction is 0.1133 × (1 − 0.98^12) = 0.1133 × 0.2153 = 0.0244 in logs. (3) E[Δs] = −0.0244 + (0.04 − 0.025) = −0.0094, so the implied spot rate (the median under normal shocks) is 15,200 × e^(−0.0094) = 15,058. (4) The ratio is 0.0244/0.09 = 0.27, and Φ(−0.27) = 0.3932: about a 39% chance that the real rate moves the other way within the year. (5) At 0.99 the half-life is 68.97 months (5.75 years) and the one-year correction is 0.1133 × (1 − 0.99^12) = 0.0129. Two persistence values that short samples cannot tell apart halve the expected correction, and in both cases it is far smaller than one year's volatility, so the misalignment says little about the next year's move; it is a long-horizon valuation input.",
        "questions": [
            ("A real exchange rate's log deviation follows an AR(1) with a monthly coefficient of 0.97. What is the half-life of a deviation?", '22.8 months', '33.3 months', '16.7 months', 'The half-life solves 0.97^h = 0.5, so h = ln 0.5/ln 0.97 = −0.6931/−0.0305 = 22.8 months. The figure 33.3 months is 1/(1 − 0.97), the sum of all the impulse responses, not the time to halve. The figure 16.7 months is 0.5/0.03, which treats the decay as linear.'),
            ('A basket costs IDR 1,000,000 at home and USD 70 abroad, and USD/IDR is 15,500. What is the PPP rate, and is the rupiah cheap or dear in real terms?', '14,285.71; cheap, since q = 1.085', '14,285.71; dear, since q = 0.922', '15,500.00; at parity, since q = 1', 'S_PPP = 1,000,000/70 = 14,285.71 rupiah per dollar, and q = S P*/P = 15,500 × 70/1,000,000 = 1.085. The foreign basket costs 8.5% more once converted, so the rupiah is cheap in real terms. The value 0.922 is the reciprocal, P/(S P*), which reverses the reading; the market rate is not the PPP rate unless q equals one.'),
            ('A real exchange rate is 0.20 above its long-run level in logs, and the deviation follows an AR(1) with a monthly coefficient of 0.98. What correction is expected over the next twelve months?', '4.31% in logs', '4.80% in logs', '0.40% in logs', "The expected deviation after twelve months is 0.20 × 0.98^12 = 0.20 × 0.7847 = 0.1569, so the correction is 0.20 − 0.1569 = 0.0431. The figure 4.80% applies the first month's 2% correction rate twelve times to the full gap, ignoring that the gap shrinks. The figure 0.40% is the one-month correction, 0.20 × 0.02."),
            ('A researcher runs a Dickey–Fuller test on 25 years of monthly real-exchange-rate data and fails to reject a unit root. What does this establish?', 'Little, since the test has low power when half-lives run to years', 'That the half-life of deviations is longer than the 25-year sample', 'That a stationarity test such as KPSS would reject on the same data', 'With monthly persistence near 0.985, the expected t-statistic from 300 observations is about −1.5, well short of the −2.86 critical value, so a stationary real rate usually fails to reject. Failing to reject sets no bound on the half-life: a process with a four-year half-life fails most such tests. A KPSS test has the opposite null, stationarity, so its verdict on the same data cannot be read off a Dickey–Fuller failure.'),
        ],
        "references": [
            ('Taylor and Taylor 2004 · The purchasing power parity debate (Journal of Economic Perspectives)', 'https://doi.org/10.1257/0895330042632744'),
            ('Froot and Rogoff 1994 · Perspectives on PPP and long-run real exchange rates (NBER Working Paper 4952)', 'https://doi.org/10.3386/w4952'),
        ],
        "terms": [
            ('Purchasing power parity', 'The hypothesis that exchange rates equalise the purchasing power of currencies: in levels, the rate equals the ratio of price levels; in relative form, it moves with the inflation differential.'),
            ('Real exchange rate', 'The nominal exchange rate adjusted for the two price levels, measuring what a foreign basket costs in units of the home basket.'),
            ('Half-life', 'The time it takes for half of a deviation to disappear on average; for an AR(1) with coefficient phi it equals ln 0.5 divided by ln phi.'),
        ],
    },
    {
        "id": '40.5',
        "part": 2,
        "title": 'FX options: Garman–Kohlhagen, delta conventions, risk reversals and butterflies',
        "objective": 'Price an FX option with Garman–Kohlhagen in a stated premium currency, compute spot, forward and premium-adjusted deltas, convert ATM, risk-reversal and butterfly quotes into volatilities, and solve for strikes from deltas under each convention.',
        "principle": r"""Lesson 28.1 derived the Black–Scholes–Merton price with a continuous dividend yield $q$. An FX option needs no new model: the foreign currency is an asset that pays its own interest rate, so Garman and Kohlhagen (1983) set $q$ equal to the foreign rate. Lesson 28.4 fitted smiles with SABR and SVI. What is new in FX is the quoting language: deltas come in several conventions, the at-the-money strike has several definitions, and the market quotes the smile as risk reversals and butterflies at fixed deltas rather than as volatilities at fixed strikes. Reiswich and Wystup (2012) set these conventions out in detail. A volatility read under the wrong convention is attached to the wrong strike.

**Garman–Kohlhagen.** For USD/IDR, the dollar is the foreign (base) currency with rate $r_f$ and the rupiah the domestic (quote) currency with rate $r_d$; both are continuously compounded in this lesson. A USD call/IDR put with strike $K$ rupiah per dollar is worth, in rupiah per dollar of notional,
$$C=S e^{-r_fT}N(d_1)-K e^{-r_dT}N(d_2),\qquad d_{1,2}=\frac{\ln(S/K)+(r_d-r_f\pm\tfrac12\sigma^2)T}{\sigma\sqrt{T}}.$$
With the forward $F=Se^{(r_d-r_f)T}$, the continuous-rate form of Lesson 40.1's parity forward, this is $C=e^{-r_dT}\big[F N(d_1)-K N(d_2)\big]$. Put–call parity reads $C-P=Se^{-r_fT}-Ke^{-r_dT}$.

**Premium currency.** The formula gives a premium in rupiah per dollar. The same price can be paid in dollars, $C/S$ per dollar of notional, often quoted as a percentage of the dollar notional. The choice matters for hedging, because a premium received in dollars is itself a dollar position.

**Three deltas.** Each answers "how many dollars hedge this option?" under a different accounting.
- **Spot delta**, $\Delta_S=e^{-r_fT}N(d_1)$, is the hedge in spot dollars when the premium is paid in rupiah.
- **Forward delta**, $\Delta_F=N(d_1)$, is the hedge in forward dollars, and is common for longer tenors and for currencies where the forward is the natural hedging instrument.
- **Premium-adjusted delta** applies when the premium is paid in dollars. The seller who receives $C/S$ dollars already holds part of the hedge, so $\Delta_{S}^{\text{pa}}=\Delta_S-C/S=\frac{K}{S}e^{-r_dT}N(d_2)$, and in forward terms $\Delta_F^{\text{pa}}=\frac{K}{F}N(d_2)$.

Put deltas follow with $N(-d_1)$ or $N(-d_2)$ and a minus sign. The premium-adjusted call delta is not monotonic in strike: it rises from zero, peaks, and falls back to zero, so a given delta corresponds to two strikes and a solver must search to the right of the peak.

**At-the-money.** "ATM" may mean the forward, $K=F$, or the delta-neutral straddle, the strike at which call and put deltas cancel: $K=Fe^{\sigma^2T/2}$ with unadjusted deltas, and $K=Fe^{-\sigma^2T/2}$ with premium-adjusted ones.

**Risk reversals and butterflies.** The market quotes the 25-delta risk reversal, $\text{RR}=\sigma_{25C}-\sigma_{25P}$, the volatility of the 25-delta call (here a USD call) minus that of the 25-delta put, and a 25-delta butterfly that measures the smile's curvature. With the "smile strangle" definition, $\text{BF}=\tfrac12(\sigma_{25C}+\sigma_{25P})-\sigma_{\text{ATM}}$, so
$$\sigma_{25C}=\sigma_{\text{ATM}}+\text{BF}+\tfrac12\text{RR},\qquad \sigma_{25P}=\sigma_{\text{ATM}}+\text{BF}-\tfrac12\text{RR}.$$
Brokers usually quote the "market" or "broker" strangle instead: a single volatility $\sigma_{\text{ATM}}+\text{BF}_{\text{mkt}}$ that prices the 25-delta strangle consistently with the smile. Turning it into smile volatilities requires a numerical solve, which Reiswich and Wystup describe; the simple relations above hold only for the smile strangle. A positive risk reversal means USD calls trade above USD puts: the market pays more for protection against rupiah weakness.

**Evidence.** Garman–Kohlhagen is a theoretical model; the quotes, rates, strikes and the devaluation scenario are synthetic.""",
        "case": r"""Cedar's options desk prices six-month USD/IDR options. Spot is 16,000, the rupiah rate 6% and the dollar rate 4%, both continuous, and $T=0.5$.

**Step 1: price.** For a USD call struck at 16,000 with 10% volatility, $d_1=0.1768$ and $d_2=0.1061$, and Garman–Kohlhagen gives
$$C=16{,}000\,e^{-0.02}N(0.1768)-16{,}000\,e^{-0.03}N(0.1061)=522.54\ \text{rupiah per dollar}.$$
That is 3.2659% of the dollar notional. On USD 10 million the premium is IDR 5.225 billion or, paid in dollars, USD 326.6 thousand. The put at the same strike costs 366.49 rupiah, and the difference, 156.05, equals $Se^{-r_fT}-Ke^{-r_dT}$ as parity requires.

**Step 2: deltas.** The spot delta is 0.5589, the forward delta 0.5702, the premium-adjusted spot delta 0.5262 and the premium-adjusted forward delta 0.5368. The gap between the spot and premium-adjusted spot deltas, 0.0327, is exactly the premium in dollars per dollar, 522.54/16,000.

**Step 3: three ATM strikes.** The forward is 16,160.80. The delta-neutral straddle strike is 16,201.26 with unadjusted deltas and 16,120.45 with premium-adjusted ones. Three desks can all say "ATM" and mean strikes as much as 80.80 rupiah apart.

**Step 4: the smile.** Brokers show ATM 10.0%, a 25-delta risk reversal of +2.0% and a 25-delta smile butterfly of 0.5%. Hence $\sigma_{25C}=10+0.5+1=11.5\%$ and $\sigma_{25P}=10+0.5-1=9.5\%$.

**Step 5: strikes from deltas.** The worksheet bisects 60 times on strike for each convention, holding each wing's volatility fixed:
- spot delta: 25-delta call 17,106.5, 25-delta put 15,496.2;
- forward delta: call 17,128.5, put 15,479.8;
- premium-adjusted spot delta: call 17,052.0, put 15,463.2.

For the premium-adjusted call, the bisection bracket starts at 16,000, to the right of the peak of the delta curve, so it finds the out-of-the-money strike. The same "25-delta call at 11.5%" sits on strikes 76.5 rupiah apart depending on the convention.

**Step 6: what the strike gap costs.** At 11.5% volatility, the call struck at 17,052.0 costs 200.05 rupiah and the one struck at 17,128.5 costs 182.74, a difference of 17.31 rupiah per dollar, or IDR 173.1 million on USD 10 million.""",
        "workflow": r"""**Tools.** QuantLib implements Garman–Kohlhagen as a process and solves strikes from deltas under each convention. Note the spelling `GarmanKohlagenProcess`, with the foreign curve first. The recipe (QuantLib 1.44) reproduces Steps 1, 3 and 5:

```python
import math
import QuantLib as ql

S, K, rd, rf, T = 16000.0, 16000.0, 0.06, 0.04, 0.5
today = ql.Date(24, 12, 2026)
ql.Settings.instance().evaluationDate = today
dc = ql.Actual360()                                   # 180 days -> T = 0.5
process = ql.GarmanKohlagenProcess(
    ql.QuoteHandle(ql.SimpleQuote(S)),
    ql.YieldTermStructureHandle(ql.FlatForward(today, rf, dc)),   # foreign: USD
    ql.YieldTermStructureHandle(ql.FlatForward(today, rd, dc)),   # domestic: IDR
    ql.BlackVolTermStructureHandle(ql.BlackConstantVol(today, ql.NullCalendar(), 0.10, dc)))
call = ql.EuropeanOption(ql.PlainVanillaPayoff(ql.Option.Call, K), ql.EuropeanExercise(today + 180))
call.setPricingEngine(ql.AnalyticEuropeanEngine(process))
print(round(call.NPV(), 2), round(call.delta(), 4))      # 522.54 0.5589

dd, fd = math.exp(-rd * T), math.exp(-rf * T)
for kind in [ql.DeltaVolQuote.Spot, ql.DeltaVolQuote.Fwd, ql.DeltaVolQuote.PaSpot]:
    c = ql.BlackDeltaCalculator(ql.Option.Call, kind, S, dd, fd, 0.115 * math.sqrt(T))
    p = ql.BlackDeltaCalculator(ql.Option.Put, kind, S, dd, fd, 0.095 * math.sqrt(T))
    print(round(c.strikeFromDelta(0.25), 1), round(p.strikeFromDelta(-0.25), 1))
# 17106.5 15496.2 / 17128.5 15479.8 / 17052.0 15463.2
atm = ql.BlackDeltaCalculator(ql.Option.Call, ql.DeltaVolQuote.Spot, S, dd, fd, 0.10 * math.sqrt(T))
print(round(atm.atmStrike(ql.DeltaVolQuote.AtmFwd), 2), round(atm.atmStrike(ql.DeltaVolQuote.AtmDeltaNeutral), 2))
# 16160.8 16201.26
```

For a full surface, fit the three quoted volatilities (ATM and the two 25-delta wings) per tenor and interpolate in delta or strike with the smile models of Lesson 28.4, then check the result for butterfly and calendar arbitrage.

**Diagnostics.**
- Record four conventions with every quote: premium currency, delta type, ATM definition and strangle type.
- Check parity on every strike pair, and check that the spot and premium-adjusted deltas differ by exactly $C/S$.
- Solve strikes from deltas with a bracketed method, and for premium-adjusted calls verify that the bracket lies to the right of the delta curve's peak.
- Recompute the smile strangle from a broker strangle quote with a solver before using the simple relations.

**When the model fails.** Two failures follow from the same formula. The first is a convention failure. A client asks for a 25-delta USD call at 11.5%, meaning premium-adjusted spot delta because it pays in dollars, so the strike should be 17,052.0. A desk that ignores the premium adjustment books spot delta and strikes it at 17,106.5, 54.5 rupiah higher. The client receives a different option, worth 12.46 rupiah per dollar less at the same volatility, IDR 124.6 million on USD 10 million, and pays correspondingly less for it; mixing in forward delta as well widens the strike gap to 76.5 rupiah (Step 6). A hedge computed with the unadjusted delta is wrong too. On Step 1's call, a seller who receives the premium in dollars and buys 0.5589 dollars per dollar of notional instead of 0.5262 is over-hedged by USD 326.6 thousand on USD 10 million, exactly the dollar premium already held. The second is a model failure. Garman–Kohlhagen prices each strike with one constant volatility and lets the rate diffuse without jumps. Consider a managed currency with the same spot, rates and tenor whose calm-period volatility is 3%: the model values a USD call struck 15% above spot, at 18,400, at 0.00 rupiah. If a 20% devaluation, to 19,200, has a 2% chance of happening within the six months, that state alone is worth 0.02 × 800 × exp(−0.03) = 15.53 rupiah per dollar. The smile is a patch that makes the model reprice the quotes, not a description of how the rate moves, and no single lognormal volatility represents a jump of this kind (Lesson 40.8).

**What to report.** Report the pair, premium currency and its amount in both currencies, rates and their compounding, the delta convention, the ATM definition, the strangle type, the wing volatilities and the strikes they map to.""",
        "formula": 'C=Se^{-r_fT}N(d_1)-Ke^{-r_dT}N(d_2),\\quad \\Delta_S=e^{-r_fT}N(d_1),\\quad \\Delta_F=N(d_1),\\quad \\Delta_S^{\\text{pa}}=\\frac{K}{S}e^{-r_dT}N(d_2),\\quad \\sigma_{25C,25P}=\\sigma_{\\text{ATM}}+\\text{BF}\\pm\\tfrac12\\text{RR}',
        "language": 'python',
        "code": r"""from math import log, exp, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

S = 16000.0
rd = 0.06
rf = 0.04
T = 0.5

def d1d2(k, vol):
    d1 = (log(S / k) + (rd - rf + 0.5 * vol * vol) * T) / (vol * sqrt(T))
    return [d1, d1 - vol * sqrt(T)]

def call(k, vol):
    d = d1d2(k, vol)
    return S * exp(-rf * T) * phi(d[0]) - k * exp(-rd * T) * phi(d[1])

def put(k, vol):
    d = d1d2(k, vol)
    return k * exp(-rd * T) * phi(-d[1]) - S * exp(-rf * T) * phi(-d[0])

K = 16000.0
c = call(K, 0.10)
p = put(K, 0.10)
d = d1d2(K, 0.10)
fwd = S * exp((rd - rf) * T)
print("d1:", f"{d[0]:.4f}")
print("d2:", f"{d[1]:.4f}")
print("Call premium IDR per USD:", f"{c:.2f}")
print("Call premium percent of USD notional:", f"{c / S * 100:.4f}")
print("Premium on USD 10 million, IDR billion:", f"{c * 10000000 / 1e9:.3f}")
print("Premium on USD 10 million, USD thousand:", f"{c * 10000000 / S / 1000:.1f}")
print("Put premium IDR per USD:", f"{p:.2f}")
print("Call minus put:", f"{c - p:.2f}")
print("Parity value:", f"{S * exp(-rf * T) - K * exp(-rd * T):.2f}")
print("Spot delta:", f"{exp(-rf * T) * phi(d[0]):.4f}")
print("Forward delta:", f"{phi(d[0]):.4f}")
print("Premium-adjusted spot delta:", f"{K / S * exp(-rd * T) * phi(d[1]):.4f}")
print("Premium-adjusted forward delta:", f"{K / fwd * phi(d[1]):.4f}")
print("Premium in USD per USD:", f"{c / S:.4f}")
print("Forward:", f"{fwd:.2f}")
print("DNS strike, unadjusted:", f"{fwd * exp(0.5 * 0.01 * T):.2f}")
print("DNS strike, premium-adjusted:", f"{fwd * exp(-0.5 * 0.01 * T):.2f}")
print("Range of ATM strikes:", f"{fwd * exp(0.5 * 0.01 * T) - fwd * exp(-0.5 * 0.01 * T):.2f}")

atm = 0.10
rr = 0.02
bf = 0.005
v_call = atm + bf + rr / 2
v_put = atm + bf - rr / 2
print("25-delta call vol percent:", f"{v_call * 100:.2f}")
print("25-delta put vol percent:", f"{v_put * 100:.2f}")

def delta_of(k, vol, is_call, kind):
    dd = d1d2(k, vol)
    if is_call:
        if kind == 0:
            return exp(-rf * T) * phi(dd[0])
        if kind == 1:
            return phi(dd[0])
        return k / S * exp(-rd * T) * phi(dd[1])
    if kind == 0:
        return exp(-rf * T) * phi(-dd[0])
    if kind == 1:
        return phi(-dd[0])
    return k / S * exp(-rd * T) * phi(-dd[1])

def call_strike(kind):
    lo = 16000.0
    hi = 25000.0
    for i in range(60):
        mid = (lo + hi) / 2
        if delta_of(mid, v_call, True, kind) > 0.25:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

def put_strike(kind):
    lo = 8000.0
    hi = 16000.0
    for i in range(60):
        mid = (lo + hi) / 2
        if delta_of(mid, v_put, False, kind) < 0.25:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

k_spot = call_strike(0)
k_fwd = call_strike(1)
k_pa = call_strike(2)
print("Call strike, spot delta:", f"{k_spot:.1f}")
print("Put strike, spot delta:", f"{put_strike(0):.1f}")
print("Call strike, forward delta:", f"{k_fwd:.1f}")
print("Put strike, forward delta:", f"{put_strike(1):.1f}")
print("Call strike, premium-adjusted:", f"{k_pa:.1f}")
print("Put strike, premium-adjusted:", f"{put_strike(2):.1f}")
print("Forward minus premium-adjusted call strike:", f"{k_fwd - k_pa:.1f}")
c_pa = call(k_pa, v_call)
c_fwd = call(k_fwd, v_call)
print("Call at premium-adjusted strike:", f"{c_pa:.2f}")
print("Call at forward-delta strike:", f"{c_fwd:.2f}")
print("Premium gap IDR per USD:", f"{c_pa - c_fwd:.2f}")
print("Premium gap on USD 10 million, IDR million:", f"{(c_pa - c_fwd) * 10000000 / 1e6:.1f}")
c_spot = call(k_spot, v_call)
print("Call at spot-delta strike:", f"{c_spot:.2f}")
print("Spot minus premium-adjusted call strike:", f"{k_spot - k_pa:.1f}")
print("Value gap, premium-adjusted vs spot strike, IDR per USD:", f"{c_pa - c_spot:.2f}")
print("Value gap on USD 10 million, IDR million:", f"{(c_pa - c_spot) * 10000000 / 1e6:.1f}")

# A managed currency with 3 percent calm volatility and a devaluation scenario.
print("Call struck at 18400 with 3 percent volatility:", f"{max(0.0, call(18400.0, 0.03)):.2f}")
print("Value of a 2 percent chance of a 20 percent devaluation:", f"{0.02 * (19200.0 - 18400.0) * exp(-rd * T):.2f}")
print("Over-hedge on USD 10 million, USD thousand:", f"{(exp(-rf * T) * phi(d[0]) - K / S * exp(-rd * T) * phi(d[1])) * 10000:.1f}")""",
        "expected": None,
        "task": 'Cedar prices a one-year USD/IDR option book with fictional inputs: spot 15,800, rupiah rate 6.5% and dollar rate 4.5%, both continuous, T = 1. (1) Price a USD call struck at 16,000 with 12% volatility, in rupiah per dollar and as a percentage of the dollar notional, and compute its spot, forward and premium-adjusted spot deltas. (2) Compute the forward and the two delta-neutral straddle strikes at 12%. (3) The quotes are ATM 12%, 25-delta risk reversal +3% and smile butterfly 0.8%; compute the two wing volatilities. (4) Solve the 25-delta call strike under spot, forward and premium-adjusted spot delta, and the premium gap between the forward-delta and premium-adjusted strikes on USD 5 million. Explain which convention a client paying the premium in dollars should use and why.',
        "solution": '(1) d1 = [ln(15,800/16,000) + 0.02 + 0.0072]/0.12 = 0.1218 and d2 = 0.0018. C = 15,800e^(−0.045)N(0.1218) − 16,000e^(−0.065)N(0.0018) = 777.22 rupiah per dollar, 4.9191% of the dollar notional. Spot delta e^(−0.045)N(0.1218) = 0.5244; forward delta N(0.1218) = 0.5485; premium-adjusted spot delta (16,000/15,800)e^(−0.065)N(0.0018) = 0.4752, which equals 0.5244 − 777.22/15,800. (2) F = 15,800e^(0.02) = 16,119.18; the delta-neutral straddle strikes are 16,119.18e^(0.0072) = 16,235.66 (unadjusted) and 16,119.18e^(−0.0072) = 16,003.54 (premium-adjusted). (3) sigma_25C = 12 + 0.8 + 1.5 = 14.3% and sigma_25P = 12 + 0.8 − 1.5 = 11.3%. (4) At 14.3%, the 25-delta call strikes are 17,842.3 (spot delta), 17,933.8 (forward delta) and 17,661.7 (premium-adjusted). The call costs 357.19 rupiah at 17,661.7 and 300.47 at 17,933.8, so on USD 5 million the gap is IDR 283.6 million. A client paying in dollars should use the premium-adjusted convention: the premium it pays is itself a dollar flow, so the unadjusted delta overstates the dollars needed to hedge and places the strike too far out of the money.',
        "questions": [
            ('A one-year USD call/IDR put has S = K = 15,000, r_IDR = 5% and r_USD = 3% (continuous) and 10% volatility, so d1 = 0.25 and d2 = 0.15, with N(0.25) = 0.5987 and N(0.15) = 0.5596. The premium is paid in rupiah. What is the spot delta?', '0.5810', '0.5987', '0.5323', 'With the premium in rupiah the hedge is the spot delta, e^(−r_USD T)N(d1) = e^(−0.03) × 0.5987 = 0.5810. The figure 0.5987 is the forward delta N(d1), the hedge in forward dollars. The figure 0.5323 is the premium-adjusted spot delta (K/S)e^(−r_IDR T)N(d2) = e^(−0.05) × 0.5596, which applies only when the premium is paid in dollars.'),
            ('USD/IDR quotes are ATM 12.0%, a 25-delta risk reversal (USD call minus USD put) of −1.5% and a 25-delta smile-strangle butterfly of 0.6%. What is the 25-delta USD put volatility?', '13.35%', '11.85%', '12.75%', 'sigma_25P = ATM + BF − RR/2 = 12.0 + 0.6 − (−0.75) = 13.35%. The figure 11.85% is the 25-delta call volatility, 12.0 + 0.6 − 0.75: with a negative risk reversal the puts trade above the calls. The figure 12.75% forgets the butterfly, 12.0 + 0.75.'),
            ('A USD call on USD 5 million costs 400 rupiah per dollar with spot at 16,000, and its unadjusted spot delta is 0.45. The client pays the premium in dollars. What is the premium-adjusted spot delta?', '0.4250', '0.4750', '0.4500', 'The premium in dollars per dollar is 400/16,000 = 0.025, and the seller who receives it already holds that many dollars of the hedge, so the premium-adjusted delta is 0.45 − 0.025 = 0.4250, a hedge of USD 2,125,000. Adding the premium, 0.4750, has the adjustment backwards, and 0.4500 ignores that the premium is a dollar position.'),
            ('A one-year USD/IDR forward is 16,000 and ATM volatility is 12%. Where is the delta-neutral straddle strike when deltas are not premium-adjusted?', '16,115.61', '15,885.21', '16,000.00', 'Call and put unadjusted forward deltas cancel when N(d1) = 1/2, so d1 = 0 and K = F e^(sigma^2 T/2) = 16,000 × e^(0.0072) = 16,115.61. The figure 15,885.21 = 16,000 × e^(−0.0072) is the premium-adjusted delta-neutral strike. The figure 16,000.00 is the ATM-forward strike, a different ATM convention.'),
        ],
        "references": [
            ('Garman and Kohlhagen 1983 · Foreign currency option values (Journal of International Money and Finance)', 'https://doi.org/10.1016/S0261-5606(83)80001-1'),
            ('Reiswich and Wystup 2012 · FX volatility smile construction (Wilmott)', 'https://doi.org/10.1002/wilm.10132'),
        ],
        "terms": [
            ('Premium-adjusted delta', 'The hedge ratio of an FX option when its premium is paid in the foreign currency; it equals the ordinary delta minus the premium expressed in that currency, because the premium is itself a currency position.'),
            ('Risk reversal', 'The implied volatility of an out-of-the-money call minus that of a put with the same delta, quoted at 25 or 10 delta; it measures the skew of the smile.'),
            ('Butterfly', "A quote that measures the smile's curvature: in its smile-strangle form, the average of the two wing volatilities minus the at-the-money volatility."),
        ],
    },
    {
        "id": '40.6',
        "part": 2,
        "title": 'FX dealers, order flow and fixings: the benchmark-fixing controversy',
        "objective": "Explain how dealers absorb order flow and why clients trade at a fixing, compute a dealer's and a client's cost of a fix order under pre-hedging and in-window execution with a linear impact model, and state what that model cannot show about intent.",
        "principle": r"""Lesson 5.12 measured execution against a declared benchmark, Lesson 29.4 estimated price impact, and Lesson 29.6 showed how benchmarks such as VWAP invite games. FX fixings combine all three. A fixing is a published reference rate computed from trading over a short window, and very large flows are executed against it.

**Dealers and order flow.** Most FX trading runs through dealers who quote to clients and lay off the resulting inventory with other dealers. [Evans and Lyons (2002)](https://doi.org/10.1086/324391) find that order flow, signed buying minus selling, gives an R² above 60% in regressions of daily changes in the DM/USD rate in their sample, and they attribute this to the information that order flow conveys. That makes a dealer's own hedging trades part of the price-formation process, not a neutral afterthought.

**Why clients trade at the fix.** Index funds value holdings and measure tracking error at benchmark rates, so a fund that must convert currency at month-end wants exactly the fix, not a better or worse rate. It hands its dealer a fix order: buy or sell an amount at whatever the fix turns out to be. The dealer guarantees that rate and must then buy or sell the currency itself, around the window, at uncertain prices. [Melvin and Prins (2015)](https://doi.org/10.1016/j.finmar.2014.11.001) find that equity gains over a month help predict currency depreciation before the month-end London 4 p.m. fix, which they attribute to hedge rebalancing by international equity portfolio managers: predictable flows concentrate before the window.

**The conflict.** The dealer's purchases move the price that the fix measures, and the fix is the price at which it sells to the client. Buying ahead of the window, called **pre-hedging**, reduces the dealer's risk of being caught short when the window opens. But it also moves the price before the window, so the fix lands on the post-impact level, above the dealer's own average purchase price. Model the price after cumulative purchases $Q$ as linear and permanent, $p(Q)=p_0+\lambda Q$, and let each slice fill at the price after its own impact. For a client buying $N$ at the fix, the client's extra cost against the pre-trade price splits into two parts:
$$N\,(\text{fix}-p_0)=\underbrace{N\,(\text{fix}-\bar p)}_{\text{dealer gain}}+\underbrace{N\,(\bar p-p_0)}_{\text{impact paid}},$$
where $\bar p$ is the dealer's average purchase price. If the dealer buys everything before a one-print fix, the fix equals $p_0+\lambda N$ and the dealer keeps the gap above $\bar p$. If it buys evenly inside the window and the fix averages the window's prints, the fix equals $\bar p$ and the dealer's gain is zero. The fix's own calculation rule decides who pays. Both designs are stylised: the FSB report describes the WM/Reuters fix for the most traded currencies as a median of rates sampled every second over a one-minute window centred on the fix time.

**The reforms.** The Financial Stability Board's 2014 report on FX benchmarks recommended widening the WM/Reuters fixing window from its width of one minute, noting that the median suggestion from market feedback was a five-minute window for the major currencies. It also recommended that fixing transactions be priced transparently and consistently with the risk borne, through a spread or a documented fee; that banks handle fixing orders through separate internal processes; that market-makers not share information about their positions beyond what a transaction needs, or pass on information that lets others anticipate client flows; and that banks control the conflicts of interest that arise from managing customer flow.

**The enforcement record.** On 12 November 2014 the CFTC issued orders against Citibank, HSBC, JPMorgan, RBS and UBS for attempted manipulation of, and aiding and abetting attempts to manipulate, foreign-exchange benchmark rates, with civil monetary penalties of over USD 1.4 billion; the UBS order records that the bank consented without admitting or denying the findings. The same day the UK Financial Conduct Authority fined the same five banks about GBP 1.1 billion for failures to control their G10 spot FX trading between 1 January 2008 and 15 October 2013.

**Evidence.** The linear permanent-impact model is a theoretical model, and the order sizes, impact coefficient and prices are synthetic; the Evans–Lyons and Melvin–Prins results are historical findings, and the FSB recommendations and the enforcement facts are historical records from the sources cited.""",
        "case": r"""A fund instructs Cedar's dealing desk to buy USD 200 million at the USD/IDR fix. The pre-trade price is 16,000. The desk models impact as linear and permanent, 8 rupiah per USD 100 million, and splits its own purchases into 5 slices of USD 40 million, each moving the price 3.2 rupiah and filling at the price after its own impact.

**Step 1: pre-hedge everything before a one-print fix.** The slices fill at 16,003.2, 16,006.4, 16,009.6, 16,012.8 and 16,016.0, an average of 16,009.6. The price stays at 16,016.0, so a fix that reads one print in the window comes out at 16,016.0. The desk sells USD 200 million to the fund at the fix and gains 200,000,000 × (16,016.0 − 16,009.6) = IDR 1,280,000,000.

**Step 2: the fund's side.** Against the pre-trade 16,000 the fund pays IDR 3,200,000,000 more. The decomposition from the Principle holds exactly: IDR 1,920,000,000 is the impact of the desk's buying, the average fill minus 16,000 on USD 200 million, and IDR 1,280,000,000 is the desk's gain.

**Step 3: trade evenly inside a window that averages.** If the desk instead buys the same 5 slices inside the window and the fix is the average of the window's prints, the fix is 16,009.6, equal to the desk's average cost. The desk's gain is zero, and the fund pays IDR 1,920,000,000 over 16,000, the impact alone.

**Step 4: the whole order in one print.** If the order executed as a single print inside a one-print window, it would fill at 16,016.0 and the fix would be 16,016.0. The fund would pay IDR 3,200,000,000 over 16,000, as in Step 1, but the desk would gain nothing.

**Step 5: what the price data show.** From the trade log alone, an analyst regressing each price change on the desk's slice volume recovers an impact of exactly 8.0 rupiah per USD 100 million in Steps 1 and 3 alike. The fund pays 16,016.0 in Steps 1 and 4 and 16,009.6 in Step 3. Who gains depends on when the desk traded relative to the window and on how the fix is calculated, not on the size of the order.""",
        "workflow": r"""**Tools.** Impact is estimated from signed volume and mid-price changes, as in Lesson 29.4, and fix execution is evaluated by recomputing the benchmark from the window's prints. The recipe below (numpy and pandas) recovers the case's impact coefficient, reads a one-print fix at 16:00 after the slices have traded before the window, and averages the same slices when they trade inside a five-minute window:

```python
import numpy as np
import pandas as pd

# Dealer's purchases (USD) and the mid after each slice, from a trade log.
flow = np.full(5, 40e6)
mid = np.array([16000.0, 16003.2, 16006.4, 16009.6, 16012.8, 16016.0])
lam = np.linalg.lstsq((flow / 1e8)[:, None], np.diff(mid), rcond=None)[0]
print(lam)                                                      # [8.] IDR per USD 100 million

# Step 1: the slices trade before the window; the one-print fix is read at 16:00.
pre = pd.Series(mid[1:], index=pd.date_range("2026-12-24 15:50:00", periods=5, freq="min"))
# Step 3: the same slices trade inside a five-minute window that averages its prints.
inw = pd.Series(mid[1:], index=pd.date_range("2026-12-24 15:58:00", periods=5, freq="min"))
print(round(pre.asof(pd.Timestamp("2026-12-24 16:00:00")), 1),
      round(inw.between_time("15:57:30", "16:02:30").mean(), 1))   # 16016.0 16009.6
```

On real data, the regression needs many windows, signed volume from all participants rather than one dealer, and controls for the predictable month-end flows that Melvin and Prins describe.

**Diagnostics.**
- For every fix order, record when the order was received, when each hedge trade executed relative to the window, and how the fix was computed.
- Compare the client's rate with both the fix and the dealer's average hedge price. A persistent positive gap between fix and hedge price on client buy orders is a conduct signal, not proof.
- Price fix orders with an explicit spread or fee, as the FSB recommended, so that the dealer's compensation does not have to come from the window.
- Keep information about client fix flows inside the team that executes them.

**When the model fails.** The linear permanent-impact model fits the case perfectly, and that is the problem. Suppose two desks produce the identical trade log of Step 1. One pre-hedged to avoid being short USD 200 million when the window opened, which is ordinary risk management. The other bought early intending to lift the fix above its average cost. Both logs show slices at 16,003.2 to 16,016.0, an estimated impact of 8.0 rupiah per USD 100 million, a fix of 16,016.0 and a gain of IDR 1,280,000,000. No statistic computed from these prices separates them, because intent is not in the price series. The 2014 enforcement findings concern attempted manipulation, aiding and abetting, and failures to control trading: conduct defined by intent, coordination and supervision, none of which a price series reveals on its own. A model of impact can measure what a trading pattern cost the client; it cannot say why the trades were made. Controls therefore have to act on process (separation, pricing, information barriers, surveillance of communications) rather than on after-the-fact price analysis.

**What to report.** For each fix order, report the amount and side, the fix definition and window, the timing of every hedge trade, the dealer's average price, the fix, the split of the client's cost into impact and dealer gain, and the fee or spread charged.""",
        "formula": 'p(Q)=p_0+\\lambda Q,\\qquad N\\,(\\text{fix}-p_0)=N\\,(\\text{fix}-\\bar p)+N\\,(\\bar p-p_0)',
        "language": 'python',
        "code": r"""# Client buys USD 200 million at the fix. Linear permanent impact:
# 8 rupiah per USD 100 million; 5 slices of USD 40 million; each slice
# fills at the price after its own impact.
p0 = 16000.0
n = 200000000.0
lam = 8.0 / 100000000.0
slices = 5
q = n / slices

total = 0.0
price = p0
for k in range(slices):
    price = price + lam * q
    total += price
    print("Slice", k + 1, "fill:", f"{price:.1f}")
avg = total / slices
print("Average fill:", f"{avg:.1f}")
print("Price after all slices:", f"{price:.1f}")

# Step 1: pre-hedge everything, then a one-print fix.
fix_one = price
gain = n * (fix_one - avg)
client = n * (fix_one - p0)
impact = n * (avg - p0)
print("One-print fix:", f"{fix_one:.1f}")
print("Dealer gain, pre-hedge IDR:", f"{gain:.0f}")
print("Client cost over pre-trade, pre-hedge IDR:", f"{client:.0f}")
print("Impact component IDR:", f"{impact:.0f}")
print("Check, impact plus gain IDR:", f"{impact + gain:.0f}")

# Step 3: trade evenly inside a window that averages the prints.
fix_avg = avg
print("Window-average fix:", f"{fix_avg:.1f}")
print("Dealer gain, in-window IDR:", f"{n * (fix_avg - avg):.0f}")
print("Client cost over pre-trade, in-window IDR:", f"{n * (fix_avg - p0):.0f}")

# Step 4: the whole order in one print.
single = p0 + lam * n
print("Single-print fill and fix:", f"{single:.1f}")
print("Client cost over pre-trade, single print IDR:", f"{n * (single - p0):.0f}")

# Step 5: what a regression on the trade log recovers.
sxy = 0.0
sxx = 0.0
prev = p0
for k in range(slices):
    now = p0 + lam * q * (k + 1)
    sxy += (q / 100000000.0) * (now - prev)
    sxx += (q / 100000000.0) * (q / 100000000.0)
    prev = now
print("Estimated impact per USD 100 million:", f"{sxy / sxx:.1f}")""",
        "expected": None,
        "task": "A fictional dealer receives net client fix orders to buy USD 300 million of USD/IDR at the fix. The pre-trade price is 16,000 and impact is linear and permanent at 6 rupiah per USD 100 million; the dealer trades in 5 equal slices that fill at the price after their own impact. (1) Compute the slice prices, the dealer's average cost and the one-print fix if the dealer pre-hedges everything, with the dealer's gain and the clients' cost over 16,000 split into impact and dealer gain. (2) Recompute the fix, the dealer's gain and the clients' cost if the dealer trades evenly inside a window whose fix is the average of its prints. (3) The dealer instead charges an explicit fee of 2 rupiah per dollar and trades inside the averaging window; compute the clients' total cost over 16,000 and compare it with (1). Explain which of the FSB's recommendations each design reflects.",
        "solution": "(1) Each slice of USD 60 million moves the price 3.6 rupiah, so the fills are 16,003.6, 16,007.2, 16,010.8, 16,014.4 and 16,018.0; the average is 16,010.8 and the one-print fix after pre-hedging is 16,018.0. The dealer gains 300,000,000 × (16,018.0 − 16,010.8) = IDR 2,160,000,000. The clients pay 300,000,000 × 18 = IDR 5,400,000,000 over 16,000, of which IDR 3,240,000,000 is impact and IDR 2,160,000,000 the dealer's gain. (2) With an averaging window the fix is 16,010.8, the dealer's gain is zero, and the clients pay IDR 3,240,000,000, the impact alone. (3) With a 2-rupiah fee the clients pay 3,240,000,000 + 300,000,000 × 2 = IDR 3,840,000,000, IDR 1,560,000,000 less than in (1), and the dealer earns IDR 600,000,000 as a disclosed fee rather than through the fix. The averaging window reflects the recommendation to widen the fixing window, and the fee reflects the recommendation that fixing trades be priced transparently and consistently with the risk borne; neither changes the impact itself, which the clients' own demand creates.",
        "questions": [
            ('A dealer buys USD 150 million in three equal slices before a one-print fix. The pre-trade price is 15,000, impact is linear and permanent at 10 rupiah per USD 100 million, and each slice fills at the price after its own impact. The dealer then sells USD 150 million to its client at the fix. What does the dealer gain?', 'IDR 750 million', 'IDR 2,250 million', 'IDR 1,500 million', "Each USD 50 million slice moves the price 5 rupiah, so the fills are 15,005, 15,010 and 15,015, an average of 15,010, and the fix is 15,015. The dealer gains 150,000,000 × (15,015 − 15,010) = IDR 750 million. IDR 2,250 million is the client's whole cost over 15,000, which also includes the impact; IDR 1,500 million is the impact alone, 150,000,000 × (15,010 − 15,000)."),
            ("What did the Financial Stability Board's 2014 report recommend for the WM/Reuters fixing window?", 'Widen it from its width of one minute', 'Replace it with central-bank reference rates', 'Close it to dealers holding client fix orders', 'The report recommended widening the window from one minute, noting a median market suggestion of five minutes for the major currencies. It asked central banks that publish reference rates to set their own procedures with the IOSCO principles in mind, not to replace the fix, and it asked for transparent pricing and separate handling of fix orders rather than barring dealers who hold them.'),
            ("A client buys USD 400 million at a fix of 16,020. The pre-trade price was 16,000, and the dealer pre-hedged at an average price of 16,012. How much of the client's extra cost over the pre-trade price is the dealer's gain?", 'IDR 3.2 billion', 'IDR 4.8 billion', 'IDR 8.0 billion', "The client pays 400,000,000 × (16,020 − 16,000) = IDR 8.0 billion over the pre-trade price. The dealer's gain is 400,000,000 × (16,020 − 16,012) = IDR 3.2 billion, and the remaining IDR 4.8 billion, 400,000,000 × (16,012 − 16,000), is the impact of the dealer's buying. IDR 4.8 billion mistakes the impact for the gain, and IDR 8.0 billion is the client's whole extra cost, impact included."),
            ("Why can a price-impact model fitted to fix-window trades not settle whether a dealer's early buying was manipulation?", 'Risk management and intent to move the rate leave the same price path', 'With only five slices, the impact estimate is too noisy to rely on', 'An averaging fix means pre-window trades cannot change its level', "Pre-hedging for risk reasons and buying early to lift the fix produce identical trades, prices, impact estimates and profits, so intent cannot be read from the price series. The case's fit is exact, so noise is not the obstacle, and with permanent impact, buying before the window raises the level that any fix, averaging or not, then measures."),
        ],
        "references": [
            ('Financial Stability Board 2014 · Foreign exchange benchmarks: final report', 'https://www.fsb.org/uploads/r_140930.pdf'),
            ('U.S. CFTC 2014 · Release 7056-14 on foreign-exchange benchmark manipulation attempts', 'https://www.cftc.gov/PressRoom/PressReleases/7056-14'),
            ('U.S. CFTC 2014 · Order against UBS AG on foreign-exchange benchmarks (filed 11 November 2014)', 'https://www.cftc.gov/sites/default/files/idc/groups/public/@lrenforcementactions/documents/legalpleading/enfubsorder111114.pdf'),
            ('Financial Conduct Authority 2014 · FCA fines five banks GBP 1.1 billion for FX failings (press release, 12 November 2014)', 'https://www.fca.org.uk/news/press-releases/fca-fines-five-banks-billion-fx-failings-and-announces-industry-wide-remediation-programme'),
        ],
        "terms": [
            ('Fixing', 'A published reference exchange rate computed from trades or quotes in a short window, used to value portfolios and to settle orders placed at the fix.'),
            ('Pre-hedging', "A dealer's trading ahead of a client's execution time to manage the risk of an order it has agreed to fill; its effect on the price can benefit the dealer at the client's expense."),
            ('Order flow', 'Signed trading volume, buyer-initiated minus seller-initiated; because it conveys information, it helps explain exchange-rate changes.'),
        ],
    },
    {
        "id": '40.7',
        "part": 2,
        "title": 'Currency hedging for international portfolios: hedge ratios, carry and cash',
        "objective": "Derive the minimum-variance currency hedge ratio for a foreign asset, compute hedged volatility and the forward premium a hedge locks in, test the ratio's sensitivity to correlation, and size the cash a hedge can demand under a currency shock.",
        "principle": r"""Lesson 31.4 built minimum-variance portfolios across assets. A foreign holding adds a second, separable decision: how much of its currency exposure to keep. Lesson 40.1 supplied the instrument, the outright forward, and Lesson 40.3 warned that the interest differential a forward locks in is not a forecast.

**The hedged return.** A rupiah-based investor holds a dollar asset with local return $r_A$, while USD/IDR returns $r_S$. Unhedged, the rupiah return is $(1+r_A)(1+r_S)-1\approx r_A+r_S$. Selling forward a fraction $h$ of the position's dollar value at the one-year forward $F$ adds $h\,(F-S_T)/S_0=h\,(f_p-r_S)$, where $f_p=F/S_0-1$ is the forward premium. To first order,
$$R(h)\approx r_A+(1-h)\,r_S+h\,f_p .$$
The forward premium is known at inception, so it adds to the mean but not to the variance. By covered parity (Lesson 40.2), $f_p=(1+r_{\text{IDR}}\tau)/(1+r_{\text{USD}}\tau)-1$, the interest differential.

**The minimum-variance ratio.** With volatilities $\sigma_A$ and $\sigma_S$ and correlation $\rho$ between asset and currency returns,
$$\sigma^2(h)=\sigma_A^2+(1-h)^2\sigma_S^2+2(1-h)\rho\,\sigma_A\sigma_S .$$
Setting the derivative to zero, $-2(1-h)\sigma_S^2-2\rho\sigma_A\sigma_S=0$, gives
$$h^*=1+\rho\,\frac{\sigma_A}{\sigma_S}.$$
With $\rho=0$ the full hedge minimises variance. With $\rho<0$ the currency rises when the asset falls, so keeping some of it diversifies and $h^*<1$; with $\rho>0$ the ratio exceeds one, an over-hedge that sells more dollars than the position holds. Equivalently, $(1-h^*)$ is minus the regression slope of the asset return on the currency return, so the ratio can be estimated as $\hat h=1+\operatorname{cov}(r_A,r_S)/\operatorname{var}(r_S)$.

**The "free lunch" and its limits.** Perold and Schulman (1988) argued that if currencies have zero expected return over the long run, hedging removes their risk at no cost in expected return, which makes the full hedge a natural neutral benchmark. The argument has two weak points. First, removing a currency's risk does not always reduce the portfolio's: when a currency moves against the asset, keeping it lowers volatility. Campbell, Serfaty-de Medeiros and Viceira (2010) find that over 1975–2005 the US dollar, the euro and the Swiss franc moved against world equity markets (the dollar particularly against the Canadian dollar, the franc particularly in the second half of the period), so an equity investor minimising risk would hold long positions in them even though they paid little on average. A currency that hedges the asset is worth keeping. Second, the forward premium the hedge earns is not free income. Under uncovered parity, the dollar is expected to appreciate against the rupiah by about the same premium, so expected returns do not depend on $h$; the forward premium puzzle of Lesson 40.3 says the offset is unreliable, not that the premium is a gift.

**Cash and margin.** A hedge's gains and losses settle in cash at each roll, or daily under a collateral agreement, while the offsetting change in the asset's rupiah value is unrealised. A currency shock that raises the asset's rupiah value can still drain cash. The hedge ratio is therefore also a liquidity decision.

**Evidence.** The minimum-variance algebra is a theoretical model, and the volatilities, correlations, rates and positions are synthetic; the findings attributed to Perold and Schulman and to Campbell, Serfaty-de Medeiros and Viceira describe their own arguments and historical samples.""",
        "case": r"""A Cedar fund, based in rupiah, holds USD 10 million of a fictional US equity portfolio, worth IDR 160 billion at spot 16,000. The desk assumes annual volatilities of $\sigma_A=16\%$ for the equities and $\sigma_S=8\%$ for USD/IDR, with correlation $\rho=-0.3$: the dollar tends to rise against the rupiah when US equities fall. One-year (360-day) rates are 6% for rupiah and 4% for dollars, simple ACT/360, so $\tau=1$.

**Step 1: the minimum-variance ratio.**
$$h^*=1+(-0.3)\times\frac{0.16}{0.08}=0.4 .$$
The minimum-variance hedge sells forward 40% of the position, USD 4 million, and keeps 60% of the dollar exposure.

**Step 2: what hedging does to volatility.**
- Unhedged ($h=0$): $\sqrt{0.0256+0.0064-0.00768}=15.59\%$.
- At $h^*=0.4$: 15.26%.
- Fully hedged ($h=1$): 16.00%, the equities alone.

Along the grid, the volatility is 15.35% at both $h=0.2$ and $h=0.6$, and 15.59% at $h=0.8$, because the variance is a parabola in $h$ with its minimum at 0.4, so volatility changes little near the optimum. The full hedge is the riskiest of these choices, because it throws away a currency that diversifies the equities.

**Step 3: the forward premium.** The one-year forward is 16,000 × 1.06/1.04 = 16,307.69, so selling dollars forward locks in a premium of 1.92% a year on the hedged amount, or 0.77% of the portfolio at $h=0.4$. Under uncovered parity the dollar's expected appreciation, also 1.92%, offsets it, and the expected return is the same for every $h$.

**Step 4: the cash the hedge can demand.** The hedge is USD 4 million sold forward. If USD/IDR jumps 1,500 rupiah, with spot and forward moving together, the forward's mark-to-market loss is 4,000,000 × 1,500 = IDR 6,000,000,000, ignoring discounting. Under a collateral agreement that sum is paid in cash now. The equities' rupiah value has risen by IDR 15,000,000,000 on the same move, but that gain is unrealised.""",
        "workflow": r"""**Tools.** Estimate the ratio from returns with numpy or pandas, and look at how much it moves across estimation windows. The recipe below simulates 20 years of monthly returns from the case's assumptions, with a true ratio of 0.4, and compares the full-sample estimate with rolling 36-month estimates:

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
months = 240
cov = np.array([[0.16**2, -0.3 * 0.16 * 0.08], [-0.3 * 0.16 * 0.08, 0.08**2]]) / 12
r = pd.DataFrame(rng.multivariate_normal([0.0, 0.0], cov, size=months), columns=["asset", "fx"])
h_full = 1 + r["asset"].cov(r["fx"]) / r["fx"].var()
h_roll = 1 + r["asset"].rolling(36).cov(r["fx"]) / r["fx"].rolling(36).var()
print(round(h_full, 2), round(h_roll.min(), 2), round(h_roll.max(), 2))   # 0.31 0.02 0.7
```

Even with a stable true correlation, three-year windows produce ratios from 0.02 to 0.70. For several currencies and assets, the same algebra becomes a regression of portfolio returns on currency returns, or a constrained minimum-variance problem in cvxpy with the hedge positions as variables (Lesson 31.4).

**Diagnostics.**
- Report the hedge ratio with its estimation window, frequency and confidence band, and recompute it on stressed sub-periods.
- Check the sign of the correlation in the months that matter most, the large equity drawdowns.
- Price the hedge at the market forward, including the basis of Lesson 40.2, not at a parity forward built from deposit rates.
- Stress the cash the hedge consumes and compare it with available liquidity before choosing $h$.

**When the model fails.** The ratio is only as good as the correlation behind it. If $\rho$ turns from −0.3 to +0.3, the minimum-variance ratio becomes 1 + 0.3 × 2 = 1.6; capped at a full hedge, the best available choice is $h=1$ with 16.00% volatility. A fund still holding $h=0.4$ now runs 18.03%, about two points above the full hedge, and an unhedged one 19.92%. The ratio chosen to minimise risk is now far from the minimum, and the change cannot be seen in a calm estimation window. The second failure is liquidity. On Step 4's shock the 40% hedge calls for IDR 6,000,000,000 of cash at once, against an equity gain that is only on paper; a fund that must sell assets to meet the call may do so in a falling market. Hedge policy needs both a correlation stress test and a cash plan.

**What to report.** Report the base currency, the hedge instrument and tenor, the hedge ratio with its estimation window and its value under a reversed correlation, volatility unhedged, hedged and at the chosen ratio, the forward premium locked in and its uncovered-parity offset, and the cash required under a stated currency shock.""",
        "formula": 'R(h)\\approx r_A+(1-h)\\,r_S+h\\,f_p,\\qquad \\sigma^2(h)=\\sigma_A^2+(1-h)^2\\sigma_S^2+2(1-h)\\rho\\,\\sigma_A\\sigma_S,\\qquad h^*=1+\\rho\\,\\frac{\\sigma_A}{\\sigma_S}',
        "language": 'python',
        "code": r"""from math import sqrt

sa = 0.16
ss = 0.08
rho = -0.3

def vol(h, r):
    return sqrt(sa * sa + (1 - h) * (1 - h) * ss * ss + 2 * (1 - h) * r * sa * ss)

h_star = 1 + rho * sa / ss
print("Minimum-variance hedge ratio:", f"{h_star:.2f}")
print("Volatility unhedged percent:", f"{vol(0.0, rho) * 100:.2f}")
print("Volatility at h* percent:", f"{vol(h_star, rho) * 100:.2f}")
print("Volatility fully hedged percent:", f"{vol(1.0, rho) * 100:.2f}")
for h in [0.2, 0.6, 0.8]:
    print("Volatility at h =", h, "percent:", f"{vol(h, rho) * 100:.2f}")

# One-year (360-day) forward, simple ACT/360 rates, tau = 1.
spot = 16000.0
fwd = spot * (1 + 0.06) / (1 + 0.04)
fp = fwd / spot - 1
print("One-year forward:", f"{fwd:.2f}")
print("Forward premium percent:", f"{fp * 100:.2f}")
print("Premium on the portfolio at h* percent:", f"{h_star * fp * 100:.2f}")

# Cash demanded by the hedge on a 1500-rupiah jump.
position = 10000000.0
hedged = h_star * position
print("Dollars sold forward:", f"{hedged:.0f}")
print("Hedge cash call IDR:", f"{hedged * 1500:.0f}")
print("Unrealised equity gain IDR:", f"{position * 1500:.0f}")

# Failure: the correlation turns positive.
rho2 = 0.3
print("Hedge ratio if rho = +0.3:", f"{1 + rho2 * sa / ss:.2f}")
print("Volatility at h = 0.4 if rho = +0.3 percent:", f"{vol(0.4, rho2) * 100:.2f}")
print("Volatility unhedged if rho = +0.3 percent:", f"{vol(0.0, rho2) * 100:.2f}")
print("Volatility fully hedged if rho = +0.3 percent:", f"{vol(1.0, rho2) * 100:.2f}")""",
        "expected": None,
        "task": "A fictional rupiah-based pension fund holds USD 25 million of US bonds, with spot at 16,000. Assume bond volatility of 6%, USD/IDR volatility of 8% and a correlation of −0.2, and one-year (360-day) rates of 6.5% for rupiah and 4.5% for dollars, simple ACT/360. (1) Compute the minimum-variance hedge ratio and the volatility unhedged, at that ratio and fully hedged. (2) Compute the one-year forward, the forward premium and what it adds at the chosen ratio. (3) Compute the cash call on the hedge if USD/IDR jumps 2,000 rupiah. (4) Recompute the ratio and the volatility at your chosen ratio if the correlation turns to +0.2. Explain why a bond fund's ratio sits much closer to one than the equity fund's in the lesson.",
        "solution": "(1) h* = 1 + (−0.2)(0.06/0.08) = 0.85. Volatility unhedged: sqrt(0.0036 + 0.0064 − 0.00192) = 8.99%; at h* = 0.85: sqrt(0.0036 + 0.000144 − 0.000288) = 5.88%; fully hedged: 6.00%. (2) F = 16,000 × 1.065/1.045 = 16,306.22; the forward premium is 1.91% a year, adding 1.63% of the portfolio at h = 0.85. Under uncovered parity the dollar's expected appreciation offsets it. (3) The fund has sold 0.85 × 25,000,000 = USD 21,250,000 forward, so a 2,000-rupiah jump calls for 21,250,000 × 2,000 = IDR 42,500,000,000 of cash, against an unrealised bond gain of IDR 50,000,000,000. (4) With rho = +0.2, h* = 1.15, capped at 1 for a fund that may not over-hedge; keeping h = 0.85 gives sqrt(0.0036 + 0.000144 + 0.000288) = 6.35% against 6.00% fully hedged. The bond fund's asset volatility is small relative to the currency's, so rho × sigma_A/sigma_S is small and the ratio stays near one: the currency would dominate an unhedged bond portfolio's risk, while equity risk is large enough for the currency's diversification to matter.",
        "questions": [
            ('A foreign asset has 12% volatility, its currency 10%, and their correlation is −0.25. What is the minimum-variance hedge ratio?', '0.70', '0.79', '0.30', 'h* = 1 + rho × sigma_A/sigma_S = 1 + (−0.25)(12/10) = 1 − 0.30 = 0.70. The figure 0.79 inverts the volatility ratio, 1 − 0.25 × 10/12. The figure 0.30 is the unhedged fraction, 1 − h*, mistaken for the hedge ratio.'),
            ("A rupiah investor hedges half of a dollar portfolio with a one-year (360-day) forward. Rupiah and dollar rates are 7% and 5%, simple ACT/360. What forward premium does the hedge add to the portfolio's return?", '0.95% a year', '1.00% a year', '1.90% a year', 'The forward premium is 1.07/1.05 − 1 = 1.905% on the hedged amount, and half the portfolio is hedged, so it adds 0.5 × 1.905% = 0.95%. The figure 1.00% is the shortcut 0.5 × (7% − 5%), which ignores the divisor 1.05. The figure 1.90% applies the premium to the whole portfolio as if it were fully hedged.'),
            ("A foreign asset has 20% volatility, its currency 10%, and their correlation is +0.2. What is the portfolio's volatility with half the currency hedged?", '21.56%', '20.62%', '22.14%', 'sigma^2 = 0.04 + (0.5)^2 × 0.01 + 2 × 0.5 × 0.2 × 0.20 × 0.10 = 0.04 + 0.0025 + 0.004 = 0.0465, so sigma = 21.56%. The figure 20.62% drops the covariance term, sqrt(0.0425). The figure 22.14% uses (1 − h) instead of (1 − h)^2 for the currency variance, sqrt(0.049).'),
            ('A fund has sold USD 25 million forward to hedge part of a USD 40 million portfolio, under a collateral agreement with daily variation margin. USD/IDR jumps 800 rupiah. What cash does the hedge demand?', 'IDR 20 billion, paid now', 'IDR 32 billion, paid now', 'None, as the assets gain more', "The forward position loses 25,000,000 × 800 = IDR 20 billion, which daily margin collects in cash. IDR 32 billion applies the move to the whole portfolio, USD 40 million, rather than to the hedge. The portfolio's IDR 32 billion gain in rupiah value is unrealised, so it offsets the loss in value but supplies no cash to meet the call."),
        ],
        "references": [
            ('Perold and Schulman 1988 · The free lunch in currency hedging: implications for investment policy and performance standards (Financial Analysts Journal)', 'https://doi.org/10.2469/faj.v44.n3.45'),
            ('Campbell, Serfaty-de Medeiros and Viceira 2010 · Global currency hedging (Journal of Finance)', 'https://doi.org/10.1111/j.1540-6261.2009.01524.x'),
        ],
        "terms": [
            ('Hedge ratio', "The fraction of a foreign position's currency exposure that is sold forward or otherwise hedged; zero is unhedged and one is fully hedged."),
            ('Minimum-variance hedge ratio', 'The hedge ratio that minimises the variance of the home-currency return, equal to one plus the correlation times the ratio of asset to currency volatility.'),
            ('Variation margin', "Cash or collateral exchanged, often daily, to settle the change in a derivative's market value, so that losses on a hedge must be funded as they occur."),
        ],
    },
    {
        "id": '40.8',
        "part": 2,
        "title": 'Emerging-market currency risk: the trilemma, speculative attacks and pegs',
        "objective": 'State the trilemma and its global-financial-cycle critique, derive the timing of a speculative attack in the linear Flood–Garber model, and show why volatility measured under a peg understates devaluation risk.',
        "principle": r"""Lesson 40.5 noted that Garman–Kohlhagen has no jumps, and Lesson 3.37 modelled regime switches. Emerging-market currencies are where both matter: many are managed or pegged, their exchange rates move little for long stretches, and then they can move a great deal at once.

**The trilemma and its critique.** A country cannot at the same time fix its exchange rate, allow free capital movement and run an independent monetary policy; it can choose at most two. Rey (2015) argues that this understates the constraint. Capital flows, credit growth and asset prices move together across countries in a global financial cycle, which co-moves with the VIX measure of market volatility and of which monetary policy in the centre country is one of the determinants. Even a floating exchange rate therefore does not fully insulate domestic financial conditions. In her reading the choice becomes a dilemma: monetary independence requires some management of the capital account, whatever the exchange-rate regime.

**Fear of floating.** Calvo and Reinhart (2002) find that many countries that describe their regimes as floating in fact limit exchange-rate movements, using reserves and interest rates. Their exchange rates are less volatile, and their reserves and interest rates more volatile, than those of genuine floaters. The regime that a central bank announces is not always the regime that its exchange rate follows.

**A first-generation speculative attack.** Krugman (1979) modelled a peg that fails because the central bank keeps creating domestic credit while defending the rate with a finite stock of reserves. Flood and Garber (1984) gave a linear version with a closed-form collapse date. Its assumptions:
- real money demand is linear in the interest rate, $M_t/P_t=a_0-a_1 i_t$, in levels;
- money is domestic credit plus reserves, $M_t=D_t+R_t$, and credit grows by a constant amount, $\dot D_t=\mu$;
- purchasing power parity holds with a foreign price level of one, $P_t=S_t$, and uncovered parity with a foreign interest rate of zero, $i_t=\dot S_t/S_t$;
- everyone has perfect foresight.

Substituting gives $M_t=a_0S_t-a_1\dot S_t$, which is linear in $S$. Under the peg $\bar S$, $\dot S=0$, so the money stock is fixed at $a_0\bar S$ and every unit of new credit drains a unit of reserves. Now define the **shadow exchange rate** $\tilde S_t$, the floating rate that would prevail if reserves were already gone and $M_t=D_t$. Trying $\tilde S_t=\lambda_0+\lambda_1D_t$ in $D_t=a_0\tilde S_t-a_1\dot{\tilde S}_t$ gives
$$\tilde S_t=\frac{D_t}{a_0}+\frac{a_1\mu}{a_0^2}.$$
Speculators attack when the shadow rate reaches the peg. Earlier, buying the remaining reserves at $\bar S$ would leave them holding foreign currency worth less after the collapse; later, the rate would jump at the collapse and offer a sure profit, which competition removes. Setting $\tilde S_T=\bar S$ and writing $R_0=a_0\bar S-D_0$ for the initial reserves gives
$$T=\frac{R_0}{\mu}-\alpha,\qquad R_T=\alpha\,\mu,\qquad \alpha=\frac{a_1}{a_0}.$$
Here $R_0$ and $\mu$ are in money units at the peg, and $\alpha=a_1/a_0$, the semi-elasticity of money demand with respect to the interest rate at $i=0$, is measured in time units. The peg ends $\alpha$ periods before reserves would have run out on their own, in a final attack that takes the remaining $\alpha\mu$. At that moment the interest rate jumps from zero to the shadow depreciation rate, money demand falls by exactly $\alpha\mu$, and the exchange rate starts to depreciate along the shadow path. Under perfect foresight the exchange rate itself does not jump at $T$.

**Why pegs are fragile.** [Obstfeld and Rogoff (1995)](https://doi.org/10.1257/jep.9.4.73) argue that, with high capital mobility, pegs are hard to sustain and few countries have held one for long. Their reason differs from reserve exhaustion: the monetary authorities of industrial countries have ample resources to defend a parity against almost any private attack, but the defence, for example through very high interest rates, can conflict with every other policy goal, which makes the commitment hard to keep. Later models, not covered here, add self-fulfilling runs, in which expectations alone can end a peg that fundamentals could support.

**Evidence.** The attack-time result is a theoretical model and the Sarin dinar, its reserves and its volatilities are synthetic; the trilemma critique and fear of floating are historical findings of the studies cited.""",
        "case": r"""The fictional Sarin dinar is pegged to the dollar. Its central bank holds reserves equivalent to USD 30 billion, and domestic credit grows so that reserves fall by USD 1 billion a month; amounts are in dollar-equivalent money units at the peg. Money demand gives $\alpha=6$ months.

**Step 1: the naive date.** Reserves divided by the monthly drain give 30 months: a desk that reads only the reserve figure expects the peg to last two and a half years.

**Step 2: the attack date.** The Flood–Garber model moves the date forward:
$$T=\frac{30}{1}-6=24\text{ months},$$
and the final attack takes the last $\alpha\mu=6\times1=$ USD 6 billion of reserves in one go. Reserves never fall gradually to zero.

**Step 3: what happens at the collapse.** Normalise the peg to $\bar S=1$ and suppose the money stock at the peg is the equivalent of USD 100 billion, so $a_0=100$, $a_1=600$ and initial credit is 70. At month 24 credit is 94 and the shadow rate is 94/100 + 600 × 1/10,000 = 1.00, exactly the peg. The interest rate jumps by $\mu/(a_0\bar S)=1$ point a month, 12 points a year, which cuts money demand by $a_1\times0.01=6$, the size of the attack. Six months later credit is 100 and the dinar trades at 1.06 per peg unit: a steady depreciation of 1% of the peg rate a month, with no jump.

**Step 4: sensitivity.** If credit growth doubles to USD 2 billion a month, the attack comes at 30/2 − 6 = 9 months and takes USD 12 billion. The reserve cover, 15 months, overstates the time left by 6 months. The run-up to an attack is set by the flow of credit, not only by the stock of reserves.

**Step 5: risk measured during the peg.** While the peg holds, the dinar's daily volatility against the dollar is 0.1%. A normal 99% one-day value at risk is 2.326 × 0.1% = 0.23%, or USD 116,317 on dinar assets worth USD 50 million. Consider now a stress scenario outside the model: an unannounced 20% devaluation, meaning the dinar price of a dollar rises by 20%. That is 200 of the peg's daily standard deviations. A 20% rise in dinars per dollar cuts the dinar's dollar value by 1 − 1/1.2 = 16.67%, a loss of USD 8,333,333 on the same assets, 71.6 times the value at risk.""",
        "workflow": r"""**Tools.** A Markov-switching model (Lesson 3.37) separates a calm managed regime from a volatile one, and extreme-value methods (Lesson 3.40) put weight on the tail. The recipe below (statsmodels 0.15) simulates 500 days of peg-like returns followed by 250 floating days and recovers both regimes:

```python
import numpy as np
import statsmodels.api as sm

rng = np.random.default_rng(8)
calm = rng.normal(0.0, 0.001, 500)          # daily returns while the peg holds
floating = rng.normal(0.0, 0.008, 250)      # after the regime change
r = np.concatenate([calm, floating]) * 100  # percent
fit = sm.tsa.MarkovRegression(r, k_regimes=2, trend="c", switching_variance=True).fit()
print(np.round(np.sqrt(fit.params[-2:]), 3))          # [0.101 0.82 ] daily volatility by regime, percent
print(int((fit.smoothed_marginal_probabilities[:, 1] > 0.5).argmax()))   # 500, first volatile day
```

The model finds the break only after it has happened; fitted to the first 500 days alone it would see one calm regime. Regime labels are arbitrary, so check which regime is the volatile one before reading the output.

**Diagnostics.**
- Track the drain on reserves against their stock, and read the reserve cover in months as an upper bound on time left within the model, not an estimate of it; controls or outside support can extend a real peg.
- Compare de jure and de facto regimes: an announced float with low exchange-rate volatility and volatile reserves is a managed rate.
- Compare offshore NDF-implied yields with onshore rates (Lesson 40.1); a widening gap can signal expected devaluation or convertibility stress that the spot rate hides.
- Report value at risk with a separate devaluation scenario, stated with its quote direction.

**When the model fails.** Two failures sit in this lesson. The first is a risk model fitted to the peg. A desk that sizes dinar positions on the 0.1% daily volatility reports a 99% value at risk of 0.23%, USD 116,317 on USD 50 million, and a 20% devaluation is a 200-standard-deviation event under that model. The scenario's loss of USD 8,333,333 is 71.6 times the reported risk; the sample contains no information about the jump because the peg suppressed it. The second failure is the attack model itself. It produces one deterministic date, assumes perfect foresight and linear money demand, and has no room for self-fulfilling runs, capital controls or official support. Nothing in it lets expectations alone trigger an attack while reserves are ample, or lets controls and outside support extend a peg when they are thin. Use it to understand why attacks come early and suddenly, not to forecast a date.

**What to report.** Report the regime, de jure and de facto; reserves, their drain and the attack date under stated assumptions; peg-period volatility labelled as such; a devaluation scenario with its size, quote direction and loss; and the evidence each figure rests on.""",
        "formula": 'M_t=a_0S_t-a_1\\dot S_t,\\qquad \\tilde S_t=\\frac{D_t}{a_0}+\\frac{a_1\\mu}{a_0^2},\\qquad T=\\frac{R_0}{\\mu}-\\alpha,\\qquad R_T=\\alpha\\mu,\\qquad \\alpha=\\frac{a_1}{a_0}',
        "language": 'python',
        "code": r"""# Fictional Sarin dinar peg. Money units: USD-equivalent billions at the peg.
r0 = 30.0
mu = 1.0
alpha = 6.0
print("Naive exhaustion month:", f"{r0 / mu:.1f}")
t_attack = r0 / mu - alpha
print("Attack month:", f"{t_attack:.1f}")
print("Reserves taken in the final attack:", f"{alpha * mu:.1f}")

# Shadow rate with the peg normalised to 1 and money stock 100 at the peg.
s_bar = 1.0
a0 = 100.0
a1 = alpha * a0
d0 = a0 * s_bar - r0

def shadow(t):
    return (d0 + mu * t) / a0 + a1 * mu / (a0 * a0)

print("Initial credit:", f"{d0:.1f}")
print("Credit at the attack:", f"{d0 + mu * t_attack:.1f}")
print("Shadow rate at the attack:", f"{shadow(t_attack):.4f}")
print("Interest jump per month, points:", f"{mu / (a0 * s_bar) * 100:.2f}")
print("Fall in money demand:", f"{a1 * mu / (a0 * s_bar):.1f}")
print("Rate six months after the attack:", f"{shadow(t_attack + 6):.4f}")

# Sensitivity: credit growth doubles.
mu2 = 2.0
print("Attack month if credit growth doubles:", f"{r0 / mu2 - alpha:.1f}")
print("Final attack if credit growth doubles:", f"{alpha * mu2:.1f}")
print("Reserve cover if credit growth doubles:", f"{r0 / mu2:.1f}")

# Risk measured during the peg versus a 20 percent devaluation scenario.
vol = 0.001
z99 = 2.326348
position = 50000000.0
var99 = z99 * vol
print("99 percent one-day VaR percent:", f"{var99 * 100:.2f}")
print("VaR on USD 50 million:", f"{var99 * position:.0f}")
dev = 0.20
print("Devaluation in daily standard deviations:", f"{dev / vol:.0f}")
loss_frac = 1 - 1 / (1 + dev)
print("Fall in the dinar's dollar value percent:", f"{loss_frac * 100:.2f}")
print("Devaluation loss USD:", f"{loss_frac * position:.0f}")
print("Loss over VaR:", f"{loss_frac / var99:.1f}")""",
        "expected": None,
        "task": 'A fictional peg has reserves equivalent to USD 45 billion, domestic credit growth that drains USD 1.5 billion a month, and alpha = 4 months. (1) Compute the naive exhaustion date, the Flood–Garber attack date and the size of the final attack. (2) With the peg normalised to 1 and a money stock equivalent to USD 150 billion at the peg, compute the interest-rate jump at the collapse and the exchange rate 12 months after it. (3) Recompute the attack date if credit growth rises to USD 3 billion a month. (4) Daily volatility under the peg is 0.08%; compute the 99% one-day normal VaR on local-currency assets worth USD 80 million, and the loss in a stress scenario where the local-currency price of a dollar rises 25%. Explain why the scenario must be reported separately from the VaR.',
        "solution": "(1) Naive: 45/1.5 = 30 months. Attack: T = 30 − 4 = 26 months, and the final attack takes alpha × mu = 4 × 1.5 = USD 6 billion. (2) With a0 = 150 and a1 = 4 × 150 = 600, the interest rate jumps by mu/(a0 × 1) = 1.5/150 = 1 point a month (12 a year). The shadow rate rises by mu/a0 = 0.01 a month after the collapse, so 12 months later the rate is 1.12 per peg unit. (3) With mu = 3, T = 45/3 − 4 = 11 months and the final attack takes USD 12 billion. (4) VaR = 2.326 × 0.08% = 0.19%, or USD 148,886 on USD 80 million. A 25% rise in the price of a dollar cuts the currency's dollar value by 1 − 1/1.25 = 20%, a loss of USD 16,000,000, about 107 times the VaR; the move is 312.5 daily standard deviations under the peg-period model. The scenario must be reported separately because the VaR's sample comes from the regime the peg imposed, which contains no information about the jump at its end.",
        "questions": [
            ('In the linear Flood–Garber model, a peg is defended with reserves of USD 40 billion that domestic credit growth drains at USD 2 billion a month, and alpha = 4 months. When does the speculative attack occur?', 'Month 16, taking the last USD 8 billion', 'Month 20, when reserves would run out', 'Month 12, taking the last USD 16 billion', 'T = R0/mu − alpha = 40/2 − 4 = 16 months, and the final attack takes alpha × mu = 4 × 2 = USD 8 billion. Month 20 is the naive exhaustion date, which ignores that speculators attack once the shadow rate reaches the peg. Month 12 subtracts alpha × mu, an amount of reserves, as if it were a number of months.'),
            ('The dinar price of one dollar jumps from 4.00 to 5.00, a 25% rise in USD/dinar. By how much does the dollar value of dinar assets fall?', '20.0%', '25.0%', '22.3%', 'Dinar assets worth 1 dinar were worth 1/4.00 = 0.25 dollars and are now worth 1/5.00 = 0.20 dollars, a fall of 1 − 4/5 = 20.0%. The figure 25.0% quotes the move in the other direction, the rise in the price of a dollar. The figure 22.3% is the log change, ln 1.25, not the percentage loss in value.'),
            ("A currency's daily volatility under a managed peg is 0.05%. A fund holds local-currency assets worth USD 100 million. In a stress scenario the local-currency price of a dollar rises 10% overnight. What is the fund's loss in dollars?", 'USD 9.09 million', 'USD 10.00 million', 'USD 0.12 million', "A 10% rise in the price of a dollar cuts the dollar value of local assets by 1 − 1/1.1 = 9.09%, so the loss is USD 9.09 million. USD 10.00 million applies the 10% to the dollar value directly, confusing the quote direction. USD 0.12 million is the normal 99% one-day VaR from the peg's volatility, 2.326 × 0.05% × 100 million, which the scenario exceeds by a factor of 78."),
            ('What does Rey (2015) argue about the trilemma?', 'A global financial cycle limits independence even under a float', 'Floating restores full independence once capital moves freely', 'The global cycle constrains only countries that peg to the dollar', 'Rey argues that capital flows, credit and asset prices move together across countries in a global financial cycle, so even a floating rate does not secure monetary independence, which then needs some management of the capital account. The classic trilemma reading, that floating restores independence under free capital flows, is what she disputes, and her point is precisely that the cycle reaches floaters as well as pegs.'),
        ],
        "references": [
            ('Flood and Garber 1984 · Collapsing exchange-rate regimes: some linear examples (Journal of International Economics)', 'https://doi.org/10.1016/0022-1996(84)90002-3'),
            ('Krugman 1979 · A model of balance-of-payments crises (Journal of Money, Credit and Banking)', 'https://doi.org/10.2307/1991793'),
            ('Calvo and Reinhart 2002 · Fear of floating (Quarterly Journal of Economics)', 'https://doi.org/10.1162/003355302753650274'),
            ('Rey 2015 · Dilemma not trilemma: the global financial cycle and monetary policy independence (NBER Working Paper 21162)', 'https://doi.org/10.3386/w21162'),
        ],
        "terms": [
            ('Speculative attack', "A sudden purchase of a central bank's remaining foreign reserves by investors who expect a fixed exchange rate to collapse, which ends the peg."),
            ('Shadow exchange rate', "The floating exchange rate that would prevail if the central bank's reserves were already exhausted; an attack occurs when it reaches the peg."),
            ('Fear of floating', 'The tendency of countries that announce floating exchange rates to limit currency movements in practice, using reserves and interest rates.'),
        ],
    },
    {
        "id": '40.9',
        "part": 3,
        "title": 'Capstone: an FX hedging and carry research report',
        "objective": 'Produce a reproducible research report that prices currency hedges at market forwards with the basis, chooses and stress-tests a hedge ratio, evaluates a carry overlay with costs, skew and its worst month, sizes the cash a hedge can demand, and labels the evidence behind every number.',
        "principle": r"""This capstone joins the course into one report for a decision-maker who did not build the analysis. Each earlier lesson supplies one section, and each section carries the failure that lesson exposed.

**What the report must contain.**
- **Conventions (Lesson 40.1).** Every rate is stated as BASE/QUOTE with its value dates, day counts and settlement currency. A reader must be able to rebuild every forward from the inputs.
- **Hedge pricing (Lesson 40.2).** Hedges are priced at market forwards. The parity forward from deposit rates is a diagnostic, and the gap between the two is the cross-currency basis, which changes the cost of hedging.
- **Carry (Lesson 40.3).** A carry overlay is judged on its mean, sample volatility, Sharpe ratio, skewness, drawdown and worst month, excluding and including that month, after the cost of rolling.
- **Valuation anchors (Lesson 40.4).** A PPP misalignment can frame a long-horizon view but is not a one-year timing signal.
- **Options and fixings (Lessons 40.5 and 40.6).** If the report uses option hedges, it states delta and premium conventions. If hedges execute at a fix, it states the fix definition and the execution cost.
- **Hedge ratio and cash (Lesson 40.7).** The ratio comes with its estimation window and its value under a reversed correlation, and the report sizes the cash a currency shock would demand.
- **Regime risk (Lesson 40.8).** Any managed or pegged currency in scope gets a devaluation scenario reported separately from value at risk.

**How the pieces interact.** A hedge ratio chosen to minimise variance changes the carry the portfolio earns, because the hedge locks in the forward premium on the hedged fraction. The basis changes that premium. The cash a hedge demands depends on the ratio, not on the asset's offsetting gain. In a risk-off episode the carry overlay loses when the high-rate currency falls, and a hedge that sold dollars against the rupiah demands cash when the dollar rises. A report that optimises each section separately can miss that its failures arrive in the same month.

**Evidence.** Every number in the worksheet is synthetic, produced by the fixed inputs of Lessons 40.2, 40.3 and 40.7; the learner's own report must label each figure as theoretical, calibrated, synthetic or historical and cite its data.""",
        "case": r"""Cedar's research desk drafts a report for its investment committee on a rupiah fund that holds USD 10 million of US equities and is considering a carry overlay. The worksheet reproduces the report's core figures from the inputs of earlier lessons.

**Step 1: hedge pricing with the basis.** For USD/ORN at spot 1.6160, with 90-day rates of 4.00% for dollars and 0.50% for francs (simple, ACT/360), the parity forward is 1.6020 but the market forward is 1.6010. The basis, added to the franc rate under the Du–Tepper–Verdelhan convention, is −25.00 basis points, and the synthetic dollar rate is 4.2523%. A franc-based client who sells USD 100 million forward receives ORN 100,000 less at maturity than a parity calculation promises. The basis is shown on a freely convertible pair; the fund's own hedge must be priced at the quoted USD/IDR forward, where a gap from parity can also reflect convertibility limits (Lesson 40.1).

**Step 2: the carry overlay.** Over the calm eleven months of Lesson 40.3, borrowing francs to hold Vela dollars shows a 12.37% annualised mean, 4.45% volatility and a Sharpe ratio of 2.78. Over all twelve months the figures are 2.80%, 10.47% and 0.27, with g1 skewness of −2.21 and a maximum drawdown of 8.54%; the compounded return falls from 11.85% to 2.30%. Charging a roll cost of 3 basis points a month, 0.36% a year, lowers the full-year mean to 2.44% and the Sharpe ratio to 0.23; the calm-window ratio becomes 2.70.

**Step 3: the hedge-ratio grid.** With equity volatility of 16%, USD/IDR volatility of 8% and a correlation of −0.3, volatility across $h=0,0.1,\dots,1$ falls from 15.59% unhedged to a minimum of 15.26% at $h=0.4$ and rises to 16.00% fully hedged. Under a correlation of +0.3 the same grid falls monotonically from 19.92% to 16.00%, so the best capped choice is the full hedge, and $h=0.4$ shows 18.03%.

**Step 4: the cash plan.** At $h=0.4$ the fund has sold USD 4 million forward. A 1,500-rupiah jump in USD/IDR calls for IDR 6,000,000,000 of variation margin; a full hedge would call for IDR 15,000,000,000.

**Step 5: the summary the committee sees.** The report's headline is not the 2.78 calm-window Sharpe ratio or the 15.26% optimal volatility. It is the range: carry Sharpe from 2.78 to 0.27 depending on one month, hedge volatility from 15.26% to 18.03% depending on the sign of one correlation, and a cash call of up to IDR 15 billion that the fund must be able to meet.""",
        "workflow": r"""**Tools.** Build the report on your own computer as a script that regenerates every table from raw inputs. The recipe below (numpy, pandas and scipy) is the core of the carry section: it applies a roll cost, reports the statistics of Lesson 40.3 with and without the worst month, and splits the sample into in-sample and out-of-sample halves. Its returns come from a documented synthetic generator; replace them with data you cite.

```python
import numpy as np
import pandas as pd
from scipy import stats

def report(x, cost=0.0003):
    net = x - cost                                   # monthly roll cost
    wealth = (1 + net).cumprod()
    ex = net.drop(net.idxmin())                      # without the worst month
    return pd.Series({
        "mean": 12 * net.mean(),
        "vol": np.sqrt(12) * net.std(ddof=1),
        "sharpe": np.sqrt(12) * net.mean() / net.std(ddof=1),
        "skew_g1": stats.skew(net),
        "max_dd": (wealth / wealth.cummax() - 1).min(),
        "worst": net.min(),
        "sharpe_ex_worst": np.sqrt(12) * ex.mean() / ex.std(ddof=1),
    })

rng = np.random.default_rng(2026)                    # documented synthetic generator
n = 240
crash = rng.random(n) < 0.02                         # rare crash months
x = pd.Series(0.0046 + rng.normal(0.0, 0.012, n) - np.where(crash, 0.08, 0.0))
print(pd.DataFrame({"in_sample": report(x[: n // 2]), "out_of_sample": report(x[n // 2 :])}).round(3))
# Sharpe 0.506 in sample, 0.937 out of sample; 0.738 and 1.390 without each half's worst month
```

The two halves of one generator differ by a factor of almost two in Sharpe ratio, a reminder that a twenty-year history is a small sample for a strategy whose risk sits in rare months. Use QuantLib's `FxSwapRateHelper` (Lesson 40.2) for the basis, statsmodels for hedge-ratio regressions with stated windows (Lesson 40.7), and keep every random seed and data vintage in the report.

**Diagnostics.**
- Rebuild one forward, one basis figure and one hedge ratio by hand from the report's stated inputs.
- Show every headline statistic excluding and including the worst month, before and after costs.
- Recompute the hedge ratio on a stressed window and under a reversed correlation.
- State the cash available against the largest margin call in the stress table.

**When the model fails.** Each section of this worksheet carries a failure that the committee must see in numbers. The hedge ratio of 0.4 was chosen under a correlation of −0.3, where it gives 15.26% volatility; if the correlation turns to +0.3 the same book runs 18.03%, worse than the 16.00% of a full hedge. The carry overlay's Sharpe ratio of 2.78 rests on eleven calm months; the twelfth month's −8.54% cuts it to 0.27, and costs take it to 0.23. Hedges are mispriced if they are priced at parity: on the convertible USD/ORN pair the parity forward of 1.6020 differs from the market's 1.6010 by the basis, which on USD 100 million is ORN 100,000 that a parity-based hedge budget never receives, and the fund's USD/IDR hedge needs the same check against its own quoted forward. And the 40% hedge that looks prudent can demand IDR 6,000,000,000 of cash in one move. A report that shows only the optimised figures has not described the strategy.

**What to report.** Report the conventions and data sources, the basis and its effect on hedge cost, the hedge ratio with its window and correlation stress, the carry statistics with and without the worst month and costs, the cash plan, a named failure scenario with numbers, and the evidence label for every figure; make no claim that the overlay or the hedge earns money.""",
        "formula": '\\frac{F}{S}=\\frac{1+(r_{\\text{ORN}}+b)\\tau}{1+r_{\\text{USD}}\\tau},\\qquad \\sigma^2(h)=\\sigma_A^2+(1-h)^2\\sigma_S^2+2(1-h)\\rho\\sigma_A\\sigma_S,\\qquad \\text{SR}=\\frac{12\\,\\bar x}{\\sqrt{12}\\,s_x}',
        "language": 'python',
        "code": r"""from math import sqrt

# Section 1: hedge pricing with the basis (Lesson 40.2). USD/ORN, ACT/360.
s = 1.6160
f_mkt = 1.6010
r_usd = 0.04
r_orn = 0.005
tau = 90 / 360
f_cip = s * (1 + r_orn * tau) / (1 + r_usd * tau)
b = ((f_mkt / s) * (1 + r_usd * tau) - 1) / tau - r_orn
syn = ((s / f_mkt) * (1 + r_orn * tau) - 1) / tau
print("CIP forward:", f"{f_cip:.4f}")
print("Implied basis bp:", f"{b * 10000:.2f}")
print("Synthetic dollar rate percent:", f"{syn * 100:.4f}")
print("Parity overstatement on USD 100 million, ORN:", f"{(f_cip - f_mkt) * 100000000:.0f}")

# Section 2: the carry overlay (Lesson 40.3).
fx = [0.012, -0.018, 0.021, 0.006, -0.011, 0.015, 0.019, -0.008, 0.009, 0.014, 0.004, -0.09]
carry = (0.06 - 0.005) / 12
cost = 0.0003

def carry_stats(n):
    total = 0.0
    for i in range(n):
        total += fx[i] + carry
    m = total / n
    ss = 0.0
    s3 = 0.0
    wealth = 1.0
    peak = 1.0
    worst = 0.0
    for i in range(n):
        d = fx[i] + carry - m
        ss += d * d
        s3 += d * d * d
        wealth = wealth * (1 + fx[i] + carry)
        if wealth > peak:
            peak = wealth
        if wealth / peak - 1 < worst:
            worst = wealth / peak - 1
    sd = sqrt(ss / (n - 1))
    m2 = ss / n
    return [m, sd, (s3 / n) / (m2 * sqrt(m2)), wealth - 1, worst]

calm = carry_stats(11)
full = carry_stats(12)
print("Calm annual mean percent:", f"{calm[0] * 1200:.2f}")
print("Calm annual volatility percent:", f"{calm[1] * sqrt(12) * 100:.2f}")
print("Calm Sharpe ratio:", f"{calm[0] * 12 / (calm[1] * sqrt(12)):.2f}")
print("Full annual mean percent:", f"{full[0] * 1200:.2f}")
print("Full annual volatility percent:", f"{full[1] * sqrt(12) * 100:.2f}")
print("Full Sharpe ratio:", f"{full[0] * 12 / (full[1] * sqrt(12)):.2f}")
print("Full skewness g1:", f"{full[2]:.2f}")
print("Full max drawdown percent:", f"{-full[4] * 100:.2f}")
print("Compounded return, calm percent:", f"{calm[3] * 100:.2f}")
print("Compounded return, full percent:", f"{full[3] * 100:.2f}")
print("Crash month return percent:", f"{(fx[11] + carry) * 100:.2f}")
print("Annual roll cost percent:", f"{cost * 1200:.2f}")
print("Full mean after costs percent:", f"{(full[0] - cost) * 1200:.2f}")
print("Full Sharpe after costs:", f"{(full[0] - cost) * 12 / (full[1] * sqrt(12)):.2f}")
print("Calm Sharpe after costs:", f"{(calm[0] - cost) * 12 / (calm[1] * sqrt(12)):.2f}")

# Section 3: hedge-ratio grid (Lesson 40.7).
sa = 0.16
sv = 0.08

def vol(h, r):
    return sqrt(sa * sa + (1 - h) * (1 - h) * sv * sv + 2 * (1 - h) * r * sa * sv)

best_neg = 0.0
best_neg_vol = 1.0
best_pos = 0.0
best_pos_vol = 1.0
for i in range(11):
    h = i / 10
    v1 = vol(h, -0.3)
    v2 = vol(h, 0.3)
    print("h", f"{h:.1f}", "| vol rho -0.3:", f"{v1 * 100:.2f}", "| vol rho +0.3:", f"{v2 * 100:.2f}")
    if v1 < best_neg_vol:
        best_neg_vol = v1
        best_neg = h
    if v2 < best_pos_vol:
        best_pos_vol = v2
        best_pos = h
print("Best grid h, rho -0.3:", f"{best_neg:.1f}")
print("Best grid volatility, rho -0.3 percent:", f"{best_neg_vol * 100:.2f}")
print("Best grid h, rho +0.3:", f"{best_pos:.1f}")
print("Volatility of h = 0.4 if rho = +0.3 percent:", f"{vol(0.4, 0.3) * 100:.2f}")

# Section 4: the cash plan.
position = 10000000.0
print("Cash call at h = 0.4, IDR:", f"{0.4 * position * 1500:.0f}")
print("Cash call at h = 1, IDR:", f"{position * 1500:.0f}")""",
        "expected": None,
        "task": r"""Capstone project brief. Start with the worksheet: change the stressed correlation from +0.3 to +0.1 and the roll cost from 3 to 5 basis points a month. Recompute the best grid hedge ratio under each correlation, the volatility of h = 0.4 under the stressed correlation, and the carry overlay's full-year and calm-window Sharpe ratios after costs, and say how each change moves the recommendation.

Then, on your own computer, write a reproducible FX hedging and carry research report for a home currency and a foreign asset of your choice (for example, a rupiah investor holding US equities). Use data you cite, with dates and vintages, or a documented synthetic generator with its seed. Build hedged and unhedged returns with forwards, measure the cross-currency basis for at least one pair, test a carry rule out of sample with costs, stress a devaluation or a correlation reversal, and write the report for a reader who did not build it. Self-assess it against this rubric; each criterion earns full marks only when its evidence is in your report or its code.

1. **Conventions and data.** Every rate is stated as BASE/QUOTE with value dates, day counts and settlement currency, and every data source is cited with its dates, or the generator is documented with its seed.
2. **Forward and basis arithmetic.** At least one forward, one implied basis and one synthetic rate reproduce by hand from the stated inputs, with the sign convention named.
3. **Hedge ratio.** The ratio is estimated with a stated window and frequency, shown with a confidence band or rolling range, and recomputed under a reversed correlation, with the volatility at each.
4. **Carry results.** Mean, sample volatility, Sharpe ratio, g1 skewness, maximum drawdown and the worst month are reported excluding and including that month, in sample and out of sample.
5. **Costs.** Bid/ask or roll costs are applied to every hedge and carry trade, and their effect on each headline figure is shown.
6. **Liquidity.** The cash or margin a hedge demands under a stated currency shock is computed and compared with available liquidity.
7. **Failure scenario.** At least one named scenario (a correlation reversal, a crash month or a devaluation) is worked with numbers, and its effect on the recommendation is stated.
8. **Evidence and claims.** Every figure is labelled theoretical, calibrated, synthetic or historical, and the report makes no claim that the hedge or the overlay will earn money.""",
        "solution": "Worksheet variant: with the stressed correlation at +0.1 the minimum-variance ratio is 1 + 0.1 × 2 = 1.2, so the best grid choice is still the full hedge at 16.00%, while h = 0.4 shows 17.16% instead of 18.03%; under −0.3 the best grid ratio stays 0.4 at 15.26%. A milder stress narrows the penalty for h = 0.4 but does not change its direction. A roll cost of 5 basis points a month (0.60% a year) lowers the full-year Sharpe ratio to 0.21 and the calm-window ratio to 2.65, so the overlay's case rests even more on the calm months. A full-marks report built on the worksheet's inputs would then include the following. (1) Conventions: USD/ORN as francs per dollar and USD/IDR as rupiah per dollar, simple ACT/360 money-market rates, 90-day and 360-day tenors, synthetic data labelled as such. (2) Basis: parity forward 1.6020 against a market forward of 1.6010, basis −25.00 basis points under the Du–Tepper–Verdelhan sign, synthetic dollar rate 4.2523%, and ORN 100,000 less on a USD 100 million forward sale than parity suggests. (3) Hedge ratio: minimum variance at h = 0.4 with 15.26% volatility under a correlation of −0.3; under +0.3 the best capped choice is h = 1 at 16.00%, while h = 0.4 shows 18.03%, so the recommendation is a range with a correlation trigger, not a point. (4) Carry: 12.37% mean, 4.45% volatility and a Sharpe ratio of 2.78 over eleven calm months against 2.80%, 10.47% and 0.27 over twelve, g1 skewness −2.21, drawdown 8.54%, compounded return 11.85% against 2.30%. (5) Costs: a roll cost of 3 basis points a month lowers the full-year mean to 2.44% and the Sharpe ratio to 0.23, and the calm-window ratio to 2.70. (6) Liquidity: a 1,500-rupiah jump calls for IDR 6,000,000,000 at h = 0.4 and IDR 15,000,000,000 at a full hedge, to be compared with the fund's cash. (7) Failure: the correlation reversal and the crash month, each with the numbers above. (8) Evidence: all worksheet figures are synthetic; a report on real data would label its historical inputs and cite them, and state that none of the results predicts profits.",
        "questions": [
            ('USD/ORN spot is 1.5000 francs per dollar, 90-day rates are 4% for dollars and 1% for francs (simple, ACT/360), and the market forward embeds a basis of −20 basis points (Du–Tepper–Verdelhan convention, added to the franc rate). A client sells USD 50 million forward at the market rate. How do its franc proceeds compare with a parity calculation?', 'ORN 37,129 less than at parity', 'ORN 37,129 more than at parity', 'ORN 37,500 more than at parity', "Parity gives 1.5 × 1.0025/1.01 = 1.488861 and the market gives 1.5 × (1 + 0.008 × 0.25)/1.01 = 1.488119, so the client receives 50,000,000 × 0.00074257 = ORN 37,129 less. A negative basis puts the market forward below parity, so 'more' has the sign wrong. ORN 37,500 is the shortcut 0.002 × 0.25 × 1.5 × 50,000,000, which omits the divisor 1.01, so 'ORN 37,500 more' makes both mistakes."),
            ('An asset has 15% volatility and its currency 10%. A calm three-year window estimates their correlation at −0.2, and a stress test assumes +0.4. What are the minimum-variance hedge ratios?', '0.70 in the calm window, 1.60 under stress', '0.70 in the calm window, 0.40 under stress', '1.30 in the calm window, 0.40 under stress', 'h* = 1 + rho × 1.5: the calm window gives 1 − 0.30 = 0.70 and the stress case 1 + 0.60 = 1.60, an over-hedge that a fund capped at one cannot reach. The value 0.40 under stress subtracts the correlation term instead of adding it, and 1.30 in the calm window makes the same sign error on the negative correlation.'),
            ('A rupiah fund has hedged 60% of a USD 30 million portfolio with forwards under daily variation margin. USD/IDR rises 1,200 rupiah in a day. What cash does the hedge demand?', 'IDR 21.6 billion', 'IDR 36.0 billion', 'IDR 14.4 billion', 'The fund has sold 0.6 × 30,000,000 = USD 18,000,000 forward, which loses 18,000,000 × 1,200 = IDR 21.6 billion, collected as margin. IDR 36.0 billion applies the move to the whole portfolio, and IDR 14.4 billion applies it to the unhedged 40%, whose rupiah gain is unrealised and demands no cash.'),
            ("A capstone report's carry results come from a documented synthetic series. Which sentence belongs in it?", 'The evidence is synthetic, so it shows mechanics, not expected profit', 'The evidence is synthetic, so roll costs and bid–ask can be left out', 'The evidence is synthetic, so its worst month can be dropped as noise', 'A synthetic series can show how statistics, costs and crash months interact, but it carries no information about future returns, so the report labels it and makes no profit claim. Synthetic data do not excuse leaving out costs, which the rubric requires on every trade, and the worst month is the point of the exercise: dropping it turns a full-year Sharpe ratio of 0.27 back into 2.78.'),
        ],
        "references": [
            ('Perold and Schulman 1988 · The free lunch in currency hedging: implications for investment policy and performance standards (Financial Analysts Journal)', 'https://doi.org/10.2469/faj.v44.n3.45'),
            ('Brunnermeier, Nagel and Pedersen 2008 · Carry trades and currency crashes (NBER Macroeconomics Annual)', 'https://doi.org/10.1086/593088'),
            ('Du, Tepper and Verdelhan 2018 · Deviations from covered interest rate parity (Journal of Finance)', 'https://doi.org/10.1111/jofi.12620'),
        ],
        "terms": [
            ('Out-of-sample test', 'An evaluation on data not used to design or tune a rule, which checks whether results survive beyond the sample that suggested them.'),
            ('Stress scenario', 'A specified adverse event, such as a correlation reversal or a devaluation, whose effect is computed directly rather than inferred from a statistical model fitted to normal times.'),
            ('Evidence label', 'A statement of what kind of evidence a figure rests on: a theoretical model, a calibrated model, a synthetic experiment or historical observations.'),
        ],
    },
]

APPLICATIONS = [
    ('40.1', 'bi_rate', 'A Bank Indonesia rate decision changes the rupiah leg of every USD/IDR forward: the forward points are set by the rate differential, so a desk reprices its forwards and swaps when the policy rate moves, even if spot does not.', "Suppose a 25-basis-point decision passes one-for-one to a fictional desk's 90-day rupiah money-market rate, from 6.00% to 6.25%, while the USD rate stays at 4.00% and spot stays at 16,000 (simple rates, ACT/360). Recompute the forward points and the change in the far-leg amount of a USD 10 million sell-buy swap.", "Before the decision the points are 16,000 × (1.015/1.01 − 1) = 79.21. After it they are 16,000 × (1.015625/1.01 − 1) = 89.11, so the forward rises by 9.90 rupiah and the far leg of a USD 10 million swap costs IDR 99,009,901 more: IDR 100,000,000 of extra rupiah interest on IDR 160 billion, less IDR 990,099 because the USD 100,000 of dollar interest is now valued at a higher forward. The limitation: on a real decision day spot, the USD rate and the onshore–offshore gap all move at once, and the decision is a dated observation, not today's rate, so the parity calculation isolates only one channel."),
    ('40.2', 'sofr_transition', 'A basis is a spread between two named rates, so its size depends on which dollar rate is used. With USD LIBOR panels ceased after 30 June 2023, a desk measuring a basis has to say which dollar benchmark sits in the formula.', "Use Cedar's quotes (USD/ORN spot 1.6160, 90-day outright 1.6010, ORN rate 0.50%, simple ACT/360). Compute the implied basis against a fictional compounded SOFR-based rate of 3.90% and against a fictional unsecured term dollar rate of 4.15%, and explain the gap between the two answers.", 'Against 3.90% the basis is [(1.6010/1.6160) × 1.00975 − 1]/0.25 − 0.005 = −34.91 basis points; against 4.15% it is −10.14 basis points. The 24.77-point difference is the 25-point spread between the two dollar rates scaled by F/S = 0.9907: the same market forward reads as a large or a small dislocation depending on the benchmark. The limitation: a compounded overnight rate is known only at the end of the period while the forward is fixed today, so the comparison also mixes timing conventions, and the case anchor documents the benchmark transition, not any basis level.'),
    ('40.3', 'ltcm', "LTCM ran fixed-income relative-value trades rather than a currency carry book, but the President's Working Group report describes the mechanism that also drives carry crashes: high leverage, and positions that looked diversified moving together when liquidity disappeared.", "A fictional fund holds a carry position of ORN 50 million in Vela dollars, funded in francs, with ORN 10 million of equity, and its broker requires margin of 20% of the position's value. In one month the Vela dollar falls 9% and the position earns 0.4583% carry. Compute the loss, the remaining equity, the margin required on the reduced position, and the position the fund must cut to if it cannot add cash.", 'The loss is 50,000,000 × (−0.09 + 0.004583) = ORN 4,270,833, which is 42.7% of equity, leaving ORN 5,729,167. The Vela holding is now worth ORN 45,500,000, so the margin required is ORN 9,100,000 and the call is ORN 3,370,833. Without new cash the fund can carry only 5,729,167/0.20 = ORN 28,645,833, so it must sell Vela dollars worth ORN 16,854,167 into a falling market, adding to the pressure that caused the loss. The limitation: the case documents leverage and counterparty risk at one fixed-income fund, not currency carry, and real margin terms, liquidity and price impact during an unwind are not captured by this one-step calculation.'),
    ('40.4', 'alfred', "Relative PPP runs on inflation data, and some price series are revised: seasonally adjusted indices and national-accounts deflators change in later vintages, and indices are rebased. A PPP backtest that uses today's figures for past dates uses information nobody had, which is the problem ALFRED's vintages are designed to expose.", "A fictional desk sets a PPP benchmark of 12,000 rupiah per dollar and rolls it forward one year with relative PPP, using the inflation rates of the two economies' consumption deflators. The first release put the rupiah deflator's inflation at 3.0%, a later revision at 3.4%, and the dollar deflator's inflation at 2.0% in both vintages. Compute the rolled-forward PPP rate under each vintage and the real exchange rate q against a spot rate of 16,000.", "With the first release the benchmark rolls to 12,000 × 1.030/1.020 = 12,117.65, so q = 16,000/12,117.65 = 1.3204; with the revision it rolls to 12,164.71 and q = 1.3153. The benchmark moves 47.06 rupiah on a data revision alone, and a signal built on the revised series would have been computed from a number unknown at the time. The limitation: ALFRED's vintages are mostly of US series, so a desk may have to build and keep its own rupiah vintage archive, and for absolute PPP the basket mismatch is usually a larger error than the revision."),
    ('40.5', 'vol_feb2018', 'The BIS account of 5 February 2018 shows rebalancing rules that are harmless in quiet markets concentrating buying exactly when volatility jumps. An FX option desk that is short wing volatility faces the same mechanics: when the smile jumps, its delta grows and the hedge must buy into the move.', 'Cedar is short USD 20 million of six-month 25-delta USD calls, struck at 17,106.5 under the spot-delta convention and sold at 11.5% volatility, with spot 16,000, rupiah rate 6% and dollar rate 4% (continuous). With spot unchanged, the call volatility jumps to 16%. Compute the loss and the extra dollars the delta hedge must buy.', 'At 11.5% the call is worth 187.59 rupiah per dollar with spot delta 0.2500; at 16% it is worth 359.29 rupiah with delta 0.3213. The repricing loss is (359.29 − 187.59) × 20,000,000 = IDR 3.434 billion, and the hedge must buy (0.3213 − 0.2500) × 20,000,000 = USD 1.43 million more, at the moment other short-volatility holders want to buy too. The limitation: the BIS case concerns equity-volatility products and VIX futures, not FX options, and a one-volatility reprice ignores how a real smile moves with spot.'),
    ('40.6', 'fx_fixing_2014', "The CFTC's 2014 orders found attempted manipulation of FX benchmark rates, and the FCA fined the same banks for failing to control their spot FX trading. A benchmark that dealers both trade into and guarantee to clients needs controls on information sharing and conflicts, because its price can be moved by the trades it measures.", "A fictional client sells USD 120 million to its dealer at the fix. The pre-trade price is 15,900 and impact is linear and permanent at 10 rupiah per USD 100 million; the dealer lays off the dollars in 4 equal slices that fill at the price after their own impact. Compare the client's shortfall against 15,900 and the dealer's gain when the dealer sells everything before a one-print fix and when it sells evenly inside a four-print averaging window.", "Each USD 30 million slice moves the price down 3 rupiah, so the dealer's sales fill at 15,897, 15,894, 15,891 and 15,888, an average of 15,892.5. Pre-hedged, the one-print fix is 15,888: the client receives 120,000,000 × (15,900 − 15,888) = IDR 1,440,000,000 less than at the pre-trade price, of which IDR 900,000,000 is impact and IDR 540,000,000 is the dealer's gain from buying at the fix below its average sale price. Inside an averaging window the fix is 15,892.5, the client's shortfall is IDR 900,000,000 and the dealer gains nothing. The limitation: the enforcement record concerns attempted manipulation and control failures, which turn on intent and supervision rather than on prices, and the UBS order was settled without admitting or denying the findings; this impact model measures cost, not intent, and its numbers are fictional."),
    ('40.7', 'ldi', 'The Bank of England describes LDI funds forced to sell gilts to meet collateral demands on leveraged hedges in 2022. Currency hedges under collateral agreements carry the same mechanics: a hedge that reduces risk on paper can demand cash at the worst moment.', 'A fictional fund holds USD 50 million of foreign assets, fully hedged with forwards under a collateral agreement with daily variation margin, and keeps IDR 30 billion in cash. USD/IDR rises from 16,000 to 17,600 in a week. Compute the variation margin due and the assets the fund must sell if it keeps the hedge.', 'The hedge loses 50,000,000 × 1,600 = IDR 80 billion, all due as variation margin. With IDR 30 billion of cash the fund must raise IDR 50 billion by selling assets or cutting the hedge, although its foreign assets have gained about IDR 80 billion in rupiah value on the same move. The limitation: the Bank of England case concerns gilts and interest-rate hedges in the United Kingdom, not currency forwards, and this calculation ignores haircuts, market impact and the fall in the prices of the assets being sold, the forced-sale dynamics the Bank of England describes.'),
    ('40.8', 'snb_floor_2015', 'On 15 January 2015 the Swiss National Bank discontinued its minimum exchange rate of CHF 1.20 per euro, which it described as an exceptional and temporary measure. Volatility measured while such a floor holds says little about the day it is removed.', 'A fictional fund holds a position equivalent to EUR 20 million that loses if the franc appreciates against the euro. While a floor holds, the measured daily volatility of the exchange rate is 0.2%. Compute the 99% one-day normal VaR, and the loss in a hypothetical scenario in which the floor is removed and the position loses 12% of its value in one day.', "The VaR is 2.326 × 0.2% × 20,000,000 = EUR 93,054, while the scenario loses 0.12 × 20,000,000 = EUR 2,400,000, about 26 times the VaR and a 60-standard-deviation move under the floor-period model. The limitation: the SNB source documents the decision and its stated reasons, not any market move, so the 12% is purely hypothetical; and the floor limited the franc's appreciation and did not end through reserve exhaustion, so it illustrates only how a managed regime hides risk, not the Krugman or Flood–Garber attack mechanism."),
    ('40.9', 'reporting', 'The GIPS standards emphasise fair representation and full disclosure of performance. A currency report can borrow that discipline: name the benchmark, costs, sample and limitations, so a reader who did not build the strategy sees its weak points as well as its best figures.', "A fictional draft headlines the carry overlay's calm eleven-month Sharpe ratio of 2.78. Rewrite its headline table using the worksheet's figures: the full-year mean, volatility and Sharpe ratio, the same after a 3-basis-point monthly roll cost, the worst month and the maximum drawdown, and add the disclosures the reader needs.", 'The table should show a full-year mean of 2.80%, volatility of 10.47% and a Sharpe ratio of 0.27; after costs 2.44% and 0.23; a worst month of −8.54% and a maximum drawdown of 8.54%; the calm-window 2.78 appears only beside the full-year figures with its window named. Disclosures: synthetic data, a twelve-month sample, the cost assumption and the g1 skewness of −2.21. The limitation: this exercise borrows GIPS principles for clarity, and completing it does not establish GIPS compliance or verification, which apply to firms and their composites, not to a single research report.'),
]
