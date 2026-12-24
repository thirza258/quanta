"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 29.1-29.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_microstructure_execution.py."""

LESSONS = [
    {
        "id": '29.1',
        "part": 1,
        "title": 'Limit order book mechanics: messages, book state and top-of-book statistics',
        "objective": 'Rebuild a two-sided limit order book from add, cancel and execution events, and read its spread, mid, depth, imbalance and microprice instead of the last trade.',
        "principle": r"""Lesson 5.34 matched a marketable buy against one side of a book under price–time priority, and Lesson 4.17 showed how trade prints bounce between bid and ask. This lesson treats the whole two-sided book as the state of the market. It builds that state from the message stream an exchange publishes, then derives the statistics an execution desk reads off it before sending each child order.

**The book as two priority queues.** Following the survey by Gould et al. (2013), a limit order book at time $t$ is the set of all active limit orders, each with a side, a price, a size and an arrival time.
- A **limit order** states the worst price its owner accepts. If no resting order on the other side meets that price, it rests in the book.
- A **market order** states only a size. It executes at once against the best opposite orders, walking to worse prices until it is filled or that side is empty.
- A **marketable limit order** executes like a market order up to its limit. Any remainder rests or is cancelled, depending on its time-in-force.

The bid side is a queue sorted by price descending, then by arrival time. The ask side is sorted by price ascending, then by arrival time. Write $b(t)$ for the highest bid and $a(t)$ for the lowest ask. Matching keeps the invariant $b(t)<a(t)$ on a single venue: an incoming order that would cross the book trades until it no longer does.

**Messages drive the state.** Exchanges publish the book as a stream of events. Nasdaq's TotalView-ITCH 5.0 specification is a well-documented example of a market-by-order feed, with one message per order event:
- **Add Order** ("A", or "F" with a participant attribution) carries a day-unique order reference number, the side, the shares and the display price.
- **Order Executed** ("E") reports shares executed against a resting order at its display price. **Order Executed With Price** ("C") reports an execution at a different price. Several executions on one order are cumulative.
- **Order Cancel** ("X") removes some shares from an order's display size. **Order Delete** ("D") removes the whole order.
- **Order Replace** ("U") removes the remaining shares of an order and puts up a replacement with a new reference number, size and price.
- **Trade** ("P") reports executions of non-displayed orders. It does not change the displayed book.

Timestamps are nanoseconds since midnight. Summing the displayed shares at each price turns the market-by-order view into a market-by-price view, the depth ladder most screens show. That sum throws away the queue order inside each level, which Lesson 29.2 needs back.

**Top-of-book statistics.** Take a best bid $b$ of size $Q_b$ and a best ask $a$ of size $Q_a$.
- The spread is $s=a-b$. Quote it in ticks, or in basis points of the mid $m=(a+b)/2$ as $s/m\times 10^4$.
- Depth at $k$ levels, $D_b^{(k)}$ and $D_a^{(k)}$, sums the displayed size over the best $k$ price levels on each side.
- Imbalance $\rho=(Q_b-Q_a)/(Q_b+Q_a)$ lies between $-1$ and $+1$, and it is positive when the bid is heavier. The same ratio built from $D_b^{(k)}$ and $D_a^{(k)}$ is the $k$-level depth imbalance.
- The microprice weights each side's price by the size on the *opposite* side:
$$p_{\mu}=\frac{a\,Q_b+b\,Q_a}{Q_b+Q_a}=m+\frac{s}{2}\,\rho .$$

The second form shows what the microprice does. It shifts the mid toward the side with less size, by up to half a spread. A thin ask is likely to be used up first, so the next mid change is more likely to be up. The microprice summarizes that pressure as a heuristic. It is not a forecast with proven properties, and its sign can change with the number of levels you weigh.

**Why the last trade is not the state.** A trade print records where the last aggressor met the book: at the ask for a buy, at the bid for a sell. Successive prints bounce across the spread with no change in the book's centre, as Lesson 4.17 showed. Adds and cancels move the quotes with no print at all. A price a desk can act on comes from the current book. The bid and the ask give immediate execution, the mid or the microprice gives a reference, and the depth shows what a given size would cost.

**The CDRX setting.** In this course the Cedar Capital desk trades the fictional IDX-listed stock CDRX. IDX publishes how its JATS system matches regular-market orders: price priority first, then time priority at the same price. Shares trade in round lots of 100. The price fraction, or tick, depends on the price band, from IDR 1 below IDR 200 up to IDR 25 at IDR 5,000 and above, and orders outside the auto-rejection range are rejected on entry. CDRX trades above IDR 5,000, so its tick is IDR 25. An order at a price that is not a multiple of 25, or for a size that is not a whole number of lots, never reaches the book.

**Evidence.** Synthetic experiment: the 12 events and the stress cancellations in the workflow are constructed, so every figure is arithmetic on fictional data. The message types and the tick and lot rules come from the cited Nasdaq and IDX documents, and the microprice is a heuristic, not a tested forecast.""",
        "case": r"""Cedar Capital's desk rebuilds the CDRX book from a fixed list of 12 events, as a replay of the feed would. Prices are in IDR on the IDR 25 tick, and sizes are shares in lots of 100. The worksheet holds the book on a fixed ladder of eight prices from IDR 5,925 to IDR 6,100, with one quantity array per side. The course allows four levels per side; this replay never needs more than three.

**Step 1: build the book.** Events 1–7 add resting orders:
- bids of 1,500 at 6,000, 2,000 at 5,975 and 3,000 at 5,950;
- asks of 1,200 at 6,025, 2,500 at 6,050 and 1,800 at 6,075;
- a second bid of 800 at 6,000, which joins the back of that level and takes it to 2,300.

The book now quotes 6,000 bid and 6,025 offered: a one-tick spread and a mid of 6,012.5.

**Step 2: a market buy walks the book.** Event 8 is a market buy for 1,700 shares. It takes all 1,200 at 6,025, then 500 at 6,050. Its average price is
$$\frac{1{,}200\times 6{,}025+500\times 6{,}050}{1{,}700}=6{,}032.35,$$
IDR 19.85 above the mid it saw. The last trade is now 6,050. The best ask has moved up to 6,050, so the mid is 6,025.

**Step 3: a cancel and a rejected order.** Event 9 cancels 1,500 of the 2,000 shares left at 6,050. In ITCH terms that is an "X", not a "D": the order stays, with 500 shares. Event 10 tries to add an ask of 500 at 6,040. That price is not a multiple of the IDR 25 tick, so the order is rejected and the book is unchanged. The worksheet counts 1 rejection.

**Step 4: a market sell.** Event 11 sells 2,000 shares at market. The bid has 2,300 at 6,000, so the order fills there entirely, at an average of 6,000.00, and leaves 300 on the bid.

**Step 5: a new ask improves the market.** Event 12 adds an ask of 600 at 6,025, inside the spread that was left.

**Step 6: read the final book.**
- Bids: 300 at 6,000, 2,000 at 5,975 and 3,000 at 5,950. Asks: 600 at 6,025, 500 at 6,050 and 1,800 at 6,075. The book is not crossed.
- The spread is IDR 25, one tick. Around a mid of 6,012.5 that is $s/m\times 10^4=25/6{,}012.5\times 10^4=41.58$ basis points.
- Depth over the top 3 levels is 5,300 shares bid and 2,900 offered. The depth imbalance is $(5{,}300-2{,}900)/8{,}200=0.2927$.
- At the top of the book the imbalance has the opposite sign: $(300-600)/900=-0.3333$. The microprice is $(6{,}025\times 300+6{,}000\times 600)/900=6{,}008.33$. Equivalently it is the mid plus $\tfrac{s}{2}\rho=12.5\times(-0.3333)$, so it sits below the mid.
- The last trade price is 6,000.

**What the numbers say.** The prints ran 6,025, 6,050 and 6,000, a fall of IDR 50 from the second print to the third. Over the same events the mid went from 6,012.5 to 6,025 and back to 6,012.5. Read from trades alone, CDRX fell. Read from the book, it ended where it began, with a thin best bid that one small sell could remove and a heavier bid behind it. Which imbalance matters depends on the size you are about to trade. A 500-share child order meets the top level; a 5,000-share order meets the depth behind it.""",
        "workflow": r"""**Tools.** A production book builder parses the binary feed, keeps each price level as a FIFO queue of orders, and indexes orders by reference number. The recipe below parses an ITCH 5.0 Add Order "A" message, 36 bytes with big-endian integers, and keeps the book in a `sortedcontainers.SortedDict` of `collections.deque` queues. Prices stay as the feed's integers, with 4 implied decimal places, so that no level is keyed by a float.

```python
import struct
from collections import deque
from sortedcontainers import SortedDict

ADD = struct.Struct(">cHH6sQcI8sI")      # type, locate, tracking, timestamp, ref, side, shares, stock, price

def parse_add(msg):
    typ, locate, track, ts, ref, side, shares, stock, price = ADD.unpack(msg)
    return {"ts_ns": int.from_bytes(ts, "big"), "ref": ref, "side": side.decode(),
            "shares": shares, "stock": stock.decode().rstrip(), "price": price}

bids, asks, orders = SortedDict(), SortedDict(), {}

def add(o):
    book = bids if o["side"] == "B" else asks
    book.setdefault(o["price"], deque()).append([o["ref"], o["shares"]])
    orders[o["ref"]] = (o["side"], o["price"])

def best(book, side):
    price, queue = book.peekitem(-1 if side == "B" else 0)   # highest bid, lowest ask
    return price / 10_000, sum(shares for _, shares in queue)
```

An "X" reduces the shares of the order with that reference and leaves it in place. A "D" removes it. A "U" removes the old reference and adds the new one at the back of the queue at its new price. Once a full day is rebuilt, compute spread, depth and imbalance series with pandas on the snapshots, not inside the message loop.

**Diagnostics.**
- Check the invariants after every message: best bid below best ask, no negative size, and no cancel larger than the displayed size.
- Treat an execution or cancel for an unknown reference as evidence of lost messages. The specification lists the transports, MoldUDP64 and SoupBinTCP among them. Stop using the book after a gap until it has been recovered, and do not keep trading on a guess.
- Reconcile your rebuilt book against an independent snapshot, and your executed volume against the exchange's reported volume. Remember that "P" trades change volume but not the displayed book.
- Count order-entry rejections by reason, such as tick, lot and price range, and by price band. A spike in rejections is usually a bug in your own price rounding.

**Failure modes.**
- Using the last trade or a bar close as the reference price for slippage. It is a price on one side of the spread, and it may be minutes old.
- Keying levels by float prices, so that 6,012.5 and 6,012.4999 become two levels.
- Assuming queue order from a market-by-price feed, which has already summed the queue away.
- Reading a microprice or imbalance built on one depth while trading a size that consumes another.
- Forgetting non-displayed liquidity. The displayed book can understate what a marketable order will meet, and overstate what will still be there after a fast cancel.

**When the model fails.** The worked example read 5,300 shares of bid depth over three levels and a depth imbalance of +0.2927. Priced from that ladder, a 5,000-share sell takes 300 at 6,000, 2,000 at 5,975 and 2,700 at 5,950: an average of 5,963.00, IDR 49.50 or 82.33 basis points below the mid. That estimate assumes the displayed depth is still there when the order arrives. Suppose that in stress the holders of the two deeper levels cancel 60% of their size first, leaving 800 shares at 5,975 and 1,200 at 5,950. The spread, the mid and the microprice do not move, because the top level is untouched. The sell now fills only 2,300 shares. Their average of 5,965.22 looks better than the plan, but the other 2,700 shares, 54% of the order, find no bid on the ladder and must be sold below 5,950, at prices the snapshot never showed, or wait. The three-level depth imbalance has flipped to −0.1154. No top-of-book statistic can see this. A depth-survival check can: from consecutive snapshots of the rebuilt book, measure the share of displayed size at each level that is still there one order latency later, and size child orders to the depth that survives, not the depth displayed.

**What to report.** For any book statistic, give the snapshot time and feed sequence number, the levels used, the spread in ticks and basis points, the depth definition, and the sign convention of the imbalance. Report fill prices against the mid or microprice at arrival, never against the last print.""",
        "formula": 'm=\\frac{a+b}{2},\\qquad s=a-b,\\qquad \\rho=\\frac{Q_b-Q_a}{Q_b+Q_a},\\qquad p_{\\mu}=\\frac{a\\,Q_b+b\\,Q_a}{Q_b+Q_a}=m+\\frac{s}{2}\\,\\rho',
        "language": 'python',
        "code": r"""import numpy as np

# CDRX book on a fixed ladder of eight prices (IDR): 5925, 5950, ..., 6100.
TICK = 25
LOT = 100
P0 = 5925
idx = np.array(range(8))
grid = idx * TICK + P0

def valid(price, qty):
    ok = True
    if price < 5000:              # the IDR 25 tick applies at IDR 5,000 and above
        ok = False
    if (price - P0) % TICK != 0:  # off-tick price
        ok = False
    if price < P0:
        ok = False
    if price > P0 + 7 * TICK:     # outside this worksheet's ladder
        ok = False
    if qty % LOT != 0:            # not a whole number of 100-share lots
        ok = False
    if qty <= 0:
        ok = False
    return ok

# book = [bid sizes, ask sizes, last trade, rejections, filled, notional]
def apply(book, kind, side, price, qty):
    bidq = book[0]
    askq = book[1]
    last = book[2]
    rejected = book[3]
    filled = 0
    notional = 0
    if kind == 0:                 # add a resting limit order
        if valid(price, qty):
            k = (price - P0) // TICK
            if side == 1:
                bidq = np.where(idx == k, bidq + qty, bidq)
            else:
                askq = np.where(idx == k, askq + qty, askq)
        else:
            rejected = rejected + 1
    if kind == 1:                 # partial cancel at one price level
        k = (price - P0) // TICK
        if side == 1:
            bidq = np.where(idx == k, bidq - qty, bidq)
        else:
            askq = np.where(idx == k, askq - qty, askq)
    if kind == 2:                 # market order walks the opposite side
        remaining = qty
        for j in range(8):
            i = j
            avail = askq[j]
            if side == -1:
                i = 7 - j
                avail = bidq[7 - j]
            take = min(avail, remaining)
            if take > 0:
                remaining = remaining - take
                filled = filled + take
                notional = notional + take * grid[i]
                last = grid[i]
                if side == 1:
                    askq = np.where(idx == i, askq - take, askq)
                else:
                    bidq = np.where(idx == i, bidq - take, bidq)
    return [bidq, askq, last, rejected, filled, notional]

def top(book):
    bb = 0
    qb = 0
    ba = 0
    qa = 0
    for i in range(8):
        if book[0][i] > 0:
            bb = grid[i]
            qb = book[0][i]
        if book[1][7 - i] > 0:
            ba = grid[7 - i]
            qa = book[1][7 - i]
    return [bb, qb, ba, qa]

def depth(book, levels):
    db = 0
    da = 0
    nb = 0
    na = 0
    for j in range(8):
        if book[0][7 - j] > 0:
            if nb < levels:
                db = db + book[0][7 - j]
            nb = nb + 1
        if book[1][j] > 0:
            if na < levels:
                da = da + book[1][j]
            na = na + 1
    return [db, da, nb, na]

# 12 events. kind: 0 add, 1 cancel, 2 market. side: 1 buy, -1 sell.
kinds = [0, 0, 0, 0, 0, 0, 0, 2, 1, 0, 2, 0]
sides = [1, 1, -1, -1, 1, -1, 1, 1, -1, -1, -1, -1]
prices = [6000, 5975, 6025, 6050, 5950, 6075, 6000, 0, 6050, 6040, 0, 6025]
qtys = [1500, 2000, 1200, 2500, 3000, 1800, 800, 1700, 1500, 500, 2000, 600]

book = [idx * 0.0, idx * 0.0, 0, 0, 0, 0]
max_levels = 0
for e in range(12):
    book = apply(book, kinds[e], sides[e], prices[e], qtys[e])
    d = depth(book, 8)
    max_levels = max(max_levels, d[2], d[3])
    if e == 6:
        t = top(book)
        print("Mid after event 7:", (t[0] + t[2]) / 2)
    if kinds[e] == 2:
        print("Event", e + 1, "filled shares:", int(book[4]))
        print("Event", e + 1, "average price:", f"{book[5] / book[4]:.2f}")

t = top(book)
bb = t[0]
qb = t[1]
ba = t[2]
qa = t[3]
mid = (bb + ba) / 2
spread = ba - bb
print("Orders rejected:", book[3])
print("Most levels used on one side:", max_levels)
print("Best bid:", int(bb))
print("Best bid size:", int(qb))
print("Best ask:", int(ba))
print("Best ask size:", int(qa))
print("Spread (IDR):", int(spread))
print("Spread (bps):", f"{spread / mid * 10000:.2f}")
print("Mid:", mid)
print("Last trade price:", int(book[2]))
d3 = depth(book, 3)
print("Bid depth, top 3 levels:", int(d3[0]))
print("Ask depth, top 3 levels:", int(d3[1]))
print("Depth imbalance, top 3 levels:", f"{(d3[0] - d3[1]) / (d3[0] + d3[1]):.4f}")
imb = (qb - qa) / (qb + qa)
print("Top-of-book imbalance:", f"{imb:.4f}")
micro = (ba * qb + bb * qa) / (qb + qa)
print("Microprice:", f"{micro:.2f}")
print("Microprice as mid + half-spread x imbalance:", f"{mid + spread / 2 * imb:.2f}")
crossed = 0
if bb >= ba:
    crossed = 1
print("Crossed book (1 = yes):", crossed)

# When the model fails: price a 5,000-share market sell from the displayed bids, then let the
# holders of the two deeper bid levels cancel 60% of their size before it arrives.
plan = apply(book, 2, -1, 0, 5000)
print("Planned 5,000-share sell, average price:", f"{plan[5] / plan[4]:.2f}")
print("Planned sell, discount to the mid (IDR):", f"{mid - plan[5] / plan[4]:.2f}")
print("Planned sell, discount to the mid (bps):", f"{(mid - plan[5] / plan[4]) / mid * 10000:.2f}")
stress = apply(book, 1, 1, 5975, 1200)
stress = apply(stress, 1, 1, 5950, 1800)
print("Stressed bid size at 5,975:", int(stress[0][2]))
print("Stressed bid size at 5,950:", int(stress[0][1]))
ds = depth(stress, 3)
print("Stressed depth imbalance, top 3 levels:", f"{(ds[0] - ds[1]) / (ds[0] + ds[1]):.4f}")
hit = apply(stress, 2, -1, 0, 5000)
print("Stressed sell, shares filled:", int(hit[4]))
print("Stressed sell, average price:", f"{hit[5] / hit[4]:.2f}")
print("Stressed sell, shares left unfilled:", int(5000 - hit[4]))
print("Stressed sell, unfilled share of the order (%):", f"{(5000 - hit[4]) / 5000 * 100:.1f}")""",
        "expected": None,
        "task": "Start from the final CDRX book of the worked example (bids 300 at 6,000, 2,000 at 5,975 and 3,000 at 5,950; asks 600 at 6,025, 500 at 6,050 and 1,800 at 6,075). Apply four more events in order: a market buy for 1,000 shares; an added bid of 1,000 at 6,000; an added ask of 500 at 6,030; and a cancel of 1,000 shares from the bid at 5,950. Report the market buy's average price, the number of rejected orders, the new best bid and ask with sizes, the spread in IDR and basis points, the mid, the top-of-book imbalance, the microprice, and the bid and ask depth over the top 3 levels with its imbalance. Then explain why the microprice sits so far from the mid, and whether you would trust it as the reference price for a 2,000-share buy.",
        "solution": 'The market buy takes 600 at 6,025 and 400 at 6,050, an average of (600 × 6,025 + 400 × 6,050)/1,000 = 6,035.00; the last trade is 6,050 and 100 shares remain at 6,050. The bid at 6,000 rises to 1,300. The ask at 6,030 is rejected because 6,030 is not a multiple of the IDR 25 tick, so 1 order is rejected. The bid at 5,950 falls to 2,000. The book is bids 1,300 at 6,000, 2,000 at 5,975 and 2,000 at 5,950; asks 100 at 6,050 and 1,800 at 6,075. The spread is IDR 50, two ticks, or 50/6,025 × 10^4 = 82.99 bps around a mid of 6,025.0. Top-of-book imbalance is (1,300 − 100)/1,400 = 0.8571, and the microprice is (6,050 × 1,300 + 6,000 × 100)/1,400 = 6,046.43, equal to 6,025 + 25 × 0.8571. Depth over the top 3 levels is 5,300 bid and 1,900 offered (the ask has only two levels), a depth imbalance of 3,400/7,200 = 0.4722. The microprice sits near the ask because only one lot is offered at 6,050 against 1,300 bid: the heuristic expects the thin ask to be taken first. It is a poor reference for a 2,000-share buy: that order would take the 100 at 6,050 and 1,800 at 6,075 and still need 100 more shares from levels not shown, so its cost depends on the depth behind the top, not on a price built from the first level. Measure its slippage against the mid at arrival and report the depth it consumed.',
        "questions": [
            ('CDRX shows a best bid of 6,000 for 900 shares and a best ask of 6,025 for 300 shares. What is the microprice, weighting each price by the size on the opposite side?', '6,018.75', '6,006.25', '6,012.50', "Microprice = (6,025 × 900 + 6,000 × 300)/1,200 = 7,222,500/1,200 = 6,018.75, which is the mid 6,012.5 plus 12.5 × (900 − 300)/1,200. The figure 6,006.25 weights each price by its own side's size, which pulls the estimate toward the heavy bid, the opposite of the intended effect. The figure 6,012.50 is the plain mid, which ignores sizes."),
            ('In a TotalView-ITCH 5.0 feed, a resting buy order for 800 shares receives an Order Cancel ("X") message for 300 shares. What should a book builder do with that order?', 'Keep its reference number and reduce its displayed size to 500', 'Remove it, then wait for an Add Order message for 500 shares', 'Keep its reference number and raise its displayed size to 1,100', 'Order Cancel ("X") removes the stated shares from the order\'s display size, so 800 − 300 = 500 shares remain under the same reference. Removing the whole order is what Order Delete ("D") does, and a cancel-replace ("U") would bring a new reference number. Modify messages subtract from the order\'s shares; they never add to it.'),
            ('A book shows bids of 4,000 at 6,000 and 1,000 at 5,975, and asks of 1,500 at 6,025 and 2,500 at 6,050. A market sell for 4,600 shares arrives. What is its average fill price, and what is the mid afterwards?', '5,996.74; mid 6,000.0', '5,987.50; mid 6,000.0', '5,996.74; mid 6,012.5', 'The sell takes 4,000 at 6,000 and 600 at 5,975, so its average is (24,000,000 + 3,585,000)/4,600 = 5,996.74. The bid at 6,000 is gone, leaving 400 at 5,975, so the mid becomes (5,975 + 6,025)/2 = 6,000.0. The figure 5,987.50 averages the two prices without weighting by size, and 6,012.5 is the mid before the order arrived.'),
            ("Three CDRX prints arrive at 6,025, then 5,975, then 6,025, while the best bid stays at 5,975 and the best ask at 6,025 throughout. What did the market's state do?", 'Nothing: the mid stayed at 6,000 while prints bounced bid to ask', 'It rose: the last two prints show an IDR 50 increase in value', 'It fell, then rose: each print moved the mid by IDR 50 in turn', 'The quotes never changed, so the mid stayed at (5,975 + 6,025)/2 = 6,000 throughout. The prints alternate because buyers hit the ask and sellers hit the bid; the IDR 50 swings are the spread, not changes in value. This is the bounce of Lesson 4.17, and it is why a desk reads the book rather than the last trade.'),
        ],
        "references": [
            ('Gould et al. 2013 · Limit order books (Quantitative Finance)', 'https://doi.org/10.1080/14697688.2013.803148'),
            ('Nasdaq · TotalView-ITCH 5.0 specification', 'https://nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/NQTVITCHspecification.pdf'),
            ('Indonesia Stock Exchange · Trading hours and mechanism', 'https://www.idx.id/en/products-services/trading-hours-and-mechanism/'),
        ],
        "terms": [
            ('Market-by-order feed', 'A data feed with one message per order event, such as add, execute, cancel, delete or replace, from which every queue in the book can be rebuilt.'),
            ('Order book imbalance', 'The difference between bid and ask size divided by their sum, at the top level or over several levels; positive when the bid side is heavier.'),
            ('Microprice', 'The best bid and ask averaged with weights equal to the size on the opposite side, which moves the mid toward the thinner side by up to half a spread.'),
        ],
    },
    {
        "id": '29.2',
        "part": 1,
        "title": 'Price–time priority, pro-rata matching and the value of queue position',
        "objective": "Compute a resting order's expected time to fill and its chance of filling before the opposite queue empties, compare FIFO with pro-rata allocation, and explain why queue position is valuable but fills are adversely selected.",
        "principle": r"""Lesson 29.1 rebuilt the CDRX book and kept the order of arrivals inside each price level. This lesson asks what that order is worth. A resting limit order earns the spread only if it fills, and whether it fills depends on how many shares stand ahead of it and on what happens on the other side of the book while it waits.

**Two allocation rules.** When a marketable order meets several resting orders at one price, the venue's rule decides who trades.
- **Price–time priority (FIFO).** Better prices first, and at the same price the earliest order first. IDX publishes this rule for its JATS regular market.
- **Pro-rata.** The incoming size is split across the resting orders at the best price in proportion to their sizes. Venues that use it add rounding rules and often a priority slice for the first order. This lesson rounds each share down to whole lots and gives the leftover lots by time priority.

The two rules reward different behaviour. FIFO rewards being early, so participants race to join a queue and avoid losing their place. Pro-rata rewards size, so participants are tempted to post more than they want and cancel the excess after a fill.

**What keeps or loses priority.** IDX states that reducing an order's quantity does not lose its time priority. In general practice, a change that could disadvantage the orders behind, such as a new price or a larger size, is treated as a new order that joins the back of the queue at its price. The ITCH Order Replace message of Lesson 29.1 reflects this: the old order's remaining shares are removed and the replacement carries a new reference number. To shrink a resting order, reduce it; do not cancel and re-enter it.

**A Poisson depletion model.** Measure the queue in lots. A bid of $q$ lots sits behind $N$ lots at the best bid. Market sell orders arrive as a Poisson process at rate $\mu$ lots per second and take lots from the front. Holders of the lots ahead cancel at a total rate $\theta$ while any lots remain ahead. Each lot ahead leaves at rate $\mu+\theta$, and once the order reaches the front only market sells fill it. The time to fill is therefore a sum of independent exponential stages:
$$\mathbb{E}[T_{\text{fill}}]=\frac{N}{\mu+\theta}+\frac{q}{\mu}.$$
Cancellations shorten the wait but never fill you. Only market orders do.

Cont, Stoikov and Talreja (2010) model the whole book as a continuous-time Markov chain. Limit orders arrive at rates that depend on their distance from the opposite best quote, market orders arrive at a constant rate, and each resting order is cancelled at its own rate, so a longer queue loses orders faster. Each price level is then a birth–death process. With a per-lot cancel rate $\theta_1$, the wait to reach the front becomes $\sum_{k=1}^{N}1/(\mu+k\,\theta_1)$. The authors compute, by Laplace-transform methods, conditional probabilities such as the chance that the next mid move is up, or that an order at the bid executes before the ask moves, given the current queue sizes.

**The race against the other side.** A bid is useful only while its price is the best bid. Suppose the best ask holds $A$ lots, which market buys and cancels remove at total rate $c$. When the ask queue empties, the mid moves up away from the resting bid. Because every clock is exponential, only the order of events matters. During the wait, each event is a bid-side removal with probability $p_1=(\mu+\theta)/(\mu+\theta+c)$. Once the order is at the front, each event fills one of its lots with probability $p_2=\mu/(\mu+c)$. Counting the ask removals $j$ that occur while the $N$ lots ahead disappear gives a negative-binomial sum:
$$\Pr(\text{fill first})=\sum_{j=0}^{A-1}\binom{N-1+j}{j}p_1^{N}(1-p_1)^{j}\,\Pr\big(\mathrm{NB}(q,p_2)\le A-1-j\big),$$
where $\mathrm{NB}(q,p)$ counts failures before the $q$-th success.

**A fixed-horizon shortcut, and its bias.** Desks often replace the random time $T_{\text{ask}}$ at which the ask empties by its mean $H=A/c$ and compute $F(H)$, where $F$ is the distribution function of $T_{\text{fill}}$. The exact answer is $\mathbb{E}[F(T_{\text{ask}})]$. By Jensen's inequality the two differ whenever $F$ is curved over the range of $T_{\text{ask}}$. For an order far back in the queue, $F$ is in its convex left tail, so the shortcut understates the fill probability.

**Fills are adversely selected.** In this model your order fills exactly in the paths where sell market orders have been heavy. If order flow carries information, as Lesson 29.7 develops, the price tends to fall after those paths. Being at the back of a long queue concentrates your fills in them. The queue model gives you the probability of a fill. It cannot tell you what a fill is worth, which requires the markouts of Lesson 29.7.

**Evidence.** Theoretical model: the Poisson race and the Cont–Stoikov–Talreja birth–death view are evaluated at assumed rates, not rates fitted to data, and the 20,000-path check in Step 3 is a synthetic experiment of the same model. The priority rules come from the cited IDX and Nasdaq documents.""",
        "case": r"""Cedar Capital's desk wants to buy CDRX passively. It posts a bid of 500 shares (5 lots) at IDR 6,000. That price level already holds 3,000 shares (30 lots), in two orders of 1,800 and 1,200. The best ask at 6,025 holds 2,000 shares (20 lots). From a recent replay the desk estimates market sells at $\mu=1.0$ lot per second, cancellations ahead of its order at $\theta=0.5$ lot per second in total, and ask-side depletion by market buys and cancels at $c=0.6+0.4=1.0$ lot per second.

**Step 1: expected time to fill.** The 30 lots ahead leave at $\mu+\theta=1.5$ lots per second, which takes $N/(\mu+\theta)=30/1.5=20.0$ seconds on average. The desk's 5 lots then need 5 market-sell lots, another 5.0 seconds, for an expected 25.0 seconds in all. If cancels instead come per lot at $\theta_1=0.5/30$ per second, as in the Cont–Stoikov–Talreja birth–death picture, the wait to reach the front is $\sum_{k=1}^{30}1/(1+k/60)=24.16$ seconds. The total cancel rate falls as the queue shrinks, so the wait is longer.

**Step 2: how long the price will stay.** The 20 ask lots leave at 1.0 lot per second, so the ask queue empties after $H=20.0$ seconds on average. The order's expected fill time is longer than that, so most of the time the price will move away first.

**Step 3: the exact race.** Each event during the wait is a bid-side removal with probability $p_1=1.5/2.5=0.6$. At the front, each event fills one of the desk's lots with probability $p_2=1.0/2.0=0.5$. The negative-binomial sum gives a probability of 0.2061 that the order fills completely before the ask queue empties. A simulation of the same model with 20,000 paths gave 0.2068, as a sanity check.

**Step 4: the fixed-horizon shortcut.** Fixing the horizon at 20 seconds, the probability that $T_{\text{fill}}\le 20$ is 0.1151. Here $T_{\text{fill}}$ is a sum of a Gamma(30, rate 1.5) wait and a Gamma(5, rate 1.0) wait. The shortcut understates the exact 0.2061 by almost half. The order is far back, the fill-time distribution is in its convex left tail at 20 seconds, and the paths in which the ask survives longer than average add more probability than the short paths remove.

**Step 5: the value of being early.** Had the same 5 lots been at the front, the expected time to fill would be $q/\mu=5/1.0=5.0$ seconds, and the probability of filling before the ask empties would be 0.9992. The 3,000 shares ahead cut the fill probability from near certainty to about one in five. This is why desks join queues early and reduce rather than re-enter orders.

**Step 6: FIFO against pro-rata.** A market sell of 1,000 shares hits the level. Under FIFO the first order, 1,800 shares, takes all 1,000, and the desk's order gets nothing. Under pro-rata the raw share of the first order is $\text{size}\times 1{,}800/3{,}500=1{,}000\times 1{,}800/3{,}500=514.29$, then 342.86 and 142.86. Rounded down to lots that is 500, 300 and 100. The 100 shares left over go by time priority to the first order. The allocation is therefore 600, 300 and 100: the desk's 500-share order receives 100 shares, a fifth of its size, without having waited.""",
        "workflow": r"""**Tools.** Estimate the rates from a market-by-order replay of the kind built in Lesson 29.1. Count market-order lots that hit the bid per second, cancellations at the level, and ask-side depletions, all in the same clock and the same time-of-day bucket. Then compute the exact race with `scipy.stats`, and check it by simulation:

```python
import numpy as np
from scipy import stats, integrate

N, q, A, mu, theta, c = 30, 5, 20, 1.0, 0.5, 1.0
p1, p2 = (mu + theta) / (mu + theta + c), mu / (mu + c)
race = sum(stats.nbinom.pmf(j, N, p1) * stats.nbinom.cdf(A - 1 - j, q, p2) for j in range(A))

H = A / c                                                  # fixed-horizon shortcut
fixed = integrate.quad(lambda t: stats.gamma.pdf(t, N, scale=1 / (mu + theta))
                       * stats.poisson.sf(q - 1, mu * (H - t)), 0, H)[0]

rng = np.random.default_rng(7)                             # Monte Carlo of the event race
def one_path():
    ahead, mine, ask = N, q, A
    while True:
        r = np.array([mu, theta if ahead else 0.0, c])
        k = rng.choice(3, p=r / r.sum())
        if k == 2:
            ask -= 1
            if ask == 0:
                return 0
        elif ahead:
            ahead -= 1
        else:
            mine -= 1
            if mine == 0:
                return 1
print(race, fixed, np.mean([one_path() for _ in range(20_000)]))
```

`stats.nbinom.pmf(k, n, p)` counts failures before the n-th success, which is exactly the number of ask removals during the wait.

**Diagnostics.**
- Check that the fitted rates reproduce observed queue lifetimes: the time from joining a level to its depletion, and the fraction of your own orders that fill.
- Split the rates by time of day and by queue size. Cont, Stoikov and Talreja let cancellations scale with the queue, and a constant cancel rate overstates the speed of a long queue's decline.
- On a market-by-price feed, state where you assume cancels come from. Assuming cancels happen ahead of you is optimistic; cancels behind you leave your position unchanged. Cancels spread pro rata over the queue are a common middle assumption. A market-by-order feed lets you count shares ahead directly.
- Compare the fill probability with the markout of the fills you did get. A model that raises fill rates but worsens markouts has bought adverse selection.

**Failure modes.**
- Letting cancellations ahead fill your own lots, which gives $(30+5)/1.5=23.3$ seconds in Step 1 instead of 25.
- Using the fixed-horizon shortcut for orders deep in the queue, where Step 4 shows it can be off by a factor of two.
- Cancel-and-replace logic that rewrites the price by one tick every few seconds. Each rewrite sends the order to the back of the queue.
- Oversizing orders on a pro-rata venue and then holding fills larger than the risk limit.
- Assuming rates are independent of the price path. Heavy selling both fills your bid and predicts the next move.

**When the model fails.** The race used $\theta=0.5$ lot per second of cancellations ahead of the desk's order. Suppose the desk measured that rate on a market-by-price feed, which counts every cancel at the level, and the orders ahead are in fact patient: all the cancels come from orders that joined behind the desk. Then only market sells shorten the queue. The expected time to fill rises from 25.0 to 35.0 seconds, and the probability of filling before the ask queue empties falls from 0.2061 to 0.0201, a factor of ten: $p_1$ drops from 0.6 to 0.5, and the order now needs 35 market-sell lots before 20 ask removals. If half the cancels were ahead, the figures would be 29.0 seconds and 0.0866. A trader told one chance in five would be holding an order that fills about one time in fifty. The queue itself is the diagnostic. On a market-by-order feed, count the lots still ahead of each order: the model expects 30 − 1.5 × 10 = 15 lots after 10 seconds, and with no cancels ahead 20 remain on average. Averaged over the desk's orders, that gap shows where the cancels come from well before the realized fill rate can.

**What to report.** Give the queue ahead at entry, the fitted rates with their sample and time bucket, the model fill probability and expected time, the realized fill rate, and the markouts of filled and unfilled orders. Also state the venue's priority rule, its rounding rule, and which modifications keep priority.""",
        "formula": '\\mathbb{E}[T_{\\text{fill}}]=\\frac{N}{\\mu+\\theta}+\\frac{q}{\\mu},\\qquad \\Pr(\\text{fill first})=\\sum_{j=0}^{A-1}\\binom{N-1+j}{j}p_1^{N}(1-p_1)^{j}\\,\\Pr\\big(\\mathrm{NB}(q,p_2)\\le A-1-j\\big)',
        "language": 'python',
        "code": r"""from math import log, exp

# Cedar Capital bid in CDRX: 5 lots behind 30 lots at IDR 6,000; ask queue 20 lots.
N = 30          # lots ahead
q = 5           # the desk's lots
A = 20          # lots at the best ask
mu = 1.0        # market-sell lots per second hitting the bid
theta = 0.5     # cancellations ahead, lots per second in total
c = 0.6 + 0.4   # ask depletion: market buys plus cancels, lots per second

front = N / (mu + theta)
print("Expected time to reach the front (s):", round(front, 2))
print("Expected time to fill, constant cancel rate (s):", round(front + q / mu, 2))

theta1 = theta / N
wait = 0.0
for k in range(1, N + 1):
    wait += 1 / (mu + k * theta1)
print("Expected time to reach the front, per-order cancels (s):", round(wait, 2))

H = A / c
print("Expected time for the ask queue to empty (s):", round(H, 2))

# Exact race: negative-binomial counting of ask removals during the wait.
def race(n_ahead, lots, n_ask):
    p1 = (mu + theta) / (mu + theta + c)
    p2 = mu / (mu + c)
    total = 0.0
    pj = 1.0
    if n_ahead > 0:
        pj = p1 ** n_ahead
    for j in range(n_ask):
        if n_ahead == 0:
            if j > 0:
                pj = 0.0
        else:
            if j > 0:
                pj = pj * (n_ahead - 1 + j) / j * (1 - p1)
        cdf = 0.0
        pi = p2 ** lots
        for i in range(n_ask):
            if i > 0:
                pi = pi * (lots - 1 + i) / i * (1 - p2)
            if i <= n_ask - 1 - j:
                cdf += pi
        total += pj * cdf
    return total

print("P(fill before the ask queue empties):", f"{race(N, q, A):.4f}")

# Fixed-horizon shortcut: P(T_fill <= H), T_fill = Gamma(N, mu+theta) + Gamma(q, mu).
logfact = 0.0
for k in range(1, N):
    logfact += log(k)

def poisson_tail(m, n):
    term = 1.0
    s = 0.0
    for k in range(n):
        if k > 0:
            term = term * m / k
        s += term
    return 1 - exp(-m) * s

steps = 400
h = H / steps
area = 0.0
for i in range(steps + 1):
    t = i * h
    f = 0.0
    if t > 0:
        a = mu + theta
        f = exp(N * log(a) + (N - 1) * log(t) - a * t - logfact)
    w = 2
    if i % 2 == 1:
        w = 4
    if i == 0:
        w = 1
    if i == steps:
        w = 1
    area += w * f * poisson_tail(mu * (H - t), q)
print("P(fill within a fixed 20 s horizon):", f"{area * h / 3:.4f}")

print("Front of queue, expected time to fill (s):", round(q / mu, 2))
print("Front of queue, P(fill before the ask empties):", f"{race(0, q, A):.4f}")

# FIFO against pro-rata for a 1,000-share market sell at the level.
sizes = [1800, 1200, 500]
incoming = 1000
fifo_ours = min(max(incoming - sizes[0] - sizes[1], 0), sizes[2])
print("FIFO fill for the desk's order:", fifo_ours)
level = sizes[0] + sizes[1] + sizes[2]
a1 = int(incoming * sizes[0] / level // 100) * 100
a2 = int(incoming * sizes[1] / level // 100) * 100
a3 = int(incoming * sizes[2] / level // 100) * 100
left = incoming - a1 - a2 - a3
print("Pro-rata raw share for the desk's order:", round(incoming * sizes[2] / level, 2))
print("Pro-rata fill for the first order:", a1 + left)
print("Pro-rata fill for the second order:", a2)
print("Pro-rata fill for the desk's order:", a3)

# When the model fails: the 0.5 lot/s of cancels was counted at the whole level, and fewer
# (or none) of them are ahead of the desk. race() fixed theta when it was defined, so pass p1.
def race_p(n_ahead, lots, n_ask, p1, p2):
    total = 0.0
    pj = p1 ** n_ahead
    for j in range(n_ask):
        if j > 0:
            pj = pj * (n_ahead - 1 + j) / j * (1 - p1)
        cdf = 0.0
        pi = p2 ** lots
        for i in range(n_ask - j):
            if i > 0:
                pi = pi * (lots - 1 + i) / i * (1 - p2)
            cdf += pi
        total += pj * cdf
    return total

print("No cancels ahead, p1:", round(mu / (mu + c), 4))
print("No cancels ahead, expected time to fill (s):", round(N / mu + q / mu, 2))
print("No cancels ahead, P(fill before the ask empties):", f"{race_p(N, q, A, mu / (mu + c), mu / (mu + c)):.4f}")
print("Half the cancels ahead, expected time to fill (s):", round(N / (mu + theta / 2) + q / mu, 2))
print("Half the cancels ahead, P(fill before the ask empties):", f"{race_p(N, q, A, (mu + theta / 2) / (mu + theta / 2 + c), mu / (mu + c)):.4f}")
print("Lots ahead after 10 s, model:", N - (mu + theta) * 10)
print("Lots ahead after 10 s, no cancels ahead:", N - mu * 10)""",
        "expected": None,
        "task": "The desk's CDRX bid is now 800 shares (8 lots) behind 2,000 shares (20 lots) at IDR 6,000, and the best ask holds 1,500 shares (15 lots). Market sells arrive at 0.8 lot per second, cancellations ahead at 0.4 lot per second in total, and the ask is depleted at 1.0 lot per second. Compute the expected time to fill, the expected time for the ask queue to empty, the exact probability of filling before the ask empties, and the fixed-horizon shortcut. Then a 1,200-share market sell arrives at a pro-rata venue where the level holds 1,400, 1,000 and the desk's 800 shares: allocate it with lot rounding and leftover lots by time priority. Explain which of the two probabilities you would give a trader, and why a fill from this queue position deserves extra scrutiny.",
        "solution": "The 20 lots ahead leave at 0.8 + 0.4 = 1.2 lots per second, which takes 20/1.2 = 16.67 s; its 8 lots then take 8/0.8 = 10 s, so the expected time to fill is 26.67 s. The ask queue empties after 15/1.0 = 15 s on average. For the race, p1 = 1.2/2.2 = 0.5455 and p2 = 0.8/1.8 = 0.4444; the negative-binomial sum over j = 0, …, 14 gives a probability of 0.0325 that the order fills completely before the ask empties. The fixed-horizon shortcut, P(Gamma(20, 1.2) + Gamma(8, 0.8) ≤ 15), is 0.0037, about a ninth of the exact figure, because at 15 s the fill-time distribution is deep in its convex left tail. Give the trader the exact race, 0.0325 (about one chance in 31), and say that it is conditional on constant rates. Pro-rata: the level holds 3,200 shares, so the raw shares are 1,200 × 1,400/3,200 = 525, 375 and 300; rounded down to lots that is 500, 300 and 300, and the 100 shares left over go to the first order, for 600, 300 and 300. The desk's order receives 300 of its 800 shares at once, where FIFO would have given it nothing (the first two orders hold 2,400 shares). A fill from the back of a long queue happens mainly in paths where sell market orders arrived unusually fast, which are the paths in which the price is most likely to fall next; check its markout before counting it as spread earned.",
        "questions": [
            ('Your 400-share bid (4 lots) sits behind 2,000 shares (20 lots). Market sells hit the bid at 0.8 lot per second and orders ahead cancel at 0.2 lot per second in total. Under the Poisson depletion model, what is the expected time until your order is completely filled?', '25 seconds', '30 seconds', '24 seconds', 'The 20 lots ahead leave at 0.8 + 0.2 = 1.0 lot per second, taking 20 s, and then your 4 lots need 4 market-sell lots at 0.8 per second, another 5 s: 25 s in all. The figure 30 s ignores the cancellations ahead (24 lots at 0.8). The figure 24 s lets cancellations fill your own lots, (20 + 4)/1.0, but only market orders can fill you.'),
            ('A 2,000-share market sell meets three bids at the same price, in time order: 3,000, 1,000 and your 1,000 shares. How many shares does your order receive under pro-rata allocation (lots of 100, leftovers by time) and under FIFO?', '400 under pro-rata; 0 under FIFO', '667 under pro-rata; 0 under FIFO', '400 under pro-rata; 1,000 under FIFO', 'Pro-rata gives 2,000 × 1,000/5,000 = 400 shares to your order, already a whole number of lots (the others get 1,200 and 400, which use up the 2,000). Under FIFO the first order, 3,000 shares, absorbs the whole 2,000, so you get nothing. The figure 667 splits the order equally across three participants, ignoring size; 1,000 under FIFO would require your order to be first in time.'),
            ('A CDRX bid for 2,000 shares at IDR 6,000 is fourth in its queue. The trader either (a) reduces it to 1,200 shares or (b) cancels it and enters a new 1,200-share bid at 6,000. What happens to its queue position under the IDX rule and general practice?', '(a) keeps fourth place; (b) joins the back of the queue', 'Both keep fourth place, since the price did not change', 'Both go to the back, since any modification resets time', "IDX publishes that reducing an order's quantity does not lose its time priority, so (a) stays fourth. A cancellation ends the order, and the new bid is a new arrival with a new timestamp, so (b) joins the back of the 6,000 queue. Keeping the price is not enough: time priority belongs to the original order, which no longer exists."),
            ('Your 2-lot bid is at the front of its queue. Market sells arrive at 1 lot per second, and the best ask of 3 lots is depleted at 1 lot per second in total. With all clocks exponential, what is the probability that your order fills completely before the ask queue empties?', '0.6875', '0.5000', '0.3125', 'Each event is one of your fills with probability 1/(1 + 1) = 0.5, independently. You need 2 fills before 3 ask removals, which is at least 2 successes in the first 4 events: (6 + 4 + 1)/16 = 11/16 = 0.6875. The figure 0.5000 assumes equal sizes on both sides; 0.3125 = 5/16 is the probability that the ask empties first.'),
        ],
        "references": [
            ('Cont, Stoikov & Talreja 2010 · A stochastic model for order book dynamics (Operations Research)', 'https://doi.org/10.1287/opre.1090.0780'),
            ('Indonesia Stock Exchange · Trading hours and mechanism', 'https://www.idx.id/en/products-services/trading-hours-and-mechanism/'),
            ('Nasdaq · TotalView-ITCH 5.0 specification', 'https://nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/NQTVITCHspecification.pdf'),
        ],
        "terms": [
            ('Price–time priority', 'A matching rule that fills better-priced orders first and, at the same price, the earliest order first (FIFO).'),
            ('Pro-rata allocation', 'A matching rule that splits an incoming order across the resting orders at the best price in proportion to their sizes, with venue-specific rounding.'),
            ('Queue position', "The quantity resting ahead of an order at its price; it sets the order's expected wait and its chance of filling before the price moves away."),
        ],
    },
    {
        "id": '29.3',
        "part": 1,
        "title": 'Bid–ask spread decomposition: effective, realized, Roll and Glosten–Harris',
        "objective": "Measure effective and realized spreads and price impact from signed trades, estimate the spread from price changes alone with Roll's estimator, and split it into transitory and adverse-selection parts with a Glosten–Harris regression.",
        "principle": r"""Lesson 5.12 measured one fill against a midpoint and named spread, impact and delay as overlapping explanations. Lesson 4.17 showed that bounce between bid and ask makes trade prices negatively autocorrelated. This lesson turns both observations into estimators. They measure how much of the spread a liquidity provider keeps, and how much it loses to traders who know where the price is going.

**Why a spread exists.** The classic decomposition has three parts. Order-processing costs are the fees, systems and capital needed to stand in the market. Inventory costs compensate a dealer for holding risk it did not choose. Adverse-selection costs arise because some counterparties are better informed, so on average the price moves against the dealer after a trade. The first two make prices bounce back after a trade. The third makes the move after a trade persist.

**Three spreads from signed trades.** Let trade $t$ have price $p_t$, sign $d_t=+1$ for a buyer-initiated trade and $-1$ for a seller-initiated one, and prevailing mid $m_t$. Fix a horizon $\Delta$ and let $m_{t+\Delta}$ be the mid that far ahead.
- **Effective spread:** $S^{e}_t=2\,d_t\,(p_t-m_t)$. This is what the aggressor paid, round trip, relative to the mid.
- **Realized spread:** $S^{r}_t=2\,d_t\,(p_t-m_{t+\Delta})$. This is what the liquidity provider kept once the mid had moved.
- **Price impact:** $I_t=2\,d_t\,(m_{t+\Delta}-m_t)$. This is the mid's move in the trade's direction.

By construction $S^{e}_t=S^{r}_t+I_t$. The split depends on $\Delta$, as Lesson 5.12 warned, and overlapping trades share the same later mid.

**Roll's estimator: the spread from prices alone.** Roll (1984) assumed an efficient market in which the value $V_t$ follows a random walk, every trade happens at $V_t\pm c$, and trade directions are independent with equal probability. Then $\Delta p_t=\Delta V_t+c\,(d_t-d_{t-1})$. Successive changes share the term $c\,d_{t-1}$ with opposite signs, so
$$\operatorname{cov}(\Delta p_t,\Delta p_{t-1})=-c^{2}\quad\Longrightarrow\quad c=\sqrt{-\operatorname{cov}(\Delta p_t,\Delta p_{t-1})},$$
and the estimated spread is twice $c$. A positive sample covariance makes the estimate undefined, which happens often in short samples.

**Glosten–Harris: separating what persists.** Glosten and Harris (1988) wrote the value as moving with each trade, $m_t=m_{t-1}+z\,d_t+\varepsilon_t$, and the trade price as $p_t=m_t+c\,d_t$. Here $c$ is the transitory part of the half-spread (order processing and inventory) and $z$ is the permanent, adverse-selection part. Differencing gives the regression
$$\Delta p_t=c\,\Delta d_t+z\,d_t+\varepsilon_t,$$
which needs only trade prices and signs. The effective half-spread is $c+z$, and $z/(c+z)$ is the adverse-selection share. In their paper both components depend linearly on trade size; this lesson holds them constant.

The model also shows what Roll's estimator measures when trades carry information. With independent signs, $\Delta p_t=(c+z)\,d_t-c\,d_{t-1}+\varepsilon_t$, so the autocovariance is $-c\,(c+z)$. Roll's $\sqrt{c(c+z)}$ therefore lies between the transitory half-spread and the effective half-spread. It understates the cost of trading whenever $z>0$.

**Stoll and Huang–Stoll.** Stoll (1989) combined the autocovariance of transaction-price changes with that of quote changes to infer the three components. Huang and Stoll (1997) built a general model that nests the earlier ones. With trade directions alone you can separate the share of the half-spread that reverses from the share that persists. Separating inventory from adverse selection needs more, because inventory control makes a buy more likely to be followed by a sell. Huang and Stoll add an equation for that serial correlation of trade direction. Every one of these estimators assumes the signs are right, and they are only as good as the trade classification behind them.

**Evidence.** Theoretical models applied to synthetic data: Roll's and Glosten–Harris's estimators follow from their stated assumptions, and the 20 CDRX trades are fictional, so the estimates illustrate the arithmetic, not the spread of any real stock.""",
        "case": r"""Cedar Capital's desk audits 20 consecutive CDRX trades. Prices are in IDR on the IDR 25 tick, and every trade printed at the bid or the ask. The data, in order, are as follows.
- **Signs:** −, +, +, −, −, −, +, −, +, +, +, −, +, +, −, −, −, +, +, +.
- **Prices:** 6,000, 6,025, 6,025, 5,975, 5,975, 5,950, 5,975, 5,950, 5,975, 5,950, 5,975, 5,950, 5,975, 5,975, 5,950, 5,950, 5,925, 5,975, 5,975, 6,000.
- **Prevailing mids:** 6,012.5, 6,012.5, 6,012.5, 6,000, 5,987.5, 5,975, 5,962.5, 5,962.5, 5,950, 5,937.5, 5,950, 5,962.5, 5,950, 5,962.5, 5,962.5, 5,962.5, 5,950, 5,962.5, 5,962.5, 5,975.

**Step 1: effective spread.** Every trade is at a quote, so the effective spread equals the quoted spread at the time: IDR 25 when the book was one tick wide and IDR 50 when it was two. The average over the 20 trades is IDR 33.75, or 56.54 basis points of the mid on average. A one-tick spread leaves no room for a fill inside it on this venue.

**Step 2: realized spread and impact at a 5-trade horizon.** Only the first 15 trades have a mid five trades later. Over those 15, the average effective spread is IDR 33.33. The average realized spread is IDR 15.00, and the average price impact is IDR 18.33, which add back to 33.33. More than half of what aggressors paid, IDR 18.33 of 33.33 or a share of 0.55, went into a mid move that had not reversed five trades later.

**Step 3: Roll's estimate.** The 19 price changes give 18 adjacent pairs. With covariance divisor $n=18$ and each series demeaned, the first-order autocovariance is $-314.43$. Roll's half-spread is $c=\sqrt{314.43}=17.73$, an estimated spread of IDR 35.46. With divisor $n-1$ the half-spread would be 18.25, so state the divisor.

**Step 4: the Glosten–Harris regression by hand.** Using trades 2–20, the sums are $\sum\Delta d^{2}=36$, $\sum\Delta d\,d=18$, $\sum d^{2}=19$, $\sum\Delta d\,\Delta p=550$ and $\sum d\,\Delta p=350$. The normal equations
$$\begin{pmatrix}36&18\\18&19\end{pmatrix}\begin{pmatrix}c\\z\end{pmatrix}=\begin{pmatrix}550\\350\end{pmatrix}$$
have determinant $\det=36\times19-18^{2}=360$. By Cramer's rule, $c=(550\times19-350\times18)/360=11.53$ and $z=(36\times350-18\times550)/360=7.50$. The effective half-spread is $c+z=19.03$, an implied spread of IDR 38.06, and the adverse-selection share is $z/(c+z)=0.394$.

**Step 5: reconcile the four numbers.**
- Roll's half-spread of 17.73 lies between $c=11.53$ and $c+z=19.03$, as the model predicts when trades carry information.
- The Glosten–Harris effective half-spread of 19.03 is above the measured average half-spread, IDR 33.75 divided by two, or 16.88. Regression on 19 observations is noisy, so the gap may be sampling error. The signs give no evidence against the model's assumption of independent signs: 10 of the 19 consecutive pairs repeat the sign, close to the 9.5 that independent signs predict.
- The realized-spread split puts 55% of the cost into impact, the regression 39%. The two answer different questions. The first is about the mid five trades later; the second is about the permanent part of each trade's effect in a model with independent signs.

None of these numbers is precise on 20 trades. The desk's conclusion is about direction: a large part of CDRX's spread compensates for information, so a passive order that fills is likely to see the price move against it.""",
        "workflow": r"""**Tools.** At scale, sign trades against the prevailing quote and compute the three spreads with pandas. Then run the Glosten–Harris regression in statsmodels with autocorrelation-robust standard errors, since the residuals of a transaction-level regression are rarely independent:

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

df = trades.sort_values("seq")                    # columns: price, mid (prevailing at the trade)
df["d"] = np.sign(df["price"] - df["mid"])        # quote rule; trades at the mid need a tie-break
df = df[df["d"] != 0]
H = 5
df["mid_fwd"] = df["mid"].shift(-H)
df["effective"] = 2 * df["d"] * (df["price"] - df["mid"])
df["realized"] = 2 * df["d"] * (df["price"] - df["mid_fwd"])
df["impact"] = 2 * df["d"] * (df["mid_fwd"] - df["mid"])

dp = df["price"].diff()
roll_cov = np.cov(dp.iloc[2:], dp.shift(1).iloc[2:], bias=True)[0, 1]
roll_half = np.sqrt(-roll_cov) if roll_cov < 0 else np.nan

X = pd.concat([df["d"].diff(), df["d"]], axis=1).iloc[1:]
X.columns = ["dd", "d"]
gh = sm.OLS(dp.iloc[1:], X).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
print(df[["effective", "realized", "impact"]].mean(), roll_half, gh.params, gh.bse)
```

**Diagnostics.**
- Check the identity effective = realized + impact on every row before averaging. A mismatch means the horizon or the sign is misaligned.
- Report effective spreads in basis points of the mid as well as in currency, and by size bucket. Glosten and Harris let both components grow with trade size for a reason.
- Report how often the Roll covariance is positive across days or stocks. A sample that yields no estimate is information, not a missing value to drop.
- Compare the Glosten–Harris $c+z$ with the measured average half-spread. A large gap points to serially correlated signs or mis-signed trades.
- Vary the realized-spread horizon in trades and in clock time. If the impact share keeps rising with the horizon, part of what you call impact is just volatility.

**Failure modes.**
- Signing trades against a stale quote, so that a buy in a rising market is classified as a sell. The two sign-based estimators inherit the error; Roll's estimator uses no trade signs, so it does not.
- Averaging per-trade spreads without weighting, which lets many small retail trades hide a few expensive institutional ones.
- Reading $z/(c+z)$ as the share of informed traders. It is a price-response coefficient, and inventory effects can land in it.
- Treating a tick-constrained spread as an equilibrium outcome. On CDRX the quoted spread cannot be narrower than IDR 25, so part of the measured spread is the tick, not compensation for risk.

**When the model fails.** The spread measures and the Glosten–Harris regression take the signs as given. Suppose the desk had signed trades 2–20 with a tick test, which calls a trade a buy when it prints above the previous trade, a sell when it prints below, and repeats the last sign when the price is unchanged. Only one of the 19 signs changes. Trade 10 is a buy at the ask of 5,950, but it follows a print at 5,975, because the ask had dropped a tick in between, so the tick test calls it a sell. That one error moves every sign-based figure. The average effective spread falls from IDR 33.75 to 31.25. At the 5-trade horizon the impact share falls from 0.55 to 0.389, while the Glosten–Harris adverse-selection share rises from 0.394 to 0.482, so the two methods now disagree in the opposite direction. Roll's half-spread uses no signs and stays at 17.73. It still lies between the new $c=10.09$ and $c+z=19.46$, so the Roll check of Step 5 still passes. The per-trade check catches the error: a correctly signed trade at a quote has an effective spread equal to the quoted spread, and trade 10 now shows −25. Count the trades with a negative effective spread before averaging anything.

**What to report.** State the sample, the signing rule and its tie-break, the realized-spread horizon and its clock, the Roll covariance divisor, the regression with robust standard errors, and the effective spread in both currency and basis points. Give the decomposition as a range across methods, not as one number.""",
        "formula": 'S^{e}_t=2d_t(p_t-m_t)=\\underbrace{2d_t(p_t-m_{t+\\Delta})}_{\\text{realized}}+\\underbrace{2d_t(m_{t+\\Delta}-m_t)}_{\\text{impact}},\\qquad c_{\\text{Roll}}=\\sqrt{-\\operatorname{cov}(\\Delta p_t,\\Delta p_{t-1})},\\qquad \\Delta p_t=c\\,\\Delta d_t+z\\,d_t+\\varepsilon_t',
        "language": 'python',
        "code": r"""from math import sqrt

# 20 CDRX trades: sign (+1 buy, -1 sell), price and prevailing mid (IDR).
d = [-1, 1, 1, -1, -1, -1, 1, -1, 1, 1, 1, -1, 1, 1, -1, -1, -1, 1, 1, 1]
p = [6000, 6025, 6025, 5975, 5975, 5950, 5975, 5950, 5975, 5950,
     5975, 5950, 5975, 5975, 5950, 5950, 5925, 5975, 5975, 6000]
m = [6012.5, 6012.5, 6012.5, 6000, 5987.5, 5975, 5962.5, 5962.5, 5950, 5937.5,
     5950, 5962.5, 5950, 5962.5, 5962.5, 5962.5, 5950, 5962.5, 5962.5, 5975]
n = len(p)

eff = 0.0
eff_bps = 0.0
for t in range(n):
    s = 2 * d[t] * (p[t] - m[t])
    eff += s
    eff_bps += s / m[t] * 10000
print("Average effective spread (IDR):", round(eff / n, 2))
print("Average effective spread (bps):", round(eff_bps / n, 2))

H = 5
eff15 = 0.0
real = 0.0
imp = 0.0
for t in range(n - H):
    eff15 += 2 * d[t] * (p[t] - m[t])
    real += 2 * d[t] * (p[t] - m[t + H])
    imp += 2 * d[t] * (m[t + H] - m[t])
k = n - H
print("Trades with a 5-trade-ahead mid:", k)
print("Average effective spread, first 15 (IDR):", round(eff15 / k, 2))
print("Average realized spread (IDR):", round(real / k, 2))
print("Average price impact (IDR):", round(imp / k, 2))
print("Impact share of effective spread:", round(imp / eff15, 3))

# Roll: first-order autocovariance of price changes, divisor = number of pairs.
sx = 0.0
sy = 0.0
sxy = 0.0
pairs = 0
for t in range(2, n):
    x = p[t] - p[t - 1]
    y = p[t - 1] - p[t - 2]
    sx += x
    sy += y
    sxy += x * y
    pairs += 1
cov = sxy / pairs - (sx / pairs) * (sy / pairs)
print("Pairs of price changes:", pairs)
print("Roll autocovariance:", round(cov, 2))
c_roll = sqrt(-cov)
print("Roll half-spread (IDR):", round(c_roll, 2))
print("Roll spread (IDR):", round(2 * c_roll, 2))

# Glosten-Harris: dp_t = c * dd_t + z * d_t, normal equations solved by Cramer's rule.
s11 = 0.0
s12 = 0.0
s22 = 0.0
b1 = 0.0
b2 = 0.0
for t in range(1, n):
    dd = d[t] - d[t - 1]
    dp = p[t] - p[t - 1]
    s11 += dd * dd
    s12 += dd * d[t]
    s22 += d[t] * d[t]
    b1 += dd * dp
    b2 += d[t] * dp
print("Sum dd^2:", s11)
print("Sum dd*d:", s12)
print("Sum d^2:", s22)
print("Sum dd*dp:", b1)
print("Sum d*dp:", b2)
det = s11 * s22 - s12 * s12
c_gh = (b1 * s22 - b2 * s12) / det
z_gh = (s11 * b2 - s12 * b1) / det
print("Determinant:", det)
print("GH transitory half-spread c:", round(c_gh, 2))
print("GH adverse-selection component z:", round(z_gh, 2))
print("GH effective half-spread c+z:", round(c_gh + z_gh, 2))
print("GH implied spread (IDR):", round(2 * (c_gh + z_gh), 2))
print("GH adverse-selection share:", round(z_gh / (c_gh + z_gh), 3))
print("Roll target sqrt(c(c+z)) under independent signs:", round(sqrt(c_gh * (c_gh + z_gh)), 2))

# When the model fails: sign trades 2-20 with a tick test (up-tick buy, down-tick sell,
# unchanged price keeps the last sign) and recompute the sign-based estimates.
prev = d[0]
flips = 0
eff_t = 2 * d[0] * (p[0] - m[0])
low = eff_t
eff15_t = eff_t
imp_t = 2 * d[0] * (m[H] - m[0])
t11 = 0.0
t12 = 0.0
t22 = 0.0
u1 = 0.0
u2 = 0.0
for t in range(1, n):
    s = prev
    if p[t] > p[t - 1]:
        s = 1
    if p[t] < p[t - 1]:
        s = -1
    if s != d[t]:
        flips += 1
    e = 2 * s * (p[t] - m[t])
    eff_t += e
    low = min(low, e)
    if t < n - H:
        eff15_t += e
        imp_t += 2 * s * (m[t + H] - m[t])
    dd = s - prev
    dp = p[t] - p[t - 1]
    t11 += dd * dd
    t12 += dd * s
    t22 += s * s
    u1 += dd * dp
    u2 += s * dp
    prev = s
det_t = t11 * t22 - t12 * t12
c_t = (u1 * t22 - u2 * t12) / det_t
z_t = (t11 * u2 - t12 * u1) / det_t
print("Tick-test signs that differ from the quote rule:", flips)
print("Tick test: average effective spread (IDR):", round(eff_t / n, 2))
print("Tick test: lowest single-trade effective spread (IDR):", low)
print("Tick test: impact share of effective spread:", round(imp_t / eff15_t, 3))
print("Tick test: GH transitory half-spread c:", round(c_t, 2))
print("Tick test: GH effective half-spread c+z:", round(c_t + z_t, 2))
print("Tick test: GH adverse-selection share:", round(z_t / (c_t + z_t), 3))""",
        "expected": None,
        "task": "The desk audits a second CDRX sample of 20 trades. Signs: +, −, +, +, −, −, +, −, −, +, +, +, −, −, −, +, +, −, +, −. Prices: 6,025, 6,000, 6,025, 6,025, 6,000, 6,000, 6,025, 5,975, 5,975, 6,000, 6,000, 6,025, 5,975, 5,975, 5,975, 6,000, 6,000, 5,975, 6,000, 5,950. Prevailing mids: 6,012.5, 6,012.5, 6,012.5, 6,012.5, 6,025, 6,012.5, 6,000, 5,987.5, 5,987.5, 5,987.5, 5,987.5, 6,000, 5,987.5, 5,987.5, 5,987.5, 5,987.5, 5,987.5, 5,987.5, 5,975, 5,962.5. Compute the average effective spread in IDR and bps, the average realized spread and price impact at a 5-trade horizon, Roll's half-spread (divisor = number of pairs), and the Glosten–Harris c, z, effective half-spread and adverse-selection share. Then say whether this sample shows more or less adverse selection than the worked example, and how far you would trust either conclusion on 20 trades.",
        "solution": "Every trade is at a quote, so the effective spread is the quoted spread at each trade: the average is IDR 30.00, or 50.04 bps of the mid. Over the first 15 trades the average effective spread is IDR 30.00, the realized spread IDR 23.33 and the impact IDR 6.67 (23.33 + 6.67 = 30.00), an impact share of 0.222. The 18 adjacent pairs of price changes have autocovariance −281.64, so Roll's half-spread is √281.64 = 16.78 (spread IDR 33.56). For Glosten–Harris the sums are Σdd² = 44, Σdd·d = 22, Σd² = 19, Σdd·dp = 700 and Σd·dp = 375; the determinant is 44 × 19 − 22² = 352, so c = (700 × 19 − 375 × 22)/352 = 14.35 and z = (44 × 375 − 22 × 700)/352 = 3.125. The effective half-spread is c + z = 17.47 and the adverse-selection share is 0.179. Roll's 16.78 again lies between c and c + z, as the model predicts. Both methods point to less adverse selection than in the worked example: impact takes 22% of the effective spread against 55%, and the regression share is 18% against 39%. Prices here mostly bounce back after trades, so a liquidity provider keeps more of the spread. On 20 trades neither number is precise, and one or two mis-signed trades would move them a lot; trust the direction, because two different methods agree on it, and confirm the size on a sample of thousands of trades with robust standard errors.",
        "questions": [
            ("A CDRX buy prints at 6,025 when the mid is 6,012.5. Five trades later the mid is 6,025. What are the trade's effective spread, realized spread and price impact in IDR?", 'Effective 25, realized 0, impact 25', 'Effective 12.5, realized 0, impact 12.5', 'Effective 25, realized 25, impact 0', 'Effective = 2 × (+1) × (6,025 − 6,012.5) = 25. Realized = 2 × (6,025 − 6,025) = 0, and impact = 2 × (6,025 − 6,012.5) = 25, so 25 = 0 + 25. The answer of 12.5 and 12.5 reports half-spreads, dropping the factor 2. The answer with a realized spread of 25 and no impact swaps the two: the mid moved up to the trade price, so the liquidity provider kept nothing.'),
            ("The first-order autocovariance of a stock's successive transaction-price changes is −144 (price units squared). Under Roll's assumptions, what is the estimated bid–ask spread?", '24', '12', '17', "Roll gives the half-spread c = √(−cov) = √144 = 12, so the spread is 2c = 24. The figure 12 is the half-spread reported as the spread. The figure 17 is √(2 × 144) = 16.97, which mixes up the variance of a price change (2c² in Roll's model) with its autocovariance (−c²)."),
            ('A Glosten–Harris regression Δp = c·Δd + z·d on 21 trades yields the sums Σ(Δd)² = 40, Σ(Δd·d) = 20, Σd² = 20, Σ(Δd·Δp) = 600 and Σ(d·Δp) = 360. What are c, z and the adverse-selection share?', 'c = 12, z = 6; adverse-selection share 1/3', 'c = 15, z = 18; adverse-selection share 6/11', 'c = 6, z = 12; adverse-selection share 2/3', "The determinant is 40 × 20 − 20² = 400. Cramer's rule gives c = (600 × 20 − 360 × 20)/400 = 12 and z = (40 × 360 − 20 × 600)/400 = 6, so z/(c + z) = 6/18 = 1/3. The figures 15 and 18 come from two separate one-variable regressions (600/40 and 360/20), which ignore that Δd and d are correlated. The answer c = 6, z = 12 swaps the two coefficients."),
            ("Trades carry information (z > 0 in the Glosten–Harris model) and trade signs are independent. What does Roll's estimator √(−cov(Δp_t, Δp_{t−1})) then measure?", '√(c(c + z)): above c but below the effective half-spread c + z', 'c + z exactly: the effective half-spread, whatever the information', "z alone: Roll's estimator isolates the adverse-selection component", "With p_t = m_t + c·d_t and m_t = m_{t−1} + z·d_t + ε_t, each price change is (c + z)d_t − c·d_{t−1} + ε_t, so the autocovariance is −c(c + z) and Roll's estimate is √(c(c + z)), between c and c + z. Roll's own model has z = 0, which is why it is exact there; with information it understates the cost of trading."),
        ],
        "references": [
            ('Roll 1984 · A simple implicit measure of the effective bid-ask spread in an efficient market', 'https://doi.org/10.1111/j.1540-6261.1984.tb03897.x'),
            ('Glosten & Harris 1988 · Estimating the components of the bid/ask spread', 'https://doi.org/10.1016/0304-405X(88)90034-7'),
            ('Stoll 1989 · Inferring the components of the bid-ask spread: theory and empirical tests', 'https://doi.org/10.1111/j.1540-6261.1989.tb02407.x'),
            ('Huang & Stoll 1997 · The components of the bid-ask spread: a general approach', 'https://doi.org/10.1093/rfs/10.4.995'),
        ],
        "terms": [
            ('Effective spread', "Twice the signed distance between a trade's price and the mid prevailing when it was made: the round-trip cost the aggressor paid."),
            ('Realized spread', "Twice the signed distance between a trade's price and the mid some time later: what the liquidity provider kept after the price moved."),
            ('Adverse-selection component', 'The part of the spread that compensates for the permanent price move after a trade, because some counterparties know where the price is going.'),
        ],
    },
    {
        "id": '29.4',
        "part": 1,
        "title": "Market impact and liquidity: Kyle's lambda, Amihud, the square-root law and OFI",
        "objective": "Derive Kyle's lambda from the one-period equilibrium, compute Amihud illiquidity, square-root impact and an order-flow-imbalance slope, and explain why impact estimates are noisy and limit capacity.",
        "principle": r"""Lesson 4.27 treated impact as a capacity constraint and noted that the shape of the impact curve is contested. Lesson 29.3 split the spread of a single trade into a part that reverses and a part that persists. This lesson asks how prices respond to *quantity*. It covers one theory that explains why they respond at all, and three measurements a desk can take.

**Kyle's equilibrium.** Kyle (1985) studies a single auction. An insider knows the asset's value $v\sim N(p_0,\Sigma_0)$. Noise traders submit $u\sim N(0,\sigma_u^2)$, independent of $v$. The insider submits $x$, and a competitive market maker sees only the total flow $y=x+u$ and sets the price $p=\mathbb{E}[v\mid y]$. Look for a linear equilibrium $x=\beta(v-p_0)$ and $p=p_0+\lambda y$.
- **The insider's choice.** Given $v$, the insider maximizes $\mathbb{E}[(v-p)\,x\mid v]=x\,(v-p_0-\lambda x)$. The first-order condition gives $x=(v-p_0)/(2\lambda)$, so $\beta=1/(2\lambda)$. The insider trades less than its information alone would suggest, because every share it buys raises the price it pays.
- **The market maker's pricing.** With $v$ and $y$ jointly normal, $\lambda=\operatorname{cov}(v,y)/\operatorname{var}(y)=\beta\Sigma_0/(\beta^2\Sigma_0+\sigma_u^2)$.
- **The fixed point.** Substituting $\beta=1/(2\lambda)$ gives $\lambda\sigma_u^2=\Sigma_0/(4\lambda)$, hence
$$\lambda=\frac12\Big(\frac{\Sigma_0}{\sigma_u^2}\Big)^{1/2}=\frac{\sigma_v}{2\,\sigma_u},\qquad \beta=\frac{\sigma_u}{\sigma_v},\qquad \sigma_v=\sqrt{\Sigma_0}.$$

Three consequences follow. Kyle calls the inverse $\lambda^{-1}$ market depth: the order flow needed to move the price by one unit. Depth rises with noise trading and falls with private information. The insider's expected profit is $\Sigma_0/(4\lambda)=\tfrac12\sigma_v\sigma_u$, paid for by the noise traders. Half of the private information enters the price: the posterior variance is $\Sigma_0/2$. In this model impact is linear in quantity and entirely permanent, because it is the market maker's revised estimate of value.

**Amihud illiquidity.** Amihud (2002) proposed a measure that needs only daily data:
$$\text{ILLIQ}=\frac{1}{D}\sum_{d=1}^{D}\frac{|R_d|}{\text{VOL}_d},$$
the average absolute daily return per unit of traded value. It is a coarse, low-frequency proxy for $\lambda$. A stock whose price moves a lot on little turnover is illiquid. The measure mixes news-driven moves with flow-driven ones, and its scale depends on the currency and units, so compare it only within one market and one set of units.

**The square-root law.** Measured across many metaorders, the average impact of buying $Q$ shares, executed over a day or less, is closer to concave than to linear:
$$\text{impact}(Q)\approx Y\,\sigma\sqrt{Q/V},$$
where $\sigma$ is daily volatility, $V$ is daily volume and $Y$ is a constant of order one. Tóth et al. (2011) report this regularity and argue that it arises because the latent liquidity close to the current price is small. Two consequences matter for a desk. Per-share impact scales with the square root of size, so the total cost $Q\times\text{impact}(Q)$ grows like $Q^{3/2}$. And the law describes the average peak impact of a completed metaorder, not the cost of one child order or the price that remains after the trading stops. Lesson 4.27 noted that other studies fit other shapes, so treat $Y$ and the exponent as calibrated inputs.

**Temporary and permanent.** Part of a metaorder's impact decays after it ends, and part remains. The temporary part pays for consuming liquidity that is later replenished. The permanent part reflects what the market inferred from the flow, as in Kyle. Lesson 29.5 needs both, and Gatheral's no-arbitrage argument there constrains how they can be combined.

**Order-flow imbalance.** Cont, Kukanov and Stoikov (2014) measure the net pressure at the top of the book from every quote update, not only from trades. For consecutive best quotes $(P^B,q^B,P^A,q^A)$ the contribution of update $n$ is
$$e_n=q^B_n\mathbb{1}\{P^B_n\ge P^B_{n-1}\}-q^B_{n-1}\mathbb{1}\{P^B_n\le P^B_{n-1}\}-q^A_n\mathbb{1}\{P^A_n\le P^A_{n-1}\}+q^A_{n-1}\mathbb{1}\{P^A_n\ge P^A_{n-1}\}.$$
Size added to the bid, or removed from the ask, counts as buying pressure. Summing $e_n$ over an interval gives $\text{OFI}_k$. The authors find mid-price changes close to linear in OFI, with a slope inversely proportional to market depth, and the fit is much tighter than one based on traded volume alone.

**Why impact estimates are noisy.** Impact is a small conditional mean buried in volatility. A 20 bps effect against a daily volatility of 200 bps needs thousands of independent metaorders before its standard error is small: with 400, it is still about 10 bps. Your own orders are also endogenous. Traders often cancel or shrink an order when the price runs away from them, so completed orders over-represent the favourable paths, and impact measured on completed orders alone is biased down. These errors are where capacity estimates break: a cost curve extrapolated beyond the sizes you have traded is a guess.

**Evidence.** Mixed: Kyle's lambda is a theoretical model evaluated at assumed inputs; the square-root law and the near-linear OFI relation are historical regularities reported by Tóth et al. (2011) and Cont, Kukanov and Stoikov (2014), applied here with assumed parameters; the CDRX returns, volumes and quotes, and the exponent-0.75 alternative in the workflow, are synthetic.""",
        "case": r"""Cedar Capital's desk sizes a CDRX program at IDR 6,000 per share. Average daily volume is 5,000,000 shares and daily volatility is 2%.

**Step 1: Kyle's lambda.** The desk models the dispersion of informed views as $\sigma_v=$ IDR 120, which is 2% of the price, and noise flow as $\sigma_u=400{,}000$ shares. Then $\lambda=120/(2\times 400{,}000)=0.000150$ IDR per share, so market depth $\lambda^{-1}$ is 6,666.67 shares per rupiah of price. An informed buyer trades $\beta=400{,}000/120=3{,}333.33$ shares per rupiah of private edge. Its expected profit is $\tfrac12\times120\times400{,}000=$ IDR 24 million, and the posterior standard deviation of value is $\sigma_v/\sqrt2=84.85$. A net flow of 100,000 shares moves the price by IDR 15.00. A flow of 400,000 shares moves it by IDR 60.00: in Kyle, impact is linear.

**Step 2: Amihud over 10 days.** Daily returns were +1.2%, −0.8%, +2.5%, −1.6%, +0.4%, −3.1%, +0.9%, −0.5%, +1.8% and −1.1%. Traded values were IDR 42, 35, 60, 48, 30, 75, 38, 33, 52 and 41 billion. The daily ratios $|R_d|/\text{VOL}_d$, in basis points per IDR billion, run from 1.33 on day 5 to 4.17 on day 3, and their average is 2.81. On a typical day, one billion rupiah of trading went with about 2.8 bps of price movement. That figure includes news as well as flow.

**Step 3: square-root impact of a 2% ADV order.** With $Y=0.7$, $\sigma=2\%$ and $Q/V=0.02$, the impact is
$$\text{impact}=0.7\times0.02\times\sqrt{0.02}=0.001980,$$
or 19.80 bps, which is IDR 11.88 per share at IDR 6,000. On 100,000 shares that totals IDR 1.19 million. At 8% of ADV (400,000 shares) the per-share impact doubles to 39.60 bps, or IDR 23.76, and the total rises eightfold to IDR 9.50 million. Kyle's linear model, with the parameters above, would have charged IDR 15.00 and IDR 60.00 per share. The two models are within about 25% of each other at the small size and differ by a factor of 2.5 at the large one. Neither is calibrated here. Which shape holds at 8% of ADV is an empirical question, and the answer drives capacity.

**Step 4: OFI from quote updates.** Five consecutive top-of-book snapshots, written as (bid, bid lots, ask, ask lots), are (6,000, 50, 6,025, 40), (6,000, 65, 6,025, 40), (6,000, 65, 6,025, 25), (6,025, 10, 6,050, 25) and (6,000, 70, 6,050, 30).
- Update 1 adds 15 lots to the bid: $e=+15$.
- Update 2 removes 15 lots from the ask: $e=+15$.
- Update 3 is a new bid at 6,025 (+10) and the ask moving up after its 25 lots were taken (+25): $e=+35$.
- Update 4 is the 6,025 bid disappearing ($-10$) and 5 lots added to the ask ($-5$): $e=-15$.

The interval's OFI is $+50$ lots, and the mid rose from 6,012.5 to 6,025.

**Step 5: the OFI slope.** Over 8 one-minute intervals, OFI was 120, −80, 40, 200, −150, 60, −20 and −170 lots, and mid changes were +12.5, −12.5, 0, +25, −12.5, +12.5, 0 and −25 IDR. Least squares with an intercept gives a slope of 0.1220 IDR per lot, an intercept of 0.00 and $R^2=0.9356$. An imbalance of 100 lots goes with a mid move of about IDR 12, half a tick. Eight points are far too few to trust the slope's size, and they say nothing about days when depth thins.""",
        "workflow": r"""**Tools.** Compute OFI from consecutive best quotes with pandas, regress interval mid changes on it with HAC standard errors, and calibrate a square-root curve on your own metaorders. Single impacts are often negative, so bin the orders by participation, average within bins, and fit the log-log line to the bin means:

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

q = quotes.sort_values("ts")                       # bid_px, bid_sz, ask_px, ask_sz
prev, cur = q.shift(1), q
e = (cur.bid_sz * (cur.bid_px >= prev.bid_px) - prev.bid_sz * (cur.bid_px <= prev.bid_px)
     - cur.ask_sz * (cur.ask_px <= prev.ask_px) + prev.ask_sz * (cur.ask_px >= prev.ask_px))
q["e"] = e.fillna(0)
q["mid"] = (q.bid_px + q.ask_px) / 2
bars = q.set_index("ts").resample("1min").agg({"e": "sum", "mid": "last"})
bars["dmid"] = bars["mid"].diff()
bars = bars.dropna()
ofi = sm.OLS(bars["dmid"], sm.add_constant(bars["e"])).fit(cov_type="HAC", cov_kwds={"maxlags": 5})

daily["illiq"] = daily["ret"].abs() / daily["value_traded"]      # Amihud, per day
illiq = daily.groupby("stock")["illiq"].mean()

meta["part"] = meta["qty"] / meta["adv"]          # include cancelled and unfinished metaorders
meta["z"] = meta["impact"] / meta["sigma"]          # impact from the decision price, in daily vols
meta["bin"] = pd.qcut(meta["part"], 10)
bins = meta.groupby("bin", observed=True)[["part", "z"]].mean()
bins = bins[bins["z"] > 0]                          # log needs positive bin means
delta, log_Y = np.polyfit(np.log(bins["part"]), np.log(bins["z"]), 1)   # exponent and log of Y
```

**Diagnostics.**
- Report the impact exponent with a confidence interval, and test the restriction $\delta=0.5$ rather than imposing it.
- Bucket metaorders by participation rate and duration. A curve fitted on 1% ADV orders says little about 10%.
- Include cancelled and unfinished metaorders, and measure impact from the decision price. Dropping orders that were abandoned when the price ran away biases impact down.
- Split the OFI slope by time of day and by average depth. If the slope does not fall as depth rises, check the timestamps and the quote alignment first.
- Express Amihud in stated units, here basis points per IDR billion. Compare it only within one market.

**Failure modes.**
- Treating Kyle's lambda as a calibrated cost model. It is an equilibrium of one auction with normal information, and the inputs used here were assumed, not estimated.
- Applying the square-root law to a single child order or to the residual price after the trade has ended.
- Charging a flat impact per share in a capacity study, which makes cost linear in size when it is closer to $Q^{3/2}$ in total.
- Estimating impact on stressed days with a model fitted on calm days. In the Treasury market on 15 October 2014, the joint staff report found reduced order-book depth and a changed mix of participants. Those are exactly the conditions under which a fitted slope stops applying.

**When the model fails.** Step 3 extrapolated from 2% to 8% of ADV with the square root. Suppose the true curve agrees with it at 2% of ADV, 19.80 bps, but grows with exponent 0.75 rather than 0.5. At 8% of ADV the impact is then 56.00 bps, or IDR 33.60 per share, not 39.60 bps and IDR 23.76, and the 400,000-share order costs IDR 13.44 million in impact, not 9.50 million. The square-root figure is only 71% of the true cost, and a capacity study built on it overstates what the desk can trade. Small orders could not have revealed this. At 1% of ADV the two curves give 14.00 and 11.77 bps, a gap of 2.23 bps, far inside the standard error of about 10 bps that 400 metaorders leave against a daily volatility of 200 bps. The diagnostics above already say what to do: fit the exponent with a confidence interval, on bins that reach the size you plan to trade. If no bin comes near 8% of ADV, report the cost there as a range over the exponents the data cannot reject, here 39.60 to 56.00 bps, not as one number.

**What to report.** Give the cost model, its fitted parameters with intervals, the range of sizes and participation rates it was fitted on, and the share of volatility it explains. Report capacity as the size at which the modeled cost uses up the expected edge, together with the uncertainty band on that size.""",
        "formula": '\\lambda=\\frac{\\sigma_v}{2\\sigma_u},\\qquad \\text{ILLIQ}=\\frac1D\\sum_{d}\\frac{|R_d|}{\\text{VOL}_d},\\qquad \\text{impact}(Q)\\approx Y\\sigma\\sqrt{\\frac{Q}{V}},\\qquad \\Delta P_k=\\alpha+\\beta\\,\\text{OFI}_k+\\varepsilon_k',
        "language": 'python',
        "code": r"""from math import sqrt

# Step 1: Kyle's one-period equilibrium.
sigma_v = 120.0          # IDR per share
sigma_u = 400000.0       # shares of noise order flow
lam = sigma_v / (2 * sigma_u)
beta = sigma_u / sigma_v
print("Kyle lambda (IDR per share):", f"{lam:.6f}")
print("Market depth 1/lambda (shares per IDR):", round(1 / lam, 2))
print("Insider trading intensity beta (shares per IDR):", round(beta, 2))
print("Insider expected profit (IDR):", round(0.5 * sigma_v * sigma_u, 0))
print("Posterior sd of value (IDR):", round(sigma_v / sqrt(2), 2))
print("Kyle impact of 100,000 shares (IDR):", round(lam * 100000, 2))
print("Kyle impact of 400,000 shares (IDR):", round(lam * 400000, 2))

# Step 2: Amihud illiquidity over 10 days (returns in percent, value in IDR billion).
rets = [1.2, -0.8, 2.5, -1.6, 0.4, -3.1, 0.9, -0.5, 1.8, -1.1]
vals = [42, 35, 60, 48, 30, 75, 38, 33, 52, 41]
total = 0.0
lo = 1000.0
hi = 0.0
for d in range(10):
    ratio = abs(rets[d]) / 100 / vals[d] * 10000
    total += ratio
    lo = min(lo, ratio)
    hi = max(hi, ratio)
print("Amihud lowest day (bps per IDR bn):", round(lo, 2))
print("Amihud highest day (bps per IDR bn):", round(hi, 2))
print("Amihud ILLIQ (bps per IDR bn):", round(total / 10, 2))

# Step 3: square-root impact.
Y = 0.7
sigma = 0.02
price = 6000
adv = 5000000
for frac in [0.02, 0.08]:
    imp = Y * sigma * sqrt(frac)
    shares = frac * adv
    print("Participation", frac, "impact (bps):", round(imp * 10000, 2))
    print("Participation", frac, "impact (IDR per share):", round(imp * price, 2))
    print("Participation", frac, "total cost (IDR million):", round(shares * imp * price / 1000000, 2))

# Step 4: OFI contributions from five top-of-book snapshots.
bpx = [6000, 6000, 6000, 6025, 6000]
bsz = [50, 65, 65, 10, 70]
apx = [6025, 6025, 6025, 6050, 6050]
asz = [40, 40, 25, 25, 30]
ofi_total = 0
for n in range(1, 5):
    e = 0
    if bpx[n] >= bpx[n - 1]:
        e += bsz[n]
    if bpx[n] <= bpx[n - 1]:
        e -= bsz[n - 1]
    if apx[n] <= apx[n - 1]:
        e -= asz[n]
    if apx[n] >= apx[n - 1]:
        e += asz[n - 1]
    print("OFI contribution of update", n, ":", e)
    ofi_total += e
print("Interval OFI (lots):", ofi_total)
print("Mid change over the interval (IDR):", (bpx[4] + apx[4]) / 2 - (bpx[0] + apx[0]) / 2)

# Step 5: OLS slope of mid changes on OFI over 8 intervals.
ofi = [120, -80, 40, 200, -150, 60, -20, -170]
dmid = [12.5, -12.5, 0, 25, -12.5, 12.5, 0, -25]
k = 8
mx = sum(ofi) / k
my = sum(dmid) / k
sxx = 0.0
sxy = 0.0
syy = 0.0
for i in range(k):
    sxx += (ofi[i] - mx) * (ofi[i] - mx)
    sxy += (ofi[i] - mx) * (dmid[i] - my)
    syy += (dmid[i] - my) * (dmid[i] - my)
slope = sxy / sxx
print("OFI slope (IDR per lot):", f"{slope:.4f}")
print("OFI intercept (IDR):", f"{my - slope * mx:.2f}")
print("OFI R-squared:", f"{sxy * sxy / (sxx * syy):.4f}")

# When the model fails: the true exponent is 0.75, and the curve agrees with the square root at 2% of ADV.
from math import exp, log
base = Y * sigma * sqrt(0.02)
steep8 = base * exp(0.75 * log(0.08 / 0.02))
print("Exponent 0.75, impact at 8% ADV (bps):", f"{steep8 * 10000:.2f}")
print("Exponent 0.75, impact at 8% ADV (IDR per share):", f"{steep8 * price:.2f}")
print("Exponent 0.75, total cost at 8% ADV (IDR million):", f"{0.08 * adv * steep8 * price / 1000000:.2f}")
print("Square-root cost as a share of exponent-0.75 cost:", f"{Y * sigma * sqrt(0.08) / steep8:.4f}")
print("Impact at 1% ADV, square root (bps):", f"{Y * sigma * sqrt(0.01) * 10000:.2f}")
print("Impact at 1% ADV, exponent 0.75 (bps):", f"{base * exp(0.75 * log(0.01 / 0.02)) * 10000:.2f}")
print("Gap at 1% ADV between the two curves (bps):", f"{(Y * sigma * sqrt(0.01) - base * exp(0.75 * log(0.01 / 0.02))) * 10000:.2f}")""",
        "expected": None,
        "task": "Re-run the CDRX analysis for a calmer, deeper fictional sister stock at IDR 8,000 with daily volatility 1.5% and average daily volume 8,000,000 shares. Use σ_v = IDR 120 and σ_u = 600,000 shares for Kyle; Amihud data of returns +0.6%, −0.9%, +1.1%, −0.4%, +0.7% on traded values IDR 80, 95, 110, 70 and 90 billion; Y = 0.7 for the square-root law at 2% and 8% of ADV; and 8 intervals with OFI of 150, −90, 60, 210, −180, 30, −40 and −160 lots against mid changes of +25, 0, 0, +25, −25, 0, 0, −25 IDR. Report Kyle's lambda and depth, the Kyle impact of 160,000 and 640,000 shares, ILLIQ in bps per IDR billion, the square-root impact in bps and IDR per share at both sizes, and the OFI slope and R². Then explain what each of the three measures says about whether the sister stock can absorb a larger program than CDRX.",
        "solution": "Kyle: λ = 120/(2 × 600,000) = 0.000100 IDR per share, depth 10,000 shares per IDR, so 160,000 shares move the price IDR 16.00 and 640,000 shares IDR 64.00. Amihud: the daily ratios are 0.75, 0.95, 1.00, 0.57 and 0.78 bps per IDR billion, averaging 0.81, about 3.5 times more liquid than CDRX's 2.81. Square-root: at 2% of ADV, 0.7 × 0.015 × √0.02 = 14.85 bps, or IDR 11.88 per share at IDR 8,000; at 8% of ADV, 29.70 bps, or IDR 23.76 per share. OFI: least squares gives a slope of 0.1261 IDR per lot with R² = 0.8829 (intercept 0.32). Reading the three together: Amihud and Kyle say the sister stock moves less per unit traded, so a larger program in shares fits. In basis points, the square-root law charges 14.85 against 19.80 at the same participation, because volatility is lower, but the rupiah cost per share is the same IDR 11.88, because the higher price offsets the lower volatility in bps; capacity in value terms is larger because ADV in value is 64 billion against 30 billion. The OFI slope in IDR per lot, 0.1261, is close to CDRX's 0.1220, but a lot is worth more here and the tick is the same IDR 25, so the same slope is a smaller move in bps; the lower R² (0.8829 against 0.9356) reflects mid changes that come only in whole ticks of IDR 25 and hide smaller pressure. None of these is a calibrated cost model; the program size should be set from a square-root fit on the desk's own metaorders in this stock.",
        "questions": [
            ("In Kyle's one-period model, the value has standard deviation σ_v = IDR 60 and noise order flow has standard deviation σ_u = 250,000 shares. What are the price-impact coefficient λ and the market depth 1/λ?", 'λ = 0.00012; depth 8,333 shares per IDR', 'λ = 0.00024; depth 4,167 shares per IDR', 'λ = 0.00012; depth 4,167 shares per IDR', "λ = σ_v/(2σ_u) = 60/500,000 = 0.00012 IDR per share, so depth 1/λ = 8,333 shares per IDR. λ = 0.00024 drops the factor 1/2 that comes from the insider's optimal restraint. The answer with a depth of 4,167 pairs the right λ with β = σ_u/σ_v = 4,167, the insider's trading intensity, which is not depth."),
            ('A 1%-of-ADV metaorder in a stock has an average square-root impact of 10 bps. Under the square-root law, with volatility and volume unchanged, what are the per-share impact and the total impact cost of a 4%-of-ADV metaorder?', '20 bps per share; total cost 8 times larger', '40 bps per share; total cost 16 times larger', '20 bps per share; total cost 4 times larger', 'Impact scales with √(Q/V): √(4/1) = 2, so 10 × 2 = 20 bps per share. Total cost is quantity times per-share impact, 4 × 2 = 8 times larger, which is the Q^(3/2) growth. The 40 bps and 16 times option applies a linear law. The 4 times option doubles the per-share cost but forgets that four times as many shares pay it.'),
            ("Over four days a stock's absolute returns were 1.0%, 3.0%, 0.5% and 2.0%, on traded values of IDR 20, 30, 25 and 40 billion. What is its Amihud illiquidity in basis points per IDR billion?", '5.50 bps per IDR billion', '5.65 bps per IDR billion', '0.55 bps per IDR billion', "The daily ratios are 100/20 = 5.0, 300/30 = 10.0, 50/25 = 2.0 and 200/40 = 5.0 bps per IDR billion, and Amihud's measure is their average, 5.50. The figure 5.65 is a ratio of sums, 650 bps/115 billion, which weights high-volume days more and is a different statistic. The figure 0.55 converts percent to basis points incorrectly, by a factor of 10."),
            ("A top-of-book update moves the best bid from (6,000, 40 lots) to (6,000, 25 lots) and the best ask from (6,050, 30 lots) to (6,025, 20 lots). What is the update's order-flow-imbalance contribution e_n?", '−35 lots', '+5 lots', '−45 lots', 'Bid at the same price: e gains 25 and loses 40, a net −15. The ask price fell, so the new ask size counts as selling pressure, −20, and the old ask size does not enter because the ask did not rise or stay. Total −15 − 20 = −35. The +5 option counts the new ask as buying pressure; −45 subtracts the old ask size of 30 instead of the new 20.'),
        ],
        "references": [
            ('Kyle 1985 · Continuous auctions and insider trading (Econometrica)', 'https://doi.org/10.2307/1913210'),
            ('Amihud 2002 · Illiquidity and stock returns: cross-section and time-series effects', 'https://doi.org/10.1016/S1386-4181(01)00024-6'),
            ('Tóth et al. 2011 · Anomalous price impact and the critical nature of liquidity in financial markets', 'https://doi.org/10.1103/PhysRevX.1.021006'),
            ('Cont, Kukanov & Stoikov 2014 · The price impact of order book events', 'https://doi.org/10.1093/jjfinec/nbt003'),
        ],
        "terms": [
            ("Kyle's lambda", "The price change per unit of net order flow in Kyle's model, σ_v/(2σ_u) in the one-period equilibrium; its inverse is market depth."),
            ('Square-root law', "The empirical regularity that a metaorder's average impact grows with the square root of its size relative to daily volume, scaled by daily volatility."),
            ('Order-flow imbalance', 'The net size added to the bid or removed from the ask, minus the reverse, summed over top-of-book updates in an interval.'),
        ],
    },
    {
        "id": '29.5',
        "part": 2,
        "title": 'The Almgren–Chriss model: optimal trajectories and the efficient frontier',
        "objective": 'Set up the Almgren–Chriss mean–variance execution problem, compute the optimal discrete trajectory with its expected cost and risk, and show how it collapses to TWAP as risk aversion goes to zero.',
        "principle": r"""Lesson 5.14 sliced an order by time, volume or participation without asking which slicing is best. Lesson 29.4 measured how prices respond to trading. Almgren and Chriss (2001) combine the two. Trading fast pays impact; trading slowly leaves the position exposed to price risk. Their model makes that trade-off explicit and solves it in closed form when impact is linear.

**Setup.** Sell $X$ shares over $[0,T]$ in $N$ intervals of length $\tau=T/N$. Let $x_k$ be the holding after the $k$-th trade, with $x_0=X$ and $x_N=0$, and let $n_k=x_{k-1}-x_k$ be the trade list. The unaffected price follows an arithmetic random walk with volatility $\sigma$ per unit of time, $\sigma$ measured in currency per share. Selling moves it in two ways.
- **Permanent impact** $g(v)=\gamma v$ at trading rate $v=n_k/\tau$. Each share sold lowers every later price by $\gamma$, so $S_k=S_{k-1}+\sigma\tau^{1/2}\xi_k-\gamma n_k$.
- **Temporary impact** $h(v)=\varepsilon\,\operatorname{sgn}(n_k)+\eta\,n_k/\tau$, paid only on the shares sold in that interval. Here $\varepsilon$ is a fixed cost per share, such as half the spread plus fees, and $\eta$ prices the rate of trading.

**Cost and risk.** Implementation shortfall, the paper value $XS_0$ minus the cash received, is Perold's measure from Lesson 29.6. Its mean and variance are
$$E(x)=\tfrac12\gamma X^2+\varepsilon\sum_k|n_k|+\frac{\tilde\eta}{\tau}\sum_k n_k^2,\qquad V(x)=\sigma^2\tau\sum_{k=1}^{N}x_k^2,\qquad \tilde\eta=\eta-\tfrac12\gamma\tau .$$
The correction $\tilde\eta$ comes from summing the permanent term by parts: $\gamma\sum x_k n_k=\tfrac12\gamma X^2-\tfrac12\gamma\sum n_k^2$. Two facts follow. The permanent cost $\tfrac12\gamma X^2$ does not depend on the schedule at all. And $E$ is strictly convex only while $\tilde\eta>0$, that is while $\tau<2\eta/\gamma$.

**The optimal trajectory.** For a risk-aversion parameter $\lambda$ (it has nothing to do with Kyle's $\lambda$ of Lesson 29.4), minimize $E(x)+\lambda V(x)$. Setting $\partial/\partial x_j$ to zero for $j=1,\dots,N-1$ gives a linear difference equation:
$$\frac{x_{j-1}-2x_j+x_{j+1}}{\tau^2}=\tilde\kappa^2 x_j,\qquad \tilde\kappa^2=\frac{\lambda\sigma^2}{\tilde\eta}.$$
Its solutions are combinations of $e^{\pm\kappa t_j}$, where $\kappa$ satisfies $\tfrac{2}{\tau^2}\big(\cosh(\kappa\tau)-1\big)=\tilde\kappa^2$, that is
$$\cosh(\kappa\tau)=1+\frac{\lambda\sigma^2\tau^2}{2\tilde\eta}.$$
Imposing $x_0=X$ and $x_N=0$ gives
$$x_j=X\,\frac{\sinh\big(\kappa(T-t_j)\big)}{\sinh(\kappa T)},\qquad n_j=\frac{2\sinh(\tfrac12\kappa\tau)}{\sinh(\kappa T)}\cosh\big(\kappa(T-t_{j-1/2})\big)X .$$
The schedule is front-loaded and decays at rate $\kappa$, and $\kappa^{-1}$ is the trade's half-life in the authors' terms. As $\tau\to0$, $\kappa\to\sqrt{\lambda\sigma^2/\eta}$. Under the paper's assumptions (an arithmetic random walk, linear impact and a mean–variance objective set at the start), the best schedule in this class is static: it can be fixed in advance. That is a result within those assumptions, not a proof that observing prices can never help.

**The TWAP limit and the frontier.** As $\lambda\to0$, $\kappa\to0$ and the ratio of sines tends to $(T-t_j)/T$, the straight line of TWAP. Its expected cost is minimal, $\tfrac12\gamma X^2+\varepsilon X+\tilde\eta X^2/T$. Its variance is $\tfrac13\sigma^2X^2T(1-\tfrac1N)(1-\tfrac1{2N})$. At the other extreme, selling everything in the first interval has zero variance and cost $\varepsilon X+\eta X^2/\tau$. Sweeping $\lambda$ traces the efficient frontier of schedules with minimum expected cost for each level of variance. It is smooth at the TWAP end, so a first small step away from TWAP buys a first-order cut in variance for only a second-order rise in expected cost.

**Related results.** Bertsimas and Lo (1998) solve the expected-cost problem by dynamic programming. With linear permanent impact and a random-walk price, the cost-minimizing policy splits the order equally over time, which is TWAP again, and private information about price drift tilts the schedule. Gatheral (2010) asks which impact models rule out round trips with positive expected profit. Permanent impact must then be linear in trade size, and the shape of an impact function cannot be chosen independently of how its effect decays. Any extension of this lesson's linear model has to respect those constraints.

**Evidence.** Theoretical model: the Almgren–Chriss solution is evaluated at assumed parameters, not estimates from data, and the square-root alternative in the workflow is a synthetic what-if, not a measured impact curve.""",
        "case": r"""Cedar Capital must sell 1,000,000 CDRX shares over $T=5$ days in $N=5$ daily slices, so $\tau=1$ day. The price is IDR 6,000, and daily volatility of 2% gives $\sigma=$ IDR 120 per share per $\sqrt{\text{day}}$. The desk's own calibrations, which are assumptions rather than estimates, are these:
- $\varepsilon=$ IDR 12.5, half the one-tick spread;
- $\eta=10^{-4}$ IDR per share per (share per day), so selling 200,000 shares in a day costs IDR 20 per share in temporary impact;
- $\gamma=10^{-5}$ IDR per share per share, so the whole program depresses the price by IDR 10;
- risk aversion $\lambda=10^{-9}$ per IDR.

**Step 1: the corrected temporary coefficient and $\kappa$.** $\tilde\eta=10^{-4}-\tfrac12\times10^{-5}\times1=0.000095$. Then $\tilde\kappa^2=\lambda\sigma^2/\tilde\eta=10^{-9}\times14{,}400/0.000095=0.151579$. So $\cosh(\kappa\tau)=1.075789$ and
$$\kappa=\ln\!\big(1.075789+\sqrt{1.075789^2-1}\big)=0.386913\ \text{per day},$$
a half-life of 2.58 days. The continuous-time approximation $\sqrt{\lambda\sigma^2/\eta}$ would give 0.379473.

**Step 2: the trajectory.** Holdings after each day are $x_j=X\sinh(\kappa(5-j))/\sinh(5\kappa)$: 662,236, then 424,853, 251,869, 117,062 and 0. The trade list is 337,764, 237,383, 172,984, 134,806 and 117,062 shares. A third of the program goes on day 1, against a fifth under TWAP.

**Step 3: cost and risk.** The permanent part is $\tfrac12\gamma X^2=$ IDR 5.00 million in every schedule. The spread part is $\varepsilon X=$ IDR 12.50 million. The temporary part is $\tilde\eta\sum n_k^2=$ IDR 22.06 million. Expected shortfall is therefore IDR 39.56 million, or 65.94 bps of the IDR 6 billion position. Its standard deviation is $\sigma\sqrt{\tau\sum x_k^2}=$ IDR 100.13 million. The objective $E+\lambda V$ is IDR 49.59 million.

**Step 4: TWAP, the $\lambda\to0$ limit.** Selling 200,000 shares a day gives an expected cost of IDR 36.50 million (60.83 bps) and a standard deviation of IDR 131.45 million. The closed forms agree: $\tilde\eta X^2/T=$ IDR 19.00 million of temporary cost, and $\tfrac13\sigma^2X^2T\cdot\tfrac45\cdot\tfrac{9}{10}$ is a variance whose square root is 131.45 million. For this desk TWAP's objective is IDR 36.50 million plus 17.28 million, or IDR 53.78 million, worse than the optimum's 49.59. At $\lambda=10^{-13}$ the optimal holdings differ from TWAP's by at most 24 shares out of a million, so the limit is reached smoothly.

**Step 5: the frontier.**
- At $\lambda=10^{-8}$: $\kappa=1.1643$ and day 1 sells 687,881 shares. Expected cost is IDR 67.31 million with a standard deviation of 39.41 million.
- Selling everything on day 1: expected cost IDR 112.50 million with no risk in the model.

Moving from TWAP to the optimum at $\lambda=10^{-9}$ cuts the standard deviation by 24% (131.45 to 100.13) for an 8% rise in expected cost (36.50 to 39.56). That is the smooth end of the frontier at work. Further cuts in risk cost far more.

**What it does not say.** The model takes $\sigma$, $\eta$ and $\gamma$ as known and impact as linear. Against Lesson 29.4's square-root curve, a linear temporary impact calibrated at typical slice sizes overstates the cost of large, fast slices, which biases the schedule toward patience. The right $\lambda$ is a policy choice by the portfolio manager, not an output of the model.""",
        "workflow": r"""**Tools.** The closed form fits in a few lines of numpy. With constraints, such as a participation cap per interval, no buying in a sell program, or a forecast volume curve, solve the same quadratic program in cvxpy. Work in fractions of the order to keep the solver well scaled:

```python
import numpy as np
import cvxpy as cp

X, N, T, sigma, eps, eta, gamma, lam = 1e6, 5, 5.0, 120.0, 12.5, 1e-4, 1e-5, 1e-9
tau = T / N
eta_t = eta - 0.5 * gamma * tau
kappa = np.arccosh(1 + lam * sigma**2 * tau**2 / (2 * eta_t)) / tau
t = np.arange(N + 1) * tau
x_closed = X * np.sinh(kappa * (T - t)) / np.sinh(kappa * T)

u = cp.Variable(N, nonneg=True)                 # fraction of the order sold in each interval
hold = 1 - cp.cumsum(u)                         # fraction still held after each interval
cost = eta_t / tau * X**2 * cp.sum_squares(u)   # temporary part; the other terms are constant
risk = lam * sigma**2 * tau * X**2 * cp.sum_squares(hold)
cap = 0.30                                      # e.g. no interval above 30% of the order
prob = cp.Problem(cp.Minimize(cost + risk), [cp.sum(u) == 1, u <= cap])
prob.solve()
print(np.round(X * u.value), x_closed.round())
```

Without the cap, the cvxpy solution reproduces the closed form. With it, day 1 is held to 300,000 shares, and the solver spreads the other 37,764 over days 2 to 5, most of them on days 2 and 3.

**Diagnostics.**
- Check $\tilde\eta>0$ before anything else. If $\tau\ge2\eta/\gamma$ the problem is not convex, and the formula returns a schedule with no meaning.
- Recompute $E$ and $V$ from the sums, not only from the closed forms, and verify that the TWAP case matches $\tfrac12\gamma X^2+\varepsilon X+\tilde\eta X^2/T$.
- Plot the frontier for several values of $\lambda$ and show the portfolio manager the cost of each step down in risk. Do not hand over one schedule.
- Stress $\eta$ by a factor of two in each direction. The schedule is most sensitive to the ratio $\lambda\sigma^2/\tilde\eta$, and $\eta$ is the least certain input.
- Compare realized shortfall with $E$ in units of the model's standard deviation over many orders. One order tells you almost nothing.

**Failure modes.**
- Using a daily $\sigma$ with an hourly $\tau$, or a percentage $\sigma$ with an impact coefficient in currency. The units of $\lambda$ change with every such choice.
- Reading the model's zero-risk immediate sale as safe. Its cost is certain only inside the model; a real sale of that size in one interval depends on depth that can be withdrawn (Lesson 29.4), so the risk the model removes returns as execution risk.
- Re-optimizing each morning with re-estimated parameters and calling the result adaptive. Parameter noise then becomes schedule noise.
- Letting a model schedule bypass hard limits. Knight Capital's 2012 loss of more than USD 460 million, which the SEC traced to faulty deployment and inadequate controls, is a reminder that quantity and exposure limits must hold whatever the algorithm requests.

**When the model fails.** The schedule rests on linear temporary impact. Suppose impact is concave instead: IDR 20 per share at 200,000 shares a day, exactly as calibrated, but growing with the square root of the day's quantity, the shape of Lesson 29.4, with the spread and permanent impact unchanged. The linear model then overcharges the large first day, IDR 33.78 per share against a true 25.99, and undercharges the small last day, 11.71 against 15.30. TWAP is unaffected, because each of its slices is the calibration size. The chosen schedule's expected cost becomes IDR 37.51 million rather than 39.56, and its objective at $\lambda=10^{-9}$ is 47.54 million. A search over the same sinh family under the true impact finds a schedule that sells 501,535 shares on day 1, with an expected cost of IDR 40.71 million, a standard deviation of 68.42 million and an objective of 45.40 million. That is the best schedule on the worksheet's grid of this family, not a full optimum, but it shows that the linear model made the desk too patient. Stressing $\eta$, as the diagnostics advise, scales the line and never bends it, so it cannot reveal this. Plot realized temporary cost per share against slice size instead: a square-root shape means the closed form is solving the wrong problem.

**What to report.** Give the calibrated $\sigma$, $\varepsilon$, $\eta$ and $\gamma$ with their sources, the chosen $\lambda$ and who chose it, the trajectory, $E$ and the standard deviation in currency and basis points, the TWAP comparison, and the constraints that were binding.""",
        "formula": '\\tilde\\eta=\\eta-\\tfrac12\\gamma\\tau,\\qquad \\cosh(\\kappa\\tau)=1+\\frac{\\lambda\\sigma^2\\tau^2}{2\\tilde\\eta},\\qquad x_j=X\\frac{\\sinh\\big(\\kappa(T-t_j)\\big)}{\\sinh(\\kappa T)},\\qquad E=\\tfrac12\\gamma X^2+\\varepsilon X+\\frac{\\tilde\\eta}{\\tau}\\sum_k n_k^2,\\quad V=\\sigma^2\\tau\\sum_k x_k^2',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

X = 1000000.0      # shares to sell
N = 5              # daily slices
T = 5.0            # days
tau = T / N
S0 = 6000.0        # IDR
sigma = 120.0      # IDR per share per sqrt(day): 2% of S0
eps = 12.5         # half the one-tick spread, IDR per share
eta = 0.0001       # temporary impact, IDR per share per (share per day)
gamma = 0.00001    # permanent impact, IDR per share per share
eta_t = eta - 0.5 * gamma * tau
print("Corrected temporary coefficient eta tilde:", f"{eta_t:.6f}")

def sinh(z):
    return (exp(z) - exp(-z)) / 2

def acosh(z):
    return log(z + sqrt(z * z - 1))

def get_kappa(lam):
    kt2 = lam * sigma * sigma / eta_t
    return acosh(1 + kt2 * tau * tau / 2) / tau

def run(lam, show):
    kappa = 0.0
    if lam > 0:
        kappa = get_kappa(lam)
    prev = X
    sum_abs = 0.0
    sum_n2 = 0.0
    sum_x2 = 0.0
    gap = 0.0
    for j in range(1, N + 1):
        t = j * tau
        x = X * (T - t) / T
        if lam > 0:
            x = X * sinh(kappa * (T - t)) / sinh(kappa * T)
        gap = max(gap, abs(x - X * (T - t) / T))
        n = prev - x
        if show:
            print("Sell on day", j, ":", int(round(n)))
            print("Holding after day", j, ":", int(round(x)))
        sum_abs += abs(n)
        sum_n2 += n * n
        sum_x2 += x * x
        prev = x
    E = 0.5 * gamma * X * X + eps * sum_abs + eta_t / tau * sum_n2
    V = sigma * sigma * tau * sum_x2
    return [E, V, kappa, eta_t / tau * sum_n2, gap]

lam = 0.000000001
kt2 = lam * sigma * sigma / eta_t
print("kappa tilde squared:", f"{kt2:.6f}")
print("cosh(kappa tau):", f"{1 + kt2 * tau * tau / 2:.6f}")
r = run(lam, True)
print("kappa per day:", f"{r[2]:.6f}")
print("Half-life 1/kappa (days):", round(1 / r[2], 2))
print("Continuous-time kappa approximation:", f"{sqrt(lam * sigma * sigma / eta):.6f}")
print("Permanent cost (IDR million):", round(0.5 * gamma * X * X / 1000000, 2))
print("Spread cost (IDR million):", round(eps * X / 1000000, 2))
print("Temporary cost (IDR million):", round(r[3] / 1000000, 2))
print("Optimal expected cost (IDR million):", round(r[0] / 1000000, 2))
print("Optimal expected cost (bps):", round(r[0] / (X * S0) * 10000, 2))
print("Optimal cost SD (IDR million):", round(sqrt(r[1]) / 1000000, 2))
print("Optimal objective E + lambda V (IDR million):", round((r[0] + lam * r[1]) / 1000000, 2))

tw = run(0.0, False)
print("TWAP expected cost (IDR million):", round(tw[0] / 1000000, 2))
print("TWAP expected cost (bps):", round(tw[0] / (X * S0) * 10000, 2))
print("TWAP cost SD (IDR million):", round(sqrt(tw[1]) / 1000000, 2))
print("TWAP closed-form SD (IDR million):", round(sqrt(sigma * sigma * X * X * T * (1 - 1 / N) * (1 - 0.5 / N) / 3) / 1000000, 2))
print("TWAP objective E + lambda V (IDR million):", round((tw[0] + lam * tw[1]) / 1000000, 2))

tiny = run(0.0000000000001, False)
print("Largest holding gap to TWAP at lambda 1e-13 (shares):", round(tiny[4], 1))

hi = run(0.00000001, False)
print("kappa at lambda 1e-8:", f"{hi[2]:.4f}")
print("Expected cost at lambda 1e-8 (IDR million):", round(hi[0] / 1000000, 2))
print("Cost SD at lambda 1e-8 (IDR million):", round(sqrt(hi[1]) / 1000000, 2))
print("Day-1 sale at lambda 1e-8:", int(round(X - X * sinh(hi[2] * (T - tau)) / sinh(hi[2] * T))))
print("Immediate sale expected cost (IDR million):", round((eps * X + eta * X * X / tau) / 1000000, 2))

# When the model fails: temporary impact is concave, IDR 20 per share at 200,000 shares a day
# (the calibration point) but growing with the square root of the day's quantity.
def sqrt_run(ls):
    kappa = get_kappa(ls)
    prev = X
    cost = 0.5 * gamma * X * X + eps * X
    sum_x2 = 0.0
    for j in range(1, N + 1):
        x = X * sinh(kappa * (T - j * tau)) / sinh(kappa * T)
        n = prev - x
        cost += n * 20 * sqrt(n / tau / 200000) - 0.5 * gamma * n * n
        sum_x2 += x * x
        prev = x
    return [cost, sigma * sigma * tau * sum_x2, X - X * sinh(kappa * (T - tau)) / sinh(kappa * T)]

d1 = X - X * sinh(r[2] * (T - tau)) / sinh(r[2] * T)
d5 = X * sinh(r[2] * tau) / sinh(r[2] * T)
print("Day-1 temporary impact per share, linear (IDR):", f"{eta * d1 / tau:.2f}")
print("Day-1 temporary impact per share, square root (IDR):", f"{20 * sqrt(d1 / tau / 200000):.2f}")
print("Day-5 temporary impact per share, linear (IDR):", f"{eta * d5 / tau:.2f}")
print("Day-5 temporary impact per share, square root (IDR):", f"{20 * sqrt(d5 / tau / 200000):.2f}")
sq = sqrt_run(lam)
print("Square-root impact, chosen schedule expected cost (IDR million):", f"{sq[0] / 1000000:.2f}")
print("Square-root impact, chosen schedule objective (IDR million):", f"{(sq[0] + lam * sq[1]) / 1000000:.2f}")

# Search the same sinh family, indexed by the lambda that generates it, at the desk's own lambda.
best = sq
best_ls = lam
for i in range(1, 201):
    ls = i * 0.0000000001
    trial = sqrt_run(ls)
    if trial[0] + lam * trial[1] < best[0] + lam * best[1]:
        best = trial
        best_ls = ls
print("Square-root impact, best schedule's generating lambda (x 1e-9):", round(best_ls * 1000000000, 1))
print("Square-root impact, best schedule day-1 sale:", int(round(best[2])))
print("Square-root impact, best schedule expected cost (IDR million):", f"{best[0] / 1000000:.2f}")
print("Square-root impact, best schedule cost SD (IDR million):", f"{sqrt(best[1]) / 1000000:.2f}")
print("Square-root impact, best schedule objective (IDR million):", f"{(best[0] + lam * best[1]) / 1000000:.2f}")""",
        "expected": None,
        "task": 'The desk must now sell 600,000 CDRX shares over 4 days in daily slices (τ = 1), with the same σ = IDR 120, ε = IDR 12.5, η = 10^-4 and γ = 10^-5, and a portfolio manager who chooses λ = 2 × 10^-9 per IDR. Compute η̃, κ, the half-life, the holdings and trade list, the expected cost in IDR million and bps of the IDR 3.6 billion position, the standard deviation, and the same cost and standard deviation for TWAP. Then explain why the permanent-impact cost is the same for every schedule, and what would happen to the schedule if η were really twice as large.',
        "solution": "η̃ = 10^-4 − ½ × 10^-5 = 0.000095. κ̃² = 2 × 10^-9 × 14,400/0.000095 = 0.303158, so cosh κ = 1.151579 and κ = 0.543870 per day, a half-life of 1.84 days. Holdings after each day: 339,347, then 181,569, 78,835 and 0; the trade list is 260,653, 157,778, 102,734 and 78,835 shares. Expected cost = ½ × 10^-5 × 600,000² + 12.5 × 600,000 + 0.000095 × Σn² = 1.80 + 7.50 + 10.41 = IDR 19.71 million, or 54.76 bps of IDR 3.6 billion; the standard deviation is 120 × √(Σx²) = IDR 47.14 million. TWAP (150,000 a day): expected cost 1.80 + 7.50 + 0.000095 × 4 × 150,000² = 1.80 + 7.50 + 8.55 = IDR 17.85 million (49.58 bps) with a standard deviation of IDR 67.35 million. At this λ the optimum's objective, 19.71 + 2 × 10^-9 × (47.14 million)² = IDR 24.16 million, beats TWAP's 17.85 + 9.07 = IDR 26.92 million. The permanent cost ½γX² is the same for every schedule because with linear permanent impact every share sold lowers the price of all later shares by γ, and summing by parts makes the total depend only on X, not on the order of sales. If η were twice as large, η̃ would rise to 0.000195, κ̃² would fall to 0.147692 and κ to 0.382 per day: the schedule would be less front-loaded, because fast trading would be costlier relative to the risk of waiting, and the desk would be paying for a schedule tuned to the wrong cost.",
        "questions": [
            ('An Almgren–Chriss sell program has σ = 0.5 per share per √day, η = 2 × 10^-6, γ = 2 × 10^-7, τ = 1 day and risk aversion λ = 2 × 10^-6. What is κ for the discrete trajectory?', '0.5075 per day', '0.5130 per day', '0.4949 per day', 'η̃ = η − ½γτ = 1.9 × 10^-6, so κ̃² = λσ²/η̃ = 2 × 10^-6 × 0.25/1.9 × 10^-6 = 0.26316. Then cosh(κτ) = 1 + 0.26316/2 = 1.13158 and κ = acosh(1.13158) = 0.5075. The figure 0.5130 is κ̃ itself, the continuous-time approximation. The figure 0.4949 uses η instead of η̃, dropping the permanent-impact correction.'),
            ('A TWAP sells X = 100,000 shares over T = 4 days in N = 4 daily slices with σ = 1 per share per √day, ε = 0.02, η = 10^-5 and γ = 10^-6. What are its expected cost and its standard deviation of cost under Almgren–Chriss?', 'Expected cost 30,750; SD 93,541', 'Expected cost 32,000; SD 93,541', 'Expected cost 30,750; SD 115,470', 'E = ½γX² + εX + η̃X²/T = 5,000 + 2,000 + 9.5 × 10^-6 × 10^10/4 = 30,750, with η̃ = 10^-5 − 0.5 × 10^-6. V = σ²τ(75,000² + 50,000² + 25,000²) = 8.75 × 10^9, so SD = 93,541. The figure 32,000 uses η instead of η̃. The SD 115,470 is √(σ²X²T/3), the continuous-time limit that ignores the (1 − 1/N)(1 − 1/(2N)) discretization factor.'),
            ("What happens to the Almgren–Chriss optimal trajectory as the trader's risk aversion λ tends to zero, and why?", 'It becomes TWAP: κ → 0, so the sinh ratio tends to (T − t)/T', 'It becomes an immediate sale: without risk, speed costs nothing', 'It becomes VWAP: with no risk, trades follow the volume profile', 'With λ → 0, κ̃² = λσ²/η̃ → 0 and so κ → 0; sinh(κ(T − t))/sinh(κT) → (T − t)/T, the straight line, which minimizes expected cost alone. Immediate sale is the λ → ∞ extreme, the most expensive in expected cost. The model has no volume curve, so it cannot produce VWAP; with constant volume, VWAP and TWAP coincide anyway.'),
            ("For the same sell order, schedule A has expected cost IDR 40 million with standard deviation IDR 100 million, and schedule B has expected cost IDR 37 million with standard deviation IDR 131 million. For a trader with λ = 10^-9 per IDR, what is each schedule's E + λV, in IDR million?", 'A 50.0, B 54.2', 'A 40.0, B 37.0', 'A 140.0, B 168.0', 'E + λV for A is 40 + 10^-9 × (100 × 10^6)²/10^6 = 40 + 10 = IDR 50.0 million; for B it is 37 + 17.16 = IDR 54.2 million, so A is preferred. The pair 40.0 and 37.0 is expected cost alone, which ignores risk and would wrongly favour B. The pair 140.0 and 168.0 adds the standard deviation to the mean, which is not the Almgren–Chriss objective; the objective penalizes the variance.'),
        ],
        "references": [
            ('Almgren & Chriss 2001 · Optimal execution of portfolio transactions (Journal of Risk)', 'https://doi.org/10.21314/JOR.2001.041'),
            ('Bertsimas & Lo 1998 · Optimal control of execution costs', 'https://doi.org/10.1016/S1386-4181(97)00012-8'),
            ('Gatheral 2010 · No-dynamic-arbitrage and market impact', 'https://doi.org/10.1080/14697680903373692'),
        ],
        "terms": [
            ('Efficient frontier of execution', "The set of trading schedules with the lowest expected cost for each level of cost variance, traced by varying the trader's risk aversion."),
            ('Temporary impact', 'The price concession paid only on the shares traded in an interval, growing with the rate of trading, which does not affect later prices.'),
            ('Permanent impact', 'The lasting shift in price caused by trading, which every later share pays; in the linear model its total cost does not depend on the schedule.'),
        ],
    },
    {
        "id": '29.6',
        "part": 2,
        "title": 'TWAP, VWAP and POV against implementation shortfall: benchmarks and their games',
        "objective": 'Run TWAP, VWAP and participation schedules on the same parent order, measure each against arrival and VWAP, and decompose implementation shortfall into delay, execution, opportunity and fee costs.',
        "principle": r"""Lesson 5.14 built TWAP, VWAP and participation schedules with caps and carry-forward rules. Lesson 5.36 added the unfilled remainder to transaction-cost analysis. This lesson puts the schedules side by side on one parent order, measures them against competing benchmarks, and asks which benchmark a schedule can game.

**Benchmarks answer different questions.** A benchmark is a price you would have been happy with, fixed at a stated time.
- **Decision price** $P_d$, when the portfolio manager decided. Against it you measure the whole cost of implementing the idea.
- **Arrival price** $P_a$, the mid when the order reached the desk. Against it you measure the trading desk alone.
- **Interval VWAP** $\bar P=\sum_i P_iV_i/\sum_iV_i$, the volume-weighted average price of the market's trades over the horizon. Against it you measure how well the fills tracked the day's trading.
- **Close.** It suits funds that are valued at the close, and it says little about trading skill.

**Schedules.** Split the horizon into $N$ intervals, and let $V_i$ be the other participants' volume in interval $i$.
- **TWAP:** $q_i=X/N$. It ignores volume.
- **VWAP:** $q_i=X\,\hat f_i$, where $\hat f_i$ is the *forecast* share of volume in interval $i$, because the actual share is known only afterwards.
- **POV** at rate $\rho$ of total volume, which includes your own prints: $q_i=\rho\,(V_i+q_i)$, so $q_i=\tfrac{\rho}{1-\rho}V_i$, capped by the remaining quantity. POV follows realized volume, so it finishes early on busy days and leaves shares unfilled on quiet ones.
- **Arrival-price, or implementation-shortfall, algorithms** front-load according to a cost–risk trade-off like the Almgren–Chriss trajectory of Lesson 29.5.

**Perold's implementation shortfall.** Perold (1988) compares the real portfolio with a paper portfolio that trades the full $X$ shares at the decision price at no cost. Implementation shortfall is the paper portfolio's profit minus the real one's. For a buy with fills $q_i$ at prices $p_i$, $X_e=\sum q_i$ shares executed, fees $F$, and a price $P_{\text{end}}$ at which unfilled shares are valued, the now-standard decomposition building on Perold (1988) splits it exactly into four parts:
$$\text{IS}=\underbrace{X_e(P_a-P_d)}_{\text{delay}}+\underbrace{\sum_i q_i\,(p_i-P_a)}_{\text{execution}}+\underbrace{(X-X_e)(P_{\text{end}}-P_d)}_{\text{opportunity}}+\underbrace{F}_{\text{fees}} .$$
The delay and execution terms together equal $\sum q_ip_i-X_eP_d$, and the four terms add up to $X(P_{\text{end}}-P_d)$ minus the real portfolio's profit. Divide by $XP_d$ to quote IS in basis points. A schedule that trades less cannot hide its cost: what it saves in execution, it pays in opportunity cost if the price runs away.

**The VWAP benchmark and its weaknesses.** Berkowitz, Logue and Noser (1988) proposed measuring an institution's trading cost against the day's volume-weighted average price. That benchmark is easy to compute and hard to beat by luck, but it has three well-known weaknesses.
- **Self-reference.** Your own fills are part of the market's VWAP. An order that is 40% of the day's volume drags the benchmark toward its own average and scores close to zero, whatever it cost.
- **Blind to timing.** VWAP moves with the market. A buy in a stock that rises all day can match VWAP exactly while paying 100 bps against arrival.
- **Blind to completion.** If VWAP is measured only over the period in which fills occurred, an order that stops early, or never finishes, is not charged for the shares left behind.

**What each benchmark invites.** Every benchmark can be gamed by whoever controls the dimension it ignores.
- A broker paid on VWAP has no reason to finish a buy early in a rising market. It tracks the curve and lets arrival cost grow.
- An arrival benchmark is only as honest as its timestamp. Whoever records "arrival" late, after an adverse move, shrinks the measured cost.
- A close benchmark invites trading into the close, and trading in order to move the closing price can constitute manipulation.

Report against a pre-trade benchmark, record timestamps in the order-management system rather than letting the executor supply them, and show the opportunity cost.

**POV's feedback.** Because POV trades a fixed fraction of what prints, it speeds up exactly when volume surges, and volume surges in stress. If other algorithms also key on volume, each one's prints raise the volume the others see. A participation algorithm needs a price limit and an absolute size cap, as Lesson 5.14 argued.

**Beyond schedules.** Obizhaeva and Wang (2013) model a limit order book that refills at a finite speed after it is depleted. The optimal strategy is then a discrete block at the start, continuous trading through the middle, and a block at the end. Its shape depends on how quickly liquidity replenishes, which neither TWAP nor VWAP uses.

**Evidence.** Synthetic experiment: the volumes, prices, cost model and volume forecast are fictional, so the rankings show how the benchmarks behave, not how real algorithms perform. The shortfall decomposition itself is an exact accounting identity.""",
        "case": r"""Cedar Capital's portfolio manager decides to buy 60,000 CDRX shares when the price is IDR 5,990, the decision price. When the order reaches the desk the mid is IDR 6,000, the arrival price. The desk will trade over 6 intervals. Other participants trade 90,000, 70,000, 50,000, 60,000, 80,000 and 150,000 shares in the six intervals, 500,000 in total, at interval average prices of 6,010, 6,030, 6,045, 6,040, 6,060 and 6,075. The market's VWAP is therefore IDR 6,047.40. The desk's cost model says that a child order fills at the interval's average price plus IDR 150 times $q_i/V_i$, its size relative to other participants' volume, and fees are 10 bps of traded value. Unfilled shares are valued at the close of IDR 6,090.

**Step 1: the three schedules.**
- **TWAP** buys 10,000 shares per interval. Its participation, the share of total volume $q_i/(V_i+q_i)$, runs from 6.25% in the busy last interval to 16.67% in the quiet third interval.
- **VWAP** uses a forecast profile of 20%, 15%, 12%, 13%, 15% and 25%, so it buys 12,000, 9,000, 7,200, 7,800, 9,000 and 15,000 shares. Its participation stays between 9.09% and 12.59%.
- **POV** at 10% of total volume buys $\tfrac{0.1}{0.9}V_i$, rounded down to whole lots: 10,000, 7,700, 5,500, 6,600, 8,800 and 16,600 shares. That is 55,200 in all, leaving 4,800 unfilled.

**Step 2: average prices and slippage.**
- **TWAP** averages IDR 6,063.64: 106.07 bps above arrival and 26.86 bps above VWAP.
- **VWAP** averages IDR 6,063.15: 105.25 bps above arrival and 26.05 bps above VWAP.
- **POV** averages IDR 6,063.94: 106.57 bps above arrival and 27.35 bps above VWAP, with 4,800 shares unfilled.

The VWAP schedule wins narrowly on both measures, because it avoided TWAP's 16.67% participation in the quiet third interval. The striking number is the gap between the benchmarks: about 26 bps against VWAP and 106 bps against arrival. Most of the cost is the market's own rise, from 6,000 at arrival to 6,075 in the last interval, which the VWAP benchmark absorbs and the arrival benchmark charges.

**Step 3: self-reference.** If TWAP's own 60,000 shares are included in the VWAP, the benchmark rises to IDR 6,049.14 and TWAP's slippage falls from 26.86 to 23.97 bps. Nothing about the execution changed.

**Step 4: the shortfall decomposition for POV.** The paper portfolio buys 60,000 shares at 5,990, a notional of IDR 359.4 million.
- **Delay:** $X_e(P_a-P_d)=55{,}200\times(6{,}000-5{,}990)$, which is IDR 552,000, or 15.36 bps.
- **Execution:** $\sum q_i(p_i-P_a)$, which is IDR 3,529,626.67, or 98.21 bps.
- **Opportunity:** $(X-X_e)(P_{\text{end}}-P_d)=4{,}800\times(6{,}090-5{,}990)$, which is IDR 480,000, or 13.36 bps.
- **Fees:** 10 bps of the IDR 334.7 million executed, IDR 334,729.63, or 9.31 bps.

The total is IDR 4,896,356.29, or 136.24 bps. The paper-portfolio check gives the same total: the paper profit $X(P_{\text{end}}-P_d)$ minus the real portfolio's profit at the close. TWAP's and VWAP's full shortfalls, which have no opportunity cost, are 133.06 and 132.24 bps. POV looked only slightly worse on execution and is the worst on implementation shortfall, because the shares it never bought rose by IDR 100 against the decision price.""",
        "workflow": r"""**Tools.** Keep fills, schedules and benchmarks in one pandas frame per parent order, and compute every benchmark from timestamps recorded by the order-management system:

```python
import numpy as np
import pandas as pd

def shortfall(fills, X, P_d, P_a, P_end, fee_rate):
    # fills: DataFrame with columns qty, price (one row per child fill of a buy order)
    Xe = fills["qty"].sum()
    traded = (fills["qty"] * fills["price"]).sum()
    parts = pd.Series({
        "delay": Xe * (P_a - P_d),
        "execution": traded - Xe * P_a,
        "opportunity": (X - Xe) * (P_end - P_d),
        "fees": fee_rate * traded,
    })
    paper_minus_real = X * (P_end - P_d) - (Xe * P_end - traded - parts["fees"])
    assert np.isclose(parts.sum(), paper_minus_real)
    return parts, parts / (X * P_d) * 1e4                 # currency and bps of paper notional

market_vwap = (tape["price"] * tape["qty"]).sum() / tape["qty"].sum()
others = tape[~tape["trade_id"].isin(fills["trade_id"])]   # VWAP excluding our own prints
vwap_ex_own = (others["price"] * others["qty"]).sum() / others["qty"].sum()
```

For a volume forecast, average the intraday share of volume per bucket over the previous 20 to 60 sessions, for example `hist.groupby("bucket")["share"].mean()`. Never use today's realized profile, which is the hindsight error Lesson 5.14 warned about.

**Diagnostics.**
- Report every strategy against arrival and against VWAP, both including and excluding your own prints, together with the fill rate.
- Check that delay, execution, opportunity and fees add up to the paper-minus-real figure on every order. A gap means a missing fill or fee.
- Aggregate over many orders, in basis points weighted by notional, and give the standard error. A single order's slippage is dominated by the market's move.
- Regress shortfall on the market's return over the horizon. A schedule that looks good only when the market falls during buys is lucky, not skilled.
- For POV, log the realized participation per interval and how often the size or price limits bound.

**Failure modes.**
- Ranking brokers on VWAP slippage while the portfolio manager pays arrival slippage.
- Excluding unfilled shares, which makes passive and participation algorithms look cheap precisely when the price runs away.
- Valuing the opportunity cost at a price chosen after the fact. Fix $P_{\text{end}}$ in the policy, for example the close of the last day of the order.
- POV without a price limit in a falling market. Higher volume means faster selling into the decline.
- Letting the executing broker supply the arrival timestamp.

**When the model fails.** The VWAP schedule is only as good as its volume forecast. Hold every price and every other interval of the worked example fixed, but let other participants trade only 50,000 shares in the last interval instead of 150,000. The schedule still buys a quarter of the order, 15,000 shares, there. Its participation in that interval jumps from the planned 9.09% to 23.08%, and the cost model charges IDR 45.00 a share of impact instead of 15.00. Its average price rises to IDR 6,070.65, and its slippage against the new market VWAP of 6,040.50 nearly doubles, from 26.05 to 49.91 bps. TWAP, which ignored the forecast, now does better at 43.83 bps: the ranking of Step 2 flips on one interval's volume. Realized participation, logged per interval as the diagnostics advise for POV, shows the problem while that interval is still trading. Compare cumulative volume with the forecast curve in real time and cap participation near the plan's level; any shares left over then appear as opportunity cost, where the four-part shortfall charges them openly.

**What to report.** Give the decision, arrival and end prices with their timestamps and sources, the schedule and its participation by interval, the fill rate, slippage against arrival and against VWAP (stating whether own prints are excluded), and the four-part shortfall in currency and basis points of paper notional.""",
        "formula": '\\text{IS}=X_e(P_a-P_d)+\\sum_i q_i(p_i-P_a)+(X-X_e)(P_{\\text{end}}-P_d)+F,\\qquad \\bar P=\\frac{\\sum_i P_iV_i}{\\sum_i V_i},\\qquad q_i^{\\text{POV}}=\\frac{\\rho}{1-\\rho}V_i',
        "language": 'python',
        "code": r"""# Parent buy of 60,000 CDRX shares over 6 intervals.
X = 60000
V = [90000, 70000, 50000, 60000, 80000, 150000]   # other participants' volume
P = [6010, 6030, 6045, 6040, 6060, 6075]          # interval average prices (IDR)
fc = [0.20, 0.15, 0.12, 0.13, 0.15, 0.25]         # forecast volume profile
P_d = 5990.0      # decision price
P_a = 6000.0      # arrival price
P_end = 6090.0    # close, values unfilled shares
k = 150.0         # IDR of impact per unit of q/V, own shares per share traded by others
fee = 0.0010      # 10 bps of traded value
rho = 0.10        # POV rate of total volume

num = 0.0
den = 0.0
for i in range(6):
    num += P[i] * V[i]
    den += V[i]
vwap = num / den
print("Market VWAP excluding own trades:", round(vwap, 2))

def run(mode):
    remaining = X
    executed = 0.0
    traded = 0.0
    max_part = 0.0
    for i in range(6):
        q = X / 6
        if mode == 1:
            q = X * fc[i]
        if mode == 2:
            q = (rho / (1 - rho) * V[i]) // 100 * 100
        q = min(q, remaining)
        pf = P[i] + k * q / V[i]
        executed += q
        traded += q * pf
        remaining -= q
        max_part = max(max_part, q / (V[i] + q))   # participation: share of total volume
    return [executed, traded, max_part]

names = ["TWAP", "VWAP", "POV"]
paper = X * P_d
for mode in range(3):
    r = run(mode)
    ex = r[0]
    avg = r[1] / ex
    delay = ex * (P_a - P_d)
    execution = r[1] - ex * P_a
    opp = (X - ex) * (P_end - P_d)
    fees = fee * r[1]
    total = delay + execution + opp + fees
    print(names[mode], "average price:", round(avg, 2))
    print(names[mode], "slippage vs arrival (bps):", round((avg - P_a) / P_a * 10000, 2))
    print(names[mode], "slippage vs VWAP (bps):", round((avg - vwap) / vwap * 10000, 2))
    print(names[mode], "highest participation:", round(r[2], 4))
    print(names[mode], "unfilled shares:", int(X - ex))
    print(names[mode], "implementation shortfall (bps):", round(total / paper * 10000, 2))
    if mode == 0:
        incl = (num + r[1]) / (den + ex)
        print("VWAP including TWAP's own fills:", round(incl, 2))
        print("TWAP slippage vs VWAP incl. own fills (bps):", round((avg - incl) / incl * 10000, 2))
    if mode == 2:
        print("POV shares bought:", int(ex))
        print("POV delay cost (IDR):", round(delay, 2))
        print("POV execution cost (IDR):", round(execution, 2))
        print("POV opportunity cost (IDR):", round(opp, 2))
        print("POV fees (IDR):", round(fees, 2))
        print("POV total shortfall (IDR):", round(total, 2))
        print("POV delay (bps):", round(delay / paper * 10000, 2))
        print("POV execution (bps):", round(execution / paper * 10000, 2))
        print("POV opportunity (bps):", round(opp / paper * 10000, 2))
        print("POV fees (bps):", round(fees / paper * 10000, 2))
        real_profit = ex * P_end - r[1] - fees
        print("Paper minus real profit (IDR):", round(X * (P_end - P_d) - real_profit, 2))

# When the model fails: the closing volume does not arrive. Prices and the other intervals are unchanged.
V2 = [90000, 70000, 50000, 60000, 80000, 50000]
num2 = 0.0
den2 = 0.0
for i in range(6):
    num2 += P[i] * V2[i]
    den2 += V2[i]
vwap2 = num2 / den2
print("Thin close, market VWAP:", f"{vwap2:.2f}")
for mode in range(2):
    traded2 = 0.0
    for i in range(6):
        q = X / 6
        if mode == 1:
            q = X * fc[i]
        traded2 += q * (P[i] + k * q / V2[i])
    avg2 = traded2 / X
    print("Thin close,", names[mode], "average price:", f"{avg2:.2f}")
    print("Thin close,", names[mode], "slippage vs VWAP (bps):", f"{(avg2 - vwap2) / vwap2 * 10000:.2f}")
print("VWAP schedule participation in the last interval, as planned:", f"{X * fc[5] / (V[5] + X * fc[5]):.4f}")
print("Thin close, VWAP schedule participation in the last interval:", f"{X * fc[5] / (V2[5] + X * fc[5]):.4f}")
print("VWAP schedule impact in the last interval, as planned (IDR per share):", f"{k * X * fc[5] / V[5]:.2f}")
print("Thin close, VWAP schedule impact in the last interval (IDR per share):", f"{k * X * fc[5] / V2[5]:.2f}")""",
        "expected": None,
        "task": "The portfolio manager now sells 60,000 CDRX shares. Decision price IDR 6,100, arrival IDR 6,090, close IDR 5,980. Other participants trade 80,000, 60,000, 40,000, 50,000, 70,000 and 100,000 shares at interval average prices of 6,080, 6,060, 6,050, 6,040, 6,020 and 6,000. Use the same forecast profile, impact model (a sell fills at the interval price minus IDR 150 × q/V), 10 bps fees and POV at 10% of total volume with whole lots. For TWAP, VWAP and POV, report the average price, slippage against arrival and against the market VWAP in bps (positive = cost, so arrival minus average for a sell), and unfilled shares; then give POV's four-part shortfall in IDR and bps of paper notional. Explain which schedule a broker paid on VWAP slippage would prefer, and which one the portfolio manager should prefer.",
        "solution": "The market VWAP is (Σ P_i V_i)/400,000 = IDR 6,038.50. TWAP sells 10,000 per interval and averages IDR 6,017.05: 119.78 bps below arrival and 35.52 bps below VWAP, all filled. VWAP sells 12,000, 9,000, 7,200, 7,800, 9,000 and 15,000 and averages IDR 6,016.53: 120.65 bps against arrival and 36.39 bps against VWAP, all filled; the forecast put a quarter of the order into the last, lowest-priced interval. POV sells 8,800, 6,600, 4,400, 5,500, 7,700 and 11,100 = 44,100 shares at an average of IDR 6,021.87: 111.86 bps against arrival and only 27.53 bps against VWAP, with 15,900 unfilled. POV's shortfall on the paper notional of 60,000 × 6,100 = IDR 366 million: delay 44,100 × (6,100 − 6,090) = IDR 441,000 (12.05 bps); execution Σq(6,090 − p) = IDR 3,004,315.00 (82.09 bps); opportunity 15,900 × (6,100 − 5,980) = IDR 1,908,000 (52.13 bps); fees IDR 265,564.68 (7.26 bps); total IDR 5,618,879.68, or 153.52 bps. TWAP's and VWAP's shortfalls are 145.84 and 146.71 bps. A broker paid on VWAP slippage prefers POV, which scores best against VWAP because it sold less while the price fell and VWAP does not charge the unsold shares. The portfolio manager should prefer TWAP here: it has the lowest implementation shortfall, because the 15,900 shares POV left behind lost IDR 120 each against the decision price. The ranking flips with the benchmark, which is why the benchmark must be fixed before the order is sent.",
        "questions": [
            ('A buy order for 10,000 shares has decision price 100.00 and arrival price 100.20. It fills 8,000 shares at an average of 100.50; the rest are cancelled, and the stock closes at 101.00. Fees are 80. What is the implementation shortfall, valuing unfilled shares at the close?', '6,080 (60.8 bps of paper notional)', '4,080 (40.8 bps of paper notional)', '6,480 (64.8 bps of paper notional)', 'Delay = 8,000 × 0.20 = 1,600; execution = 8,000 × 0.30 = 2,400; opportunity = 2,000 × (101.00 − 100.00) = 2,000; fees 80. Total 6,080, or 60.8 bps of the 1,000,000 paper notional. The figure 4,080 leaves out the opportunity cost of the 2,000 unfilled shares. The figure 6,480 charges the delay on all 10,000 shares, double-counting the unfilled 2,000, whose cost is already in the opportunity term.'),
            ('A POV algorithm targets 20% of total volume, including its own prints. In the next interval other participants trade 40,000 shares. How many shares should it trade there?', '10,000 shares', '8,000 shares', '6,667 shares', "With q = 0.2 × (40,000 + q), q = 0.2/0.8 × 40,000 = 10,000, which is 20% of the 50,000 total. The figure 8,000 is 20% of the others' volume only, a participation of 8,000/48,000 = 16.7% of the total. The figure 6,667 divides by 1 + ρ instead of 1 − ρ."),
            ("Your buy fills are 40% of a day's volume at an average of 6,050, while all other trades average 6,000. What is your slippage against the day's VWAP including your own trades, and against the VWAP of the other trades only?", '49.8 bps with own trades; 83.3 bps without', '83.3 bps with own trades; 49.8 bps without', '0 bps with own trades; 83.3 bps without', "Including your trades, VWAP = 0.4 × 6,050 + 0.6 × 6,000 = 6,020, so slippage is (6,050 − 6,020)/6,020 × 10^4 = 49.8 bps. Against the others' VWAP of 6,000 it is 50/6,000 × 10^4 = 83.3 bps. Self-reference pulls the benchmark toward you and hides 40% of the cost here; it reaches zero only when your trades are the whole volume."),
            ('A broker paid to beat interval VWAP receives a buy order in a stock that rises steadily all day. Which statement is correct?', 'Tracking the volume curve can meet VWAP while arrival cost grows', 'Tracking the volume curve also minimizes the cost against arrival', 'VWAP penalizes delay, so the broker will front-load the buying', 'VWAP rises with the market, so a schedule that follows the volume curve matches it no matter how far the price has moved since arrival; the portfolio manager pays the rise. Minimizing arrival cost in a rising market means buying earlier, which the VWAP benchmark does not reward. VWAP has no delay term at all, which is exactly its weakness.'),
        ],
        "references": [
            ('Perold 1988 · The implementation shortfall: paper versus reality', 'https://doi.org/10.3905/jpm.1988.409150'),
            ('Berkowitz, Logue & Noser 1988 · The total cost of transactions on the NYSE', 'https://doi.org/10.1111/j.1540-6261.1988.tb02591.x'),
            ('Obizhaeva & Wang 2013 · Optimal trading strategy and supply/demand dynamics', 'https://doi.org/10.1016/j.finmar.2012.09.001'),
        ],
        "terms": [
            ('Implementation shortfall', 'The profit of a paper portfolio that trades the whole order at the decision price, minus the profit of the real portfolio, including fees and the cost of unfilled shares.'),
            ('VWAP benchmark', "The volume-weighted average price of the market's trades over the order's horizon, used to judge how well fills tracked the day's trading."),
            ('Participation rate', 'The share of total traded volume, including your own prints, that a POV algorithm targets in each interval.'),
        ],
    },
    {
        "id": '29.7',
        "part": 2,
        "title": 'Adverse selection: Glosten–Milgrom, PIN, Avellaneda–Stoikov quotes and markouts',
        "objective": 'Derive Glosten–Milgrom quotes as conditional expectations, set Avellaneda–Stoikov inventory-aware quotes, compute PIN, and measure adverse selection on real fills with markouts.',
        "principle": r"""Lesson 5.40 skewed a market maker's quotes for inventory and warned that one-sided fills dominate spread capture. Lesson 29.3 measured the adverse-selection share of the spread after the fact. This lesson builds the models behind both. It shows why a dealer facing informed traders must quote a spread even with no costs at all, how an optimizing dealer sets quotes around its inventory, and how a desk measures whether its own fills are toxic.

**Glosten–Milgrom: quotes as conditional expectations.** Glosten and Milgrom (1985) take a value $V$ that is either $V_H$ or $V_L$, with prior probability $\theta$ of $V_H$. Each arriving trader is informed with probability $\mu$; an informed trader buys if $V=V_H$ and sells if $V=V_L$. An uninformed trader buys or sells with probability one half. A competitive, risk-neutral market maker earns zero expected profit on each trade, so it quotes
$$a=\mathbb{E}[V\mid\text{buy}],\qquad b=\mathbb{E}[V\mid\text{sell}].$$
The trader mix implies $\Pr(\text{buy}\mid V_H)=\mu+\tfrac{1-\mu}{2}$ and $\Pr(\text{buy}\mid V_L)=\tfrac{1-\mu}{2}$, and Bayes' rule then gives
$$a=\frac{\theta\,(1+\mu)V_H+(1-\theta)(1-\mu)V_L}{\theta(1+\mu)+(1-\theta)(1-\mu)},$$
and symmetrically for $b$. With $\theta=\tfrac12$ the spread is exactly $\mu(V_H-V_L)$. The spread exists with no order-processing or inventory cost at all: it is the price of trading with someone who may know more. After each trade the market maker replaces $\theta$ by its posterior. The quotes that apply after a buy condition on that buy too: the next ask is the expected value if the next trade is also a buy. Transaction prices form a martingale and converge to the true value as trades reveal it.

**PIN.** Easley, Kiefer, O'Hara and Paperman (1996) turn the same logic into an estimator from daily buy and sell counts. An information event occurs on a day with probability $\alpha$. Informed traders then arrive at rate $\mu$ on one side, and uninformed buyers and uninformed sellers each arrive at rate $\varepsilon$ every day. Fitting this Poisson mixture by maximum likelihood gives the probability that a given trade is informed:
$$\text{PIN}=\frac{\alpha\mu}{\alpha\mu+2\varepsilon}.$$
Many implementations generalize the model to separate buy and sell rates $\varepsilon_b$ and $\varepsilon_s$, which replaces the term $\varepsilon+\varepsilon$ in the denominator with $\varepsilon_b+\varepsilon_s$.
The likelihood is a mixture of products of Poisson terms. It overflows on busy days unless you factor it carefully, and its optimum is sensitive to starting values.

**VPIN.** Easley, López de Prado and O'Hara (2012) adapt the idea to high-frequency data. They split trading into buckets of equal volume $V$, classify each bucket's volume into buys and sells in bulk from the standardized price change, and compute $\text{VPIN}=\sum_{\tau=1}^{n}|V^S_\tau-V^B_\tau|/(nV)$, a measure of order-flow toxicity. Two cautions follow from its construction. The bulk classification depends on the bar size and on the volatility estimate, so VPIN inherits their choices. And because bulk classification turns a bar's standardized price change into a buy or sell share, any large price move relative to the volatility estimate registers as imbalance, whatever caused it. A high VPIN is therefore not by itself evidence of informed trading.

**Avellaneda–Stoikov: inventory-aware quotes.** Avellaneda and Stoikov (2008) model a dealer with exponential utility, risk aversion $\gamma$, inventory $q$ and horizon $T$. The mid follows $dS=\sigma\,dW$. Market orders hit a quote at distance $\delta$ from the mid at rate $Ae^{-k\delta}$. Their approximate solution has two parts.
- **A reservation price**, the dealer's indifference price for its inventory:
$$r=s-q\,\gamma\sigma^2(T-t).$$
A long dealer values the stock below the mid and quotes lower to sell.
- **A total spread around $r$:**
$$\delta^a+\delta^b=\gamma\sigma^2(T-t)+\frac{2}{\gamma}\ln\!\Big(1+\frac{\gamma}{k}\Big).$$
The first term pays for inventory risk. The second is set by how fast fills fall off with distance; as $\gamma\to0$ it tends to two times $k^{-1}$.

The formulas place quotes around $r$ without reference to the market's own best bid and offer. With a large inventory the model bid can reach the best offer, or the model ask the best bid. A practical quoter caps each quote at the opposite best, and the capped order is then marketable: it takes liquidity instead of providing it. For a short position this happens when the skew $|q|\gamma\sigma^2(T-t)$, less the model half-spread, exceeds the distance from the mid to the best offer.

The model has no informed traders. Adverse selection enters only through the inputs: if fills predict the next move, $\sigma$ and $k$ estimated from quiet periods are wrong exactly when it matters.

**Hasbrouck and the permanent part.** [Hasbrouck (1991)](https://doi.org/10.1111/j.1540-6261.1991.tb03749.x) estimates the information content of trades with a vector autoregression of quote revisions and signed trades. The long-run cumulative response of the quote midpoint to an unexpected trade is that trade's permanent price impact, the part that is information rather than noise.

**Markouts: the practitioner's measure.** For a fill on side $d$ ($+1$ for the desk's buy) at price $p$, the markout at horizon $h$ is
$$M_h=d\,(m_{t+h}-p).$$
At $h=0$ it is the half-spread captured. As $h$ grows it subtracts the move against you. Average it by size, by horizon and by counterparty or venue. A market maker whose markouts turn negative within seconds is being picked off; one whose markouts at its largest fills are the worst is selling liquidity to informed flow.

**Evidence.** Theoretical models: Glosten–Milgrom, the PIN model and Avellaneda–Stoikov are evaluated at assumed parameters; the six fills and their markouts are synthetic, and so is the news-window example in the workflow.""",
        "case": r"""Cedar Capital's desk makes markets in CDRX and wants to know what its spread pays for.

**Step 1: Glosten–Milgrom quotes.** The desk's model has $V_H=$ IDR 6,100 and $V_L=$ IDR 5,900 with $\theta=0.5$, and an informed share $\mu=0.3$. A buy arrives with probability 0.65 if the value is high and 0.35 if it is low. So
$$a=0.65\times6{,}100+0.35\times5{,}900=6{,}030.00,\qquad b=0.35\times6{,}100+0.65\times5{,}900=5{,}970.00,$$
a spread of IDR 60.00, which is $\mu(V_H-V_L)=0.3\times200$.

**Step 2: after one buy.** A buy arrives. The posterior is $\theta'=0.5\times0.65/0.5=0.65$, so the expected value is now 6,030, the old ask. The next ask applies only if the next trade is also a buy, so it conditions on both buys: $\Pr(V_H\mid\text{buy, buy})=0.65^2/(0.65^2+0.35^2)=0.775229$, so $a'=$ IDR 6,055.05. The new bid conditions on a buy followed by a sell, which cancel, so $b'=$ IDR 6,000.00. The mid moves to 6,027.52 and the spread narrows to 55.05, because the market maker is now more certain of the value. These are model values; on CDRX's IDR 25 grid the posted quotes would be rounded.

**Step 3: PIN.** From a fitted daily model with $\alpha=0.4$, $\mu=50$ informed trades per event day and $\varepsilon=40$ uninformed buys and 40 uninformed sells per day, PIN is $\alpha\mu/(\alpha\mu+2\varepsilon)=20/(20+80)=0.2000$. One trade in five is expected to be informed.

**Step 4: Avellaneda–Stoikov quotes.** The desk is long $q=2{,}000$ shares with 2 hours left in the session. Its inputs are $\sigma=$ IDR 30 per $\sqrt{\text{hour}}$, $\gamma=10^{-5}$ per IDR and $k=0.04$ per IDR. With the mid at 6,000:
- the inventory skew is $q\gamma\sigma^2(T-t)=2{,}000\times10^{-5}\times900\times2=36.00$, so $r=$ IDR 5,964.00;
- the spread is $\gamma\sigma^2(T-t)+\tfrac{2}{\gamma}\ln(1+\gamma/k)=0.018+49.994$, or IDR 50.01, close to the limit $\lim_{\gamma\to0}=2/k=50$ because risk aversion is small;
- the model quotes are 5,938.99 bid and 5,989.01 ask.

The ask sits below the mid, so the desk leans toward selling its inventory. Rounded to the nearest valid prices on the IDR 25 grid, the quotes become 5,950 and 6,000, centred on 5,975: the tick absorbs part of the IDR 36 skew.

**Step 5: markouts on six fills.** The desk's last six passive fills, all at a one-tick spread, are:
- buy 500 at 5,975;
- sell 300 at 6,000;
- buy 800 at 5,975;
- sell 400 at 6,025;
- buy 200 at 5,950;
- sell 600 at 6,000.

Each captured IDR 12.5 against the mid at the time of the fill. One second later the per-share markouts are 0, +12.5, −12.5, +12.5, +12.5 and −12.5. Five seconds later they are −12.5, +12.5, −25, 0, +25 and −25. Weighted by size over the 2,800 shares, the average markout is +12.50 at the fill, −2.23 after one second and −11.61 after five seconds, which is −19.35 bps of the IDR 6,000 price. The spread captured is gone within five seconds and then some. The two largest fills, 800 and 600 shares, have the worst five-second markouts, −25 each: on six fills that proves nothing, but it is the pattern of a desk selling liquidity to flow that predicts the next move, and it says which fills to examine first.""",
        "workflow": r"""**Tools.** Compute markouts by joining each fill to the mid at later times with `pandas.merge_asof`, and fit PIN by maximizing a log-likelihood written in logs with `scipy.special.gammaln` and `scipy.special.logsumexp`:

```python
import numpy as np
import pandas as pd
from scipy import optimize, special

def markouts(fills, quotes, horizons=("1s", "5s", "30s")):
    out = fills.sort_values("ts").copy()            # columns: ts, side (+1 buy), qty, price
    q = quotes.sort_values("ts")[["ts", "mid"]]
    for h in horizons:
        fut = out[["ts"]].assign(ts=out["ts"] + pd.Timedelta(h))
        m = pd.merge_asof(fut, q, on="ts", direction="backward")["mid"].to_numpy()
        out["mk_" + h] = out["side"] * (m - out["price"])
    return out

def pin_negloglik(params, B, S):
    a, d, mu, eb, es = params                          # alpha, P(bad news), rates
    lp = lambda k, lam: k * np.log(lam) - lam - special.gammaln(k + 1)
    no_news = np.log(1 - a) + lp(B, eb) + lp(S, es)
    good = np.log(a * (1 - d)) + lp(B, eb + mu) + lp(S, es)
    bad = np.log(a * d) + lp(B, eb) + lp(S, es + mu)
    return -special.logsumexp(np.vstack([no_news, good, bad]), axis=0).sum()

fit = optimize.minimize(pin_negloglik, x0=[0.4, 0.5, 50, 40, 40], args=(buys, sells),
                        bounds=[(1e-4, 1 - 1e-4)] * 2 + [(1e-4, None)] * 3, method="L-BFGS-B")
a, d, mu, eb, es = fit.x
pin = a * mu / (a * mu + eb + es)
```

Restart the PIN fit from several starting points and keep the best. The likelihood has local optima.

**Diagnostics.**
- Report markouts weighted by size, at several horizons, split by fill size, venue, time of day and order type. A curve that keeps falling past 30 seconds is information; one that recovers is temporary impact.
- Compare the markout at the longest horizon with the half-spread captured. If it is negative, quoting loses money before fees and rebates.
- For Avellaneda–Stoikov, estimate $k$ from your own fill rates at different distances, not from the book, and check that it is stable across volatility regimes.
- For PIN and VPIN, report the estimation window and the classification method, and test whether the measure predicts your markouts. If it does not, it adds nothing to your quoting.

**Failure modes.**
- Measuring markouts from the fill price at horizon zero only. Every passive fill then looks profitable by the half-spread.
- Treating a high PIN as proof of insider trading. The model's "informed" trader is anyone whose orders predict price moves, including fast arbitrageurs.
- Quoting the Avellaneda–Stoikov spread on a venue whose tick is larger than the spread. The grid, not the formula, then sets the quotes, as Step 4 showed.
- Fitting $\sigma$ on calm days and quoting through an event. Adverse selection is concentrated exactly where the inputs are stale.

**When the model fails.** The quotes of Step 1 are fair only if the informed share is the $\mu=0.3$ the desk assumed. Suppose a scheduled announcement doubles it to 0.6 for the next few trades, while the desk keeps quoting 6,030 and 5,970. A buy now arrives with probability 0.8 when the value is high, so the competitive quotes are 6,060.00 and 5,940.00, a spread of IDR 120.00. Each fill at the old quotes loses IDR 30.00 per share in expectation, on either side: half the quoted spread, or 50 bps of the price. The desk also learns too slowly. After a buy it moves its expected value to 6,030 when the trade justified 6,060, and its next ask of 6,055.05 sits below the 6,088.24 that two buys warrant at the higher informed share. Nothing in the quotes reveals the change, and a daily PIN averages it away. Markouts split by time window do reveal it: at fair quotes the long-horizon markout averages zero, and in the announcement window it falls to −30 per share. Split markouts by scheduled news as well as by size and venue, and widen or step back before the window, not after the loss.

**What to report.** Give the markout curve by horizon with size-weighted averages and confidence bands, the spread captured, the share of fills with negative five-second markouts, the inventory path, and the model inputs ($\sigma$, $\gamma$, $k$) with their estimation windows.""",
        "formula": 'a=\\mathbb{E}[V\\mid\\text{buy}],\\ b=\\mathbb{E}[V\\mid\\text{sell}],\\qquad \\text{PIN}=\\frac{\\alpha\\mu}{\\alpha\\mu+2\\varepsilon},\\qquad r=s-q\\gamma\\sigma^2(T-t),\\qquad \\delta^a+\\delta^b=\\gamma\\sigma^2(T-t)+\\frac2\\gamma\\ln\\Big(1+\\frac\\gamma k\\Big),\\qquad M_h=d\\,(m_{t+h}-p)',
        "language": 'python',
        "code": r"""from math import log

# Step 1-2: Glosten-Milgrom quotes before and after one buy.
VH = 6100.0
VL = 5900.0
theta = 0.5
mu = 0.3
pb_high = mu + (1 - mu) / 2      # P(buy | V_H)
pb_low = (1 - mu) / 2            # P(buy | V_L)

def ask(th):
    return (th * pb_high * VH + (1 - th) * pb_low * VL) / (th * pb_high + (1 - th) * pb_low)

def bid(th):
    return (th * pb_low * VH + (1 - th) * pb_high * VL) / (th * pb_low + (1 - th) * pb_high)

print("GM ask:", round(ask(theta), 2))
print("GM bid:", round(bid(theta), 2))
print("GM spread:", round(ask(theta) - bid(theta), 2))
post = theta * pb_high / (theta * pb_high + (1 - theta) * pb_low)
print("Posterior P(V_H) after a buy:", round(post, 4))
print("Expected value after a buy:", round(VL + (VH - VL) * post, 2))
print("GM ask after a buy:", round(ask(post), 2))
print("GM bid after a buy:", round(bid(post), 2))
print("GM spread after a buy:", round(ask(post) - bid(post), 2))

# Step 3: PIN.
alpha = 0.4
mu_inf = 50.0
eps = 40.0                       # uninformed buys per day, and uninformed sells per day
print("PIN:", round(alpha * mu_inf / (alpha * mu_inf + 2 * eps), 4))

# Step 4: Avellaneda-Stoikov reservation price and spread.
s = 6000.0
q = 2000.0
gamma = 0.00001
sigma = 30.0
tleft = 2.0
k = 0.04
skew = q * gamma * sigma * sigma * tleft
r = s - skew
spread = gamma * sigma * sigma * tleft + 2 / gamma * log(1 + gamma / k)
print("AS inventory skew (IDR):", round(skew, 2))
print("AS reservation price:", round(r, 2))
print("AS total spread:", round(spread, 4))
print("AS bid:", round(r - spread / 2, 2))
print("AS ask:", round(r + spread / 2, 2))
tick = 25
print("AS bid on the tick grid:", int((r - spread / 2) / tick + 0.5) * tick)
print("AS ask on the tick grid:", int((r + spread / 2) / tick + 0.5) * tick)

# Step 5: markouts for six passive fills.
side = [1, -1, 1, -1, 1, -1]
size = [500, 300, 800, 400, 200, 600]
price = [5975, 6000, 5975, 6025, 5950, 6000]
m0 = [5987.5, 5987.5, 5987.5, 6012.5, 5962.5, 5987.5]
m1 = [5975, 5987.5, 5962.5, 6012.5, 5962.5, 6012.5]
m5 = [5962.5, 5987.5, 5950, 6025, 5975, 6025]
tot = 0
a0 = 0.0
a1 = 0.0
a5 = 0.0
worst = 0.0
for i in range(6):
    k1 = side[i] * (m1[i] - price[i])
    k5 = side[i] * (m5[i] - price[i])
    print("Fill", i + 1, "markout at +1s:", k1)
    print("Fill", i + 1, "markout at +5s:", k5)
    tot += size[i]
    a0 += size[i] * side[i] * (m0[i] - price[i])
    a1 += size[i] * k1
    a5 += size[i] * k5
    worst = min(worst, k5)
print("Shares filled:", tot)
print("Size-weighted spread captured at the fill:", round(a0 / tot, 2))
print("Size-weighted markout at +1s:", round(a1 / tot, 2))
print("Size-weighted markout at +5s:", round(a5 / tot, 2))
print("Markout at +5s (bps of 6,000):", round(a5 / tot / 6000 * 10000, 2))
print("Worst +5s markout per share:", worst)

# When the model fails: around an announcement the informed share doubles to 0.6,
# while the desk keeps quoting the prices it set for mu = 0.3.
mu2 = 0.6
ph2 = mu2 + (1 - mu2) / 2        # P(buy | V_H) in the news window
pl2 = (1 - mu2) / 2              # P(buy | V_L) in the news window
print("News window, P(buy | V_H):", round(ph2, 2))
a2 = (theta * ph2 * VH + (1 - theta) * pl2 * VL) / (theta * ph2 + (1 - theta) * pl2)
b2 = (theta * pl2 * VH + (1 - theta) * ph2 * VL) / (theta * pl2 + (1 - theta) * ph2)
print("News window, competitive ask:", f"{a2:.2f}")
print("News window, competitive bid:", f"{b2:.2f}")
print("News window, competitive spread:", f"{a2 - b2:.2f}")
print("News window, expected loss per share at the old quotes:", f"{a2 - ask(theta):.2f}")
print("News window, loss (bps of 6,000):", f"{(a2 - ask(theta)) / 6000 * 10000:.2f}")
post2 = theta * ph2 / (theta * ph2 + (1 - theta) * pl2)
print("News window, expected value after a buy:", f"{VL + (VH - VL) * post2:.2f}")
post22 = post2 * ph2 / (post2 * ph2 + (1 - post2) * pl2)
print("News window, ask after a buy:", f"{VL + (VH - VL) * post22:.2f}")""",
        "expected": None,
        "task": 'A new CDRX setting. (1) Glosten–Milgrom with V_H = IDR 6,150, V_L = IDR 5,850, θ = 0.5 and μ = 0.4: compute the bid, ask and spread, then the quotes after one sell. (2) Avellaneda–Stoikov with the desk short 1,500 shares, the market at 5,975 bid and 6,025 offered (mid 6,000), γ = 2 × 10^-5 per IDR, σ = IDR 40 per √hour, one hour left and k = 0.05 per IDR: compute the reservation price, total spread, model quotes and the nearest quotes on the IDR 25 grid, capping each quote at the opposite best, and say whether either quote is marketable. (3) Markouts for four fills: sell 1,000 at 6,000 (mid 5,987.5 at the fill, 6,012.5 five seconds later); buy 400 at 5,975 (mid 5,987.5, then 6,000); sell 600 at 6,025 (mid 6,012.5, then 6,037.5); buy 200 at 6,000 (mid 6,012.5, then 6,000). Compute the size-weighted spread captured and five-second markout. Then explain what the markouts suggest about the flow the desk is trading against, and whether the Avellaneda–Stoikov quotes respond to it.',
        "solution": "(1) P(buy | V_H) = 0.4 + 0.6/2 = 0.7 and P(buy | V_L) = 0.3, so the ask is 0.7 × 6,150 + 0.3 × 5,850 = IDR 6,060.00 and the bid IDR 5,940.00, a spread of 120.00 = 0.4 × 300. After a sell the posterior is θ' = 0.3, so the expected value is 5,940, the old bid. The next bid applies only if the next trade is also a sell, so it conditions on both sells: P(V_H) = 0.09/(0.09 + 0.49) = 0.1552, so the bid is IDR 5,896.55; the new ask conditions on a sell and a buy, which cancel, so it is IDR 6,000.00. The spread narrows to 103.45. (2) The skew is qγσ²(T − t) = −1,500 × 2 × 10^-5 × 1,600 × 1 = −48, so r = IDR 6,048.00. The spread is 0.032 + 10^5 × ln(1.0004) = IDR 40.02, so the model quotes are 6,027.99 bid and 6,068.01 ask, and the nearest grid prices are 6,025 and 6,075. The bid of 6,025 equals the best offer, so after capping it is marketable: it buys at 6,025 at once instead of resting. That happens because the skew less the model half-spread, 48 − 20.01 = 27.99, exceeds the 25 from the mid to the best offer. The short desk is told to cover by taking liquidity, a cost (paying the spread and any fee) that the model, built for resting quotes, does not price. (3) Each fill captured 12.5. Five-second markouts are −12.5, +25, −12.5 and 0 per share; weighted by size over 2,200 shares the average is −4.55, or −7.58 bps of 6,000, against 12.50 captured at the fill. Both sells were followed by a rise, so the desk's sells are adversely selected: it is selling to buyers who push the price up. Avellaneda–Stoikov responds only through inventory: the more the desk sells, the more short it gets and the higher it quotes. It has no term for the information in the flow itself, so the desk has to raise σ, lower k or widen by hand when markouts on one side turn negative.",
        "questions": [
            ('In a Glosten–Milgrom market, the value is 110 or 90 with equal prior probability, and 20% of traders are informed. Uninformed traders buy or sell with equal probability. What are the competitive bid and ask?', 'Bid 98, ask 102', 'Bid 99, ask 101', 'Bid 90, ask 110', 'P(buy | 110) = 0.2 + 0.8/2 = 0.6 and P(buy | 90) = 0.4, so the ask is E[V | buy] = 0.6 × 110 + 0.4 × 90 = 102, and by symmetry the bid is 98: a spread of 0.2 × 20 = 4. The pair 99/101 halves the informed share. The pair 90/110 assumes every trader is informed, in which case no one would trade with the market maker at all.'),
            ('An Avellaneda–Stoikov market maker is short 5 units (q = −5), with mid s = 100, γ = 0.1, σ = 2 per √unit of time, T − t = 0.5 and k = 1.5. What are its reservation price and total spread?', 'r = 101.0; spread 1.49', 'r = 99.0; spread 1.49', 'r = 101.0; spread 0.20', 'r = s − qγσ²(T − t) = 100 + 5 × 0.1 × 4 × 0.5 = 101.0: a short dealer values the stock above the mid and quotes higher to buy back. The spread is γσ²(T − t) + (2/γ)ln(1 + γ/k) = 0.2 + 20 ln(1.0667) = 0.2 + 1.29 = 1.49. r = 99.0 flips the sign of the inventory term; a spread of 0.20 keeps only the inventory-risk part of the spread.'),
            ('A fitted PIN model has an information-event probability α = 0.3, an informed arrival rate μ = 60 trades per event day, and uninformed buy and sell rates of 45 each per day. What is PIN?', '0.167', '0.400', '0.286', "PIN = αμ/(αμ + 2ε) = 18/(18 + 90) = 0.167. The figure 0.400 ignores α and treats every day as an event day, 60/150. The figure 0.286 counts only one side's uninformed traders, 18/(18 + 45)."),
            ("A market maker's passive buy of 1,000 CDRX shares fills at 5,975 when the mid is 5,987.5. Five seconds later the mid is 5,950. What is the five-second markout per share, and what does it contain?", '−25: 12.5 captured, then 37.5 lost', '+12.5: the half-spread was captured', '−37.5: the mid fell 37.5 after the fill', "The markout is d(m − p) = +1 × (5,950 − 5,975) = −25 per share. It nets the 12.5 half-spread captured at the fill (5,987.5 − 5,975) against the mid's 37.5 fall after it. Reporting +12.5 measures only at the fill, which makes every passive fill look profitable. Reporting −37.5 measures from the mid and ignores the spread that was earned."),
        ],
        "references": [
            ('Glosten & Milgrom 1985 · Bid, ask and transaction prices in a specialist market with heterogeneously informed traders', 'https://doi.org/10.1016/0304-405X(85)90044-3'),
            ("Easley, Kiefer, O'Hara & Paperman 1996 · Liquidity, information, and infrequently traded stocks", 'https://doi.org/10.1111/j.1540-6261.1996.tb04074.x'),
            ("Easley, López de Prado & O'Hara 2012 · Flow toxicity and liquidity in a high-frequency world", 'https://doi.org/10.1093/rfs/hhs053'),
            ('Avellaneda & Stoikov 2008 · High-frequency trading in a limit order book', 'https://doi.org/10.1080/14697680701381228'),
        ],
        "terms": [
            ('Markout', "The signed change from a fill's price to the mid some time later; negative values mean the price moved against the side that provided liquidity."),
            ('Probability of informed trading (PIN)', 'The model probability that a given trade comes from an informed trader, estimated from daily counts of buys and sells.'),
            ('Reservation price', "A market maker's indifference price for its current inventory: the mid shifted against the position by inventory, risk aversion, variance and time left."),
        ],
    },
    {
        "id": '29.8',
        "part": 2,
        "title": 'Optimal order routing: Reg NMS, best execution and the Cont–Kukanov split',
        "objective": 'State what Rule 611, Rule 606 and FINRA Rule 5310 require, and split a parent order between marketable and passive orders across venues by minimizing expected cost plus a shortfall penalty.',
        "principle": r"""Every earlier lesson in this course assumed one book. IDX matches regular-market orders in its own trading system, JATS, but a U.S. stock trades on many exchanges and off-exchange venues at once. The choice of venue changes the price, the fee, the chance of a fill and who sees the order. This lesson covers the U.S. rules that frame that choice and the optimization a smart order router solves inside them. Nothing here is legal advice; read the linked rule texts before relying on any statement about them.

**Rule 611, the Order Protection Rule.** Under Regulation NMS, Rule 611(a)(1) requires a *trading center* to establish, maintain and enforce written policies and procedures reasonably designed to prevent trade-throughs, on that trading center, of protected quotations in NMS stocks, unless an exception applies. Rule 611(a)(2) requires it to surveil regularly whether those procedures work and to remedy deficiencies promptly. [Rule 600 (17 CFR 242.600)](https://www.law.cornell.edu/cfr/text/17/242.600) defines a trade-through as the purchase or sale of an NMS stock during regular trading hours, as principal or agent, at a price lower than a protected bid or higher than a protected offer. A protected bid or offer is an automated quotation, displayed by an automated trading center and disseminated under an effective national market system plan, that is the best bid or best offer of a national securities exchange or a national securities association. Rule 611(b) lists the exceptions. Among them:
- the displaying trading center was experiencing a failure, material delay or malfunction of its systems;
- a protected bid was priced higher than a protected offer, a crossed market;
- the trade was the execution of an intermarket sweep order, or the trading center simultaneously routed such orders against the full displayed size of every protected quotation traded through;
- the displaying trading center had shown, within one second before the execution, a best bid or offer equal to or inferior to the trade-through price.

Three consequences matter for a router. The rule obliges trading centers to keep procedures; it does not require a broker to send each order to the best price. It protects top-of-book quotations, not the depth behind them. And a router that takes several price levels at once marks its orders as intermarket sweep orders, sweeping the better-priced protected quotes at the same time. As of 2026, the SEC has proposed rescinding Rule 611 (proposal of 11 June 2026, [Release 34-105655](https://www.sec.gov/files/rules/proposed/2026/34-105655.pdf)); the rule still applies.

**Rule 606, routing disclosure.** Rule 606(a) requires every broker-dealer to publish a quarterly report, broken down by month, on its routing of non-directed held orders in NMS stocks, with S&P 500 stocks reported separately, and of non-directed customer orders in NMS options. It names the ten venues that received the most non-directed orders and any venue that received five percent or more, with the share of orders routed to each. For each of those venues it gives the net payment for order flow and profit-sharing received and the transaction fees paid and rebates received, in total and per share, for market, marketable limit, non-marketable limit and other orders. It is due within one month after the quarter and stays posted for three years. Rule 606(b) adds reports to individual customers on request.

**FINRA Rule 5310, best execution.** A member handling a customer order must use reasonable diligence to find the best market for the security and trade there, so that the resulting price is as favorable as possible under prevailing market conditions. The rule's factors are the character of the market (price, volatility, relative liquidity and pressure on communications), the size and type of the transaction, the number of markets checked, the accessibility of the quotation, and the terms and conditions of the order.

Under Supplementary Material .09, members that route or internalize customer orders without reviewing each order individually must conduct regular and rigorous reviews of execution quality, at a minimum quarterly, security by security and by order type. The reviews compare factors such as price improvement, the likelihood of execution of limit orders, speed, transaction costs and any internalization or payment-for-order-flow arrangements. When the review finds material differences, the member must change its routing or justify not doing so. As of 2026, FINRA is reviewing its best-execution guidance ([Regulatory Notice 26-15](https://www.finra.org/rules-guidance/notices/26-15)).

**Routing as an allocation problem.** Cont and Kukanov (2017) formalize order placement. To buy $X$ shares within a short horizon, choose a market order $M$ and limit orders $L_1,\dots,L_K$ on $K$ venues. A limit order on venue $k$ sits behind a queue $Q_k$. If $\xi_k$ shares trade against that price level during the horizon, the order fills $\min\big((\xi_k-Q_k)^+,L_k\big)$. With half-spread $h$, take fee $f$, rebates $r_k$, and penalties $\lambda_u$ and $\lambda_o$ for falling short of or exceeding $X$, the cost is
$$C=(h+f)M-\sum_k (h+r_k)\,\text{filled}_k+\lambda_u\,(X-A)^+ +\lambda_o\,(A-X)^+,$$
where $A$ is the total filled. The authors show that the expected cost is convex in the allocation and compute the optimal split. For several venues they estimate it from historical order flow with a stochastic-approximation algorithm. The trade-off is plain: a passive share earns the half-spread and a rebate when it fills, and pays the penalty when it does not.

**The marginal condition.** Set $\lambda_o$ aside. The marketable part costs more per share the more it takes, so its cost is convex in $M$. On venue $k$, the next passive share fills with probability $p_k(L_k)=\Pr(\xi_k-Q_k>L_k)$, which falls as $L_k$ grows. That share adds
$$\lambda_u-(h+r_k+\lambda_u)\,p_k(L_k)$$
to the expected cost, an amount that rises with $L_k$. The optimum gives each share to its cheapest use: it posts on venue $k$ while this marginal cost is below that of the next marketable share. Long queues, fast price moves and latency lower $p_k$ and push the split toward marketable orders. Because venues differ in rebates and in where $p_k$ drops, splitting a passive total in fixed proportions is generally not optimal.

**Evidence.** Theoretical model on synthetic scenarios: the Cont–Kukanov cost is evaluated on fictional venues, quotes and outflow scenarios. The rule statements come from the cited rule texts, not from data.""",
        "case": r"""Cedar Capital must buy 10,000 shares of a fictional NMS stock quoted at USD 50.00 bid and 50.01 offered, a mid of 50.005, within the next two minutes. Three fictional venues display:
- **Level 1 asks at 50.01:** A 3,000 shares, B 2,500 and C 2,000.
- **Level 2 asks at 50.02:** A 4,000, B 3,000 and C 1,000.
- **Take fees per share:** A USD 0.0030 (under the cap in force in 2026), B 0.0025 and C 0.0010.
- **Maker rebates per share:** A USD 0.0020 and B 0.0015; C charges makers USD 0.0005, a rebate of −0.0005.

A passive buy at 50.00 would queue behind 6,000 shares on A, 3,000 on B and 1,500 on C. The desk's two-minute outflow scenarios at the bid, each with probabilities 0.3, 0.4 and 0.3, are: A 3,000, 8,000 or 14,000 shares; B 2,000, 5,000 or 9,000; C 1,000, 3,000 or 5,000. Shares still unfilled after two minutes must be bought at an all-in expected cost of $\lambda_u=$ USD 0.02 per share above the mid, covering the spread, the fee and the expected adverse move. All costs are measured against the mid.

**Step 1: the greedy all-marketable route.** Rank displayed liquidity by price plus fee: C, B and A at 50.01 cost 0.006, 0.0075 and 0.008 above the mid; then C, B and A at 50.02 cost 0.016, 0.0175 and 0.018. Buying 10,000 shares takes all 7,500 at 50.01, then 1,000 on C and 1,500 on B at 50.02. The cost is USD 97.00, or 1.94 bps of the order's value at the mid. Because every protected offer at 50.01 is taken before any share at 50.02, the second level does not trade through. A router that sends both levels at once marks those orders as intermarket sweep orders.

**Step 2: what a passive share is worth.** On A, the first 2,000 posted shares fill unless outflow is in the lowest scenario, so $p=0.7$. Each costs $\lambda_u-(h+r_A+\lambda_u)\,p=0.02-0.027\times0.7$, or USD 0.0011, in expected terms. On B the first 2,000 shares also fill with probability 0.7, at USD 0.00145 each; on C the first 1,500 do, at USD 0.00285, because C charges makers. Beyond those amounts the fill probability falls to 0.3, and a further passive share costs at least USD 0.0119, more than any marketable share at 50.01.

**Step 3: the optimal split.** Giving each 100-share lot to its cheapest use, the router:
- posts 2,000 shares on A, 2,000 on B and 1,500 on C;
- sends 4,500 marketable, all filled at 50.01 on C and B for USD 30.75.

The passive orders are expected to fill 1,400, 1,400 and 1,050 shares, 3,850 in all, earning USD 23.625 in spread and rebates. The expected 1,650 unfilled shares cost USD 33.00 in penalty. The total expected cost is USD 40.125, or 0.80 bps, 58.6% below the greedy route. An exhaustive search over allocations gives the same answer, as convexity guarantees.

A common heuristic instead splits a passive total in proportion to each venue's expected excess outflow, $\mathbb{E}[(\xi_k-Q_k)^+]$. Its best total is also 5,500 shares, but split 2,400, 1,900 and 1,200, at USD 43.885: it posts on A past the point where A's fill probability drops, and it ignores rebates.

**Step 4: the penalty decides.** At $\lambda_u=$ USD 0.01, the optimum posts 6,500 shares on A, 2,000 on B and 1,500 on C and sends nothing marketable, at an expected cost of USD 14.925. At $\lambda_u=$ USD 0.04, it posts 2,000 on A and 2,000 on B, nothing on C, and sends 6,000 marketable, at USD 71.85. The split is only as good as the estimate of what waiting costs, and adverse selection (Lesson 29.7) enters there: passive buys fill most often when the price is falling.""",
        "workflow": r"""**Tools.** Estimate the outflow distribution per venue and time bucket from your own market-by-order replays (Lesson 29.1), not from displayed size. Then solve the split. Because the expected cost is convex, giving each lot to its cheapest use, as the worksheet does, finds the optimum on a lot grid. For continuous allocations, `scipy.optimize.minimize` on the expected cost, with bounds and a linear constraint, handles a few venues:

```python
import numpy as np
from scipy import optimize

h, lam_u, X = 0.005, 0.02, 10_000
reb = np.array([0.0020, 0.0015, -0.0005])
Q = np.array([6000, 3000, 1500])
xi = np.array([[3000, 8000, 14000], [2000, 5000, 9000], [1000, 3000, 5000]])   # outflow scenarios
pr = np.array([0.3, 0.4, 0.3])
book = [(0.006, 2000), (0.0075, 2500), (0.008, 3000), (0.016, 1000), (0.0175, 3000), (0.018, 4000)]

def market_cost(m):
    cost, left = 0.0, m
    for unit, size in book:                       # ranked by price plus take fee
        take = min(size, max(left, 0.0))
        cost, left = cost + take * unit, left - take
    return cost

def expected_cost(L):
    fills = (np.minimum(np.maximum(xi - Q[:, None], 0), L[:, None]) * pr).sum(axis=1)
    return market_cost(X - L.sum()) - ((h + reb) * fills).sum() + lam_u * (L - fills).sum()

res = optimize.minimize(expected_cost, x0=np.full(3, 1000.0), method="SLSQP",
                        bounds=[(0, X)] * 3, constraints=[{"type": "ineq", "fun": lambda L: X - L.sum()}])
print(res.x.round(-2), res.fun)
```

The objective is piecewise linear, so a gradient method can stall at a kink. Cross-check its answer against the lot-by-lot allocation.

**Diagnostics.**
- Track the realized fill rate and five-second markout per venue against the model's prediction. A venue whose fills are cheap but toxic is not cheap.
- Monitor venue health: acknowledgement latency, reject rates and orders without a final state. Stop routing to a venue whose state you cannot confirm.
- Keep an audit trail of each routing decision with the quotes it saw, for the regular and rigorous review that FINRA Rule 5310 requires.
- Compare the fees, rebates and payments in your broker's Rule 606 reports with the execution quality you measure.

**Failure modes.**
- Routing for rebates. A rebate is worth little if the order rarely fills, or fills mainly before adverse moves.
- Treating displayed size as available. It can be withdrawn before your order arrives.
- Re-sending to a second venue while the first venue's order has an unknown status, which can buy the order twice.

**When the model fails.** The router charged every unfilled share $\lambda_u=$ USD 0.02. Suppose that is the right average cost of finishing an order across the three outflow scenarios, but not in the scenario where the leftovers arise. The split's posted shares go unfilled only in the low-outflow scenario, and then all 5,500 of them do; in the other two scenarios every posted share fills. Low outflow means few sellers, the mirror image of Step 4's remark that passive buys fill most often when the price is falling, so finishing then costs more: say USD 0.04 per share. The expected penalty doubles from USD 33.00 to 66.00, and the split's expected cost rises from USD 40.125 to 73.125. That is still below the greedy route's 97.00, but a saving of 24.6%, not 58.6%; at USD 0.0545 per share in that scenario the split would be no better than sending everything marketable. An average penalty hides this, because the router pays the penalty only on the paths where its passive orders fail. Estimate $\lambda_u$ from unfilled orders only: for each passive child order that expires, record what the remainder cost to complete, and compare that conditional average with the penalty the router uses.

**What to report.** For each parent order, give the split by venue and order type, expected and realized fills, fees and rebates, the cost against the arrival mid and the penalty assumed. Quarterly, give execution quality by venue and order type, and the routing changes made.""",
        "formula": 'C=(h+f)M-\\sum_k(h+r_k)\\min\\big((\\xi_k-Q_k)^+,L_k\\big)+\\lambda_u\\Big(X-M-\\sum_k\\min\\big((\\xi_k-Q_k)^+,L_k\\big)\\Big)^+',
        "language": 'python',
        "code": r"""# Split a 10,000-share buy between a marketable order and passive orders on three venues.
X = 10000
h = 0.005                          # half-spread, USD
# Displayed asks ranked by price plus take fee: cost per share above the mid, size.
unit = [0.006, 0.0075, 0.008, 0.016, 0.0175, 0.018]
size = [2000, 2500, 3000, 1000, 3000, 4000]
reb = [0.0020, 0.0015, -0.0005]    # maker rebates for A, B, C
Q = [6000, 3000, 1500]             # queue ahead at the bid
xi = [[3000, 8000, 14000], [2000, 5000, 9000], [1000, 3000, 5000]]
pr = [0.3, 0.4, 0.3]

def market_cost(m):
    cost = 0.0
    left = m
    for i in range(6):
        take = min(size[i], max(left, 0))
        cost += take * unit[i]
        left -= take
    return cost

def exp_fill(k, L):
    f = 0.0
    for s in range(3):
        f += pr[s] * min(max(xi[k][s] - Q[k], 0), L)
    return f

def passive_cost(k, L, lam_u):
    f = exp_fill(k, L)
    return lam_u * (L - f) - (h + reb[k]) * f

def total(la, lb, lc, lam_u):
    return market_cost(X - la - lb - lc) + passive_cost(0, la, lam_u) + passive_cost(1, lb, lam_u) + passive_cost(2, lc, lam_u)

# Expected cost is convex in each allocation, so lot-by-lot marginal allocation finds the optimum:
# give each 100-share lot to whichever use (market, A, B or C) adds the least expected cost.
def optimize(lam_u):
    la = 0
    lb = 0
    lc = 0
    m = 0
    for step in range(X // 100):
        dm = market_cost(m + 100) - market_cost(m)
        da = passive_cost(0, la + 100, lam_u) - passive_cost(0, la, lam_u)
        db = passive_cost(1, lb + 100, lam_u) - passive_cost(1, lb, lam_u)
        dc = passive_cost(2, lc + 100, lam_u) - passive_cost(2, lc, lam_u)
        low = min(dm, da, db, dc)
        if da == low:
            la += 100
        elif db == low:
            lb += 100
        elif dc == low:
            lc += 100
        else:
            m += 100
    return [la, lb, lc, total(la, lb, lc, lam_u)]

g = total(0, 0, 0, 0.02)
print("Greedy all-marketable cost (USD):", round(g, 3))
print("Greedy cost (bps of mid value):", round(g / (X * 50.005) * 10000, 2))
print("Marginal cost of the first passive share on A (USD):", round(passive_cost(0, 100, 0.02) / 100, 5))
print("Marginal cost of the first passive share on B (USD):", round(passive_cost(1, 100, 0.02) / 100, 5))
print("Marginal cost of the first passive share on C (USD):", round(passive_cost(2, 100, 0.02) / 100, 5))
r = optimize(0.02)
la = r[0]
lb = r[1]
lc = r[2]
print("Passive on A:", la)
print("Passive on B:", lb)
print("Passive on C:", lc)
print("Marketable shares:", X - la - lb - lc)
print("Marketable cost at the optimum (USD):", round(market_cost(X - la - lb - lc), 2))
fills = exp_fill(0, la) + exp_fill(1, lb) + exp_fill(2, lc)
earn = (h + reb[0]) * exp_fill(0, la) + (h + reb[1]) * exp_fill(1, lb) + (h + reb[2]) * exp_fill(2, lc)
print("Expected passive fills (shares):", round(fills, 1))
print("Expected spread and rebates earned (USD):", round(earn, 3))
print("Expected shortfall penalty (USD):", round(0.02 * (la + lb + lc - fills), 2))
print("Optimal expected cost (USD):", round(r[3], 3))
print("Optimal expected cost (bps of mid value):", f"{r[3] / (X * 50.005) * 10000:.2f}")
print("Saving against greedy (percent):", round((1 - r[3] / g) * 100, 1))

# A common heuristic: split the passive total in proportion to expected excess outflow.

ex_a = exp_fill(0, X)
ex_b = exp_fill(1, X)
ex_c = exp_fill(2, X)
best_h = g
best_L = 0
for j in range(1, 21):
    L = j * 500
    hb = int(L * ex_b / (ex_a + ex_b + ex_c) / 100) * 100
    hc = int(L * ex_c / (ex_a + ex_b + ex_c) / 100) * 100
    c = total(L - hb - hc, hb, hc, 0.02)
    if c < best_h:
        best_h = c
        best_L = L
print("Best proportional passive total:", best_L)
print("Best proportional split cost (USD):", round(best_h, 3))
lo = optimize(0.01)
hi = optimize(0.04)
print("Passive at penalty 0.01 (A, B, C):", lo[0], lo[1], lo[2])
print("Expected cost at penalty 0.01 (USD):", round(lo[3], 3))
print("Passive at penalty 0.04 (A, B, C):", hi[0], hi[1], hi[2])
print("Expected cost at penalty 0.04 (USD):", round(hi[3], 3))

# When the model fails: USD 0.02 is right on average, but the optimal split leaves shares
# unfilled only in each venue's low-outflow scenario, where finishing costs USD 0.04 a share.
def unfilled(s):
    return (la - min(max(xi[0][s] - Q[0], 0), la)) + (lb - min(max(xi[1][s] - Q[1], 0), lb)) + (lc - min(max(xi[2][s] - Q[2], 0), lc))

u0 = unfilled(0)
u_rest = pr[1] * unfilled(1) + pr[2] * unfilled(2)
mkt_opt = market_cost(X - la - lb - lc)
pen2 = pr[0] * 0.04 * u0 + 0.02 * u_rest
total2 = mkt_opt - earn + pen2
print("Unfilled passive shares, low-outflow scenario:", u0)
print("Unfilled passive shares, other two scenarios:", unfilled(1) + unfilled(2))
print("Penalty if the low scenario costs USD 0.04 (USD):", f"{pen2:.2f}")
print("Split's expected cost with that penalty (USD):", f"{total2:.3f}")
print("Saving against greedy with that penalty (percent):", f"{(1 - total2 / g) * 100:.1f}")
print("Low-scenario penalty that ties the greedy route (USD):", f"{(g - mkt_opt + earn - 0.02 * u_rest) / (pr[0] * u0):.4f}")""",
        "expected": None,
        "task": "Other participants have joined the bid, so a new passive buy at 50.00 would now queue behind 9,000 shares on A, 4,000 on B and 2,000 on C. The desk must buy 8,000 shares; the asks, fees, rebates, outflow scenarios and penalty λ_u = USD 0.02 are unchanged. (1) Compute the greedy all-marketable cost in USD and in bps of the order's value at the mid. (2) Compute the marginal cost of the first passive share on each venue, and say how many shares each venue can take before its fill probability drops. (3) Allocate the order lot by lot to its cheapest use, as the worksheet does, and report the split, the marketable cost, the expected fills, the spread and rebates earned, the penalty and the total. (4) Search the best proportional split over L = 0, 500, …, 8,000 for comparison, and explain why the optimal passive share fell compared with the worksheet.",
        "solution": '(1) The greedy route buys all 7,500 shares at 50.01 on C, B and A and 500 at 50.02 on C: 2,000 × 0.006 + 2,500 × 0.0075 + 3,000 × 0.008 + 500 × 0.016 = USD 62.75, or 1.57 bps of 8,000 × 50.005. (2) A passive share costs λ_u − (h + r_k + λ_u)p in expected terms. On A, a queue of 9,000 means only the 14,000 scenario reaches a new order, so p = 0.3 from the first share and the cost is 0.02 − 0.027 × 0.3 = USD 0.0119, above every offer at 50.01. On B, the first 1,000 shares fill with p = 0.7, at USD 0.00145 each; on C, the first 1,000 do, at USD 0.00285. Beyond those amounts p falls to 0.3 and the cost exceeds USD 0.012. (3) The router posts nothing on A, 1,000 on B and 1,000 on C, and sends 6,000 marketable: 2,000 at 0.006, 2,500 at 0.0075 and 1,500 at 0.008, for USD 42.75. Expected passive fills are 700 and 700 shares, earning USD 7.70; the 600 expected unfilled shares cost USD 12.00. The total is USD 47.05, or 1.18 bps, 25.0% below the greedy route, against 58.6% in the worksheet. (4) The best proportional split posts L = 2,500, as 900 on A, 1,000 on B and 600 on C, and costs USD 52.62. It still puts 900 shares on A, where each costs more than a marketable share, and too few on C. Longer queues mean that fewer outflow scenarios reach a new order, so each posted share fills less often, and the passive share of the optimal split falls from 55% of the order to 25%. This is why a router recomputes the split whenever queues change, rather than using a fixed passive percentage.',
        "questions": [
            ('What does Regulation NMS Rule 611(a)(1), the Order Protection Rule, require?', 'Trading centers keep procedures reasonably designed to prevent trade-throughs', 'Brokers send every customer order to the venue showing the national best price', 'Exchanges must protect all displayed depth, not only their best bid and offer', 'Rule 611(a)(1) obliges a trading center to establish, maintain and enforce written policies and procedures reasonably designed to prevent trade-throughs of protected quotations on that trading center, subject to the exceptions in 611(b). It is not a routing mandate on brokers; best execution is a separate duty. Only the protected quotations, the displayed top of book, are covered, not the depth behind them.'),
            ('A router posts a passive buy of 1,000 shares behind a queue of 2,000. Outflow at that price over the horizon is 1,000, 3,000 or 5,000 shares with probabilities 0.25, 0.5 and 0.25. The half-spread is USD 0.005, the maker rebate USD 0.002, and each unfilled share costs a penalty of USD 0.02. What is the expected cost of the passive order?', 'USD −0.25', 'USD −5.25', 'USD +5.00', 'Fills are min((ξ − 2,000)+, 1,000): 0, 1,000 and 1,000, so the expected fill is 0.5 × 1,000 + 0.25 × 1,000 = 750. Expected cost = −(0.005 + 0.002) × 750 + 0.02 × 250 = −5.25 + 5.00 = −0.25. The figure −5.25 forgets the 250 expected unfilled shares; +5.00 counts only the penalty and drops what the filled shares earn.'),
            ('Under Rule 606(a), what must a broker-dealer make public about its routing of non-directed held orders in NMS stocks?', 'A quarterly report by month, with venue payments, fees, rebates', 'A monthly report of execution speed for each individual order', 'An annual list of every customer order and the venue it reached', 'Rule 606(a)(1) requires a report for each calendar quarter, broken down by calendar month, separating S&P 500 stocks from other NMS stocks, naming the ten venues that received the most non-directed orders and any venue receiving five percent or more, and giving for each of them the net payment for order flow and profit-sharing received and the transaction fees paid and rebates received. It is due within one month after the quarter and stays posted for three years. Order-level details go to customers on request under 606(b), not to the public.'),
            ("Under FINRA Rule 5310's Supplementary Material .09, what must a member that does not review execution quality order by order do?", 'Run regular and rigorous reviews, at least quarterly, by security and order type', 'Run one annual review of execution quality pooled across all securities and orders', 'Review execution quality only when a customer complains about a particular fill', 'Supplementary Material .09 requires such members to conduct regular and rigorous reviews of execution quality at a minimum quarterly, on a security-by-security and order-type basis, comparing quality across markets. If the review shows material differences, the member must change its routing arrangements or justify not doing so. An annual pooled review or a complaint-driven one falls short of that standard.'),
        ],
        "references": [
            ('Cont & Kukanov 2017 · Optimal order placement in limit order markets (Quantitative Finance)', 'https://doi.org/10.1080/14697688.2016.1190030'),
            ('U.S. eCFR · 17 CFR 242.611, Order protection rule', 'https://www.ecfr.gov/current/title-17/chapter-II/part-242/subject-group-ECFRac68bdd026a46db/section-242.611'),
            ('Cornell LII · 17 CFR 242.606, Disclosure of order routing information', 'https://www.law.cornell.edu/cfr/text/17/242.606'),
            ('FINRA · Rule 5310, Best execution and interpositioning', 'https://www.finra.org/rules-guidance/rulebooks/finra-rules/5310'),
        ],
        "terms": [
            ('Trade-through', 'Under Rule 600, the purchase or sale of an NMS stock during regular trading hours at a price lower than a protected bid or higher than a protected offer; Rule 611 requires trading centers to keep procedures to prevent them.'),
            ('Intermarket sweep order', 'A limit order marked so that it may execute at its venue at once, because the router is simultaneously sending orders to take the full displayed size of better-priced protected quotations elsewhere.'),
            ('Smart order router', 'Software that splits a parent order into child orders across venues and order types, trading off price, fees, fill probability and the cost of not filling.'),
        ],
    },
    {
        "id": '29.9',
        "part": 3,
        "title": 'Capstone: a price–time matching engine and execution simulator',
        "objective": "Build a deterministic price–time matching engine with IDX-style order checks, prove its invariants and replay hash, and measure an execution strategy's implementation shortfall against it.",
        "principle": r"""The course built its pieces one at a time:
- the book and its messages (29.1);
- queues and priority (29.2);
- spreads, impact and adverse selection (29.3, 29.4 and 29.7);
- optimal schedules and their benchmarks (29.5 and 29.6);
- routing (29.8).

The capstone joins them in the tool that every execution desk and exchange depends on: a matching engine, and a simulator that runs execution strategies against it. The engine must be correct, and it must be provably the same engine every time it runs. Five design rules carry most of the weight.

**The engine is a deterministic state machine.** Its state is the order table and the book derived from it. Each event passes through the same stages:
- validate the event;
- match it against the opposite side;
- rest or discard any remainder;
- publish the trades and book changes.

Determinism means the output is a pure function of the ordered event sequence. Time priority comes from the event's sequence number, not from the wall clock when it happens to be processed. Prices and quantities are integers (ticks and lots), so equality is exact. Nothing iterates over a container whose order is unspecified. If those hold, replaying the same log twice gives identical trades. A hash of the trade log and the final book then proves it in one comparison.

**Priority is an ordering key.** Price–time priority sorts resting orders by price, best first, then by sequence number. An incoming order executes against the head of that ordering while it remains marketable, always at the resting order's price. A marketable limit order that is not fully filled rests at its limit price; a market order's unfilled remainder is discarded. IDX's published rules add one detail that a FIFO queue must model exactly: reducing an order's quantity does not lose its time priority. Lesson 29.1 used IDX's IDR 25 tick for prices of IDR 5,000 and above, and the 100-share lot. IDX also rejects orders outside its auto-rejection range on entry; this worksheet stands in for that range with an illustrative price window of IDR 5,900 to 6,125. Its fixed arrays also hold at most four price levels a side, a limit of the worksheet's arrays, not an exchange rule.

**Every order has exactly one state.** At any moment each order is resting, filled, cancelled, rejected or discarded, and the engine can say which. The Nasdaq case in this lesson's application is the reason: a system that cannot state what happened to an order that arrived while it was busy fails its users even if every trade it reports is correct.

**Invariants are checked after every event.** Three are cheap and catch most bugs.
- The book is never crossed after matching.
- No quantity is negative.
- Quantity is conserved. Every trade removes its quantity from two orders, so
$$\text{accepted}=2\,V_{\text{traded}}+\text{cancelled}+\text{reduced}+\text{discarded}+\text{resting}.$$

A property-based test generates thousands of random event streams. It checks the invariants after each event, and compares the engine's trades with a slow, obviously correct reference implementation.

**The simulator's flow does not react.** Running a strategy means inserting its child orders into a recorded or synthetic stream of other traders' events and replaying it. The other traders' events stay exactly as they were. The strategy's own orders consume depth, which is the mechanical part of impact. But nobody cancels, chases or withdraws because of them. The permanent impact of the Almgren–Chriss model (29.5), the square-root law (29.4) and the adverse selection of 29.7 are all missing unless you add them, for example by moving later order prices with your signed volume, or by making other traders' arrival rates depend on the book. A non-reactive replay is therefore a mechanical baseline, not a forecast and not a bound. It leaves out the impact and withdrawals that would raise an aggressive strategy's cost, the replenishment that would lower it, and the adverse selection of passive fills.

Implementation shortfall (29.6) is measured against the decision price, with the unfilled quantity charged at the end price. That charge makes the measure honest only if the end price reflects what finishing the order would cost. The worksheet's variant in the task shows what happens when it does not.

**Evidence.** Synthetic experiment: the 24 events are constructed and the other traders' flow does not react, so the trades, checksums and shortfall describe this one replay only. The tick, lot and priority rules follow the cited IDX page; the price window and the four-level cap are illustrative.""",
        "case": r"""Cedar Capital's desk builds the engine for CDRX and replays 24 events through it. Twenty-one events come from other traders. Three are the desk's own TWAP slices, each a market buy of 1,000 shares, at events 9, 16 and 22. The parent order is to buy 3,000 shares, decided after event 4, when the book shows 6,000 bid and 6,025 offered: a decision mid of IDR 6,012.50. Fees are an illustrative 10 bps of value.

**Step 1: validation.** Event 7, a sell at 6,030, is rejected on entry, because it is not on the IDR 25 grid. Event 21, a buy at 5,900, passes those checks but is rejected by the capacity check, because the bid side already holds four price levels (6,000, 5,975, 5,950 and 5,925). It never enters the book, and its 300 shares are not counted as accepted.

**Step 2: a marketable limit order.** Event 8 is a buy of 2,000 at 6,025, which crosses. It takes order 1 (1,000 at 6,025) and then order 5 (800 at 6,025), in time order. Its remaining 200 rest at 6,025 as the new best bid. The best ask is now order 3 at 6,050, so the mid is 6,037.50 when the desk's first slice arrives: someone else's order has moved the price IDR 25 since the decision.

**Step 3: the three slices.**
- **Slice 1 (event 9)** buys 1,000 at 6,050 from order 3.
- **Between slices 1 and 2,** 1,500 is offered at 6,075 (order 10), order 3's last 1,000 is cancelled, a new 600 is offered at 6,050, and a market sell of 700 takes 200 at 6,025 (order 8) and 500 at 6,000 (order 2). Event 14 then reduces order 2 from 1,000 to 600; under the IDX rule it keeps its place at the front of the 6,000 queue.
- **Slice 2 (event 16)** buys 600 at 6,050 and 400 at 6,075, an average of IDR 6,060.
- **Slice 3 (event 22)** buys 1,000 at 6,075.

**Step 4: priority after a reduction.** Event 23, a market sell of 1,500, takes 600 from order 2, 500 from order 6 and 400 from order 15, all at 6,000. Order 2 fills first although it was reduced after order 6 arrived, which is the behaviour the IDX rule requires and a test should pin down.

**Step 5: invariants and hashes.** The run produces 11 trades for 7,000 shares and 2 rejections. The book was never crossed after any event, and no side held more than four levels. The conservation residual is 0. The trade-log checksum is 479397566 and the final-book checksum is 241971006. The final book is:
- **bids:** 2,000 at 5,975, 1,000 at 5,950 and 500 at 5,925;
- **asks:** 500 at 6,050, 400 at 6,075 (orders 10 and 18, in that order) and 2,000 at 6,100.

The end mid is 6,012.50.

**Step 6: implementation shortfall.** The desk bought all 3,000 shares at an average of IDR 6,061.67. Against a paper notional of 3,000 × 6,012.50 = IDR 18,037,500:
- **Delay:** 3,000 × (6,037.50 − 6,012.50) = IDR 75,000, or 41.58 bps.
- **Execution:** 18,185,000 − 3,000 × 6,037.50 = IDR 72,500, or 40.19 bps.
- **Opportunity:** zero, because everything filled.
- **Fees:** IDR 18,185, or 10.08 bps.

The total is IDR 165,685, or 91.86 bps.

The desk's slices paid for the thinness of the ask side. Each slice walked through the levels that other traders had left, and the replay did not let anyone replenish them in response. The end mid returned to the decision mid because other traders' sells arrived late in the replay, not because the desk's buying left no trace. Had sellers reacted to the buying by withdrawing or raising their offers, the end mid could have stayed higher.""",
        "workflow": r"""**Tools.** Build the engine in Python or C/C++ on your own computer. In Python, keep each price level as a `collections.deque` of orders and the levels in a `sortedcontainers.SortedDict`, with a `dict` from order id to its level. In C++, a `std::map<int64_t, std::deque<Order>>` per side, or flat arrays indexed by tick, does the same. Hash a canonical, fixed-width serialization of the trade log and book with `hashlib.sha256`, using `struct.pack` in big-endian order as ITCH does. Test with `pytest` and the `hypothesis` library:

```python
import hashlib
import struct
from hypothesis import given, strategies as st

def log_hash(trades):
    h = hashlib.sha256()
    for price, qty, resting_id, event_no in trades:
        h.update(struct.pack(">IIII", price, qty, resting_id, event_no))
    return h.hexdigest()

events = st.tuples(st.sampled_from([0, 1, 2, 3]),             # add, cancel, market, reduce
                   st.sampled_from([1, -1]),
                   st.integers(0, 9).map(lambda k: 5900 + 25 * k),
                   st.integers(1, 30).map(lambda n: 100 * n),
                   st.integers(0, 199))                       # order id a cancel or reduce names

@given(st.lists(events, max_size=200))
def test_engine_against_reference(stream):
    fast, slow = Engine(), ReferenceEngine()        # your engine and a brute-force one
    for ev in stream:
        fast.apply(*ev)
        slow.apply(*ev)
        assert not fast.crossed()
        assert fast.conservation_residual() == 0
    assert log_hash(fast.trades) == log_hash(slow.trades)
```

A cancel or reduction may name an order that is already filled, cancelled or unknown; both engines must log it as a no-op, which tests the order-state rules too. The reference engine can re-sort every resting order on each event. It is slow but easy to check by eye, and its agreement with the fast engine on thousands of random streams is the strongest test you can write.

**Simulator.** Generate other traders' flow from a seeded generator (`numpy.random.default_rng(seed)`), for example Poisson arrivals of limit orders, cancels and market orders as in Lesson 29.2. Insert each strategy's child orders at its schedule times. Run TWAP, VWAP, POV and an Almgren–Chriss schedule against the same seeds, so that every strategy sees the same flow. Report results over many seeds, not one.

**Diagnostics.**
- Run the invariants after every event in tests, and sample them in production.
- Replay each test log twice and compare hashes. Do the same across machines and compiler settings for a C++ build.
- Keep an event log that records rejections with their reasons; a rejected order is an outcome, not an absence.
- Reconcile the implementation shortfall with the paper-portfolio check of Lesson 29.6 to the last rupiah.

**Failure modes.**
- Floating-point prices as dictionary keys: 6025.0 and 6024.999999 become two levels.
- Time priority from `time.time()`. Two replays then disagree whenever processing speed differs.
- Iterating a level while removing filled orders from it, which skips the next order.
- Treating a quantity reduction as cancel-and-replace, which sends the order to the back of the queue against the IDX rule; or keeping priority on an increase, unless the rule you model says so.
- Orders whose state is undefined after an error or a busy period.
- Reading the non-reactive simulator's costs as forecasts.

**When the model fails.** The engine relies on the IDX rule that a reduction keeps time priority. Suppose it handled event 14 as a cancel-and-replace instead, keeping order 2's id but giving it event 14's place in time. Order 2 then queues behind order 6 and ahead of order 15, which arrives at event 15. Event 23 sells exactly the 1,500 shares resting at 6,000, so the bug leaves every summary figure alone: 11 trades for 7,000 shares, the same final book with checksum 241971006, a conservation residual of 0 and the desk's 91.86 bps. Only the order of the last three trades changes, to 500 from order 6, 600 from order 2 and 400 from order 15, and the trade-log checksum becomes 820334917 instead of 479397566. The error is not cosmetic. Had event 23 sold 900 shares, the correct engine would fill order 2 for 600 and order 6 for 300, while the faulty one would fill order 6 for 500 and order 2 for only 400. Two replays of the faulty engine agree with each other, so neither the invariants nor the replay hash can catch it. A comparison with a reference engine that implements the cited rule can, and so can the priority test of rubric criterion 2.

**What to report.** Give the event log format, the validation and priority rules with their sources, the invariant and property-test results, the replay hashes, each strategy's fills and IS decomposition over the seeds, and the simulator's limitations.""",
        "formula": '\\text{accepted}=2\\,V_{\\text{traded}}+\\text{cancelled}+\\text{reduced}+\\text{discarded}+\\text{resting},\\qquad \\text{IS}=X_e(P_a-P_d)+\\sum_i q_i(p_i-P_a)+(X-X_e)(P_{\\text{end}}-P_d)+\\text{fees}',
        "language": 'python',
        "code": r"""import numpy as np

# A price-time priority matching engine in fixed arrays.
# Every event owns slot e of the order table, so an order's id is its event number - 1.
N = 24
idx = np.array(range(N))
BIG = 1000000000
TICK = 25
LOT = 100
LOW = 5900                      # illustrative price window standing in for auto-rejection
HIGH = 6125
MAXLEV = 4                      # the fixed arrays hold at most four price levels a side

# kind: 0 limit add, 1 cancel, 2 market, 3 reduce quantity. side: 1 buy, -1 sell.
kinds = [0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 1, 0, 2, 3, 0, 2, 0, 0, 0, 0, 0, 2, 2, 0]
sides = [-1, 1, -1, 1, -1, 1, -1, 1, 1, -1, 0, -1, -1, 0, 1, 1, -1, -1, 1, 1, 1, 1, -1, -1]
prices = [6025, 6000, 6050, 5975, 6025, 6000, 6030, 6025, 0, 6075, 0, 6050,
          0, 0, 6000, 0, 6100, 6075, 5950, 5925, 5900, 0, 0, 6050]
qtys = [1000, 1500, 2000, 2000, 800, 500, 300, 2000, 1000, 1500, 0, 600,
        700, 600, 400, 1000, 2000, 300, 1000, 500, 300, 1000, 1500, 500]
refs = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
mine = [0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0]

def at_price(oside, oprice, oqty, s, p):
    return sum(np.where(oqty > 0, np.where(oside == s, np.where(oprice == p, oqty, 0), 0), 0))

def levels(oside, oprice, oqty, s):
    n = 0
    for j in range(10):
        if at_price(oside, oprice, oqty, s, LOW + TICK * j) > 0:
            n += 1
    return n

def best(oside, oqty, oprice, s):
    if s == 1:
        return max(np.where(oqty > 0, np.where(oside == 1, oprice, 0), 0))
    return min(np.where(oqty > 0, np.where(oside == -1, oprice, BIG), BIG))

oside = idx * 0
oprice = idx * 0
oqty = idx * 0
h = 0
ntr = 0
vol = 0
accepted = 0
rejected = 0
cancelled = 0
reduced = 0
discarded = 0
maxlev = 0
crossed = 0
my_q = 0
my_cost = 0
p_dec = 0.0
p_arr = 0.0
h_pre = 0                       # trade-log hash and order sizes just before event 23
q_pre = idx * 0
for e in range(N):
    if e == 22:
        h_pre = h
        q_pre = oqty
    k = kinds[e]
    s = sides[e]
    px = prices[e]
    q = qtys[e]
    ok = True
    if q % LOT != 0:
        ok = False
    if k == 0:
        if (px - LOW) % TICK != 0:
            ok = False
        if px < LOW:
            ok = False
        if px > HIGH:
            ok = False
    if k == 1:
        cancelled += oqty[refs[e]]
        oqty = np.where(idx == refs[e], 0, oqty)
    if k == 3:
        if q < oqty[refs[e]]:
            reduced += oqty[refs[e]] - q
            oqty = np.where(idx == refs[e], q, oqty)
    if k == 0 or k == 2:
        if ok:
            accepted += q
            lim = px
            if k == 2:
                lim = BIG
                if s == -1:
                    lim = 0
            rem = q
            live = True
            for step in range(N):
                if rem > 0:
                    if live:
                        key = np.where(oqty > 0, np.where(oside == -s, np.where(oprice * s <= lim * s, oprice * s * 1000 + idx, BIG), BIG), BIG)
                        kmin = min(key)
                        if kmin < BIG:
                            j = sum(np.where(key == kmin, idx, 0))
                            tq = min(rem, oqty[j])
                            tp = oprice[j]
                            oqty = np.where(idx == j, oqty - tq, oqty)
                            rem -= tq
                            vol += tq
                            ntr += 1
                            h = (h * 1009 + tp + 7 * tq + 13 * j + 17 * e) % 1000000007
                            print(f"Trade {ntr}: {tq} @ {tp}, event {e + 1} against order {j + 1}")
                            if mine[e] == 1:
                                my_q += tq
                                my_cost += tq * tp
                        else:
                            live = False
            if k == 2:
                discarded += rem
            if k == 0:
                if rem > 0:
                    if at_price(oside, oprice, oqty, s, px) == 0:
                        if levels(oside, oprice, oqty, s) >= MAXLEV:
                            ok = False
                            accepted -= rem
                            rem = 0
                    oside = np.where(idx == e, s, oside)
                    oprice = np.where(idx == e, px, oprice)
                    oqty = np.where(idx == e, rem, oqty)
        if ok == False:
            rejected += 1
            print(f"Rejected: event {e + 1}")
    bb = best(oside, oqty, oprice, 1)
    ba = best(oside, oqty, oprice, -1)
    if bb >= ba:
        crossed += 1
    maxlev = max(maxlev, levels(oside, oprice, oqty, 1), levels(oside, oprice, oqty, -1))
    if e == 3:
        p_dec = (bb + ba) / 2
    if e == 7:
        p_arr = (bb + ba) / 2

print("Trades:", ntr)
print("Volume traded:", vol)
print("Orders rejected:", rejected)
print("Crossed book after any event (count):", crossed)
print("Most price levels on one side:", maxlev)
resting = sum(oqty)
print("Conservation residual:", accepted - 2 * vol - cancelled - reduced - discarded - resting)
print("Trade log checksum:", h)
hb = 0
for j in range(N):
    if oqty[j] > 0:
        print(f"Resting order {j + 1}: side {oside[j]}, {oqty[j]} @ {oprice[j]}")
        hb = (hb * 1009 + oprice[j] + 7 * oqty[j] + 13 * j + 17 * (oside[j] + 2)) % 1000000007
print("Final book checksum:", hb)
bb = best(oside, oqty, oprice, 1)
ba = best(oside, oqty, oprice, -1)
print("Final best bid:", bb)
print("Final best ask:", ba)
p_end = (bb + ba) / 2

# Implementation shortfall of the 3-slice TWAP buy of 3,000 shares.
X = 3000
fee = 0.001
avg = my_cost / my_q
paper = X * p_dec
delay = my_q * (p_arr - p_dec)
execution = my_cost - my_q * p_arr
opportunity = (X - my_q) * (p_end - p_dec)
fees = fee * my_cost
total = delay + execution + opportunity + fees
print("Decision mid:", p_dec)
print("Arrival mid:", p_arr)
print("End mid:", p_end)
print("TWAP shares bought:", my_q)
print("TWAP average price:", f"{avg:.2f}")
print("IS delay (IDR):", delay)
print("IS execution (IDR):", execution)
print("IS opportunity (IDR):", opportunity)
print("IS fees (IDR):", round(fees, 2))
print("IS total (IDR):", round(total, 2))
print("IS delay (bps):", f"{delay / paper * 10000:.2f}")
print("IS execution (bps):", f"{execution / paper * 10000:.2f}")
print("IS fees (bps):", f"{fees / paper * 10000:.2f}")
print("IS total (bps):", f"{total / paper * 10000:.2f}")

# When the model fails: a reduction handled as cancel-and-replace gives order 2 (slot 1)
# event 14's place in time, behind order 6 (slot 5) and ahead of order 15 (slot 14).
# Re-hash event 23's market sell of 1,500 at 6,000 against the queue in each order.
def walk(hstart, slots, size):
    hh = hstart
    left = size
    for j in slots:
        tq = min(left, q_pre[j])
        if tq > 0:
            hh = (hh * 1009 + 6000 + 7 * tq + 13 * j + 17 * 22) % 1000000007
        left -= tq
    return hh

print("Trade log checksum re-hashed in IDX order:", walk(h_pre, [1, 5, 14], 1500))
print("Trade log checksum if a reduction loses priority:", walk(h_pre, [5, 1, 14], 1500))
print("Order 2 fill from a 900-share sell, IDX rule:", min(900, q_pre[1]))
print("Order 2 fill from a 900-share sell, priority lost:", min(max(900 - q_pre[5], 0), q_pre[1]))
print("Order 6 fill from a 900-share sell, IDX rule:", min(max(900 - q_pre[1], 0), q_pre[5]))
print("Order 6 fill from a 900-share sell, priority lost:", min(900, q_pre[5]))""",
        "expected": None,
        "task": r"""Start by changing the worksheet's parent order: send all 3,000 shares as one market order at event 9 (list position 8), and set the quantities of events 16 and 22 (positions 15 and 21) to 0. Report the trades, the trade-log and final-book checksums, the shares bought, the average price and each IS component in IDR and bps. Explain why the implementation shortfall falls although the order is incomplete. Then charge the 1,000 unbought shares at the end-of-run best ask instead, assuming they could be bought there, and compare the result with the TWAP's 91.86 bps.

Then build the full project on your own computer, in Python or C/C++, and score it against this rubric. Each criterion earns full marks only when its evidence is in your repository or test output.

1. **Order validation.** The engine rejects off-tick prices, using IDX's published bands (IDR 1 below IDR 200 up to IDR 25 at IDR 5,000 and above, with the intermediate bands taken from the current IDX rules), quantities that are not whole lots of 100, and prices outside a configurable auto-rejection range. Each rule has a passing test, and every rejection is logged with its reason.
2. **Priority rules.** Unit tests show price priority, time priority at one price, partial fills at the resting price, a marketable limit order resting its remainder, a market order discarding its remainder, a quantity reduction keeping time priority, and the documented treatment of replaces, with the venue rule you model cited.
3. **Invariants.** After every event in every test, the book is uncrossed, no quantity is negative, the conservation identity holds exactly, and every order is in exactly one state.
4. **Deterministic replay.** The engine replays a logged event stream twice, and on a second machine or build, with identical SHA-256 hashes of the trade log and final book; a test fails if they differ.
5. **Property-based test.** At least 1,000 random event streams of add, cancel, reduce and market orders agree trade for trade with a brute-force reference engine, and failing cases shrink to a minimal example.
6. **Strategy simulator.** TWAP, VWAP, POV and an Almgren–Chriss schedule run against the same seeded synthetic flow, each reporting fills, average price, participation and unfilled shares.
7. **Cost attribution.** Each run reports delay, execution, opportunity and fee costs in IDR and bps of the paper notional, and they reconcile with the paper-portfolio check to the rupiah.
8. **Comparison and limitations.** Strategies are compared over at least 100 seeds with means and dispersion, not one path. The README states the limitations: flow that does not react to the strategy, no queue-reactive arrivals, no latency, no hidden or iceberg orders, a single venue, and illustrative rather than complete IDX rules.""",
        "solution": r"""With one 3,000-share market order at event 9, the engine produces 8 trades for 6,000 shares and the same 2 rejections. The new trade-log checksum is 257886851 and the final-book checksum is 235772710. Event 9 takes all 2,000 shares of order 3 at 6,050 and finds no other ask: orders 1 and 5 were consumed by event 8, and the next offers arrive later. The remaining 1,000 shares are discarded, so the desk buys only 2,000, at an average of IDR 6,050.00.

Against the same paper notional of IDR 18,037,500, the costs are:
- **delay:** 2,000 × 25 = IDR 50,000, or 27.72 bps;
- **execution:** 2,000 × (6,050 − 6,037.50) = IDR 25,000, or 13.86 bps;
- **opportunity:** 1,000 × (6,012.50 − 6,012.50) = 0;
- **fees:** IDR 12,100, or 6.71 bps.

The total is IDR 87,100, or 48.29 bps, about half the TWAP's 91.86 bps.

The figure flatters the single order, because the opportunity cost is charged at the end mid. The end mid happens to equal the decision mid, so the 1,000 unbought shares look free. Charged instead at the end-of-run best ask of 6,050, where 1,100 shares are offered, they cost 1,000 × (6,050 − 6,012.50) = IDR 37,500 plus IDR 6,050 in fees. The total rises to IDR 130,650, or 72.43 bps. That is still below the TWAP in this one replay, because the TWAP's own slices consumed the 6,050 and 6,075 offers that other traders posted later. But the comparison rests on a single non-reactive path, in which the sellers who arrived later would have come whatever the desk did. Over many seeds, and with flow that reacts, the ranking can change. That is why criterion 8 asks for many seeds and an honest limitations section.

A full-marks submission contains:
- the engine with its event-log format;
- tests for criteria 1 to 5 that pass from a clean checkout, with the reference engine and the property test;
- the hash comparison across two runs;
- a notebook with each strategy's fills and IS decomposition over at least 100 seeds;
- a README with the rules modelled, their sources and the limitations.

Worked check of criterion 3 for the worksheet run. Accepted quantity is 21,800: every add and market order except the two rejected ones, event 7's 300 and event 21's 300. Traded volume is 7,000, cancelled 1,000 (order 3's remainder), reduced 400 (order 2, from 1,000 to 600), discarded 0 and resting 6,400 (3,500 bid and 2,900 offered). So 2 × 7,000 + 1,000 + 400 + 0 + 6,400 = 21,800, and the residual is zero. In the variant, the 1,000 shares of event 9 that found no offer are discarded, and the identity still balances.""",
        "questions": [
            ("Under IDX's rule that reducing an order's quantity keeps its time priority, the 6,000 bid queue holds A 1,000 (earliest), then B 500, then C 400. A reduces to 600, B cancels, and D joins with 700. A market sell of 1,500 arrives. How is it filled?", 'A 600, then C 400, then D 500', 'C 400, then A 600, then D 500', 'A 1,000, then C 400, then D 100', "A keeps its place at the front after reducing, so the sell takes A's 600, then C's 400, then 500 of D's 700, with B gone. Moving A behind C treats the reduction as a cancel-and-replace, which the IDX rule does not do. Filling A for 1,000 ignores the reduction altogether."),
            ("An engine's log shows 52,000 shares of accepted orders, 9,000 shares traded, 6,500 cancelled, 1,500 removed by quantity reductions and 2,000 of market-order remainders discarded. If the engine is correct, how many shares rest in the book?", '24,000', '33,000', '26,000', 'Each trade removes its quantity from two orders, so resting = 52,000 − 2 × 9,000 − 6,500 − 1,500 − 2,000 = 24,000. The figure 33,000 counts each traded share once. The figure 26,000 forgets the discarded market remainders. A mismatch in a real log means a bug, so the identity belongs in every test.'),
            ('A desk decides to buy 10,000 shares when the mid is 5,000. When its first order arrives the mid is 5,010. It buys 6,000 shares at an average of 5,030 and cancels the rest; at the end the price is back at 5,000. Ignoring fees, what is the implementation shortfall?', '36 bps of the paper notional', '60 bps of the paper notional', '44 bps of the paper notional', 'Delay is 6,000 × 10 = 60,000 and execution 6,000 × 20 = 120,000; the opportunity cost is 4,000 × (5,000 − 5,000) = 0. The total, 180,000, is 36 bps of 10,000 × 5,000. The figure 60 bps divides by the executed value of 30 million instead of the paper notional. The figure 44 bps charges the unfilled shares the move to the arrival price. The 36 bps is low only because the price came back, so the measure should be read with the fill rate.'),
            ('Two replays of the same event log through an engine give different trade-log hashes. Which design choice is the most likely cause?', 'Time priority taken from the wall clock when events are processed', 'Prices held as integer ticks and quantities held as whole lots', 'Each price level kept as a first-in, first-out queue of orders', "If time priority comes from the processing clock, two orders at one price can swap places whenever processing speed differs, so the trades differ between runs. Time priority must come from the event's sequence number. Integer ticks and lots make equality exact, and a FIFO queue per level is the standard structure, so both support determinism rather than break it."),
        ],
        "references": [
            ('Nasdaq · TotalView-ITCH 5.0 specification', 'https://nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/NQTVITCHspecification.pdf'),
            ('Indonesia Stock Exchange · Trading hours and mechanism', 'https://www.idx.id/en/products-services/trading-hours-and-mechanism/'),
            ('Gould et al. 2013 · Limit order books (Quantitative Finance)', 'https://doi.org/10.1080/14697688.2013.803148'),
            ('Perold 1988 · The implementation shortfall: paper versus reality', 'https://doi.org/10.3905/jpm.1988.409150'),
        ],
        "terms": [
            ('Deterministic replay', 'Running the same ordered event log through an engine and getting identical trades and book every time, so that a hash of the output can prove two runs agree.'),
            ('Engine invariant', 'A property that must hold after every event, such as an uncrossed book or the conservation of quantity, and that tests check continuously.'),
            ('Property-based test', 'A test that generates many random inputs, checks stated properties on each and shrinks any failure to a minimal example, as the hypothesis library does.'),
        ],
    },
]

APPLICATIONS = [
    ('29.1', 'idx_matching', 'IDX publishes that its JATS system ranks regular-market orders by price, then by time, trades shares in lots of 100 and sets the tick by price band. A book builder for an IDX stock has to apply those checks before an order can join any queue.', 'A fictional CDRX order ticket holds four orders: buy 1,000 at IDR 6,050, sell 250 at IDR 6,075, buy 500 at IDR 6,010 and sell 1,200 at IDR 5,100. Using the IDR 25 tick that applies at IDR 5,000 and above and the 100-share lot, decide which orders the book can accept, and what the desk should do with the others.', "The buy of 1,000 at 6,050 passes: 6,050 is a multiple of 25 and 1,000 shares is ten lots. The sell of 250 fails the lot check and should be resized to 200 or 300 by the order's owner, not rounded silently. The buy at 6,010 fails the tick check; the nearest valid prices are 6,000 and 6,025, and the choice changes the order's aggressiveness, so it goes back to the trader. The sell of 1,200 at 5,100 passes the tick and lot checks, but it is far below the market. The limitation: this exercise does not model the auto-rejection range, which could reject that order on entry, and it uses only the two bands stated here, so check the current IDX regulation before relying on any band or limit."),
    ('29.2', 'idx_matching', "IDX publishes that JATS matches by price, then time, and that reducing an order's quantity does not lose its time priority. A desk that wants a smaller passive order should therefore reduce it in place rather than cancel and re-enter it.", 'Cedar Capital has 1,500 shares bid at IDR 6,000 in CDRX with 2,000 shares ahead and 1,200 shares that joined behind it. The desk now wants only 800 shares. With market sells at 1.0 lot per second and cancellations ahead at 0.5 lot per second, compare the expected time to fill if it reduces the order to 800 shares with the time if it cancels and re-enters 800 shares at 6,000.', 'Reducing keeps 20 lots ahead, so the expected time is 20/1.5 + 8/1.0 = 13.33 + 8 = 21.33 seconds. Re-entering puts the order behind the 2,000 ahead and the 1,200 that joined later, 32 lots, so the expected time is 32/1.5 + 8 = 29.33 seconds, eight seconds longer for the same 800 shares. The limitation: the rates are constant and estimated from history, and the IDX page covers quantity reductions; other modifications, such as a price change, should be checked against the current IDX regulation rather than assumed.'),
    ('29.3', 'idx_matching', 'IDX sets the price fraction by price band, IDR 25 at IDR 5,000 and above, so the quoted spread of an IDX stock can never be narrower than one tick. Part of a measured spread is therefore the tick itself, and its size in basis points depends on the share price.', 'CDRX trades at IDR 6,000 and a second fictional stock at IDR 12,500, both in the IDR 25 band. Compute the minimum quoted spread of each in basis points of a mid at those prices. If the desk measures an average effective spread of IDR 34 for CDRX, how much of it, in basis points, is above the one-tick minimum?', "One tick is 25/6,000 × 10^4 = 41.67 bps for CDRX and 25/12,500 × 10^4 = 20.00 bps for the second stock, so the same tick is twice as costly, relative to price, for the cheaper share. An effective spread of IDR 34 at 6,000 is 56.67 bps, of which 15.00 bps lies above the one-tick floor. Only that excess can reflect the market's pricing of risk. The limitation: this uses only the band stated on the IDX page, and a tick-constrained spread also biases Roll and Glosten–Harris estimates, because prices cannot move in steps smaller than the tick."),
    ('29.4', 'treasury_oct2014', 'The joint staff report on 15 October 2014 describes reduced order-book depth and a changed mix of participants on a day when the 10-year yield traded in a 37-basis-point range. If price changes are roughly linear in order-flow imbalance with a slope inversely proportional to depth, thin depth turns ordinary flow into large moves.', "A fictional desk's OFI regression for a Treasury futures contract gives a slope of 0.004 ticks per contract when average top-of-book depth is 500 contracts. On a stressed morning depth falls to 125 contracts. Assuming the slope is inversely proportional to depth, what slope applies, and what price move would an imbalance of 2,000 contracts produce at each depth?", "The slope scales by 500/125 = 4, to 0.016 ticks per contract. An imbalance of 2,000 contracts would move the price 2,000 × 0.004 = 8 ticks at normal depth and 2,000 × 0.016 = 32 ticks at the thin depth: the same flow, four times the move. The limitation: the inverse-depth relation is an average fitted on ordinary days, and the staff report describes several interacting factors on 15 October 2014, so the scaled slope is a stress scenario, not a forecast of that day's moves."),
    ('29.5', 'knight', "The SEC found that faulty deployment and inadequate controls let Knight Capital's router send millions of erroneous orders, leaving unwanted positions and a loss of more than USD 460 million. An optimal schedule is only a request; the system that sends child orders needs limits that hold even when the schedule or the code is wrong.", "Cedar Capital's optimal schedule sells 337,764, 237,383, 172,984, 134,806 and 117,062 CDRX shares on days 1 to 5 of a 1,000,000-share program. The desk sets a daily cap of 1.25 times the largest planned daily sale and a cumulative cap equal to the parent order. On day 1, a faulty release sends day 1's slice six times in all, once an hour. How many shares can it sell before the caps stop it, and what would the faulty release have sold without them?", "The daily cap is 1.25 × 337,764 = 422,205 shares. The first hourly slice of 337,764 passes; the second would take the day to 675,528, so the cap stops it at 422,205 and blocks the remaining slices. Without caps the release would have sold 6 × 337,764 = 2,026,584 shares, more than twice the parent order and so a short position the fund never chose. The cumulative cap of 1,000,000 also guarantees no short sale across days. The limitation: caps bound the damage but do not detect the bug; the desk still needs alerts on unexpected fills and a tested kill switch, and the numbers here are fictional, not Knight's."),
    ('29.6', 'flash_crash', 'The CFTC and SEC examined the disruption of 6 May 2010, including changing liquidity and execution dynamics, and the case is a warning against assuming normal depth at the last observed price. A participation algorithm ties its speed to observed volume, so it sells fastest when volume spikes, whatever the price.', 'Cedar Capital runs a fictional POV sell of 60,000 shares at 10% of total volume. Other participants trade 60,000, 60,000 and then 300,000 shares in three intervals, at average prices of IDR 6,000, 5,975 and 5,700 as the market drops. Using q = volume/9 rounded down to whole lots, how many shares does POV sell, at what average price, and what changes with a limit that forbids selling below IDR 5,900?', "POV sells 6,600, 6,600 and 33,300 shares, 46,500 in all, at an average of (6,600 × 6,000 + 6,600 × 5,975 + 33,300 × 5,700)/46,500 = IDR 5,781.61, with 72% of the shares sold in the stressed interval. With the 5,900 limit it sells only the first 13,200 shares, at an average of IDR 5,987.50, and carries 46,800 into later intervals. The limitation: the limit protects the price but leaves the position's risk on the book, the example is fictional, and the case documents changing liquidity, not this algorithm or these numbers."),
    ('29.7', 'gme', 'The SEC staff report on early 2021 describes unusually large price and volume moves in GameStop alongside short interest, social-media attention and restrictions at some retail brokers. For a market maker, flow that is one-sided for reasons it cannot observe behaves like informed flow: volatility rises and inventory builds on one side, so quotes must widen and skew.', 'A market maker in a fictional, heavily discussed U.S. stock is short 2,000 shares. The market is USD 39.95 bid and 40.05 offered (mid 40.00), with one hour left, γ = 0.0005 per USD and k = 20 per USD. Normally σ = USD 0.20 per √hour; during a burst of one-sided attention it is USD 0.80. Compute the Avellaneda–Stoikov reservation price, total spread and model quotes in both regimes, cap each quote at the opposite best, and say which quotes would rest and which would trade.', "With σ = 0.20 the skew is −qγσ²(T − t) = 2,000 × 0.0005 × 0.04 = USD 0.04, so r = USD 40.04 and the spread is 0.00002 + 4,000 × ln(1.000025) = USD 0.1000, giving quotes of 39.99 and 40.09. Both rest: the bid improves the market's 39.95 and the ask sits above it. With σ = 0.80 the skew grows sixteenfold to USD 0.64, so r = USD 40.64 and the model quotes are 40.59 and 40.69, while the spread barely moves, to USD 0.1003, because with small γ it is set by k. The model bid of 40.59 is above the best offer of 40.05, so it is capped there and becomes a marketable buy at 40.05: the skew less the model half-spread, 0.64 − 0.05 = 0.59, exceeds the 0.05 from the mid to the offer. The model protects the short position by moving its quotes up and, past that point, by buying back at the offer, not by widening. The limitation: the model has no informed traders and takes σ and k as known, so it widens only if the desk re-estimates k from fills that have become less sensitive to price; the staff report describes several market features, not a claim that this flow was informed."),
    ('29.8', 'nasdaq_fb', "The SEC found that a design limitation in Nasdaq's system for matching the Facebook IPO's buy and sell orders disrupted the opening cross. More than 30,000 orders were stuck for over two hours, and more than 38,000 marketable orders entered between 11:11 and 11:30 a.m. were left out of the cross. A router that assumes every venue acknowledges and executes as modeled must decide what to do when a venue's order state is unknown.", "A router must still buy 3,000 shares. It sent a 3,000-share buy to venue A, which has stopped acknowledging orders, so the order's state is unknown. The desk estimates a probability p = 0.5 that the stuck order will eventually execute. It can (a) re-send 3,000 shares marketable to venue B now at USD 0.008 per share above the mid, accepting that if A's order also executes it will hold 3,000 shares too many, costing λ_o = USD 0.05 per share to unwind; or (b) wait, treating the stuck order as live, and if it never executes, buy later at an all-in cost of λ_u = USD 0.03 per share. Ignoring any spread earned on A, compute the expected cost of each choice and the probability p at which they break even.", '(a) Re-sending costs 3,000 × 0.008 = USD 24 for certain, plus 0.5 × 3,000 × 0.05 = USD 75 expected for the overfill: USD 99. (b) Waiting costs 0.5 × 3,000 × 0.03 = USD 45 expected. They break even where 24 + 150p = 90(1 − p), at p = 0.275: re-sending is cheaper only if the stuck order is unlikely to execute. The lesson is that an unknown state is not the same as unfilled. A router should count an unacknowledged order as possibly live, stop sending to that venue, and size any replacement against the overfill penalty, which is the λ_o term of the Cont–Kukanov cost. In the Facebook IPO cross, the SEC found orders stuck for more than two hours; how long a state stays unknown is itself a model input. The probabilities and costs here are illustrative.'),
    ('29.9', 'nasdaq_fb', "The SEC found that a design limitation in Nasdaq's system for matching the Facebook IPO's buy and sell orders disrupted the opening cross: more than 30,000 orders were stuck for over two hours, and more than 38,000 marketable orders entered between 11:11 and 11:30 a.m. were left out of the cross. Nasdaq paid a USD 10 million penalty without admitting or denying the findings. A matching engine's state machine must define what happens to orders that arrive while it is computing.", "A fictional opening cross sets one price that maximizes matched volume. Buy limits are 1,000 at 6,050, 1,500 at 6,025 and 2,000 at 6,000; sell limits are 800 at 5,975, 1,200 at 6,000, 1,500 at 6,025 and 1,000 at 6,050. Find the cross price and volume. While the engine computes, a buy of 1,500 at 6,050 arrives. Compute the cross if it is included, and the late order's fills if it is held for continuous trading after the cross, with leftover sells keeping price and time priority. What must the engine's rule say?", "Matched volume at each price is the smaller of buys at or above it and sells at or below it: 800 at 5,975, 2,000 at 6,000, 2,500 at 6,025 and 1,000 at 6,050. The cross is 2,500 shares at 6,025. Including the late buy raises demand at 6,025 to 4,000, so the cross becomes 3,500 shares at the same price. Held back, the late order trades after the cross against the leftover sells: 1,000 at 6,025 (the unfilled part of the 6,025 sell) and 500 at 6,050, an average of IDR 6,033.33. Either rule is workable; what fails is having none. The engine needs a stated cut-off for the cross, a defined state for every order arriving after it (queued, rejected or carried into continuous trading), and a bound on how long the computation may take, with a test that sends orders during it. The order book here is illustrative; the SEC's findings concern Nasdaq's system, not this example."),
]
