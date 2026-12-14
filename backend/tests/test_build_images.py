"""scripts/build-images.sh passes the checkout's commit to the image build.

Runs the script in a throwaway git repository with a stub `docker` on PATH that
records the environment it was given, so no Docker is needed.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "build-images.sh"

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None or shutil.which("sh") is None, reason="needs git and sh"
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture()
def repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, repo / "scripts" / "build-images.sh")
    (repo / "README").write_text("one\n")
    git(repo, "init", "-q")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", ".")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "c")
    stub = tmp_path / "bin"
    stub.mkdir()
    record = tmp_path / "docker-env"
    (stub / "docker").write_text(
        f'#!/bin/sh\nprintf "%s|%s|%s\\n" "$QUANTA_GIT_COMMIT" "$QUANTA_IMAGE" "$*" > "{record}"\n'
    )
    (stub / "docker").chmod(0o755)
    return repo, stub, record


def run(repo, stub, **env):
    environ = {**os.environ, "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}", **env}
    if "QUANTA_IMAGE" not in env:
        environ.pop("QUANTA_IMAGE", None)
    return subprocess.run(
        ["sh", str(repo / "scripts" / "build-images.sh"), "api"],
        capture_output=True,
        text=True,
        env=environ,
    )


def test_the_build_records_the_commit_and_tags_the_image(repo):
    repo, stub, record = repo
    done = run(repo, stub)
    assert done.returncode == 0, done.stderr
    head = git(repo, "rev-parse", "HEAD")
    commit, image, args = record.read_text().strip().split("|")
    assert commit == head
    assert image == f"quanta-backend:{head[:12]}"
    assert args == "compose build api"
    run(repo, stub, QUANTA_IMAGE="registry.example/quanta-api:1.0")
    assert record.read_text().split("|")[1] == "registry.example/quanta-api:1.0"


def test_a_dirty_checkout_is_refused_unless_allowed_and_then_marked(repo):
    repo, stub, record = repo
    (repo / "README").write_text("changed\n")
    refused = run(repo, stub)
    assert refused.returncode == 1 and "uncommitted changes" in refused.stderr
    assert not record.exists()
    allowed = run(repo, stub, QUANTA_ALLOW_DIRTY="1")
    assert allowed.returncode == 0
    assert record.read_text().split("|")[0] == git(repo, "rev-parse", "HEAD") + "-dirty"
