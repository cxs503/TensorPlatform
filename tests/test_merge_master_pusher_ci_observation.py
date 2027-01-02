"""Read-only replay of public CI observations; mutations are negative controls."""
from copy import deepcopy
import ast
from pathlib import Path

import pytest

from ops.taskplane.tp_pusher import _classify_ci_runs, _record_pr_ci_observation

PLATFORM_HEAD = "be0f8e7fdf1bed872d1a8df57fff516906bf93fd"
PLATFORM_BASE = "7fec56c71b15b0314a8c2d93605ac1f0f542c4e4"
LBM_HEAD = "c9f7be1fc4e0cd70f891a0b9a2df1cfb5018074b"


def snapshot(head, ids, status, conclusion, full):
    # Normalized projections of exact-head pull_request lookups, not raw REST captures.
    return {"total_count": len(ids), "workflow_runs": [
        {"id": i, "head_sha": head, "event": "pull_request", "status": status,
         "conclusion": conclusion, "repository": {"full_name": full}} for i in ids]}


GREEN = snapshot(PLATFORM_HEAD, [52981850100, 52981850132, 52981850083,
                                 52981850075, 52981850094], "completed", "success", "cxs503/TensorPlatform")
QUEUED = snapshot(LBM_HEAD, [52989191404, 52989191441, 52989191409,
                             52989191326, 52989191389], "queued", None, "cxs503/TensorLBM")


def test_actual_platform_and_lbm_observations():
    assert _classify_ci_runs(GREEN, PLATFORM_HEAD, "pull_request", "cxs503/TensorPlatform")[0] == "success"
    assert _classify_ci_runs(QUEUED, LBM_HEAD, "pull_request", "cxs503/TensorLBM")[0] == "pending"


@pytest.mark.parametrize("kind", ["stale", "event", "truncated", "duplicate", "queued", "failed"])
def test_negative_controls(kind):
    data = deepcopy(GREEN)
    head, event, expected = PLATFORM_HEAD, "pull_request", "pending"
    if kind == "stale":
        head = PLATFORM_BASE
    elif kind == "event":
        event = "push"
    elif kind == "truncated":
        data["total_count"] += 1
    elif kind == "duplicate":
        data["workflow_runs"][0]["id"] = data["workflow_runs"][1]["id"]
    elif kind == "queued":
        data["workflow_runs"][0].update(status="queued", conclusion=None)
    else:
        data["workflow_runs"][0]["conclusion"] = "failure"
        expected = "failure"
    assert _classify_ci_runs(data, head, event, "cxs503/TensorPlatform")[0] == expected


def test_no_runs_is_not_success_and_missing_count_is_unknown():
    assert _classify_ci_runs({"total_count": 0, "workflow_runs": []}, PLATFORM_HEAD, "push", "cxs503/TensorPlatform")[0] == "none"
    assert _classify_ci_runs({"workflow_runs": []}, PLATFORM_HEAD, "push", "cxs503/TensorPlatform")[0] == "pending"


def test_failed_pr_remains_in_recheck_queue_without_repeated_writes():
    record = {"ci": "awaiting_pr_ci", "pr": "https://github.com/cxs503/TensorLBM/pull/4678"}
    assert _record_pr_ci_observation(record, "failure", "")
    assert record["ci"] == "awaiting_pr_ci"
    assert not _record_pr_ci_observation(record, "failure", "")
    assert _record_pr_ci_observation(record, "pending", "")
    assert record["ci"] == "awaiting_pr_ci"
    assert _record_pr_ci_observation(record, "success", "")
    assert record["ci"] == "observed_pr_ci_green"
    assert record["pr"].endswith("/4678")


def test_active_pusher_does_not_close_pr_or_reopen_mission_on_ci_observation():
    p = Path(__file__).resolve().parents[1] / "ops/taskplane/tp_pusher.py"
    tree = ast.parse(p.read_text(encoding="utf-8"))
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    calls = {n.func.id for n in ast.walk(main)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "_record_pr_ci_observation" in calls
    assert "_close_pr" not in calls
    assert "_reopen_inherited_red" not in calls


@pytest.mark.parametrize("repo,expected", [
    ({"full_name": "cxs503/TensorPlatform"}, "success"),
    ({"full_name": "CXS503/TENSORPLATFORM"}, "success"),
    ({"full_name": "other/TensorPlatform"}, "pending"),
    ({"full_name": "cxs503/TensorAI4S"}, "pending"),
    ({}, "pending"), (None, "pending"), ("invalid", "pending"),
    ({"full_name": 42}, "pending"),
])
def test_run_repository_identity(repo, expected):
    data = deepcopy(GREEN)
    data["workflow_runs"][-1]["repository"] = repo
    assert _classify_ci_runs(data, PLATFORM_HEAD, "pull_request", "cxs503/TensorPlatform")[0] == expected
