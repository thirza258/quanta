"""Add the model registry: model, modelversion and modelstageevent (milestone M8).

New tables only; no existing table changes.

- `model`: a name per owner that groups versions. (owner, name) is unique.
- `modelversion`: a version of a model with its training run (and study trial), dataset
  version, parameters, strategy schema, signature, code revision, environment, frozen
  validation report and its digest, artifact references, synthetic flag and lifecycle
  stage. (model_id, version) is unique, and so is (model_id, holds): `holds` is set only
  while the version holds a single-holder stage, so a model has at most one version in
  each.
- `modelstageevent`: the audit row of every stage change. (model_id, number) is unique.

No foreign key, like `artifact`, `researchjob` and `researchtrial`: the service checks
ownership, and refuses to delete an experiment whose runs back a version.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "model",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("description", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner", "name", name="uq_model_owner_name"),
    )
    op.create_index("ix_model_owner", "model", ["owner"])
    op.create_table(
        "modelversion",
        sa.Column("id", String(), nullable=False),
        sa.Column("model_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("stage", String(), nullable=False),
        sa.Column("holds", String(), nullable=True),
        sa.Column("note", String(), nullable=False),
        sa.Column("selection", String(), nullable=False),
        sa.Column("experiment_id", String(), nullable=False),
        sa.Column("run_id", String(), nullable=False),
        sa.Column("trial_id", String(), nullable=True),
        sa.Column("trial_number", sa.Integer(), nullable=True),
        sa.Column("dataset_version_id", String(), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("strategy_schema", sa.JSON(), nullable=False),
        sa.Column("signature", sa.JSON(), nullable=False),
        sa.Column("code_revision", sa.JSON(), nullable=False),
        sa.Column("environment", sa.JSON(), nullable=False),
        sa.Column("evaluation", sa.JSON(), nullable=False),
        sa.Column("evaluation_sha256", String(), nullable=False),
        sa.Column("artifacts", sa.JSON(), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_id", "version", name="uq_modelversion_model_version"),
        sa.UniqueConstraint("model_id", "holds", name="uq_modelversion_model_holds"),
    )
    op.create_index("ix_modelversion_owner", "modelversion", ["owner"])
    op.create_index("ix_modelversion_experiment_id", "modelversion", ["experiment_id"])
    op.create_index("ix_modelversion_run_id", "modelversion", ["run_id"])
    op.create_table(
        "modelstageevent",
        sa.Column("id", String(), nullable=False),
        sa.Column("model_id", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("version_id", String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("from_stage", String(), nullable=True),
        sa.Column("to_stage", String(), nullable=False),
        sa.Column("actor", String(), nullable=False),
        sa.Column("reason", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_id", "number", name="uq_modelstageevent_model_number"),
    )
    op.create_index("ix_modelstageevent_version_id", "modelstageevent", ["version_id"])


def downgrade() -> None:
    # Drops the registry with its audit trail. Experiments and runs are unchanged.
    op.drop_table("modelstageevent")
    op.drop_table("modelversion")
    op.drop_table("model")
