#!/usr/bin/env python3
"""离线重渲染各案例目录的 summary.md / optimization_before_after.json / SHA256SUMS.txt。

只读已有的 results.json（原始测量，逐字节不改）与 device_info.json，不重新计时。
复现命令由数据推导：设备、精度、reps、sizes、C12 的 scan-grids 均来自 results.json；
`案例说明` 段落沿用旧 summary.md 中的原文。用法:
    python scripts/resummarize.py <results_root> [--cases C01 C02 ...]
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adbench as ab  # noqa: E402


def notes_from_old(path):
    if not os.path.isfile(path):
        return None
    txt = open(path, encoding="utf-8").read()
    m = re.search(r"## 案例说明\n(.*?)\n\n## 1\. ", txt, re.S)
    return m.group(1) if m else None


def repro_cmd(cname, meta, rows):
    devs = [d for d in ("cpu", "cuda") if any(r.get("device") == d for r in rows)]
    dts = [d for d in ("fp64", "fp32") if any(r.get("dtype") == d for r in rows)]
    n = collections.Counter((r.get("t") or {}).get("n") for r in rows if r.get("status") == "OK" and r.get("t"))
    parts = [f"python scripts/run_{cname.lower()}.py", f"--out results/{cname}",
             "--devices", *devs, "--dtypes", *dts]
    if n:
        parts += ["--reps", str(n.most_common(1)[0][0])]
    if meta.get("sizes"):
        parts += ["--sizes", *map(str, meta["sizes"])]
    if meta.get("scan_grids"):
        parts += ["--scan-grids", *map(str, meta["scan_grids"])]
    return " ".join(parts)


def main():
    ap = argparse.ArgumentParser(description="Re-render per-case summary.md from raw results.json.")
    ap.add_argument("results", help="Results root directory containing C01..C20")
    ap.add_argument("--cases", nargs="+", default=[f"C{i:02d}" for i in range(1, 21)])
    args = ap.parse_args()

    for cname in args.cases:
        rj = os.path.join(args.results, cname, "results.json")
        if not os.path.isfile(rj):
            print(f"SKIP {cname}: no results.json")
            continue
        with open(rj, encoding="utf-8") as f:
            doc = json.load(f)
        meta = doc.get("meta") or {}
        rows = doc["rows"]
        outdir = os.path.dirname(rj)
        notes = notes_from_old(os.path.join(outdir, "summary.md"))
        rec = ab.Recorder(outdir, meta)
        rec.rows = rows
        rec.save = lambda: None  # 原始 results.json / timings.csv / device_info.json 不重写
        ab.summarize(rec, outdir, repro_cmd=repro_cmd(cname, meta, rows),
                     title=meta.get("title"), notes=notes)
        print(f"OK {cname} rows={len(rows)} -> {os.path.relpath(outdir, args.results)}")


if __name__ == "__main__":
    main()
