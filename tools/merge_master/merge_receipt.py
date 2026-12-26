"""Verify an observed merge against a local execution receipt, not a PR head."""
from __future__ import annotations

import re


def matching_receipt(record, *, head_sha, merge_sha, mission_id):
    """Only an exact, nonempty Git object and mission identity can match."""
    if not isinstance(record, dict) or type(mission_id) is not int or mission_id <= 0:
        return False
    if not all(isinstance(s, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", s)
               and s != "0" * len(s) for s in (head_sha, merge_sha)):
        return False
    return (record.get("sha") == head_sha and record.get("merge_commit") == merge_sha
            and type(record.get("mission_id")) is int and record["mission_id"] == mission_id)


def prior_execution_matches(previous, *, head_sha, merge_sha, mission_id):
    """An old plan or an observed external merge is not an execution receipt."""
    if not isinstance(previous, dict):
        return False
    reasons = previous.get("reasons")
    return (previous.get("action") == "MERGE"
            and isinstance(reasons, list)
            and all(isinstance(reason, str) for reason in reasons)
            and "dry_run_eligible" not in reasons
            and matching_receipt(previous, head_sha=head_sha, merge_sha=merge_sha,
                                 mission_id=mission_id))
