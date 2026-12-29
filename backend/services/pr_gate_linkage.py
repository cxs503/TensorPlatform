"""Validate a mission's existing PR linkage before a lifecycle write.

A reported merge SHA is not proof of GitHub merge or independent acceptance.
This guard only prevents relinking and contradictory terminal reports.
"""
from __future__ import annotations


def linkage_problem(gate, *, repo, pr, state, sha):
    """Return a stable error code or None; never modify the stored record."""
    if not isinstance(gate, dict):
        return "invalid_prior_pr_gate"
    if not isinstance(repo, str) or not repo.strip() or repo != repo.strip():
        return "invalid_pr_repository"
    if type(pr) is not int or pr <= 0:
        return "invalid_pr_number"
    if "repo" in gate or "pr" in gate:
        previous_repo, previous_pr = gate.get("repo"), gate.get("pr")
        if (not isinstance(previous_repo, str) or not previous_repo.strip()
                or previous_repo != previous_repo.strip()
                or type(previous_pr) is not int or previous_pr <= 0):
            return "invalid_prior_pr_identity"
        if previous_repo.casefold() != repo.casefold() or previous_pr != pr:
            return "pr_identity_changed"
    if gate.get("state") == "merged":
        if state != "merged":
            return "merged_pr_state_regression"
        previous_sha = gate.get("sha")
        if previous_sha and previous_sha != sha:
            return "merged_pr_sha_changed"
    return None
