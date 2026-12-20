"""Explicit per-repository PR workflow identities (additional merge evidence)."""
import json
import re
from pathlib import Path


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate manifest key: {key}")
        result[key] = value
    return result


def load_required_workflows(path, repos):
    """Reject invalid or incomplete configuration, never infer from green runs."""
    data = json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=_unique_object)
    if not isinstance(data, dict) or not data:
        raise ValueError("workflow manifest must be a nonempty repository map")
    for repo, ids in data.items():
        if (not re.fullmatch(r"[A-Za-z0-9_.-]+", repo) or repo in (".", "..")
                or not isinstance(ids, list) or not ids
                or any(type(i) is not int or i <= 0 for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError(f"invalid required workflow IDs for {repo}")
    missing = set(repos) - data.keys()
    if missing:
        raise ValueError("missing required workflow manifest for: " + ",".join(sorted(missing)))
    return {repo: tuple(ids) for repo, ids in data.items()}


def missing_workflows(runs, required_ids):
    """Only workflow_id counts; run IDs and human-readable names are not IDs."""
    found = set()
    for run in runs:
        workflow_id = run.get("workflow_id")
        if type(workflow_id) is not int or workflow_id <= 0:
            raise ValueError("invalid workflow_id in run evidence")
        found.add(workflow_id)
    return sorted(set(required_ids) - found)
