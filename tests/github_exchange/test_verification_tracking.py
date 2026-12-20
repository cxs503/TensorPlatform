"""Exercise the real dispatcher, local Git checks, ETag database and restart path."""
import subprocess

import pytest

from github_exchange.protocol import WorkPackage
from github_exchange.reconciler import GitHubReconciler, LocalMapping, ReconcilerConfig


def launch(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    git("init", "-q")
    commits = []
    for i in range(2):
        (tmp_path / "value").write_text(f"{i}\n")
        git("add", "value")
        git("-c", "user.email=local@example.invalid", "-c", "user.name=Local",
            "commit", "-qm", f"revision {i}")
        commits.append(git("rev-parse", "HEAD"))
    base, head = commits
    wp = WorkPackage("wp", "example/repo", "check patch", ["clean diff"],
                     "git diff --check HEAD^ HEAD", base_sha=base)
    wp.generate_exchange_id()
    runs = []

    def submit(repo, pr, sha, command):
        assert (repo, pr, sha, command) == (wp.repo, 7, head, wp.repro_command)
        process = subprocess.Popen(["git", "diff", "--check", base, sha], cwd=tmp_path)
        runs.append(process)
        return str(process.pid)

    cfg = ReconcilerConfig(wp.repo, etag_db=str(tmp_path / "etag.sqlite"),
                           mapping_path=str(tmp_path / "mapping.json"), on_verify_submit=submit)
    with GitHubReconciler(cfg) as exchange:
        exchange.mapping.wp_to_issue["wp"] = 2
        exchange.mapping.issue_to_wp[2] = "wp"
        rid = exchange._submit_verification(wp.repo, 7, head, base, wp)
        assert rid and runs[0].wait(timeout=10) == 0
        assert not exchange._check_sha_verified(wp.repo, head)
    record = dict(exchange_id=wp.exchange_id, run_id=rid, head_sha=head, base_sha=base,
                  pr_number=7, attempt=wp.attempt, source_tree_id=git("rev-parse", "HEAD^{tree}"),
                  command=wp.repro_command, environment={"git": git("--version")},
                  tests_passed=1, tests_failed=0, tests_skipped=0,
                  exit_code=runs[0].returncode, verdict="passed")
    return cfg, wp, record, runs


def test_restart_does_not_promote_or_resubmit(tmp_path):
    cfg, wp, record, runs = launch(tmp_path)
    with GitHubReconciler(cfg) as again:
        assert not again._check_sha_verified(wp.repo, record["head_sha"])
        assert again.mapping.wp_to_pr["wp"] == 7
        assert again.mapping.pr_to_wp[7] == "wp"
        assert again._submit_verification(wp.repo, 7, record["head_sha"], wp.base_sha, wp) is None
        assert len(runs) == 1
        assert again.mapping.pending_runs["wp"].receipt(record).run_id == record["run_id"]


@pytest.mark.parametrize("key", ["head_sha", "base_sha", "run_id", "exchange_id", "command",
                                 "attempt", "pr_number", "verdict", "tests_failed",
                                 "exit_code", "tests_skipped", "schema_version"])
def test_unbound_or_inconsistent_receipt(tmp_path, key):
    cfg, wp, record, _ = launch(tmp_path)
    pending = LocalMapping.load(cfg.mapping_path).pending_runs["wp"]
    assert pending.receipt({**record, key: 9}) is None
    assert pending.receipt({**record, "verdict": "failed", "exit_code": 2}).verdict == "failed"
    assert pending.matches_pr(7, wp.base_sha, record["head_sha"])
    assert not pending.matches_pr(7, record["head_sha"], record["head_sha"])
    assert not pending.matches_pr(7, wp.base_sha, wp.base_sha)
    assert not pending.matches_pr(8, wp.base_sha, record["head_sha"])


def test_command_and_scope():
    from github_exchange.pending import authorized_verify, scope

    assert authorized_verify({"body": "/verify", "author_association": "OWNER"})
    assert not authorized_verify({"body": "/verify"})
    assert not authorized_verify({"body": "/verify", "author_association": "CONTRIBUTOR"})
    assert not authorized_verify({"body": "quoted\n/verify", "author_association": "MEMBER"})
    wp = WorkPackage("wp", "example/repo", "check", ["clean diff"], "git diff --check")
    original = scope(wp)
    wp.status = "exchange:pr-ready"
    assert original == scope(wp)
    wp.repro_command += " HEAD"
    assert original != scope(wp)


def test_legacy_mapping_is_readable_but_not_a_scope(tmp_path):
    path = tmp_path / "legacy.json"
    path.write_text('{"issue_to_wp":{"2":"wp"},"verified_shas":{"repo":["old"]}}')
    saved = LocalMapping.load(path)
    assert saved.issue_to_wp[2] == "wp"
    assert not saved.pending_runs and not saved.scopes and not saved.completed


def test_changed_result_after_partial_delivery(tmp_path):
    from github_exchange.pending import digest
    cfg, wp, record, _ = launch(tmp_path)
    mapping = LocalMapping.load(cfg.mapping_path)
    pending = mapping.pending_runs["wp"]
    pending.posted_pr = True
    pending.receipt_hash = digest(pending.receipt(record).to_dict())
    mapping.save(cfg.mapping_path)
    restored = LocalMapping.load(cfg.mapping_path).pending_runs["wp"]
    assert restored.posted_pr and not restored.posted_issue
    assert restored.receipt(record).verdict == "passed"
    assert restored.receipt({**record, "tests_passed": 2}) is None
