"""Regression through the real ledger decoder and G1 gate, no live merges."""
import pytest

from tools.merge_master.gates import gate_acceptance
from tools.merge_master.model import PullRequest
from tools.merge_master.providers import PlatformLedger


@pytest.mark.parametrize("evidence, expected, head_state, base_state", [
    ({"head_commit": "a" * 40, "base_commit": "b" * 40}, True, "matched", "matched"),
    ({"head_commit": "c" * 40, "base_commit": "b" * 40}, False, "mismatch", "matched"),
    ({"head_commit": "a" * 40, "base_commit": "c" * 40}, False, "matched", "mismatch"),
    ({"head_commit": True}, False, "invalid", "missing"),
    ({}, False, "missing", "missing"),
    ({"head_commit": "a" * 40}, False, "matched", "missing"),
    ({"base_commit": "b" * 40}, False, "missing", "matched"),
])
def test_ledger_declared_commits(evidence, expected, head_state, base_state):
    row = {"id": 123, "repo": "TensorPlatform", "status": "awaiting_pr_merge",
           "result": {"accepted": True, "decided_by": "reviewer", "pr_gate": {"pr": 42},
                      "evidence": evidence}}
    record = PlatformLedger._record(row)
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40, base_sha="b" * 40)
    outcome = gate_acceptance(record, pr=pr)
    assert outcome.ok is expected
    assert outcome.evidence["head_commit_binding"] == head_state
    assert outcome.evidence["base_commit_binding"] == base_state
    assert outcome.evidence["commit_binding_verified"] is (
        head_state == base_state == "matched")
    assert record.to_json()["evidence_head_commit"] == record.evidence_head_commit
    assert record.to_json()["evidence_base_commit"] == record.evidence_base_commit


def test_merged_pr_base_tip_is_not_historical_approval_base():
    record = PlatformLedger._record({
        "id": 123, "repo": "TensorPlatform", "status": "succeeded",
        "result": {"accepted": True, "decided_by": "reviewer", "pr_gate": {"pr": 42},
                   "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40}}})
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="c" * 40, state="closed", merged=True)
    outcome = gate_acceptance(record, pr=pr)
    assert outcome.ok
    assert outcome.evidence["base_commit_binding"] == "not_checked_after_merge"
    assert not outcome.evidence["commit_binding_verified"]


def test_blanket_approval_cannot_authorize_merge_even_with_matching_sha():
    record = PlatformLedger._record({
        "id": 123, "repo": "TensorPlatform", "status": "awaiting_pr_merge",
        "result": {"accepted": True, "decided_by": "eco_admin",
                   "decision_note": "[auto-approve] TP_AUTO_APPROVE_DEV_ACCEPTANCE: approved",
                   "pr_gate": {"pr": 42},
                   "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40}}})
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="b" * 40)
    outcome = gate_acceptance(record, pr=pr)
    assert not outcome.ok
    assert outcome.evidence["commit_binding_verified"]
    assert outcome.evidence["approval_channel"] == "blanket_auto_approval"
    assert "blanket_auto_approval_not_independent" in outcome.detail


@pytest.mark.parametrize("note", [
    "[auto-approve] OTHER_POLICY: approved",
    "  [AUTO-APPROVE]  another policy: approved",
    "[auto-approve]",
])
def test_unverified_automatic_channel_cannot_authorize_merge(note):
    record = PlatformLedger._record({
        "id": 123, "repo": "TensorPlatform", "status": "awaiting_pr_merge",
        "result": {"accepted": True, "decided_by": "reviewer",
                   "decision_note": note, "pr_gate": {"pr": 42},
                   "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40}}})
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="b" * 40)
    outcome = gate_acceptance(record, pr=pr)
    assert not outcome.ok
    assert outcome.evidence["commit_binding_verified"]
    assert outcome.evidence["approval_channel"] == "other_auto_approval_unverified"
    assert "auto_approval_channel_unverified" in outcome.detail

@pytest.mark.parametrize("prefix", [" " * 200, "\t\n" * 101, "\u2003" * 201])
@pytest.mark.parametrize("note, channel", [
    ("[auto-approve] TP_AUTO_APPROVE_DEV_ACCEPTANCE: approved", "blanket_auto_approval"),
    ("[AUTO-APPROVE] OTHER_POLICY: approved", "other_auto_approval_unverified"),
])
def test_bounded_ledger_note_keeps_explicit_automatic_approval_marker(prefix, note, channel):
    record = PlatformLedger._record({
        "id": 123, "repo": "TensorPlatform", "status": "awaiting_pr_merge",
        "result": {"accepted": True, "decided_by": "reviewer",
                   "decision_note": prefix + note, "pr_gate": {"pr": 42},
                   "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40}}})
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="b" * 40)
    outcome = gate_acceptance(record, pr=pr)
    assert len(record.notes) <= 200
    assert not outcome.ok
    assert outcome.evidence["approval_channel"] == channel
    assert outcome.evidence["commit_binding_verified"]


@pytest.mark.parametrize("before, after", [
    ("review A", "review B"),
    ("x" * 200 + "approved scope A", "x" * 200 + "approved scope B"),
    (None, ""),
    ("review", " review"),
])
def test_refresh_snapshot_binds_full_decision_note(before, after):
    def record(note):
        return PlatformLedger._record({
            "id": 123, "repo": "TensorPlatform", "status": "awaiting_pr_merge",
            "result": {"accepted": True, "decided_by": "reviewer",
                       "decision_note": note, "pr_gate": {"pr": 42},
                       "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40}}})
    first, second = record(before), record(after)
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="b" * 40)
    assert gate_acceptance(first, pr=pr).ok
    assert gate_acceptance(second, pr=pr).ok
    assert first.evidence_sha256 == second.evidence_sha256
    assert first.to_json() != second.to_json()
    assert first.to_json() == record(before).to_json()
    assert "notes" not in first.to_json()
    assert len(first.to_json()["decision_note_sha256"]) == 64


def test_refresh_snapshot_binds_decision_note_presence():
    row = {"id": 123, "repo": "TensorPlatform", "status": "awaiting_pr_merge",
           "result": {"accepted": True, "decided_by": "reviewer", "pr_gate": {"pr": 42}}}
    absent = PlatformLedger._record(row)
    row["result"]["decision_note"] = None
    explicit_null = PlatformLedger._record(row)
    assert absent.notes == explicit_null.notes
    assert absent.to_json() != explicit_null.to_json()
