"""Artifact Explorer and the current environment (labs M14b).

- `GET /artifacts` lists the owner's output artifacts, newest first, filterable by kind
  (an allowlist: anything else is 422), run (its lineage, risk reports linked to it
  included) and experiment. Another owner's artifacts
  are never listed, and their ids answer 404 on every artifact route.
- `GET /artifacts/{id}` adds the provenance and links to the producer.
- `GET /artifacts/{id}/download` serves the bytes where they are kept, digested again
  against the artifact's SHA-256 on every download. A receipt (no bytes kept) and bytes
  that no longer verify are refused with 409.
- `GET /environment` reports the environment this API process would record, in the
  shape of a run's provenance, for the Reproducibility Report's drift.

Runs execute in a background job, so every test waits until no research job is pending.
"""

import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient
from quanta.db.models import Artifact, ModelVersion, ResearchRun
from quanta.db.session import engine
from quanta.domain.research import provenance
from quanta.main import app
from quanta.services import experiments
from sqlmodel import Session
from test_research_registry import API, completed, edit_run, finish, rerun

ARTIFACTS = f"{API}/artifacts"


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def listing(client, **params) -> dict:
    return ok(client.get(ARTIFACTS, params=params))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def owner_of(run_id: str) -> str:
    with Session(engine) as db:
        return db.get(ResearchRun, run_id).owner


def add_artifact(owner: str, kind: str, **fields) -> str:
    row = Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=kind,
        sha256=fields.pop("sha256", "0" * 64),
        size=fields.pop("size", 2),
        media_type=fields.pop("media_type", "application/json"),
        storage_ref=fields.pop("storage_ref", None),
        producer_kind=fields.pop("producer_kind", kind),
        producer_id=fields.pop("producer_id", str(uuid.uuid4())),
        provenance=fields.pop("provenance", {}),
    )
    artifact_id = row.id
    with Session(engine) as db:
        db.add(row)
        db.commit()
    return artifact_id


# ---------------------------------------------------------------- listing


def test_a_completed_run_lists_its_results_artifact(client):
    detail, run = completed(client, title="Explorer")
    body = listing(client)
    [item] = [a for a in body["artifacts"] if a["run_id"] == run["id"]]
    assert item["kind"] == "run_results"
    assert item["label"] == "Run results"
    assert item["sha256"] == run["provenance"]["result_sha256"]
    assert item["experiment_id"] == detail["id"]
    assert (item["producer_kind"], item["producer_id"]) == ("research_run", run["id"])
    assert item["downloadable"] is True
    assert item["media_type"] == "application/json"
    # The list stays lean: provenance is in the detail only.
    assert "provenance" not in item
    assert {"kind": "run_results", "label": "Run results", "count": 1} in body["kinds"]
    [facet] = [r for r in body["runs"] if r["run_id"] == run["id"]]
    assert facet == {
        "run_id": run["id"],
        "run_number": run["number"],
        "experiment_id": detail["id"],
        "experiment_number": detail["number"],
        "experiment_title": "Explorer",
    }
    assert body["total"] == len(body["artifacts"])


def test_filters_by_kind_run_and_experiment(client):
    detail, first = completed(client, title="Filters")
    second = finish(client, rerun(client, first["id"])["id"])
    # An exported note names the run it was written from.
    assert client.get(f"{API}/experiments/{detail['id']}/report").status_code == 200

    of_first = listing(client, run_id=first["id"])["artifacts"]
    assert {a["kind"] for a in of_first} == {"run_results", "research_note"}
    assert all(a["run_id"] == first["id"] for a in of_first)
    of_second = listing(client, run_id=second["id"])["artifacts"]
    assert [a["kind"] for a in of_second] == ["run_results"]

    notes = listing(client, kind="research_note")["artifacts"]
    assert notes and all(a["kind"] == "research_note" for a in notes)
    [note] = [a for a in notes if a["experiment_id"] == detail["id"]]
    assert note["downloadable"] is False

    both = listing(client, experiment_id=detail["id"])["artifacts"]
    assert {a["id"] for a in both} == {a["id"] for a in of_first} | {of_second[0]["id"]}
    # Newest first.
    stamps = [a["created_at"] for a in both]
    assert stamps == sorted(stamps, reverse=True)

    limited = listing(client, experiment_id=detail["id"], limit=1)
    assert len(limited["artifacts"]) == 1 and limited["total"] == 3


def test_an_unknown_kind_or_a_bad_limit_is_refused(client):
    assert client.get(ARTIFACTS, params={"kind": "ingestion_job"}).status_code == 422
    assert client.get(ARTIFACTS, params={"kind": "anything"}).status_code == 422
    assert client.get(ARTIFACTS, params={"limit": 0}).status_code == 422
    assert client.get(ARTIFACTS, params={"limit": 10_000}).status_code == 422


def test_job_records_kept_in_the_artifact_table_are_not_listed(client):
    _, run = completed(client, title="Hidden")
    job = add_artifact(owner_of(run["id"]), "ingestion_job", storage_ref="scratch:ingestion/x")
    assert job not in {a["id"] for a in listing(client)["artifacts"]}
    assert client.get(f"{ARTIFACTS}/{job}").status_code == 404
    assert client.get(f"{ARTIFACTS}/{job}/download").status_code == 404


# ---------------------------------------------------------------- ownership


def test_another_owner_sees_nothing_and_gets_404(client):
    detail, run = completed(client, title="Mine")
    [mine] = listing(client, run_id=run["id"])["artifacts"]
    with TestClient(app) as stranger:
        body = listing(stranger)
        assert body["artifacts"] == [] and body["runs"] == []
        assert listing(stranger, run_id=run["id"])["artifacts"] == []
        assert listing(stranger, experiment_id=detail["id"])["artifacts"] == []
        assert stranger.get(f"{ARTIFACTS}/{mine['id']}").status_code == 404
        assert stranger.get(f"{ARTIFACTS}/{mine['id']}/download").status_code == 404
    assert client.get(f"{ARTIFACTS}/{uuid.uuid4()}").status_code == 404
    assert client.get(f"{ARTIFACTS}/{uuid.uuid4()}/download").status_code == 404


def test_an_artifact_whose_producer_belongs_to_someone_else_is_not_served(client):
    _, run = completed(client, title="Producer")
    with TestClient(app) as stranger:
        _, theirs = completed(stranger, title="Theirs")
        # A row that claims my ownership but points at another owner's run.
        forged = add_artifact(
            owner_of(run["id"]),
            "run_results",
            sha256="1" * 64,
            storage_ref=f"researchrun:{theirs['id']}#results",
            producer_kind="research_run",
            producer_id=theirs["id"],
        )
    assert client.get(f"{ARTIFACTS}/{forged}/download").status_code == 404


# ---------------------------------------------------------------- detail


def test_the_detail_carries_provenance_and_links(client):
    detail, run = completed(client, title="Detail")
    [item] = listing(client, run_id=run["id"])["artifacts"]
    body = ok(client.get(f"{ARTIFACTS}/{item['id']}"))
    assert body["id"] == item["id"] and body["sha256"] == item["sha256"]
    lineage = body["provenance"]
    assert lineage["run_id"] == run["id"]
    assert lineage["config_sha256"] == run["provenance"]["config_sha256"]
    assert lineage["dataset"]["sha256"] == run["provenance"]["dataset"]["sha256"]
    assert body["storage_ref"] == f"researchrun:{run['id']}#results"
    assert body["links"]["experiment"] == {
        "id": detail["id"],
        "number": detail["number"],
        "title": "Detail",
    }
    assert body["links"]["run"] == {"id": run["id"], "number": run["number"], "kind": "run"}


# ---------------------------------------------------------------- download


def test_run_results_download_verifies_against_the_sha256(client):
    _, run = completed(client, title="Download")
    [item] = listing(client, run_id=run["id"])["artifacts"]
    response = client.get(f"{ARTIFACTS}/{item['id']}/download")
    assert response.status_code == 200, response.text
    assert sha256(response.content) == item["sha256"] == run["provenance"]["result_sha256"]
    assert len(response.content) == item["size"]
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers["x-content-sha256"] == item["sha256"]
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment;") and item["sha256"][:12] in disposition
    assert response.headers["content-security-policy"] == "default-src 'none'"
    assert response.json() == client.get(f"{API}/runs/{run['id']}").json()["results"]


def test_a_receipt_is_not_downloadable(client):
    detail, _ = completed(client, title="Receipt")
    assert client.get(f"{API}/experiments/{detail['id']}/report").status_code == 200
    [note] = listing(client, kind="research_note", experiment_id=detail["id"])["artifacts"]
    response = client.get(f"{ARTIFACTS}/{note['id']}/download")
    assert response.status_code == 409
    assert "receipt" in response.json()["detail"]


def test_bytes_that_no_longer_verify_are_refused(client):
    _, run = completed(client, title="Tampered")
    [item] = listing(client, run_id=run["id"])["artifacts"]
    with Session(engine) as db:
        results = db.get(ResearchRun, run["id"]).results
    # An outside write: the ORM refuses changes to a finished run.
    edit_run(run["id"], results={**results, "valid": not results["valid"]})
    response = client.get(f"{ARTIFACTS}/{item['id']}/download")
    assert response.status_code == 409
    assert "SHA-256" in response.json()["detail"]


def test_a_model_validation_report_downloads_and_verifies(client):
    _, run = completed(client, title="Model source")
    response = client.post(
        f"{API}/models",
        json={
            "name": f"Explorer {uuid.uuid4().hex[:6]}",
            "description": "",
            "version": {"run_id": run["id"], "configuration": "base"},
        },
    )
    assert response.status_code == 201, response.text
    model = response.json()
    [report] = listing(client, kind="validation_report", run_id=run["id"])["artifacts"]
    assert report["downloadable"] is True
    downloaded = client.get(f"{ARTIFACTS}/{report['id']}/download")
    assert downloaded.status_code == 200, downloaded.text
    assert sha256(downloaded.content) == report["sha256"]
    with Session(engine) as db:
        version = db.get(ModelVersion, report["producer_id"])
        assert version.model_id == model["id"]
        assert sha256(provenance.canonical(version.evaluation)) == report["sha256"]
    links = ok(client.get(f"{ARTIFACTS}/{report['id']}"))["links"]
    assert links["model"] == {"id": model["id"], "version": 1}
    assert client.delete(f"{API}/models/{model['id']}").status_code == 204


RISK = "/api/v1/risk"
ONE_ASSET = {
    "name": "Explorer book",
    "base_currency": "USD",
    "cash": 0,
    "positions": [{"id": "REF", "asset_class": "equity", "quantity": 100, "price": 100}],
    # 28 daily returns: a return history needs at least 20 periods.
    "history": {"returns": {"REF": [0.01, -0.02, 0.015, 0.003, -0.007, 0.012, -0.004] * 4}},
}


def risk_report(client, run_id: str | None) -> dict:
    held = ok(client.post(f"{RISK}/portfolios", json=ONE_ASSET), 201)
    body = {"portfolio_id": held["id"], "run_id": run_id, "config": {"methods": ["parametric"]}}
    return ok(client.post(f"{RISK}/reports", json=body), 201)


def test_a_risk_report_linked_to_a_run_joins_its_lineage(client):
    detail, run = completed(client, title="Risk lineage")
    made = risk_report(client, run["id"])
    lineage = listing(client, run_id=run["id"])
    assert [a["kind"] for a in lineage["artifacts"]] == ["risk_report", "run_results"]
    [item] = listing(client, kind="risk_report", run_id=run["id"])["artifacts"]
    assert item["id"] == made["artifact"]["id"] and item["sha256"] == made["artifact"]["sha256"]
    assert (item["run_id"], item["experiment_id"]) == (run["id"], detail["id"])
    assert item["label"] == "Risk report" and item["downloadable"] is True
    assert {"kind": "risk_report", "label": "Risk report", "count": 1} in lineage["kinds"]
    # An unlinked report is the owner's artifact but not part of the run's lineage.
    unlinked = risk_report(client, None)
    assert unlinked["artifact"]["id"] in {a["id"] for a in listing(client)["artifacts"]}
    assert unlinked["artifact"]["id"] not in {
        a["id"] for a in listing(client, run_id=run["id"])["artifacts"]
    }

    body = ok(client.get(f"{ARTIFACTS}/{item['id']}"))
    assert body["storage_ref"] == f"riskreport:{made['id']}"
    assert body["provenance"]["run_id"] == run["id"]
    assert body["links"]["risk_report"]["id"] == made["id"]
    assert body["links"]["risk_report"]["portfolio_id"] == made["portfolio_id"]
    assert body["links"]["run"]["id"] == run["id"]
    assert body["links"]["experiment"]["id"] == detail["id"]

    response = client.get(f"{ARTIFACTS}/{item['id']}/download")
    assert response.status_code == 200, response.text
    assert sha256(response.content) == item["sha256"] == response.headers["x-content-sha256"]
    document = response.json()
    assert document["results"] == made["results"] and document["config"] == made["config"]

    with TestClient(app) as stranger:
        assert listing(stranger, run_id=run["id"])["artifacts"] == []
        assert listing(stranger, kind="risk_report")["artifacts"] == []
        assert stranger.get(f"{ARTIFACTS}/{item['id']}").status_code == 404
        assert stranger.get(f"{ARTIFACTS}/{item['id']}/download").status_code == 404

    # Deleting the report takes its artifact out of the lineage.
    assert client.delete(f"{RISK}/reports/{made['id']}").status_code == 204
    assert [a["kind"] for a in listing(client, run_id=run["id"])["artifacts"]] == ["run_results"]
    assert client.get(f"{ARTIFACTS}/{item['id']}").status_code == 404


def test_a_risk_report_artifact_naming_another_owners_report_is_not_served(client):
    _, run = completed(client, title="Forged risk")
    with TestClient(app) as stranger:
        theirs = risk_report(stranger, None)
    forged = add_artifact(
        owner_of(run["id"]),
        "risk_report",
        # The owner is checked before the digest, so a 404 whatever the SHA-256 says.
        sha256="2" * 64,
        storage_ref=f"riskreport:{theirs['id']}",
        producer_id=theirs["id"],
        provenance={"run_id": run["id"]},
    )
    assert ok(client.get(f"{ARTIFACTS}/{forged}"))["links"]["risk_report"] is None
    assert client.get(f"{ARTIFACTS}/{forged}/download").status_code == 404


def test_a_kept_file_must_sit_where_its_reference_says(client):
    _, run = completed(client, title="Paths")
    owner = owner_of(run["id"])
    data = b'{"simulation":true}'
    digest = sha256(data)
    from quanta.core.config import STORAGE

    path = STORAGE / "simulations" / digest[:2] / digest
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        kept = add_artifact(
            owner,
            "market_simulation",
            sha256=digest,
            size=len(data),
            storage_ref=f"simulations/{digest[:2]}/{digest}",
        )
        response = client.get(f"{ARTIFACTS}/{kept}/download")
        assert response.status_code == 200 and response.content == data
        # A reference that leaves the store, or names other content, is never followed.
        for ref in ("simulations/../../etc/passwd", f"simulations/{digest[:2]}/{'f' * 64}"):
            odd = add_artifact(owner, "market_simulation", sha256=digest, storage_ref=ref)
            assert client.get(f"{ARTIFACTS}/{odd}/download").status_code == 409
    finally:
        path.unlink(missing_ok=True)


# ---------------------------------------------------------------- environment


@pytest.fixture
def fresh_environment():
    provenance.lineage_environment.cache_clear()
    provenance.code_revision.cache_clear()
    yield
    provenance.lineage_environment.cache_clear()
    provenance.code_revision.cache_clear()


def test_the_environment_has_the_shape_of_a_run_provenance(client):
    _, run = completed(client, title="Environment")
    current = ok(client.get(f"{API}/environment"))
    recorded = run["provenance"]
    assert set(current["environment"]) == set(recorded["environment"])
    assert current["environment"]["sha256"] == recorded["environment"]["sha256"]
    assert current["engine"] == recorded["engine"]
    assert current["runtime"] == recorded["runtime"]
    assert current["quanta_version"] == recorded["quanta_version"]
    assert current["code_revision_source"] in ("env", "git", "unknown")
    assert current["worker"] in ("embedded", "external")


def test_the_environment_reads_the_image_and_commit_variables(
    client, monkeypatch, fresh_environment
):
    monkeypatch.setenv("QUANTA_IMAGE", "quanta-backend:test")
    monkeypatch.setenv("QUANTA_GIT_COMMIT", "0123abcd")
    current = ok(client.get(f"{API}/environment"))
    assert current["environment"]["image"] == "quanta-backend:test"
    assert (current["git_commit"], current["code_revision_source"]) == ("0123abcd", "env")
