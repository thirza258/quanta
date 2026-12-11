"""Streaming pipelines (PRD §8.2E): simulated and replayed event streams through
validated, deterministic stages. See docs/DATA_LAB.md, "Streaming pipelines"."""

from quanta.domain.data.streaming.events import REASONS
from quanta.domain.data.streaming.runner import (
    MAX_KEPT,
    MAX_TIMELINE_POINTS,
    Limits,
    RetryPolicy,
    VirtualClock,
    run,
)
from quanta.domain.data.streaming.sources import ReplayInput
from quanta.domain.data.streaming.spec import (
    TEMPLATES,
    PipelineSpec,
    SpecError,
    parse,
    validate,
)

__all__ = [
    "MAX_KEPT",
    "MAX_TIMELINE_POINTS",
    "REASONS",
    "TEMPLATES",
    "Limits",
    "PipelineSpec",
    "ReplayInput",
    "RetryPolicy",
    "SpecError",
    "VirtualClock",
    "parse",
    "run",
    "validate",
]
