"""Hyperparameter studies (labs M7): queue one, run it in the worker, read its trials.

A study is a `ResearchRun` of kind `study` with its own job, so it shares the M3 queue:
the `research` rate limit, one active run per owner, the queue cap, idempotency keys,
cancellation, the run deadline, leases and recovery. Its settings are frozen as
`run.spec["study"]`, beside the experiment specification and never inside it, so no
stored digest moves. The worker calls `execute`, which runs the search
(domain/research/hpo/study.py) and writes each trial to `researchtrial` as it ends,
fenced like every worker write: only while this attempt still holds the job.

Guests run short studies only (labs M13): fewer trials and a shorter wall-time budget
than `StudySpec` allows an account (`limits`, docs/LABS_OPERATIONS.md).
"""

from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import delete as sql_delete
from sqlmodel import Session, select

from quanta.db.models import ResearchRun, ResearchTrial
from quanta.db.session import engine
from quanta.domain.research import provenance
from quanta.domain.research.hpo import study as studies
from quanta.domain.research.spec import ExperimentSpec
from quanta.execution import control as job_control
from quanta.execution import runner
from quanta.services import jobs

STUDY = "study"
TRIAL_FIELDS = (
    "number",
    "params",
    "params_sha256",
    "status",
    "value",
    "intermediate",
    "metrics",
    "feasible",
    "violations",
    "error",
    "seed",
    "wall_seconds",
    "cpu_seconds",
    "sandbox_cpu_seconds",
)


# An account gets StudySpec's own bounds; a guest gets these.
LIMITS = {"max_trials": studies.MAX_TRIALS, "max_wall_seconds": 3600}
GUEST_LIMITS = {"max_trials": 50, "max_wall_seconds": 600}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def limits(owner: str) -> dict:
    """The study bounds for this owner: guests own through the signed guest cookie."""
    return dict(GUEST_LIMITS if owner.startswith("guest:") else LIMITS)


def _within_limits(owner: str, payload: studies.StudySpec) -> None:
    caps = limits(owner)
    for field in ("max_trials", "max_wall_seconds"):
        if getattr(payload, field) > caps[field]:
            raise HTTPException(
                422,
                f"A guest study runs at most {field} = {caps[field]}. Sign in for longer "
                "studies, or lower it.",
            )


# ---------------------------------------------------------------- the request


def start(
    db: Session,
    owner: str,
    experiment_id: str,
    payload: studies.StudySpec,
    key: str | None = None,
) -> dict:
    """Queue a study of the experiment's current specification (202)."""
    from quanta.services import experiments

    exp = experiments._owned(db, owner, experiment_id)
    replayed = key and experiments._replay(db, owner, key, STUDY, experiment_id=exp.id)
    if not replayed:
        _within_limits(owner, payload)
        spec = ExperimentSpec.model_validate(exp.spec)
        try:
            space, _ = studies.prepare(spec, payload)
            frozen = payload.frozen(spec)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        if os.getenv("QUANTA_SANDBOX", "guided") == "guided":
            words = [
                name
                for name, parameter in space.items()
                if parameter.type == "categorical" and not parameter.numeric
            ]
            if words:
                raise HTTPException(
                    422,
                    f"The guided runtime passes numbers only to a strategy, so the choices of "
                    f"{words[0]} must be numbers. Encode them as numbers (0, 1, 2, …).",
                )
        replayed = experiments._enqueue(
            db, owner, exp, spec, STUDY, key=key, extra={"study": frozen}
        )
    run, job = replayed
    return experiments._run_view(run, job=job)


# ---------------------------------------------------------------- the worker


class _Trials:
    """Writes a study's trials, fenced by the job this attempt holds."""

    def __init__(self, run_id: str, experiment_id: str, owner: str, held: jobs.Claim | None):
        self.run_id, self.experiment_id, self.owner, self.held = run_id, experiment_id, owner, held

    def _owned(self, db: Session) -> None:
        if self.held is not None and jobs.owned(db, self.held) is None:
            raise job_control.Stopped("lost")

    def clear(self) -> None:
        """A retried attempt starts the study again: drop what an earlier one recorded."""
        with Session(engine) as db:
            self._owned(db)
            db.exec(sql_delete(ResearchTrial).where(ResearchTrial.run_id == self.run_id))
            db.commit()

    def record(self, row: dict) -> None:
        with Session(engine) as db:
            self._owned(db)
            db.add(
                ResearchTrial(
                    id=str(uuid.uuid4()),
                    run_id=self.run_id,
                    experiment_id=self.experiment_id,
                    owner=self.owner,
                    attempt=self.held.attempts if self.held is not None else 1,
                    created_at=_now(),
                    **{key: row[key] for key in TRIAL_FIELDS},
                )
            )
            db.commit()


def _run_batch(code: str, control: job_control.Control | None):
    """Sandbox calls in parallel on the shared pool, each measured on its own.

    A stopped job answers `{"stopped": reason}` for each call it did not finish, so the
    study can record those trials as cancelled before it stops."""
    from quanta.services import experiments

    def one(call):
        data, params = call
        started = time.perf_counter()
        try:
            if control is not None:
                control.check()
            output = runner.run(code, data, params, control=control)
        except job_control.Stopped as stopped:
            return {"stopped": stopped.reason}
        except runner.ExecutionError as error:
            output = {"error": str(error)}
        cpu = control.take_process_cpu() if control is not None else None
        output["usage"] = {"wall_seconds": time.perf_counter() - started, "cpu_seconds": cpu}
        return output

    def run_batch(calls):
        return list(experiments.SANDBOX.map(one, calls))

    return run_batch


def execute(
    *,
    run_id: str,
    experiment_id: str,
    owner: str,
    spec: ExperimentSpec,
    frozen: dict,
    bars: list[dict],
    control: job_control.Control | None,
    held: jobs.Claim | None,
    progress,
) -> tuple[dict, dict]:
    """Run a study in the worker. Returns its results and its provenance block."""
    settings = studies.StudySpec.model_validate(frozen)
    sink = _Trials(run_id, experiment_id, owner, held)
    sink.clear()

    def stop(reason: str):
        raise job_control.Stopped(reason)

    results = studies.execute(
        spec,
        settings,
        bars,
        studies.Hooks(
            run_batch=_run_batch(spec.strategy.code, control),
            record=sink.record,
            progress=progress,
            stop=stop,
        ),
    )
    return results, {
        "study_sha256": provenance.digest(frozen),
        "engine_sha256": studies.ENGINE_SHA256,
        "optimizer": results["optimizer"],
    }


def summary(results: dict) -> dict:
    best = results.get("best") or {}
    selection = best.get("selection") or {}
    return {
        "risk": None,
        "valid": None,
        "configurations": results["trials"]["total"],
        "metrics": {
            key: selection.get(key)
            for key in ("cagr", "sharpe", "max_drawdown", "turnover", "total_return")
        },
        "study": {
            "algorithm": results["algorithm"],
            "objective": results["objective"]["metric"],
            "direction": results["objective"]["direction"],
            "best_value": best.get("value"),
            "best_params": best.get("params"),
            "trials": results["trials"],
        },
    }


# ---------------------------------------------------------------- reading


def trial_view(row: ResearchTrial) -> dict:
    return {
        "number": row.number,
        "attempt": row.attempt,
        "params": row.params,
        "params_sha256": row.params_sha256,
        "status": row.status,
        "value": row.value,
        "intermediate": row.intermediate,
        "metrics": row.metrics,
        "feasible": row.feasible,
        "violations": row.violations,
        "error": row.error,
        "seed": row.seed,
        "wall_seconds": row.wall_seconds,
        "cpu_seconds": row.cpu_seconds,
        "sandbox_cpu_seconds": row.sandbox_cpu_seconds,
        "created_at": row.created_at,
    }


def trials(db: Session, owner: str, run_id: str) -> dict:
    """A study run with every trial recorded so far, in trial order."""
    from quanta.services import experiments

    run = experiments._owned_run(db, owner, run_id)
    if run.kind != STUDY:
        raise HTTPException(404, "This run is not a study.")
    experiments._settle(db, [run])
    rows = db.exec(
        select(ResearchTrial).where(ResearchTrial.run_id == run.id).order_by(ResearchTrial.number)
    ).all()
    view = experiments._run_view(run, full=True, job=jobs.for_runs(db, [run.id]).get(run.id))
    return {"run": view, "study": run.spec.get("study"), "trials": [trial_view(r) for r in rows]}


def delete_for_runs(db: Session, run_ids: list[str]) -> None:
    if run_ids:
        db.exec(sql_delete(ResearchTrial).where(ResearchTrial.run_id.in_(run_ids)))


def is_study(run: ResearchRun) -> bool:
    return run.kind == STUDY
