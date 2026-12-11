"""Artifact Explorer and the current environment (labs M14b), under the research prefix.

Every artifact route is scoped to the owner: another owner's artifact is a 404."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.db.session import get_session
from quanta.services import reproducibility as service

router = APIRouter(prefix="/api/v1/research", tags=["Research artifacts"])


def _id():
    return Query(None, min_length=1, max_length=64)


@router.get("/artifacts")
def artifacts(
    kind: service.Kind | None = None,
    run_id: str | None = _id(),
    experiment_id: str | None = _id(),
    limit: int = Query(service.LIST_LIMIT, ge=1, le=service.LIST_MAX),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The owner's output artifacts, newest first, with the kinds and runs to filter by."""
    return service.list_artifacts(
        db, account, kind=kind, run_id=run_id, experiment_id=experiment_id, limit=limit
    )


@router.get("/artifacts/{artifact_id}")
def artifact(artifact_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """One artifact with its provenance and links to what produced it."""
    return service.get_artifact(db, account, artifact_id)


@router.get("/artifacts/{artifact_id}/download")
def download(artifact_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """The artifact's bytes, verified against its SHA-256. 409 for a receipt (no bytes
    kept), bytes that are gone, or bytes that no longer verify."""
    data, media_type, filename, sha256 = service.download(db, account, artifact_id)
    return Response(
        data,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-SHA256": sha256,
        },
    )


@router.get("/environment")
def environment(
    run_id: str | None = Query(None, max_length=64),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The environment this API process would record, in the shape of a run's
    provenance, for the Reproducibility Report's drift. Packages by count and digest;
    with `run_id`, the packages that differ from that run's (owner-scoped)."""
    return service.environment(db, account, run_id)
