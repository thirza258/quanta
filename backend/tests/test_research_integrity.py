"""Research integrity (labs build-queue item 13, PRD §14 and §6.2F).

- A finished run (completed, failed or interrupted) is immutable: the ORM refuses any
  change to its row. Writes that bypass the ORM are not stopped; the tests that stand in
  for them use SQL (test_research_registry.edit_run).
- After an experiment's first result, every change to its title, specification or
  notebook is kept as an audited, numbered edit with the values before and after.
- Runs record the hardware and the installed packages beside the environment snapshot,
  so `environment_id` and rerun verdicts do not depend on them.

Runs execute in a background job, so every test waits until no research job is pending.
"""

import copy
import uuid

import pytest
from fastapi.testclient import TestClient
from quanta.contracts import ids
from quanta.core.limits import limiter
from quanta.db.models import (
    ExperimentEdit,
    ImmutableRow,
    ResearchExperiment,
    ResearchRun,
)
from quanta.db.session import engine
from quanta.domain.research import provenance
from quanta.main import app
from quanta.services import experiments
from sqlmodel import Session, select
from test_api import signup
from test_research_registry import API, completed, create, edit_run, get, patch, small_spec


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture
def client():
    limiter.records.clear()
    with TestClient(app) as test_client:
        signup(test_client)
        yield test_client


def quick(**fields) -> dict:
    return {"spec": small_spec(), **fields}


def edit_orm(run_id: str, **changes) -> None:
    with Session(engine) as db:
        row = db.get(ResearchRun, run_id)
        for key, value in changes.items():
            setattr(row, key, value)
        db.add(row)
        db.commit()


# ---------------------------------------------------------------- finished runs


@pytest.mark.parametrize("status", ["completed", "failed", "interrupted"])
def test_a_finished_run_refuses_every_change(client, status):
    _, run = completed(client, **quick(title=f"Finished {status}"))
    if status != "completed":
        edit_run(run["id"], status=status)  # an outside write, as a crash would leave it
    with pytest.raises(ImmutableRow, match=f"is {status} and immutable"):
        edit_orm(run["id"], summary={"tampered": True})
    with pytest.raises(ImmutableRow, match="status"):
        edit_orm(run["id"], status="running")
    with Session(engine) as db:
        row = db.get(ResearchRun, run["id"])
        assert row.status == status
        assert row.summary != {"tampered": True}


def test_a_live_run_still_moves_to_its_outcome():
    experiment_id = "integrity-" + uuid.uuid4().hex
    with Session(engine) as db:
        # The experiment row first: Postgres enforces researchrun's foreign key.
        db.add(
            ResearchExperiment(
                id=experiment_id,
                owner="integrity-owner",
                number=1,
                title="Integrity",
                hypothesis="A live run still moves to its outcome.",
                hypothesis_registered_at="2026-12-11T00:00:00+00:00",
                spec={},
            )
        )
        db.commit()
        row = ResearchRun(
            id=str(uuid.uuid4()),
            experiment_id=experiment_id,
            owner="integrity-owner",
            number=1,
            status="running",
            spec={},
        )
        db.add(row)
        db.commit()
        run_id = row.id
    try:
        edit_orm(run_id, heartbeat_at=1.0)
        edit_orm(run_id, status="completed", summary={"risk": "low"})
        with pytest.raises(ImmutableRow):
            edit_orm(run_id, summary={"risk": "high"})
    finally:
        with Session(engine) as db:
            db.delete(db.get(ResearchRun, run_id))
            db.commit()
            db.delete(db.get(ResearchExperiment, experiment_id))
            db.commit()


def test_a_finished_run_can_still_be_deleted_with_its_experiment(client):
    detail, run = completed(client, **quick(title="Deleted"))
    response = client.delete(f"{API}/experiments/{detail['id']}")
    assert response.status_code == 200, response.text
    with Session(engine) as db:
        assert db.get(ResearchRun, run["id"]) is None


# ---------------------------------------------------------------- audited edits


def test_edits_before_the_first_result_are_a_draft(client):
    detail = create(client, run=False, **quick(title="Draft"))
    patch(client, detail["id"], {"title": "Draft, renamed", "notebook": {"conclusion": "x"}})
    after = get(client, detail["id"])
    assert after["edits"] == {"count": 0, "items": []}


def test_edits_after_the_first_result_are_recorded_with_before_and_after(client):
    detail, run = completed(client, **quick(title="Audited"))
    spec_before = provenance.digest(detail["spec"])
    patch(client, detail["id"], {"notebook": {"conclusion": "The edge survives costs."}})
    patch(client, detail["id"], {"title": "Audited, renamed", "notebook": {"decision": "trust"}})
    changed = copy.deepcopy(detail["spec"])
    changed["costs"]["commission_bps"] = changed["costs"]["commission_bps"] + 1
    patch(client, detail["id"], {"spec": changed})

    listed = client.get(f"{API}/experiments/{detail['id']}/edits")
    assert listed.status_code == 200, listed.text
    third, second, first = listed.json()["edits"]
    assert [first["number"], second["number"], third["number"]] == [1, 2, 3]
    assert first["fields"] == ["conclusion"]
    assert first["before"] == {"conclusion": ""}
    assert first["after"] == {"conclusion": "The edge survives costs."}
    assert first["current_run_id"] == run["id"]
    assert set(second["fields"]) == {"title", "decision"}
    assert second["before"]["title"] == "Audited"
    assert second["after"] == {"title": "Audited, renamed", "decision": "trust"}
    assert third["fields"] == ["spec_sha256"]
    assert third["before"] == {"spec_sha256": spec_before}
    assert third["after"]["spec_sha256"] != spec_before

    summary = get(client, detail["id"])["edits"]
    assert summary["count"] == 3
    assert [item["number"] for item in summary["items"]] == [3, 2, 1]


def test_an_unchanged_save_records_no_edit(client):
    detail, _ = completed(client, **quick(title="Unchanged"))
    patch(client, detail["id"], {"title": "Unchanged"})
    patch(client, detail["id"], {"notebook": {}})
    assert get(client, detail["id"])["edits"]["count"] == 0


def test_an_edit_row_is_immutable(client):
    detail, _ = completed(client, **quick(title="Immutable edit"))
    patch(client, detail["id"], {"notebook": {"limitations": "One dataset."}})
    with Session(engine) as db:
        row = db.exec(
            select(ExperimentEdit).where(ExperimentEdit.experiment_id == detail["id"])
        ).one()
        row.after = {"limitations": "Rewritten later."}
        db.add(row)
        with pytest.raises(ImmutableRow):
            db.commit()


def test_edits_are_owned_and_go_with_their_experiment(client):
    detail, _ = completed(client, **quick(title="Owned edits"))
    patch(client, detail["id"], {"notebook": {"conclusion": "Recorded."}})
    limiter.records.clear()
    with TestClient(app) as other:
        signup(other)
        assert other.get(f"{API}/experiments/{detail['id']}/edits").status_code == 404
    assert client.delete(f"{API}/experiments/{detail['id']}").status_code == 200
    with Session(engine) as db:
        left = db.exec(
            select(ExperimentEdit).where(ExperimentEdit.experiment_id == detail["id"])
        ).all()
    assert left == []


# ---------------------------------------------------------------- hardware and packages


def test_a_run_records_hardware_and_packages_beside_the_environment(client):
    _, run = completed(client, **quick(title="Hardware"))
    with Session(engine) as db:
        prov = db.get(ResearchRun, run["id"]).provenance
    hardware, packages = prov["hardware"], prov["packages"]
    assert set(hardware) == {"cpu_model", "cpu_count", "memory_bytes", "memory_limit_bytes"}
    assert hardware == provenance.hardware()
    assert packages["count"] == len(packages["items"]) > 0
    assert packages["items"] == sorted(
        packages["items"], key=lambda item: item.split("==")[0].lower().replace("_", "-")
    )
    assert all("==" in item for item in packages["items"])
    assert any(item.lower().startswith("numpy==") for item in packages["items"])
    assert packages["sha256"] == provenance.digest(packages["items"])
    # Outside the snapshot: the id is the one the run would have without them.
    bare = {k: v for k, v in prov.items() if k not in ("hardware", "packages")}
    assert ids.environment_id(prov) == ids.environment_id(bare)
    assert ids.environment_id(prov) == run["environment_id"]


def test_the_current_environment_reports_hardware_and_packages(client):
    response = client.get(f"{API}/environment")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["hardware"] == provenance.hardware()
    # The live endpoint never lists the packages: count and digest only.
    installed = provenance.packages()
    assert body["packages"] == {"count": installed["count"], "sha256": installed["sha256"]}
    assert body["package_changes"] is None
    bare = {k: v for k, v in body.items() if k not in ("hardware", "packages")}
    assert body["environment_id"] == ids.environment_id(bare)


def test_package_changes_compare_one_of_the_owners_runs(client):
    _, run = completed(client, **quick(title="Package changes"))
    same = client.get(f"{API}/environment", params={"run_id": run["id"]}).json()
    assert same["package_changes"] == {"added": [], "removed": [], "changed": []}
    with Session(engine) as db:
        prov = db.get(ResearchRun, run["id"]).provenance
    items = [i for i in prov["packages"]["items"] if not i.lower().startswith("numpy==")]
    items.append("numpy==0.0.1")
    items.append("left-behind==1.0")
    edit_run(run["id"], provenance={**prov, "packages": {**prov["packages"], "items": items}})
    moved = client.get(f"{API}/environment", params={"run_id": run["id"]}).json()
    changes = moved["package_changes"]
    assert changes["removed"] == ["left-behind==1.0"]
    assert [c["name"] for c in changes["changed"]] == ["numpy"]
    assert changes["changed"][0]["from"] == "0.0.1"
    assert changes["added"] == []
    limiter.records.clear()
    with TestClient(app) as other:
        signup(other)
        refused = other.get(f"{API}/environment", params={"run_id": run["id"]})
    assert refused.status_code == 404


def test_package_changes_are_null_for_a_run_that_recorded_none(client):
    _, run = completed(client, **quick(title="No packages"))
    with Session(engine) as db:
        prov = db.get(ResearchRun, run["id"]).provenance
    edit_run(run["id"], provenance={k: v for k, v in prov.items() if k != "packages"})
    body = client.get(f"{API}/environment", params={"run_id": run["id"]}).json()
    assert body["package_changes"] is None
