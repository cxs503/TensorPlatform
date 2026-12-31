"""Read-only proof for retirement of committed workspace snapshots (TAC-02).

Checks commit ancestry, pinned tree identity and complete disposition, preservation
of all non-retired tree entries, and literal references in surviving tracked text.
Scientific validation and human approval are separate, mandatory release gates.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

SCHEMA = "tensor.source-snapshot-retirement/v1"
OID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
ROOT = re.compile(r"^(?:\.(?:stage|scratch|cache)(?:[_-][A-Za-z0-9_.-]+)?|cj[0-9]+|tmp(?:[_-][A-Za-z0-9_.-]+)?|scratch)$")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=180).stdout


def commit(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options", ref+"^{commit}").decode().strip()


def entries(repo, ref):
    out = {}
    for row in git(repo, "ls-tree", "-r", "-z", "--full-tree", ref).split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            out[path.decode("utf-8", "surrogateescape")] = (mode, kind, oid)
    return out


def under(path, roots):
    return any(path == r or path.startswith(r+"/") for r in roots)


def inventory(repo, origin, root, all_entries):
    if not ROOT.fullmatch(root):
        raise ValueError("not an explicitly supported workspace root: "+root)
    tree = git(repo, "rev-parse", "--verify", origin+":"+root).decode().strip()
    if git(repo, "cat-file", "-t", tree).decode().strip() != "tree":
        raise ValueError("root is not a tree")
    members = {p:v for p,v in all_entries.items() if p.startswith(root+"/")}
    if not members or any(v[1] != "blob" for v in members.values()):
        raise ValueError("empty root or non-blob entries require separate review")
    divergence = []
    for p,v in sorted(members.items()):
        canonical = p[len(root)+1:]
        other = all_entries.get(canonical)
        if other != v:
            divergence.append({"path":p, "mode":v[0], "oid":v[2],
                               "canonical_path":canonical,
                               "canonical_mode":other[0] if other else None,
                               "canonical_oid":other[2] if other else None})
    return {"root":root, "tree_oid":tree, "file_count":len(members),
            "exact_relative_matches":len(members)-len(divergence),
            "divergent":divergence}


def manifest(repo, origin, roots):
    origin = commit(repo, origin)
    if not roots or len(set(roots)) != len(roots):
        raise ValueError("unique nonempty roots required")
    old = entries(repo, origin)
    return {"schema":SCHEMA, "origin_commit":origin,
            "roots":[inventory(repo, origin, r, old) for r in sorted(roots)]}


def references(repo, head, roots, exempt):
    args = ["grep", "-I", "-l", "-z", "-F"]
    for r in roots:
        args += ["-e",r]
    args += [head, "--", "."]
    args += [":(exclude,literal)"+p for p in sorted(exempt)]
    p = subprocess.run(["git","-C",str(repo),*args], capture_output=True, timeout=180)
    if p.returncode not in (0,1):
        raise ValueError("tracked-reference search failed")
    return sorted(s.decode("utf-8","surrogateescape") for s in p.stdout.split(b"\0") if s)


def check(repo, base_ref, head_ref, manifest_path, extra_additions=()):
    base, head = commit(repo, base_ref), commit(repo, head_ref)
    m = json.loads(git(repo,"show",head+":"+manifest_path))
    origin = m["origin_commit"]
    if not OID.fullmatch(origin) or m["schema"] != SCHEMA:
        raise ValueError("invalid archive manifest")
    roots = [x["root"] for x in m["roots"]]
    expected = manifest(repo, origin, roots)
    if expected != m:
        raise ValueError("manifest differs from original Git objects")
    git(repo,"merge-base","--is-ancestor",origin,base)
    git(repo,"merge-base","--is-ancestor",base,head)
    before, after = entries(repo,base), entries(repo,head)
    current = manifest(repo,base,roots)
    errors=[]
    if current["roots"] != m["roots"]:
        errors.append("SNAPSHOT_OR_CANONICAL_CORRESPONDENCE_CHANGED")
    remaining = sorted(p for p in after if under(p,roots))
    if remaining:
        errors.append("RETIRED_ROOT_STILL_PRESENT")
    allowed = {manifest_path,*extra_additions}
    if any(under(p,roots) for p in allowed):
        raise ValueError("allowed additions must be outside retired roots")
    unexpected = sorted(p for p in set(before)|set(after)
        if not under(p,roots) and before.get(p)!=after.get(p)
        and not (p in allowed and p not in before and p in after))
    if unexpected:
        errors.append("NON_RETIREMENT_CHANGE")
    if any(p in before or p not in after for p in allowed):
        errors.append("DECLARED_ADDITION_NOT_NEW")
    refs = references(repo,head,roots,allowed)
    if refs:
        errors.append("SURVIVING_LITERAL_REFERENCE")
    return {"schema":SCHEMA,"verdict":"FAIL" if errors else "PASS",
            "origin_commit":origin,"base_commit":base,"head_commit":head,
            "retired_files":sum(x["file_count"] for x in m["roots"]),
            "divergent_files":sum(len(x["divergent"]) for x in m["roots"]),
            "remaining":remaining,"unexpected_changes":unexpected,
            "literal_reference_paths":refs,"errors":errors,
            "scope":"STRUCTURAL_ONLY_NOT_SCIENTIFIC_ACCEPTANCE"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,default=Path("."))
    parser.add_argument("--json",type=Path,required=True)
    s=parser.add_subparsers(dest="command",required=True)
    p=s.add_parser("manifest")
    p.add_argument("--origin",required=True)
    p.add_argument("--root",action="append",required=True)
    p=s.add_parser("check")
    p.add_argument("--base",required=True);p.add_argument("--head",required=True)
    p.add_argument("--manifest",required=True)
    p.add_argument("--allow-addition",action="append",default=[])
    a=parser.parse_args()
    try:
        if a.command=="manifest":
            r=manifest(a.repo,a.origin,a.root);rc=0
        else:
            r=check(a.repo,a.base,a.head,a.manifest,a.allow_addition)
            rc=int(r["verdict"]!="PASS")
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e:
        r={"schema":SCHEMA,"verdict":"WITHHELD","error":str(e)};rc=2
    a.json.parent.mkdir(parents=True,exist_ok=True)
    a.json.write_text(json.dumps(r,indent=2,sort_keys=True,ensure_ascii=True)+"\n")
    print(r.get("verdict","INVENTORY_ONLY"))
    return rc

if __name__=="__main__":
    raise SystemExit(main())
