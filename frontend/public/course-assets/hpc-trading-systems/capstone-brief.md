# Capstone brief: Capstone: a high-performance trading core in C with a Python control layer

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Start with the worksheet: change the kill rule from 2 severe rejects to 3 (the last field of live.lim), rerun, and report the accepted intents, the rejects by reason, the kill-switch line, the final position, the cash, the journal hash and the replay result. Say what the change would have meant had the two faults been a real broken release.

Then build the full core on your own computer, in C17 or C++17, with a Python 3 control and analysis layer, and score it against the rubric below. Each criterion earns full marks only when its evidence is in your repository, test output or report.

The core contains: a market-data handler that replays an ITCH-style binary file; an SPSC ring between an I/O thread and the logic thread; a book and a strategy hook on the logic thread; pre-trade risk with a kill switch; order encoding to a simulated gateway; a journal with snapshots; deterministic replay; a failover drill; and latency histograms.

1. **Determinism.** Replaying the same journal through two runs and two builds gives identical decision streams and state hashes, checked by an automated test.
2. **Concurrency.** The threaded build is ThreadSanitizer-clean under a stress test, and every shared variable has a named owner or synchronization.
3. **Risk.** Unit tests cover each check at, just inside and just outside its limit, and the kill switch, including a test that it does not depend on the component it protects against.
4. **Journal and recovery.** A torn or corrupted record is detected, and a killed core restarts from snapshot plus journal to the same state hash within a measured, stated time.
5. **Latency.** p50, p99 and p99.9 are measured open-loop over repeated runs, with the clock's resolution, the machine and the spread across runs stated.
6. **Release check.** A script replays the stored journals through the previous and the new build and lists every changed decision.
7. **Control layer.** Python starts and stops the core, passes the configuration, which is journaled, and produces the analysis from the logs alone.
8. **Limitations.** A README states what the core does not model: queue position, partial fills, exchange behaviour and the hardware the numbers came from.

## What a complete submission contains

With the kill switch set to 3 severe rejects, the two faults are rejected but never engage it: 29 intents are accepted instead of 19, the position limit rejects 8 instead of 4, the kill switch rejects none, and its line reads 0, meaning it never engaged. The final position is still 100 shares, cash is −100,480,000 share-ticks, and the journal hash becomes 17886663241721007377, partly because the journaled limits now end in 3. The replay reads 300, 1000, 50 and 3 back from the journal and still gives 0 mismatched decisions, because the journal and the logic are the same. Had the faults been a broken release, the checks would have stopped each bad order, but the release would have kept trading after showing two clear signs of failure; with the setting at 2 it was halted after the second. A full-marks submission contains the repository with a build script, tests that run green from a clean checkout, a ThreadSanitizer log, the journal format and a sample journal with its hash, the replay script and its output across two builds, the failover drill's timings, the latency report with its method and spread, and a README with the limitations. Each criterion's evidence is named in the report, so that a reviewer can rerun it.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
