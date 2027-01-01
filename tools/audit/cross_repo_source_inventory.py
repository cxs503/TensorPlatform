#!/usr/bin/env python3
"""Cross-repository source census; no code execution, migration, or import inference."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path, PurePosixPath
import re
import sys
import subprocess

from source_tree_gate import Entry, git_entries, github_entries, index, nontrivial_python, source_roots

INPUT_SCHEMA = "tensor.cross-repo-source-input/v1"
SCHEMA = "tensor.cross-repo-source-inventory/v1"
OID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def roots_for(record):
    if not isinstance(record["roots"], list) or not all(isinstance(r, str) for r in record["roots"]):
        raise ValueError("source roots must be a list of directory strings")
    roots = source_roots(record["roots"])
    if not record["roots"] or len(roots) != len(record["roots"]):
        raise ValueError("unique explicit source roots required")
    if any(a != b and b.startswith(a + "/") for a in roots for b in roots):
        raise ValueError("overlapping canonical roots")
    return roots


def read_repository(record, directory):
    name = record["name"]
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("invalid repository name")
    roots = roots_for(record)
    if ("git" in record) == ("trees" in record):
        raise ValueError("exactly one of git or trees is required")
    if "git" in record:
        revision, entries = git_entries(directory / record["git"]["path"], record["git"]["ref"])
        provenance = {"kind": "local_git", "revision": revision}
    else:
        revision = record["revision"]
        if not isinstance(revision, str) or not OID.fullmatch(revision):
            raise ValueError("offline inventory requires a pinned revision")
        trees = record["trees"]
        prefixes = [t["prefix"] for t in trees]
        if prefixes != [""] and (len(prefixes) != len(roots) or set(prefixes) != set(roots)):
            raise ValueError("supply one entire tree or exactly one subtree per source root")
        entries = []
        tree_ids = []
        for spec in trees:
            oid, items = github_entries(directory / spec["file"])
            prefix = spec["prefix"]
            tree_ids.append({"prefix": prefix, "tree_oid": oid})
            entries.extend(Entry(prefix + "/" + e.path if prefix else e.path, e.oid, e.size, e.mode)
                           for e in items)
        provenance = {"kind": "offline_tree_metadata", "revision": revision,
                      "trees": sorted(tree_ids, key=lambda t: t["prefix"]),
                      "commit_tree_association": "supplied_not_verified_locally"}
    index(entries)
    for root in roots:
        if not any(e.path.startswith(root + "/") for e in entries):
            raise ValueError("no tracked blobs beneath declared root: " + root)
    source = [e for e in entries if nontrivial_python(e)
              and any(e.path.startswith(root + "/") for root in roots)]
    return name, roots, provenance, sorted(source, key=lambda e: e.path)


def census(spec, directory):
    if spec["schema"] != INPUT_SCHEMA:
        raise ValueError("invalid input schema")
    records = spec["repositories"]
    if not isinstance(records, list) or len(records) < 2:
        raise ValueError("at least two repositories required")
    seen = set()
    by_oid = defaultdict(list)
    by_name = defaultdict(list)
    summaries = []
    for record in records:
        name, roots, evidence, entries = read_repository(record, directory)
        if name in seen:
            raise ValueError("duplicate repository name")
        seen.add(name)
        summaries.append({"repository": name, "canonical_roots": list(roots),
                          "python_files": len(entries), **evidence})
        for entry in entries:
            item = {"repository": name, "path": entry.path, "oid": entry.oid,
                    "size": entry.size, "mode": entry.mode}
            by_oid[entry.oid].append(item)
            by_name[PurePosixPath(entry.path).name].append(item)
    def crosses(items):
        return len({e["repository"] for e in items}) >= 2

    exact = []
    for oid, items in sorted(by_oid.items()):
        if len({e["size"] for e in items}) != 1:
            raise ValueError("inconsistent size for identical object")
        if crosses(items):
            exact.append({"oid": oid, "entries": sorted(items, key=lambda e: (e["repository"], e["path"]))})
    names = [{"basename": basename, "entries": sorted(items, key=lambda e: (e["repository"], e["path"]))}
             for basename, items in sorted(by_name.items()) if crosses(items)]
    return {"schema": SCHEMA, "verdict": "INVENTORY_ONLY",
            "repository_count": len(seen), "python_file_count": sum(s["python_files"] for s in summaries),
            "repositories": sorted(summaries, key=lambda s: s["repository"]),
            "exact_cross_repository_groups": exact,
            "same_basename_candidates": names,
            "limits": ["regular tracked .py files larger than 100 bytes only",
                       "exact Git blob IDs prove byte identity, not equivalent execution or ownership",
                       "same basename is triage only, not semantic equivalence",
                       "does not scan import graphs, private APIs, native code, or numerical validity",
                       "offline commit-to-tree association must be verified by the evidence collector",
                       "no retirement, migration or merge authorization"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        outcome = census(json.loads(args.input.read_text(encoding="utf-8")), args.input.parent)
        code = 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        outcome = {"schema": SCHEMA, "verdict": "WITHHELD", "error": str(exc)}
        code = 2
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(outcome, indent=2, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8")
    print(outcome["verdict"])
    return code


if __name__ == "__main__":
    sys.exit(main())
