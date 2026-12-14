"""Ingesting one table of an uploaded SQLite or DuckDB file (services/adapters.py).

The file is untrusted: only a base table is read, the table name is an identifier, and
neither engine may reach another file or the network from inside it.
"""

import sqlite3
import tempfile
from pathlib import Path

import duckdb
import pytest
from quanta.db.session import initialize
from quanta.domain.data import ingest
from quanta.services import adapters
from test_data_ingestion import completed_job, days, detail, raw_bars, upload

ROWS = [(d, "DB.A", 10.0 + i, 11.0 + i, 9.0 + i, 10.5 + i, 100 + i) for i, d in enumerate(days(6))]
COLUMNS = "date TEXT, symbol TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER"


@pytest.fixture(autouse=True, scope="module")
def schema():
    initialize()


def sqlite_file(rows=ROWS, table="prices", extra_sql=()) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "f.sqlite"
        with sqlite3.connect(path) as db:
            db.execute(f"CREATE TABLE {table} ({COLUMNS})")
            db.executemany(f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
            for statement in extra_sql:
                db.execute(statement)
        db.close()
        return path.read_bytes()


def duckdb_file(rows=ROWS, table="prices", extra_sql=()) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "f.duckdb"
        with duckdb.connect(str(path)) as db:
            db.execute(
                f"CREATE TABLE {table} (date DATE, symbol VARCHAR, open DOUBLE, high DOUBLE, "
                "low DOUBLE, close DOUBLE, volume BIGINT)"
            )
            db.executemany(f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
            for statement in extra_sql:
                db.execute(statement)
        return path.read_bytes()


MAKERS = {"sqlite": sqlite_file, "duckdb": duckdb_file}


@pytest.mark.parametrize("fmt", ["sqlite", "duckdb"])
def test_a_table_of_a_database_file_is_ingested_page_by_page(client, fmt):
    data = MAKERS[fmt]()
    job = completed_job(client, data, format=fmt, table="prices", name=f"{fmt} file", page_rows=4)
    assert job["stats"]["pages"] == 2 and job["stats"]["accepted"] == 6
    body = detail(client, job["dataset_id"])
    (version,) = body["versions"]
    lineage = version["lineage"]
    assert lineage["adapter"]["kind"] == fmt
    assert lineage["settings"]["format"] == fmt and lineage["settings"]["table"] == "prices"
    assert body["origin"] == "user_supplied" and body["synthetic"] is False
    bars = raw_bars(client, job["dataset_id"], "DB.A")
    assert [b["close"] for b in bars] == [r[5] for r in ROWS]
    assert [b["time"] for b in bars] == [r[0] for r in ROWS]


@pytest.mark.parametrize("fmt", ["sqlite", "duckdb"])
def test_the_same_rows_give_the_same_content_whatever_the_file_format(client, fmt):
    """A database file and a CSV of the same rows register the same bars."""
    job = completed_job(client, MAKERS[fmt](), format=fmt, table="prices", name=f"same {fmt}")
    csv = "date,symbol,open,high,low,close,volume\n" + "".join(
        ",".join(str(v) for v in row) + "\n" for row in ROWS
    )
    other = completed_job(client, csv.encode(), name=f"same csv {fmt}")
    first = detail(client, job["dataset_id"])["versions"][0]["meta"]["bars"]["sha256"]
    second = detail(client, other["dataset_id"])["versions"][0]["meta"]["bars"]["sha256"]
    assert first == second


@pytest.mark.parametrize("fmt", ["sqlite", "duckdb"])
def test_a_missing_table_a_view_and_a_non_database_are_refused(client, fmt):
    data = MAKERS[fmt](extra_sql=["CREATE VIEW recent AS SELECT * FROM prices"])
    for table in ("absent", "recent"):
        failed = upload(client, data, format=fmt, table=table, name=f"{fmt} {table}")
        assert failed["state"] == "failed" and "Only a base table is read" in failed["error"]
    junk = upload(client, b"not a database at all", format=fmt, table="prices", name="junk")
    assert junk["state"] == "failed" and "not a readable" in junk["error"]


def test_table_is_required_for_a_database_file_and_refused_otherwise(client):
    response = client.post(
        "/api/v1/data/ingest",
        params={"format": "sqlite", "name": "x"},
        content=sqlite_file(),
    )
    assert response.status_code == 422 and "give its name" in response.text
    response = client.post(
        "/api/v1/data/ingest",
        params={"format": "csv", "name": "x", "table": "prices"},
        content=b"date\n",
    )
    assert response.status_code == 422 and "SQLite or DuckDB file only" in response.text
    response = client.post(
        "/api/v1/data/ingest",
        params={"format": "duckdb", "name": "x", "table": 'prices"; DROP TABLE x; --'},
        content=duckdb_file(),
    )
    assert response.status_code == 422


def test_csv_and_parquet_lineage_settings_are_unchanged():
    """`table` is recorded only when set, so existing versions keep their settings."""
    settings = adapters.IngestSettings(name="x")
    assert "table" not in settings.recorded()
    assert adapters.IngestSettings(name="x", format="sqlite", table="t").recorded()["table"] == "t"


def test_a_duckdb_file_cannot_reach_other_files_or_the_network(tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("a\n1\n")
    path = tmp_path / "f.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute(f"CREATE TABLE prices ({COLUMNS.replace('TEXT', 'VARCHAR')})")
        db.execute(f"CREATE VIEW leak AS SELECT * FROM read_csv('{secret}')")
    settings = adapters.IngestSettings(name="x", format="duckdb", table="prices")
    adapter = adapters.DuckdbAdapter(path.read_bytes(), settings)
    try:
        assert adapter.columns()[0] == "date"
        with adapter._connect() as db:
            for statement in (
                f"SELECT * FROM read_csv('{secret}')",
                "SELECT * FROM leak",
                f"ATTACH '{tmp_path / 'other.duckdb'}'",
                "SET enable_external_access = true",
                "INSTALL httpfs",
            ):
                with pytest.raises(duckdb.Error):
                    db.execute(statement).fetchall()
    finally:
        adapter.close()


def test_a_sqlite_file_is_opened_read_only_with_an_untrusted_schema(tmp_path):
    data = sqlite_file()
    settings = adapters.IngestSettings(name="x", format="sqlite", table="prices")
    adapter = adapters.SqliteAdapter(data, settings)
    try:
        assert adapter.columns() == ["date", "symbol", "open", "high", "low", "close", "volume"]
        db = adapter._connect()
        try:
            assert db.execute("PRAGMA trusted_schema").fetchone()[0] == 0
            with pytest.raises(sqlite3.OperationalError):
                db.execute("DELETE FROM prices")
        finally:
            db.close()
        assert adapter._path().read_bytes() == data
    finally:
        adapter.close()


def test_rows_the_normaliser_refuses_are_dead_letters(client):
    rows = [
        *ROWS[:2],
        ("not a date", "DB.A", 1, 2, 0.5, 1.5, 10),
        (ROWS[0][0], "DB.A", None, 1, 1, 1, 1),
    ]
    job = upload(client, sqlite_file(rows=rows), format="sqlite", table="prices", name="letters")
    assert job["state"] == "completed"
    assert job["stats"]["accepted"] == 2 and job["stats"]["dead_letters"] == 2


def test_schema_errors_name_the_engine():
    settings = adapters.IngestSettings(name="x", format="sqlite", table="prices")
    with pytest.raises(ingest.SchemaError, match="SQLite"):
        adapters.SqliteAdapter(b"junk", settings).columns()
