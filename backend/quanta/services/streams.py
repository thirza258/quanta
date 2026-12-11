"""Stream pipeline runs (PRD §8.2E; docs/DATA_LAB.md, "Streaming pipelines").

- **A queued job, within hard limits.** A run is checked up front (the specification,
  the replayed dataset's owner, the dataset sink's target, the stored-run cap), then
  queued as a lab job (services/labjobs.py, kind `stream`). The worker runs `create`
  with the id the job reserved; the runner stops at its next safe point when the job
  is cancelled or passes its deadline (core/cancel.py). Each run also stops at
  `max_events` read from its source and at `MAX_WALL_MS` of wall-clock time; a run
  bounded by events is deterministic, one stopped by the wall clock is not, and its
  `stop_reason` says which.
- **No new table.** A run is one M1 `Artifact` row: kind and producer kind
  `stream_run`, the run id as both `id` and `producer_id`. Its specification snapshot,
  source, digests, headline counts and outputs are the row's `provenance`. The run
  document (stage metrics, timeline, dead letters, late events, sink events) is
  canonical JSON kept at `STORAGE/streams/<sha256[:2]>/<sha256>`, checked against the
  row's SHA-256 on every read, and counted toward the owner's byte quota.
- **Sinks.** A preview sink's events stay in the document. A dataset sink's bar events,
  rolled up to daily bars (domain/data/streaming/sinks.py), become the next version of
  a user-supplied store; the version, the run row and the job's close commit in one
  transaction (`datasets.register_ingested(before_commit=...)`), so a late cancel
  leaves neither. The store is labelled synthetic when the stream was (a simulated
  source, or a replay of a synthetic version), and its lineage names the replayed
  version as its parent. A simulator sink's events are mapped to a simulation's
  external stream (domain/data/streaming/market.py) and kept as a ready configuration;
  `simulate` queues that configuration as a market simulation whose provenance names
  the run. No simulation starts inside a stream job.

Every read checks `owner`: another owner's run, or a replay of another owner's dataset,
is a 404.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlmodel import Session, select

from quanta.core import cancel
from quanta.core.config import STORAGE
from quanta.db.models import Artifact
from quanta.domain.data import streaming
from quanta.domain.data.streaming import market as stream_market
from quanta.domain.data.streaming import sinks
from quanta.domain.data.streaming.runner import ENGINE_VERSION, canonical
from quanta.domain.marketsim.config import Market, SimulationConfig
from quanta.domain.marketsim.config import Session as MarketSession
from quanta.services import blob_store, datasets, labjobs, market_sim

KIND = datasets.STREAM_RUN
STORE = STORAGE / "streams"
MAX_RUNS = 50
MAX_GUEST_RUNS = 10
MAX_EVENTS = 5_000
MAX_WALL_MS = int(os.getenv("QUANTA_STREAM_MAX_WALL_MS", "20000"))


class RunRequest(BaseModel):
    """A run: the pipeline specification and how many source events it may read."""

    model_config = ConfigDict(extra="forbid")

    spec: dict
    max_events: int = Field(MAX_EVENTS, ge=1, le=MAX_EVENTS)
    title: str | None = Field(None, max_length=120)


# ---------------------------------------------------------------- the stored document


def _path(sha256: str) -> Path:
    return STORE / sha256[:2] / sha256


def _keep(data: bytes) -> str:
    """Write the document once (content-addressed); return its SHA-256."""
    sha256 = hashlib.sha256(data).hexdigest()
    target = _path(sha256)
    if target.exists():
        return sha256
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=target.parent)
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return sha256


def _collect(db: Session, sha256: str) -> bool:
    """Delete the document when no run of any owner names it. Hold the blob guard."""
    left = db.exec(
        select(func.count())
        .select_from(Artifact)
        .where(Artifact.kind == KIND, Artifact.sha256 == sha256)
    ).one()
    if left:
        return False
    _path(sha256).unlink(missing_ok=True)
    return True


def _row(db: Session, owner: str, run_id: str) -> Artifact:
    row = db.get(Artifact, run_id)
    if row is None or row.owner != owner or row.kind != KIND:
        raise HTTPException(404, "Stream run not found.")
    return row


def _document(row: Artifact) -> dict:
    path = _path(row.sha256)
    if not path.exists():
        raise HTTPException(410, "This run's stored document is missing.")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != row.sha256:
        raise HTTPException(500, "This run's stored document does not match its checksum.")
    return json.loads(data)


# ---------------------------------------------------------------- specifications


def templates() -> dict:
    """The starting pipelines, and the limits a run has."""
    return {
        "templates": [{"id": name, **template} for name, template in streaming.TEMPLATES.items()],
        "limits": {
            "max_events": MAX_EVENTS,
            "max_wall_ms": MAX_WALL_MS,
            "max_nodes": streaming.spec.MAX_NODES,
            "max_inline_events": streaming.spec.MAX_INLINE_EVENTS,
        },
        "node_types": {
            "sources": list(streaming.spec.SOURCES),
            "stages": list(streaming.spec.STAGES),
            "sinks": list(streaming.spec.SINKS),
        },
        "reasons": streaming.REASONS,
        "engine_version": ENGINE_VERSION,
    }


def validate(document: dict) -> dict:
    """Every problem with a specification, as `{path, message}`, without running it."""
    errors = streaming.validate(document)
    view: dict = {"valid": not errors, "errors": errors}
    if not errors:
        spec = streaming.parse(document)
        view["order"] = spec.order()
    return view


def _parse(document: dict) -> streaming.PipelineSpec:
    try:
        spec = streaming.parse(document)
    except streaming.SpecError as error:
        raise HTTPException(422, {"message": str(error), "errors": error.errors}) from None
    dataset_sinks = [n for n in spec.nodes if n.type == "dataset_sink"]
    if len(dataset_sinks) > 1:
        raise HTTPException(
            422,
            {
                "message": "A pipeline writes at most one dataset.",
                "errors": [
                    {"path": f"nodes.{n.id}", "message": "A pipeline writes at most one dataset."}
                    for n in dataset_sinks[1:]
                ],
            },
        )
    return spec


def _replay_input(db: Session, owner: str, spec: streaming.PipelineSpec):
    """The bars a replay source reads, from a version of the owner's own store (404 for
    anyone else's), with what the version is."""
    node = spec.source
    if node.type != "replay":
        return None
    dataset = datasets._owned(db, owner, node.dataset_id, datasets.STORE)
    version = datasets._version(db, dataset, node.version)
    number = datasets._number_of(db, dataset, version)
    rows = datasets._read(version.meta["bars"]["sha256"], datasets.BAR_TYPES)
    for row in rows:
        row["time"] = str(row["time"])[:10]
    return streaming.ReplayInput(
        rows=rows,
        dataset={
            "dataset_id": dataset.id,
            "number": number,
            "version_id": version.id,
            "sha256": version.sha256,
            "name": dataset.name,
            "synthetic": bool(dataset.synthetic),
            "label": dataset.label,
        },
    )


def _dataset_target(db: Session, owner: str, name: str) -> str | None:
    """The store a dataset sink adds a version to: this owner's user-supplied store of
    that name, or None to make it (409 when the name belongs to a fixture)."""
    existing = datasets._named(db, owner, name)
    if existing is None:
        datasets.ingestion_target(db, owner, name, None)  # the store cap
        return None
    return datasets.ingestion_target(db, owner, None, existing.id).id


def limits(owner: str) -> dict:
    return {"runs": MAX_GUEST_RUNS if datasets.is_guest(owner) else MAX_RUNS}


def _room_for_one_more(db: Session, owner: str, pending: int = 0) -> None:
    limit = limits(owner)["runs"]
    count = db.exec(
        select(func.count())
        .select_from(Artifact)
        .where(Artifact.owner == owner, Artifact.kind == KIND)
    ).one()
    if count + pending >= limit:
        raise HTTPException(409, f"An owner can keep {limit} stream runs. Delete one to make room.")


# ---------------------------------------------------------------- running


def _simulator_outputs(spec: streaming.PipelineSpec, document: dict) -> dict:
    """Each simulator sink's events as a ready simulation configuration."""
    outputs = {}
    pre_open_ms = MarketSession().pre_open_s * 1000
    for node in spec.nodes:
        if node.type != "simulator_sink":
            continue
        market = Market()
        external, mapping = stream_market.external_flow(
            document["sinks"][node.id]["events"],
            market=market,
            open_ms=pre_open_ms,
            close_ms=pre_open_ms + node.continuous_s * 1000,
            symbol=node.symbol,
            compression=node.time_compression,
        )
        config = None
        if external is not None:
            external["label"] = document["label"][:300]
            config = SimulationConfig.model_validate(
                {
                    "seed": node.seed,
                    "market": {"reference_price": mapping["reference_price"]},
                    "session": {"continuous_s": node.continuous_s},
                    "external": external,
                }
            ).model_dump(mode="json")
        outputs[node.id] = {"mapping": mapping, "config": config}
    return outputs


def _schema_step(spec: streaming.PipelineSpec, document: dict) -> dict:
    """The pipeline's schema check, as the step a dataset version's lineage records."""
    node = next((n for n in spec.nodes if n.type == "validate_schema"), None)
    if node is None:
        return {"step": "validate_schema", "stage": None}
    metrics = next((s for s in document["stages"] if s.get("id") == node.id), {})
    return {
        "step": "validate_schema",
        "stage": node.id,
        "kinds": list(getattr(node, "kinds", None) or []),
        "received": metrics.get("received"),
        "accepted": metrics.get("emitted"),
        "rejected": metrics.get("dead_letters"),
    }


def _headline(document: dict) -> dict:
    return {
        "read": document["stages"][0].get("emitted") if document["stages"] else 0,
        "dead_letters": document["dead_letters"]["total"],
        "late_events": document["late_events"]["total"],
        "sinks": {k: v["count"] for k, v in document["sinks"].items()},
        "virtual_ms": document["virtual_ms"],
        "ticks": document["ticks"],
    }


def create(
    db: Session,
    owner: str,
    request: RunRequest,
    run_id: str | None = None,
    fence=None,
) -> dict:
    """Run a pipeline and keep it: the synchronous path, and what a job runs."""
    spec = _parse(request.spec)
    replay = _replay_input(db, owner, spec)
    _room_for_one_more(db, owner)
    sink = next((n for n in spec.nodes if n.type == "dataset_sink"), None)
    target = _dataset_target(db, owner, sink.dataset_name) if sink is not None else None
    run_id = run_id or str(uuid.uuid4())
    spec_document = spec.model_dump(mode="json")
    spec_sha = hashlib.sha256(canonical(spec_document)).hexdigest()

    result = streaming.run(
        spec,
        replay=replay,
        limits=streaming.Limits(max_events=request.max_events, max_wall_ms=MAX_WALL_MS),
    )
    simulations = _simulator_outputs(spec, result)
    document = {**result, "spec": spec_document, "simulations": simulations}
    data = canonical(document)
    sha256 = hashlib.sha256(data).hexdigest()
    bars, rollup = ([], None)
    if sink is not None:
        bars, rollup = sinks.daily_bars(result["sinks"][sink.id]["events"])
    cancel.checkpoint()  # the last safe point: nothing is written yet

    provenance = {
        "title": request.title,
        "spec": spec_document,
        "spec_sha256": spec_sha,
        "engine_version": result["engine_version"],
        "max_events": request.max_events,
        "max_wall_ms": MAX_WALL_MS,
        "simulated": result["simulated"],
        "label": result["label"],
        "source": result["source"],
        "status": result["status"],
        "stop_reason": result["stop_reason"],
        "digests": result["digests"],
        "headline": _headline(result),
        "outputs": {
            "simulations": {
                k: {"ready": v["config"] is not None, "mapped": v["mapping"]["mapped"]}
                for k, v in simulations.items()
            },
            "dataset": None,
            # A dataset sink that received no bars writes no version; why is kept here.
            **(
                {"dataset_skipped": {"sink": sink.id, "rollup": rollup}}
                if sink and not bars
                else {}
            ),
        },
    }
    row = Artifact(
        id=run_id,
        owner=owner,
        kind=KIND,
        sha256=sha256,
        size=len(data),
        media_type="application/json",
        storage_ref=f"streams/{sha256[:2]}/{sha256}",  # relative to STORAGE
        producer_kind=KIND,
        producer_id=run_id,
        provenance=provenance,
    )

    def attach(version: dict | None) -> None:
        if version is not None:
            row.provenance = {
                **provenance,
                "outputs": {
                    **provenance["outputs"],
                    "dataset": {
                        "sink": sink.id,
                        "rollup": rollup,
                        **{
                            k: version[k]
                            for k in ("dataset_id", "number", "version_id", "sha256", "unchanged")
                        },
                    },
                },
            }
        db.add(row)
        if fence is not None:
            fence(db)  # the job's close, in this transaction (raises labjobs.Lost)

    with blob_store.BLOBS.guard():
        datasets.ensure_room(db, owner, len(data), sha=sha256)
        _keep(data)
        try:
            if sink is not None and bars:
                source = replay.dataset if replay is not None else None
                registered = datasets.register_ingested(
                    db,
                    owner,
                    dataset_id=target,
                    name=sink.dataset_name,
                    bars=bars,
                    settings={
                        "format": "stream",
                        "synthetic": bool(result["simulated"]),
                        "stream_run_id": run_id,
                        "sink": sink.id,
                        "spec_sha256": spec_sha,
                    },
                    source={
                        "name": f"stream run {run_id}",
                        "ids": [f"stream:{run_id}"],
                        "sha256": result["sinks"][sink.id]["sha256"],
                    },
                    steps=[
                        {
                            "step": "stream_pipeline",
                            "run_id": run_id,
                            "spec_sha256": spec_sha,
                            "run_sha256": result["digests"]["run_sha256"],
                            "label": result["label"],
                        },
                        _schema_step(spec, result),
                        {"step": "rollup_daily", **rollup},
                    ],
                    job_id=run_id,
                    parents=[
                        {
                            "dataset_id": source["dataset_id"],
                            "number": source["number"],
                            "version_id": source["version_id"],
                        }
                    ]
                    if source is not None
                    else None,
                    before_commit=attach,
                )
                if registered["unchanged"]:  # nothing was written: the content is a version
                    try:
                        attach(registered)
                    except BaseException:
                        db.rollback()
                        raise
                    db.commit()
            else:
                try:
                    attach(None)
                except BaseException:
                    db.rollback()
                    raise
                db.commit()
        except BaseException:
            # Nothing was committed: neither the run nor a dataset version names the
            # document, so it goes (unless an earlier identical run keeps it).
            db.rollback()
            _collect(db, sha256)
            raise
    db.refresh(row)
    return _summary(row)


def submit(db: Session, owner: str, request: RunRequest, key: str | None = None):
    """Queue a run. Refused now, as the synchronous path would refuse: an invalid
    specification (422 with every problem), a replay of a dataset that is not the
    owner's (404), a dataset sink whose name belongs to a fixture (409), or the
    stored-run cap counting runs still queued or running (409)."""
    asked = request.model_dump(mode="json")
    digest = labjobs.digest({"kind": labjobs.STREAM, "request": asked})
    earlier = labjobs.replay(db, owner, key, labjobs.STREAM, digest)
    if earlier is not None:
        return earlier
    spec = _parse(request.spec)
    _replay_input(db, owner, spec)
    sink = next((n for n in spec.nodes if n.type == "dataset_sink"), None)
    if sink is not None:
        _dataset_target(db, owner, sink.dataset_name)
    _room_for_one_more(db, owner, labjobs.active_count(db, labjobs.STREAM, owner))
    job, _ = labjobs.submit(db, owner, labjobs.STREAM, {"request": asked}, key=key, request=digest)
    return job


def run_job(engine, held) -> None:
    """Run a claimed stream job and store the run as the job's subject."""
    request = RunRequest.model_validate(held.payload["request"])
    with Session(engine) as db:
        if db.get(Artifact, held.subject_id) is not None:
            return  # an earlier attempt stored it before its job was closed
        create(
            db,
            held.owner,
            request,
            run_id=held.subject_id,
            fence=lambda session: labjobs.complete(session, held),
        )


# ---------------------------------------------------------------- reading


def _summary(row: Artifact) -> dict:
    p = row.provenance
    return {
        "id": row.id,
        "created_at": row.created_at,
        "title": p.get("title"),
        "simulated": p["simulated"],
        "label": p["label"],
        "source": p["source"],
        "status": p["status"],
        "stop_reason": p["stop_reason"],
        "spec_sha256": p["spec_sha256"],
        "engine_version": p["engine_version"],
        "max_events": p["max_events"],
        "digests": p["digests"],
        "headline": p["headline"],
        "outputs": p["outputs"],
        "stored_sha256": row.sha256,
        "size": row.size,
    }


def summary(db: Session, owner: str, run_id: str) -> dict:
    return _summary(_row(db, owner, run_id))


def list_runs(db: Session, owner: str) -> dict:
    rows = db.exec(
        select(Artifact)
        .where(Artifact.owner == owner, Artifact.kind == KIND)
        .order_by(Artifact.created_at.desc())
    ).all()
    return {"runs": [_summary(r) for r in rows], "limits": limits(owner)}


def get(db: Session, owner: str, run_id: str) -> dict:
    """The run with its document: the specification, stage metrics, the timeline, dead
    letters, late events, sink events and the ready simulation configurations."""
    row = _row(db, owner, run_id)
    return {**_summary(row), "document": _document(row)}


def delete(db: Session, owner: str, run_id: str) -> dict:
    """Delete a run and then its document when no other run names it. A dataset version
    it wrote stays: that store has its own delete."""
    row = _row(db, owner, run_id)
    sha256 = row.sha256
    db.delete(row)
    labjobs.delete_for(db, labjobs.STREAM, run_id)
    db.commit()
    with blob_store.BLOBS.guard():
        collected = _collect(db, sha256)
    return {"deleted": run_id, "document_deleted": collected}


def simulate(db: Session, owner: str, run_id: str, sink_id: str | None, key: str | None = None):
    """Queue the simulation a simulator sink made ready. Its provenance names the run."""
    row = _row(db, owner, run_id)
    simulations = _document(row).get("simulations") or {}
    if not simulations:
        raise HTTPException(409, "This run has no simulator sink.")
    chosen = sink_id or next(iter(simulations))
    found = simulations.get(chosen)
    if found is None:
        raise HTTPException(404, f"This run has no simulator sink {chosen!r}.")
    if found["config"] is None:
        raise HTTPException(
            409, "No event of this sink mapped to the simulator: nothing to simulate."
        )
    payload = SimulationConfig.model_validate(found["config"])
    origin = {
        "stream_run_id": run_id,
        "sink": chosen,
        "run_sha256": row.provenance["digests"]["run_sha256"],
    }
    return market_sim.submit(db, owner, payload, key, origin=origin)
