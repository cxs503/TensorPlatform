import copy

import pytest

from services.pr_gate_linkage import linkage_problem


@pytest.mark.parametrize("gate,repo,pr,state,sha,expected", [
    ({}, "TensorPlatform", 42, "open", None, None),
    ({"repo": "TensorPlatform", "pr": 42, "state": "open"}, "tensorplatform", 42, "merged", "a" * 40, None),
    ({"repo": "TensorPlatform", "pr": 42}, "TensorPlatform", 43, "merged", "a" * 40, "pr_identity_changed"),
    ({"repo": "TensorPlatform", "pr": 42}, "TensorPhysics", 42, "open", None, "pr_identity_changed"),
    ({"repo": "TensorPlatform"}, "TensorPlatform", 42, "open", None, "invalid_prior_pr_identity"),
    ({"repo": "TensorPlatform", "pr": True}, "TensorPlatform", 1, "open", None, "invalid_prior_pr_identity"),
    ({}, " TensorPlatform", 42, "open", None, "invalid_pr_repository"),
    ({}, "TensorPlatform", True, "open", None, "invalid_pr_number"),
    ([], "TensorPlatform", 42, "open", None, "invalid_prior_pr_gate"),
    ({"repo": "TensorPlatform", "pr": 42, "state": "merged", "sha": "a" * 40}, "TensorPlatform", 42, "open", None, "merged_pr_state_regression"),
    ({"repo": "TensorPlatform", "pr": 42, "state": "merged", "sha": "a" * 40}, "TensorPlatform", 42, "closed", None, "merged_pr_state_regression"),
    ({"repo": "TensorPlatform", "pr": 42, "state": "merged", "sha": "a" * 40}, "TensorPlatform", 42, "merged", "b" * 40, "merged_pr_sha_changed"),
    ({"repo": "TensorPlatform", "pr": 42, "state": "merged", "sha": "a" * 40}, "TensorPlatform", 42, "merged", None, "merged_pr_sha_changed"),
    ({"repo": "TensorPlatform", "pr": 42, "state": "merged", "sha": "a" * 40}, "TensorPlatform", 42, "merged", "a" * 40, None),
    ({"repo": "TensorPlatform", "pr": 42, "state": "merged"}, "TensorPlatform", 42, "merged", "a" * 40, None),
    ({"repo": "TensorPlatform", "pr": 42, "state": "open"}, "TensorPlatform", 42, "closed", None, None),
])
def test_linkage(gate, repo, pr, state, sha, expected):
    before = copy.deepcopy(gate)
    assert linkage_problem(gate, repo=repo, pr=pr, state=state, sha=sha) == expected
    assert gate == before
