"""Exercise G1 on actual model records; never invoke remote merges."""
import pytest

from tools.merge_master.gates import gate_acceptance
from tools.merge_master.model import MissionRecord, PullRequest, Reason


@pytest.mark.parametrize("head,base,expected", [
    (None, None, False), ("a" * 40, None, False),
    (None, "b" * 40, False), ("a" * 40, "b" * 40, True),
    ("c" * 40, "b" * 40, False), ("a" * 40, "c" * 40, False),
    ("", "b" * 40, False), ("a" * 40, "", False),
])
def test_open_pr_requires_both_bindings(head, base, expected):
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="b" * 40)
    mission = MissionRecord(mission_id=123, repo=pr.repo, pr_number=pr.number,
                            status="awaiting_pr_merge", accepted=True,
                            decided_by="reviewer", evidence_head_commit=head,
                            evidence_base_commit=base)
    outcome = gate_acceptance(mission, pr=pr)
    assert outcome.ok is expected
    assert outcome.evidence["commit_binding_verified"] is expected
    if not expected:
        assert outcome.evidence["reason"] == Reason.ACCEPTANCE_MISSING


def test_historical_merge_does_not_reinterpret_new_base_tip_as_approval():
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="c" * 40, state="closed", merged=True)
    mission = MissionRecord(mission_id=123, repo=pr.repo, pr_number=pr.number,
                            status="succeeded", accepted=True, decided_by="reviewer",
                            evidence_head_commit="a" * 40, evidence_base_commit="b" * 40)
    outcome = gate_acceptance(mission, pr=pr)
    assert outcome.ok
    assert outcome.evidence["base_commit_binding"] == "not_checked_after_merge"
    assert not outcome.evidence["commit_binding_verified"]


def test_no_pr_record_remains_diagnostic_only():
    mission = MissionRecord(mission_id=123, status="succeeded", accepted=True,
                            decided_by="reviewer")
    outcome = gate_acceptance(mission)
    assert outcome.ok
    assert not outcome.evidence["commit_binding_verified"]
