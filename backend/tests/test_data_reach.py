"""Data lab: ingested data reaches the other labs, and corporate-action and statement files.

Uploads are small files generated here from a seeded random walk and labelled
user-supplied: no real market data, no vendor and no network.

- An ingested price dataset gets a default universe, ALL: every security from its first
  to its last observation, and out from a delisting or deal the store records. Nothing
  is known before it could have been: a security whose bars stop leaves the universe at
  the close of the first session it misses.
- Snapshots, store-backed research runs and risk portfolios then work on ingested data,
  labelled user-supplied, never synthetic or historical.
- Corporate-action and financial-statement files go through the CSV and Parquet
  adapters with schemas, dead letters and a per-record ingestion time. Each adds a
  version of the store; reads of an earlier version ignore its rows.
- Point-in-time rules hold for what is ingested: publication and effective times.
- Bars-only versions keep the digest they always had (backward compatibility).
"""

import json
import random
from datetime import date, datetime, timedelta, timezone

import pytest
from quanta.db.models import CorporateAction, DatasetVersion, PitObservation
from quanta.db.session import engine
from quanta.domain.research import provenance
from quanta.services import datasets, experiments
from sqlmodel import Session, select
from test_data_ingestion import completed_job, detail, parquet_bytes, upload
from test_research_registry import API, create, finish

DATA = "/api/v1/data"
RISK = "/api/v1/risk"
UTC = timezone.utc
HEADER = "date,symbol,open,high,low,close,volume\n"


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


def sessions(n: int, start: date = date(2022, 1, 3)) -> list[str]:
    out, day = [], start
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


DAYS = sessions(600)
# USR.A trades throughout; USR.B lists at session 50; USR.C stops after session 399.
SPANS = {"USR.A": (0, 599), "USR.B": (50, 599), "USR.C": (0, 399)}


def store_csv(seed: int = 5) -> bytes:
    rng = random.Random(seed)
    lines = [HEADER]
    for symbol, (first, last) in SPANS.items():
        price = 20.0 + 10 * list(SPANS).index(symbol)
        for t in range(first, last + 1):
            price = round(price * (1 + rng.gauss(0.0003, 0.015)), 4)
            high, low = round(price * 1.01, 4), round(price * 0.99, 4)
            lines.append(
                f"{DAYS[t]},{symbol},{price},{high},{low},{price},{rng.randint(900, 1100)}\n"
            )
    return "".join(lines).encode()


def actions_csv(*rows: str) -> bytes:
    header = "symbol,type,ex_date,published_at,ratio,amount,price,cash,other_security_id,reason\n"
    return (header + "".join(r + "\n" for r in rows)).encode()


def statements_csv(*rows: str) -> bytes:
    return (
        "symbol,field,period,value,event_time,published_at\n" + "".join(r + "\n" for r in rows)
    ).encode()


@pytest.fixture
def ingested(client) -> dict:
    """A user-supplied store of three securities, version 1."""
    job = completed_job(client, store_csv(), name="usr-store")
    assert job["version"]["number"] == 1
    return detail(client, job["dataset_id"])


def members(client, dataset_id: str, as_of: str, universe: str = "ALL") -> set[str]:
    response = client.get(
        f"{DATA}/datasets/{dataset_id}/universes/{universe}", params={"as_of": as_of}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["synthetic"] is False and body["origin"] == "user_supplied"
    return {m["security_id"] for m in body["members"]}


def user_supplied(body: dict) -> dict:
    """User uploads are labelled user-supplied: never synthetic, never historical."""
    assert body["synthetic"] is False, body
    assert "User-supplied" in body["label"] and "historical" not in body["label"].lower()
    return body


# ---------------------------------------------------------------- the default universe


def test_an_ingested_store_has_a_default_universe_from_first_to_last_observation(client, ingested):
    sid = ingested["id"]
    assert ingested["universes"] == [datasets.DEFAULT_UNIVERSE]
    version = ingested["versions"][-1]
    assert version["meta"]["universes"] == [datasets.DEFAULT_UNIVERSE]
    rule = version["lineage"]["default_universe"]
    assert rule["universe"] == "ALL" and "first to its last observation" in rule["rule"]
    # USR.B joins on its first session, not before.
    assert members(client, sid, DAYS[49]) == {"USR.A", "USR.C"}
    assert members(client, sid, DAYS[50]) == {"USR.A", "USR.B", "USR.C"}
    # USR.C's last bar is session 399. That it stopped is known only at the close of
    # session 400, the first it missed: until then it is still a member.
    assert "USR.C" in members(client, sid, f"{DAYS[400]}T20:59:59+00:00")
    assert "USR.C" not in members(client, sid, f"{DAYS[400]}T21:00:00+00:00")
    # Bars stopping is not a delisting: the master still says listed.
    master = client.get(f"{DATA}/datasets/{sid}/securities", params={"as_of": DAYS[500]}).json()
    status = {s["security_id"]: s["status"] for s in master["securities"]}
    assert status == {"USR.A": "listed", "USR.B": "listed", "USR.C": "listed"}
    # Securities that trade to the end stay members: the future is not assumed.
    assert members(client, sid, "2030-01-01") == {"USR.A", "USR.B"}
    assert client.get(f"{DATA}/datasets/{sid}/universes/OTHER").status_code == 404


def test_an_ingested_delisting_ends_membership_on_its_date(client, ingested):
    sid = ingested["id"]
    file = actions_csv(f"USR.C,delisting,{DAYS[400]},{DAYS[395]}T12:00:00Z,,,,,,bankruptcy")
    job = completed_job(client, file, kind="actions", dataset_id=sid)
    assert job["version"]["number"] == 2 and job["kind"] == "actions"
    assert "USR.C" in members(client, sid, DAYS[399])
    # Announced before, in effect from 00:00 on its ex-date.
    assert "USR.C" not in members(client, sid, f"{DAYS[400]}T00:00:00+00:00")
    master = client.get(f"{DATA}/datasets/{sid}/securities", params={"as_of": DAYS[400]}).json()
    found = {s["security_id"]: s for s in master["securities"]}
    assert found["USR.C"]["status"] == "delisted" and found["USR.C"]["delisted_on"] == DAYS[400]
    # A universe as of an earlier date still holds the delisted name: no survivorship bias.
    url = f"{DATA}/datasets/{sid}/universes/ALL/snapshots"
    snap = client.post(url, json={"as_of": DAYS[300], "view": "total_return"})
    assert snap.status_code == 201, snap.text
    snap = user_supplied(snap.json())
    assert {m["security_id"] for m in snap["versions"][-1]["meta"]["members"]} == {
        "USR.A",
        "USR.B",
        "USR.C",
    }
    # The snapshot names the version it read.
    parent = snap["versions"][-1]["lineage"]["parents"][0]
    assert parent["version"] == 2 and parent["dataset_id"] == sid


def test_a_new_version_makes_a_new_snapshot(client, ingested):
    sid = ingested["id"]
    url = f"{DATA}/datasets/{sid}/universes/ALL/snapshots"
    first = client.post(url, json={"as_of": DAYS[300]})
    assert first.status_code == 201, first.text
    again = client.post(url, json={"as_of": DAYS[300]})
    assert again.status_code == 200 and again.json()["id"] == first.json()["id"]
    file = actions_csv(f"USR.A,split,{DAYS[200]},{DAYS[190]}T12:00:00Z,2,,,,,")
    completed_job(client, file, kind="actions", dataset_id=sid)
    second = client.post(url, json={"as_of": DAYS[300]})
    assert second.status_code == 201, second.text
    assert second.json()["id"] != first.json()["id"]
    assert second.json()["versions"][-1]["lineage"]["parents"][0]["version"] == 2


# ---------------------------------------------------------------- other labs


def test_a_store_run_and_a_risk_portfolio_read_ingested_data(client, ingested):
    sid = ingested["id"]
    experiment = create(client, run=False)
    source = {
        "dataset_id": sid,
        "universe": "ALL",
        "as_of": DAYS[599],
        "view": "total_return",
        "security_id": "USR.A",
    }
    response = client.post(f"{API}/experiments/{experiment['id']}/runs", json={"store": source})
    assert response.status_code == 202, response.text
    run = finish(client, response.json()["id"])
    dataset = run["provenance"]["dataset"]
    assert dataset["kind"] == "universe_snapshot" and dataset["synthetic"] is False
    assert dataset["label"].startswith("User-supplied, unverified")
    assert "Synthetic" not in dataset["label"]
    assert dataset["store"]["dataset_id"] == sid and dataset["store"]["universe"] == "ALL"
    assert dataset["bars"] == 600
    # A member that left the universe is refused, as on the fixture.
    late = {**source, "security_id": "USR.C"}
    response = client.post(f"{API}/experiments/{experiment['id']}/runs", json={"store": late})
    assert response.status_code == 422 and "not a member" in response.json()["detail"]

    snapshot_id = dataset["store"]["snapshot_dataset_id"]
    held = client.post(f"{RISK}/portfolios/from-snapshot", json={"dataset_id": snapshot_id})
    assert held.status_code == 201, held.text
    held = user_supplied(held.json())
    assert {p["id"] for p in held["positions"]} == {"USR.A", "USR.B"}
    report = client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]})
    assert report.status_code == 201, report.text
    assert report.json()["results"]["performance"]["status"] == "computed"


# ---------------------------------------------------------------- backward compatibility


def test_a_bars_only_version_keeps_its_digest_and_reupload_is_unchanged(client, ingested):
    sid = ingested["id"]
    version = ingested["versions"][-1]
    # The digest formula of every ingested version so far: {schema, bars, reference}
    # with no actions, observations or membership. It must not move.
    securities, history = [], []
    for symbol, (first, _) in sorted(SPANS.items()):
        securities.append(
            {
                "security_id": symbol,
                "name": symbol,
                "asset_class": "equity",
                "currency": "USD",
                "listed_on": DAYS[first],
            }
        )
        history.append(
            {
                "security_id": symbol,
                "valid_from": DAYS[first],
                "ticker": symbol,
                "valid_to": None,
                "published_at": f"{DAYS[first]}T00:00:00+00:00",
            }
        )
    expected = provenance.digest(
        {
            "schema_version": 1,
            "bars_sha256": version["meta"]["bars"]["sha256"],
            "reference": {
                "securities": securities,
                "symbol_history": history,
                "actions": [],
                "observations": [],
                "membership": [],
            },
        }
    )
    assert version["sha256"] == expected
    again = completed_job(client, store_csv(), dataset_id=sid)
    assert again["unchanged"] is True and again["version"]["number"] == 1
    # After an actions version, the same bars again are that version, unchanged.
    file = actions_csv(f"USR.A,cash_dividend,{DAYS[100]},{DAYS[90]}T12:00:00Z,,0.25,,,,")
    second = completed_job(client, file, kind="actions", dataset_id=sid)
    third = completed_job(client, store_csv(), dataset_id=sid)
    assert third["unchanged"] is True
    assert third["version"]["number"] == second["version"]["number"] == 2


def test_the_fixture_still_loads_and_reads_as_before(client):
    store = client.post(f"{DATA}/datasets/fixtures", json={})
    assert store.status_code == 201, store.text
    store = store.json()
    assert store["universes"] == ["SYN-BROAD"]
    url = f"{DATA}/datasets/{store['id']}/universes/SYN-BROAD"
    assert client.get(url, params={"as_of": "2021-03-25"}).json()["members"]
    assert client.get(f"{DATA}/datasets/{store['id']}/universes/ALL").status_code == 404


# ---------------------------------------------------------------- action and statement files


def test_corporate_action_files_are_ingested_point_in_time(client, ingested):
    sid = ingested["id"]
    started = datetime.now(UTC)
    file = actions_csv(
        f"USR.A,split,{DAYS[200]},{DAYS[190]}T12:00:00Z,2,,,,,",
        # A bare publication date means the end of that day (UTC): the safe reading.
        f"USR.B,cash_dividend,{DAYS[300]},{DAYS[290]},,0.40,,,,",
        f"USR.C,acquisition,{DAYS[400]},{DAYS[380]}T21:30:00+00:00,,,,31.5,,",
        f"USR.A,merger_of_equals,{DAYS[10]},{DAYS[5]}T12:00:00Z,,,,,,",  # unknown type
        f"USR.A,split,{DAYS[20]},{DAYS[5]}T12:00:00Z,,,,,,",  # a split without its ratio
        f"USR.Z,split,{DAYS[30]},{DAYS[5]}T12:00:00Z,2,,,,,",  # not in this store
        f"USR.A,symbol_change,{DAYS[40]},{DAYS[5]}T12:00:00Z,,,,,,",  # not ingested
        f"USR.A,split,{DAYS[50]},2022-01-05T12:00:00,3,,,,,",  # naive, no timezone setting
    )
    job = completed_job(client, file, kind="actions", dataset_id=sid)
    assert job["version"]["number"] == 2 and job["stats"]["accepted"] == 3
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {
        "unknown_type": 1,
        "missing_field": 1,
        "unknown_security": 1,
        "unsupported_type": 1,
        "naive_timestamp": 1,
    }
    url = f"{DATA}/datasets/{sid}/actions"
    before = client.get(url, params={"as_of": f"{DAYS[190]}T11:59:59+00:00"}).json()["actions"]
    assert before == []
    known = client.get(url, params={"as_of": DAYS[599]}).json()["actions"]
    assert {a["type"] for a in known} == {"split", "cash_dividend", "acquisition"}
    for found in known:
        # Each record carries the time Quanta received it.
        received = datetime.fromisoformat(found["ingested_at"])
        assert started - timedelta(seconds=5) <= received <= datetime.now(UTC)
    dividend = next(a for a in known if a["type"] == "cash_dividend")
    assert dividend["published_at"] == f"{DAYS[290]}T23:59:59.999999+00:00"
    on_the_day = client.get(url, params={"as_of": f"{DAYS[300]}T12:00:00+00:00"}).json()["actions"]
    assert "cash_dividend" in {a["type"] for a in on_the_day}

    # The split applies to the latest version, and not to version 1, which predates it.
    series = f"{DATA}/datasets/{sid}/securities/USR.A/series"
    latest = client.get(series, params={"view": "split_adjusted"}).json()
    assert any(a.startswith("ing-ca-") for a in latest["applied_actions"])
    first = client.get(series, params={"view": "split_adjusted", "version": 1}).json()
    assert first["applied_actions"] == [] and first["actions"] == []
    # The acquisition ends USR.C at its cash price.
    exit_ = client.get(f"{DATA}/datasets/{sid}/securities/USR.C/series").json()["delisting"]
    assert exit_["type"] == "acquisition" and exit_["proceeds"] == 31.5
    assert "USR.C" not in members(client, sid, DAYS[400])

    # The version reuses the bars and records the ingestion in its lineage.
    found = detail(client, sid)
    v1, v2 = found["versions"]
    assert v2["meta"]["bars"]["sha256"] == v1["meta"]["bars"]["sha256"]
    steps = [s["step"] for s in v2["lineage"]["steps"]]
    assert steps[:2] == ["fetch", "validate_schema"]
    assert {"stamp_ingestion_time", "store_reference", "quality"} <= set(steps)
    stored = next(s for s in v2["lineage"]["steps"] if s["step"] == "store_reference")
    assert stored["table"] == "actions" and stored["added"] == 3
    assert v2["lineage"]["previous"]["version"] == 1
    # The validation results are in the quality report.
    quality = client.get(f"{DATA}/datasets/{sid}/quality").json()["results"][0]
    assert quality["trigger"] == "ingestion" and quality["version_id"] == v2["version_id"]
    assert quality["validation"]["kind"] == "actions"
    assert quality["validation"]["dead_letters"] == 5
    assert quality["validation"]["reasons"]["unknown_type"] == 1
    assert quality["validation"]["status"] == "warn"


def test_a_conflicting_action_is_a_dead_letter_and_a_repeat_is_unchanged(client, ingested):
    sid = ingested["id"]
    split = f"USR.A,split,{DAYS[200]},{DAYS[190]}T12:00:00Z,2,,,,,"
    completed_job(client, actions_csv(split), kind="actions", dataset_id=sid)
    repeat = completed_job(client, actions_csv(split), kind="actions", dataset_id=sid)
    assert repeat["unchanged"] is True and repeat["version"]["number"] == 2
    corrected = split.replace(",2,,,,,", ",3,,,,,")
    job = upload(client, actions_csv(corrected), kind="actions", dataset_id=sid)
    assert job["state"] == "failed" and "No record" in job["error"]
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {"duplicate_conflict": 1}
    with Session(engine) as db:
        rows = db.exec(select(CorporateAction).where(CorporateAction.dataset_id == sid)).all()
    assert [(r.type, r.ratio, r.version) for r in rows] == [("split", 2.0, 2)]


def test_statement_files_are_point_in_time_with_revisions(client, ingested):
    sid = ingested["id"]
    file = statements_csv(
        "USR.A,eps,2023Q1,1.00,2023-03-31,2023-05-01T12:30:00Z",
        "USR.A,eps,2023Q1,0.90,2023-03-31,2023-08-01T12:30:00Z",  # a restatement
        "USR.B,revenue,2023Q1,120.5,2023-03-31,2023-05-03",
        "USR.B,revenue,2023Q1,121.0,2023-03-31,2023-05-03",  # same time, other value
        "USR.A,eps,2023Q2,,2023-06-30,2023-08-01T12:30:00Z",  # no value
    )
    job = completed_job(client, file, kind="statements", dataset_id=sid)
    assert job["version"]["number"] == 2 and job["stats"]["accepted"] == 3
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {"duplicate_conflict": 1, "missing_field": 1}
    url = f"{DATA}/datasets/{sid}/observations"

    def eps(as_of):
        found = client.get(url, params={"as_of": as_of, "security_id": "USR.A"}).json()
        return [o["value"] for o in found["observations"]]

    assert eps("2023-04-30") == []
    assert eps("2023-05-01T12:29:59+00:00") == []
    assert eps("2023-05-02") == [1.00]
    # The restatement replaces the original only from its own publication.
    assert eps("2023-07-31") == [1.00]
    assert eps("2023-08-02") == [0.90]
    rows = client.get(url, params={"as_of": "2023-08-02"}).json()["observations"]
    assert all(row["ingested_at"] for row in rows)
    revenue = next(o for o in rows if o["field"] == "revenue")
    assert revenue["value"] == 120.5 and revenue["published_at"].endswith("23:59:59.999999+00:00")
    with Session(engine) as db:
        stored = db.exec(select(PitObservation).where(PitObservation.dataset_id == sid)).all()
    assert {r.version for r in stored} == {2}


def test_a_statement_parquet_file_is_ingested_too(client, ingested):
    sid = ingested["id"]
    data = parquet_bytes(
        [
            {
                "symbol": "USR.A",
                "field": "eps",
                "period": "2023Q3",
                "value": 1.1,
                "event_time": "2023-09-30",
                "published_at": "2023-11-01T12:00:00+00:00",
            }
        ]
    )
    # DuckDB writes the zoned text as a TIMESTAMP without a zone: Quanta will not guess it.
    job = upload(client, data, format="parquet", kind="statements", dataset_id=sid)
    assert job["state"] == "failed"
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {"naive_timestamp": 1}
    job = completed_job(
        client, data, format="parquet", kind="statements", dataset_id=sid, timezone="UTC"
    )
    assert job["stats"]["accepted"] == 1 and job["format"] == "parquet"
    assert job["kind"] == "statements"
    found = client.get(f"{DATA}/datasets/{sid}/observations", params={"as_of": "2023-11-02"})
    (row,) = found.json()["observations"]
    assert row["published_at"] == "2023-11-01T12:00:00+00:00" and row["value"] == 1.1


def test_actions_and_statements_need_an_ingested_store(client, ingested):
    file = actions_csv(f"USR.A,split,{DAYS[200]},{DAYS[190]}T12:00:00Z,2,,,,,")
    response = client.post(
        f"{DATA}/ingest",
        params={"format": "csv", "kind": "actions", "name": "new-one"},
        content=file,
    )
    assert response.status_code == 422 and "dataset_id" in response.json()["detail"]
    fixture = client.post(f"{DATA}/datasets/fixtures", json={}).json()
    response = client.post(
        f"{DATA}/ingest",
        params={"format": "csv", "kind": "actions", "dataset_id": fixture["id"]},
        content=file,
    )
    assert response.status_code == 409
    response = client.post(
        f"{DATA}/ingest",
        params={
            "format": "csv",
            "kind": "actions",
            "dataset_id": ingested["id"],
            "columns": json.dumps({"open": "x"}),
        },
        content=file,
    )
    assert response.status_code == 422 and "open" in response.json()["detail"]


def test_deleting_a_version_removes_the_rows_it_added(client, ingested):
    sid = ingested["id"]
    one = actions_csv(f"USR.A,split,{DAYS[200]},{DAYS[190]}T12:00:00Z,2,,,,,")
    two = actions_csv(f"USR.B,cash_dividend,{DAYS[300]},{DAYS[290]}T12:00:00Z,,0.4,,,,")
    completed_job(client, one, kind="actions", dataset_id=sid)
    completed_job(client, two, kind="actions", dataset_id=sid)
    # Version 2 added rows that version 3 builds on: it cannot go alone.
    response = client.delete(f"{DATA}/datasets/{sid}/versions/2")
    assert response.status_code == 409 and "later" in response.json()["detail"]
    assert client.delete(f"{DATA}/datasets/{sid}/versions/3").status_code == 204
    with Session(engine) as db:
        rows = db.exec(select(CorporateAction).where(CorporateAction.dataset_id == sid)).all()
        assert [(r.type, r.version) for r in rows] == [("split", 2)]
        assert db.exec(select(DatasetVersion).where(DatasetVersion.key == f"store:{sid}")).all()
    assert client.delete(f"{DATA}/datasets/{sid}/versions/2").status_code == 204
    with Session(engine) as db:
        assert not db.exec(select(CorporateAction).where(CorporateAction.dataset_id == sid)).all()
