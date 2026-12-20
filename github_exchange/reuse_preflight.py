"""Read-only bridge from Hub discovery to the existing WorkPackage protocol.

A receipt is advisory provenance, not a signature or approval. The caller must
obtain current heads independently and use normal mission/exchange admission,
lease, verification and human acceptance. Never submits or changes state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from .protocol import WorkPackage, WorkPackageStatus


def prepare_work_package(request: dict, receipt: dict, observed_heads: dict) -> WorkPackage:
    if (receipt.get("schema") != "tensor.reuse-receipt/1"
            or receipt.get("decision") != "review_required"
            or receipt.get("blockers") != []
            or receipt.get("authorization") is not False
            or receipt.get("scientific_verdict") is not None):
        raise ValueError("discovery requires review; blocked or invalid receipt")
    if not re.fullmatch(r"[a-f0-9]{64}", receipt.get("catalog_sha256", "")):
        raise ValueError("invalid catalog digest")
    if request.get("target_branch", "main") != "main":
        raise ValueError("v1 observations are main only")
    dependencies = request.get("depends_on", [])
    if (not isinstance(dependencies, list) or
            any(not isinstance(x, str) or not x.strip() for x in dependencies) or
            len(set(dependencies)) != len(dependencies)):
        raise ValueError("invalid dependencies")
    target = request["repo"]
    base = request["base_sha"]
    if (not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", target)
            or not re.fullmatch(r"[a-f0-9]{40}", base)
            or target != receipt["target_repo"] or base != receipt["target_sha"]
            or observed_heads.get(target) != base):
        raise ValueError("target or base changed")
    findings = receipt["findings"]
    if not isinstance(findings, list) or not findings:
        raise ValueError("no references")
    seen = set()
    for item in findings:
        repo, path = item["repo"], item["path"]
        sha = item["snapshot_sha"]
        if (not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
                or not re.fullmatch(r"[a-f0-9]{40}", sha or "")
                or not isinstance(path, str) or not path or path.startswith("/")
                or ".." in path.split("/") or "\\" in path
                or any(ord(c)<32 for c in path)
                or (repo, path) in seen
                or item.get("state") != "located"
                or item.get("observed_sha") != sha
                or observed_heads.get(repo) != sha):
            raise ValueError("stale or invalid reference")
        seen.add((repo, path))
    paths = request["allowed_paths"]
    if (not isinstance(paths, list) or not paths or len(set(paths)) != len(paths)
            or any((target, p) not in seen for p in paths)):
        raise ValueError("allowed paths must be discovered target paths")
    criteria = request["acceptance_criteria"]
    if (not isinstance(criteria, list) or not criteria
            or any(not isinstance(x, str) or not x.strip() for x in criteria)):
        raise ValueError("acceptance criteria required")
    for field in ("work_package_id", "goal", "repro_command"):
        if not isinstance(request[field], str) or not request[field].strip():
            raise ValueError("non-empty " + field + " required")
    # Use the existing metadata fields, never grant acceptance or lease here.
    digest = hashlib.sha256(json.dumps(receipt, sort_keys=True,
                                       separators=(",", ":")).encode()).hexdigest()
    profile = dict(request.get("verification_profile", {}))
    if "reuse_receipt_sha256" in profile:
        raise ValueError("reserved verification profile field")
    profile["reuse_receipt_sha256"] = digest
    exchange_id = hashlib.sha256(f"{target}:{base}:{request['work_package_id']}".encode()).hexdigest()[:16]
    wp = WorkPackage(work_package_id=request["work_package_id"],
                       repo=target, goal=request["goal"],
                       acceptance_criteria=list(criteria), repro_command=request["repro_command"],
                       target_branch=request.get("target_branch", "main"),
                       base_sha=base, allowed_paths=list(paths),
                       depends_on=list(dependencies),
                       verification_profile=profile, exchange_id=exchange_id,
                       status=WorkPackageStatus.NEEDS_STRONG_MODEL.value)
    if "-->" in json.dumps(wp.to_dict()):
        raise ValueError("unsafe exchange comment delimiter")
    return wp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "receipt", "heads"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    wp = prepare_work_package(*(json.loads(getattr(args, n).read_bytes())
                                for n in ("request", "receipt", "heads")))
    print(wp.to_xml_block())


if __name__ == "__main__":
    main()
