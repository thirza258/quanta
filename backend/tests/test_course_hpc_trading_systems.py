# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the hpc-trading-systems lessons (35.1-35.9).

Each expected figure is computed from its definition with numpy or scipy, not copied from the
lesson. Each worksheet runs exactly as the lesson page runs it (guided Python runtime, or a C17
compile and run), and must print the same figures to the precision it prints them."""

import re
import shutil
import subprocess

import pytest
from quanta.domain.analytics import DatasetParams, generate, strategy_data
from quanta.domain.catalog import CATALOG, LESSONS
from quanta.execution.runner import run

NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
C_IDS = ['35.1', '35.2', '35.3', '35.5', '35.7', '35.8', '35.9']


def _independent_35_1():
    import numpy as np

    mask = (1 << 64) - 1
    state = [20261210]

    def draw(m):
        state[0] = (state[0] * 6364136223846793005 + 1442695040888963407) & mask
        return (state[0] >> 33) % m

    base = [300, 80, 120, 250, 90, 60, 300]
    jitter = [200, 40, 80, 150, 40, 30, 200]
    miss_p = [300, 200, 400, 400, 200, 100, 300]
    stall_p = [50, 0, 0, 50, 0, 0, 50]
    n, gap = 1000, 5000
    x = np.zeros((n, 7), dtype=np.int64)
    for i in range(n):
        for s in range(7):
            t = base[s] + draw(jitter[s])
            miss = draw(10000) < miss_p[s]
            stall = draw(10000) < stall_p[s]
            extra = draw(60000)
            t += (100 + extra % 300) * miss + (20000 + extra) * stall
            x[i, s] = t
    total = x.sum(axis=1)

    def q(values, per10000):
        v = np.sort(np.asarray(values))
        k = max(1, -(-per10000 * len(v) // 10000))
        return int(v[k - 1])

    # Lindley recursion for the open-loop waits; W == 0 means the core was idle at the due time.
    w = np.zeros(n, dtype=np.int64)
    for i in range(1, n):
        w[i] = max(0, w[i - 1] + total[i - 1] - gap)
    resp = w + total
    kept = total[w == 0]
    # The same messages at one every 2,000 ns: Lindley again, and the mean of the stall-free ones.
    bw = np.zeros(n, dtype=np.int64)
    for i in range(1, n):
        bw[i] = max(0, bw[i - 1] + total[i - 1] - 2000)
    bresp = bw + total
    stalled = (x >= 20000).any(axis=1)
    plain = total[~stalled].mean()
    return {
        "Burst: load percent:": 100.0 * float(total.sum()) / (n * 2000),
        "Burst: messages that queued:": int((bw > 0).sum()),
        "Burst: responses over 10000 ns:": int((bresp > 10000).sum()),
        "Burst: p99 ns:": q(bresp, 9900),
        "Burst: response of the last message ns:": int(bresp[-1]),
        "Burst: last message that found the core idle:": int(np.flatnonzero(bw == 0).max()) + 1,
        "Burst: mean service without a stall ns:": float(plain),
        "Burst: messages to drain one 50000 ns stall:": 50000 / (2000 - plain),
        "Burst: messages between stalls on average:": n / int(stalled.sum()),
        "Mean tick-to-trade ns:": float(total.mean()),
        "p50 ns:": q(total, 5000),
        "p99 ns:": q(total, 9900),
        "p99.9 ns:": q(total, 9990),
        "Max ns:": int(total.max()),
        "rx p99 ns": q(x[:, 0], 9900),
        "strategy p99 ns": q(x[:, 3], 9900),
        "tx p99 ns": q(x[:, 6], 9900),
        "Messages with a stall:": int((x >= 20000).any(axis=1).sum()),
        "Load percent:": 100.0 * float(total.sum()) / (n * gap),
        "Messages that queued:": int((w > 0).sum()),
        "Open-loop p99 ns:": q(resp, 9900),
        "Open-loop p99.9 ns:": q(resp, 9990),
        "Open-loop responses over 10000 ns:": int((resp > 10000).sum()),
        "Closed-loop samples kept:": int(len(kept)),
        "Closed-loop p99 ns:": q(kept, 9900),
        "Closed-loop samples over 10000 ns:": int((kept > 10000).sum()),
    }


def _independent_35_2():
    import struct

    frames = []
    t0 = 34200000000000

    def common(kind, ts):
        return struct.pack(">cHH", kind, 7, 0) + ts.to_bytes(6, "big")

    def frame(seq, body):
        frames.append(struct.pack(">QH", seq, len(body)) + body)

    def add(seq, ts, ref, side, shares, price):
        frame(seq, common(b"A", ts) + struct.pack(">QcI8sI", ref, side, shares, b"CDRN    ", price))

    def execd(seq, ts, ref, shares, match):
        frame(seq, common(b"E", ts) + struct.pack(">QIQ", ref, shares, match))

    add(1, t0 + 1000, 1001, b"B", 300, 1012500)
    add(2, t0 + 2000, 1002, b"B", 200, 1012400)
    add(3, t0 + 3000, 1003, b"S", 400, 1012700)
    add(4, t0 + 4000, 1004, b"S", 100, 1012600)
    execd(5, t0 + 5000, 1004, 100, 1)
    frame(6, common(b"X", t0 + 6000) + struct.pack(">QI", 1003, 150))
    execd(7, t0 + 7000, 1001, 120, 2)
    frame(8, common(b"D", t0 + 8000) + struct.pack(">Q", 1002))
    execd(7, t0 + 7000, 1001, 120, 2)
    wire = b"".join(frames)

    def fnv1a(data, h=0xCBF29CE484222325):
        for byte in data:
            h = ((h ^ byte) * 0x100000001B3) % (1 << 64)
        return h

    def run(check):
        book, executed, applied, dups, expected, pos = {}, 0, 0, 0, 1, 0
        while pos < len(wire):
            seq, n = struct.unpack_from(">QH", wire, pos)
            msg = wire[pos + 10: pos + 10 + n]
            pos += 10 + n
            if check and seq < expected:
                dups += 1
                continue
            expected = seq + 1
            kind = msg[:1]
            ref = struct.unpack_from(">Q", msg, 11)[0]
            if kind == b"A":
                side, shares, _, price = struct.unpack_from(">cI8sI", msg, 19)
                book[ref] = [side[0], shares, price]
            elif kind in (b"E", b"X"):
                q = struct.unpack_from(">I", msg, 19)[0]
                book[ref][1] -= q
                executed += q if kind == b"E" else 0
                if book[ref][1] == 0:
                    del book[ref]
            elif kind == b"D":
                del book[ref]
            applied += 1
        fields = []
        for ref in sorted(book):
            side, shares, price = book[ref]
            fields += [ref, side, shares, price]
        fields.append(executed)
        h = fnv1a(b"".join(v.to_bytes(8, "little") for v in fields))
        return book, executed, applied, dups, h

    book, executed, applied, dups, h = run(True)
    _, ex_naive, ap_naive, _, h_naive = run(False)
    bids = [v for v in book.values() if v[0] == ord("B")]
    asks = [v for v in book.values() if v[0] == ord("S")]
    top_bid = max(p for _, _, p in bids)
    top_ask = min(p for _, _, p in asks)
    # Tail loss: the wire ends just before frame 8 (the delete of 1002 and the repeated frame 7).
    full_wire = wire
    wire = b"".join(frames[:7])
    t_book, _, t_applied, t_dups, t_hash = run(True)
    wire = full_wire
    t_bids = [v for v in t_book.values() if v[0] == ord("B")]
    t_top = max(p for _, _, p in t_bids)
    return {
        "Tail loss: frames on the wire:": 7,
        "Tail loss: frames applied:": t_applied,
        "Tail loss: duplicates dropped:": t_dups,
        "Tail loss: live orders:": len(t_book),
        "Tail loss: best bid:": sum(s for _, s, p in t_bids if p == t_top),
        "Tail loss: order 1002 still live at": t_book[1002][1],
        "Tail loss: state hash equals the correct fold:": int(t_hash == h),
        "Tail loss: next sequence number expected:": max(struct.unpack_from(">Q", f)[0] for f in frames[:7]) + 1,
        "Bytes on the wire:": len(wire),
        "Wire FNV-1a:": fnv1a(wire),
        "Frames applied:": applied,
        "Duplicates dropped:": dups,
        "Live orders:": len(book),
        "Best bid:": sum(s for _, s, p in bids if p == top_bid),
        "Best ask:": sum(s for _, s, p in asks if p == top_ask),
        "Executed shares:": executed,
        "State hash:": h,
        "Naive frames applied:": ap_naive,
        "Naive executed shares:": ex_naive,
        "Naive state hash:": h_naive,
    }


def _independent_35_3():
    # An independent simulation of the same bounded queue and the same interleaving.
    cap = 4
    seq = list(range(cap))
    val = [0] * cap
    shared = {"enq": 0, "deq": 0}
    stats = dict(ok=0, fail=0, full=0, empty=0, blocked=0)
    out = []
    schedule = "".join(["AABB", "BA", "AB", "A", "B", "BB", "A", "A", "CCC" * 3, "AAA", "C", "C", "B", "CCC" * 2, "BBB", "CCC"])

    def make(items, producer):
        return {"pc": "load", "pos": 0, "k": 0, "items": items, "producer": producer}

    threads = {"A": make([11, 12, 13], True), "B": make([21, 22, 23], True), "C": make([None] * 6, False)}
    for name in schedule:
        t = threads[name]
        key = "enq" if t["producer"] else "deq"
        if t["pc"] == "load":
            t["pos"] = shared[key]
            want = t["pos"] if t["producer"] else t["pos"] + 1
            have = seq[t["pos"] % cap]
            if have == want:
                t["pc"] = "claim"
            elif have < want and t["producer"]:
                stats["full"] += 1
            elif have < want:
                stats["empty"] += 1
                if any(seq[p % cap] == p + 1 for p in range(shared["deq"] + 1, shared["enq"])):
                    stats["blocked"] += 1
        elif t["pc"] == "claim":
            if shared[key] == t["pos"]:
                shared[key] += 1
                stats["ok"] += 1
                t["pc"] = "finish"
            else:
                stats["fail"] += 1
                t["pc"] = "load"
        elif t["pc"] == "finish":
            i = t["pos"] % cap
            if t["producer"]:
                val[i] = t["items"][t["k"]]
                seq[i] = t["pos"] + 1
            else:
                out.append(val[i])
                seq[i] = t["pos"] + cap
            t["k"] += 1
            t["pc"] = "done" if t["k"] == len(t["items"]) else "load"
    # ABA: compare the whole (tag, index) word, or only the index.
    nxt = {3: 5, 5: 7}
    t1_tag, t1_idx, t1_next = 0, 3, nxt[3]
    head_tag, head_idx = 3, 3          # after T2 pops 3 and 5 and pushes 3 (next 7)
    nxt[3] = 7
    plain_ok = head_idx == t1_idx
    tagged_ok = (head_tag, head_idx) == (t1_tag, t1_idx)
    retry_idx = nxt[head_idx]
    # A narrow tag: replay T2's 65,536 pops and pushes on a dict-based free list, count the
    # changes, and compare (tag mod 2^w, index) with what T1 read before its pause.
    ops = [("pop", None)] * 3 + [("push", 3)] + [("pop", None), ("push", 3)] * 32766
    links, top, changes, held = {3: 5, 5: 7, 7: None}, 3, 0, set()
    t1_read = (0, 3, links[3])
    for op, slot in ops:
        if op == "pop":
            held.add(top)
            top = links[top]
        else:
            links[slot] = top
            held.discard(slot)
            top = slot
        changes += 1
    ok16 = (changes % 2**16, top) == t1_read[:2]
    ok32 = (changes % 2**32, top) == t1_read[:2]
    walk, offered = (t1_read[2] if ok16 else top), 0
    while walk is not None:
        offered += walk in held
        walk = links[walk]
    return {
        "Changes made by T2 during the pause:": changes,
        "16-bit tag after those changes:": changes % 2**16,
        "16-bit tag CAS succeeded:": int(ok16),
        "16-bit head now points at slot:": t1_read[2] if ok16 else top,
        "Slots in use that the free list now offers:": offered,
        "32-bit tag after those changes:": changes % 2**32,
        "32-bit tag CAS succeeded:": int(ok32),
        "Pause that wraps a 16-bit tag at 10 million changes/s (ms):": 2**16 / 1e7 * 1e3,
        "Pause that wraps a 32-bit tag at 10 million changes/s (s):": 2**32 / 1e7,
        "Schedule steps:": len(schedule),
        "Items consumed:": len(out),
        "Position-weighted checksum:": sum((i + 1) * v for i, v in enumerate(out)),
        "Successful CAS:": stats["ok"],
        "Failed CAS (retried):": stats["fail"],
        "Producer saw full:": stats["full"],
        "Consumer saw empty:": stats["empty"],
        "Empty although a later slot was ready:": stats["blocked"],
        "Untagged CAS succeeded:": int(plain_ok),
        "Untagged head now points at slot:": t1_next if plain_ok else head_idx,
        "Tagged CAS succeeded:": int(tagged_ok),
        "Tag returned by the failed CAS:": head_tag,
        "Tagged head now points at slot:": retry_idx,
        "Tag after the retry:": head_tag + 1,
    }


def _independent_35_4():
    import itertools
    import math

    def speedup(p, n, c=0.0):
        return 1 / ((1 - p) + p / n + c * (n - 1))

    def interleave(incs):
        # Each thread's program is a list of (op) for incs increments; A takes the chosen positions.
        prog = ["load", "add", "store"] * incs
        steps = 6 * incs
        finals = []
        for chosen in itertools.combinations(range(steps), 3 * incs):
            mem, reg, pc = 0, {"A": 0, "B": 0}, {"A": 0, "B": 0}
            for k in range(steps):
                who = "A" if k in chosen else "B"
                op = prog[pc[who]]
                pc[who] += 1
                if op == "load":
                    reg[who] = mem
                elif op == "add":
                    reg[who] += 1
                else:
                    mem = reg[who]
            finals.append(mem)
        return finals

    one, two = interleave(1), interleave(2)
    best = max(range(1, 129), key=lambda n: speedup(0.99, n, 0.0005))
    out = {
        "Amdahl p=0.90, n=8:": speedup(0.90, 8),
        "Amdahl p=0.90, n=64:": speedup(0.90, 64),
        "Amdahl p=0.99, n=16:": speedup(0.99, 16),
        "Amdahl p=0.99, n=32:": speedup(0.99, 32),
        "Amdahl p=0.99, n=64:": speedup(0.99, 64),
        "Efficiency p=0.99, n=64:": speedup(0.99, 64) / 64,
        "USL coherency cost c:": 0.0005,
        "USL p=0.99, n=16:": speedup(0.99, 16, 0.0005),
        "USL p=0.99, n=32:": speedup(0.99, 32, 0.0005),
        "USL p=0.99, n=64:": speedup(0.99, 64, 0.0005),
        "Optimum n* = sqrt(p/c):": math.sqrt(0.99 / 0.0005),
        "Best whole core count:": best,
        "Speedup there:": speedup(0.99, best, 0.0005),
        "Speedup one core more:": speedup(0.99, best + 1, 0.0005),
        "Interleavings, one increment each:": len(one),
        "Interleavings that lose an update:": sum(x < 2 for x in one),
        "Interleavings, two increments each:": len(two),
        "Final value 2:": two.count(2),
        "Final value 3:": two.count(3),
        "Final value 4:": two.count(4),
        "Schedules, 4 threads x 3 steps:": math.factorial(12) // math.factorial(3) ** 4,
        "Schedules, 2 threads x 30 steps:": math.comb(60, 30),
    }
    # Underestimated serial fraction: the job is really 97% parallel, not 99%.
    target = speedup(0.99, 32)
    out["True p=0.97, n=8:"] = speedup(0.97, 8)
    out["True p=0.97, n=64:"] = speedup(0.97, 64)
    out["Shortfall at 64 cores percent:"] = (1 - speedup(0.97, 64) / speedup(0.99, 64)) * 100
    out["Cores the true job needs for the planned 32-core speedup:"] = math.ceil(0.97 / (1 / target - 0.03))
    # Inverting S_c(n) gives the implied serial fraction (1 - p) + c n in closed form.
    for n in (8, 32):
        out[f"Implied serial fraction, true job, n={n}:"] = 1 - 0.97
        out[f"Implied serial fraction, USL job, n={n}:"] = (1 - 0.99) + 0.0005 * n
    for rho in (0.50, 0.80, 0.90, 0.99):
        out[f"M/M/1 rho={rho:.2f} mean response microseconds:"] = 1 / (1 - rho)
        out[f"M/M/1 rho={rho:.2f} mean wait microseconds:"] = rho / (1 - rho)
        out[f"M/M/1 rho={rho:.2f} p99 response microseconds:"] = -math.log(0.01) / (1 - rho)
    return out


def _independent_35_5():
    import math

    state = 35005
    mask = (1 << 64) - 1

    def draw(m):
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & mask
        return (state >> 33) % m

    products = []
    for _ in range(4096):
        lots = draw(2001) - 1000
        px = 50000 + draw(150000)
        draw(11)
        products.append(lots * px)
    total = sum(products)
    h = 14695981039346656037
    for v in products:
        for byte in (v & mask).to_bytes(8, "little"):
            h = ((h ^ byte) * 1099511628211) & mask
    notional = [v / 10000.0 for v in products]
    seq = 0.0
    for x in notional:
        seq += x
    lanes = [0.0] * 8
    for i, x in enumerate(notional):
        lanes[i % 8] += x
    vec = ((lanes[0] + lanes[1]) + (lanes[2] + lanes[3])) + ((lanes[4] + lanes[5]) + (lanes[6] + lanes[7]))

    def segments(stride):
        return len({t * stride // 32 for t in range(32)})

    peak, bw = 1000.0, 100.0

    def att(flops, nbytes):
        return min(peak, bw * flops / nbytes)

    n, m, big = 10**6, 64, 512
    ridge_n = next(k for k in range(1, 1000) if 2 * k**3 >= 10 * 24 * k**2)
    xfer = 72 // 12
    breakeven = math.ceil(20000 / (400 - 10 - xfer))
    gpu = lambda b: 20000 + b * (10 + xfer)
    # A 16-core CPU baseline with perfect scaling: 400 / 16 ns per item.
    cpu16 = 400 / 16
    save16 = cpu16 - 10 - xfer
    be16 = math.ceil(20000 / save16)
    return {
        "CPU baseline on 16 cores, ns per item:": cpu16,
        "16-core baseline: saving per item ns:": save16,
        "16-core baseline: break-even batch size:": be16,
        "16-core baseline: batch 100 GPU speedup:": 100 * cpu16 / gpu(100),
        "16-core baseline: batch 10000 GPU speedup:": 10000 * cpu16 / gpu(10000),
        "16-core baseline: fill wait at break-even ns:": (be16 - 1) * 2000,
        "Fewest CPU cores at which the GPU never breaks even:": next(k for k in range(1, 1000) if 400 / k <= 10 + xfer),
        "Net exposure, AoS (lot-ticks):": total,
        "Net exposure, SoA (lot-ticks):": total,
        "Checksum of the products:": h,
        "Exact total from integers:": total / 10000,
        "Double sums equal:": int(seq == vec),
        "Sequential minus eight-lane:": seq - vec,
        "Warp segments, SoA field:": segments(8),
        "Warp segments, AoS field:": segments(32),
        "Load efficiency AoS percent:": 100 * 256 / (segments(32) * 32),
        "OI dot:": 2 * n / (16 * n),
        "Attainable GFLOP/s daxpy:": att(2 * n, 24 * n),
        "OI matmul 64, full reuse:": 2 * m**3 / (24 * m * m),
        "Attainable GFLOP/s matmul 64, full reuse:": att(2 * m**3, 24 * m * m),
        "OI matmul 64, no reuse:": 2 * m**3 / (16 * m**3 + 8 * m * m),
        "Attainable GFLOP/s matmul 512, full reuse:": att(2 * big**3, 24 * big * big),
        "Smallest compute-bound matmul n:": ridge_n,
        "Break-even batch size:": breakeven,
        "Batch 1:": 400 / gpu(1),
        "Batch 100:": 40000 / gpu(100),
        "Batch 10000:": 4000000 / gpu(10000),
        "First-tick latency via GPU ns:": (breakeven - 1) * 2000 + gpu(breakeven),
        "Occupancy percent:": 100 * (5 * 256 // 32) / (2048 // 32),
    }


def _independent_35_6():
    def runs(xs):
        # number of maximal runs of consecutive integers in a sorted list
        return sum(1 for i, x in enumerate(xs) if i == 0 or xs[i - 1] != x - 1)

    from collections import Counter

    line_a = [1, 2, 3, 5, 6, 7, 7, 9, 10, 11, 14, 15]
    line_b = [1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 15, 15]
    arrivals = [s for pair in zip(line_a, line_b) for s in pair]
    nxt, held, out, dups = 1, set(), [], 0
    for s in arrivals:
        if s < nxt or s in held:
            dups += 1
        else:
            held.add(s)
            while nxt in held:
                held.remove(nxt)
                out.append(nxt)
                nxt += 1
    lost_both = set(range(1, 16)) - set(line_a) - set(line_b)

    script = [(0, 0, -1), (0, 1, 0), (1, 0, -1), (1, 2, 0), (2, 0, -1), (2, 1, 1),
              (1, 1, 2), (1, 2, 1), (2, 2, 2), (0, 0, -1), (2, 1, 3), (0, 2, 3)]
    n = len(script)
    clock, tm, send_of, stamp = [0, 0, 0], {}, {}, []
    for e, (p, kind, m) in enumerate(script):
        clock[p] = max(clock[p], tm[m]) + 1 if kind == 2 else clock[p] + 1
        if kind == 1:
            tm[m], send_of[m] = clock[p], e
        stamp.append(clock[p])
    # happened-before as the transitive closure of process order and message edges
    hb = [[False] * n for _ in range(n)]
    for a in range(n):
        for b in range(a + 1, n):
            if script[a][0] == script[b][0]:
                hb[a][b] = True
    for m, s in send_of.items():
        r = next(e for e, ev in enumerate(script) if ev[1] == 2 and ev[2] == m)
        hb[s][r] = True
    for k in range(n):
        for a in range(n):
            for b in range(n):
                hb[a][b] = hb[a][b] or (hb[a][k] and hb[k][b])
    pairs = [(a, b) for a in range(n) for b in range(a + 1, n)]
    ordered = sum(hb[a][b] or hb[b][a] for a, b in pairs)
    conc = [(a, b) for a, b in pairs if not hb[a][b] and not hb[b][a]]
    # Clock Condition check: a -> b implies C(a) < C(b)
    assert all(stamp[a] < stamp[b] for a in range(n) for b in range(n) if hb[a][b])
    total = sorted(range(n), key=lambda e: (stamp[e], script[e][0]))

    sym = [0, 1, 2, 3, 0, 0, 1, 3, 3, 0]
    px = [1000, 2000, 3000, 4000, 1001, 1002, 2001, 4001, 4002, 1003]
    ends = Counter(s % 3 for s in sym)
    committed = [2, 1, 1]
    latest = {s: p for s, p in zip(sym, px)}
    offsets = [12, -8, 35, 41, -60, 88, 120, 95, -15, -130, 22, 5]
    out_d = {
        "Missing numbers on line A alone:": len(set(range(1, 16)) - set(line_a)),
        "Gaps on line A alone:": runs(sorted(set(range(1, 16)) - set(line_a))),
        "Missing numbers on line B alone:": len(set(range(1, 16)) - set(line_b)),
        "Gaps on line B alone:": runs(sorted(set(range(1, 16)) - set(line_b))),
        "Arbitrated: delivered in order:": len(out),
        "Arbitrated: duplicates dropped:": dups,
        "Arbitrated: held behind a gap:": len(held),
        "First sequence number to recover:": nxt,
        "Sequence numbers lost on both lines:": len(lost_both),
        "Delivered after one retransmission:": len(out) + 1 + len(held),
        "Pairs ordered by happened-before:": ordered,
        "Concurrent pairs:": len(conc),
        "Concurrent pairs with different Lamport times:": sum(stamp[a] != stamp[b] for a, b in conc),
        "Total consumer lag:": sum(ends[p] - committed[p] for p in range(3)),
        "Updates after conflation:": len(latest),
        "Samples beyond the limit:": sum(abs(o) > 100 for o in offsets),
        "Largest absolute offset, microseconds:": max(abs(o) for o in offsets),
    }
    for e in range(n):
        out_d[f"Event {e} on P{script[e][0]}, Lamport time:"] = stamp[e]
    for pos, e in enumerate(total):
        out_d[f"Position {pos}:"] = e
    for p in range(3):
        out_d[f"Partition {p} consumer lag:"] = ends[p] - committed[p]
    for s in range(4):
        out_d[f"Conflated latest price, symbol {s}:"] = latest[s]
    # Two compliant clocks: a quote stamped on the feed host (+95 us), and the order it triggers
    # 40 us later stamped on the gateway (-60 us). Stamp = true time + offset.
    quote_true, order_true = 0, 40
    quote_stamp, order_stamp = quote_true + offsets[7], order_true + offsets[4]
    out_d["Feed host offset, microseconds:"] = offsets[7]
    out_d["Gateway offset, microseconds:"] = offsets[4]
    out_d["Disagreement between the two clocks, microseconds:"] = offsets[7] - offsets[4]
    out_d["Stamped order time minus quote time, microseconds:"] = order_stamp - quote_stamp
    out_d["Largest disagreement of two clocks within the limit, microseconds:"] = 100 - (-100)
    return out_d


def _independent_35_7():
    n_srv, maj = 5, 3
    logs = [[] for _ in range(n_srv)]          # list of terms, index 0 = entry 1
    term = [1] * n_srv
    voted = [0] * n_srv
    leader = {0}
    side = [0] * n_srv
    commit = [0] * n_srv
    match = {}
    dropped = 0

    def bump(node, t):
        if t > term[node]:
            term[node], voted[node] = t, None
            leader.discard(node)

    def advance(l):
        for k in range(len(logs[l]), commit[l], -1):
            if logs[l][k - 1] != term[l]:
                continue
            acks = 1 + sum(match.get((l, j), 0) >= k for j in range(n_srv) if j != l)
            if acks >= maj:
                commit[l] = k
                return

    def repl(l, f, upto):
        nonlocal dropped
        if side[l] != side[f]:
            return 0
        bump(f, term[l])
        mine = logs[f]
        for i in range(upto):
            if i < len(mine) and mine[i] != logs[l][i]:
                dropped += len(mine) - i
                del mine[i:]
            if i >= len(mine):
                mine.append(logs[l][i])
        match[(l, f)] = upto
        advance(l)
        commit[f] = max(commit[f], min(commit[l], upto))
        return 1

    def last(s):
        return (logs[s][-1] if logs[s] else 0, len(logs[s]))

    def elect(c):
        term[c] += 1
        voted[c] = c
        leader.discard(c)
        votes = 1
        for v in range(n_srv):
            if v == c or side[v] != side[c]:
                continue
            bump(v, term[c])
            if voted[v] is None and last(c) >= last(v):
                voted[v] = c
                votes += 1
        if votes >= maj:
            leader.add(c)
            for j in range(n_srv):
                match[(c, j)] = 0
        return votes

    out = {}
    logs[0] += [1, 1, 1]
    out["Step  1"] = commit[0]
    repl(0, 1, 2); out["Step  2"] = commit[0]
    repl(0, 2, 3); out["Step  3"] = commit[0]
    repl(0, 3, 3); out["Step  4"] = commit[0]
    side[2] = side[3] = side[4] = 1
    logs[0] += [1, 1]
    repl(0, 1, 5); out["Step  7"] = commit[0]
    out["Message from S0 to S2 delivered:"] = repl(0, 2, 5)
    out["Entries on S0 not committed:"] = len(logs[0]) - commit[0]
    out["Votes for S4 (empty log):"] = elect(4)
    out["Votes for S2:"] = elect(2)
    out["Step 10"] = commit[2]
    logs[2].append(term[2])
    repl(2, 3, 4); out["Step 12"] = commit[2]
    repl(2, 4, 4); out["Step 13"] = commit[2]
    out["Servers that believe they lead:"] = len(leader)
    side[2] = side[3] = side[4] = 0
    repl(2, 0, 4); repl(2, 1, 4)
    out["Step 16"] = commit[2]
    out["Uncommitted entries discarded:"] = dropped
    out["All five logs identical:"] = int(all(lg == logs[2] for lg in logs))
    out["Final log terms on S0:"] = logs[0][3]

    state = 20201001
    mask = (1 << 64) - 1

    def uniform(lo, hi):
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & mask
        return lo + (state >> 33) % (hi - lo)

    def failover(hb, lo, hi, rtt):
        crash = uniform(0, hb)
        start, rounds = 0, 0
        for _ in range(20):
            ts = sorted(start + uniform(lo, hi) for _ in range(4))
            rounds += 1
            if ts[1] - ts[0] >= rtt // 2:
                return ts[0] + rtt - crash, rounds
            start = ts[0]
        return -1, rounds

    res = [failover(50000, 150000, 300000, 5000) for _ in range(10000)]
    times = sorted(t for t, _ in res)
    out["Randomized timeout: elections contested:"] = sum(r > 1 for _, r in res)
    out["Randomized timeout: extra election rounds:"] = sum(r - 1 for _, r in res)
    out["Randomized timeout: min failover, microseconds:"] = times[0]
    out["Randomized timeout: mean failover, microseconds:"] = sum(times) // 10000
    out["Randomized timeout: p50 failover, microseconds:"] = times[4999]
    out["Randomized timeout: p99 failover, microseconds:"] = times[9899]
    out["Randomized timeout: max failover, microseconds:"] = times[-1]
    fixed = failover(50000, 200000, 200001, 5000)
    out["Fixed 200 ms timeout: converged:"] = int(fixed[0] >= 0)
    for n in (3, 5, 7):
        out[f"Servers {n}:"] = (n - 1) // 2
    # 10,000 crashes from the same seed, 50 ms round trip.
    state = 20201001
    slow = [failover(50000, 150000, 300000, 50000) for _ in range(10000)]
    ok = sorted(t for t, _ in slow if t >= 0)
    out["Round trip 50 ms: elections contested:"] = sum(r > 1 for _, r in slow)
    out["Round trip 50 ms: extra election rounds:"] = sum(r - 1 for _, r in slow)
    out["Round trip 50 ms: failovers that never converged:"] = sum(t < 0 for t, _ in slow)
    out["Round trip 50 ms: mean failover, microseconds:"] = sum(ok) // len(ok)
    out["Round trip 50 ms: p50 failover, microseconds:"] = ok[-(-len(ok) // 2) - 1]
    out["Round trip 50 ms: p99 failover, microseconds:"] = ok[-(-99 * len(ok) // 100) - 1]
    out["Round trip 50 ms: max failover, microseconds:"] = ok[-1]
    out["Round trip 50 ms: shortest timeout over round trip:"] = 150000 // 50000
    return out


def _independent_35_8():
    import struct
    import zlib

    FILL, MARK = 1, 2
    ev = [(MARK, 0, 0, 10125, 34200), (MARK, 1, 0, 5010, 34201), (MARK, 2, 0, 20000, 34202),
          (FILL, 0, 300, 10120, 34260), (FILL, 1, -200, 5012, 34300),
          (FILL, 2, 100, 2000150, 36000), (MARK, 0, 0, 1013000, 36001), (FILL, 0, -100, 1013500, 39600),
          (FILL, 1, 500, 500800, 43200), (MARK, 1, 0, 501000, 43201), (FILL, 2, -50, 2001000, 50400),
          (FILL, 0, 200, 1012800, 54000), (MARK, 2, 0, 2000500, 54001), (FILL, 1, -300, 501200, 55800),
          (FILL, 0, -400, 1013900, 57000), (MARK, 0, 0, 1014000, 57001), (FILL, 2, 150, 2000700, 57300),
          (FILL, 1, 100, 501100, 57540), (FILL, 0, 100, 1014100, 57599), (FILL, 2, -200, 2000900, 57600)]
    recs = []
    for i, (typ, ins, qty, px, t) in enumerate(ev):
        body = struct.pack(">BBIBiIQ", 1 if i < 5 else 2, typ, i + 1, ins, qty, px, t * 10**9)
        recs.append(body + struct.pack(">I", zlib.crc32(body)))
    journal = b"".join(recs)

    def run(data, upto, mode, wall=72000 * 10**9):
        st = {"pos": [0, 0, 0], "mark": [0, 0, 0], "cash": 0, "fees": 0, "seq": 0, "n": 0}
        bad = 0
        for i in range(upto):
            r = data[27 * i: 27 * i + 27]
            if len(r) < 27 or zlib.crc32(r[:23]) != struct.unpack(">I", r[23:])[0]:
                bad = i + 1
                break
            ver, typ, seq, ins, qty, px, t = struct.unpack(">BBIBiIQ", r[:23])
            if ver == 1:
                px *= 100
            if typ == FILL:
                st["pos"][ins] += qty
                st["cash"] -= qty * px
                if mode == 0:
                    now = t
                elif mode == 1:
                    now = t + 1_500_000_000
                else:
                    wall += 1_000_000
                    now = wall
                if now >= 57600 * 10**9:
                    st["fees"] += 50 * abs(qty)
            else:
                st["mark"][ins] = px
            st["seq"], st["n"] = seq, st["n"] + 1
        return st, bad

    def h(st):
        fields = st["pos"] + st["mark"] + [st["cash"], st["fees"], st["seq"], st["n"]]
        x = 14695981039346656037
        for f in fields:
            for b in (f & (2**64 - 1)).to_bytes(8, "little"):
                x = ((x ^ b) * 1099511628211) % 2**64
        return x

    full, _ = run(journal, 20, 0)
    flipped = bytearray(journal)
    flipped[12 * 27 + 9] ^= 0x04
    c1, bad1 = run(bytes(flipped), 20, 0)
    c2, bad2 = run(journal[:-11], 20, 0)
    live, _ = run(journal, 20, 1)
    later, _ = run(journal, 20, 2)
    at15, _ = run(journal, 15, 0)
    # Power lost before an fsync covered records 19 and 20: the file holds 18 whole records.
    lost, bad3 = run(journal[:18 * 27], len(journal[:18 * 27]) // 27, 0)
    return {
        "Unsynced tail: records recovered:": lost["n"],
        "Unsynced tail: first bad record:": bad3,
        "Unsynced tail: positions:": lost["pos"][2],
        "Unsynced tail: late-fill fees (ticks):": lost["fees"],
        "Unsynced tail: hash equals the full rebuild:": int(h(lost) == h(full)),
        "Unsynced tail: last sequence recovered:": lost["seq"],
        "Unsynced tail: acknowledged events missing:": 20 - lost["n"],
        "Journal bytes:": len(journal),
        "CRC-32 of the whole journal:": zlib.crc32(journal),
        "Full replay: state hash:": h(full),
        "Snapshot plus replay: state hash:": h(full),
        "Positions:": full["pos"][2],
        "Cash (lot-ticks):": full["cash"],
        "Late-fill fees (ticks):": full["fees"],
        "As of event 15, position in instrument 0:": at15["pos"][0],
        "Bit flip: first bad record:": bad1,
        "Bit flip: records recovered:": c1["n"],
        "Torn write: first bad record:": bad2,
        "Torn write: records recovered:": c2["n"],
        "Clock-reading handler, live run: fees (ticks):": live["fees"],
        "Clock-reading handler, replay: fees (ticks):": later["fees"],
        "Clock-reading handler: live and replay hashes equal:": int(h(live) == h(later)),
        "Journaled-time handler: fees (ticks):": full["fees"],
    }


def _independent_35_9():
    import struct

    M64 = (1 << 64) - 1
    state = 20120801

    def draw(m):
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & M64
        return (state >> 33) % m

    # 1. the wire
    msgs, shadow, nxt = [], {}, 1
    for n in range(1, 241):                    # message numbers from 1
        live = [r for r in sorted(shadow) if shadow[r][2] > 0]
        act = draw(100)
        if n == 121:
            msgs.append(b"X" + struct.pack(">II", 0, 100))
            continue
        if len(live) < 6 or act < 45:
            side = b"B" if draw(2) else b"S"
            px = 1000000 - 100 * draw(8) if side == b"B" else 1000100 + 100 * draw(8)
            qty = 100 * (1 + draw(5))
            msgs.append(b"A" + struct.pack(">I", nxt) + side + struct.pack(">II", qty, px))
            shadow[nxt] = [side, px, qty]
            nxt += 1
        else:
            r = live[draw(len(live))]
            if act < 85:
                q = min(100, shadow[r][2]) if act < 65 else shadow[r][2]
                msgs.append((b"X" if act < 65 else b"E") + struct.pack(">II", r, q))
                shadow[r][2] -= q
            else:
                msgs.append(b"D" + struct.pack(">I", r))
                shadow[r][2] = 0

    def run(max_pos):
        book, counts, bad = {}, {"A": 0, "X": 0, "E": 0, "D": 0}, 0
        pos = cash = severe = 0
        killed = 0
        decisions, rej = [], {1: 0, 2: 0, 3: 0, 4: 0}
        for n, m in enumerate(msgs, start=1):
            t = chr(m[0])
            ref = struct.unpack(">I", m[1:5])[0]
            if t == "A":
                book[ref] = [chr(m[5]), struct.unpack(">I", m[6:10])[0], struct.unpack(">I", m[10:14])[0]]
                counts["A"] += 1
            elif t in "XE":
                q = struct.unpack(">I", m[5:9])[0]
                if ref not in book or q > book[ref][1]:
                    bad += 1
                else:
                    book[ref][1] -= q
                    counts[t] += 1
                    if book[ref][1] == 0:
                        del book[ref]
            elif t == "D":
                del book[ref]
                counts["D"] += 1
            if n % 6:
                continue
            bids = [o for o in book.values() if o[0] == "B"]
            asks = [o for o in book.values() if o[0] == "S"]
            if not bids or not asks:
                continue
            bid = max(o[2] for o in bids)
            ask = min(o[2] for o in asks)
            bq = sum(o[1] for o in bids if o[2] == bid)
            aq = sum(o[1] for o in asks if o[2] == ask)
            buy = bq > aq
            qty, px, mid = 100, (ask if buy else bid), (bid + ask) // 2
            if n == 96:
                px //= 100
            if n == 156:
                qty = 5000
            if killed:
                d = 4
            elif abs(px - mid) * 10000 > mid * 50:
                d = 1
            elif qty > 1000:
                d = 2
            elif abs(pos + (qty if buy else -qty)) > max_pos:
                d = 3
            else:
                d = 0
            if d == 0:
                pos += qty if buy else -qty
                cash -= (qty if buy else -qty) * px
            else:
                rej[d] += 1
                if d in (1, 2):
                    severe += 1
                    if severe >= 2:
                        killed = n
            decisions.append((buy, qty, px, d))
        return dict(book=book, counts=counts, bad=bad, pos=pos, cash=cash, killed=killed,
                    decisions=decisions, rej=rej, bid=bid, ask=ask, bq=bq, aq=aq)

    base = run(300)
    alt = run(400)

    def late(delay, count_open):
        # Each accepted order fills `delay` messages later; the check sees filled shares only,
        # or filled shares plus open orders. Returns the counts and the true exposure path.
        book, filled, queue, severe, killed = {}, 0, [], 0, False
        accepted, pos_rejects, breach, peak = 0, 0, None, 0
        for n, m in enumerate(msgs, start=1):
            t, ref = chr(m[0]), struct.unpack(">I", m[1:5])[0]
            if t == "A":
                book[ref] = [chr(m[5]), struct.unpack(">I", m[6:10])[0], struct.unpack(">I", m[10:14])[0]]
            elif t in "XE":
                q = struct.unpack(">I", m[5:9])[0]
                if ref in book and q <= book[ref][1]:
                    book[ref][1] -= q
                    if book[ref][1] == 0:
                        del book[ref]
            elif t == "D":
                del book[ref]
            filled += sum(q for due, q in queue if due <= n)
            queue = [(due, q) for due, q in queue if due > n]
            if n % 6:
                continue
            bids = [o for o in book.values() if o[0] == "B"]
            asks = [o for o in book.values() if o[0] == "S"]
            if not bids or not asks:
                continue
            bid, ask = max(o[2] for o in bids), min(o[2] for o in asks)
            buy = sum(o[1] for o in bids if o[2] == bid) > sum(o[1] for o in asks if o[2] == ask)
            qty, px, mid = (5000 if n == 156 else 100), (ask if buy else bid), (bid + ask) // 2
            px = px // 100 if n == 96 else px
            dq = qty if buy else -qty
            working = sum(q for _, q in queue)
            seen = filled + working if count_open else filled
            if killed:
                continue
            if abs(px - mid) * 10000 > mid * 50 or qty > 1000:
                severe += 1
                killed = severe >= 2
            elif abs(seen + dq) > 300:
                pos_rejects += 1
            else:
                accepted += 1
                if breach is None and abs(filled + working + dq) > 300:
                    breach = (n, filled, working)
                queue.append((n + delay, dq))
                peak = max(peak, abs(filled + working + dq))
        return accepted, pos_rejects, breach, peak, filled + sum(q for _, q in queue)

    stale, fixed = late(12, False), late(12, True)
    return {
        "Late fills: intents accepted:": stale[0],
        "Late fills: rejected, position limit:": stale[1],
        "Late fills: first breach at message:": stale[2][0],
        "Late fills: filled shares the check saw then:": stale[2][1],
        "Late fills: shares still working then:": stale[2][2],
        "Late fills: largest true position (shares):": stale[3],
        "Late fills: final position (shares):": stale[4],
        "Late fills, limit on position plus open orders: intents accepted:": fixed[0],
        "Late fills, limit on position plus open orders: largest true position (shares):": fixed[3],
        "Wire bytes:": sum(len(m) for m in msgs),
        "Messages:": len(msgs),
        "Adds, cancels, executions, deletes:": base["counts"]["D"],
        "Rejected market-data messages:": base["bad"],
        "Best bid:": base["bq"],
        "Best ask:": base["aq"],
        "Order intents:": len(base["decisions"]),
        "Accepted:": sum(d[3] == 0 for d in base["decisions"]),
        "Rejected, price band:": base["rej"][1],
        "Rejected, order size:": base["rej"][2],
        "Rejected, position limit:": base["rej"][3],
        "Rejected, kill switch engaged:": base["rej"][4],
        "Kill switch engaged at message:": base["killed"],
        "Replay: limits read from the journal:": 2,
        "Final position (shares):": base["pos"],
        "Cash (share-ticks):": base["cash"],
        "Journal bytes:": (1 + 13) + sum(len(m) + 1 for m in msgs) + 11 * len(base["decisions"]),
        "Replay with max position 400: mismatched decisions:":
            sum(a != b for a, b in zip(base["decisions"], alt["decisions"])) + abs(len(base["decisions"]) - len(alt["decisions"])),
    }


EXPECTED = {
    "35.1": _independent_35_1,
    "35.2": _independent_35_2,
    "35.3": _independent_35_3,
    "35.4": _independent_35_4,
    "35.5": _independent_35_5,
    "35.6": _independent_35_6,
    "35.7": _independent_35_7,
    "35.8": _independent_35_8,
    "35.9": _independent_35_9,
}


def _output(lesson, tmp_path):
    if lesson.get("codeLanguage") == "c":
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if compiler is None:
            pytest.skip("no C compiler")
        source = tmp_path / "worksheet.c"
        source.write_text(lesson["code"])
        binary = tmp_path / "worksheet"
        subprocess.run(
            [compiler, "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(binary), "-lm"],
            check=True,
            capture_output=True,
        )
        out = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=20).stdout
        assert out.strip() == lesson["expectedOutput"].strip()
        return out
    return run(lesson["code"], strategy_data(generate(DatasetParams(years=1)), 50))["stdout"]


@pytest.mark.parametrize("lesson_id", sorted(EXPECTED))
def test_worksheet_matches_independent_computation(lesson_id, tmp_path):
    lines = _output(LESSONS[lesson_id], tmp_path).splitlines()
    for label, expected in EXPECTED[lesson_id]().items():
        line = next((ln for ln in lines if ln.startswith(label)), None)
        assert line is not None, f"{lesson_id}: no line starts with {label!r}"
        printed = NUMBER.findall(line[len(label):])[-1]
        decimals = len(printed.split(".")[1]) if "." in printed and "e" not in printed.lower() else 0
        tolerance = max(0.5 * 10 ** -decimals + 1e-12, abs(expected) * 1e-9)
        assert abs(float(printed) - expected) <= tolerance, (lesson_id, label, printed, expected)


def test_course_shape():
    course = next(c for c in CATALOG if c["id"] == "hpc-trading-systems")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"35.{i}" for i in range(1, 10)]
    assert [m["part"] for m in course["modules"]] == ["1"] * 4 + ["2"] * 4 + ["3"]
    assert [e["kind"] for e in course["exams"]] == ["checkpoint", "checkpoint", "final"]
    assert course["exams"][-1]["moduleIds"] == ids
    keys = [q["answer"] for m in course["modules"] for q in m["exercises"]]
    keys += [q["answer"] for e in course["exams"] for q in e["questions"]]
    # The builder places keys by a hash of the prompt, so no position dominates.
    assert max(keys.count(i) for i in range(3)) <= 0.6 * len(keys)
    for m in course["modules"]:
        assert 2 <= len(m["references"]) <= 12
        assert m["realWorld"]["caseId"]
        assert len(m["terms"]) >= 2
