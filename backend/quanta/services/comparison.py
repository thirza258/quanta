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
- **Execution**: the cost assumptions and the break-even cost from the cost stress, and
  (labs M18A) the realized slippage and fill ratio of a linked market-simulator
  execution (`services/executions.py`), or "not simulated".
- **Robustness**: fold consistency, parameter stability, the deflated Sharpe ratio and
  the probability of backtest overfitting.

Labs M18A adds per-scope measures a metric dictionary cannot give, read from the run's
`results["evaluation"]` (`domain/research/evaluation.py`): the maximum drawdown's
duration and time to recovery, costs paid, and directional prediction scores (accuracy,
precision, recall, F1, AUC and calibration). A value that is undefined, not applicable
or not recorded comes with its reason in the metric's `notes`, one per column. A run
stored before the measures existed has none, and a rerun of it adds none (it repeats the
original), so its reason says to start a new run.

Lineage and versions come with each item: the experiment and its parent, the strategy
version, the dataset version, the configuration digest, costs and validation settings.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlmodel import Session

from quanta.db.models import ResearchExperiment, ResearchRun
from quanta.services import executions, studies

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
    (
        "drawdown",
        "Drawdown",
        (
            ("max_drawdown", "Maximum drawdown", "percent"),
            ("max_drawdown_duration", "Maximum drawdown duration (bars, peak to recovery)", "bars"),
            ("time_to_recovery", "Time to recovery (bars, trough to recovery)", "bars"),
        ),
    ),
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
    (
        "costs",
        "Transaction costs",
        (
            ("costs_bps_per_year", "Costs paid (bps of average equity a year)", "bps"),
            ("costs_bps_of_notional", "Costs paid (bps of traded notional)", "bps"),
        ),
    ),
    (
        "ml",
        "Directional prediction (ML)",
        (
            ("accuracy", "Accuracy (signal against the next return's sign)", "percent"),
            ("precision", "Precision (of an up move)", "percent"),
            ("recall", "Recall (of an up move)", "percent"),
            ("f1", "F1 score", "ratio"),
            ("auc", "AUC", "ratio"),
            ("brier", "Calibration (Brier score)", "ratio"),
            ("predictions", "Predictions scored (bar pairs)", "count"),
        ),
    ),
)

# Metrics read from `results["evaluation"]`, not from a scope's metric dictionary.
MEASURED = (
    "max_drawdown_duration",
    "time_to_recovery",
    "costs_bps_per_year",
    "costs_bps_of_notional",
    "accuracy",
    "precision",
    "recall",
    "f1",
    "auc",
    "brier",
    "predictions",
)
NOT_RECORDED_RUN = (
    "Not recorded: this run was stored before these measures existed. Start a new run of "
    "the experiment to measure them; a rerun repeats the original, so it adds none."
)
NOT_RECORDED_STUDY = (
    "Not recorded: this study was stored before these measures existed. Start a new "
    "study to measure them."
)
NOT_RECORDED_TRIAL = (
    "Not recorded: only a study's best trial and its Pareto-front trials are measured on "
    "their windows."
)
NO_TRADE = "Undefined: no trade in this window."
SCORE_GAP = {
    "category": "ml",
    "metrics": ["AUC", "Calibration"],
    "reason": "Strategies emit long/cash signals: AUC needs a continuous score and "
    "calibration a probability, so neither applies to these runs.",
}
SIMULATION_GAP = {
    "category": "execution",
    "metrics": ["Realized slippage", "Fill ratio"],
    "reason": "Not simulated: the research backtest fills every order at the next open with "
    "fixed costs. Link a stored market simulation to a run "
    "(POST /api/v1/research/runs/{run_id}/executions) to measure them.",
}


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


def evaluated(results: dict, arm: str = "selected") -> dict | str:
    """The measures of each scope (labs M18A), or why the run has none.

    `arm` is the configuration a run's in-sample, out-of-sample and walk-forward scopes
    show: `selected` (the train/test selection) or `base`. A study's are its best
    trial's."""
    if results.get("kind") == studies.STUDY:
        found = (results.get("best") or {}).get("evaluation")
        if found is None:
            return NOT_RECORDED_STUDY
        return {
            "full": None,
            "in_sample": found["in_sample"],
            "out_of_sample": found["out_of_sample"],
            "walk_forward": None,
        }
    found = results.get("evaluation")
    if found is None:
        return NOT_RECORDED_RUN
    return {"full": found["full"], **found[arm]}


def measured(found: dict) -> tuple[dict, dict]:
    """The MEASURED values of one scope, and the reason for each undefined one."""
    drawdown, costs, prediction = found["drawdown"], found["costs"], found["prediction"]
    values = {
        "max_drawdown_duration": drawdown["duration"],
        "time_to_recovery": drawdown["recovery"],
        "costs_bps_per_year": costs["bps_per_year"],
        "costs_bps_of_notional": costs["bps_of_notional"],
        "predictions": prediction["samples"],
        **{
            key: prediction[key]
            for key in ("accuracy", "precision", "recall", "f1", "auc", "brier")
        },
    }
    notes = {
        key: prediction["notes"][key]
        for key in ("accuracy", "precision", "recall", "f1", "auc", "brier")
        if key in prediction["notes"]
    }
    if not drawdown["recovered"]:
        notes["max_drawdown_duration"] = notes["time_to_recovery"] = (
            "Not recovered: still below its peak at the end of the window, "
            f"{drawdown['underwater']} bars after it."
        )
    if costs["bps_of_notional"] is None:
        notes["costs_bps_of_notional"] = NO_TRADE
    return values, notes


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
            ("realized_slippage_bps", "Realized slippage (bps, simulated execution)", "bps"),
            ("fill_ratio", "Fill ratio (simulated execution)", "percent"),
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


def table(db: Session, owner: str, columns: list[tuple]) -> dict:
    """The comparison of completed runs, one column each, in order.

    A column is `(run, scopes)` or `(run, scopes, measures)`. `scopes`, when given,
    replaces the run's own scopes: a model version (M8) compares the configuration it
    registered, which may be the base configuration or a study trial other than the
    best. `measures`, when given, replaces the run's own per-scope measures
    (`evaluated`) the same way; a string is the reason it has none. A run may fill
    several columns.
    """
    from quanta.services import experiments

    owners = {
        column[0].experiment_id: experiments._owned(db, owner, column[0].experiment_id)
        for column in columns
    }
    runs = [column[0] for column in columns]
    items = [_item(db, run, owners[run.experiment_id]) for run in runs]
    scoped = [
        column[1] if column[1] is not None else scopes(column[0].results) for column in columns
    ]
    measures = [
        column[2] if len(column) > 2 else evaluated(column[0].results) for column in columns
    ]
    linked = executions.for_runs(db, owner, [run.id for run in runs])
    levels, level_notes = [], []
    for run in runs:
        level, notes = run_level(run), {}
        found = linked.get(run.id)
        level["realized_slippage_bps"] = found["slippage_bps"] if found else None
        level["fill_ratio"] = found["fill_ratio"] if found else None
        if found is None:
            notes["realized_slippage_bps"] = notes["fill_ratio"] = executions.NOT_SIMULATED
        elif found["reason"]:
            notes["realized_slippage_bps"] = notes["fill_ratio"] = found["reason"]
        levels.append(level)
        level_notes.append(notes)
    cells = [_cells(found, measure) for found, measure in zip(scoped, measures)]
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
                            {scope: values[scope].get(metric) for scope, _, _ in SCOPES}
                            for values, _ in cells
                        ],
                        "notes": [
                            {
                                scope: notes[scope][metric]
                                for scope, _, _ in SCOPES
                                if metric in notes[scope]
                            }
                            for _, notes in cells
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
                        "notes": [
                            {"run": notes[metric]} if metric in notes else {}
                            for notes in level_notes
                        ],
                    }
                    for metric, text, unit in metrics
                ],
            }
        )
    unavailable = []
    if not any(
        isinstance(measure, dict)
        and any(
            (measure[scope] or {}).get("prediction", {}).get("auc") is not None
            or (measure[scope] or {}).get("prediction", {}).get("brier") is not None
            for scope, _, _ in SCOPES
        )
        for measure in measures
    ):
        unavailable.append(SCORE_GAP)
    if not linked:
        unavailable.append(SIMULATION_GAP)
    return {
        "items": items,
        "scopes": [
            {"id": scope, "label": text, "sample": sample} for scope, text, sample in SCOPES
        ],
        "categories": categories,
        "unavailable": unavailable,
    }


def _cells(found: dict, measures: dict | str) -> tuple[dict, dict]:
    """One column's values and notes, by scope: the scope's metric dictionary merged with
    its measures. A scope the run has no metrics for stays empty, without a reason."""
    values: dict = {}
    notes: dict = {}
    for scope, _, _ in SCOPES:
        metrics = found[scope]
        values[scope], notes[scope] = {}, {}
        if metrics is None:
            continue
        values[scope] = dict(metrics)
        if isinstance(measures, str):
            notes[scope] = {metric: measures for metric in MEASURED}
            continue
        if measures[scope] is None:
            continue
        extra, why = measured(measures[scope])
        values[scope].update(extra)
        notes[scope] = why
    return values, notes
