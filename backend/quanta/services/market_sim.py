"""Market simulations (M10): owned, stored and replayable (docs/MARKET_SIMULATOR.md, "API").

- **A queued job, within hard limits (labs item 9).** A simulation is refused up
  front when it is over a limit (agents, session length, snapshots, expected events),
  then queued as a lab job (services/labjobs.py, kind `simulation`) with its own
  slot, deadline and retries, so it never blocks a research run. The worker runs
  `create` with the id the job reserved and stores the result in the transaction
  that closes the job; the event loop stops at its next safe point when the job is
  cancelled or passes its deadline. `create` is also the synchronous path, and both
  give the same bytes for the same configuration and seed.
- **No new table.** Each simulation is one M1 `Artifact` row: kind and producer kind
  `market_simulation`, the simulation id as both `id` and `producer_id`. Its
  configuration, seed, versions, digests and headline numbers are the row's
  `provenance`. The full result (tape, snapshots, auctions, accounts) is canonical
  JSON kept at `STORAGE/simulations/<sha256[:2]>/<sha256>`, checked against the
  row's SHA-256 on every read.
- **Deletion and collection (M13).** Deleting a simulation deletes its row; its
  result file is then deleted only when no simulation of any owner names it (one
  configuration and seed give one file, shared). Storing and collecting hold the data
  lab's blob guard (`blob_store.BLOBS.guard()`), so a collection never deletes a file
  between another simulation's write and its commit.
- **Quota (M13).** Stored results count toward the owner's data byte quota
  (`datasets.quota`), each distinct file once. Guests keep fewer simulations.
- **L3 (market model 2).** The stored file also keeps the book's event log,
  compressed, outside the result digest (`l3.pack`); the L3 view at a snapshot is
  rebuilt from it on demand. It counts toward the quota with the rest of the file.
  A market-model-1 result has no log: its L3 view says so.

Every read checks `owner`: another owner's simulation is a 404.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
import uuid
import zlib
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func
from sqlmodel import Session, select

from quanta.core import cancel
from quanta.core.config import STORAGE
from quanta.db.models import Artifact
from quanta.domain.marketsim import analytics, config, l3
from quanta.domain.marketsim.config import SimulationConfig, SimulationLimit
from quanta.domain.marketsim.simulation import canonical, simulate
from quanta.services import blob_store, datasets, labjobs

log = logging.getLogger(__name__)

KIND = datasets.SIMULATION
STORE = STORAGE / "simulations"
MAX_SIMULATIONS = 50
# Stored simulations per owner. Guests keep fewer (docs/LABS_OPERATIONS.md).
LIMITS = {"simulations": MAX_SIMULATIONS}
GUEST_LIMITS = {"simulations": 10}
PAGE = 1_000
MAX_PAGE = 5_000


def _path(sha256: str) -> Path:
    return STORE / sha256[:2] / sha256


def _keep(data: bytes) -> str:
    sha256 = hashlib.sha256(data).hexdigest()
    target = _path(sha256)
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == sha256:
        return sha256
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".partial-")
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return sha256


def limits(owner: str) -> dict:
    return dict(GUEST_LIMITS if datasets.is_guest(owner) else LIMITS)


def _collect(db: Session, sha256: str) -> bool:
    """Delete a result file no simulation of any owner names; keep a shared one.

    The caller holds the blob guard."""
    named = db.exec(
        select(Artifact.id).where(Artifact.kind == KIND, Artifact.sha256 == sha256)
    ).first()
    if named is not None:
        return False
    path = _path(sha256)
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    try:
        path.parent.rmdir()  # only when empty
    except OSError:
        pass
    return True


def _limit_error(error: SimulationLimit) -> HTTPException:
    return HTTPException(
        422, {"code": int(error.code), "reason": error.code.name, "message": error.detail}
    )


def _row(db: Session, owner: str, simulation_id: str) -> Artifact:
    row = db.get(Artifact, simulation_id)
    if row is None or row.owner != owner or row.kind != KIND:
        raise HTTPException(404, "Simulation not found.")
    return row


def _result(row: Artifact) -> dict:
    try:
        data = _path(row.sha256).read_bytes()
    except FileNotFoundError:
        raise HTTPException(410, "This simulation's stored result is missing.") from None
    if hashlib.sha256(data).hexdigest() != row.sha256:
        raise HTTPException(500, "This simulation's stored result does not match its digest.")
    return json.loads(data)


def _summary(row: Artifact) -> dict:
    p = row.provenance
    return {
        "id": row.id,
        "created_at": row.created_at,
        "simulated": True,
        "label": analytics.LABEL,
        "seed": p["seed"],
        "market_model_version": p["market_model_version"],
        "book_rules_version": p["book_rules_version"],
        "engine_abi": p["engine_abi"],
        "config_sha256": p["config_sha256"],
        "result_sha256": p["result_sha256"],
        "stored_sha256": row.sha256,
        "size": row.size,
        "stopped": p["stopped"],
        "headline": p["headline"],
        "origin": p.get("origin"),
    }


def defaults() -> dict:
    return {
        "simulated": True,
        "label": analytics.LABEL,
        "market_model_version": config.MARKET_MODEL_VERSION,
        "config": SimulationConfig().model_dump(mode="json"),
        "agent_kinds": sorted(
            [
                "symmetric_maker",
                "avellaneda_stoikov",
                "twap",
                "vwap",
                "pov",
                "implementation_shortfall",
                "momentum",
                "mean_reversion",
                "signal",
                "retail",
            ]
        ),
        "order_types": list(config.ORDER_TYPES),
        "self_trade_modes": ["none", "cancel_newest", "cancel_oldest", "cancel_both"],
        "profiles": config.profiles_view(),
        "limits": {
            "agents": config.MAX_AGENTS,
            "events": config.MAX_EVENTS,
            "session_s": config.MAX_SESSION_S,
            "snapshots": config.MAX_SNAPSHOTS,
            "fills_per_event": 10_000,
            "simulations_per_owner": LIMITS["simulations"],
            "simulations_per_guest": GUEST_LIMITS["simulations"],
            "fees": {name: list(bounds) for name, bounds in config.FEE_LIMITS.items()},
            "user_orders": config.MAX_USER_ORDERS,
            "l3_levels": l3.MAX_LEVELS,
        },
        "codes": {code.name: int(code) for code in config.Code},
        "run": "queued",
        "job": labjobs.policy(labjobs.SIMULATION).view(),
    }


def _room_for_one_more(db: Session, owner: str, pending: int = 0) -> None:
    limit = limits(owner)["simulations"]
    count = db.exec(
        select(func.count())
        .select_from(Artifact)
        .where(Artifact.owner == owner, Artifact.kind == KIND)
    ).one()
    if count + pending >= limit:
        raise HTTPException(409, f"An owner can keep {limit} simulations. Delete one to make room.")


def create(
    db: Session,
    owner: str,
    payload: SimulationConfig,
    simulation_id: str | None = None,
    fence=None,
    origin: dict | None = None,
) -> dict:
    """Run a simulation and keep it: the synchronous path, and what a job runs.

    A job passes the id it reserved and `fence`, which closes the job in the
    transaction that stores the simulation (labjobs.complete). `origin` says where the
    configuration came from (a stream run's simulator sink); it is kept in the row's
    provenance, outside the configuration and its digest."""
    _room_for_one_more(db, owner)
    try:
        result, simulation = simulate(payload)
    except SimulationLimit as error:
        raise _limit_error(error) from None
    document = payload.model_dump(mode="json")
    summary = analytics.market_summary(result)
    data = canonical(result | {"config": document, "book_log": l3.pack(simulation.book_log)})
    cancel.checkpoint()  # the last safe point: nothing is written yet
    # Writing the file and committing its row hold the guard a collection holds.
    with blob_store.BLOBS.guard():
        # Refused before anything is written; a result the owner keeps costs nothing more.
        datasets.ensure_room(db, owner, len(data), sha=hashlib.sha256(data).hexdigest())
        return _store(
            db, owner, payload, document, result, summary, data, simulation_id, fence, origin
        )


# ---------------------------------------------------------------- as a queued job


def submit(
    db: Session,
    owner: str,
    payload: SimulationConfig,
    key: str | None = None,
    origin: dict | None = None,
):
    """Queue a simulation (labs item 9). Refused now, as the synchronous path refused:
    over a hard limit (422 with its code) or over the stored-simulation cap, counting
    the owner's simulations still queued or running (409)."""
    document = payload.model_dump(mode="json")
    asked = {"kind": labjobs.SIMULATION, "config": document}
    if origin is not None:
        asked["origin"] = origin
    request = labjobs.digest(asked)
    earlier = labjobs.replay(db, owner, key, labjobs.SIMULATION, request)
    if earlier is not None:
        return earlier
    try:
        config.check_limits(payload)
    except SimulationLimit as error:
        raise _limit_error(error) from None
    _room_for_one_more(db, owner, labjobs.active_count(db, labjobs.SIMULATION, owner))
    job, _ = labjobs.submit(
        db,
        owner,
        labjobs.SIMULATION,
        {"config": document, **({"origin": origin} if origin is not None else {})},
        key=key,
        request=request,
    )
    return job


def run_job(engine, held) -> None:
    """Run a claimed simulation job and store its result as the job's subject."""
    payload = SimulationConfig.model_validate(held.payload["config"])
    with Session(engine) as db:
        if db.get(Artifact, held.subject_id) is not None:
            return  # an earlier attempt stored it before its job was closed
        create(
            db,
            held.owner,
            payload,
            simulation_id=held.subject_id,
            fence=lambda session: labjobs.complete(session, held),
            origin=held.payload.get("origin"),
        )


def summary(db: Session, owner: str, simulation_id: str) -> dict:
    """What creating the simulation returned."""
    return _summary(_row(db, owner, simulation_id))


def _store(
    db: Session,
    owner: str,
    payload: SimulationConfig,
    document: dict,
    result: dict,
    summary: dict,
    data: bytes,
    simulation_id: str | None = None,
    fence=None,
    origin: dict | None = None,
) -> dict:
    sha256 = _keep(data)
    simulation_id = simulation_id or str(uuid.uuid4())
    row = Artifact(
        id=simulation_id,
        owner=owner,
        kind=KIND,
        sha256=sha256,
        size=len(data),
        media_type="application/json",
        storage_ref=f"simulations/{sha256[:2]}/{sha256}",  # relative to STORAGE
        producer_kind=KIND,
        producer_id=simulation_id,
        provenance={
            "seed": payload.seed,
            "config": document,
            "config_sha256": hashlib.sha256(canonical(document)).hexdigest(),
            "market_model_version": result["market_model_version"],
            "book_rules_version": result["book_rules_version"],
            "engine_abi": result["engine_abi"],
            "result_sha256": result["result_sha256"],
            "book_log_sha256": result["book_log_sha256"],
            "stopped": result["stopped"],
            "headline": {
                "events": result["events"],
                "trades": summary["trades"],
                "volume": summary["volume"],
                "vwap": summary["vwap"],
                "auctions": len(result["auctions"]),
                "agents": len(payload.agents),
            },
            **({"origin": origin} if origin is not None else {}),
        },
    )
    db.add(row)
    if fence is not None:
        try:
            fence(db)  # the job's close, in this transaction (raises labjobs.Lost)
        except BaseException:
            db.rollback()
            raise
    db.commit()
    db.refresh(row)
    return _summary(row)


def delete(db: Session, owner: str, simulation_id: str) -> dict:
    """Delete a simulation, then its result file when no other simulation names it."""
    row = _row(db, owner, simulation_id)
    sha256 = row.sha256
    db.delete(row)
    labjobs.delete_for(db, labjobs.SIMULATION, simulation_id)
    db.commit()
    with blob_store.BLOBS.guard():
        collected = _collect(db, sha256)
    if collected:
        log.info("collected the result file of simulation %s", simulation_id)
    return {"id": simulation_id, "collected": collected}


def list_simulations(db: Session, owner: str) -> list[dict]:
    rows = db.exec(
        select(Artifact)
        .where(Artifact.owner == owner, Artifact.kind == KIND)
        .order_by(Artifact.created_at.desc(), Artifact.id)
    ).all()
    return [_summary(row) for row in rows]


def get(db: Session, owner: str, simulation_id: str) -> dict:
    row = _row(db, owner, simulation_id)
    result = _result(row)
    return _summary(row) | {
        "config": row.provenance["config"],
        "events": result["events"],
        "book_events": result["book_events"],
        "phases": result["phases"],
        "auctions": result["auctions"],
        "arrivals": result["arrivals"],
        "accounts": result["accounts"],
        "orders": result["orders"],
        "user": result.get("user"),
        "l3_available": "book_log" in result,
    }


def _page(result: dict, part: str, offset: int, limit: int) -> dict:
    block = result[part]
    rows = block["rows"][offset : offset + limit]
    return {
        "simulated": True,
        "label": analytics.LABEL,
        "total": len(block["rows"]),
        "offset": offset,
        "limit": limit,
        "rows": [dict(zip(block["columns"], row, strict=True)) for row in rows],
    }


def tape(db: Session, owner: str, simulation_id: str, offset: int, limit: int) -> dict:
    return _page(_result(_row(db, owner, simulation_id)), "tape", offset, limit)


def snapshots(db: Session, owner: str, simulation_id: str, offset: int, limit: int) -> dict:
    return _page(_result(_row(db, owner, simulation_id)), "snapshots", offset, limit)


def order_book(db: Session, owner: str, simulation_id: str, index: int, levels: int) -> dict:
    """The L3 view at snapshot `index`, rebuilt from the stored log."""
    row = _row(db, owner, simulation_id)
    result = _result(row)
    label = {"simulated": True, "label": analytics.LABEL}
    if "book_log" not in result:
        return label | l3.unavailable(
            f"This simulation ran under market model {result['market_model_version']}, "
            "which did not keep the book's log: run it again for the L3 view."
        )
    if index >= len(result["snapshots"]["rows"]):
        raise HTTPException(404, "No such snapshot.")
    try:
        log = l3.unpack(result["book_log"], result["book_log_sha256"])
    except ValueError, zlib.error:
        raise HTTPException(500, "This simulation's stored book log is damaged.") from None
    return label | l3.view(result, row.provenance["config"], log, index, levels)


def report(db: Session, owner: str, simulation_id: str) -> dict:
    """The analytics report, its order-flow and adverse-selection figures measured per
    book event from the stored log. A log that cannot be read degrades those figures to
    the snapshots, with a note, rather than failing the whole report."""
    row = _row(db, owner, simulation_id)
    result = _result(row)
    log, note = None, None
    if "book_log" in result:
        try:
            log = l3.unpack(result["book_log"], result["book_log_sha256"])
        except ValueError, zlib.error:
            note = "the stored book log is damaged"
    document = row.provenance["config"]
    return analytics.report(result, document, log=log, log_note=note) | {"id": row.id}


def replay(db: Session, owner: str, simulation_id: str) -> dict:
    """Run the stored configuration and seed again and compare the result digests."""
    row = _row(db, owner, simulation_id)
    stored = row.provenance["market_model_version"]
    if stored != config.MARKET_MODEL_VERSION:
        raise HTTPException(
            409,
            f"This simulation ran under market model {stored}; this server runs "
            f"{config.MARKET_MODEL_VERSION}, so it cannot be replayed here.",
        )
    try:
        stored_config = SimulationConfig.model_validate(row.provenance["config"])
    except ValidationError:
        raise HTTPException(
            409, "This simulation's configuration is no longer valid on this server."
        ) from None
    try:
        result, _ = simulate(stored_config)
    except SimulationLimit as error:
        raise _limit_error(error) from None
    original = row.provenance["result_sha256"]
    identical = result["result_sha256"] == original
    # The engine ABI number is part of the result document, but it describes the C
    # interface, not the market: a run stored under an older ABI is compared with
    # the replay's document re-hashed under the ABI it recorded.
    recorded_abi = row.provenance.get("engine_abi")
    abi_only = False
    if not identical and recorded_abi is not None and recorded_abi != result["engine_abi"]:
        relabelled = {k: v for k, v in result.items() if k != "result_sha256"}
        relabelled["engine_abi"] = recorded_abi
        abi_only = hashlib.sha256(canonical(relabelled)).hexdigest() == original
    return {
        "id": row.id,
        "simulated": True,
        "identical": identical or abi_only,
        "result_sha256": original,
        "replayed_sha256": result["result_sha256"],
        "book_log_sha256": result["book_log_sha256"],
        "market_model_version": result["market_model_version"],
        "engine_abi": {"recorded": recorded_abi, "replayed": result["engine_abi"]},
    }
