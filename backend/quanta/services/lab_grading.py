"""Automatic grading of challenge exercises against the learner's own results (PRD §16).

A challenge's evaluation criteria may carry a `check` (services/lab_exercises.Check): a
declarative assertion over a result the learner owns, a market simulation, a research
run or a risk report. `evaluate` loads each linked result through the owner-scoped
services, so a link to someone else's result is a 404 like any other read, applies
every check and keeps the outcome as an `exercise_evaluation` artifact: a submission has
a dated record of what was linked and what each criterion found.

A criterion without a check (a write-up, a judgement about a report) comes back as
`self`, for the learner to assess against the text. It never counts as passed: the
overall status says only what the checks established.

Statuses of a checked criterion:
- `pass`: every linked result of its source (and role) satisfies the check;
- `fail`: at least one does not, or the value it reads is absent;
- `missing`: fewer results of that source and role were linked than the check needs.

The evaluation's status is `passed` when every checked criterion passes, `failed` when
any fails, and `incomplete` otherwise (a check is missing its links).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import uuid
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from quanta.db.models import Artifact
from quanta.services import experiments, lab_exercises, market_sim, risk

KIND = "exercise_evaluation"
PRODUCER = "lab_exercise"
MAX_LINKS = 20
MAX_LISTED = 50
_PART = re.compile(r"([A-Za-z0-9_]+)(?:\[(\*|\d+|[A-Za-z0-9_]+=[^\]]+)\])?")
# A dot inside a selector ([confidence=0.99]) does not separate parts.
_DOT = re.compile(r"\.(?![^\[\]]*\])")


class Link(BaseModel):
    """A result the learner submits: its kind, its id and, optionally, the role it plays
    in the exercise (a check can read only `tuning` or `reported` runs, for example)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source: Literal["simulation", "run", "risk_report"]
    id: str = Field(min_length=1, max_length=64)
    role: str | None = Field(None, pattern=lab_exercises.SLUG, max_length=40)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    links: list[Link] = Field(min_length=1, max_length=MAX_LINKS)


def resolve(document, path: str) -> list:
    """The values at `path` in a JSON document; [*] and [field=value] may select many."""
    values = [document]
    for part in _DOT.split(path):
        name, selector = _PART.fullmatch(part).groups()
        found = []
        for value in values:
            if not isinstance(value, dict) or name not in value:
                continue
            item = value[name]
            if selector is None:
                found.append(item)
            elif selector == "*" and isinstance(item, dict):
                found.extend(item.values())
            elif not isinstance(item, list):
                continue
            elif selector == "*":
                found.extend(item)
            elif selector.isdigit():
                found.extend(item[int(selector) : int(selector) + 1])
            else:
                key, wanted = selector.split("=", 1)
                found.extend(x for x in item if isinstance(x, dict) and str(x.get(key)) == wanted)
        values = found
    return values


def _without(document, path: str):
    """A copy of `document` without the parts `path` selects. A selector on the last
    part removes the matching list items; a plain last part removes the key."""
    document = copy.deepcopy(document)
    parts = _DOT.split(path)
    holders = [document]
    for part in parts[:-1]:
        name, selector = _PART.fullmatch(part).groups()
        nxt = []
        for holder in holders:
            if not isinstance(holder, dict) or name not in holder:
                continue
            item = holder[name]
            if selector is None:
                nxt.append(item)
            elif isinstance(item, list):
                nxt.extend(x for x in item if _selected(x, item, selector))
        holders = nxt
    name, selector = _PART.fullmatch(parts[-1]).groups()
    for holder in holders:
        if not isinstance(holder, dict) or name not in holder:
            continue
        if selector is None:
            del holder[name]
        elif isinstance(holder[name], list):
            items = holder[name]
            holder[name] = [x for x in items if not _selected(x, items, selector)]
    return document


def _selected(item, items, selector: str) -> bool:
    if selector == "*":
        return True
    if selector.isdigit():
        index = int(selector)
        return index < len(items) and items[index] is item
    key, wanted = selector.split("=", 1)
    return isinstance(item, dict) and str(item.get(key)) == wanted


def _differences(left, right, prefix: str = "") -> list[str]:
    """The dotted keys at which two JSON values differ (lists compare whole)."""
    if isinstance(left, dict) and isinstance(right, dict):
        out = []
        for key in sorted(left.keys() | right.keys(), key=str):
            where = f"{prefix}.{key}" if prefix else str(key)
            if key not in left or key not in right:
                out.append(where)
            else:
                out += _differences(left[key], right[key], where)
        return out
    return [] if _canonical(left) == _canonical(right) else [prefix or "(value)"]


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _load(db: Session, owner: str, link: Link) -> dict:
    """The linked result as one document, read through its owner-scoped service."""
    if link.source == "simulation":
        detail = market_sim.get(db, owner, link.id)
        return {
            "id": detail["id"],
            "seed": detail["seed"],
            "stopped": detail["stopped"],
            "config": detail["config"],
            "analytics": market_sim.report(db, owner, link.id),
        }
    if link.source == "run":
        return experiments.get_run(db, owner, link.id)
    return risk.get_report(db, owner, link.id)


def _short(values: list) -> list:
    return [v if _number(v) or v is None or isinstance(v, (str, bool)) else "…" for v in values][
        :10
    ]


def _check_one(check: lab_exercises.Check, doc: dict) -> tuple[bool, str]:
    """A per-result check (le, ge, eq, is_null, exists, sum_close) on one document."""
    values = resolve(doc, check.path)
    if check.op == "exists":
        return bool(values), f"{check.path} {'is present' if values else 'is absent'}"
    if check.op == "count_ge":
        count = sum(1 for v in values if v is not None)
        return count >= check.value, f"{check.path}: {count} value(s) (needs ≥ {check.value})"
    if not values:
        return False, f"{check.path} is absent"
    if check.op == "is_null":
        return all(v is None for v in values), f"{check.path} = {_short(values)}"
    if check.op == "eq":
        ok = all(v == check.value for v in values)
        return ok, f"{check.path} = {_short(values)} (expected {check.value!r})"
    if check.op == "gt_path":
        others = resolve(doc, check.other)
        if not others or not _number(others[0]) or not all(_number(v) for v in values):
            return False, f"{check.path} or {check.other} is absent or not numeric"
        bound = others[0]
        return all(v > bound for v in values), (
            f"{check.path} = {_short(values)}; {check.other} = {bound:.10g}"
        )
    if check.op in ("le", "ge"):
        if not all(_number(v) for v in values):
            return False, f"{check.path} = {_short(values)} is not a number"
        ok = all(v <= check.value if check.op == "le" else v >= check.value for v in values)
        sign = "≤" if check.op == "le" else "≥"
        return ok, f"{check.path} = {_short(values)} (needs {sign} {check.value})"
    # sum_close
    totals = resolve(doc, check.total)
    if not totals or not _number(totals[0]) or not all(_number(v) for v in values):
        return False, f"{check.path} or {check.total} is absent or not numeric"
    total, summed = totals[0], math.fsum(values)
    ok = abs(summed - total) <= check.tolerance * max(1.0, abs(total))
    return ok, f"sum of {len(values)} values = {summed:.10g}; {check.total} = {total:.10g}"


def _grade(check: lab_exercises.Check, linked: list[tuple[Link, dict]]) -> dict:
    mine = [(link, doc) for link, doc in linked if link.source == check.source]
    scoped = [(link, doc) for link, doc in mine if check.role is None or link.role == check.role]
    if check.op == "disjoint":
        others = [(link, doc) for link, doc in mine if link.role == check.other_role]
        if not scoped or not others:
            return {
                "status": "missing",
                "detail": f"Link {check.source} results with roles {check.role} and "
                f"{check.other_role}.",
            }
        left = {_canonical(v) for _, doc in scoped for v in resolve(doc, check.path)}
        right = {_canonical(v) for _, doc in others for v in resolve(doc, check.path)}
        shared = sorted(left & right)
        return {
            "status": "pass" if not shared else "fail",
            "detail": f"{check.path}: {len(left)} {check.role} and {len(right)} "
            f"{check.other_role} values; shared: {shared[:10] or 'none'}",
        }
    if len(scoped) < check.min_links:
        role = f" with role {check.role}" if check.role else ""
        return {
            "status": "missing",
            "detail": f"Link at least {check.min_links} {check.source} result(s){role}; "
            f"{len(scoped)} linked.",
        }
    if check.op == "same":
        seen = set()
        for _, doc in scoped:
            values = resolve(doc, check.path)
            if check.fields:
                values = [
                    {f: v.get(f) for f in check.fields} if isinstance(v, dict) else v
                    for v in values
                ]
            seen.add(_canonical(values))
        return {
            "status": "pass" if len(seen) == 1 and seen != {"[]"} else "fail",
            "detail": f"{check.path}{' ' + str(check.fields) if check.fields else ''} takes "
            f"{len(seen)} distinct value(s) across {len(scoped)} results",
        }
    if check.op == "distinct":
        seen = [_canonical(resolve(doc, check.path)) for _, doc in scoped]
        repeated = len(seen) - len(set(seen))
        return {
            "status": "pass" if not repeated and "[]" not in seen else "fail",
            "detail": f"{check.path}: {len(set(seen))} distinct value(s) across "
            f"{len(scoped)} results",
        }
    if check.op == "differ_only_in":

        def kept(doc):
            value = (resolve(doc, check.path) or [None])[0]
            for allowed in check.allowed:
                value = _without({"_": value}, "_." + allowed)["_"]
            return value

        base = kept(scoped[0][1])
        stray = sorted({d for _, doc in scoped[1:] for d in _differences(base, kept(doc))})
        return {
            "status": "pass" if not stray else "fail",
            "detail": f"{check.path} also differs at {stray[:10]}"
            if stray
            else f"{check.path} is identical apart from {check.allowed}",
        }
    results = []
    for link, doc in scoped:
        ok, detail = _check_one(check, doc)
        results.append((ok, f"{link.source} {link.id}: {detail}"))
    return {
        "status": "pass" if all(ok for ok, _ in results) else "fail",
        "detail": "; ".join(d for _, d in results)[:1200],
    }


def evaluate(db: Session, owner: str, exercise_id: str, submission: Submission) -> dict:
    """Grade a challenge against the owner's linked results and keep the evaluation."""
    found = next((e for e in lab_exercises.load().exercises if e.id == exercise_id), None)
    if found is None:
        raise HTTPException(404, "Exercise not found.")
    if found.mode != "challenge":
        raise HTTPException(422, "Only challenge exercises are graded against results.")
    keys = [(link.source, link.id, link.role) for link in submission.links]
    if len(set(keys)) != len(keys):
        raise HTTPException(422, "A result is linked twice with the same role.")
    cache: dict[tuple[str, str], dict] = {}
    linked = []
    for link in submission.links:
        if (link.source, link.id) not in cache:
            cache[(link.source, link.id)] = _load(db, owner, link)
        linked.append((link, cache[(link.source, link.id)]))
    criteria = []
    for criterion in found.evaluation_criteria:
        row = {"id": criterion.id, "text": criterion.text}
        if criterion.check is None:
            row |= {"status": "self", "detail": "Assess this criterion yourself."}
        else:
            row |= {"check": criterion.check.model_dump(exclude_none=True)}
            row |= _grade(criterion.check, linked)
        criteria.append(row)
    checked = [c for c in criteria if c["status"] != "self"]
    if any(c["status"] == "fail" for c in checked):
        status = "failed"
    elif checked and all(c["status"] == "pass" for c in checked):
        status = "passed"
    else:
        status = "incomplete"
    evaluation = {
        "id": str(uuid.uuid4()),
        "exercise_id": found.id,
        "lab": found.lab,
        "catalogue_version": lab_exercises.load().version,
        "status": status,
        "links": [link.model_dump(exclude_none=True) for link in submission.links],
        "criteria": criteria,
        "counts": {
            s: sum(1 for c in criteria if c["status"] == s)
            for s in ("pass", "fail", "missing", "self")
        },
        "synthetic": True,
        "note": "Graded against simulated and synthetic results; not a measure of real "
        "trading skill. Criteria marked self are not graded.",
    }
    data = _canonical({**evaluation, "owner": owner}).encode()
    row = Artifact(
        id=evaluation["id"],
        owner=owner,
        kind=KIND,
        sha256=hashlib.sha256(data).hexdigest(),
        size=len(data),
        media_type="application/json",
        storage_ref=None,  # the evaluation is the provenance itself
        producer_kind=PRODUCER,
        producer_id=found.id,
        provenance=evaluation,
    )
    db.add(row)
    db.commit()
    return evaluation | {"created_at": row.created_at}


def evaluations(db: Session, owner: str, exercise_id: str) -> dict:
    """The owner's evaluations of one exercise, newest first."""
    lab_exercises.get(exercise_id)  # 404 for an unknown exercise
    rows = db.exec(
        select(Artifact)
        .where(
            Artifact.owner == owner,
            Artifact.kind == KIND,
            Artifact.producer_kind == PRODUCER,
            Artifact.producer_id == exercise_id,
        )
        .order_by(Artifact.created_at.desc())
        .limit(MAX_LISTED)
    ).all()
    return {
        "exercise_id": exercise_id,
        "evaluations": [r.provenance | {"created_at": r.created_at} for r in rows],
    }
