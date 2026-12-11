"""Running a pipeline: a deterministic discrete-time scheduler on a virtual clock
(docs/DATA_LAB.md, "Streaming pipelines").

**Time.** A run keeps two clocks. Event time is what the data says (`event_ms`, set by
`normalize_time`). Processing time is the run's virtual clock: it starts at 0, moves
in steps of `tick_ms` while anything is queued, and jumps to the next arrival while
nothing is. Nothing sleeps. The wall clock is read only to enforce `max_wall_ms`, and
never enters the output, the metrics or their digests.

**A tick.** The source releases the events whose arrival time has come; then each
stage, in topological order, takes events from its bounded input queue (at most
`rate_per_s * tick_ms / 1000` of them when it has a rate), processes them and hands
the results to the queues of the stages after it, so an event can cross every
unlimited stage within one tick.

**Backpressure.** A full queue applies its policy when an event is offered: `block`
leaves the event with its producer, which stops taking input until the queue has room
(so a blocked source falls behind its arrival schedule and lag grows; nothing is lost);
`shed_newest` drops the offered event; `shed_oldest` drops the queue's oldest event and
takes the new one. Dropped events are counted as `shed` on the stage that dropped them.

**Retry.** A stage that fails transiently holds the event and tries again after the
policy's backoff, on the virtual clock, up to `max_attempts` attempts; meanwhile its
queue fills. The last failure, a permanent failure or a schema rejection sends the
event to the dead-letter sink with its stage, reason and attempts.

**End of the stream.** When the source is exhausted (or its `max_events` bound is
reached) and every queue is empty, each stage in turn flushes what it buffers (a
watermark stage releases its events in order), and the run ends when nothing is left.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter, defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from heapq import heappop, heappush
from zoneinfo import ZoneInfo

from quanta.core import cancel
from quanta.domain.data.streaming import events as ev
from quanta.domain.data.streaming import sources
from quanta.domain.data.streaming.spec import SINKS, SOURCES, PipelineSpec, RetrySpec

MAX_TIMELINE_POINTS = 200
MAX_KEPT = 500  # dead letters and late events kept in a run document; counts stay exact
CHECKPOINT_TICKS = 50  # a queued job's safe point (core/cancel.py) every this many ticks
MAX_TICKS = 300_000
ENGINE_VERSION = 1


@dataclass(frozen=True)
class Limits:
    """A run's bounds: events read from the source, and wall-clock milliseconds."""

    max_events: int = 5_000
    max_wall_ms: int = 5_000


class VirtualClock:
    """The run's processing time in milliseconds; injectable, never sleeps."""

    def __init__(self, start_ms: int = 0):
        self.now_ms = start_ms

    def now(self) -> int:
        return self.now_ms

    def advance_to(self, ms: int) -> None:
        self.now_ms = max(self.now_ms, ms)


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 1
    initial_backoff_ms: int = 0
    multiplier: float = 2.0
    max_backoff_ms: int = 0

    @classmethod
    def of(cls, spec: RetrySpec | None) -> RetryPolicy:
        return cls() if spec is None else cls(**spec.model_dump())

    def delay(self, failures: int) -> int:
        """The wait after the `failures`-th failed attempt, capped."""
        wanted = self.initial_backoff_ms * self.multiplier ** (failures - 1)
        return int(min(self.max_backoff_ms, wanted))


class Transient(RuntimeError):
    """Worth another attempt."""


class Permanent(RuntimeError):
    """No attempt will succeed."""


class Duplicate(RuntimeError):
    """Seen before: dropped and counted."""


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()


# ---------------------------------------------------------------- operators


class Operator:
    def __init__(self, node, context: Run):
        self.node = node
        self.context = context
        self.stats = Counter()

    def process(self, event: ev.Event, attempt: int) -> list[tuple[str, ev.Event]]:
        return [("out", event)]

    def finish(self) -> list[tuple[str, ev.Event]]:
        return []

    def gauges(self) -> dict:
        return {}


class ValidateSchema(Operator):
    def process(self, event, attempt):
        ev.check_schema(event.record, tuple(self.node.kinds))
        return [("out", event)]


class NormalizeTime(Operator):
    def __init__(self, node, context):
        super().__init__(node, context)
        self.zone = ZoneInfo(node.timezone) if node.timezone else None

    def process(self, event, attempt):
        ms, converted = ev.normalize_time(event.record.get("time"), self.zone)
        event.event_ms = ms
        event.record["time"] = ev.iso_ms(ms)
        self.stats["converted"] += int(converted)
        return [("out", event)]


class Dedup(Operator):
    """Drops an event whose key (its id, or its content's SHA-256 without the id) was
    seen within `window_ms` of event time. A key is remembered while the newest event
    time this stage has seen is at most `window_ms` after the key's own event time
    (inclusive), and forgotten after; a duplicate arriving later passes as new. With
    the id as key, a repeat whose content differs is a `duplicate_conflict`."""

    def __init__(self, node, context):
        super().__init__(node, context)
        self.seen: dict[str, tuple[int, str, int]] = {}
        self.expiry: list[tuple[int, str]] = []
        self.horizon: int | None = None

    def process(self, event, attempt):
        t = event.event_ms
        self.horizon = t if self.horizon is None else max(self.horizon, t)
        floor = self.horizon - self.node.window_ms
        while self.expiry and self.expiry[0][0] < floor:
            when, key = heappop(self.expiry)
            if key in self.seen and self.seen[key][0] == when:
                del self.seen[key]
        digest = ev.content_sha256(event.record)
        if self.node.key == "id":
            key = event.record.get("id")
            if ev._blank(key):
                raise ev.Reject("missing_field", "id is missing; deduplication by id needs one.")
            key = str(key)
        else:
            key = digest
        if key in self.seen:
            first_t, first_digest, first_seq = self.seen[key]
            if first_digest != digest:
                raise ev.Reject(
                    "duplicate_conflict",
                    f"Event {key!r} was seen before (seq {first_seq}) with different content; "
                    "the first was kept.",
                )
            raise Duplicate
        self.seen[key] = (t, digest, event.seq)
        heappush(self.expiry, (t, key))
        self.stats["remembered_max"] = max(self.stats["remembered_max"], len(self.seen))
        return [("out", event)]


class Watermark(Operator):
    """Reorders events by event time behind a watermark.

    The watermark is `max event time seen - max_out_of_orderness_ms`: the stage takes
    every event before it to have arrived. An event at or after the watermark is
    buffered, and buffered events strictly before the watermark are released in
    (event time, arrival) order. An event strictly before the watermark is late by
    `watermark - event time`: up to `allowed_lateness_ms` (inclusive) it is emitted at
    once, flagged `late`; beyond, it goes to the late side output (the `late` port)."""

    def __init__(self, node, context):
        super().__init__(node, context)
        self.max_ms: int | None = None
        self.buffer: list[tuple[int, int, ev.Event]] = []

    @property
    def watermark(self) -> int | None:
        return None if self.max_ms is None else self.max_ms - self.node.max_out_of_orderness_ms

    def process(self, event, attempt):
        t, mark = event.event_ms, self.watermark
        if mark is not None and t < mark:
            lateness = mark - t
            if lateness <= self.node.allowed_lateness_ms:
                event.late = True
                self.stats["late_accepted"] += 1
                return [("out", event)]
            self.stats["late_dropped"] += 1
            self.context.side_output(self.node.id, event, mark, lateness)
            return [("late", event)]
        heappush(self.buffer, (t, event.seq, event))
        self.stats["buffered_max"] = max(self.stats["buffered_max"], len(self.buffer))
        self.max_ms = t if self.max_ms is None else max(self.max_ms, t)
        return self._release(self.watermark)

    def _release(self, mark: int | None) -> list[tuple[str, ev.Event]]:
        out = []
        while self.buffer and (mark is None or self.buffer[0][0] < mark):
            out.append(("out", heappop(self.buffer)[2]))
        return out

    def finish(self):
        return self._release(None)

    def gauges(self):
        return {"watermark_ms": self.watermark, "buffered": len(self.buffer)}


class InjectFaults(Operator):
    """Seeded failures keyed by (seed, event, attempt), so independent of timing."""

    def _draw(self, seq: int, attempt: int, what: str) -> float:
        data = f"{self.node.seed}:{seq}:{attempt}:{what}".encode()
        return int.from_bytes(hashlib.sha256(data).digest()[:8], "big") / 2**64

    def process(self, event, attempt):
        if self._draw(event.seq, 0, "permanent") < self.node.permanent_rate:
            raise Permanent("An injected permanent failure.")
        if self._draw(event.seq, attempt, "transient") < self.node.transient_rate:
            raise Transient(f"An injected transient failure on attempt {attempt}.")
        return [("out", event)]


class Sink(Operator):
    """Collects what reaches it: every event, or the first `keep` for a preview."""

    def __init__(self, node, context):
        super().__init__(node, context)
        self.events: list[dict] = []
        self.count = 0
        self.keep = getattr(node, "keep", None)
        self.hasher = hashlib.sha256()

    def process(self, event, attempt):
        view = event.view()
        view["record"] = ev.sanitized(view["record"])
        self.hasher.update(canonical(view) + b"\n")
        self.count += 1
        if self.keep is None or len(self.events) < self.keep:
            self.events.append(view)
        return []


OPERATORS = {
    "validate_schema": ValidateSchema,
    "normalize_time": NormalizeTime,
    "dedup": Dedup,
    "watermark": Watermark,
    "inject_faults": InjectFaults,
    **{name: Sink for name in SINKS},
}


# ---------------------------------------------------------------- nodes


class Node:
    def __init__(self, spec_node, context: Run, targets: dict[str, list[str]]):
        self.spec = spec_node
        self.id = spec_node.id
        self.role = (
            "source"
            if spec_node.type in SOURCES
            else "sink"
            if spec_node.type in SINKS
            else "stage"
        )
        self.targets = targets
        self.op = None if self.role == "source" else OPERATORS[spec_node.type](spec_node, context)
        queue = getattr(spec_node, "queue", None)
        self.capacity = queue.capacity if queue else 0
        self.policy = queue.policy if queue else None
        self.rate = getattr(spec_node, "rate_per_s", None)
        self.retry = RetryPolicy.of(getattr(spec_node, "retry", None))
        self.queue: deque[ev.Event] = deque()
        self.outbox: deque[tuple[str, ev.Event]] = deque()
        self.current: ev.Event | None = None
        self.attempt = 0
        self.retry_at = 0
        self.credit = 0
        self.lags: list[int] = []
        self.peak = 0
        self.m = Counter()
        self.reasons = Counter()

    def busy(self) -> bool:
        return bool(self.queue or self.outbox or self.current is not None)

    def metrics(self, virtual_ms: int, tick_ms: int) -> dict:
        lags = sorted(self.lags)

        def pick(q: float) -> int | None:
            return lags[min(len(lags) - 1, int(q * len(lags)))] if lags else None

        stats = self.op.stats if self.op else Counter()
        out = {
            "id": self.id,
            "type": self.spec.type,
            "label": self.spec.label,
            "role": self.role,
            "policy": {"capacity": self.capacity, "policy": self.policy} if self.policy else None,
            "rate_per_s": self.rate,
            "retry": None
            if getattr(self.spec, "retry", None) is None
            else self.spec.retry.model_dump(),
            "received": self.m["received"],
            "processed": self.m["processed"],
            "emitted": self.m["emitted"],
            "shed": self.m["shed"],
            "dead_letters": self.m["dead_letters"],
            "dead_letter_reasons": dict(sorted(self.reasons.items())),
            "duplicates": self.m["duplicates"],
            "retries": self.m["retries"],
            "late_accepted": stats["late_accepted"],
            "late_dropped": stats["late_dropped"],
            "converted": stats["converted"],
            "buffered_max": stats["buffered_max"],
            "queue_depth_max": self.m["depth_max"],
            "queue_depth_final": len(self.queue),
            "blocked_ticks": self.m["blocked_ticks"],
            "lag_ms": {
                "mean": round(sum(lags) / len(lags), 3) if lags else None,
                "p50": pick(0.5),
                "p95": pick(0.95),
                "max": lags[-1] if lags else None,
            },
            "throughput_per_s": round(self.m["processed"] * 1000 / virtual_ms, 3)
            if virtual_ms
            else None,
            "peak_per_s": round(self.peak * 1000 / tick_ms, 3),
        }
        if self.role == "sink":
            out["count"] = self.op.count
        return out


# ---------------------------------------------------------------- timeline


class Timeline:
    """Per-tick samples folded into at most MAX_TIMELINE_POINTS buckets of virtual time."""

    def __init__(self, ids: list[str], width: int):
        self.ids = ids
        self.width = max(1, width)
        self.buckets: dict[int, dict] = {}

    def _empty(self) -> dict:
        return {
            "emitted": 0,
            "processed": dict.fromkeys(self.ids, 0),
            "depth": dict.fromkeys(self.ids, 0),
            "dead_letters": 0,
            "late": 0,
            "watermarks": {},
        }

    @staticmethod
    def _merge(a: dict, b: dict) -> dict:
        return {
            "emitted": a["emitted"] + b["emitted"],
            "processed": {k: a["processed"][k] + b["processed"][k] for k in a["processed"]},
            "depth": {k: max(a["depth"][k], b["depth"][k]) for k in a["depth"]},
            "dead_letters": a["dead_letters"] + b["dead_letters"],
            "late": a["late"] + b["late"],
            "watermarks": {**a["watermarks"], **b["watermarks"]},
        }

    def _fold(self) -> None:
        self.width *= 2
        folded: dict[int, dict] = {}
        for index in sorted(self.buckets):
            bucket = self.buckets[index]
            target = index // 2
            folded[target] = self._merge(folded[target], bucket) if target in folded else bucket
        self.buckets = folded

    def add(self, t: int, sample: dict) -> None:
        index = t // self.width
        bucket = self.buckets.get(index)
        self.buckets[index] = sample if bucket is None else self._merge(bucket, sample)
        if len(self.buckets) > 2 * MAX_TIMELINE_POINTS:
            self._fold()

    def points(self) -> list[dict]:
        while len(self.buckets) > MAX_TIMELINE_POINTS:
            self._fold()
        return [{"t_ms": i * self.width, **self.buckets[i]} for i in sorted(self.buckets)]


# ---------------------------------------------------------------- the run


class Run:
    def __init__(self, spec: PipelineSpec, limits: Limits, clock: VirtualClock, wall):
        self.spec = spec
        self.limits = limits
        self.clock = clock
        self.wall = wall
        self.tick = spec.tick_ms
        self.order = spec.order()
        targets: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        for edge in spec.edges:
            targets[edge.source][edge.port].append(edge.target)
        self.nodes = {n.id: Node(n, self, targets[n.id]) for n in spec.nodes}
        self.dead: list[dict] = []
        self.dead_count = 0
        self.dead_reasons = Counter()
        self.dead_stages = Counter()
        self.late: list[dict] = []
        self.late_count = 0
        self.late_stages = Counter()
        self.sample: Counter = Counter()

    # -------------------------------------------------------- recording

    def side_output(self, stage: str, event: ev.Event, watermark: int, lateness: int) -> None:
        self.late_count += 1
        self.late_stages[stage] += 1
        self.sample["late"] += 1
        if len(self.late) < MAX_KEPT:
            self.late.append(
                {
                    "stage": stage,
                    "seq": event.seq,
                    "event_id": ev.plain(event.record.get("id")),
                    "event_ms": event.event_ms,
                    "watermark_ms": watermark,
                    "lateness_ms": lateness,
                    "at_ms": self.now - self.start,
                    "record": ev.sanitized(event.record),
                }
            )

    def dead_letter(self, node: Node, event: ev.Event, reason: str, message: str) -> None:
        self.dead_count += 1
        self.dead_reasons[reason] += 1
        self.dead_stages[node.id] += 1
        node.m["dead_letters"] += 1
        node.reasons[reason] += 1
        self.sample["dead_letters"] += 1
        if len(self.dead) < MAX_KEPT:
            self.dead.append(
                {
                    "stage": node.id,
                    "seq": event.seq,
                    "event_id": ev.plain(event.record.get("id"))
                    if isinstance(event.record, dict)
                    else None,
                    "reason": reason,
                    "message": message[:300],
                    "attempts": node.attempt,
                    "at_ms": self.now - self.start,
                    "record": ev.sanitized(event.record),
                }
            )

    # -------------------------------------------------------- moving events

    def flush(self, node: Node) -> bool:
        """Offer the node's outbox to its targets' queues; False while one blocks it."""
        while node.outbox:
            target_id, event = node.outbox[0]
            target = self.nodes[target_id]
            if len(target.queue) >= target.capacity:
                if target.policy == "block":
                    return False
                target.m["shed"] += 1
                if target.policy == "shed_newest":
                    node.outbox.popleft()
                    target.m["received"] += 1
                    continue
                target.queue.popleft()
            node.outbox.popleft()
            target.queue.append(event)
            target.m["received"] += 1
            target.m["depth_max"] = max(target.m["depth_max"], len(target.queue))
        return True

    def send(self, node: Node, port: str, event: ev.Event) -> None:
        targets = node.targets.get(port, [])
        for i, target in enumerate(targets):
            node.outbox.append((target, event if i == len(targets) - 1 else event.copy()))
        if port == "out":
            node.m["emitted"] += 1

    def source_step(self) -> None:
        node = self.nodes[self.order[0]]
        if not self.flush(node):
            node.m["blocked_ticks"] += 1
            return
        while (
            self.pending
            and self.start + self.pending[0].arrival_ms <= self.now
            and self.read < self.limits.max_events
        ):
            event = self.pending.popleft()
            self.read += 1
            self.sample["emitted"] += 1
            self.send(node, "out", event)
            if not self.flush(node):
                node.m["blocked_ticks"] += 1
                return

    def stage_step(self, node: Node) -> None:
        if node.rate:
            cap = max(1000, node.rate * self.tick)
            node.credit = min(node.credit + node.rate * self.tick, cap)
            budget = node.credit // 1000
        else:
            budget = None
        used = 0
        blocked = False
        while True:
            if not self.flush(node):
                blocked = True
                break
            if node.current is None:
                if not node.queue or (budget is not None and used >= budget):
                    break
                node.current, node.attempt = node.queue.popleft(), 0
            if node.retry_at > self.now or (budget is not None and used >= budget):
                break
            used += 1
            node.attempt += 1
            event = node.current
            try:
                outputs = node.op.process(event, node.attempt)
            except Transient as error:
                if node.attempt < node.retry.max_attempts:
                    node.m["retries"] += 1
                    node.retry_at = self.now + node.retry.delay(node.attempt)
                    continue
                self.dead_letter(
                    node,
                    event,
                    "retries_exhausted",
                    f"{error} Gave up after {node.attempt} attempt(s).",
                )
                outputs = []
            except Permanent as error:
                self.dead_letter(node, event, "permanent_failure", str(error))
                outputs = []
            except ev.Reject as error:
                self.dead_letter(node, event, error.reason, str(error))
                outputs = []
            except Duplicate:
                node.m["duplicates"] += 1
                outputs = []
            node.m["processed"] += 1
            node.lags.append(self.now - (self.start + event.arrival_ms))
            self.sample[f"p:{node.id}"] += 1
            for port, out in outputs:
                self.send(node, port, out)
            node.current, node.retry_at = None, 0
        if blocked:
            node.m["blocked_ticks"] += 1
        if node.rate:
            node.credit -= used * 1000
        node.peak = max(node.peak, self.sample[f"p:{node.id}"])

    def record(self, timeline: Timeline) -> None:
        stages = [i for i in self.order[1:]]
        sample = {
            "emitted": self.sample["emitted"],
            "processed": {i: self.sample[f"p:{i}"] for i in stages},
            "depth": {i: len(self.nodes[i].queue) for i in stages},
            "dead_letters": self.sample["dead_letters"],
            "late": self.sample["late"],
            "watermarks": {
                i: w
                for i in stages
                if self.nodes[i].op
                and (w := self.nodes[i].op.gauges().get("watermark_ms")) is not None
            },
        }
        timeline.add(self.now - self.start, sample)
        self.sample = Counter()

    # -------------------------------------------------------- the loop

    def execute(self, events: list[ev.Event]) -> tuple[str | None, int]:
        started = self.wall()
        self.start = self.now = self.clock.now()
        self.pending = deque(events)
        self.read = 0
        timeline = Timeline(self.order[1:], self.tick)
        self.timeline = timeline
        finishing = 1
        ticks = 0
        stop = None
        while True:
            self.now = self.clock.now()
            if (self.wall() - started) * 1000 > self.limits.max_wall_ms:
                stop = "wall_time"
                break
            ticks += 1
            if ticks > MAX_TICKS:
                stop = "tick_limit"
                break
            if ticks % CHECKPOINT_TICKS == 0:
                # A safe point between ticks: a cancelled job stops here, before its
                # sinks are written anywhere. Outside a job it does nothing.
                cancel.checkpoint(self.read, len(events), "events")
            self.source_step()
            for node_id in self.order[1:]:
                self.stage_step(self.nodes[node_id])
            self.record(timeline)
            busy = any(n.busy() for n in self.nodes.values())
            readable = bool(self.pending) and self.read < self.limits.max_events
            due = readable and self.start + self.pending[0].arrival_ms <= self.now
            if busy or due:
                self.clock.advance_to(self.now + self.tick)
                continue
            if readable:
                self.clock.advance_to(self.start + self.pending[0].arrival_ms)
                continue
            # The source is done and nothing is queued: flush the stages in order.
            if finishing < len(self.order):
                node = self.nodes[self.order[finishing]]
                finishing += 1
                for port, out in node.op.finish():
                    self.send(node, port, out)
                continue
            break
        if stop is None and self.pending:
            stop = "max_events"
        return stop, ticks


def _source(spec: PipelineSpec, replay: sources.ReplayInput | None):
    node = spec.source
    if node.type == "simulated":
        events, info = sources.simulated(node)
        dataset = None
    elif node.type == "replay":
        if replay is None:
            raise ValueError("A replay source needs the stored rows it replays.")
        events, info = sources.replay(node, replay)
        dataset = replay.dataset
    else:
        events = sources.inline(node)
        info, dataset = {"type": "inline", "events": len(events)}, None
    simulated, label = sources.label_of(node, dataset)
    return events, info, simulated, label


def run(
    spec: PipelineSpec,
    *,
    replay: sources.ReplayInput | None = None,
    limits: Limits | None = None,
    clock: VirtualClock | None = None,
    wall: Callable[[], float] | None = None,
) -> dict:
    """Run a parsed pipeline to its end or its bounds; the run's document.

    Deterministic: the same specification, seed and input give the same document,
    `wall_ms` aside (and a run stopped by the wall clock stops wherever it was)."""
    limits = limits or Limits()
    wall = wall or time.monotonic
    started = wall()
    events, info, simulated, label = _source(spec, replay)
    context = Run(spec, limits, clock or VirtualClock(), wall)
    stop, ticks = context.execute(events)
    virtual_ms = context.now - context.start
    stages = [context.nodes[i].metrics(virtual_ms, spec.tick_ms) for i in context.order]
    stages[0]["emitted"] = context.read
    sinks = {}
    output = hashlib.sha256()
    for node_id in context.order:
        node = context.nodes[node_id]
        if node.role != "sink":
            continue
        sinks[node_id] = {
            "type": node.spec.type,
            "count": node.op.count,
            "events": node.op.events,
            "sha256": node.op.hasher.hexdigest(),
        }
        output.update(f"{node_id}:{node.op.hasher.hexdigest()}\n".encode())
    timeline = context.timeline.points()
    dead_letters = {
        "total": context.dead_count,
        "by_reason": dict(sorted(context.dead_reasons.items())),
        "by_stage": dict(sorted(context.dead_stages.items())),
        "kept": len(context.dead),
        "items": context.dead,
    }
    late_events = {
        "total": context.late_count,
        "by_stage": dict(sorted(context.late_stages.items())),
        "kept": len(context.late),
        "items": context.late,
    }
    measured = {
        "status": "stopped" if stop else "completed",
        "stop_reason": stop,
        "virtual_ms": virtual_ms,
        "ticks": ticks,
        "stages": stages,
        "timeline": timeline,
        "dead_letters": dead_letters,
        "late_events": late_events,
    }
    output_sha = output.hexdigest()
    metrics_sha = hashlib.sha256(canonical(measured)).hexdigest()
    return {
        "engine_version": ENGINE_VERSION,
        "simulated": simulated,
        "label": label,
        "source": info,
        "tick_ms": spec.tick_ms,
        "limits": {"max_events": limits.max_events, "max_wall_ms": limits.max_wall_ms},
        **measured,
        "sinks": sinks,
        "wall_ms": round((wall() - started) * 1000, 3),
        "digests": {
            "output_sha256": output_sha,
            "metrics_sha256": metrics_sha,
            "run_sha256": hashlib.sha256(f"{output_sha}:{metrics_sha}".encode()).hexdigest(),
        },
    }
