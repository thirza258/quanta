"""Add experimentlink: lineage between experiments (milestone M2).

A new table only; no existing table changes. One row per link: `child_id` was made
from `parent_id`, by `relation` (`fork` so far). The primary key (child_id, relation)
gives a child at most one parent per relation; `parent_id` is indexed to list a
parent's children. Experiments created before this revision have no links.

No foreign key to researchexperiment, like `artifact` and `researchjob`: the service
deletes an experiment's links with it, and its children remain without a parent.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "experimentlink",
        sa.Column("child_id", String(), nullable=False),
        sa.Column("relation", String(), nullable=False),
        sa.Column("parent_id", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("child_id", "relation"),
    )
    op.create_index("ix_experimentlink_parent_id", "experimentlink", ["parent_id"])


def downgrade() -> None:
    # Drops the links with their index. The experiments stay, without parents.
    op.drop_table("experimentlink")
