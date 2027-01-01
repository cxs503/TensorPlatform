import importlib.util
import subprocess
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "ops/taskplane/tp_pusher.py"
spec = importlib.util.spec_from_file_location("tp_pusher_local_git", SOURCE)
pusher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pusher)


def run(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    run(tmp_path, "init", "-q")
    run(tmp_path, "config", "user.name", "Local Test")
    run(tmp_path, "config", "user.email", "test@example.invalid")
    (tmp_path / "source.py").write_text("x = 1\n")
    run(tmp_path, "add", ".")
    run(tmp_path, "commit", "-qm", "base")
    run(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    return tmp_path


def test_clean_delta(repo):
    base, diffs = pusher._local_delta(repo, "main", 1, "test")
    assert base == run(repo, "rev-parse", "HEAD")
    assert diffs == []


def test_dirty_delta_is_committed(repo):
    (repo / "source.py").write_text("x = 2\n")
    base, diffs = pusher._local_delta(repo, "main", 1, "test")
    assert base != run(repo, "rev-parse", "HEAD")
    assert diffs == ["M\tsource.py"]
    assert run(repo, "status", "--porcelain") == ""


def test_failed_commit_never_becomes_empty_delta(repo):
    hook = repo / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    old = run(repo, "rev-parse", "HEAD")
    (repo / "source.py").write_text("x = 2\n")
    with pytest.raises(ValueError, match="local git -c failed"):
        pusher._local_delta(repo, "main", 1, "test")
    assert run(repo, "rev-parse", "HEAD") == old
    assert run(repo, "status", "--porcelain")


def test_missing_remote_tracking_ref_is_not_empty_delta(repo):
    with pytest.raises(ValueError, match="merge-base failed"):
        pusher._local_delta(repo, "missing", 1, "test")
