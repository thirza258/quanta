import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, Index, UniqueConstraint
from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    email: str = Field(unique=True, index=True)
    name: str
    hashed_password: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AuthSession(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    expires_at: int


class Workspace(SQLModel, table=True):
    user_id: str = Field(foreign_key="user.id", primary_key=True)
    version: int = 0
    state: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Submission(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    lesson_id: str
    answer: int
    correct: bool
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ExamSubmission(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    exam_id: str = Field(index=True)
    result: dict = Field(sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Certificate(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "course_key"),)
    id: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    course_key: str
    record: dict = Field(sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TradingRun(SQLModel, table=True):
    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    version: int = 0
    state: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TradingDataset(SQLModel, table=True):
    id: str = Field(primary_key=True)
    bars: list = Field(sa_column=Column(JSON, nullable=False))


class ResearchExperiment(SQLModel, table=True):
    """A registered research question: hypothesis, specification and write-up."""

    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    number: int
    title: str
    hypothesis: str
    hypothesis_registered_at: str
    spec: dict = Field(sa_column=Column(JSON, nullable=False))
    notebook: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ExperimentLink(SQLModel, table=True):
    """Lineage between experiments: `child_id` was made from `parent_id`.

    `relation` says how; `fork` (a copy of the parent's specification) is the only one so
    far. A child has at most one parent per relation, hence the primary key. Self-contained
    like `artifact` and `researchjob`: no foreign key, so deleting an experiment deletes
    its links explicitly (services.experiments.delete), and its children remain.
    """

    child_id: str = Field(primary_key=True)
    relation: str = Field(primary_key=True)
    parent_id: str = Field(index=True)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ResearchRun(SQLModel, table=True):
    """One execution of an experiment's frozen specification, or a rerun of one.

    `kind` is `run`, `rerun` (the frozen specification on the current data) or
    `reproduce` (the same on the dataset version the original read, pinned in `spec`);
    a rerun and a reproduction name their original in `rerun_of`."""

    id: str = Field(primary_key=True)
    experiment_id: str = Field(foreign_key="researchexperiment.id", index=True)
    owner: str = Field(index=True)
    number: int
    kind: str = "run"
    rerun_of: str | None = None
    status: str = "queued"
    stage: str | None = None
    progress: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    spec: dict = Field(sa_column=Column(JSON, nullable=False))
    provenance: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    results: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    summary: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    reproduction: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    error: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    finished_at: str | None = None
    heartbeat_at: float = 0.0
    duration_ms: int | None = None


class ResearchJob(SQLModel, table=True):
    """How one research run executes: its state, lease, attempts, deadline and usage.

    One job per run. A worker claims a queued job atomically, holds it under a lease it
    renews, and writes the job's final state in the same transaction as the run's.
    `state` is queued, running, cancelling, cancelled, failed or completed.

    `active_owner` holds the owner while the job is queued, running or cancelling and is
    null once it ends. Its unique constraint is the one-active-run-per-owner admission
    rule, held by the database across processes (nulls are distinct). Times compared
    with the clock (`deadline_at`, `lease_until`, `heartbeat_at`) are epoch seconds.
    Self-contained like `artifact`: no foreign key, so deleting runs deletes their jobs
    explicitly (services.experiments.delete).
    """

    __table_args__ = (
        UniqueConstraint("owner", "idempotency_key", name="uq_researchjob_owner_idempotency_key"),
        UniqueConstraint("active_owner", name="uq_researchjob_active_owner"),
        Index("ix_researchjob_state_created_at", "state", "created_at"),
    )
    id: str = Field(primary_key=True)
    run_id: str = Field(unique=True, index=True)
    owner: str
    active_owner: str | None = None
    state: str = "queued"
    attempts: int = 0
    deadline_at: float | None = None
    lease_until: float | None = None
    worker_id: str | None = None
    heartbeat_at: float | None = None
    idempotency_key: str | None = None
    error: str | None = None
    usage: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    finished_at: str | None = None


class StrategyVersion(SQLModel, table=True):
    """Content-addressed strategy source, numbered per owner and strategy name."""

    __table_args__ = (
        UniqueConstraint("owner", "name", "sha256"),
        UniqueConstraint("owner", "name", "version"),
    )
    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    name: str
    version: int
    sha256: str
    code: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DatasetVersion(SQLModel, table=True):
    """Content-addressed dataset: a new version whenever the same dataset's content changes."""

    __table_args__ = (UniqueConstraint("key", "sha256"), UniqueConstraint("key", "version"))
    id: str = Field(primary_key=True)
    key: str = Field(index=True)
    version: int
    sha256: str
    kind: str
    meta: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    quality: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Artifact(SQLModel, table=True):
    """An output with its checksum and its producer: a run's results, an exported note.

    Self-contained on purpose: no foreign key and no column on an existing table, so
    create_all adds it to a database made before it, and a later migration baseline can
    take it as it is. `producer_kind` names what `producer_id` points at
    (`research_run`, `research_experiment`). `storage_ref` says where the bytes are kept,
    or is null when they are not kept and the digest is a receipt only.
    """

    __table_args__ = (
        UniqueConstraint(
            "producer_kind", "producer_id", "kind", "sha256", name="uq_artifact_producer_content"
        ),
    )
    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    kind: str
    sha256: str = Field(index=True)
    size: int
    media_type: str
    storage_ref: str | None = None
    producer_kind: str
    producer_id: str = Field(index=True)
    provenance: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ---------------------------------------------------------------- data lab (M4)
#
# Self-contained like `artifact`: no foreign key and no column on an existing table.
# Every row below `Dataset` carries its `dataset_id`; the service checks
# `Dataset.owner` before reading any of them. Times are ISO-8601 strings in UTC with an
# explicit offset, dates are `YYYY-MM-DD` (domain/data/timeline.py). Rows are written
# once, when a store is registered, and never updated: a store's raw bars live in a
# content-addressed Parquet file, and adjusted views are computed on read.


class Dataset(SQLModel, table=True):
    """A dataset with an owner: the parent of its versions and their lineage.

    `kind` is `security_store` (a point-in-time security store: master, tickers,
    corporate actions, observations, membership and raw bars) or `universe_snapshot`
    (an as-of universe materialized from a store). `synthetic` and `label` say what the
    data is; a synthetic dataset is never presented as historical.
    """

    __table_args__ = (UniqueConstraint("owner", "name", name="uq_dataset_owner_name"),)
    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    name: str
    kind: str
    synthetic: bool
    label: str
    source: str
    schema_version: int
    lineage: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DatasetVersionLink(SQLModel, table=True):
    """Version `number` of a dataset is the `DatasetVersion` `version_id`, with its lineage.

    `lineage` holds the source, original source ids, transformation steps, schema
    version, parent versions and code revision. `DatasetVersion` keeps its columns.
    """

    __table_args__ = (
        UniqueConstraint("dataset_id", "version_id", name="uq_datasetversionlink_dataset_version"),
    )
    dataset_id: str = Field(primary_key=True)
    number: int = Field(primary_key=True)
    version_id: str = Field(index=True)
    lineage: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Security(SQLModel, table=True):
    """The security master: an id that never changes, whatever its ticker."""

    dataset_id: str = Field(primary_key=True)
    id: str = Field(primary_key=True)
    name: str
    asset_class: str
    currency: str
    listed_on: str


class SymbolHistory(SQLModel, table=True):
    """A ticker valid from `valid_from` (inclusive) to `valid_to` (exclusive, or open)."""

    __table_args__ = (Index("ix_symbolhistory_dataset_ticker", "dataset_id", "ticker"),)
    dataset_id: str = Field(primary_key=True)
    security_id: str = Field(primary_key=True)
    valid_from: str = Field(primary_key=True)
    ticker: str
    valid_to: str | None = None
    published_at: str


class CorporateAction(SQLModel, table=True):
    """A raw corporate action as published; adjustments read it and never change it.

    `type` is split, reverse_split, stock_dividend (with `ratio`, new shares per old),
    cash_dividend (`amount` per share), delisting (`reason`, `proceeds`) or
    symbol_change (`new_ticker`). It takes effect on `ex_date`.
    """

    __table_args__ = (Index("ix_corporateaction_dataset_security", "dataset_id", "security_id"),)
    dataset_id: str = Field(primary_key=True)
    id: str = Field(primary_key=True)
    security_id: str
    type: str
    ex_date: str
    published_at: str
    ingested_at: str | None = None
    ratio: float | None = None
    amount: float | None = None
    new_ticker: str | None = None
    proceeds: float | None = None
    reason: str | None = None


class PitObservation(SQLModel, table=True):
    """One revision of a fact (security, field, period) with its four times."""

    __table_args__ = (
        Index("ix_pitobservation_dataset_security_field", "dataset_id", "security_id", "field"),
    )
    dataset_id: str = Field(primary_key=True)
    id: str = Field(primary_key=True)
    security_id: str
    field: str
    period: str
    value: float | None = None
    event_time: str
    published_at: str
    ingested_at: str | None = None
    effective_at: str | None = None


class UniverseMembership(SQLModel, table=True):
    """A security joins (`member`) or leaves a universe from `effective_at`."""

    __table_args__ = (Index("ix_universemembership_dataset_universe", "dataset_id", "universe"),)
    dataset_id: str = Field(primary_key=True)
    id: str = Field(primary_key=True)
    universe: str
    security_id: str
    member: bool
    effective_at: str
    published_at: str
    ingested_at: str | None = None


class DataQualityResult(SQLModel, table=True):
    """One stored run of the quality rules: what was checked, how, and what was found.

    `trigger` is `registration` (run when the store was registered) or `request`.
    """

    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    dataset_id: str = Field(index=True)
    version_id: str
    trigger: str
    status: str
    config: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    config_sha256: str
    results: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AnalyticsEvent(SQLModel, table=True):
    """CS-8 Analytics event persistence."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str | None = Field(default=None, index=True)
    session_id: str | None = Field(default=None, index=True)
    event_type: str = Field(index=True)
    course_id: str = Field(index=True)
    lesson_id: str | None = Field(default=None, index=True)
    metadata_json: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CapstoneSubmission(SQLModel, table=True):
    """Mandatory capstone project submission and automated grading record."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str | None = Field(default=None, index=True)
    course_id: str = Field(index=True)
    status: str = Field(default="passed")
    score: float = 100.0
    rubric_feedback: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    submission_data: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
