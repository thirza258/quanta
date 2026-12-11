"""A streaming pipeline as configuration: a validated JSON DAG of one source, stages and
sinks (docs/DATA_LAB.md, "Streaming pipelines").

A specification is `{"tick_ms", "nodes": [...], "edges": [...]}`. Each node has an `id`
and a `type`; an edge joins `source` to `target`, from the `out` port or, for a
watermark stage, from its `late` side output. `validate` returns every problem as
`{"path", "message"}` without raising; `parse` returns the checked `PipelineSpec` or
raises `SpecError` with the same list.

Graph rules: node ids are unique; there is exactly one source and at least one sink; a
source has no input and a sink no output; every other node has exactly one input (no
merges) and at least one output; every node is reachable from the source; there is no
cycle. Stages that read event times (deduplication, watermarks) and the dataset and
simulator sinks need a `normalize_time` stage upstream; those sinks also need
`validate_schema` upstream, so they only ever see well-formed events.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from quanta.domain.data.streaming import events as ev

MAX_NODES = 20
MAX_EDGES = 40
MAX_INLINE_EVENTS = 1_000
MAX_QUEUE = 100_000
DAY_MS = 86_400_000
SOURCES = ("simulated", "replay", "inline")
STAGES = ("validate_schema", "normalize_time", "dedup", "watermark", "inject_faults")
SINKS = ("preview_sink", "dataset_sink", "simulator_sink")
TYPES = (*SOURCES, *STAGES, *SINKS)
NodeId = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")]
Kind = Literal["trade", "quote", "bar"]


class SpecError(ValueError):
    """A specification that cannot run, with every problem found."""

    def __init__(self, errors: list[dict]):
        super().__init__("; ".join(e["message"] for e in errors))
        self.errors = errors


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QueueSpec(_Model):
    """The bounded queue in front of a stage or sink, and what happens when it is full:
    `block` holds the producer back (nothing is lost, lag grows), `shed_newest` drops the
    arriving event, `shed_oldest` drops the oldest queued one."""

    capacity: int = Field(1_000, ge=1, le=MAX_QUEUE)
    policy: Literal["block", "shed_newest", "shed_oldest"] = "block"


class RetrySpec(_Model):
    """Bounded attempts with exponential backoff, on the run's virtual clock."""

    max_attempts: int = Field(3, ge=1, le=10)
    initial_backoff_ms: int = Field(100, ge=0, le=60_000)
    multiplier: float = Field(2.0, ge=1.0, le=10.0, allow_inf_nan=False)
    max_backoff_ms: int = Field(5_000, ge=0, le=600_000)


class _Node(_Model):
    id: NodeId
    label: str | None = Field(None, max_length=60)


# ---------------------------------------------------------------- sources


class Faults(_Model):
    """Seeded faults a simulated source injects, as shares of the events it generates."""

    duplicate_rate: float = Field(0.0, ge=0, le=0.5, allow_inf_nan=False)
    conflict_rate: float = Field(0.0, ge=0, le=0.5, allow_inf_nan=False)
    malformed_rate: float = Field(0.0, ge=0, le=0.5, allow_inf_nan=False)
    naive_time_rate: float = Field(0.0, ge=0, le=0.5, allow_inf_nan=False)
    late_rate: float = Field(0.0, ge=0, le=0.5, allow_inf_nan=False)
    late_delay_ms: int = Field(10_000, ge=0, le=DAY_MS)


class SimulatedSource(_Node):
    """Seeded synthetic trades, quotes and bars: a random walk per symbol, delivered with
    network latency and jitter (so out of order), and the configured faults."""

    type: Literal["simulated"]
    seed: int = Field(7, ge=0, le=2**63 - 1)
    symbols: list[Annotated[str, Field(pattern=ev.SYMBOL.pattern)]] = Field(
        default_factory=lambda: ["SIM.A"], min_length=1, max_length=5
    )
    start: str = Field("2024-01-02T14:30:00+00:00", max_length=40)
    duration_s: int = Field(120, ge=1, le=4 * 3600)
    trade_rate_per_s: float = Field(4.0, ge=0, le=50, allow_inf_nan=False)
    quote_rate_per_s: float = Field(2.0, ge=0, le=50, allow_inf_nan=False)
    bar_interval_s: int | None = Field(30, ge=1, le=3600)
    kinds: list[Kind] = Field(default_factory=lambda: ["trade", "quote", "bar"], min_length=1)
    price: float = Field(100.0, gt=0, le=1_000_000, allow_inf_nan=False)
    volatility_bps: float = Field(2.0, ge=0, le=1_000, allow_inf_nan=False)  # per sqrt(second)
    spread_bps: float = Field(5.0, gt=0, le=1_000, allow_inf_nan=False)
    latency_ms: int = Field(50, ge=0, le=60_000)
    jitter_ms: int = Field(200, ge=0, le=60_000)
    mixed_time_formats: bool = True
    faults: Faults = Field(default_factory=Faults)

    @field_validator("start")
    @classmethod
    def _aware(cls, value: str) -> str:
        try:
            ev.parse_aware(value)
        except ValueError as error:
            raise ValueError(str(error)) from None
        return value


class ReplaySource(_Node):
    """A stored dataset version's bars, in event-time order. `speed` maps event time to
    the run's virtual time (86 400: a day a second); null replays everything at once."""

    type: Literal["replay"]
    dataset_id: str = Field(max_length=80)
    version: int | None = Field(None, ge=1)
    securities: list[Annotated[str, Field(pattern=ev.SYMBOL.pattern)]] | None = Field(
        None, max_length=50
    )
    speed: float | None = Field(None, ge=0.001, le=1e12, allow_inf_nan=False)

    @field_validator("dataset_id")
    @classmethod
    def _chosen(cls, value: str) -> str:
        if not value:
            raise ValueError("choose a dataset to replay")
        return value


class InlineEvent(_Model):
    arrival_ms: int = Field(ge=0, le=DAY_MS)
    record: dict[str, Any]


class InlineSource(_Node):
    """Hand-written events, each with the virtual time it arrives at."""

    type: Literal["inline"]
    events: list[InlineEvent] = Field(min_length=1, max_length=MAX_INLINE_EVENTS)


# ---------------------------------------------------------------- stages and sinks


class _Stage(_Node):
    queue: QueueSpec = Field(default_factory=QueueSpec)
    rate_per_s: int | None = Field(None, ge=1, le=1_000_000)  # null: unlimited
    retry: RetrySpec | None = None


class ValidateSchema(_Stage):
    type: Literal["validate_schema"]
    schema_name: Literal["market_events_v1"] = "market_events_v1"
    kinds: list[Kind] = Field(default_factory=lambda: ["trade", "quote", "bar"], min_length=1)


class NormalizeTime(_Stage):
    type: Literal["normalize_time"]
    timezone: str | None = Field(None, max_length=64)

    @field_validator("timezone")
    @classmethod
    def _zone(cls, value: str | None) -> str | None:
        return ev.check_zone(value)


class Dedup(_Stage):
    type: Literal["dedup"]
    key: Literal["id", "content"] = "id"
    window_ms: int = Field(60_000, ge=0, le=400 * DAY_MS)


class Watermark(_Stage):
    type: Literal["watermark"]
    max_out_of_orderness_ms: int = Field(1_000, ge=0, le=DAY_MS)
    allowed_lateness_ms: int = Field(0, ge=0, le=7 * DAY_MS)


class InjectFaults(_Stage):
    """Seeded failures, to exercise retries: each attempt fails transiently with
    `transient_rate`; an event fails for good with `permanent_rate`."""

    type: Literal["inject_faults"]
    seed: int = Field(0, ge=0, le=2**63 - 1)
    transient_rate: float = Field(0.2, ge=0, le=1, allow_inf_nan=False)
    permanent_rate: float = Field(0.0, ge=0, le=1, allow_inf_nan=False)


class PreviewSink(_Stage):
    type: Literal["preview_sink"]
    keep: int = Field(50, ge=1, le=200)


class DatasetSink(_Stage):
    """Bar events rolled up to daily bars, registered as a new version of a
    user-supplied store named `dataset_name` (created on the first run)."""

    type: Literal["dataset_sink"]
    dataset_name: str = Field(min_length=1, max_length=120)


class SimulatorSink(_Stage):
    """One symbol's trades and quotes (bars as prints at their close) as background flow
    of an external participant in a market simulation."""

    type: Literal["simulator_sink"]
    symbol: str | None = Field(None, pattern=ev.SYMBOL.pattern)
    seed: int = Field(0, ge=0, le=2**63 - 1)
    continuous_s: int = Field(600, ge=10, le=4 * 3600)
    time_compression: int = Field(1, ge=1, le=1_000_000)  # stream ms per session ms


Node = Annotated[
    SimulatedSource
    | ReplaySource
    | InlineSource
    | ValidateSchema
    | NormalizeTime
    | Dedup
    | Watermark
    | InjectFaults
    | PreviewSink
    | DatasetSink
    | SimulatorSink,
    Field(discriminator="type"),
]


class Edge(_Model):
    source: NodeId
    target: NodeId
    port: Literal["out", "late"] = "out"


class PipelineSpec(_Model):
    tick_ms: int = Field(100, ge=1, le=60_000)
    nodes: list[Node] = Field(min_length=1, max_length=MAX_NODES)
    edges: list[Edge] = Field(default_factory=list, max_length=MAX_EDGES)

    def node(self, node_id: str):
        return next(n for n in self.nodes if n.id == node_id)

    @property
    def source(self):
        return next(n for n in self.nodes if n.type in SOURCES)

    def outgoing(self, node_id: str) -> list[Edge]:
        return [e for e in self.edges if e.source == node_id]

    def order(self) -> list[str]:
        """Node ids in topological order, the source first (Kahn; ties in list order)."""
        return topological([n.id for n in self.nodes], [(e.source, e.target) for e in self.edges])


def topological(ids: list[str], edges: list[tuple[str, str]]) -> list[str]:
    """Kahn's algorithm; the nodes on a cycle are left out of the order."""
    position = {node: i for i, node in enumerate(ids)}
    indegree = {node: 0 for node in ids}
    after = defaultdict(list)
    for a, b in edges:
        if a in indegree and b in indegree:
            after[a].append(b)
            indegree[b] += 1
    ready = deque(sorted((n for n in ids if indegree[n] == 0), key=position.get))
    order = []
    while ready:
        node = ready.popleft()
        order.append(node)
        for nxt in sorted(after[node], key=position.get):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
    return order


# ---------------------------------------------------------------- validation


def _pydantic_errors(error: ValidationError) -> list[dict]:
    out = []
    for item in error.errors():
        path = ".".join(str(p) for p in item["loc"])
        message = item["msg"]
        if item["type"] == "union_tag_invalid":
            found = (item.get("ctx") or {}).get("tag")
            message = f"Unknown node type {found!r}. Known types: {', '.join(TYPES)}."
        out.append({"path": path, "message": f"{path}: {message}" if path else message})
    return out


def _graph_errors(spec: PipelineSpec) -> list[dict]:
    errors: list[dict] = []

    def fail(path: str, message: str) -> None:
        errors.append({"path": path, "message": message})

    ids = [n.id for n in spec.nodes]
    kinds = {n.id: n.type for n in spec.nodes}
    for node_id in sorted({i for i in ids if ids.count(i) > 1}):
        fail("nodes", f"Node ids must be unique: {node_id!r} is used more than once.")
    sources = [n for n in spec.nodes if n.type in SOURCES]
    if len(sources) != 1:
        fail("nodes", f"A pipeline has exactly one source; this one has {len(sources)}.")
    if not any(n.type in SINKS for n in spec.nodes):
        fail("nodes", "A pipeline needs at least one sink.")
    inputs = defaultdict(list)
    seen = set()
    for i, edge in enumerate(spec.edges):
        path = f"edges.{i}"
        for end in (edge.source, edge.target):
            if end not in kinds:
                fail(path, f"Edge {edge.source} → {edge.target} names an unknown node {end!r}.")
        if edge.source not in kinds or edge.target not in kinds:
            continue
        if edge.source == edge.target:
            fail(path, f"Node {edge.source!r} cannot feed itself (a cycle).")
        if (edge.source, edge.target, edge.port) in seen:
            fail(path, f"Edge {edge.source} → {edge.target} is listed twice.")
        seen.add((edge.source, edge.target, edge.port))
        if kinds[edge.source] in SINKS:
            fail(path, f"A sink has no outgoing edge: {edge.source} → {edge.target}.")
        if kinds[edge.target] in SOURCES:
            fail(path, f"A source takes no input: {edge.source} → {edge.target}.")
        if edge.port == "late" and kinds[edge.source] != "watermark":
            fail(path, f"Only a watermark stage has a late port, not {edge.source!r}.")
        inputs[edge.target].append(edge.source)
    for node in spec.nodes:
        if node.type in SOURCES:
            continue
        count = len(inputs[node.id])
        if count > 1:
            fail(
                f"nodes.{ids.index(node.id)}",
                f"Node {node.id!r} has {count} inputs; a node takes one input (no merges).",
            )
        if node.type not in SINKS and not spec.outgoing(node.id):
            fail(f"nodes.{ids.index(node.id)}", f"Stage {node.id!r} has no output: connect it.")
    if len(sources) == 1 and not spec.outgoing(sources[0].id):
        fail("edges", f"The source {sources[0].id!r} feeds nothing.")
    unique = list(dict.fromkeys(ids))
    order = topological(unique, [(e.source, e.target) for e in spec.edges])
    if len(order) < len(unique):
        stuck = [n for n in unique if n not in order]
        fail("edges", f"The graph has a cycle through {', '.join(stuck)}.")
    elif len(sources) == 1:
        reach, todo = {sources[0].id}, [sources[0].id]
        while todo:
            for edge in spec.outgoing(todo.pop()):
                if edge.target not in reach:
                    reach.add(edge.target)
                    todo.append(edge.target)
        for node_id in unique:
            if node_id not in reach:
                fail("nodes", f"Node {node_id!r} is not reachable from the source.")
        _needs(spec, inputs, fail)
    return errors


def _needs(spec: PipelineSpec, inputs: dict, fail) -> None:
    """Stages that read event times need a normaliser upstream; the dataset and simulator
    sinks also need schema validation, and a source that can emit what they take."""

    def upstream(node_id: str) -> set[str]:
        found, todo = set(), list(inputs[node_id])
        while todo:
            node = todo.pop()
            if node not in found:
                found.add(node)
                todo.extend(inputs[node])
        return {spec.node(n).type for n in found}

    source = spec.source
    emits = set(getattr(source, "kinds", None) or ())
    if source.type in ("replay",):
        emits = {"bar"}
    elif source.type == "inline":
        emits = {"trade", "quote", "bar"}
    for i, node in enumerate(spec.nodes):
        path = f"nodes.{i}"
        before = upstream(node.id)
        if node.type in ("dedup", "watermark", "dataset_sink", "simulator_sink"):
            if "normalize_time" not in before:
                fail(
                    path, f"{node.type} {node.id!r} reads event times: add normalize_time upstream."
                )
        if node.type in ("dataset_sink", "simulator_sink") and "validate_schema" not in before:
            fail(path, f"{node.type} {node.id!r} needs validate_schema upstream.")
        if node.type == "dataset_sink" and "bar" not in emits:
            fail(path, f"The dataset sink {node.id!r} stores bars, and the source emits none.")
        if node.type == "simulator_sink" and not emits:
            fail(path, f"The simulator sink {node.id!r} has nothing to replay.")
    if sum(1 for n in spec.nodes if n.type == "simulator_sink") > 1:
        fail("nodes", "A pipeline has at most one simulator sink.")


def validate(raw: Any) -> list[dict]:
    """Every problem with a specification, as `{"path", "message"}`; [] when it can run."""
    if not isinstance(raw, dict):
        return [{"path": "", "message": "A pipeline specification is a JSON object."}]
    try:
        spec = PipelineSpec.model_validate(raw)
    except ValidationError as error:
        return _pydantic_errors(error)
    return _graph_errors(spec)


def parse(raw: Any) -> PipelineSpec:
    errors = validate(raw)
    if errors:
        raise SpecError(errors)
    return PipelineSpec.model_validate(raw)


# ---------------------------------------------------------------- templates


def _linear(nodes: list[dict], tick_ms: int = 100) -> dict:
    return {
        "tick_ms": tick_ms,
        "nodes": nodes,
        "edges": [{"source": a["id"], "target": b["id"]} for a, b in zip(nodes, nodes[1:])],
    }


_CLEAN = [
    {"id": "schema", "type": "validate_schema"},
    {"id": "time", "type": "normalize_time"},
    {"id": "dedup", "type": "dedup", "key": "id", "window_ms": 60_000},
    {
        "id": "order",
        "type": "watermark",
        "max_out_of_orderness_ms": 500,
        "allowed_lateness_ms": 2_000,
    },
]

TEMPLATES = {
    "simulated_faults": {
        "label": "Simulated stream with faults",
        "description": "Seeded trades, quotes and bars with duplicates, malformed events, "
        "naive times and late arrivals, cleaned up and previewed.",
        "needs_dataset": False,
        "spec": _linear(
            [
                {
                    "id": "source",
                    "type": "simulated",
                    "seed": 7,
                    "duration_s": 120,
                    "faults": {
                        "duplicate_rate": 0.03,
                        "conflict_rate": 0.01,
                        "malformed_rate": 0.03,
                        "naive_time_rate": 0.02,
                        "late_rate": 0.02,
                        "late_delay_ms": 8_000,
                    },
                },
                *_CLEAN,
                {"id": "preview", "type": "preview_sink", "keep": 50},
            ]
        ),
    },
    "replay_to_dataset": {
        "label": "Replay a dataset into a new version",
        "description": "A stored version's bars, replayed in event-time order, validated "
        "and written to a new user-supplied dataset with lineage to the source.",
        "needs_dataset": True,
        "spec": _linear(
            [
                {"id": "source", "type": "replay", "dataset_id": ""},
                {"id": "schema", "type": "validate_schema", "kinds": ["bar"]},
                {"id": "time", "type": "normalize_time"},
                {"id": "dedup", "type": "dedup", "key": "id", "window_ms": 7 * DAY_MS},
                {"id": "dataset", "type": "dataset_sink", "dataset_name": "Replayed bars"},
            ]
        ),
    },
    "simulated_to_simulator": {
        "label": "Simulated stream into the market simulator",
        "description": "Seeded trades and quotes replayed as an external participant's "
        "background flow in a market simulation.",
        "needs_dataset": False,
        "spec": _linear(
            [
                {
                    "id": "source",
                    "type": "simulated",
                    "seed": 7,
                    "duration_s": 300,
                    "kinds": ["trade", "quote"],
                    "trade_rate_per_s": 1.0,
                    "quote_rate_per_s": 0.5,
                },
                *_CLEAN,
                {"id": "market", "type": "simulator_sink", "continuous_s": 600},
            ]
        ),
    },
}
