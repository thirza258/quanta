"""Add labjob: market simulations, risk reports and ingestion as queued jobs (labs item 9).

A new table only; no existing table changes. One row per queued piece of lab work:
its kind (simulation, risk_report, ingestion), the id its result gets (`subject_id`),
the request it runs (`payload`), its state (queued, running, cancelling, cancelled,
failed, completed), lease, attempts, deadline, progress, idempotency key and usage.

`active_slot` carries `<owner>|<kind>|<n>` while the job is active and is null
afterwards; its unique constraint holds the per-owner cap on active jobs of a kind
across processes. Research runs keep `researchjob`, unchanged, so a lab job never
takes a research run's admission slot.

No foreign key, like `artifact` and `researchjob`. Stored simulations, reports and
ingestion records made before this revision have no job; they load as before.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "labjob",
        sa.Column("id", String(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("subject_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("active_slot", String(), nullable=True),
        sa.Column("state", String(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("deadline_seconds", sa.Float(), nullable=False),
        sa.Column("deadline_at", sa.Float(), nullable=True),
        sa.Column("lease_until", sa.Float(), nullable=True),
        sa.Column("worker_id", String(), nullable=True),
        sa.Column("heartbeat_at", sa.Float(), nullable=True),
        sa.Column("idempotency_key", String(), nullable=True),
        sa.Column("request_sha256", String(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("progress", sa.JSON(), nullable=False),
        sa.Column("error", String(), nullable=True),
        sa.Column("refusal", sa.JSON(), nullable=True),
        sa.Column("usage", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.Column("started_at", String(), nullable=True),
        sa.Column("finished_at", String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_slot", name="uq_labjob_active_slot"),
        sa.UniqueConstraint("owner", "idempotency_key", name="uq_labjob_owner_idempotency_key"),
    )
    op.create_index("ix_labjob_subject_id", "labjob", ["subject_id"])
    op.create_index("ix_labjob_owner", "labjob", ["owner"])
    op.create_index("ix_labjob_kind_state_created_at", "labjob", ["kind", "state", "created_at"])


def downgrade() -> None:
    # Drops the job records with their indexes. Stored simulations, reports and
    # ingestion records stay; an ingestion left queued by a job can be resumed.
    op.drop_table("labjob")
