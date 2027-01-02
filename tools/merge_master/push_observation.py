"""Read-only default-branch push evidence, not merge authorization."""
import argparse
import json
import re
from pathlib import Path

if __package__:
    from .state_json import load_state_json
else:  # Preserve direct script invocation.
    from state_json import load_state_json


def audit_push_observation(snapshot, *, repository, branch, sha):
    """Require a complete exact-SHA push snapshot; separate other branches.

    GitHub's event/head_sha query can return pushes to other branches at the
    same commit. Those runs cannot establish default-branch CI status.
    A green observation does not establish required policy or approval.
    """
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("invalid repository identity")
    if not isinstance(branch, str) or not branch.strip():
        raise ValueError("invalid default branch")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha) or sha == "0" * 40:
        raise ValueError("invalid commit SHA")
    if not isinstance(snapshot, dict):
        raise ValueError("invalid workflow snapshot")
    total, rows = snapshot.get("total_count"), snapshot.get("workflow_runs")
    if type(total) is not int or not 0 <= total <= 100 or not isinstance(rows, list) or len(rows) != total:
        raise ValueError("incomplete workflow snapshot")
    seen, matched, excluded = set(), [], []
    for row in rows:
        if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] <= 0 or row["id"] in seen:
            raise ValueError("invalid or duplicate workflow run")
        seen.add(row["id"])
        source = row.get("repository")
        if (row.get("event") != "push" or row.get("head_sha") != sha
                or not isinstance(source, dict) or not isinstance(source.get("full_name"), str)
                or source["full_name"].casefold() != repository.casefold()):
            raise ValueError("workflow identity mismatch")
        ref = row.get("head_branch")
        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("workflow branch unavailable")
        if ref != branch:
            excluded.append(row["id"])
            continue
        matched.append(row)
    non_success = [r["id"] for r in matched if (r.get("status"), r.get("conclusion")) != ("completed", "success")]
    pending, terminal, unknown = [], [], []
    for row in matched:
        status, conclusion = row.get("status"), row.get("conclusion")
        if status == "completed" and conclusion == "success":
            continue
        if status in ("queued", "requested", "waiting", "pending", "in_progress") and conclusion is None:
            pending.append(row["id"])
        elif status == "completed" and conclusion in (
                "failure", "cancelled", "timed_out", "action_required", "neutral",
                "skipped", "stale", "startup_failure"):
            terminal.append(row["id"])
        else:
            unknown.append(row["id"])
    # Missing, waiting and terminal evidence have different follow-up actions.
    # Preserve all categories even when more than one is present.
    lifecycle = ("no_default_branch_runs" if not matched else
                 "unknown" if unknown else "terminal_non_success" if terminal else
                 "pending" if pending else "all_observed_success")
    return {
        "schema": "tp.merge_master.push_observation/v1",
        "observation_state": lifecycle,
        "pending_run_ids": sorted(pending),
        "terminal_non_success_run_ids": sorted(terminal),
        "unknown_lifecycle_run_ids": sorted(unknown),
        "repository": repository, "default_branch": branch, "sha": sha,
        "observed_count": len(matched), "excluded_other_branch_run_ids": sorted(excluded),
        "default_branch_run_ids": sorted(r["id"] for r in matched),
        "non_success_run_ids": sorted(non_success),
        "all_observed_success": bool(matched and not non_success),
        "required_policy_verified": False, "merge_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot")
    parser.add_argument("repository")
    parser.add_argument("branch")
    parser.add_argument("sha")
    args = parser.parse_args()
    try:
        with Path(args.snapshot).open(encoding="utf-8") as stream:
            snapshot = load_state_json(stream)
        report = audit_push_observation(snapshot, repository=args.repository,
                                        branch=args.branch, sha=args.sha)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"push observation failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["all_observed_success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
