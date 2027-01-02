"""A green job must not hide a queued or failed PR workflow."""
import pytest
from tools.merge_master.providers import GitHub, GitHubChecks

SHA = "e99b0a1a84d4e7520597262c96e2774040e4299e"
JOB = {"id": 1, "name": "unit-tests", "head_sha": SHA,
       "status": "completed", "conclusion": "success"}


def run(id=50563765946, **changes):
    return dict({"id": id, "head_sha": SHA, "event": "pull_request",
                 "repository": {"full_name": f"{GitHub.OWNER}/TensorPlatform"},
                 "status": "completed", "conclusion": "success"}, **changes)


def response(runs, count=None):
    return {"status": 200, "json": {"workflow_runs": runs,
                                    "total_count": len(runs) if count is None else count}}


class ScriptedHttp:
    def __init__(self, workflows):
        self.workflows = workflows
        self.urls = []

    def request(self, url, **kwargs):
        self.urls.append(url)
        if "/check-runs?" in url:
            return {"status": 200, "json": {"check_runs": [JOB], "total_count": 1}}
        if f"/commits/{SHA}/status?" in url:
            return {"status": 200, "json": {"sha": SHA, "state": "pending",
                                            "total_count": 0, "statuses": []}}
        assert f"/actions/runs?event=pull_request&head_sha={SHA}&per_page=100" in url
        return self.workflows


@pytest.mark.parametrize("workflows", [
    response([run(), run(50563765992, status="queued", conclusion=None)]),
    response([run(), run(50563765992, status="in_progress", conclusion=None)]),
    response([run(), run(50563765992, conclusion="failure")]),
    response([run(), run(50563765992, conclusion="cancelled")]),
    response([]),
    response([run()], 2),
    response([run(head_sha="b" * 40)]),
    response([run(event="push")]),
    response([run(), run()]),
    {"status": 503},
    {"status": 200, "json": {}},
])
def test_green_job_cannot_hide_bad_workflow_evidence(workflows):
    http = ScriptedHttp(workflows)
    checks = GitHubChecks(GitHub(http=http, token="")).for_sha("TensorPlatform", SHA)
    assert JOB in checks
    assert any(c.get("name") == "workflow-run-evidence" and
               c.get("conclusion") == "failure" and c.get("head_sha") == SHA
               for c in checks)


def test_green_workflows_do_not_supply_extra_green_job_evidence():
    http = ScriptedHttp(response([run(), run(50563765992)]))
    checks = GitHubChecks(GitHub(http=http, token="")).for_sha("TensorPlatform", SHA)
    assert checks == [JOB]


def test_configured_workflow_must_appear_even_when_observed_jobs_green():
    http = ScriptedHttp(response([run(workflow_id=1)]))
    checks = GitHubChecks(GitHub(http=http, token=""),
                          {"TensorPlatform": (1, 2)}).for_sha("TensorPlatform", SHA)
    assert JOB in checks
    assert any(c.get("error") == "missing_required_workflows:2" for c in checks)


def test_configured_workflows_do_not_substitute_for_green_job():
    http = ScriptedHttp(response([run(workflow_id=1), run(50563765992, workflow_id=2)]))
    checks = GitHubChecks(GitHub(http=http, token=""),
                          {"TensorPlatform": (1, 2)}).for_sha("TensorPlatform", SHA)
    assert checks == [JOB]


def test_unknown_repo_with_configured_manifest_fails_closed():
    http = ScriptedHttp(response([run(workflow_id=1)]))
    checks = GitHubChecks(GitHub(http=http, token=""),
                          {"Other": (1,)}).for_sha("TensorPlatform", SHA)
    assert any(c.get("error") == "missing_repository_workflow_manifest" for c in checks)


def test_cli_rejects_unregistered_repo(tmp_path):
    from tools.merge_master.cli import _guard, build_parser

    p = tmp_path / "manifest.json"
    p.write_text('{"TensorPlatform":[1]}', encoding="utf-8")
    args = build_parser().parse_args(["plan", "--repos", "TensorPlatform", "Other",
                                     "--workflow-manifest", str(p)])
    with pytest.raises(SystemExit, match="missing required workflow manifest"):
        _guard(args)


@pytest.mark.parametrize("reverse", [False, True])
def test_workflow_blockers_report_all_lifecycles_and_missing_required(reverse):
    runs = [run(101, workflow_id=1, status="queued", conclusion=None),
            run(102, workflow_id=2, conclusion="failure"),
            run(103, workflow_id=3, conclusion="cancelled"),
            run(104, workflow_id=4)]
    if reverse:
        runs.reverse()
    checks = GitHubChecks(GitHub(http=ScriptedHttp(response(runs)), token=""),
                          {"TensorPlatform": (1, 2, 3, 4, 5)}).for_sha("TensorPlatform", SHA)
    blockers = [c for c in checks if c["name"] == "workflow-run-evidence"]
    assert {c["error"] for c in blockers} == {
        "workflow_not_successful:101:status=queued:conclusion=none",
        "workflow_not_successful:102:status=completed:conclusion=failure",
        "workflow_not_successful:103:status=completed:conclusion=cancelled",
        "missing_required_workflows:5",
    }
    assert all(c["head_sha"] == SHA and c["conclusion"] == "failure" for c in blockers)
    assert JOB in checks


def test_late_invalid_workflow_identity_is_not_hidden_by_earlier_failure():
    runs = [run(101, conclusion="failure"), run(102, head_sha="b" * 40)]
    checks = GitHubChecks(GitHub(http=ScriptedHttp(response(runs)), token="")).for_sha("TensorPlatform", SHA)
    assert [c["error"] for c in checks if c["name"] == "workflow-run-evidence"] == ["invalid_workflow_identity"]


@pytest.mark.parametrize("status,conclusion", [("unknown-token", "secret-token"), ([], {})])
def test_workflow_diagnostic_does_not_copy_unknown_metadata(status, conclusion):
    checks = GitHubChecks(GitHub(http=ScriptedHttp(response([run(101, status=status, conclusion=conclusion)])), token="")).for_sha("TensorPlatform", SHA)
    assert [c["error"] for c in checks if c["name"] == "workflow-run-evidence"] == [
        "workflow_not_successful:101:status=unknown:conclusion=unknown"]


@pytest.mark.parametrize("branch, fault, expected", [
    ("main", None, True),
    ("master", None, True),
    ("release/stable", None, True),
    ("main", "repo_identity", False),
    ("main", "missing_default", False),
    ("main", "metadata_503", False),
    ("main", "branch_identity", False),
    ("main", "bad_sha", False),
    ("main", "zero_sha", False),
    ("main", "branch_503", False),
])
def test_baseline_uses_verified_default_branch(branch, fault, expected):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import quote

    root = "/repos/cxs503/Example"
    tip = "a" * 40
    requested = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            requested.append(self.path)
            status = 200
            if self.path == root:
                payload = {"full_name": "cxs503/Example", "default_branch": branch}
                if fault == "repo_identity":
                    payload["full_name"] = "other/Example"
                elif fault == "missing_default":
                    del payload["default_branch"]
                elif fault == "metadata_503":
                    status = 503
            elif self.path == root + "/branches/" + quote(branch, safe=""):
                payload = {"name": branch, "commit": {"sha": tip}}
                if fault == "branch_identity":
                    payload["name"] = "wrong"
                elif fault == "bad_sha":
                    payload["commit"]["sha"] = "invalid"
                elif fault == "zero_sha":
                    payload["commit"]["sha"] = "0" * 40
                elif fault == "branch_503":
                    status = 503
            else:
                status, payload = 404, {}
            raw = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        gh = GitHub(token="")
        gh.API = "http://127.0.0.1:%d" % server.server_port
        gh.OWNER = "cxs503"
        assert gh.main_sha("Example") == (tip if expected else None)
        assert requested[0] == root
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
