"""Add auditevent: a general audit log of lab write requests (PRD §12.1).

A new table only; no existing table changes. Each row is one POST, PUT, PATCH or DELETE
under a lab prefix, as answered: owner, method, route template, path, path parameters,
status code and duration. Requests made before this revision have no record.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "auditevent",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=True),
        sa.Column("method", String(), nullable=False),
        sa.Column("route", String(), nullable=False),
        sa.Column("path", String(), nullable=False),
        sa.Column("resource", sa.JSON(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auditevent_owner_created", "auditevent", ["owner", "created_at"])
    op.create_index("ix_auditevent_created_at", "auditevent", ["created_at"])


def downgrade() -> None:
    # Drops the audit log. Nothing else depends on it.
    op.drop_table("auditevent")
