"""The Pareto front of a multi-objective study (labs M14).

A trial is on the front when no other candidate is at least as good on every objective
and strictly better on one. Candidates are the complete, feasible trials whose objectives
are all defined: an infeasible trial never dominates, however good its values, because
the result constraints exist to rule it out. A configuration tried twice (a sampler may
propose the same point again) is one candidate, its earliest trial.

The sort is the plain O(n²) comparison: a study has at most 200 trials. Optuna's
`study.best_trials` gives the same set for the trials it was told; this module also
covers trials Optuna never saw as complete, such as those an infeasible run reported.
"""

from __future__ import annotations


def _oriented(values, directions) -> list[float]:
    """Values turned so that larger is better on every objective."""
    return [v if d == "maximize" else -v for v, d in zip(values, directions)]


def dominates(a, b, directions) -> bool:
    """True when `a` is at least as good as `b` on every objective and better on one."""
    a, b = _oriented(a, directions), _oriented(b, directions)
    return all(x >= y for x, y in zip(a, b)) and any(x > y for x, y in zip(a, b))


def candidates(rows: list[dict], directions) -> list[dict]:
    """Complete, feasible trials with every objective defined, one per configuration."""
    seen, out = set(), []
    for row in sorted(rows, key=lambda r: r["number"]):
        values = row.get("objective_values")
        if (
            row["status"] != "complete"
            or not row.get("feasible")
            or values is None
            or len(values) != len(directions)
            or any(v is None for v in values)
        ):
            continue
        if row["params_sha256"] in seen:
            continue
        seen.add(row["params_sha256"])
        out.append(row)
    return out


def front(rows: list[dict], directions) -> list[int]:
    """The numbers of the trials on the Pareto front, in trial order.

    `rows` carry `number`, `status`, `feasible`, `objective_values` and `params_sha256`
    (a trial's view or its stored row)."""
    pool = candidates(rows, directions)
    return [
        row["number"]
        for row in pool
        if not any(
            dominates(other["objective_values"], row["objective_values"], directions)
            for other in pool
            if other is not row
        )
    ]
