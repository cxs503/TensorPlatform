"""Exercise the real queue decision without credentials or live merges."""
import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "ops/taskplane/merge_governor.py"
OLD, NEW = "a" * 40, "b" * 40


def run_queue(*, detail_sha=OLD, mergeable=True, detail_status=200,
              live_sha=OLD, checks_ok=True, response_merged=True, mode="active",
              pusher_record="PR https://github.com/cxs503/R/pull/7",
              head_repo="cxs503/R", head_ref="agent/m1", hold=()):
    calls, events, checks = [], [], []

    def api(url, method="GET", body=None):
        if method == "PUT":
            calls.append(body)
            if body.get("sha", live_sha) != live_sha:
                return 409, {"message": "head changed"}
            return 200, {"merged": response_merged}
        if "?state=open" in url:
            return 200, [{"number": 7, "head": {"ref": head_ref, "sha": OLD,
                          "repo": {"full_name": head_repo} if head_repo else None}}]
        return detail_status, {"mergeable": mergeable, "mergeable_state": "clean", "state": "open", "draft": False,
                               "head": {"sha": detail_sha, "ref": head_ref,
                                        "repo": {"full_name": head_repo}},
                               "base": {"ref": "main", "sha": NEW,
                                        "repo": {"full_name": "cxs503/R"}}}

    def check(repo, sha, ignore):
        checks.append(sha)
        return checks_ok, "fixture"

    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "one_repo")
    ns = dict(api=api, main_green=lambda repo, expected_sha=None: (True, "fixture"),
              log=lambda msg: None, record=lambda state, **kw: events.append(kw),
              pr_checks_green=check, pr_artifact_bytes=lambda *args: (0, []),
              RE_PUSH=re.compile(r"^agent/m(\d+)$"), re=re,
              time=SimpleNamespace(sleep=lambda seconds: None))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), ns)
    ns["one_repo"]({"mode": mode, "merge_method": "merge", "repos": {"R": {}},
                    "hold_mids": list(hold)}, {}, "R", {"1": pusher_record})
    return calls, events, checks


def test_active_queue_only_records_exact_checked_candidate():
    calls, events, checks = run_queue()
    assert checks == [OLD]
    assert calls == []
    assert events[-1]["action"] == "merge_master_candidate"
    assert events[-1]["head_sha"] == OLD
    assert events[-1]["base_sha"] == NEW
    assert events[-1]["mode"] == "active"


@pytest.mark.parametrize("kwargs", [dict(detail_sha=NEW), dict(detail_sha=None),
                                    dict(mergeable=None), dict(detail_status=503)])
def test_unknown_or_changed_candidate_holds(kwargs):
    calls, events, checks = run_queue(**kwargs)
    assert calls == checks == []
    assert events[-1]["action"] == ("pr_identity_hold" if "detail_sha" in kwargs else "head_or_mergeability_hold")


def test_candidate_is_not_an_execution_receipt_even_if_head_changes():
    calls, events, checks = run_queue(live_sha=NEW)
    assert checks == [OLD]
    assert calls == []
    assert events[-1]["head_sha"] == OLD
    assert events[-1]["action"] == "merge_master_candidate"


def test_no_merge_response_consumed_or_success_reported():
    calls, events, _ = run_queue(response_merged=False)
    assert calls == []
    assert events[-1]["action"] == "merge_master_candidate"
    assert "http" not in events[-1]


def test_failed_checks_do_not_merge():
    calls, _, checks = run_queue(checks_ok=False)
    assert checks == [OLD]
    assert calls == []


def test_dryrun_preserves_checked_head_without_put():
    calls, events, checks = run_queue(mode="dryrun")
    assert calls == [] and checks == [OLD]
    assert events[-1]["action"] == "merge_master_candidate"
    assert events[-1]["head_sha"] == OLD
    assert events[-1]["base_sha"] == NEW
    assert events[-1]["mode"] == "dryrun"


@pytest.mark.parametrize("record", [None, "CI 红，未开 PR（分支保留待修）",
    "PR https://github.com/cxs503/R/pull/8",
    "PR https://github.com/cxs503/Other/pull/7"])
def test_pusher_record_must_authorize_exact_pr(record):
    calls, _, checks = run_queue(pusher_record=record)
    assert calls == checks == []


@pytest.mark.parametrize("repo", ["forkowner/R", None])
def test_pusher_branch_must_be_in_owned_repository(repo):
    calls, _, checks = run_queue(head_repo=repo)
    assert calls == checks == []


def test_existing_pusher_pr_record_is_accepted():
    calls, events, checks = run_queue(pusher_record="PR 已开 https://github.com/cxs503/R/pull/7")
    assert checks == [OLD] and not calls
    assert events[-1]["action"] == "merge_master_candidate"


@pytest.mark.parametrize("kwargs", [dict(head_ref="quality/test"), dict(hold=(1,))])
def test_manual_and_held_branches_remain_excluded(kwargs):
    calls, _, checks = run_queue(**kwargs)
    assert calls == checks == []
