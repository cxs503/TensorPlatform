"""Read-only exact-head policy coverage audit of captured GitHub REST responses.

Observations cannot establish required policy, independent acceptance, or merge
permission. Never use this report as a merge gate or deploy configuration.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from .state_json import load_state_json
from .workflow_manifest import load_required_policy, missing_workflows


def _rows(snapshot, key, sha):
    if not isinstance(snapshot, dict):
        raise ValueError("invalid snapshot")
    rows, total = snapshot.get(key), snapshot.get("total_count")
    # Only a complete single page is supported; no truncated green prefix.
    if (type(total) is not int or not 0 <= total <= 100
            or not isinstance(rows, list) or len(rows) != total):
        raise ValueError("incomplete " + key)
    seen = set()
    for row in rows:
        if (not isinstance(row, dict) or type(row.get("id")) is not int
                or row["id"] <= 0 or row["id"] in seen
                or row.get("head_sha") != sha):
            raise ValueError("invalid or duplicate exact-head " + key)
        seen.add(row["id"])
    return rows


def audit_observation(manifest, repo, sha, workflows_snapshot, checks_snapshot, *, policy_owner):
    """Compare observed IDs/names with an existing manifest, without inferring it."""
    if not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("invalid full repository name")
    if (not isinstance(policy_owner, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", policy_owner)
            or policy_owner in (".", "..") or repo.split("/")[0].casefold() != policy_owner.casefold()):
        raise ValueError("policy owner mismatch")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha) or sha == "0" * 40:
        raise ValueError("invalid head SHA")
    digest = hashlib.sha256(Path(manifest).read_bytes()).hexdigest()
    required, required_jobs = load_required_policy(manifest, (), expected_sha256=digest)
    name = repo.split("/")[1]
    runs = _rows(workflows_snapshot, "workflow_runs", sha)
    checks = _rows(checks_snapshot, "check_runs", sha)
    for run in runs:
        source = run.get("repository")
        if (run.get("event") != "pull_request" or not isinstance(source, dict)
                or not isinstance(source.get("full_name"), str)
                or source["full_name"].casefold() != repo.casefold()):
            raise ValueError("workflow repository or event mismatch")
    if any(not isinstance(c.get("name"), str) or not c["name"].strip() for c in checks):
        raise ValueError("invalid check name")
    ids = required.get(name, ())
    jobs = required_jobs.get(name, ())
    missing_ids = missing_workflows(runs, ids)
    observed_ids = {r["workflow_id"] for r in runs}
    observed_names = {c["name"] for c in checks}
    missing_jobs = sorted(set(jobs) - observed_names)
    non_green_runs = sorted(r["id"] for r in runs if
                            (r.get("status"), r.get("conclusion")) != ("completed", "success"))
    non_green_checks = sorted(c["id"] for c in checks if
                              (c.get("status"), c.get("conclusion")) != ("completed", "success"))
    configured = bool(ids and jobs)
    return {
        "schema": "tp.merge_master.policy_observation/v1",
        "repository": repo, "head_sha": sha, "policy_sha256": digest,
        "declared_policy_owner": policy_owner,
        "configured_workflow_and_job_policy": configured,
        "observed_workflow_count": len(runs), "observed_check_count": len(checks),
        "missing_required_workflow_ids": missing_ids,
        "missing_required_check_names": missing_jobs,
        "observed_unregistered_workflow_ids": sorted(observed_ids - set(ids)),
        "observed_unregistered_check_names": sorted(observed_names - set(jobs)),
        "non_success_workflow_run_ids": non_green_runs,
        "non_success_check_run_ids": non_green_checks,
        "observations_match_manifest": bool(configured and runs and checks and not (
            missing_ids or missing_jobs or non_green_runs or non_green_checks)),
        # Captured files are not live authentication, reviews, or authorization.
        "approval_verified": False, "merge_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("repo", help="owner/name")
    parser.add_argument("--policy-owner", required=True, help="declared owner scope of the repository-name manifest")
    parser.add_argument("head_sha")
    parser.add_argument("workflows_json", help="complete exact-head pull_request runs REST response")
    parser.add_argument("checks_json", help="complete exact-head latest check-runs REST response")
    args = parser.parse_args()
    try:
        with Path(args.workflows_json).open(encoding="utf-8") as workflows, \
                Path(args.checks_json).open(encoding="utf-8") as checks:
            report = audit_observation(args.manifest, args.repo, args.head_sha,
                                       load_state_json(workflows), load_state_json(checks),
                                       policy_owner=args.policy_owner)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"policy observation failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["observations_match_manifest"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
