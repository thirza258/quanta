"""Experiment comparison (labs M7): two or more completed runs side by side.

Each item is one completed run: an experiment's current run, a rerun, a reproduction or
a study. The comparison reads only what the runs stored, so every number equals the
run's own results. It shows the PRD §6.2 D categories that exist today:

- **Return, risk, drawdown, trading**: headline metrics in up to four scopes, each
  labelled in or out of sample:
  - `full`: the base configuration over the whole history (`results.headline`);
  - `in_sample`: the configuration selected on the in-sample window (the train/test
    split's `selected.in_sample`, or a study's best trial on its validation window);
  - `out_of_sample`: that configuration on the untouched test window;
  - `walk_forward`: the stitched walk-forward out-of-sample account.
- **Execution**: the cost assumptions and the break-even cost from the cost stress.
- **Robustness**: fold consistency, parameter stability, the deflated Sharpe ratio and
  the probability of backtest overfitting.

Lineage and versions come with each item: the experiment and its parent, the strategy
version, the dataset version, the configuration digest, costs and validation settings.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlmodel import Session

from quanta.db.models import ResearchExperiment, ResearchRun
from quanta.services import studies

MAX_ITEMS = 8

SCOPES = (
    ("full", "Full history (base configuration)", "full"),
    ("in_sample", "In sample (selected configuration)", "in"),
    ("out_of_sample", "Out of sample (selected configuration)", "out"),
    ("walk_forward", "Walk-forward out of sample (stitched)", "out"),
)

SCOPED = (
    (
        "return",
        "Return",
        (
            ("total_return", "Total return", "percent"),
            ("cagr", "CAGR (annualized return)", "percent"),
        ),
    ),
    (
        "risk",
        "Risk",
        (
            ("volatility", "Volatility", "percent"),
            ("sharpe", "Sharpe ratio", "ratio"),
            ("sortino", "Sortino ratio", "ratio"),
            ("calmar", "Calmar ratio", "ratio"),
        ),
    ),
    ("drawdown", "Drawdown", (("max_drawdown", "Maximum drawdown", "percent"),)),
    (
        "trading",
        "Trading",
        (
            ("win_rate", "Win rate", "percent"),
            ("turnover", "Turnover (times per year)", "number"),
            ("profit_factor", "Profit factor", "ratio"),
            ("trades", "Trades", "count"),
            ("exposure", "Exposure", "percent"),
        ),
    ),
)

UNAVAILABLE = (
    {
        "category": "drawdown",
        "metrics": ["Drawdown duration", "Recovery time"],
        "reason": "Runs store a downsampled equity curve, so durations are not exact.",
    },
    {
        "category": "execution",
        "metrics": ["Slippage paid", "Fill ratio"],
        "reason": "The research backtest fills every order at the next open with fixed costs.",
    },
    {
        "category": "ml",
        "metrics": ["Accuracy", "Precision", "Recall", "F1", "AUC", "Calibration"],
        "reason": "Strategies are signal rules, not fitted models.",
    },
)


def _completed(section: dict | None) -> dict | None:
    return section if section and section.get("status") == "completed" else None


def scopes(results: dict) -> dict:
    """The metric dictionaries of each scope; None where the run has none."""
    if results.get("kind") == studies.STUDY:
        best = results.get("best") or {}
        return {
            "full": None,
            "in_sample": best.get("selection"),
            "out_of_sample": best.get("out_of_sample"),
            "walk_forward": None,
        }
    split = _completed(results["validation"].get("train_test"))
    walk = _completed(results["validation"].get("walk_forward"))
    return {
        "full": results["headline"]["metrics"],
        "in_sample": split["selected"]["in_sample"] if split else None,
        "out_of_sample": split["selected"]["out_of_sample"] if split else None,
        "walk_forward": walk["aggregate"]["out_of_sample"] if walk else None,
    }


def run_level(run: ResearchRun) -> dict:
    """Execution and robustness figures, one per run."""
    results = run.results
    costs = run.spec["experiment"]["costs"]
    out = {
        "commission_bps": costs["commission_bps"],
        "slippage_bps": costs["slippage_bps"],
        "break_even_bps": None,
        "fold_consistency": None,
        "parameter_stability": None,
        "deflated_sharpe": None,
        "pbo": None,
    }
    if results.get("kind") == studies.STUDY:
        # Labs M14: a study's diagnostics over its own trials, when it has them.
        found = results.get("diagnostics") or {}
        deflated = _completed(found.get("deflated_sharpe"))
        pbo = _completed(found.get("pbo"))
        out["deflated_sharpe"] = deflated["dsr"] if deflated else None
        out["pbo"] = pbo["pbo"] if pbo else None
        return out
    out["break_even_bps"] = results["robustness"]["costs"].get("break_even_bps")
    walk = _completed(results["validation"].get("walk_forward"))
    if walk and walk["folds"]:
        out["fold_consistency"] = walk["aggregate"]["positive_folds"] / len(walk["folds"])
    out["parameter_stability"] = (results["robustness"]["surface"].get("stability") or {}).get(
        "score"
    )
    deflated = _completed(results["diagnostics"].get("deflated_sharpe"))
    pbo = _completed(results["diagnostics"].get("pbo"))
    out["deflated_sharpe"] = deflated["dsr"] if deflated else None
    out["pbo"] = pbo["pbo"] if pbo else None
    return out


RUN_LEVEL = (
    (
        "execution",
        "Execution",
        (
            ("commission_bps", "Commission (bps per fill)", "bps"),
            ("slippage_bps", "Slippage (bps per fill)", "bps"),
            ("break_even_bps", "Break-even cost (bps per fill)", "bps"),
        ),
    ),
    (
        "robustness",
        "Robustness",
        (
            ("fold_consistency", "Fold consistency (positive out-of-sample folds)", "percent"),
            ("parameter_stability", "Parameter stability (0–100)", "number"),
            ("deflated_sharpe", "Deflated Sharpe ratio (probability)", "percent"),
            ("pbo", "Probability of backtest overfitting", "percent"),
        ),
    ),
)


def _item(db: Session, run: ResearchRun, exp: ResearchExperiment) -> dict:
    from quanta.services import experiments

    prov = run.provenance or {}
    dataset = prov.get("dataset") or {}
    frozen = run.spec["experiment"]
    parent, _ = experiments._lineage(db, exp)
    study = run.spec.get("study")
    return {
        "run_id": run.id,
        "run_number": run.number,
        "kind": run.kind,
        "rerun_of": run.rerun_of,
        "finished_at": run.finished_at,
        "experiment": {"id": exp.id, "number": exp.number, "title": exp.title},
        "parent": parent,
        "strategy": run.spec["strategy"],
        "dataset": {
            "key": dataset.get("key"),
            "version": dataset.get("version"),
            "version_id": dataset.get("version_id"),
            "label": dataset.get("label"),
            "sha256": dataset.get("sha256"),
        },
        "config_sha256": prov.get("config_sha256"),
        "result_sha256": prov.get("result_sha256"),
        "costs": frozen["costs"],
        "validation": frozen["validation"],
        "parameters": frozen["strategy"]["base"],
        "study": None
        if study is None
        else {
            "algorithm": study["algorithm"],
            "objective": study["objective"],
            "seed": study["seed"],
            "best_params": ((run.results or {}).get("best") or {}).get("params"),
        },
    }


def compare(db: Session, owner: str, run_ids: list[str], experiment_ids: list[str]) -> dict:
    from quanta.services import experiments

    runs: list[ResearchRun] = []
    for experiment_id in experiment_ids:
        exp = experiments._owned(db, owner, experiment_id)
        current = experiments._current(experiments._runs(db, exp.id))
        if current is None:
            raise HTTPException(
                409, f"Experiment {exp.number} has no completed run to compare yet."
            )
        runs.append(db.get(ResearchRun, current.id))
    for run_id in run_ids:
        runs.append(experiments._owned_run(db, owner, run_id))
    unique = list({run.id: run for run in runs}.values())
    if not 2 <= len(unique) <= MAX_ITEMS:
        raise HTTPException(422, f"Compare between 2 and {MAX_ITEMS} distinct runs.")
    experiments._settle(db, unique)
    for run in unique:
        if run.status != "completed" or run.results is None:
            raise HTTPException(
                409, f"Run {run.number} has not completed, so it cannot be compared."
            )
    return table(db, owner, [(run, None) for run in unique])


def table(db: Session, owner: str, columns: list[tuple[ResearchRun, dict | None]]) -> dict:
    """The comparison of completed runs, one column each, in order.

    A column's second element, when given, replaces the run's own scopes: a model
    version (M8) compares the configuration it registered, which may be the base
    configuration or a study trial other than the best. A run may fill several columns.
    """
    from quanta.services import experiments

    owners = {
        run.experiment_id: experiments._owned(db, owner, run.experiment_id) for run, _ in columns
    }
    items = [_item(db, run, owners[run.experiment_id]) for run, _ in columns]
    scoped = [found if found is not None else scopes(run.results) for run, found in columns]
    levels = [run_level(run) for run, _ in columns]
    categories = []
    for category, label, metrics in SCOPED:
        categories.append(
            {
                "id": category,
                "label": label,
                "scoped": True,
                "metrics": [
                    {
                        "id": metric,
                        "label": text,
                        "unit": unit,
                        "values": [
                            {
                                scope: (found[scope] or {}).get(metric)
                                if found[scope] is not None
                                else None
                                for scope, _, _ in SCOPES
                            }
                            for found in scoped
                        ],
                    }
                    for metric, text, unit in metrics
                ],
            }
        )
    for category, label, metrics in RUN_LEVEL:
        categories.append(
            {
                "id": category,
                "label": label,
                "scoped": False,
                "metrics": [
                    {
                        "id": metric,
                        "label": text,
                        "unit": unit,
                        "values": [{"run": level[metric]} for level in levels],
                    }
                    for metric, text, unit in metrics
                ],
            }
        )
    return {
        "items": items,
        "scopes": [
            {"id": scope, "label": text, "sample": sample} for scope, text, sample in SCOPES
        ],
        "categories": categories,
        "unavailable": list(UNAVAILABLE),
    }
