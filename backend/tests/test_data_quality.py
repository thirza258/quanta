"""Data quality, advanced checks and rule configuration (PRD §8.2F, §8.5; labs M19B).

- The six original rules give byte-identical results under the default configuration:
  the digests below were taken from main (e28c3ad) before the new rules existed.
- Each new rule passes, warns and fails on small hand-made frames.
- KS and PSI match scipy and hand-computed values; the calendar rule honours holidays;
  the session rule honours time zones and daylight saving time.
- A configuration is validated, saved per dataset as a numbered version, and recorded
  with every quality run that uses it.
"""

import copy
import math
from datetime import date, datetime, time, timedelta, timezone

import numpy as np
import pytest
from pydantic import ValidationError
from quanta.db.models import DataQualityResult, Dataset
from quanta.db.session import engine
from quanta.domain.data import calendars, drift, fixtures, quality, timeline
from quanta.domain.research.provenance import digest
from scipy import stats
from sqlmodel import Session
from test_data_lab import corrupted, ok

DATA = "/api/v1/data"
LEGACY = (
    "missing_values",
    "duplicates",
    "timestamp_order",
    "price_sanity",
    "volume_sanity",
    "adjustment_consistency",
)
NEW = (
    "outliers",
    "distribution_drift",
    "revisions",
    "cross_asset",
    "market_calendar",
    "trading_session",
    "schema",
)
# Taken on main at e28c3ad with the code before this change (labs M19B).
DEFAULT_CONFIG_SHA256 = "58c26969bb3bfe2042bd1c8e4c98e7e5f5dfd2c79ecc9f57ea1ce109ffd17cbf"
EQUITIES_RESULT = "b1fcb84be087efb6628cafe4fa290d9b222025e490c4a81d9b90eb8fc73176e3"
EVENTS_RESULT = "16279a24028c821fe19b36716828f5621732ed611ef1961896abeb2aedb06647"
CORRUPTED_RESULTS = "16d1f33e6316f28a705b029700f393b82db5165bc42ccb20bc74b79c524b6282"
CONFIGURED_RESULT = "9fa852ca7a50c2a89f99d7149219ad57fb78d098d3f878fb779a2b9d93820a92"


@pytest.fixture(scope="module")
def equities():
    return fixtures.synthetic_equities()


@pytest.fixture(scope="module")
def events():
    return fixtures.synthetic_corporate_events()


# ---------------------------------------------------------------- helpers


def weekdays(n: int, start: date = date(2024, 1, 2)) -> list[str]:
    days, day = [], start
    while len(days) < n:
        if day.weekday() < 5:
            days.append(day.isoformat())
        day += timedelta(days=1)
    return days


def bars_from_returns(sid, returns, days=None, volumes=None, start=100.0) -> list[dict]:
    """Bars whose closes have exactly these log returns (first bar has none)."""
    days = days or weekdays(len(returns) + 1)
    closes = [start]
    for r in returns:
        closes.append(closes[-1] * math.exp(r))
    volumes = volumes or [1000] * len(closes)
    return [
        {
            "security_id": sid,
            "time": day,
            "open": c,
            "high": c * 1.01,
            "low": c * 0.99,
            "close": c,
            "volume": v,
        }
        for day, c, v in zip(days, closes, volumes)
    ]


def run(tables, rule, params=None, calendar=None, context=None, severity="error") -> dict:
    config = quality.QualityConfig(
        rules=[{"id": rule, "params": params or {}, "severity": severity}],
        calendar=calendar,
    )
    result = quality.evaluate(tables, config, context)
    (only,) = result["rules"]
    return only


def legacy_view(result: dict) -> dict:
    """The keys a result had before this change: new keys are left out."""
    rule_keys = ("id", "label", "description", "severity", "params", "status", "count")
    return {
        "status": result["status"],
        "config": result["config"],
        "config_sha256": result["config_sha256"],
        "rules": [
            {**{k: r[k] for k in rule_keys}, "examples": r["examples"]} for r in result["rules"]
        ],
        "rows": result["rows"],
    }


# ---------------------------------------------------------------- defaults are unchanged


def test_default_results_are_byte_identical_to_before(equities, events):
    for fixture, expected in ((equities, EQUITIES_RESULT), (events, EVENTS_RESULT)):
        result = quality.evaluate(fixture.tables)
        # Not only the legacy keys: the whole result is what it was.
        assert digest(result) == expected
        assert digest(legacy_view(result)) == expected
        assert result["config_sha256"] == DEFAULT_CONFIG_SHA256
    assert [r.id for r in quality.QualityConfig().rules] == list(LEGACY)
    assert quality.DEFAULT_RULES == LEGACY
    corrupt = {rule: quality.evaluate(corrupted(equities, rule)) for rule in LEGACY}
    assert digest(corrupt) == CORRUPTED_RESULTS
    configured = quality.QualityConfig(
        rules=[
            {"id": "volume_sanity", "severity": "warn", "params": {"spike_multiple": 1.01}},
            {"id": "price_sanity", "enabled": False},
            {"id": "missing_values", "params": {"max_fraction": 0.5}},
        ]
    )
    assert digest(quality.evaluate(equities.tables, configured)) == CONFIGURED_RESULT


def test_the_default_config_dump_has_no_calendar_key():
    dumped = quality.QualityConfig().model_dump(mode="json")
    assert set(dumped) == {"rules"}
    with_calendar = quality.QualityConfig(calendar={"holidays": ["2024-12-25"]})
    assert with_calendar.model_dump(mode="json")["calendar"]["holidays"] == ["2024-12-25"]


def test_every_rule_is_registered_and_new_rules_are_opt_in():
    assert tuple(quality.RULES) == LEGACY + NEW
    for rule_id in NEW:
        assert quality.RULES[rule_id].version == 1
    catalog = quality.catalog()
    assert [r["id"] for r in catalog["rules"]] == list(LEGACY + NEW)
    assert {r["id"] for r in catalog["rules"] if r["default"]} == set(LEGACY)
    assert catalog["default_config"] == quality.QualityConfig().model_dump(mode="json")
    assert catalog["calendars"]["synthetic"]["close"] == "21:00"


def test_both_fixtures_pass_the_new_rules_at_their_defaults(equities, events):
    # A clean fixture must not trip the advanced checks: no false positives.
    config = quality.QualityConfig(rules=[{"id": r} for r in NEW if r != "revisions"])
    for fixture in (equities, events):
        result = quality.evaluate(fixture.tables, config, {"schema_version": 1})
        statuses = {r["id"]: (r["status"], r["count"], r["examples"][:2]) for r in result["rules"]}
        expected = {r: "pass" for r in NEW if r != "revisions"}
        expected["trading_session"] = "skipped"  # daily bars carry no time of day
        found = {r: s[0] for r, s in statuses.items()}
        # The equities fixture's residuals against the market have fat tails: a couple of
        # 5% moves against it warn for review. Nothing fails, and nothing else is found.
        cross = next(r for r in result["rules"] if r["id"] == "cross_asset")
        if found["cross_asset"] == "warn":
            assert cross["counts"] == {"fail": 0, "warn": cross["count"]} and cross["count"] <= 3
            assert {e["check"] for e in cross["examples"]} == {"contrary_move"}
            found["cross_asset"] = "pass"
        assert found == expected, statuses


# ---------------------------------------------------------------- KS and PSI


def test_ks_statistic_matches_hand_computation_and_scipy():
    # F_a: 1/3, 2/3, 1, 1, 1 and F_b: 0, 1/4, 1/2, 3/4, 1 at 1..5: the largest gap is 1/2.
    assert drift.ks_statistic([1, 2, 3], [2, 3, 4, 5]) == pytest.approx(0.5)
    assert drift.ks_statistic([1, 2, 3], [1, 2, 3]) == 0.0
    rng = np.random.default_rng(11)
    for n, m, shift in ((30, 50, 0.0), (200, 120, 0.3), (17, 400, 1.0)):
        a, b = rng.normal(0, 1, n), rng.normal(shift, 1.3, m)
        assert drift.ks_statistic(a, b) == pytest.approx(stats.ks_2samp(a, b).statistic)
    with pytest.raises(ValueError):
        drift.ks_statistic([], [1.0])


def test_ks_critical_values_follow_the_asymptotic_formula():
    # c(alpha) at 0.05, 0.01 and 0.001 as tabulated for the large-sample test.
    for alpha, c in ((0.05, 1.358), (0.01, 1.628), (0.001, 1.949)):
        assert drift.ks_coefficient(alpha) == pytest.approx(c, abs=5e-4)
    assert drift.ks_critical(0.01, 50, 100) == pytest.approx(
        math.sqrt(-math.log(0.005) / 2) * math.sqrt(150 / 5000)
    )


def test_psi_matches_a_hand_computed_value():
    # Reference [1,1,2,2] has one median edge 1.5: counts 2 / 2. Recent [1,2,2,2]: 1 / 3.
    # Smoothed shares (count + 1/2) / (n + 1): reference 0.5 / 0.5, recent 0.3 / 0.7.
    # PSI = (0.3-0.5) ln(0.3/0.5) + (0.7-0.5) ln(0.7/0.5).
    expected = -0.2 * math.log(0.6) + 0.2 * math.log(1.4)
    assert drift.psi([1, 1, 2, 2], [1, 2, 2, 2], buckets=2) == pytest.approx(expected)
    assert expected == pytest.approx(0.169459, abs=1e-6)
    table = drift.psi_table([1, 1, 2, 2], [1, 2, 2, 2], buckets=2)
    assert table["edges"] == [1.5] and table["k"] == 2
    # The table reports the raw shares.
    assert table["reference"] == [0.5, 0.5] and table["recent"] == [0.25, 0.75]
    assert drift.psi([5, 6, 7, 8] * 5, [5, 6, 7, 8] * 3) == pytest.approx(0.0)


def test_psi_critical_scales_with_the_samples():
    # chi2_{0.99, 9} = 21.666 (scipy), times 1/50 + 1/100.
    assert drift.psi_critical(0.01, 10, 50, 100) == pytest.approx(21.665994 * 0.03, rel=1e-6)
    assert drift.psi_critical(0.01, 10, 500, 1000) == pytest.approx(21.665994 * 0.003, rel=1e-6)
    assert drift.psi_critical(0.01, 1, 50, 100) == 0.0


def test_psi_smooths_an_empty_bucket():
    # Every recent value falls in the lower bucket: the upper share 0 is smoothed to
    # 0.5 / 4 instead of making the index infinite.
    expected = (3.5 / 4 - 0.5) * math.log((3.5 / 4) / 0.5) + (0.5 / 4 - 0.5) * math.log(
        (0.5 / 4) / 0.5
    )
    assert drift.psi([1, 1, 2, 2], [1, 1, 1], buckets=2) == pytest.approx(expected)
    # Integer volumes with ties: repeated quantile edges are merged, not empty buckets.
    table = drift.psi_table([100] * 9 + [200], [100] * 10, buckets=10)
    assert table["edges"] == sorted(set(table["edges"]))
    assert math.isfinite(table["psi"])


# ---------------------------------------------------------------- outliers


def _outlier_frame(extra_return=None, volumes=None):
    returns = [0.01, -0.01, 0.005, -0.005, 0.0] * 40
    if extra_return is not None:
        returns[100] = extra_return
    return {"bars": bars_from_returns("s1", returns, volumes=volumes)}


def _modified_z(values, x):
    values = np.asarray(values)
    median = np.median(values)
    mad = np.median(np.abs(values - median))
    return 0.6745 * (x - median) / mad


def test_outliers_pass_warn_and_fail_on_returns():
    assert run(_outlier_frame(), "outliers")["status"] == "pass"
    base = [0.01, -0.01, 0.005, -0.005, 0.0] * 40
    for value, status in ((0.06, "warn"), (0.2, "fail")):
        returns = list(base)
        returns[100] = value
        z = _modified_z(returns, value)
        assert (5 < z <= 10) if status == "warn" else z > 10
        result = run(_outlier_frame(value), "outliers")
        assert result["status"] == status, result
        assert result["version"] == 1 and result["count"] == 1
        (example,) = result["examples"]
        assert example["field"] == "return" and example["security_id"] == "s1"
        assert example["z"] == pytest.approx(round(z, 2))
        assert result["counts"] == {"fail": int(status == "fail"), "warn": int(status == "warn")}
    # The thresholds are configurable: 0.06 is 8.09 robust deviations out.
    assert run(_outlier_frame(0.06), "outliers", {"z_warn": 9})["status"] == "pass"


def test_outliers_flag_a_volume_spike_and_skip_action_days():
    volumes = [900, 1100, 1000, 950, 1050] * 40 + [1000]
    volumes[60] = 500_000
    result = run(_outlier_frame(volumes=volumes), "outliers")
    assert result["status"] == "fail"
    assert [e["field"] for e in result["examples"]] == ["volume"]
    # A return across an ex-date is explained by the action, not an outlier.
    tables = _outlier_frame(0.2)
    ex_date = tables["bars"][101]["time"]
    tables["actions"] = [{"id": "a", "security_id": "s1", "type": "split", "ex_date": ex_date}]
    assert run(tables, "outliers")["status"] == "pass"


# ---------------------------------------------------------------- distribution drift


def _drift_frame(shift=0.0, scale=1.0, recent_volumes=None):
    """150 returns: 100 reference sessions, then 50 recent ones."""
    reference = list(np.linspace(-0.01, 0.01, 100))
    recent = list(np.linspace(-0.01, 0.01, 50) * scale + shift)
    volumes = [1000 * (1 + i % 10) for i in range(151)]
    if recent_volumes is not None:
        volumes[101:] = recent_volumes
    return {"bars": bars_from_returns("s1", reference + recent, volumes=volumes)}


DRIFT = {"recent_sessions": 50, "reference_sessions": 100, "min_returns": 20}


def test_distribution_drift_passes_warns_and_fails_on_ks():
    warn = drift.ks_critical(0.01, 50, 100)
    fail = drift.ks_critical(0.001, 50, 100)
    cases = []
    for shift in (0.0, 0.0065, 0.012):
        frame = _drift_frame(shift)
        d = drift.ks_statistic(np.linspace(-0.01, 0.01, 100), np.linspace(-0.01, 0.01, 50) + shift)
        cases.append((frame, d))
    assert cases[0][1] < warn < cases[1][1] <= fail < cases[2][1]
    for (frame, d), status in zip(cases, ("pass", "warn", "fail")):
        result = run(frame, "distribution_drift", DRIFT)
        assert result["status"] == status, (d, result)
        (row,) = result["metrics"]["securities"]
        assert row["ks"] == pytest.approx(d, abs=1e-9)
        assert row["n_recent"] == 50 and row["n_reference"] == 100
        if status != "pass":
            assert result["examples"][0]["metric"] == "ks_returns"
    metrics = run(cases[0][0], "distribution_drift", DRIFT)["metrics"]
    days = weekdays(151)
    assert metrics["mode"] == "window"
    assert metrics["recent"] == [days[101], days[150]]
    assert metrics["reference"] == [days[1], days[100]]


def _volumes_with_top(count: int) -> list[int]:
    volumes = [1000 * (1 + i % 10) for i in range(50)]
    volumes[:count] = [10_000] * count
    return volumes


def test_distribution_drift_warns_and_fails_on_volume_psi():
    same = run(_drift_frame(), "distribution_drift", DRIFT)
    assert same["metrics"]["securities"][0]["psi"] == pytest.approx(0.0, abs=1e-9)
    # With 50 recent and 100 reference volumes the no-drift bound is above the
    # conventional 0.1 / 0.25: chi2 quantiles of 9 degrees of freedom times 0.03.
    warn, fail = drift.psi_critical(0.01, 10, 50, 100), drift.psi_critical(0.001, 10, 50, 100)
    assert 0.25 < warn < fail
    # Recent volumes pile into the top bucket: a small shift above the conventional
    # thresholds but within sampling noise passes; larger ones warn, then fail.
    psis = []
    for top, status in ((12, "pass"), (22, "warn"), (50, "fail")):
        result = run(
            _drift_frame(recent_volumes=_volumes_with_top(top)), "distribution_drift", DRIFT
        )
        row = result["metrics"]["securities"][0]
        psis.append(row["psi"])
        assert result["status"] == status, (row, result)
        assert row["psi_critical_warn"] == pytest.approx(warn)
        if status != "pass":
            assert result["examples"][0]["metric"] == "psi_volume"
            assert result["examples"][0]["threshold"] == pytest.approx(
                warn if status == "warn" else fail
            )
    assert 0.25 < psis[0] < warn <= psis[1] < fail <= psis[2]


def test_distribution_drift_compares_versions_and_skips_thin_series():
    calm = bars_from_returns("s1", list(np.linspace(-0.01, 0.01, 120)))
    wild = bars_from_returns("s1", list(np.linspace(-0.05, 0.05, 120)))
    params = {"compare_versions": True}
    context = {"number": 2, "reference": {"number": 1, "bars": calm}}
    result = run({"bars": wild}, "distribution_drift", params, context=context)
    assert result["status"] == "fail"
    assert result["metrics"]["mode"] == "version"
    assert result["metrics"]["reference_version"] == 1
    same = run({"bars": calm}, "distribution_drift", params, context=context)
    assert same["status"] == "pass"
    # Without an earlier version there is nothing to compare.
    alone = run({"bars": wild}, "distribution_drift", params, context={"number": 1})
    assert alone["status"] == "skipped" and alone["note"]
    # Too few returns in a window: the security is listed as skipped, not flagged.
    short = run({"bars": bars_from_returns("s1", [0.01, -0.01] * 10)}, "distribution_drift")
    assert short["status"] == "skipped" and short["metrics"]["skipped"] == ["s1"]
    assert short["note"]


# ---------------------------------------------------------------- revisions


def _versions():
    before = bars_from_returns("s1", [0.01, -0.01, 0.02, 0.0])
    after = copy.deepcopy(before)
    return before, after


def test_revisions_pass_when_only_new_sessions_are_appended():
    before, after = _versions()
    after.append({**after[-1], "time": "2024-01-09"})
    context = {"number": 2, "reference": {"number": 1, "bars": before}}
    result = run({"bars": after}, "revisions", context=context)
    assert result["status"] == "pass" and result["count"] == 0
    assert result["metrics"]["compared"] == len(before)


def test_revisions_fail_on_a_changed_or_removed_record_and_warn_on_a_backfill():
    before, after = _versions()
    after[2]["close"] = after[2]["close"] + 1
    removed = after.pop(3)
    context = {"number": 2, "reference": {"number": 1, "bars": before}}
    result = run({"bars": after}, "revisions", context=context)
    assert result["status"] == "fail" and result["counts"] == {"fail": 2, "warn": 0}
    changes = {e["change"]: e for e in result["examples"]}
    assert (
        changes["changed"]["fields"] == ["close"]
        and changes["changed"]["time"] == before[2]["time"]
    )
    assert changes["removed"]["time"] == removed["time"]
    assert result["metrics"]["fields"] == {"close": 1}
    # A row added inside the earlier version's history is a backfill: a warning.
    sparse = [b for i, b in enumerate(before) if i != 2]
    context = {"number": 2, "reference": {"number": 1, "bars": sparse}}
    result = run({"bars": before}, "revisions", context=context)
    assert result["status"] == "warn" and result["examples"][0]["change"] == "backfilled"
    assert (
        run({"bars": before}, "revisions", {"flag_backfill": False}, context=context)["status"]
        == "pass"
    )
    # A missing value differs from any number, as in the version diff.
    nulled = copy.deepcopy(before)
    nulled[1]["volume"] = None
    context = {"number": 2, "reference": {"number": 1, "bars": before}}
    assert run({"bars": nulled}, "revisions", context=context)["status"] == "fail"


def test_revisions_tolerate_a_configured_share_and_skip_a_first_version():
    before, after = _versions()
    after[2]["close"] += 1
    context = {"number": 2, "reference": {"number": 1, "bars": before}}
    assert (
        run({"bars": after}, "revisions", {"max_fraction": 0.5}, context=context)["status"]
        == "warn"
    )
    alone = run({"bars": after}, "revisions", context={"number": 1})
    assert alone["status"] == "skipped" and "earlier version" in alone["note"]


# ---------------------------------------------------------------- cross-asset


def _universe(n=6, sessions=30):
    days = weekdays(sessions + 1)
    market = [0.01 if t % 2 else -0.01 for t in range(sessions)]
    bars = []
    for i in range(n):
        returns = [m + 0.001 * ((i * 7 + t * 3) % 5 - 2) for t, m in enumerate(market)]
        bars += bars_from_returns(f"s{i}", returns, days=days, start=50.0 + 10 * i)
    return {"bars": bars}, days


def test_cross_asset_passes_a_consistent_universe():
    tables, _ = _universe()
    result = run(tables, "cross_asset")
    assert result["status"] == "pass", result
    assert result["metrics"]["sessions"] == 31


def test_cross_asset_flags_a_missing_and_a_lonely_session():
    tables, days = _universe()
    tables["bars"] = [
        b for b in tables["bars"] if not (b["security_id"] == "s2" and b["time"] == days[15])
    ]
    result = run(tables, "cross_asset")
    assert result["status"] == "fail"
    (example,) = [e for e in result["examples"] if e["check"] == "presence"]
    assert example["security_id"] == "s2" and example["time"] == days[15]
    tables, days = _universe()
    saturday = (
        date.fromisoformat(days[3])
        + timedelta(days=(5 - date.fromisoformat(days[3]).weekday()) % 7)
    ).isoformat()
    lonely = {**tables["bars"][4], "time": saturday}
    tables["bars"].append(lonely)
    result = run(tables, "cross_asset")
    assert result["status"] == "fail"
    assert [e["time"] for e in result["examples"] if e["check"] == "presence"] == [saturday]


def test_cross_asset_ignores_securities_outside_their_own_span():
    tables, days = _universe()
    # s5 lists late and s4 stops early (a delisting): neither is "missing".
    tables["bars"] = [
        b
        for b in tables["bars"]
        if not (b["security_id"] == "s5" and b["time"] < days[10])
        and not (b["security_id"] == "s4" and b["time"] > days[20])
    ]
    assert run(tables, "cross_asset")["status"] == "pass"


def test_cross_asset_warns_on_a_move_against_the_market():
    tables, days = _universe()
    # Return t lands on days[t + 1]. On days[12] (t = 11) the market is up 1%; s3 falls 8%.
    rows = [b for b in tables["bars"] if b["security_id"] == "s3"]
    factor = math.exp(-0.08) / math.exp(0.01 + 0.001 * ((3 * 7 + 11 * 3) % 5 - 2))
    for b in rows[12:]:
        for f in ("open", "high", "low", "close"):
            b[f] *= factor
    result = run(tables, "cross_asset")
    assert result["status"] == "warn", result
    (example,) = result["examples"]
    assert example["check"] == "contrary_move" and example["security_id"] == "s3"
    assert example["time"] == days[12] and example["market"] > 0 > example["value"]
    # Raise k past it and it passes.
    assert run(tables, "cross_asset", {"robust_k": 1000})["status"] == "pass"


def test_cross_asset_fails_on_identical_series():
    tables, _ = _universe()
    copied = [{**b, "security_id": "copy"} for b in tables["bars"] if b["security_id"] == "s1"]
    tables["bars"] += copied
    result = run(tables, "cross_asset")
    assert result["status"] == "fail"
    (example,) = [e for e in result["examples"] if e["check"] == "identical_series"]
    assert {example["security_id"], example["other_security_id"]} == {"s1", "copy"}
    assert example["sessions"] == 31


# ---------------------------------------------------------------- market calendar


def _january(skip=(), extra=()):
    days = [d for d in weekdays(23, date(2024, 1, 1)) if d not in skip] + list(extra)
    return {"bars": bars_from_returns("s1", [0.0] * (len(days) - 1), days=sorted(days))}


def test_market_calendar_with_a_holiday_list():
    holiday = {"name": "custom", "holidays": ["2024-01-01", "2024-01-15"]}
    # A bar on each weekday: two of them fall on declared holidays.
    result = run(_january(), "market_calendar", calendar=holiday)
    assert result["status"] == "fail"
    assert [e["time"] for e in result["examples"]] == ["2024-01-01", "2024-01-15"]
    assert all("holiday" in e["detail"] for e in result["examples"])
    # Without bars on the holidays, the series is complete.
    clean = _january(skip=("2024-01-01", "2024-01-15"))
    result = run(clean, "market_calendar", calendar=holiday)
    assert result["status"] == "pass", result
    assert result["metrics"]["calendar"] == "custom"
    # The synthetic calendar has no holidays: the same series misses two trading days.
    result = run(clean, "market_calendar")
    assert result["status"] == "fail"
    assert [e["time"] for e in result["examples"]] == ["2024-01-15"]  # 01-01 is before the span


def test_market_calendar_flags_weekends_and_tolerates_a_share_of_gaps():
    result = run(_january(extra=("2024-01-06",)), "market_calendar")
    assert result["status"] == "fail"
    assert result["examples"][0]["detail"].startswith("a bar on a non-trading day (Saturday)")
    gappy = _january(skip=("2024-01-10",))
    assert run(gappy, "market_calendar")["status"] == "fail"
    tolerated = run(gappy, "market_calendar", {"max_missing_fraction": 0.1})
    assert tolerated["status"] == "warn" and tolerated["count"] == 1
    assert run(gappy, "market_calendar", {"check_missing": False})["status"] == "pass"


def test_calendar_validation():
    for bad in (
        {"weekend": [0, 1, 2, 3, 4, 5, 6]},
        {"weekend": [7]},
        {"holidays": ["2024-02-30"]},
        {"holidays": ["24-1-1"]},
        {"timezone": "Mars/Olympus"},
        {"open": "16:00", "close": "09:30"},
        {"open": "9:30"},
        {"unknown": 1},
    ):
        with pytest.raises(ValidationError):
            calendars.Calendar(**bad)
    calendar = calendars.Calendar(
        holidays=["2024-12-25", "2024-01-01", "2024-12-25"], weekend=[6, 5, 6]
    )
    assert calendar.holidays == ["2024-01-01", "2024-12-25"] and calendar.weekend == [5, 6]
    assert calendar.closed_because(date(2024, 12, 25)) == "holiday"
    assert calendar.closed_because(date(2024, 12, 28)) == "Saturday"
    assert calendar.trading_days(date(2024, 12, 23), date(2024, 12, 29)) == [
        date(2024, 12, 23),
        date(2024, 12, 24),
        date(2024, 12, 26),
        date(2024, 12, 27),
    ]


# ---------------------------------------------------------------- trading session


NEW_YORK = {"name": "custom", "timezone": "America/New_York", "open": "09:30", "close": "16:00"}


def _intraday(*stamps):
    return {
        "bars": [
            {
                "security_id": "s1",
                "time": t,
                "open": 1.0,
                "high": 1.0,
                "low": 1.0,
                "close": 1.0,
                "volume": 1,
            }
            for t in stamps
        ]
    }


def test_trading_session_with_time_zones_and_daylight_saving():
    inside = _intraday(
        "2024-01-16T14:35:00+00:00",  # 09:35 EST
        "2024-07-16T13:35:00+00:00",  # 09:35 EDT
        "2024-07-16T20:00:00+00:00",  # 16:00 EDT, the close itself
        "2024-01-16T10:35:00-04:00",  # 09:35 EST written with another offset
    )
    assert run(inside, "trading_session", calendar=NEW_YORK)["status"] == "pass"
    outside = _intraday(
        "2024-01-16T13:35:00+00:00",  # 08:35 EST: the July instant's wall time, a winter day
        "2024-01-16T21:30:00+00:00",  # 16:30 EST
        "2024-01-16T10:00:00",  # no time zone
    )
    result = run(outside, "trading_session", calendar=NEW_YORK)
    assert result["status"] == "fail" and result["count"] == 3
    details = [e["detail"] for e in result["examples"]]
    assert "08:35" in details[0] and "09:30–16:00 America/New_York" in details[0]
    assert "16:30" in details[1]
    assert "no time zone" in details[2]
    # The default calendar keeps the 21:00 UTC close; it opens at 14:30 UTC.
    assert run(_intraday("2024-07-16T13:35:00+00:00"), "trading_session")["status"] == "fail"
    assert run(_intraday("2024-07-16T20:59:00+00:00"), "trading_session")["status"] == "pass"


def test_trading_session_is_not_applicable_to_daily_bars():
    result = run(_january(), "trading_session")
    assert result["status"] == "skipped" and "daily" in result["note"]


def test_the_bar_close_is_a_calendar_setting_with_the_old_default():
    assert timeline.bar_published("2024-01-16") == datetime(2024, 1, 16, 21, tzinfo=timezone.utc)
    assert calendars.SYNTHETIC.close_instant(date(2024, 1, 16)) == timeline.bar_published(
        "2024-01-16"
    )
    ny = calendars.Calendar(**NEW_YORK)
    assert ny.close_instant(date(2024, 1, 16)) == datetime(2024, 1, 16, 21, tzinfo=timezone.utc)
    assert ny.close_instant(date(2024, 7, 16)) == datetime(2024, 7, 16, 20, tzinfo=timezone.utc)
    assert timeline.bar_published("2024-07-16", ny) == ny.close_instant(date(2024, 7, 16))
    at = datetime(2024, 7, 16, 20, 30, tzinfo=timezone.utc)
    assert timeline.last_session(at) == "2024-07-15"  # before 21:00 UTC
    assert timeline.last_session(at, ny) == "2024-07-16"  # after 16:00 EDT
    assert timeline.BAR_CLOSE == time(21, 0)


# ---------------------------------------------------------------- schema


def test_schema_rule_records_the_store_schema(equities):
    result = run(equities.tables, "schema", context={"schema_version": 1})
    assert result["status"] == "pass" and result["metrics"]["schema_version"] == 1
    assert result["metrics"]["tables"]["bars"] == len(equities.tables["bars"])
    broken = copy.deepcopy(equities.tables)
    del broken["membership"]
    broken["bars"][3]["volume"] = "many"
    broken["actions"][0]["type"] = "bogus"
    broken["securities"][0]["listed_on"] = "2020-13-01"
    result = run(broken, "schema")
    assert result["status"] == "fail" and result["count"] == 4
    details = " | ".join(e["detail"] for e in result["examples"])
    for text in ("membership", "volume", "bogus", "listed_on"):
        assert text in details, details


def test_schema_accepts_intraday_times_but_not_free_text():
    # Only the bars table is given: the missing tables are findings, the times are not.
    result = run(_intraday("2024-01-16T14:35:00+00:00"), "schema")
    assert not [e for e in result["examples"] if e.get("field") == "time"]
    # With the other tables present (and empty) the only finding is the free-text time.
    tables = {name: [] for name in quality.REQUIRED_TABLES}
    tables.update(_intraday("2024-01-16T14:35:00+00:00", "yesterday"))
    result = run(tables, "schema")
    assert [e["time"] for e in result["examples"] if e.get("field") == "time"] == ["yesterday"]
    assert result["count"] == 1


# ---------------------------------------------------------------- configuration


def test_rule_parameters_are_validated():
    for bad in (
        {"id": "outliers", "params": {"z_warn": 12, "z_fail": 10}},  # warn above fail
        {"id": "distribution_drift", "params": {"ks_alpha_warn": 1.5}},
        {"id": "distribution_drift", "params": {"recent_sessions": 2.5}},
        {"id": "distribution_drift", "params": {"psi_warn": 0.3, "psi_fail": 0.2}},
        {"id": "cross_asset", "params": {"presence_quorum": 0}},
        {"id": "revisions", "params": {"flag_backfill": 1.0}},
        {"id": "market_calendar", "params": {"window": 3}},
    ):
        with pytest.raises(ValidationError):
            quality.RuleConfig(**bad)
    config = quality.RuleConfig(id="distribution_drift", params={"recent_sessions": 30})
    assert config.params["recent_sessions"] == 30.0 and config.params["psi_fail"] == 0.25


def test_saved_config_helpers():
    assert quality.saved_config({}) == (quality.QualityConfig(), 0)
    entry = {"version": 3, "config": {"rules": [{"id": "schema"}]}}
    config, version = quality.saved_config({"quality_config": entry})
    assert version == 3 and [r.id for r in config.rules] == ["schema"]
    written = quality.write_config(quality.QualityConfig())
    assert [r.id for r in written.rules] == [*LEGACY, "schema"]
    assert quality.write_config(config) == config  # already there
    drift_cfg = quality.QualityConfig(
        rules=[
            {
                "id": "distribution_drift",
                "params": {"compare_versions": True, "reference_version": 2},
            }
        ]
    )
    assert quality.reference_version(drift_cfg) == 2
    assert quality.reference_version(quality.QualityConfig(rules=[{"id": "revisions"}])) == 0
    assert quality.reference_version(quality.QualityConfig()) is None
    off = quality.QualityConfig(rules=[{"id": "revisions", "enabled": False}])
    assert quality.reference_version(off) is None


# ---------------------------------------------------------------- API


def _store(client) -> dict:
    return ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)


def test_config_is_saved_versioned_and_recorded_with_each_run(client):
    store = _store(client)
    url = f"{DATA}/datasets/{store['id']}/quality/config"
    default = ok(client.get(url))
    assert default["version"] == 0 and default["default"] is True
    assert default["config"] == quality.QualityConfig().model_dump(mode="json")
    assert default["sha256"] == DEFAULT_CONFIG_SHA256

    body = {
        "rules": [
            {"id": "volume_sanity", "params": {"spike_multiple": 1.01}},
            {"id": "market_calendar"},
            {"id": "schema", "severity": "warn"},
        ],
        "calendar": {"name": "custom", "holidays": ["2021-07-05"]},
    }
    saved = ok(client.put(url, json=body))
    assert saved["version"] == 1 and saved["default"] is False and saved["unchanged"] is False
    assert saved["config"]["calendar"]["holidays"] == ["2021-07-05"]
    again = ok(client.put(url, json=body))
    assert again["version"] == 1 and again["unchanged"] is True
    assert ok(client.get(url))["sha256"] == saved["sha256"]

    # A run without a body uses the saved configuration and records its version.
    run_url = f"{DATA}/datasets/{store['id']}/quality"
    result = ok(client.post(run_url, json={}), 201)
    assert result["config"] == saved["config"] and result["config_sha256"] == saved["sha256"]
    assert result["config_version"] == 1
    rules = {r["id"]: r for r in result["rules"]}
    assert rules["volume_sanity"]["status"] == "fail" and result["status"] == "fail"
    assert rules["market_calendar"]["status"] == "fail"  # 2021-07-05 has bars in the fixture
    assert rules["schema"]["status"] == "pass"
    with Session(engine) as db:
        stored = db.get(DataQualityResult, result["id"])
        assert stored.results["config_version"] == 1 and stored.config == saved["config"]
        dataset = db.get(Dataset, store["id"])
        assert dataset.lineage["quality_config"]["version"] == 1
        assert dataset.lineage["settings"]  # the rest of the lineage is kept

    # Change a threshold: a new version, and the result changes with it.
    body["rules"][0]["params"]["spike_multiple"] = 25
    body["calendar"]["holidays"] = []
    second = ok(client.put(url, json=body))
    assert second["version"] == 2 and [h["version"] for h in second["history"]] == [1, 2]
    rerun = ok(client.post(run_url), 201)
    assert rerun["config_version"] == 2 and rerun["status"] == "pass"

    # An explicit body is an ad hoc run: recorded, but with no saved version.
    adhoc = ok(client.post(run_url, json={"rules": [{"id": "duplicates"}]}), 201)
    assert adhoc["config_version"] is None and [r["id"] for r in adhoc["rules"]] == ["duplicates"]


def test_config_validation_and_ownership(client):
    store = _store(client)
    url = f"{DATA}/datasets/{store['id']}/quality/config"
    for bad in (
        {"rules": [{"id": "no_such_rule"}]},
        {"rules": [{"id": "outliers", "params": {"z_warn": 20, "z_fail": 10}}]},
        {"rules": [{"id": "duplicates"}], "calendar": {"timezone": "Nowhere/Here"}},
        {"rules": []},
    ):
        response = client.put(url, json=bad)
        assert response.status_code == 422, response.text
    from fastapi.testclient import TestClient
    from quanta.main import app

    with TestClient(app) as other:
        assert other.get(url).status_code == 404
        assert other.put(url, json={"rules": [{"id": "duplicates"}]}).status_code == 404
        assert other.get(f"{DATA}/datasets/{store['id']}/quality/drift").status_code == 404


def test_the_rule_catalog_endpoint(client):
    catalog = client.get(f"{DATA}/quality/rules").json()
    rules = {r["id"]: r for r in catalog["rules"]}
    assert set(rules) == set(LEGACY + NEW)
    drift_rule = rules["distribution_drift"]
    assert drift_rule["defaults"]["ks_alpha_warn"] == 0.01 and drift_rule["version"] == 1
    assert drift_rule["bounds"]["recent_sessions"]["integer"] is True
    assert ["psi_warn", "psi_fail"] in drift_rule["ordered"]
    assert rules["market_calendar"]["uses_calendar"] is True
    assert rules["revisions"]["compares_versions"] is True
    assert rules["missing_values"]["version"] == 1 and rules["missing_values"]["default"] is True


def test_default_results_are_unchanged_through_the_api(client, equities):
    store = _store(client)
    result = ok(client.post(f"{DATA}/datasets/{store['id']}/quality", json={}), 201)
    expected = quality.evaluate(equities.tables)
    assert result["config_sha256"] == DEFAULT_CONFIG_SHA256
    assert result["rules"] == expected["rules"] and result["status"] == expected["status"]
    assert result["config_version"] == 0


def test_registration_and_ingestion_record_the_schema_check(client):
    store = _store(client)
    detail = ok(client.get(f"{DATA}/datasets/{store['id']}"))
    first = detail["quality"][-1]
    results = ok(client.get(f"{DATA}/datasets/{store['id']}/quality"))["results"]
    registration = next(r for r in results if r["id"] == first["id"])
    assert registration["trigger"] == "registration"
    schema = next(r for r in registration["rules"] if r["id"] == "schema")
    assert schema["status"] == "pass" and schema["metrics"]["schema_version"] == 1
    assert [r["id"] for r in registration["rules"]] == [*LEGACY, "schema"]

    csv = "date,symbol,open,high,low,close,volume\n2024-01-02,USR.A,10,11,9,10,1000\n"
    job = client.post(
        f"{DATA}/ingest?format=csv&name=quality-schema",
        content=csv.encode(),
        headers={"Content-Type": "application/octet-stream"},
    ).json()
    assert job["state"] == "completed", job
    ingested = client.get(f"{DATA}/datasets/{job['dataset_id']}/quality").json()["results"][0]
    assert ingested["trigger"] == "ingestion"
    schema = next(r for r in ingested["rules"] if r["id"] == "schema")
    assert schema["status"] == "pass"
    assert schema["metrics"]["write_check"]["step"] == "validate_schema"


def test_revisions_on_ingested_versions_agree_with_the_version_diff(client):
    def upload(closes, params):
        rows = "\n".join(
            f"{d},USR.R,{c},{c + 1},{c - 1},{c},1000"
            for d, c in zip(("2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"), closes)
        )
        response = client.post(
            f"{DATA}/ingest?format=csv&{params}",
            content=("date,symbol,open,high,low,close,volume\n" + rows).encode(),
            headers={"Content-Type": "application/octet-stream"},
        )
        assert response.status_code == 201, response.text
        return response.json()

    first = upload([10, 11, 12], "name=quality-revisions")
    dataset_id = first["dataset_id"]
    url = f"{DATA}/datasets/{dataset_id}/quality/config"
    ok_put = client.put(url, json={"rules": [{"id": "revisions"}]})
    assert ok_put.status_code == 200, ok_put.text
    # Version 2 rewrites one historical close and appends a session.
    second = upload([10, 15, 12, 13], f"dataset_id={dataset_id}")
    assert second["state"] == "completed", second
    ingested = client.get(f"{DATA}/datasets/{dataset_id}/quality").json()["results"][0]
    rule = ingested["rules"][0]
    assert ingested["config_version"] == 1
    assert rule["id"] == "revisions" and rule["status"] == "fail"
    assert rule["metrics"]["reference_version"] == 1 and rule["metrics"]["checked_version"] == 2
    diff = client.get(f"{DATA}/datasets/{dataset_id}/diff", params={"base": 1, "target": 2}).json()
    summary = diff["summary"]
    assert rule["metrics"]["changed"] == summary["changed"] == 1
    assert rule["metrics"]["removed"] == summary["removed"] == 0
    assert rule["metrics"]["fields"] == diff["fields"]
    # Run again on request: the same comparison with the previous version.
    rerun = client.post(f"{DATA}/datasets/{dataset_id}/quality").json()
    assert rerun["rules"][0]["metrics"]["changed"] == 1


def test_the_drift_view_compares_windows_and_versions(client):
    store = _store(client)
    url = f"{DATA}/datasets/{store['id']}/quality/drift"
    view = ok(client.get(url, params={"recent_sessions": 60, "reference_sessions": 250}))
    assert view["mode"] == "window" and len(view["securities"]) >= 6
    row = view["securities"][0]
    assert {"security_id", "ks", "ks_critical_warn", "psi", "status"} <= set(row)
    sid = row["security_id"]
    detail = ok(client.get(url, params={"security_id": sid}))
    assert detail["security"]["security_id"] == sid
    returns, volumes = detail["security"]["returns"], detail["security"]["volume"]
    assert len(returns["reference"]) == len(returns["recent"]) == len(returns["edges"]) - 1
    assert sum(volumes["reference"]) == pytest.approx(1.0)
    # Versions: the fixture has one, so comparing with version 1 compares it with itself.
    same = ok(client.get(url, params={"mode": "version", "base": 1}))
    assert same["mode"] == "version" and all(r["ks"] == 0 for r in same["securities"])
    assert client.get(url, params={"mode": "version", "base": 9}).status_code == 404
    assert client.get(url, params={"recent_sessions": 1}).status_code == 422
