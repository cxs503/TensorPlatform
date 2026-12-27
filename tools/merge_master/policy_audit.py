"""Read-only coverage audit; never authorizes a merge or infers policy from CI."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from .workflow_manifest import load_required_policy


def audit_policy_coverage(path, repos, *, expected_policy_sha256=None,
                          expected_inventory_sha256=None):
    """Compare an explicit authorized inventory against exact policy bytes."""
    if not isinstance(repos, (list, tuple)) or not repos:
        raise ValueError("nonempty repository inventory required")
    if any(not isinstance(r, str) or r in (".", "..")
           or not re.fullmatch(r"[A-Za-z0-9_.-]+", r) for r in repos):
        raise ValueError("invalid repository inventory identity")
    if len({r.casefold() for r in repos}) != len(repos):
        raise ValueError("duplicate repository inventory identity")
    inventory_digest = hashlib.sha256(
        json.dumps(sorted(repos), separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if expected_inventory_sha256 is not None and inventory_digest != expected_inventory_sha256:
        raise ValueError("inventory SHA-256 mismatch")
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if expected_policy_sha256 is not None and digest != expected_policy_sha256:
        raise ValueError("policy SHA-256 mismatch")
    # Parse with the production validator. Empty expected scope here lets the
    # audit report every missing entry instead of aborting at the first gap.
    workflows, jobs = load_required_policy(path, (), expected_sha256=digest)
    expected = set(repos)
    missing = sorted(expected - workflows.keys())
    workflow_only = sorted((expected & workflows.keys()) - jobs.keys())
    extra = sorted(workflows.keys() - expected)
    covered = sorted(expected & workflows.keys() & jobs.keys())
    return {
        "schema": "tp.merge_master.policy_coverage/v1",
        "policy_sha256": digest,
        "inventory_sha256": inventory_digest,
        "inventory_count": len(expected),
        "covered_repositories": covered,
        "missing_workflow_policy": missing,
        "missing_job_policy": workflow_only,
        "outside_inventory": extra,
        "coverage_complete": not (missing or workflow_only or extra),
        "approval_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("inventory", help="JSON array of repository names (no owner prefix)")
    parser.add_argument("--expected-policy-sha256", help="Independently recorded exact policy-byte digest")
    parser.add_argument("--expected-inventory-sha256", help="Independently recorded sorted repository-list digest")
    args = parser.parse_args()
    try:
        report = audit_policy_coverage(
            args.manifest, json.loads(Path(args.inventory).read_text(encoding="utf-8")),
            expected_policy_sha256=args.expected_policy_sha256,
            expected_inventory_sha256=args.expected_inventory_sha256)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"policy audit failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["coverage_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
