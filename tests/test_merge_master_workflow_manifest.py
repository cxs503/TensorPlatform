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
