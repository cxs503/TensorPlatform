"""Disk-backed plan/live retry queue isolation; no network or fake providers."""
import json

import pytest

from tools.merge_master.audit import AuditLog
from tools.merge_master.engine import Reconciler
from tools.merge_master.model import ACTION_LEAVE, ACTION_MERGE, Decision, PullRequest, Reason


def engine(tmp_path, *, dry_run):
    state = tmp_path / "state.json"
    prior = {"sha": "a" * 40, "attempts": 7, "reasons": ["writeback_failed"]}
    state.write_text(json.dumps({"queue": {"TensorPlatform#1": prior}}))
    rec = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                     merger=None, audit=AuditLog(str(tmp_path / "audit.jsonl")),
                     state_path=str(state), dry_run=dry_run)
    return rec, state, prior


@pytest.mark.parametrize("action,reasons", [
    (ACTION_LEAVE, [Reason.QUALITY_RED]), (ACTION_MERGE, [Reason.DRY_RUN]),
])
def test_plan_does_not_overwrite_live_retry(tmp_path, action, reasons):
    rec, state, prior = engine(tmp_path, dry_run=True)
    pr = PullRequest("TensorPlatform", 1, "b" * 40)
    rec._remember(Decision(pr=pr, action=action, reasons=reasons), {})
    saved = json.loads(state.read_text())
    assert saved["queue"][pr.key] == prior
    assert saved["planned_queue"][pr.key]["sha"] == pr.head_sha


@pytest.mark.parametrize("action", [ACTION_LEAVE, ACTION_MERGE])
def test_live_retry_behavior_preserved(tmp_path, action):
    rec, state, _ = engine(tmp_path, dry_run=False)
    pr = PullRequest("TensorPlatform", 1, "b" * 40)
    rec._remember(Decision(pr=pr, action=action, reasons=[Reason.QUALITY_RED]), {})
    saved = json.loads(state.read_text())
    if action == ACTION_MERGE:
        assert pr.key not in saved["queue"]
    else:
        assert saved["queue"][pr.key]["sha"] == pr.head_sha
    assert "planned_queue" not in saved


def test_plan_reconcile_error_does_not_overwrite_live_retry(tmp_path):
    rec, state, prior = engine(tmp_path, dry_run=True)
    pr = PullRequest("TensorPlatform", 1, "b" * 40)
    # Missing ledger is a real local configuration failure, no remote request.
    report = rec.run_cycle(prs=[pr])
    assert Reason.MERGE_FAILED in report.decisions[0].reasons
    saved = json.loads(state.read_text())
    assert saved["queue"][pr.key] == prior
    assert saved["planned_queue"][pr.key]["sha"] == pr.head_sha


@pytest.mark.parametrize("head_changed,mission_changed", [(True, False), (False, True), (True, True), (False, False)])
def test_merge_receipt_not_relabelled_for_different_identity(tmp_path, head_changed, mission_changed):
    rec, state, _ = engine(tmp_path, dry_run=False)
    previous = {"sha": "a" * 40, "mission_id": 42, "merge_commit": "c" * 40,
                "action": ACTION_MERGE, "reasons": [], "attempts": 1}
    pr = PullRequest("TensorPlatform", 1, ("b" if head_changed else "a") * 40)
    decision = Decision(pr=pr, action=ACTION_LEAVE, reasons=[Reason.QUALITY_RED],
                        mission_id=43 if mission_changed else 42)
    rec._remember(decision, previous)
    saved = json.loads(state.read_text())["decided"][pr.key]
    assert saved["merge_commit"] == (None if head_changed or mission_changed else "c" * 40)
    assert saved["sha"] == pr.head_sha
    assert saved["mission_id"] == decision.mission_id


@pytest.mark.parametrize("initial_attempts", [0, 7])
def test_stale_open_observation_preserves_execution_identity_across_restarts(tmp_path, initial_attempts):
    rec, state, _ = engine(tmp_path, dry_run=False)
    pr = PullRequest("TensorPlatform", 1, "a" * 40)
    prior = {"sha": pr.head_sha, "mission_id": 42, "merge_commit": "c" * 40,
             "action": ACTION_MERGE, "reasons": [], "attempts": 1}
    # A disk-backed receipt from an earlier execution; current mission ledger
    # is unavailable. No network, mock providers or merge calls are involved.
    rec.state["decided"] = {pr.key: prior}
    if initial_attempts == 0:
        rec.state["queue"].pop(pr.key, None)
    else:
        assert rec.state["queue"][pr.key]["attempts"] == initial_attempts
    rec._save_state()
    for attempt in range(1, 4):
        rec = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                         merger=None, audit=AuditLog(str(tmp_path / "audit.jsonl")),
                         state_path=str(state), dry_run=False)
        decision = rec.reconcile_pr(pr)
        assert decision.action == ACTION_LEAVE
        assert Reason.MERGE_EVIDENCE_MISSING in decision.reasons
        assert decision.merge_commit is None
        saved = json.loads(state.read_text())
        assert saved["decided"][pr.key] == prior
        assert saved["queue"][pr.key]["reasons"] == decision.reasons
    assert saved["queue"][pr.key]["attempts"] == initial_attempts + 3


def test_disabled_gate_refusal_preserves_execution_receipt_on_disk(tmp_path):
    from tools.merge_master.gates import GateSuite

    rec, state, _ = engine(tmp_path, dry_run=False)
    pr = PullRequest("TensorPlatform", 1, "a" * 40)
    prior = {"sha": pr.head_sha, "mission_id": 42, "merge_commit": "c" * 40,
             "action": ACTION_MERGE, "reasons": [], "attempts": 1}
    rec.state["decided"] = {pr.key: prior}
    rec._save_state()
    rec = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                     merger=None, audit=AuditLog(str(tmp_path / "audit.jsonl")),
                     state_path=str(state), dry_run=False,
                     gates=GateSuite(disabled=["G1"]))
    refused = rec.reconcile_pr(pr)
    assert refused.action == ACTION_LEAVE
    assert refused.reasons == [Reason.QUALITY_MISSING]
    assert refused.merge_commit is None
    assert json.loads(state.read_text())["decided"][pr.key] == prior
    # Restoring the configuration still cannot execute the same stale PR.
    rec = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                     merger=None, audit=AuditLog(str(tmp_path / "audit.jsonl")),
                     state_path=str(state), dry_run=False)
    decision = rec.reconcile_pr(pr)
    assert decision.action == ACTION_LEAVE
    assert Reason.MERGE_EVIDENCE_MISSING in decision.reasons
    assert json.loads(state.read_text())["decided"][pr.key] == prior


@pytest.mark.parametrize("observed_merge_sha", ["c" * 40, "d" * 40, ""])
def test_merged_observation_without_mission_keeps_original_execution_receipt(
        tmp_path, observed_merge_sha):
    rec, state, _ = engine(tmp_path, dry_run=False)
    pr = PullRequest("TensorPlatform", 1, "a" * 40)
    prior = {"sha": pr.head_sha, "mission_id": 42, "merge_commit": "c" * 40,
             "action": ACTION_MERGE, "reasons": [], "attempts": 1}
    rec.state["decided"] = {pr.key: prior}
    rec._save_state()
    observed = PullRequest("TensorPlatform", 1, pr.head_sha, state="closed",
                           merged=True, merge_commit_sha=observed_merge_sha)
    decision = rec.reconcile_pr(observed)
    assert Reason.MERGE_EVIDENCE_MISSING in decision.reasons
    assert decision.mission_id is None
    saved = json.loads(state.read_text())
    assert saved["decided"][pr.key] == prior
    assert not saved.get("writeback_pending")
    assert not saved.get("observed_merge_receipts")
    # A stale open observation after restart must not re-enter the executor.
    rec = Reconciler(queue=None, ledger=None, checks=None, diffs=None,
                     merger=None, audit=AuditLog(str(tmp_path / "audit.jsonl")),
                     state_path=str(state), dry_run=False)
    decision = rec.reconcile_pr(pr)
    assert decision.action == ACTION_LEAVE
    assert Reason.MERGE_EVIDENCE_MISSING in decision.reasons
    assert decision.merge_commit is None
    assert json.loads(state.read_text())["decided"][pr.key] == prior
