"""Ingestion jobs (M5): an adapter's pages become an immutable dataset version.

**Where a job runs: as a queued lab job, under hard caps (labs item 9).** Starting or
resuming an ingestion checks the request (upload size, quota, target dataset, REST
host), stages the source, writes the record `queued` and queues a lab job (kind
`ingestion`, services/labjobs.py) in the same transaction. The worker runs the pages
with its own slot, so an ingestion never blocks a research run, bounded by `limits()`
as before: upload size, rows, pages and the work budget of one run
(`limits()["seconds"]`). When the budget runs out between pages, the record is
`paused` with its checkpoint, and a resume (another job) continues it; the job's
deadline is a hard stop that pauses it the same way. Each page is a safe point where
a cancelled job stops (the record fails, resumable); a job whose worker died is
queued again and resumes from its last saved page. Guests get small caps, a shorter
deadline and no REST source. `start` and `resume` still run an ingestion
synchronously, in the caller; both paths give the same version for the same source.

**A job, page by page.** Each page is fetched (a REST page with retry and backoff),
normalised (`domain/data/ingest.normalize`), and staged in the job's scratch area as
JSON lines, with its dead letters; then the checkpoint (pages done, the next cursor,
rows read) is saved. A failure keeps the last checkpoint: a resume fetches the next
page again, and a page staged after the last saved checkpoint is simply fetched and
written again. When every page is staged, all accepted records are deduplicated and
ordered together (`ingest.assemble`), so no row is ever counted twice, and registered
as a version (`datasets.register_ingested`). The staged source and pages are then
removed; the dead letters stay until the job is deleted.

**Records without a new table.** A job is an `artifact` row (kind `ingestion_job`,
producer `data_ingestion`), its state in the `provenance` JSON, the one artifact row
that changes after it is written. Its files are in `blob_store.SCRATCH`.

States: `queued` (waiting for its lab job), `running`, then `completed`, `paused` (the
time budget or deadline ran out) or `failed` (`resumable` says whether a resume can
help). A `running` job whose request died is resumable once it has not been updated
for `STALE_SECONDS`, unless a lab job still works on it.

**Actions and statements** (build-queue item 2). With `kind` `actions` or `statements`
a job reads corporate actions or financial statements the same way, page by page
(`domain/data/ingest_reference.py`), stamps each accepted record with the time its page
was read (`ingested_at`), and registers them as a new version of an ingested store
(`datasets.register_reference`). Its validation (records read, accepted, rejected by
reason) goes into the version's quality result.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlmodel import Session

from quanta.core import cancel
from quanta.db.models import Artifact
from quanta.domain.data import ingest, ingest_events, ingest_reference
from quanta.execution.control import Stopped
from quanta.services import adapters, blob_store, datasets, labjobs, market_sim
from quanta.services import jobs as job_queue
from quanta.services.adapters import IngestSettings, RestIngest  # noqa: F401  (re-exported)

log = logging.getLogger("quanta.data")

JOB_KIND = datasets.INGESTION_JOB
PRODUCER = "data_ingestion"
# A running job not updated for this long lost its request; it can be resumed.
STALE_SECONDS = 600.0
MAX_DEAD_LETTERS = 10_000
REST_HOSTS_ENV = "QUANTA_INGEST_REST_HOSTS"
USER_CAPS = {"upload_bytes": 64 * 1024**2, "rows": 1_000_000, "pages": 5_000, "seconds": 60.0}
GUEST_CAPS = {"upload_bytes": 4 * 1024**2, "rows": 50_000, "pages": 500, "seconds": 10.0}
STATS = (
    "pages",
    "rows_read",
    "accepted",
    "dead_letters",
    "duplicates_dropped",
    "conflicts",
    "out_of_order",
    "converted",
    "retries",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------- limits


def rest_hosts() -> set[str]:
    """Hosts a REST ingestion may reach, from the environment. Empty: REST is off."""
    raw = os.getenv(REST_HOSTS_ENV, "")
    return {h.strip().lower() for h in raw.split(",") if h.strip()}


def limits(owner: str) -> dict:
    guest = datasets.is_guest(owner)
    caps = dict(GUEST_CAPS if guest else USER_CAPS)
    return {
        **caps,
        "quota_bytes": datasets.quota(owner),
        "guest": guest,
        "rest": not guest and bool(rest_hosts()),
    }


def check_rest(owner: str, url: str) -> None:
    """Refuse a REST source the server may not reach: guests, plain HTTP, other hosts.

    The server fetches the URL itself, so only hosts an operator lists in
    QUANTA_INGEST_REST_HOSTS are reachable (no request forgery against the network)."""
    if datasets.is_guest(owner):
        raise HTTPException(403, "Sign in to ingest from a REST source.")
    hosts = rest_hosts()
    if not hosts:
        raise HTTPException(403, "REST ingestion is disabled on this server.")
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise HTTPException(422, "A REST source must be an https:// URL.")
    if parts.hostname.lower() not in hosts or parts.username or parts.password:
        raise HTTPException(403, f"{parts.hostname} is not an allowed REST source.")


# ---------------------------------------------------------------- records


def _job(db: Session, owner: str, job_id: str) -> Artifact:
    row = db.get(Artifact, job_id)
    if row is None or row.kind != JOB_KIND or row.owner != owner:
        raise HTTPException(404, "Ingestion job not found.")
    return row


def _save(db: Session, row: Artifact, state: dict) -> None:
    row.provenance = {**state, "updated_at": _now()}
    db.add(row)
    db.commit()


def _jsonl(records: list[dict]) -> bytes:
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records).encode()


def _lines(data: bytes) -> list[dict]:
    return [json.loads(line) for line in data.decode().splitlines() if line]


def _age(state: dict) -> float:
    try:
        updated = datetime.fromisoformat(state.get("updated_at") or "")
    except ValueError:
        return float("inf")
    return (datetime.now(timezone.utc) - updated).total_seconds()


def view(row: Artifact) -> dict:
    state = row.provenance
    settings = state["settings"]
    synthetic = bool(settings.get("synthetic"))
    return {
        "id": row.id,
        "state": state["state"],
        "resumable": state["resumable"],
        "format": settings["format"],
        "kind": settings.get("kind", "bars"),
        "source": {
            k: state["source"].get(k)
            for k in ("name", "filename", "url", "sha256", "size", "media_type")
        },
        "settings": settings,
        "dataset_id": state.get("dataset_id"),
        "version": state.get("version"),
        "unchanged": state.get("unchanged", False),
        "quality": state.get("quality"),
        "stats": state["stats"],
        "checkpoint": {k: state["checkpoint"][k] for k in ("pages_done", "rows_read", "done")},
        "attempts": state["attempts"],
        "error": state.get("error"),
        "created_at": row.created_at,
        "updated_at": state.get("updated_at"),
        "started_at": state.get("started_at"),
        "finished_at": state.get("finished_at"),
        "synthetic": synthetic,
        "origin": "synthetic" if synthetic else datasets.USER_SUPPLIED,
        "label": datasets.ingested_label(settings["format"], synthetic),
    }


# ---------------------------------------------------------------- running


class _Stop(Exception):
    def __init__(self, message: str, resumable: bool):
        super().__init__(message)
        self.resumable = resumable


def _prepare(
    db: Session,
    owner: str,
    adapter: adapters.SourceAdapter,
    settings: IngestSettings,
    initial: str,
) -> Artifact:
    """Check a new ingestion, stage its source and build its record (not yet saved).

    Refuses before creating anything: a source over the size cap (413), over the quota
    or onto a taken name (409), or into another owner's dataset (404)."""
    caps = limits(owner)
    source = adapter.source()
    if source["size"] > caps["upload_bytes"]:
        raise HTTPException(413, f"An upload is at most {caps['upload_bytes']} bytes.")
    datasets.ensure_room(db, owner, source["size"])
    datasets.ingestion_target(db, owner, settings.name, settings.dataset_id)
    job_id = str(uuid.uuid4())
    data = adapter.data()
    if data is not None:
        blob_store.SCRATCH.write(job_id, "source", data)
    state = {
        "state": initial,
        "resumable": True,
        "settings": adapter.settings.model_dump(mode="json"),
        "source": source,
        "columns": None,
        "checkpoint": {"pages_done": 0, "cursor": None, "rows_read": 0, "done": False},
        "stats": dict.fromkeys(STATS, 0),
        "attempts": 0,
        "dataset_id": None,
        "version": None,
        "unchanged": False,
        "error": None,
        "started_at": None,
        "finished_at": None,
        "updated_at": _now(),
    }
    return Artifact(
        id=job_id,
        owner=owner,
        kind=JOB_KIND,
        sha256=source["sha256"],
        size=source["size"],
        media_type=source["media_type"],
        storage_ref=f"scratch:ingestion/{job_id}",
        producer_kind=PRODUCER,
        producer_id=job_id,
        provenance=state,
    )


def start(db: Session, owner: str, adapter: adapters.SourceAdapter, settings: IngestSettings):
    """Create a job for `adapter` and run it now, in the caller, as far as the caps
    allow (the synchronous path). Returns its view."""
    row = _prepare(db, owner, adapter, settings, "running")
    _save(db, row, row.provenance)
    try:
        return _run(db, row, adapter, limits(owner))
    finally:
        adapter.close()


# ---------------------------------------------------------------- as a queued job


def _request(adapter: adapters.SourceAdapter, settings: IngestSettings) -> str:
    source = adapter.source()
    return labjobs.digest(
        {
            "kind": labjobs.INGESTION,
            "settings": settings.model_dump(mode="json"),
            "sha256": source["sha256"],
            "url": source.get("url"),
        }
    )


def submit(
    db: Session,
    owner: str,
    adapter: adapters.SourceAdapter,
    settings: IngestSettings,
    key: str | None = None,
):
    """Queue a new ingestion (labs item 9): checked, staged and recorded `queued` now,
    with its lab job in the same transaction; the pages run in the worker."""
    request = _request(adapter, settings)
    earlier = labjobs.replay(db, owner, key, labjobs.INGESTION, request)
    if earlier is not None:
        return earlier
    row = _prepare(db, owner, adapter, settings, "queued")
    try:
        job, _ = labjobs.submit(
            db,
            owner,
            labjobs.INGESTION,
            {"action": "start"},
            subject_id=row.id,
            key=key,
            request=request,
            rows=(row,),
        )
    except BaseException:
        if db.get(Artifact, row.id) is None:
            blob_store.SCRATCH.drop(row.id)
        raise
    return job


def submit_resume(db: Session, owner: str, job_id: str, key: str | None = None):
    """Queue a resume of a paused or failed ingestion from its last checkpoint."""
    request = labjobs.digest({"kind": labjobs.INGESTION, "resume": job_id})
    earlier = labjobs.replay(db, owner, key, labjobs.INGESTION, request)
    if earlier is not None:
        return earlier
    row = _job(db, owner, job_id)
    _resumable(db, row)
    state = row.provenance
    if state["settings"]["format"] != "rest" and "source" not in blob_store.SCRATCH.names(job_id):
        raise HTTPException(409, "The job's staged source is gone; upload it again.")
    row.provenance = {**state, "state": "queued", "error": None, "updated_at": _now()}
    job, _ = labjobs.submit(
        db,
        owner,
        labjobs.INGESTION,
        {"action": "resume"},
        subject_id=row.id,
        key=key,
        request=request,
        rows=(row,),
    )
    return job


def run_job(engine, held):
    """Run a claimed ingestion job from the record's last checkpoint.

    Returns None when the ingestion completed, or ("failed", why) when it ended
    failed or paused: the job fails, the record says how to go on."""
    with Session(engine) as db:
        row = db.get(Artifact, held.subject_id)
        if row is None or row.kind != JOB_KIND:
            raise HTTPException(404, "Ingestion job not found.")
        state = row.provenance
        if state["state"] == "completed":
            return None
        try:
            if state["settings"]["format"] == "rest":
                check_rest(row.owner, state["source"].get("url") or "")
            adapter = _adapter(row)
        except HTTPException as error:
            failed = _fail(db, row, state, str(error.detail), resumable=True)
            return labjobs.FAILED, failed["error"]
        # The same caps as the synchronous path, so both give the same record. The job's
        # lease, not the age of the scratch lock, says whether another worker still
        # works on it.
        try:
            ended = _run(db, row, adapter, limits(row.owner), job_queue.LEASE_SECONDS)
        finally:
            adapter.close()
        if ended["state"] == "completed":
            return None
        return labjobs.FAILED, ended["error"]


def job_settled(db: Session, job_id: str, outcome: str, message: str) -> None:
    """A lab job ended without running the record (labjobs._settled): cancelled while
    queued, or recovered after its worker died. The caller commits."""
    row = db.get(Artifact, job_id)
    if row is None or row.kind != JOB_KIND or row.provenance["state"] == "completed":
        return
    state = row.provenance
    if outcome == "requeued":
        state = {**state, "state": "queued", "error": None}
    else:
        state = {
            **state,
            "state": "failed",
            "resumable": True,
            "error": f"{message} Resume to continue from the last saved page.",
        }
    row.provenance = {**state, "updated_at": _now()}
    db.add(row)


def cancel_job(db: Session, owner: str, job_id: str) -> dict:
    """Cancel the lab job working on an ingestion; the record keeps its checkpoint."""
    row = _job(db, owner, job_id)
    active = labjobs.active_for(db, labjobs.INGESTION, row.id)
    if active is None:
        raise HTTPException(409, "This ingestion is not queued or running.")
    labjobs.cancel(db, owner, active.id)
    return job(db, owner, job_id)


def _adapter(row: Artifact) -> adapters.SourceAdapter:
    state = row.provenance
    settings = IngestSettings(**state["settings"])
    data = None
    if settings.format != "rest":
        try:
            data = blob_store.SCRATCH.read(row.id, "source")
        except FileNotFoundError:
            raise HTTPException(409, "The job's staged source is gone; upload it again.") from None
    return adapters.build(
        settings, data, state["source"].get("url"), state["source"].get("filename") or ""
    )


def _resumable(db: Session, row: Artifact) -> None:
    state = row.provenance
    if state["state"] == "completed":
        raise HTTPException(409, "This job has completed.")
    if labjobs.active_for(db, labjobs.INGESTION, row.id) is not None:
        raise HTTPException(409, "This job is queued or running.")
    if not state["resumable"]:
        raise HTTPException(409, f"This job cannot be resumed: {state.get('error')}")
    if state["state"] == "running" and _age(state) < STALE_SECONDS:
        raise HTTPException(409, "This job is running.")


def resume(db: Session, owner: str, job_id: str) -> dict:
    """Continue a paused or failed job from its last checkpoint, now, in the caller."""
    row = _job(db, owner, job_id)
    _resumable(db, row)
    adapter = _adapter(row)
    try:
        return _run(db, row, adapter, limits(owner))
    finally:
        adapter.close()


def _run(
    db: Session,
    row: Artifact,
    adapter: adapters.SourceAdapter,
    caps: dict,
    stale_seconds: float = STALE_SECONDS,
) -> dict:
    job_id = row.id
    deadline = time.monotonic() + caps["seconds"]
    settings = adapter.settings
    rules = settings.rules()
    try:
        with blob_store.SCRATCH.lock(job_id, stale_seconds):
            state = {
                **row.provenance,
                "state": "running",
                "resumable": True,
                "error": None,
                "attempts": row.provenance["attempts"] + 1,
                "started_at": _now(),
            }
            _save(db, row, state)
            try:
                columns = state["columns"]
                known = adapter.columns()
                if columns is None and known is not None:
                    columns = _columns(settings, known, rules)
                checkpoint = state["checkpoint"]
                while not checkpoint["done"]:
                    index = checkpoint["pages_done"]
                    # A safe point of a queued job: the last page is saved (core/cancel.py).
                    cancel.checkpoint(index, None, "pages")
                    if index >= caps["pages"]:
                        raise _Stop(f"The source has more than {caps['pages']} pages.", False)
                    adapter.retries = 0
                    page = adapter.page(checkpoint["cursor"], checkpoint["rows_read"] + 1)
                    if columns is None:
                        columns = _columns(settings, adapters._keys(page.records), rules)
                    if settings.kind == "bars":
                        accepted, dead, counts = ingest.normalize(
                            page.records, columns, rules, _now()
                        )
                    elif settings.kind in ingest_events.KINDS:
                        accepted, dead, counts = ingest_events.normalize(
                            settings.kind, page.records, columns, rules, _now()
                        )
                    else:
                        accepted, dead, counts = ingest_reference.normalize(
                            settings.kind, page.records, columns, rules, _now()
                        )
                    rows_read = checkpoint["rows_read"] + len(page.records)
                    if rows_read > caps["rows"]:
                        raise _Stop(f"The source has more than {caps['rows']} rows.", False)
                    room = max(0, MAX_DEAD_LETTERS - state["stats"]["dead_letters"])
                    blob_store.SCRATCH.write(job_id, f"page-{index:06d}.jsonl", _jsonl(accepted))
                    blob_store.SCRATCH.write(job_id, f"dead-{index:06d}.jsonl", _jsonl(dead[:room]))
                    stats = dict(state["stats"])
                    stats["pages"] = index + 1
                    stats["rows_read"] = rows_read
                    stats["dead_letters"] += len(dead)
                    stats["converted"] += counts["converted"]
                    stats["retries"] += adapter.retries
                    checkpoint = {
                        "pages_done": index + 1,
                        "cursor": page.next,
                        "rows_read": rows_read,
                        "done": page.next is None,
                    }
                    advanced = {
                        **state,
                        "columns": columns,
                        "checkpoint": checkpoint,
                        "stats": stats,
                    }
                    _save(db, row, advanced)
                    state = advanced
                    if not checkpoint["done"] and time.monotonic() > deadline:
                        state = {
                            **state,
                            "state": "paused",
                            "error": f"Paused after {caps['seconds']:g} s, this owner's time "
                            f"budget per request, at page {index + 1}. Resume to continue.",
                        }
                        _save(db, row, state)
                        return view(row)
                return _finish(db, row, state)
            except Stopped as stop:
                _stopped(db, row, state, stop.reason, caps)
                raise
            except ingest.SchemaError as error:
                return _fail(db, row, state, str(error), resumable=False)
            except _Stop as error:
                return _fail(db, row, state, str(error), resumable=error.resumable)
            except adapters.FetchError as error:
                page = state["checkpoint"]["pages_done"] + 1
                return _fail(db, row, state, f"Fetching page {page} failed: {error}", True)
            except HTTPException as error:
                return _fail(db, row, state, str(error.detail), resumable=True)
            except Exception:
                log.exception("ingestion job %s stopped", job_id)
                return _fail(
                    db,
                    row,
                    state,
                    "The ingestion stopped unexpectedly. Resume it to continue from its last "
                    "checkpoint.",
                    resumable=True,
                )
    except blob_store.Busy:
        raise HTTPException(409, "This job is running.") from None


def _stopped(db: Session, row: Artifact, state: dict, reason: str, caps: dict) -> None:
    """Record where a stopped job's ingestion stands; its last page is saved."""
    db.rollback()
    pages = state["checkpoint"]["pages_done"]
    if reason == "deadline":
        changes = {
            "state": "paused",
            "error": f"Paused at its job's deadline after page {pages}. Resume to continue.",
        }
    elif reason == "cancelled":
        changes = {
            "state": "failed",
            "resumable": True,
            "error": f"Cancelled by its owner after page {pages}. Resume to continue from there.",
        }
    elif reason == "released":
        changes = {"state": "queued", "error": None}
    else:
        return  # lost: another attempt works on the record now
    _save(db, row, {**state, **changes})


def _columns(settings: IngestSettings, available, rules: ingest.Rules) -> dict[str, str]:
    if settings.kind == "bars":
        return ingest.resolve_columns(available, settings.columns, rules)
    if settings.kind in ingest_events.KINDS:
        return ingest_events.resolve_columns(settings.kind, available, settings.columns, rules)
    return ingest_reference.resolve_columns(settings.kind, available, settings.columns, rules)


def _fail(db: Session, row: Artifact, state: dict, message: str, resumable: bool) -> dict:
    db.rollback()
    _save(db, row, {**state, "state": "failed", "resumable": resumable, "error": message})
    return view(row)


def _finish(db: Session, row: Artifact, state: dict) -> dict:
    job_id = row.id
    pages = state["checkpoint"]["pages_done"]
    accepted = []
    for index in range(pages):
        accepted += _lines(blob_store.SCRATCH.read(job_id, f"page-{index:06d}.jsonl"))
    settings = IngestSettings(**state["settings"])
    if settings.kind in ingest_events.KINDS:
        return _finish_layer(db, row, state, settings, accepted)
    if settings.kind != "bars":
        return _finish_reference(db, row, state, settings, accepted)
    bars, conflicts, counts = ingest.assemble(accepted)
    stats = {
        **state["stats"],
        **counts,
        "accepted": len(bars),
        "dead_letters": state["stats"]["dead_letters"] + len(conflicts),
    }
    blob_store.SCRATCH.write(job_id, "dead-final.jsonl", _jsonl(conflicts))
    if not bars:
        raise _Stop("No record could be ingested; the dead letters say why.", False)
    steps = [
        {
            "step": "fetch",
            "adapter": settings.format,
            "source": state["source"]["name"],
            "pages": pages,
            "rows_read": stats["rows_read"],
            "retries": stats["retries"],
            "attempts": state["attempts"],
        },
        {"step": "validate_schema", "columns": state["columns"], "required": list(ingest.REQUIRED)},
        {
            "step": "normalize_timestamps",
            "timezone": settings.timezone,
            "converted": stats["converted"],
            "convention": "Instants normalised to UTC; a bar's session is its date in the "
            "timezone setting, or in UTC when none is set.",
        },
        {
            "step": "stamp_ingestion_time",
            "field": "ingested_at",
            "rule": "Each accepted bar carries the time Quanta first read it; a bar repeated "
            "unchanged from the previous version keeps that version's time.",
        },
        {
            "step": "deduplicate",
            "key": ["security_id", "time"],
            "dropped": counts["duplicates_dropped"],
            "conflicts": counts["conflicts"],
        },
        {
            "step": "order",
            "sorted_by": ["security_id", "time"],
            "out_of_order": counts["out_of_order"],
        },
        {"step": "dead_letters", "count": stats["dead_letters"], "job_id": job_id},
    ]
    result = datasets.register_ingested(
        db,
        row.owner,
        dataset_id=settings.dataset_id,
        name=settings.name,
        bars=bars,
        settings=settings.recorded(),
        source=state["source"],
        steps=steps,
        job_id=job_id,
    )
    return _completed(db, row, state, stats, result)


def _completed(db: Session, row: Artifact, state: dict, stats: dict, result: dict) -> dict:
    job_id = row.id
    for name in blob_store.SCRATCH.names(job_id):
        if name == "source" or name.startswith("page-"):
            blob_store.SCRATCH.remove(job_id, name)
        elif name.startswith("dead-") and blob_store.SCRATCH.size_of(job_id, name) == 0:
            blob_store.SCRATCH.remove(job_id, name)
    state = {
        **state,
        "state": "completed",
        "resumable": False,
        "stats": stats,
        "dataset_id": result["dataset_id"],
        "version": {k: result[k] for k in ("number", "version_id", "sha256")},
        "unchanged": result["unchanged"],
        "quality": result.get("quality"),
        "error": None,
        "finished_at": _now(),
    }
    _save(db, row, state)
    return view(row)


def _reasons(job_id: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for name in blob_store.SCRATCH.names(job_id):
        if name.startswith("dead-"):
            for letter in _lines(blob_store.SCRATCH.read(job_id, name)):
                counts[letter["reason"]] = counts.get(letter["reason"], 0) + 1
    return dict(sorted(counts.items()))


def _finish_reference(
    db: Session, row: Artifact, state: dict, settings: IngestSettings, accepted: list[dict]
) -> dict:
    """Register a corporate-action or statement file's records as a new store version."""
    job_id, kind = row.id, settings.kind
    records, conflicts, counts = ingest_reference.assemble(kind, accepted)
    rows, letters, repeats = datasets.resolve_reference(
        db, row.owner, settings.dataset_id, kind, records
    )
    dead = [*conflicts, *letters]
    stats = {
        **state["stats"],
        **counts,
        "accepted": len(rows) + repeats,
        "dead_letters": state["stats"]["dead_letters"] + len(dead),
    }
    blob_store.SCRATCH.write(job_id, "dead-final.jsonl", _jsonl(dead))
    if not rows and not repeats:
        raise _Stop("No record could be ingested; the dead letters say why.", False)
    reasons = _reasons(job_id)
    validation = {
        "kind": kind,
        "job_id": job_id,
        "rows_read": stats["rows_read"],
        "accepted": stats["accepted"],
        "added": len(rows),
        "already_stored": repeats,
        "dead_letters": stats["dead_letters"],
        "reasons": reasons,
        "status": "warn" if stats["dead_letters"] else "pass",
    }
    keys = {
        "actions": ["security_id", "type", "ex_date"],
        "statements": ["security_id", "field", "period", "published_at"],
    }
    steps = [
        {
            "step": "fetch",
            "adapter": settings.format,
            "source": state["source"]["name"],
            "pages": state["checkpoint"]["pages_done"],
            "rows_read": stats["rows_read"],
            "retries": stats["retries"],
            "attempts": state["attempts"],
        },
        {
            "step": "validate_schema",
            "kind": kind,
            "columns": state["columns"],
            "required": list(ingest_reference.REQUIRED[kind]),
        },
        {
            "step": "normalize_timestamps",
            "timezone": settings.timezone,
            "convention": "Instants normalised to UTC. A bare publication date is the end of "
            "that day (in the timezone setting, else UTC); a bare ex-date is the session date, "
            "in effect from 00:00 UTC.",
        },
        {
            "step": "stamp_ingestion_time",
            "field": "ingested_at",
            "rule": "Each accepted record carries the time Quanta read its page.",
        },
        {
            "step": "deduplicate",
            "key": keys[kind],
            "dropped": counts["duplicates_dropped"],
            "conflicts": counts["conflicts"],
            "already_stored": repeats,
        },
        {"step": "dead_letters", "count": stats["dead_letters"], "job_id": job_id},
    ]
    result = datasets.register_reference(
        db,
        row.owner,
        dataset_id=settings.dataset_id,
        kind=kind,
        rows=rows,
        settings=settings.recorded(),
        source=state["source"],
        steps=steps,
        job_id=job_id,
        validation=validation,
    )
    return _completed(db, row, state, stats, result)


def _finish_layer(
    db: Session, row: Artifact, state: dict, settings: IngestSettings, accepted: list[dict]
) -> dict:
    """Register an events or series file's records as a store version's layer."""
    job_id, kind = row.id, settings.kind
    records, conflicts, counts = ingest_events.assemble(kind, accepted)
    stats = {
        **state["stats"],
        **counts,
        "accepted": len(records),
        "dead_letters": state["stats"]["dead_letters"] + len(conflicts),
    }
    blob_store.SCRATCH.write(job_id, "dead-final.jsonl", _jsonl(conflicts))
    if not records:
        raise _Stop("No record could be ingested; the dead letters say why.", False)
    warnings = ingest_events.checks(kind, records)
    suspicious = sum(v for k, v in warnings.items() if k != "snapshots")
    validation = {
        "kind": kind,
        "job_id": job_id,
        "rows_read": stats["rows_read"],
        "accepted": stats["accepted"],
        "dead_letters": stats["dead_letters"],
        "reasons": _reasons(job_id),
        "checks": warnings,
        "status": "warn" if stats["dead_letters"] or suspicious else "pass",
    }
    timing = (
        "Tick times are instants normalised to UTC with microseconds; a bare date is a dead "
        "letter and longer fractions are cut (counted as converted)."
        if kind in ingest_events.EVENTS
        else "Instants normalised to UTC. A bare publication, event or FX time is the end "
        "of that day (in the timezone setting, else UTC); a bare effective date its start. "
        "An FX or commodity record without a publication time counts as published at its "
        "observation (the end of a commodity price's date)."
    )
    steps = [
        {
            "step": "fetch",
            "adapter": settings.format,
            "source": state["source"]["name"],
            "pages": state["checkpoint"]["pages_done"],
            "rows_read": stats["rows_read"],
            "retries": stats["retries"],
            "attempts": state["attempts"],
        },
        {
            "step": "validate_schema",
            "kind": kind,
            "columns": state["columns"],
            "required": list(ingest_events.REQUIRED[kind]),
        },
        {"step": "normalize_timestamps", "timezone": settings.timezone, "convention": timing},
        *(
            [{"step": "normalize_units", "rate_unit": settings.rate_unit, "stored": "decimal"}]
            if kind == "rates"
            else []
        ),
        {
            "step": "stamp_ingestion_time",
            "field": "ingested_at",
            "rule": "Each accepted record carries the time Quanta first read it.",
        },
        {
            "step": "deduplicate",
            "key": list(ingest_events.KEYS.get(kind, ingest_events.COLUMNS[kind])),
            "dropped": counts["duplicates_dropped"],
            "conflicts": counts["conflicts"],
        },
        {
            "step": "order",
            "by": list(ingest_events.ORDER[kind]),
            "out_of_order": counts["out_of_order"],
        },
        {"step": "check", "counts": warnings},
        {"step": "dead_letters", "count": stats["dead_letters"], "job_id": job_id},
    ]
    result = datasets.register_layer(
        db,
        row.owner,
        dataset_id=settings.dataset_id,
        kind=kind,
        records=records,
        settings=settings.recorded(),
        source=state["source"],
        steps=steps,
        job_id=job_id,
        validation=validation,
    )
    return _completed(db, row, state, stats, result)


# ---------------------------------------------------------------- reads and deletion


def jobs(db: Session, owner: str) -> dict:
    return {"jobs": [view(row) for row in datasets.ingestion_jobs(db, owner)]}


def job(db: Session, owner: str, job_id: str) -> dict:
    """The record, with the lab job that last worked on it (None for older records)."""
    row = _job(db, owner, job_id)
    return view(row) | {"job": labjobs.view(labjobs.latest_for(db, labjobs.INGESTION, row.id))}


def dead_letters(db: Session, owner: str, job_id: str, offset: int = 0, limit: int = 100) -> dict:
    """A job's rejected records, by row, with the reason each was rejected."""
    row = _job(db, owner, job_id)
    letters = []
    for name in blob_store.SCRATCH.names(job_id):
        if name.startswith("dead-"):
            letters += _lines(blob_store.SCRATCH.read(job_id, name))
    letters.sort(key=lambda letter: letter["row"])
    counts: dict[str, int] = {}
    for letter in letters:
        counts[letter["reason"]] = counts.get(letter["reason"], 0) + 1
    offset, limit = max(0, offset), max(1, min(limit, 500))
    return {
        "job_id": job_id,
        "total": len(letters),
        "reported": row.provenance["stats"]["dead_letters"],
        "offset": offset,
        "limit": limit,
        "counts": counts,
        "reasons": {**ingest_reference.REASONS, **ingest_events.REASONS},
        "dead_letters": letters[offset : offset + limit],
    }


def delete(db: Session, owner: str, job_id: str) -> None:
    """Delete a job and its staged files and dead letters; its dataset version stays."""
    row = _job(db, owner, job_id)
    if labjobs.active_for(db, labjobs.INGESTION, row.id) is not None:
        raise HTTPException(409, "This job is queued or running. Cancel it first.")
    if row.provenance["state"] == "running" and _age(row.provenance) < STALE_SECONDS:
        raise HTTPException(409, "This job is running.")
    blob_store.SCRATCH.drop(job_id)
    db.delete(row)
    labjobs.delete_for(db, labjobs.INGESTION, job_id)
    db.commit()


def usage(db: Session, owner: str) -> dict:
    """What an owner keeps and may keep: bytes (stored market simulations and stream runs
    included), counts and ingestion limits."""
    found = datasets.usage(db, owner)
    caps = limits(owner)
    return {
        "guest": caps["guest"],
        "bytes": {
            k: found[k]
            for k in ("datasets", "staging", "simulations", "streams", "used", "cap", "free")
        },
        "counts": {
            "stores": found["stores"],
            "snapshots": found["snapshots"],
            "blobs": found["blobs"],
            "simulations": found["simulation_count"],
            "stream_runs": found["stream_run_count"],
            "max_stores": datasets.LIMITS[datasets.STORE],
            "max_snapshots": datasets.LIMITS[datasets.SNAPSHOT],
            "max_simulations": market_sim.limits(owner)["simulations"],
        },
        "limits": {k: caps[k] for k in ("upload_bytes", "rows", "pages", "seconds", "rest")},
        "formats": ["csv", "parquet", *(["rest"] if caps["rest"] else [])],
        "mode": "queued",
        "job": labjobs.policy(labjobs.INGESTION).view()
        | {"deadline_for_owner": labjobs.policy(labjobs.INGESTION).deadline_for(owner)},
    }
