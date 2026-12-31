"""Regression for the unconditional source-tree PR workflow added by #1730.

IDs are from GitHub's #1730/#1731 exact-head queries. Removing a row is a
negative control, not a claim that the live workflow list was incomplete.
"""
from pathlib import Path

from tools.merge_master.workflow_manifest import load_required_policy, missing_workflows

MANIFEST = Path(__file__).resolve().parents[1] / "config/merge_master/required_workflows.example.json"
SOURCE_TREE_ID = 475694199


def test_source_tree_gate_is_registered():
    workflows, jobs = load_required_policy(MANIFEST, ["TensorPlatform"])
    assert SOURCE_TREE_ID in workflows["TensorPlatform"]
    assert "source-tree" in jobs["TensorPlatform"]


def test_observed_1731_workflows_cover_registry_but_green_prefix_does_not():
    workflows, _ = load_required_policy(MANIFEST, ["TensorPlatform"])
    # PR #1731, head ab0474ed97b2534a7e8c706d76330652fb4abba9.
    observed = [
        {"id": 52975313395, "workflow_id": SOURCE_TREE_ID},
        {"id": 52975313517, "workflow_id": 420974145},
        {"id": 52975313464, "workflow_id": 414025406},
        {"id": 52975313829, "workflow_id": 413774292},
        {"id": 52975313413, "workflow_id": 390141183},
    ]
    required = workflows["TensorPlatform"]
    assert missing_workflows(observed, required) == []
    assert missing_workflows(observed[1:], required) == [SOURCE_TREE_ID]
