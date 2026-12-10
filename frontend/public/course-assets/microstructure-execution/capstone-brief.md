# Capstone brief: Capstone: a price–time matching engine and execution simulator

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Start by changing the worksheet's parent order: send all 3,000 shares as one market order at event 9 (list position 8), and set the quantities of events 16 and 22 (positions 15 and 21) to 0. Report the trades, the trade-log and final-book checksums, the shares bought, the average price and each IS component in IDR and bps. Explain why the implementation shortfall falls although the order is incomplete. Then charge the 1,000 unbought shares at the end-of-run best ask instead, assuming they could be bought there, and compare the result with the TWAP's 91.86 bps.

Then build the full project on your own computer, in Python or C/C++, and score it against this rubric. Each criterion earns full marks only when its evidence is in your repository or test output.

1. **Order validation.** The engine rejects off-tick prices, using IDX's published bands (IDR 1 below IDR 200 up to IDR 25 at IDR 5,000 and above, with the intermediate bands taken from the current IDX rules), quantities that are not whole lots of 100, and prices outside a configurable auto-rejection range. Each rule has a passing test, and every rejection is logged with its reason.
2. **Priority rules.** Unit tests show price priority, time priority at one price, partial fills at the resting price, a marketable limit order resting its remainder, a market order discarding its remainder, a quantity reduction keeping time priority, and the documented treatment of replaces, with the venue rule you model cited.
3. **Invariants.** After every event in every test, the book is uncrossed, no quantity is negative, the conservation identity holds exactly, and every order is in exactly one state.
4. **Deterministic replay.** The engine replays a logged event stream twice, and on a second machine or build, with identical SHA-256 hashes of the trade log and final book; a test fails if they differ.
5. **Property-based test.** At least 1,000 random event streams of add, cancel, reduce and market orders agree trade for trade with a brute-force reference engine, and failing cases shrink to a minimal example.
6. **Strategy simulator.** TWAP, VWAP, POV and an Almgren–Chriss schedule run against the same seeded synthetic flow, each reporting fills, average price, participation and unfilled shares.
7. **Cost attribution.** Each run reports delay, execution, opportunity and fee costs in IDR and bps of the paper notional, and they reconcile with the paper-portfolio check to the rupiah.
8. **Comparison and limitations.** Strategies are compared over at least 100 seeds with means and dispersion, not one path. The README states the limitations: flow that does not react to the strategy, no queue-reactive arrivals, no latency, no hidden or iceberg orders, a single venue, and illustrative rather than complete IDX rules.

## What a complete submission contains

With one 3,000-share market order at event 9, the engine produces 8 trades for 6,000 shares and the same 2 rejections. The new trade-log checksum is 257886851 and the final-book checksum is 235772710. Event 9 takes all 2,000 shares of order 3 at 6,050 and finds no other ask: orders 1 and 5 were consumed by event 8, and the next offers arrive later. The remaining 1,000 shares are discarded, so the desk buys only 2,000, at an average of IDR 6,050.00.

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

Worked check of criterion 3 for the worksheet run. Accepted quantity is 21,800: every add and market order except the two rejected ones, event 7's 300 and event 21's 300. Traded volume is 7,000, cancelled 1,000 (order 3's remainder), reduced 400 (order 2, from 1,000 to 600), discarded 0 and resting 6,400 (3,500 bid and 2,900 offered). So 2 × 7,000 + 1,000 + 400 + 0 + 6,400 = 21,800, and the residual is zero. In the variant, the 1,000 shares of event 9 that found no offer are discarded, and the identity still balances.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
