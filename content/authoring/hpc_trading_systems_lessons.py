"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 35.1-35.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_hpc_trading_systems.py."""

LESSONS = [
    {
        "id": '35.1',
        "part": 1,
        "title": 'Low-latency architecture: the tick-to-trade path, tail budgets and measurement',
        "objective": 'Lay out a tick-to-trade path with an end-to-end tail budget, show why stage percentiles do not add, and measure latency open-loop so that coordinated omission does not hide stalls.',
        "principle": r"""Lesson 9.10 reported benchmark distributions for a research engine and warned that a handful of runs cannot estimate a production p99. Lesson 9.23 listed what an operational budget contains: data age, queue waiting, computation, risk checks and outbound delay. This lesson turns to the live path: how a trading core is laid out to keep its tail short, and how to measure that tail honestly.

**The tick-to-trade path.** A market-data packet reaches the network interface card (NIC). The operating system's network stack, or a kernel-bypass library that maps the NIC's receive queue into user space, hands it to the application. The application parses the message, updates its order book, runs the strategy, runs pre-trade risk checks, encodes an order and sends it. Tick-to-trade latency is the time from the packet's arrival to the order's departure. In this lesson a latency is an integer number of nanoseconds (ns), and 1 µs is 1,000 ns.

**Budgets are percentiles.** Sort $n$ measured latencies as $L_{(1)}\le\dots\le L_{(n)}$. The nearest-rank $p$-th percentile is $q_p=L_{(k)}$ with $k=\lceil p\,n\rceil$, so among 1,000 messages the p99 is the 990th value and the p99.9 the 999th. A budget such as "p99 at most 5,000 ns" promises that at most 1% of messages take longer. The mean makes a poor budget: one 60,000 ns stall among a thousand 1,500 ns messages raises the mean by under 60 ns and says nothing about how often stalls happen.

**Percentiles do not add.** End-to-end latency is the sum of the stage latencies, $L=\sum_j X_j$. Means add; percentiles do not. Suppose stage $j$ stalls on a share $s_j$ of messages, independently of the other stages. If every $s_j$ is below 1%, every stage's p99 excludes its stalls, and every stage can meet a budget sized for its normal work. A message meets at least one stall with probability
$$\Pr[\text{stall}]=1-\prod_j(1-s_j),$$
which for three stages at 0.5% each is 1.49%, more than the 1% a p99 may exclude. The end-to-end p99 is then a stalled message, however comfortably each stage met its own budget. Stage budgets show where the time goes; the promise has to be checked on the end-to-end distribution, and stall probability needs a budget of its own.

**Coordinated omission.** A closed-loop load generator sends a message, waits for the response and only then sends the next. When the core stalls, the generator stops sending. The messages a real feed would have delivered during the stall, which would have queued behind it, never enter the record. Gil Tene's README for the wrk2 load generator calls this the Coordinated Omission effect: high-latency responses make "the load generator coordinating with the server to avoid measurement during high latency periods". wrk2's remedy is the one used here, an open-loop schedule: message $i$ is due at time $i\,g$ for a fixed gap $g$, whether or not the core is ready, and its latency runs from the time it should have been sent. With service times $S_i$ on one core, the wait obeys the Lindley recursion $W_i=\max(0,\,W_{i-1}+S_{i-1}-g)$ with $W_0=0$, and the response time is $R_i=W_i+S_i$. A stall of length $D$ delays roughly the next $D/(g-\bar S)$ messages, where $\bar S$ is the normal service time.

**Mechanical sympathy and the memory hierarchy.** Fowler's account of the LMAX architecture uses "mechanical sympathy", the phrase Martin Thompson likes to use, borrowed from racing drivers: knowing the hardware well enough to work with it. Drepper (2007) quotes Intel's access times for a Pentium M: at most 1 cycle for a register, about 3 for the L1 data cache, about 14 for L2 and about 240 for main memory. These are figures for a 2007 processor, given here only to show the scale of the gaps; measure the processor you deploy on. Caches move memory in lines, not bytes. Drepper calls 64 bytes the norm, and the Disruptor paper (Thompson et al.) says lines are typically 32 to 256 bytes, 64 being the most common. If two variables written by different threads share a line, the line has to move between the cores' caches on the writes, which is the same write contention as one shared variable. Both sources call this false sharing, and the remedy is to keep independently written variables on separate lines.

**The LMAX architecture.** Fowler describes a Business Logic Processor that runs on a single thread, keeps all its state in memory and, in his words, can handle 6 million orders per second on that thread. An input disruptor takes messages off the network, unmarshals, replicates and journals them; an output disruptor marshals the results for the network. Because the business logic is deterministic, its state can be rebuilt by replaying the journalled input, the subject of Lesson 35.8. The business logic makes no calls to external services: a slow call would halt the only thread that processes orders, so the interaction ends with an output event and resumes when a later input event arrives. The Disruptor paper motivates the single writer with a measurement: its authors report that incrementing a 64-bit counter 500 million times took 300 ms on one thread, 10,000 ms with an uncontended lock and 224,000 ms with two threads contending for the lock, on a 2.4 GHz Westmere EP, in Java. A contended lock, they explain, is arbitrated by a context switch into the kernel.

**Off the hot path.** Some operations have no useful worst case. The C standard says nothing about how long `malloc` takes, and an allocator may take a lock or ask the kernel for pages. A system call enters the kernel, which may run another thread before it returns. A low-latency core therefore allocates its buffers at start-up, as the Disruptor pre-allocates every ring-buffer entry, and hands logging and disk writes to another thread through a pre-allocated queue (Lesson 35.3).

**Risk is a stage, not an option.** Pre-trade risk checks sit between the strategy and the send. Lesson 9.21 validated a whole proposed fill before committing it; in a live core that check is a stage with its own percentile budget. It is not something to move out of the path to save time. In its market-access-rule order against Knight Capital, the SEC found that Knight did not have adequate controls at a point immediately prior to its submission of orders to the market.

**Evidence.** Synthetic experiment: every latency in the worked example comes from a seeded generator with illustrative parameters, and the stall-share formula and the Lindley recursion are theoretical models applied to those draws. The cache access times, the counter benchmark and LMAX's throughput quoted above are figures reported by Drepper (quoting Intel), the Disruptor authors and Fowler for the systems they describe, historical observations not re-measured here; the clock-resolution and NumPy results in the workflow come from one test machine.""",
        "case": r"""The fictional Cedar Capital trading core processes 1,000 simulated messages through seven stages: rx (receive), parse, book, strategy, risk, encode and tx (send). Each stage takes a base time plus uniform jitter. With probability 1% to 4%, depending on the stage, it adds a short tail of 100 to 399 ns, standing in for a cache miss. In rx, strategy and tx it also stalls with probability 0.5%, adding 20,000 to 79,999 ns, standing in for an interrupt, a page fault or a preemption. Every number is an illustrative assumption drawn from a seeded 64-bit linear congruential generator, so the worksheet prints the same figures on every compiler.

**Step 1: the distribution.** The mean tick-to-trade latency is 2,373.1 ns, but the median (p50) is 1,595 ns. The stalls pull the mean 778 ns above the median. The p99 is 43,565 ns, the p99.9 is 75,715 ns and the maximum is 79,721 ns.

**Step 2: stage budgets.** The desk gave the seven stages illustrative p99 budgets of 900, 550, 600, 800, 550, 500 and 900 ns. They total 4,800 ns, inside its 5,000 ns end-to-end target. All seven stages meet their budgets, with p99s of 776 (rx), 234 (parse), 486 (book), 669 (strategy), 322 (risk), 89 (encode) and 758 ns (tx). Yet the end-to-end p99 is 43,565 ns. The formula predicts $\Pr[\text{stall}]=1-0.995^{3}=1.49\%$, about 15 stalled messages per thousand. This sample has 13 stalled messages, more than the 10 that a p99 over 1,000 messages may exclude. So the 990th message in rank order is a stalled one, even though no stage stalled on more than 1% of its messages.

**Step 3: coordinated omission.** Put the same messages on an open-loop schedule, one due every 5,000 ns, which is 200,000 messages per second. The load, mean service time divided by the gap, is 47.5%. 219 messages arrive while the core is still busy and have to queue. Measured from the due time, the p99 is 89,400 ns and the p99.9 is 105,258 ns, and 206 of the 1,000 responses exceed 10,000 ns. A closed-loop recorder sends nothing while the core is busy, so it keeps only the 781 messages that found the core idle. Its p99 is 54,646 ns, and it records only 10 responses over 10,000 ns. It misses 196 of the 206 slow responses and understates the p99 by 34,754 ns. Three of the 13 stalls fell due while the core was busy and were dropped with the queue, which is why its p99 differs from Step 1's. The stalls the recorder kept are still visible; what disappeared is the queue behind them.""",
        "workflow": r"""**Measure open-loop on your machine.** The harness below schedules a message every 5,000 ns, spins until each is due and measures from the due time, so a slow message delays the ones behind it just as a feed would. It builds warning-free with Apple clang 21 and GCC 16 (`cc -std=c17 -O2 -Wall -Wextra openloop.c -o openloop`):

```c
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <time.h>

static uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000u + (uint64_t)ts.tv_nsec;
}

static volatile uint64_t sink;

static void handle(uint64_t i) {             /* stand-in for parse, book, strategy, risk */
    uint64_t x = i;
    for (int k = 0; k < 200; k++) x = x * 6364136223846793005u + 1u;
    sink = x;
}

enum { N = 100000 };
static uint64_t lat[N];

int main(void) {
    struct timespec res;
    clock_getres(CLOCK_MONOTONIC, &res);
    fprintf(stderr, "clock resolution: %ld ns\n", res.tv_nsec);
    const uint64_t gap = 5000;               /* ns between due times */
    const uint64_t t0 = now_ns() + 1000000;  /* start 1 ms from now */
    for (uint64_t i = 0; i < N; i++) {
        const uint64_t due = t0 + i * gap;
        while (now_ns() < due) {}            /* spin; never wait for a reply */
        handle(i);
        lat[i] = now_ns() - due;             /* measured from the due time */
    }
    FILE *f = fopen("lat.bin", "wb");
    if (!f || fwrite(lat, sizeof lat[0], N, f) != N) return 1;
    return fclose(f) != 0;
}
```

Read the clock's resolution before trusting a number. On the macOS 26 machine used to test this recipe, `CLOCK_MONOTONIC` reported a resolution of 1,000 ns, too coarse to resolve a sub-microsecond handler, so most samples read 0. In that case time a batch of handler calls or use a finer clock. Analyse the file with NumPy, computing the rank in integers:

```python
import numpy as np

lat = np.sort(np.fromfile("lat.bin", dtype=np.uint64))
n = len(lat)

def nearest_rank(q_per_10000):
    k = max(1, -(-q_per_10000 * n // 10000))   # ceil(q n / 10000) in integers
    return int(lat[k - 1])

for name, q in [("p50", 5000), ("p99", 9900), ("p99.9", 9990)]:
    print(name, nearest_rank(q), "ns")
print("max", int(lat[-1]), "ns; over 10,000 ns:", int((lat > 10_000).sum()), "of", n)
```

`np.percentile(x, 99.9, method="inverted_cdf")` implements the same rule but forms the rank in floating point. With NumPy 2.5.3 and 1,000 samples it returned the 1,000th value, not the 999th.

**Diagnostics.**
- Report p50, p99, p99.9 and the maximum together with $n$, the gap, the load and where the clock starts and stops. A p99.9 from 1,000 samples is the second-largest value, so it rests on very little data.
- Repeat the run several times on a quiet machine and report the median and range of each percentile, as Lesson 9.10 asked for benchmark timings.
- Count stalls per stage and end to end, and compare the end-to-end share with the formula for $\Pr[\text{stall}]$.
- Record closed-loop and open-loop at the same rate. A large gap between them is coordinated omission, not noise.

**Failure modes.**
- Budgeting the mean, or adding stage p99s and calling the total an end-to-end p99.
- A load generator that waits for each reply.
- A per-message `malloc`, synchronous log write or system call on the hot path.
- Two threads writing adjacent fields of one structure.
- Moving the risk stage off the path to meet a budget.

**When the model fails.** The open-loop schedule above ran at a load of 47.5%. Suppose the desk instead sizes the feed rate from the median: at 1,595 ns per message, one message every 2,000 ns, or 500,000 per second, looks comfortable. Load is the mean service time over the gap, however, and the stalls that the median ignores lift the mean to 2,373.1 ns, so the load is 118.7%. The worksheet replays the same 1,000 messages at that rate. After message 253, the first with a stall, no message finds the core idle: 756 messages queue, 748 responses exceed 10,000 ns, the p99 is 552,347 ns, and the last message's response is 475,213 ns. The rule of thumb that a stall delays about $D/(g-\bar S)$ messages assumes that each backlog drains before the next stall. Here messages without a stall take 1,616.4 ns on average, so a 50,000 ns stall needs about 130 messages to drain, while stalls arrive every 76.9 messages on average, and the backlogs pile up. The check that would have caught this is already in the worksheet: compute the load from the mean, stalls included, and confirm the target rate with an open-loop run before trusting any percentile.

**What to report.** State the measured path, the clock and its resolution, the schedule and load, $n$, the percentiles with the nearest-rank rule, the repetitions with their spread, and the stall threshold you used.""",
        "formula": 'q_p=L_{(\\lceil p\\,n\\rceil)},\\qquad \\Pr[\\text{stall}]=1-\\prod_{j}(1-s_j),\\qquad W_i=\\max(0,\\;W_{i-1}+S_{i-1}-g),\\quad R_i=W_i+S_i',
        "language": 'c',
        "code": r"""/* Cedar Capital trading core: a simulated tick-to-trade path.
   Every latency is an integer number of nanoseconds (ns). Nothing here is timed:
   the latencies come from a seeded generator, so every compiler prints the same numbers. */
#define N 1000
#define STAGES 7
#define HMAX 524288u   /* counting-sort range: 0 .. HMAX-1 ns */
#define GAP 5000u      /* open-loop schedule: one message due every GAP ns */
#define SLOW 10000u    /* a response slower than this is counted */

static const char *stage_name[STAGES] = {"rx", "parse", "book", "strategy", "risk", "encode", "tx"};
static const uint32_t base_ns[STAGES]   = {300, 80, 120, 250, 90, 60, 300};
static const uint32_t jitter_ns[STAGES] = {200, 40, 80, 150, 40, 30, 200};
static const uint32_t budget_ns[STAGES] = {900, 550, 600, 800, 550, 500, 900};
/* Probabilities in parts per 10,000: a short tail (100-399 ns) and a rare stall (20000-79999 ns). */
static const uint32_t miss_p[STAGES]  = {300, 200, 400, 400, 200, 100, 300};
static const uint32_t stall_p[STAGES] = {50, 0, 0, 50, 0, 0, 50};

static uint64_t lcg_state = 20261210u;

static uint32_t draw(uint32_t m) {   /* 64-bit LCG; uniform integer in [0, m) */
    lcg_state = lcg_state * 6364136223846793005u + 1442695040888963407u;
    return (uint32_t)((lcg_state >> 33) % m);
}

static uint32_t stage_ns[STAGES][N];
static uint32_t total_ns[N];
static uint32_t resp_ns[N];
static uint32_t kept_ns[N];
static uint16_t hist[HMAX];
static uint32_t sorted[N];

/* Counting sort of xs[0..n) into sorted[]; returns 0 if a value is out of range. */
static int counting_sort(const uint32_t *xs, uint32_t n) {
    memset(hist, 0, sizeof hist);
    for (uint32_t i = 0; i < n; i++) {
        if (xs[i] >= HMAX) return 0;
        hist[xs[i]]++;
    }
    uint32_t k = 0;
    for (uint32_t v = 0; v < HMAX; v++)
        for (uint32_t c = 0; c < hist[v]; c++) sorted[k++] = v;
    return 1;
}

/* Nearest-rank percentile of sorted[0..n): q in parts per 10,000, rank = ceil(q n / 10000). */
static uint32_t pct(uint32_t n, uint32_t q) {
    uint64_t rank = ((uint64_t)q * n + 9999u) / 10000u;
    if (rank < 1) rank = 1;
    return sorted[rank - 1];
}

static int cmp_u32(const void *a, const void *b) {   /* for qsort, ascending */
    uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b;
    return (x > y) - (x < y);
}

int main(void) {
    /* Step 1: seven stage latencies per message; four draws per stage, always. */
    for (uint32_t i = 0; i < N; i++) {
        uint32_t sum = 0;
        for (uint32_t s = 0; s < STAGES; s++) {
            uint32_t t = base_ns[s] + draw(jitter_ns[s]);
            uint32_t miss = draw(10000u) < miss_p[s];
            uint32_t stall = draw(10000u) < stall_p[s];
            uint32_t extra = draw(60000u);
            if (miss) t += 100u + extra % 300u;
            if (stall) t += 20000u + extra;
            stage_ns[s][i] = t;
            sum += t;
        }
        total_ns[i] = sum;
    }

    /* Step 2: the distribution of tick-to-trade latency. */
    uint64_t total_sum = 0;
    for (uint32_t i = 0; i < N; i++) total_sum += total_ns[i];
    if (!counting_sort(total_ns, N)) return 1;
    uint32_t p99_total = pct(N, 9900);
    printf("Messages: %d\n", N);
    printf("Mean tick-to-trade ns: %.1f\n", (double)total_sum / N);
    printf("p50 ns: %" PRIu32 "\n", pct(N, 5000));
    printf("p99 ns: %" PRIu32 "\n", p99_total);
    printf("p99.9 ns: %" PRIu32 "\n", pct(N, 9990));
    printf("Max ns: %" PRIu32 "\n", sorted[N - 1]);

    /* Step 3: every stage against its own p99 budget. */
    printf("\nStage p99 against an illustrative budget:\n");
    uint32_t sum_budget = 0, met = 0;
    for (uint32_t s = 0; s < STAGES; s++) {
        if (!counting_sort(stage_ns[s], N)) return 1;
        uint32_t p = pct(N, 9900);
        sum_budget += budget_ns[s];
        met += p <= budget_ns[s];
        printf("%s p99 ns (budget %" PRIu32 "): %" PRIu32 "\n", stage_name[s], budget_ns[s], p);
    }
    uint32_t stalled = 0;
    for (uint32_t i = 0; i < N; i++) {
        uint32_t any = 0;
        for (uint32_t s = 0; s < STAGES; s++) any |= stage_ns[s][i] >= 20000u;
        stalled += any;
    }
    printf("Stages within budget: %" PRIu32 "\n", met);
    printf("Sum of stage budgets ns: %" PRIu32 "\n", sum_budget);
    printf("Messages with a stall: %" PRIu32 "\n", stalled);
    printf("End-to-end p99 ns: %" PRIu32 "\n", p99_total);

    /* Step 4: an open-loop schedule. Message i is due at i * GAP and waits behind earlier ones.
       A closed-loop recorder never sends the messages that fall due while the core is busy. */
    uint64_t free_at = 0;
    uint32_t kept = 0, queued = 0;
    for (uint32_t i = 0; i < N; i++) {
        uint64_t due = (uint64_t)i * GAP;
        uint64_t start = due > free_at ? due : free_at;
        free_at = start + total_ns[i];
        resp_ns[i] = (uint32_t)(free_at - due);
        if (start == due) kept_ns[kept++] = total_ns[i];
        else queued++;
    }
    uint32_t slow_open = 0, slow_closed = 0;
    for (uint32_t i = 0; i < N; i++) slow_open += resp_ns[i] > SLOW;
    for (uint32_t i = 0; i < kept; i++) slow_closed += kept_ns[i] > SLOW;
    printf("\nOpen-loop schedule, one message every %u ns:\n", GAP);
    printf("Load percent: %.1f\n", 100.0 * (double)total_sum / ((double)N * GAP));
    printf("Messages that queued: %" PRIu32 "\n", queued);
    if (!counting_sort(resp_ns, N)) return 1;
    printf("Open-loop p99 ns: %" PRIu32 "\n", pct(N, 9900));
    printf("Open-loop p99.9 ns: %" PRIu32 "\n", pct(N, 9990));
    printf("Open-loop responses over 10000 ns: %" PRIu32 "\n", slow_open);
    if (!counting_sort(kept_ns, kept)) return 1;
    printf("Closed-loop samples kept: %" PRIu32 "\n", kept);
    printf("Closed-loop p99 ns: %" PRIu32 "\n", pct(kept, 9900));
    printf("Closed-loop samples over 10000 ns: %" PRIu32 "\n", slow_closed);

    /* When the model fails: the feed rate is sized from the median. A message every 2,000 ns
       looks safe against a p50 of 1,595 ns, but the load is set by the mean, stalls included.
       Responses can exceed HMAX here, so this part sorts with qsort, not counting_sort. */
    const uint32_t burst_gap = 2000u;
    static uint32_t burst_ns[N];
    uint64_t b_free = 0, plain_sum = 0;
    uint32_t b_queued = 0, b_slow = 0, b_last_idle = 0, n_plain = 0;
    for (uint32_t i = 0; i < N; i++) {
        uint64_t due = (uint64_t)i * burst_gap;
        uint64_t start = due > b_free ? due : b_free;
        b_free = start + total_ns[i];
        burst_ns[i] = (uint32_t)(b_free - due);
        if (start == due) b_last_idle = i + 1;          /* messages numbered from 1 */
        else b_queued++;
        b_slow += burst_ns[i] > SLOW;
        uint32_t any = 0;
        for (uint32_t s = 0; s < STAGES; s++) any |= stage_ns[s][i] >= 20000u;
        if (!any) { plain_sum += total_ns[i]; n_plain++; }
    }
    uint32_t b_last = burst_ns[N - 1];
    qsort(burst_ns, N, sizeof burst_ns[0], cmp_u32);
    double plain_mean = (double)plain_sum / (double)n_plain;
    printf("\nBurst feed, one message every %" PRIu32 " ns:\n", burst_gap);
    printf("Burst: load percent: %.1f\n", 100.0 * (double)total_sum / ((double)N * burst_gap));
    printf("Burst: messages that queued: %" PRIu32 "\n", b_queued);
    printf("Burst: responses over 10000 ns: %" PRIu32 "\n", b_slow);
    printf("Burst: p99 ns: %" PRIu32 "\n", burst_ns[((uint64_t)9900u * N + 9999u) / 10000u - 1]);
    printf("Burst: response of the last message ns: %" PRIu32 "\n", b_last);
    printf("Burst: last message that found the core idle: %" PRIu32 "\n", b_last_idle);
    printf("Burst: mean service without a stall ns: %.1f\n", plain_mean);
    if (plain_mean < burst_gap)
        printf("Burst: messages to drain one 50000 ns stall: %.0f\n", 50000.0 / (burst_gap - plain_mean));
    if (stalled > 0)
        printf("Burst: messages between stalls on average: %.1f\n", (double)N / stalled);
    return 0;
}""",
        "expected": r"""Messages: 1000
Mean tick-to-trade ns: 2373.1
p50 ns: 1595
p99 ns: 43565
p99.9 ns: 75715
Max ns: 79721

Stage p99 against an illustrative budget:
rx p99 ns (budget 900): 776
parse p99 ns (budget 550): 234
book p99 ns (budget 600): 486
strategy p99 ns (budget 800): 669
risk p99 ns (budget 550): 322
encode p99 ns (budget 500): 89
tx p99 ns (budget 900): 758
Stages within budget: 7
Sum of stage budgets ns: 4800
Messages with a stall: 13
End-to-end p99 ns: 43565

Open-loop schedule, one message every 5000 ns:
Load percent: 47.5
Messages that queued: 219
Open-loop p99 ns: 89400
Open-loop p99.9 ns: 105258
Open-loop responses over 10000 ns: 206
Closed-loop samples kept: 781
Closed-loop p99 ns: 54646
Closed-loop samples over 10000 ns: 10

Burst feed, one message every 2000 ns:
Burst: load percent: 118.7
Burst: messages that queued: 756
Burst: responses over 10000 ns: 748
Burst: p99 ns: 552347
Burst: response of the last message ns: 475213
Burst: last message that found the core idle: 253
Burst: mean service without a stall ns: 1616.4
Burst: messages to drain one 50000 ns stall: 130
Burst: messages between stalls on average: 76.9""",
        "task": "Change the worksheet's schedule gap GAP to 8000 ns and the stall probability of the rx and tx stages from 50 to 25 parts per 10,000; strategy keeps 50. Before you run it, predict which printed figures change and in which direction. Then report the end-to-end p99, the number of stalled messages, the load, the open-loop p99 and the closed-loop p99. Explain why a 5,000 ns p99 budget checked on the closed-loop record now passes while the open-loop record fails it.",
        "solution": 'The expected stall share falls to 1 − 0.9975² × 0.995 = 0.997%, and the sample now has 6 stalled messages, fewer than the 10 a p99 over 1,000 messages may exclude. The end-to-end p99 therefore drops to 2,219 ns, within the 5,000 ns budget. The mean falls to 1,994.0 ns, while the p50 (1,594 ns) barely moves, and the p99.9 is still a stall at 75,715 ns. The stage p99s stay inside their budgets: rx 772 ns and tx 723 ns, with the other five unchanged. With one message every 8,000 ns the load is 24.9%. Still, 56 messages queue, 55 open-loop responses exceed 10,000 ns, and the open-loop p99 is 63,273 ns (p99.9 77,376 ns). The closed-loop recorder keeps 944 samples, sees 5 over 10,000 ns and reports a p99 of 2,219 ns. It passes because the 5 stalls it kept are 0.53% of its samples, while the roughly 50 messages that queued behind those stalls are exactly the samples it never sent. On a real feed those messages exist, so 5.5% of responses exceed 10,000 ns, and the core fails its p99 promise by a factor of about 13.',
        "questions": [
            ('Three independent stages of a trading core each stall on 0.4% of messages and otherwise stay inside their own p99 budgets. With nearest-rank percentiles over many messages, what share of messages meets at least one stall, and where does the end-to-end p99 fall?', '1.20%, so the end-to-end p99 lands on a stalled message', '0.40%, so the end-to-end p99 stays inside the summed budgets', '1.20%, but the end-to-end p99 stays inside the summed budgets', "The share is 1 − (1 − 0.004)³ = 1 − 0.988048 = 1.1952%, about 1.20%. That exceeds the 1% a p99 may exclude, so the 99th-percentile message carries a stall even though no stage's p99 does. The 0.40% option treats the three stages' stalls as if they always struck the same messages. The answer of 1.20% with the p99 inside the summed budgets gets the share right but forgets that a p99 can exclude only 1% of messages."),
            ('In the LMAX architecture as Fowler describes it, the business logic needs a credit check from an external service before it accepts an order. How is that interaction organised?', 'It emits an output event, and the reply comes back later as an input event', 'It calls the service directly, since the input disruptor journals the call', 'It calls the service from a second business-logic thread that shares the book', 'Fowler explains that an external call is slow and, on a single thread, would halt all order processing, so the interaction ends with an output event and resumes when another input event arrives. Journalling the input does not make a blocking call any faster. A second thread writing the same book would break the single-writer design that the Disruptor paper motivates.'),
            ("Messages fall due every 10 µs on an open-loop schedule, and one core serves them in order. Message 0 takes 35 µs and every later message takes 2 µs. Measured from each message's due time, how many of messages 0 to 9 take longer than 10 µs?", '4', '1', '3', 'Message 0 takes 35 µs. Message 1 is due at 10 µs, starts at 35 and finishes at 37, so it takes 27 µs. Message 2 is due at 20 and finishes at 39 (19 µs), message 3 is due at 30 and finishes at 41 (11 µs), and message 4 is due at 40 and finishes at 43 (3 µs). From message 5 on, each takes 2 µs. That makes 4 responses above 10 µs. A closed-loop recorder sees only 1, the stall itself, because messages 1 to 4 fell due while the core was busy. The answer 3 counts the queue but forgets the stalled message.'),
            ('Two threads on different cores each increment their own 64-bit counter. The counters are adjacent fields of one 64-byte-aligned structure. What do the Disruptor paper and Drepper predict?', 'The line moves between the cores on writes, as if both were one variable', 'No contention: each thread writes a different address and takes no lock', 'No contention: aligned 64-bit stores are atomic on the cores that run them', "Caches keep memory coherent in whole lines, and both counters sit in one 64-byte line. Every write by one core must take the line from the other core's cache, the write contention of a single shared variable; both sources call this false sharing. Different addresses do not help when they share a line, and the atomicity of a store says nothing about which cache owns the line. Placing each counter on its own line removes the effect."),
        ],
        "references": [
            ('Thompson et al. 2011 · LMAX Disruptor: high performance alternative to bounded queues for exchanging data between concurrent threads', 'https://lmax-exchange.github.io/disruptor/disruptor.html'),
            ('Fowler 2011 · The LMAX Architecture', 'https://martinfowler.com/articles/lmax.html'),
            ('Drepper 2007 · What every programmer should know about memory', 'https://www.akkadia.org/drepper/cpumemory.pdf'),
            ('Tene · wrk2 README: constant-throughput load and coordinated omission', 'https://github.com/giltene/wrk2'),
        ],
        "terms": [
            ('Tick-to-trade latency', "The time from a market-data packet's arrival at the network card to the departure of the order it triggers, through receive, parse, book, strategy, risk, encode and send."),
            ('Coordinated omission', 'A measurement error in which a load generator that waits for each response stops sending during a stall, so the slow responses that the stall would have caused are never recorded.'),
            ('False sharing', 'Contention between threads that write different variables lying in the same cache line; the line moves between cores on the writes as if the variables were one.'),
        ],
    },
    {
        "id": '35.2',
        "part": 1,
        "title": 'Event-driven trading systems: decoding, sequencing and a single-writer book',
        "objective": 'Decode fixed-width big-endian feed messages, dispatch them through a handler table to a single-writer book, enforce sequence numbers so duplicates and gaps cannot corrupt state, and verify the result with a state hash.',
        "principle": r"""Lesson 5.1 gave every event a stable identity and separated event time from receipt time. Lesson 29.1 rebuilt a two-sided book for the fictional IDX stock CDRX from a fixed list of 12 add, cancel and execution events, and its recipe parsed an ITCH 5.0 Add Order message in Python. Lesson 9.22 said that duplicated messages, sequence gaps and out-of-order arrivals each need an explicit policy. This lesson builds the core that applies those policies, in C, at the byte level.

**Events, commands and state.** An event records something that has already happened, such as "the exchange added order 1001". A command asks for something to happen, such as "send this order", and may be refused. State is what the core knows now. Market data reaches the core as events, and the core emits commands. Fowler's Event Sourcing pattern stores every change to state as an event. The current state is then a fold of the log,
$$s_n=f(s_{n-1},e_n),\qquad s_0=\varnothing,$$
so it can be discarded and rebuilt by re-running the events, or reconstructed as of any earlier event. Lesson 35.8 develops snapshots and replay; here the fold is the whole design.

**One writer.** Every handler that changes the book runs on one thread, in sequence order. The book needs no locks, and the fold is deterministic: the same events in the same order give the same state. This is the single-writer design of Lesson 35.1, applied to a feed handler.

**Sequencing.** The ITCH specification describes the feed as a series of sequenced messages and notes that they are typically carried by a higher-level protocol that takes care of sequencing and delivery. Whatever that layer is, the core needs one rule, with a counter `expected` that starts at 1:
- if the frame's sequence number equals `expected`, apply it and increment `expected`;
- if it is smaller, the frame is a duplicate, so drop it;
- if it is larger, there is a gap, so stop applying frames for this feed and recover the missing ones first (Lesson 35.6).

A gap is never skipped. In a market-by-order feed, a lost delete leaves a phantom order in the book, and a lost add makes every later message for that order unknown.

**Idempotency comes from the sequencer.** An ITCH Order Executed message is a delta: the specification says that several executions on one order are cumulative. Applying "executed 120 shares" twice removes 240, so the handler is not idempotent by itself. The duplicate check in front of it makes the whole pipeline idempotent: a frame delivered twice changes the state once. A message that carried the order's new total ("order 1001 now shows 180") would be idempotent alone, but it would no longer say what happened.

**Dispatch tables and fixed lengths.** The first byte of every ITCH message is its type. A table of 256 handler pointers, indexed by that byte, replaces a chain of comparisons; an empty entry is an unknown type. In ITCH 5.0 each type has a fixed length: 36 bytes for Add Order ("A"), 31 for Order Executed ("E"), 23 for Order Cancel ("X") and 19 for Order Delete ("D"). A frame whose length disagrees with its type is rejected before any field is read. The specification also intends the stock locate code, a small integer in every message, to serve as an array index for instrument lookups.

**Decoding bytes.** The specification defines all integer fields as big-endian (network byte order) and unsigned unless noted, alpha fields as ASCII padded with spaces, prices as integers with implied decimals (Price(4) has four), and timestamps as nanoseconds since midnight in 6 bytes. Decode each field byte by byte into an unsigned 64-bit integer, `v = (v << 8) | p[i]`. This works on any host byte order and any alignment. Casting the buffer to a struct pointer does not: in C, reading an object through a pointer of an incompatible type, or through a misaligned pointer, is undefined behaviour, and the struct's padding need not match the wire.

**I/O apart from logic, and back-pressure.** Receiving packets, framing and journalling belong to I/O threads; one logic thread folds the events. A bounded queue joins them (Lesson 35.3 builds it), and Lessons 5.25 and 9.20 set its overload policy. The logic thread never blocks on I/O. When the queue fills, dropping messages is not an option for this feed, because of the phantom-order problem above. The I/O side must either stall the producer or stop trading the instrument and recover its book.

**State hashes.** To compare two folds, hash the state, not the memory. Visit the live orders in a canonical order (ascending reference number) and feed each integer field to FNV-1a, a simple 64-bit hash: start from 14695981039346656037, and for each byte $b$ set $h\leftarrow(h\oplus b)\times1099511628211 \bmod 2^{64}$. Never hash a struct's raw bytes, whose padding is unspecified. FNV-1a detects accidental differences, but it is not a cryptographic hash and does not detect tampering.

**Evidence.** Synthetic: the nine frames are fictional messages hand-built to the ITCH 5.0 layouts, and every figure is computed exactly from them by the sequencing rule and the fold, which are design rules rather than estimates. The message formats come from Nasdaq's specification; no market data or timing measurement is involved.""",
        "case": r"""The Cedar Capital core receives nine frames for one fictional Nasdaq-style stock, "CDRN", with stock locate 7. Each frame has an 8-byte sequence number and a 2-byte length, a header that stands in for the sequencing layer, followed by an ITCH 5.0 message. All prices are Price(4) integers: 1,012,500 means 101.2500.

**Step 1: the wire.** Frames 1 to 4 add four orders: buy 1001 for 300 at 101.2500, buy 1002 for 200 at 101.2400, sell 1003 for 400 at 101.2700 and sell 1004 for 100 at 101.2600. Frame 5 executes all 100 shares of 1004, frame 6 cancels 150 shares of 1003, frame 7 executes 120 shares of 1001 and frame 8 deletes 1002. The feed then delivers frame 7 a second time. The nine frames occupy 369 bytes: four adds of 10 + 36 bytes, three executions of 10 + 31, a cancel of 10 + 23 and a delete of 10 + 19. Order reference 1001 sits at message offset 11 as `00 00 00 00 00 00 03 e9`, because 1001 is 0x3E9. The FNV-1a hash of the wire is 9746762965791181075.

**Step 2: the fold with the sequencer.** Eight frames are applied and the repeated frame 7 is dropped as a duplicate. There are no gaps and the handlers reject nothing. Frame 5 takes 1004 to zero shares, which kills it, as the specification requires when an order's display shares reach zero. Frame 6 leaves 1003 with 250, frame 7 leaves 1001 with 180, and frame 8 removes 1002. Two orders remain live: the best bid is 101.2500 for 180 shares and the best ask is 101.2700 for 250. Executed shares total 100 + 120 = 220. The state hash is 15967767736553715064, and folding the same bytes a second time gives the same hash, which is the event-sourcing property in its smallest form.

**Step 3: the fold without the sequencer.** Now apply every frame as it comes. Nine frames are applied, and the duplicate execution takes 1001 from 180 to 60 shares. Executed shares become 340, and the state hash becomes 2699931393152583923. Nothing in the book itself looks wrong: 60 shares is a plausible size. Only the sequence check, or a comparison of state hashes with an independent decoder, reveals that 120 shares were removed that never traded.""",
        "workflow": r"""**Cross-check the decoder.** Write a second decoder in another language from the specification's offset tables and compare every field it decodes with the C parser's, frame by frame. This is the differential-testing idea of Lesson 5.44, which compared a vectorized and an event-driven backtest. Python's `struct` module with a `>` prefix reads big-endian fields with no padding. The recipe was tested with Python 3.14; it reports a truncated header or message instead of raising, and stops there:

```python
import struct

HEAD = struct.Struct(">QH")                     # this course's frame: sequence, length
LAYOUT = {                                      # ITCH 5.0 field offsets from the specification
    b"A": struct.Struct(">cHH6sQcI8sI"),        # 36 bytes
    b"E": struct.Struct(">cHH6sQIQ"),           # 31 bytes
    b"X": struct.Struct(">cHH6sQI"),            # 23 bytes
    b"D": struct.Struct(">cHH6sQ"),             # 19 bytes
}

def frames(wire):
    pos = 0
    while pos < len(wire):
        if pos + HEAD.size > len(wire):
            yield None, None                    # truncated header: stop
            return
        seq, n = HEAD.unpack_from(wire, pos)
        end = pos + HEAD.size + n
        if end > len(wire):
            yield seq, None                     # truncated message: stop
            return
        msg = wire[pos + HEAD.size:end]
        pos = end
        layout = LAYOUT.get(msg[:1])
        if layout is None or layout.size != n:
            yield seq, None                     # unknown type or wrong length
        else:
            yield seq, layout.unpack(msg)
```

The 6-byte timestamp comes back as bytes; convert it with `int.from_bytes(ts, "big")`. Check that each `layout.size` equals the length in the specification before trusting the format string.

**Diagnostics.**
- Check the invariants after every applied frame: no negative or zero-share live order, no execution or cancel larger than the displayed shares, no reference used twice, and the best bid below the best ask.
- Count frames by outcome (applied, duplicate, gap, unknown type, wrong length, rejected by a handler) and alarm on any count other than applied.
- Fold the same captured bytes twice, and on two machines, and compare state hashes. Any difference means a handler reads something outside the frames.
- Run the decoder under AddressSanitizer and UndefinedBehaviorSanitizer with truncated and corrupted frames (Lesson 9.11).

**Failure modes.**
- Reading a field with `memcpy` into a host integer, or by casting the buffer to a struct, and forgetting that the wire is big-endian.
- Shifting a byte left by 24 or more without first widening it: `p[0] << 24` promotes to `int` and overflows when the byte is 0x80 or larger.
- Treating a gap as a duplicate, or skipping it to keep the book live.
- Handlers that read the wall clock, a random number or a global outside the book, so that replays diverge.
- Hashing raw struct bytes, padding included.

**When the model fails.** The sequencer finds a gap only when a later frame arrives. Suppose the wire ends just before frame 8, so the delete of order 1002 and the repeated frame 7 never arrive, and the stock then goes quiet. The worksheet folds the 7 frames that did arrive: all 7 are applied, with 0 duplicates and 0 gaps, and the best bid and ask are 101.2500 for 180 shares and 101.2700 for 250, exactly as in Step 2. Yet 3 orders are live instead of 2. Order 1002 still shows 200 shares at 101.2400, just below the best bid, and the state hash differs from the correct fold's. Every invariant in the diagnostics holds and every frame's outcome is "applied", so nothing alarms, and the phantom stays in the book until a later frame reveals the gap. A periodic heartbeat from the sequencing layer, carrying the next sequence number it will send, would have caught it: the core expects 8, so a heartbeat announcing 9 exposes the missing frame within one heartbeat interval, whether or not the stock trades.

**What to report.** Give the specification version and message types handled, the framing and sequencing rule, the counts by outcome, the state hash with its field order, and the result of the differential test.""",
        "formula": 's_n=f(s_{n-1},e_n),\\quad s_0=\\varnothing;\\qquad \\text{apply } e \\iff \\mathrm{seq}(e)=\\text{expected};\\qquad h_k=\\big(h_{k-1}\\oplus b_k\\big)\\times p \\bmod 2^{64}',
        "language": 'c',
        "code": r"""/* Cedar Capital trading core: decode ITCH-style binary frames and fold them into a book.
   Message layouts follow TotalView-ITCH 5.0 (A, E, X, D). The frame header in front of each
   message (8-byte sequence number, 2-byte length) is this worksheet's own simplification of
   the higher-level protocol that sequences the feed. All integers are big-endian. */
#define MAXBUF 512
#define MAXORD 16
#define LOCATE 7u

static uint8_t wire[MAXBUF];
static size_t wire_len;

static void put(uint64_t v, int nbytes) {          /* append v as nbytes big-endian bytes */
    for (int i = nbytes - 1; i >= 0; i--)
        if (wire_len < MAXBUF) wire[wire_len++] = (uint8_t)(v >> (8 * i));
}

static void head(uint64_t seq, uint16_t len, char type, uint64_t ts) {
    put(seq, 8); put(len, 2);                       /* frame header */
    put((uint8_t)type, 1); put(LOCATE, 2); put(0, 2); put(ts, 6);   /* ITCH common header */
}

static void add_order(uint64_t seq, uint64_t ts, uint64_t ref, char side, uint32_t shares, uint32_t price) {
    head(seq, 36, 'A', ts);
    put(ref, 8); put((uint8_t)side, 1); put(shares, 4);
    for (int i = 0; i < 8; i++) put((uint8_t)"CDRN    "[i], 1);
    put(price, 4);
}
static void executed(uint64_t seq, uint64_t ts, uint64_t ref, uint32_t shares, uint64_t match) {
    head(seq, 31, 'E', ts); put(ref, 8); put(shares, 4); put(match, 8);
}
static void cancelled(uint64_t seq, uint64_t ts, uint64_t ref, uint32_t shares) {
    head(seq, 23, 'X', ts); put(ref, 8); put(shares, 4);
}
static void deleted(uint64_t seq, uint64_t ts, uint64_t ref) {
    head(seq, 19, 'D', ts); put(ref, 8);
}

static uint64_t be(const uint8_t *p, int n) {     /* decode n big-endian bytes */
    uint64_t v = 0;
    for (int i = 0; i < n; i++) v = (v << 8) | (uint64_t)p[i];
    return v;
}

struct order { uint64_t ref; uint32_t shares; uint32_t price; uint8_t side; uint8_t live; };
struct book { struct order o[MAXORD]; uint64_t executed_shares; };
struct stats { uint32_t applied, duplicates, gaps, bad_type, bad_len, rejected; };

static struct order *find(struct book *b, uint64_t ref) {
    for (int i = 0; i < MAXORD; i++)
        if (b->o[i].live && b->o[i].ref == ref) return &b->o[i];
    return NULL;
}

/* Handlers: return 0 if applied, 1 if rejected. Each one is the only writer of the book. */
static int on_add(struct book *b, const uint8_t *m) {
    if (find(b, be(m + 11, 8))) return 1;
    for (int i = 0; i < MAXORD; i++)
        if (!b->o[i].live) {
            b->o[i] = (struct order){be(m + 11, 8), (uint32_t)be(m + 20, 4), (uint32_t)be(m + 32, 4), m[19], 1};
            return 0;
        }
    return 1;
}
static int reduce(struct book *b, const uint8_t *m, int is_exec) {
    struct order *o = find(b, be(m + 11, 8));
    uint32_t q = (uint32_t)be(m + 19, 4);
    if (!o || q > o->shares) return 1;
    o->shares -= q;
    if (o->shares == 0) o->live = 0;               /* zero display shares: the order is dead */
    if (is_exec) b->executed_shares += q;
    return 0;
}
static int on_exec(struct book *b, const uint8_t *m) { return reduce(b, m, 1); }
static int on_cancel(struct book *b, const uint8_t *m) { return reduce(b, m, 0); }
static int on_delete(struct book *b, const uint8_t *m) {
    struct order *o = find(b, be(m + 11, 8));
    if (!o) return 1;
    o->live = 0;
    return 0;
}

typedef int (*handler)(struct book *, const uint8_t *);
static handler table[256];
static uint16_t msg_len[256];

static void install(void) {
    table['A'] = on_add;    msg_len['A'] = 36;
    table['E'] = on_exec;   msg_len['E'] = 31;
    table['X'] = on_cancel; msg_len['X'] = 23;
    table['D'] = on_delete; msg_len['D'] = 19;
}

static uint64_t fnv(uint64_t h, uint64_t v) {      /* FNV-1a over 8 bytes, least significant first */
    for (int i = 0; i < 8; i++) { h ^= (v >> (8 * i)) & 0xffu; h *= 1099511628211u; }
    return h;
}

/* State hash: live orders in ascending reference order, then executed shares. Never raw struct bytes. */
static uint64_t state_hash(const struct book *b) {
    uint64_t h = 14695981039346656037u, last = 0;
    for (;;) {
        const struct order *next = NULL;
        for (int i = 0; i < MAXORD; i++)
            if (b->o[i].live && b->o[i].ref > last && (!next || b->o[i].ref < next->ref)) next = &b->o[i];
        if (!next) break;
        h = fnv(h, next->ref); h = fnv(h, next->side); h = fnv(h, next->shares); h = fnv(h, next->price);
        last = next->ref;
    }
    return fnv(h, b->executed_shares);
}

/* state = fold(apply, empty book, frames). With check_seq, the sequencer applies only seq == expected. */
static uint64_t fold(int check_seq, struct book *b, struct stats *st) {
    memset(b, 0, sizeof *b);
    memset(st, 0, sizeof *st);
    uint64_t expected = 1;
    size_t pos = 0;
    while (pos + 10 <= wire_len) {
        uint64_t seq = be(wire + pos, 8);
        uint16_t len = (uint16_t)be(wire + pos + 8, 2);
        const uint8_t *m = wire + pos + 10;
        if (len == 0 || pos + 10 + len > wire_len) { st->bad_len++; break; }
        pos += 10u + len;
        if (check_seq && seq < expected) { st->duplicates++; continue; }
        if (check_seq && seq > expected) { st->gaps++; break; }   /* stop: recover before applying more */
        expected = seq + 1;
        if (!table[m[0]]) { st->bad_type++; continue; }
        if (len != msg_len[m[0]]) { st->bad_len++; continue; }
        if (table[m[0]](b, m)) st->rejected++;
        else st->applied++;
    }
    return state_hash(b);
}

static void best(const struct book *b, uint8_t side, uint32_t *price, uint32_t *shares) {
    *price = 0; *shares = 0;
    for (int i = 0; i < MAXORD; i++) {
        const struct order *o = &b->o[i];
        if (!o->live || o->side != side) continue;
        int better = *shares == 0 || (side == 'B' ? o->price > *price : o->price < *price);
        if (better) { *price = o->price; *shares = o->shares; }
        else if (o->price == *price) *shares += o->shares;
    }
}

int main(void) {
    install();
    const uint64_t t0 = 34200000000000u;               /* 09:30:00 in ns since midnight */
    add_order(1, t0 + 1000, 1001, 'B', 300, 1012500);   /* price(4): 101.2500 */
    add_order(2, t0 + 2000, 1002, 'B', 200, 1012400);
    add_order(3, t0 + 3000, 1003, 'S', 400, 1012700);
    add_order(4, t0 + 4000, 1004, 'S', 100, 1012600);
    executed(5, t0 + 5000, 1004, 100, 1);
    cancelled(6, t0 + 6000, 1003, 150);
    executed(7, t0 + 7000, 1001, 120, 2);
    deleted(8, t0 + 8000, 1002);
    executed(7, t0 + 7000, 1001, 120, 2);               /* the same frame delivered again */

    uint64_t wire_hash = 14695981039346656037u;
    for (size_t i = 0; i < wire_len; i++) { wire_hash ^= wire[i]; wire_hash *= 1099511628211u; }
    printf("Bytes on the wire: %zu\n", wire_len);
    printf("Reference bytes of frame 1:");
    for (int i = 0; i < 8; i++) printf(" %02x", wire[10 + 11 + i]);
    printf("\nWire FNV-1a: %" PRIu64 "\n", wire_hash);

    struct book b;
    struct stats st;
    uint64_t h = fold(1, &b, &st);
    uint32_t bid_px, bid_sh, ask_px, ask_sh, live = 0;
    for (int i = 0; i < MAXORD; i++) live += b.o[i].live;
    best(&b, 'B', &bid_px, &bid_sh);
    best(&b, 'S', &ask_px, &ask_sh);
    printf("\nWith the sequencer:\n");
    printf("Frames applied: %" PRIu32 "\n", st.applied);
    printf("Duplicates dropped: %" PRIu32 "\n", st.duplicates);
    printf("Gaps: %" PRIu32 "\n", st.gaps);
    printf("Rejected by handlers: %" PRIu32 "\n", st.rejected);
    printf("Live orders: %" PRIu32 "\n", live);
    printf("Best bid: %" PRIu32 ".%04" PRIu32 " x %" PRIu32 " shares\n", bid_px / 10000, bid_px % 10000, bid_sh);
    printf("Best ask: %" PRIu32 ".%04" PRIu32 " x %" PRIu32 " shares\n", ask_px / 10000, ask_px % 10000, ask_sh);
    printf("Executed shares: %" PRIu64 "\n", b.executed_shares);
    printf("State hash: %" PRIu64 "\n", h);

    struct book b2;
    struct stats st2;
    printf("Replay gives the same hash: %d\n", fold(1, &b2, &st2) == h);

    uint64_t h_naive = fold(0, &b2, &st2);
    printf("\nWithout the sequencer:\n");
    printf("Naive frames applied: %" PRIu32 "\n", st2.applied);
    printf("Naive executed shares: %" PRIu64 "\n", b2.executed_shares);
    printf("Naive state hash: %" PRIu64 "\n", h_naive);

    /* When the model fails: the wire ends just before frame 8, so the delete of 1002 and the
       repeated frame 7 never arrive, and no later frame shows the sequencer a gap. */
    size_t full_len = wire_len, cut = 0;
    uint32_t on_wire = 0;
    uint64_t next_expected = 1;
    while (cut + 10 <= full_len && be(wire + cut, 8) != 8) {
        if (be(wire + cut, 8) == next_expected) next_expected++;   /* the sequencer's counter */
        cut += 10u + (size_t)be(wire + cut + 8, 2);
        on_wire++;
    }
    wire_len = cut;
    struct book b3;
    struct stats st3;
    uint64_t h_tail = fold(1, &b3, &st3);
    wire_len = full_len;
    uint32_t live3 = 0;
    for (int i = 0; i < MAXORD; i++) live3 += b3.o[i].live;
    best(&b3, 'B', &bid_px, &bid_sh);
    best(&b3, 'S', &ask_px, &ask_sh);
    const struct order *ghost = find(&b3, 1002);
    printf("\nWire cut just before frame 8:\n");
    printf("Tail loss: frames on the wire: %" PRIu32 "\n", on_wire);
    printf("Tail loss: frames applied: %" PRIu32 "\n", st3.applied);
    printf("Tail loss: duplicates dropped: %" PRIu32 "\n", st3.duplicates);
    printf("Tail loss: gaps: %" PRIu32 "\n", st3.gaps);
    printf("Tail loss: live orders: %" PRIu32 "\n", live3);
    printf("Tail loss: best bid: %" PRIu32 ".%04" PRIu32 " x %" PRIu32 " shares\n", bid_px / 10000, bid_px % 10000, bid_sh);
    printf("Tail loss: best ask: %" PRIu32 ".%04" PRIu32 " x %" PRIu32 " shares\n", ask_px / 10000, ask_px % 10000, ask_sh);
    if (ghost)
        printf("Tail loss: order 1002 still live at %" PRIu32 ".%04" PRIu32 ", shares: %" PRIu32 "\n",
               ghost->price / 10000, ghost->price % 10000, ghost->shares);
    printf("Tail loss: state hash equals the correct fold: %d\n", h_tail == h);
    printf("Tail loss: next sequence number expected: %" PRIu64 "\n", next_expected);
    return 0;
}""",
        "expected": r"""Bytes on the wire: 369
Reference bytes of frame 1: 00 00 00 00 00 00 03 e9
Wire FNV-1a: 9746762965791181075

With the sequencer:
Frames applied: 8
Duplicates dropped: 1
Gaps: 0
Rejected by handlers: 0
Live orders: 2
Best bid: 101.2500 x 180 shares
Best ask: 101.2700 x 250 shares
Executed shares: 220
State hash: 15967767736553715064
Replay gives the same hash: 1

Without the sequencer:
Naive frames applied: 9
Naive executed shares: 340
Naive state hash: 2699931393152583923

Wire cut just before frame 8:
Tail loss: frames on the wire: 7
Tail loss: frames applied: 7
Tail loss: duplicates dropped: 0
Tail loss: gaps: 0
Tail loss: live orders: 3
Tail loss: best bid: 101.2500 x 180 shares
Tail loss: best ask: 101.2700 x 250 shares
Tail loss: order 1002 still live at 101.2400, shares: 200
Tail loss: state hash equals the correct fold: 0
Tail loss: next sequence number expected: 8""",
        "task": 'Edit the worksheet so that frame 6 (the cancel) is sent before frame 5 (the execution), and delete the line that sends frame 7 a second time. Predict, then run and report, for both folds: frames applied, gaps, live orders, the best bid and ask, executed shares and the state hash. Explain why the fold without the sequencer reaches the same state as the worked example here, and why that is not a reason to drop the gap rule.',
        "solution": "With the sequencer, frames 1 to 4 are applied. Frame 6 then arrives while the core expects 5, so the core records 1 gap and stops. It shows 4 live orders, a best bid of 101.2500 for 300 shares and a best ask of 101.2600 for 100 shares, 0 executed shares, and state hash 9471611829684305950. The wire is now 328 bytes. Without the sequencer, all 8 frames are applied, executed shares are 220 and the state hash is 15967767736553715064, the same as the worked example's correct fold. It agrees only because the two swapped frames touch different orders, 1003 and 1004, and so commute. Had they touched the same order, for example an execution of 100 shares of 1003 followed by a delete of its remaining 300, the swap would apply the delete first. The execution would then name an order that no longer exists and be rejected, and the 100 executed shares would be lost. A sequencer cannot know which frames commute without understanding each one, so it keeps the simple rule: hold at the gap, recover the missing frame by retransmission or snapshot, and only then continue. A production handler may buffer a few later frames while it waits, but it never applies them out of order.",
        "questions": [
            ('An ITCH 5.0 Add Order message carries its 8-byte order reference number at offset 11. The eight bytes there are 00 00 00 00 00 01 86 a0. What is the order reference number?', '100,000', '34,464', '11,566,933,792,459,325,440', 'ITCH integers are big-endian, so the value is 0x0186A0 = 1 × 65,536 + 134 × 256 + 160 = 100,000. The answer 34,464 is 0x86A0 and drops the 01 byte. The 20-digit answer reads the same bytes as little-endian, which is what a memcpy into a host integer gives on a little-endian processor.'),
            ("A feed handler's sequencer expects frame 42 next and receives frame 43. Under the rule of applying only the expected sequence number, what should it do?", 'Stop applying this feed and recover frame 42 before going on', 'Apply frame 43 now and apply frame 42 whenever it arrives', 'Skip frame 42 and apply frame 43, since one message is minor', 'Frame 43 is ahead of the expected 42, so 42 is missing. The handler has to recover 42, by retransmission or snapshot, before it applies 43. Applying 43 first breaks the order the fold depends on, and an execution or delete can refer to an order that frame 42 adds. Skipping 42 leaves the book permanently inconsistent, because a lost add or delete is never corrected by later messages.'),
            ('A resting sell order shows 900 shares. The feed delivers an Order Executed for 300 shares with sequence 88, the same frame again with sequence 88, and then an Order Cancel for 200 shares with sequence 89. How many shares does the order show with a sequencer that drops duplicates, and how many without one?', '400 with the sequencer; 100 without', '400 with the sequencer; 400 without', '100 with the sequencer; 100 without', 'With the sequencer, the repeated frame 88 is dropped: 900 − 300 − 200 = 400. Without it, the execution is applied twice because ITCH executions are cumulative deltas: 900 − 300 − 300 − 200 = 100. The option with 400 for both assumes the handler is idempotent on its own, which a delta handler is not. The option with 100 for both forgets that the sequencer drops the second frame 88.'),
            ('Two replicas fold the same 10,000 captured frames. Both report 10,000 frames applied and no gaps, but their state hashes differ. Which cause fits?', 'A handler depends on an input outside the frames, such as a clock read', "FNV-1a's 64-bit multiply wraps around differently on different processors", 'Big-endian fields decode to different values on a little-endian host', 'A fold is deterministic only if every handler depends on nothing but the state and the frame, so a clock read, a random number or an uninitialised variable makes replicas diverge. FNV-1a uses unsigned 64-bit arithmetic, which C defines to wrap modulo 2^64 on every processor. A byte-by-byte decoder gives the same value on any host, whatever its byte order.'),
        ],
        "references": [
            ('Fowler 2005 · Event Sourcing', 'https://martinfowler.com/eaaDev/EventSourcing.html'),
            ('Nasdaq · TotalView-ITCH 5.0 specification', 'https://nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/NQTVITCHspecification.pdf'),
        ],
        "terms": [
            ('Event sourcing', "Recording every change to an application's state as an event in an ordered log, so that the current state is a fold of the log and can be rebuilt by replaying it."),
            ('Sequencer', 'The check in front of the handlers that applies a frame only if its sequence number is the next expected one, dropping duplicates and stopping at gaps.'),
            ('Idempotent operation', 'An operation whose effect is the same whether it is applied once or several times. An ITCH execution is a delta, so it becomes idempotent only behind a sequencer.'),
        ],
    },
    {
        "id": '35.3',
        "part": 1,
        "title": 'Lock-free data structures: progress guarantees, CAS, ABA and memory order',
        "objective": 'Classify a concurrent structure by its progress guarantee, trace a CAS-based bounded queue under an explicit interleaving, prevent ABA with a tagged index, and place release and acquire correctly in a single-producer, single-consumer ring.',
        "principle": r"""Lesson 9.20 built a single-threaded bounded ring and warned that a concurrent version needs a valid publication protocol, not atomics sprinkled on its indices. Lesson 9.14 defined a data race and published results through a thread join, and Lesson 35.1 introduced the single-writer principle. This lesson supplies the protocol: what "lock-free" promises, how compare-and-swap (CAS) builds shared structures, where ABA comes from, and which memory orders make a ring correct.

**Progress guarantees.** Herlihy (1991) calls an implementation wait-free if any process can complete any operation in a finite number of steps, regardless of how fast the other processes run. Michael and Scott (1996) call an algorithm non-blocking if, whenever processes are trying to operate on the structure, some operation completes within a finite number of steps. That system-wide guarantee is what "lock-free" usually means today: the system always progresses, though one thread may starve. A weaker guarantee, usually called obstruction-freedom, promises completion only to a thread that eventually runs alone. A blocking algorithm lets one delayed thread stop the others indefinitely; Michael and Scott list preemption, page faults and cache misses as sources of such delays. They also describe algorithms that use no locks yet let a slow process delay faster ones indefinitely. Avoiding mutexes does not, by itself, buy a progress guarantee.

**Compare-and-swap.** $\mathrm{CAS}(x,e,d)$ atomically checks whether $x=e$. If so, it stores $d$ and succeeds. If not, it fails, and in C11 it writes the current value of $x$ back into $e$. A CAS loop reads, computes and retries on failure. It is lock-free, because a failed CAS means another thread's CAS succeeded, but it is not wait-free, because a thread can lose every time. Herlihy derived a hierarchy of objects: atomic read/write registers sit at the bottom and cannot build wait-free versions of many simple data types, and test&set and fetch&add are also weak, but universal objects exist from which any sequential object can be built wait-free. Michael and Scott name compare-and-swap and load-linked/store-conditional as the universal primitives their queue needs.

**The Michael–Scott queue.** Their non-blocking queue is a singly linked list with Head and Tail pointers. Head always points to a dummy node, and Tail points to the last or the second-to-last node. An enqueuer links its node to the last node's next pointer with CAS, then swings Tail with another CAS. Any thread that finds Tail lagging advances it with its own CAS, so a stalled enqueuer cannot hold the others back.

**A bounded alternative.** A trading core usually prefers a fixed array, which avoids allocation on the hot path (Lesson 35.1). One design gives each of the $C$ slots a sequence number, starting with slot $i$ holding $i$.
- A producer reads the shared enqueue position $p$. If its slot's sequence equals $p$, the slot is free for this lap, and the producer claims it with $\mathrm{CAS}(\text{enq},p,p+1)$. It then writes the payload and publishes the slot by setting the sequence to $p+1$.
- A consumer at position $p$ waits for the sequence to equal $p+1$, claims the position with CAS on the dequeue position and reads the payload. It then frees the slot for the next lap by setting the sequence to $p+C$.

The weakness follows from the steps. A producer paused between its claim and its publish leaves a hole that the consumer cannot pass, even when later slots are full. In Michael and Scott's terms the design uses no locks but is not non-blocking. Whether that matters depends on whether a producer can be preempted between those two steps.

**ABA.** Michael and Scott describe the problem. A process reads a value A, computes, and attempts CAS. The CAS can succeed when it should not if, in between, other processes changed A to B and back to A. The most common solution pairs a modification counter with the pointer, reads them together and increments the counter on every successful CAS. They note that this makes ABA extremely unlikely rather than impossible: the counter can wrap. It also needs either a double-word CAS or array indices small enough to share one word with the counter. The worksheet packs a 32-bit tag and a 32-bit slot index into one 64-bit word.

**C11 memory orders.** `<stdatomic.h>` offers `memory_order_relaxed`, `consume`, `acquire`, `release`, `acq_rel` and `seq_cst`. cppreference documents them for C, citing C17 §7.17.1/4 and §7.17.3, and C++ `std::atomic` uses the same orders.
- **Relaxed.** Guarantees atomicity and a consistent modification order for that one variable, and orders nothing else.
- **Release–acquire.** If a release store in thread A is read by an acquire load of the same variable in thread B, the store synchronizes with the load. Every write A made before the store, plain non-atomic writes included, is then visible to B after the load.
- **Sequentially consistent.** Adds a single total order of all such operations that every thread observes.

cppreference also explains the hardware cost of release–acquire. On strongly ordered systems such as x86 it needs no extra instructions for most operations and constrains only the compiler; weakly ordered systems such as ARM need special instructions. The Cambridge table of mappings from C/C++11 atomics to processors shows where sequential consistency costs more. On x86 every load, `seq_cst` included, is a plain MOV, but a `seq_cst` store is a LOCK XCHG, or a MOV followed by MFENCE, because x86-TSO lets a later load pass an earlier store. On ARMv8 in AArch64 state the table maps `seq_cst` loads and stores to the load-acquire and store-release instructions LDAR and STLR, with no separate DMB fence; Apple clang 21 emits exactly `ldar` and `stlr` for them, and `xchgq` for the store on an x86-64 target. cppreference's statement that total sequential ordering needs a full memory fence on all multi-core systems is therefore too broad for AArch64, where the table and the compiler use load-acquire and store-release instead. Strong hardware ordering is not sequential consistency, and a program that passes tests on one processor can still be wrong.

**The SPSC ring.** With one producer and one consumer, each index has exactly one writer, so no CAS is needed. Michael and Scott cite a wait-free queue by Lamport for this single-enqueuer, single-dequeuer case. Two release–acquire pairs make it correct:
- the producer writes the slot and then stores `tail` with release, and the consumer loads `tail` with acquire before reading the slot;
- the consumer reads the slot and then stores `head` with release, and the producer loads `head` with acquire before it overwrites that slot.

Without the second pair, the producer may overwrite a slot that the consumer is still reading. Finally, `head` and `tail` are written by different threads, so each gets its own cache line to avoid the false sharing of Lesson 35.1.

**Evidence.** Synthetic: the queue and free-list scenarios are constructed interleavings, computed exactly. The progress guarantees and memory orders are definitions from the cited papers and documentation; the recipe's sums, race reports and compiler output come from one test machine.""",
        "case": r"""The Cedar Capital core runs two producer threads, A and B (two feed handlers), and one consumer C (the business logic), over a 4-slot queue of the bounded design above. A enqueues 11, 12 and 13 and B enqueues 21, 22 and 23. The worksheet replaces real threads with a 41-step schedule: each letter lets one thread perform one atomic step (read the position and slot, attempt the CAS, or finish), so every run is the same interleaving.

**Step 1: a lost race.** A and B claim positions 0 and 1 and publish them. Both then read position 2; A's CAS moves the enqueue position to 3 first, so B's CAS finds 3 where it expected 2 and fails. B rereads and claims position 3. Over the whole schedule there are 12 successful CAS operations, 6 claims by producers and 6 by the consumer, and 1 failed CAS that was retried.

**Step 2: full.** A then reads position 4. Its slot, 4 mod 4 = 0, still holds 11 with sequence 1, below 4, so the queue is full for A: the producer saw full once.

**Step 3: the hole.** C consumes 11, 21 and 12, freeing slot 0 with sequence 0 + 4 = 4. A claims position 4 and publishes 13. C now wants position 3, but B claimed it in Step 1 and has not published, so slot 3 still shows sequence 3, not 4. C sees empty twice, and both times a later slot (position 4, holding 13) was already ready. Only when B publishes 22 can C take 22 and then 13. B finally claims position 5 and publishes 23. The consumed order is 11, 21, 12, 22, 13, 23. Each producer's items come out in its own order, and the position-weighted checksum $\sum_k k\,v_k$ is 380.

**Step 4: ABA on a free list.** A free list of slot indices runs 3 → 5 → 7. Thread T1 starts a pop: it reads head 3 (tag 0) and next 5, then pauses. Thread T2 pops 3, pops 5, which is now in use, and pushes 3 back, so the head is 3 again. With an untagged 32-bit head, T1's CAS expecting 3 succeeds and sets the head to slot 5, a slot in use. With the tagged 64-bit head, T2's three changes moved the tag to 3, so T1's CAS expecting (tag 0, index 3) fails. `atomic_compare_exchange_strong_explicit` writes the current word, tag 3, back into T1's expected value. T1 rereads next = 7, and its retry succeeds, leaving the head at slot 7 with tag 4. On both test compilers `ATOMIC_LLONG_LOCK_FREE` is 2, so the 64-bit CAS is lock-free.""",
        "workflow": r"""**Build a real SPSC ring on your machine.** The recipe below is the ring of the Principle with C11 atomics and POSIX threads. It builds warning-free with Apple clang 21 and GCC 16 (`cc -std=c17 -O2 -pthread spsc.c -o spsc`). On the test machine, an Apple M2 Pro whose `sysctl hw.cachelinesize` reports 128 bytes, it delivered ten million items with the correct sum, and a 200,000-item run under ThreadSanitizer (`-fsanitize=thread`) reported no race. `CACHE_LINE` is a per-target constant: build with `-DCACHE_LINE=64` for a processor with the 64-byte lines that Lesson 35.1's sources call the most common size. A wrong value can cost speed through false sharing, but it cannot make the ring incorrect:

```c
#include <pthread.h>
#include <stdalign.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>

#define CAP 1024u                           /* a power of two */
#define N 10000000u
#ifndef CACHE_LINE
#define CACHE_LINE 128                      /* hw.cachelinesize on the M2 Pro test machine */
#endif                                      /* a wrong value costs speed, not correctness */

struct spsc {
    alignas(CACHE_LINE) _Atomic uint64_t head;      /* written only by the consumer */
    alignas(CACHE_LINE) _Atomic uint64_t tail;      /* written only by the producer */
    alignas(CACHE_LINE) uint64_t buf[CAP];
};
static struct spsc q;

static int push(uint64_t v) {
    uint64_t t = atomic_load_explicit(&q.tail, memory_order_relaxed);   /* own counter */
    uint64_t h = atomic_load_explicit(&q.head, memory_order_acquire);   /* pairs with pop's release */
    if (t - h == CAP) return 0;                                         /* full */
    q.buf[t % CAP] = v;                                                 /* ordinary write */
    atomic_store_explicit(&q.tail, t + 1, memory_order_release);        /* publish the slot */
    return 1;
}

static int pop(uint64_t *v) {
    uint64_t h = atomic_load_explicit(&q.head, memory_order_relaxed);
    uint64_t t = atomic_load_explicit(&q.tail, memory_order_acquire);   /* pairs with push's release */
    if (h == t) return 0;                                               /* empty */
    *v = q.buf[h % CAP];
    atomic_store_explicit(&q.head, h + 1, memory_order_release);        /* hand the slot back */
    return 1;
}

static void *producer(void *arg) {
    (void)arg;
    for (uint64_t i = 1; i <= N; i++)
        while (!push(i)) {}
    return NULL;
}

int main(void) {
    pthread_t p;
    if (pthread_create(&p, NULL, producer, NULL) != 0) return 1;
    uint64_t sum = 0, v, got = 0;
    while (got < N)
        if (pop(&v)) { sum += v; got++; }
    pthread_join(p, NULL);
    uint64_t want = (uint64_t)N * (N + 1) / 2;
    printf("received %llu, sum %llu, expected %llu\n", (unsigned long long)got,
           (unsigned long long)sum, (unsigned long long)want);
    return sum != want;
}
```

Then change both release stores to `memory_order_relaxed`. On the test machine (Apple clang 21, arm64), that version printed a wrong sum in 5 of 5 runs of ten million items, for example 49999895812928 against 50000005000000, and a 200,000-item build under ThreadSanitizer reported a data race in `pop`. On x86 the same bug can stay hidden: the mappings table compiles a relaxed store and a release store to the same plain MOV, so unless the compiler moves the payload write past the relaxed store, which the relaxed order permits, the hardware keeps the two stores in order and the sum can come out right. A correct result is not evidence of a correct protocol. In C++ the same ring uses `std::atomic<std::uint64_t>` with `load(std::memory_order_acquire)` and `store(v, std::memory_order_release)`.

**Diagnostics.**
- Write down, for every shared variable, its writer and the release–acquire pair that publishes it, before you write code.
- Run ThreadSanitizer on every concurrent test, and test both on x86 and on a weakly ordered processor such as ARM.
- Explore interleavings deliberately, as the worksheet does. Lesson 35.4 enumerates them exhaustively for a small case.
- Count CAS failures and full or empty observations in production; a rising failure count is contention.

**Failure modes.**
- A relaxed or plain store used to publish a payload.
- A pointer-only CAS on a free list (ABA), or a tag narrow enough to wrap during one thread's pause.
- Calling a design lock-free when a producer that pauses between claiming and publishing blocks the consumer.
- `head` and `tail` on one cache line.
- `volatile` used for synchronization. It provides neither atomicity nor ordering between threads (Lesson 9.14).

**When the model fails.** The tag stops protecting once other threads make $N=2^w$ changes during one pause, $w$ being its width in bits, because the tag is then back at its old value. Suppose the head word leaves only 16 bits for the tag. T1 reads (tag 0, index 3) and pauses. T2 pops 3, 5 and 7, pushes 3, then pops and pushes slot 3 another 32,766 times: 65,536 changes. The 16-bit tag is back at 0, so T1's CAS succeeds and points the head at slot 5, which T2 still holds; the free list now offers 2 slots in use. A 32-bit tag ends at 65,536, and its CAS fails. At an assumed 10 million changes per second, a pause of 6.5536 ms wraps the 16-bit tag and one of 429.5 s the 32-bit tag. The diagnostic is that division: compare $N$ over the peak change rate with the longest pause measured for any thread, and test a schedule that holds one thread paused across a full wrap.

**What to report.** State the progress guarantee and the reason for it, the memory order of each atomic operation, the compiler and processor tested, the ThreadSanitizer result, and the interleavings explored.""",
        "formula": '\\mathrm{CAS}(x,e,d):\\ x=e\\Rightarrow x\\leftarrow d;\\ \\ x\\ne e\\Rightarrow e\\leftarrow x;\\qquad \\text{slot at position }p:\\ \\ \\mathrm{seq}=p\\ (\\text{free}),\\ \\ \\mathrm{seq}=p+1\\ (\\text{ready}),\\ \\ \\mathrm{seq}\\leftarrow p+C\\ (\\text{freed})',
        "language": 'c',
        "code": r"""#include <stdatomic.h>

/* Cedar Capital trading core: a bounded multi-producer queue with a sequence number per slot,
   run under an explicit interleaving schedule. Each letter of the schedule lets one thread
   perform one atomic step, so every run is the same interleaving and prints the same counts.
   Real threads and memory orders appear only in the lesson's fenced recipe. */
#define CAP 4u                          /* a power of two, so pos % CAP is pos & (CAP - 1) */

struct slot { uint64_t seq; int64_t value; };
static struct slot ring[CAP];
static uint64_t enq_pos, deq_pos;       /* shared counters, changed only by CAS */

enum { LOAD, CLAIM, FINISH, DONE };
struct thread { char name; int pc; uint64_t pos; int next_item; int n_items; const int64_t *items; };

static uint32_t cas_ok, cas_fail, saw_full, saw_empty, blocked_behind_claim, idle_steps;
static int64_t consumed[8];
static int n_consumed;

static int ready_later(void) {          /* is some slot beyond deq_pos already published? */
    for (uint64_t p = deq_pos + 1; p < enq_pos; p++)
        if (ring[p % CAP].seq == p + 1) return 1;
    return 0;
}

static void producer_step(struct thread *t) {
    struct slot *s = &ring[t->pos % CAP];
    switch (t->pc) {
    case LOAD: {                        /* read the shared position and that slot's sequence */
        t->pos = enq_pos;
        int64_t dif = (int64_t)ring[t->pos % CAP].seq - (int64_t)t->pos;
        if (dif == 0) t->pc = CLAIM;
        else if (dif < 0) saw_full++;   /* the slot still holds an item from one lap earlier */
        break;
    }
    case CLAIM:                         /* CAS enq_pos: pos -> pos + 1 */
        if (enq_pos == t->pos) { enq_pos = t->pos + 1; cas_ok++; t->pc = FINISH; }
        else { cas_fail++; t->pc = LOAD; }
        break;
    case FINISH:                        /* write the payload, then publish (a release store) */
        s->value = t->items[t->next_item];
        s->seq = t->pos + 1;
        t->pc = ++t->next_item == t->n_items ? DONE : LOAD;
        break;
    default:
        idle_steps++;
    }
}

static void consumer_step(struct thread *t) {
    struct slot *s = &ring[t->pos % CAP];
    switch (t->pc) {
    case LOAD: {
        t->pos = deq_pos;
        int64_t dif = (int64_t)ring[t->pos % CAP].seq - (int64_t)(t->pos + 1);
        if (dif == 0) t->pc = CLAIM;
        else if (dif < 0) { saw_empty++; blocked_behind_claim += (uint32_t)ready_later(); }
        break;
    }
    case CLAIM:
        if (deq_pos == t->pos) { deq_pos = t->pos + 1; cas_ok++; t->pc = FINISH; }
        else { cas_fail++; t->pc = LOAD; }
        break;
    case FINISH:                        /* read the payload, then free the slot for the next lap */
        consumed[n_consumed++] = s->value;
        s->seq = t->pos + CAP;
        t->pc = ++t->next_item == t->n_items ? DONE : LOAD;
        break;
    default:
        idle_steps++;
    }
}

/* Part 2: the ABA problem on a free list of slot indices (a stack), head = (tag << 32) | index. */
#define NIL 0xffffffffu
static uint32_t next_free[8];

static uint64_t word(uint32_t tag, uint32_t idx) { return ((uint64_t)tag << 32) | idx; }

int main(void) {
    for (uint64_t i = 0; i < CAP; i++) ring[i].seq = i;   /* slot i is free for position i */
    static const int64_t a_items[3] = {11, 12, 13}, b_items[3] = {21, 22, 23};
    struct thread a = {'A', LOAD, 0, 0, 3, a_items};
    struct thread b = {'B', LOAD, 0, 0, 3, b_items};
    struct thread c = {'C', LOAD, 0, 0, 6, NULL};
    const char *schedule =
        "AABB" "BA"            /* A claims 0, B claims 1, both publish */
        "AB" "A" "B"           /* both read position 2; A's CAS wins, B's fails */
        "BB" "A"               /* B claims 3 but does not publish yet; A publishes 2 */
        "A"                    /* A reads position 4: its slot still holds 11, so full */
        "CCC" "CCC" "CCC"      /* C takes 11, 21, 12 */
        "AAA"                  /* A claims 4 and publishes 13 */
        "C" "C"                /* C waits at 3: B claimed it but has not published */
        "B" "CCC" "CCC"        /* B publishes 22; C takes 22, then 13 */
        "BBB" "CCC";           /* B claims 5 and publishes 23; C takes 23 */
    uint32_t steps = 0;
    for (const char *p = schedule; *p; p++, steps++) {
        if (*p == 'A') producer_step(&a);
        else if (*p == 'B') producer_step(&b);
        else consumer_step(&c);
    }
    int64_t checksum = 0;
    printf("Schedule steps: %" PRIu32 "\n", steps);
    printf("Items consumed: %d\n", n_consumed);
    printf("Consumed order:");
    for (int i = 0; i < n_consumed; i++) { printf(" %" PRId64, consumed[i]); checksum += (i + 1) * consumed[i]; }
    printf("\nPosition-weighted checksum: %" PRId64 "\n", checksum);
    printf("Successful CAS: %" PRIu32 "\n", cas_ok);
    printf("Failed CAS (retried): %" PRIu32 "\n", cas_fail);
    printf("Producer saw full: %" PRIu32 "\n", saw_full);
    printf("Consumer saw empty: %" PRIu32 "\n", saw_empty);
    printf("Empty although a later slot was ready: %" PRIu32 "\n", blocked_behind_claim);
    printf("Idle steps: %" PRIu32 "\n", idle_steps);

    /* Free list 3 -> 5 -> 7. Thread T1 starts a pop: it reads head (tag 0, index 3) and next 5,
       then pauses. T2 pops 3, pops 5 (now in use), and pushes 3 back. T1 then tries its CAS. */
    next_free[3] = 5; next_free[5] = 7; next_free[7] = NIL;
    _Atomic uint32_t head_plain = 3;
    _Atomic uint64_t head_tagged = word(0, 3);
    uint32_t t1_plain = atomic_load_explicit(&head_plain, memory_order_acquire);
    uint64_t t1_tagged = atomic_load_explicit(&head_tagged, memory_order_acquire);
    uint32_t t1_next = next_free[3];
    /* T2: pop 3, pop 5, push 3. Each step bumps the tag in the tagged version. */
    atomic_store_explicit(&head_plain, 5u, memory_order_release);
    atomic_store_explicit(&head_tagged, word(1, 5), memory_order_release);
    atomic_store_explicit(&head_plain, 7u, memory_order_release);
    atomic_store_explicit(&head_tagged, word(2, 7), memory_order_release);
    next_free[3] = 7;
    atomic_store_explicit(&head_plain, 3u, memory_order_release);
    atomic_store_explicit(&head_tagged, word(3, 3), memory_order_release);
    /* T1 resumes. */
    int plain_ok = atomic_compare_exchange_strong_explicit(&head_plain, &t1_plain, t1_next,
                                                           memory_order_acq_rel, memory_order_acquire);
    uint64_t desired = word((uint32_t)(t1_tagged >> 32) + 1u, t1_next);
    int tagged_ok = atomic_compare_exchange_strong_explicit(&head_tagged, &t1_tagged, desired,
                                                            memory_order_acq_rel, memory_order_acquire);
    printf("\nABA on the free list:\n");
    printf("Untagged CAS succeeded: %d\n", plain_ok);
    printf("Untagged head now points at slot: %" PRIu32 "\n", atomic_load(&head_plain));
    printf("Tagged CAS succeeded: %d\n", tagged_ok);
    printf("Tag returned by the failed CAS: %" PRIu32 "\n", (uint32_t)(t1_tagged >> 32));
    /* The failed CAS wrote the current head into t1_tagged; T1 retries from it. */
    t1_next = next_free[(uint32_t)t1_tagged];
    desired = word((uint32_t)(t1_tagged >> 32) + 1u, t1_next);
    int retry_ok = atomic_compare_exchange_strong_explicit(&head_tagged, &t1_tagged, desired,
                                                           memory_order_acq_rel, memory_order_acquire);
    uint64_t h = atomic_load(&head_tagged);
    printf("Tagged retry succeeded: %d\n", retry_ok);
    printf("Tagged head now points at slot: %" PRIu32 "\n", (uint32_t)h);
    printf("Tag after the retry: %" PRIu32 "\n", (uint32_t)(h >> 32));
    printf("Lock-free 64-bit atomics on this target: %d\n", ATOMIC_LLONG_LOCK_FREE == 2);

    /* When the model fails: a tag too narrow for the pause. The same free list, with a 16-bit
       and a 32-bit tag side by side. T1 reads (tag 0, index 3) and pauses. T2 pops 3, 5 and 7,
       pushes 3, then pops and pushes slot 3 another 32,766 times: 65,536 changes in all. */
    next_free[3] = 5; next_free[5] = 7; next_free[7] = NIL;
    uint8_t in_use[8] = {0};
    _Atomic uint64_t head16 = word(0, 3), head32 = word(0, 3);
    uint64_t t1_16 = atomic_load_explicit(&head16, memory_order_acquire);
    uint64_t t1_32 = atomic_load_explicit(&head32, memory_order_acquire);
    uint32_t t1n = next_free[3];
    uint32_t t2_tag = 0;
    uint32_t t2_head[4] = {5, 7, NIL, 3};               /* pop 3, pop 5, pop 7, push 3 */
    in_use[3] = 1; in_use[5] = 1; in_use[7] = 1;
    for (int k = 0; k < 4; k++) {
        if (k == 3) { next_free[3] = NIL; in_use[3] = 0; }
        t2_tag++;
        atomic_store_explicit(&head16, word(t2_tag & 0xffffu, t2_head[k]), memory_order_release);
        atomic_store_explicit(&head32, word(t2_tag, t2_head[k]), memory_order_release);
    }
    for (uint32_t k = 0; k < 2u * 32766u; k++) {         /* pop 3, push 3, ... */
        uint32_t idx = k % 2u == 0 ? NIL : 3u;
        t2_tag++;
        atomic_store_explicit(&head16, word(t2_tag & 0xffffu, idx), memory_order_release);
        atomic_store_explicit(&head32, word(t2_tag, idx), memory_order_release);
    }
    /* T1 resumes and tries both CASes. */
    int ok16 = atomic_compare_exchange_strong_explicit(&head16, &t1_16, word(1u, t1n),
                                                       memory_order_acq_rel, memory_order_acquire);
    int ok32 = atomic_compare_exchange_strong_explicit(&head32, &t1_32, word(1u, t1n),
                                                       memory_order_acq_rel, memory_order_acquire);
    uint32_t offered = 0;
    for (uint32_t s = (uint32_t)atomic_load(&head16); s != NIL; s = next_free[s]) offered += in_use[s];
    printf("\nA 16-bit tag after a long pause:\n");
    printf("Changes made by T2 during the pause: %" PRIu32 "\n", t2_tag);
    printf("16-bit tag after those changes: %" PRIu32 "\n", t2_tag & 0xffffu);
    printf("16-bit tag CAS succeeded: %d\n", ok16);
    printf("16-bit head now points at slot: %" PRIu32 "\n", (uint32_t)atomic_load(&head16));
    printf("Slots in use that the free list now offers: %" PRIu32 "\n", offered);
    printf("32-bit tag after those changes: %" PRIu32 "\n", (uint32_t)(atomic_load(&head32) >> 32));
    printf("32-bit tag CAS succeeded: %d\n", ok32);
    /* Wrap times at an assumed 10 million successful changes per second. */
    printf("Pause that wraps a 16-bit tag at 10 million changes/s (ms): %.4f\n", 65536.0 / 10000.0);
    printf("Pause that wraps a 32-bit tag at 10 million changes/s (s): %.1f\n", 4294967296.0 / 10000000.0);
    return 0;
}""",
        "expected": r"""Schedule steps: 41
Items consumed: 6
Consumed order: 11 21 12 22 13 23
Position-weighted checksum: 380
Successful CAS: 12
Failed CAS (retried): 1
Producer saw full: 1
Consumer saw empty: 2
Empty although a later slot was ready: 2
Idle steps: 0

ABA on the free list:
Untagged CAS succeeded: 1
Untagged head now points at slot: 5
Tagged CAS succeeded: 0
Tag returned by the failed CAS: 3
Tagged retry succeeded: 1
Tagged head now points at slot: 7
Tag after the retry: 4
Lock-free 64-bit atomics on this target: 1

A 16-bit tag after a long pause:
Changes made by T2 during the pause: 65536
16-bit tag after those changes: 0
16-bit tag CAS succeeded: 1
16-bit head now points at slot: 5
Slots in use that the free list now offers: 2
32-bit tag after those changes: 65536
32-bit tag CAS succeeded: 0
Pause that wraps a 16-bit tag at 10 million changes/s (ms): 6.5536
Pause that wraps a 32-bit tag at 10 million changes/s (s): 429.5""",
        "task": 'Change CAP to 8. In the schedule, replace the segment "C" "C" (C waits at position 3) with "B" "C", and replace the next segment "B" "CCC" "CCC" with "C" "CCC" "CCC", so that B publishes 22 before C reaches position 3. Predict, then report: the consumed order, the checksum, successful and failed CAS, full and empty observations, empty observations with a later slot ready, and idle steps. Explain why the consumer still sees empty twice, and why these two observations are harmless while the two in the worked example were not.',
        "solution": "The schedule still has 41 steps and all 6 items are consumed in the same order, 11, 21, 12, 22, 13, 23, so the checksum is still 380. There are still 12 successful CAS operations and 1 failed one, because A and B still race for position 2. The producer never sees full: with 8 slots, A's read of position 4 finds slot 4 free with sequence 4, so it moves straight to its claim. One step goes idle because A finishes its three items one step earlier. The consumer still sees empty 2 times, but the count of empty observations with a later slot ready is 0. After C takes 22 and 13, both the enqueue and the dequeue position are 5: no producer has claimed position 5 yet, so the queue really is empty, and waiting is the right answer. In the worked example, by contrast, position 3 was claimed but not published while position 4 already held 13. The consumer was held up by a paused producer, which is exactly the behaviour that keeps this design from being non-blocking.",
        "questions": [
            ("Threads push onto a shared stack with a CAS retry loop. Under heavy contention one thread's CAS fails on every attempt for a long time while the other threads keep succeeding. Which progress guarantee does the loop provide?", 'Lock-free: some thread always completes, though this one may starve', 'Wait-free: every attempt finishes within a bounded number of steps', 'Blocking: the failing thread holds the others back until it succeeds', "Each failed CAS means another thread's CAS succeeded, so the system as a whole progresses. That is the non-blocking (lock-free) guarantee of Michael and Scott. It is not wait-free in Herlihy's sense, because this thread has no bound on its own steps: it can lose every race. It is not blocking either, because the losing thread holds no lock and the others keep completing."),
            ("A free list's head word packs a 32-bit tag with a 32-bit slot index. Thread T1 reads (tag 9, index 4) and pauses. Other threads then pop 4, pop 6 and push 4, and each of these three changes increments the tag. What does T1's CAS expecting (9, 4) do?", 'It fails, because the head is now (12, 4)', 'It succeeds, because the index is 4 again', 'It fails, because the head is now (10, 4)', "Three successful changes raise the tag from 9 to 12, so the head word is (12, 4) and does not equal the expected (9, 4). The CAS fails and writes (12, 4) back into T1's expected value. An index-only comparison would succeed, which is the ABA error. The answer (10, 4) counts only the final push."),
            ('A bounded queue of capacity 8 gives each slot a sequence number. A slot is free for the producer at position p when its sequence is p, and ready for the consumer at position p when it is p + 1. A consumer at position 21 reads slot 21 mod 8 = 5. Which sequence value means the item is ready, and what does the consumer write after reading it?', '22, then 29', '21, then 29', '22, then 30', 'The item at position 21 is ready when the sequence is 21 + 1 = 22. After reading, the consumer writes 21 + 8 = 29, which marks slot 5 free for the producer at position 29, the next lap. A sequence of 21 means the slot is still free for the producer at position 21, so nothing has been published yet. The value 30 is what that next-lap producer will write when it publishes.'),
            ('In an SPSC ring, the producer writes the payload with a plain store and then stores tail with memory_order_relaxed. The consumer loads tail with memory_order_acquire. A test run of ten million items gives the correct sum. What follows?', 'The ring still has a data race; publishing tail needs release', 'The ring is correct, because the acquire load orders the reads', 'The ring is correct, because x86 and ARM both keep store order', "Synchronizes-with requires a release store that an acquire load reads. With a relaxed store there is no happens-before edge from the payload write to the consumer's read, so the plain accesses form a data race, which C11 leaves undefined. One correct run proves nothing. On x86 a relaxed and a release store compile to the same plain MOV, so the bug can stay hidden there unless the compiler reorders the stores; on the arm64 test machine this lesson's relaxed recipe printed a wrong sum in 5 of 5 runs, and ThreadSanitizer reported the race. cppreference notes that ARM, being weakly ordered, needs special instructions even for release–acquire."),
        ],
        "references": [
            ('Herlihy 1991 · Wait-free synchronization', 'https://doi.org/10.1145/114005.102808'),
            ('Michael & Scott 1996 · Simple, fast, and practical non-blocking and blocking concurrent queue algorithms', 'https://doi.org/10.1145/248052.248106'),
            ('cppreference · memory_order (C)', 'https://en.cppreference.com/w/c/atomic/memory_order'),
            ('Cambridge · C/C++11 mappings to processors', 'https://www.cl.cam.ac.uk/~pes20/cpp/cpp0xmappings.html'),
        ],
        "terms": [
            ('Lock-free (non-blocking)', 'A progress guarantee: whenever threads are operating on a structure, some operation completes in a finite number of steps, although an individual thread may starve.'),
            ('ABA problem', 'A compare-and-swap that succeeds wrongly because the value it expected was changed to something else and back again while the thread was paused.'),
            ('Release–acquire synchronization', 'A release store read by an acquire load of the same atomic variable makes every write before the store visible to the reading thread after the load.'),
        ],
    },
    {
        "id": '35.4',
        "part": 1,
        "title": 'Multithreading and concurrency: data races, contention, queueing and schedules',
        "objective": "Choose between mutexes, atomics and message passing for shared state, bound parallel speedup with Amdahl's law and Gunther's Universal Scalability Law, predict queueing delay from utilisation, and test concurrent code by enumerating its interleavings.",
        "principle": r"""Lesson 9.10 stated Amdahl's bound for a fixed research workload, with a serial fraction of 0.2 on four workers. Lesson 9.13 split independent trials across POSIX threads, and Lesson 9.14 defined a data race and published results through a join. Lesson 35.3 built lock-free queues. This lesson looks at concurrency from the trading core's side: which work belongs on which thread, why a racy program has no meaning at all, what contention and utilisation do to latency, and how to test concurrent code so that rare interleavings are not left to chance.

**Threads and processes.** Threads of one process share an address space. They communicate through memory, which is cheap, and a bug in one can corrupt another's state. Processes have separate address spaces. They communicate through messages or explicitly shared memory, which costs more. A process that crashes cannot corrupt another's private memory, though it can leave memory they explicitly share half-updated. A core can run its hot path as threads of one process and still put components that must survive each other's failures in separate processes.

**Data races have no meaning.** Boehm and Adve (2008) describe the foundations of the C++ concurrency memory model. C11's model is the same in substance: cppreference documents the same memory orders for C, citing C17 §7.17.1/4 and §7.17.3, and notes that defect report 401 brought C11's happens-before relation into line with C++11. Programs without data races get sequentially consistent semantics, behaving as if the threads' steps were interleaved in some order, at least, in the abstract's words, "for a well-defined and interesting subset of the language". The qualification matters. Atomic accesses never form a data race, yet cppreference's C page gives two threads using `memory_order_relaxed` that may end with `r1 == r2 == 42`, an outcome no interleaving produces. The interleaving picture therefore holds for race-free programs whose atomics are all `seq_cst`. Programs with data races get no semantics, and in the authors' words there are no benign C++ data races. The worksheet below counts interleavings of a non-atomic increment on an idealised machine whose every load and store is one atomic step. A real C program with that race is undefined, so the count is a lower bound on what can go wrong, not a description of it.

**Three ways to share a counter.**
- **A mutex** makes the load-add-store sequence a critical section. Only the serial orders remain, and correctness is restored. A waiting thread can be descheduled, however, and Lesson 35.1 quoted the Disruptor authors on the cost of a contended lock.
- **An atomic read-modify-write**, `atomic_fetch_add`, makes the whole increment one indivisible step.
- **Message passing** gives the counter one owner and sends it increments as messages. It is the single-writer design of Lesson 35.1.

A trading core prefers the third for its business state and uses the second for statistics.

**Pinning and isolation.** A thread that the operating system migrates between cores, or preempts for other work, loses its warm caches and waits for the scheduler. Linux provides calls such as `sched_setaffinity` to pin a thread to a core, and ways to keep general work off chosen cores. Pinning is an optimisation to be measured with repeated runs, not a default.

**Amdahl's law, and the Universal Scalability Law.** Amdahl's 1967 paper on the validity of the single-processor approach gave its name to the bound
$$S(n)=\frac{1}{(1-p)+p/n},\qquad \lim_{n\to\infty}S(n)=\frac{1}{1-p},$$
for a workload whose fraction $p$ parallelises perfectly over $n$ cores. Each added core buys less than the one before, and the efficiency $E=S/n$ falls steadily. The gain per doubling need not shrink, however: with $p=0.99$, going from 32 to 64 cores adds more than any earlier doubling. Real threads also wait for locks and move cache lines and data between cores. Gunther's Universal Scalability Law (USL) adds two terms to ideal scaling: contention, with coefficient $\alpha$, for waiting or queueing on shared resources, and coherency, with coefficient $\beta$, for the delay before shared data becomes consistent. Gunther writes it for relative capacity, $C(n)=n/\left(1+\alpha(n-1)+\beta n(n-1)\right)$, and notes that speedup is often used in its place. Dividing through by $n$ with $\alpha=1-p$ and $\beta=c$ gives Amdahl's denominator plus a coherency term:
$$S_c(n)=\frac{1}{(1-p)+p/n+c\,(n-1)}.$$
The denominator is smallest where $-p/n^2+c=0$, at $n^\ast=\sqrt{p/c}$, which is Gunther's $N_{\max}=\sqrt{(1-\alpha)/\beta}$. Beyond $n^\ast$, adding threads makes the job slower. The values of $c$ in this lesson are illustrative assumptions, not measurements.

**Queueing delay.** A thread that serves requests is a queue. The standard single-server model with Poisson arrivals at rate $\lambda$ and exponential service at rate $\mu$, called M/M/1, is stated here without derivation. Its utilisation is $\rho=\lambda/\mu$, and its mean response time and mean wait are
$$W=\frac{1}{\mu-\lambda},\qquad W_q=\frac{\rho}{\mu-\lambda}.$$
Its response time is exponentially distributed with rate $\mu-\lambda$, so the p99 is $\ln 100/(\mu-\lambda)$. As $\rho\to1$, the mean response grows like $(1-\rho)^{-1}$ service times. Lesson 5.25 computed how fast a backlog grows once arrivals exceed service; this model covers the regime just below saturation, where the averages look healthy and the tail does not.

**Deterministic testing.** A data race may fire once in a million runs, so running a test many times is weak evidence. Run explicit schedules instead, as Lesson 35.3's worksheet did, and enumerate them where the case is small enough. For $k$ threads of $m$ steps each, there are
$$\frac{(km)!}{(m!)^k}$$
interleavings: few enough to enumerate for tiny cases, far too many for real code. Larger programs need sampled or pruned schedules, and ThreadSanitizer, which detects races in the executions it observes.

**Evidence.** Theoretical models: Amdahl's law, the USL with an assumed coherency cost and the M/M/1 queue are evaluated at fictional inputs, and the interleaving counts are exact enumerations on an idealised machine. The recipe's counter values come from three runs on one test machine, a small synthetic experiment rather than a benchmark.""",
        "case": r"""Cedar Capital's risk team sizes the threads of its overnight scenario engine and its intraday order gateway. All machines and rates are fictional.

**Step 1: Amdahl.** With $p=0.90$, the bound gives speedups of 1.818, 3.077, 4.706, 6.400, 7.805 and 8.767 on 2, 4, 8, 16, 32 and 64 cores, against a limit of 10.0. With $p=0.99$, the speedups are 1.980, 3.883, 7.477, 13.913, 24.427 and 39.264, against a limit of 100.0. At 64 cores the efficiency is only 39.264/64 = 0.613, and the last doubling from 32 to 64 cores adds 14.8. Cutting the serial fraction from 10% to 1% is worth more than any core count.

**Step 2: coherency.** Add the illustrative coherency cost $c=0.0005$ to the $p=0.99$ job. The speedup is 12.598 on 16 cores, 17.719 on 32 and 17.553 on 64, so 64 cores are now slower than 32. The optimum is $n^\ast=\sqrt{0.99/0.0005}=44.5$. The whole core counts 44 and 45 tie exactly: both denominators are 0.054, so both give $S_c=500/27=18.519$. The worksheet reports the first, 44, and prints the speedup one core later to show the tie. Either is less than half of the 39.264 that Amdahl alone promised at 64.

**Step 3: queueing.** The gateway thread takes 1 µs per request on average, so $\mu$ is 1 per µs. At utilisation 0.50 the mean response is 2.00 µs, the mean wait 1.00 µs and the p99 9.21 µs. At 0.80 they are 5.00, 4.00 and 23.03 µs. At 0.90 they are 10.00, 9.00 and 46.05 µs, and at 0.99 they are 100.00, 99.00 and 460.52 µs. Going from 0.90 to 0.99 utilisation, only 10% more traffic, multiplies the mean response and the p99 by ten and the mean wait by eleven.

**Step 4: interleavings.** Two threads each increment a shared counter once, as load, add and store. Of the 20 interleavings of their six steps, 18 lose an update, and only the 2 serial orders give 2. With two increments each, there are 924 interleavings: 702 end at 2, 216 at 3, and only 6 at the correct 4. Those 6 are the ways to order four whole critical sections, $\binom{4}{2}$. Exhaustive search does not scale. Three threads of three steps have 1,680 schedules and four threads have 369,600, while two threads of 30 steps each have 118,264,581,564,861,424.""",
        "workflow": r"""**Compare the three designs on your machine.** The recipe below increments four counters from four POSIX threads: under a mutex, with `atomic_fetch_add`, through per-thread counters combined after `pthread_join`, and with a racy plain `++`. It builds warning-free with Apple clang 21 and GCC 16 (`cc -std=c17 -O2 -pthread counters.c -o counters`):

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>

#define THREADS 4
#define PER_THREAD 1000000

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static uint64_t locked_count;
static _Atomic uint64_t atomic_count;
static uint64_t racy_count;                  /* a data race: undefined behaviour */
static uint64_t local_count[THREADS];        /* one writer each, read after join */

static void *work(void *arg) {
    size_t id = (size_t)(uintptr_t)arg;
    uint64_t mine = 0;
    for (int i = 0; i < PER_THREAD; i++) {
        pthread_mutex_lock(&lock);
        locked_count++;
        pthread_mutex_unlock(&lock);
        atomic_fetch_add_explicit(&atomic_count, 1, memory_order_relaxed);
        racy_count++;
        mine++;
    }
    local_count[id] = mine;
    return NULL;
}

int main(void) {
    pthread_t t[THREADS];
    for (size_t i = 0; i < THREADS; i++)
        if (pthread_create(&t[i], NULL, work, (void *)(uintptr_t)i) != 0) return 1;
    uint64_t joined = 0;
    for (size_t i = 0; i < THREADS; i++) {
        pthread_join(t[i], NULL);
        joined += local_count[i];
    }
    printf("mutex %llu, atomic %llu, per-thread %llu, racy %llu, expected %d\n",
           (unsigned long long)locked_count, (unsigned long long)atomic_load(&atomic_count),
           (unsigned long long)joined, (unsigned long long)racy_count, THREADS * PER_THREAD);
    return 0;
}
```

On the test machine (arm64), the first three counters reached 4,000,000 in every run. The racy counter printed 3,996,718 to 3,997,083 in three runs, and ThreadSanitizer reported a data race on the `racy_count++` line. A relaxed `atomic_fetch_add` is enough here, because only the final value matters and the join orders it before the read. To compare speed, give each design its own build and loop, and report repeated runs with their spread (Lesson 9.10); this recipe checks correctness only.

**Diagnostics.**
- For each shared variable, name its owner thread or its synchronization; a variable with neither is a race.
- Measure utilisation per thread and the tail of its response time, not only the mean. Above 0.8, expect the tail to dominate.
- Fit $S_c(n)$ to measured speedups at several thread counts. A fitted $c$ well above zero points to coherency costs, such as cache lines moving between cores, and a peak inside the range says where to stop adding threads.
- Enumerate schedules for small protocol cores, and run ThreadSanitizer on every concurrent test.

**Failure modes.**
- Calling a race benign because the lost updates look rare.
- Adding threads beyond $n^\ast$, or reporting Amdahl's bound as a prediction.
- Sizing a thread for mean load, so that it runs near $\rho=1$ in bursts.
- Testing concurrency by rerunning the same test until it passes.

**When the model fails.** Amdahl's bound is only as good as the serial fraction fed into it. Suppose the team measured the serial part of its main job at 1%, $p=0.99$, but it really takes 3%, so $p=0.97$. On 8 cores the miss looks small: 6.612 against the planned 7.477. On 64 cores the job reaches 22.145, not 39.264, a shortfall of 43.6%, and matching the 24.427 that the plan promised on 32 cores takes 89 cores. The diagnostic is to invert Amdahl's law at each measured core count. The implied serial fraction $e(n)=(1/S-1/n)/(1-1/n)$ comes out at 0.0300 on both 8 and 32 cores, three times the assumed 0.01, so a cheap 8-core run would have exposed the error before any hardware was bought. The same inversion separates the two causes of poor scaling. Under the coherency model $S_c$, $e(n)$ equals $(1-p)+c\,n$, so the lesson's job with $c=0.0005$ gives 0.0140 on 8 cores and 0.0260 on 32. A flat $e(n)$ points to serial work, and a rising one to coherency costs.

**What to report.** State each thread's role and owner, the synchronization of every shared variable, the measured speedup curve with its spread, the utilisation and response-time percentiles of each queue, and the schedules explored.""",
        "formula": 'S(n)=\\frac{1}{(1-p)+p/n},\\qquad S_c(n)=\\frac{1}{(1-p)+p/n+c\\,(n-1)},\\quad n^\\ast=\\sqrt{p/c},\\qquad W=\\frac{1}{\\mu-\\lambda},\\quad W_q=\\frac{\\rho}{\\mu-\\lambda}',
        "language": 'python',
        "code": r"""from math import log, sqrt

# Inputs. The task edits these four lines.
p_low = 0.90      # parallel fraction of a weakly parallel job
p = 0.99          # parallel fraction of the main job
c = 0.0005        # illustrative coherency cost per extra thread
mu = 1.0          # gateway service rate, requests per microsecond

# Part 1: Amdahl's bound for a parallel fraction p on n cores.
def amdahl(frac, n):
    return 1.0 / ((1.0 - frac) + frac / n)

cores = [1, 2, 4, 8, 16, 32, 64]
for n in cores:
    print(f"Amdahl p={p_low:.2f}, n={n}:", f"{amdahl(p_low, n):.3f}")
for n in cores:
    print(f"Amdahl p={p:.2f}, n={n}:", f"{amdahl(p, n):.3f}")
print(f"Efficiency p={p:.2f}, n=64:", f"{amdahl(p, 64) / 64:.3f}")
print(f"Limit p={p_low:.2f}:", f"{1 / (1 - p_low):.1f}")
print(f"Limit p={p:.2f}:", f"{1 / (1 - p):.1f}")

# Gunther's USL in speedup form with alpha = 1 - p and beta = c.
def usl(frac, n, cost):
    return 1.0 / ((1.0 - frac) + frac / n + cost * (n - 1))

print("USL coherency cost c:", c)
for n in [16, 32, 64]:
    print(f"USL p={p:.2f}, n={n}:", f"{usl(p, n, c):.3f}")
print("Optimum n* = sqrt(p/c):", f"{sqrt(p / c):.1f}")
best_n = 1
best_s = 1.0
for n in range(1, 129):
    s = usl(p, n, c)
    if s > best_s:
        best_s = s
        best_n = n
print("Best whole core count:", best_n)      # the first of any tie
print("Speedup there:", f"{best_s:.3f}")
print("Speedup one core more:", f"{usl(p, best_n + 1, c):.3f}")

# Part 2: an M/M/1 queue served at rate mu, at several utilisations rho.
for rho in [0.50, 0.80, 0.90, 0.99]:
    gap = mu - rho * mu
    print(f"M/M/1 rho={rho:.2f} mean response microseconds:", f"{1.0 / gap:.2f}")
    print(f"M/M/1 rho={rho:.2f} mean wait microseconds:", f"{rho / gap:.2f}")
    print(f"M/M/1 rho={rho:.2f} p99 response microseconds:", f"{log(100) / gap:.2f}")

# Part 3: every interleaving of two threads, each running load, add, store per increment.
def bit(mask, k):
    return (mask // (2 ** k)) % 2

def run(mask, steps):
    x = 0
    pa = 0
    pb = 0
    ra = 0
    rb = 0
    for k in range(steps):
        if bit(mask, k) == 1:
            s = pa % 3
            if s == 0:
                ra = x
            elif s == 1:
                ra = ra + 1
            else:
                x = ra
            pa += 1
        else:
            s = pb % 3
            if s == 0:
                rb = x
            elif s == 1:
                rb = rb + 1
            else:
                x = rb
            pb += 1
    return x

def tally(counts, x):
    # counts = [schedules, lost updates, final 2, final 3, final 4]
    return [counts[0] + 1, counts[1] + (x < counts[5]), counts[2] + (x == 2),
            counts[3] + (x == 3), counts[4] + (x == 4), counts[5]]

# One increment each: thread A takes 3 of the 6 steps, at positions i < j < k.
one = [0, 0, 0, 0, 0, 2]
for i in range(6):
    for j in range(i + 1, 6):
        for k in range(j + 1, 6):
            one = tally(one, run(2 ** i + 2 ** j + 2 ** k, 6))
print("Interleavings, one increment each:", one[0])
print("Interleavings that lose an update:", one[1])

# Two increments each: thread A takes 6 of the 12 steps.
two = [0, 0, 0, 0, 0, 4]
for a in range(12):
    for b in range(a + 1, 12):
        for c2 in range(b + 1, 12):
            for d in range(c2 + 1, 12):
                for e in range(d + 1, 12):
                    for f in range(e + 1, 12):
                        m = 2 ** a + 2 ** b + 2 ** c2 + 2 ** d + 2 ** e + 2 ** f
                        two = tally(two, run(m, 12))
print("Interleavings, two increments each:", two[0])
print("Final value 2:", two[2])
print("Final value 3:", two[3])
print("Final value 4:", two[4])

# How fast exhaustive exploration grows: (k m)! / (m!)^k schedules, built from binomials.
def choose(n, r):
    out = 1
    for i in range(r):
        out = out * (n - i) // (i + 1)
    return out

print("Schedules, 3 threads x 3 steps:", choose(9, 3) * choose(6, 3))
print("Schedules, 4 threads x 3 steps:", choose(12, 3) * choose(9, 3) * choose(6, 3))
print("Schedules, 2 threads x 30 steps:", choose(60, 30))

# Part 4, when the model fails: the real serial fraction is 2 points larger than planned.
p_true = p - 0.02
print(f"True p={p_true:.2f}, n=8:", f"{amdahl(p_true, 8):.3f}")
print(f"True p={p_true:.2f}, n=64:", f"{amdahl(p_true, 64):.3f}")
print("Shortfall at 64 cores percent:", f"{(1 - amdahl(p_true, 64) / amdahl(p, 64)) * 100:.1f}")
target = amdahl(p, 32)
need = 0
for n in range(1, 257):
    if need == 0:
        if amdahl(p_true, n) >= target:
            need = n
print("Cores the true job needs for the planned 32-core speedup:", need)

# Invert Amdahl at a measured speedup s on n cores: the serial fraction it implies.
def implied_serial(s, n):
    return (1.0 / s - 1.0 / n) / (1.0 - 1.0 / n)

for n in [8, 32]:
    print(f"Implied serial fraction, true job, n={n}:", f"{implied_serial(amdahl(p_true, n), n):.4f}")
for n in [8, 32]:
    print(f"Implied serial fraction, USL job, n={n}:", f"{implied_serial(usl(p, n, c), n):.4f}")""",
        "expected": None,
        "task": 'Edit the inputs at the top of the worksheet to p = 0.98, c = 0.001 and mu = 2.0, and rerun it. Report the Amdahl speedup on 8 and 32 cores, the USL speedup on 32 cores, the optimum n* and the best whole core count. The new mu describes a gateway thread whose mean service time is 0.5 µs; at 1.8 million requests per second, give its utilisation, mean response and p99 under M/M/1. Finally, state how many interleavings three threads with one three-step increment each have, and how many of them end correctly.',
        "solution": "Amdahl: S(8) = 1/(0.02 + 0.98/8) = 7.018 and S(32) = 1/(0.02 + 0.030625) = 19.753, with a limit of 50. With c = 0.001, S_c(32) = 1/(0.02 + 0.030625 + 0.031) = 12.251. The optimum is n* = √(0.98/0.001) = 31.3, and the best whole core count is 31, giving 12.253, barely above the 12.251 of 32 cores, so there is no tie this time; the coherency term has taken away more than a third of the speedup. The gateway: μ = 2 per µs and λ = 1.8 per µs, so ρ = 0.90, and the worksheet's ρ = 0.90 lines apply. The mean response is 1/(2 − 1.8) = 5.00 µs, the mean wait is 0.9/0.2 = 4.50 µs and the p99 is ln 100/0.2 = 23.03 µs, 46 times the mean service time. Three threads of three steps have 9!/(3!)³ = 1,680 interleavings, the count the worksheet prints. Its run() simulates only two threads, so the number that end correctly is derived by hand: only the 3! = 6 that run the three critical sections one after another end at 3. The rest lose at least one update on the idealised machine. A real racy C program has no defined behaviour at all, which is why the fix is synchronization, not more testing.",
        "questions": [
            ("A risk recomputation is 95% parallel and 5% serial. Under Amdahl's bound, what speedup do 16 cores give, and what is the limit with unlimited cores?", '9.14 on 16 cores, and at most 20', '15.2 on 16 cores, and at most 20', '9.14 on 16 cores, and at most 16', 'S(16) = 1/(0.05 + 0.95/16) = 1/0.109375 = 9.14, and the limit is 1/0.05 = 20. The figure 15.2 is 0.95 × 16, which forgets that the serial 5% does not shrink. A limit of 16 confuses the core count with the bound, which depends only on the serial fraction.'),
            ('Two threads increment a shared plain uint64_t counter without synchronization, and a test loses only a few updates per million. Under the C++11/C11 memory model whose foundations Boehm and Adve describe, what can be said about the program?', 'Its behaviour is undefined: the data race gives it no semantics', 'It is correct apart from lost updates, a benign data race', 'It is sequentially consistent, but some updates are lost', 'Boehm and Adve give sequentially consistent semantics only to programs without data races and no semantics to programs with them; they state that there are no benign C++ data races. The lost updates are one possible symptom, not a bound on what the compiled program may do. Sequential consistency is promised only to race-free programs.'),
            ('An order-gateway thread serves requests in a mean of 0.5 µs, exponentially distributed, and requests arrive as a Poisson stream of 1.9 million per second. Treating it as an M/M/1 queue, what is the mean response time?', '10 µs', '9.5 µs', '0.53 µs', 'The service rate is μ = 2 per µs and the arrival rate λ = 1.9 per µs, so ρ = 0.95 and W = 1/(μ − λ) = 1/0.1 = 10 µs. The answer 9.5 µs is the mean wait in the queue, ρ/(μ − λ), which leaves out the 0.5 µs of service. The answer 0.53 µs is the mean gap between arrivals, 1/1.9, and ignores queueing entirely.'),
            ('Three threads each increment a shared counter once, as three separately scheduled steps: load, add, store. Treating each step as atomic, how many interleavings of the nine steps exist, and how many end with the counter at 3?', '1,680 interleavings, and 6 end at 3', '1,680 interleavings, and 2 end at 3', '84 interleavings, and 6 end at 3', "The number of interleavings is 9!/(3! × 3! × 3!) = 362,880/216 = 1,680. The counter reaches 3 only if each thread's load sees both earlier stores, so the three critical sections must run whole, one after another: 3! = 6 orders. The answer 2 carries over the two-thread result, and 84 is C(9, 3), which places only one thread's steps."),
        ],
        "references": [
            ('Boehm & Adve 2008 · Foundations of the C++ concurrency memory model', 'https://doi.org/10.1145/1375581.1375591'),
            ('Amdahl 1967 · Validity of the single processor approach to achieving large scale computing capabilities', 'https://doi.org/10.1145/1465482.1465560'),
            ('Gunther · How to quantify scalability (Universal Scalability Law)', 'https://www.perfdynamics.com/Manifesto/USLscalability.html'),
            ('cppreference · memory_order (C)', 'https://en.cppreference.com/w/c/atomic/memory_order'),
        ],
        "terms": [
            ('Data race', 'Two conflicting accesses to the same memory location from different threads, at least one a write, with no synchronization ordering them. In C11 and C++11 a program with a data race has undefined behaviour.'),
            ('Utilisation', 'The fraction of time a server is busy, the arrival rate divided by the service rate. Queueing delay grows without bound as it approaches 1.'),
            ('Schedule exploration', "Testing concurrent code by running it under chosen or enumerated interleavings of its threads' steps, rather than by repeating uncontrolled runs."),
        ],
    },
    {
        "id": '35.5',
        "part": 2,
        "title": 'SIMD and GPU acceleration: layout, intensity, coalescing and batch size',
        "objective": "Count the bytes a data layout moves, decide whether a reduction may be split into vector lanes, place a kernel on the roofline by its DRAM operational intensity, count a warp's memory transactions, and find the batch size at which a GPU offload pays for itself and what it costs in latency.",
        "principle": r"""Lesson 9.6 related arrays of structures (AoS) and structures of arrays (SoA) to memory traffic. Lesson 9.17 required independent lanes and a scalar reference before vectorizing, and Lesson 9.18 bounded a kernel by the smaller of peak compute and bandwidth times intensity, and added transfer time to kernel time. This lesson puts numbers on each of those ideas for the trading core: how many bytes a layout moves, which reductions a compiler may split into lanes, where a kernel sits on the roofline, how a GPU warp touches memory, and what batching costs in latency.

**Layout is bytes.** A loop that reads two 8-byte fields of a 32-byte record still pulls whole cache lines through the hierarchy (Lesson 35.1 cited Drepper calling 64 bytes the norm), so with records stored contiguously it moves all 32 bytes per position. The SoA layout moves only the 16 bytes it uses. This is a model of streaming traffic, not a timing: a small, cache-resident book may show no difference at all.

**Which reductions may be split into lanes.** A vector unit sums a reduction as several lane partial sums combined at the end. Integer addition is associative, so the lanes give the same total. Floating-point addition is not: the CUDA best-practices guide notes that $(A+B)+C$ is not guaranteed to equal $A+(B+C)$, and that parallelizing a computation can change the order of operations. GCC and Clang by default, without `-ffast-math` or a similar option, keep a `double` sum in source order, as the recipe below shows for both. Options such as `-ffast-math` permit reassociation, and the answer then changes. Keeping state in integer ticks and lots, as every worksheet in this course does, makes the result independent of lane count.

**The roofline, with DRAM traffic.** Williams, Waterman and Patterson (2009, in CACM; the text checked for this lesson is their Berkeley technical report UCB/EECS-2008-134) define operational intensity $I$ as operations per byte of DRAM traffic: the bytes that reach main memory after the caches have filtered them, not the bytes between processor and cache. Their bound is
$$P_{\text{att}}=\min\bigl(P_{\text{peak}},\ B\cdot I\bigr),$$
where $B$ is the peak memory bandwidth. The ridge point, where the two roofs meet, is at $I^\ast=P_{\text{peak}}/B$; its x-coordinate is the minimum intensity needed to reach peak. The authors also add ceilings below the roof, one for each optimization a kernel has not received. Because $I$ counts DRAM bytes, it depends on reuse. A dot product of $n$ doubles does $F=2n$ flops on $Q=16n$ bytes, so $I=F/Q=1/8$. An $n\times n$ matrix product with full reuse in cache does $F=2n^3$ flops on $Q=24n^2$ bytes, so $I=n/12$, but with no reuse each multiply-add reloads two operands and $I$ falls to about one eighth. Blocking a kernel for cache moves it along the x-axis.

**GPU execution.** The CUDA best-practices guide defines the terms used below.
- **Warp.** The smallest executable unit of parallelism, 32 threads. The guide says modern NVIDIA GPUs support up to 2,048 active threads per multiprocessor, 64 warps.
- **Occupancy.** The ratio of active warps per multiprocessor to the maximum possible. The guide states that higher occupancy does not always mean higher performance, but low occupancy interferes with hiding memory latency.
- **Coalescing.** On devices of compute capability 6.0 or higher, a warp's concurrent accesses coalesce into as many 32-byte transactions as are needed to serve all of its threads. Adjacent 4-byte words take four transactions; the guide's stride-2 example wastes half of each transaction.
- **Host–device transfer.** The guide's example contrasts 898 GB/s of device memory bandwidth on a Tesla V100 with 16 GB/s over PCIe x16 Gen3, and reports roughly 12 GB/s for pinned memory on such cards. It ranks minimizing host–device transfer as a high priority and recommends batching many small transfers into one.

**Batch size against latency.** Let an offload cost a fixed $F$ per batch (launch, synchronization, the transfer's set-up) plus $g$ of kernel time and $s/B_x$ of transfer per item, where $s$ is bytes per item and $B_x$ the link bandwidth. Against a CPU cost $c$ per item, the GPU wins for batches of at least
$$b^\ast=\left\lceil\frac{F}{c-g-s/B_x}\right\rceil.$$
A batch, however, must be filled. If items arrive every $\Delta$, the first item of a batch of $b$ waits $(b-1)\Delta$ before the kernel starts. That is why the model favours offloading throughput work, such as Monte Carlo pricing or risk over many scenarios, and keeps per-tick decisions on the CPU.

**Evidence.** Theoretical models at assumed figures: the roofline bound, the coalescing rule, occupancy and the break-even formula are evaluated for a fictional machine, and the exposure book comes from a seeded generator, so its sums are synthetic. The device and link bandwidths are figures reported in NVIDIA's guide, and the reduction results in the workflow come from builds on one test machine.""",
        "case": r"""Cedar Capital's risk team holds 4,096 positions and models a fictional machine with a peak of 1,000 GFLOP/s and 100 GB/s of DRAM bandwidth. All times are in nanoseconds (ns), and every cost below except the PCIe rate is an illustrative assumption.

**Step 1: layout.** The worksheet fills a 32-byte AoS record and an SoA pair of arrays from one LCG. Both give a net exposure of −2,994,942,878 lot-ticks, with the same checksum, 1453667710978288164. The AoS loop moves 32 bytes per position and the SoA loop 16.

**Step 2: reduction order.** Converted to currency units, the exact total is −299,494.2878. A running `double` sum and an eight-lane sum combined pairwise are not equal: they differ by $-4.07\times10^{-10}$. The integer total does not depend on the order.

**Step 3: coalescing.** One warp reading one 8-byte field from the SoA array touches 8 segments of 32 bytes. From the AoS records, at a 32-byte stride, it touches 32, so only 25.0% of the bytes moved are used.

**Step 4: the roofline.** The ridge point is at 10.0 flop/byte. A dot product has $I=0.1250$ and attains at most 12.50 GFLOP/s; daxpy has $I=0.0833$ and 8.33 GFLOP/s. A 64 × 64 matrix product with full reuse has $I=5.3333$ and 533.33 GFLOP/s, still memory-bound, but with no reuse $I$ is 0.1240 and the bound falls to 12.40. At 512 × 512 with full reuse, $I=42.6667$ and the kernel reaches the 1,000 GFLOP/s roof. The smallest compute-bound size with full reuse is $n=120$.

**Step 5: offload.** Each scenario takes 400 ns on a CPU core and 10 ns of kernel time, and moves 72 bytes at 12 GB/s, 6 ns. A batch costs a fixed 20,000 ns. The break-even batch is $b^\ast=\lceil 20000/384\rceil=53$. One item takes 20,016 ns on the GPU against 400 on the CPU, a speedup of 0.020. A batch of 100 gives 1.852, and a batch of 10,000 gives 22.222. Now let ticks arrive every 2,000 ns. The first tick of a 53-tick batch waits 104,000 ns for the batch to fill, so its decision comes after 124,848 ns, against 400 ns on the CPU.

**Step 6: occupancy.** Suppose register use lets 5 blocks of 256 threads stay resident per multiprocessor. They give 40 active warps of 64, an occupancy of 62.5%.""",
        "workflow": r"""**See the reduction order on your machine.** The recipe computes the worksheet's `double` sum in one function and builds it twice, with and without `-ffast-math`:

```c
/* reduce.c: cc -std=c17 -O2 reduce.c -o strict && cc -std=c17 -O2 -ffast-math reduce.c -o fast */
#include <stdint.h>
#include <stdio.h>

#define NPOS 4096
static double notional[NPOS];

static uint64_t lcg = 35005u;
static uint32_t draw(uint32_t m) {
    lcg = lcg * 6364136223846793005u + 1442695040888963407u;
    return (uint32_t)((lcg >> 33) % m);
}

__attribute__((noinline)) static double total(const double *x, int n) {
    double s = 0.0;
    for (int i = 0; i < n; i++) s += x[i];
    return s;
}

int main(void) {
    for (int i = 0; i < NPOS; i++) {
        int64_t lots = (int64_t)draw(2001) - 1000;
        int64_t px = 50000 + (int64_t)draw(150000);
        (void)draw(11);
        notional[i] = (double)(lots * px) / 10000.0;
    }
    printf("sum %.17g (%a)\n", total(notional, NPOS), total(notional, NPOS));
    return 0;
}
```

With Apple clang 21 and GCC 16.2 on arm64, both strict builds printed −299494.28780000116, at `-O2` and at `-O3`. With the `-O2` commands above, the `-ffast-math` builds printed −299494.28780000086 (clang) and −299494.28780000139 (GCC). Rebuilt at `-O3`, GCC's fast build printed −299494.28780000051 while clang's did not change: the answer now depends on the compiler and on the optimization level. Adding `-Rpass=loop-vectorize` makes clang report the strict loop as "vectorized loop (vectorization width: 2, interleaved count: 4)", yet the generated arm64 code (`-S`) loads two doubles at a time and still adds them one by one into a single accumulator, in source order. Read the report together with the code, not alone.

**On a GPU.** The CUDA best-practices guide times kernels with `cudaEventRecord` and computes effective bandwidth as $(B_r+B_w)/10^9$ divided by the time in seconds, where $B_r$ and $B_w$ are the bytes read and written. Compare that with the device's peak to see which roof a kernel is under. Time the whole offload, transfers included, and report repeated runs with their spread (Lesson 9.10).

**Diagnostics.**
- For each hot loop, write down the bytes per item it moves from DRAM and the flops it performs, before profiling.
- Plot measured performance against the roofline. A kernel far below its roof is missing an optimization, one of the authors' ceilings.
- Count the 32-byte segments a warp touches for each access pattern.
- Model $b^\ast$ and the fill wait before porting anything to a GPU.

**Failure modes.**
- Computing intensity from processor-to-cache traffic and placing a kernel on the wrong side of the ridge.
- Turning on `-ffast-math` for a P&L or risk total and treating the changed bits as noise.
- Copying AoS records to a GPU and losing three quarters of every transaction.
- Batching per-tick decisions until the fill wait exceeds the latency budget of Lesson 35.1.

**When the model fails.** The break-even batch is only as good as its CPU baseline, here one CPU core at 400 ns per scenario. Suppose the CPU code is spread over 16 cores with perfect scaling, an optimistic assumption, so that it costs 25 ns per scenario. Each item now saves only 25 − 10 − 6 = 9 ns on the GPU, and the break-even batch jumps from 53 to 2,223. A batch of 100, which the worked example ran 1.852 times faster on the GPU, now has a GPU speedup of 0.116: the offload takes more than eight times as long as the CPU. Even a batch of 10,000 gains only 1.389 instead of 22.222, and per-tick work batched to the new break-even would wait 4,444,000 ns for the batch to fill. From 25 cores on, the saving per item is zero or negative, and the GPU never breaks even. The formula was not wrong; its input was the wrong comparison. The diagnostic is to measure the best CPU implementation, vectorized and threaded, on the same workload before computing $b^\ast$, and to report every speedup against that baseline rather than against one core.

**What to report.** State the layout, each kernel's DRAM intensity and its position against the ridge, the compiler and options used for every reduction, the batch size with its fill wait, and the measured end-to-end times with their spread.""",
        "formula": 'P_{\\text{att}}=\\min\\bigl(P_{\\text{peak}},\\,B\\cdot I\\bigr),\\quad I^\\ast=\\frac{P_{\\text{peak}}}{B},\\qquad b^\\ast=\\left\\lceil\\frac{F}{c-g-s/B_x}\\right\\rceil,\\qquad \\text{occupancy}=\\frac{\\text{active warps}}{\\text{maximum warps}}',
        "language": 'c',
        "code": r"""/* Cedar Capital trading core: data layout, operational intensity, the roofline bound
   and a GPU offload break-even. Exposure arithmetic is in integers (lots x price ticks);
   the roofline and offload figures are model predictions from stated assumptions. */
#define NPOS 4096

struct position { int64_t lots; int64_t px_ticks; int64_t sector; int64_t limit; };   /* 32 bytes */
static struct position aos[NPOS];
static int64_t soa_lots[NPOS], soa_px[NPOS];
static double notional[NPOS];                                   /* exposure in currency units */

static uint64_t lcg = 35005u;
static uint32_t draw(uint32_t m) {
    lcg = lcg * 6364136223846793005u + 1442695040888963407u;
    return (uint32_t)((lcg >> 33) % m);
}

/* Distinct 32-byte segments touched when 32 threads (one warp) each read 8 bytes at a stride. */
static int segments(int stride_bytes) {
    int count = 0;
    int64_t last = -1;
    for (int t = 0; t < 32; t++) {
        int64_t seg = (int64_t)t * stride_bytes / 32;
        if (seg != last) { count++; last = seg; }
    }
    return count;
}

int main(void) {
    /* Step 1: one book, two layouts, the same exposure. */
    for (int i = 0; i < NPOS; i++) {
        int64_t lots = (int64_t)draw(2001) - 1000;            /* -1000 .. 1000 lots */
        int64_t px = 50000 + (int64_t)draw(150000);            /* 50,000 .. 199,999 ticks */
        aos[i] = (struct position){lots, px, (int64_t)draw(11), 5000};
        soa_lots[i] = lots;
        soa_px[i] = px;
    }
    int64_t exp_aos = 0, exp_soa = 0;
    uint64_t h = 14695981039346656037u;
    for (int i = 0; i < NPOS; i++) exp_aos += aos[i].lots * aos[i].px_ticks;
    for (int i = 0; i < NPOS; i++) {
        int64_t v = soa_lots[i] * soa_px[i];
        exp_soa += v;
        for (int b = 0; b < 8; b++) { h ^= ((uint64_t)v >> (8 * b)) & 0xffu; h *= 1099511628211u; }
    }
    printf("Positions: %d\n", NPOS);
    printf("Record size bytes: %zu\n", sizeof(struct position));
    printf("Net exposure, AoS (lot-ticks): %" PRId64 "\n", exp_aos);
    printf("Net exposure, SoA (lot-ticks): %" PRId64 "\n", exp_soa);
    printf("Layouts agree: %d\n", exp_aos == exp_soa);
    printf("Checksum of the products: %" PRIu64 "\n", h);
    printf("Bytes read per position, AoS: %zu\n", sizeof(struct position));
    printf("Bytes read per position, SoA: %zu\n", 2 * sizeof(int64_t));

    /* The same sum in floating point, in two orders: one running sum, and eight lane sums
       combined at the end, the order an 8-lane vector reduction would use. */
    for (int i = 0; i < NPOS; i++) notional[i] = (double)(soa_lots[i] * soa_px[i]) / 10000.0;
    double seq = 0.0, lane[8] = {0};
    for (int i = 0; i < NPOS; i++) seq += notional[i];
    for (int i = 0; i < NPOS; i++) lane[i % 8] += notional[i];
    double vec = ((lane[0] + lane[1]) + (lane[2] + lane[3])) + ((lane[4] + lane[5]) + (lane[6] + lane[7]));
    int64_t mag = exp_soa < 0 ? -exp_soa : exp_soa;
    printf("\nExact total from integers: %s%" PRId64 ".%04" PRId64 "\n", exp_soa < 0 ? "-" : "",
           mag / 10000, mag % 10000);
    printf("Double sums equal: %d\n", seq == vec);
    printf("Sequential minus eight-lane: %.3g\n", seq - vec);

    /* Step 2: one warp reads one 8-byte field. CUDA guide rule (compute capability 6.0+):
       the warp needs as many transactions as distinct 32-byte segments. */
    int seg_soa = segments(8), seg_aos = segments((int)sizeof(struct position));
    printf("\nWarp segments, SoA field: %d\n", seg_soa);
    printf("Warp segments, AoS field: %d\n", seg_aos);
    printf("Load efficiency AoS percent: %.1f\n", 100.0 * (32 * 8) / (seg_aos * 32));

    /* Step 3: operational intensity = flops / DRAM bytes, compulsory traffic, doubles. */
    const int64_t n = 1000000, m = 64, big = 512;
    struct { const char *name; int64_t flops, bytes; } k[5] = {
        {"dot", 2 * n, 16 * n},
        {"daxpy", 2 * n, 24 * n},
        {"matmul 64, full reuse", 2 * m * m * m, 24 * m * m},
        {"matmul 64, no reuse", 2 * m * m * m, 16 * m * m * m + 8 * m * m},
        {"matmul 512, full reuse", 2 * big * big * big, 24 * big * big},
    };
    const int64_t peak_i = 1000, bw_i = 100;                  /* GFLOP/s and GB/s, fictional */
    const double peak = (double)peak_i, bw = (double)bw_i;
    printf("\nRidge point flop/byte: %.1f\n", peak / bw);
    for (int i = 0; i < 5; i++) {
        double oi = (double)k[i].flops / (double)k[i].bytes;
        double att = bw * oi < peak ? bw * oi : peak;
        printf("OI %s: %.4f\n", k[i].name, oi);
        printf("Attainable GFLOP/s %s: %.2f\n", k[i].name, att);
    }
    /* With full reuse an n x n matmul has OI = 2n^3 / 24n^2 = n/12. It is compute-bound when
       bw * n/12 >= peak, that is 2n * bw >= 24 * peak, checked in integers. */
    int64_t ridge_n = 1;
    while (2 * ridge_n * bw_i < 24 * peak_i) ridge_n++;
    printf("Smallest compute-bound matmul n: %" PRId64 "\n", ridge_n);

    /* Step 4: GPU offload break-even, all times in ns (illustrative assumptions). */
    const int64_t cpu_item = 400, gpu_item = 10, fixed = 20000;
    const int64_t bytes_item = 72, pcie_gbps = 12;            /* 72 bytes at 12 GB/s = 6 ns */
    const int64_t xfer_item = bytes_item / pcie_gbps;
    int64_t breakeven = (fixed + (cpu_item - gpu_item - xfer_item) - 1) / (cpu_item - gpu_item - xfer_item);
    printf("\nTransfer per item ns: %" PRId64 "\n", xfer_item);
    printf("Break-even batch size: %" PRId64 "\n", breakeven);
    const int64_t batches[3] = {1, 100, 10000};
    for (int i = 0; i < 3; i++) {
        int64_t b = batches[i];
        int64_t cpu = b * cpu_item, gpu = fixed + b * (gpu_item + xfer_item);
        printf("Batch %" PRId64 ": CPU ns %" PRId64 ", GPU ns %" PRId64 ", GPU speedup: %.3f\n",
               b, cpu, gpu, (double)cpu / (double)gpu);
    }

    /* Batching costs latency: the first tick of a batch waits for the rest to arrive. */
    const int64_t tick_gap = 2000;                              /* one tick every 2 microseconds */
    int64_t wait_first = (breakeven - 1) * tick_gap;
    int64_t gpu_be = fixed + breakeven * (gpu_item + xfer_item);
    printf("Fill wait for the first tick ns: %" PRId64 "\n", wait_first);
    printf("First-tick latency via GPU ns: %" PRId64 "\n", wait_first + gpu_be);
    printf("Per-tick latency on CPU ns: %" PRId64 "\n", cpu_item);

    /* Step 5: occupancy = active warps / maximum warps per multiprocessor. */
    const int max_warps = 2048 / 32, block_threads = 256, resident_blocks = 5;
    int active = resident_blocks * block_threads / 32;
    printf("\nActive warps: %d of %d\n", active, max_warps);
    printf("Occupancy percent: %.1f\n", 100.0 * active / max_warps);

    /* When the model fails: the CPU baseline was one core. Spread over 16 cores with
       perfect scaling (an optimistic assumption), the CPU costs cpu_item / 16 per item. */
    const int64_t cpu_cores = 16;
    const int64_t cpu_par = cpu_item / cpu_cores;
    const int64_t save_par = cpu_par - gpu_item - xfer_item;
    printf("\nCPU baseline on %" PRId64 " cores, ns per item: %" PRId64 "\n", cpu_cores, cpu_par);
    printf("16-core baseline: saving per item ns: %" PRId64 "\n", save_par);
    if (save_par > 0) {
        int64_t be_par = (fixed + save_par - 1) / save_par;
        printf("16-core baseline: break-even batch size: %" PRId64 "\n", be_par);
        for (int i = 1; i < 3; i++) {
            int64_t b = batches[i];
            printf("16-core baseline: batch %" PRId64 " GPU speedup: %.3f\n", b,
                   (double)(b * cpu_par) / (double)(fixed + b * (gpu_item + xfer_item)));
        }
        printf("16-core baseline: fill wait at break-even ns: %" PRId64 "\n", (be_par - 1) * tick_gap);
    }
    printf("Fewest CPU cores at which the GPU never breaks even: %" PRId64 "\n",
           (cpu_item + gpu_item + xfer_item - 1) / (gpu_item + xfer_item));
    return 0;
}""",
        "expected": r"""Positions: 4096
Record size bytes: 32
Net exposure, AoS (lot-ticks): -2994942878
Net exposure, SoA (lot-ticks): -2994942878
Layouts agree: 1
Checksum of the products: 1453667710978288164
Bytes read per position, AoS: 32
Bytes read per position, SoA: 16

Exact total from integers: -299494.2878
Double sums equal: 0
Sequential minus eight-lane: -4.07e-10

Warp segments, SoA field: 8
Warp segments, AoS field: 32
Load efficiency AoS percent: 25.0

Ridge point flop/byte: 10.0
OI dot: 0.1250
Attainable GFLOP/s dot: 12.50
OI daxpy: 0.0833
Attainable GFLOP/s daxpy: 8.33
OI matmul 64, full reuse: 5.3333
Attainable GFLOP/s matmul 64, full reuse: 533.33
OI matmul 64, no reuse: 0.1240
Attainable GFLOP/s matmul 64, no reuse: 12.40
OI matmul 512, full reuse: 42.6667
Attainable GFLOP/s matmul 512, full reuse: 1000.00
Smallest compute-bound matmul n: 120

Transfer per item ns: 6
Break-even batch size: 53
Batch 1: CPU ns 400, GPU ns 20016, GPU speedup: 0.020
Batch 100: CPU ns 40000, GPU ns 21600, GPU speedup: 1.852
Batch 10000: CPU ns 4000000, GPU ns 180000, GPU speedup: 22.222
Fill wait for the first tick ns: 104000
First-tick latency via GPU ns: 124848
Per-tick latency on CPU ns: 400

Active warps: 40 of 64
Occupancy percent: 62.5

CPU baseline on 16 cores, ns per item: 25
16-core baseline: saving per item ns: 9
16-core baseline: break-even batch size: 2223
16-core baseline: batch 100 GPU speedup: 0.116
16-core baseline: batch 10000 GPU speedup: 1.389
16-core baseline: fill wait at break-even ns: 4444000
Fewest CPU cores at which the GPU never breaks even: 25""",
        "task": 'Change the fictional machine to a peak of 1,500 GFLOP/s with 300 GB/s of DRAM bandwidth: set peak_i = 1500 and bw_i = 300; the ridge point and the smallest compute-bound size follow from them. Lower the fixed offload cost to fixed = 8000 ns. Rerun the worksheet and report the ridge point, the attainable rates of the dot product and of the 64 × 64 matrix product with and without reuse, the smallest compute-bound matrix size, the break-even batch, the GPU speedups for batches of 1, 100 and 10,000, and the first-tick latency at the break-even batch.',
        "solution": "The ridge point moves to 5.0 flop/byte. The dot product attains 37.50 GFLOP/s (300 × 0.125) and daxpy 25.00. The 64 × 64 matrix product with full reuse, I = 5.3333, now sits right of the ridge and reaches the 1,500 GFLOP/s roof, while with no reuse it attains only 37.21. The smallest compute-bound size is n = 60, since n/12 must reach 5. The offload break-even falls to ⌈8000/384⌉ = 21 items. The GPU speedups are 0.050 for one item (400 against 8,016 ns), 4.167 for 100 and 23.810 for 10,000. At the break-even batch the first tick waits 20 × 2,000 = 40,000 ns for the batch to fill, so its decision comes after 48,336 ns, still more than 100 times the CPU's 400 ns. The exposure, checksum, coalescing and occupancy lines are unchanged. A machine with more bandwidth per flop helps the memory-bound kernels most, and a cheaper launch helps batches, but neither makes per-tick offload competitive.",
        "questions": [
            ('A fictional machine has a peak of 800 GFLOP/s and 50 GB/s of DRAM bandwidth. A kernel performs 2 flops for each 8-byte double it reads from DRAM and writes nothing back. What do the roofline bound and the ridge point give?', 'At most 12.5 GFLOP/s; the ridge point is at 16 flop/byte', 'At most 100 GFLOP/s; the ridge point is at 16 flop/byte', 'At most 12.5 GFLOP/s; the ridge point is at 0.0625 flop/byte', 'The intensity is 2 flops per 8 bytes, I = 0.25, so the bound is min(800, 50 × 0.25) = 12.5 GFLOP/s, and the ridge point is 800/50 = 16 flop/byte. The figure 100 is 50 × 2, which counts flops per element instead of per byte. The figure 0.0625 is 50/800, bandwidth over peak, the inverse of the ridge point.'),
            ("On a device of compute capability 7.0, each of the 32 threads of a warp reads one 4-byte float, thread k reading element 4k of an array, so the stride is 16 bytes. Under the CUDA guide's rule, how many 32-byte transactions does the warp need, and what fraction of the bytes moved is used?", '16 transactions, with 25% of the bytes used', '4 transactions, with 100% of the bytes used', '32 transactions, with 12.5% of the bytes used', 'Thread k reads bytes 16k to 16k + 3, and two threads share each 32-byte segment, so the warp touches 16 segments, 512 bytes, to use 128: 25%. Four transactions is the unit-stride case, adjacent 4-byte words. Thirty-two transactions assumes one segment per thread, which would hold only at a stride of 32 bytes or more.'),
            ('An offload costs a fixed 25,000 ns per batch plus, per item, 5 ns of transfer and 15 ns of kernel time. A CPU core takes 320 ns per item. What is the smallest batch for which the GPU path is not slower?', '84 items', '79 items', '1,250 items', "Each item saves 320 − 5 − 15 = 300 ns on the GPU, so the fixed cost is repaid after ⌈25,000/300⌉ = 84 items (26,680 ns on the GPU against 26,880 on the CPU). The answer 79 is ⌈25,000/320⌉, which forgets that the GPU still spends 20 ns per item. The answer 1,250 is 25,000/20, which divides by the GPU's per-item cost instead of the saving."),
            ('A C loop sums 4,096 double values into one accumulator. It is compiled with clang -O2 and no floating-point options. Which statement about vectorizing the sum is correct?', 'The result must match source-order addition; lane sums need an option such as -ffast-math', 'Lane sums are allowed by default, since only the last bits of the total can change', 'Lane order cannot matter, since IEEE 754 double addition is associative for finite values', "IEEE double addition is not associative, as the CUDA guide notes, so splitting the sum into lane partial sums changes the rounded result. Under default options the compiler keeps source order; the recipe shows clang loading two doubles at a time but adding them one by one. Changed last bits are still a changed result, and the worksheet's two sums differ by about 4.07e-10."),
        ],
        "references": [
            ('Williams, Waterman & Patterson 2009 · Roofline: an insightful visual performance model for multicore architectures', 'https://doi.org/10.1145/1498765.1498785'),
            ('NVIDIA · CUDA C++ best practices guide', 'https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html'),
        ],
        "terms": [
            ('Operational intensity', 'Operations per byte of DRAM traffic, counting the bytes that reach main memory after the caches, in the roofline model of Williams, Waterman and Patterson.'),
            ('Coalescing', "The combining of a warp's concurrent memory accesses into as few memory transactions as possible; on compute capability 6.0 or higher, one per 32-byte segment touched."),
            ('Occupancy', 'The ratio of active warps on a GPU multiprocessor to the maximum number of warps it can hold.'),
        ],
    },
    {
        "id": '35.6',
        "part": 2,
        "title": 'Distributed market-data processing: line arbitration, ordering and clocks',
        "objective": 'Merge redundant feed lines into one gap-free sequence, choose a partition key that keeps the orderings a strategy needs, measure consumer lag and conflate for slow consumers, assign Lamport timestamps and read what they do and do not prove, and check clock offsets against a stated limit.',
        "principle": r"""Lesson 35.2 applied one framed, sequenced stream with a single writer and stopped at the first gap. This lesson widens the view: the same feed arriving on two lines, fanned out to many consumers, partitioned across machines, and timestamped by clocks that do not agree.

**Redundant lines and arbitration.** Cedar subscribes to a fictional venue that publishes one sequenced feed twice, on lines A and B, over UDP multicast. Multicast sends each datagram to every subscriber, and UDP itself does not retransmit a lost one. An arbitrator merges the lines by sequence number:
- the first copy of number $s$ to arrive, from either line, is applied if $s$ is the next number expected;
- a later copy, or any number already applied, is a duplicate and is dropped;
- a number beyond the next expected opens a gap, and the message is held until the gap is filled.

A gap that both lines lost needs recovery: a retransmission request for the missing numbers, or, when the core is too far behind, a snapshot of the book followed by the messages after the snapshot's sequence number. Until then every later message waits behind the gap. That is head-of-line blocking, the price of applying events in order.

**Partitions and ordering.** A single sequenced log does not scale without limit, so downstream systems split it. The Apache Kafka documentation describes the contract of one such system: events with the same key are written to the same partition, and any consumer of a partition reads its events in exactly the order they were written. The 0.10.2 introduction states the limit: Kafka "only provides a total order over records within a partition, not between different partitions in a topic". With the symbol as key, every symbol's updates stay in order, but a strategy that needs the relative order of two symbols, such as an ETF against its constituents, cannot rely on it. A key also concentrates load: a busy symbol makes its partition hot.

**Consumer lag, fan-out and conflation.** A consumer's position in a partition is an offset. Kafka's `kafka-consumer-groups.sh --describe` tool reports, for each partition, the group's current offset, the log end offset and the lag; in the [Kafka 0.10.2 operations documentation](https://kafka.apache.org/0102/operations/basic-kafka-operations) the example shows 1, 3 and 2. This lesson uses that common operational definition, calling the current offset the committed offset: lag is the log end offset minus the committed offset, the number of events written but not yet processed. A feed handler that fans out to many consumers must decide what a slow one receives. Conflation sends only the latest value per key, which suits top-of-book quotes for a display or a slow strategy. It is wrong for order-level messages: each ITCH add, execution or cancel of Lesson 35.2 changes the book, so dropping any of them corrupts the state.

**Logical time.** Lamport (1978) defines the relation *happened before*, written $a\to b$, as the smallest relation such that: events of one process are ordered as they occur; the sending of a message happens before its receipt; and the relation is transitive. Two events are concurrent if neither happened before the other. A logical clock $C$ satisfies the Clock Condition
$$a\to b\ \Longrightarrow\ C(a)<C(b),$$
and Lamport notes that the converse cannot be expected, since concurrent events would then have to occur at the same time. Two implementation rules achieve it. IR1: each process increments its clock between successive events. IR2: a message carries its sending time $T_m$, and the receiver sets its clock to at least its present value and greater than $T_m$; the worksheet uses $C\leftarrow\max(C,T_m)+1$. Ordering events by $C$ and breaking ties by process number gives a total order consistent with $\to$. Lamport points out that this total order is not unique; only the partial order is determined by the events.

**Physical clocks.** Lamport's paper also specializes the algorithm to physical clocks and derives a bound on how far out of synchrony they can become. Trading firms keep their clocks close to UTC with time-synchronization protocols such as NTP or the Precision Time Protocol (PTP), and in the EU, Commission Delegated Regulation (EU) 2017/574, known as RTS 25, sets requirements for the accuracy of business clocks. Its Annex, checked here in the as-adopted text that legislation.gov.uk publishes, sets a maximum divergence from UTC of 100 µs and a timestamp granularity of 1 µs or better in two cases: in Table 2, for members or participants of a trading venue using a high-frequency algorithmic trading technique, and in Table 1, for venue operators whose gateway-to-gateway latency is 1 millisecond or less. Other activity gets looser limits, as loose as 1 second for voice trading. The worksheet checks a high-frequency firm's clock log against that 100 µs limit.

**Evidence.** Synthetic: the feeds, messages, partitions and clock offsets in the worked example are fictional, and the recipe's loss counts come from a seeded simulation. Lamport's Clock Condition is a theoretical result, and the 100 µs limit is the regulation's text, not a measurement.""",
        "case": r"""Cedar's feed handler, partitioning layer and timestamping are traced on small fictional inputs. Sequence numbers run from 1 to 15.

**Step 1: arbitration.** Line A delivers 12 packets: 1, 2, 3, 5, 6, 7, 7, 9, 10, 11, 14 and 15. Line B delivers 12: 1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 15 and 15. Alone, each line misses 4 numbers in 3 gaps: A misses 4, 8, 12 and 13, and B misses 3, 7, 13 and 14, where a gap is a run of consecutive missing numbers. Arriving alternately, A then B, the two lines give 12 messages delivered in order, 10 duplicates dropped and 2 messages, 14 and 15, held behind a gap. Number 13 was lost on both lines, the 1 that needs recovery. One retransmission of 13 releases the held messages, and all 15 are delivered.

**Step 2: Lamport time.** Three processes exchange four messages: P0 sends m0 to P1, P2 sends m1 to P1, P1 sends m2 to P2, and P2 sends m3 to P0. The twelve events get these clocks:
- P0: event 0 (local) 1, event 1 (send m0) 2, event 9 (local) 3, event 11 (receive m3) 7;
- P1: event 2 (local) 1, event 3 (receive m0) 3, event 6 (send m2) 4, event 7 (receive m1) 5;
- P2: event 4 (local) 1, event 5 (send m1) 2, event 8 (receive m2) 5, event 10 (send m3) 6.

Of the 66 pairs of events, 43 are ordered by happened-before and 23 are concurrent. In 17 of the concurrent pairs, the Lamport times differ, so a smaller time alone does not show that one event could have influenced the other. The total order is 0, 2, 4, 1, 5, 9, 3, 6, 7, 8, 10, 11. Events 9 and 3 both have time 3, and P0's event comes first only because of the tie-break; the two are concurrent.

**Step 3: partitions and lag.** Ten quote updates for symbols 0 to 3 go to partition symbol mod 3. Partition 0 receives symbols 0 and 3, 7 of the 10 updates; partitions 1 and 2 receive 2 and 1. With committed offsets 2, 1 and 1, the lags are 5, 1 and 0, a total of 6, almost all on the hot partition.

**Step 4: conflation.** A slow display consumer gets the latest price per symbol instead of all 10 updates: 4 updates, at 1003, 2001, 3000 and 4002 ticks.

**Step 5: clock offsets.** Twelve samples of a gateway clock's offset from the reference, in microseconds (µs), are checked against the RTS 25 limit of 100 µs for high-frequency algorithmic trading: 2 samples exceed it, and the largest absolute offset is 130 µs.""",
        "workflow": r"""**Test an arbitrator on your machine.** The recipe, standard-library Python, runs 200 seeded trials. Each sends 2,000 messages on two lines that each lose 1% of packets independently, with random skew between the lines, then retransmits what both lost and checks that the output is exactly the input:

```python
# arb.py: python3 arb.py  (standard library only)
import random


class Arbitrator:
    def __init__(self, first=1):
        self.next = first
        self.held = {}
        self.out = []
        self.dups = 0

    def on_packet(self, seq, payload):
        if seq < self.next or seq in self.held:
            self.dups += 1
            return
        self.held[seq] = payload
        while self.next in self.held:
            self.out.append(self.held.pop(self.next))
            self.next += 1


def trial(seed, n=2000, loss=0.01, skew=3.0):
    rng = random.Random(seed)
    msgs = list(range(1, n + 1))
    a = [s for s in msgs if rng.random() > loss]
    b = [s for s in msgs if rng.random() > loss]
    arrivals = sorted([(s + rng.random() * skew, s) for s in a] +
                      [(s + rng.random() * skew, s) for s in b])
    arb = Arbitrator()
    for _, s in arrivals:
        arb.on_packet(s, s)
    lost = sorted(set(msgs) - set(a) - set(b))
    held_before = len(arb.held)
    for s in lost:                                 # simulated retransmission
        arb.on_packet(s, s)
    assert arb.out == msgs, f"seed {seed}: output not gap-free"
    return len(lost), held_before


results = [trial(seed) for seed in range(200)]
print("trials: 200, every output gap-free after recovery")
print("lost on both lines, total:", sum(r[0] for r in results))
print("messages held behind gaps before recovery, total:", sum(r[1] for r in results))
```

With Python 3.14.4 it printed 33 numbers lost on both lines across the 200 trials, near the $T\,n\,p^2=200\times2000\times0.01^2=40$ expected under independent losses, for $T$ trials of $n$ messages with loss rate $p$ per line, and 31,606 messages held behind gaps before recovery. Each unrecovered gap holds back the rest of its trial's stream. If the lines' losses are correlated, because they share a switch or a link, the "lost on both" count rises and the independence assumption fails; measure it.

**Diagnostics.**
- Count per line: packets received, gaps, duplicates; and per arbitrator: numbers lost on both lines, retransmission requests, snapshots taken.
- Track lag per partition, not only in total, and the share of traffic on the hottest partition.
- Record which consumers receive conflated data and confirm none of them maintains state from deltas.
- Log every clock's offset from the reference with its time, and alert on the limit the firm has set.

**Failure modes.**
- Treating a gap as harmless because the next message arrived, and applying it out of order.
- Assuming order across partitions, or across the two lines, rather than per partition and per sequence number.
- Conflating order-level messages.
- Reading a smaller Lamport time as proof of cause, or merging event logs from machines by wall-clock time without stating the clocks' offsets.

**When the model fails.** Passing the offset check does not make wall-clock order trustworthy across machines. Suppose the feed host's clock reads 95 µs ahead of the reference and the gateway's 60 µs behind, two offsets taken from the worked example's log and both inside the 100 µs limit: the clocks disagree by 155 µs. The feed host stamps a quote, and 40 µs later the gateway stamps the order that the quote triggered. Merged by wall-clock time, the order appears 115 µs before the quote that caused it, so a reviewer reconstructing the decision, or a test of the strategy's reaction time, gets the causality backwards. Two clocks that each stay within $L$ of the reference can disagree by up to twice $L$, here 200 µs, so their stamps cannot order events on different machines that lie closer together than that. The diagnostic follows from Lamport's construction: carry the triggering message's identity, its sequence number or a logical timestamp, in the order record, and flag any merged log in which a message appears to be received before it was sent.

**What to report.** State the feed lines and the arbitration rule, the recovery path and its trigger, the partition key and the orderings it preserves, lag per partition, which consumers are conflated, and the clock-synchronization method with the offsets observed against the stated limit.""",
        "formula": 'a\\to b\\ \\Longrightarrow\\ C(a)<C(b);\\qquad \\text{IR2: } C\\leftarrow\\max(C,T_m)+1;\\qquad \\text{lag}=\\text{log end offset}-\\text{committed offset}',
        "language": 'python',
        "code": r"""import numpy as np

# Part 1: A/B line arbitration. Both lines carry sequence numbers 1..15.
# Each line loses some packets; line A also repeats 7 and line B repeats 15.
line_a = [1, 2, 3, 5, 6, 7, 7, 9, 10, 11, 14, 15]
line_b = [1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 15, 15]
LAST = 15
idx = np.array(range(LAST + 2))

def missing(line):
    # [missing numbers, gaps]; a gap is a run of consecutive missing numbers
    seen = np.where(idx == 0, 1, idx * 0)
    for s in line:
        seen = np.where(idx == s, 1, seen)
    count = 0
    runs = 0
    for s in range(1, LAST + 1):
        count += 1 - seen[s]
        if seen[s] == 0:
            if seen[s - 1] == 1:
                runs += 1
    return [count, runs]

miss_a = missing(line_a)
miss_b = missing(line_b)
print("Missing numbers on line A alone:", miss_a[0])
print("Gaps on line A alone:", miss_a[1])
print("Missing numbers on line B alone:", miss_b[0])
print("Gaps on line B alone:", miss_b[1])

nxt = 1
held = idx * 0
delivered = 0
dups = 0
buffered = 0
for k in range(12):
    for s in [line_a[k], line_b[k]]:
        if s < nxt or held[s] == 1:
            dups += 1
        elif s == nxt:
            delivered += 1
            nxt += 1
            for j in range(LAST):
                if held[nxt] == 1:
                    held = np.where(idx == nxt, 0, held)
                    delivered += 1
                    nxt += 1
        else:
            held = np.where(idx == s, 1, held)
            buffered += 1
print("Arbitrated: delivered in order:", delivered)
print("Arbitrated: duplicates dropped:", dups)
print("Arbitrated: held behind a gap:", buffered)
print("First sequence number to recover:", nxt)
gap_count = 0
for s in range(nxt, LAST + 1):
    gap_count += 1 - held[s]
print("Sequence numbers lost on both lines:", gap_count)
print("Delivered after one retransmission:", delivered + 1 + sum(held))

# Part 2: Lamport clocks for three processes P0, P1, P2.
# Each event: [process, kind, message]; kind 0 local, 1 send, 2 receive.
script = [[0, 0, -1], [0, 1, 0], [1, 0, -1], [1, 2, 0], [2, 0, -1], [2, 1, 1],
          [1, 1, 2], [1, 2, 1], [2, 2, 2], [0, 0, -1], [2, 1, 3], [0, 2, 3]]
N = len(script)
eidx = np.array(range(N))
pidx = np.array(range(3))
midx = np.array(range(4))
clock = pidx * 0
stamp = eidx * 0
msg_time = midx * 0
msg_event = midx * 0
last_event = pidx * 0 - 1
hb = eidx * 0          # bitmask of the events that happened before or are this event

def union(a, b):
    out = 0
    for bit in range(N):
        w = 2 ** bit
        if (a // w) % 2 == 1 or (b // w) % 2 == 1:
            out += w
    return out

for e in range(N):
    p = script[e][0]
    kind = script[e][1]
    m = script[e][2]
    c = clock[p] + 1                                   # IR1
    mask = 0
    if last_event[p] >= 0:
        mask = hb[last_event[p]]
    if kind == 2:
        c = max(clock[p], msg_time[m]) + 1             # IR2(b)
        mask = union(mask, hb[msg_event[m]])
    clock = np.where(pidx == p, c, clock)
    stamp = np.where(eidx == e, c, stamp)
    hb = np.where(eidx == e, mask + 2 ** e, hb)
    last_event = np.where(pidx == p, e, last_event)
    if kind == 1:
        msg_time = np.where(midx == m, c, msg_time)    # IR2(a): Tm = C(send)
        msg_event = np.where(midx == m, e, msg_event)
    print(f"Event {e} on P{p}, Lamport time:", c)

ordered = 0
concurrent = 0
stamped_but_concurrent = 0
for a in range(N):
    for b in range(a + 1, N):
        a_before_b = (hb[b] // (2 ** a)) % 2
        if a_before_b == 1:
            ordered += 1
        else:
            concurrent += 1
            if stamp[a] != stamp[b]:
                stamped_but_concurrent += 1
print("Pairs ordered by happened-before:", ordered)
print("Concurrent pairs:", concurrent)
print("Concurrent pairs with different Lamport times:", stamped_but_concurrent)

# Total order: by Lamport time, ties broken by process number.
rank = eidx * 0
for a in range(N):
    r = 0
    for b in range(N):
        key_b = stamp[b] * 3 + script[b][0]
        key_a = stamp[a] * 3 + script[a][0]
        if key_b < key_a:
            r += 1
    rank = np.where(eidx == a, r, rank)
for pos in range(N):
    for e in range(N):
        if rank[e] == pos:
            print(f"Position {pos}: event", e)

# Part 3: partitions by symbol, consumer lag, conflation.
# Ten quote updates: symbol id and price in ticks. Partition = symbol % 3.
sym = [0, 1, 2, 3, 0, 0, 1, 3, 3, 0]
px = [1000, 2000, 3000, 4000, 1001, 1002, 2001, 4001, 4002, 1003]
P = 3
for part in range(P):
    n = 0
    for k in range(10):
        if sym[k] % P == part:
            n += 1
    print(f"Partition {part} log end offset:", n)
committed = [2, 1, 1]
lag_total = 0
for part in range(P):
    n = 0
    for k in range(10):
        if sym[k] % P == part:
            n += 1
    print(f"Partition {part} consumer lag:", n - committed[part])
    lag_total += n - committed[part]
print("Total consumer lag:", lag_total)
latest = np.array(range(4)) * 0
for k in range(10):
    latest = np.where(np.array(range(4)) == sym[k], px[k], latest)
touched = 0
for s in range(4):
    touched += latest[s] > 0
print("Updates before conflation:", len(sym))
print("Updates after conflation:", touched)
for s in range(4):
    print(f"Conflated latest price, symbol {s}:", latest[s])

# Part 4: a clock-offset log against a limit: RTS 25's 100 microseconds for HFT activity.
offsets_us = [12, -8, 35, 41, -60, 88, 120, 95, -15, -130, 22, 5]
limit_us = 100
breaches = 0
worst = 0
for o in offsets_us:
    if abs(o) > limit_us:
        breaches += 1
    worst = max(worst, abs(o))
print("Offset samples:", len(offsets_us))
print("Samples beyond the limit:", breaches)
print("Largest absolute offset, microseconds:", worst)

# Part 5, when the model fails: two clocks inside the limit, merged by wall-clock time.
off_feed = offsets_us[7]          # the feed host's clock: an offset taken from the log above
off_gw = offsets_us[4]            # the gateway's clock: another offset from the log
reaction_us = 40                  # the order leaves 40 us after the quote that triggers it
print("Feed host offset, microseconds:", off_feed)
print("Gateway offset, microseconds:", off_gw)
print("Disagreement between the two clocks, microseconds:", off_feed - off_gw)
print("Stamped order time minus quote time, microseconds:", reaction_us + off_gw - off_feed)
print("Largest disagreement of two clocks within the limit, microseconds:", 2 * limit_us)""",
        "expected": None,
        "task": 'Make three changes and rerun. First, line B loses 12 instead of 13: replace its 12 with 13. Second, use four partitions, P = 4, with committed offsets [3, 1, 1, 2]. Third, adopt an internal clock limit of 50 µs, stricter than the regulatory 100 µs. Report the arbitration results and the number to recover, the log end offset and lag of each partition, and the clock-limit breaches. Explain why the Lamport and conflation results do not change.',
        "solution": "Arbitration: each line alone still misses 4 numbers; line A still has 3 gaps, but line B now has 4, because its missing 3, 7, 12 and 14 are no longer adjacent. The arbitrator delivers 11 messages in order, drops 10 duplicates and holds 3 behind a gap, because 12 is now lost on both lines; it is the first number to recover, and one retransmission again releases all 15. With four partitions each symbol has its own: the log end offsets are 4, 2, 1 and 3, the lags are 1, 1, 0 and 1, a total of 3, and the hottest partition now carries 4 of 10 updates instead of 7. At 50 µs, 5 of the 12 offset samples exceed the limit (−60, 88, 120, 95 and −130), and the largest absolute offset is still 130 µs. The Lamport clocks depend only on the three processes' events and messages, so their times, the 43 ordered and 23 concurrent pairs, and the total order are unchanged. Conflation depends on the updates, not on how they are partitioned, so the 4 latest prices are unchanged too.",
        "questions": [
            ('An arbitrator expects sequence number 120 next. It then receives, in order: 121 on line A, 120 on line B, 121 on line B and 123 on line A. Number 122 never arrives on either line. What has it delivered, and what does it hold?', 'Delivered 120 and 121; holds 123 behind a gap at 122', 'Delivered 120, 121 and 123; reports 122 as lost', 'Delivered 121 and 120; holds 123 behind a gap at 122', '121 is held until 120 arrives on B, then 120 and 121 are delivered in order; the second 121 is a duplicate. 123 opens a gap at 122 and waits for recovery. Delivering 123 past the gap applies events out of order, and delivering 121 before 120 ignores the sequence.'),
            ("In Lamport's scheme, event a on process P0 has clock 4 and event b on process P2 has clock 9. What follows?", 'b did not happen before a; a may or may not have happened before b', "a happened before b, because a's Lamport time is smaller than b's", 'a and b are concurrent, because they are on different processes', "The Clock Condition says a → b implies C(a) < C(b), so b → a would need 9 < 4, which is false. The converse does not hold: a smaller time is consistent with a → b and with concurrency, as the worksheet's 17 concurrent pairs with different times show. Events on different processes can be ordered through messages."),
            ('Quote updates for 4 symbols are partitioned by key = symbol into a topic. What does the per-partition guarantee in the Kafka documentation let a consumer rely on?', "Each symbol's updates arrive in the order they were written", 'All updates arrive in the order they were written', "Each symbol's updates arrive with no lag between partitions", "Events with the same key go to the same partition, and a partition's consumer reads them in the order written. Nothing orders events across partitions, so the global order of all updates is not preserved. The guarantee is about order, not timeliness: lag can differ between partitions."),
            ('A feed handler fans out to a risk dashboard and to a component that maintains an order-level book from ITCH add, execute and cancel messages. Both consumers fall behind. Where can conflation to the latest message per key be applied?', 'Only to the dashboard, if it shows top-of-book quotes', 'To both, if the latest message per order reference is kept', 'To neither, since conflation loses the sequence numbers', 'A top-of-book display needs only the current value per symbol, so older quotes can be dropped. An order-level book changes on every message: keeping only the latest message per order would drop, for example, a partial execution whose shares the cancel does not restate. Conflated output can carry fresh sequence or snapshot numbers, so losing the originals is not the obstacle.'),
        ],
        "references": [
            ('Lamport 1978 · Time, clocks, and the ordering of events in a distributed system', 'https://doi.org/10.1145/359545.359563'),
            ('Apache Kafka · Documentation (introduction: topics, partitions and ordering)', 'https://kafka.apache.org/documentation/'),
            ('Apache Kafka 0.10.2 · Introduction (ordering within a partition)', 'https://kafka.apache.org/0102/getting-started/introduction'),
            ('Commission Delegated Regulation (EU) 2017/574 (RTS 25) · Annex, as adopted (legislation.gov.uk)', 'https://www.legislation.gov.uk/eur/2017/574/annex/adopted'),
        ],
        "terms": [
            ('Line arbitration', 'Merging two redundant copies of a sequenced feed by taking the first copy of each sequence number, dropping duplicates, and holding messages behind a gap until it is recovered.'),
            ('Happened before', "Lamport's partial order on events: process order, send before receipt, and their transitive closure. Events ordered neither way are concurrent."),
            ('Consumer lag', "The number of events in a partition that a consumer has not yet processed: the log end offset minus the consumer's committed offset."),
        ],
    },
    {
        "id": '35.7',
        "part": 2,
        "title": 'Fault tolerance and recovery: replication, majority commit and failover',
        "objective": 'State a failure model, size a replicated service by quorum arithmetic, trace leader election and majority commit through a network partition, model failover time from heartbeat and timeout settings, and design and drill a recovery path, including a kill switch that does not depend on the failed part.',
        "principle": r"""Lesson 9.22 separated an order's intent from its acknowledgments and fills, and warned that a timeout alone can leave an outcome unknown. Lesson 35.2 built a single-writer state machine and Lesson 35.6 ordered events across processes. This lesson asks what happens when the machine running that single writer fails, and how a replacement can take over without losing or duplicating a committed event.

**Failure models.** Schneider's tutorial on the state machine approach (1990) treats two models. A component with a *fail-stop* failure changes to a state that lets other components detect the failure, and then stops. A *Byzantine* failure is arbitrary behaviour, including lies; Schneider recommends tolerating it for life-critical systems and judges fail-stop sufficient for most applications. Raft assumes that servers fail by stopping, and its authors state that it never returns an incorrect result under all non-Byzantine conditions, including network delays, partitions, and lost, duplicated or reordered packets. Lost messages are the third failure model, omission: a component that runs correctly but whose messages, or some of them, never arrive.

**State-machine replication.** Schneider's approach replicates a deterministic state machine. Replicas that start in the same state and execute the same requests in the same order produce the same output. That requires *Agreement*, every non-faulty replica receives every request, and *Order*, every non-faulty replica processes them in the same relative order. A system is $t$ fault tolerant if it meets its specification while no more than $t$ components are faulty. With Byzantine failures the ensemble needs at least $r=2t+1$ replicas and takes the majority output. With fail-stop failures, $t+1$ replicas suffice, because a fail-stop replica produces only correct output.

**Primary–backup and split brain.** The simplest replicated design has one primary that serves requests and ships its log to backups; on failure, a backup is promoted. The danger is a primary that has not crashed but is cut off. From the backup's side, a crash and a partition look the same, so a promotion can leave two primaries, each accepting orders: split brain. Requiring every decision to be accepted by a majority of $n$ servers prevents it. Any two majorities share at least one server, so only one side of a partition can decide, and a cluster of $n=2f+1$ servers continues through $f$ crashes. The Raft paper's example is five servers tolerating the failure of any two.

**Raft in brief.** Ongaro and Ousterhout's Raft organizes time into numbered terms.
- **Election.** A leader sends periodic heartbeats, AppendEntries messages that carry no entries. A follower that hears nothing for an election timeout becomes a candidate: it increments its term, votes for itself and requests votes. It wins with votes from a majority of the full cluster. Each server votes at most once per term, and refuses a candidate whose log is less up-to-date than its own, comparing the last entries' terms, then log lengths.
- **Commit.** An entry is committed once the leader that created it has stored it on a majority of servers, which also commits every earlier entry. A leader counts replicas only for entries of its own term; an older entry becomes committed indirectly, when a later one from the current term is.
- **Stale leaders.** A server that sees a higher term updates its own, and a leader or candidate that finds its term out of date reverts to follower. The paper notes that a leader may not know at the start of its term which entries are committed, and that a deposed leader answering reads could return stale data.
- **Timing.** Election timeouts are randomized, for example over 150–300 ms, so that one server usually times out first. The paper's requirement is $\text{broadcastTime}\ll\text{electionTimeout}\ll\text{MTBF}$; when a leader crashes, the system is unavailable for roughly the election timeout.

**Kill switches and safe states.** A trading core needs a defined safe state, such as accepting no new orders, and a path to it that still works when the failed component is the one that normally provides the path. A failover or halt procedure that has never been exercised against the failure that actually occurs is an untested assumption.

**Evidence.** Mixed: Raft's commit and election rules are a theoretical model taken from the paper; the replicated-log trace and the failover distributions are synthetic experiments under illustrative timing and contest assumptions; the detection times in the workflow are drills on one test machine; and the TSE timeline in the application is a historical observation from TSE's own report.""",
        "case": r"""Cedar's order-state service runs on five servers, S0 to S4, with S0 leading term 1. Times in Part 2 are in microseconds (µs); 1 ms is 1,000 µs.

**Step 1: commit by majority.** S0 appends entries 1 to 3. When S1 stores up to 2, two servers hold entry 2 and the commit index stays 0. When S2 stores up to 3, three servers hold entries 1 and 2, so the commit index becomes 2; when S3 stores up to 3, it becomes 3.

**Step 2: a partition.** The network splits into {S0, S1} and {S2, S3, S4}. S0 still believes it leads and appends entries 4 and 5, and S1 stores them, but its message to S2 is not delivered. With only 2 of 5 servers, the 2 new entries on S0 cannot be committed, and the commit index stays at 3.

**Step 3: election on the majority side.** S4, with an empty log, times out first and receives only its own vote, 1, because S2 and S3 hold more up-to-date logs. S2 then times out in term 3 and receives 3 votes, a majority. Its commit index is still 2, the last value it heard from S0: a new leader does not yet know what is committed. S2 appends entry 4 in term 3, and once S3 and S4 store it, entry 4 is committed, and with it entries 1 to 3. For a time 2 servers believe they lead, S0 in term 1 and S2 in term 3. This is not split brain, because only S2's side can commit.

**Step 4: healing.** When the partition heals, S0 receives term 3 from S2, steps down, and replaces its entries 4 and 5 with S2's entry 4; S1 does the same. In total 4 uncommitted entries are discarded, the five logs become identical, with terms 1, 1, 1 and 3, and their hash is 10243048875635349619. Any client told that entry 4 or 5 on S0 was done was told wrongly; acknowledgments must wait for commit.

**Step 5: failover time.** In 10,000 simulated crashes of the leader, heartbeats go out every 50,000 µs and timeouts are drawn uniformly from 150,000 to 300,000 µs, with a 5,000 µs round trip. The contest and restart rules are an illustrative assumption of this model, not part of Raft: an election counts as contested when the second timeout falls within half a round trip of the first, and then every server restarts its timer from the first timeout and draws again. 616 elections were contested, needing 679 extra rounds, and every failover converged. The failover took at least 105,799 µs, 172,510 µs on average, 158,404 at p50 and 406,523 at p99, and at most 1,022,674 µs. With a fixed 200 ms timeout for every server, all 20 rounds tried were contested and the election never converged. The shortest timeout is 30 round trips, which meets the requirement that broadcast time be far below the timeout.

**Step 6: quorums.** Three servers need a majority of 2 and tolerate 1 crash; five need 3 and tolerate 2; seven need 4 and tolerate 3.""",
        "workflow": r"""**Drill a failover on your machine.** The recipe below runs a primary as a separate process that sends a UDP heartbeat every 50 ms on the loopback interface. The backup reads heartbeats and declares the primary dead 300 ms after the last one. Each drill kills the primary with SIGKILL at a random phase and measures how long detection takes:

```python
# drill.py: python3 drill.py   (standard library only; macOS or Linux)
import random
import signal
import socket
import statistics
import subprocess
import sys
import threading
import time

PORT, HB, TIMEOUT = 47011, 0.050, 0.300

PRIMARY = f'''
import socket, time
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
while True:
    s.sendto(b"hb", ("127.0.0.1", {PORT}))
    time.sleep({HB})
'''


def drill():
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.bind(("127.0.0.1", PORT))
    primary = subprocess.Popen([sys.executable, "-c", PRIMARY])
    rx.settimeout(5.0)
    rx.recv(16)                                   # first heartbeat: the primary is up
    killed = []

    def crash():                                  # SIGKILL: no goodbye message
        primary.send_signal(signal.SIGKILL)
        killed.append(time.monotonic())

    threading.Timer(0.5 + random.random() * HB, crash).start()
    last = time.monotonic()
    while True:                                   # the backup's failure detector
        rx.settimeout(max(0.001, last + TIMEOUT - time.monotonic()))
        try:
            rx.recv(16)
            last = time.monotonic()
        except socket.timeout:
            break
    detected = time.monotonic()                   # the backup would promote itself here
    primary.wait()
    rx.close()
    return (detected - killed[0]) * 1000


runs = sorted(drill() for _ in range(20))
print(f"20 drills, detection after kill (ms): min {runs[0]:.0f}, "
      f"median {statistics.median(runs):.0f}, max {runs[-1]:.0f}")
```

With Python 3.14.4 on macOS, three runs of 20 drills printed detection times of 247 to 301 ms (median 272), 253 to 301 ms (median 276) and 259 to 301 ms (median 284): the timeout minus the time since the last heartbeat, as the model predicts. On one machine, the detector cannot tell a dead primary from a lost network; that is what the quorum is for. Extend the drill: give the promoted backup a term number one higher than the primary's, make the order gateway reject any message carrying an older term, as Raft servers reject requests with a stale term, and restart the old primary to check that its messages are refused.

**Diagnostics.**
- Write down the failure model and $t$, then check that the server count matches it.
- For each failover path, name the failure it was tested against and when it was last drilled.
- Measure detection and election time over many drills and report the distribution, not one run.
- Check that clients are acknowledged only after commit, and that a deposed leader can neither commit nor answer reads.

**Failure modes.**
- Promoting a backup on timeout alone, with no quorum, so a partition creates two primaries.
- Testing failover against a convenient failure, such as a network cut, but not against the ones that occur.
- A halt or kill switch that depends on the component that has failed.
- Recovery that has never been rehearsed with the counterparties who must resend or reconcile orders.

**When the model fails.** The failover figures in Step 5 assume a 5,000 µs round trip, 30 times shorter than the shortest timeout. Raft's requirement that broadcast time be far below the election timeout asks for exactly that margin, and the margin can vanish when it matters most, for example when the network is congested or writes to stable storage slow down. Part 4 reruns 10,000 crashes from the same seed with a 50,000 µs round trip, under the same contest rule, which remains this model's assumption rather than part of Raft. The shortest timeout is now only 3 round trips. Contested elections rise from 616 to 5,066 and extra rounds from 679 to 10,622. The median failover rises from 158,404 to 325,212 µs, the p99 from 406,523 to 1,380,451 µs and the maximum from 1,022,674 to 3,089,227 µs, so a recovery budget sized on the first run is short by a factor of more than three at the p99. The diagnostic is the ratio the worksheet prints, shortest timeout over round trip, computed from the round trip's tail during load tests and failover drills, not from its mean on a quiet day.

**What to report.** State the failure model, the server count and quorum, the heartbeat and timeout settings, the measured detection and failover distributions, which failures each drill exercised, and the safe state with the independent path that reaches it.""",
        "formula": 'n=2f+1,\\quad q=\\left\\lfloor n/2\\right\\rfloor+1;\\qquad \\text{commit } k \\iff \\bigl|\\{s:\\ \\mathrm{match}_s\\ge k\\}\\bigr|\\ge q\\ \\text{and}\\ \\mathrm{term}(k)=\\text{current term};\\qquad \\text{broadcastTime}\\ll\\text{electionTimeout}\\ll\\text{MTBF}',
        "language": 'c',
        "code": r"""/* Cedar Capital order-state service: a Raft-like replicated log on five servers, driven by a
   scripted schedule, then a model of failover time with randomized election timeouts.
   Simplifications: a follower receives the leader's whole prefix (the consistency check is
   assumed), and messages are delivered instantly unless the partition blocks them. */
#define N 5
#define MAXLOG 8
#define MAJORITY (N / 2 + 1)

static int term_of[N][MAXLOG + 1];   /* term of each log entry, 1-based index */
static int len[N], cur_term[N], voted_for[N], is_leader[N], side[N], commit[N];
static int match_idx[N][N];          /* leader's view: highest index known replicated on j */
static int discarded = 0;

static int up_to_date(int cand, int voter) {           /* Raft's election restriction */
    int ct = len[cand] ? term_of[cand][len[cand]] : 0;
    int vt = len[voter] ? term_of[voter][len[voter]] : 0;
    return ct > vt || (ct == vt && len[cand] >= len[voter]);
}

static void see_term(int node, int t) {                 /* a higher term demotes a leader */
    if (t > cur_term[node]) { cur_term[node] = t; voted_for[node] = -1; is_leader[node] = 0; }
}

static void advance_commit(int l) {
    for (int n = len[l]; n > commit[l]; n--) {
        if (term_of[l][n] != cur_term[l]) continue;     /* count only current-term entries */
        int count = 0;
        for (int j = 0; j < N; j++) count += (j == l ? len[l] : match_idx[l][j]) >= n;
        if (count >= MAJORITY) { commit[l] = n; break; }
    }
}

static void append(int l, int k) {
    for (int i = 0; i < k; i++) { len[l]++; term_of[l][len[l]] = cur_term[l]; }
}

static int replicate(int l, int f, int upto) {
    if (side[l] != side[f]) return 0;                   /* blocked by the partition */
    see_term(f, cur_term[l]);
    for (int i = 1; i <= upto; i++) {
        if (i <= len[f] && term_of[f][i] != term_of[l][i]) { discarded += len[f] - i + 1; len[f] = i - 1; }
        if (i > len[f]) { len[f] = i; term_of[f][i] = term_of[l][i]; }
    }
    if (commit[f] < commit[l]) commit[f] = commit[l] < upto ? commit[l] : upto;
    match_idx[l][f] = upto;
    advance_commit(l);
    if (commit[f] < commit[l]) commit[f] = commit[l] < upto ? commit[l] : upto;
    return 1;
}

static int elect(int c) {
    cur_term[c]++; voted_for[c] = c; is_leader[c] = 0;
    int votes = 1;
    for (int v = 0; v < N; v++) {
        if (v == c || side[v] != side[c]) continue;
        see_term(v, cur_term[c]);
        if (voted_for[v] == -1 && up_to_date(c, v)) { voted_for[v] = c; votes++; }
    }
    if (votes >= MAJORITY) {
        is_leader[c] = 1;
        for (int j = 0; j < N; j++) match_idx[c][j] = 0;
    }
    return votes;
}

static void show(int step, const char *what) {
    printf("Step %2d %-34s", step, what);
    for (int s = 0; s < N; s++) if (is_leader[s]) printf(" leader S%d term %d, commit %d;", s, cur_term[s], commit[s]);
    putchar('\n');
}

/* Scripted actions. Each one prints a step label built from its arguments and the state. */
static int step = 0;

static void act_append(int l, int k) {
    char what[96];
    append(l, k);
    if (k == 1) snprintf(what, sizeof what, "S%d appends entry %d", l, len[l]);
    else snprintf(what, sizeof what, "S%d appends entries %d-%d", l, len[l] - k + 1, len[l]);
    show(++step, what);
}

static int act_replicate(int l, int f, int upto) {
    char what[96];
    int old_term = cur_term[f];
    int ok = replicate(l, f, upto);
    if (!ok) snprintf(what, sizeof what, "S%d -> S%d (blocked)", l, f);
    else if (cur_term[f] > old_term) snprintf(what, sizeof what, "S%d learns term %d, stores up to %d", f, cur_term[f], upto);
    else snprintf(what, sizeof what, "S%d stores up to %d", f, upto);
    show(++step, what);
    return ok;
}

static int act_elect(int c) {
    char what[96];
    int votes = elect(c);
    snprintf(what, sizeof what, "S%d times out, asks for votes", c);
    show(++step, what);
    return votes;
}

static void act_partition(unsigned mask) {               /* bit s set: server s on side 1 */
    char what[96];
    size_t n = 0;
    for (int s = 0; s < N; s++) side[s] = (int)((mask >> s) & 1u);
    if (mask == 0) { show(++step, "partition heals"); return; }
    n += (size_t)snprintf(what + n, sizeof what - n, "partition {");
    for (int g = 0; g < 2; g++) {
        int first = 1;
        if (g == 1) n += (size_t)snprintf(what + n, sizeof what - n, "} | {");
        for (int s = 0; s < N; s++)
            if (side[s] == g) { n += (size_t)snprintf(what + n, sizeof what - n, "%sS%d", first ? "" : ",", s); first = 0; }
    }
    snprintf(what + n, sizeof what - n, "}");
    show(++step, what);
}

static int cmp64(const void *a, const void *b) {
    int64_t x = *(const int64_t *)a, y = *(const int64_t *)b;
    return (x > y) - (x < y);
}

/* ---- Part 2 helpers: integer microseconds, LCG draws ---- */
static uint64_t lcg = 20201001u;
static int64_t uniform(int64_t lo, int64_t hi) {        /* integer in [lo, hi) */
    lcg = lcg * 6364136223846793005u + 1442695040888963407u;
    return lo + (int64_t)((lcg >> 33) % (uint64_t)(hi - lo));
}

static int64_t failover(int64_t hb, int64_t lo, int64_t hi, int64_t rtt, int *rounds) {
    int64_t crash = uniform(0, hb);                     /* crash after the last heartbeat at 0 */
    int64_t start = 0;                                  /* followers' timers started here */
    *rounds = 0;
    for (int r = 0; r < 20; r++) {
        int64_t first = INT64_MAX, second = INT64_MAX;
        for (int k = 0; k < N - 1; k++) {
            int64_t t = start + uniform(lo, hi);
            if (t < first) { second = first; first = t; } else if (t < second) second = t;
        }
        (*rounds)++;
        if (second - first >= rtt / 2) return first + rtt - crash;   /* uncontested: one round trip */
        start = first;                                  /* contested: every candidate restarts */
    }
    return -1;
}

int main(void) {
    for (int s = 0; s < N; s++) { cur_term[s] = 1; voted_for[s] = 0; }
    is_leader[0] = 1;
    const unsigned cut = (1u << 2) | (1u << 3) | (1u << 4);    /* S2, S3, S4 split off */

    puts("Part 1: five servers S0..S4, S0 leads term 1");
    act_append(0, 3);
    act_replicate(0, 1, 2);
    act_replicate(0, 2, 3);
    act_replicate(0, 3, 3);
    act_partition(cut);
    act_append(0, 2);
    act_replicate(0, 1, 5);
    int sent = act_replicate(0, 2, 5);
    printf("Message from S0 to S2 delivered: %d\n", sent);
    printf("Entries on S0 not committed: %d\n", len[0] - commit[0]);
    int v4 = act_elect(4);
    printf("Votes for S4 (empty log): %d\n", v4);
    int v2 = act_elect(2);
    printf("Votes for S2: %d\n", v2);
    act_append(2, 1);
    act_replicate(2, 3, 4);
    act_replicate(2, 4, 4);
    int leaders = 0;
    for (int s = 0; s < N; s++) leaders += is_leader[s];
    printf("Servers that believe they lead: %d\n", leaders);
    act_partition(0);
    act_replicate(2, 0, 4);
    act_replicate(2, 1, 4);
    printf("Uncommitted entries discarded: %d\n", discarded);
    uint64_t h = 14695981039346656037u;
    int same = 1;
    for (int s = 0; s < N; s++) {
        same &= len[s] == len[2];
        for (int i = 1; i <= len[s]; i++) {
            same &= term_of[s][i] == term_of[2][i];
            h = (h ^ (uint64_t)(s * 16 + i * 4 + term_of[s][i])) * 1099511628211u;
        }
    }
    printf("All five logs identical: %d\n", same);
    printf("Final log terms on S0: %d %d %d %d\n", term_of[0][1], term_of[0][2], term_of[0][3], term_of[0][4]);
    printf("Log hash: %" PRIu64 "\n", h);

    puts("\nPart 2: crash of the leader, 10,000 trials, times in microseconds");
    const int64_t hb = 50000, rtt = 5000;                       /* illustrative assumptions */
    const int64_t t_lo = 150000, t_hi = 300000, t_fixed_us = 200000;
    static int64_t t_rand[10000];
    int contested = 0, extra_rounds = 0, failed = 0;
    for (int i = 0; i < 10000; i++) {
        int r;
        t_rand[i] = failover(hb, t_lo, t_hi, rtt, &r);
        contested += r > 1;
        extra_rounds += r - 1;
        failed += t_rand[i] < 0;
    }
    int64_t sum = 0, lo = INT64_MAX, hi = 0;
    for (int i = 0; i < 10000; i++) {
        sum += t_rand[i];
        if (t_rand[i] < lo) lo = t_rand[i];
        if (t_rand[i] > hi) hi = t_rand[i];
    }
    qsort(t_rand, 10000, sizeof t_rand[0], cmp64);      /* nearest rank: p50 is the 5,000th */
    printf("Randomized timeout: elections contested: %d\n", contested);
    printf("Randomized timeout: extra election rounds: %d\n", extra_rounds);
    printf("Randomized timeout: failovers that never converged: %d\n", failed);
    printf("Randomized timeout: min failover, microseconds: %" PRId64 "\n", lo);
    printf("Randomized timeout: mean failover, microseconds: %" PRId64 "\n", sum / 10000);
    printf("Randomized timeout: p50 failover, microseconds: %" PRId64 "\n", t_rand[4999]);
    printf("Randomized timeout: p99 failover, microseconds: %" PRId64 "\n", t_rand[9899]);
    printf("Randomized timeout: max failover, microseconds: %" PRId64 "\n", hi);
    int r_fixed;
    int64_t t_fixed = failover(hb, t_fixed_us, t_fixed_us + 1, rtt, &r_fixed);
    printf("Fixed %" PRId64 " ms timeout: rounds without a winner: %d\n", t_fixed_us / 1000, r_fixed);
    printf("Fixed %" PRId64 " ms timeout: converged: %d\n", t_fixed_us / 1000, t_fixed >= 0);
    printf("Shortest timeout over round trip: %" PRId64 "\n", t_lo / rtt);

    puts("\nPart 3: quorum arithmetic");
    for (int n = 3; n <= 7; n += 2)
        printf("Servers %d: majority %d, crash failures tolerated: %d\n", n, n / 2 + 1, (n - 1) / 2);

    /* When the model fails: the round trip spikes from 5 ms to 50 ms. 10,000 crashes are rerun
       from the same seed under the same contest rule; runs that never converge are counted and
       left out of the times. */
    puts("\nPart 4: 10,000 crashes from the same seed, 50 ms round trip");
    const int64_t rtt_slow = 50000;
    static int64_t t_slow[10000];
    lcg = 20201001u;
    int s_contested = 0, s_extra = 0, s_failed = 0, n_ok = 0;
    int64_t s_sum = 0;
    for (int i = 0; i < 10000; i++) {
        int r;
        int64_t t = failover(hb, t_lo, t_hi, rtt_slow, &r);
        s_contested += r > 1;
        s_extra += r - 1;
        if (t < 0) { s_failed++; continue; }
        t_slow[n_ok++] = t;
        s_sum += t;
    }
    qsort(t_slow, (size_t)n_ok, sizeof t_slow[0], cmp64);
    printf("Round trip 50 ms: elections contested: %d\n", s_contested);
    printf("Round trip 50 ms: extra election rounds: %d\n", s_extra);
    printf("Round trip 50 ms: failovers that never converged: %d\n", s_failed);
    if (n_ok > 0) {                                     /* nearest rank over converged runs */
        printf("Round trip 50 ms: mean failover, microseconds: %" PRId64 "\n", s_sum / n_ok);
        printf("Round trip 50 ms: p50 failover, microseconds: %" PRId64 "\n", t_slow[(n_ok + 1) / 2 - 1]);
        printf("Round trip 50 ms: p99 failover, microseconds: %" PRId64 "\n", t_slow[(99 * n_ok + 99) / 100 - 1]);
        printf("Round trip 50 ms: max failover, microseconds: %" PRId64 "\n", t_slow[n_ok - 1]);
    }
    printf("Round trip 50 ms: shortest timeout over round trip: %" PRId64 "\n", t_lo / rtt_slow);
    return 0;
}""",
        "expected": r"""Part 1: five servers S0..S4, S0 leads term 1
Step  1 S0 appends entries 1-3             leader S0 term 1, commit 0;
Step  2 S1 stores up to 2                  leader S0 term 1, commit 0;
Step  3 S2 stores up to 3                  leader S0 term 1, commit 2;
Step  4 S3 stores up to 3                  leader S0 term 1, commit 3;
Step  5 partition {S0,S1} | {S2,S3,S4}     leader S0 term 1, commit 3;
Step  6 S0 appends entries 4-5             leader S0 term 1, commit 3;
Step  7 S1 stores up to 5                  leader S0 term 1, commit 3;
Step  8 S0 -> S2 (blocked)                 leader S0 term 1, commit 3;
Message from S0 to S2 delivered: 0
Entries on S0 not committed: 2
Step  9 S4 times out, asks for votes       leader S0 term 1, commit 3;
Votes for S4 (empty log): 1
Step 10 S2 times out, asks for votes       leader S0 term 1, commit 3; leader S2 term 3, commit 2;
Votes for S2: 3
Step 11 S2 appends entry 4                 leader S0 term 1, commit 3; leader S2 term 3, commit 2;
Step 12 S3 stores up to 4                  leader S0 term 1, commit 3; leader S2 term 3, commit 2;
Step 13 S4 stores up to 4                  leader S0 term 1, commit 3; leader S2 term 3, commit 4;
Servers that believe they lead: 2
Step 14 partition heals                    leader S0 term 1, commit 3; leader S2 term 3, commit 4;
Step 15 S0 learns term 3, stores up to 4   leader S2 term 3, commit 4;
Step 16 S1 learns term 3, stores up to 4   leader S2 term 3, commit 4;
Uncommitted entries discarded: 4
All five logs identical: 1
Final log terms on S0: 1 1 1 3
Log hash: 10243048875635349619

Part 2: crash of the leader, 10,000 trials, times in microseconds
Randomized timeout: elections contested: 616
Randomized timeout: extra election rounds: 679
Randomized timeout: failovers that never converged: 0
Randomized timeout: min failover, microseconds: 105799
Randomized timeout: mean failover, microseconds: 172510
Randomized timeout: p50 failover, microseconds: 158404
Randomized timeout: p99 failover, microseconds: 406523
Randomized timeout: max failover, microseconds: 1022674
Fixed 200 ms timeout: rounds without a winner: 20
Fixed 200 ms timeout: converged: 0
Shortest timeout over round trip: 30

Part 3: quorum arithmetic
Servers 3: majority 2, crash failures tolerated: 1
Servers 5: majority 3, crash failures tolerated: 2
Servers 7: majority 4, crash failures tolerated: 3

Part 4: 10,000 crashes from the same seed, 50 ms round trip
Round trip 50 ms: elections contested: 5066
Round trip 50 ms: extra election rounds: 10622
Round trip 50 ms: failovers that never converged: 0
Round trip 50 ms: mean failover, microseconds: 396100
Round trip 50 ms: p50 failover, microseconds: 325212
Round trip 50 ms: p99 failover, microseconds: 1380451
Round trip 50 ms: max failover, microseconds: 3089227
Round trip 50 ms: shortest timeout over round trip: 3""",
        "task": 'Make two changes. In Part 1, move S1 to the majority side of the partition: set cut = (1u << 1) | (1u << 2) | (1u << 3) | (1u << 4). The step labels and the healing step follow from it. In Part 2, narrow the randomized timeout window to 150-200 ms: set t_hi = 200000. Rerun and report the votes for S2, the commit index after step 13, the uncommitted entries discarded, the final log hash, and the contested elections, extra rounds, p50, p99 and maximum failover time. Explain what the narrower window changes.',
        "solution": "Part 1: S0 is now alone, so step 7's message to S1 is blocked as well, and S1 keeps entries 1 and 2 only. S0 still holds 2 uncommitted entries. S4 again gets only its own vote, 1. S2 now receives 4 votes, from itself, S1, S3 and S4; S1's log ends in term 1 at index 2, shorter than S2's, so S1 grants its vote. After step 13, S2's commit index is 4 as before. On healing only S0 has entries to discard, so 2 uncommitted entries are discarded instead of 4. The logs end identical with the same terms 1, 1, 1 and 3, and the same hash, 10243048875635349619. Part 2: with timeouts drawn from 150-200 ms, 1,790 elections are contested instead of 616, needing 2,207 extra rounds instead of 679. The median failover falls to 145,361 µs from 158,404, because the first timeout is drawn from a narrower window near 150 ms. The p99 rises to 484,574 µs from 406,523 and the maximum to 1,110,683 µs from 1,022,674, because contested elections need extra rounds. A narrower window buys a faster typical failover at the cost of more split votes and a heavier tail.",
        "questions": [
            ('A replicated order-state service is to keep committing through crash failures and network partitions, using majority quorums. It runs on 6 servers. How many crashed servers can it tolerate, and how large is a quorum?', '2 crashed servers; a quorum is 4 of the 6', '3 crashed servers; a quorum is 3 of the 6', '5 crashed servers; any surviving server suffices', "A majority of 6 is 4, so the service continues while 4 servers are up: 2 crashes. With quorums of 3, a partition into two groups of 3 would let both sides decide, which is split brain. Any surviving server suffices only for Schneider's fail-stop output rule, which assumes failures are detected; a partition is not detectable that way."),
            ("Leader S0 (term 1) holds entries 1 to 5 and S1 holds 1 to 5. S2 and S3 hold 1 to 3, and S4 holds nothing. S0 and S1 are cut off from S2, S3 and S4. Under Raft's rules, which of S0's entries are committed?", 'Entries 1 to 3; entries 4 and 5 cannot commit', 'Entries 1 to 5, since the leader and S1 hold them', 'None, since S0 can no longer reach a majority', 'Entries 1 to 3 are each stored on S0, S1, S2 and S3, four of the five servers, so they were committed before the partition and stay committed. Entries 4 and 5 are on only 2 of 5 servers. Losing the majority stops new commits but does not undo old ones.'),
            ("A team runs Raft with heartbeats every 50 ms and election timeouts drawn from 150-300 ms. Its broadcast time, a round of messages to every server including the write to stable storage, is 40 ms. Which part of Raft's timing requirement is at risk?", 'broadcastTime ≪ electionTimeout: 40 ms is too close to 150 ms', 'electionTimeout ≪ MTBF: a 300 ms timeout is too close to MTBF', 'The randomization: a window of 150 ms is too wide for elections', 'The Raft paper asks for the broadcast time to be an order of magnitude below the election timeout, so that heartbeats arrive reliably and split votes stay unlikely; 40 ms against a 150 ms minimum is under four times. The paper puts typical server MTBFs at several months or more, far above 300 ms. A wider window spreads the timeouts and reduces contested elections; in the worksheet, narrowing it raised them.'),
            ("According to TSE's report on the arrowhead failure of 1 October 2020, what did its switchover testing before the incident leave unchecked?", 'Whether the switch worked for a memory module failure under the setting in use', "Whether Device 2 shared the memory defect found in Device 1's production lot", 'Whether operations could continue normally once a switchover had happened', 'TSE tested switchover with a mock network failure, focused on business continuity, while the product, at the NAS setting in use, did not switch automatically on a memory module failure. The report states that the defect was not common to the production lot. Continuity after a switchover is what the testing did check; the gap was that the tested failure was not the one that occurred.'),
        ],
        "references": [
            ('Schneider 1990 · Implementing fault-tolerant services using the state machine approach: a tutorial', 'https://doi.org/10.1145/98163.98167'),
            ('Ongaro & Ousterhout 2014 · In search of an understandable consensus algorithm (Raft)', 'https://raft.github.io/raft.pdf'),
            ('Japan Exchange Group · The failure of the equity trading system on October 1, 2020', 'https://www.jpx.co.jp/english/corporate/news/news-releases/0060/20201019-01.html'),
        ],
        "terms": [
            ('Quorum', 'A set of servers large enough that any two such sets overlap; with majority quorums, at least a majority of n servers.'),
            ('Split brain', 'Two parts of a replicated system that each act as the primary, for example after a partition, so that both accept conflicting decisions.'),
            ('Election timeout', 'In Raft, the time a follower waits without hearing from a leader before it starts an election; randomized so that one server usually times out first.'),
        ],
    },
    {
        "id": '35.8',
        "part": 2,
        "title": 'Deterministic replay and event sourcing: journals, snapshots and checksums',
        "objective": 'Rebuild trading state from a journal by full replay and by snapshot plus replay and prove the two agree, detect corrupt and torn journal records, evolve the event schema without rewriting history, and find the hidden inputs, such as clock reads, that make a replay diverge.',
        "principle": r"""Lesson 9.22 asked replay to apply each accepted event exactly once under a declared ordering rule, and Lesson 35.2 compared a replayed state hash with the original. Lesson 35.7 replicated a log across servers. This lesson treats that log as the source of truth: everything else in the core can be rebuilt from it, provided the rebuild is deterministic.

**Event sourcing.** Fowler (2005) states the pattern as capturing all changes to an application state as a sequence of events, stored in the order they were applied. He lists what an event log makes possible:
- **Complete Rebuild:** discard the application state and rebuild it by re-running the events on an empty application.
- **Temporal Query:** determine the state at any point in time.
- **Event Replay:** if a past event was wrong, compute the consequences by reversing it and the later events, then replaying the corrected event and the later ones.

A system can start the day from an overnight snapshot and keep the current state in memory. Fowler marks the article as a draft that he is not updating.

**LMAX.** In Fowler's 2011 description of LMAX, the current state of the business logic processor is entirely derivable from its input events. The input disruptor journals every input message to a durable store, and LMAX takes a snapshot every night during periods of low activity. Fowler reports that a full restart, including loading a recent snapshot and replaying a day's journals, takes less than a minute, and that when something unexpected happens, the team copies the sequence of events to a development environment and replays it there.

**What makes a replay deterministic.** Replay reproduces the state only if every input to the logic is in the journal.
- **Time.** Fowler calls the data returned by an external query a problem because it affects the result of handling an event; to rebuild state, every response must be remembered. A clock read is such a query. The sequencer stamps each event's time once, and the logic reads that field, never the clock.
- **Randomness.** A seeded generator, with the seed journaled, as in Lesson 9.15.
- **Iteration order.** Fixed by key, never by hash-table layout or thread completion.
- **Floating point.** Lesson 35.5 showed one sum changing with compiler options. The same binary and options are needed on replay; integer state avoids the question.
- **External systems.** Fowler wraps them in gateways that can be disabled during replay, so that a rebuild does not resend orders.

**Journal format.** Each record here is fixed-size and big-endian: a schema version, an event type, a sequence number, the fields, the event time, and a CRC-32 over the preceding bytes. Recovery reads the longest prefix of whole records with good checksums. A *torn write*, an append interrupted by a crash or power loss, leaves an incomplete last record; a corrupted byte fails its CRC. Recovery must stop at the first bad record, not skip it, because every later state depends on it. A CRC detects accidental damage only; it is not a defence against deliberate tampering.

**Snapshots.** A snapshot holds the state, the sequence number of the last event applied, and its own checksum. Restarting loads it and replays from the next sequence number. The test is that snapshot plus replay produces the same state hash as a complete rebuild.

**Schema versions.** Events are facts and are never rewritten. When their format changes, the version byte says how to read each record, and the reader converts old versions to the current form as it loads them, a step commonly called upcasting in event-sourcing practice. Here, records 1 to 5 were written in version 1 with prices in cents; version 2 uses ticks of 0.0001, so the reader multiplies version 1 prices by 100.

**Evidence.** Synthetic: the 20 events form a fictional journal, and the rebuild, corruption, upcasting and clock results are computed exactly from it. LMAX's restart time is Fowler's report, a historical observation, and the crash-test counts in the workflow come from runs on one test machine.""",
        "case": r"""Cedar's journal holds 20 events, fills and mark prices for three instruments, in 27-byte records: 540 bytes in all, with a CRC-32 over the whole file of 2223497622. Prices are in ticks of 0.0001, cash in lot-ticks, and times in nanoseconds since midnight.

**Step 1: rebuild two ways.** A complete rebuild applies all 20 events, upcasting the 5 version-1 records on the way, and gives the state hash 267778917146487853. A snapshot taken after event 10, plus a replay of events 11 to 20, gives the same hash, 267778917146487853. The final positions are 100, 100 and 0 lots, cash is −150,460,000 lot-ticks, and late-fill fees are 10,000 ticks: only the fill at 16:00:00 exactly, event 20, falls at or after the cutoff.

**Step 2: a temporal query.** Replaying events 1 to 15 answers a question about the past: as of event 15, the position in instrument 0 was 0 lots.

**Step 3: corruption.** Flipping one bit of record 13's quantity makes its CRC fail: recovery reports record 13 as the first bad record and applies only 12. Cutting the last 11 bytes, as a crash during the final append would, leaves record 20 incomplete: 19 records are recovered.

**Step 4: a hidden input.** A second version of the fee handler reads a clock instead of the event's time. Live, the handler runs after a 1.5-second queue, so its clock reads 1.5 s later than each event's time, and it charges fees on events 19 and 20: 15,000 ticks. A replay at 20:00 reads 20:00 on every fill and charges all 13 fills: 135,000 ticks. The two runs' hashes differ, so the replay can neither reproduce nor audit the live run. The handler that reads the journaled time charges 10,000 ticks on every run, and its replay equals the first run.""",
        "workflow": r"""**Crash a journal writer on your machine.** The recipe below starts a writer process that appends framed records, each with a length, a body and a CRC-32, and calls `fsync` after each one. It writes each record in two system calls, so that a kill between them leaves a torn record, as power loss can. The parent kills the writer at a random moment, recovers the longest valid prefix, checks that its sequence numbers are contiguous from 1, and cuts the torn tail:

```python
# crashjournal.py: python3 crashjournal.py   (standard library only; macOS or Linux)
import os
import random
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zlib

WRITER = r'''
import os, struct, sys, zlib
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
seq = 0
while True:
    seq += 1
    body = struct.pack(">IqI", seq, 100 * seq, 1012500 + seq)        # seq, qty, price
    rec = struct.pack(">H", len(body)) + body + struct.pack(">I", zlib.crc32(body))
    os.write(fd, rec[:7])                 # two system calls per record, so a kill
    os.write(fd, rec[7:])                 # between them leaves a torn record
    os.fsync(fd)
'''


def recover(path):
    # The longest prefix of whole records with good CRCs: (sequence numbers, valid bytes, file size).
    data = open(path, "rb").read()
    off, seqs = 0, []
    while off + 2 <= len(data):
        n = struct.unpack(">H", data[off:off + 2])[0]
        end = off + 2 + n + 4
        if end > len(data):
            break                                             # torn tail
        body = data[off + 2:off + 2 + n]
        if zlib.crc32(body) != struct.unpack(">I", data[off + 2 + n:end])[0]:
            break                                             # corrupt record
        seqs.append(struct.unpack(">IqI", body)[0])
        off = end
    return seqs, off, len(data)


torn = 0
for trial in range(20):
    path = os.path.join(tempfile.mkdtemp(), "journal.bin")
    writer = subprocess.Popen([sys.executable, "-c", WRITER, path])
    time.sleep(0.2 + random.random() * 0.2)
    writer.send_signal(signal.SIGKILL)
    writer.wait()
    seqs, valid, size = recover(path)
    assert seqs == list(range(1, len(seqs) + 1)), "gap or reorder in recovered prefix"
    torn += size > valid
    with open(path, "r+b") as f:                              # cut the torn tail before reuse
        f.truncate(valid)
print(f"20 crashes: every recovered prefix contiguous; torn tails found and cut: {torn}")
```

With Python 3.14.4 on macOS, three runs of 20 crashes each found every recovered prefix contiguous and cut 2, 3 and 3 torn tails. A kill only interrupts the process; what survives a power failure also depends on the storage stack. On macOS, `man 2 fsync` warns that `fsync` moves the data to the drive, which may write it later and out of order, and points applications that need their writes on permanent storage in order to the `F_FULLFSYNC` fcntl (`fcntl.F_FULLFSYNC` in Python). This test cannot show either.

**Diagnostics.**
- After every deployment, rebuild yesterday's state from its journal and compare the hash with the hash recorded at the close.
- Check snapshot plus replay against a complete rebuild on a schedule, not only once.
- Search the event logic for clock reads, unseeded randomness, unordered iteration, network calls and floating-point reductions.
- Count records upcast per version, and keep a test journal containing every version ever written.

**Failure modes.**
- A snapshot that does not record the last applied sequence number, so an event is applied twice or skipped on restart.
- Skipping a bad record and continuing, which builds a state that never existed.
- Rewriting old records into a new schema, which destroys the original evidence along with their checksums.
- A replay that sends orders because its gateways were left enabled.

**When the model fails.** Recovery by longest valid prefix assumes that every acknowledged event reached the disk. Suppose the writer acknowledges each event when `write` returns and calls `fsync` only every few records, and power fails after events 19 and 20 were acknowledged but before an `fsync` covered them, leaving the 18 records that the last `fsync` made durable. Recovery finds no bad record and no torn tail, and returns 18 records whose CRCs all pass. The rebuilt state is clean and wrong: positions of 0, 100 and 200 lots instead of 100, 100 and 0, no late-fill fee instead of 10,000 ticks, and a hash that differs from the full rebuild. Two acknowledged events are simply gone. A CRC checks that what is on disk is undamaged; it says nothing about records that never reached the disk. The diagnostic is to compare the last recovered sequence number, 18, with the highest sequence number acknowledged downstream or confirmed by the venue, 20. The fix is to acknowledge an event only after an `fsync` that covers it, with `F_FULLFSYNC` on macOS, as the manual page cited above advises for writes that must reach permanent storage.

**What to report.** State the journal format and checksum, the snapshot schedule and contents, the replay-versus-rebuild hash checks and their dates, every input that is journaled rather than read, and the schema versions with their upcasters.""",
        "formula": 'S_n=f(S_{n-1},e_n),\\quad S_n=f(\\cdots f(f(S_0,e_1),e_2)\\cdots,e_n);\\qquad \\text{snapshot at }k:\\ S_n=f(\\cdots f(S_k,e_{k+1})\\cdots,e_n);\\qquad \\text{record valid}\\iff \\mathrm{CRC}(\\text{bytes})=\\text{stored CRC}',
        "language": 'c',
        "code": r"""/* Cedar Capital journal: 20 events in a binary journal with a CRC-32 per record, replayed
   in full and from a snapshot, checked for corruption, and replayed with two handlers:
   one that reads a clock and one that reads the event's journaled time. */
#define NEV 20
#define REC 27                       /* bytes per record, CRC included */
#define NINS 3

enum { FILL = 1, MARK = 2 };
struct event { uint8_t ver, type; uint32_t seq; uint8_t ins; int32_t qty; uint32_t px; uint64_t t_ns; };
struct state { int64_t pos[NINS], cash, mark[NINS], fees; uint32_t last_seq, applied; };

static uint8_t journal[NEV * REC];

static uint32_t crc32(const uint8_t *p, size_t n) {          /* reflected, polynomial 0xEDB88320 */
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) {
        c ^= p[i];
        for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}
static void put(uint8_t *p, uint64_t v, int n) { for (int i = n - 1; i >= 0; i--) { p[i] = (uint8_t)(v & 0xffu); v >>= 8; } }
static uint64_t get(const uint8_t *p, int n) { uint64_t v = 0; for (int i = 0; i < n; i++) v = (v << 8) | p[i]; return v; }

static void encode(uint8_t *r, const struct event *e) {
    r[0] = e->ver; r[1] = e->type; put(r + 2, e->seq, 4); r[6] = e->ins;
    put(r + 7, (uint32_t)e->qty, 4); put(r + 11, e->px, 4); put(r + 15, e->t_ns, 8);
    put(r + 23, crc32(r, 23), 4);
}
/* Decode and upcast: schema v1 stored prices in cents, v2 in ticks of 0.0001. */
static int decode(const uint8_t *r, struct event *e, int *upcast) {
    if ((uint32_t)get(r + 23, 4) != crc32(r, 23)) return 0;
    e->ver = r[0]; e->type = r[1]; e->seq = (uint32_t)get(r + 2, 4); e->ins = r[6];
    e->qty = (int32_t)(uint32_t)get(r + 7, 4); e->px = (uint32_t)get(r + 11, 4); e->t_ns = get(r + 15, 8);
    if (e->ver == 1) { e->px *= 100; e->ver = 2; (*upcast)++; }
    return 1;
}

static uint64_t wall_ns;             /* a clock the handler should not read */
static int clock_mode;               /* 0: journaled event time; 1: live clock; 2: replay clock */
static const uint64_t CUTOFF = 57600000000000u;                /* 16:00:00 in ns since midnight */

static void apply(struct state *s, const struct event *e) {
    if (e->type == FILL) {
        s->pos[e->ins] += e->qty;
        s->cash -= (int64_t)e->qty * (int64_t)e->px;
        uint64_t now = clock_mode == 0 ? e->t_ns                       /* deterministic */
                     : clock_mode == 1 ? e->t_ns + 1500000000u         /* live: 1.5 s queue lag */
                     : (wall_ns += 1000000u);                          /* replay at night */
        if (now >= CUTOFF) s->fees += 50 * (e->qty < 0 ? -(int64_t)e->qty : e->qty);  /* late-fill fee */
    } else {
        s->mark[e->ins] = e->px;
    }
    s->last_seq = e->seq;
    s->applied++;
}

static uint64_t hash_state(const struct state *s) {
    int64_t f[3 * NINS + 4];
    int k = 0;
    for (int i = 0; i < NINS; i++) f[k++] = s->pos[i];
    for (int i = 0; i < NINS; i++) f[k++] = s->mark[i];
    f[k++] = s->cash; f[k++] = s->fees; f[k++] = s->last_seq; f[k++] = s->applied;
    uint64_t h = 14695981039346656037u;
    for (int i = 0; i < k; i++)
        for (int b = 0; b < 8; b++) { h ^= ((uint64_t)f[i] >> (8 * b)) & 0xffu; h *= 1099511628211u; }
    return h;
}

/* Replay records [from, to) onto s; stop at the first bad record. Returns records applied. */
static int replay(struct state *s, const uint8_t *j, size_t bytes, int from, int to, int *upcast, int *bad) {
    int n = 0;
    *bad = 0;
    for (int i = from; i < to; i++) {
        struct event e;
        if ((size_t)(i + 1) * REC > bytes) { *bad = i + 1; break; }        /* torn tail */
        if (!decode(j + (size_t)i * REC, &e, upcast)) { *bad = i + 1; break; }
        apply(s, &e);
        n++;
    }
    return n;
}

int main(void) {
    /* instrument, signed lots, price (v1: cents; v2: ticks), time in seconds since midnight */
    const int32_t ev[NEV][5] = {
        {MARK, 0, 0, 10125, 34200}, {MARK, 1, 0, 5010, 34201}, {MARK, 2, 0, 20000, 34202},
        {FILL, 0, 300, 10120, 34260}, {FILL, 1, -200, 5012, 34300},
        {FILL, 2, 100, 2000150, 36000}, {MARK, 0, 0, 1013000, 36001}, {FILL, 0, -100, 1013500, 39600},
        {FILL, 1, 500, 500800, 43200}, {MARK, 1, 0, 501000, 43201}, {FILL, 2, -50, 2001000, 50400},
        {FILL, 0, 200, 1012800, 54000}, {MARK, 2, 0, 2000500, 54001}, {FILL, 1, -300, 501200, 55800},
        {FILL, 0, -400, 1013900, 57000}, {MARK, 0, 0, 1014000, 57001}, {FILL, 2, 150, 2000700, 57300},
        {FILL, 1, 100, 501100, 57540}, {FILL, 0, 100, 1014100, 57599}, {FILL, 2, -200, 2000900, 57600},
    };
    for (int i = 0; i < NEV; i++) {
        struct event e = { (uint8_t)(i < 5 ? 1 : 2), (uint8_t)ev[i][0], (uint32_t)(i + 1), (uint8_t)ev[i][1],
                           ev[i][2], (uint32_t)ev[i][3], (uint64_t)ev[i][4] * 1000000000u };
        encode(journal + (size_t)i * REC, &e);
    }
    printf("Journal bytes: %zu\n", sizeof journal);
    printf("CRC-32 of the whole journal: %" PRIu32 "\n", crc32(journal, sizeof journal));

    /* 1. Complete rebuild against snapshot plus replay. */
    struct state full = {0}, snap, resumed;
    int up = 0, bad;
    replay(&full, journal, sizeof journal, 0, NEV, &up, &bad);
    printf("\nRecords upcast from schema v1: %d\n", up);
    printf("Full replay: events applied: %" PRIu32 "\n", full.applied);
    printf("Full replay: state hash: %" PRIu64 "\n", hash_state(&full));
    struct state tmp = {0};
    replay(&tmp, journal, sizeof journal, 0, 10, &up, &bad);
    snap = tmp;                                               /* snapshot after event 10 */
    printf("Snapshot after event: %" PRIu32 "\n", snap.last_seq);
    resumed = snap;
    replay(&resumed, journal, sizeof journal, 10, NEV, &up, &bad);
    printf("Snapshot plus replay: state hash: %" PRIu64 "\n", hash_state(&resumed));
    printf("Hashes equal: %d\n", hash_state(&full) == hash_state(&resumed));
    printf("Positions: %" PRId64 " %" PRId64 " %" PRId64 "\n", full.pos[0], full.pos[1], full.pos[2]);
    printf("Cash (lot-ticks): %" PRId64 "\n", full.cash);
    printf("Late-fill fees (ticks): %" PRId64 "\n", full.fees);

    /* 2. Temporal query: the state as of event 15. */
    struct state at15 = {0};
    replay(&at15, journal, sizeof journal, 0, 15, &up, &bad);
    printf("\nAs of event 15, position in instrument 0: %" PRId64 "\n", at15.pos[0]);

    /* 3. Corruption: flip one bit in record 13, then cut the last record short. */
    uint8_t copy[NEV * REC];
    memcpy(copy, journal, sizeof copy);
    copy[12 * REC + 9] ^= 0x04;                               /* one bit of record 13's quantity */
    struct state c1 = {0};
    int got = replay(&c1, copy, sizeof copy, 0, NEV, &up, &bad);
    printf("\nBit flip: first bad record: %d\n", bad);
    printf("Bit flip: records recovered: %d\n", got);
    struct state c2 = {0};
    got = replay(&c2, journal, sizeof journal - 11, 0, NEV, &up, &bad);
    printf("Torn write: first bad record: %d\n", bad);
    printf("Torn write: records recovered: %d\n", got);

    /* 4. A handler that reads a clock: the live run and a later replay disagree. */
    struct state live = {0}, later = {0}, again = {0};
    clock_mode = 1;
    replay(&live, journal, sizeof journal, 0, NEV, &up, &bad);
    clock_mode = 2;
    wall_ns = 72000000000000u;                                 /* replay starts at 20:00:00 */
    replay(&later, journal, sizeof journal, 0, NEV, &up, &bad);
    clock_mode = 0;
    replay(&again, journal, sizeof journal, 0, NEV, &up, &bad);
    printf("\nClock-reading handler, live run: fees (ticks): %" PRId64 "\n", live.fees);
    printf("Clock-reading handler, replay: fees (ticks): %" PRId64 "\n", later.fees);
    printf("Clock-reading handler: live and replay hashes equal: %d\n", hash_state(&live) == hash_state(&later));
    printf("Journaled-time handler: fees (ticks): %" PRId64 "\n", again.fees);
    printf("Journaled-time handler: replay equals first run: %d\n", hash_state(&again) == hash_state(&full));

    /* 5. When the model fails: the writer acknowledged events 19 and 20 before an fsync covered
          them, and power was lost. The disk holds 18 whole records, so nothing looks torn.
          Recovery reads the whole records the file holds; it cannot know that 20 were sent. */
    struct state lost = {0};
    const size_t durable = 18 * REC;
    got = replay(&lost, journal, durable, 0, (int)(durable / REC), &up, &bad);
    printf("\nUnsynced tail: records recovered: %d\n", got);
    printf("Unsynced tail: first bad record: %d\n", bad);
    printf("Unsynced tail: positions: %" PRId64 " %" PRId64 " %" PRId64 "\n", lost.pos[0], lost.pos[1], lost.pos[2]);
    printf("Unsynced tail: late-fill fees (ticks): %" PRId64 "\n", lost.fees);
    printf("Unsynced tail: hash equals the full rebuild: %d\n", hash_state(&lost) == hash_state(&full));
    printf("Unsynced tail: last sequence recovered: %" PRIu32 "\n", lost.last_seq);
    printf("Unsynced tail: acknowledged events missing: %d\n", NEV - got);
    return 0;
}""",
        "expected": r"""Journal bytes: 540
CRC-32 of the whole journal: 2223497622

Records upcast from schema v1: 5
Full replay: events applied: 20
Full replay: state hash: 267778917146487853
Snapshot after event: 10
Snapshot plus replay: state hash: 267778917146487853
Hashes equal: 1
Positions: 100 100 0
Cash (lot-ticks): -150460000
Late-fill fees (ticks): 10000

As of event 15, position in instrument 0: 0

Bit flip: first bad record: 13
Bit flip: records recovered: 12
Torn write: first bad record: 20
Torn write: records recovered: 19

Clock-reading handler, live run: fees (ticks): 15000
Clock-reading handler, replay: fees (ticks): 135000
Clock-reading handler: live and replay hashes equal: 0
Journaled-time handler: fees (ticks): 10000
Journaled-time handler: replay equals first run: 1

Unsynced tail: records recovered: 18
Unsynced tail: first bad record: 0
Unsynced tail: positions: 0 100 200
Unsynced tail: late-fill fees (ticks): 0
Unsynced tail: hash equals the full rebuild: 0
Unsynced tail: last sequence recovered: 18
Unsynced tail: acknowledged events missing: 2""",
        "task": "Make three changes and rerun. Take the snapshot after event 15 instead of 10: change the two replay calls for the snapshot to stop at 15 and resume from 15. Flip the bit in record 4 instead of record 13: change copy[12 * REC + 9] to copy[3 * REC + 9]. Shorten the live clock's queue lag from 1.5 s to 0.5 s: change 1500000000u to 500000000u. Report the snapshot hash check, the bit-flip recovery and the live and replay fees of the clock-reading handler, and explain why the live run now agrees with the journaled-time handler but the replay still does not.",
        "solution": "The snapshot is now taken after event 15, and snapshot plus replay of events 16 to 20 still gives 267778917146487853, equal to the complete rebuild: the snapshot point does not matter if the state and the sequence number are both saved. With record 4 corrupted, recovery reports record 4 as the first bad record and applies only 3 records, so most of the day's state is lost until the record is restored from a replica or the venue's records; the CRC tells where the damage starts, not how to repair it. With a 0.5 s lag, the live clock reads 15:59:59.5 at event 19, before the cutoff, so the live run charges only event 20: 10,000 ticks, the same as the journaled-time handler. The replay at 20:00 still charges all 13 fills, 135,000 ticks, so the live and replay hashes still differ. The clock-reading handler agreed with the correct answer by luck; any change in queueing, or any replay, changes its decisions. Every other line of output is unchanged.",
        "questions": [
            ('A snapshot of a position engine is taken after event 400, but it does not record which event it includes. On restart, the loader replays the journal from event 400 inclusive. Event 400 is a fill of +300 lots. What is the restarted position compared with the true one?', '300 lots too long, because event 400 is applied twice', '300 lots too short, because event 400 is missing', 'Correct, because the CRC check rejects the duplicated fill', "The snapshot already includes event 400, and replaying from 400 applies its +300 lots a second time. A shortfall of 300 would come from resuming at 401 with a snapshot taken before event 400. A CRC checks that a record's bytes are intact; a duplicated but intact record passes it, which is why the snapshot must store the last applied sequence number."),
            ("A fee handler reads the system clock to decide whether a fill came after the close. The live run charged fees on 2 fills and a replay that night charged all 13. Which change makes every replay reproduce the live run's decisions?", "Stamp each event's time at the sequencer and read that field", "Set the replay machine's clock back to the trading day first", 'Seed the random number generator identically before replay', 'The clock read is an input that was never journaled. Stamping the time once into the event makes it part of the journal, so every run sees the same value. Setting the clock back does not reproduce the live queueing delays, since the replay runs at its own pace. The fee decision does not use random numbers, so a seed changes nothing.'),
            ("Recovery scans a journal of 20 fixed-size records, each with its own CRC-32. One bit of record 13's quantity has flipped. What should recovery do?", 'Apply records 1 to 12 and stop, reporting record 13 as bad', 'Skip record 13, then apply records 1 to 12 and 14 to 20 in order', 'Apply all 20 records and flag record 13 for later review', "Every state after record 13 depends on it, so applying 14 to 20 without it builds a state that never existed; applying it with a corrupted quantity is worse. Recovery stops at the first bad record, as the worksheet's 12 recovered records show, and the missing events must come from another copy."),
            ('Journal records 1 to 5 were written in schema version 1, with prices in cents; version 2 stores prices in ticks of 0.0001. How should the system read the old records?', 'Keep them as written and convert their prices when reading', 'Rewrite them as version 2 records and recompute their CRCs', 'Read their prices as ticks, since both formats are integers', 'Events are facts and stay as written; the version byte tells the reader to multiply a version 1 price by 100. Rewriting the records destroys the original evidence and its checksums. Reading cents as ticks makes a price of 101.25, stored as 10125, into 1.0125.'),
        ],
        "references": [
            ('Fowler 2005 · Event Sourcing', 'https://martinfowler.com/eaaDev/EventSourcing.html'),
            ('Fowler 2011 · The LMAX Architecture', 'https://martinfowler.com/articles/lmax.html'),
            ('Thompson et al. 2011 · Disruptor: high performance alternative to bounded queues', 'https://lmax-exchange.github.io/disruptor/disruptor.html'),
        ],
        "terms": [
            ('Event sourcing', "Keeping every change to an application's state as an event in an ordered, durable log, so that the state can be rebuilt by replaying the events."),
            ('Snapshot', 'A saved copy of the state together with the sequence number of the last event it includes, so that a restart replays only the later events.'),
            ('Torn write', 'An append interrupted part-way, by a crash or power loss, that leaves an incomplete record at the end of a journal.'),
        ],
    },
    {
        "id": '35.9',
        "part": 3,
        "title": 'Capstone: a high-performance trading core in C with a Python control layer',
        "objective": "Assemble the course's parts into one deterministic trading core, parse, book, strategy, pre-trade risk, kill switch, journal and replay, verify it by replaying its own journal, and build and defend a threaded version with a Python control layer against a stated rubric.",
        "principle": r"""The capstone joins the pieces of this course into one core and asks for evidence that each piece works. Lesson 9.24 asked for a reproducible research engine with a measured optimization. This capstone asks for a trading core whose every decision can be replayed and checked, measured without hiding its tail.

**The shape of the core.** The design follows Lessons 35.1 to 35.8.
- **Input.** A handler decodes a binary feed with fixed message layouts (Lesson 35.2), arbitrates lines and stops at gaps (Lesson 35.6), and passes messages on.
- **One writer.** A single logic thread owns the book, the strategy state and the position (Lessons 35.1 and 35.2). In the threaded build, messages reach it through a single-producer, single-consumer ring with release–acquire publication (Lesson 35.3).
- **Risk in the path.** Every intent passes pre-trade checks before it can be sent: a price band around a reference price, a maximum order size and a position limit. Lesson 35.1 cited the SEC's finding that Knight lacked adequate controls at the point immediately before orders reached the market.
- **A kill switch.** A rule that moves the core to a safe state, here rejecting every further intent, when the checks see signs of a broken release rather than ordinary flow: prices or sizes far outside normal. Lesson 35.7 required its path not to depend on the part that failed.
- **Journal first.** Every input is appended to a journal with a running hash before its effects are used, so that the state can be rebuilt (Lesson 35.8), as LMAX journals its input events.
- **Replay as a test.** Replaying the journal through a fresh core must reproduce every decision. A mismatch means a hidden input (Lesson 35.8) or a change in behaviour.

**Configuration is input.** Risk limits change decisions as surely as prices do. A replay under different limits is a different program, so the limits in force must be journaled, and a release that changes them must show the resulting decision differences before it goes live. The worksheet journals its limits as the first record, and its replay reads them back from there; overriding one limit, as a new release might, produces one changed decision.

**Measuring the threaded core.** Latency is measured per message from its scheduled arrival, open-loop, so that queueing is not hidden (Lesson 35.1), and reported as p50, p99 and p99.9 with the method and the number of runs. Concurrency is checked with ThreadSanitizer (Lessons 35.3 and 35.4), and memory safety with AddressSanitizer and UndefinedBehaviorSanitizer.

**Failover and recovery.** A killed core must restart from a snapshot plus the journal and reach the same state hash as before it died, within a time that is measured and stated (Lessons 35.7 and 35.8).

**Evidence.** Synthetic: the market-data stream, the strategy, the injected faults and the fill assumptions are constructed, and every count and hash is computed exactly from them. The Knight finding cited above is a historical observation from the SEC, and the control script's agreement across runs comes from one test machine.""",
        "case": r"""The worksheet runs the mini core on 240 market-data messages for one instrument, 2,560 bytes on the wire. Prices are in ticks of 0.0001, so 1,000,000 ticks is 100.0000, and quantities are in shares.

**Step 1: parse and book.** The core applies 108 adds, 46 partial cancels, 50 executions and 35 deletes. It rejects 1 malformed message, a cancel for an order reference that was never added, instead of applying it. The final best bid is 1,000,000 ticks for 800 shares and the best ask 1,000,100 for 400.

**Step 2: strategy and risk.** Messages are numbered from 1. After every sixth message, the strategy leans with the queue imbalance at the touch and sends 100 shares at the opposite best price. Every accepted order is assumed to fill in full at its limit price; the worksheet models neither queue position nor partial fills. Its limits are a 300-share position, 1,000 shares per order, a band of 50 basis points around the mid, and a kill switch after 2 band or size rejects. Two faults stand in for a bad release: at message 96 a price in the wrong units, a hundredth of the intended value, and at message 156 an order for 5,000 shares. Of 39 intents, 19 are accepted. The checks reject 1 on the price band, 1 on order size and 4 on the position limit. The size reject is the second severe one, so the kill switch engages at message 156 and rejects the remaining 14 intents. The final position is 100 shares and cash is −100,380,000 share-ticks.

**Step 3: journal and replay.** The journal holds the limits, every message and every decision, 3,243 bytes, with a running hash of 9034370392952673806; the state hash is 17368877230425881537. A fresh core replays the journal, reading the limits back from its first record (300, 1,000, 50 and 2), and gives 0 mismatched decisions and an equal state hash. Overriding the journaled maximum position with 400 instead of 300, as a new release might, gives 1 mismatched decision and a different state hash: one position-limit reject becomes an accept.""",
        "workflow": r"""**A control layer on your machine.** The Python script below builds the worksheet, saved as `core.c` with the header it is shown with, twice: a release build and one with AddressSanitizer and UndefinedBehaviorSanitizer. It runs the release build twice and the sanitized build once, and checks that the journal hash, the state hash and the replay result agree across all three runs:

```python
# control.py: python3 control.py core.c   (standard library only; needs cc on PATH)
import subprocess
import sys

SRC = sys.argv[1]
BUILDS = {
    "release": ["cc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", SRC, "-o", "core_release", "-lm"],
    "sanitized": ["cc", "-std=c17", "-O1", "-g", "-fsanitize=address,undefined",
                  "-fno-sanitize-recover=all", SRC, "-o", "core_san", "-lm"],
}


def run(binary):
    out = subprocess.run(["./" + binary], capture_output=True, text=True, check=True).stdout
    return dict(line.rsplit(": ", 1) for line in out.splitlines() if ": " in line)


for name, cmd in BUILDS.items():
    subprocess.run(cmd, check=True)
first, second = run("core_release"), run("core_release")
san = run("core_san")
for key in ("Journal hash", "State hash", "Replay: mismatched decisions"):
    values = {first[key], second[key], san[key]}
    print(f"{key}: {first[key]}  (identical across 3 runs: {len(values) == 1})")
assert first["Replay: mismatched decisions"] == "0", "replay disagrees with the live run"
```

With Apple clang 21 and Python 3.14.4, all three values agreed across the three runs, and the replay reported 0 mismatched decisions. The same script becomes the control layer of the full build: it starts and stops the core, passes the configuration, collects the journal and latency logs, and runs the checks.

**Diagnostics.**
- Every build: warnings as errors, a sanitized build, and a ThreadSanitizer build for the threaded core.
- Every change: replay the stored journals through the old and new builds and review each decision that differs.
- Every day: the journal hash at the close, the snapshot-plus-replay check, the reject counts by reason, and the kill-switch state.
- Every release: a failover drill, killing the core and timing its recovery to the same state hash.

**Failure modes.**
- Counting ordinary position-limit rejects towards the kill switch, so that a busy day halts trading, or counting nothing, so that a broken release runs on.
- Limits read from a file at start-up and never journaled, so that a replay cannot reproduce the decisions.
- Latency measured closed-loop, from when the core picked a message up.
- A replay test that only compares final positions, which can agree by chance while individual decisions differ.

**When the model fails.** The worksheet assumes that every accepted order fills at once, so the position check always sees the true position. Suppose fills arrive 12 messages, two strategy intervals, after acceptance, and the check still counts only filled shares. At message 24 the check sees 200 shares filled and lets another buy of 100 pass the 300-share limit, but 100 shares are still working, so once these orders fill the position is 400 shares, a third over the limit. Over the run 20 intents are accepted instead of 19, the position limit rejects 3 instead of 4, and the core ends 200 shares long instead of 100. If the fill reports are journaled as inputs, as they must be, a replay reproduces every one of these decisions without a mismatch: replay shows that the core is deterministic, not that its checks are right. A unit test that delays fills would have caught it, and the fix is to apply the limit to the position plus open orders: the worksheet's rerun with that rule accepts 19 intents and never holds more than 300 shares.

**What to report.** State the architecture with each thread's role, the journal format, the risk limits and kill rule, the replay results across builds, the latency distribution with its method, the recovery time, and the limitations.""",
        "formula": '\\text{accept} \\iff |p-p_{\\text{ref}}|\\cdot 10^{4}\\le p_{\\text{ref}}\\cdot b_{\\text{bp}}\\ \\wedge\\ q\\le q_{\\max}\\ \\wedge\\ |x+\\Delta x|\\le x_{\\max}\\ \\wedge\\ \\neg\\,\\text{kill};\\qquad h_i=\\mathrm{FNV}(h_{i-1}\\,\\Vert\\,r_i)',
        "language": 'c',
        "code": r"""/* Cedar Capital mini core: parse a binary market-data stream, keep a single-writer book,
   run a strategy through pre-trade risk checks, journal every input and decision with a
   running hash, then replay the journal and verify every decision. Integer state only:
   prices in ticks of 0.0001, quantities in shares. Fills are assumed at the limit price. */
#define NMSG 240
#define MAXREF 512
#define TICK 100

struct order { int live; uint8_t side; uint32_t qty, px; };
struct limits { int64_t max_pos; uint32_t max_qty, band_bp; int kill_after; };
struct core {
    struct order book[MAXREF];
    int64_t pos, cash;
    int severe, killed_at, n_intents, n_accept, rej_band, rej_qty, rej_pos, rej_kill;
    int parsed[4], bad_msgs;
    struct limits lim;
};

static uint8_t wire[NMSG * 14];
static size_t wire_len;
static uint8_t journal[14 + (NMSG * 2) * 20];
static size_t jlen;
static uint64_t jhash;

static uint64_t lcg = 20120801u;
static uint32_t draw(uint32_t m) {
    lcg = lcg * 6364136223846793005u + 1442695040888963407u;
    return (uint32_t)((lcg >> 33) % m);
}
static void put(uint8_t *p, uint32_t v, int n) { for (int i = n - 1; i >= 0; i--) { p[i] = (uint8_t)(v & 0xffu); v >>= 8; } }
static uint32_t get(const uint8_t *p, int n) { uint32_t v = 0; for (int i = 0; i < n; i++) v = (v << 8) | p[i]; return v; }
static int msg_len(uint8_t t) { return t == 'A' ? 14 : t == 'X' || t == 'E' ? 9 : t == 'D' ? 5 : 0; }

static void jappend(uint8_t kind, const uint8_t *p, int n) {     /* journal with a hash chain */
    journal[jlen++] = kind;
    jhash = (jhash ^ kind) * 1099511628211u;
    for (int i = 0; i < n; i++) { journal[jlen++] = p[i]; jhash = (jhash ^ p[i]) * 1099511628211u; }
}

/* Apply one market-data message to the book. Returns 1 if valid. */
static int on_md(struct core *c, const uint8_t *m) {
    uint32_t ref = get(m + 1, 4);
    if (ref >= MAXREF) { c->bad_msgs++; return 0; }
    struct order *o = &c->book[ref];
    switch (m[0]) {
    case 'A': if (o->live) { c->bad_msgs++; return 0; }
              *o = (struct order){1, m[5], get(m + 6, 4), get(m + 10, 4)}; c->parsed[0]++; return 1;
    case 'X': case 'E': {
              uint32_t q = get(m + 5, 4);
              if (!o->live || q > o->qty) { c->bad_msgs++; return 0; }
              o->qty -= q; if (o->qty == 0) o->live = 0; c->parsed[m[0] == 'X' ? 1 : 2]++; return 1; }
    case 'D': if (!o->live) { c->bad_msgs++; return 0; }
              o->live = 0; c->parsed[3]++; return 1;
    default:  c->bad_msgs++; return 0;
    }
}

static void top(const struct core *c, uint32_t *bid, uint32_t *bq, uint32_t *ask, uint32_t *aq) {
    *bid = 0; *ask = UINT32_MAX; *bq = *aq = 0;
    for (int r = 0; r < MAXREF; r++) {
        const struct order *o = &c->book[r];
        if (!o->live) continue;
        if (o->side == 'B') { if (o->px > *bid) { *bid = o->px; *bq = 0; } if (o->px == *bid) *bq += o->qty; }
        else                { if (o->px < *ask) { *ask = o->px; *aq = 0; } if (o->px == *ask) *aq += o->qty; }
    }
}

enum { OK = 0, BAND = 1, QTY = 2, POS = 3, KILL = 4 };
static int risk(struct core *c, int buy, uint32_t qty, uint32_t px, uint32_t ref_px) {
    if (c->killed_at) return KILL;
    uint64_t dev = px > ref_px ? px - ref_px : ref_px - px;
    if (dev * 10000u > (uint64_t)ref_px * c->lim.band_bp) return BAND;
    if (qty > c->lim.max_qty) return QTY;
    int64_t after = c->pos + (buy ? (int64_t)qty : -(int64_t)qty);
    if (after > c->lim.max_pos || after < -c->lim.max_pos) return POS;
    return OK;
}

/* The strategy: after every 6th message (messages are numbered from 1), lean with the queue
   imbalance at the touch. Two injected faults stand in for a bad release: a price typed in
   the wrong units, and an oversized order. */
static int decide(struct core *c, int msg, uint8_t rec[10]) {
    uint32_t bid, bq, ask, aq;
    top(c, &bid, &bq, &ask, &aq);
    if (msg % 6 != 0 || bid == 0 || ask == UINT32_MAX) return 0;
    int buy = bq > aq;
    uint32_t qty = 100, px = buy ? ask : bid, mid = (bid + ask) / 2;
    if (msg == 96) px = px / 100;                     /* fault: price in hundredths of the units */
    if (msg == 156) qty = 5000;                       /* fault: an extra digit on the quantity */
    int d = risk(c, buy, qty, px, mid);
    c->n_intents++;
    if (d == OK) {
        c->n_accept++;
        c->pos += buy ? (int64_t)qty : -(int64_t)qty;
        c->cash -= (buy ? 1 : -1) * (int64_t)qty * (int64_t)px;
    } else {
        c->rej_band += d == BAND; c->rej_qty += d == QTY; c->rej_pos += d == POS; c->rej_kill += d == KILL;
        /* Band and size rejects signal a broken release, not normal flow: enough of them halt it. */
        if ((d == BAND || d == QTY) && ++c->severe >= c->lim.kill_after) c->killed_at = msg;
    }
    rec[0] = (uint8_t)buy; put(rec + 1, qty, 4); put(rec + 5, px, 4); rec[9] = (uint8_t)d;
    return 1;
}

static uint64_t state_hash(const struct core *c) {
    uint64_t h = 14695981039346656037u;
    for (int r = 0; r < MAXREF; r++) {
        if (!c->book[r].live) continue;
        uint64_t v[4] = {(uint64_t)r, c->book[r].side, c->book[r].qty, c->book[r].px};
        for (int i = 0; i < 4; i++) for (int b = 0; b < 8; b++) { h ^= (v[i] >> (8 * b)) & 0xffu; h *= 1099511628211u; }
    }
    uint64_t w[2] = {(uint64_t)c->pos, (uint64_t)c->cash};
    for (int i = 0; i < 2; i++) for (int b = 0; b < 8; b++) { h ^= (w[i] >> (8 * b)) & 0xffu; h *= 1099511628211u; }
    return h;
}

/* The limits are an input, so they are journaled first: 'L', then 13 bytes. */
static void put_limits(uint8_t rec[13], const struct limits *l) {
    put(rec, (uint32_t)l->max_pos, 4); put(rec + 4, l->max_qty, 4); put(rec + 8, l->band_bp, 4);
    rec[12] = (uint8_t)l->kill_after;
}
static struct limits get_limits(const uint8_t rec[13]) {
    return (struct limits){(int64_t)get(rec, 4), get(rec + 4, 4), get(rec + 8, 4), rec[12]};
}

/* Replay: read the limits and market data from the journal into a fresh core and compare
   every decision. A non-null override replaces the journaled limits, as a new release might. */
static int replay(const struct limits *override, struct core *r) {
    memset(r, 0, sizeof *r);
    int msg = 0, mismatches = 0;
    for (size_t off = 0; off < jlen;) {
        uint8_t kind = journal[off++];
        if (kind == 'L') {
            r->lim = override ? *override : get_limits(journal + off);
            off += 13;
        } else if (kind == 'M') {
            int n = msg_len(journal[off]);
            on_md(r, journal + off);
            off += (size_t)n;
            msg++;
            uint8_t rec[10];
            if (decide(r, msg, rec)) {
                if (off >= jlen || journal[off] != 'I' || memcmp(rec, journal + off + 1, 10) != 0) mismatches++;
            }
        } else {
            off += 10;                                   /* intent record: checked above */
        }
    }
    return mismatches;
}

/* When the model fails: fills arrive `delay` messages after an order is accepted. With
   open == 0 the position check sees only filled shares; with open == 1 it sees filled shares
   plus open orders. The run reads the market data from the journal; decide() is unchanged. */
struct late_result { int64_t peak, final, breach_msg, breach_filled, breach_open; };
static struct late_result late_fills(int delay, int open, struct core *r) {
    struct late_result out = {0, 0, 0, 0, 0};
    int64_t due_msg[NMSG], due_qty[NMSG], filled = 0, working = 0;
    int head = 0, tail = 0, msg = 0;
    memset(r, 0, sizeof *r);
    for (size_t off = 0; off < jlen;) {
        uint8_t kind = journal[off++];
        if (kind == 'L') { r->lim = get_limits(journal + off); off += 13; continue; }
        if (kind != 'M') { off += 10; continue; }          /* the journaled intents are not used */
        int n = msg_len(journal[off]);
        on_md(r, journal + off);
        off += (size_t)n;
        msg++;
        while (head < tail && due_msg[head] <= msg) { filled += due_qty[head]; working -= due_qty[head]; head++; }
        r->pos = open ? filled + working : filled;          /* what the position check sees */
        int64_t before = r->pos;
        uint8_t rec[10];
        if (decide(r, msg, rec) && rec[9] == OK) {
            int64_t dq = r->pos - before;
            int64_t exposure = filled + working + dq;
            if (!out.breach_msg && (exposure > r->lim.max_pos || -exposure > r->lim.max_pos)) {
                out.breach_msg = msg; out.breach_filled = filled; out.breach_open = working;
            }
            due_msg[tail] = msg + delay; due_qty[tail] = dq; tail++;
            working += dq;
        }
        r->pos = filled;
        int64_t exposure = filled + working;
        if (exposure > out.peak) out.peak = exposure;
        if (-exposure > out.peak) out.peak = -exposure;
    }
    out.final = filled + working;
    return out;
}

int main(void) {
    /* 1. Build the market-data stream: adds, partial cancels, executions and deletes. */
    uint32_t next_ref = 1;
    for (int k = 1; k <= NMSG; k++) {                     /* message numbers 1..NMSG */
        uint8_t *m = wire + wire_len;
        int live[MAXREF], nl = 0;
        static struct order shadow[MAXREF];
        for (uint32_t r = 1; r < next_ref; r++) if (shadow[r].live) live[nl++] = (int)r;
        uint32_t act = draw(100);
        if (k == 121) {                                   /* a cancel for an order never added */
            m[0] = 'X'; put(m + 1, 0, 4); put(m + 5, 100, 4); wire_len += 9; continue;
        }
        if (nl < 6 || act < 45) {
            uint8_t side = draw(2) ? 'B' : 'S';
            uint32_t px = side == 'B' ? 1000000 - TICK * draw(8) : 1000100 + TICK * draw(8);
            uint32_t qty = 100 * (1 + draw(5));
            m[0] = 'A'; put(m + 1, next_ref, 4); m[5] = side; put(m + 6, qty, 4); put(m + 10, px, 4);
            shadow[next_ref] = (struct order){1, side, qty, px};
            next_ref++; wire_len += 14;
        } else {
            uint32_t r = (uint32_t)live[draw((uint32_t)nl)];
            if (act < 85) {
                uint32_t q = act < 65 ? 100 : shadow[r].qty;        /* cancel 100, or execute all */
                if (q > shadow[r].qty) q = shadow[r].qty;
                m[0] = act < 65 ? 'X' : 'E'; put(m + 1, r, 4); put(m + 5, q, 4);
                shadow[r].qty -= q; if (shadow[r].qty == 0) shadow[r].live = 0;
                wire_len += 9;
            } else {
                m[0] = 'D'; put(m + 1, r, 4); shadow[r].live = 0; wire_len += 5;
            }
        }
    }
    printf("Wire bytes: %zu\n", wire_len);

    /* 2. Run the core live: parse, apply, decide, check, journal. */
    static struct core live;
    live.lim = (struct limits){300, 1000, 50, 2};       /* max position, max order, band (bp), kill */
    jhash = 14695981039346656037u;
    uint8_t lrec[13];
    put_limits(lrec, &live.lim);
    jappend('L', lrec, 13);
    int msg = 0;
    for (size_t off = 0; off < wire_len;) {
        int n = msg_len(wire[off]);
        jappend('M', wire + off, n);
        on_md(&live, wire + off);
        off += (size_t)n;
        msg++;
        uint8_t rec[10];
        if (decide(&live, msg, rec)) jappend('I', rec, 10);
    }
    uint32_t bid, bq, ask, aq;
    top(&live, &bid, &bq, &ask, &aq);
    printf("Messages: %d\n", msg);
    printf("Adds, cancels, executions, deletes: %d %d %d %d\n", live.parsed[0], live.parsed[1], live.parsed[2], live.parsed[3]);
    printf("Rejected market-data messages: %d\n", live.bad_msgs);
    printf("Best bid: %" PRIu32 " x %" PRIu32 "\n", bid, bq);
    printf("Best ask: %" PRIu32 " x %" PRIu32 "\n", ask, aq);
    printf("Order intents: %d\n", live.n_intents);
    printf("Accepted: %d\n", live.n_accept);
    printf("Rejected, price band: %d\n", live.rej_band);
    printf("Rejected, order size: %d\n", live.rej_qty);
    printf("Rejected, position limit: %d\n", live.rej_pos);
    printf("Rejected, kill switch engaged: %d\n", live.rej_kill);
    printf("Kill switch engaged at message: %d\n", live.killed_at);
    printf("Final position (shares): %" PRId64 "\n", live.pos);
    printf("Cash (share-ticks): %" PRId64 "\n", live.cash);
    printf("State hash: %" PRIu64 "\n", state_hash(&live));
    printf("Journal bytes: %zu\n", jlen);
    printf("Journal hash: %" PRIu64 "\n", jhash);

    /* 3. Verify by replay with the journaled limits, then override them, as a new release might. */
    static struct core again;
    int mism = replay(NULL, &again);
    printf("\nReplay: limits read from the journal: %" PRId64 " %" PRIu32 " %" PRIu32 " %d\n",
           again.lim.max_pos, again.lim.max_qty, again.lim.band_bp, again.lim.kill_after);
    printf("Replay: mismatched decisions: %d\n", mism);
    printf("Replay: state hashes equal: %d\n", state_hash(&again) == state_hash(&live));
    struct limits changed = live.lim;
    changed.max_pos = 400;
    mism = replay(&changed, &again);
    printf("Replay with max position 400: mismatched decisions: %d\n", mism);
    printf("Replay with max position 400: state hashes equal: %d\n", state_hash(&again) == state_hash(&live));

    /* 4. When the model fails: fills arrive 12 messages, two strategy intervals, after the order
          is accepted, and the position check sees only filled shares. Then the same run with
          the limit applied to position plus open orders. */
    static struct core late;
    struct late_result lr = late_fills(12, 0, &late);
    printf("\nFills arriving 12 messages after acceptance:\n");
    printf("Late fills: intents accepted: %d\n", late.n_accept);
    printf("Late fills: rejected, position limit: %d\n", late.rej_pos);
    printf("Late fills: first breach at message: %" PRId64 "\n", lr.breach_msg);
    printf("Late fills: filled shares the check saw then: %" PRId64 "\n", lr.breach_filled);
    printf("Late fills: shares still working then: %" PRId64 "\n", lr.breach_open);
    printf("Late fills: largest true position (shares): %" PRId64 "\n", lr.peak);
    printf("Late fills: final position (shares): %" PRId64 "\n", lr.final);
    struct late_result lo = late_fills(12, 1, &late);
    printf("Late fills, limit on position plus open orders: intents accepted: %d\n", late.n_accept);
    printf("Late fills, limit on position plus open orders: largest true position (shares): %" PRId64 "\n", lo.peak);
    return 0;
}""",
        "expected": r"""Wire bytes: 2560
Messages: 240
Adds, cancels, executions, deletes: 108 46 50 35
Rejected market-data messages: 1
Best bid: 1000000 x 800
Best ask: 1000100 x 400
Order intents: 39
Accepted: 19
Rejected, price band: 1
Rejected, order size: 1
Rejected, position limit: 4
Rejected, kill switch engaged: 14
Kill switch engaged at message: 156
Final position (shares): 100
Cash (share-ticks): -100380000
State hash: 17368877230425881537
Journal bytes: 3243
Journal hash: 9034370392952673806

Replay: limits read from the journal: 300 1000 50 2
Replay: mismatched decisions: 0
Replay: state hashes equal: 1
Replay with max position 400: mismatched decisions: 1
Replay with max position 400: state hashes equal: 0

Fills arriving 12 messages after acceptance:
Late fills: intents accepted: 20
Late fills: rejected, position limit: 3
Late fills: first breach at message: 24
Late fills: filled shares the check saw then: 200
Late fills: shares still working then: 100
Late fills: largest true position (shares): 400
Late fills: final position (shares): 200
Late fills, limit on position plus open orders: intents accepted: 19
Late fills, limit on position plus open orders: largest true position (shares): 300""",
        "task": r"""Start with the worksheet: change the kill rule from 2 severe rejects to 3 (the last field of live.lim), rerun, and report the accepted intents, the rejects by reason, the kill-switch line, the final position, the cash, the journal hash and the replay result. Say what the change would have meant had the two faults been a real broken release.

Then build the full core on your own computer, in C17 or C++17, with a Python 3 control and analysis layer, and score it against the rubric below. Each criterion earns full marks only when its evidence is in your repository, test output or report.

The core contains: a market-data handler that replays an ITCH-style binary file; an SPSC ring between an I/O thread and the logic thread; a book and a strategy hook on the logic thread; pre-trade risk with a kill switch; order encoding to a simulated gateway; a journal with snapshots; deterministic replay; a failover drill; and latency histograms.

1. **Determinism.** Replaying the same journal through two runs and two builds gives identical decision streams and state hashes, checked by an automated test.
2. **Concurrency.** The threaded build is ThreadSanitizer-clean under a stress test, and every shared variable has a named owner or synchronization.
3. **Risk.** Unit tests cover each check at, just inside and just outside its limit, and the kill switch, including a test that it does not depend on the component it protects against.
4. **Journal and recovery.** A torn or corrupted record is detected, and a killed core restarts from snapshot plus journal to the same state hash within a measured, stated time.
5. **Latency.** p50, p99 and p99.9 are measured open-loop over repeated runs, with the clock's resolution, the machine and the spread across runs stated.
6. **Release check.** A script replays the stored journals through the previous and the new build and lists every changed decision.
7. **Control layer.** Python starts and stops the core, passes the configuration, which is journaled, and produces the analysis from the logs alone.
8. **Limitations.** A README states what the core does not model: queue position, partial fills, exchange behaviour and the hardware the numbers came from.""",
        "solution": "With the kill switch set to 3 severe rejects, the two faults are rejected but never engage it: 29 intents are accepted instead of 19, the position limit rejects 8 instead of 4, the kill switch rejects none, and its line reads 0, meaning it never engaged. The final position is still 100 shares, cash is −100,480,000 share-ticks, and the journal hash becomes 17886663241721007377, partly because the journaled limits now end in 3. The replay reads 300, 1000, 50 and 3 back from the journal and still gives 0 mismatched decisions, because the journal and the logic are the same. Had the faults been a broken release, the checks would have stopped each bad order, but the release would have kept trading after showing two clear signs of failure; with the setting at 2 it was halted after the second. A full-marks submission contains the repository with a build script, tests that run green from a clean checkout, a ThreadSanitizer log, the journal format and a sample journal with its hash, the replay script and its output across two builds, the failover drill's timings, the latency report with its method and spread, and a README with the limitations. Each criterion's evidence is named in the report, so that a reviewer can rerun it.",
        "questions": [
            ("In the threaded build, the I/O thread hands each decoded message to the logic thread through a single-producer, single-consumer ring. How must the producer's index be published?", 'A release store by the producer, read with an acquire load by the consumer', 'Relaxed stores and loads, since each index has only one writing thread', 'A volatile index, since volatile keeps the compiler from reordering it', "The release store makes the slot's contents visible to a consumer whose acquire load sees the new index, as in Lesson 35.3. With relaxed operations, the consumer can see the index before the slot's contents, and Lesson 35.3's recipe showed ThreadSanitizer reporting that race. Volatile does not provide thread synchronization, as Lesson 9.14 noted."),
            ("A release changes only the maximum position from 300 to 400 shares. Replaying yesterday's journal through it gives 1 mismatched decision and a different state hash. What does this show?", 'The release changes behaviour; the limit is an input to journal and review', 'The journal is corrupt, since a sound journal replays without mismatches', 'Replay is nondeterministic, since one journal produced two different results', 'The decisions depend on the limits as well as on the messages, so a different limit gives a different, deterministic result, exactly as the worksheet shows. Corruption would fail the record checks, and the unchanged build replays with 0 mismatches every time, so replay is deterministic.'),
            ("The SEC found that Knight's router sent more than 4 million orders in the first 45 minutes after the open while trying to fill 212 customer orders. About how many orders did it send per customer order?", 'About 19,000', 'About 89,000', 'About 1,500', '4,000,000 / 212 = 18,868, about 19,000 orders for each customer order. The figure 89,000 is 4,000,000 / 45, orders per minute. The figure 1,500 is 4,000,000 / 2,700, orders per second over the 45 minutes.'),
            ('A price-band check allows 50 basis points around a mid of 1,000,050 ticks. A buy intent arrives at 10,001 ticks, a price entered in the wrong units. What does the check do?', 'Rejects it: it is about 9,900 bp below the mid', 'Accepts it: a lower buy price can only help the buyer', 'Rejects it: it is about 50 bp below the mid', 'The deviation is 1,000,050 − 10,001 = 990,049 ticks, 99.0% of the mid, about 9,900 bp, far outside 50 bp. A band applies on both sides because a price in the wrong units signals a fault, whichever way it errs; on a sell, the same error would give the position away. The 50 bp figure is the band itself, not the deviation.'),
        ],
        "references": [
            ('Fowler 2011 · The LMAX Architecture', 'https://martinfowler.com/articles/lmax.html'),
            ('Fowler 2005 · Event Sourcing', 'https://martinfowler.com/eaaDev/EventSourcing.html'),
            ('U.S. SEC · SEC charges Knight Capital with violations of market access rule (2013-222)', 'https://www.sec.gov/newsroom/press-releases/2013-222'),
        ],
        "terms": [
            ('Kill switch', 'A control that moves a trading system to a defined safe state, such as rejecting all new orders, when a rule detects signs of malfunction.'),
            ('Release check', 'Replaying stored journals through the current and the proposed build and reviewing every decision that differs, before the proposed build goes live.'),
            ('Hash chain', "A running hash in which each record's hash includes the previous one, so that any change to an earlier record changes every later hash."),
        ],
    },
]

APPLICATIONS = [
    ('35.1', 'knight', 'The SEC found that Knight did not have adequate controls at a point immediately prior to submitting orders to the market. In a tick-to-trade path that point is the risk stage between strategy and send, so its latency belongs inside the budget rather than being traded away to meet it.', "Cedar's core has a 5,000 ns end-to-end p99 budget and measures 4,600 ns open-loop. Its risk stage has a p99 of 320 ns. A developer proposes running the position and price-band checks on another thread after the send and claims this brings the end-to-end p99 to 4,280 ns. Evaluate the headroom with the checks in place and what the proposal changes.", "With the checks in place the core has 5,000 − 4,600 = 400 ns of headroom, so the budget is already met and nothing needs to move. The claimed 4,280 ns subtracts the risk stage's 320 ns p99 from the end-to-end p99, which percentiles do not license, so any saving would have to be measured. More importantly, a check that runs after the send can only report an order that is already at the exchange; it cannot stop it. The limitation: these numbers are illustrative, and a latency budget says nothing about whether the limits inside the check are set correctly or whether a deployment is running the intended code."),
    ('35.2', 'idempotency', "AWS's guidance on making retries safe uses caller-provided identifiers, so that a retried request does not create a second commitment. The core's commands need the same property its input frames get from sequence numbers: an order sent again after a lost acknowledgement must carry the identity of the original intent.", "Cedar's core sends a buy order for 500 shares of the fictional CDRN with client order ID C-2207. The acknowledgement is lost and the gateway retries twice. Suppose the paper venue drops any order whose client order ID it has already accepted. How many shares can be bought if the retries reuse C-2207, and how many if each retry generates a fresh ID?", "Reusing C-2207 makes the two retries duplicates, so one order for 500 shares exists and at most 500 shares can be bought. Fresh IDs such as C-2208 and C-2209 create three distinct orders for 1,500 shares, of which 1,000 are unintended exposure. That is the output-side version of Step 3, where a duplicate execution removed 120 shares that never traded. The limitation: whether a real venue or broker rejects a repeated client order ID, and for how long it remembers one, is set by its own rules. The core must also reconcile with the venue's records after a lost acknowledgement, not rely on deduplication alone."),
    ('35.3', 'overload', "Google's SRE book treats overload as a question of which work to admit, delay, coalesce or reject. A lock-free queue makes each push fast, but it does not create capacity: when producers outrun the consumer, the queue still fills, and the full branch of push needs a policy.", "Cedar's feed thread pushes market-data messages into a 1,024-slot SPSC ring. During a fictional burst, messages arrive at 1.2 million per second, while the business-logic thread consumes 0.9 million per second. Does the ring overflow during a 3 ms burst, and during a 5 ms burst? If so, when does it fill?", 'The backlog grows at 1.2 − 0.9 = 0.3 million messages per second, or 300 per millisecond. A 3 ms burst leaves 900 messages queued, below 1,024, so the ring absorbs it. A 5 ms burst would need 1,500 slots, so the ring fills after 1,024 / 300 = 3.41 ms. From then on every push returns full, and for a market-by-order feed (Lesson 35.2) dropping is not an option, so the instrument must stop trading and recover its book. The limitation: real bursts are not constant-rate, so a peak inside the burst can fill the ring sooner, and a deeper ring trades overflow for queueing delay that Lesson 35.1 counts against the latency budget.'),
    ('35.4', 'parallel', 'The OpenMP specification provides work sharing, data environments and reductions for exactly this kind of independent-trial parallelism. How far a parameter sweep scales depends on its serial fraction and on how trials share results, not on the number of cores alone.', "Cedar's risk team runs a fictional nightly sweep of 2,000 independent scenario trials. Loading data and the final reduction are 2% of the one-core time. On 32 cores the trials all write into one shared results table whose cache lines move between cores, modelled as a USL coherency cost c = 0.001 per extra thread. Compare the speedup on 32 cores with and without the shared writes, and say what an OpenMP reduction changes.", 'With private results and a reduction after the loop, Amdahl gives 1/(0.02 + 0.98/32) = 19.75. With the shared table, the coherency term adds 0.001 × 31 = 0.031, and the speedup falls to 1/(0.02 + 0.030625 + 0.031) = 12.25. The optimum would be about √(0.98/0.001) = 31 cores, so more hardware would not help. A reduction clause gives each thread a private partial result and combines them once, which removes the per-trial shared writes and restores the Amdahl bound. The limitation: c is an assumed constant, real contention depends on the machine and the access pattern, and only measured speedups at several thread counts, repeated, can confirm the model.'),
    ('35.5', 'gpu', "NVIDIA's CUDA best-practices guide emphasizes measuring the whole workload and minimizing host-device transfers, which can cost more than a fast kernel saves. A small research batch can spend more time in transfer and setup than it gains on the device.", "Cedar's quants propose moving an intraday Monte Carlo value-at-risk run to a GPU. Each of 20,000 scenarios takes 400 ns on a CPU core and 10 ns on the GPU, and needs 72 bytes of inputs over a 12 GB/s link. A batch has a fixed cost of 20,000 ns. Compare the two paths for the full run and for a single scenario repriced on each tick, and say what must be measured.", 'For the full run the GPU path costs 20,000 + 20,000 × 16 = 340,000 ns against 8,000,000 ns on one CPU core, a modelled speedup of about 23.5. A single scenario per tick costs 20,016 ns on the GPU against 400 ns on the CPU, and batching ticks to the break-even of 53 adds about 104,000 ns of fill wait at one tick every 2,000 ns. The model therefore supports the batch risk run and rejects per-tick offload. Every figure except the link rate is an assumption, so the decision needs measured end-to-end times, transfers included, repeated with their spread, and a check that the GPU totals match the CPU reference within a stated tolerance.'),
    ('35.6', 'nasdaq_fb', "The SEC found that a design limitation in Nasdaq's system for matching the Facebook IPO's orders disrupted the opening cross: more than 30,000 orders were stuck for over two hours, and more than 38,000 marketable orders entered between 11:11 and 11:30 a.m. were left out of the cross. A matching engine must define what happens to orders that arrive while it is computing.", 'Cedar runs a fictional internal crossing engine that computes an opening auction from a sequenced input log, and orders keep arriving while it computes the auction price. Using sequence numbers rather than wall-clock times, define which orders the auction includes, what happens to the rest, and how a later replay can show that the rule was followed.', "The engine fixes a cutoff, the last sequence number applied before computation starts, for example 48,210. Every order and cancel up to and including it is in the cross. Messages from 48,211 on are held in sequence, as messages wait behind a gap, and applied to the continuous book after the auction result is published, so none is silently dropped. Because the cutoff is a position in the input log, replaying the log reproduces the same set of auction orders and the same price, whatever any machine's clock read. A wall-clock cutoff would make the set depend on which clock was read and when. The limitation is that held orders wait: the engine must bound its computation time, report how many messages it held and for how long, and state what a cancel arriving after the cutoff does to an order inside it."),
    ('35.7', 'tse_arrowhead', 'On 1 October 2020 the Tokyo Stock Exchange halted all trading for the day after a memory module failed in one shared-disk device and the automatic switch to the second device did not work, because of how the storage was configured. TSE had no agreed, tested procedure for restarting and resuming trading the same day.', "TSE's report gives this timeline: access problems from 7:04 a.m., the cause identified at 7:55, a decision at 8:36 to halt trading from the 9:00 open, the halt ordered at 8:54 by cutting the network to trading participants, because the usual halt screens needed the failed storage, a manual switchover at 9:26, and the decision at 11:45 not to resume that day. TSE's requirement was a switchover within 30 seconds. Draft three drills for Cedar's core that test what this sequence shows.", "First, a failover drill for each failure that can occur, not only a network cut: TSE tested a mock network failure while the product did not switch on a memory module failure, so the 30-second requirement was never checked against that fault. The manual switchover at 9:26 came 142 minutes after the first errors and 91 minutes after the cause was known, because the procedures assumed that switching would be automatic. Second, a halt drill whose path does not depend on the failed part, since TSE's halt screens needed the storage. Third, a resumption drill with counterparties: orders received before 8:54 had been matched and their execution notifications had accumulated unsent inside the system, and TSE judged a reboot too risky without agreed rules or tests. The limitation is that drills only cover the failures someone thought to list."),
    ('35.8', 'atomic_ledger', 'SQLite documents how transactions are committed atomically despite interruption. A paper-trading ledger needs the same all-or-nothing property for cash, positions and execution records; a correct price calculation cannot rescue an account whose two sides were persisted separately.', "Cedar's paper account currently persists a fill as two writes, one to the cash table and one to the positions table. Power is lost between them during a fill of 300 lots at 101.20. Using this lesson's journal, redesign the write so that cash and position can never disagree after a restart, and say what recovery must still check.", "Write the fill once, as a single journal record holding the instrument, the signed quantity, the price, the event time and a CRC-32, and derive both cash and position from it on replay. After power loss the record is either whole, so both sides change by +300 lots and −303,600,000 lot-ticks, or torn, so recovery discards it and neither side changes. The two can no longer disagree, because neither is stored on its own. Recovery must still reconcile with the venue, as Lesson 9.22 required: a fill missing from the journal may have happened, and only the venue's records settle it. The limitation is the storage: a record survives power loss only if the device actually persisted it when fsync returned."),
    ('35.9', 'knight', "The SEC found that faulty deployment and inadequate controls allowed Knight Capital's router to send millions of erroneous orders on 1 August 2012. The firm accumulated unwanted positions and lost more than USD 460 million. Deployment verification, order-state checks, exposure limits and incident response are part of a trading system's correctness.", "The SEC's press release describes a function that Knight had left in its router although it was not meant to be used, new code that was deployed incorrectly to the same router, a router then unable to recognize when orders had been filled, and 97 automated emails before the open that identified an error but were not acted upon. Map each of these to a control in this capstone's rubric, and say which one the rubric does not cover.", "A function left in the code but not meant to be used is a case for the release check, criterion 6: replaying stored journals through the new build exposes any path that changes decisions, though only for inputs the journals contain. An incorrect deployment calls for the determinism test across builds, criterion 1, run on every server before it trades. A router that cannot recognize fills is an order-state failure: the risk checks of criterion 3 must count position from the fills the venue reports, not from what the strategy believes it sent, so exposure stops at the limit even when other logic is wrong. Unheeded alerts are not covered by the rubric. A kill rule that acts on the evidence itself, as the worksheet's does after two severe rejects, is a step towards it, but the procedures for people to respond still have to be written and drilled."),
]
