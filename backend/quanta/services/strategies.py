"""Strategies and their versions (PRD §9.2, build-queue item 4).

- A **strategy** is a name per owner (`Strategy`). It is registered with its first
  version and never changes.
- A **strategy version** is content-addressed source: per owner and name, the SHA-256 of
  the code identifies it, and a new text registers the next number (1, 2, …). A version
  is registered when a run freezes the source, as before; editing code registers
  nothing. Each records its `signature`, read from the source's syntax tree (the source
  is parsed, never run): the entry function, its arguments and the parameter names the
  code reads from its parameters argument. Versions are never updated.
- Experiments reference the version of their specification's code once it is
  registered, and runs the version they froze (`strategy_version_id`).

Every read is filtered by owner: another owner's strategy or version is a 404.
"""

from __future__ import annotations

import ast
import hashlib
import threading
import uuid

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from quanta.db.models import ResearchExperiment, ResearchRun, Strategy, StrategyVersion

ENTRY = "strategy"
OUTPUT = "signal"
_version_lock = threading.Lock()


def code_sha256(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def signature(code: str) -> dict:
    """What a strategy's source declares, from its syntax tree; the code is never run.

    `parameters` are the constant keys read as `params["name"]` or `params.get("name")`
    from the entry function's second argument, sorted. Source that does not parse has
    `parsed` false and no parameters."""
    try:
        tree = ast.parse(code)
    except SyntaxError, ValueError:
        return {"entry": None, "arguments": [], "parameters": [], "output": OUTPUT, "parsed": False}
    entry = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == ENTRY), None)
    arguments = [a.arg for a in entry.args.args] if entry else []
    holder = arguments[1] if len(arguments) > 1 else "params"
    names: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Name)
            and node.value.id == holder
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
        ):
            names.add(node.slice.value)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == holder
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            names.add(node.args[0].value)
    return {
        "entry": ENTRY if entry else None,
        "arguments": arguments,
        "parameters": sorted(names),
        "output": OUTPUT,
        "parsed": True,
    }


# ---------------------------------------------------------------- registration


def _strategy(db: Session, owner: str, name: str) -> Strategy:
    """The owner's strategy of this name, registered if new (committed)."""
    query = select(Strategy).where(Strategy.owner == owner, Strategy.name == name)
    for _ in range(5):
        found = db.exec(query).first()
        if found:
            return found
        row = Strategy(id=str(uuid.uuid4()), owner=owner, name=name)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()  # another process registered it: read it again
            continue
        db.refresh(row)
        return row
    raise HTTPException(503, "Could not register the strategy. Try again.")


def find(db: Session, owner: str, name: str, code: str) -> StrategyVersion | None:
    """The registered version of this source, or None; registers nothing."""
    return db.exec(
        select(StrategyVersion).where(
            StrategyVersion.owner == owner,
            StrategyVersion.name == name,
            StrategyVersion.sha256 == code_sha256(code),
        )
    ).first()


def register(db: Session, owner: str, name: str, code: str) -> StrategyVersion:
    """The version of this source, registered as the name's next number if new."""
    sha = code_sha256(code)
    query = select(StrategyVersion).where(
        StrategyVersion.owner == owner, StrategyVersion.name == name, StrategyVersion.sha256 == sha
    )
    # The lock covers this process; the unique constraints cover several API processes,
    # where a lost race on the version number is retried with the next number.
    with _version_lock:
        for _ in range(5):
            found = db.exec(query).first()
            if found:
                return found
            strategy = _strategy(db, owner, name)
            latest = (
                db.exec(
                    select(func.max(StrategyVersion.version)).where(
                        StrategyVersion.owner == owner, StrategyVersion.name == name
                    )
                ).one()
                or 0
            )
            row = StrategyVersion(
                id=str(uuid.uuid4()),
                owner=owner,
                name=name,
                version=latest + 1,
                sha256=sha,
                code=code,
                strategy_id=strategy.id,
                signature=signature(code),
            )
            db.add(row)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                continue
            db.refresh(row)
            return row
    raise HTTPException(503, "Could not register the strategy version. Try again.")


def owned_version(db: Session, owner: str, version_id: str) -> StrategyVersion:
    version = db.get(StrategyVersion, version_id)
    if version is None or version.owner != owner:
        raise HTTPException(404, "Strategy version not found.")
    return version


def strategy_id_of(db: Session, version: StrategyVersion) -> str | None:
    """A version's strategy: its `strategy_id`, or by owner and name for a row the 0010
    backfill has not reached (there is none once it has run)."""
    if version.strategy_id:
        return version.strategy_id
    found = db.exec(
        select(Strategy.id).where(Strategy.owner == version.owner, Strategy.name == version.name)
    ).first()
    return found


# ---------------------------------------------------------------- views


def version_view(db: Session, version: StrategyVersion, code: bool = False) -> dict:
    view = {
        "id": version.id,
        "strategy_id": strategy_id_of(db, version),
        "name": version.name,
        "version": version.version,
        "sha256": version.sha256,
        "signature": version.signature
        if version.signature is not None
        else signature(version.code),
        "created_at": version.created_at,
    }
    if code:
        view["code"] = version.code
    return view


def _versions(db: Session, strategy: Strategy) -> list[StrategyVersion]:
    return list(
        db.exec(
            select(StrategyVersion)
            .where(StrategyVersion.owner == strategy.owner, StrategyVersion.name == strategy.name)
            .order_by(StrategyVersion.version)
        ).all()
    )


def list_strategies(db: Session, owner: str) -> dict:
    rows = db.exec(
        select(Strategy).where(Strategy.owner == owner).order_by(Strategy.created_at, Strategy.id)
    ).all()
    out = []
    for strategy in rows:
        versions = _versions(db, strategy)
        latest = versions[-1] if versions else None
        out.append(
            {
                "id": strategy.id,
                "name": strategy.name,
                "created_at": strategy.created_at,
                "versions": len(versions),
                "latest": version_view(db, latest) if latest else None,
            }
        )
    return {"strategies": out}


def get_strategy(db: Session, owner: str, strategy_id: str) -> dict:
    strategy = db.get(Strategy, strategy_id)
    if strategy is None or strategy.owner != owner:
        raise HTTPException(404, "Strategy not found.")
    return {
        "id": strategy.id,
        "name": strategy.name,
        "created_at": strategy.created_at,
        "versions": [version_view(db, v) for v in _versions(db, strategy)],
    }


def get_version(db: Session, owner: str, version_id: str) -> dict:
    """One version with its code, its strategy and what references it."""
    version = owned_version(db, owner, version_id)
    experiments = db.exec(
        select(ResearchExperiment.id, ResearchExperiment.number, ResearchExperiment.title)
        .where(
            ResearchExperiment.owner == owner,
            ResearchExperiment.strategy_version_id == version.id,
        )
        .order_by(ResearchExperiment.number)
    ).all()
    runs = db.exec(
        select(func.count())
        .select_from(ResearchRun)
        .where(ResearchRun.owner == owner, ResearchRun.strategy_version_id == version.id)
    ).one()
    return {
        **version_view(db, version, code=True),
        "strategy": {"id": strategy_id_of(db, version), "name": version.name},
        "experiments": [{"id": i, "number": n, "title": t} for i, n, t in experiments],
        "runs": runs,
    }
