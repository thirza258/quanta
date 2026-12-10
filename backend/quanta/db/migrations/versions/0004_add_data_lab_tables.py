"""Add the data lab tables (milestone M4).

New tables only; no existing table changes, and `datasetversion` keeps its columns.

- `dataset`: a dataset with an owner (`security_store` or `universe_snapshot`), its
  synthetic flag and label, source, schema version and lineage. Unique on
  (owner, name), which makes loading a fixture or a snapshot idempotent.
- `datasetversionlink`: version `number` of a dataset is a `datasetversion` row, with
  the version's lineage (steps, parents, code revision).
- `security`, `symbolhistory`, `corporateaction`, `pitobservation`,
  `universemembership`: a security store's reference rows, written once at
  registration. Each row carries its `dataset_id`; the primary keys start with it.
- `dataqualityresult`: stored runs of the quality rules.

No foreign keys, like `artifact`, `researchjob` and `experimentlink`: every read goes
through `dataset.owner` in the service. A store's raw bars are not in the database:
they are one Parquet file in the content-addressed dataset store.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "dataset",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("label", String(), nullable=False),
        sa.Column("source", String(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("lineage", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner", "name", name="uq_dataset_owner_name"),
    )
    op.create_index("ix_dataset_owner", "dataset", ["owner"])

    op.create_table(
        "datasetversionlink",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("version_id", String(), nullable=False),
        sa.Column("lineage", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("dataset_id", "number"),
        sa.UniqueConstraint(
            "dataset_id", "version_id", name="uq_datasetversionlink_dataset_version"
        ),
    )
    op.create_index("ix_datasetversionlink_version_id", "datasetversionlink", ["version_id"])

    op.create_table(
        "security",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("id", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("asset_class", String(), nullable=False),
        sa.Column("currency", String(), nullable=False),
        sa.Column("listed_on", String(), nullable=False),
        sa.PrimaryKeyConstraint("dataset_id", "id"),
    )

    op.create_table(
        "symbolhistory",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("security_id", String(), nullable=False),
        sa.Column("valid_from", String(), nullable=False),
        sa.Column("ticker", String(), nullable=False),
        sa.Column("valid_to", String(), nullable=True),
        sa.Column("published_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("dataset_id", "security_id", "valid_from"),
    )
    op.create_index("ix_symbolhistory_dataset_ticker", "symbolhistory", ["dataset_id", "ticker"])

    op.create_table(
        "corporateaction",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("id", String(), nullable=False),
        sa.Column("security_id", String(), nullable=False),
        sa.Column("type", String(), nullable=False),
        sa.Column("ex_date", String(), nullable=False),
        sa.Column("published_at", String(), nullable=False),
        sa.Column("ingested_at", String(), nullable=True),
        sa.Column("ratio", sa.Float(), nullable=True),
        sa.Column("amount", sa.Float(), nullable=True),
        sa.Column("new_ticker", String(), nullable=True),
        sa.Column("proceeds", sa.Float(), nullable=True),
        sa.Column("reason", String(), nullable=True),
        sa.PrimaryKeyConstraint("dataset_id", "id"),
    )
    op.create_index(
        "ix_corporateaction_dataset_security", "corporateaction", ["dataset_id", "security_id"]
    )

    op.create_table(
        "pitobservation",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("id", String(), nullable=False),
        sa.Column("security_id", String(), nullable=False),
        sa.Column("field", String(), nullable=False),
        sa.Column("period", String(), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("event_time", String(), nullable=False),
        sa.Column("published_at", String(), nullable=False),
        sa.Column("ingested_at", String(), nullable=True),
        sa.Column("effective_at", String(), nullable=True),
        sa.PrimaryKeyConstraint("dataset_id", "id"),
    )
    op.create_index(
        "ix_pitobservation_dataset_security_field",
        "pitobservation",
        ["dataset_id", "security_id", "field"],
    )

    op.create_table(
        "universemembership",
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("id", String(), nullable=False),
        sa.Column("universe", String(), nullable=False),
        sa.Column("security_id", String(), nullable=False),
        sa.Column("member", sa.Boolean(), nullable=False),
        sa.Column("effective_at", String(), nullable=False),
        sa.Column("published_at", String(), nullable=False),
        sa.Column("ingested_at", String(), nullable=True),
        sa.PrimaryKeyConstraint("dataset_id", "id"),
    )
    op.create_index(
        "ix_universemembership_dataset_universe", "universemembership", ["dataset_id", "universe"]
    )

    op.create_table(
        "dataqualityresult",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("dataset_id", String(), nullable=False),
        sa.Column("version_id", String(), nullable=False),
        sa.Column("trigger", String(), nullable=False),
        sa.Column("status", String(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("config_sha256", String(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dataqualityresult_owner", "dataqualityresult", ["owner"])
    op.create_index("ix_dataqualityresult_dataset_id", "dataqualityresult", ["dataset_id"])


def downgrade() -> None:
    # Drops every data lab table with its indexes. The datasets' version rows in
    # datasetversion and their bytes in the dataset store remain.
    for table in (
        "dataqualityresult",
        "universemembership",
        "pitobservation",
        "corporateaction",
        "symbolhistory",
        "security",
        "datasetversionlink",
        "dataset",
    ):
        op.drop_table(table)
