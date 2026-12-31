"""Required workflow IDs cannot be inferred from the observed successful runs."""
import json

import pytest

from tools.merge_master.workflow_manifest import load_required_workflows, missing_workflows


@pytest.mark.parametrize("raw", ["{}", "[]", '{"A":[]}', '{"A":[true]}',
    '{"A":[0]}', '{"A":[1,1]}', '{"A":["1"]}', '{"A":[1],"A":[2]}'])
def test_invalid_manifest(tmp_path, raw):
    p = tmp_path / "required.json"
    p.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError):
        load_required_workflows(p, ["A"])


def test_repo_coverage(tmp_path):
    p = tmp_path / "required.json"
    p.write_text(json.dumps({"A": [1], "B": [2, 3]}), encoding="utf-8")
    assert load_required_workflows(p, ["A", "B"]) == {"A": (1,), "B": (2, 3)}
    with pytest.raises(ValueError, match="missing required workflow manifest"):
        load_required_workflows(p, ["A", "C"])


def test_missing_required_workflow_on_real_observed_ids():
    # Public TensorPlatform #1504: these are actual GitHub workflow/run IDs.
    observed = [{"id": 50575358279, "workflow_id": 414025406},
                {"id": 50575358290, "workflow_id": 413774292},
                {"id": 50575358341, "workflow_id": 420974145},
                {"id": 50575358320, "workflow_id": 390141183}]
    required = [414025406, 413774292, 420974145, 390141183]
    assert missing_workflows(observed, required) == []
    # Deliberately remove the full-CI record: negative control, not a live snapshot.
    assert missing_workflows(observed[:-1], required) == [390141183]


@pytest.mark.parametrize("run", [{"id": 1}, {"workflow_id": True}, {"workflow_id": "1"}])
def test_invalid_workflow_identity(run):
    with pytest.raises(ValueError):
        missing_workflows([run], [1])



def test_pinned_policy_matches_exact_startup_bytes(tmp_path):
    from hashlib import sha256
    from tools.merge_master.workflow_manifest import load_required_policy

    p = tmp_path / "required.json"
    raw = b'{"A":{"workflow_ids":[1,2],"required_checks":["test"]}}\r\n'
    p.write_bytes(raw)
    digest = sha256(raw).hexdigest()
    assert load_required_policy(p, ["A"], expected_sha256=digest) == (
        {"A": (1, 2)}, {"A": ("test",)})


@pytest.mark.parametrize("replacement", [b'{"A":[1]}', b'{"A":[1,2]}\n',
                                         b'{"A":[1,2],"B":[3]}'])
def test_pinned_policy_rejects_changed_bytes(tmp_path, replacement):
    from hashlib import sha256
    from tools.merge_master.workflow_manifest import load_required_policy

    p = tmp_path / "required.json"
    raw = b'{"A":[1,2]}'
    p.write_bytes(replacement)
    with pytest.raises(ValueError, match="changed since daemon startup"):
        load_required_policy(p, ["A"], expected_sha256=sha256(raw).hexdigest())
    # Read-only/unpinned callers still validate the currently selected policy.
    assert load_required_policy(p, ["A"])[0]["A"]



def test_live_daemon_holds_before_reconcile_on_manifest_drift(tmp_path, monkeypatch):
    from tools.merge_master import cli

    p = tmp_path / "required.json"
    p.write_text('{"TensorPlatform":[1,2]}', encoding="utf-8")

    def changed_environment(args):
        p.write_text('{"TensorPlatform":[1]}', encoding="utf-8")
        return {}

    monkeypatch.setattr(cli, "_ledger_and_audit", changed_environment)
    args = cli.build_parser().parse_args([
        "daemon", "--execute", "--max-cycles", "1", "--include-recent", "0",
        "--outdir", str(tmp_path), "--required-check=test",
        "--workflow-manifest", str(p)])
    assert cli.cmd_daemon(args) == 0
    heartbeat = json.loads((tmp_path / "heartbeat.json").read_text())
    assert "workflow manifest changed since daemon startup" in heartbeat["error"]
    assert not (tmp_path / "last_cycle.json").exists()


@pytest.mark.parametrize("raw,repos", [
    ('{"TensorPlatform":[1],"tensorplatform":[2]}', ["TensorPlatform"]),
    ('{"TensorPlatform":[1],"TENSORPLATFORM":[1]}', ["TensorPlatform", "TENSORPLATFORM"]),
    ('{"TensorPlatform":[1]}', ["TensorPlatform", "TensorPlatform"]),
])
def test_manifest_rejects_duplicate_repository_identity(tmp_path, raw, repos):
    p = tmp_path / "required.json"
    p.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate repository identity"):
        load_required_workflows(p, repos)


def test_platform_example_has_explicit_workflow_and_job_policy():
    from pathlib import Path
    from tools.merge_master.workflow_manifest import load_required_policy

    p = Path(__file__).resolve().parents[1] / "config/merge_master/required_workflows.example.json"
    workflows, jobs = load_required_policy(p, ["TensorPlatform"])
    assert workflows["TensorPlatform"] == (390141183, 413774292, 414025406, 420974145, 475694199)
    assert set(jobs["TensorPlatform"]) == {
        "contract tests", "research factory checks", "backend suite", "frontend",
        "capability audit + regression gate", "capability evidence collection (execution evidence layer)",
        "drift", "merge-master-tests", "source-tree",
    }


def test_distinct_repository_identity_keeps_separate_policy(tmp_path):
    p = tmp_path / "required.json"
    p.write_text('{"TensorPlatform":[1],"TensorLBM":[2]}', encoding="utf-8")
    assert load_required_workflows(p, ["TensorPlatform", "TensorLBM"]) == {
        "TensorPlatform": (1,), "TensorLBM": (2,),
    }


@pytest.mark.parametrize("entry", [
    {"repo": "B", "number": 1},
    {"repo": "a", "number": 1},
    {"repo": "A", "number": True},
    {"repo": "A", "number": "1"},
    {"repo": "A", "number": 0},
    {"repo": "A"},
])
def test_execution_queue_rejects_unscoped_or_invalid_pr(tmp_path, entry):
    from tools.merge_master import workflow_manifest as policy

    manifest = tmp_path / "required.json"
    manifest.write_text(json.dumps({"A": {"workflow_ids": [1],
                                         "required_checks": ["test"]}, "B": [2]}))
    workflows, jobs = policy.load_required_policy(manifest, ["A"])
    assert "B" in workflows and "B" not in jobs
    queue = tmp_path / "queue.json"
    queue.write_text(json.dumps([entry]))
    with pytest.raises(ValueError):
        policy.validate_execution_queue(json.loads(queue.read_text()), ["A"])


def test_execution_queue_allows_configured_prs_and_empty_queue():
    from tools.merge_master import workflow_manifest as policy

    policy.validate_execution_queue([], ["A"])
    policy.validate_execution_queue([{"repo": "A", "number": 1},
                                     {"repo": "B", "number": 1}], ["A", "B"])


def test_execution_queue_rejects_duplicate_pr():
    from tools.merge_master import workflow_manifest as policy

    row = {"repo": "A", "number": 1}
    with pytest.raises(ValueError, match="duplicate"):
        policy.validate_execution_queue([row, dict(row)], ["A"])


def test_live_reconciler_rejects_extra_repo_before_provider_access(tmp_path):
    from tools.merge_master.cli import _build_reconciler, build_parser

    manifest = tmp_path / "required.json"
    manifest.write_text(json.dumps({
        "TensorPlatform": {"workflow_ids": [1], "required_checks": ["test"]},
        "TensorLBM": [2],
    }))
    queue = tmp_path / "queue.json"
    queue.write_text(json.dumps([{"repo": "TensorLBM", "number": 1}]))
    args = build_parser().parse_args([
        "cycle", "--execute", "--repos", "TensorPlatform",
        "--workflow-manifest", str(manifest), "--queue", str(queue),
    ])
    # No provider credentials or provider instances are supplied: this must
    # fail at the scope guard, before the reconciler can access any provider.
    with pytest.raises(ValueError, match="outside configured scope"):
        _build_reconciler(args, {}, False, json.loads(queue.read_text()))


def test_policy_audit_real_example_reports_missing_repositories():
    from pathlib import Path
    from tools.merge_master.policy_audit import audit_policy_coverage

    p = Path(__file__).resolve().parents[1] / "config/merge_master/required_workflows.example.json"
    result = audit_policy_coverage(p, ["TensorPlatform", "TensorLBM", "TensorPhysics"])
    assert result["covered_repositories"] == ["TensorPlatform"]
    assert result["missing_workflow_policy"] == ["TensorLBM", "TensorPhysics"]
    assert not result["coverage_complete"]
    assert not result["approval_verified"]


def test_policy_audit_distinguishes_workflow_only_and_extra(tmp_path):
    from tools.merge_master.policy_audit import audit_policy_coverage

    p = tmp_path / "policy.json"
    p.write_text(json.dumps({"A": [1], "B": {"workflow_ids": [2], "required_checks": ["tests"]}}))
    result = audit_policy_coverage(p, ["A", "C"])
    assert result["missing_workflow_policy"] == ["C"]
    assert result["missing_job_policy"] == ["A"]
    assert result["outside_inventory"] == ["B"]
    assert not result["coverage_complete"]


def test_policy_audit_complete_is_not_approval(tmp_path):
    from tools.merge_master.policy_audit import audit_policy_coverage

    p = tmp_path / "policy.json"
    p.write_text('{"A":{"workflow_ids":[1],"required_checks":["tests"]}}')
    result = audit_policy_coverage(p, ["A"])
    assert result["coverage_complete"] is True
    assert result["approval_verified"] is False


@pytest.mark.parametrize("inventory", [[], ["A", "a"], [True], ["owner/A"], "A"])
def test_policy_audit_rejects_invalid_inventory(tmp_path, inventory):
    from tools.merge_master.policy_audit import audit_policy_coverage

    p = tmp_path / "policy.json"
    p.write_text('{"A":[1]}')
    with pytest.raises(ValueError):
        audit_policy_coverage(p, inventory)


def test_policy_audit_rejects_invalid_manifest(tmp_path):
    from tools.merge_master.policy_audit import audit_policy_coverage

    p = tmp_path / "policy.json"
    p.write_text('{"A":[1],"A":[2]}')
    with pytest.raises(ValueError):
        audit_policy_coverage(p, ["A"])
