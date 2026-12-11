"""Gaussian-process Bayesian optimization with selectable acquisition functions (labs M15A).

The `gp` algorithm fits scikit-learn's GaussianProcessRegressor (Matern 5/2 with one length
scale per input, plus white noise) to a study's completed trials and proposes the next
configuration by maximising Expected Improvement, the Upper Confidence Bound or the
Probability of Improvement. Domain tests drive it through the M7 hand-built context
(`search`); API tests run it through the worker.
"""

from __future__ import annotations

import math
import statistics

import numpy as np
import pytest
from pydantic import ValidationError
from quanta.domain.research.hpo import gp, optimizers, study
from quanta.domain.research.hpo import space as spaces
from test_optimization import (
    UNIT,
    Host,
    bowl,
    experiment,
    queue_study,
    search,
    sequence,
    trial_table,
)
from test_research_registry import API, create, finish, get

MIXED = {
    "window": {"type": "integer", "low": 5, "high": 120, "step": 5},
    "rate": {"type": "float", "low": 0.0001, "high": 0.1, "log": True},
    "model": {"type": "categorical", "choices": ["tree", "linear", "forest"]},
    "depth": {
        "type": "integer",
        "low": 2,
        "high": 8,
        "condition": {"parameter": "model", "equals": "tree"},
    },
    "alpha": {"type": "float", "low": 0, "high": 1, "step": 0.25},
    "scale": {"type": "integer", "low": 1, "high": 1000, "log": True},
    "fixed": {"type": "categorical", "choices": [3]},
}


def parsed(space: dict) -> spaces.Space:
    return study.StudySpec(search_space=space).search_space


def mixed_value(params, step):
    """Best at model=linear, window=60, rate=0.01, scale=100; depth helps a tree a little."""
    return (
        {"tree": 0.0, "linear": 1.0, "forest": 0.3}[params["model"]]
        + 0.02 * params.get("depth", 0)
        - ((params["window"] - 60) / 115) ** 2
        - (math.log10(params["rate"]) + 2) ** 2 / 9
        - (math.log10(params["scale"]) - 2) ** 2 / 9
    )


# ---------------------------------------------------------------- acquisition functions


def test_expected_improvement_matches_hand_computed_values():
    # z = (mean - best - xi) / std and EI = (mean - best - xi) Φ(z) + std φ(z).
    # best 0.5, xi 0.1: z = 0.4 (Φ 0.6554217416, φ 0.3682701403) and z = 2.8
    # (Φ 0.9974448697, φ 0.0079154516); xi 0, mean 0, std 2: z = -0.25.
    found = gp.expected_improvement(np.array([1.0, 2.0]), np.array([1.0, 0.5]), 0.5, 0.1)
    assert found == pytest.approx([0.630438836947453, 1.400380543328891], rel=1e-12)
    found = gp.expected_improvement(np.array([0.0]), np.array([2.0]), 0.5, 0.0)
    assert found == pytest.approx([0.5726893964471604], rel=1e-12)
    # Without uncertainty the improvement is certain: max(mean - best - xi, 0).
    found = gp.expected_improvement(np.array([0.5, 2.0]), np.array([0.0, 0.0]), 0.5, 0.1)
    assert found == pytest.approx([0.0, 1.4], abs=1e-15)


def test_probability_of_improvement_matches_hand_computed_values():
    found = gp.probability_of_improvement(np.array([1.0, 2.0]), np.array([1.0, 0.5]), 0.5, 0.1)
    assert found == pytest.approx([0.6554217416103242, 0.9974448696695721], rel=1e-12)
    found = gp.probability_of_improvement(np.array([0.5, 2.0]), np.array([0.0, 0.0]), 0.5, 0.1)
    assert list(found) == [0.0, 1.0]


def test_upper_confidence_bound_matches_hand_computed_values():
    found = gp.upper_confidence_bound(
        np.array([1.0, 2.0, 0.0, 0.5]), np.array([1.0, 0.5, 2.0, 0]), 2
    )
    assert list(found) == [3.0, 3.0, 4.0, 0.5]


def test_the_acquisition_is_chosen_by_name():
    mean, std = np.array([1.0]), np.array([1.0])
    assert gp.acquire("ei", mean, std, 0.5, xi=0.1, kappa=9) == pytest.approx([0.630438836947453])
    assert gp.acquire("pi", mean, std, 0.5, xi=0.1, kappa=9) == pytest.approx([0.6554217416103242])
    assert gp.acquire("ucb", mean, std, 0.5, xi=9, kappa=2) == pytest.approx([3.0])
    assert gp.ACQUISITIONS == ("ei", "ucb", "pi")


# ---------------------------------------------------------------- inputs


def test_numbers_are_scaled_to_the_unit_interval_and_choices_one_hot_encoded():
    encoder = gp.Encoder(parsed(MIXED))
    # window, rate, model (3 columns), depth, alpha, scale; a single choice has no column.
    assert encoder.dims == 8
    x = encoder.encode(
        {"window": 120, "rate": 0.01, "model": "linear", "alpha": 0.25, "scale": 10, "fixed": 3}
    )
    # rate: log(0.01 / 0.0001) / log(0.1 / 0.0001) = 2/3; scale: log 10 / log 1000 = 1/3.
    # depth is inactive and sits in the middle of its range.
    assert x == pytest.approx([1.0, 2 / 3, 0, 1, 0, 0.5, 0.25, 1 / 3])
    x = encoder.encode(
        {"window": 5, "rate": 0.0001, "model": "tree", "depth": 8, "alpha": 1, "scale": 1}
    )
    assert x == pytest.approx([0, 0, 1, 0, 0, 1, 1, 0])


def test_unit_values_snap_back_onto_each_parameters_own_values():
    encoder = gp.Encoder(parsed(MIXED))
    # 5 + 0.52 * 115 = 64.8, on the step-5 grid: 65.
    assert encoder.snap("window", 0.52) == 65 and isinstance(encoder.snap("window", 0.52), int)
    assert encoder.snap("depth", 0.49) == 5 and encoder.snap("depth", 1.0) == 8
    assert encoder.snap("rate", 2 / 3) == pytest.approx(0.01)
    assert encoder.snap("alpha", 0.6) == 0.5
    assert encoder.snap("scale", 1 / 3) == 10 and isinstance(encoder.snap("scale", 0.5), int)
    # Every snapped value is one Optuna accepts for the distribution `suggest` builds, so
    # a proposal is never silently replaced by an independent random draw.
    optuna = optimizers._optuna()
    space = parsed(MIXED)
    for name in ("window", "rate", "depth", "alpha", "scale"):
        distribution = optimizers._distribution(optuna, space[name])
        for u in np.linspace(0, 1, 201):
            value = encoder.snap(name, float(u))
            assert distribution._contains(distribution.to_internal_repr(value)), (name, u, value)
            assert space[name].low <= value <= space[name].high


# ---------------------------------------------------------------- the sampler


def gp_settings(**extra) -> dict:
    return {"algorithm": "gp", "search_space": UNIT, "max_trials": 20, "startup_trials": 5, **extra}


@pytest.mark.parametrize("acquisition", gp.ACQUISITIONS)
def test_each_acquisition_beats_random_search_on_a_smooth_objective(acquisition):
    """Averaged over five seeds, so no single lucky random draw decides it."""
    regret = {"gp": [], "random": []}
    for seed in range(5):
        found = search(gp_settings(acquisition=acquisition, seed=seed), bowl).best().value
        regret["gp"].append(-found)
        baseline = {"algorithm": "random", "search_space": UNIT, "max_trials": 20, "seed": seed}
        regret["random"].append(-search(baseline, bowl).best().value)
    assert statistics.fmean(regret["gp"]) < 0.25 * statistics.fmean(regret["random"])


def test_a_minimized_objective_is_searched_downhill():
    def distance(params, step):
        return (params["x"] - 0.3) ** 2 + (params["y"] - 0.7) ** 2

    ctx = search(gp_settings(objective="turnover", seed=2), distance)
    startup = [t.value for t in ctx.trials[:5]]
    modelled = [t.value for t in ctx.trials[5:]]
    assert statistics.median(modelled) < statistics.median(startup)
    assert ctx.best().value < min(startup) and ctx.best().value < 0.01


def test_after_its_startup_trials_every_proposal_comes_from_the_model(monkeypatch):
    optuna = optimizers._optuna()
    drawn: list[int] = []
    original = optuna.samplers.RandomSampler.sample_independent

    def spy(self, study_, trial, name, distribution):
        drawn.append(trial.number)
        return original(self, study_, trial, name, distribution)

    monkeypatch.setattr(optuna.samplers.RandomSampler, "sample_independent", spy)
    ctx = search(
        gp_settings(search_space=MIXED, max_trials=14, startup_trials=4, seed=1), mixed_value
    )
    assert len(ctx.trials) == 14
    assert sorted(set(drawn)) == [0, 1, 2, 3]


def test_integer_log_and_categorical_parameters_keep_their_own_values():
    ctx = search(
        gp_settings(search_space=MIXED, max_trials=24, startup_trials=6, seed=3), mixed_value
    )
    for trial in ctx.trials:
        p = trial.params
        assert isinstance(p["window"], int) and 5 <= p["window"] <= 120 and p["window"] % 5 == 0
        assert isinstance(p["scale"], int) and 1 <= p["scale"] <= 1000
        assert 0.0001 <= p["rate"] <= 0.1
        assert p["alpha"] in (0, 0.25, 0.5, 0.75, 1)
        assert p["model"] in ("tree", "linear", "forest") and p["fixed"] == 3
        assert ("depth" in p) == (p["model"] == "tree")
        if "depth" in p:
            assert isinstance(p["depth"], int) and 2 <= p["depth"] <= 8
    modelled = ctx.trials[6:]
    assert sum(t.params["model"] == "linear" for t in modelled) > len(modelled) / 2
    assert ctx.best().params["model"] == "linear"


def test_a_small_discrete_space_is_searched_without_repeats():
    space = {
        "fast": {"type": "categorical", "choices": [10, 20, 50]},
        "slow": {"type": "categorical", "choices": [100, 150, 200]},
    }
    ctx = search(
        gp_settings(search_space=space, max_trials=9, startup_trials=3, seed=6),
        lambda params, step: params["fast"] / params["slow"],
    )
    # The three random startup trials may repeat one another; the model never proposes a
    # configuration already tried.
    startup = {spaces.params_sha256(t.params) for t in ctx.trials[:3]}
    modelled = [spaces.params_sha256(t.params) for t in ctx.trials[3:]]
    assert len(set(modelled)) == 6 and not set(modelled) & startup


def test_parallel_asks_are_reproducible_distinct_and_another_sequence():
    settings = gp_settings(max_trials=16, startup_trials=4, seed=5, parallelism=4)
    batched = sequence(search(settings, bowl))
    assert batched == sequence(search(settings, bowl))
    assert batched != sequence(search({**settings, "parallelism": 1}, bowl))
    # Pending trials are conditioned on (kriging believer), so a batch never asks one point
    # four times.
    points = {(t[1]["x"], t[1]["y"]) for t in batched}
    assert len(points) == 16


def test_infeasible_results_are_avoided_and_never_best():
    ctx = search(
        gp_settings(seed=9, max_trials=20, result_constraints=[{"metric": "turnover", "max": 5}]),
        lambda params, step: params["x"],
        metrics=lambda params: {"turnover": params["x"] * 10},
    )
    best = ctx.best()
    assert best.feasible and 0.45 < best.params["x"] <= 0.5
    # The raw objective is highest deep in the infeasible region (x near 1). Told the worst
    # value there, the model probes the boundary at x = 0.5 instead of chasing it.
    modelled = ctx.trials[5:]
    assert sum(t.params["x"] > 0.75 for t in modelled) <= 4
    assert statistics.median(abs(t.params["x"] - 0.5) for t in modelled) < 0.15


def test_failed_trials_are_told_as_the_worst_value_and_avoided():
    def strategy(data, params):
        if params["x"] > 0.8:
            raise ValueError("unstable")
        return []

    ctx = search(
        gp_settings(seed=4, max_trials=20, retries=0),
        lambda params, step: params["x"],
        host=Host(strategy),
    )
    modelled = ctx.trials[5:]
    assert sum(t.status == "failed" for t in modelled) <= 3
    assert ctx.best().params["x"] > 0.6


def test_the_same_seed_and_history_give_the_same_proposal():
    optuna = optimizers._optuna()
    space = parsed(MIXED)
    distributions = {n: optimizers._distribution(optuna, p) for n, p in space.items()}
    rng = np.random.default_rng(0)
    history = []
    for _ in range(8):
        params = spaces.sample(space, rng)
        history.append(
            optuna.trial.create_trial(
                params=params,
                distributions={n: distributions[n] for n in params},
                value=mixed_value(params, 1),
            )
        )

    def propose(seed: int, acquisition: str = "ei") -> dict:
        sampler = gp.GaussianProcessSampler(
            space, [], seed, acquisition=acquisition, startup_trials=4
        )
        created = optuna.create_study(
            storage=optuna.storages.InMemoryStorage(), sampler=sampler, direction="maximize"
        )
        created.add_trials(history)
        return optimizers.suggest(created.ask(), space)

    first = propose(7)
    assert first == propose(7)
    assert propose(7, "ucb") == propose(7, "ucb")
    assert propose(7, "pi") == propose(7, "pi")
    assert set(first) <= set(space) and ("depth" in first) == (first["model"] == "tree")


def test_a_rejected_sample_is_left_out_and_costs_no_refit(monkeypatch):
    optuna = optimizers._optuna()
    space = parsed(UNIT)
    distributions = {n: optimizers._distribution(optuna, p) for n, p in space.items()}
    sampler = gp.GaussianProcessSampler(
        space, spaces.constraints(["x < 0.9"], space), 0, startup_trials=2
    )
    created = optuna.create_study(
        storage=optuna.storages.InMemoryStorage(), sampler=sampler, direction="maximize"
    )

    def told(x: float, value: float | None = None):
        return optuna.trial.create_trial(
            params={"x": x, "y": 0.5},
            distributions=distributions,
            value=value,
            state=optuna.trial.TrialState.COMPLETE
            if value is not None
            else optuna.trial.TrialState.FAIL,
        )

    created.add_trials([told(0.1 * i, float(i)) for i in range(4)])
    fits = []
    original = gp.Surrogate.fit.__func__
    monkeypatch.setattr(
        gp.Surrogate, "fit", classmethod(lambda cls, *a: fits.append(1) or original(cls, *a))
    )
    first = sampler._model(created, created.get_trials())
    # A sample that broke `x < 0.9`: not a trial, so the same fitted model serves.
    created.add_trial(told(0.95))
    assert sampler._model(created, created.get_trials()) is first and len(fits) == 1
    # A failed trial that met the constraints is learned from, as the worst value.
    created.add_trial(told(0.5))
    assert sampler._model(created, created.get_trials()) is not first and len(fits) == 2


def test_the_optimizer_records_scikit_learn_and_optuna_versions():
    import sklearn

    optimizer = optimizers.make("gp", parsed(UNIT), [], 0, study.StudySpec(**gp_settings()))
    assert optimizer.engine == "scikit-learn"
    assert sklearn.__version__ in optimizer.version()
    assert optimizers._optuna().__version__ in optimizer.version()


# ---------------------------------------------------------------- the request


GP_REFUSED = {
    "several objectives": (
        {"algorithm": "gp", "objectives": ["sharpe", "turnover"]},
        "one objective",
    ),
    "an unknown acquisition": ({"algorithm": "gp", "acquisition": "lcb"}, "acquisition"),
    "an acquisition without gp": ({"algorithm": "tpe", "acquisition": "ei"}, "gp algorithm"),
    "xi without gp": ({"algorithm": "random", "xi": 0.1}, "gp algorithm"),
    "startup trials without gp": ({"startup_trials": 5}, "gp algorithm"),
    "kappa with expected improvement": (
        {"algorithm": "gp", "acquisition": "ei", "kappa": 2},
        "`kappa` applies to the ucb acquisition",
    ),
    "xi with the upper confidence bound": (
        {"algorithm": "gp", "acquisition": "ucb", "xi": 0.1},
        "`xi` applies to the ei and pi acquisitions",
    ),
    "a negative xi": ({"algorithm": "gp", "xi": -0.1}, "xi"),
    "too large an xi": ({"algorithm": "gp", "xi": 1.5}, "xi"),
    "too large a kappa": ({"algorithm": "gp", "acquisition": "ucb", "kappa": 11}, "kappa"),
    "too few startup trials": ({"algorithm": "gp", "startup_trials": 1}, "startup_trials"),
    "too many startup trials": ({"algorithm": "gp", "startup_trials": 101}, "startup_trials"),
}


@pytest.mark.parametrize("settings, message", GP_REFUSED.values(), ids=GP_REFUSED)
def test_an_invalid_gp_request_is_refused_with_a_reason(settings, message):
    with pytest.raises(ValidationError) as caught:
        study.StudySpec(**settings)
    assert message in str(caught.value)


def test_gp_settings_are_frozen_for_gp_only_and_round_trip():
    spec = experiment()
    frozen = study.StudySpec(algorithm="gp", search_space=UNIT, max_trials=30).frozen(spec)
    assert {k: frozen[k] for k in ("acquisition", "xi", "startup_trials")} == {
        "acquisition": "ei",
        "xi": 0.01,
        "startup_trials": 10,
    }
    assert "kappa" not in frozen
    assert study.StudySpec.model_validate(frozen).frozen(spec) == frozen
    ucb = study.StudySpec(algorithm="gp", acquisition="ucb", search_space=UNIT).frozen(spec)
    assert ucb["kappa"] == 1.96 and "xi" not in ucb
    assert study.StudySpec.model_validate(ucb).frozen(spec) == ucb
    pi = study.StudySpec(algorithm="gp", acquisition="pi", xi=0.2, search_space=UNIT)
    assert pi.frozen(spec)["xi"] == 0.2 and "kappa" not in pi.frozen(spec)
    # The startup default follows the budget: a third of max_trials, from 2 to 10.
    for trials, startup in ((2, 2), (6, 2), (12, 4), (30, 10), (200, 10)):
        settings = study.StudySpec(algorithm="gp", search_space=UNIT, max_trials=trials)
        assert settings.frozen(spec)["startup_trials"] == startup
        again = study.StudySpec.model_validate(settings.frozen(spec))
        assert again.frozen(spec) == settings.frozen(spec)
    other = study.StudySpec(algorithm="tpe", search_space=UNIT).frozen(spec)
    assert not {"acquisition", "xi", "kappa", "startup_trials"} & set(other)


# ---------------------------------------------------------------- through the API

FAST_SLOW = {
    "fast": {"type": "integer", "low": 5, "high": 40},
    "slow": {"type": "integer", "low": 60, "high": 200, "step": 10},
}


def test_a_gp_study_runs_through_the_worker_and_records_its_acquisition(client):
    detail = create(client, run=False)
    settings = {
        "algorithm": "gp",
        "acquisition": "ucb",
        "kappa": 1.5,
        "startup_trials": 3,
        "search_space": FAST_SLOW,
        "max_trials": 6,
        "seed": 4,
    }
    done = finish(client, queue_study(client, detail["id"], **settings)["id"])
    frozen = done["spec"]["study"]
    assert frozen["acquisition"] == "ucb" and frozen["kappa"] == 1.5 and "xi" not in frozen
    results = done["results"]
    assert results["algorithm"] == "gp"
    assert results["optimizer"]["engine"] == "scikit-learn"
    assert results["limits"]["gp"] == {"acquisition": "ucb", "kappa": 1.5, "startup_trials": 3}
    assert done["summary"]["study"]["acquisition"] == results["limits"]["gp"]
    assert results["best"]["number"] is not None
    rows = trial_table(client, done["id"])["trials"]
    assert [r["number"] for r in rows] == list(range(6))
    assert all(r["status"] == "complete" for r in rows)
    # The same study again gives the same trial sequence.
    again = finish(client, queue_study(client, detail["id"], **settings)["id"])
    assert again["results"]["trial_sequence_sha256"] == results["trial_sequence_sha256"]


@pytest.mark.parametrize("settings, message", GP_REFUSED.values(), ids=GP_REFUSED)
def test_an_invalid_gp_study_is_refused_with_422(client, settings, message):
    detail = create(client, run=False)
    response = client.post(f"{API}/experiments/{detail['id']}/studies", json=settings)
    assert response.status_code == 422, response.text
    assert message in str(response.json()["detail"])
    assert get(client, detail["id"])["runs"] == []


def test_a_guest_gp_study_keeps_the_guest_limits(client):
    detail = create(client, run=False)
    response = client.post(
        f"{API}/experiments/{detail['id']}/studies",
        json={"algorithm": "gp", "max_trials": 51},
    )
    assert response.status_code == 422, response.text
    assert "guest" in response.json()["detail"] and "max_trials" in response.json()["detail"]
