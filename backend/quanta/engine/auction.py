"""The C++ call-auction uncross (backend/engine/src/auction.cpp, `qs_auction_uncross`).

`quanta.domain.marketsim.auction.uncross` calls it; that module's
`reference_uncross` is the Python original it reproduces exactly, and
backend/tests/test_market_auction.py compares the two on random books.
"""

from __future__ import annotations

import numpy as np

from quanta.engine import check, library

RULES = ("", "volume", "imbalance", "pressure", "reference")


def uncross(rows: list[tuple[int, int, int, int, int]], tick: int, reference: int):
    """Uncross a call book given as (key, side, quantity, price or 0 for market, owner) rows.

    Returns (price or None, volume, imbalance, rule, allocations, pairs, residual):
    allocations and residual as (key, quantity) lists, pairs as (buy, sell, quantity).
    """
    count = len(rows)
    orders = np.ascontiguousarray(np.array(rows, dtype=np.int64).reshape(count, 5))
    summary = np.zeros(5, dtype=np.int64)
    capacity = max(count, 1)
    allocations = np.zeros((capacity, 2), dtype=np.int64)
    pairs = np.zeros((capacity, 3), dtype=np.int64)
    residual = np.zeros((capacity, 2), dtype=np.int64)
    counts = np.zeros(3, dtype=np.int64)
    check(
        library().qs_auction_uncross(
            orders.ctypes.data if count else None,
            count,
            tick,
            reference,
            summary.ctypes.data,
            allocations.ctypes.data,
            pairs.ctypes.data,
            residual.ctypes.data,
            counts.ctypes.data,
        )
    )
    crossed, price, volume, imbalance, rule = summary.tolist()
    n_alloc, n_pairs, n_rest = counts.tolist()
    return (
        price if crossed else None,
        volume,
        imbalance,
        RULES[rule],
        [tuple(row) for row in allocations[:n_alloc].tolist()],
        [tuple(row) for row in pairs[:n_pairs].tolist()],
        [tuple(row) for row in residual[:n_rest].tolist()],
    )
