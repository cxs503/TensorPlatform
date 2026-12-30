"""Exercise real flock contention, including two pathnames for one inode."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tools.merge_master.execution_lock import execution_lock

ROOT = Path(__file__).resolve().parents[1]


def contender(state, audit):
    return subprocess.run(
        [sys.executable, "-c",
         "import sys; from tools.merge_master.execution_lock import execution_lock\n"
         "with execution_lock(sys.argv[1], sys.argv[2]): print('acquired')",
         str(state), str(audit)], cwd=ROOT, capture_output=True, text=True, timeout=10)


def make_alias(state, audit):
    state.mkdir()
    state_lock = state / ".merge-master.lock"
    state_lock.touch(mode=0o600)
    audit_lock = audit.with_name("." + audit.name + ".merge-master.lock")
    os.link(state_lock, audit_lock)
    assert os.path.samefile(state_lock, audit_lock)
    return state_lock, audit_lock


@pytest.mark.parametrize("state_name", ["a-state", "z-state"])
def test_same_inode_alias_does_not_self_contend(tmp_path, state_name):
    state, audit = tmp_path / state_name, tmp_path / "audit.jsonl"
    state_lock, audit_lock = make_alias(state, audit)
    with execution_lock(state, audit):
        # A distinct process sharing either pathname must still be excluded.
        for other_state, other_audit in [(state, tmp_path / "other-audit.jsonl"),
                                         (tmp_path / "other-state", audit)]:
            result = contender(other_state, other_audit)
            assert result.returncode != 0
            assert "another Merge Master writer holds" in result.stderr
        assert contender(tmp_path / "free-state", tmp_path / "free-audit.jsonl").returncode == 0
    assert os.path.samefile(state_lock, audit_lock)
    assert contender(state, audit).returncode == 0


def test_alias_contender_cannot_enter_when_inode_already_locked(tmp_path):
    state, audit = tmp_path / "state", tmp_path / "audit.jsonl"
    make_alias(state, audit)
    with execution_lock(state, tmp_path / "other-audit.jsonl"):
        result = contender(state, audit)
        assert result.returncode != 0
        assert "another Merge Master writer holds" in result.stderr


def test_distinct_inodes_are_both_excluded_and_released(tmp_path):
    state, audit = tmp_path / "state", tmp_path / "audit.jsonl"
    with pytest.raises(RuntimeError, match="interrupted"):
        with execution_lock(state, audit):
            assert contender(state, tmp_path / "other.jsonl").returncode != 0
            assert contender(tmp_path / "other-state", audit).returncode != 0
            assert contender(tmp_path / "free", tmp_path / "free.jsonl").returncode == 0
            raise RuntimeError("interrupted")
    assert contender(state, audit).returncode == 0


def test_symlink_lock_is_not_followed(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    target = tmp_path / "target"
    target.write_text("unchanged")
    (state / ".merge-master.lock").symlink_to(target)
    with pytest.raises(OSError):
        with execution_lock(state, tmp_path / "audit.jsonl"):
            pytest.fail("symlink followed")
    assert target.read_text() == "unchanged"
