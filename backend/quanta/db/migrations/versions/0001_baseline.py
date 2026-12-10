"""Baseline: the schema SQLModel.metadata.create_all built before migrations.

Every table of backend/quanta/db/models.py as of M1, including `artifact`, with the
same columns, types, nullability, indexes and constraints. The unique constraints keep
the names create_all gave them: none, except `uq_artifact_producer_content`.

A database created by create_all before this revision is not rebuilt: start-up creates
the baseline tables it lacks and stamps it at this revision (see
quanta.db.migrations.upgrade and docs/DATABASE_MIGRATIONS.md).

Revision ID: 0001
Revises:
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

String = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "user",
        sa.Column("id", String(), nullable=False),
        sa.Column("email", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("hashed_password", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_email", "user", ["email"], unique=True)

    op.create_table(
        "authsession",
        sa.Column("id", String(), nullable=False),
        sa.Column("user_id", String(), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_authsession_user_id", "authsession", ["user_id"])

    op.create_table(
        "workspace",
        sa.Column("user_id", String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("updated_at", String(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "submission",
        sa.Column("id", String(), nullable=False),
        sa.Column("user_id", String(), nullable=False),
        sa.Column("lesson_id", String(), nullable=False),
        sa.Column("answer", sa.Integer(), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_submission_user_id", "submission", ["user_id"])

    op.create_table(
        "examsubmission",
        sa.Column("id", String(), nullable=False),
        sa.Column("user_id", String(), nullable=False),
        sa.Column("exam_id", String(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_examsubmission_exam_id", "examsubmission", ["exam_id"])
    op.create_index("ix_examsubmission_user_id", "examsubmission", ["user_id"])

    op.create_table(
        "certificate",
        sa.Column("id", String(), nullable=False),
        sa.Column("user_id", String(), nullable=False),
        sa.Column("course_key", String(), nullable=False),
        sa.Column("record", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "course_key"),
    )
    op.create_index("ix_certificate_user_id", "certificate", ["user_id"])

    op.create_table(
        "tradingrun",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tradingrun_owner", "tradingrun", ["owner"])

    op.create_table(
        "tradingdataset",
        sa.Column("id", String(), nullable=False),
        sa.Column("bars", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "researchexperiment",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", String(), nullable=False),
        sa.Column("hypothesis", String(), nullable=False),
        sa.Column("hypothesis_registered_at", String(), nullable=False),
        sa.Column("spec", sa.JSON(), nullable=False),
        sa.Column("notebook", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.Column("updated_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_researchexperiment_owner", "researchexperiment", ["owner"])

    op.create_table(
        "researchrun",
        sa.Column("id", String(), nullable=False),
        sa.Column("experiment_id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("rerun_of", String(), nullable=True),
        sa.Column("status", String(), nullable=False),
        sa.Column("stage", String(), nullable=True),
        sa.Column("progress", sa.JSON(), nullable=False),
        sa.Column("spec", sa.JSON(), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=True),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("reproduction", sa.JSON(), nullable=True),
        sa.Column("error", String(), nullable=True),
        sa.Column("created_at", String(), nullable=False),
        sa.Column("started_at", String(), nullable=True),
        sa.Column("finished_at", String(), nullable=True),
        sa.Column("heartbeat_at", sa.Float(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["experiment_id"], ["researchexperiment.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_researchrun_experiment_id", "researchrun", ["experiment_id"])
    op.create_index("ix_researchrun_owner", "researchrun", ["owner"])

    op.create_table(
        "strategyversion",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("name", String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("sha256", String(), nullable=False),
        sa.Column("code", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner", "name", "sha256"),
        sa.UniqueConstraint("owner", "name", "version"),
    )
    op.create_index("ix_strategyversion_owner", "strategyversion", ["owner"])

    op.create_table(
        "datasetversion",
        sa.Column("id", String(), nullable=False),
        sa.Column("key", String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("sha256", String(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("meta", sa.JSON(), nullable=False),
        sa.Column("quality", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", "sha256"),
        sa.UniqueConstraint("key", "version"),
    )
    op.create_index("ix_datasetversion_key", "datasetversion", ["key"])

    op.create_table(
        "artifact",
        sa.Column("id", String(), nullable=False),
        sa.Column("owner", String(), nullable=False),
        sa.Column("kind", String(), nullable=False),
        sa.Column("sha256", String(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("media_type", String(), nullable=False),
        sa.Column("storage_ref", String(), nullable=True),
        sa.Column("producer_kind", String(), nullable=False),
        sa.Column("producer_id", String(), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "producer_kind", "producer_id", "kind", "sha256", name="uq_artifact_producer_content"
        ),
    )
    op.create_index("ix_artifact_owner", "artifact", ["owner"])
    op.create_index("ix_artifact_producer_id", "artifact", ["producer_id"])
    op.create_index("ix_artifact_sha256", "artifact", ["sha256"])

    op.create_table(
        "analyticsevent",
        sa.Column("id", String(), nullable=False),
        sa.Column("user_id", String(), nullable=True),
        sa.Column("session_id", String(), nullable=True),
        sa.Column("event_type", String(), nullable=False),
        sa.Column("course_id", String(), nullable=False),
        sa.Column("lesson_id", String(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_analyticsevent_course_id", "analyticsevent", ["course_id"])
    op.create_index("ix_analyticsevent_event_type", "analyticsevent", ["event_type"])
    op.create_index("ix_analyticsevent_lesson_id", "analyticsevent", ["lesson_id"])
    op.create_index("ix_analyticsevent_session_id", "analyticsevent", ["session_id"])
    op.create_index("ix_analyticsevent_user_id", "analyticsevent", ["user_id"])

    op.create_table(
        "capstonesubmission",
        sa.Column("id", String(), nullable=False),
        sa.Column("user_id", String(), nullable=True),
        sa.Column("course_id", String(), nullable=False),
        sa.Column("status", String(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("rubric_feedback", sa.JSON(), nullable=False),
        sa.Column("submission_data", String(), nullable=False),
        sa.Column("created_at", String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_capstonesubmission_course_id", "capstonesubmission", ["course_id"])
    op.create_index("ix_capstonesubmission_user_id", "capstonesubmission", ["user_id"])


def downgrade() -> None:
    # Destroys every table and its rows. See the downgrade policy in
    # docs/DATABASE_MIGRATIONS.md: production rolls back by restoring a backup.
    # Dropping a table drops its indexes; tables that reference others go first.
    for table in (
        "capstonesubmission",
        "analyticsevent",
        "artifact",
        "datasetversion",
        "strategyversion",
        "researchrun",
        "researchexperiment",
        "tradingdataset",
        "tradingrun",
        "certificate",
        "examsubmission",
        "submission",
        "workspace",
        "authsession",
        "user",
    ):
        op.drop_table(table)
