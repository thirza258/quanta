"""Audited dataset restore (PRD §8.2H, build-queue item 4).

Restoring version k of a store registers a new version whose content equals version
k's: history is never rewritten. The new version says it was restored from k, and an
audit row records who restored what, when and why.

- Old versions stay as they were, byte for byte, and immutable.
- Restoring the latest version, or content equal to the latest's, is a 409: nothing to
  restore. So is a version some later version added actions or statements to, whose
  rows the restored version could not leave out.
- Another owner's dataset, or a missing version, is a 404.
- A version restored and then re-uploaded is `unchanged`; the diff of a restored
  version against its source is empty and its content is unmodified.
"""

import pytest
from fastapi.testclient import TestClient
from quanta.db.models import DatasetRestore, DatasetVersion, ImmutableRow
from quanta.db.session import engine
from quanta.main import app
from sqlmodel import Session, select
from test_data_ingestion import DATA, bar_row, completed_job, csv_rows, days, detail, raw_bars
from test_data_reach import DAYS, actions_csv, store_csv


def restore(client, dataset_id: str, number: int, status: int = 201, **body) -> dict:
    response = client.post(
        f"{DATA}/datasets/{dataset_id}/versions/{number}/restore", json=body or None
    )
    assert response.status_code == status, response.text
    return response.json()


@pytest.fixture
def three(client) -> dict:
    """A store with three bars-only versions: closes 10, 11 and 12."""
    first = completed_job(client, csv_rows(*(bar_row(d, 10) for d in days(3))), name="restorable")
    dataset_id = first["dataset_id"]
    for close in (11, 12):
        completed_job(
            client, csv_rows(*(bar_row(d, close) for d in days(3))), dataset_id=dataset_id
        )
    return detail(client, dataset_id)


def test_a_restore_is_a_new_version_with_the_old_content_and_an_audit_record(client, three):
    dataset_id = three["id"]
    before = {v["number"]: v for v in three["versions"]}
    made = restore(client, dataset_id, 1, reason="Version 2 and 3 came from a bad feed.")
    assert made["number"] == 4 and made["restored_from"]["number"] == 1
    body = detail(client, dataset_id)
    versions = {v["number"]: v for v in body["versions"]}
    assert list(versions) == [1, 2, 3, 4]
    # Old versions are unchanged: id, digest, meta and lineage.
    for number in (1, 2, 3):
        assert versions[number] == before[number] | {
            "restored_from": None,
            "content_sha256": before[number]["sha256"],
        }
    restored = versions[4]
    assert restored["version_id"] not in {v["version_id"] for v in three["versions"]}
    assert restored["content_sha256"] == versions[1]["sha256"]
    assert restored["sha256"] != versions[1]["sha256"]  # a version digest is unique
    assert restored["meta"]["bars"] == versions[1]["meta"]["bars"]
    assert restored["restored_from"] == {
        "number": 1,
        "version_id": versions[1]["version_id"],
        "sha256": versions[1]["sha256"],
        "content_sha256": versions[1]["sha256"],
    }
    lineage = restored["lineage"]
    assert lineage["previous"]["id"] == versions[3]["version_id"]
    assert lineage["restore"]["reason"] == "Version 2 and 3 came from a bad feed."
    assert lineage["steps"][0]["step"] == "restore"
    # The latest read is version 1's content again; version 3 still reads as before.
    assert raw_bars(client, dataset_id, "USR.A")[0]["close"] == 10
    assert raw_bars(client, dataset_id, "USR.A", version=3)[0]["close"] == 12
    # The audit trail: who, when, from which version, newest first.
    (audit,) = body["restores"]
    assert audit["number"] == 4 and audit["from_number"] == 1
    assert audit["version_id"] == restored["version_id"]
    assert audit["from_version_id"] == versions[1]["version_id"]
    assert audit["content_sha256"] == versions[1]["sha256"]
    assert audit["actor"] and audit["created_at"] and audit["reason"].startswith("Version 2")
    assert audit["id"] == lineage["restore"]["id"]
    # The summary reports the new latest.
    listed = client.get(f"{DATA}/datasets").json()["datasets"]
    (summary,) = [d for d in listed if d["id"] == dataset_id]
    assert summary["number"] == 4 and summary["versions"] == 4


def test_the_restored_version_diffs_empty_and_a_reupload_is_unchanged(client, three):
    dataset_id = three["id"]
    restore(client, dataset_id, 2)
    diff = client.get(f"{DATA}/datasets/{dataset_id}/diff", params={"base": 2, "target": 4})
    assert diff.status_code == 200, diff.text
    body = diff.json()
    assert body["summary"]["added"] == body["summary"]["removed"] == 0
    assert body["summary"]["changed"] == 0
    assert body["source"]["content_modified"] is False and body["source"]["modified"] is False
    against_three = client.get(
        f"{DATA}/datasets/{dataset_id}/diff", params={"base": 3, "target": 4}
    ).json()
    assert against_three["source"]["content_modified"] is True
    # Uploading version 2's file again finds the restored version, the newest with it.
    again = completed_job(
        client, csv_rows(*(bar_row(d, 11) for d in days(3))), dataset_id=dataset_id
    )
    assert again["unchanged"] is True and again["version"]["number"] == 4


def test_nothing_to_restore_is_409(client, three):
    dataset_id = three["id"]
    latest = restore(client, dataset_id, 3, status=409)
    assert "latest" in latest["detail"]
    restore(client, dataset_id, 1)
    # Version 4 holds version 1's content: restoring 1 again would change nothing.
    same = restore(client, dataset_id, 1, status=409)
    assert "already" in same["detail"]
    assert [v["number"] for v in detail(client, dataset_id)["versions"]] == [1, 2, 3, 4]
    # A version deleted before is gone; a version that never existed is a 404.
    assert client.delete(f"{DATA}/datasets/{dataset_id}/versions/2").status_code == 204
    restore(client, dataset_id, 2, status=404)
    restore(client, dataset_id, 99, status=404)
    # The restored version's source can go; the restore stays readable and audited.
    assert client.delete(f"{DATA}/datasets/{dataset_id}/versions/1").status_code == 204
    body = detail(client, dataset_id)
    assert body["restores"][0]["from_number"] == 1
    assert raw_bars(client, dataset_id, "USR.A")[0]["close"] == 10


def test_a_version_later_actions_were_added_to_is_refused(client):
    job = completed_job(client, store_csv(), name="restore-actions")
    dataset_id = job["dataset_id"]
    completed_job(
        client,
        actions_csv(f"USR.A,split,{DAYS[200]},{DAYS[190]}T12:00:00Z,2,,,,,"),
        kind="actions",
        dataset_id=dataset_id,
    )
    refused = restore(client, dataset_id, 1, status=409)
    assert "actions or statements" in refused["detail"]
    assert len(detail(client, dataset_id)["versions"]) == 2


def test_another_owner_gets_404(client, three):
    with TestClient(app) as other:
        response = other.post(f"{DATA}/datasets/{three['id']}/versions/1/restore")
        assert response.status_code == 404
    assert len(detail(client, three["id"])["versions"]) == 3
    with Session(engine) as db:
        assert not db.exec(
            select(DatasetRestore).where(DatasetRestore.dataset_id == three["id"])
        ).all()


def test_versions_and_audit_rows_are_immutable(client, three):
    dataset_id = three["id"]
    restore(client, dataset_id, 1)
    with Session(engine) as db:
        audit = db.exec(select(DatasetRestore).where(DatasetRestore.dataset_id == dataset_id)).one()
        audit.reason = "rewritten"
        db.add(audit)
        with pytest.raises(ImmutableRow):
            db.commit()
        db.rollback()
        # The source version row is the one it was.
        source = db.get(DatasetVersion, three["versions"][0]["version_id"])
        assert source.sha256 == three["versions"][0]["sha256"]
        assert source.meta == three["versions"][0]["meta"]


def test_a_long_reason_is_refused_and_deleting_the_dataset_removes_its_audit(client, three):
    dataset_id = three["id"]
    restore(client, dataset_id, 1, status=422, reason="x" * 501)
    restore(client, dataset_id, 1)
    assert client.delete(f"{DATA}/datasets/{dataset_id}").status_code == 204
    with Session(engine) as db:
        assert not db.exec(
            select(DatasetRestore).where(DatasetRestore.dataset_id == dataset_id)
        ).all()
