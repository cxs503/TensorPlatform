"""Real filesystem checks for durable taskplane queue publication."""
import json
import stat

import pytest
from ops.taskplane import tp_pusher as pusher


@pytest.fixture
def state(tmp_path):
    original = pusher.STATE_F
    pusher.STATE_F = tmp_path / "state.json"
    try:
        yield pusher.STATE_F
    finally:
        pusher.STATE_F = original


def test_open_reader_keeps_complete_previous_snapshot(state):
    old = {"1": {"ci": "awaiting_pr_ci", "pr": "旧"}}
    new = {"2": {"ci": "pending_pr_open", "detail": "新" * 10000}}
    pusher.save(old)
    with state.open(encoding="utf-8") as reader:
        pusher.save(new)
        assert json.load(reader) == old
    assert pusher.load() == new


def test_publish_replaces_inode_not_inplace_truncation(state):
    pusher.save({"1": "pending"})
    old_inode = state.stat().st_ino
    pusher.save({"1": "success"})
    assert state.stat().st_ino != old_inode
    assert pusher.load() == {"1": "success"}


def test_preserve_existing_mode_and_no_temporary_files(state):
    pusher.save({"1": "pending"})
    state.chmod(0o640)
    pusher.save({"1": "success"})
    assert stat.S_IMODE(state.stat().st_mode) == 0o640
    assert list(state.parent.iterdir()) == [state]


def test_unserializable_state_preserves_previous_snapshot(state):
    old = {"1": "awaiting_pr_ci"}
    pusher.save(old)
    with pytest.raises(TypeError):
        pusher.save({"bad": object()})
    assert pusher.load() == old
    assert list(state.parent.iterdir()) == [state]


def test_failed_publish_leaves_no_temporary_file(state):
    state.mkdir()
    with pytest.raises(OSError):
        pusher.save({"1": "pending"})
    assert state.is_dir()
    assert list(state.parent.iterdir()) == [state]
