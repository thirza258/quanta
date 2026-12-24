"""Labs M13: the practical exercises of the four labs (PRD §16, §17).

The content (`content/labs/exercises.json`) is checked against the repository: every
prerequisite is a lesson of the live catalogue, every endpoint a route of this app,
every page a route of the web app, every reference a citation in a doc. One guided
exercise per lab is then run end to end: each test takes the exercise's own steps and
asserts each of its evaluation criteria, by id, so the content and the test cannot drift.
"""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest
from fastapi.routing import APIRoute
from quanta.core.config import EXERCISES_PATH, PROJECT_ROOT
from quanta.domain.catalog import CATALOG, LESSONS
from quanta.domain.marketsim.config import SimulationConfig
from quanta.domain.research.hpo.study import StudySpec
from quanta.main import app
from quanta.services import experiments, lab_exercises
from quanta.services.experiments import ExperimentCreate, RunRequest
from quanta.services.risk import ReportCreate
from test_research_registry import wait

LABS = "/api/v1/labs/exercises"
PRD_COUNTS = {"market-simulator": 7, "research-workbench": 7, "risk-lab": 7, "data-lab": 8}


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


def catalogue() -> lab_exercises.Catalogue:
    return lab_exercises.load()


def exercise(exercise_id: str) -> dict:
    return lab_exercises.get(exercise_id)


def criteria(found: dict) -> set[str]:
    return {c["id"] for c in found["evaluation_criteria"]}


def assert_criteria(found: dict, checks: dict[str, bool]) -> None:
    """Every evaluation criterion of the exercise is checked, and holds."""
    assert set(checks) == criteria(found), "the test and the exercise list different criteria"
    failed = [cid for cid, ok in checks.items() if not ok]
    assert not failed, f"{found['id']}: criteria not met: {failed}"


def fill(value, **params):
    """Replace `{name}` placeholders in a step's path, body or query."""
    if isinstance(value, str):
        return re.sub(r"\{(\w+)\}", lambda m: str(params.get(m.group(1), m.group(0))), value)
    if isinstance(value, list):
        return [fill(v, **params) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, **params) for k, v in value.items()}
    return value


def call(client, step: dict, status: int = 200, **params) -> dict:
    method, path = step["endpoint"].split(" ", 1)
    response = client.request(
        method,
        fill(path, **params),
        json=fill(step.get("body"), **params),
        params=fill(step.get("query"), **params),
    )
    assert response.status_code == status, (step["endpoint"], response.text)
    return response.json()


def endpoints(found) -> list[str]:
    named = [s.endpoint for s in found.steps if s.endpoint]
    return named + [d.endpoint for d in found.datasets]


# ---------------------------------------------------------------- the content


def test_the_catalogue_holds_every_prd_exercise_in_every_mode():
    found = catalogue()
    assert Counter(e.lab for e in found.exercises) == PRD_COUNTS
    for lab in PRD_COUNTS:
        modes = {e.mode for e in found.exercises if e.lab == lab}
        assert modes == set(lab_exercises.MODES), lab
    for item in found.exercises:
        assert all(d.synthetic is True for d in item.datasets), item.id
        assert item.learning_objectives and item.expected_outputs and item.failure_modes


def test_the_schema_file_is_the_model_schema():
    stored = json.loads(EXERCISES_PATH.with_name("exercises.schema.json").read_text())
    assert stored == lab_exercises.schema(), (
        "Regenerate it: python -m quanta.services.lab_exercises"
    )
    raw = json.loads(EXERCISES_PATH.read_text())
    assert raw["$schema"] == "./exercises.schema.json"


def test_an_incomplete_exercise_is_refused():
    raw = json.loads(EXERCISES_PATH.read_text())
    first = raw["exercises"][0]
    broken = [
        {k: v for k, v in first.items() if k != "evaluation_criteria"},
        first | {"prerequisites": ["not-a-lesson"]},
        first | {"mode": "research", "variables": []},
        first | {"mode": "challenge", "constraints": []},
        first | {"steps": [{"text": "Think."}, {"text": "Think again."}]},
        first | {"datasets": [first["datasets"][0] | {"synthetic": False}]},
        first | {"references": [{"doc": "README.md", "cite": "Quanta"}]},
    ]
    for exercise_body in broken:
        with pytest.raises(ValueError):
            lab_exercises.Exercise.model_validate(exercise_body)
    without_challenge = raw | {
        "exercises": [e for e in raw["exercises"] if e["mode"] != "challenge"]
    }
    with pytest.raises(ValueError, match="challenge"):
        lab_exercises.Catalogue.model_validate(without_challenge)


def test_prerequisites_are_lessons_and_related_courses_are_courses():
    courses = {course["id"] for course in CATALOG}
    for lab in catalogue().labs:
        assert set(lab.related_courses) <= courses, lab.id
    for item in catalogue().exercises:
        missing = [lesson for lesson in item.prerequisites if lesson not in LESSONS]
        assert not missing, (item.id, missing)


def app_routes(routes, prefix: str = ""):
    """(method, path) of every API route. This FastAPI keeps an included router as one
    entry of `app.routes` that wraps the router; older versions list its routes."""
    for route in routes:
        if isinstance(route, APIRoute):
            for method in route.methods:
                yield method, prefix + route.path
        elif hasattr(route, "original_router"):
            extra = getattr(getattr(route, "include_context", None), "prefix", "") or ""
            yield from app_routes(route.original_router.routes, prefix + extra)


def test_every_named_endpoint_is_a_route_of_the_app():
    routes = set(app_routes(app.routes))
    # The walk sees what the schema documents.
    documented = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }
    assert documented <= routes and ("GET", "/api/v1/labs/exercises") in routes
    for item in catalogue().exercises:
        for named in endpoints(item):
            method, path = named.split(" ", 1)
            assert (method, path) in routes, (item.id, named)


def _sections(navigation: str, name: str) -> list[str]:
    """The sub-paths of a lab, from its `export const <name> = [["path", "Label"], ...]`."""
    block = re.search(rf"export const {name} = \[(.*?)\] as const;", navigation, re.S)
    assert block, f"{name} is not in navigation.ts"
    return re.findall(r'\[\s*"([^"]*)"\s*,', block.group(1))


def _web_routes() -> list[str]:
    app_routes = PROJECT_ROOT / "frontend/src/app/App.tsx"
    navigation = PROJECT_ROOT / "frontend/src/app/layout/navigation.ts"
    if not (app_routes.is_file() and navigation.is_file()):
        pytest.skip("the web app's sources are not in this checkout")
    # Exact routes, and the prefixes of nested ones (`path="risk/*"`).
    paths = [
        "/" + p.removesuffix("/*") for p in re.findall(r'path="([^"]+)"', app_routes.read_text())
    ]
    text = navigation.read_text()
    for prefix, name in (("/data-lab", "dataLabSections"), ("/risk", "riskSections")):
        for sub in _sections(text, name):
            paths.append(prefix + (f"/{sub}" if sub else ""))
    # Routes nested inside a lab's own router (`simulator/markets/*`).
    nested = {"/simulator/markets": "frontend/src/features/marketsim/pages/MarketSimLab.tsx"}
    for prefix, source in nested.items():
        for sub in re.findall(r'path="([^"]+)"', (PROJECT_ROOT / source).read_text()):
            paths.append(f"{prefix}/{sub}")
    return paths


# The request model each exercise body is sent to.
BODIES = {
    "POST /api/v1/simulator/markets": SimulationConfig,
    "POST /api/v1/research/experiments": ExperimentCreate,
    "POST /api/v1/research/experiments/{experiment_id}/studies": StudySpec,
    "POST /api/v1/research/experiments/{experiment_id}/runs": RunRequest,
    "POST /api/v1/risk/reports": ReportCreate,
}


def _lost(sent, kept, path=""):
    """Keys of `sent` a model dropped: a misspelled field some models ignore."""
    if isinstance(sent, dict):
        if not isinstance(kept, dict):
            return [path]
        return [
            missing
            for key, value in sent.items()
            for missing in (
                [f"{path}.{key}"] if key not in kept else _lost(value, kept[key], f"{path}.{key}")
            )
        ]
    if isinstance(sent, list) and isinstance(kept, list):
        return [m for i, (a, b) in enumerate(zip(sent, kept)) for m in _lost(a, b, f"{path}[{i}]")]
    return []


def test_every_request_body_is_accepted_whole_by_its_route():
    checked = 0
    for item in catalogue().exercises:
        for step in item.steps:
            if step.body is None or step.endpoint in (None, "POST /api/v1/data/datasets/fixtures"):
                continue
            model = BODIES[step.endpoint]  # a new body needs its model here
            body = fill(step.body, portfolio_id="p-1", dataset_id="d-1")
            kept = model.model_validate(body).model_dump(mode="json", exclude_unset=True)
            assert not _lost(body, kept), (item.id, step.endpoint, _lost(body, kept))
            checked += 1
    assert checked >= 15


def test_every_named_page_is_a_route_of_the_web_app():
    known = set(_web_routes())
    for item in catalogue().exercises:
        for page in (s.page for s in item.steps if s.page):
            assert page in known, (item.id, page)


def test_every_reference_is_cited_in_the_repository_docs():
    for item in catalogue().exercises:
        for reference in item.references:
            text = (PROJECT_ROOT / reference.doc).read_text(encoding="utf-8")
            assert reference.cite in text, (item.id, reference.doc, reference.cite)


def test_each_lab_has_a_guided_exercise_this_module_runs_end_to_end():
    verified = {}
    for item in catalogue().exercises:
        if item.verified_by:
            path, name = item.verified_by.split("::")
            assert path == "backend/tests/test_lab_exercises.py", item.id
            assert callable(globals().get(name)), (item.id, name)
            assert item.mode == "guided", item.id
            verified[item.lab] = name
    assert set(verified) == set(PRD_COUNTS)


# ---------------------------------------------------------------- the endpoint


def test_the_exercises_are_served_read_only(client):
    listed = client.get(LABS).json()
    assert listed["synthetic"] is True and set(listed["modes"]) == {
        "guided",
        "research",
        "challenge",
    }
    assert len(listed["exercises"]) == sum(PRD_COUNTS.values()) and len(listed["labs"]) == 4
    assert "steps" not in listed["exercises"][0]
    risk = client.get(LABS, params={"lab": "risk-lab", "mode": "guided"}).json()
    assert {e["lab"] for e in risk["exercises"]} == {"risk-lab"}
    assert {e["mode"] for e in risk["exercises"]} == {"guided"}
    assert [lab["id"] for lab in risk["labs"]] == ["risk-lab"]
    full = client.get(LABS, params={"lab": "data-lab", "full": True}).json()
    assert len(full["exercises"]) == 8 and full["exercises"][0]["steps"]
    one = client.get(f"{LABS}/sim-twap").json()
    assert one["verified_by"] and one["evaluation_criteria"] and one["synthetic"] is True
    assert client.get(f"{LABS}/no-such-exercise").status_code == 404
    assert client.get(LABS, params={"lab": "no-such-lab"}).status_code == 422
    assert client.get(f"{LABS}/schema").json()["title"] == "Catalogue"
    assert client.post(LABS).status_code == 405


# ---------------------------------------------------------------- guided, end to end


def test_guided_market_simulator_twap(client):
    found = exercise("sim-twap")
    steps = found["steps"]
    defaults = call(client, steps[0])
    assert "twap" in defaults["agent_kinds"]
    config = steps[1]["body"]
    made = call(client, steps[1], status=201)
    report = call(client, steps[2], simulation_id=made["id"])
    replayed = call(client, steps[3], simulation_id=made["id"])
    [twap] = [row for row in report["execution"] if row["kind"] == "twap"]
    [agent] = [row for row in report["participants"] if row["kind"] == "twap"]
    [spec] = [a for a in config["agents"] if a["kind"] == "twap"]
    assert_criteria(
        found,
        {
            "labelled": made["simulated"] is True
            and report["simulated"] is True
            and "Simulated" in report["label"],
            "slices": agent["orders"] == spec["slices"] == 12
            and agent["submitted"] == spec["quantity"] == 3000,
            "filled": twap["filled"] == 3000 and twap["fill_rate"] == 1,
            "window": twap["arrival_time_ms"] == spec["start_s"] * 1000
            and twap["last_fill_ms"] <= spec["end_s"] * 1000,
            "decomposition": abs(
                twap["temporary_impact_bps"] - (twap["slippage_bps"] - twap["permanent_impact_bps"])
            )
            <= 1e-9,
            "replay": replayed["identical"] is True
            and replayed["replayed_sha256"] == made["result_sha256"],
        },
    )


def test_guided_research_workbench_reproduce(client):
    found = exercise("res-reproduce")
    steps = found["steps"]
    created = call(client, steps[0], status=201)
    original = wait(client, created["active_run"]["id"])
    assert original["status"] == "completed", original.get("error")
    assert call(client, steps[1], run_id=original["id"])["id"] == original["id"]
    queued = call(client, steps[2], status=202, run_id=original["id"])
    copied = wait(client, queued["id"])
    assert call(client, steps[3], run_id=copied["id"])["id"] == copied["id"]
    read = original["provenance"]["dataset"]
    verdict = copied["reproduction"]
    assert_criteria(
        found,
        {
            "kind": copied["kind"] == "reproduce" and copied["rerun_of"] == original["id"],
            "pinned": copied["spec"]["dataset_version"]["id"] == read["version_id"]
            and copied["spec"]["dataset_version"]["sha256"] == read["version_sha256"],
            "identical": verdict["verdict"] == "identical"
            and verdict["output_identical"] is True
            and verdict["changed_inputs"] == [],
            "same-result": copied["provenance"]["result_sha256"]
            == original["provenance"]["result_sha256"],
        },
    )


def test_guided_risk_lab_historical_vs_parametric(client):
    found = exercise("risk-historical-vs-parametric")
    steps = found["steps"]
    held = call(client, steps[0], status=201)
    first = call(client, steps[1], status=201, portfolio_id=held["id"])
    second = call(client, steps[2], status=201, portfolio_id=held["id"])
    compared = call(client, steps[3], report_id=first["id"], second_report_id=second["id"])
    methods = first["results"]["var"]["methods"]

    def rows(method):
        return {row["confidence"]: row for row in methods[method]["risk"]}

    both = all(
        methods[m]["status"] == "computed" and sorted(rows(m)) == [0.95, 0.99]
        for m in ("historical", "parametric")
    )
    headlines = [r["headline"] for r in compared["reports"]]
    assert_criteria(
        found,
        {
            "labelled": first["synthetic"] is True and first["nature"] == "simulated_hypothetical",
            "both-methods": both and methods["historical"]["sample"] == 756,
            "es-at-least-var": all(
                row["es"] >= row["var"]
                for m in ("historical", "parametric")
                for row in rows(m).values()
            ),
            "var-rises": all(
                rows(m)[0.99]["var"] > rows(m)[0.95]["var"] for m in ("historical", "parametric")
            ),
            "reproducible": second["config_sha256"] == first["config_sha256"]
            and second["results"]["var"] == first["results"]["var"],
            "compared": len(headlines) == 2
            and all(
                h["historical.var.0.99"] == rows("historical")[0.99]["var"]
                and h["parametric.var.0.99"] == rows("parametric")[0.99]["var"]
                for h in headlines
            ),
        },
    )


def test_guided_data_lab_index_constituents(client):
    found = exercise("data-index-constituents")
    steps = found["steps"]
    store = call(client, steps[0], status=201)
    universe = "SYN-BROAD"  # the fixture's one universe, named in the steps
    assert universe in steps[1]["text"]
    members, labelled = {}, True
    for step in steps[1:]:
        if not (step["endpoint"] or "").endswith("/universes/{universe}"):
            continue
        answer = call(client, step, dataset_id=store["id"], universe=universe)
        labelled = labelled and answer["synthetic"] is True
        members[step["query"]["as_of"]] = {m["security_id"] for m in answer["members"]}
    dates = sorted(members)
    assert_criteria(
        found,
        {
            "labelled": labelled,
            "late-listing": "syn-sec-0007" not in members["2021-03-24"]
            and "syn-sec-0007" in members["2021-03-25"],
            "delisting": "syn-sec-0005" in members["2021-09-23"]
            and "syn-sec-0005" not in members["2021-09-24"],
            "announced-removal": "syn-sec-0002" in members["2022-04-20"]
            and "syn-sec-0002" not in members["2022-04-21"],
            "counts": [len(members[d]) for d in dates] == [7, 8, 8, 7, 7, 6],
        },
    )


def test_guided_data_lab_duplicates(client):
    found = exercise("data-duplicates")
    steps = found["steps"]
    [upload] = found["datasets"]
    method, path = steps[0]["endpoint"].split(" ", 1)
    response = client.request(
        method, path, params=steps[0]["query"], content=upload["content"].encode()
    )
    assert response.status_code == 201, response.text
    job = response.json()
    dead = call(client, steps[1], job_id=job["id"])
    checked = call(client, steps[2], status=201, dataset_id=job["dataset_id"])
    dataset = client.get(f"/api/v1/data/datasets/{job['dataset_id']}").json()
    stats = job["stats"]
    [letter] = dead["dead_letters"]
    [rule] = [r for r in checked["rules"] if r["id"] == "duplicates"]
    assert_criteria(
        found,
        {
            "labelled": dataset["synthetic"] is True and checked["synthetic"] is True,
            "dropped": stats["duplicates_dropped"] == 1 and stats["accepted"] == 4,
            "conflict": dead["total"] == 1
            and letter["reason"] == "duplicate_conflict"
            and letter["row"] == 6
            and "(row 5)" in letter["message"]
            and "close" in letter["message"]
            and letter["record"]["close"] == 10.45,
            "accounted": stats["rows_read"]
            == 6
            == stats["accepted"] + stats["dead_letters"] + stats["duplicates_dropped"],
            "clean": job["state"] == "completed" and rule["status"] == "pass",
        },
    )
