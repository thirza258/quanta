"""Stable, content-addressed ids of what a research run executed with (PRD §9.2).

- `execution_config_id` is the SHA-256 of the run's canonical execution configuration:
  the document `config_sha256` has always covered (dataset settings, grid and base,
  costs and validation), plus a study's frozen settings when the run is a study. For a
  run that is not a study it therefore equals `provenance.config_sha256`. It depends
  only on the frozen specification, so it is known when the run is queued.
- `environment_id` is the SHA-256 of the environment snapshot the run recorded: the
  keys of `GET /research/environment` (M14b's Reproducibility Report) that a run's
  provenance holds, which is every key but `worker`. A run that recorded no
  environment (queued, failed before its provenance, interrupted) has none.

Digests are taken over canonical JSON (sorted keys, compact separators, UTF-8, NaN
refused): identical inputs give the same id in any process. Changing either document
changes every id, so the shapes are frozen like `config_sha256`'s; migration 0010 keeps
its own copy and a test holds the two equal.
"""

from __future__ import annotations

from quanta.domain.research import provenance

# The environment snapshot: the provenance keys M14b's report compares, in its shape.
ENVIRONMENT_KEYS = (
    "quanta_version",
    "engine",
    "environment",
    "runtime",
    "git_commit",
    "code_revision_source",
)


def configuration(experiment: dict) -> dict:
    """What `config_sha256` covers: data, grid and base, costs and validation, not code.

    Stored runs were fingerprinted with exactly this shape; changing it turns every
    rerun of a stored run "different". Declared features join it only when present,
    for the same reason."""
    document = {
        "dataset": experiment["dataset"],
        "strategy": {
            "parameters": experiment["strategy"]["parameters"],
            "base": experiment["strategy"]["base"],
        },
        "costs": experiment["costs"],
        "validation": experiment["validation"],
    }
    if experiment.get("features") is not None:
        document["features"] = experiment["features"]
    return document


def execution_config(run_spec: dict) -> dict:
    """A run's canonical execution configuration, from its frozen specification."""
    document = configuration(run_spec["experiment"])
    if run_spec.get("study") is not None:
        document["study"] = run_spec["study"]
    return document


def execution_config_id(run_spec: dict) -> str:
    return provenance.digest(execution_config(run_spec))


def environment_snapshot(recorded: dict | None) -> dict | None:
    """The environment a run's provenance (or `GET /environment`) records, or None.

    Every key is present, a missing one as null, so a run stored before a key existed
    still has one well-defined snapshot."""
    if not isinstance(recorded, dict) or not isinstance(recorded.get("environment"), dict):
        return None
    return {key: recorded.get(key) for key in ENVIRONMENT_KEYS}


def environment_id(recorded: dict | None) -> str | None:
    snapshot = environment_snapshot(recorded)
    return provenance.digest(snapshot) if snapshot is not None else None
