"""Risk lab: reference values, reports as artifacts, LVaR from a stored simulation and
the Monte Carlo correlation setting (docs/RISK_LAB.md).

- Total return, CAGR, volatility, downside deviation, Sharpe, Sortino, Calmar, maximum
  drawdown and recovery match values computed outside the code: the literals below
  come from 50-digit Decimal arithmetic, and each test checks them again with a second
  formula in plain Python (`statistics`, `math`, `fractions`). No expected value comes
  from `quanta`.
- Every stored report is an M1 artifact with its provenance. A report may name a
  completed research run of its owner and then appears in that run's lineage; another
  owner's run is a 404 and a run that is not completed a 409.
- The liquidity section can take its depth and spreads from a stored market
  simulation's book snapshots: the inputs are recorded, labelled simulated and
  deterministic, and the fixture path is unchanged.
- The Monte Carlo correlation override is checked against the model and the number of
  assets, and the methodology states which correlation the simulation used.
"""

import hashlib
import itertools
import json
import math
import statistics
import uuid
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.db.models import Artifact, Portfolio, ResearchExperiment, ResearchRun
from quanta.db.session import engine
from quanta.domain.research import provenance
from quanta.domain.risk import montecarlo, performance, report
from quanta.main import app
from quanta.services import artifacts
from sqlmodel import Session

RISK = "/api/v1/risk"
MARKETS = "/api/v1/simulator/markets"
# 3 % a year compounded daily, the risk-free rate per period (recomputed here, not imported).
RF_DAILY = 1.03 ** (1 / 252) - 1

# Series A: mean 0.05 / 5 = 0.01; deviations 0.09, -0.21, 0.04, 0.19, -0.11, whose squares
# sum to 0.102, so the sample variance is 0.102 / 4 = 0.0255. Wealth 1.1, 0.88, 0.924,
# 1.1088, 0.99792: total return -0.00208, and the deepest fall is 1.1 -> 0.88, 20 %.
SERIES_A = [0.1, -0.2, 0.05, 0.2, -0.1]
EXPECTED_A = {
    "total_return": -0.00208,
    # 0.99792 ** (252 / 5) - 1
    "cagr": -0.099622515794733281,
    # sqrt(0.0255) x sqrt(252)
    "volatility": 2.5349556209133130,
    # Only -0.2 and -0.1 fall below r_f: sqrt(((0.2 + r_f)^2 + (0.1 + r_f)^2) / 5) x sqrt(252)
    "downside_deviation": 1.5885681135319983,
    # (0.01 - r_f) / sqrt(0.0255) x sqrt(252)
    "sharpe": 0.98243907844683847,
    # (0.01 - r_f) x 252 / downside deviation
    "sortino": 1.5677259557832260,
    "max_drawdown": 0.2,
    # CAGR / 0.2
    "calmar": -0.49811257897366641,
    "expected_return": 2.52,
}

# Series B: 63 periods, a quarter of a year. Wealth 1.25, 1.0, 1.25, then flat: total
# return 0.25 and CAGR 1.25^4 - 1 = 1.44140625 exactly; drawdown 20 % from index 1 to 2,
# regained at index 3; Calmar 1.44140625 / 0.2 = 7.20703125. Mean 0.3 / 63, sample
# variance (0.165 - 0.3^2 / 63) / 62. The 60 zero returns sit below r_f, so they count in
# the downside deviation: sqrt((60 r_f^2 + (0.2 + r_f)^2) / 63) x sqrt(252).
SERIES_B = [0.25, -0.2, 0.25] + [0.0] * 60
EXPECTED_B = {
    "total_return": 0.25,
    "cagr": 1.44140625,
    "volatility": 0.81537642207597550,
    "downside_deviation": 0.40023873303503167,
    "sharpe": 1.4354590498627990,
    "sortino": 2.9243533109307125,
    "max_drawdown": 0.2,
    "calmar": 7.20703125,
    "expected_return": 1.2,
}

# Series C: a constant 0.1 % a period. No dispersion, so no Sharpe; every return is
# above r_f, so no downside and no Sortino; no drawdown, so no Calmar.
SERIES_C = [0.001] * 10
EXPECTED_C = {
    # 1.001^10 - 1
    "total_return": 0.010045120210252210,
    # (1.001^10)^(252 / 10) - 1 = 1.001^252 - 1
    "cagr": 0.28643404437618775,
    "volatility": 0.0,
    "downside_deviation": 0.0,
    "sharpe": None,
    "sortino": None,
    "max_drawdown": 0.0,
    "calmar": None,
    "expected_return": 0.252,
}


def ok(response, status=200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def independent(returns) -> dict:
    """The same measures by a second route: the standard library only."""
    n = len(returns)
    mean = statistics.fmean(returns)
    sd = statistics.stdev(returns)
    wealth = list(itertools.accumulate(returns, lambda w, r: w * (1 + r), initial=1.0))
    peaks = list(itertools.accumulate(wealth, max))
    deepest = max(1 - w / p for w, p in zip(wealth, peaks, strict=True))
    cagr = wealth[-1] ** (252 / n) - 1
    downside = math.sqrt(math.fsum(min(r - RF_DAILY, 0.0) ** 2 for r in returns) / n)
    return {
        "total_return": wealth[-1] - 1,
        "cagr": cagr,
        "volatility": sd * math.sqrt(252),
        "downside_deviation": downside * math.sqrt(252),
        "sharpe": (mean - RF_DAILY) / sd * math.sqrt(252) if sd else None,
        "sortino": (mean - RF_DAILY) / downside * math.sqrt(252) if downside else None,
        "max_drawdown": deepest,
        "calmar": cagr / deepest if deepest else None,
        "expected_return": mean * 252,
    }


def matches(found: dict, expected: dict) -> None:
    for key, value in expected.items():
        if value is None:
            assert found[key] is None, key
        elif value == 0:
            assert found[key] == pytest.approx(0.0, abs=1e-15), key
        else:
            assert found[key] == pytest.approx(value, rel=1e-12), key


# ---------------------------------------------------------------- reference values


@pytest.mark.parametrize(
    ("series", "expected"),
    [(SERIES_A, EXPECTED_A), (SERIES_B, EXPECTED_B), (SERIES_C, EXPECTED_C)],
    ids=["mixed", "quarter", "constant"],
)
def test_performance_matches_independent_reference_values(series, expected):
    matches(independent(series), expected)  # the literals and the second formula agree
    found = performance.summary(series)
    matches(found, expected)
    assert found["periods_per_year"] == 252 and found["risk_free"] == 0.03
    assert found["risk_free_per_period"] == pytest.approx(RF_DAILY, rel=1e-15)
    assert found["downside_target"] == "risk_free_per_period"


def test_drawdown_recovery_of_the_reference_series_by_hand():
    a = performance.drawdown(SERIES_A)
    assert (a["peak"], a["trough"], a["recovered_at"]) == (1, 2, 4)
    assert (a["recovery_periods"], a["duration_periods"]) == (2, 3)
    b = performance.drawdown(SERIES_B)
    assert (b["peak"], b["trough"], b["recovered_at"]) == (1, 2, 3)
    assert (b["recovery_periods"], b["duration_periods"]) == (1, 2)
    assert b["max_drawdown"] > 0  # a depth below the peak, never negative


def test_a_recovery_to_the_exact_peak_is_not_hidden_by_rounding():
    # In exact rational arithmetic on these very floats, wealth 1.01 x 0.71 x
    # 1.4084507042253521 regains the peak of 1.01 (by 3.6e-17), but the floating-point
    # product falls just short of it, so the drawdown used to be reported as never
    # recovered.
    returns = [0.01, -0.29, 0.4084507042253521]
    exact = [Fraction(1)]
    for r in returns:
        exact.append(exact[-1] * (1 + Fraction(r)))
    assert exact[3] >= exact[1]
    found = performance.drawdown(returns)
    assert found["recovered"] and found["recovered_at"] == 3
    assert (found["recovery_periods"], found["duration_periods"]) == (1, 2)
    assert found["max_drawdown"] == pytest.approx(0.29)
    # A real shortfall is still a shortfall.
    assert performance.drawdown([0.01, -0.29, 0.408])["recovered"] is False


def one_asset_portfolio(series, **extra) -> dict:
    """One position, no cash: its weight is 1, so the portfolio return is the series."""
    return {
        "name": "Reference",
        "base_currency": "USD",
        "cash": 0,
        "positions": [{"id": "REF", "asset_class": "equity", "quantity": 100, "price": 100}],
        "history": {"returns": {"REF": series}},
        **extra,
    }


def test_the_reference_values_hold_in_a_stored_report(client):
    held = ok(client.post(f"{RISK}/portfolios", json=one_asset_portfolio(SERIES_B)), 201)
    found = ok(
        client.post(
            f"{RISK}/reports",
            json={"portfolio_id": held["id"], "config": {"methods": ["parametric"]}},
        ),
        201,
    )
    performance_section = found["results"]["performance"]["portfolio"]
    matches(performance_section, EXPECTED_B)
    assert performance_section["drawdown"]["recovery_periods"] == 1


# ---------------------------------------------------------------- reports as artifacts


def _owner_of(portfolio_id: str) -> str:
    with Session(engine) as db:
        return db.get(Portfolio, portfolio_id).owner


def _run(owner: str, status: str, title: str = "Linked") -> str:
    """A research run row of `owner`, without running a pipeline."""
    experiment = ResearchExperiment(
        id=str(uuid.uuid4()),
        owner=owner,
        number=1,
        title=title,
        hypothesis="h",
        hypothesis_registered_at="2026-12-10T00:00:00+00:00",
        spec={},
    )
    run = ResearchRun(
        id=str(uuid.uuid4()),
        experiment_id=experiment.id,
        owner=owner,
        number=1,
        status=status,
        spec={},
    )
    with Session(engine) as db:
        db.add(experiment)
        db.commit()
        db.add(run)
        db.commit()
        return run.id


def _results_artifact(owner: str, run_id: str) -> str:
    """What a completed run registers for its results document."""
    row = Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=artifacts.RUN_RESULTS,
        sha256=hashlib.sha256(run_id.encode()).hexdigest(),
        size=2,
        media_type="application/json",
        storage_ref=f"researchrun:{run_id}#results",
        producer_kind=artifacts.RUN,
        producer_id=run_id,
        provenance={"run_id": run_id},
    )
    with Session(engine) as db:
        db.add(row)
        db.commit()
        return row.id


def _canonical_digest(value) -> str:
    data = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()
    return hashlib.sha256(data).hexdigest()


def test_a_report_is_an_artifact_with_its_provenance(client):
    held = ok(client.post(f"{RISK}/portfolios", json=one_asset_portfolio(SERIES_B)), 201)
    scenario = ok(
        client.post(f"{RISK}/scenarios", json={"name": "down", "shocks": {"equity_market": -0.1}}),
        201,
    )
    config = {
        "methods": ["parametric", "monte_carlo"],
        "monte_carlo": {"simulations": 500, "ci_resamples": 0},
        "factors": {"seed": 21},
        "seed": 9,
    }
    made = ok(
        client.post(
            f"{RISK}/reports",
            json={"portfolio_id": held["id"], "scenario_id": scenario["id"], "config": config},
        ),
        201,
    )
    assert made["run"] is None  # not linked: still an artifact
    ref = made["artifact"]
    assert ref["kind"] == "risk_report" and ref["media_type"] == "application/json"
    # The digest covers what the report computed: configuration, results and methodology.
    document = {
        "config": made["config"],
        "results": made["results"],
        "methodology": made["methodology"],
    }
    assert ref["sha256"] == _canonical_digest(document)
    with Session(engine) as db:
        row = db.get(Artifact, ref["id"])
        assert (row.producer_kind, row.producer_id, row.owner) == (
            "risk_report",
            made["id"],
            _owner_of(held["id"]),
        )
        assert row.storage_ref == f"riskreport:{made['id']}"
        assert row.size == len(provenance.canonical(document))
        prov = row.provenance
    assert prov["report_id"] == made["id"]
    assert prov["portfolio"] == {
        "id": held["id"],
        "name": held["name"],
        "sha256": held["sha256"],
        "synthetic": False,
    }
    assert prov["scenario"] == {
        "id": scenario["id"],
        "name": "down",
        "kind": "hypothetical",
        "sha256": scenario["sha256"],
    }
    assert prov["seeds"] == {
        "report": 9,
        "monte_carlo": 9,
        "monte_carlo_intervals": None,  # no bootstrap resamples, so no second generator
        "factors": 21,
        "counterparty": None,
        "simulation": None,
    }
    assert prov["config_sha256"] == made["config_sha256"]
    method = prov["methodology"]
    assert method["engine"] == report.ENGINE
    assert method["methods"] == ["parametric", "monte_carlo"]
    assert method["monte_carlo"] == {
        "model": "normal",
        "simulations": 500,
        "correlation": "sample",
        "rho": None,
    }
    assert method["sections"] == ["factors"] and method["liquidity_inputs"] is None
    assert method["sha256"] == _canonical_digest(made["methodology"])
    assert "code_revision" in prov and prov["code_revision_source"]
    assert (prov["run_id"], prov["experiment_id"], prov["run_number"]) == (None, None, None)
    # The full report names its artifact; the summary does not need to.
    assert ok(client.get(f"{RISK}/reports/{made['id']}"))["artifact"] == ref


def test_a_report_links_a_completed_run_and_joins_its_lineage(client):
    held = ok(client.post(f"{RISK}/portfolios", json=one_asset_portfolio(SERIES_B)), 201)
    owner = _owner_of(held["id"])
    done = _run(owner, "completed", title="Momentum")
    queued = _run(owner, "queued")
    results_id = _results_artifact(owner, done)
    body = {"portfolio_id": held["id"], "run_id": done, "config": {"methods": ["parametric"]}}
    made = ok(client.post(f"{RISK}/reports", json=body), 201)
    with Session(engine) as db:
        experiment_id = db.get(ResearchRun, done).experiment_id
    assert made["run"] == {
        "id": done,
        "number": 1,
        "experiment_id": experiment_id,
        "experiment_title": "Momentum",
        "status": "completed",
    }
    assert made["provenance"]["run"] == made["run"]
    # The run link is metadata: it does not change what was computed.
    unlinked = ok(
        client.post(f"{RISK}/reports", json={**body, "run_id": None}),
        201,
    )
    assert unlinked["config_sha256"] == made["config_sha256"]
    assert unlinked["results"] == made["results"]
    assert unlinked["artifact"]["sha256"] == made["artifact"]["sha256"]

    with Session(engine) as db:
        lineage = artifacts.linked_to_run(db, owner, done)
        assert {a.id for a in lineage} == {results_id, made["artifact"]["id"]}
        linked = db.get(Artifact, made["artifact"]["id"]).provenance
        assert (linked["run_id"], linked["experiment_id"], linked["run_number"]) == (
            done,
            experiment_id,
            1,
        )
        assert artifacts.linked_to_run(db, "someone-else", done) == []
    listed = ok(client.get(f"{RISK}/reports", params={"run_id": done}))["reports"]
    assert [r["id"] for r in listed] == [made["id"]]
    assert listed[0]["run"]["id"] == done
    everything = ok(client.get(f"{RISK}/reports"))["reports"]
    assert {r["id"] for r in everything} == {made["id"], unlinked["id"]}

    runs = ok(client.get(f"{RISK}/runs"))["runs"]
    assert [r["id"] for r in runs] == [done]  # completed runs only
    assert runs[0]["experiment_title"] == "Momentum" and runs[0]["number"] == 1

    response = client.post(f"{RISK}/reports", json={**body, "run_id": queued})
    assert response.status_code == 409
    response = client.post(f"{RISK}/reports", json={**body, "run_id": "no-such-run"})
    assert response.status_code == 404

    # Deleting the report deletes its artifact and takes it out of the run's lineage.
    assert client.delete(f"{RISK}/reports/{made['id']}").status_code == 204
    with Session(engine) as db:
        assert db.get(Artifact, made["artifact"]["id"]) is None
        assert {a.id for a in artifacts.linked_to_run(db, owner, done)} == {results_id}
    assert ok(client.get(f"{RISK}/reports", params={"run_id": done}))["reports"] == []


def test_another_owners_run_is_a_404(client):
    held = ok(client.post(f"{RISK}/portfolios", json=one_asset_portfolio(SERIES_B)), 201)
    mine = _run(_owner_of(held["id"]), "completed")
    with TestClient(app) as other:
        theirs = ok(other.post(f"{RISK}/portfolios", json=one_asset_portfolio(SERIES_B)), 201)
        response = other.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": theirs["id"],
                "run_id": mine,
                "config": {"methods": ["parametric"]},
            },
        )
        assert response.status_code == 404 and "run" in response.json()["detail"].lower()
        assert other.get(f"{RISK}/reports", params={"run_id": mine}).status_code == 404
        assert other.get(f"{RISK}/runs").json()["runs"] == []
        assert other.get(f"{RISK}/reports").json()["reports"] == []


# ---------------------------------------------------------------- LVaR from a simulation


SIMULATION = {
    "seed": 5,
    "session": {"pre_open_s": 10, "continuous_s": 60, "closing_auction_s": 10},
}


def _simulation(client) -> tuple[dict, list[dict], int]:
    made = ok(client.post(MARKETS, json=SIMULATION), 201)
    page = ok(client.get(f"{MARKETS}/{made['id']}/snapshots", params={"limit": 5000}))
    detail = ok(client.get(f"{MARKETS}/{made['id']}"))
    return made, page["rows"], detail["config"]["market"]["price_scale"]


def _usable(rows) -> list[int]:
    """Continuous-trading snapshots with a bid and an ask: a book one can trade against."""
    return [i for i, r in enumerate(rows) if r["phase"] == "continuous" and r["bids"] and r["asks"]]


def _book_portfolio(quantity: float) -> dict:
    return {
        "name": "Simulated book",
        "base_currency": "USD",
        "cash": 0,
        "positions": [
            {"id": "SIM", "asset_class": "equity", "quantity": quantity, "price": 50},
            {"id": "OTHER", "asset_class": "equity", "quantity": 100, "price": 20},
        ],
        "history": {"returns": {"SIM": SERIES_B, "OTHER": SERIES_B[::-1]}},
    }


OWNER_INPUTS = {
    # SIM's spread here is deliberately absurd: the simulation's replaces it.
    "SIM": {"adv": 10_000, "spread": 0.5, "spread_std": 0.1, "volatility": 0.01},
    "OTHER": {"adv": 5_000, "spread": 0.002, "volatility": 0.02},
}


def test_lvar_takes_depth_and_spreads_from_a_stored_simulation(client):
    made, rows, scale = _simulation(client)
    usable = _usable(rows)
    assert usable, "the simulation must have a continuous two-sided book"
    chosen = usable[-1]
    last = rows[chosen]
    depth = sum(q for _, q in last["bids"])
    quantity = min(600, depth)  # within the visible depth, so the book is walked
    held = ok(client.post(f"{RISK}/portfolios", json=_book_portfolio(quantity)), 201)
    config = {
        "methods": ["historical", "parametric"],
        "liquidity": {
            "positions": OWNER_INPUTS,
            "simulation": {"simulation_id": made["id"], "positions": ["SIM"]},
        },
    }
    request = {"portfolio_id": held["id"], "config": config}
    first = ok(client.post(f"{RISK}/reports", json=request), 201)
    liquid = first["results"]["liquidity"]
    assert liquid["status"] == "computed"

    # Spreads: mean and sample deviation of (ask - bid) / mid over every usable snapshot.
    spreads = [
        (rows[i]["asks"][0][0] - rows[i]["bids"][0][0])
        / ((rows[i]["asks"][0][0] + rows[i]["bids"][0][0]) / 2)
        for i in usable
    ]
    sim_row = next(p for p in liquid["positions"] if p["id"] == "SIM")
    assert sim_row["spread"] == pytest.approx(statistics.fmean(spreads), rel=1e-12)
    expected_std = statistics.stdev(spreads) if len(spreads) > 1 else 0.0
    assert sim_row["spread_std"] == pytest.approx(expected_std, rel=1e-12, abs=1e-15)
    assert sim_row["adv"] == 10_000  # ADV and volatility stay the owner's
    assert sim_row["input_source"] == "market_simulation"

    # Depth: walk the last usable snapshot's bids from the mid, by hand. The simulated
    # price level is not the position's, so the cost is the walk's fraction of the
    # notional at the mid, applied to the position's market value.
    mid = (last["bids"][0][0] + last["asks"][0][0]) / 2
    remaining, cost_units = quantity, 0.0
    for price, size in last["bids"]:
        take = min(remaining, size)
        cost_units += take * (mid - price)
        remaining -= take
        if remaining <= 0:
            break
    fraction = cost_units / (quantity * mid)
    assert sim_row["cost_model"] == "book"
    assert sim_row["book"]["valuation"] == "relative_to_simulated_mid"
    assert sim_row["book"]["cost_fraction"] == pytest.approx(fraction, rel=1e-12)
    assert sim_row["expected_cost"] == pytest.approx(fraction * quantity * 50, rel=1e-12)
    other_row = next(p for p in liquid["positions"] if p["id"] == "OTHER")
    assert other_row["input_source"] == "owner" and other_row["spread"] == 0.002

    # What was used is recorded, and labelled simulated.
    used = liquid["inputs"]["simulation"]
    assert used["simulation_id"] == made["id"]
    assert used["seed"] == 5 and used["result_sha256"] == made["result_sha256"]
    assert used["market_model_version"] == made["market_model_version"]
    assert used["snapshot"] == {
        "index": chosen,
        "time_ms": last["time_ms"],
        "phase": "continuous",
        "selected": "last usable",
    }
    assert used["price_scale"] == scale and used["positions"] == ["SIM"]
    assert used["spread_snapshots"] == len(usable)
    assert used["simulated"] is True and "Simulated" in used["label"]
    assert "simulated" in liquid["label"].lower()
    assert first["provenance"]["simulation"]["simulation_id"] == made["id"]
    assert "simulation" in first["methodology"]["liquidity"]

    # Deterministic: the same stored simulation and snapshot give the same section.
    second = ok(client.post(f"{RISK}/reports", json=request), 201)
    assert second["results"]["liquidity"] == liquid
    assert second["config_sha256"] == first["config_sha256"]

    # A named snapshot is used as named; one that is not a continuous two-sided book is
    # refused, and so is one out of range.
    early = dict(config["liquidity"], simulation={**config["liquidity"]["simulation"]})
    early["simulation"]["snapshot"] = usable[0]
    named = ok(
        client.post(f"{RISK}/reports", json={**request, "config": {**config, "liquidity": early}}),
        201,
    )
    assert named["results"]["liquidity"]["inputs"]["simulation"]["snapshot"]["index"] == usable[0]
    assert named["results"]["liquidity"]["inputs"]["simulation"]["snapshot"]["selected"] == "named"
    for index in (0, len(rows) + 5):
        early["simulation"]["snapshot"] = index
        response = client.post(
            f"{RISK}/reports", json={**request, "config": {**config, "liquidity": early}}
        )
        assert response.status_code == 422, response.text


def test_a_simulated_book_needs_volume_and_an_owned_simulation(client):
    made, rows, _ = _simulation(client)
    held = ok(client.post(f"{RISK}/portfolios", json=_book_portfolio(100)), 201)

    def post(liquidity, account=client, portfolio=held):
        return account.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": portfolio["id"],
                "config": {"methods": ["parametric"], "liquidity": liquidity},
            },
        )

    source = {"simulation_id": made["id"], "positions": ["SIM"]}
    # No ADV for SIM: the simulation gives depth and spreads, not a daily volume.
    response = post({"positions": {"OTHER": OWNER_INPUTS["OTHER"]}, "simulation": source})
    assert response.status_code == 422 and "ADV" in response.json()["detail"]
    response = post({"positions": OWNER_INPUTS, "simulation": {**source, "positions": ["NOPE"]}})
    assert response.status_code == 422
    response = post({"positions": OWNER_INPUTS, "simulation": {**source, "positions": []}})
    assert response.status_code == 422
    response = post(
        {"positions": OWNER_INPUTS, "simulation": {**source, "simulation_id": "missing"}}
    )
    assert response.status_code == 404
    with TestClient(app) as other:
        theirs = ok(other.post(f"{RISK}/portfolios", json=_book_portfolio(100)), 201)
        response = post({"positions": OWNER_INPUTS, "simulation": source}, other, theirs)
        assert response.status_code == 404


def test_the_fixture_path_is_unchanged():
    # A liquidity configuration without a simulation keeps the digest it had before
    # simulations could feed it (computed on 7b1ae38).
    config = report.RiskConfig.model_validate({"liquidity": {"fixture": True}})
    dumped = report.dump(config)
    assert "simulation" not in dumped["liquidity"]
    assert provenance.digest(dumped) == (
        "e6e08246d2a25e56ca5a96f2af0f9487da4d68c8fc67a41e6ac630aee7a08352"
    )


# ---------------------------------------------------------------- Monte Carlo correlation


def test_the_correlation_override_is_checked_against_the_model():
    for model in ("normal", "student_t"):
        montecarlo.MonteCarloConfig(model=model, correlation=0.5)
    for model in ("bootstrap", "block_bootstrap"):
        with pytest.raises(ValidationError, match="normal and Student t"):
            montecarlo.MonteCarloConfig(model=model, correlation=0.5)
        montecarlo.MonteCarloConfig(model=model)  # the sample correlation, as resampled
    with pytest.raises(ValidationError):
        montecarlo.MonteCarloConfig(correlation=1.5)


def test_the_correlation_setting_is_validated_and_stated(client):
    held = ok(client.post(f"{RISK}/portfolios", json=_book_portfolio(100)), 201)

    def post(mc, methods=("parametric", "monte_carlo")):
        return client.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": held["id"],
                "config": {
                    "methods": list(methods),
                    "monte_carlo": {"simulations": 500, "ci_resamples": 0, **mc},
                },
            },
        )

    # Refused even when Monte Carlo is not among the methods, so no stored
    # configuration claims a setting the model cannot honour.
    response = post({"model": "bootstrap", "correlation": 0.5}, methods=["parametric"])
    assert response.status_code == 422
    # Two assets need rho >= -1 / (2 - 1) = -1: -1 itself is admissible.
    assert post({"correlation": -1.0}).status_code == 201

    sample = ok(post({}), 201)
    assert sample["results"]["monte_carlo"]["correlation"] is None
    stated = sample["methodology"]["monte_carlo"]["correlation"]
    assert stated["assumption"] == "sample" and stated["rho"] is None
    assert "sample correlation" in stated["description"]
    assert "shrinkage" in stated["description"].lower()

    stressed = ok(post({"correlation": 0.3}), 201)
    assert stressed["results"]["monte_carlo"]["correlation"] == 0.3
    stated = stressed["methodology"]["monte_carlo"]["correlation"]
    assert stated["assumption"] == "override" and stated["rho"] == 0.3
    assert "0.3" in stressed["methodology"]["methods"]["monte_carlo"]
    assert stressed["results"]["monte_carlo"]["risk"] != sample["results"]["monte_carlo"]["risk"]
    assert stressed["config_sha256"] != sample["config_sha256"]


def test_an_impossible_correlation_is_refused_without_monte_carlo(client):
    three = {
        "name": "Three",
        "base_currency": "USD",
        "cash": 0,
        "positions": [
            {"id": k, "asset_class": "equity", "quantity": 10, "price": 10} for k in "ABC"
        ],
    }
    held = ok(client.post(f"{RISK}/portfolios", json=three), 201)
    # Three assets need rho >= -1/2.
    response = client.post(
        f"{RISK}/reports",
        json={
            "portfolio_id": held["id"],
            "config": {"methods": ["parametric"], "monte_carlo": {"correlation": -0.6}},
        },
    )
    assert response.status_code == 422 and "-0.5" in response.json()["detail"]
