"""Alembic schema migrations, configured in code so no alembic.ini is needed.

`upgrade(engine)` is what start-up runs (`quanta.db.session.initialize`). It brings any
database to the newest revision:

- a database with no tables is built by the migrations;
- a database that create_all made before migrations existed (it has our tables but no
  recorded revision) gains the baseline tables it lacks, is stamped at the baseline,
  then upgraded;
- a database at an earlier revision is upgraded; one at head is left alone.

The command line is Alembic's, with this configuration:
`python -m quanta.db.migrations revision --autogenerate -m "..."`. See
docs/DATABASE_MIGRATIONS.md.
"""

import functools
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import CommandLine, Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlmodel import SQLModel

from quanta.db import models  # noqa: F401  (registers the tables on SQLModel.metadata)

log = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent
VERSION_LOCATIONS = [str(HERE / "versions")]

BASELINE = "0001"
# The tables the baseline revision creates: the schema create_all made before migrations.
# Adopting a legacy database creates the ones it lacks, and only these, so a table that
# a later revision adds is still created by that revision.
BASELINE_TABLES = (
    "analyticsevent",
    "artifact",
    "authsession",
    "capstonesubmission",
    "certificate",
    "datasetversion",
    "examsubmission",
    "researchexperiment",
    "researchrun",
    "strategyversion",
    "submission",
    "tradingdataset",
    "tradingrun",
    "user",
    "workspace",
)

# Options shared by env.py (migrations and autogenerate) and drift(), so the drift guard
# compares the way autogenerate does.
#   compare_type: a changed column type is a difference.
#   render_as_batch: autogenerate writes batch_alter_table blocks, which SQLite needs to
#   alter a table (it copies the table) and which other databases run as plain ALTERs.
CONTEXT_OPTIONS = {"compare_type": True, "render_as_batch": True}

# A SQLite migration waits this long for another process's migration to finish.
SQLITE_LOCK_TIMEOUT_MS = 120_000
# Postgres advisory lock key for schema migrations: any constant unique to this app.
POSTGRES_LOCK_KEY = 0x5155414E5441  # "QUANTA"


def config(connection: Connection | None = None) -> Config:
    """The Alembic configuration. With `connection`, commands run on it and commit nothing."""
    cfg = Config()
    cfg.set_main_option("script_location", _escape(str(HERE)))
    cfg.set_main_option("path_separator", "os")
    cfg.set_main_option("version_locations", _escape(os.pathsep.join(VERSION_LOCATIONS)))
    cfg.set_main_option("file_template", "%%(rev)s_%%(slug)s")
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


@functools.cache
def head() -> str:
    """The newest revision. Raises if the graph has more than one head."""
    return ScriptDirectory.from_config(config()).get_current_head()


def current(connection: Connection) -> str | None:
    """The revision recorded in the database, or None when it records none."""
    return MigrationContext.configure(connection).get_current_revision()


def drift(connection: Connection) -> list:
    """Differences between the database and the models, as autogenerate would see them."""
    context = MigrationContext.configure(connection, opts=CONTEXT_OPTIONS)
    return compare_metadata(context, SQLModel.metadata)


@contextmanager
def locked(engine: Engine) -> Iterator[Connection]:
    """A connection in a transaction that only one migrator at a time can hold.

    SQLite: BEGIN IMMEDIATE takes the database's write lock, so a second process waits
    (up to SQLITE_LOCK_TIMEOUT_MS), and the migration's DDL commits or rolls back as one.
    Postgres: a transaction-level advisory lock, released at commit; Postgres DDL is
    transactional. Other databases get a plain transaction and no lock.
    """
    with engine.connect() as connection:
        dialect = connection.dialect.name
        restore = None
        if dialect == "sqlite":
            restore = connection.exec_driver_sql("PRAGMA busy_timeout").scalar()
            connection.exec_driver_sql(f"PRAGMA busy_timeout = {SQLITE_LOCK_TIMEOUT_MS}")
            connection.commit()
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        elif dialect == "postgresql":
            connection.execute(
                text("SELECT pg_advisory_xact_lock(:key)"), {"key": POSTGRES_LOCK_KEY}
            )
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            if restore is not None:
                # Best effort: never hide the migration's own error behind this one.
                with suppress(Exception):
                    connection.exec_driver_sql(f"PRAGMA busy_timeout = {int(restore)}")
                    connection.commit()


def upgrade(engine: Engine) -> str:
    """Bring the database to head. Returns created, adopted, upgraded or current."""
    target = head()
    with engine.connect() as connection:
        if current(connection) == target:
            return "current"
    with locked(engine) as connection:
        # Another process may have migrated while this one waited for the lock.
        found = current(connection)
        if found == target:
            return "current"
        cfg = config(connection)
        if found is None:
            present = set(inspect(connection).get_table_names()) & set(BASELINE_TABLES)
            if present:
                missing = sorted(set(BASELINE_TABLES) - present)
                log.warning(
                    "Adopting a database created before migrations: creating %s, stamping "
                    "revision %s, then upgrading to %s",
                    ", ".join(missing) or "no table",
                    BASELINE,
                    target,
                )
                baseline = [SQLModel.metadata.tables[name] for name in missing]
                SQLModel.metadata.create_all(connection, tables=baseline)
                command.stamp(cfg, BASELINE)
                command.upgrade(cfg, "head")
                return "adopted"
            log.info("Creating the database schema at revision %s", target)
            command.upgrade(cfg, "head")
            return "created"
        log.warning("Upgrading the database schema from revision %s to %s", found, target)
        command.upgrade(cfg, "head")
        return "upgraded"


def main(argv: list[str] | None = None) -> None:
    """Alembic's command line on the application's database (DATABASE_URL)."""
    cli = CommandLine(prog="python -m quanta.db.migrations")
    options = cli.parser.parse_args(argv)
    if not hasattr(options, "cmd"):
        cli.parser.error("too few arguments")
    cfg = config()
    cfg.cmd_opts = options
    cli.run_cmd(cfg, options)


def _escape(value: str) -> str:
    # Config values go through configparser interpolation.
    return value.replace("%", "%%")
