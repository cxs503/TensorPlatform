#!/usr/bin/env python3
"""Cross-case aggregation & publication-grade figure generator for an ADNUM CUDA lane.

Reads <results>/C01..C20 (strictly excluding results/smoke/ and diag/),
tolerates missing/truncated/incomplete cases without raising, and produces 100%
machine-generated outputs under --out (default <results>/_summary). Hardware
labels in every title are derived from the recorded device_info.json:
  - cross_case_table.csv & cross_case_table.md
  - fig01..fig12 (.png 150dpi + .svg)
  - negative_results.md
  - aggregate_summary.md (with TEST_RESULT block)
  - aggregate_meta.json (with input file SHA256 hashes)
  - SHA256SUMS.txt
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

CANONICAL_CASES = [f"C{i:02d}" for i in range(1, 21)]
CASE_DIR_RE_DEFAULT = r"^C\d\d$"
EXCLUDE_DIRS = {"smoke", "diag", "_summary"}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_load_json(path):
    if not os.path.isfile(path):
        return None, "missing"
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f), None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def parse_headline_from_summary(path):
    if not os.path.isfile(path):
        return None
    try:
        txt = open(path, "r", encoding="utf-8", errors="replace").read()
        m = re.search(r"TEST_RESULT:.*?\n\s*status:\s*([A-Z0-9_-]+)", txt, re.S)
        return m.group(1) if m else None
    except Exception:
        return None


def t_of(row):
    if not row or not isinstance(row, dict):
        return None
    if row.get("status") not in ("OK", "EXTRAPOLATED"):
        return None
    t = row.get("t")
    if not isinstance(t, dict):
        return None
    med = t.get("median")
    if med is None or not isinstance(med, (int, float)) or not math.isfinite(med) or med <= 0:
        return None
    return float(med)


def compute_opt_from_rows(case_name, rows):
    """Fallback reconstruction of per_device and cross_device records if optimization_before_after.json is absent."""
    by_group = {}
    for r in rows:
        key = (r.get("kind"), r.get("device"), r.get("dtype"), r.get("size"), r.get("size_label"))
        by_group.setdefault(key, {})[r.get("method")] = r

    def pick(d, pred):
        cands = [(t_of(r), m) for m, r in d.items() if t_of(r) is not None and pred(m, r)]
        return min(cands, key=lambda x: x[0]) if cands else (None, None)

    p_a1opt = lambda m, r: m in ("A1-opt", "A1-opt-c", "A1g-opt")
    p_a4 = lambda m, r: isinstance(m, str) and m.startswith("A4")
    p_a5 = lambda m, r: isinstance(m, str) and m.startswith("A5")
    p_ad = lambda m, r: r.get("cls") == "ad" and not (isinstance(m, str) and m.startswith("A3"))

    per_device = []
    for (kind, dev, dt, sz, slabel), d in sorted(by_group.items(), key=lambda x: (str(x[0][0]), str(x[0][1]), str(x[0][2]), x[0][3] or 0)):
        t0 = t_of(d.get("A0")) or t_of(d.get("A0g"))
        t_a1o = t_of(d.get("A1-orig"))
        t_a1, m_a1 = pick(d, p_a1opt)
        t_a2 = t_of(d.get("A2"))
        t_a3 = t_of(d.get("A3")) or t_of(d.get("A3-orig"))
        t_a4, m_a4 = pick(d, p_a4)
        t_a5, m_a5 = pick(d, p_a5)
        t_ad, m_ad = pick(d, p_ad)
        per_device.append({
            "case": case_name, "kind": kind, "device": dev, "dtype": dt, "size": sz, "size_label": slabel,
            "T0_s": t0, "T_A1_orig_s": t_a1o, "T_A1_opt_s": t_a1, "A1_opt_method": m_a1,
            "T_A2_s": t_a2, "T_A3_s": t_a3,
            "T_A4_best_s": t_a4, "A4_best_method": m_a4,
            "T_A5_best_s": t_a5, "A5_best_method": m_a5,
            "T_AD_best_s": t_ad, "AD_best_method": m_ad,
            "ad_time_ratio_vs_A1_opt": (t_ad / t_a1) if (t_ad and t_a1) else None,
            "ad_speedup_vs_A1_opt": (t_a1 / t_ad) if (t_ad and t_a1) else None,
            "a1_opt_gain": (t_a1o / t_a1) if (t_a1o and t_a1) else None,
            "a4_over_a3_gain": (t_a3 / t_a4) if (t_a3 and t_a4) else None,
            "a5_over_a4_gain": (t_a4 / t_a5) if (t_a4 and t_a5) else None,
            "fwd_bwd_overhead_vs_T0": (t_ad / t0) if (str(kind).endswith("_scalar") and t_ad and t0) else None,
        })

    cross_device = []
    kinds_dt_sz = sorted({(r.get("kind"), r.get("dtype"), r.get("size"), r.get("size_label")) for r in rows},
                         key=lambda x: (str(x[0]), str(x[1]), x[2] or 0))
    for kind, dt, sz, slabel in kinds_dt_sz:
        dc = by_group.get((kind, "cpu", dt, sz, slabel), {})
        dg = by_group.get((kind, "cuda", dt, sz, slabel), {})
        if not dc or not dg:
            continue
        cpu_a1, _ = pick(dc, p_a1opt)
        gpu_a1, _ = pick(dg, p_a1opt)
        cpu_ad, cpu_adm = pick(dc, lambda m, r: isinstance(m, str) and (m.startswith("A4") or m == "A4g-rev"))
        gpu_ad, gpu_adm = pick(dg, p_ad)
        cross_device.append({
            "kind": kind, "dtype": dt, "size": sz, "size_label": slabel,
            "cpu_A1_opt_s": cpu_a1, "cuda_A1_opt_s": gpu_a1,
            "cpu_AD_best_s": cpu_ad, "cpu_AD_method": cpu_adm,
            "cuda_AD_best_s": gpu_ad, "cuda_AD_method": gpu_adm,
            "cuda_vs_cpu_A1_speedup": (cpu_a1 / gpu_a1) if (cpu_a1 and gpu_a1) else None,
            "cuda_AD_vs_cpu_AD_speedup": (cpu_ad / gpu_ad) if (cpu_ad and gpu_ad) else None,
            "cuda_AD_vs_cpu_A1_speedup": (cpu_a1 / gpu_ad) if (cpu_a1 and gpu_ad) else None,
            "reversal_gpu_slower_than_cpu_A1": bool(cpu_a1 and gpu_ad and gpu_ad > cpu_a1),
        })
    return {"case": case_name, "per_device": per_device, "cross_device": cross_device}


def infer_headline(doc):
    rows = doc.get("rows") or []
    ok_rows = [r for r in rows if r.get("status") == "OK"]
    ref_bad = any(
        isinstance(v, (int, float)) and not isinstance(v, bool)
        and (math.isnan(v) or v > (1e-5 if "fd" in k else 1e-9))
        for chk in (doc.get("meta", {}).get("ref_check") or {}).values()
        if isinstance(chk, dict)
        for k, v in chk.items()
    )
    fail64 = [r for r in rows if r.get("status") == "FAIL_ACC" and r.get("dtype") == "fp64"]
    core_fail = [r for r in fail64 if r.get("cls") in ("primal", "analytic")]
    if ref_bad or not ok_rows or core_fail:
        return "HONEST-FAIL"
    if fail64:
        return "DONE-WITH-NEGATIVE"
    return "DONE"


def load_all_cases(results_dir, case_regex):
    pat = re.compile(case_regex)
    discovered = []
    if os.path.isdir(results_dir):
        for name in sorted(os.listdir(results_dir)):
            full = os.path.join(results_dir, name)
            if not os.path.isdir(full) or name in EXCLUDE_DIRS:
                continue
            if pat.match(name):
                discovered.append(name)

    # Always track canonical C01..C20; also include any extra matched directories (e.g. when testing with custom regex)
    target_cases = list(CANONICAL_CASES)
    for d in discovered:
        if d not in target_cases:
            target_cases.append(d)

    loaded = {}
    missing = []
    input_hashes = {}
    hw_info = {}

    for cname in target_cases:
        cdir = os.path.join(results_dir, cname)
        if not os.path.isdir(cdir):
            missing.append({"case": cname, "reason": "directory not found"})
            continue

        # Record SHA256 of any present artifact files
        for fname in ("results.json", "optimization_before_after.json", "device_info.json", "summary.md"):
            fpath = os.path.join(cdir, fname)
            if os.path.isfile(fpath):
                rel = os.path.relpath(fpath, results_dir)
                try:
                    input_hashes[rel] = sha256_file(fpath)
                except OSError:
                    pass

        res_doc, res_err = safe_load_json(os.path.join(cdir, "results.json"))
        if res_doc is None or not isinstance(res_doc, dict) or not isinstance(res_doc.get("rows"), list):
            missing.append({
                "case": cname,
                "reason": f"results.json {res_err or 'missing rows list'}",
            })
            continue
        if len(res_doc["rows"]) == 0:
            missing.append({"case": cname, "reason": "results.json has 0 rows"})
            continue

        opt_doc, opt_err = safe_load_json(os.path.join(cdir, "optimization_before_after.json"))
        if opt_doc is None or not isinstance(opt_doc, dict) or "per_device" not in opt_doc:
            opt_doc = compute_opt_from_rows(cname, res_doc["rows"])

        dev_doc, _ = safe_load_json(os.path.join(cdir, "device_info.json"))
        if dev_doc is None:
            dev_doc = res_doc.get("env") or {}
        if dev_doc and not hw_info:
            hw_info = dev_doc

        headline = parse_headline_from_summary(os.path.join(cdir, "summary.md")) or infer_headline(res_doc)

        # Normalize case label on records to directory name so smoke tests stay distinct
        case_label = cname
        loaded[case_label] = {
            "case": case_label,
            "dir": cdir,
            "meta": res_doc.get("meta") or {},
            "env": dev_doc,
            "rows": res_doc["rows"],
            "per_device": opt_doc.get("per_device") or [],
            "cross_device": opt_doc.get("cross_device") or [],
            "headline": headline,
            "wall_seconds": res_doc.get("wall_seconds"),
            "opt_reconstructed": opt_err is not None,
        }

    return loaded, missing, input_hashes, hw_info


def compute_reversal_n_star(cross_rows):
    """Compute N* per (case, kind, dtype): first size where CUDA AD-best exits reversal
    (cpu_A1_opt_s / cuda_AD_best_s >= 1.0) via linear interpolation from the last reversed size.
    Returns dict[(case, kind, dtype)] -> float or None ('NA').
    """
    grouped = {}
    for cr in cross_rows:
        r = cr.get("cuda_AD_vs_cpu_A1_speedup")
        sz = cr.get("size")
        if r is None or sz is None or not math.isfinite(r):
            continue
        key = (cr["case"], cr["kind"], cr["dtype"])
        grouped.setdefault(key, []).append((float(sz), float(r)))

    n_star = {}
    for key, pts in grouped.items():
        pts.sort(key=lambda x: x[0])
        # Find first index i >= 1 where pts[i-1] < 1.0 and pts[i] >= 1.0
        val = None
        for i in range(1, len(pts)):
            n0, r0 = pts[i - 1]
            n1, r1 = pts[i]
            if r0 < 1.0 <= r1 and r1 > r0:
                val = n0 + (1.0 - r0) / (r1 - r0) * (n1 - n0)
                break
        n_star[key] = val
    return n_star


def build_cross_case_table(loaded):
    """Assemble unified rows for cross_case_table.{csv,md}."""
    all_cross = []
    cross_idx = {}
    for cname, data in sorted(loaded.items()):
        for cr in data["cross_device"]:
            rec = dict(cr)
            rec["case"] = cname
            all_cross.append(rec)
            cross_idx[(cname, cr.get("kind"), cr.get("dtype"), cr.get("size"))] = rec

    n_star_map = compute_reversal_n_star(all_cross)

    table_rows = []
    for cname, data in sorted(loaded.items()):
        # Also compute exact (T_f + T_b)/T_0 from raw scalar rows if needed
        raw_scalar = {}
        for r in data["rows"]:
            if str(r.get("kind", "")).endswith("_scalar"):
                k = (r.get("kind"), r.get("device"), r.get("dtype"), r.get("size"))
                raw_scalar.setdefault(k, {})[r.get("method")] = t_of(r)

        for pd in data["per_device"]:
            kind = pd.get("kind")
            dev = pd.get("device")
            dt = pd.get("dtype")
            sz = pd.get("size")
            cr = cross_idx.get((cname, kind, dt, sz), {})
            nstar = n_star_map.get((cname, kind, dt))

            fwd_bwd = pd.get("fwd_bwd_overhead_vs_T0")
            if fwd_bwd is None and str(kind).endswith("_scalar"):
                sc = raw_scalar.get((kind, dev, dt, sz), {})
                t0 = sc.get("A0g")
                tb_cands = [sc.get("A4g-rev"), sc.get("A5g-rev")]
                tb_valid = [x for x in tb_cands if x is not None]
                if t0 and tb_valid:
                    fwd_bwd = min(tb_valid) / t0

            rev_flag = cr.get("reversal_gpu_slower_than_cpu_A1")
            if rev_flag is None and cr.get("cpu_A1_opt_s") and cr.get("cuda_AD_best_s"):
                rev_flag = cr["cuda_AD_best_s"] > cr["cpu_A1_opt_s"]

            table_rows.append({
                "case": cname,
                "kind": kind,
                "device": dev,
                "dtype": dt,
                "size": sz,
                "size_label": pd.get("size_label") or str(sz),
                "T0_s": pd.get("T0_s"),
                "T_A1_orig_s": pd.get("T_A1_orig_s"),
                "T_A1_opt_s": pd.get("T_A1_opt_s"),
                "T_A3_s": pd.get("T_A3_s"),
                "T_A4_best_s": pd.get("T_A4_best_s"),
                "T_A5_best_s": pd.get("T_A5_best_s"),
                "T_AD_best_s": pd.get("T_AD_best_s"),
                "AD_best_method": pd.get("AD_best_method"),
                "ad_time_ratio_vs_A1_opt": pd.get("ad_time_ratio_vs_A1_opt"),
                "ad_speedup_vs_A1_opt": pd.get("ad_speedup_vs_A1_opt"),
                "a1_opt_gain_vs_orig": pd.get("a1_opt_gain"),
                "a4_over_a3_gain": pd.get("a4_over_a3_gain"),
                "a5_over_a4_gain": pd.get("a5_over_a4_gain"),
                "cuda_vs_cpu_AD_speedup": cr.get("cuda_AD_vs_cpu_AD_speedup"),
                "cuda_vs_cpu_A1_speedup": cr.get("cuda_vs_cpu_A1_speedup"),
                "cuda_AD_vs_cpu_A1_speedup": cr.get("cuda_AD_vs_cpu_A1_speedup"),
                "reversal_gpu_slower_than_cpu_A1": rev_flag,
                "reversal_critical_N_star": nstar,
                "fwd_bwd_overhead_ratio": fwd_bwd,
            })

    return table_rows, all_cross, n_star_map


def fmt_num(v, fmt=".3f", suffix=""):
    if v is None:
        return "NA"
    if isinstance(v, bool):
        return "YES" if v else "NO"
    if isinstance(v, (int, float)):
        if not math.isfinite(v):
            return "NA"
        return f"{v:{fmt}}{suffix}"
    return str(v)


def write_cross_case_tables(outdir, table_rows, title):
    cols = [
        "case", "kind", "device", "dtype", "size", "size_label",
        "T0_s", "T_A1_orig_s", "T_A1_opt_s", "T_A3_s", "T_A4_best_s", "T_A5_best_s",
        "T_AD_best_s", "AD_best_method",
        "ad_time_ratio_vs_A1_opt", "ad_speedup_vs_A1_opt",
        "a1_opt_gain_vs_orig", "a4_over_a3_gain", "a5_over_a4_gain",
        "cuda_vs_cpu_AD_speedup", "cuda_vs_cpu_A1_speedup", "cuda_AD_vs_cpu_A1_speedup",
        "reversal_gpu_slower_than_cpu_A1", "reversal_critical_N_star", "fwd_bwd_overhead_ratio",
    ]
    csv_path = os.path.join(outdir, "cross_case_table.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for row in table_rows:
            out_r = {}
            for c in cols:
                v = row.get(c)
                if v is None:
                    out_r[c] = ""
                elif isinstance(v, float):
                    out_r[c] = f"{v:.6g}"
                else:
                    out_r[c] = v
            w.writerow(out_r)

    md_path = os.path.join(outdir, "cross_case_table.md")
    lines = [
        f"# Cross-Case AD Performance Table ({title})",
        "",
        f"Total rows: **{len(table_rows)}**",
        "",
        "| Case | Kind | Dev | Dtype | Size | AD/A1 Ratio | AD Speedup | A1-opt/orig | A4/A3 | A5/A4 | GPU/CPU (AD) | GPU/CPU (A1) | Reversal? | N* | (Tf+Tb)/T0 |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---:|---:|",
    ]
    for r in table_rows:
        lines.append(
            f"| {r['case']} | {r['kind']} | {r['device']} | {r['dtype']} | {r['size_label']} | "
            f"{fmt_num(r['ad_time_ratio_vs_A1_opt'], '.2f', 'x')} | "
            f"{fmt_num(r['ad_speedup_vs_A1_opt'], '.2f', 'x')} | "
            f"{fmt_num(r['a1_opt_gain_vs_orig'], '.2f', 'x')} | "
            f"{fmt_num(r['a4_over_a3_gain'], '.2f', 'x')} | "
            f"{fmt_num(r['a5_over_a4_gain'], '.2f', 'x')} | "
            f"{fmt_num(r['cuda_vs_cpu_AD_speedup'], '.2f', 'x')} | "
            f"{fmt_num(r['cuda_vs_cpu_A1_speedup'], '.2f', 'x')} | "
            f"{fmt_num(r['reversal_gpu_slower_than_cpu_A1'])} | "
            f"{fmt_num(r['reversal_critical_N_star'], '.1f')} | "
            f"{fmt_num(r['fwd_bwd_overhead_ratio'], '.2f', 'x')} |"
        )
    if not table_rows:
        lines.append("| — | — | — | — | — | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def lane_has_cpu(loaded):
    return any(r.get("device") == "cpu" for data in loaded.values() for r in data["rows"])


def lane_title(hw_info, has_cpu):
    gpu_name = ((hw_info.get("devices") or {}).get("cuda") or {}).get("name") or "CUDA GPU"
    if has_cpu:
        return f"{gpu_name} CUDA vs {hw_info.get('cpu_count') or '?'}-Core CPU"
    return f"{gpu_name} CUDA, CUDA-only lane"


def hw_subtitle(hw_info, has_cpu=True):
    gpu = (hw_info.get("devices") or {}).get("cuda") or {}
    gpu_name = gpu.get("name") or "CUDA GPU"
    torch_ver = hw_info.get("torch") or "PyTorch CUDA"
    if has_cpu:
        cpu_cnt = hw_info.get("cpu_count") or "?"
        return f"HW: {gpu_name} vs {cpu_cnt}-core CPU | {torch_ver}"
    return f"HW: {gpu_name} (CUDA-only lane, no CPU baseline) | {torch_ver}"


def save_fig(fig, outdir, name):
    fig.savefig(os.path.join(outdir, f"{name}.png"), dpi=150, bbox_inches="tight")
    fig.savefig(os.path.join(outdir, f"{name}.svg"), bbox_inches="tight")
    plt.close(fig)


def pick_primary_kind(per_device_rows):
    """Choose primary non-scalar kind (preferring local_*), else first available kind."""
    kinds = sorted({r.get("kind") for r in per_device_rows if r.get("kind")})
    non_sc = [k for k in kinds if not str(k).endswith("_scalar")]
    for k in non_sc:
        if str(k).startswith("local_"):
            return k
    return non_sc[0] if non_sc else (kinds[0] if kinds else None)


def plot_small_multiples_ratio(outdir, loaded, device, dtype, fig_name, title_prefix, hw_sub):
    """fig01 (CUDA FP64) & fig02 (CPU FP64): 4x5 grid of AD/A1-opt time ratio vs size."""
    fig, axes = plt.subplots(4, 5, figsize=(16, 11), sharey=False)
    case_slots = list(CANONICAL_CASES)
    # If running in custom-regex test mode (e.g. C03_smoke), map extra cases onto matching Cxx slot if empty
    slot_data = {c: loaded.get(c) for c in case_slots}
    for cname, data in loaded.items():
        if cname not in slot_data:
            m = re.match(r"^(C\d\d)", cname)
            if m and slot_data.get(m.group(1)) is None:
                slot_data[m.group(1)] = data

    for idx, cslot in enumerate(case_slots):
        ax = axes[idx // 5][idx % 5]
        data = slot_data.get(cslot)
        if not data:
            ax.set_title(f"{cslot} (NA)", fontsize=9, color="#666666")
            ax.text(0.5, 0.5, "NA", transform=ax.transAxes, ha="center", va="center",
                    fontsize=13, color="#999999", fontweight="bold")
            ax.set_xticks([])
            ax.set_yticks([])
            continue

        pkind = pick_primary_kind(data["per_device"])
        pts = [
            (r["size"], r["ad_time_ratio_vs_A1_opt"], r.get("AD_best_method"))
            for r in data["per_device"]
            if r.get("kind") == pkind and r.get("device") == device and r.get("dtype") == dtype
            and r.get("size") and r.get("ad_time_ratio_vs_A1_opt") is not None
        ]
        pts.sort(key=lambda x: x[0])
        if not pts:
            ax.set_title(f"{data['case']} [{pkind}]", fontsize=8.5)
            ax.text(0.5, 0.5, "NA", transform=ax.transAxes, ha="center", va="center",
                    fontsize=12, color="#999999")
            continue

        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax.plot(xs, ys, marker="o", linewidth=1.6, markersize=4, color="#1f77b4", label="AD-best / A1-opt")
        ax.axhline(1.0, color="#d62728", linestyle="--", linewidth=1.0, label="1.0x parity")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{data['case']} ({pkind})", fontsize=8.5)
        ax.set_xlabel("Size / Batch", fontsize=7.5)
        ax.set_ylabel("T_AD / T_A1_opt", fontsize=7.5)
        if idx == 0 or (len(loaded) <= 2 and pts):
            ax.legend(fontsize=6.5, loc="best")

    fig.suptitle(f"{title_prefix} | {device.upper()} {dtype.upper()}\n{hw_sub}", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save_fig(fig, outdir, fig_name)


def plot_a4_over_a3(outdir, loaded, hw_sub):
    """fig03: Per-case A4/A3 structured-AD gain (bars, kind=local_* largest size, FP64)."""
    cases, cpu_vals, cuda_vals = [], [], []
    for cname, data in sorted(loaded.items()):
        pkind = pick_primary_kind(data["per_device"])
        def best_gain(dev):
            cands = [
                (r["size"], r["a4_over_a3_gain"])
                for r in data["per_device"]
                if r.get("kind") == pkind and r.get("device") == dev and r.get("dtype") == "fp64"
                and r.get("a4_over_a3_gain") is not None and r.get("size")
            ]
            if not cands:
                return np.nan
            return max(cands, key=lambda x: x[0])[1]
        cg, gg = best_gain("cpu"), best_gain("cuda")
        if not (math.isnan(cg) and math.isnan(gg)):
            cases.append(cname)
            cpu_vals.append(cg)
            cuda_vals.append(gg)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    if not cases:
        ax.text(0.5, 0.5, "NA — no A4/A3 FP64 records yet", transform=ax.transAxes,
                ha="center", va="center", fontsize=12, color="#777777")
    else:
        x = np.arange(len(cases))
        w = 0.36
        b1 = ax.bar(x - w / 2, np.nan_to_num(cpu_vals, nan=0.0), width=w, label="CPU FP64", color="#4c78a8")
        b2 = ax.bar(x + w / 2, np.nan_to_num(cuda_vals, nan=0.0), width=w, label="CUDA FP64", color="#f58518")
        ax.axhline(1.0, color="#333333", linestyle="--", linewidth=1.0, label="1.0x parity")
        ax.set_yscale("log")
        ax.set_xticks(x)
        ax.set_xticklabels(cases, rotation=35, ha="right")
        for bars, vals in ((b1, cpu_vals), (b2, cuda_vals)):
            for bar, v in zip(bars, vals):
                if not math.isnan(v) and v > 0:
                    ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v:.1f}x", ha="center", va="bottom", fontsize=7.5)
        ax.legend()
    ax.set_ylabel("A4 / A3 Speedup (T_A3 / T_A4_best)")
    ax.set_xlabel("Case (local_* largest size)")
    ax.set_title(f"Fig 03: Structured-AD Gain (A4 vs A3) — FP64\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig03")


def plot_a5_over_a4(outdir, loaded, hw_sub):
    """fig04: Per-case A5/A4 compile optimization gain (bars, CUDA FP64 largest size)."""
    cases, vals, labels = [], [], []
    for cname, data in sorted(loaded.items()):
        pkind = pick_primary_kind(data["per_device"])
        cands = [
            (r["size"], r["a5_over_a4_gain"], r.get("size_label"))
            for r in data["per_device"]
            if r.get("kind") == pkind and r.get("device") == "cuda" and r.get("dtype") == "fp64"
            and r.get("a5_over_a4_gain") is not None and r.get("size")
        ]
        if cands:
            sz, g, sl = max(cands, key=lambda x: x[0])
            cases.append(f"{cname}\n({sl})")
            vals.append(g)
            labels.append(cname)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    if not cases:
        ax.text(0.5, 0.5, "NA — no CUDA FP64 A5/A4 records yet", transform=ax.transAxes,
                ha="center", va="center", fontsize=12, color="#777777")
    else:
        x = np.arange(len(cases))
        colors = ["#2ca02c" if v >= 1.0 else "#d62728" for v in vals]
        bars = ax.bar(x, vals, width=0.55, color=colors, label="CUDA FP64 A5/A4 gain")
        ax.axhline(1.0, color="#333333", linestyle="--", linewidth=1.0, label="1.0x parity")
        ax.set_xticks(x)
        ax.set_xticklabels(cases, rotation=30, ha="right")
        for bar, v in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v:.2f}x", ha="center", va="bottom", fontsize=8)
        ax.legend()
    ax.set_ylabel("Compile Gain (T_A4_best / T_A5_best)")
    ax.set_xlabel("Case (largest CUDA FP64 size)")
    ax.set_title(f"Fig 04: torch.compile Optimization Gain (A5 vs A4) — CUDA FP64\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig04")


def plot_cpu_to_cuda_lines(outdir, loaded, all_cross, field, fig_name, title, ylabel, hw_sub):
    """fig05 (AD-best) & fig06 (A1-opt): CPU->CUDA speedup vs size, one line per case, FP64."""
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    plotted = 0
    cmap = plt.get_cmap("tab20")
    for idx, (cname, data) in enumerate(sorted(loaded.items())):
        pkind = pick_primary_kind(data["per_device"])
        pts = [
            (cr["size"], cr.get(field))
            for cr in all_cross
            if cr["case"] == cname and cr.get("kind") == pkind and cr.get("dtype") == "fp64"
            and cr.get("size") and cr.get(field) is not None and cr.get(field) > 0
        ]
        pts.sort(key=lambda x: x[0])
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax.plot(xs, ys, marker="o", linewidth=1.6, markersize=4.5, color=cmap(idx % 20), label=f"{cname} ({pkind})")
        plotted += 1

    if plotted == 0:
        ax.text(0.5, 0.5, "NA — no paired CPU/CUDA FP64 records yet", transform=ax.transAxes,
                ha="center", va="center", fontsize=12, color="#777777")
    else:
        ax.axhline(1.0, color="#d62728", linestyle="--", linewidth=1.2, label="1.0x parity (GPU = CPU)")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.legend(ncol=2, fontsize=7.5, loc="best")
    ax.set_xlabel("Problem / Batch Size (log scale)")
    ax.set_ylabel(ylabel)
    ax.set_title(f"{title}\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, fig_name)


def plot_reversal_heatmap(outdir, loaded, all_cross, hw_sub):
    """fig07: Performance-reversal heatmap (case x size, value = log10(CPU A1-opt / CUDA AD-best))."""
    cases = sorted(loaded.keys())
    sizes = sorted({
        cr["size"]
        for cname in cases
        for cr in all_cross
        if cr["case"] == cname and cr.get("kind") == pick_primary_kind(loaded[cname]["per_device"])
        and cr.get("dtype") == "fp64" and cr.get("size") is not None
        and cr.get("cuda_AD_vs_cpu_A1_speedup") is not None
    })

    fig, ax = plt.subplots(figsize=(max(8.5, 1.0 * max(len(sizes), 4) + 2), max(4.5, 0.45 * max(len(cases), 4) + 2)))
    if not cases or not sizes:
        ax.text(0.5, 0.5, "NA — no paired CPU A1-opt vs CUDA AD-best FP64 data yet",
                transform=ax.transAxes, ha="center", va="center", fontsize=12, color="#777777")
        ax.set_xticks([])
        ax.set_yticks([])
    else:
        mat = np.full((len(cases), len(sizes)), np.nan)
        for i, cname in enumerate(cases):
            pkind = pick_primary_kind(loaded[cname]["per_device"])
            lookup = {
                cr["size"]: cr["cuda_AD_vs_cpu_A1_speedup"]
                for cr in all_cross
                if cr["case"] == cname and cr.get("kind") == pkind and cr.get("dtype") == "fp64"
                and cr.get("cuda_AD_vs_cpu_A1_speedup") and cr["cuda_AD_vs_cpu_A1_speedup"] > 0
            }
            for j, sz in enumerate(sizes):
                if sz in lookup:
                    mat[i, j] = math.log10(lookup[sz])
        vmax = max(1.0, float(np.nanmax(np.abs(mat))) if np.isfinite(mat).any() else 1.0)
        cmap = plt.get_cmap("RdBu").copy()
        cmap.set_bad(color="#eeeeee")
        im = ax.imshow(mat, aspect="auto", cmap=cmap, norm=mcolors.TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax))
        cbar = fig.colorbar(im, ax=ax)
        cbar.set_label("log10(CPU A1-opt / CUDA AD-best)  [>0: GPU faster, <0: Reversal]")
        ax.set_xticks(np.arange(len(sizes)))
        ax.set_xticklabels([str(s) for s in sizes], rotation=35, ha="right")
        ax.set_yticks(np.arange(len(cases)))
        ax.set_yticklabels(cases)
        for i in range(len(cases)):
            for j in range(len(sizes)):
                v = mat[i, j]
                txt = "NA" if math.isnan(v) else f"{v:+.2f}"
                col = "white" if (not math.isnan(v) and abs(v) > 0.55 * vmax) else "black"
                ax.text(j, i, txt, ha="center", va="center", fontsize=7.5, color=col)
    ax.set_xlabel("Size / Batch")
    ax.set_ylabel("Case")
    ax.set_title(f"Fig 07: Performance-Reversal Heatmap (FP64, >0 GPU Faster, <0 GPU Reversal)\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig07")


def plot_fp32_vs_fp64(outdir, loaded, hw_sub):
    """fig08: CUDA FP32 vs FP64 AD time ratio grouped bars (largest available size per case)."""
    cases, v64, v32 = [], [], []
    for cname, data in sorted(loaded.items()):
        pkind = pick_primary_kind(data["per_device"])
        def largest_ratio(dt):
            cands = [
                (r["size"], r["ad_time_ratio_vs_A1_opt"])
                for r in data["per_device"]
                if r.get("kind") == pkind and r.get("device") == "cuda" and r.get("dtype") == dt
                and r.get("ad_time_ratio_vs_A1_opt") is not None and r.get("size")
            ]
            return max(cands, key=lambda x: x[0])[1] if cands else np.nan
        r64, r32 = largest_ratio("fp64"), largest_ratio("fp32")
        if not (math.isnan(r64) and math.isnan(r32)):
            cases.append(cname)
            v64.append(r64)
            v32.append(r32)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    if not cases:
        ax.text(0.5, 0.5, "NA — no CUDA FP32/FP64 AD ratio records yet",
                transform=ax.transAxes, ha="center", va="center", fontsize=12, color="#777777")
    else:
        x = np.arange(len(cases))
        w = 0.36
        b1 = ax.bar(x - w / 2, np.nan_to_num(v64, nan=0.0), width=w, label="CUDA FP64", color="#1f77b4")
        b2 = ax.bar(x + w / 2, np.nan_to_num(v32, nan=0.0), width=w, label="CUDA FP32", color="#ff7f0e")
        ax.axhline(1.0, color="#d62728", linestyle="--", linewidth=1.0, label="1.0x parity")
        ax.set_xticks(x)
        ax.set_xticklabels(cases, rotation=35, ha="right")
        for bars, vals in ((b1, v64), (b2, v32)):
            for bar, v in zip(bars, vals):
                if not math.isnan(v) and v > 0:
                    ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v:.2f}x", ha="center", va="bottom", fontsize=7.5)
        ax.legend()
    ax.set_ylabel("AD Time Ratio (T_AD_best / T_A1_opt)")
    ax.set_xlabel("Case (largest CUDA size)")
    ax.set_title(f"Fig 08: CUDA FP32 vs FP64 AD Time Ratio\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig08")


def plot_solver_phases(outdir, loaded, hw_sub):
    """fig09: Solver/complete-level phase breakdown stacked bars (when phases *_s fields exist)."""
    entries = []
    phase_keys = set()
    for cname, data in sorted(loaded.items()):
        # Group solver/full rows that carry dict `phases` with numeric *_s fields
        ph_rows = [
            r for r in data["rows"]
            if isinstance(r.get("phases"), dict) and r.get("status") == "OK" and r.get("dtype") == "fp64"
            and any(k.endswith("_s") and isinstance(v, (int, float)) for k, v in r["phases"].items())
        ]
        if not ph_rows:
            continue
        # Pick largest size per (device)
        for dev in ("cuda", "cpu"):
            sub = [r for r in ph_rows if r.get("device") == dev]
            if not sub:
                continue
            max_sz = max(r.get("size") or 0 for r in sub)
            for r in sub:
                if (r.get("size") or 0) != max_sz:
                    continue
                pdict = {k: float(v) for k, v in r["phases"].items() if k.endswith("_s") and isinstance(v, (int, float)) and v >= 0}
                if sum(pdict.values()) > 0:
                    phase_keys.update(pdict.keys())
                    entries.append((f"{cname}\n{dev} {r.get('size_label')}\n{r.get('method')}", pdict))

    fig, ax = plt.subplots(figsize=(max(9.5, 0.75 * max(len(entries), 4)), 5.2))
    if not entries:
        ax.text(0.5, 0.5, "NA — no solver-level phase breakdowns recorded yet",
                transform=ax.transAxes, ha="center", va="center", fontsize=12, color="#777777")
        ax.set_xticks([])
        ax.set_yticks([])
    else:
        pkeys = sorted(phase_keys)
        x = np.arange(len(entries))
        bottom = np.zeros(len(entries))
        cmap = plt.get_cmap("Set2")
        for ki, pk in enumerate(pkeys):
            vals = np.array([e[1].get(pk, 0.0) * 1e3 for e in entries])
            ax.bar(x, vals, bottom=bottom, width=0.6, color=cmap(ki % 8), label=pk.replace("_s", ""))
            bottom += vals
        ax.set_xticks(x)
        ax.set_xticklabels([e[0] for e in entries], rotation=35, ha="right", fontsize=7.5)
        ax.legend(title="Phase", loc="best")
    ax.set_ylabel("Time (ms, FP64)")
    ax.set_xlabel("Case / Device / Method (largest solver size)")
    ax.set_title(f"Fig 09: Solver Phase Breakdown by Method (FP64)\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig09")


def plot_fwd_bwd_overhead(outdir, loaded, hw_sub):
    """fig10: Forward+backward overhead ratio (T_f+T_b)/T_0 per case, A4g-rev vs A5g-rev, CUDA/CPU side by side."""
    cases = []
    series = {"CPU A4g-rev": [], "CUDA A4g-rev": [], "CUDA A5g-rev": []}
    for cname, data in sorted(loaded.items()):
        sc_rows = [r for r in data["rows"] if str(r.get("kind", "")).endswith("_scalar") and r.get("dtype") == "fp64"]
        if not sc_rows:
            continue
        def ratio_for(dev, method):
            by_sz = {}
            for r in sc_rows:
                if r.get("device") == dev and r.get("size"):
                    by_sz.setdefault(r["size"], {})[r.get("method")] = t_of(r)
            valid = [(sz, d[method] / d["A0g"]) for sz, d in by_sz.items() if d.get("A0g") and d.get(method)]
            return max(valid, key=lambda x: x[0])[1] if valid else np.nan
        v_ca4 = ratio_for("cpu", "A4g-rev")
        v_ga4 = ratio_for("cuda", "A4g-rev")
        v_ga5 = ratio_for("cuda", "A5g-rev")
        if not (math.isnan(v_ca4) and math.isnan(v_ga4) and math.isnan(v_ga5)):
            cases.append(cname)
            series["CPU A4g-rev"].append(v_ca4)
            series["CUDA A4g-rev"].append(v_ga4)
            series["CUDA A5g-rev"].append(v_ga5)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    if not cases:
        ax.text(0.5, 0.5, "NA — no scalar fwd+bwd FP64 records yet",
                transform=ax.transAxes, ha="center", va="center", fontsize=12, color="#777777")
    else:
        x = np.arange(len(cases))
        w = 0.26
        colors = ["#4c78a8", "#f58518", "#54a24b"]
        for i, (lab, vals) in enumerate(series.items()):
            offset = (i - 1) * w
            bars = ax.bar(x + offset, np.nan_to_num(vals, nan=0.0), width=w, label=lab, color=colors[i])
            for bar, v in zip(bars, vals):
                if not math.isnan(v) and v > 0:
                    ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v:.2f}x", ha="center", va="bottom", fontsize=7)
        ax.axhline(3.0, color="#d62728", linestyle="--", linewidth=1.1, label="3.0x Baur-Strassen guideline")
        ax.set_xticks(x)
        ax.set_xticklabels(cases, rotation=35, ha="right")
        ax.legend()
    ax.set_ylabel("Overhead Ratio (T_f + T_b) / T_0")
    ax.set_xlabel("Case (largest FP64 scalar size)")
    ax.set_title(f"Fig 10: Scalar Forward+Backward Overhead Ratio — A4g-rev vs A5g-rev (FP64)\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig10")


def plot_accuracy_overview(outdir, loaded, hw_sub):
    """fig11: Accuracy overview — max FP64 relative error per method class (log axis)."""
    classes = ["primal", "analytic", "ad", "fd"]
    cases = []
    err_mat = {c: [] for c in classes}
    for cname, data in sorted(loaded.items()):
        fp64_rows = [
            r for r in data["rows"]
            if r.get("dtype") == "fp64" and r.get("rel_err") is not None
            and isinstance(r["rel_err"], (int, float)) and math.isfinite(r["rel_err"])
            and r.get("status") in ("OK", "FAIL_ACC", "EXTRAPOLATED")
        ]
        if not fp64_rows:
            continue
        cases.append(cname)
        for cls in classes:
            vals = [max(float(r["rel_err"]), 1e-17) for r in fp64_rows if r.get("cls") == cls]
            err_mat[cls].append(max(vals) if vals else np.nan)

    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    if not cases:
        ax.text(0.5, 0.5, "NA — no FP64 accuracy records yet",
                transform=ax.transAxes, ha="center", va="center", fontsize=12, color="#777777")
    else:
        x = np.arange(len(cases))
        markers = {"primal": "o", "analytic": "s", "ad": "^", "fd": "D"}
        colors = {"primal": "#4c78a8", "analytic": "#54a24b", "ad": "#f58518", "fd": "#e45756"}
        offsets = {"primal": -0.22, "analytic": -0.07, "ad": 0.08, "fd": 0.23}
        for cls in classes:
            xs, ys = [], []
            for i, v in enumerate(err_mat[cls]):
                if not math.isnan(v):
                    xs.append(x[i] + offsets[cls])
                    ys.append(v)
            if xs:
                ax.scatter(xs, ys, marker=markers[cls], s=48, color=colors[cls], label=f"cls={cls}", zorder=3)
        ax.axhline(1e-9, color="#f58518", linestyle="--", linewidth=1.0, label="AD/Analytic tol (1e-9)")
        ax.axhline(1e-6, color="#e45756", linestyle=":", linewidth=1.0, label="FD tol (1e-6)")
        ax.set_yscale("log")
        ax.set_ylim(bottom=1e-17)
        ax.set_xticks(x)
        ax.set_xticklabels(cases, rotation=35, ha="right")
        ax.legend(ncol=3, fontsize=7.5, loc="best")
    ax.set_ylabel("Max FP64 Relative Error (floor 1e-17)")
    ax.set_xlabel("Case")
    ax.set_title(f"Fig 11: Accuracy Overview — Max FP64 Relative Error by Method Class\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig11")


def plot_compile_cost_vs_gain(outdir, loaded, hw_sub):
    """fig12: Compile cost (compile_s) vs steady-state gain (A5/A4) scatter plot (CUDA FP64)."""
    pts = []
    for cname, data in sorted(loaded.items()):
        # Gather compile_s per (kind, method_prefix A5) on CUDA FP64
        comp_by_kind = {}
        for r in data["rows"]:
            if (r.get("device") == "cuda" and r.get("dtype") == "fp64"
                    and isinstance(r.get("method"), str) and r["method"].startswith("A5")
                    and r.get("compile_s") is not None and r["compile_s"] > 0):
                k = r.get("kind")
                comp_by_kind[k] = max(comp_by_kind.get(k, 0.0), float(r["compile_s"]))
        # Pair with largest-size A5/A4 gain for the same kind
        for k, cs in comp_by_kind.items():
            cands = [
                (r["size"], r["a5_over_a4_gain"])
                for r in data["per_device"]
                if r.get("kind") == k and r.get("device") == "cuda" and r.get("dtype") == "fp64"
                and r.get("a5_over_a4_gain") is not None and r.get("size")
            ]
            if cands:
                _, gain = max(cands, key=lambda x: x[0])
                pts.append((cs, gain, f"{cname}:{k}"))

    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    if not pts:
        ax.text(0.5, 0.5, "NA — no CUDA FP64 compile_s + A5/A4 pairs yet",
                transform=ax.transAxes, ha="center", va="center", fontsize=12, color="#777777")
    else:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        colors = ["#2ca02c" if y >= 1.0 else "#d62728" for y in ys]
        ax.scatter(xs, ys, s=64, c=colors, edgecolors="black", linewidths=0.5, zorder=3, label="Case:kind (CUDA FP64)")
        for x, y, lab in pts:
            ax.annotate(lab, (x, y), xytext=(5, 4), textcoords="offset points", fontsize=7.5)
        ax.axhline(1.0, color="#333333", linestyle="--", linewidth=1.0, label="1.0x parity")
        ax.legend()
    ax.set_xlabel("First-Call Compile Time compile_s (seconds)")
    ax.set_ylabel("Steady-State Gain (T_A4_best / T_A5_best)")
    ax.set_title(f"Fig 12: Compile Cost vs Steady-State Gain (CUDA FP64)\n{hw_sub}")
    fig.tight_layout()
    save_fig(fig, outdir, "fig12")


def write_negative_results(outdir, loaded, title):
    neg_rows = []
    comp_fails = []
    for cname, data in sorted(loaded.items()):
        for r in data["rows"]:
            if r.get("status") not in ("OK", "EXTRAPOLATED"):
                neg_rows.append((cname, r))
        for cf in sorted(set(data["meta"].get("compile_failures") or [])):
            comp_fails.append((cname, cf))

    by_status = {}
    for _, r in neg_rows:
        st = r.get("status") or "UNKNOWN"
        by_status[st] = by_status.get(st, 0) + 1

    lines = [
        f"# Negative Results & Toolchain Boundaries ({title})",
        "",
        f"- Total non-OK rows: **{len(neg_rows)}**",
        f"- Distinct `compile_failures`: **{len(comp_fails)}**",
        "- Breakdown by status: " + (", ".join(f"`{k}`={v}" for k, v in sorted(by_status.items())) or "none"),
        "",
        "## 1. Compile Failures (`torch.compile` / Inductor / Dynamo)",
        "",
        "| Case | Failure Detail |",
        "|---|---|",
    ]
    if comp_fails:
        for cname, cf in comp_fails:
            lines.append(f"| {cname} | `{cf.replace('|', '/')}` |")
    else:
        lines.append("| — | none |")

    lines += [
        "",
        "## 2. All Non-OK Benchmark Rows (`OOM` / `FAIL_ACC` / `NO_CONVERGE` / `TIMEOUT` / `UNSUPPORTED` / `ERROR`)",
        "",
        "| Case | Kind | Device | Dtype | Size | Method | Cls | Status | Rel Err | Note |",
        "|---|---|---|---|---|---|---|---|---:|---|",
    ]
    if neg_rows:
        for cname, r in neg_rows:
            err = fmt_num(r.get("rel_err"), ".2e")
            note = str(r.get("note") or "").replace("|", "/").replace("\n", " ")[:160]
            lines.append(
                f"| {cname} | {r.get('kind')} | {r.get('device')} | {r.get('dtype')} | "
                f"{r.get('size_label')} | {r.get('method')} | {r.get('cls')} | "
                f"**{r.get('status')}** | {err} | {note} |"
            )
    else:
        lines.append("| — | — | — | — | — | — | — | — | — | none |")

    with open(os.path.join(outdir, "negative_results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(neg_rows), len(comp_fails)


def write_summary_and_meta(outdir, results_dir, loaded, missing, table_rows, all_cross, n_star_map,
                           input_hashes, hw_info, n_neg, n_cf):
    headline_counts = {}
    for data in loaded.values():
        hl = data["headline"]
        headline_counts[hl] = headline_counts.get(hl, 0) + 1

    reversals = [cr for cr in all_cross if cr.get("reversal_gpu_slower_than_cpu_A1") is True]
    reversals_fp64 = [cr for cr in reversals if cr.get("dtype") == "fp64"]

    has_cpu = lane_has_cpu(loaded)
    gpu_name = ((hw_info.get("devices") or {}).get("cuda") or {}).get("name") or "CUDA"
    lines = [
        f"# ADNUM {gpu_name} CUDA Lane — Cross-Case Aggregation Summary",
        "",
        f"- Generated UTC: `{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}`",
        f"- Results directory: `{results_dir}`",
        f"- Hardware snapshot: `{hw_subtitle(hw_info, has_cpu)}`",
        f"- Reversal definition: `CUDA T_AD_best > CPU T_A1_opt`; `N*` = linear-interpolated size where `CPU T_A1_opt / CUDA T_AD_best` first crosses `1.0` from below (`NA` if never reversed or never exits reversal)."
        + ("" if has_cpu else " 本 lane 仅跑 CUDA，无 CPU 基线，故 `GPU/CPU`、`Reversal?`、`N*` 列全为 NA，反转计数 0 不代表「无反转」。"),
        f"- Forward+backward overhead ratio: `(T_f + T_b) / T_0 = T(A4g-rev or A5g-rev) / T(A0g)` (aligned with `adbench.py::summarize`).",
        "",
        "## 1. Completed Cases",
        "",
        "| Case | Repo@SHA | Headline | Rows | OK | Neg | Compile Fails | Wall (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    if loaded:
        for cname, data in sorted(loaded.items()):
            rows = data["rows"]
            ok_n = sum(1 for r in rows if r.get("status") == "OK")
            neg_n = sum(1 for r in rows if r.get("status") not in ("OK", "EXTRAPOLATED"))
            cf_n = len(set(data["meta"].get("compile_failures") or []))
            repo_sha = f"{data['meta'].get('repo', '')}@{data['meta'].get('sha', '')}"
            lines.append(
                f"| {cname} | `{repo_sha}` | **{data['headline']}** | {len(rows)} | {ok_n} | {neg_n} | {cf_n} | {fmt_num(data.get('wall_seconds'), '.1f')} |"
            )
    else:
        lines.append("| — | — | — | 0 | 0 | 0 | 0 | — |")

    lines += [
        "",
        "## 2. 未完成案例（Missing / Incomplete）",
        "",
        "| Case | Reason |",
        "|---|---|",
    ]
    if missing:
        for m in missing:
            lines.append(f"| {m['case']} | {m['reason']} |")
    else:
        lines.append("| — | 全部 20 案例已完成 |")

    lines += [
        "",
        "## 3. Reversal Observations & Critical Scale N*",
        "",
        f"- Reversal rows (all dtypes): **{len(reversals)}** (FP64: **{len(reversals_fp64)}**)",
        "",
        "| Case | Kind | Dtype | N* (linear interp) | Reversed Sizes |",
        "|---|---|---|---:|---|",
    ]
    rev_groups = {}
    for cr in all_cross:
        k = (cr["case"], cr.get("kind"), cr.get("dtype"))
        if cr.get("reversal_gpu_slower_than_cpu_A1"):
            rev_groups.setdefault(k, []).append(str(cr.get("size_label") or cr.get("size")))
    all_keys = sorted(set(n_star_map.keys()) | set(rev_groups.keys()))
    if all_keys:
        for k in all_keys:
            ns = n_star_map.get(k)
            rs = ", ".join(rev_groups.get(k, [])) or "none"
            lines.append(f"| {k[0]} | {k[1]} | {k[2]} | {fmt_num(ns, '.1f')} | {rs} |")
    else:
        lines.append("| — | — | — | NA | — |")

    lines += [
        "",
        "## 4. Generated Artifacts",
        "",
        "- `cross_case_table.csv`, `cross_case_table.md`",
        "- `fig01.{png,svg}` .. `fig12.{png,svg}` (12 figures × PNG 150dpi + SVG)",
        "- `negative_results.md`, `aggregate_summary.md`, `aggregate_meta.json`, `SHA256SUMS.txt`",
        "",
        "```text",
        "TEST_RESULT:",
        f"  cases_done: {len(loaded)}",
        f"  cases_missing: {len(missing)}",
        f"  cases_headline: {json.dumps(headline_counts, sort_keys=True)}",
        f"  table_rows: {len(table_rows)}",
        f"  reversal_observations: {len(reversals)}",
        f"  reversal_observations_fp64: {len(reversals_fp64)}",
        f"  negative_rows: {n_neg}",
        f"  compile_failures_distinct: {n_cf}",
        "```",
        "",
    ]
    with open(os.path.join(outdir, "aggregate_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    meta = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "results_dir": os.path.abspath(results_dir),
        "cases_done": sorted(loaded.keys()),
        "cases_missing": missing,
        "cases_headline": headline_counts,
        "reversal_observations": len(reversals),
        "reversal_observations_fp64": len(reversals_fp64),
        "negative_rows": n_neg,
        "compile_failures_distinct": n_cf,
        "input_sha256": input_hashes,
    }
    with open(os.path.join(outdir, "aggregate_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    # Write SHA256SUMS.txt over all generated output files
    sums = []
    for fname in sorted(os.listdir(outdir)):
        fpath = os.path.join(outdir, fname)
        if os.path.isfile(fpath) and fname != "SHA256SUMS.txt":
            sums.append(f"{sha256_file(fpath)}  {fname}")
    with open(os.path.join(outdir, "SHA256SUMS.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(sums) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Aggregate an ADNUM CUDA lane's results across C01..C20.")
    ap.add_argument("--results", default="results", help="Results root directory")
    ap.add_argument("--out", default=None, help="Output summary directory (default <results>/_summary)")
    ap.add_argument("--case-regex", default=CASE_DIR_RE_DEFAULT,
                    help="Regex matching case subdirectories (default ^C\\d\\d$, excluding smoke/diag)")
    args = ap.parse_args()
    if not args.out:
        args.out = os.path.join(args.results, "_summary")

    os.makedirs(args.out, exist_ok=True)
    loaded, missing, input_hashes, hw_info = load_all_cases(args.results, args.case_regex)
    table_rows, all_cross, n_star_map = build_cross_case_table(loaded)
    has_cpu = lane_has_cpu(loaded)
    title = lane_title(hw_info, has_cpu)

    write_cross_case_tables(args.out, table_rows, title)
    hw_sub = hw_subtitle(hw_info, has_cpu)

    plot_small_multiples_ratio(args.out, loaded, "cuda", "fp64", "fig01",
                               "Fig 01: AD Time Ratio vs Size (4x5 Cases)", hw_sub)
    plot_small_multiples_ratio(args.out, loaded, "cpu", "fp64", "fig02",
                               "Fig 02: AD Time Ratio vs Size (4x5 Cases)", hw_sub)
    plot_a4_over_a3(args.out, loaded, hw_sub)
    plot_a5_over_a4(args.out, loaded, hw_sub)
    plot_cpu_to_cuda_lines(args.out, loaded, all_cross, "cuda_AD_vs_cpu_AD_speedup", "fig05",
                           "Fig 05: CPU->CUDA Speedup vs Size (AD-best, FP64)",
                           "Speedup (CPU T_AD_best / CUDA T_AD_best)", hw_sub)
    plot_cpu_to_cuda_lines(args.out, loaded, all_cross, "cuda_vs_cpu_A1_speedup", "fig06",
                           "Fig 06: CPU->CUDA Speedup vs Size (A1-opt Analytic, FP64)",
                           "Speedup (CPU T_A1_opt / CUDA T_A1_opt)", hw_sub)
    plot_reversal_heatmap(args.out, loaded, all_cross, hw_sub)
    plot_fp32_vs_fp64(args.out, loaded, hw_sub)
    plot_solver_phases(args.out, loaded, hw_sub)
    plot_fwd_bwd_overhead(args.out, loaded, hw_sub)
    plot_accuracy_overview(args.out, loaded, hw_sub)
    plot_compile_cost_vs_gain(args.out, loaded, hw_sub)

    n_neg, n_cf = write_negative_results(args.out, loaded, title)
    write_summary_and_meta(
        args.out, args.results, loaded, missing, table_rows, all_cross, n_star_map,
        input_hashes, hw_info, n_neg, n_cf,
    )

    print(
        f"[aggregate] done={len(loaded)} missing={len(missing)} rows={len(table_rows)} "
        f"reversals={sum(1 for c in all_cross if c.get('reversal_gpu_slower_than_cpu_A1'))} "
        f"neg={n_neg} compile_failures={n_cf} out={args.out}",
        flush=True,
    )


if __name__ == "__main__":
    main()
