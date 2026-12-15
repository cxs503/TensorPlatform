"""Exercise the real queue decision without credentials or live merges."""
import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "ops/taskplane/merge_governor.py"
OLD, NEW = "a" * 40, "b" * 40


def run_queue(*, detail_sha=OLD, mergeable=True, detail_status=200,
              live_sha=OLD, checks_ok=True, response_merged=True, mode="active"):
    calls, events, checks = [], [], []

    def api(url, method="GET", body=None):
        if method == "PUT":
            calls.append(body)
            if body.get("sha", live_sha) != live_sha:
                return 409, {"message": "head changed"}
            return 200, {"merged": response_merged}
        if "?state=open" in url:
            return 200, [{"number": 7, "head": {"ref": "agent/m1", "sha": OLD}}]
        return detail_status, {"mergeable": mergeable, "head": {"sha": detail_sha}}

    def check(repo, sha, ignore):
        checks.append(sha)
        return checks_ok, "fixture"

    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "one_repo")
    ns = dict(api=api, main_green=lambda repo: (True, "fixture"),
              log=lambda msg: None, record=lambda state, **kw: events.append(kw),
              pr_checks_green=check, pr_artifact_bytes=lambda *args: (0, []),
              RE_PUSH=re.compile(r"^agent/m(\d+)$"), re=re,
              time=SimpleNamespace(sleep=lambda seconds: None))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), ns)
    ns["one_repo"]({"mode": mode, "merge_method": "merge", "repos": {"R": {}}}, {}, "R", {"1": 7})
    return calls, events, checks


def test_merge_uses_exact_checked_head():
    calls, events, checks = run_queue()
    assert checks == [OLD]
    assert calls[0]["sha"] == OLD
    assert events[-1]["action"] == "merged"
    assert events[-1]["head_sha"] == OLD


@pytest.mark.parametrize("kwargs", [dict(detail_sha=NEW), dict(detail_sha=None),
                                    dict(mergeable=None), dict(detail_status=503)])
def test_unknown_or_changed_candidate_holds(kwargs):
    calls, events, checks = run_queue(**kwargs)
    assert calls == checks == []
    assert events[-1]["action"] == "head_or_mergeability_hold"


def test_update_after_checks_is_rejected():
    calls, events, checks = run_queue(live_sha=NEW)
    assert checks == [OLD]
    assert calls[0]["sha"] == OLD
    assert events[-1]["http"] == 409
    assert events[-1]["action"] == "merge_failed"


def test_http_200_without_merge_is_not_success():
    _, events, _ = run_queue(response_merged=False)
    assert events[-1]["action"] == "merge_failed"


def test_failed_checks_do_not_merge():
    calls, _, checks = run_queue(checks_ok=False)
    assert checks == [OLD]
    assert calls == []


def test_dryrun_preserves_checked_head_without_put():
    calls, events, checks = run_queue(mode="dryrun")
    assert calls == [] and checks == [OLD]
    assert events[-1]["action"] == "would_merge"
    assert events[-1]["head_sha"] == OLD
