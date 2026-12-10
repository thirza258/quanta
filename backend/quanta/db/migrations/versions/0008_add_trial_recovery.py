"""Add the study recovery columns to researchtrial (labs M14).

Three nullable JSON columns on `researchtrial`; no other table changes.

- `objective_values`: a multi-objective study's value for each objective, in the order of
  its `objectives`. `value` keeps the first, so readers of single-objective studies are
  unchanged.
- `signals`: the selection-window signals the sandbox returned for the trial, bit-packed
  (`{"bars", "bits"}`). A study whose job is re-queued replays its stored trials from
  these instead of running them again, and its diagnostics (deflated Sharpe ratio,
  probability of backtest overfitting) need every trial's returns.
- `history`: the failed tries a retry followed, and the attempts that were interrupted
  while the trial ran.

Rows written before this revision have none of them. Such a trial is run again if its
study resumes; a finished study reads as before.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("objective_values", "signals", "history")


def upgrade() -> None:
    with op.batch_alter_table("researchtrial") as batch:
        for name in COLUMNS:
            batch.add_column(sa.Column(name, sa.JSON(), nullable=True))


def downgrade() -> None:
    # Drops the recovery data only: a stored study still reads, but cannot resume.
    with op.batch_alter_table("researchtrial") as batch:
        for name in reversed(COLUMNS):
            batch.drop_column(name)
