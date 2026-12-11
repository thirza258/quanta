"""Add strategies, stable run ids and the dataset restore audit trail (labs item 4).

Schema (additive):

- `strategy`: a named strategy of one owner, the parent of its versions.
- `strategyversion` gains `strategy_id` and `signature` (what the source declares).
- `researchexperiment` gains `strategy_version_id`; `researchrun` gains
  `strategy_version_id`, `execution_config_id` and `environment_id` (contracts/ids.py).
- `datasetrestore`: one row per dataset restore (who, when, from which version).

No foreign key, like the registry and data lab tables: every read goes through the
owner in the service.

The columns go on baseline tables. A legacy database adopted by `upgrade()` may have
had those tables created from today's models, with the columns already there, so each
column and index is added only when the table lacks it.

Data (no ORM; the digest and the signature are frozen copies of contracts/ids.py and
services/strategies.py, held equal by tests/test_strategies_migration.py):

- every experiment references the strategy version of its specification's code; a
  version is registered for code no run registered (numbered after the name's last);
- every (owner, name) of a version gets its `strategy` row; every version gets its
  `strategy_id` and `signature`;
- every run references the version its specification froze (`spec.strategy.id`), when
  that version exists, and gets its `execution_config_id` from its frozen
  specification; `environment_id` only when its provenance recorded an environment,
  otherwise it stays null (queued, failed and interrupted runs).

Only null values are filled, so the data step can run again. The downgrade drops the
new tables and columns; strategy versions the upgrade registered stay, as rows the
earlier schema already has.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-11
"""

import ast
import hashlib
import json
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString

# (table, column, type, indexed)
COLUMNS = (
    ("strategyversion", "strategy_id", String, True),
    ("strategyversion", "signature", sa.JSON, False),
    ("researchexperiment", "strategy_version_id", String, True),
    ("researchrun", "strategy_version_id", String, True),
    ("researchrun", "execution_config_id", String, True),
    ("researchrun", "environment_id", String, True),
)
ENVIRONMENT_KEYS = (
    "quanta_version",
    "engine",
    "environment",
    "runtime",
    "git_commit",
    "code_revision_source",
)


def _index(table: str, column: str) -> str:
    return f"ix_{table}_{column}"


def upgrade() -> None:
    op.create_table(
        "strategy",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner", "name", name="uq_strategy_owner_name"),
    )
    op.create_index("ix_strategy_owner", "strategy", ["owner"])
    op.create_table(
        "datasetrestore",
        sa.Column("id", String(), nullable=False),
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("actor", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("version_id", String(), nullable=False),
        sa.Column("from_number", sa.Integer(), nullable=False),
        sa.Column("from_version_id", String(), nullable=False),
        sa.Column("content_sha256", String(), nullable=False),
        sa.Column("reason", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dataset_id", "number", name="uq_datasetrestore_dataset_number"),
    )
    op.create_index("ix_datasetrestore_owner", "datasetrestore", ["owner"])

    inspector = sa.inspect(op.get_bind())
    for table in dict.fromkeys(t for t, *_ in COLUMNS):
        present = {c["name"] for c in inspector.get_columns(table)}
        indexed = {i["name"] for i in inspector.get_indexes(table)}
        wanted = [c for c in COLUMNS if c[0] == table]
        missing = [(column, kind) for _, column, kind, _ in wanted if column not in present]
        if missing:
            with op.batch_alter_table(table) as batch:
                for column, kind in missing:
                    batch.add_column(sa.Column(column, kind(), nullable=True))
        for _, column, _, index in wanted:
            if index and _index(table, column) not in indexed:
                op.create_index(_index(table, column), table, [column])
    _backfill(op.get_bind())


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table in reversed(list(dict.fromkeys(t for t, *_ in COLUMNS))):
        indexed = {i["name"] for i in inspector.get_indexes(table)}
        wanted = [c for c in COLUMNS if c[0] == table]
        for _, column, _, index in wanted:
            if index and _index(table, column) in indexed:
                op.drop_index(_index(table, column), table_name=table)
        with op.batch_alter_table(table) as batch:
            for _, column, _, _ in reversed(wanted):
                batch.drop_column(column)
    op.drop_index("ix_datasetrestore_owner", table_name="datasetrestore")
    op.drop_table("datasetrestore")
    op.drop_index("ix_strategy_owner", table_name="strategy")
    op.drop_table("strategy")


# ---------------------------------------------------------------- frozen helpers


def _digest(value) -> str:
    """provenance.digest: SHA-256 of canonical JSON."""
    data = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()
    return hashlib.sha256(data).hexdigest()


def _execution_config_id(spec: dict) -> str | None:
    """contracts/ids.execution_config_id, or None for a specification it cannot read."""
    try:
        experiment = spec["experiment"]
        document = {
            "dataset": experiment["dataset"],
            "strategy": {
                "parameters": experiment["strategy"]["parameters"],
                "base": experiment["strategy"]["base"],
            },
            "costs": experiment["costs"],
            "validation": experiment["validation"],
        }
    except KeyError, TypeError:
        return None
    if spec.get("study") is not None:
        document["study"] = spec["study"]
    return _digest(document)


def _environment_id(recorded) -> str | None:
    """contracts/ids.environment_id."""
    if not isinstance(recorded, dict) or not isinstance(recorded.get("environment"), dict):
        return None
    return _digest({key: recorded.get(key) for key in ENVIRONMENT_KEYS})


def _signature(code: str) -> dict:
    """services/strategies.signature: read from the syntax tree, never run."""
    try:
        tree = ast.parse(code)
    except SyntaxError, ValueError:
        return {
            "entry": None,
            "arguments": [],
            "parameters": [],
            "output": "signal",
            "parsed": False,
        }
    entry = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "strategy"), None
    )
    arguments = [a.arg for a in entry.args.args] if entry else []
    holder = arguments[1] if len(arguments) > 1 else "params"
    names: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Name)
            and node.value.id == holder
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
        ):
            names.add(node.slice.value)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == holder
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            names.add(node.args[0].value)
    return {
        "entry": "strategy" if entry else None,
        "arguments": arguments,
        "parameters": sorted(names),
        "output": "signal",
        "parsed": True,
    }


# ---------------------------------------------------------------- the data step

strategy = sa.table(
    "strategy",
    sa.column("id", sa.String),
    sa.column("owner", sa.String),
    sa.column("name", sa.String),
    sa.column("created_at", sa.String),
)
strategyversion = sa.table(
    "strategyversion",
    sa.column("id", sa.String),
    sa.column("owner", sa.String),
    sa.column("name", sa.String),
    sa.column("version", sa.Integer),
    sa.column("sha256", sa.String),
    sa.column("code", sa.String),
    sa.column("created_at", sa.String),
    sa.column("strategy_id", sa.String),
    sa.column("signature", sa.JSON),
)
researchexperiment = sa.table(
    "researchexperiment",
    sa.column("id", sa.String),
    sa.column("owner", sa.String),
    sa.column("spec", sa.JSON),
    sa.column("created_at", sa.String),
    sa.column("strategy_version_id", sa.String),
)
researchrun = sa.table(
    "researchrun",
    sa.column("id", sa.String),
    sa.column("owner", sa.String),
    sa.column("spec", sa.JSON),
    sa.column("provenance", sa.JSON),
    sa.column("strategy_version_id", sa.String),
    sa.column("execution_config_id", sa.String),
    sa.column("environment_id", sa.String),
)


def _backfill(bind) -> None:
    now = datetime.now(timezone.utc).isoformat()
    sv = strategyversion.c
    versions = {
        (row.owner, row.name, row.sha256): row.id
        for row in bind.execute(sa.select(sv.owner, sv.name, sv.sha256, sv.id))
    }
    latest: dict[tuple[str, str], int] = {}
    for owner, name, number in bind.execute(
        sa.select(sv.owner, sv.name, sa.func.max(sv.version)).group_by(sv.owner, sv.name)
    ):
        latest[(owner, name)] = number or 0

    # Experiments: the version of the specification's code, registered if new.
    ex = researchexperiment.c
    experiments = bind.execute(
        sa.select(ex.id, ex.owner, ex.spec)
        .where(ex.strategy_version_id.is_(None))
        .order_by(ex.created_at, ex.id)
    ).all()
    for experiment_id, owner, spec in experiments:
        try:
            name, code = spec["strategy"]["name"], spec["strategy"]["code"]
        except KeyError, TypeError:
            continue
        if not isinstance(name, str) or not isinstance(code, str):
            continue
        key = (owner, name, hashlib.sha256(code.encode()).hexdigest())
        if key not in versions:
            number = latest.get((owner, name), 0) + 1
            latest[(owner, name)] = number
            versions[key] = str(uuid.uuid4())
            bind.execute(
                strategyversion.insert().values(
                    id=versions[key],
                    owner=owner,
                    name=name,
                    version=number,
                    sha256=key[2],
                    code=code,
                    created_at=now,
                )
            )
        bind.execute(
            researchexperiment.update()
            .where(ex.id == experiment_id)
            .values(strategy_version_id=versions[key])
        )

    # Strategies: one per (owner, name) of a version, then each version's parent.
    st = strategy.c
    parents = {
        (owner, name): strategy_id
        for strategy_id, owner, name in bind.execute(sa.select(st.id, st.owner, st.name))
    }
    for owner, name, first in bind.execute(
        sa.select(sv.owner, sv.name, sa.func.min(sv.created_at)).group_by(sv.owner, sv.name)
    ):
        if (owner, name) not in parents:
            parents[(owner, name)] = str(uuid.uuid4())
            bind.execute(
                strategy.insert().values(
                    id=parents[(owner, name)], owner=owner, name=name, created_at=first or now
                )
            )
    pending = bind.execute(
        sa.select(sv.id, sv.owner, sv.name, sv.code, sv.strategy_id, sv.signature).where(
            sa.or_(sv.strategy_id.is_(None), sv.signature.is_(None))
        )
    ).all()
    for version_id, owner, name, code, strategy_id, signature in pending:
        bind.execute(
            strategyversion.update()
            .where(sv.id == version_id)
            .values(
                strategy_id=strategy_id or parents[(owner, name)],
                signature=signature if signature is not None else _signature(code),
            )
        )

    # Runs: the version they froze, the execution configuration and the environment.
    owners = {version_id: owner for (owner, _, _), version_id in versions.items()}
    rr = researchrun.c
    runs = bind.execute(
        sa.select(rr.id, rr.owner, rr.spec, rr.provenance).where(
            sa.or_(
                rr.strategy_version_id.is_(None),
                rr.execution_config_id.is_(None),
                rr.environment_id.is_(None),
            )
        )
    )
    changes = []
    for run_id, owner, spec, recorded in runs:
        spec = spec if isinstance(spec, dict) else {}
        frozen = (spec.get("strategy") or {}).get("id")
        changes.append(
            {
                "run": run_id,
                "strategy_version_id": frozen if owners.get(frozen) == owner else None,
                "execution_config_id": _execution_config_id(spec),
                "environment_id": _environment_id(recorded),
            }
        )
    for change in changes:
        values = {
            column: sa.func.coalesce(getattr(rr, column), change[column])
            for column in ("strategy_version_id", "execution_config_id", "environment_id")
            if change[column] is not None
        }
        if values:
            bind.execute(researchrun.update().where(rr.id == change["run"]).values(**values))
