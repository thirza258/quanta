"""Revision 0010: strategies, stable run ids and the dataset restore audit trail.

A database at revision 0009 holding experiments, versions and runs of two owners is
upgraded, and the data step is checked against the services:

- every experiment references the version of its specification's code; code no run
  registered gets the name's next version number, per owner;
- every version gets its strategy and the signature `strategies.signature` reads;
- every run references the version it froze when that version is its owner's, and its
  ids equal those `contracts/ids.py` computes; a run that recorded no environment keeps
  a null `environment_id`;
- the downgrade removes the new tables and columns and keeps every row; upgrading again
  gives the same references, so the data step is repeatable.

The migration's frozen copies of the digest and the signature are held equal to the
services' here. Runs on SQLite, and on Postgres with QUANTA_TEST_POSTGRES_URL.
"""

import copy
import hashlib
import importlib.util
import json
import uuid
from pathlib import Path

import sqlalchemy as sa
import test_migrations
from alembic import command
from quanta.contracts import ids
from quanta.db import migrations
from quanta.domain.research.spec import ExperimentSpec
from quanta.services import strategies
from test_migrations import drift, tables, version
from test_research_registry import small_spec

# The migration tests' databases: SQLite, and Postgres with QUANTA_TEST_POSTGRES_URL.
make_database = test_migrations.make_database
both = test_migrations.both

# The migration module, loaded for its frozen helpers.
(REVISION,) = (Path(migrations.HERE) / "versions").glob("0010_*.py")


def frozen():
    spec = importlib.util.spec_from_file_location("migration_0010", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CODES = [
    ExperimentSpec().strategy.code,
    "def strategy(data, p):\n    return data['close'] > p['level'] + p.get('margin', 0)\n",
    "def strategy(:\n",
    "x = 1\n",
    "def strategy(data):\n    return data['close'] > 0\n",
]


def test_the_frozen_helpers_equal_the_services():
    module = frozen()
    for code in CODES:
        assert module._signature(code) == strategies.signature(code)
    spec = {"experiment": ExperimentSpec().model_dump(mode="json")}
    assert module._execution_config_id(spec) == ids.execution_config_id(spec)
    studied = {**spec, "study": {"algorithm": "random", "seed": 3}}
    assert module._execution_config_id(studied) == ids.execution_config_id(studied)
    recorded = {key: {"v": key} for key in ids.ENVIRONMENT_KEYS}
    assert module._environment_id(recorded) == ids.environment_id(recorded)
    assert module._environment_id({}) is None and ids.environment_id({}) is None
    assert module._execution_config_id({}) is None


# ---------------------------------------------------------------- a database at 0009


NUMBERS = {"version": sa.Integer, "number": sa.Integer, "heartbeat_at": sa.Float}


def json_table(name: str, *columns: str, documents: tuple = ()):
    """A table as revision 0009 has it, typed so Postgres takes the values as they are."""
    return sa.table(
        name,
        *(sa.column(c, sa.JSON if c in documents else NUMBERS.get(c, sa.String)) for c in columns),
    )


EXPERIMENT = json_table(
    "researchexperiment",
    "id", "owner", "number", "title", "hypothesis", "hypothesis_registered_at", "spec",
    "notebook", "created_at", "updated_at",
    documents=("spec", "notebook"),
)  # fmt: skip
RUN = json_table(
    "researchrun",
    "id", "experiment_id", "owner", "number", "kind", "status", "progress", "spec",
    "provenance", "summary", "created_at", "heartbeat_at",
    documents=("progress", "spec", "provenance", "summary"),
)  # fmt: skip
VERSION = json_table(
    "strategyversion", "id", "owner", "name", "version", "sha256", "code", "created_at"
)
OTHER_CODE = "def strategy(data, params):\n    return data['close'] > params['level']\n"


def experiment_spec(code: str | None = None) -> dict:
    spec = ExperimentSpec.model_validate(small_spec()).model_dump(mode="json")
    spec["strategy"]["name"] = "Trend"
    if code is not None:
        spec["strategy"]["code"] = code
    return spec


def sha(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def seed(engine) -> dict:
    """Two owners' experiments, versions and runs, as revision 0009 stores them."""
    a, b = "guest:a", "guest:b"
    code = experiment_spec()["strategy"]["code"]
    made = {"v1": str(uuid.uuid4()), "b_version": str(uuid.uuid4())}
    stamp = "2026-12-01T00:00:00+00:00"
    with engine.begin() as db:
        db.execute(
            VERSION.insert(),
            [
                dict(id=made["v1"], owner=a, name="Trend", version=1, sha256=sha(code),
                     code=code, created_at=stamp),
                # Another owner's version with the same code, unrelated to a's.
                dict(id=made["b_version"], owner=b, name="Trend", version=1,
                     sha256=sha(code), code=code, created_at=stamp),
            ],
        )  # fmt: skip
        experiments = {
            "ran": (a, 1, experiment_spec()),
            "edited": (a, 2, experiment_spec(OTHER_CODE)),
            "other_owner": (b, 1, experiment_spec(OTHER_CODE)),
        }
        for label, (owner, number, spec) in experiments.items():
            made[label] = str(uuid.uuid4())
            db.execute(
                EXPERIMENT.insert().values(
                    id=made[label], owner=owner, number=number, title=label,
                    hypothesis="A crossover beats cash after costs.",
                    hypothesis_registered_at=stamp, spec=spec, notebook={},
                    created_at=f"2026-12-0{number}T00:00:00+00:00", updated_at=stamp,
                )
            )  # fmt: skip
        frozen = {
            "experiment": experiments["ran"][2],
            "prior_trials": 0,
            "strategy": {"id": made["v1"], "name": "Trend", "version": 1, "sha256": sha(code)},
        }
        recorded = {
            "quanta_version": "1.0.0",
            "engine": {"version": "x", "sha256": "e" * 64},
            "environment": {"python": "3.14", "sha256": "f" * 64},
            "runtime": "guided",
            "git_commit": None,
            "code_revision_source": "unknown",
            "config_sha256": "c" * 64,
        }
        borrowed = copy.deepcopy(frozen)
        borrowed["strategy"]["id"] = made["b_version"]
        studied = {**copy.deepcopy(frozen), "study": {"algorithm": "random", "seed": 1}}
        runs = {
            "completed": (frozen, recorded, "completed"),
            "failed": (frozen, {}, "failed"),
            "borrowed": (borrowed, recorded, "completed"),
            "study": (studied, recorded, "completed"),
            "broken": ({}, {}, "failed"),
        }
        for number, (label, (spec, prov, status)) in enumerate(runs.items(), start=1):
            made[f"run_{label}"] = str(uuid.uuid4())
            db.execute(
                RUN.insert().values(
                    id=made[f"run_{label}"], experiment_id=made["ran"], owner=a,
                    number=number, kind="study" if label == "study" else "run",
                    status=status, progress={}, spec=spec, provenance=prov, summary={},
                    created_at=stamp, heartbeat_at=0.0,
                )
            )  # fmt: skip
    made["runs"] = runs
    return made


def rows(engine, table: str, *columns: str) -> dict:
    with engine.connect() as db:
        result = db.execute(sa.text(f"SELECT id, {', '.join(columns)} FROM {table}"))
        return {row[0]: row[1:] for row in result}


def upgraded(engine, made: dict) -> dict:
    """What the data step wrote, checked against the services."""
    experiments = rows(engine, "researchexperiment", "strategy_version_id")
    with engine.connect() as db:
        versions = {
            r.id: r
            for r in db.execute(
                sa.text(
                    "SELECT id, owner, name, version, sha256, code, strategy_id, signature "
                    "FROM strategyversion"
                )
            )
        }
        parents = {r.id: r for r in db.execute(sa.text("SELECT id, owner, name FROM strategy"))}
    # The experiment that ran references the version its run registered.
    assert experiments[made["ran"]] == (made["v1"],)
    # Edited code no run registered gets the name's next number, for its owner only.
    edited = versions[experiments[made["edited"]][0]]
    assert (edited.owner, edited.name, edited.version) == ("guest:a", "Trend", 2)
    assert edited.sha256 == sha(OTHER_CODE) and edited.code == OTHER_CODE
    other = versions[experiments[made["other_owner"]][0]]
    assert (other.owner, other.version) == ("guest:b", 2)
    assert len(versions) == 4
    # One strategy per owner and name; every version has its parent and its signature.
    assert sorted((p.owner, p.name) for p in parents.values()) == [
        ("guest:a", "Trend"),
        ("guest:b", "Trend"),
    ]
    for row in versions.values():
        parent = parents[row.strategy_id]
        assert (parent.owner, parent.name) == (row.owner, row.name)
        # A raw SELECT returns JSON as text on SQLite and parsed on Postgres.
        signature = row.signature if isinstance(row.signature, dict) else json.loads(row.signature)
        assert signature == strategies.signature(row.code)
    # Runs: the frozen version when it is the owner's, and the services' ids.
    runs = rows(
        engine, "researchrun", "strategy_version_id", "execution_config_id", "environment_id"
    )
    for label, (spec, prov, _) in made["runs"].items():
        found = runs[made[f"run_{label}"]]
        expected_version = made["v1"] if spec and label != "borrowed" else None
        assert found[0] == expected_version, label
        assert found[1] == (ids.execution_config_id(spec) if spec else None), label
        assert found[2] == ids.environment_id(prov), label
    assert runs[made["run_failed"]][2] is None
    assert runs[made["run_completed"]][2] is not None
    assert runs[made["run_study"]][1] != runs[made["run_completed"]][1]
    return {"experiments": experiments, "runs": runs, "versions": set(versions)}


@both
def test_the_upgrade_backfills_and_the_cycle_is_repeatable(make_database):
    engine = make_database()
    with engine.begin() as connection:
        command.upgrade(migrations.config(connection), "0009")
    made = seed(engine)
    with engine.begin() as connection:
        command.upgrade(migrations.config(connection), "0010")
    assert version(engine) == "0010"
    first = upgraded(engine, made)
    # Later revisions add tables of their own; at head the models match exactly.
    with engine.begin() as connection:
        command.upgrade(migrations.config(connection), "head")
    assert version(engine) == migrations.head()
    assert drift(engine) == []

    with engine.begin() as connection:
        command.downgrade(migrations.config(connection), "0009")
    assert {"strategy", "datasetrestore"}.isdisjoint(tables(engine))
    columns = {c["name"] for c in sa.inspect(engine).get_columns("researchrun")}
    assert {"strategy_version_id", "execution_config_id", "environment_id"}.isdisjoint(columns)
    # Every row stays, the versions the upgrade registered included.
    assert set(rows(engine, "strategyversion", "version")) == first["versions"]

    with engine.begin() as connection:
        command.upgrade(migrations.config(connection), "head")
    second = upgraded(engine, made)
    assert second == first
    assert drift(engine) == []
