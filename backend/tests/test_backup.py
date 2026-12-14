"""Backup and restore (docs/LABS_OPERATIONS.md#backup): a restore test, not a dry run.

Each test builds its own SQLite database (migrated to head) and storage folder, so it
runs the same whatever database the rest of the suite uses.
"""

import hashlib
import io
import json
import sqlite3
import stat
import tarfile

import pytest
from quanta.db import migrations
from quanta.db.models import Artifact, DatasetVersion
from quanta.ops import backup
from quanta.services import datasets
from sqlalchemy import create_engine
from sqlmodel import Session


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture()
def state(tmp_path):
    """A storage folder holding its SQLite database, two kept blobs and a key."""
    storage = tmp_path / "storage"
    storage.mkdir()
    url = f"sqlite:///{storage}/quanta.db"
    engine = create_engine(url)
    migrations.upgrade(engine)
    snapshot, simulation = b"universe snapshot bytes", b'{"tape": []}'
    snap_sha, sim_sha = sha(snapshot), sha(simulation)
    for folder, digest, data in (
        ("datasets", snap_sha, snapshot),
        ("simulations", sim_sha, simulation),
    ):
        path = storage / folder / digest[:2] / digest
        path.parent.mkdir(parents=True)
        path.write_bytes(data)
    (storage / "jwt-secret").write_text("not-a-real-key")
    with Session(engine) as db:
        db.add(
            DatasetVersion(
                id="v1", key="owner:universe", version=1, sha256=snap_sha,
                kind=datasets.SNAPSHOT, meta={"size": len(snapshot)},
            )
        )  # fmt: skip
        db.add(
            Artifact(
                id="sim1", owner="owner", kind="market_simulation", sha256=sim_sha,
                size=len(simulation), media_type="application/json",
                storage_ref=f"simulations/{sim_sha[:2]}/{sim_sha}",
                producer_kind="market_simulation", producer_id="sim1",
            )
        )  # fmt: skip
        db.commit()
    engine.dispose()
    return {"storage": storage, "url": url, "snapshot": snap_sha, "simulation": sim_sha}


def test_a_backup_restores_to_an_identical_database_and_storage(state, tmp_path):
    archive = tmp_path / "out" / "quanta.tar.gz"
    manifest = backup.create(archive, state["storage"], state["url"])
    assert stat.S_IMODE(archive.stat().st_mode) == 0o600
    names = {f["path"] for f in manifest["files"]}
    assert backup.DATABASE in names
    assert "storage/quanta.db" not in names  # the live file is replaced by the snapshot
    assert f"storage/simulations/{state['simulation'][:2]}/{state['simulation']}" in names
    assert manifest["revision"] == migrations.head()
    assert manifest["rows"]["datasetversion"] == 1 and manifest["rows"]["artifact"] == 1

    assert backup.verify(archive) == {
        "ok": True, "problems": [], "files": len(names), "revision": migrations.head()
    }  # fmt: skip

    target = tmp_path / "restored"
    backup.restore(archive, target, None)
    for path in state["storage"].rglob("*"):
        if path.is_file() and path.name != "quanta.db":
            again = target / path.relative_to(state["storage"])
            assert again.read_bytes() == path.read_bytes(), path
    assert backup._row_counts(target / "quanta.db") == manifest["rows"]
    with sqlite3.connect(target / "quanta.db") as db:
        assert db.execute("SELECT sha256 FROM datasetversion").fetchone()[0] == state["snapshot"]
        assert db.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            migrations.head()
        )
    # The restored database opens under this code at head, with nothing to migrate.
    engine = create_engine(f"sqlite:///{target}/quanta.db")
    assert migrations.upgrade(engine) == "current"
    engine.dispose()


def test_verify_catches_changed_bytes_and_files_a_row_still_names(state, tmp_path):
    # A blob collected between the database snapshot and the storage copy.
    (state["storage"] / "datasets" / state["snapshot"][:2] / state["snapshot"]).unlink()
    archive = tmp_path / "missing.tar.gz"
    backup.create(archive, state["storage"], state["url"])
    report = backup.verify(archive)
    assert not report["ok"]
    assert report["problems"] == [
        f"storage/datasets/{state['snapshot'][:2]}/{state['snapshot']}: "
        "named by a database row but not in the archive"
    ]
    with pytest.raises(backup.BackupError, match="does not verify"):
        backup.restore(archive, tmp_path / "never", None)
    assert not (tmp_path / "never").exists()


def test_verify_catches_bytes_changed_after_the_manifest(state, tmp_path):
    good = tmp_path / "good.tar.gz"
    backup.create(good, state["storage"], state["url"])
    tampered = tmp_path / "tampered.tar.gz"
    with tarfile.open(good, "r:gz") as source, tarfile.open(tampered, "w:gz") as sink:
        for member in source.getmembers():
            data = source.extractfile(member).read()
            if member.name == "storage/jwt-secret":
                data = b"changed"
                member.size = len(data)
            sink.addfile(member, io.BytesIO(data))
    assert backup.verify(tampered)["problems"] == [
        "storage/jwt-secret: its bytes do not match the manifest"
    ]


def test_restore_refuses_a_non_empty_target_and_an_unknown_revision(state, tmp_path):
    archive = tmp_path / "quanta.tar.gz"
    backup.create(archive, state["storage"], state["url"])
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "keep").write_text("x")
    # A live database's journals, which SQLite would replay onto the restored file.
    (busy / "quanta.db-wal").write_bytes(b"junk from the replaced database")
    (busy / "quanta.db-journal").write_bytes(b"junk")
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore(archive, busy, None)
    backup.restore(archive, busy, None, force=True)
    assert (busy / "keep").read_text() == "x" and (busy / "quanta.db").is_file()
    assert not (busy / "quanta.db-wal").exists() and not (busy / "quanta.db-journal").exists()
    with sqlite3.connect(busy / "quanta.db") as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT COUNT(*) FROM artifact").fetchone()[0] == 1

    # A database from a newer release: a revision this code does not know.
    with sqlite3.connect(state["storage"] / "quanta.db") as db:
        db.execute("UPDATE alembic_version SET version_num = 'from_the_future'")
    newer = tmp_path / "newer.tar.gz"
    backup.create(newer, state["storage"], state["url"])
    with pytest.raises(backup.BackupError, match="does not know"):
        backup.restore(newer, tmp_path / "other", None)


def test_postgres_needs_pg_dump_and_the_volume_can_be_archived_alone(state, tmp_path):
    archive = tmp_path / "volume.tar.gz"
    with pytest.raises(backup.BackupError, match="pg_dump"):
        backup.create(archive, state["storage"], "postgresql+psycopg://q@localhost/q")
    manifest = backup.create(
        archive, state["storage"], "postgresql+psycopg://q@localhost/q", storage_only=True
    )
    assert manifest["database"] is None
    # Without the database there are no rows to check, so the live SQLite file is just a file.
    assert backup.verify(archive)["ok"]


def test_the_command_line_reports_with_exit_codes(state, tmp_path, capsys):
    archive = tmp_path / "cli.tar.gz"
    storage, url = str(state["storage"]), state["url"]
    assert backup.main(["create", str(archive), "--storage", storage, "--database", url]) == 0
    assert backup.main(["verify", str(archive)]) == 0
    assert "ok:" in capsys.readouterr().out
    assert backup.main(["restore", str(archive), "--storage", str(tmp_path / "r")]) == 0
    assert backup.main(["verify", str(tmp_path / "absent.tar.gz")]) == 2
    with tarfile.open(archive) as tar:
        manifest = json.loads(tar.extractfile("manifest.json").read())
    assert manifest["format"] == backup.FORMAT
    assert (
        backup.main(["create", str(tmp_path / "x.tar.gz"), "--storage", str(tmp_path / "no")]) == 2
    )


def _archive_with(path, name, data=b"x", kind=tarfile.REGTYPE, link=""):
    """A minimal archive whose one extra entry is `name`, manifest included."""
    manifest = {"format": backup.FORMAT, "revision": None, "rows": {}, "files": []}
    if kind == tarfile.REGTYPE:
        manifest["files"] = [{"path": name, "size": len(data), "sha256": sha(data)}]
    body = json.dumps(manifest).encode()
    with tarfile.open(path, "w:gz") as tar:
        info = tarfile.TarInfo(backup.MANIFEST)
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
        entry = tarfile.TarInfo(name)
        entry.type, entry.linkname = kind, link
        entry.size = len(data) if kind == tarfile.REGTYPE else 0
        tar.addfile(entry, io.BytesIO(data) if kind == tarfile.REGTYPE else None)
    return path


@pytest.mark.parametrize(
    "name",
    [
        "storage/../escape",
        "/etc/escape",
        "storage//double",
        "storage/./dot",
        "storage/",
        "storage\\..\\escape",
        "elsewhere/file",
        "storage/a/../../escape",
    ],
)
def test_restore_refuses_entry_names_that_could_leave_the_target(tmp_path, name):
    archive = _archive_with(tmp_path / "evil.tar.gz", name)
    target = tmp_path / "target"
    with pytest.raises(backup.BackupError, match="unexpected archive entry"):
        backup.restore(archive, target, f"sqlite:///{tmp_path}/db.sqlite")
    assert not (tmp_path / "escape").exists()


def test_restore_refuses_links_in_the_archive_and_in_the_target(tmp_path):
    archive = _archive_with(tmp_path / "link.tar.gz", "storage/x", kind=tarfile.SYMTYPE, link="/")
    with pytest.raises(backup.BackupError, match="unexpected archive entry"):
        backup.restore(archive, tmp_path / "t1", None)

    outside = tmp_path / "outside"
    outside.mkdir()
    target = tmp_path / "t2"
    target.mkdir()
    (target / "datasets").symlink_to(outside, target_is_directory=True)
    archive = _archive_with(tmp_path / "plain.tar.gz", "storage/datasets/blob")
    with pytest.raises(backup.BackupError, match="symbolic link"):
        backup.restore(archive, target, None, force=True)
    assert list(outside.iterdir()) == []

    target = tmp_path / "t3"
    target.mkdir()
    (target / "blob").symlink_to(outside / "planted")
    archive = _archive_with(tmp_path / "file.tar.gz", "storage/blob")
    with pytest.raises(backup.BackupError, match="symbolic link"):
        backup.restore(archive, target, None, force=True)
    assert not (outside / "planted").exists()
