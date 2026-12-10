"""Add the risk lab tables (milestone M11).

New tables only; no existing table changes.

- `portfolio`: an owner's valued positions, cash, NAV and optional return history,
  with its `synthetic` flag and label, its source, and its links to a research run
  (`run_id`) or an M4 dataset version (`dataset_id`, `dataset_version_id`).
- `scenario`: a hypothetical stress scenario: shocks with explicit units, recorded
  liquidation constraints and dependencies, source, methodology and limitations.
- `riskreport`: one computation over a portfolio and an optional scenario: the full
  configuration, its SHA-256, the seed, results, methodology and input provenance.

No foreign keys, like `artifact`, `researchjob` and the data lab tables: every read
goes through `owner` in the service (services/risk.py).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "portfolio",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("base_currency", String(), nullable=False),
        sa.Column("nav", sa.Float(), nullable=False),
        sa.Column("cash", sa.Float(), nullable=False),
        sa.Column("positions", sa.JSON(), nullable=False),
        sa.Column("history", sa.JSON(), nullable=True),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("label", String(), nullable=False),
        sa.Column("source", String(), nullable=False),
        sa.Column("run_id", String(), nullable=True),
        sa.Column("dataset_id", String(), nullable=True),
        sa.Column("dataset_version_id", String(), nullable=True),
        sa.Column("sha256", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_portfolio_owner", "portfolio", ["owner"])

    op.create_table(
        "scenario",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("shocks", sa.JSON(), nullable=False),
        sa.Column("constraints", sa.JSON(), nullable=False),
        sa.Column("dependencies", sa.JSON(), nullable=False),
        sa.Column("source", String(), nullable=False),
        sa.Column("methodology", String(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("sha256", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scenario_owner", "scenario", ["owner"])

    op.create_table(
        "riskreport",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("portfolio_id", String(), nullable=False),
        sa.Column("scenario_id", String(), nullable=True),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("config_sha256", String(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("methodology", sa.JSON(), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_riskreport_owner", "riskreport", ["owner"])
    op.create_index("ix_riskreport_portfolio_id", "riskreport", ["portfolio_id"])


def downgrade() -> None:
    # Drops the three risk lab tables with their indexes, and every stored report.
    for table in ("riskreport", "scenario", "portfolio"):
        op.drop_table(table)
