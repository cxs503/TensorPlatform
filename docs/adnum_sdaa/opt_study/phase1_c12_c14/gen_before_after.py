#!/usr/bin/env python3
"""Build optimization_before_after.json (machine-generated, zero hand-copy)
from the fetched results.json files.

Pairs:
  analytic: A1-orig (A1o) vs A1-opt (A1opt)  — math equivalence gate 1e-13
  AD:       A4 (vmap jacrev, original) vs A5 (optimized AD) — gate 1e-8/1e-12
Per (case, device, scale): median times, speedup A_after/A_before, and the
recorded equivalence errors.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load(p):
    return json.loads(Path(p).read_text())


def index(res):
    d = {}
    for rec in res["kernel"]:
        if "median" not in rec:
            continue
        key = (rec.get("cells", rec.get("pairs")), rec["method"])
        d[key] = rec
    return d


def build(res, device, case):
    idx = index(res)
    scales = sorted({k[0] for k in idx})
    out = []
    for n in scales:
        for before, after, gate, pair in (
                ("A1o", "A1opt", 1e-13, "analytic"),
                ("A4", "A5", None, "ad")):
            b, a = idx.get((n, before)), idx.get((n, after))
            if not b or not a:
                continue
            row = dict(case=case, device=device, scale=n, pair=pair,
                       before_method=before, after_method=after,
                       before_median_ms=b["median"] * 1e3,
                       after_median_ms=a["median"] * 1e3,
                       speedup_after_over_before=a["median"] / b["median"],
                       before_n_samples=b["n"], after_n_samples=a["n"],
                       before_peak_mem_bytes=b.get("peak_mem_increment_bytes"),
                       after_peak_mem_bytes=a.get("peak_mem_increment_bytes"))
            if pair == "analytic":
                row["math_equivalence"] = dict(
                    metric="max rel diff A1opt vs A1o",
                    value=a.get("error_vs_a1o"), gate=gate,
                    verdict="PASS" if (a.get("error_vs_a1o") or 9) < gate else "FAIL")
            else:
                row["math_equivalence"] = dict(
                    metric="max rel diff A5 vs A1o (A4 vs A1o in before row)",
                    value_after=a.get("error_vs_a1o"),
                    value_before=b.get("error_vs_a1o"))
            out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--c12-cpu", required=True)
    ap.add_argument("--c12-sdaa", required=True)
    ap.add_argument("--c14-cpu", required=True)
    ap.add_argument("--c14-sdaa", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    data = dict(
        schema="adnum-sdaa-opt-01/before_after/1",
        note="before/after median times per (case, device, scale); "
             "analytic pair gated at 1e-13 (task predeclared); "
             "AD pair equivalence vs A1o recorded from results.json",
        c12_cpu=build(load(a.c12_cpu), "cpu", "c12"),
        c12_sdaa=build(load(a.c12_sdaa), "sdaa", "c12"),
        c14_cpu=build(load(a.c14_cpu), "cpu", "c14"),
        c14_sdaa=build(load(a.c14_sdaa), "sdaa", "c14"),
    )
    Path(a.out).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
