"""Real Git transport negative controls for the CI baseline prerequisite."""
from pathlib import Path
import subprocess

import pytest

HELPER = Path(__file__).resolve().parents[2] / "tools/ops/fetch_main_red_baseline.sh"
BASE = Path("tools/ops/red_baseline.json")
MAIN = b'{"suites":{"backend/tests":["old"]},"total_red":1}\n'
CANDIDATE = b'{"suites":{"backend/tests":["old","new"]},"total_red":2}\n'


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True,
                          capture_output=True, text=True)


@pytest.fixture
def repos(tmp_path):
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-b", "main")
    git(origin, "config", "user.name", "CI fixture")
    git(origin, "config", "user.email", "fixture@example.invalid")
    (origin / BASE).parent.mkdir(parents=True)
    (origin / BASE).write_bytes(MAIN)
    git(origin, "add", ".")
    git(origin, "commit", "-m", "main baseline")
    work = tmp_path / "work"
    git(tmp_path, "clone", "--depth=1", origin.as_uri(), str(work))
    git(work, "switch", "-c", "candidate")
    (work / BASE).write_bytes(CANDIDATE)
    (work / "backend").mkdir()
    return origin, work


def run_fetch(work, out):
    return subprocess.run(["bash", str(HELPER), str(out)],
                          cwd=work / "backend", capture_output=True, text=True)


def test_fetch_uses_remote_main_not_candidate(repos, tmp_path):
    origin, work = repos
    # Advance remote main after the shallow clone; a stale local ref is insufficient.
    newer = MAIN.replace(b'old', b'fixed')
    (origin / BASE).write_bytes(newer)
    git(origin, "add", ".")
    git(origin, "commit", "-m", "advance main")
    out = tmp_path / "authoritative.json"
    result = run_fetch(work, out)
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == newer
    assert (work / BASE).read_bytes() == CANDIDATE


@pytest.mark.parametrize("failure", ["unreachable", "no_main", "missing", "empty"])
def test_missing_authoritative_baseline_holds(repos, tmp_path, failure):
    origin, work = repos
    if failure == "unreachable":
        git(work, "remote", "set-url", "origin", (tmp_path / "absent").as_uri())
    elif failure == "no_main":
        git(origin, "branch", "-m", "other")
    else:
        if failure == "missing":
            (origin / BASE).unlink()
        else:
            (origin / BASE).write_bytes(b"")
        git(origin, "add", "-A")
        git(origin, "commit", "-m", failure)
    out = tmp_path / "authoritative.json"
    out.write_bytes(b"stale evidence")
    result = run_fetch(work, out)
    assert result.returncode == 2, result.stderr
    assert "HOLD" in result.stderr
    assert out.read_bytes() == b"stale evidence"
    assert not list(tmp_path.glob("authoritative.json.*"))
    assert (work / BASE).read_bytes() == CANDIDATE
