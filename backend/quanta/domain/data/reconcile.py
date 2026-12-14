"""Cross-source reconciliation of daily bars (§8.2F): one store version's bars against
another source's, with tolerances, as a stored quality result.

Pure functions, no I/O. The two sources have their own security ids, so rows are
matched by ticker as of each session (each store's symbol history; a security without
history uses its current ticker), then by session. Over every matched row:

- price: each of open, high, low and close differs by more than `price_tolerance_bps`
  of the reference's value (a failure);
- volume: |v - v_ref| / max(v, v_ref) is above `volume_tolerance` (a warning, because
  consolidated and primary-venue volumes differ by design), when `check_volume`;
- coverage: within the sessions both sources span for a ticker, a session one has and
  the other lacks (a warning), when `check_missing`.

The rule fails when more than `max_fraction` of the matched rows have a price outside
the tolerance. Tickers found in only one source are listed in the metrics; they are
not compared. Nothing here says which source is right: a difference is reported, not
resolved.
"""

from __future__ import annotations

import statistics

LABEL = "Cross-source reconciliation"
DESCRIPTION = (
    "Bars matched by ticker and session against another source: an open, high, low or "
    "close more than price_tolerance_bps from the reference fails, beyond max_fraction of "
    "the matched rows; a volume more than volume_tolerance apart (check_volume) and a "
    "session one source lacks within the span both cover (check_missing) are warnings."
)
DEFAULTS = {
    "price_tolerance_bps": 5.0,
    "volume_tolerance": 0.05,
    "max_fraction": 0.0,
    "check_volume": True,
    "check_missing": True,
}
BOUNDS = {
    "price_tolerance_bps": (0.0, 10_000.0),
    "volume_tolerance": (0.0, 1.0),
    "max_fraction": (0.0, 1.0),
}
FIELDS = ("open", "high", "low", "close")
EXAMPLES = 20


def validate(params: dict | None) -> dict:
    """The parameters with defaults, checked; raises ValueError naming the bad one."""
    params = dict(params or {})
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"Reconciliation has no parameter {', '.join(sorted(unknown))}.")
    out = {**DEFAULTS, **params}
    for name, default in DEFAULTS.items():
        value = out[name]
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise ValueError(f"{name} must be true or false.")
            continue
        low, high = BOUNDS[name]
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not low <= value <= high
        ):
            raise ValueError(f"{name} must be a number from {low:g} to {high:g}.")
        out[name] = float(value)
    return out


def _ticker_of(securities: list[dict], history: list[dict]):
    """security_id, session -> ticker, as of that session."""
    current = {s["security_id"]: s.get("ticker") for s in securities}
    spans: dict[str, list[tuple[str, str | None, str]]] = {}
    for row in history:
        spans.setdefault(row["security_id"], []).append(
            (row["valid_from"], row.get("valid_to"), row["ticker"])
        )

    def at(security_id: str, day: str) -> str | None:
        for start, end, ticker in spans.get(security_id, []):
            if start[:10] <= day and (end is None or day < end[:10]):
                return ticker
        return current.get(security_id)

    return at


def _keyed(bars: list[dict], securities: list[dict], history: list[dict]) -> dict:
    at = _ticker_of(securities, history)
    keyed: dict[tuple[str, str], dict] = {}
    for bar in bars:
        day = str(bar["time"])[:10]
        ticker = at(bar["security_id"], day)
        if ticker:
            keyed[(ticker, day)] = bar
    return keyed


def reconcile(source: dict, reference: dict, params: dict) -> dict:
    """A rule-shaped result. `source` and `reference` each hold `bars`, `securities` and
    `symbol_history` rows."""
    params = validate(params)
    mine = _keyed(source["bars"], source["securities"], source.get("symbol_history", []))
    theirs = _keyed(reference["bars"], reference["securities"], reference.get("symbol_history", []))
    tickers_mine = {t for t, _ in mine}
    tickers_theirs = {t for t, _ in theirs}
    common = tickers_mine & tickers_theirs
    findings: list[dict] = []
    diffs: list[float] = []
    price_rows = matched = 0
    for key in sorted(k for k in mine if k[0] in common and k in theirs):
        ticker, day = key
        bar, ref = mine[key], theirs[key]
        matched += 1
        worst = 0.0
        for field in FIELDS:
            base = ref[field]
            gap = abs(bar[field] - base) / abs(base) * 1e4 if base else float("inf")
            worst = max(worst, gap)
            if gap > params["price_tolerance_bps"]:
                findings.append(
                    {"ticker": ticker, "time": day, "field": field, "value": bar[field],
                     "reference": base, "diff_bps": round(gap, 4), "level": "fail"}
                )  # fmt: skip
        diffs.append(worst)
        price_rows += worst > params["price_tolerance_bps"]
        if params["check_volume"]:
            top = max(bar["volume"], ref["volume"])
            gap = abs(bar["volume"] - ref["volume"]) / top if top else 0.0
            if gap > params["volume_tolerance"]:
                findings.append(
                    {"ticker": ticker, "time": day, "field": "volume", "value": bar["volume"],
                     "reference": ref["volume"], "diff_fraction": round(gap, 6),
                     "level": "warn"}
                )  # fmt: skip
    missing = 0
    if params["check_missing"]:
        for ticker in sorted(common):
            days_mine = {d for t, d in mine if t == ticker}
            days_theirs = {d for t, d in theirs if t == ticker}
            low = max(min(days_mine), min(days_theirs))
            high = min(max(days_mine), max(days_theirs))
            for day in sorted((days_mine ^ days_theirs)):
                if low <= day <= high:
                    missing += 1
                    findings.append(
                        {"ticker": ticker, "time": day, "field": "session",
                         "missing_in": "reference" if day in days_mine else "dataset",
                         "level": "warn"}
                    )  # fmt: skip
    fails = [f for f in findings if f["level"] == "fail"]
    warns = [f for f in findings if f["level"] != "fail"]
    allowed = params["max_fraction"] * matched
    status = "fail" if price_rows > allowed else ("warn" if warns or fails else "pass")
    return {
        "id": "cross_source",
        "label": LABEL,
        "description": DESCRIPTION,
        "severity": "error",
        "params": params,
        "version": 1,
        "status": status if matched else "warn",
        "count": len(findings),
        "counts": {"fail": len(fails), "warn": len(warns)},
        "examples": (fails + warns)[:EXAMPLES],
        "metrics": {
            "matched_rows": matched,
            "price_mismatched_rows": price_rows,
            "volume_mismatches": sum(1 for f in warns if f["field"] == "volume"),
            "missing_sessions": missing,
            "tickers_compared": len(common),
            "only_in_dataset": sorted(tickers_mine - tickers_theirs)[:50],
            "only_in_reference": sorted(tickers_theirs - tickers_mine)[:50],
            "max_diff_bps": round(max(diffs), 4) if diffs else None,
            "median_diff_bps": round(statistics.median(diffs), 4) if diffs else None,
        },
        "note": None if matched else "No row matched by ticker and session: nothing was compared.",
    }
