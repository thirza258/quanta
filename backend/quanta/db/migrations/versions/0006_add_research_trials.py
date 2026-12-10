"""Add researchtrial: the trials of a hyperparameter study (milestone M7).

A new table only; no existing table changes. A study is a research run of kind
`study`, so it reuses the run and job tables. Each of its trials gets one row: its
number, parameters and their SHA-256, status (complete, failed, pruned, cancelled),
objective value, intermediate values, validation metrics, feasibility under the
result constraints, error, seed, wall and CPU time, and the job attempt that recorded
it. (run_id, number) is unique.

No foreign key, like `artifact` and `researchjob`: the service deletes an
experiment's trials with its runs.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "researchtrial",
        sa.Column("id", String(), nullable=False),
        sa.Column("run_id", String(), nullable=False),
        sa.Column("experiment_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("params", sa.JSON(), nullable=False),
        sa.Column("params_sha256", String(), nullable=False),
        sa.Column("status", String(), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("intermediate", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=True),
        sa.Column("feasible", sa.Boolean(), nullable=True),
        sa.Column("violations", sa.JSON(), nullable=False),
        sa.Column("error", String(), nullable=True),
        sa.Column("seed", sa.BigInteger(), nullable=True),
        sa.Column("wall_seconds", sa.Float(), nullable=True),
        sa.Column("cpu_seconds", sa.Float(), nullable=True),
        sa.Column("sandbox_cpu_seconds", sa.Float(), nullable=True),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "number", name="uq_researchtrial_run_number"),
    )
    op.create_index("ix_researchtrial_experiment_id", "researchtrial", ["experiment_id"])
    op.create_index("ix_researchtrial_params_sha256", "researchtrial", ["params_sha256"])


def downgrade() -> None:
    # Drops the trial records with their indexes. Study runs keep their results.
    op.drop_table("researchtrial")
