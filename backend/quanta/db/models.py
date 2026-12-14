import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Column, Index, UniqueConstraint, event
from sqlalchemy import inspect as sa_inspect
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
    # Revision 0010: the `StrategyVersion` of the specification's code once that code is
    # registered (by a run, or by the 0010 backfill); null after an edit that no run has
    # registered yet.
    strategy_version_id: str | None = Field(default=None, index=True)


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
    # Revision 0010 (contracts/ids.py): the `StrategyVersion` the run froze (also in
    # `spec.strategy.id`), the digest of its canonical execution configuration (known
    # when queued) and the digest of the environment it recorded (null until it has).
    strategy_version_id: str | None = Field(default=None, index=True)
    execution_config_id: str | None = Field(default=None, index=True)
    environment_id: str | None = Field(default=None, index=True)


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


class LabJob(SQLModel, table=True):
    """How one market simulation, risk report or ingestion executes (labs item 9).

    A sibling of `researchjob`, which keeps research runs exactly as they were: its
    `active_owner` admits one active research run per owner, so a lab job there would
    block that owner's research. `kind` is simulation, risk_report or ingestion;
    `subject_id` is the id the result gets (assigned when the job is queued: a
    simulation, a risk report, or the ingestion record the job works on). `payload`
    is the request the worker runs, `progress` what it reported last.

    `active_slot` holds `<owner>|<kind>|<n>` while the job is queued, running or
    cancelling and is null once it ends. Its unique constraint is the per-owner cap on
    active jobs of a kind, held by the database across processes as
    `researchjob.active_owner` holds its cap. `error` is the failure's message;
    `refusal` the HTTP status and detail when the work refused the request as the
    synchronous path would have. Times compared with the clock are epoch seconds. No
    foreign key, like `artifact`.
    """

    __table_args__ = (
        UniqueConstraint("owner", "idempotency_key", name="uq_labjob_owner_idempotency_key"),
        UniqueConstraint("active_slot", name="uq_labjob_active_slot"),
        Index("ix_labjob_kind_state_created_at", "kind", "state", "created_at"),
    )
    id: str = Field(primary_key=True)
    kind: str
    subject_id: str = Field(index=True)
    owner: str = Field(index=True)
    active_slot: str | None = None
    state: str = "queued"
    attempts: int = 0
    max_attempts: int = 1
    deadline_seconds: float = 0.0
    deadline_at: float | None = None
    lease_until: float | None = None
    worker_id: str | None = None
    heartbeat_at: float | None = None
    idempotency_key: str | None = None
    request_sha256: str = ""
    payload: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    progress: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    error: str | None = None
    refusal: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    usage: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    finished_at: str | None = None


class ResearchTrial(SQLModel, table=True):
    """One trial of a hyperparameter study (labs M7).

    A study is a `ResearchRun` of kind `study`; `run_id` names it and `number` orders
    its trials (0-based, the order the optimizer proposed them). `status` is complete,
    failed, pruned or cancelled. `value` is the objective on the validation data,
    `intermediate` the values reported step by step (for pruning), `metrics` the
    headline metrics over the validation window, `feasible` and `violations` the result
    constraints. `params_sha256` identifies the configuration, for the model registry
    (M8) to link a model to the trial that chose it. `wall_seconds` and `cpu_seconds`
    measure the trial (its sandbox process included); `attempt` is the job attempt that
    recorded it. Self-contained like `researchjob`: no foreign key, so deleting runs
    deletes their trials explicitly (services.experiments.delete).

    Labs M14 (revision 0008): a trial is written `running` when it starts, so a worker
    that dies leaves a trace of the trials it was running. `objective_values` holds a
    multi-objective study's value per objective (`value` is the first), `signals` the
    bit-packed selection-window signals a resumed study replays the trial from, and
    `history` the failed tries a retry followed and the attempts that were interrupted.
    """

    __table_args__ = (UniqueConstraint("run_id", "number", name="uq_researchtrial_run_number"),)
    id: str = Field(primary_key=True)
    run_id: str
    experiment_id: str = Field(index=True)
    owner: str
    number: int
    attempt: int = 1
    params: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    params_sha256: str = Field(index=True)
    status: str
    value: float | None = None
    intermediate: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metrics: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    feasible: bool | None = None
    violations: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    error: str | None = None
    # Seeds go up to 2**32 - 1, beyond a 32-bit integer.
    seed: int | None = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    wall_seconds: float | None = None
    cpu_seconds: float | None = None
    sandbox_cpu_seconds: float | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    objective_values: list | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    signals: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    history: list | None = Field(default=None, sa_column=Column(JSON, nullable=True))


# ---------------------------------------------------------------- model registry (M8)
#
# Self-contained like `researchtrial`: no foreign key and no column on an existing table.
# The service (services/model_registry.py) checks `owner` before reading any row, and
# checks the owner and status of the training run when a version is registered. Rows are
# written once: a version changes only its `stage` and `holds` (each change audited by a
# `ModelStageEvent`), and a model only its description. The listeners below refuse any
# other update.


class ImmutableRow(RuntimeError):
    """A guarded row (registry, finished run, experiment edit) was changed outside its audited fields."""


class Model(SQLModel, table=True):
    """A registered model: a name, per owner, that groups numbered versions."""

    __table_args__ = (UniqueConstraint("owner", "name", name="uq_model_owner_name"),)
    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    name: str
    description: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ModelVersion(SQLModel, table=True):
    """One version of a model: a configuration of the experiment's built-in strategy with
    the completed run that trained it.

    `run_id` is the training run: an experiment run (`selection` is `selected` or `base`,
    the configuration taken from it) or a study, with `trial_id` and `trial_number` naming
    the trial (`selection` `trial`). `dataset_version_id` is the `DatasetVersion` it read.
    `evaluation` is the validation report frozen at registration, `evaluation_sha256` its
    digest. `stage` is the lifecycle stage. `holds` repeats it while the stage is one a
    single version may hold (staging, production_ready) and is null otherwise; its unique
    constraint keeps one holder per model, as `researchjob.active_owner` keeps one active
    run per owner (nulls are distinct).
    """

    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_modelversion_model_version"),
        UniqueConstraint("model_id", "holds", name="uq_modelversion_model_holds"),
    )
    id: str = Field(primary_key=True)
    model_id: str
    owner: str = Field(index=True)
    version: int
    stage: str
    holds: str | None = None
    note: str = ""
    selection: str
    experiment_id: str = Field(index=True)
    run_id: str = Field(index=True)
    trial_id: str | None = None
    trial_number: int | None = None
    dataset_version_id: str
    parameters: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    strategy_schema: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    signature: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    code_revision: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    environment: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    evaluation: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    evaluation_sha256: str
    artifacts: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    synthetic: bool
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ModelStageEvent(SQLModel, table=True):
    """The audit trail: one row per stage change of a version, never updated.

    `kind` is register, transition, demotion (moved out of a single-holder stage by
    another version's promotion or a rollback), rollback or restore (out of archived).
    `number` orders a model's events (1, 2, …); its unique constraint also refuses one of
    two concurrent changes to the same model. `actor` is the owner who made the change.
    """

    __table_args__ = (
        UniqueConstraint("model_id", "number", name="uq_modelstageevent_model_number"),
    )
    id: str = Field(primary_key=True)
    model_id: str
    number: int
    owner: str
    version_id: str = Field(index=True)
    version: int
    kind: str
    from_stage: str | None = None
    to_stage: str
    actor: str
    reason: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


_MUTABLE = {Model: {"description"}, ModelVersion: {"stage", "holds"}, ModelStageEvent: set()}


def _refuse_changes(mapper, connection, target) -> None:
    changed = {
        attr.key for attr in sa_inspect(target).attrs if attr.history.has_changes()
    } - _MUTABLE[type(target)]
    if changed:
        raise ImmutableRow(
            f"{type(target).__name__} rows are immutable; refused a change to "
            f"{', '.join(sorted(changed))}."
        )


for _table in _MUTABLE:
    event.listen(_table, "before_update", _refuse_changes)


# A run's outcome is final (PRD §14: experiment metadata stays immutable after
# completion). Once a run is completed, failed or interrupted, the ORM refuses any change
# to its row. Raw SQL is not stopped by this guard; migrations are the only such writers.
FINISHED_RUN = frozenset({"completed", "failed", "interrupted"})


def _refuse_finished_run_changes(mapper, connection, target) -> None:
    state = sa_inspect(target)
    history = state.attrs.status.history
    before = (history.deleted or history.unchanged or (target.status,))[0]
    if before not in FINISHED_RUN:
        return
    changed = sorted(attr.key for attr in state.attrs if attr.history.has_changes())
    if changed:
        raise ImmutableRow(
            f"Run {target.id} is {before} and immutable; refused a change to {', '.join(changed)}."
        )


event.listen(ResearchRun, "before_update", _refuse_finished_run_changes)


class ExperimentEdit(SQLModel, table=True):
    """One audited change to an experiment after its first result (revision 0012).

    Before an experiment has a completed run its title, specification and notebook are a
    draft. Afterwards every change to them is kept here, numbered per experiment, with
    the values before and after (a specification by its SHA-256 and strategy version),
    and the completed run current at the time. Rows are written once, never updated, and
    go with their experiment when it is deleted. No foreign key, like `experimentlink`."""

    __table_args__ = (
        UniqueConstraint("experiment_id", "number", name="uq_experimentedit_experiment_number"),
    )
    id: str = Field(primary_key=True)
    experiment_id: str = Field(index=True)
    owner: str = Field(index=True)
    number: int
    fields: list = Field(sa_column=Column(JSON, nullable=False))
    before: dict = Field(sa_column=Column(JSON, nullable=False))
    after: dict = Field(sa_column=Column(JSON, nullable=False))
    current_run_id: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


event.listen(ExperimentEdit, "before_update", _refuse_changes)
_MUTABLE[ExperimentEdit] = set()


class AuditEvent(SQLModel, table=True):
    """One write request to a lab API, as it was answered (revision 0013).

    Recorded by the request middleware (`core/audit.py`) for POST, PUT, PATCH and DELETE
    under the lab prefixes: who (the owner the route resolved, or none), what (the
    method, the route template and its path parameters, which name the resource) and
    the outcome (the status code). No body and no query string is kept. Rows are written
    once, never updated, and kept for `QUANTA_AUDIT_RETENTION_DAYS`."""

    __table_args__ = (Index("ix_auditevent_owner_created", "owner", "created_at"),)
    id: str = Field(primary_key=True)
    owner: str | None = None
    method: str
    route: str
    path: str
    resource: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    status_code: int
    duration_ms: int
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(), index=True
    )


event.listen(AuditEvent, "before_update", _refuse_changes)
_MUTABLE[AuditEvent] = set()


class Strategy(SQLModel, table=True):
    """A named strategy of one owner: the parent of its versions (revision 0010).

    Self-contained like the registry tables: no foreign key. Its versions name it by
    `strategy_id` and carry the same (owner, name). Written once, never updated."""

    __table_args__ = (UniqueConstraint("owner", "name", name="uq_strategy_owner_name"),)
    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    name: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class StrategyVersion(SQLModel, table=True):
    """Content-addressed strategy source, numbered per owner and strategy name.

    Revision 0010 adds `strategy_id` (its `Strategy`) and `signature` (what the source
    declares, read from its syntax tree: services/strategies.py). Never updated."""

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
    strategy_id: str | None = Field(default=None, index=True)
    signature: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))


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


class DatasetRestore(SQLModel, table=True):
    """The audit trail of dataset restores (revision 0010): one row per restore, never
    updated, kept when the restored version is deleted.

    A restore registers version `number` (`version_id`) of `dataset_id` with the content
    of version `from_number` (`from_version_id`), whose content digest is
    `content_sha256`. `actor` is who restored it; per-owner ownership makes it the owner.
    (dataset_id, number) is unique: a version is restored into once."""

    __table_args__ = (
        UniqueConstraint("dataset_id", "number", name="uq_datasetrestore_dataset_number"),
    )
    id: str = Field(primary_key=True)
    dataset_id: str
    owner: str = Field(index=True)
    actor: str
    number: int
    version_id: str
    from_number: int
    from_version_id: str
    content_sha256: str
    reason: str = ""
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
    cash_dividend (`amount` per share), delisting (`reason`, `proceeds`),
    symbol_change (`new_ticker`), rights_issue (`ratio` new shares per share at
    subscription `price`), spin_off (`ratio` shares of `other_security_id` per share), or
    merger and acquisition (recorded on the target: `cash` and `ratio` shares of the
    acquirer `other_security_id` per target share). It takes effect on `ex_date`.
    `version` is the number of the dataset version that added the row; None for a
    store's first version (every fixture row).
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
    price: float | None = None
    cash: float | None = None
    other_security_id: str | None = None
    version: int | None = None


class PitObservation(SQLModel, table=True):
    """One revision of a fact (security, field, period) with its four times.

    `version` is the number of the dataset version that added it; None for a store's
    first version."""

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
    version: int | None = None


class SectorClassification(SQLModel, table=True):
    """A security's sector in a scheme from `effective_from` (inclusive) to
    `effective_to` (exclusive, or open), as published at `published_at`.

    A reclassification is a new row; the interval it ends is closed by a revision with
    the same (security, scheme, effective_from) published later (domain/data/sectors.py).
    """

    __table_args__ = (
        Index("ix_sectorclassification_dataset_security", "dataset_id", "security_id"),
    )
    dataset_id: str = Field(primary_key=True)
    id: str = Field(primary_key=True)
    security_id: str
    scheme: str
    sector: str
    effective_from: str
    effective_to: str | None = None
    published_at: str
    ingested_at: str | None = None
    version: int | None = None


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


# ---------------------------------------------------------------- risk lab (M11)
#
# Self-contained like the data lab tables: no foreign key and no column on an existing
# table. The service checks `owner` before reading any row, and checks the owner of a
# linked research run or dataset when the link is made. Portfolios and scenarios are
# written once and never updated, so a report's inputs stay what its digests say.


class Portfolio(SQLModel, table=True):
    """A portfolio: valued positions, cash, NAV and an optional return history.

    `positions` holds each position's id, asset class, currency, quantity, price,
    fx_rate, market value, weight and sensitivities (domain/risk/portfolio.py).
    `history` holds per-period base-currency returns per position, or is null. `run_id`
    links a research run, and `dataset_id` / `dataset_version_id` an M4 dataset version,
    when the portfolio was made from one. `synthetic` and `label` say what the data is;
    `sha256` is the digest of the valued content a report reads.
    """

    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    name: str
    base_currency: str
    nav: float
    cash: float
    positions: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    history: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))
    synthetic: bool
    label: str
    source: str
    run_id: str | None = None
    dataset_id: str | None = None
    dataset_version_id: str | None = None
    sha256: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Scenario(SQLModel, table=True):
    """A stress scenario: shocks with explicit units, recorded constraints and dependencies.

    `kind` is `hypothetical`; a `historical` scenario is refused until validated
    historical data exists. `constraints` (liquidation) are recorded for M12.
    """

    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    name: str
    kind: str
    shocks: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    constraints: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    dependencies: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    source: str
    methodology: str
    limitations: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    sha256: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RiskReport(SQLModel, table=True):
    """One risk computation: which portfolio and scenario, under which configuration.

    `config` is the full configuration with defaults applied, the seed included;
    `config_sha256` its canonical digest. `provenance` pins the inputs by digest and
    records the code revision and library versions. Results are simulated or
    hypothetical, never actual performance.
    """

    id: str = Field(primary_key=True)
    owner: str = Field(index=True)
    portfolio_id: str = Field(index=True)
    scenario_id: str | None = None
    config: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    config_sha256: str
    seed: int
    results: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    methodology: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    provenance: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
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


# Strategies, their versions and the dataset restore audit trail are written once.
for _table in (Strategy, StrategyVersion, DatasetRestore):
    _MUTABLE[_table] = set()
    event.listen(_table, "before_update", _refuse_changes)
