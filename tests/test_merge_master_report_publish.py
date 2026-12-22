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
