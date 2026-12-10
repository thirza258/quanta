"""Add researchjob: the execution record of a research run (milestone M3).

A new table only; no existing table changes. One row per run: its state (queued,
running, cancelling, cancelled, failed, completed), lease, attempts, deadline,
idempotency key and resource usage. `active_owner` carries the owner while the job is
active and is null afterwards; its unique constraint admits one active run per owner
across processes. Runs registered before this revision have no job: they keep the
heartbeat-based interrupted rule (services.experiments._settle).

No foreign key to researchrun, like `artifact`: the service deletes a run's job with it.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "researchjob",
        sa.Column("id", String(), nullable=False),
        sa.Column("run_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("active_owner", String(), nullable=True),
        sa.Column("state", String(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("deadline_at", sa.Float(), nullable=True),
        sa.Column("lease_until", sa.Float(), nullable=True),
        sa.Column("worker_id", String(), nullable=True),
        sa.Column("heartbeat_at", sa.Float(), nullable=True),
        sa.Column("idempotency_key", String(), nullable=True),
        sa.Column("error", String(), nullable=True),
        sa.Column("usage", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.Column("started_at", String(), nullable=True),
        sa.Column("finished_at", String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_owner", name="uq_researchjob_active_owner"),
        sa.UniqueConstraint(
            "owner", "idempotency_key", name="uq_researchjob_owner_idempotency_key"
        ),
    )
    op.create_index("ix_researchjob_run_id", "researchjob", ["run_id"], unique=True)
    op.create_index("ix_researchjob_state_created_at", "researchjob", ["state", "created_at"])


def downgrade() -> None:
    # Drops the job records with their indexes. Runs keep their own status.
    op.drop_table("researchjob")
