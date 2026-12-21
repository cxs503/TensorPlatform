"""Exercise the actual main ratchet and queue with changing REST evidence."""
import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "ops/taskplane/merge_governor.py"
A, B, C, HEAD = (c * 40 for c in "abcd")


def run_queue(*, base=B, late=B, late_end=None, conclusion="success",
              missing=False, healing=False, mode="active", last_base=None):
    puts, events, queried, reads = [], [], [], 0
    branches = iter([A, A, late, late if late_end is None else late_end])
    head = {"ref": "agent/m1", "sha": HEAD, "repo": {"full_name": "cxs503/R"}}

    def api(url, method="GET", body=None):
        nonlocal reads
        if method == "PUT":
            puts.append(body)
            return 200, {"merged": True}
        if url.endswith("/branches/main"):
            return 200, {"commit": {"sha": next(branches)}}
        if "/actions/runs?" in url:
            sha = url.split("head_sha=")[1].split("&")[0]
            queried.append(sha)
            if len(queried) > 1 and missing:
                return 200, {"total_count": 0, "workflow_runs": []}
            result = "success" if len(queried) == 1 else conclusion
            return 200, {"total_count": 1, "workflow_runs": [dict(
                name="CI", head_sha=sha, head_branch="main", event="push",
                status="completed" if result is not None else "in_progress",
                conclusion=result)]}
        if "?state=open" in url:
            return 200, [{"number": 7, "head": head}]
        reads += 1
        return 200, dict(state="open", draft=False, mergeable=True, mergeable_state="clean", head=head,
                         base={"ref": "main", "sha": last_base if reads > 1 and last_base else base,
                               "repo": {"full_name": "cxs503/R"}})

    nodes = [n for n in ast.parse(SOURCE.read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name in {"main_green", "one_repo"}]
    ns = dict(api=api, re=re, RE_PUSH=re.compile(r"^agent/m(\d+)$"),
              time=SimpleNamespace(sleep=lambda _: None), log=lambda _: None,
              record=lambda state, **kw: events.append(kw),
              pr_checks_green=lambda *args: (True, "ok"),
              pr_artifact_bytes=lambda *args: (0, []))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), ns)
    cfg = {"mode": mode, "merge_method": "merge",
           "repos": {"R": {"healing_prs": [7] if healing else []}}}
    ns["one_repo"](cfg, {}, "R", {"1": "PR https://github.com/cxs503/R/pull/7"})
    return puts, events, queried


@pytest.mark.parametrize("kwargs", [dict(conclusion="failure"), dict(conclusion="cancelled"),
                                    dict(conclusion=None), dict(missing=True),
                                    dict(late=C), dict(late_end=C),
                                    dict(conclusion="failure", mode="dryrun")])
def test_ordinary_queue_rejects_unproven_current_base(kwargs):
    puts, events, _ = run_queue(**kwargs)
    assert not puts
    assert events[-1]["action"] == "main_evidence_hold"
    assert events[-1]["base_sha"] == B
    assert events[-1]["head_sha"] == HEAD


@pytest.mark.parametrize("base", [A, B])
def test_fresh_green_evidence_only_records_candidate_for_exact_base(base):
    puts, events, queried = run_queue(base=base, late=base)
    assert queried == [A, base]
    assert not puts
    assert events[-1]["action"] == "merge_master_candidate"
    assert events[-1]["head_sha"] == HEAD
    assert events[-1]["base_sha"] == base


def test_configured_healing_exception_is_not_expanded():
    puts, events, queried = run_queue(healing=True, conclusion="failure")
    assert queried == [A]
    assert not puts
    assert events[-1]["action"] == "merge_master_candidate"
    assert events[-1]["base_sha"] == B
    assert events[-1]["head_sha"] == HEAD


def test_pr_base_changes_after_evidence():
    puts, events, queried = run_queue(last_base=C)
    assert not puts
    assert events[-1]["action"] == "pr_identity_hold"
    assert queried == [A, B]
