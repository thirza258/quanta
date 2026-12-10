"""Add sector classifications and the terms of rights issues, spin-offs and deals.

- `sectorclassification`: a security's sector in a scheme over an effective date range,
  with its publication and ingestion times, point in time (domain/data/sectors.py).
- `corporateaction` gains `price` (a rights issue's subscription price), `cash` (cash
  per target share in a merger or acquisition), `other_security_id` (the spun-off
  security or the acquirer) and `version`.
- `pitobservation` gains `version`.

`version` is the number of the dataset version that added a row: an ingested actions
or statements file adds rows to a store as a new version, and reads of an earlier
version ignore them. Existing rows keep NULL, which means the store's first version.

No foreign key, like the other data lab tables: every read goes through
`dataset.owner` in the service.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "sectorclassification",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("id", String(), nullable=False),
        sa.Column("security_id", String(), nullable=False),
        sa.Column("scheme", String(), nullable=False),
        sa.Column("sector", String(), nullable=False),
        sa.Column("effective_from", String(), nullable=False),
        sa.Column("effective_to", String(), nullable=True),
        sa.Column("published_at", String(), nullable=False),
        sa.Column("ingested_at", String(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("dataset_id", "id"),
    )
    op.create_index(
        "ix_sectorclassification_dataset_security",
        "sectorclassification",
        ["dataset_id", "security_id"],
    )
    with op.batch_alter_table("corporateaction") as batch:
        batch.add_column(sa.Column("price", sa.Float(), nullable=True))
        batch.add_column(sa.Column("cash", sa.Float(), nullable=True))
        batch.add_column(sa.Column("other_security_id", String(), nullable=True))
        batch.add_column(sa.Column("version", sa.Integer(), nullable=True))
    with op.batch_alter_table("pitobservation") as batch:
        batch.add_column(sa.Column("version", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("pitobservation") as batch:
        batch.drop_column("version")
    with op.batch_alter_table("corporateaction") as batch:
        batch.drop_column("version")
        batch.drop_column("other_security_id")
        batch.drop_column("cash")
        batch.drop_column("price")
    op.drop_index("ix_sectorclassification_dataset_security", table_name="sectorclassification")
    op.drop_table("sectorclassification")
