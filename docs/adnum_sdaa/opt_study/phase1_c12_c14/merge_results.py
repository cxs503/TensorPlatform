#!/usr/bin/env python3
"""Merge per-job results.json files (vec + a3s + a3m + a3l + probe) into one
canonical results.json per (case, device). Later files override earlier ones
on (scale, method) key conflicts. Also merges probe.json into the same file
under "probe" key. Machine-generated, zero hand-copy.

usage: merge_results.py --out merged.json --inputs a.json b.json ... [--probe p.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--probe", default="")
    a = ap.parse_args()
    merged = None
    for p in a.inputs:
        if not Path(p).exists():
            continue
        d = json.loads(Path(p).read_text())
        if merged is None:
            merged = json.loads(Path(p).read_text())
            merged["kernel"] = []
        for rec in d.get("kernel", []):
            key = (rec.get("cells", rec.get("pairs")), rec.get("method"),
                   rec.get("kind", ""))
            merged["kernel"] = [r for r in merged["kernel"]
                                if (r.get("cells", r.get("pairs")),
                                    r.get("method"), r.get("kind", "")) != key]
            merged["kernel"].append(rec)
    if a.probe and Path(a.probe).exists():
        merged["probe"] = json.loads(Path(a.probe).read_text())
    merged["merged_from"] = [str(p) for p in a.inputs if Path(p).exists()]
    Path(a.out).write_text(json.dumps(merged, indent=2, allow_nan=False) + "\n")
    n = len(merged["kernel"])
    print(f"merged {n} kernel records -> {a.out}")


if __name__ == "__main__":
    main()
