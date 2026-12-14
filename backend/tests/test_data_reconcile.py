"""Cross-source reconciliation of two stores' bars, kept as a quality result."""

import pytest
from quanta.domain.data import reconcile
from test_data_ingestion import bar_row, completed_job, csv_rows

DATA = "/api/v1/data"


def store(client, rows, name):
    job = completed_job(client, csv_rows(*rows), name=f"{name}-{id(client)}")
    return job["dataset_id"]


def test_matching_sources_reconcile_and_a_difference_fails_beyond_its_tolerance(client):
    days = {"2024-01-02": 100.0, "2024-01-03": 101.0, "2024-01-04": 102.0}
    mine = store(client, [bar_row(d, c, "REC.A") for d, c in days.items()], "mine")
    same = store(client, [bar_row(d, c, "REC.A") for d, c in days.items()], "same")
    off = dict(days, **{"2024-01-03": 101.2})  # about 19.8 bps on every price
    other = store(client, [bar_row(d, c, "REC.A") for d, c in off.items()], "other")

    clean = client.post(f"{DATA}/datasets/{mine}/reconcile", json={"reference_dataset_id": same})
    assert clean.status_code == 201, clean.text
    body = clean.json()
    assert body["trigger"] == "reconciliation" and body["status"] == "pass"
    (rule,) = body["rules"]
    assert rule["id"] == "cross_source" and rule["metrics"]["matched_rows"] == 3
    assert rule["metrics"]["max_diff_bps"] == 0
    assert body["config"]["reconciliation"]["reference"]["dataset_id"] == same

    found = client.post(f"{DATA}/datasets/{mine}/reconcile", json={"reference_dataset_id": other})
    (rule,) = found.json()["rules"]
    assert found.json()["status"] == "fail"
    assert rule["metrics"]["price_mismatched_rows"] == 1
    assert {e["field"] for e in rule["examples"] if e["level"] == "fail"} == {
        "open", "high", "low", "close",
    }  # fmt: skip
    # Within a looser tolerance it passes; the result keeps the settings used.
    loose = client.post(
        f"{DATA}/datasets/{mine}/reconcile",
        json={"reference_dataset_id": other, "params": {"price_tolerance_bps": 25}},
    )
    assert loose.json()["status"] == "pass"
    assert loose.json()["config"]["reconciliation"]["params"]["price_tolerance_bps"] == 25
    # Every run is kept with the store's quality results.
    listed = client.get(f"{DATA}/datasets/{mine}/quality").json()["results"]
    assert [r["trigger"] for r in listed[:3]] == ["reconciliation"] * 3
    # A reconciliation is not the store's own status: the catalog and the detail (whose
    # newest result the desktop shows) keep the store's own checks.
    detail = client.get(f"{DATA}/datasets/{mine}").json()
    assert detail["quality"] and all(r["trigger"] != "reconciliation" for r in detail["quality"])
    summary = next(d for d in client.get(f"{DATA}/datasets").json()["datasets"] if d["id"] == mine)
    assert summary["quality"] == detail["quality"][0]["status"]


def test_volumes_and_missing_sessions_are_warnings():
    def side(rows, symbol="X"):
        return {
            "bars": [
                {"security_id": "s", "time": d, "open": c, "high": c, "low": c, "close": c,
                 "volume": v}
                for d, c, v in rows
            ],
            "securities": [{"security_id": "s", "ticker": symbol}],
            "symbol_history": [],
        }  # fmt: skip

    mine = side([("2024-01-02", 10, 1000), ("2024-01-03", 10, 1000), ("2024-01-05", 10, 1)])
    theirs = side([("2024-01-02", 10, 1200), ("2024-01-04", 10, 1), ("2024-01-05", 10, 1)])
    rule = reconcile.reconcile(mine, theirs, {})
    assert rule["status"] == "warn"
    assert rule["metrics"]["volume_mismatches"] == 1  # 200 / 1200 > 5%
    assert rule["metrics"]["missing_sessions"] == 2
    missing = {(e["time"], e["missing_in"]) for e in rule["examples"] if e["field"] == "session"}
    assert missing == {("2024-01-03", "reference"), ("2024-01-04", "dataset")}
    quiet = reconcile.reconcile(mine, theirs, {"check_volume": False, "check_missing": False})
    assert quiet["status"] == "pass"


def test_tickers_are_matched_as_of_each_session():
    renamed = {
        "bars": [
            {"security_id": "a", "time": "2024-01-02", "open": 1, "high": 1, "low": 1,
             "close": 1, "volume": 1},
            {"security_id": "a", "time": "2024-01-03", "open": 2, "high": 2, "low": 2,
             "close": 2, "volume": 1},
        ],
        "securities": [{"security_id": "a", "ticker": "NEW"}],
        "symbol_history": [
            {"security_id": "a", "ticker": "OLD", "valid_from": "2020-01-01",
             "valid_to": "2024-01-03"},
            {"security_id": "a", "ticker": "NEW", "valid_from": "2024-01-03", "valid_to": None},
        ],
    }  # fmt: skip
    other = {
        "bars": [
            {"security_id": "z", "time": "2024-01-02", "open": 1, "high": 1, "low": 1,
             "close": 1, "volume": 1},
        ],
        "securities": [{"security_id": "z", "ticker": "OLD"}],
        "symbol_history": [],
    }  # fmt: skip
    rule = reconcile.reconcile(renamed, other, {})
    assert rule["metrics"]["matched_rows"] == 1 and rule["status"] == "pass"
    assert rule["metrics"]["only_in_dataset"] == ["NEW"]


def test_requests_that_cannot_be_reconciled_are_refused(client):
    mine = store(client, [bar_row("2024-01-02", 10, "REC.B")], "refuse")
    same = client.post(f"{DATA}/datasets/{mine}/reconcile", json={"reference_dataset_id": mine})
    assert same.status_code == 422
    bad = client.post(
        f"{DATA}/datasets/{mine}/reconcile",
        json={"reference_dataset_id": mine, "reference_version": 1, "version": 1},
    )
    assert bad.status_code == 422
    other = store(client, [bar_row("2024-01-02", 10, "REC.B")], "refuse-other")
    wrong = client.post(
        f"{DATA}/datasets/{mine}/reconcile",
        json={"reference_dataset_id": other, "params": {"price_tolerance_bps": -1}},
    )
    assert wrong.status_code == 422
    unknown = client.post(
        f"{DATA}/datasets/{mine}/reconcile",
        json={"reference_dataset_id": other, "params": {"tolerance": 1}},
    )
    assert unknown.status_code == 422
    missing = client.post(f"{DATA}/datasets/{mine}/reconcile", json={"reference_dataset_id": "x"})
    assert missing.status_code == 404
    nothing = client.post(
        f"{DATA}/datasets/{mine}/reconcile",
        json={"reference_dataset_id": other, "reference_version": 9},
    )
    assert nothing.status_code == 404


@pytest.mark.parametrize("value", [True, "5", 10_001])
def test_parameters_are_checked(value):
    with pytest.raises(ValueError):
        reconcile.validate({"price_tolerance_bps": value})
