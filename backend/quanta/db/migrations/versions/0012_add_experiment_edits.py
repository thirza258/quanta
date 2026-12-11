"""Add experimentedit: audited changes to an experiment after its first result (item 13).

A new table only; no existing table changes. Each row is one change to an experiment's
title, specification or notebook made after it had a completed run, with the values
before and after and the run current then. Experiments edited before this revision have
no recorded edits; their earlier history is unknown.

The guard that refuses changes to a finished run (`db/models.py`) is ORM code and needs
no schema change.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "experimentedit",
        sa.Column("id", String(), nullable=False),
        sa.Column("experiment_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("before", sa.JSON(), nullable=False),
        sa.Column("after", sa.JSON(), nullable=False),
        sa.Column("current_run_id", String(), nullable=True),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("experiment_id", "number", name="uq_experimentedit_experiment_number"),
    )
    op.create_index("ix_experimentedit_experiment_id", "experimentedit", ["experiment_id"])
    op.create_index("ix_experimentedit_owner", "experimentedit", ["owner"])


def downgrade() -> None:
    # Drops the edit history. Experiments and runs are unchanged.
    op.drop_table("experimentedit")
