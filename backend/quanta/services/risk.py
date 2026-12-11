"""The risk lab's store: owned portfolios, scenarios and reports (docs/RISK_LAB.md).

- **Portfolios** come from the owner's positions, from the labelled synthetic fixture,
  or from an M4 universe snapshot (its members' returns). One may link a completed
  research run of the same owner. They are written once and never updated.
- **Scenarios** are hypothetical. A historical scenario is refused: it needs validated
  historical data, which this installation does not have.
- **Reports** run as queued lab jobs (labs item 9; services/labjobs.py, kind
  `risk_report`), under hard limits (simulations, horizon, drawn returns, resamples;
  `domain/risk/montecarlo.py`), with their own slot, deadline and retries, so a report
  never blocks a research run. The inputs are checked when the job is queued (404,
  409); the worker runs `create_report` with the id the job reserved and stores the
  report in the transaction that closes the job. Monte Carlo steps and resample
  batches are safe points where a cancelled job stops. `create_report` is also the
  synchronous path; both compute the same results for the same request.

Every read checks `owner`: another owner's portfolio, scenario or report is a 404, and
so is a run, dataset or market simulation of another owner named in a request.

**Reports as artifacts.** Each stored report is registered as an M1 artifact (kind and
producer kind `risk_report`, in the same commit) whose provenance names its portfolio,
scenario, seeds, methodology, code revision and, when the request names one, the
completed research run it belongs to (`run_id`). The run link is metadata: it changes
neither the configuration digest nor the results. A linked report is part of the run's
lineage (`artifacts.linked_to_run`) and is listed by `GET /reports?run_id=`. Deleting a
report deletes its artifact. Reports stored before this have no artifact.

**A simulated book.** A liquidity section may name a stored market simulation
(`config.liquidity.simulation`); its snapshots are read here, through the market
simulator's owner-checked service, and passed to the pure report function.

**Deletion (M13).** A report is deleted on its own. A portfolio or scenario that a
stored report reads is refused (409, naming the reports): a report pins its inputs by
digest, so its inputs are not deleted under it, and nothing is deleted in cascade.
Deleting a portfolio made from a universe snapshot frees that dataset for deletion.
"""

from __future__ import annotations

import platform
import uuid

import numpy as np
import scipy
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlmodel import Session, select

from quanta.core import cancel
from quanta.db.models import (
    Artifact,
    DatasetVersion,
    Portfolio,
    ResearchExperiment,
    ResearchRun,
    RiskReport,
    Scenario,
    Security,
)
from quanta.domain.marketsim.config import MAX_SNAPSHOTS
from quanta.domain.research import provenance
from quanta.domain.risk import fixtures, liquidity, portfolio, report, scenarios
from quanta.services import artifacts, datasets, labjobs, market_sim

MAX_PORTFOLIOS = 100
MAX_SCENARIOS = 200
MAX_REPORTS = 500
# Rows per owner; guests keep fewer (docs/LABS_OPERATIONS.md).
LIMITS = {"portfolios": MAX_PORTFOLIOS, "scenarios": MAX_SCENARIOS, "reports": MAX_REPORTS}
GUEST_LIMITS = {"portfolios": 20, "scenarios": 40, "reports": 100}
NOUNS = {"portfolios": "portfolios", "scenarios": "scenarios", "reports": "risk reports"}
USER_LABEL = (
    "Entered by its owner: positions, prices and any return history as given, not "
    "verified by Quanta and not presented as historical market data."
)
USER_SOURCE = "Positions entered by the portfolio's owner"
PORTFOLIO_NOTE = (
    "Portfolio inputs. Risk computed from them is simulated or hypothetical, never actual "
    "performance."
)
SCENARIO_NOTE = "Hypothetical scenario: not a forecast and not historical."
MAX_LINKABLE_RUNS = 200
RUNS_NOTE = (
    "Completed research runs a risk report can be linked to. The link records which run "
    "the report belongs to; the run's positions are not read."
)


class SnapshotPortfolioCreate(BaseModel):
    """A portfolio of an M4 universe snapshot's members, by weight of NAV.

    Without `weights`, every member with enough history is held at an equal weight."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str = Field(min_length=1, max_length=80)
    name: str | None = Field(None, min_length=1, max_length=120)
    nav: float = Field(1_000_000.0, gt=0, le=1e13, allow_inf_nan=False)
    weights: dict[str, float] | None = Field(None, min_length=1, max_length=portfolio.MAX_POSITIONS)


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    portfolio_id: str = Field(min_length=1, max_length=80)
    scenario_id: str | None = Field(None, min_length=1, max_length=80)
    # A completed research run of the owner the report belongs to (its lineage), kept
    # out of `config`: it changes nothing the report computes.
    run_id: str | None = Field(None, min_length=1, max_length=80)
    config: report.RiskConfig = Field(default_factory=report.RiskConfig)


# ---------------------------------------------------------------- ownership


def _owned(db: Session, model, owner: str, row_id: str, noun: str):
    row = db.get(model, row_id)
    if row is None or row.owner != owner:
        raise HTTPException(404, f"{noun} not found.")
    return row


def limits(owner: str) -> dict:
    return dict(GUEST_LIMITS if datasets.is_guest(owner) else LIMITS)


def _capacity(db: Session, model, owner: str, kind: str, pending: int = 0) -> None:
    limit = limits(owner)[kind]
    count = db.exec(select(func.count()).select_from(model).where(model.owner == owner)).one()
    if count + pending >= limit:
        raise HTTPException(409, f"An owner can keep {limit} {NOUNS[kind]}.")


def _invalid(error: Exception) -> HTTPException:
    return HTTPException(422, str(error))


# ---------------------------------------------------------------- portfolios


def _book(row: Portfolio) -> dict:
    return {
        "base_currency": row.base_currency,
        "nav": row.nav,
        "cash": row.cash,
        "positions": row.positions,
        "history": row.history,
    }


def _labelled(row, body: dict) -> dict:
    return {**body, "synthetic": row.synthetic, "label": row.label}


def _links(row: Portfolio) -> dict:
    return {
        "run_id": row.run_id,
        "dataset_id": row.dataset_id,
        "dataset_version_id": row.dataset_version_id,
    }


def _history_summary(history: dict | None) -> dict | None:
    if not history:
        return None
    series = next(iter(history["returns"].values()))
    dates = history.get("dates")
    return {
        "periods": len(series),
        "start": dates[0] if dates else None,
        "end": dates[-1] if dates else None,
        "positions": len(history["returns"]),
    }


def _portfolio_summary(row: Portfolio) -> dict:
    return _labelled(
        row,
        {
            "id": row.id,
            "name": row.name,
            "base_currency": row.base_currency,
            "nav": row.nav,
            "positions": len(row.positions),
            "history": _history_summary(row.history),
            "source": row.source,
            "links": _links(row),
            "sha256": row.sha256,
            "created_at": row.created_at,
            "note": PORTFOLIO_NOTE,
        },
    )


def _portfolio_detail(row: Portfolio) -> dict:
    book = _book(row)
    return {
        **_portfolio_summary(row),
        "cash": row.cash,
        "positions": [{k: v for k, v in p.items() if k != "given"} for p in row.positions],
        "exposures": portfolio.exposures(book),
        "concentration": portfolio.concentration(book),
    }


def _store(
    db: Session,
    owner: str,
    name: str,
    book: dict,
    *,
    synthetic: bool,
    label: str,
    source: str,
    run_id: str | None = None,
    dataset_id: str | None = None,
    dataset_version_id: str | None = None,
) -> Portfolio:
    _capacity(db, Portfolio, owner, "portfolios")
    row = Portfolio(
        id=str(uuid.uuid4()),
        owner=owner,
        name=name,
        base_currency=book["base_currency"],
        nav=book["nav"],
        cash=book["cash"],
        positions=book["positions"],
        history=book["history"],
        synthetic=synthetic,
        label=label,
        source=source,
        run_id=run_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        sha256=provenance.digest(book),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _linked_run(db: Session, owner: str, run_id: str) -> ResearchRun:
    run = db.get(ResearchRun, run_id)
    if run is None or run.owner != owner:
        raise HTTPException(404, "Research run not found.")
    if run.status != "completed":
        raise HTTPException(409, f"Research run {run.number} is {run.status}, not completed.")
    return run


def create_portfolio(db: Session, owner: str, payload: portfolio.PortfolioCreate) -> dict:
    source = USER_SOURCE
    if payload.run_id is not None:
        run = _linked_run(db, owner, payload.run_id)
        source = (
            f"{USER_SOURCE}; linked to research run {run.number} of experiment "
            f"{run.experiment_id}. The run stores no positions, so none were taken from it."
        )
    try:
        book = portfolio.normalize(payload)
    except ValueError as error:
        raise _invalid(error) from None
    row = _store(
        db,
        owner,
        payload.name,
        book,
        synthetic=False,
        label=USER_LABEL,
        source=source,
        run_id=payload.run_id,
    )
    return _portfolio_detail(row)


def load_fixture(db: Session, owner: str) -> tuple[dict, bool]:
    """The synthetic fixture portfolio (created), or the one already loaded (not created)."""
    request = fixtures.portfolio()
    existing = db.exec(
        select(Portfolio).where(
            Portfolio.owner == owner, Portfolio.name == request.name, Portfolio.synthetic
        )
    ).first()
    if existing is not None:
        return _portfolio_detail(existing), False
    row = _store(
        db,
        owner,
        request.name,
        portfolio.normalize(request),
        synthetic=True,
        label=fixtures.LABEL,
        source=fixtures.SOURCE,
    )
    return _portfolio_detail(row), True


def from_snapshot(db: Session, owner: str, payload: SnapshotPortfolioCreate) -> dict:
    """Members of an owned universe snapshot, with returns from its verified bars."""
    detail = datasets.get_dataset(db, owner, payload.dataset_id)
    if detail["kind"] != datasets.SNAPSHOT:
        raise HTTPException(409, "This needs a universe snapshot, not a security store.")
    version = db.get(DatasetVersion, detail["versions"][-1]["version_id"])
    try:
        data = artifacts.read_dataset(version.sha256)
    except (artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
        raise HTTPException(409, str(error)) from None
    meta = version.meta
    members = {m["security_id"]: m for m in meta["members"]}
    if payload.weights is not None:
        unknown = sorted(set(payload.weights) - set(members))
        if unknown:
            raise HTTPException(422, f"Not members of this snapshot: {', '.join(unknown)}.")
        chosen = dict(payload.weights)
    else:
        eligible = [sid for sid, m in members.items() if m["bars"] > portfolio.MIN_HISTORY]
        chosen = {sid: 1.0 / len(eligible) for sid in eligible}
    if not chosen:
        raise HTTPException(422, "No member of this snapshot has enough history.")
    bars = {sid: datasets.snapshot_bars(data, sid) for sid in chosen}
    common = sorted(set.intersection(*({b["time"] for b in rows} for rows in bars.values())))
    common = common[-(portfolio.MAX_HISTORY + 1) :]
    if len(common) <= portfolio.MIN_HISTORY:
        raise HTTPException(
            422,
            f"These members share {len(common)} sessions; a portfolio history needs "
            f"{portfolio.MIN_HISTORY + 1}.",
        )
    keep = set(common)
    closes = {
        sid: np.array([b["close"] for b in rows if b["time"] in keep], dtype=float)
        for sid, rows in bars.items()
    }
    store_id = meta["parent"]["dataset_id"]
    currencies = {
        s.id: s.currency
        for s in db.exec(select(Security).where(Security.dataset_id == store_id)).all()
    }
    base = currencies.get(next(iter(chosen)), "USD")
    view = meta["view"]
    try:
        request = portfolio.PortfolioCreate.model_validate(
            {
                "name": payload.name or f"{meta['universe']} as of {meta['as_of'][:10]} · {view}",
                "base_currency": base,
                "nav": payload.nav,
                "positions": [
                    {
                        "id": sid,
                        "name": members[sid]["ticker"] or sid,
                        "asset_class": "equity",
                        "currency": currencies.get(sid, base),
                        "weight": weight,
                        "price": float(closes[sid][-1]),
                        "security_id": sid,
                    }
                    for sid, weight in chosen.items()
                ],
                "history": {
                    "dates": common[1:],
                    "returns": {
                        sid: (values[1:] / values[:-1] - 1.0).tolist()
                        for sid, values in closes.items()
                    },
                },
            }
        )
        book = portfolio.normalize(request)
    except ValueError as error:
        raise _invalid(error) from None
    priced = "total-return" if view == "total_return" else f"{view.replace('_', ' ')} (price only)"
    source = (
        f"Members of universe snapshot {detail['name']} (dataset version {version.id}); "
        f"returns are close-to-close {priced} returns on the {len(common)} sessions they share."
    )
    row = _store(
        db,
        owner,
        request.name,
        book,
        synthetic=bool(meta.get("synthetic")),
        label=meta.get("label") or detail["label"],
        source=source,
        dataset_id=detail["id"],
        dataset_version_id=version.id,
    )
    return _portfolio_detail(row)


def list_portfolios(db: Session, owner: str) -> dict:
    rows = db.exec(
        select(Portfolio).where(Portfolio.owner == owner).order_by(Portfolio.created_at.desc())
    ).all()
    return {"portfolios": [_portfolio_summary(r) for r in rows], "note": PORTFOLIO_NOTE}


def get_portfolio(db: Session, owner: str, portfolio_id: str) -> dict:
    return _portfolio_detail(_owned(db, Portfolio, owner, portfolio_id, "Portfolio"))


# ---------------------------------------------------------------- scenarios


def _scenario_body(row: Scenario) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "kind": row.kind,
        "shocks": row.shocks,
        "constraints": row.constraints,
        "dependencies": row.dependencies,
        "source": row.source,
        "methodology": row.methodology,
        "limitations": row.limitations,
        "units": {name: scenarios.UNITS[name] for name in row.shocks},
        "not_modelled": scenarios.not_modelled(row.shocks, row.constraints),
    }


def _scenario_view(row: Scenario) -> dict:
    return {
        **_scenario_body(row),
        "sha256": row.sha256,
        "created_at": row.created_at,
        "nature": "hypothetical",
        "note": SCENARIO_NOTE,
    }


def create_scenario(db: Session, owner: str, payload: scenarios.ScenarioCreate) -> dict:
    try:
        described = scenarios.describe(payload)
    except ValueError as error:
        raise _invalid(error) from None
    _capacity(db, Scenario, owner, "scenarios")
    stored = {
        key: described[key]
        for key in (
            "name",
            "kind",
            "shocks",
            "constraints",
            "dependencies",
            "source",
            "methodology",
            "limitations",
        )
    }
    row = Scenario(id=str(uuid.uuid4()), owner=owner, sha256=provenance.digest(stored), **stored)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _scenario_view(row)


def list_scenarios(db: Session, owner: str) -> dict:
    rows = db.exec(
        select(Scenario).where(Scenario.owner == owner).order_by(Scenario.created_at.desc())
    ).all()
    return {"scenarios": [_scenario_view(r) for r in rows], "note": SCENARIO_NOTE}


def get_scenario(db: Session, owner: str, scenario_id: str) -> dict:
    return _scenario_view(_owned(db, Scenario, owner, scenario_id, "Scenario"))


def templates() -> dict:
    return {
        "templates": scenarios.templates(),
        "note": scenarios.TEMPLATE_SOURCE,
        "historical": scenarios.HISTORICAL_REFUSAL,
    }


# ---------------------------------------------------------------- reports


def _artifact_ref(row: Artifact | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": row.id,
        "kind": row.kind,
        "sha256": row.sha256,
        "size": row.size,
        "media_type": row.media_type,
        "storage_ref": row.storage_ref,
    }


def _report_artifact(db: Session, report_id: str) -> Artifact | None:
    found = artifacts.produced_by(db, artifacts.RISK_REPORT, report_id)
    return found[0] if found else None


def _report_view(row: RiskReport, full: bool = True, artifact: Artifact | None = None) -> dict:
    body = {
        "id": row.id,
        "portfolio_id": row.portfolio_id,
        "scenario_id": row.scenario_id,
        "run": row.provenance.get("run"),
        "config_sha256": row.config_sha256,
        "seed": row.seed,
        "created_at": row.created_at,
        "nature": report.NATURE,
        "disclaimer": report.DISCLAIMER,
        "synthetic": row.results.get("synthetic"),
        "label": row.results.get("label"),
    }
    if full:
        body.update(
            config=row.config,
            results=row.results,
            methodology=row.methodology,
            provenance=row.provenance,
            artifact=_artifact_ref(artifact),
        )
    else:
        body["headline"] = headline(row.results)
    return body


def _run_record(db: Session, run: ResearchRun) -> dict:
    experiment = db.get(ResearchExperiment, run.experiment_id)
    return {
        "id": run.id,
        "number": run.number,
        "experiment_id": run.experiment_id,
        "experiment_title": experiment.title if experiment is not None else None,
        "status": run.status,
    }


def _simulated_book(db: Session, owner: str, source: liquidity.SimulatedBook) -> dict:
    """Spreads and depth from an owned stored simulation (404 for another owner's)."""
    detail = market_sim.get(db, owner, source.simulation_id)
    rows = market_sim.snapshots(db, owner, source.simulation_id, 0, MAX_SNAPSHOTS)["rows"]
    try:
        picked = liquidity.simulated_inputs(
            rows, int(detail["config"]["market"]["price_scale"]), source.snapshot
        )
    except ValueError as error:
        raise _invalid(error) from None
    picked["record"] = {
        "simulation_id": detail["id"],
        "label": detail["label"],
        "seed": detail["seed"],
        "result_sha256": detail["result_sha256"],
        "stored_sha256": detail["stored_sha256"],
        "config_sha256": detail["config_sha256"],
        "market_model_version": detail["market_model_version"],
        "book_rules_version": detail["book_rules_version"],
        "created_at": detail["created_at"],
    }
    return picked


def _seeds(config: report.RiskConfig, results: dict, simulated: dict | None) -> dict:
    """Every seed the report's numbers depend on."""
    mc = results.get("monte_carlo") or {}
    computed = mc.get("status") == "computed"
    return {
        "report": config.seed,
        "monte_carlo": config.seed if computed else None,
        "monte_carlo_intervals": [config.seed, 1]
        if computed and config.monte_carlo.ci_resamples
        else None,
        "factors": config.factors.seed if config.factors is not None else None,
        "counterparty": config.seed if config.counterparty is not None else None,
        "simulation": simulated["record"]["seed"] if simulated is not None else None,
    }


def _method_summary(config: report.RiskConfig, results: dict, methodology: dict) -> dict:
    mc = config.monte_carlo
    liquid = results.get("liquidity") or {}
    return {
        "engine": report.ENGINE,
        "methods": list(config.methods),
        "monte_carlo": {
            "model": mc.model,
            "simulations": mc.simulations,
            "correlation": "sample" if mc.correlation is None else "override",
            "rho": mc.correlation,
        },
        "sections": [name for name in report.SECTIONS if getattr(config, name) is not None],
        "liquidity_inputs": (liquid.get("inputs") or {}).get("source"),
        "sha256": provenance.digest(methodology),
    }


SYNCHRONOUS = "synchronous, in the API process, under the risk lab's limits"
QUEUED = "a queued risk_report job, under the risk lab's limits"


def _inputs(db: Session, owner: str, payload: ReportCreate, pending: int = 0) -> tuple:
    """The report's owned inputs (404 for another owner's), within the report cap (409)."""
    held = _owned(db, Portfolio, owner, payload.portfolio_id, "Portfolio")
    scenario_row = None
    if payload.scenario_id is not None:
        scenario_row = _owned(db, Scenario, owner, payload.scenario_id, "Scenario")
    run = _run_record(db, _linked_run(db, owner, payload.run_id)) if payload.run_id else None
    _capacity(db, RiskReport, owner, "reports", pending)
    simulated = None
    liquid = payload.config.liquidity
    if liquid is not None and liquid.simulation is not None:
        simulated = _simulated_book(db, owner, liquid.simulation)
    return held, scenario_row, run, simulated


def submit_report(db: Session, owner: str, payload: ReportCreate, key: str | None = None):
    """Queue a report (labs item 9), refused now when the synchronous path would refuse
    its inputs: another owner's (404) or over the report cap, counting the owner's
    reports still queued or running (409)."""
    document = payload.model_dump(mode="json", exclude_unset=True)
    request = labjobs.digest({"kind": labjobs.RISK_REPORT, "request": document})
    earlier = labjobs.replay(db, owner, key, labjobs.RISK_REPORT, request)
    if earlier is not None:
        return earlier
    _inputs(db, owner, payload, labjobs.active_count(db, labjobs.RISK_REPORT, owner))
    job, _ = labjobs.submit(
        db, owner, labjobs.RISK_REPORT, {"request": document}, key=key, request=request
    )
    return job


def run_job(engine, held) -> None:
    """Run a claimed risk-report job and store the report as the job's subject."""
    payload = ReportCreate.model_validate(held.payload["request"])
    with Session(engine) as db:
        if db.get(RiskReport, held.subject_id) is not None:
            return  # an earlier attempt stored it before its job was closed
        create_report(
            db,
            held.owner,
            payload,
            report_id=held.subject_id,
            fence=lambda session: labjobs.complete(session, held),
            execution=QUEUED,
        )


def create_report(
    db: Session,
    owner: str,
    payload: ReportCreate,
    report_id: str | None = None,
    fence=None,
    execution: str = SYNCHRONOUS,
) -> dict:
    """Compute and store a report: the synchronous path, and what a job runs.

    A job passes the id it reserved and `fence`, which closes the job in the
    transaction that stores the report (labjobs.complete)."""
    held, scenario_row, run, simulated = _inputs(db, owner, payload)
    config = payload.config
    scenario = _scenario_body(scenario_row) if scenario_row is not None else None
    try:
        results = report.assemble(
            _book(held),
            scenario,
            config,
            {"synthetic": held.synthetic, "label": held.label},
            simulated,
        )
    except ValueError as error:
        raise _invalid(error) from None
    # Absent M12 sections are left out, so an M11 configuration keeps its digest.
    dumped = report.dump(config)
    config_sha256 = provenance.digest(dumped)
    # Never store or return a non-finite float: JSON has none. `clean` maps NaN and
    # infinities to null; canonical() (allow_nan=False) then refuses anything left.
    results = report.clean(results)
    methodology = report.clean(report.methodology(config, scenario, results))
    provenance.canonical({"results": results, "methodology": methodology, "config": dumped})
    code, code_source = provenance.code_revision()
    cancel.checkpoint()  # the last safe point: nothing is written yet
    row = RiskReport(
        id=report_id or str(uuid.uuid4()),
        owner=owner,
        portfolio_id=held.id,
        scenario_id=scenario_row.id if scenario_row is not None else None,
        config=dumped,
        config_sha256=config_sha256,
        seed=config.seed,
        results=results,
        methodology=methodology,
        provenance={
            "portfolio": {
                "id": held.id,
                "name": held.name,
                "sha256": held.sha256,
                "synthetic": held.synthetic,
                "label": held.label,
                "source": held.source,
                **_links(held),
            },
            "scenario": None
            if scenario_row is None
            else {
                "id": scenario_row.id,
                "name": scenario_row.name,
                "kind": scenario_row.kind,
                "sha256": scenario_row.sha256,
            },
            "config_sha256": config_sha256,
            "seed": config.seed,
            "engine": report.ENGINE,
            "code_revision": code,
            "code_revision_source": code_source,
            "libraries": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            },
            "execution": execution,
            "run": run,
            "simulation": (results.get("liquidity") or {}).get("inputs", {}).get("simulation"),
        },
    )
    artifact = artifacts.risk_report_artifact(
        report_id=row.id,
        owner=owner,
        document={"config": dumped, "results": results, "methodology": methodology},
        lineage={
            "run_id": run["id"] if run else None,
            "experiment_id": run["experiment_id"] if run else None,
            "run_number": run["number"] if run else None,
            "portfolio": {
                "id": held.id,
                "name": held.name,
                "sha256": held.sha256,
                "synthetic": held.synthetic,
            },
            "scenario": row.provenance["scenario"],
            "config_sha256": config_sha256,
            "seeds": _seeds(config, results, simulated),
            "methodology": _method_summary(config, results, methodology),
            "simulation": row.provenance["simulation"],
            "code_revision": code,
            "code_revision_source": code_source,
        },
    )
    db.add(row)
    db.add(artifact)
    if fence is not None:
        try:
            fence(db)  # the job's close, in this transaction (raises labjobs.Lost)
        except BaseException:
            db.rollback()
            raise
    db.commit()
    db.refresh(row)
    db.refresh(artifact)
    return _report_view(row, artifact=artifact)


def list_reports(
    db: Session, owner: str, portfolio_id: str | None = None, run_id: str | None = None
) -> dict:
    """The owner's reports, of one portfolio or linked to one research run (another
    owner's run is a 404)."""
    query = select(RiskReport).where(RiskReport.owner == owner)
    if portfolio_id is not None:
        query = query.where(RiskReport.portfolio_id == portfolio_id)
    if run_id is not None:
        found = db.get(ResearchRun, run_id)
        if found is None or found.owner != owner:
            raise HTTPException(404, "Research run not found.")
        linked = [
            a.producer_id
            for a in artifacts.linked_to_run(db, owner, run_id)
            if a.kind == artifacts.RISK_REPORT
        ]
        query = query.where(RiskReport.id.in_(linked))
    rows = db.exec(query.order_by(RiskReport.created_at.desc())).all()
    return {
        "reports": [_report_view(r, full=False) for r in rows],
        "nature": report.NATURE,
        "disclaimer": report.DISCLAIMER,
    }


def get_report(db: Session, owner: str, report_id: str) -> dict:
    row = _owned(db, RiskReport, owner, report_id, "Risk report")
    return _report_view(row, artifact=_report_artifact(db, row.id))


def linkable_runs(db: Session, owner: str) -> dict:
    """The owner's completed research runs, newest first, for a report's run link."""
    rows = db.exec(
        select(ResearchRun, ResearchExperiment)
        .join(ResearchExperiment, ResearchExperiment.id == ResearchRun.experiment_id)
        .where(ResearchRun.owner == owner, ResearchRun.status == "completed")
        .order_by(ResearchRun.created_at.desc(), ResearchRun.id)
        .limit(MAX_LINKABLE_RUNS)
    ).all()
    return {
        "runs": [
            {
                "id": run.id,
                "number": run.number,
                "kind": run.kind,
                "experiment_id": experiment.id,
                "experiment_number": experiment.number,
                "experiment_title": experiment.title,
                "finished_at": run.finished_at,
                "created_at": run.created_at,
            }
            for run, experiment in rows
        ],
        "note": RUNS_NOTE,
    }


# ---------------------------------------------------------------- deletion (M13)


def _refuse_if_read(db: Session, owner: str, column, row_id: str, what: str) -> None:
    """Refuse (409) to delete an input that stored reports read, naming them."""
    ids = db.exec(
        select(RiskReport.id)
        .where(RiskReport.owner == owner, column == row_id)
        .order_by(RiskReport.created_at)
    ).all()
    if ids:
        more = f" and {len(ids) - 5} more" if len(ids) > 5 else ""
        raise HTTPException(
            409,
            f"{what} cannot be deleted: risk reports read it ({', '.join(ids[:5])}{more}). "
            "Delete those reports first.",
        )


def delete_report(db: Session, owner: str, report_id: str) -> None:
    """Delete a report and its artifact, which leaves the linked run's lineage."""
    row = _owned(db, RiskReport, owner, report_id, "Risk report")
    for artifact in artifacts.produced_by(db, artifacts.RISK_REPORT, row.id):
        db.delete(artifact)
    db.delete(row)
    labjobs.delete_for(db, labjobs.RISK_REPORT, report_id)
    db.commit()


def delete_portfolio(db: Session, owner: str, portfolio_id: str) -> None:
    """Delete a portfolio no stored report reads (409 otherwise)."""
    row = _owned(db, Portfolio, owner, portfolio_id, "Portfolio")
    _refuse_if_read(db, owner, RiskReport.portfolio_id, row.id, "This portfolio")
    db.delete(row)
    db.commit()


def delete_scenario(db: Session, owner: str, scenario_id: str) -> None:
    """Delete a scenario no stored report reads (409 otherwise)."""
    row = _owned(db, Scenario, owner, scenario_id, "Scenario")
    _refuse_if_read(db, owner, RiskReport.scenario_id, row.id, "This scenario")
    db.delete(row)
    db.commit()


def headline(results: dict) -> dict:
    """The figures a comparison lines up, keyed `section.measure.confidence`."""
    out = {}
    for method, entry in (results.get("var") or {}).get("methods", {}).items():
        for row in entry.get("risk", []) if entry.get("status") == "computed" else []:
            for measure in ("var", "es", "var_amount", "es_amount"):
                out[f"{method}.{measure}.{row['confidence']}"] = row[measure]
    mc = results.get("monte_carlo") or {}
    if mc.get("status") == "computed":
        for row in mc["risk"]:
            for measure in ("var", "es", "var_amount", "es_amount"):
                out[f"monte_carlo.{measure}.{row['confidence']}"] = row[measure]
        out["monte_carlo.loss_probability"] = mc["loss_probability"]
        out["monte_carlo.drawdown.mean"] = mc["drawdown"]["mean"]
    perf = results.get("performance") or {}
    if perf.get("status") == "computed":
        for measure in ("volatility", "max_drawdown", "sharpe", "sortino", "expected_return"):
            out[f"performance.{measure}"] = perf["portfolio"][measure]
    exposures = (results.get("portfolio") or {}).get("exposures") or {}
    for measure in ("nav", "gross", "net", "leverage"):
        if measure in exposures:
            out[f"exposure.{measure}"] = exposures[measure]
    scenario = results.get("scenario")
    if scenario:
        out["scenario.pnl"] = scenario["pnl"]
        out["scenario.return_on_nav"] = scenario["return_on_nav"]
    factor = results.get("factors") or {}
    if factor.get("status") == "computed":
        risk = factor["ex_ante_risk"]
        out["factors.systematic_share"] = risk["systematic_share"]
        out["factors.annualized_volatility"] = risk["annualized_volatility"]
        out["factors.r_squared"] = factor["estimated_exposures"]["r_squared"]
    liquid = results.get("liquidity") or {}
    if liquid.get("status") == "computed":
        totals = liquid["totals"]
        out["liquidity.expected_cost"] = totals["expected_cost"]
        out["liquidity.spread_cost"] = totals["spread_cost"]
        out["liquidity.max_days_to_liquidate"] = totals["max_days_to_liquidate"]
        for method, rows in liquid["lvar"].items():
            for row in rows:
                out[f"liquidity.lvar_amount.{method}.{row['confidence']}"] = row["lvar_amount"]
        if liquid["liquidation"].get("status") == "computed":
            for row in liquid["liquidation"]["adjusted_loss"]:
                out[f"liquidity.adjusted_loss.{row['confidence']}"] = row["loss_amount"]
    exposure = results.get("counterparty") or {}
    if exposure.get("status") == "computed":
        for measure in ("current_exposure", "epe", "cva", "cva_wrong_way", "fva"):
            if measure in exposure["totals"]:
                out[f"counterparty.{measure}"] = exposure["totals"][measure]
    return out


def compare(db: Session, owner: str, ids: list[str]) -> dict:
    """Reports side by side: which inputs they share, and every headline figure."""
    if not 2 <= len(ids) <= 5 or len(set(ids)) != len(ids):
        raise HTTPException(422, "Compare two to five distinct reports.")
    rows = [_owned(db, RiskReport, owner, i, "Risk report") for i in ids]
    lines = [headline(r.results) for r in rows]
    keys = list(dict.fromkeys(k for line in lines for k in line))

    def same(values):
        return len(set(values)) == 1

    return {
        "reports": [_report_view(r, full=False) for r in rows],
        "same": {
            "portfolio": same(r.provenance["portfolio"]["sha256"] for r in rows),
            "scenario": same((r.provenance.get("scenario") or {}).get("sha256") for r in rows),
            "config": same(r.config_sha256 for r in rows),
        },
        "rows": [{"key": k, "values": [line.get(k) for line in lines]} for k in keys],
        "nature": report.NATURE,
        "disclaimer": report.DISCLAIMER,
    }
