"""A failed snapshot write must not destroy the last complete report."""
import json
import os
import stat

import pytest

from tools.merge_master.cli import _write


def test_failed_serialization_preserves_last_snapshot(tmp_path):
    report = tmp_path / "heartbeat.json"
    _write(str(report), {"cycle": 1, "state": "完成"})
    before = report.read_bytes()
    with pytest.raises(TypeError):
        _write(str(report), {"cycle": 2, "bad": object()})
    assert report.read_bytes() == before
    assert list(tmp_path.iterdir()) == [report]


def test_failed_first_write_leaves_no_partial_report(tmp_path):
    report = tmp_path / "last_cycle.json"
    with pytest.raises(TypeError):
        _write(str(report), {"cycle": 1, "bad": object()})
    assert not report.exists()
    assert not list(tmp_path.iterdir())


def test_replace_complete_snapshot_and_preserve_mode(tmp_path):
    report = tmp_path / "nested" / "last_cycle.json"
    _write(str(report), {"cycle": 1})
    os.chmod(report, 0o640)
    # An already-open reader must still see its original complete snapshot.
    with report.open(encoding="utf-8") as reader:
        _write(str(report), {"cycle": 2, "state": "完成"})
        assert json.load(reader) == {"cycle": 1}
    assert json.loads(report.read_text(encoding="utf-8")) == {
        "cycle": 2, "state": "完成"}
    assert stat.S_IMODE(report.stat().st_mode) == 0o640
    assert list(report.parent.iterdir()) == [report]


# Actual cross-process contention; no GitHub/network mocks.
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from tools.merge_master.execution_lock import execution_lock, exclusive_command


@pytest.mark.parametrize('shared', ['state', 'audit', 'alias', 'neither'])
def test_cross_process_lock(tmp_path, shared):
    state, audit = tmp_path / 'state', tmp_path / 'audit.jsonl'
    other_state, other_audit = tmp_path / 'other', tmp_path / 'other.jsonl'
    if shared == 'state':
        other_state = state
    elif shared == 'audit':
        other_audit = audit
    elif shared == 'alias':
        state.mkdir()
        other_state.symlink_to(state, target_is_directory=True)
    command = [sys.executable, '-c',
               'import sys; from tools.merge_master.execution_lock import execution_lock\n'
               'with execution_lock(sys.argv[1], sys.argv[2]): print("acquired")',
               str(other_state), str(other_audit)]
    with execution_lock(state, audit):
        result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, text=True, timeout=10)
        if shared == 'neither':
            assert result.returncode == 0 and result.stdout.strip() == 'acquired'
        else:
            assert result.returncode != 0
            assert 'another Merge Master writer holds' in result.stderr
    result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1],
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0 and result.stdout.strip() == 'acquired'


def test_lock_released_on_exception(tmp_path):
    state, audit = tmp_path / 'state', tmp_path / 'audit.jsonl'
    with pytest.raises(RuntimeError):
        with execution_lock(state, audit):
            raise RuntimeError('interrupted command')
    with execution_lock(state, audit):
        assert (state / '.merge-master.lock').is_file()


def test_lock_symlink_refused(tmp_path):
    state, audit = tmp_path / 'state', tmp_path / 'audit.jsonl'
    state.mkdir()
    target = tmp_path / 'protected'
    target.write_text('unchanged')
    (state / '.merge-master.lock').symlink_to(target)
    with pytest.raises(OSError):
        with execution_lock(state, audit):
            pytest.fail('symlink lock must not be followed')
    assert target.read_text() == 'unchanged'


def test_command_wrapper_holds_lock_and_releases(tmp_path):
    args = SimpleNamespace(outdir=tmp_path / 'state', audit=tmp_path / 'audit.jsonl')
    @exclusive_command
    def run(given):
        assert given is args
        with pytest.raises(SystemExit, match='another Merge Master writer'):
            with execution_lock(args.outdir, args.audit):
                pytest.fail('nested writer admitted')
        return 7
    assert run(args) == 7
    with execution_lock(args.outdir, args.audit):
        pass
