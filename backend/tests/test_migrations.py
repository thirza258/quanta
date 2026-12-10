"""Schema migrations (M1b): Alembic owns the schema, and initialize() applies it.

- A new database is built by the migrations alone, and the result matches the models
  exactly (the drift guard: a model change without a migration fails here).
- A database created by create_all before migrations existed is adopted: the baseline
  tables it lacks are created, it is stamped at the baseline, then upgraded to head.
- An already versioned database is upgraded to head; one at head is left alone.
- Two processes starting at once do not both build the schema.
- Every revision downgrades, and the graph has one head.

Each test builds its own database file; the suite's database is never touched. Set
QUANTA_TEST_POSTGRES_URL (a server URL whose user may create databases) to run the
database-specific tests on Postgres as well.
"""

import json
import os
import re
import subprocess
import sys
import threading
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from quanta.db import migrations
from quanta.db.session import initialize
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.dialects import sqlite
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlmodel import SQLModel
from test_lineage import BACKEND, UPGRADE
from test_research_registry import small_spec

POSTGRES = os.environ.get("QUANTA_TEST_POSTGRES_URL")
WRITES = re.compile(r"^\s*(CREATE|ALTER|DROP|INSERT|UPDATE|DELETE)\b", re.IGNORECASE)


# ---------------------------------------------------------------- databases


def sqlite_engine(path: Path):
    return create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})


@pytest.fixture
def make_database(request, tmp_path):
    """Return a factory of empty databases of the parametrized kind, as engines."""
    kind = getattr(request, "param", "sqlite")
    engines, created = [], []
    admin = None
    if kind == "postgres":
        if not POSTGRES:
            pytest.skip("QUANTA_TEST_POSTGRES_URL is not set")
        admin = create_engine(POSTGRES, isolation_level="AUTOCOMMIT")

    def make():
        if kind == "sqlite":
            engine = sqlite_engine(tmp_path / f"{uuid.uuid4().hex}.db")
        else:
            name = f"quanta_migrations_{uuid.uuid4().hex[:12]}"
            with admin.connect() as connection:
                connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
            created.append(name)
            engine = create_engine(make_url(POSTGRES).set(database=name))
        engines.append(engine)
        return engine

    yield make
    for engine in engines:
        engine.dispose()
    if admin is not None:
        with admin.connect() as connection:
            for name in created:
                connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        admin.dispose()


both = pytest.mark.parametrize("make_database", ["sqlite", "postgres"], indirect=True)


def version(engine) -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def drift(engine) -> list:
    with engine.connect() as connection:
        return migrations.drift(connection)


def tables(engine) -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def legacy_tables(*missing: str) -> list:
    """The tables create_all made before migrations: the baseline ones. A table a later
    revision adds (researchjob) never existed in such a database."""
    return [
        t
        for t in SQLModel.metadata.sorted_tables
        if t.name in migrations.BASELINE_TABLES and t.name not in missing
    ]


def legacy(engine, *missing: str) -> None:
    """The schema create_all made before migrations, without the named tables."""
    SQLModel.metadata.create_all(engine, tables=legacy_tables(*missing))


def legacy_ddl(*missing: str) -> str:
    """SQLite DDL of the models without the named tables, as create_all would emit it."""
    dialect = sqlite.dialect()
    statements = []
    for table in legacy_tables(*missing):
        statements.append(f"{str(CreateTable(table).compile(dialect=dialect)).strip()};")
        for index in sorted(table.indexes, key=lambda i: i.name):
            statements.append(f"{CreateIndex(index).compile(dialect=dialect)};")
    return "\n".join(statements)


# ---------------------------------------------------------------- the revision graph


def test_the_graph_has_one_head():
    script = ScriptDirectory.from_config(migrations.config())
    assert len(script.get_heads()) == 1
    assert script.get_heads() == [migrations.head()]
    assert script.get_base() == migrations.BASELINE


def test_the_baseline_creates_exactly_the_baseline_tables(tmp_path):
    # Adopting a legacy database creates only these tables, so this list must stay the
    # set the baseline revision creates, whatever later revisions add.
    engine = sqlite_engine(tmp_path / "baseline.db")
    with engine.begin() as connection:
        command.upgrade(migrations.config(connection), migrations.BASELINE)
    assert tables(engine) == set(migrations.BASELINE_TABLES)
    assert version(engine) == migrations.BASELINE


# ---------------------------------------------------------------- initialize()


@both
def test_a_new_database_is_built_by_the_migrations_and_matches_the_models(make_database):
    engine = make_database()
    assert initialize(engine) == "created"
    assert version(engine) == migrations.head()
    assert tables(engine) == set(SQLModel.metadata.tables)
    assert drift(engine) == []


@both
def test_a_legacy_database_is_stamped_and_gains_the_artifact_table(make_database):
    engine = make_database()
    legacy(engine, "artifact")
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO tradingdataset (id, bars) VALUES ('kept', '[1, 2, 3]')")
        )
    assert "artifact" not in tables(engine)

    assert initialize(engine) == "adopted"
    assert version(engine) == migrations.head()
    assert "artifact" in tables(engine)
    assert drift(engine) == []
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT id, bars FROM tradingdataset")).all()
    assert [
        (row[0], json.loads(row[1]) if isinstance(row[1], str) else row[1]) for row in rows
    ] == [("kept", [1, 2, 3])]


@both
def test_a_versioned_database_at_head_is_left_alone(make_database):
    engine = make_database()
    assert initialize(engine) == "created"
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO tradingdataset (id, bars) VALUES ('kept', '[]')"))

    statements: list[str] = []
    listener = lambda conn, cursor, statement, *rest: statements.append(statement)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        assert initialize(engine) == "current"
        assert initialize(engine) == "current"
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert [s for s in statements if WRITES.match(s)] == []
    assert version(engine) == migrations.head()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT id FROM tradingdataset")).scalars().all() == ["kept"]


@both
def test_two_processes_starting_at_once_build_the_schema_once(make_database):
    # Each initializer has its own engine, as separate processes would. Without the lock
    # both see an empty database and both try to create every table.
    for _ in range(3):
        first = make_database()
        second = create_engine(first.url, connect_args=_connect_args(first))
        barrier = threading.Barrier(2)
        outcomes, errors = [], []

        def start(engine):
            try:
                barrier.wait()
                outcomes.append(initialize(engine))
            except Exception as error:  # noqa: BLE001
                errors.append(error)

        threads = [threading.Thread(target=start, args=(e,)) for e in (first, second)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(120)
        second.dispose()
        assert errors == []
        assert sorted(outcomes) == ["created", "current"]
        assert version(first) == migrations.head()
        assert drift(first) == []


def _connect_args(engine) -> dict:
    return {"check_same_thread": False} if engine.dialect.name == "sqlite" else {}


# ---------------------------------------------------------------- downgrade


@both
def test_every_revision_downgrades_and_upgrades_again(make_database):
    engine = make_database()
    assert initialize(engine) == "created"
    script = ScriptDirectory.from_config(migrations.config())
    revisions = [r.revision for r in reversed(list(script.walk_revisions()))]
    with engine.begin() as connection:
        command.downgrade(migrations.config(connection), "base")
    assert tables(engine) == set()
    assert version(engine) is None

    # One step at a time: up, down, up again, so each downgrade is exercised.
    for revision in revisions:
        with engine.begin() as connection:
            command.upgrade(migrations.config(connection), revision)
        with engine.begin() as connection:
            command.downgrade(migrations.config(connection), "-1")
        with engine.begin() as connection:
            command.upgrade(migrations.config(connection), revision)
        assert version(engine) == revision
    assert version(engine) == migrations.head()
    assert drift(engine) == []


# ---------------------------------------------------------------- later revisions

PROBE = '''"""probe: a later revision that adds a table"""

import sqlalchemy as sa
from alembic import op

revision = "probe0002"
down_revision = {head!r}
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("migration_probe", sa.Column("id", sa.Integer(), primary_key=True))


def downgrade() -> None:
    op.drop_table("migration_probe")
'''


@pytest.fixture
def probe(tmp_path, monkeypatch):
    """A second revision, after the real head, kept outside the package."""
    versions = tmp_path / "probe_versions"
    versions.mkdir()
    head = migrations.head()
    (versions / "probe0002_probe.py").write_text(PROBE.format(head=head))
    monkeypatch.setattr(
        migrations, "VERSION_LOCATIONS", [*migrations.VERSION_LOCATIONS, str(versions)]
    )
    migrations.head.cache_clear()
    yield head
    monkeypatch.undo()
    migrations.head.cache_clear()


def test_a_database_at_an_earlier_revision_is_upgraded(tmp_path, probe):
    engine = sqlite_engine(tmp_path / "earlier.db")
    with engine.begin() as connection:
        command.upgrade(migrations.config(connection), probe)
    assert initialize(engine) == "upgraded"
    assert version(engine) == "probe0002"
    assert "migration_probe" in tables(engine)


def test_a_legacy_database_is_adopted_when_a_later_revision_adds_a_table(tmp_path, probe):
    # Adoption creates only the baseline tables. Creating every table the code knows
    # would make the later revision fail on a table that already exists.
    engine = sqlite_engine(tmp_path / "legacy.db")
    legacy(engine, "artifact")
    assert initialize(engine) == "adopted"
    assert version(engine) == "probe0002"
    assert {"artifact", "migration_probe"} <= tables(engine)


# ---------------------------------------------------------------- the registry on a legacy database


def test_a_legacy_database_without_the_artifact_table_serves_the_registry(tmp_path):
    # The same start-up as test_lineage's pre-M1 upgrade, from a database that create_all
    # made from today's models without the artifact table.
    database = tmp_path / "legacy.db"
    owner, experiment_id = str(uuid.uuid4()), str(uuid.uuid4())
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{database}",
        "QUANTA_STORAGE": str(tmp_path / "storage"),
        "QUANTA_DATA_DIR": str(tmp_path / "data"),
        "QUANTA_SANDBOX": "guided",
        "PYTHONPATH": str(BACKEND),
    }
    for name in ("REDIS_URL", "QUANTA_ENGINE_CORPUS", "JWT_SECRET"):
        env.pop(name, None)
    schema = legacy_ddl("artifact")
    arguments = [str(database), schema, owner, experiment_id, json.dumps(small_spec())]
    result = subprocess.run(
        [sys.executable, "-c", UPGRADE, *arguments],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr[-4000:]
    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out["listed"] == [experiment_id] and out["detail"] == 200
    assert out["run"]["status"] == "completed", out["run"]["error"]
    assert "artifact" in out["tables"]
    assert out["version"] == [out["head"]]
    assert out["drift"] == []
    assert out["artifacts"] == [["run_results", out["run"]["result_sha256"], out["run"]["id"]]]
