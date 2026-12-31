#!/usr/bin/env python3
"""Inventory tracked source-tree debt; reject new/modified workspaces and exact mirrors.

Read Git trees, not the working directory. Existing debt is not an exemption for
new paths or changed workspace bytes. No cleanup, ref mutation, or domain policy.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import sys

SCHEMA = "tensor.source-tree-gate/v1"
WORKSPACE = re.compile(r"^(?:\.stage(?:[_-].+)?|\.scratch(?:[_-].+)?|\.cache|tmp(?:[_-].+)?|scratch)$")
JOB_DIR = re.compile(r"^cj[0-9]+$")
OID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


@dataclass(frozen=True)
class Entry:
    path: str
    oid: str
    size: int
    mode: str = "100644"

    def __post_init__(self):
        if (not self.path or self.path.startswith("/") or
                any(p in ("", ".", "..") for p in self.path.split("/"))):
            raise ValueError("invalid Git path")
        if not OID.fullmatch(self.oid) or self.size < 0:
            raise ValueError("invalid Git blob metadata")


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=120).stdout


def git_entries(repo: Path, ref: str) -> tuple[str, list[Entry]]:
    revision = git(repo, "rev-parse", "--verify", "--end-of-options",
                   ref + "^{commit}").decode("ascii").strip()
    tree = git(repo, "ls-tree", "-r", "-l", "-z", "--full-tree", revision)
    entries = []
    for row in tree.split(b"\0"):
        if not row:
            continue
        meta, path = row.split(b"\t", 1)
        mode, kind, oid, size = meta.decode("ascii").split()
        if kind == "blob":  # includes symlinks; workspace policy still applies
            entries.append(Entry(path.decode("utf-8", errors="surrogateescape"),
                                 oid, int(size), mode))
    return revision, entries


def github_entries(path: Path) -> tuple[str, list[Entry]]:
    """Accept an untruncated recursive Git Trees API response for read-only census."""
    value = json.loads(path.read_text(encoding="utf-8"))
    if (value.get("truncated") is not False or not isinstance(value.get("tree"), list)
            or not isinstance(value.get("sha"), str) or not OID.fullmatch(value["sha"])):
        raise ValueError("complete recursive tree and object id required")
    entries = [Entry(e["path"], e["sha"], e["size"], e["mode"])
               for e in value["tree"] if e["type"] == "blob"]
    return value["sha"], entries


def index(entries: list[Entry]) -> dict[str, Entry]:
    out = {e.path: e for e in entries}
    if len(out) != len(entries):
        raise ValueError("duplicate Git path")
    return out


def nontrivial_python(e: Entry) -> bool:
    return e.mode in ("100644", "100755") and e.path.endswith(".py") and e.size > 100


def workspace(path: str) -> bool:
    parts = path.split("/")
    # Work directories at the root, plus cluster-job checkout trees at any depth.
    return (bool(WORKSPACE.fullmatch(parts[0])) and len(parts) > 1
            or any(JOB_DIR.fullmatch(part) and nxt == "repo"
                   for part, nxt in zip(parts, parts[1:])))


def findings(entries: list[Entry], roots: tuple[str, ...]) -> dict:
    by_path = index(entries)
    by_oid: dict[str, list[str]] = defaultdict(list)
    src_by_oid: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        if nontrivial_python(e):
            by_oid[e.oid].append(e.path)
            if any(e.path.startswith(root + "/") for root in roots):
                src_by_oid[e.oid].append(e.path)
    issues = []
    for path, e in sorted(by_path.items()):
        if workspace(path):
            issues.append({"rule": "TRACKED_WORKSPACE", "path": path, "oid": e.oid})
        # Exact copy of a canonical source file under an extra directory prefix.
        # Content-equivalent but differently named scripts are inventory only.
        if nontrivial_python(e):
            matches = sorted(p for p in src_by_oid.get(e.oid, ()) if path.endswith("/" + p))
            if matches:
                issues.append({"rule": "EXACT_SOURCE_MIRROR", "path": path,
                               "oid": e.oid, "canonical": matches})
    duplicate_groups = [
        {"oid": oid, "paths": sorted(paths)}
        for oid, paths in sorted(by_oid.items()) if len(paths) > 1
    ]
    return {
        "tracked_blobs": len(entries),
        "nontrivial_python": sum(len(paths) for paths in by_oid.values()),
        "duplicate_python_excess": sum(len(g["paths"]) - 1 for g in duplicate_groups),
        "finding_counts": dict(sorted(Counter(v["rule"] for v in issues).items())),
        "findings": issues,
        "duplicate_groups": duplicate_groups,
    }


def compare(base: list[Entry], head: list[Entry], roots: tuple[str, ...]) -> dict:
    before, after = index(base), index(head)
    older, newer = findings(base, roots), findings(head, roots)
    old_keys = {(v["rule"], v["path"], v["oid"]) for v in older["findings"]}
    # Do not flag unrelated PRs if an unchanged historical copy becomes visible
    # because a corresponding canonical file has been added or edited.
    violations = [
        v for v in newer["findings"]
        if (v["rule"], v["path"], v["oid"]) not in old_keys
        and before.get(v["path"]) != after[v["path"]]
    ]
    return {"verdict": "FAIL" if violations else "PASS",
            "violations": violations, "base": older, "head": newer}


def source_roots(values: list[str] | None) -> tuple[str, ...]:
    roots = tuple(sorted(set(values or ["src"])))
    for root in roots:
        if (not root or root.startswith("/") or
                any(p in ("", ".", "..") for p in root.split("/"))):
            raise ValueError("canonical roots must be repository-relative directories")
    return roots


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", type=Path)
    parser.add_argument("--canonical-root", action="append",
                        help="repeatable source root (default: src)")
    parser.add_argument("--json", type=Path, required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan")
    scan.add_argument("--ref", default="HEAD")
    scan.add_argument("--tree-json", type=Path,
                      help="read a complete GitHub recursive tree instead of local Git")
    check = sub.add_parser("check")
    check.add_argument("--base", required=True)
    check.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    try:
        roots = source_roots(args.canonical_root)
        result = {"schema": SCHEMA, "canonical_roots": roots, "command": args.command}
        if args.command == "scan":
            revision, entries = (github_entries(args.tree_json) if args.tree_json
                                 else git_entries(args.repo, args.ref))
            result.update({"revision": revision, "inventory": findings(entries, roots),
                           "verdict": "INVENTORY_ONLY"})
        else:
            b, base = git_entries(args.repo, args.base)
            h, head = git_entries(args.repo, args.head)
            result.update({"base_revision": b, "head_revision": h, **compare(base, head, roots)})
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True)
                             + "\n", encoding="utf-8")
        print(result["verdict"])
        return 1 if result["verdict"] == "FAIL" else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        print(f"WITHHELD: {type(exc).__name__}: {exc}", file=sys.stderr)
        # Avoid a stale green artifact when a caller reuses a path.
        try:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps({"schema": SCHEMA, "verdict": "WITHHELD",
                                             "error_type": type(exc).__name__}) + "\n")
        except OSError:
            pass
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
