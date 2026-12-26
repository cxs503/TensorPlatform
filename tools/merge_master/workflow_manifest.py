"""Explicit per-repository PR workflow identities (additional merge evidence)."""
import hashlib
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


def load_required_policy(path, repos, *, expected_sha256=None):
    """Reject invalid or incomplete configuration, never infer from green runs."""
    raw = Path(path).read_bytes()
    if expected_sha256 is not None and hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("workflow manifest changed since daemon startup; restart after review")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(data, dict) or not data:
        raise ValueError("workflow manifest must be a nonempty repository map")
    # GitHub repository identities are case-insensitive. A second spelling
    # must not introduce a different policy or schedule the same PR twice.
    repos = tuple(repos)
    for names in (data.keys(), repos):
        folded = [name.casefold() for name in names]
        if len(folded) != len(set(folded)):
            raise ValueError("duplicate repository identity in workflow policy")
    workflows, jobs = {}, {}
    for repo, entry in data.items():
        if isinstance(entry, dict):
            if set(entry) != {"workflow_ids", "required_checks"}:
                raise ValueError(f"invalid required policy fields for {repo}")
            ids = entry["workflow_ids"]
            names = entry["required_checks"]
            if (not isinstance(names, list) or not names
                    or any(not isinstance(n, str) or not n.strip()
                           or "\n" in n or "\r" in n for n in names)
                    or len(set(names)) != len(names)):
                raise ValueError(f"invalid required check names for {repo}")
            jobs[repo] = tuple(names)
        else:
            ids = entry
        if (not re.fullmatch(r"[A-Za-z0-9_.-]+", repo) or repo in (".", "..")
                or not isinstance(ids, list) or not ids
                or any(type(i) is not int or i <= 0 for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError(f"invalid required workflow IDs for {repo}")
        workflows[repo] = tuple(ids)
    missing = set(repos) - data.keys()
    if missing:
        raise ValueError("missing required workflow manifest for: " + ",".join(sorted(missing)))
    return workflows, jobs


def load_required_workflows(path, repos):
    """Compatible workflow-only view of the existing or extended manifest."""
    return load_required_policy(path, repos)[0]


def missing_workflows(runs, required_ids):
    """Only workflow_id counts; run IDs and human-readable names are not IDs."""
    found = set()
    for run in runs:
        workflow_id = run.get("workflow_id")
        if type(workflow_id) is not int or workflow_id <= 0:
            raise ValueError("invalid workflow_id in run evidence")
        found.add(workflow_id)
    return sorted(set(required_ids) - found)


def validate_execution_queue(entries, repos):
    """Keep explicit/recent PRs within the job-validated execution scope."""
    allowed = set(repos)
    if not isinstance(entries, (list, tuple)):
        raise ValueError("execution queue must be a sequence of PR objects")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("invalid execution queue entry")
        repo, number = entry.get("repo"), entry.get("number")
        # Use the exact configured spelling: policy maps are keyed by it.
        if not isinstance(repo, str) or repo not in allowed:
            raise ValueError("execution queue repository outside configured scope")
        if type(number) is not int or number <= 0:
            raise ValueError("invalid execution queue PR number")
        key = (repo, number)
        if key in seen:
            raise ValueError("duplicate execution queue PR")
        seen.add(key)
