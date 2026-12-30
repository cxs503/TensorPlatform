"""Regression checks for current-head evidence and the execute opt-in boundary."""
import os
from pathlib import Path
import subprocess

import pytest

from tools.merge_master import gates as G
from tools.merge_master.cli import _build_reconciler, build_parser
from tools.merge_master.model import ACTION_LEAVE, Reason
from tools.merge_master.providers import GitHub
from test_merge_master import CLEAN_DIFF, REPO, fixture_head, make, mission, mk_pr


def check(**changes):
    return dict({"id": 1, "name": "unit-tests", "head_sha": fixture_head(1),
                 "status": "completed", "conclusion": "success"}, **changes)


@pytest.mark.parametrize("checks", [
    [], [check(head_sha="old")], [check(head_sha=None)],
    [check(status="queued", conclusion=None)],
    [check(status="in_progress", conclusion="success")],
    [check(conclusion="failure")], [check(conclusion="cancelled")],
    [check(conclusion="timed_out")], [check(conclusion="action_required")],
    [check(conclusion=None)], [check(conclusion="skipped")],
    [check(conclusion="neutral")], [check(name="lint")],
])
def test_bad_evidence_never_merges_even_with_a_passed_report(tmp_path, checks):
    pr = mk_pr(1)
    m = mission(1, checks="10000 passed")
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: m},
                          checks={(REPO, pr.head_sha): checks})
    decision = rec.run_cycle().decisions[0]
    assert decision.action == ACTION_LEAVE
    assert decision.reasons
    assert rec.merger.calls == []
    assert ledger.writes == []
    assert not all(g.ok for g in G.GateSuite().evaluate(
        pr, m, checks, diff_text=CLEAN_DIFF))


def test_missing_head_cannot_be_used_as_binding():
    assert not G.gate_quality([check(head_sha="")]).ok
    assert not G.gate_tests(mission(1), [check(head_sha="")]).ok


def test_main_failure_is_diagnostic_not_a_waiver(tmp_path):
    pr = mk_pr(1)
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: mission(1)},
        checks={(REPO, pr.head_sha): [check(conclusion="failure")]})
    rec.checks.baseline = {REPO: ["unit-tests"]}
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_LEAVE and Reason.QUALITY_RED in d.reasons
    assert rec.merger.calls == [] and ledger.writes == []


@pytest.mark.parametrize("critical", [None, "skipped", "neutral", "failure"])
def test_required_check_must_be_present_and_successful(tmp_path, critical):
    pr = mk_pr(1)
    checks = [check()]
    if critical is not None:
        checks.append(check(id=2, name="boundary", conclusion=critical))
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: mission(1)},
                          checks={(REPO, pr.head_sha): checks})
    rec.gates = G.GateSuite(required_checks=["unit-tests", "boundary"])
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_LEAVE and Reason.QUALITY_RED in d.reasons
    assert rec.merger.calls == [] and ledger.writes == []
    suite = rec.gates.evaluate(pr, mission(1), checks, diff_text=CLEAN_DIFF)
    quality = next(g for g in suite if g.gate == G.G2)
    assert not quality.ok


def test_successful_current_checks_pass_both_entry_points(tmp_path):
    pr = mk_pr(1)
    checks = [check(), check(id=2, name="boundary"),
              check(id=3, name="optional-docs", conclusion="skipped")]
    rec, _, _ = make(tmp_path, [pr], {pr.key: mission(1, checks="")},
                     checks={(REPO, pr.head_sha): checks})
    rec.gates = G.GateSuite(required_checks=["unit-tests", "boundary"])
    assert all(g.ok for g in rec.evaluate(pr))
    assert all(g.ok for g in rec.gates.evaluate(
        pr, mission(1, checks=""), checks, diff_text=CLEAN_DIFF))


def test_cli_required_checks_reach_reconciler(tmp_path):
    args = build_parser().parse_args([
        "plan", "--outdir", str(tmp_path), "--required-check", "unit-tests",
        "--required-check", "boundary"])
    rec = _build_reconciler(args, {"gh": object(), "ledger": object(),
                                   "audit": object()}, True, [])
    assert rec.gates.required_checks == ("unit-tests", "boundary")


@pytest.mark.parametrize("invalid", ["unit-tests", [""], [" "], [None]])
def test_invalid_required_check_configuration_is_rejected(invalid):
    with pytest.raises(ValueError):
        G.GateSuite(required_checks=invalid)


@pytest.mark.parametrize('responses', [
    ['old diff', 'new diff'],
    ['old diff', None],
    [None, 'recovered diff'],
    ['old diff', 'old diff'],
])
def test_diff_source_reads_current_response_each_time(responses):
    from tools.merge_master.providers import GitHubDiffs

    class Source:
        def __init__(self):
            self.responses = iter(responses)
            self.calls = []

        def pr_diff(self, repo, pr):
            self.calls.append((repo, pr))
            return next(self.responses)

    source = Source()
    provider = GitHubDiffs(source)
    assert provider.diff('TensorPlatform', 7) == responses[0]
    assert provider.diff('TensorPlatform', 7) == responses[1]
    assert source.calls == [('TensorPlatform', 7), ('TensorPlatform', 7)]


class ScriptedHttp:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.urls = []

    def request(self, url, **kwargs):
        self.urls.append(url)
        return next(self.responses)


def page(checks, total):
    return {"status": 200, "json": {"total_count": total, "check_runs": checks}}


def test_failed_101st_check_is_not_lost():
    http = ScriptedHttp([
        page([check(id=i) for i in range(1, 101)], 101),
        page([check(id=101, name="critical", conclusion="failure")], 101),
    ])
    checks = GitHub(http=http, token="").check_runs(REPO, fixture_head(1))
    assert len(checks) == 101
    assert not G.gate_quality(checks, head_sha=fixture_head(1)).ok
    assert all("filter=latest" in url for url in http.urls)
    assert http.urls[1].endswith("page=2")


@pytest.mark.parametrize("second", [
    {"status": 503}, {"status": 200, "json": {}},
    page([], 101), page([check(id=1)], 101),
    page([check(id=101)], 102),
])
def test_partial_or_changing_results_cannot_return_a_green_prefix(second):
    http = ScriptedHttp([page([check(id=i) for i in range(1, 101)], 101), second])
    checks = GitHub(http=http, token="").check_runs(REPO, fixture_head(1))
    assert not G.gate_quality(checks, head_sha=fixture_head(1)).ok
    assert not G.gate_tests(mission(1), checks, head_sha=fixture_head(1)).ok


@pytest.mark.parametrize("response", [
    {"status": 401}, {"status": 0}, {"status": 200, "json": []},
    page([None], 1), page([{"name": "unit-tests"}], 1),
    page([check()], "1"), page([check()], 0),
    page([check(), check()], 2),
])
def test_unavailable_or_malformed_response_blocks(response):
    checks = GitHub(http=ScriptedHttp([response]), token="").check_runs(REPO, fixture_head(1))
    assert not G.gate_quality(checks, head_sha=fixture_head(1)).ok


def test_empty_response_is_missing_evidence():
    checks = GitHub(http=ScriptedHttp([page([], 0)]), token="").check_runs(REPO, fixture_head(1))
    assert checks == []
    assert G.gate_quality(checks, head_sha=fixture_head(1)).evidence["reason"] == Reason.QUALITY_MISSING


def run_daemon(tmp_path, value, mode, repos=None):
    # Intercept the interpreter, exercising the real shell entry point without
    # credentials, network, a merge or a platform database write.
    shim = tmp_path / "python3"
    shim.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("TP_MM_")}
    env.update(PATH=str(tmp_path) + os.pathsep + os.environ.get("PATH", ""),
               TP_REPO_ROOT=str(tmp_path))
    if value is not None:
        env["TP_MM_ALLOW_EXECUTE"] = value
    if repos is not None:
        env["TP_MM_REPOS"] = repos
    script = Path(__file__).resolve().parents[1] / "ops/merge_master/daemon.sh"
    return subprocess.run(["bash", str(script), mode], env=env,
                          capture_output=True, text=True, timeout=10)


@pytest.mark.parametrize("value", [None, "", "0", "1", "false", "true", "01"])
@pytest.mark.parametrize("mode", ["loop", "execute"])
def test_daemon_execution_requires_literal_one(tmp_path, value, mode):
    result = run_daemon(tmp_path, value, mode)
    assert ("--execute" in result.stdout.splitlines()) == (value == "1")
    assert result.returncode == (2 if mode == "execute" and value != "1" else 0)


@pytest.mark.parametrize("repos", [
    "--execute", "TensorPlatform --execute", "Tensor*", " ", ".", "..",
    "TensorPlatform\n--execute", "TensorPlatform\t--execute",
])
@pytest.mark.parametrize("mode", ["loop", "plan", "selfcheck"])
def test_repository_list_cannot_inject_execution_options(tmp_path, repos, mode):
    result = run_daemon(tmp_path, "0", mode, repos)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "refused" in result.stderr


def test_multiple_repositories_remain_separate_arguments(tmp_path):
    result = run_daemon(tmp_path, "0", "loop", "TensorPlatform TensorBench")
    assert result.returncode == 0
    args = result.stdout.splitlines()
    start = args.index("--repos")
    assert args[start + 1:start + 3] == ["TensorPlatform", "TensorBench"]
    assert "--execute" not in args


@pytest.mark.parametrize("diff, limit, expected", [
    (None, 4, None),
    ("abc", 4, "abc"),
    ("abcd", 4, "abcd"),
    ("abcde", 4, None),
    ("abcdef", 0, None),
    ("甲乙丙", 2, None),
])
def test_boundary_diff_budget_never_returns_a_prefix(tmp_path, diff, limit, expected):
    pr = mk_pr(1)
    rec, _, _ = make(tmp_path, [pr], {pr.key: mission(1)},
                     diffs={(REPO, pr.number): diff})
    rec.max_diff_chars = limit
    assert rec._diff_text(pr) == expected


def test_over_budget_boundary_diff_never_merges_or_writes_back(tmp_path):
    pr = mk_pr(1)
    # Two complete diff sections; the first is clean and within the budget.
    from test_merge_master import bad_diff
    complete = CLEAN_DIFF + bad_diff()
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: mission(1)},
                          diffs={(REPO, pr.number): complete})
    rec.max_diff_chars = len(CLEAN_DIFF)
    assert G.gate_boundary(CLEAN_DIFF).ok
    assert not G.gate_boundary(complete).ok
    d = rec.run_cycle().decisions[0]
    assert d.action == ACTION_LEAVE
    assert Reason.BOUNDARY_ERROR in d.reasons
    assert rec.merger.calls == [] and ledger.writes == []


def test_complete_diff_at_budget_still_uses_normal_boundary_gate(tmp_path):
    pr = mk_pr(1)
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: mission(1)})
    rec.max_diff_chars = len(CLEAN_DIFF)
    assert all(g.ok for g in rec.evaluate(pr))
    assert rec.merger.calls == [] and ledger.writes == []


# A mutable PR number is not an immutable scan input.
@pytest.mark.parametrize("base,head", [("", "b"*40), ("a"*40, ""),
    ("main", "b"*40), ("a"*40, "branch"), ("a"*39, "b"*40),
    ("a"*40, "b"*40 + "/")])
def test_compare_diff_rejects_missing_or_mutable_refs(base, head):
    http = ScriptedHttp([])
    assert GitHub(http=http, token="").compare_diff(REPO, base, head) is None
    assert http.urls == []


@pytest.mark.parametrize("response,expected", [
    ({"status": 200, "text": CLEAN_DIFF}, CLEAN_DIFF),
    ({"status": 503}, None), ({"status": 200, "text": None}, None),
])
def test_boundary_uses_exact_base_and_head(tmp_path, response, expected):
    from tools.merge_master.providers import GitHubDiffs
    pr = mk_pr(1, sha="b"*40)
    pr.base_sha = "a"*40
    http = ScriptedHttp([response])
    rec, _, _ = make(tmp_path, [pr], {pr.key: mission(1)})
    rec.diffs = GitHubDiffs(GitHub(http=http, token=""))
    assert rec._diff_text(pr) == expected
    assert http.urls == ["https://api.github.com/repos/cxs503/" + REPO
                         + "/compare/" + "a"*40 + "..." + "b"*40]
    assert pr.to_json()["base_sha"] == "a"*40


def test_both_queue_paths_capture_base_sha():
    from tools.merge_master.providers import GitHubQueue
    from tools.merge_master.cli import FileQueue
    data = {"number": 1, "state": "open", "mergeable": True,
            "mergeable_state": "clean", "head": {"sha": "b"*40},
            "base": {"ref": "main", "sha": "a"*40}}
    class Source:
        def open_prs(self, repo):
            return [data]
        def get_pr(self, repo, pr):
            return {"status": 200, "json": data}
    source = Source()
    assert GitHubQueue(source, [REPO]).list_awaiting()[0].base_sha == "a"*40
    assert FileQueue([{"repo": REPO, "number": 1}], source).list_awaiting()[0].base_sha == "a"*40


@pytest.mark.parametrize("summary,failed", [
    ("12 passed, 0 failed\n2 failed, 8 passed", 2),
    ("12 passed, 0 failed\n8 passed, 0 failed\n1 failed", 1),
    ("12 passed, 1 failed\n0 failed", 1),
    ("12 passed, 1 failed\n3 failed\n3 failed", 3),
])
def test_any_reported_failure_blocks_current_green_check(summary, failed):
    result = G.gate_tests(mission(1, checks=summary), [check()], head_sha=fixture_head(1))
    assert not result.ok
    assert result.evidence["pytest_failed"] == failed
    assert result.evidence["reason"] == Reason.TESTS_MISSING


@pytest.mark.parametrize("summary,failed", [
    ("12 passed, 0 failed\n8 passed, 0 failed", 0),
    ("12 passed", None),
    ("", None),
])
def test_no_reported_failures_preserves_current_ci_gate(summary, failed):
    result = G.gate_tests(mission(1, checks=summary), [check()], head_sha=fixture_head(1))
    assert result.ok
    assert result.evidence["pytest_failed"] == failed


@pytest.mark.parametrize("checks", [[], [check(head_sha="old")],
                                    [check(conclusion="failure")]])
def test_zero_failures_does_not_replace_current_green_ci(checks):
    assert not G.gate_tests(mission(1, checks="12 passed, 0 failed"),
                            checks, head_sha=fixture_head(1)).ok


def test_existing_minimum_passed_unchanged():
    assert not G.gate_tests(mission(1, checks="1 passed, 0 failed"),
                            [check()], head_sha=fixture_head(1), min_passed=2).ok


@pytest.mark.parametrize("summary", [
    "12 passed, 0 failed\n2 failed, 8 passed",
    "12 passed, 0 failed\n8 passed, 0 failed\n1 failed",
])
def test_later_report_failure_blocks_live_reconciler(tmp_path, summary):
    pr = mk_pr(1)
    rec, ledger, _ = make(tmp_path, [pr], {pr.key: mission(1, checks=summary)},
                          checks={(REPO, pr.head_sha): [check()]})
    decision = rec.run_cycle().decisions[0]
    assert decision.action == ACTION_LEAVE
    assert Reason.TESTS_MISSING in decision.reasons
    assert not rec.merger.calls and not ledger.writes


class OpenPRPages:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.urls = []

    def request(self, url, **kwargs):
        self.urls.append(url)
        return next(self.responses)


def open_pr_page(*numbers):
    return {"status": 200, "json": [{"number": n} for n in numbers]}


def test_open_prs_reads_all_pages():
    http = OpenPRPages(open_pr_page(1, 2), open_pr_page(3))
    result = GitHub(http=http, token="").open_prs("TensorPlatform", limit=2)
    assert [p["number"] for p in result] == [1, 2, 3]
    assert "page=2" in http.urls[1]


def test_full_last_page_requires_empty_confirmation():
    http = OpenPRPages(open_pr_page(1, 2), open_pr_page())
    assert len(GitHub(http=http, token="").open_prs("TensorPlatform", limit=2)) == 2
    assert len(http.urls) == 2


@pytest.mark.parametrize("second", [
    {"status": 503}, {"status": 200, "json": {}},
    open_pr_page(2, 3), open_pr_page(3, 3),
    open_pr_page(0), open_pr_page(True),
])
def test_incomplete_open_prs_snapshot_is_not_an_empty_or_partial_queue(second):
    with pytest.raises(RuntimeError):
        GitHub(http=OpenPRPages(open_pr_page(1, 2), second), token="").open_prs(
            "TensorPlatform", limit=2)


def test_empty_repository_is_valid():
    assert GitHub(http=OpenPRPages(open_pr_page()), token="").open_prs(
        "TensorPlatform") == []


def test_failed_repo_does_not_hide_healthy_repo_or_admit_stale_supplement():
    from tools.merge_master.providers import GitHubQueue

    class Source:
        def open_prs(self, repo):
            if repo == "Unavailable":
                raise RuntimeError("private external error")
            return [{"number": 1}, {"number": 2}, {"number": 3}]

        def get_pr(self, repo, pr):
            assert repo != "Unavailable"
            if pr == 2:
                return {"status": 503}
            if pr == 3:
                return {"status": 200, "json": {"number": 999}}
            return {"status": 200, "json": {"number": pr, "state": "open",
                    "head": {"sha": "b" * 40}, "base": {"sha": "a" * 40}}}

    queue = GitHubQueue(Source(), ["Unavailable", "Healthy"],
                        extra_prs=[("Unavailable", 4), ("Healthy", 1)])
    assert [p.key for p in queue.list_awaiting()] == ["Healthy#1"]
    assert queue.discovery_errors == {
        "Unavailable": "open_pr_snapshot_unavailable",
        "Healthy#2": "pr_detail_unavailable_or_wrong_identity",
        "Healthy#3": "pr_detail_unavailable_or_wrong_identity",
    }



def test_runtime_identity_real_checkout_and_changed_bytes(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity

    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args],
                              capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q")
    package = tmp_path / "merge_master"
    package.mkdir()
    source = package / "engine.py"
    source.write_text("value = 1\n", encoding="utf-8")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "commit", "-qm", "baseline")
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"TensorPlatform":[1]}', encoding="utf-8")
    args = SimpleNamespace(execute=False, repos=["TensorPlatform"],
                           required_check=["unit-tests"], workflow_manifest=str(manifest))
    first = startup_identity(args, package)
    assert first["checkout_revision"] == git("rev-parse", "HEAD")
    assert first["startup_package_file_count"] == 1
    assert first["source_error"] is None and first["manifest_error"] is None
    assert first["mode"] == "plan"
    assert first["configured_repos"] == ["TensorPlatform"]
    assert first["configured_required_checks"] == ["unit-tests"]
    assert first == startup_identity(args, package)

    source.write_text("value = 2\n", encoding="utf-8")
    manifest.write_text('{"TensorPlatform":[2]}', encoding="utf-8")
    args.execute = True
    second = startup_identity(args, package)
    assert second["checkout_revision"] == first["checkout_revision"]
    assert second["startup_package_source_sha256"] != first["startup_package_source_sha256"]
    assert second["startup_workflow_manifest_sha256"] != first["startup_workflow_manifest_sha256"]
    assert second["mode"] == "execute" and first["mode"] == "plan"


def test_runtime_identity_missing_evidence_is_explicit(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity

    package = tmp_path / "empty"
    package.mkdir()
    args = SimpleNamespace(execute=False, repos=[], required_check=[],
                           workflow_manifest=str(tmp_path / "missing.json"))
    result = startup_identity(args, package)
    assert result["startup_package_source_sha256"] is None
    assert result["startup_package_file_count"] == 0
    assert result["source_error"] == "ValueError"
    assert result["startup_workflow_manifest_sha256"] is None
    assert result["manifest_error"] == "FileNotFoundError"


def test_runtime_identity_rejects_linked_subpackage(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity

    package = tmp_path / "merge_master"
    package.mkdir()
    (package / "engine.py").write_text("value = 1\n", encoding="utf-8")
    outside = tmp_path / "external"
    outside.mkdir()
    (outside / "__init__.py").write_text("value = 2\n", encoding="utf-8")
    (package / "plugin").symlink_to(outside, target_is_directory=True)
    args = SimpleNamespace(execute=False, repos=[], required_check=[])
    result = startup_identity(args, package)
    assert result["source_error"] == "ValueError"
    assert result["startup_package_source_sha256"] is None
    assert result["startup_package_file_count"] == 0


def test_runtime_identity_rejects_linked_nested_subpackage(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity

    package = tmp_path / "merge_master"
    nested = package / "nested"
    nested.mkdir(parents=True)
    (nested / "engine.py").write_text("value = 1\n", encoding="utf-8")
    (nested / "loop").symlink_to(package, target_is_directory=True)
    args = SimpleNamespace(execute=False, repos=[], required_check=[])
    result = startup_identity(args, package)
    assert result["source_error"] == "ValueError"
    assert result["startup_package_source_sha256"] is None


def test_runtime_identity_rejects_linked_source_file(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity

    package = tmp_path / "merge_master"
    package.mkdir()
    external = tmp_path / "external.py"
    external.write_text("value = 1\n", encoding="utf-8")
    (package / "engine.py").symlink_to(external)
    args = SimpleNamespace(execute=False, repos=[], required_check=[])
    result = startup_identity(args, package)
    assert result["source_error"] == "ValueError"
    assert result["startup_package_source_sha256"] is None


def test_runtime_identity_preserves_digest_for_regular_nested_sources(tmp_path):
    import hashlib
    import json
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity

    package = tmp_path / "merge_master"
    nested = package / "nested"
    nested.mkdir(parents=True)
    files = {"engine.py": b"value = 1\n", "nested/plugin.py": b"value = 2\n"}
    for name, value in files.items():
        (package / name).write_bytes(value)
    expected = hashlib.sha256(json.dumps(
        {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
        sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    args = SimpleNamespace(execute=False, repos=[], required_check=[])
    result = startup_identity(args, package)
    assert result["source_error"] is None
    assert result["startup_package_file_count"] == 2
    assert result["startup_package_source_sha256"] == expected


def test_live_daemon_source_guard_accepts_unchanged_package(tmp_path):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity, require_live_source_identity

    package = tmp_path / "merge_master"
    package.mkdir()
    (package / "engine.py").write_text("value = 1\n", encoding="utf-8")
    args = SimpleNamespace(execute=True, repos=[], required_check=[])
    initial = startup_identity(args, package)["startup_package_source_sha256"]
    (tmp_path / "unrelated.md").write_text("not executable source\n", encoding="utf-8")
    require_live_source_identity(args, initial, package)


@pytest.mark.parametrize("change", ["edit", "add", "delete", "symlink", "empty", "missing_pin"])
def test_live_daemon_source_guard_refuses_drift(tmp_path, change):
    from types import SimpleNamespace
    from tools.merge_master.runtime_identity import startup_identity, require_live_source_identity

    package = tmp_path / "merge_master"
    package.mkdir()
    engine = package / "engine.py"
    engine.write_text("value = 1\n", encoding="utf-8")
    helper = package / "helper.py"
    helper.write_text("value = 2\n", encoding="utf-8")
    args = SimpleNamespace(execute=True, repos=[], required_check=[])
    initial = startup_identity(args, package)["startup_package_source_sha256"]
    if change == "edit":
        engine.write_text("value = 3\n", encoding="utf-8")
    elif change == "add":
        (package / "plugin.py").write_text("value = 4\n", encoding="utf-8")
    elif change == "delete":
        helper.unlink()
    elif change == "symlink":
        external = tmp_path / "external.py"
        external.write_text("value = 4\n", encoding="utf-8")
        (package / "plugin.py").symlink_to(external)
    elif change == "empty":
        engine.unlink()
        helper.unlink()
    elif change == "missing_pin":
        initial = None
    with pytest.raises(RuntimeError, match="live daemon .*source"):
        require_live_source_identity(args, initial, package)
