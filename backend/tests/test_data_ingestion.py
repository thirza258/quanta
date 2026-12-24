"""Data lab M5: ingestion adapters, version diff, deletion and garbage collection, quotas,
and the simulator's bars behind the dataset store.

No test makes a network call: the REST adapter talks to an `httpx.MockTransport`, and
every backoff sleep is recorded instead of slept. No real market data is used; uploads
are small hand-written files, labelled user-supplied.

- A failed fetch is retried with backoff; a fetch that keeps failing leaves a resumable
  job, and resuming it finishes without duplicating a row.
- Rejected rows become dead letters with a reason; timestamps are normalised to UTC and
  duplicates are dropped or dead-lettered.
- Every ingestion is an immutable dataset version with lineage.
- Two versions diff into added, removed and changed records, paged.
- The per-owner byte cap is enforced; deleting frees room; a version a run references
  cannot be deleted; a blob shared with another owner's version is kept.
- Another owner gets 404 everywhere.
- The simulator still opens runs whose bars were stored in `TradingDataset`.
"""

import hashlib
import json
import time
import uuid
from pathlib import Path

import duckdb
import httpx
import pytest
from fastapi.testclient import TestClient
from quanta.db.models import (
    Artifact,
    Dataset,
    DatasetVersion,
    Portfolio,
    TradingDataset,
    TradingRun,
)
from quanta.db.session import engine, initialize
from quanta.main import app
from quanta.services import adapters, artifacts, blob_store, datasets, ingestion, simulator_market
from sqlmodel import Session, select
from test_api import signup
from test_research_registry import API, create, finish

DATA = "/api/v1/data"
HEADER = "date,symbol,open,high,low,close,volume\n"


@pytest.fixture(autouse=True, scope="module")
def schema():
    """Service-level tests may run before any client has started the app."""
    initialize()


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Backoff is recorded, never slept."""
    slept: list[float] = []
    monkeypatch.setattr(adapters, "SLEEP", slept.append)
    return slept


# ---------------------------------------------------------------- helpers


def csv_rows(*rows: str) -> bytes:
    return (HEADER + "".join(r + "\n" for r in rows)).encode()


def bar_row(day: str, close: float, symbol: str = "USR.A", volume: int = 1000) -> str:
    return f"{day},{symbol},{close},{close + 1},{close - 1},{close},{volume}"


def days(n: int, start: int = 2) -> list[str]:
    """`n` weekday-free consecutive dates in January 2024 (calendar days are fine here)."""
    return [f"2024-01-{d:02d}" for d in range(start, start + n)]


def upload(client, data: bytes, status: int = 201, **params) -> dict:
    params.setdefault("format", "csv")
    if "name" not in params and "dataset_id" not in params:
        params["name"] = f"upload-{hashlib.sha256(data).hexdigest()[:8]}"
    if "columns" in params and isinstance(params["columns"], dict):
        params["columns"] = json.dumps(params["columns"])
    response = client.post(
        f"{DATA}/ingest",
        params=params,
        content=data,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert response.status_code == status, response.text
    return response.json()


def completed_job(client, data: bytes, **params) -> dict:
    job = upload(client, data, **params)
    assert job["state"] == "completed", job
    return job


def detail(client, dataset_id: str) -> dict:
    response = client.get(f"{DATA}/datasets/{dataset_id}")
    assert response.status_code == 200, response.text
    return response.json()


def raw_bars(client, dataset_id: str, security_id: str, version: int | None = None) -> list:
    params = {"view": "raw", **({"version": version} if version else {})}
    url = f"{DATA}/datasets/{dataset_id}/securities/{security_id}/series"
    response = client.get(url, params=params)
    assert response.status_code == 200, response.text
    return response.json()["bars"]


def parquet_bytes(rows: list[dict]) -> bytes:
    """A Parquet file of `rows` written with DuckDB (no pyarrow needed)."""
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        source, target = Path(folder) / "rows.json", Path(folder) / "rows.parquet"
        source.write_text("\n".join(json.dumps(r) for r in rows))
        with duckdb.connect() as db:
            db.execute(
                f"COPY (SELECT * FROM read_json('{source}', format = 'newline_delimited')) "
                f"TO '{target}' (FORMAT PARQUET)"
            )
        return target.read_bytes()


class Pages:
    """A REST source serving `pages` of records, with injectable failures per page.

    `failures[page]` is how many times that page answers 503 before it succeeds; a value
    of -1 fails it until `heal()` is called."""

    def __init__(self, pages: list[list[dict]], failures: dict[int, int] | None = None):
        self.pages = pages
        self.failures = dict(failures or {})
        self.calls: list[int] = []

    def heal(self):
        self.failures = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        page = int(request.url.params.get("page", "0"))
        self.calls.append(page)
        left = self.failures.get(page, 0)
        if left == -1 or left > 0:
            if left > 0:
                self.failures[page] = left - 1
            return httpx.Response(503, json={"error": "try later"})
        nxt = page + 1 if page + 1 < len(self.pages) else None
        return httpx.Response(200, json={"data": self.pages[page], "next": nxt})


def rest_records(n_pages: int, per_page: int = 3) -> list[list[dict]]:
    out, day = [], 1
    for _ in range(n_pages):
        page = []
        for _ in range(per_page):
            page.append(
                {
                    "timestamp": f"2024-02-{day:02d}T21:00:00Z",
                    "symbol": "API.X",
                    "open": 10.0 + day,
                    "high": 11.0 + day,
                    "low": 9.0 + day,
                    "close": 10.5 + day,
                    "volume": 100 * day,
                }
            )
            day += 1
        out.append(page)
    return out


def rest_settings(**changes) -> ingestion.IngestSettings:
    return ingestion.IngestSettings(name=f"rest-{time.monotonic_ns()}", **changes)


def stored_bars(dataset_id: str) -> list[dict]:
    with Session(engine) as db:
        dataset = db.get(Dataset, dataset_id)
        version = datasets._version(db, dataset, None)
        return datasets._read(version.meta["bars"]["sha256"], datasets.BAR_TYPES)


# ---------------------------------------------------------------- retry and resume


def test_a_failed_fetch_is_retried_with_backoff(monkeypatch, no_sleep):
    source = Pages(rest_records(3), failures={1: 2})
    monkeypatch.setattr(adapters, "TRANSPORT", httpx.MockTransport(source.handler))
    with Session(engine) as db:
        adapter = adapters.RestAdapter("https://data.example/bars", rest_settings())
        job = ingestion.start(db, "user:retry", adapter, adapter.settings)
    assert job["state"] == "completed", job
    assert source.calls == [0, 1, 1, 1, 2]
    assert job["stats"]["retries"] == 2
    # Exponential backoff: each wait is longer than the last.
    assert len(no_sleep) == 2 and no_sleep[1] > no_sleep[0] > 0
    assert job["stats"]["accepted"] == 9 and job["stats"]["dead_letters"] == 0


def test_a_failed_ingestion_resumes_without_duplicating_rows(monkeypatch):
    records = rest_records(4)
    source = Pages(records, failures={2: -1})
    monkeypatch.setattr(adapters, "TRANSPORT", httpx.MockTransport(source.handler))
    owner = "user:resume"
    with Session(engine) as db:
        adapter = adapters.RestAdapter("https://data.example/bars", rest_settings())
        job = ingestion.start(db, owner, adapter, adapter.settings)
        assert job["state"] == "failed" and job["resumable"] is True
        assert "503" in job["error"]
        # Pages 0 and 1 are checkpointed; nothing is registered yet.
        assert job["checkpoint"]["pages_done"] == 2
        assert job["dataset_id"] is None and job["version"] is None

        source.heal()
        source.calls.clear()
        resumed = ingestion.resume(db, owner, job["id"])
    assert resumed["state"] == "completed", resumed
    assert resumed["id"] == job["id"] and resumed["attempts"] == 2
    # The resume starts at the failed page: the checkpointed pages are not fetched again.
    assert source.calls == [2, 3]
    bars = stored_bars(resumed["dataset_id"])
    assert len(bars) == 12
    assert len({(b["security_id"], b["time"]) for b in bars}) == 12
    assert resumed["stats"]["duplicates_dropped"] == 0
    # A finished job cannot be resumed again.
    with Session(engine) as db, pytest.raises(Exception) as refused:
        ingestion.resume(db, owner, job["id"])
    assert getattr(refused.value, "status_code", None) == 409


def test_an_interrupted_page_is_redone_not_duplicated(client, monkeypatch):
    """A crash after a page is staged but before its checkpoint is saved."""
    rows = [bar_row(d, 10 + i) for i, d in enumerate(days(6))]
    original = ingestion._save
    calls = {"n": 0}

    def crash_once(db, row, state):
        calls["n"] += 1
        if state.get("checkpoint", {}).get("pages_done") == 2 and calls.get("crashed") is None:
            calls["crashed"] = True
            raise RuntimeError("worker died")
        return original(db, row, state)

    monkeypatch.setattr(ingestion, "_save", crash_once)
    job = upload(client, csv_rows(*rows), page_rows=2)
    assert job["state"] == "failed" and job["resumable"] is True
    assert job["checkpoint"]["pages_done"] == 1
    monkeypatch.setattr(ingestion, "_save", original)
    response = client.post(f"{DATA}/jobs/{job['id']}/resume")
    assert response.status_code == 200, response.text
    resumed = response.json()
    assert resumed["state"] == "completed", resumed
    assert resumed["stats"]["accepted"] == 6
    assert resumed["stats"]["duplicates_dropped"] == 0
    assert len(raw_bars(client, resumed["dataset_id"], "USR.A")) == 6


def test_a_deadline_pauses_the_job_and_resume_continues(client, monkeypatch):
    monkeypatch.setitem(ingestion.GUEST_CAPS, "seconds", 0.0)
    rows = [bar_row(d, 20 + i) for i, d in enumerate(days(5))]
    job = upload(client, csv_rows(*rows), page_rows=2)
    assert job["state"] == "paused" and job["resumable"] is True
    assert job["checkpoint"]["pages_done"] == 1
    monkeypatch.setitem(ingestion.GUEST_CAPS, "seconds", 30.0)
    resumed = client.post(f"{DATA}/jobs/{job['id']}/resume").json()
    assert resumed["state"] == "completed", resumed
    assert len(raw_bars(client, resumed["dataset_id"], "USR.A")) == 5


# ---------------------------------------------------------------- validation and normalisation


def test_dead_letters_carry_reasons(client):
    data = csv_rows(
        bar_row("2024-01-02", 10),
        "2024-01-03,USR.A,10,11,9,,1000",  # close missing
        "2024-01-04,USR.A,ten,11,9,10,1000",  # not a number
        "2024-13-45,USR.A,10,11,9,10,1000",  # not a date
        "2024-01-05T10:00:00,USR.A,10,11,9,10,1000",  # naive, no timezone setting
        "2024-01-08,USR.A,10,11,9,nan,1000",  # not finite
        "2024-01-09,,10,11,9,10,1000",  # no symbol
        bar_row("2024-01-10", 10),
        bar_row("2024-01-10", 12),  # same session, different values
    )
    job = completed_job(client, data)
    assert job["stats"]["accepted"] == 2
    response = client.get(f"{DATA}/jobs/{job['id']}/dead-letters", params={"limit": 100})
    assert response.status_code == 200, response.text
    letters = response.json()
    assert letters["total"] == 7 == job["stats"]["dead_letters"]
    reasons = {letter["row"]: letter["reason"] for letter in letters["dead_letters"]}
    assert reasons == {
        3: "missing_field",
        4: "bad_number",
        5: "bad_timestamp",
        6: "naive_timestamp",
        7: "non_finite",
        8: "missing_field",
        10: "duplicate_conflict",
    }
    for letter in letters["dead_letters"]:
        assert letter["message"] and isinstance(letter["record"], dict)
    conflict = next(x for x in letters["dead_letters"] if x["reason"] == "duplicate_conflict")
    assert "row 9" in conflict["message"]  # names the row that was kept
    # Paging.
    page = client.get(f"{DATA}/jobs/{job['id']}/dead-letters", params={"offset": 5, "limit": 5})
    assert [x["row"] for x in page.json()["dead_letters"]] == [8, 10]


def test_timestamps_are_normalised_to_utc_and_duplicates_dropped(client):
    data = csv_rows(
        bar_row("2024-01-03", 11),
        bar_row("2024-01-02", 10),  # out of order
        bar_row("2024-01-02T00:00:00Z", 10),  # the same session, same values: dropped
        bar_row("2024-01-04T20:00:00-05:00", 12),  # 01:00 UTC on the 5th
        bar_row("1704931200", 13),  # epoch seconds: 2024-01-11 00:00 UTC
    )
    job = completed_job(client, data)
    stats = job["stats"]
    assert stats["duplicates_dropped"] == 1 and stats["out_of_order"] == 1
    assert stats["dead_letters"] == 0 and stats["accepted"] == 4
    bars = raw_bars(client, job["dataset_id"], "USR.A")
    assert [b["time"] for b in bars] == ["2024-01-02", "2024-01-03", "2024-01-05", "2024-01-11"]

    # With the exchange's zone declared, the evening bar stays on its own session, and a
    # naive time is read in that zone.
    data = csv_rows(
        bar_row("2024-01-04T20:00:00-05:00", 12),
        bar_row("2024-01-08T16:00:00", 14),
    )
    job = completed_job(client, data, timezone="America/New_York")
    bars = raw_bars(client, job["dataset_id"], "USR.A")
    assert [b["time"] for b in bars] == ["2024-01-04", "2024-01-08"]
    steps = {
        s["step"]: s for s in detail(client, job["dataset_id"])["versions"][0]["lineage"]["steps"]
    }
    assert steps["normalize_timestamps"]["timezone"] == "America/New_York"
    assert steps["normalize_timestamps"]["converted"] == 2


def test_a_file_missing_required_columns_is_refused(client):
    job = upload(client, b"date,close\n2024-01-02,10\n")
    assert job["state"] == "failed" and job["resumable"] is False
    assert "open" in job["error"] and "high" in job["error"]
    assert job["dataset_id"] is None
    assert client.post(f"{DATA}/jobs/{job['id']}/resume").status_code == 409


def test_column_mapping_and_a_single_symbol_setting(client):
    data = b"Day;Last;Hi;Lo;First;Vol\n2024-03-01;5;6;4;5;10\n2024-03-04;6;7;5;5.5;12\n"
    columns = {
        "time": "Day",
        "close": "Last",
        "high": "Hi",
        "low": "Lo",
        "open": "First",
        "volume": "Vol",
    }
    job = completed_job(client, data, columns=columns, symbol="MINE", delimiter=";")
    bars = raw_bars(client, job["dataset_id"], "MINE")
    # Each ingested bar carries when Quanta received it (PRD 8.2A).
    assert bars[1].pop("ingested_at").endswith("+00:00")
    assert bars[1] == {
        "time": "2024-03-04",
        "open": 5.5,
        "high": 7.0,
        "low": 5.0,
        "close": 6.0,
        "volume": 12.0,
    }


# ---------------------------------------------------------------- versions and lineage


def test_an_upload_is_a_user_supplied_version_with_lineage(client):
    rows = [
        {
            "date": d,
            "ticker": "PQ.A",
            "open": 1.0 + i,
            "high": 2.0 + i,
            "low": 0.5 + i,
            "close": 1.5 + i,
            "volume": 10 + i,
        }
        for i, d in enumerate(days(4))
    ]
    data = parquet_bytes(rows)
    job = completed_job(client, data, format="parquet", name="my parquet")
    body = detail(client, job["dataset_id"])
    assert body["synthetic"] is False and body["origin"] == "user_supplied"
    assert "User-supplied" in body["label"] and "Synthetic" not in body["label"]
    assert "historical, verified" not in body["label"]
    (version,) = body["versions"]
    lineage = version["lineage"]
    assert lineage["source_ids"] == [f"upload:sha256:{hashlib.sha256(data).hexdigest()}"]
    assert lineage["adapter"]["kind"] == "parquet"
    assert lineage["settings"]["format"] == "parquet"
    assert lineage["schema_version"] == datasets.SCHEMA_VERSION
    assert lineage["checksum"]["source_sha256"] == hashlib.sha256(data).hexdigest()
    assert lineage["checksum"]["version_sha256"] == version["sha256"]
    assert lineage["ingestion"]["job_id"] == job["id"]
    assert [s["step"] for s in lineage["steps"]] == [
        "fetch",
        "validate_schema",
        "normalize_timestamps",
        "stamp_ingestion_time",
        "deduplicate",
        "order",
        "dead_letters",
        "store_raw",
        "quality",
    ]
    assert lineage["steps"][-1]["status"] in ("pass", "warn", "fail")
    assert body["quality"][0]["trigger"] == "ingestion"
    # The raw bytes are kept and verified, like any version's.
    data_bytes = artifacts.read_dataset(version["meta"]["bars"]["sha256"])
    assert hashlib.sha256(data_bytes).hexdigest() == version["meta"]["bars"]["sha256"]
    # Listed in the catalogue with its own label.
    listed = client.get(f"{DATA}/datasets").json()
    entry = next(d for d in listed["datasets"] if d["id"] == job["dataset_id"])
    assert entry["synthetic"] is False and entry["origin"] == "user_supplied"
    assert entry["versions"] == 1


def test_a_second_upload_is_a_new_version_and_identical_content_is_not(client):
    first = completed_job(client, csv_rows(*(bar_row(d, 10) for d in days(3))), name="versioned")
    again = completed_job(
        client, csv_rows(*(bar_row(d, 10) for d in days(3))), dataset_id=first["dataset_id"]
    )
    assert again["unchanged"] is True and again["version"]["number"] == 1
    second = completed_job(
        client, csv_rows(*(bar_row(d, 11) for d in days(3))), dataset_id=first["dataset_id"]
    )
    assert second["unchanged"] is False and second["version"]["number"] == 2
    body = detail(client, first["dataset_id"])
    assert [v["number"] for v in body["versions"]] == [1, 2]
    # Each version stays readable; the latest is the default.
    assert raw_bars(client, first["dataset_id"], "USR.A", version=1)[0]["close"] == 10
    assert raw_bars(client, first["dataset_id"], "USR.A")[0]["close"] == 11
    # A name already in use needs dataset_id.
    taken = upload(client, csv_rows(bar_row("2024-05-01", 1)), status=409, name="versioned")
    assert "dataset_id" in taken["detail"]


def series_body(client, dataset_id: str, security_id: str) -> dict:
    url = f"{DATA}/datasets/{dataset_id}/securities/{security_id}/series"
    response = client.get(url, params={"view": "raw"})
    assert response.status_code == 200, response.text
    return response.json()


def test_each_ingested_bar_keeps_the_time_it_was_first_received(client, monkeypatch):
    first_read, second_read = "2024-02-01T10:00:00+00:00", "2024-03-01T10:00:00+00:00"
    monkeypatch.setattr(ingestion, "_now", lambda: first_read)
    first = completed_job(client, csv_rows(*(bar_row(d, 10) for d in days(3))), name="receipts")
    body = series_body(client, first["dataset_id"], "USR.A")
    assert body["ingestion_time"] == "bar"
    assert [b["ingested_at"] for b in body["bars"]] == [first_read] * 3
    # A later file repeats two bars unchanged, revises one and adds one: the repeated
    # bars keep their first time; the revised and the new bar are received now.
    monkeypatch.setattr(ingestion, "_now", lambda: second_read)
    rows = [bar_row(d, 10) for d in days(2)] + [bar_row(days(3)[2], 12), bar_row("2024-01-05", 13)]
    second = completed_job(client, csv_rows(*rows), dataset_id=first["dataset_id"])
    assert second["unchanged"] is False and second["version"]["number"] == 2
    bars = series_body(client, first["dataset_id"], "USR.A")["bars"]
    assert [b["ingested_at"] for b in bars] == [first_read, first_read, second_read, second_read]
    # The same file again is the same content: a repeat stamps nothing new.
    monkeypatch.setattr(ingestion, "_now", lambda: "2024-04-01T10:00:00+00:00")
    again = completed_job(client, csv_rows(*rows), dataset_id=first["dataset_id"])
    assert again["unchanged"] is True and again["version"]["number"] == 2
    # Each version keeps its own times.
    assert {b["ingested_at"] for b in raw_bars(client, first["dataset_id"], "USR.A", 1)} == {
        first_read
    }


def test_bars_kept_before_their_own_times_read_as_received_with_their_version(
    client, monkeypatch
):
    from quanta.domain.data import ingest

    untimed = ingest.normalize
    monkeypatch.setattr(
        ingest, "normalize", lambda records, columns, rules, ingested_at=None: untimed(
            records, columns, rules
        )
    )
    data = csv_rows(*(bar_row(d, 10) for d in days(3)))
    old = completed_job(client, data, name="legacy-receipts")
    body = series_body(client, old["dataset_id"], "USR.A")
    version_id = detail(client, old["dataset_id"])["versions"][0]["version_id"]
    with Session(engine) as db:
        created = db.get(DatasetVersion, version_id).created_at
    assert body["ingestion_time"] == "version" and body["received_at"] == created
    assert all("ingested_at" not in b for b in body["bars"])
    # Once bars are stamped, the same content still matches the version kept before.
    monkeypatch.undo()
    monkeypatch.setattr(ingestion, "_now", lambda: "2025-01-01T00:00:00+00:00")
    again = completed_job(client, data, dataset_id=old["dataset_id"])
    assert again["unchanged"] is True and again["version"]["number"] == 1
    # A changed file stamps only what is new; repeated bars keep their version's time.
    changed = completed_job(
        client,
        csv_rows(*(bar_row(d, 10) for d in days(3)), bar_row("2024-01-05", 11)),
        dataset_id=old["dataset_id"],
    )
    assert changed["version"]["number"] == 2
    times = [b["ingested_at"] for b in series_body(client, old["dataset_id"], "USR.A")["bars"]]
    assert times == [created, created, created, "2025-01-01T00:00:00+00:00"]


def test_version_numbers_are_never_reused_after_a_delete(client):
    first = completed_job(client, csv_rows(bar_row("2024-01-02", 1)), name="numbers")
    dataset_id = first["dataset_id"]
    completed_job(client, csv_rows(bar_row("2024-01-02", 2)), dataset_id=dataset_id)
    assert client.delete(f"{DATA}/datasets/{dataset_id}/versions/2").status_code == 204
    third = completed_job(client, csv_rows(bar_row("2024-01-02", 3)), dataset_id=dataset_id)
    assert third["version"]["number"] == 3
    assert [v["number"] for v in detail(client, dataset_id)["versions"]] == [1, 3]


# ---------------------------------------------------------------- diff


def test_the_diff_of_two_hand_built_versions(client):
    v1 = csv_rows(
        bar_row("2024-01-02", 10, "AAA"),
        bar_row("2024-01-03", 11, "AAA"),
        bar_row("2024-01-04", 12, "AAA"),
        bar_row("2024-01-02", 50, "BBB"),
    )
    v2 = csv_rows(
        bar_row("2024-01-02", 10, "AAA"),  # unchanged
        "2024-01-03,AAA,11,12,10,11.5,1000",  # close changed
        bar_row("2024-01-05", 13, "AAA"),  # added (01-04 removed)
        bar_row("2024-01-02", 50, "BBB", volume=2000),  # volume changed
        bar_row("2024-01-02", 7, "CCC"),  # a new security
    )
    first = completed_job(client, v1, name="diffed")
    dataset_id = first["dataset_id"]
    completed_job(client, v2, dataset_id=dataset_id)
    url = f"{DATA}/datasets/{dataset_id}/diff"
    response = client.get(url, params={"base": 1, "target": 2})
    assert response.status_code == 200, response.text
    diff = response.json()
    assert diff["summary"] == {"added": 2, "removed": 1, "changed": 2, "unchanged": 1}
    assert diff["securities"] == {"added": ["CCC"], "removed": [], "changed": ["AAA", "BBB"]}
    assert diff["fields"] == {"close": 1, "volume": 1}
    assert diff["source"]["modified"] is True
    assert diff["source"]["base_sha256"] == hashlib.sha256(v1).hexdigest()
    assert diff["source"]["target_sha256"] == hashlib.sha256(v2).hexdigest()
    assert diff["total"] == 5
    changes = [(c["security_id"], c["time"], c["change"]) for c in diff["changes"]]
    assert changes == [
        ("AAA", "2024-01-03", "changed"),
        ("AAA", "2024-01-04", "removed"),
        ("AAA", "2024-01-05", "added"),
        ("BBB", "2024-01-02", "changed"),
        ("CCC", "2024-01-02", "added"),
    ]
    changed = diff["changes"][0]
    assert changed["fields"] == ["close"]
    assert changed["before"]["close"] == 11 and changed["after"]["close"] == 11.5
    assert diff["changes"][1]["after"] is None and diff["changes"][2]["before"] is None
    # Paging and filtering.
    page = client.get(url, params={"base": 1, "target": 2, "offset": 1, "limit": 2}).json()
    assert [c["time"] for c in page["changes"]] == ["2024-01-04", "2024-01-05"]
    assert page["total"] == 5 and page["offset"] == 1 and page["limit"] == 2
    only = client.get(url, params={"base": 1, "target": 2, "change": "added"}).json()
    assert [c["security_id"] for c in only["changes"]] == ["AAA", "CCC"] and only["total"] == 2
    one = client.get(url, params={"base": 1, "target": 2, "security_id": "BBB"}).json()
    assert one["total"] == 1
    # A version against itself has no changes.
    same = client.get(url, params={"base": 2, "target": 2}).json()
    assert same["total"] == 0 and same["source"]["modified"] is False
    assert client.get(url, params={"base": 1, "target": 9}).status_code == 404


# ---------------------------------------------------------------- quotas, deletion and GC


def test_the_byte_cap_is_enforced_and_deleting_frees_room(client, monkeypatch):
    rows = csv_rows(*(bar_row(d, 10 + i) for i, d in enumerate(days(20))))
    first = completed_job(client, rows, name="room")
    usage = client.get(f"{DATA}/usage").json()
    assert usage["guest"] is True
    used = usage["bytes"]["datasets"]
    assert used > 0 and usage["bytes"]["cap"] == ingestion.limits("guest:x")["quota_bytes"]
    monkeypatch.setenv("QUANTA_DATA_GUEST_QUOTA_BYTES", str(used + 10))
    other = csv_rows(*(bar_row(d, 50 + i, "OTHER") for i, d in enumerate(days(20))))
    refused = client.post(
        f"{DATA}/ingest",
        params={"format": "csv", "name": "too much"},
        content=other,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert refused.status_code == 409 and "quota" in refused.json()["detail"]
    # Snapshots and fixtures count against the same cap.
    assert client.post(f"{DATA}/datasets/fixtures", json={"seed": 31}).status_code == 409
    assert client.delete(f"{DATA}/datasets/{first['dataset_id']}").status_code == 204
    assert client.get(f"{DATA}/usage").json()["bytes"]["datasets"] == 0
    completed_job(client, other, name="fits now")


def test_an_upload_over_the_size_cap_is_refused(client, monkeypatch):
    monkeypatch.setitem(ingestion.GUEST_CAPS, "upload_bytes", 100)
    response = client.post(
        f"{DATA}/ingest",
        params={"format": "csv", "name": "big"},
        content=b"x" * 101,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert response.status_code == 413


def test_an_upload_larger_than_the_global_request_guard_is_accepted(client):
    """The app's 1.5 MB guard on request bodies must not cut uploads short: the ingest
    route streams the body under its own cap (4 MiB for a guest)."""
    rows = [
        bar_row(f"{2000 + i // 365}-01-01", 100.0 + i % 7, symbol=f"BIG.{i % 400:03d}")
        for i in range(36_500)
    ]
    data = csv_rows(*rows)
    assert 1_500_000 < len(data) < ingestion.GUEST_CAPS["upload_bytes"]
    job = upload(client, data, name="larger than the guard")
    assert job["state"] in ("completed", "paused"), job
    assert job["source"]["size"] == len(data)


def test_delete_refuses_a_version_referenced_by_a_run(client):
    store = client.post(f"{DATA}/datasets/fixtures", json={"seed": 21}).json()
    sid = "syn-sec-0001"
    experiment = create(client, run=False)
    source = {
        "dataset_id": store["id"],
        "universe": "SYN-BROAD",
        "as_of": "2021-06-30",
        "security_id": sid,
    }
    response = client.post(f"{API}/experiments/{experiment['id']}/runs", json={"store": source})
    assert response.status_code == 202, response.text
    run = finish(client, response.json()["id"])
    snapshot_id = run["provenance"]["dataset"]["store"]["snapshot_dataset_id"]
    refused = client.delete(f"{DATA}/datasets/{snapshot_id}")
    assert refused.status_code == 409 and "run" in refused.json()["detail"]
    assert run["id"] in refused.json()["detail"]
    refused = client.delete(f"{DATA}/datasets/{store['id']}")
    assert refused.status_code == 409
    assert client.get(f"{DATA}/datasets/{snapshot_id}").status_code == 200
    # Once the experiment and its runs are gone, the snapshot and then the store can go.
    assert client.delete(f"{API}/experiments/{experiment['id']}").status_code in (200, 204)
    assert client.delete(f"{DATA}/datasets/{snapshot_id}").status_code == 204
    assert client.delete(f"{DATA}/datasets/{store['id']}").status_code == 204


def test_delete_refuses_a_snapshot_a_risk_portfolio_was_made_from(client):
    store = client.post(f"{DATA}/datasets/fixtures", json={"seed": 22}).json()
    url = f"{DATA}/datasets/{store['id']}/universes/SYN-BROAD/snapshots"
    snap = client.post(url, json={"as_of": "2021-06-30"}).json()
    with Session(engine) as db:
        db.add(
            Portfolio(
                id="m5-portfolio",
                owner=db.get(Dataset, snap["id"]).owner,
                name="p",
                base_currency="USD",
                nav=1.0,
                cash=0.0,
                synthetic=True,
                label="x",
                source="x",
                dataset_id=snap["id"],
                dataset_version_id=snap["versions"][0]["version_id"],
                sha256="0" * 64,
            )
        )
        db.commit()
    refused = client.delete(f"{DATA}/datasets/{snap['id']}")
    assert refused.status_code == 409 and "portfolio" in refused.json()["detail"]
    with Session(engine) as db:
        db.delete(db.get(Portfolio, "m5-portfolio"))
        db.commit()


def test_blob_collection_keeps_a_hash_another_version_shares(client):
    mine = client.post(f"{DATA}/datasets/fixtures", json={"seed": 23}).json()
    with TestClient(app) as other:
        theirs = other.post(f"{DATA}/datasets/fixtures", json={"seed": 23}).json()
        sha = mine["versions"][0]["meta"]["bars"]["sha256"]
        assert theirs["versions"][0]["meta"]["bars"]["sha256"] == sha
        path = artifacts.dataset_path(sha)
        response = client.delete(f"{DATA}/datasets/{mine['id']}")
        assert response.status_code == 204, response.text
        assert path.is_file()  # the other owner's version still names it
        assert raw_bars(other, theirs["id"], "syn-sec-0001")
        assert other.delete(f"{DATA}/datasets/{theirs['id']}").status_code == 204
        assert not path.exists()


def test_deleting_a_dataset_removes_its_rows_and_unshared_blobs(client):
    job = completed_job(client, csv_rows(*(bar_row(d, 3) for d in days(3))), name="gone")
    body = detail(client, job["dataset_id"])
    sha = body["versions"][0]["meta"]["bars"]["sha256"]
    version_id = body["versions"][0]["version_id"]
    assert client.delete(f"{DATA}/datasets/{job['dataset_id']}").status_code == 204
    assert client.get(f"{DATA}/datasets/{job['dataset_id']}").status_code == 404
    assert not artifacts.dataset_path(sha).exists()
    with Session(engine) as db:
        assert db.get(DatasetVersion, version_id) is None
    # The only version of a dataset is deleted with the dataset, not alone.
    job = completed_job(client, csv_rows(bar_row("2024-01-02", 1)), name="single")
    response = client.delete(f"{DATA}/datasets/{job['dataset_id']}/versions/1")
    assert response.status_code == 409


def test_a_job_can_be_deleted_and_frees_its_staged_bytes(client, monkeypatch):
    monkeypatch.setitem(ingestion.GUEST_CAPS, "seconds", 0.0)
    rows = [bar_row(d, 20 + i) for i, d in enumerate(days(5))]
    job = upload(client, csv_rows(*rows), page_rows=2)
    assert job["state"] == "paused"
    assert client.get(f"{DATA}/usage").json()["bytes"]["staging"] > 0
    assert client.delete(f"{DATA}/jobs/{job['id']}").status_code == 204
    assert client.get(f"{DATA}/jobs/{job['id']}").status_code == 404
    assert client.get(f"{DATA}/usage").json()["bytes"]["staging"] == 0


# ---------------------------------------------------------------- ownership and access


def test_another_owner_gets_404(client):
    job = completed_job(
        client, csv_rows(bar_row("2024-01-02", 1), bar_row("2024-01-03", 2)), name="private"
    )
    dataset_id = job["dataset_id"]
    completed_job(client, csv_rows(bar_row("2024-01-02", 5)), dataset_id=dataset_id)
    with TestClient(app) as other:
        for method, url in (
            ("get", f"{DATA}/jobs/{job['id']}"),
            ("get", f"{DATA}/jobs/{job['id']}/dead-letters"),
            ("post", f"{DATA}/jobs/{job['id']}/resume"),
            ("delete", f"{DATA}/jobs/{job['id']}"),
            ("get", f"{DATA}/datasets/{dataset_id}/diff?base=1&target=2"),
            ("get", f"{DATA}/datasets/{dataset_id}/actions"),
            ("delete", f"{DATA}/datasets/{dataset_id}/versions/1"),
            ("delete", f"{DATA}/datasets/{dataset_id}"),
        ):
            response = getattr(other, method)(url)
            assert response.status_code == 404, (url, response.text)
        assert other.get(f"{DATA}/jobs").json()["jobs"] == []
        # Nor can another owner add a version to it.
        upload(other, csv_rows(bar_row("2024-01-02", 9)), status=404, dataset_id=dataset_id)
    assert client.get(f"{DATA}/datasets/{dataset_id}").status_code == 200


def test_guests_cannot_ingest_from_rest_and_have_small_caps(client):
    usage = client.get(f"{DATA}/usage").json()
    assert usage["guest"] is True and usage["limits"]["rest"] is False
    assert usage["bytes"]["cap"] < ingestion.limits("user:x")["quota_bytes"]
    assert usage["limits"]["upload_bytes"] < ingestion.limits("user:x")["upload_bytes"]
    response = client.post(
        f"{DATA}/ingest/rest", json={"url": "https://data.example/bars", "name": "r"}
    )
    assert response.status_code == 403


def test_rest_ingestion_needs_an_allowlisted_https_host(client, monkeypatch):
    source = Pages(rest_records(2))
    monkeypatch.setattr(adapters, "TRANSPORT", httpx.MockTransport(source.handler))
    signup(client)
    body = {"url": "https://data.example/bars", "name": "from rest"}
    assert client.post(f"{DATA}/ingest/rest", json=body).status_code == 403  # empty allowlist
    monkeypatch.setenv("QUANTA_INGEST_REST_HOSTS", "data.example")
    assert (
        client.post(
            f"{DATA}/ingest/rest", json={**body, "url": "http://data.example/x"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"{DATA}/ingest/rest", json={**body, "url": "https://evil.example/x"}
        ).status_code
        == 403
    )
    response = client.post(f"{DATA}/ingest/rest", json=body)
    assert response.status_code == 201, response.text
    job = response.json()
    assert job["state"] == "completed" and job["stats"]["accepted"] == 6
    assert detail(client, job["dataset_id"])["versions"][0]["lineage"]["source_ids"] == [
        "rest:https://data.example/bars"
    ]


def test_actions_list_the_corporate_actions_known_at_an_instant(client):
    store = client.post(f"{DATA}/datasets/fixtures", json={"seed": 24}).json()
    url = f"{DATA}/datasets/{store['id']}/actions"
    everything = client.get(url).json()
    assert everything["synthetic"] is True and everything["actions"]
    early = client.get(url, params={"as_of": "2020-01-03"}).json()["actions"]
    assert len(early) < len(everything["actions"])
    splits = client.get(url, params={"type": "split"}).json()["actions"]
    assert splits and all(a["type"] == "split" for a in splits)
    assert all("ticker" in a for a in splits)


# ---------------------------------------------------------------- the simulator's bars


def _historical_run(client, monkeypatch, tmp_path, symbol: str, base: float) -> dict:
    """A historical simulator run on an imported file. Each test uses its own prices: the
    simulator caches imported markets by their bars' digest alone."""
    from quanta.services import data_store

    monkeypatch.setattr(data_store, "DATA_DIR", tmp_path)
    with duckdb.connect() as db:
        db.execute(
            f"COPY (SELECT DATE '2025-01-06' + CAST(i AS INTEGER) AS time, {base} + i AS open, "
            f"{base} + 1 + i AS high, {base} - 1 + i AS low, {base} + i AS close, "
            "10000 AS volume FROM range(40) t(i)) TO ? (FORMAT PARQUET)",
            [str(tmp_path / f"{symbol}.parquet")],
        )
    client.get("/api/v1/simulator")
    response = client.post(
        "/api/v1/simulator/runs",
        json={"id": str(uuid.uuid4()), "mode": "historical", "symbol": symbol},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _market(client, run: dict, symbol: str) -> list:
    route = f"/api/v1/simulator/runs/{run['id']}/market"
    response = client.get(route, params={"symbol": symbol, "interval": "1D"})
    assert response.status_code == 200, response.text
    return response.json()["bars"]


def test_new_simulator_bars_are_kept_in_the_dataset_store(client, monkeypatch, tmp_path):
    run = _historical_run(client, monkeypatch, tmp_path, "STORED", 100.0)
    with Session(engine) as db:
        stored = db.get(TradingRun, run["id"])
        dataset_id = stored.state["config"]["dataset_id"]
        assert db.get(TradingDataset, dataset_id) is None
        version = db.exec(select(DatasetVersion).where(DatasetVersion.sha256 == dataset_id)).one()
        assert version.key == "trading:STORED" and version.kind == "trading_bars"
    data = artifacts.read_dataset(dataset_id)
    assert hashlib.sha256(data).hexdigest() == dataset_id
    assert len(_market(client, run, "STORED")) == 31


def test_the_simulator_still_opens_runs_stored_with_trading_dataset(client, monkeypatch, tmp_path):
    run = _historical_run(client, monkeypatch, tmp_path, "LEGACY", 300.0)
    before = _market(client, run, "LEGACY")
    with Session(engine) as db:
        dataset_id = db.get(TradingRun, run["id"]).state["config"]["dataset_id"]
        bars = json.loads(artifacts.read_dataset(dataset_id))
        # Turn the run into one stored before M5: its bars in a TradingDataset row, no
        # blob and no dataset version.
        for version in db.exec(select(DatasetVersion).where(DatasetVersion.sha256 == dataset_id)):
            db.delete(version)
        db.add(TradingDataset(id=dataset_id, bars=bars))
        db.commit()
    artifacts.dataset_path(dataset_id).unlink()
    simulator_market._IMPORTED.clear()
    assert _market(client, run, "LEGACY") == before
    with Session(engine) as db:
        assert datasets.trading_bars(db, dataset_id) == bars
        db.delete(db.get(TradingDataset, dataset_id))
        db.commit()
    simulator_market._IMPORTED.clear()
    route = f"/api/v1/simulator/runs/{run['id']}/market"
    assert client.get(route, params={"symbol": "LEGACY", "interval": "1D"}).status_code == 503


# ---------------------------------------------------------------- storage interface


def test_the_blob_store_is_an_interface_over_the_content_addressed_files():
    store = blob_store.BLOBS
    data = b"m5 blob store"
    sha = store.put(data)
    assert sha == hashlib.sha256(data).hexdigest()
    assert store.exists(sha) and store.size(sha) == len(data)
    assert store.get(sha) == data and store.local_path(sha) == artifacts.dataset_path(sha)
    assert store.delete(sha) is True and not store.exists(sha)
    assert store.delete(sha) is False
    with pytest.raises(artifacts.ContentNotRetained):
        store.get(sha)


def test_job_records_are_artifacts_without_a_new_table(client):
    job = completed_job(client, csv_rows(bar_row("2024-01-02", 1)), name="artifact-backed")
    with Session(engine) as db:
        row = db.get(Artifact, job["id"])
        assert row.kind == "ingestion_job" and row.producer_kind == "data_ingestion"
        assert row.provenance["state"] == "completed"
