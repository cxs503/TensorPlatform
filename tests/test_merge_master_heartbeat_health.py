import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

import pytest

from tools.merge_master.heartbeat_health import heartbeat_health

NOW = 1800000000


def row(mode="plan", at=NOW):
    return {"pid": 1, "cycle": 1, "at": datetime.fromtimestamp(at, timezone.utc).isoformat(),
            "counts": {}, "dry_run": mode == "plan", "audit_seq": 1, "audit_head": "a" * 64,
            "startup_identity": {"mode": mode, "configured_repos": ["TensorPlatform"], "startup_package_source_sha256": "b" * 64,
                                 "startup_workflow_manifest_sha256": "c" * 64,
                                 "startup_boundary_policy_sha256": "d" * 64}}


def check(tmp_path, data, mode="plan", age=900):
    path = tmp_path / "heartbeat.json"
    path.write_text(json.dumps(data))
    return heartbeat_health(path, expected_mode=mode, max_age=age, now=NOW)


@pytest.mark.parametrize("mode", ["plan", "execute"])
def test_fresh_completed_cycle(tmp_path, mode):
    assert check(tmp_path, row(mode), mode)["ok"]


@pytest.mark.parametrize("offset,reason", [(-901, "stale_heartbeat"), (6, "heartbeat_from_future")])
def test_time_bounds(tmp_path, offset, reason):
    assert check(tmp_path, row(at=NOW + offset))["reason"] == reason


def test_cycle_error_never_healthy_or_leaks_error(tmp_path):
    result = check(tmp_path, {**row(), "error": "private diagnostic"})
    assert result == {"ok": False, "reason": "daemon_cycle_error"}


def test_mode_mismatch(tmp_path):
    assert check(tmp_path, row(), "execute")["reason"] == "daemon_mode_mismatch"


def test_execution_identity_required(tmp_path):
    data = row("execute")
    del data["startup_identity"]["startup_workflow_manifest_sha256"]
    assert check(tmp_path, data, "execute")["reason"] == "execution_identity_missing"


def test_missing_file(tmp_path):
    assert not heartbeat_health(tmp_path / "missing", expected_mode="plan", max_age=900, now=NOW)["ok"]


def test_duplicate_keys(tmp_path):
    path = tmp_path / "heartbeat.json"
    path.write_text('{"error": "failed", "error": null}')
    assert not heartbeat_health(path, expected_mode="plan", max_age=900, now=NOW)["ok"]


def test_naive_timestamp(tmp_path):
    assert check(tmp_path, {**row(), "at": "2026-12-31T00:00:00"})["reason"] == "invalid_heartbeat_time"


def test_invalid_policy(tmp_path):
    assert check(tmp_path, row(), age=float("nan"))["reason"] == "invalid_health_policy"


def test_real_cli_exit_codes(tmp_path):
    path = tmp_path / "heartbeat.json"
    env = {**os.environ, "TP_MM_OUTDIR": str(tmp_path), "TP_MM_ALLOW_EXECUTE": "0",
           "TP_MM_HEARTBEAT_MAX_AGE": "900", "TP_MM_REPOS": "TensorPlatform"}
    cmd = [sys.executable, "-m", "tools.merge_master.heartbeat_health"]
    path.write_text(json.dumps(row(at=datetime.now(timezone.utc).timestamp())))
    ok = subprocess.run(cmd, env=env, cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert ok.returncode == 0 and json.loads(ok.stdout)["ok"]
    path.write_text(json.dumps({"error": "cycle failure"}))
    failed = subprocess.run(cmd, env=env, cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert failed.returncode == 2 and not json.loads(failed.stdout)["ok"]


@pytest.mark.parametrize("field,value", [("cycle", "1"), ("cycle", 0), ("audit_seq", 0), ("dry_run", 1)])
def test_invalid_cycle_contract(tmp_path, field, value):
    assert not check(tmp_path, {**row(), field: value})["ok"]
