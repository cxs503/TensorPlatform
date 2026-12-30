"""Validate the actual mission pr-gate response before dropping retry evidence."""


import re


def confirmed_writeback(response, *, mission_id, state, repo, pr, sha):
    if not isinstance(response, dict) or response.get("status") != 200:
        return False
    # A matching null or malformed SHA cannot identify a completed merge.
    # Open/closed lifecycle receipts may legitimately have no commit yet.
    if state == "merged" and (not isinstance(sha, str)
            or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) is None
            or sha == "0" * len(sha)):
        return False
    body = response.get("json")
    if not isinstance(body, dict):
        return False
    expected_status = {"merged": "succeeded", "open": "awaiting_pr_merge",
                       "closed": "failed"}.get(state)
    gate = body.get("pr_gate")
    if expected_status is None or not isinstance(gate, dict):
        return False
    return (type(mission_id) is int and mission_id > 0
            and type(body.get("id")) is int and body["id"] == mission_id
            and body.get("status") == expected_status
            and gate.get("state") == state
            and isinstance(repo, str) and bool(repo)
            and isinstance(gate.get("repo"), str)
            and gate["repo"].casefold() == repo.casefold()
            and type(pr) is int and pr > 0
            and type(gate.get("pr")) is int and gate["pr"] == pr
            and "sha" in gate and gate["sha"] == sha)
