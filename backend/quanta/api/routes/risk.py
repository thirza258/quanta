"""Risk lab API (M11): owner-scoped portfolios, hypothetical scenarios and risk reports.

Reports are computed as queued lab jobs within hard limits (docs/RISK_LAB.md; labs
item 9): a create answers with the report when its job ends within `wait` seconds,
as before, and otherwise with the job (202; GET /api/v1/labs/jobs/{id}). Every
response says what its data is (`synthetic`, `label`) and that risk results are
simulated or hypothetical, never actual performance. Deletes (M13) share the `risk`
budget; a portfolio or scenario a stored report reads is refused with 409.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlmodel import Session

from quanta.api.dependencies import key, owner
from quanta.api.routes.lab_jobs import IdempotencyKey, Wait
from quanta.core import auth
from quanta.core.limits import limiter
from quanta.db.models import User
from quanta.db.session import get_session
from quanta.domain.risk.portfolio import PortfolioCreate
from quanta.domain.risk.scenarios import ScenarioCreate
from quanta.services import labjobs
from quanta.services import risk as service

router = APIRouter(prefix="/api/v1/risk", tags=["Risk lab"])


def _limit(request: Request, user: User | None):
    # Creating rows and computing reports (a report may simulate millions of returns).
    limiter.check(key(request, "risk", user), maximum=30, seconds=60)


@router.post("/portfolios", status_code=201)
def create_portfolio(
    payload: PortfolioCreate,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """A portfolio from positions given by quantity and price, or by weight of NAV."""
    _limit(request, user)
    return service.create_portfolio(db, account, payload)


@router.post("/portfolios/fixture", status_code=201)
def load_fixture(
    request: Request,
    response: Response,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """The labelled synthetic multi-asset portfolio (201), or the one already loaded (200)."""
    _limit(request, user)
    detail, created = service.load_fixture(db, account)
    if not created:
        response.status_code = 200
    return detail


@router.post("/portfolios/from-snapshot", status_code=201)
def from_snapshot(
    payload: service.SnapshotPortfolioCreate,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """A portfolio of an owned M4 universe snapshot's members, with their returns."""
    _limit(request, user)
    return service.from_snapshot(db, account, payload)


@router.get("/portfolios")
def portfolios(account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.list_portfolios(db, account)


@router.get("/portfolios/{portfolio_id}")
def portfolio(portfolio_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """Positions with weights, exposures and concentration."""
    return service.get_portfolio(db, account, portfolio_id)


@router.delete("/portfolios/{portfolio_id}", status_code=204)
def delete_portfolio(
    portfolio_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a portfolio no stored report reads (409 names the reports that do)."""
    _limit(request, user)
    service.delete_portfolio(db, account, portfolio_id)
    return Response(status_code=204)


@router.get("/scenario-templates")
def scenario_templates():
    """Hypothetical scenario bodies to start from; none is calibrated to history."""
    return service.templates()


@router.post("/scenarios", status_code=201)
def create_scenario(
    payload: ScenarioCreate,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """A hypothetical scenario. A historical one is refused (422) until validated data exists."""
    _limit(request, user)
    return service.create_scenario(db, account, payload)


@router.get("/scenarios")
def scenarios(account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.list_scenarios(db, account)


@router.get("/scenarios/{scenario_id}")
def scenario(scenario_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.get_scenario(db, account, scenario_id)


@router.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(
    scenario_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a scenario no stored report reads (409 names the reports that do)."""
    _limit(request, user)
    service.delete_scenario(db, account, scenario_id)
    return Response(status_code=204)


@router.post("/reports", status_code=201)
def create_report(
    payload: service.ReportCreate,
    request: Request,
    response: Response,
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Queue a report under the limits of docs/RISK_LAB.md, then store it.

    201 with the report when its job ends within `wait` seconds; otherwise 202 with
    the job. An Idempotency-Key returns the job an earlier request started."""
    _limit(request, user)
    job = service.submit_report(db, account, payload, idempotency_key)
    return labjobs.respond(
        db, account, response, job, wait, lambda rid: service.get_report(db, account, rid)
    )


@router.get("/reports")
def reports(
    portfolio_id: str | None = Query(None, max_length=80),
    run_id: str | None = Query(None, max_length=80),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Summaries, of one portfolio or linked to one research run (its lineage)."""
    return service.list_reports(db, account, portfolio_id, run_id)


@router.get("/runs")
def runs(account: str = Depends(owner), db: Session = Depends(get_session)):
    """The owner's completed research runs, which a report can be linked to."""
    return service.linkable_runs(db, account)


@router.get("/reports/compare")
def compare(
    ids: list[str] = Query(..., min_length=2, max_length=5),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Two to five reports side by side, with which inputs they share."""
    return service.compare(db, account, ids)


@router.get("/reports/{report_id}")
def report(report_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.get_report(db, account, report_id)


@router.delete("/reports/{report_id}", status_code=204)
def delete_report(
    report_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a stored report; its portfolio and scenario remain."""
    _limit(request, user)
    service.delete_report(db, account, report_id)
    return Response(status_code=204)
