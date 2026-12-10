"""Nested walk-forward validation with an embargo and label-horizon purging (labs M6).

The outer loop reuses the walk-forward test windows. Inside each outer training window
an inner walk-forward loop picks the configuration, which is then scored once on the
untouched outer test window. The mode is opt-in: an unset `validation.nested` leaves
every specification digest and every default result exactly as before.
"""

from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError
from quanta.domain.analytics import DatasetParams, generate
from quanta.domain.research import nested, pipeline, provenance, validation
from quanta.domain.research.spec import (
    CostSpec,
    ExperimentSpec,
    NestedSpec,
    StrategySpec,
    ValidationSpec,
)
from quanta.execution.runner import ExecutionError, run
from quanta.services import experiments
from test_research_registry import API, create, finish, get, rerun, small_spec

COSTS = CostSpec()
CROSSOVER = """def strategy(data, params):
    return sma(data["close"], params["fast"]) > sma(data["close"], params["slow"])
"""
GRID = [{"fast": f, "slow": s} for f in (10, 20, 50) for s in (100, 200)]
# The fields of an outer fold that its training (the inner loop) produces.
TRAINING = (
    "train",
    "bars",
    "inner",
    "inner_validation_sharpes",
    "inner_validation_sharpe",
    "chosen",
    "params",
    "in_sample_sharpe",
)


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture(scope="module")
def bars():
    return generate(DatasetParams())  # three years of seed-42 GBM: 756 bars


def crossover(bars, fast, slow):
    """Causal trend signals, computed with pandas: bar t reads closes up to t only."""
    close = pd.Series([b["close"] for b in bars], dtype=float)
    fast_mean = close.rolling(fast, min_periods=1).mean()
    slow_mean = close.rolling(slow, min_periods=1).mean()
    return [bool(v) for v in fast_mean > slow_mean]


def signals_for(bars, grid=GRID):
    return [crossover(bars, c["fast"], c["slow"]) for c in grid]


def settings(anchored=False, embargo=5, horizon=10, **inner) -> ValidationSpec:
    return ValidationSpec(
        train_bars=252,
        test_bars=126,
        anchored=anchored,
        nested=NestedSpec(embargo_bars=embargo, label_horizon_bars=horizon, **inner),
    )


def run_nested(bars, setting, grid=GRID, base_index=0):
    return nested.walk_forward(bars, signals_for(bars, grid), grid, base_index, COSTS, setting)


def perturbed(bars, start, end, seed):
    """Bars with a seeded random walk multiplied into the prices of [start, end)."""
    rng = np.random.default_rng(seed)
    shock = np.exp(np.cumsum(rng.normal(0, 0.03, end - start)))
    out = [dict(b) for b in bars]
    for i, factor in zip(range(start, end), shock):
        for key in ("open", "high", "low", "close"):
            out[i][key] = bars[i][key] * float(factor)
    return out


def training(row):
    return {key: row[key] for key in TRAINING}


def serial(code):
    def run_many(jobs, on_done):
        results = []
        for job_data, params in jobs:
            try:
                results.append(run(code, job_data, params))
            except ExecutionError as error:
                results.append({"error": str(error)})
            on_done()
        return results

    return run_many


def execute(spec):
    bars = generate(spec.dataset.params)
    return pipeline.execute(spec, bars, serial(spec.strategy.code), lambda *_: None)


def small(nested_spec=None, **validation_fields) -> ExperimentSpec:
    return ExperimentSpec(
        strategy=StrategySpec(
            name="Trend rule",
            code=CROSSOVER,
            parameters=[
                {"name": "fast", "values": [10, 20]},
                {"name": "slow", "values": [100, 150]},
            ],
            base={"fast": 20, "slow": 150},
        ),
        validation=ValidationSpec(
            permutations=20, seed_paths=0, nested=nested_spec, **validation_fields
        ),
    )


# ---------------------------------------------------------------- the specification


def test_nested_is_omitted_from_every_dump_while_unset():
    assert "nested" not in ExperimentSpec().model_dump(mode="json")["validation"]
    assert "nested" not in ValidationSpec(nested=None).model_dump()
    explicit = ExperimentSpec.model_validate({"validation": {"nested": None}})
    assert explicit.model_dump(mode="json") == ExperimentSpec().model_dump(mode="json")
    assert provenance.digest(explicit.model_dump(mode="json")) == provenance.digest(
        ExperimentSpec().model_dump(mode="json")
    )


def test_a_specification_stored_before_m6_round_trips_unchanged():
    stored = small_spec()
    stored["validation"].update(anchored=True, train_bars=300, test_bars=100)
    frozen = json.loads(json.dumps(stored))
    again = ExperimentSpec.model_validate(stored).model_dump(mode="json")
    assert again == frozen
    configuration = experiments._configuration(again)
    assert provenance.digest(configuration) == provenance.digest(experiments._configuration(frozen))


def test_a_set_nested_mode_is_part_of_the_configuration_fingerprint():
    plain = ExperimentSpec().model_dump(mode="json")
    on = ExperimentSpec(validation=ValidationSpec(nested=NestedSpec())).model_dump(mode="json")
    assert on["validation"]["nested"] == {
        "inner_train_bars": 126,
        "inner_validation_bars": 63,
        "inner_anchored": False,
        "embargo_bars": 5,
        "label_horizon_bars": 0,
    }
    assert provenance.digest(experiments._configuration(on)) != provenance.digest(
        experiments._configuration(plain)
    )
    # The trial keys hash the code, the data and the parameters, not the validation:
    # nesting evaluates the same grid, so it adds no trials.
    assert experiments._trial_keys(on, "code") == experiments._trial_keys(plain, "code")


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"inner_train_bars": 41}, "greater than or equal to 42"),
        ({"inner_validation_bars": 20}, "greater than or equal to 21"),
        ({"embargo_bars": -1}, "greater than or equal to 0"),
        ({"label_horizon_bars": 64}, "less than or equal to 63"),
        ({"inner_train_bars": 60, "embargo_bars": 60}, "shorter than the inner training"),
        ({"inner_train_bars": 50, "label_horizon_bars": 55}, "shorter than the inner training"),
    ],
)
def test_nested_settings_are_bounded(fields, message):
    with pytest.raises(ValidationError, match=message):
        NestedSpec(**fields)


def test_the_new_module_is_fingerprinted_as_part_of_the_research_engine():
    assert "domain/research/nested.py" in provenance.ENGINE_SOURCES


# ---------------------------------------------------------------- the fold layout


def test_split_carves_the_embargo_and_the_purged_samples_from_the_training_tail():
    # Training from bar 0, evaluation [252, 378), embargo k = 5, label horizon h = 10.
    # A sample t has the label window [t, t + 10]; it overlaps [252, 378) when
    # t + 10 >= 252, so samples 242..251 are unusable. The embargo removes the last
    # 5 of them (247..251) from both sides; purging drops the other 5 (242..246).
    assert nested.split(0, 252, 378, 5, 10) == nested.Fold(
        train=(0, 242), purged=(242, 247), embargo=(247, 252), evaluate=(252, 378)
    )
    # h <= k: every overlapping label already starts inside the embargo, nothing is
    # purged. k = 10, h = 3: labels of t >= 249 overlap, and 242..251 is embargo.
    assert nested.split(0, 252, 378, 10, 3) == nested.Fold(
        train=(0, 242), purged=(242, 242), embargo=(242, 252), evaluate=(252, 378)
    )
    # No gap at all: the walk-forward split.
    assert nested.split(126, 378, 504, 0, 0) == nested.Fold(
        train=(126, 378), purged=(378, 378), embargo=(378, 378), evaluate=(378, 504)
    )


def test_hand_worked_layout_on_the_default_dataset():
    # 756 bars, 252 training and 126 test bars, rolling: the walk-forward test windows
    # start at 252, 378, 504 and 630. With k = 5 and h = 10 the gap before each test
    # window is max(5, 10) = 10 bars: 5 purged, then 5 embargoed.
    outer = nested.outer_folds(756, settings(embargo=5, horizon=10))
    assert outer == [
        nested.Fold(train=(0, 242), purged=(242, 247), embargo=(247, 252), evaluate=(252, 378)),
        nested.Fold(train=(126, 368), purged=(368, 373), embargo=(373, 378), evaluate=(378, 504)),
        nested.Fold(train=(252, 494), purged=(494, 499), embargo=(499, 504), evaluate=(504, 630)),
        nested.Fold(train=(378, 620), purged=(620, 625), embargo=(625, 630), evaluate=(630, 756)),
    ]
    assert [f.evaluate for f in outer] == [
        (c, d) for _, _, c, d in validation.folds(756, 252, 126, False)
    ]
    # Inside the first outer fold's training samples [0, 242): 126 inner training bars,
    # so the first validation window starts at 0 + 126 and runs 63 bars to 189. The
    # second starts at 189 and is cut at 242 (53 bars, at least the 21-bar minimum).
    # A third would start at 242 and have no bars. Each inner fold carves the same
    # 10-bar gap from its own training window: 126 - 10 = 116, 189 - 10 = 179.
    rolling = NestedSpec(embargo_bars=5, label_horizon_bars=10)
    assert nested.inner_folds(0, 242, rolling) == [
        nested.Fold(train=(0, 116), purged=(116, 121), embargo=(121, 126), evaluate=(126, 189)),
        nested.Fold(train=(63, 179), purged=(179, 184), embargo=(184, 189), evaluate=(189, 242)),
    ]
    # Second outer fold, samples [126, 368): validation windows [252, 315) and [315, 368).
    assert nested.inner_folds(126, 368, rolling) == [
        nested.Fold(train=(126, 242), purged=(242, 247), embargo=(247, 252), evaluate=(252, 315)),
        nested.Fold(train=(189, 305), purged=(305, 310), embargo=(310, 315), evaluate=(315, 368)),
    ]
    # Anchored inner training starts at the outer window's first sample every time.
    anchored = NestedSpec(embargo_bars=5, label_horizon_bars=10, inner_anchored=True)
    assert [f.train for f in nested.inner_folds(126, 368, anchored)] == [(126, 242), (126, 305)]


def test_the_embargo_alone_when_the_label_horizon_is_shorter():
    # k = 10, h = 3: the gap is 10 bars, all embargo; nothing is purged.
    outer = nested.outer_folds(756, settings(embargo=10, horizon=3))
    assert outer[0] == nested.Fold(
        train=(0, 242), purged=(242, 242), embargo=(242, 252), evaluate=(252, 378)
    )
    assert nested.inner_folds(0, 242, NestedSpec(embargo_bars=10, label_horizon_bars=3))[0] == (
        nested.Fold(train=(0, 116), purged=(116, 116), embargo=(116, 126), evaluate=(126, 189))
    )


def test_anchored_outer_windows_grow_and_keep_only_the_latest_inner_folds():
    # Anchored: the fourth outer fold trains on [0, 620) (630 - 10). 21-bar inner
    # validation windows from 126 to 620 make floor((620 - 126) / 21) = 23 full windows
    # (to 609); the remaining 11 bars are under the minimum. Only the latest 12 are kept,
    # those closest to the outer test window: they start at 126 + 21 * 11 = 357.
    outer = nested.outer_folds(756, settings(anchored=True, embargo=5, horizon=10))
    assert [f.train for f in outer] == [(0, 242), (0, 368), (0, 494), (0, 620)]
    short = NestedSpec(embargo_bars=5, label_horizon_bars=10, inner_validation_bars=21)
    inner = nested.inner_folds(0, 620, short)
    assert len(inner) == nested.MAX_INNER_FOLDS == 12
    assert inner[0].evaluate == (357, 378) and inner[-1].evaluate == (588, 609)


def test_no_training_sample_touches_a_gap_or_a_later_window_for_random_settings():
    rng = np.random.default_rng(7)
    checked = 0
    for _ in range(300):
        n = int(rng.integers(400, 3000))
        inner_train = int(rng.integers(42, 300))
        spec = ValidationSpec(
            train_bars=int(rng.integers(126, 800)),
            test_bars=int(rng.integers(63, 300)),
            anchored=bool(rng.integers(2)),
            nested=NestedSpec(
                inner_train_bars=inner_train,
                inner_validation_bars=int(rng.integers(21, 150)),
                inner_anchored=bool(rng.integers(2)),
                embargo_bars=int(rng.integers(0, min(64, inner_train))),
                label_horizon_bars=int(rng.integers(0, min(64, inner_train))),
            ),
        )
        k, h = spec.nested.embargo_bars, spec.nested.label_horizon_bars

        def check(fold, nominal_start):
            (s, e), (p0, p1), (e0, e1), (c, d) = (
                fold.train,
                fold.purged,
                fold.embargo,
                fold.evaluate,
            )
            assert s == nominal_start and s <= e == p0 <= p1 == e0 <= e1 == c < d
            assert e1 - e0 == min(k, c - s)  # the embargo is k bars, unless clipped
            # Purged: exactly the non-embargoed samples whose label [t, t + h] reaches c.
            assert list(range(p0, p1)) == [t for t in range(s, e0) if t + h >= c]
            assert e == s or (e - 1) + h < c  # no kept label reaches the evaluation window

        outer = nested.outer_folds(n, spec)
        windows = validation.folds(n, spec.train_bars, spec.test_bars, spec.anchored)
        assert [f.evaluate for f in outer] == [(c, d) for _, _, c, d in windows]
        for fold, (a, _, _, _) in zip(outer, windows):
            check(fold, a)
            start, end = fold.train
            inner = nested.inner_folds(start, end, spec.nested)
            assert len(inner) <= nested.MAX_INNER_FOLDS
            for i, f in enumerate(inner):
                v, w = f.evaluate
                check(f, start if spec.nested.inner_anchored else v - inner_train)
                assert start <= f.train[0] and w <= end  # inside the outer training samples
                assert nested.MIN_INNER_VALIDATION <= w - v <= spec.nested.inner_validation_bars
                if i:
                    assert inner[i - 1].evaluate[1] == v  # contiguous validation windows
                checked += 1
    assert checked > 1000


# ---------------------------------------------------------------- leakage


@pytest.mark.parametrize("anchored", [False, True])
def test_perturbing_outer_test_bars_never_changes_an_inner_selection(bars, anchored):
    setting = settings(anchored=anchored, embargo=5, horizon=10)
    original = run_nested(bars, setting)
    assert original["status"] == "completed" and len(original["folds"]) == 4
    folds = nested.outer_folds(len(bars), setting)
    for j, fold in enumerate(folds):
        c, d = fold.evaluate
        for seed in range(6):
            # The outer test window only, then everything from it to the end.
            for end in (d, len(bars)):
                moved = run_nested(perturbed(bars, c, end, seed), setting)
                for i in range(j + 1):
                    assert training(moved["folds"][i]) == training(original["folds"][i])
                # Not vacuous: the outer test evaluation read the moved bars. (The chosen
                # configuration can sit in cash through a window; the stitched curve's
                # buy-and-hold line still covers every test bar.)
                assert moved["equity_curve"] != original["equity_curve"]


@pytest.mark.parametrize("anchored", [False, True])
def test_perturbing_the_embargo_or_purge_gap_never_changes_training(bars, anchored):
    setting = settings(anchored=anchored, embargo=5, horizon=10)
    original = run_nested(bars, setting)
    for j, fold in enumerate(nested.outer_folds(len(bars), setting)):
        gaps = {
            "purge": fold.purged,
            "embargo": fold.embargo,
            "both": (fold.purged[0], fold.evaluate[0]),
        }
        # Not vacuous: the same perturbation of the fold's training samples does move
        # its training.
        for seed in range(4):
            moved = run_nested(perturbed(bars, *fold.train, seed), setting)
            assert training(moved["folds"][j]) != training(original["folds"][j]), (j, seed)
        for name, (start, end) in gaps.items():
            assert end - start == {"purge": 5, "embargo": 5, "both": 10}[name]
            for seed in range(4):
                moved = run_nested(perturbed(bars, start, end, seed), setting)
                for i in range(j + 1):
                    assert training(moved["folds"][i]) == training(original["folds"][i]), (name, j)


def test_the_inner_loop_reads_only_the_outer_training_samples(bars):
    # Bars at or after the outer fold's last training sample, scored or not, are
    # replaced by garbage; the configuration chosen for that fold does not move.
    setting = settings(embargo=5, horizon=10)
    original = run_nested(bars, setting)
    for j, fold in enumerate(nested.outer_folds(len(bars), setting)):
        cut = fold.train[1]
        wrecked = [dict(b) for b in bars]
        for b in wrecked[cut:]:
            b.update(open=1.0, high=1.0, low=1.0, close=1.0)
        moved = run_nested(wrecked, setting)
        assert training(moved["folds"][j]) == training(original["folds"][j])


# ---------------------------------------------------------------- reduction and output


@pytest.mark.parametrize("anchored", [False, True])
def test_one_configuration_without_gaps_reduces_to_walk_forward(bars, anchored):
    grid = [{"fast": 20, "slow": 150}]
    setting = settings(anchored=anchored, embargo=0, horizon=0)
    signal_sets = signals_for(bars, grid)
    single = validation.walk_forward(bars, signal_sets, grid, 0, COSTS, setting)
    out = nested.walk_forward(bars, signal_sets, grid, 0, COSTS, setting)
    assert single["status"] == out["status"] == "completed"
    for key in ("mode", "train_bars", "test_bars", "out_of_sample", "untested_tail_bars"):
        assert out[key] == single[key], key
    assert out["equity_curve"] == single["equity_curve"]
    assert len(out["folds"]) == len(single["folds"]) == 4
    for row, reference in zip(out["folds"], single["folds"]):
        assert {key: row[key] for key in reference} == reference
    assert {key: out["aggregate"][key] for key in single["aggregate"]} == single["aggregate"]
    assert out["stability"]["choices"] == [{"index": 0, "params": grid[0], "folds": 4}]


def test_the_output_reports_selections_inner_scores_and_stability(bars):
    setting = settings(embargo=5, horizon=10)
    signal_sets = signals_for(bars)
    out = nested.walk_forward(bars, signal_sets, GRID, 3, COSTS, setting)
    assert out["inner"] == {
        "mode": "rolling",
        "train_bars": 126,
        "validation_bars": 63,
        "embargo_bars": 5,
        "label_horizon_bars": 10,
    }
    for row, fold in zip(out["folds"], nested.outer_folds(len(bars), setting)):
        assert row["bars"] == {
            "train": list(fold.train),
            "purged": list(fold.purged),
            "embargo": list(fold.embargo),
            "test": list(fold.evaluate),
        }
        inner = nested.inner_folds(*fold.train, setting.nested)
        assert row["inner"] == [
            {
                "train": list(f.train),
                "purged": list(f.purged),
                "embargo": list(f.embargo),
                "validation": list(f.evaluate),
            }
            for f in inner
        ]
        # Each configuration's inner score: the mean of its validation-window Sharpe
        # ratios, recomputed here window by window. A window spent in cash (undefined
        # Sharpe) counts as 0; undefined on every window means no score.
        for index, signals in enumerate(signal_sets):
            sharpes = [
                validation.segment(bars, signals, *f.evaluate, COSTS)["metrics"]["sharpe"]
                for f in inner
            ]
            score = row["inner_validation_sharpes"][index]
            if all(s is None for s in sharpes):
                assert score is None
            else:
                expected = sum(0.0 if s is None else s for s in sharpes) / len(sharpes)
                assert score == pytest.approx(expected, rel=1e-12)
        scores = row["inner_validation_sharpes"]
        ranked = [-np.inf if s is None else s for s in scores]
        assert row["chosen"] == ranked.index(max(ranked))
        assert row["params"] == GRID[row["chosen"]]
        assert row["inner_validation_sharpe"] == scores[row["chosen"]]
        chosen = signal_sets[row["chosen"]]
        a, e = fold.train
        c, d = fold.evaluate
        assert (
            row["in_sample_sharpe"]
            == validation.segment(bars, chosen, a, e, COSTS)["metrics"]["sharpe"]
        )
        oos = validation.segment(bars, chosen, c, d, COSTS)["metrics"]
        assert (row["out_of_sample_sharpe"], row["out_of_sample_return"]) == (
            oos["sharpe"],
            oos["total_return"],
        )
        base = validation.segment(bars, signal_sets[3], c, d, COSTS)["metrics"]
        assert row["base_out_of_sample_sharpe"] == base["sharpe"]
    choices = [row["chosen"] for row in out["folds"]]
    stability = out["stability"]
    assert sum(c["folds"] for c in stability["choices"]) == len(choices)
    assert {c["index"]: c["folds"] for c in stability["choices"]} == {
        i: choices.count(i) for i in set(choices)
    }
    counts = [c["folds"] for c in stability["choices"]]
    assert counts == sorted(counts, reverse=True)
    assert stability["modal_share"] == max(counts) / len(choices)
    sharpes = [
        row["out_of_sample_sharpe"]
        for row in out["folds"]
        if row["out_of_sample_sharpe"] is not None
    ]
    spread = stability["out_of_sample_sharpe"]
    assert (spread["min"], spread["max"]) == (min(sharpes), max(sharpes))
    assert spread["median"] == pytest.approx(float(np.median(sharpes)), rel=1e-12)
    assert spread["stdev"] == pytest.approx(float(np.std(sharpes, ddof=1)), rel=1e-12)
    aggregate = out["aggregate"]
    assert aggregate["distinct_choices"] == len(set(choices))
    validation_scores = [row["inner_validation_sharpe"] for row in out["folds"]]
    assert aggregate["mean_inner_validation_sharpe"] == pytest.approx(
        float(np.mean(validation_scores)), rel=1e-12
    )
    json.dumps(out, allow_nan=False)


def test_a_failed_configuration_is_never_selected(bars):
    signal_sets = signals_for(bars)
    signal_sets[1] = None  # the strategy raised on this configuration
    out = nested.walk_forward(bars, signal_sets, GRID, 0, COSTS, settings())
    assert all(row["inner_validation_sharpes"][1] is None for row in out["folds"])
    assert all(row["chosen"] != 1 for row in out["folds"])


def test_skip_reasons_state_what_is_missing(bars):
    off = ValidationSpec(walk_forward=False, nested=NestedSpec())
    out = nested.walk_forward(bars, signals_for(bars), GRID, 0, COSTS, off)
    assert out["status"] == "skipped" and "walk-forward" in out["reason"]
    short = nested.walk_forward(bars[:440], signals_for(bars[:440]), GRID, 0, COSTS, settings())
    assert short["status"] == "skipped" and "441 bars" in short["reason"]
    # 252 training bars cannot hold 200 inner training bars, a 21-bar validation window
    # and a 40-bar gap: 200 + 21 + 40 = 261.
    tight = settings(embargo=40, horizon=0, inner_train_bars=200)
    out = nested.walk_forward(bars, signals_for(bars), GRID, 0, COSTS, tight)
    assert out["status"] == "skipped" and "261" in out["reason"]


def test_the_enabled_defaults_make_two_inner_folds_on_the_default_dataset():
    spec = ValidationSpec(nested=NestedSpec())
    for fold in nested.outer_folds(756, spec):
        assert len(nested.inner_folds(*fold.train, spec.nested)) == 2


# ---------------------------------------------------------------- the pipeline


def test_default_runs_never_reach_the_nested_mode(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("nested.walk_forward ran for a specification without it")

    monkeypatch.setattr(nested, "walk_forward", refuse)
    results = execute(small())
    assert set(results["validation"]) == {"train_test", "walk_forward"}


def test_a_nested_run_is_deterministic_and_keeps_the_other_results():
    spec = small(NestedSpec())
    first = execute(spec)
    second = execute(spec)
    assert provenance.digest(first) == provenance.digest(second)
    out = first["validation"]["nested"]
    assert out["status"] == "completed" and len(out["folds"]) == 4
    plain = execute(small())
    # Walk-forward, the split, the robustness tests and the overfitting diagnostics are
    # computed exactly as without the mode. Only the random-timing seed differs: it
    # hashes the whole specification, which now includes the nested settings.
    for key in ("train_test", "walk_forward"):
        assert first["validation"][key] == plain["validation"][key]
    for key in ("headline", "benchmarks", "robustness", "lookahead", "configurations"):
        assert first[key] == plain[key]
    for key in ("deflated_sharpe", "pbo", "trials", "concentration"):
        assert first["diagnostics"][key] == plain["diagnostics"][key]
    assert first["seeds"]["random_timing"] != plain["seeds"]["random_timing"]


# ---------------------------------------------------------------- the API


def test_the_experiment_api_runs_and_reproduces_a_nested_specification(client):
    spec = small_spec()
    spec["validation"]["nested"] = {"embargo_bars": 3, "label_horizon_bars": 8}
    detail = create(client, spec=spec)
    stored = get(client, detail["id"])["spec"]["validation"]["nested"]
    assert stored == {
        "inner_train_bars": 126,
        "inner_validation_bars": 63,
        "inner_anchored": False,
        "embargo_bars": 3,
        "label_horizon_bars": 8,
    }
    run = finish(client, detail["active_run"]["id"])
    out = run["results"]["validation"]["nested"]
    assert out["status"] == "completed"
    assert out["inner"]["embargo_bars"] == 3 and out["inner"]["label_horizon_bars"] == 8
    # The first test window starts at 252: purged [252 - 8, 252 - 3), embargo [249, 252).
    assert out["folds"][0]["bars"]["purged"] == [244, 249]
    assert out["folds"][0]["bars"]["embargo"] == [249, 252]
    assert run["spec"]["experiment"]["validation"]["nested"] == stored
    copied = finish(client, rerun(client, run["id"])["id"])
    assert copied["reproduction"]["verdict"] == "identical"
    assert copied["results"] == run["results"]
    note = client.get(f"{API}/experiments/{detail['id']}/report").text
    assert "Nested walk-forward: an inner rolling walk-forward" in note
    assert "| Fold | Test window | Chosen | Inner validation Sharpe (IS) |" in note
    page = client.get(f"{API}/experiments/{detail['id']}/report", params={"format": "html"}).text
    assert "stitched out-of-sample Sharpe" in page and "Inner validation Sharpe (IS)" in page

    # A specification sent with an explicit null is stored exactly like the default.
    plain = small_spec()
    plain["validation"]["nested"] = None
    unset = create(client, spec=plain, run=False)
    assert "nested" not in get(client, unset["id"])["spec"]["validation"]
    options = client.get(f"{API}/options").json()
    assert "nested" not in options["defaults"]["validation"]


def test_editing_away_the_nested_mode_restores_the_default_fingerprint(client):
    spec = small_spec()
    spec["validation"]["nested"] = {}
    detail = create(client, spec=spec, run=False)
    assert get(client, detail["id"])["spec"]["validation"]["nested"]["inner_train_bars"] == 126
    cleared = copy.deepcopy(spec)
    cleared["validation"]["nested"] = None
    response = client.patch(f"{API}/experiments/{detail['id']}", json={"spec": cleared})
    assert response.status_code == 200, response.text
    assert get(client, detail["id"])["spec"] == small_spec()
