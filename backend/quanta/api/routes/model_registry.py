"""Model registry routes (labs M8), under the research prefix and scoped to the owner.

Another owner's model, version or run is a 404. Registration, stage changes and deletion
(M13) are database writes only and start no computation, so they are not rate limited.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.db.session import get_session
from quanta.services import model_registry as service

router = APIRouter(prefix="/api/v1/research", tags=["Model registry"])


@router.get("/models")
def models(account: str = Depends(owner), db: Session = Depends(get_session)):
    """The owner's models with their version counts, latest versions and stage holders."""
    return service.list_models(db, account)


@router.post("/models", status_code=201)
def create(
    payload: service.ModelCreate, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """Register a model with its first version, from a completed run or a study trial."""
    return service.create(db, account, payload)


@router.get("/models/{model_id}")
def model(model_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """A model with its versions, stage holders, rollback targets and audit history."""
    return service.get_model(db, account, model_id)


@router.patch("/models/{model_id}")
def update(
    model_id: str,
    payload: service.ModelUpdate,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Change the model's description, the one annotation a model takes."""
    return service.update(db, account, model_id, payload)


@router.delete("/models/{model_id}", status_code=204)
def delete(model_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """Delete a model with its versions and stage events, leaving a deletion receipt.

    409 while a version holds Staging or Production-ready."""
    service.delete(db, account, model_id)
    return Response(status_code=204)


@router.post("/models/{model_id}/versions", status_code=201)
def register(
    model_id: str,
    payload: service.VersionSource,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Register the model's next version."""
    return service.add_version(db, account, model_id, payload)


@router.get("/models/{model_id}/versions/{version}")
def version(
    model_id: str, version: int, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """One version with its lineage, validation report and own history."""
    return service.get_version(db, account, model_id, version)


@router.post("/models/{model_id}/versions/{version}/transitions")
def transition(
    model_id: str,
    version: int,
    payload: service.TransitionRequest,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Move a version to another stage; 409 when the lifecycle or its gate refuses."""
    return service.transition(db, account, model_id, version, payload)


@router.post("/models/{model_id}/rollback")
def rollback(
    model_id: str,
    payload: service.RollbackRequest,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Re-promote the previous holder of Staging or Production-ready."""
    return service.rollback(db, account, model_id, payload)


@router.get("/models/{model_id}/history")
def history(model_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """Every stage change of the model's versions, newest first."""
    return service.history(db, account, model_id)


@router.get("/models/{model_id}/compare")
def compare(
    model_id: str,
    versions: str = Query(..., max_length=200),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Compare 2 to 8 versions of the model (`versions=1,3`)."""
    try:
        numbers = [int(part) for part in versions.split(",") if part.strip()]
    except ValueError:
        raise HTTPException(422, "List version numbers, such as versions=1,3.") from None
    return service.compare(db, account, model_id, numbers)
