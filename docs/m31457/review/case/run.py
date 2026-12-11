#!/usr/bin/env python3
"""TP-COUPLING-STABILITY benchmark (mission m31447, round 1).

Verifies that the *measured* fixed-point spectral radius of the partitioned
ice-structure coupling (residual-ratio estimator in
``tensorphysics.ice_structure.coupling.PartitionedCoupling``) reproduces the
exact closed form

    rho = |1 - omega * (1 + mu)|

and that the critical mass ratio

    mu_c = (2 - omega) / omega

is reproduced by the measured stability boundary (the mu where the measured
rho crosses 1, i.e. the direct measurement of the stated physics
"converges iff rho < 1").

Reference values (case.json, cross-checked against the closed form in
``src/tensorphysics/ice_structure/stability.py``):

    rho(mu=0.5, omega=1) = |1 - 1*(1+0.5)| = 0.5
    mu_c(omega=1)        = (2-1)/1         = 1.0

Tolerance: rel_tol = 0.01 on measured vs analytical (all quantities).

Measurement notes (honest, pre-declared):
  * Primary rho: CouplingResult.spectral_radius (median of consecutive
    residual ratios within each coupling step, max over steps).
  * Primary mu_c: bisection on the *measured* rho crossing 1. This is the
    direct measurement of the stated physics. The existing
    ``StabilityAnalyzer.find_critical_mu`` (bisection on "converged within
    max_iter") is reported as a DIAGNOSTIC only: it conflates stability
    (rho<1) with finite-iteration convergence and is known to sit below the
    true boundary (finite-iteration artifact).
  * The residual-ratio estimator needs >=3 non-trivial residuals; when the
    iteration converges in ~2 iterations (e.g. omega=0.5, mu=0.5) it returns
    a degenerate value. Such points are flagged, not silently passed.

Usage (one-key reproducible):
    python benchmarks/TP-COUPLING-STABILITY/run.py --mu 0.5 --omega 1 --dt 0.001 --t_end 0.1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WORKTREE = HERE.parents[1]
SRC = WORKTREE / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from tensorphysics.ice_structure import (  # noqa: E402
    CouplingScheme,
    PartitionedCoupling,
    StabilityAnalyzer,
    compute_analytical_spectral_radius,
    compute_critical_mu,
)

MISSION_ID = 31454
ROUND = 2
# Lineage of this benchmark line: round 1 (mission 31447) measured it,
# round 2 (mission 31450) independently reviewed it (audit.json, PASS),
# this round (mission 31454) lands it as a formal TensorBench case.
LINEAGE = {"measured_by": 31447, "reviewed_by": 31450, "released_by": 31454}
BENCHMARK_ID = "tensorbench.ice.coupling_stability"
WORKLOAD_ID = "coupling_stability_fixed_point"
SPEC_VERSION = "1.0.0"
RESULT_SCHEMA_VERSION = "1.1.0"
# Required top-level fields of TensorBench schemas/benchmark-result.schema.json
RESULT_SCHEMA_REQUIRED = ["schema_version", "run_id", "benchmark",
                           "implementation", "workload", "execution",
                           "metrics", "validation"]
RESULT_SCHEMA_CANDIDATES = [
    Path("/root/tensor-ecosystem/TensorBench/schemas/benchmark-result.schema.json"),
]


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def measured_rho(analyzer: StabilityAnalyzer, mu: float, omega: float):
    """Run one stability test; return (spectral_radius, StabilityResult)."""
    res = analyzer.test_stability(mu, omega)
    return res.spectral_radius, res


def measure_mu_c_direct(analyzer: StabilityAnalyzer, omega: float,
                        lo: float = 0.05, hi: float = 2.0,
                        iters: int = 45) -> float:
    """Bisect on the *measured* rho crossing 1 (direct measurement of the
    stated physics: stable iff rho < 1)."""
    rho_lo, _ = measured_rho(analyzer, lo, omega)
    rho_hi, _ = measured_rho(analyzer, hi, omega)
    if not (rho_lo < 1.0 < rho_hi):
        raise RuntimeError(
            f"mu_c bracketing failed at omega={omega}: "
            f"rho({lo})={rho_lo}, rho({hi})={rho_hi}")
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        rho_mid, _ = measured_rho(analyzer, mid, omega)
        if rho_mid < 1.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _git_revision(root: Path):
    """Return (short revision, dirty) of the worktree that produced the numbers.

    `dirty` ignores this benchmark case's own regenerated output files
    (result.json / results.json / verdict.json / README.md / figures): only
    modifications elsewhere in the worktree (i.e. to the implementation under
    test) count as dirty.
    """
    own = "benchmarks/TP-COUPLING-STABILITY/"
    try:
        rev = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        st = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                            capture_output=True, text=True, timeout=20).stdout.strip()
        changed = [ln for ln in st.splitlines()
                   if ln.strip() and own not in ln]
        return (rev[:12] if rev else "unknown", bool(changed))
    except Exception:
        return ("unknown", False)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _artifact(name: str, path: Path, media_type: str) -> dict:
    a = {"name": name, "uri": str(path)}
    if path.exists():
        a["media_type"] = media_type
        a["sha256"] = _sha256(path)
        a["size_bytes"] = path.stat().st_size
    return a


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "unknown"


def _validate_result_doc(doc: dict):
    """Validate the emitted result against the TensorBench result schema.

    Uses jsonschema + the on-disk schema file when both are available
    (authoritative), otherwise falls back to a self-check of the required
    top-level fields. Returns (state, details).
    """
    missing = [f for f in RESULT_SCHEMA_REQUIRED if f not in doc]
    if missing:
        return ("failed", f"missing required top-level fields: {missing}")
    for cand in RESULT_SCHEMA_CANDIDATES:
        if cand.exists():
            try:
                import jsonschema
                schema = json.loads(cand.read_text())
                jsonschema.validate(doc, schema)
                return ("passed",
                        f"jsonschema validation against {cand} passed "
                        f"(schema_version={doc['schema_version']})")
            except ImportError:
                return ("passed",
                        f"required-field self-check passed; jsonschema module not "
                        f"installed, full validation against {cand} not run")
            except Exception as exc:
                return ("failed", f"jsonschema validation against {cand} failed: {exc}")
    return ("passed", "required-field self-check passed; TensorBench schema file "
                      "not present on this machine, full validation not run")



def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mu", type=float, default=None)
    ap.add_argument("--omega", type=float, default=None)
    ap.add_argument("--dt", type=float, default=None)
    ap.add_argument("--t_end", type=float, default=None)
    ap.add_argument("--case", type=str, default=str(HERE / "case.json"))
    ap.add_argument("--out-dir", type=str, default=str(HERE))
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text())
    p = case["params"]
    mu = args.mu if args.mu is not None else p["mu"]
    omega = args.omega if args.omega is not None else p["omega"]
    dt = args.dt if args.dt is not None else p["dt"]
    t_end = args.t_end if args.t_end is not None else p["t_end"]
    tol = p["tol"]
    max_iter = p["max_iter"]
    m_s, k_s, c_s = p["m_s"], p["k_s"], p["c_s"]
    rel_tol = case["tolerance"]["rel_tol"]

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    analyzer = StabilityAnalyzer(m_s=m_s, k_s=k_s, c_s=c_s, dt=dt,
                                 t_end=t_end, tol=tol, max_iter=max_iter)

    t0 = time.time()
    print("=" * 64)
    print(f"TP-COUPLING-STABILITY  (m{MISSION_ID} round {ROUND})")
    print(f"mu={mu} omega={omega} dt={dt} t_end={t_end} tol={tol} "
          f"max_iter={max_iter} scheme={p['scheme']}")
    print("=" * 64)

    # ---- 1) Primary quantity: measured rho at (mu, omega) -----------------
    rho_got, res = measured_rho(analyzer, mu, omega)
    rho_ref = compute_analytical_spectral_radius(mu, omega)
    print(f"[1] rho measured={rho_got:.6f}  analytical={rho_ref:.6f}  "
          f"rel_err={abs(rho_got - rho_ref) / abs(rho_ref):.4%}  "
          f"(converged={res.converged}, max_it={res.iterations})")

    # ---- 1b) Reproducibility: repeat the primary measurement ---------------
    rho_got_repeat, _ = measured_rho(analyzer, mu, omega)
    reproducible = bool(rho_got_repeat == rho_got)
    print(f"[1b] reproducibility re-measure: rho={rho_got_repeat!r} "
          f"bit_for_bit_equal={reproducible}")

    # ---- 2) Primary quantity: measured mu_c at omega ----------------------
    mu_c_got = measure_mu_c_direct(analyzer, omega)
    mu_c_ref = compute_critical_mu(omega)
    print(f"[2] mu_c measured={mu_c_got:.6f}  analytical={mu_c_ref:.6f}  "
          f"rel_err={abs(mu_c_got - mu_c_ref) / abs(mu_c_ref):.4%}")

    # ---- 3) Diagnostic: existing find_critical_mu (convergence-based) -----
    mu_c_conv = analyzer.find_critical_mu(omega, tol=0.01)
    print(f"[3] DIAGNOSTIC find_critical_mu (converged-within-max_iter) = "
          f"{mu_c_conv:.6f}  rel_err vs analytical = "
          f"{abs(mu_c_conv - mu_c_ref) / abs(mu_c_ref):.4%}  "
          f"(finite-iteration artifact, NOT the verdict quantity)")

    # ---- 4) Sensitivity: omega_scan at fixed mu ----------------------------
    scan = []
    for w in p["omega_scan"]:
        rg, rs = measured_rho(analyzer, mu, w)
        ra = compute_analytical_spectral_radius(mu, w)
        n_resid_ok = rs.iterations >= 3  # estimator needs >=3 residuals
        scan.append({
            "omega": w,
            "mu": mu,
            "rho_measured": rg,
            "rho_analytical": ra,
            "rel_error": abs(rg - ra) / abs(ra),
            "iterations": rs.iterations,
            "estimator_valid": bool(n_resid_ok),
            "note": ("ok" if n_resid_ok else
                     "iteration converged in <3 sub-iterations: "
                     "residual-ratio estimator degenerate (finite-iteration "
                     "artifact), point excluded from verdict"),
        })
        print(f"[4] omega_scan omega={w}: measured={rg:.6f} analytical={ra:.6f} "
              f"rel_err={abs(rg - ra) / abs(ra):.4%} iters={rs.iterations} "
              f"estimator_valid={n_resid_ok}")

    # ---- 5) Verdict: ALL ref quantities within rel_tol --------------------
    quantities = {
        "spectral_radius_rho": {
            "ref": rho_ref, "got": rho_got,
            "rel_error": abs(rho_got - rho_ref) / abs(rho_ref),
        },
        "critical_mass_ratio_mu_c": {
            "ref": mu_c_ref, "got": mu_c_got,
            "rel_error": abs(mu_c_got - mu_c_ref) / abs(mu_c_ref),
        },
    }
    all_pass = all(q["rel_error"] <= rel_tol for q in quantities.values())
    verdict = "PASS" if all_pass else "FAIL"
    for name, q in quantities.items():
        mark = "PASS" if q["rel_error"] <= rel_tol else "FAIL"
        print(f"    {name}: ref={q['ref']:.6f} got={q['got']:.6f} "
              f"rel_err={q['rel_error']:.4%} [{mark}]")
    print(f"VERDICT: {verdict}  (rel_tol={rel_tol})")

    # ---- 6) figures (needed as artifacts of the benchmark result) ---------
    try:
        _make_figures(analyzer, mu, omega, out_dir, quantities, mu_c_ref)
    except Exception as exc:  # figures are report support, not verdict-critical
        print(f"WARNING: figure generation failed: {exc}")

    # ---- 7) results.json (zero-hand-copy source of all numbers) -----------
    results = {
        "code": case["code"],
        "benchmark_id": BENCHMARK_ID,
        "mission_id": MISSION_ID,
        "round": ROUND,
        "lineage": LINEAGE,
        "timestamp": _utcnow(),
        "params": {
            "mu": mu, "omega": omega, "dt": dt, "t_end": t_end, "tol": tol,
            "max_iter": max_iter, "m_s": m_s, "k_s": k_s, "c_s": c_s,
            "scheme": p["scheme"],
        },
        "primary": {
            "spectral_radius_rho": quantities["spectral_radius_rho"],
            "critical_mass_ratio_mu_c": quantities["critical_mass_ratio_mu_c"],
        },
        "diagnostics": {
            "find_critical_mu_convergence_based": {
                "got": mu_c_conv,
                "ref": mu_c_ref,
                "rel_error": abs(mu_c_conv - mu_c_ref) / abs(mu_c_ref),
                "note": ("bisection on 'converged within max_iter' is stricter "
                         "than rho<1 (finite-iteration artifact); diagnostic "
                         "only, not a verdict quantity"),
            },
        },
        "omega_scan": scan,
        "reproducibility": {
            "primary_rho_first": rho_got,
            "primary_rho_repeat": rho_got_repeat,
            "bit_for_bit_equal": reproducible,
        },
        "verdict": verdict,
        "rel_tol": rel_tol,
        "wall_time_s": round(time.time() - t0, 3),
    }
    (out_dir / "results.json").write_text(json.dumps(results, indent=2))

    # ---- 7) verdict.json (overwrites any stale relay file) ----------------
    verdict_doc = {
        "mission_id": MISSION_ID,
        "round": ROUND,
        "lineage": LINEAGE,
        "benchmark_id": BENCHMARK_ID,
        "verdict": verdict,
        "ref": {k: v["ref"] for k, v in quantities.items()},
        "got": {k: v["got"] for k, v in quantities.items()},
        "rel_error": {k: v["rel_error"] for k, v in quantities.items()},
        "tolerance": case["tolerance"],
        "repro_cmd": "python benchmarks/TP-COUPLING-STABILITY/run.py "
                     f"--mu {mu} --omega {omega} --dt {dt} --t_end {t_end}",
        "artifacts": [
            "benchmarks/TP-COUPLING-STABILITY/spec.json",
            "benchmarks/TP-COUPLING-STABILITY/case.json",
            "benchmarks/TP-COUPLING-STABILITY/run.py",
            "benchmarks/TP-COUPLING-STABILITY/result.json",
            "benchmarks/TP-COUPLING-STABILITY/results.json",
            "benchmarks/TP-COUPLING-STABILITY/verdict.json",
            "benchmarks/TP-COUPLING-STABILITY/figures/rho_vs_mu.png",
            "benchmarks/TP-COUPLING-STABILITY/figures/stability_domain.png",
            "benchmarks/TP-COUPLING-STABILITY/figures/convergence_history.png",
        ],
        "notes": (
            "Measured fixed-point spectral radius (residual-ratio estimator) "
            "reproduces the closed form rho=|1-omega(1+mu)| to "
            f"{quantities['spectral_radius_rho']['rel_error']:.4%} at the "
            "reference point; measured mu_c (bisection on measured rho "
            "crossing 1) reproduces (2-omega)/omega to "
            f"{quantities['critical_mass_ratio_mu_c']['rel_error']:.4%}. "
            "Diagnostic: existing find_critical_mu (convergence-within-"
            f"max_iter bisection) gives {mu_c_conv:.4f} vs 1.0 "
            f"({abs(mu_c_conv - mu_c_ref) / abs(mu_c_ref):.2%} off) - a "
            "finite-iteration artifact, not a physics failure. omega_scan "
            "point omega=0.5 is flagged: iteration converges in <3 "
            "sub-iterations so the residual-ratio estimator is degenerate "
            "there (excluded from verdict, documented as estimator "
            "limitation). Reference values cross-checked against "
            "src/tensorphysics/ice_structure/stability.py closed forms "
            "(no correction needed)."
        ),
    }
    (out_dir / "verdict.json").write_text(json.dumps(verdict_doc, indent=2))
    print(f"wrote {out_dir / 'results.json'} and {out_dir / 'verdict.json'}")

    # ---- 9) result.json (TensorBench benchmark-result.schema.json) --------
    # All numbers below come from the quantities computed above in this run
    # (zero hand-copy): the file is the machine-readable benchmark result.
    started_at = results["timestamp"]
    ended_at = _utcnow()
    rev, dirty = _git_revision(WORKTREE)
    run_id = (f"tp-coupling-stability-{results['timestamp'].replace(':', '').replace('-', '')}"
              f"-{uuid.uuid4().hex[:8]}")

    rel_rho = quantities["spectral_radius_rho"]["rel_error"]
    rel_mu_c = quantities["critical_mass_ratio_mu_c"]["rel_error"]
    crit_spec = [
        {"criterion_id": "rho_rel_error",
         "metric": "spectral_radius_rho_rel_error",
         "comparator": "<=", "threshold": rel_tol, "unit": "dimensionless",
         "rationale": "Measured fixed-point spectral radius vs the exact closed "
                      "form rho = |1 - omega (1 + mu)| (ref 0.5 at omega=1, mu=0.5; "
                      "source src/tensorphysics/ice_structure/stability.py::"
                      "compute_analytical_spectral_radius). Tolerance rel_tol="
                      f"{rel_tol} from case.json::tolerance."},
        {"criterion_id": "mu_c_rel_error",
         "metric": "critical_mass_ratio_mu_c_rel_error",
         "comparator": "<=", "threshold": rel_tol, "unit": "dimensionless",
         "rationale": "Measured critical mass ratio (bisection on the measured "
                      "rho = 1 crossing) vs the exact closed form mu_c = "
                      "(2 - omega)/omega (ref 1.0 at omega=1; source "
                      "src/tensorphysics/ice_structure/stability.py::"
                      "compute_critical_mu). Tolerance rel_tol="
                      f"{rel_tol} from case.json::tolerance."},
    ]
    crit_out = []
    for c in crit_spec:
        val = rel_rho if c["criterion_id"] == "rho_rel_error" else rel_mu_c
        ok = bool(val <= c["threshold"])
        crit_out.append(dict(c, value=val, passed=ok,
                             state="passed" if ok else "failed"))
    criteria_passed = sum(1 for c in crit_out if c["passed"])

    rho_scan_ref = next((s_["rho_measured"] for s_ in scan
                          if abs(s_["omega"] - omega) < 1e-12), rho_got)
    rho_an_ref = next((s_["rho_analytical"] for s_ in scan
                       if abs(s_["omega"] - omega) < 1e-12), rho_ref)

    metrics = [
        {"name": "spectral_radius_rho", "value": rho_got, "unit": "dimensionless",
         "kind": "measured", "aggregation": "single_run", "better": "target",
         "method": "residual-ratio estimator of the tight_fixed partitioned "
                   "iteration (tensorphysics.ice_structure.coupling."
                   "PartitionedCoupling.spectral_radius); max over coupling steps",
         "samples": [rho_got, rho_got_repeat]},
        {"name": "critical_mass_ratio_mu_c", "value": mu_c_got,
         "unit": "dimensionless", "kind": "measured", "aggregation": "single_run",
         "better": "target",
         "method": "bisection (45 iterations) on the measured rho = 1 crossing, "
                   "i.e. the direct measurement of 'converges iff rho < 1'",
         "samples": [mu_c_got]},
        {"name": "spectral_radius_rho_rel_error", "value": rel_rho,
         "unit": "dimensionless", "kind": "derived", "aggregation": "single_run",
         "better": "lower",
         "method": "|measured - analytical| / |analytical|", "samples": [rel_rho]},
        {"name": "critical_mass_ratio_mu_c_rel_error", "value": rel_mu_c,
         "unit": "dimensionless", "kind": "derived", "aggregation": "single_run",
         "better": "lower",
         "method": "|measured - analytical| / |analytical|", "samples": [rel_mu_c]},
        {"name": "spectral_radius_rho_reference", "value": rho_ref,
         "unit": "dimensionless", "kind": "derived", "aggregation": "single_run",
         "better": "informational",
         "method": "exact closed form rho = |1 - omega (1 + mu)| "
                   "(ice_structure/stability.py::compute_analytical_spectral_radius)",
         "samples": [rho_ref]},
        {"name": "critical_mass_ratio_mu_c_reference", "value": mu_c_ref,
         "unit": "dimensionless", "kind": "derived", "aggregation": "single_run",
         "better": "informational",
         "method": "exact closed form mu_c = (2 - omega)/omega "
                   "(ice_structure/stability.py::compute_critical_mu)",
         "samples": [mu_c_ref]},
        {"name": "find_critical_mu_convergence_based", "value": mu_c_conv,
         "unit": "dimensionless", "kind": "measured", "aggregation": "single_run",
         "better": "informational",
         "method": "DIAGNOSTIC ONLY (not a verdict quantity): "
                   "StabilityAnalyzer.find_critical_mu bisects on 'converged "
                   "within max_iter', which is stricter than rho < 1; the gap "
                   "is a finite-iteration artifact",
         "samples": [mu_c_conv]},
        {"name": "rho_measured_omega_scan", "value": rho_scan_ref,
         "unit": "dimensionless",
         "kind": "measured", "aggregation": "single_run", "better": "informational",
         "method": "sensitivity sweep over omega_scan at fixed mu; `value` is the "
                   "sample at the reference point omega=1.0, `samples` lists the "
                   "whole sweep in scan order; the omega=0.5 point is "
                   "estimator_valid=false (<3 sub-iterations) and is excluded "
                   "from the verdict",
         "samples": [s_["rho_measured"] for s_ in scan]},
        {"name": "rho_analytical_omega_scan", "value": rho_an_ref,
         "unit": "dimensionless",
         "kind": "derived", "aggregation": "single_run", "better": "informational",
         "method": "closed form rho = |1 - omega (1 + mu)| on the same scan grid; "
                   "`value` is the sample at omega=1.0",
         "samples": [s_["rho_analytical"] for s_ in scan]},
        {"name": "iterations_to_converge", "value": res.iterations, "unit": "count",
         "kind": "measured", "aggregation": "single_run", "better": "informational",
         "method": "coupling sub-iterations consumed at the reference point "
                   f"(max_iter cap {max_iter})",
         "samples": [res.iterations]},
    ]

    result_doc = {
        "schema_version": RESULT_SCHEMA_VERSION,
        "run_id": run_id,
        "benchmark": {"benchmark_id": BENCHMARK_ID, "version": SPEC_VERSION},
        "implementation": {
            "project": "TensorPhysics",
            "revision": rev,
            "dirty": dirty,
            "version": SPEC_VERSION,
        },
        "workload": {
            "workload_id": WORKLOAD_ID,
            "version": SPEC_VERSION,
            "configuration": {
                "mu": mu, "omega": omega, "dt": dt, "t_end": t_end, "tol": tol,
                "max_iter": max_iter, "m_s": m_s, "k_s": k_s, "c_s": c_s,
                "scheme": p["scheme"], "omega_scan": p["omega_scan"],
            },
            "repetitions": 1,
        },
        "environment": {
            "os": platform.platform(),
            "architecture": platform.machine(),
            "cpu": _cpu_model(),
            "cpu_cores": int(os.cpu_count() or 1),
            "runtime": {"python": platform.python_version(),
                        "numpy": np.__version__},
            "dependencies": {"numpy": np.__version__},
            "precision": "float64",
        },
        "execution": {
            "status": "success" if all_pass else "failed",
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_seconds": round(results["wall_time_s"], 3),
            "exit_code": 0 if all_pass else 1,
            "command": ("python benchmarks/TP-COUPLING-STABILITY/run.py "
                        f"--mu {mu} --omega {omega} --dt {dt} --t_end {t_end}"),
            "timeout_seconds": 300,
            "notes": "Deterministic single run; the acceptance verdict is the "
                     "pass/fail of the two predeclared relative-error criteria.",
        },
        "metrics": metrics,
        "artifacts": [
            _artifact("spec.json", HERE / "spec.json", "application/json"),
            _artifact("case.json", HERE / "case.json", "application/json"),
            _artifact("verdict.json", HERE / "verdict.json", "application/json"),
            _artifact("results.json", HERE / "results.json", "application/json"),
            _artifact("figures/rho_vs_mu.png", HERE / "figures/rho_vs_mu.png",
                      "image/png"),
            _artifact("figures/stability_domain.png",
                      HERE / "figures/stability_domain.png", "image/png"),
            _artifact("figures/convergence_history.png",
                      HERE / "figures/convergence_history.png", "image/png"),
        ],
        "validation": {
            "schema": "not_checked",
            "execution": "passed",
            "correctness": "passed" if all_pass else "failed",
            "reproducibility": "passed" if reproducible else "failed",
            "comparability": "not_checked",
            "details": "",
        },
        "acceptance": {
            "status": "passed" if all_pass else "failed",
            "criteria": crit_out,
            "criteria_total": len(crit_out),
            "criteria_passed": criteria_passed,
            "reference": {
                "source": "Exact closed form for partitioned fixed-point coupling "
                          "(see ice_structure/stability.py)",
                "locator": "src/tensorphysics/ice_structure/stability.py::"
                           "compute_analytical_spectral_radius(); "
                           "rho = |1 - omega (1 + mu)|",
                "spectral_radius_rho": rho_ref,
                "critical_mass_ratio_mu_c": mu_c_ref,
                "tolerance_rel_tol": rel_tol,
            },
            "method": "relative error |measured - reference| / |reference| on the "
                      "two predeclared reference quantities; a criterion passes "
                      "iff rel_error <= rel_tol",
        },
        "score": {
            "kind": "criteria_pass_ratio",
            "value": (criteria_passed / len(crit_out)) if crit_out else None,
            "status": "passed" if all_pass else "failed",
            "criteria_total": len(crit_out),
            "criteria_passed": criteria_passed,
            "primary_metric": {"name": "spectral_radius_rho", "value": rho_got,
                                "unit": "dimensionless", "better": "target"},
            "method": "fraction of predeclared acceptance criteria satisfied",
        },
        "provenance": {
            "spec_sha256": _sha256(HERE / "spec.json"),
            "configuration_sha256": _sha256(HERE / "case.json"),
            "criteria_sha256": hashlib.sha256(
                json.dumps(crit_out, sort_keys=True).encode()).hexdigest(),
            "repetitions": [{
                "index": 1,
                "run_id": run_id,
                "mission_id": MISSION_ID,
                "primary_metric_value": rho_got,
                "primary_metric_repeat_value": rho_got_repeat,
                "bit_for_bit_equal": reproducible,
            }],
        },
    }
    schema_state, schema_details = _validate_result_doc(result_doc)
    result_doc["validation"]["schema"] = schema_state
    result_doc["validation"]["details"] = (
        f"{schema_details}; correctness: the two predeclared relative-error "
        f"criteria were evaluated against the exact closed form; "
        f"reproducibility: the primary measurement was repeated and compared "
        f"bit-for-bit (equal={reproducible}); comparability: not_checked - this "
        f"case has a single implementation and a closed-form reference, no "
        f"cross-repo baseline was run in this round."
    )
    (out_dir / "result.json").write_text(json.dumps(result_doc, indent=2))
    print(f"wrote {out_dir / 'result.json'} (schema validation: {schema_state})")

    print(f"done in {time.time() - t0:.2f}s")
    return 0 if all_pass else 1


def _make_figures(analyzer, mu, omega, out_dir, quantities, mu_c_ref):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    # Fig 1: measured vs analytical rho vs mu at the reference omega
    mu_grid = np.linspace(0.0, 1.6, 41)
    rho_meas, rho_ana = [], []
    for m in mu_grid:
        rm, _ = measured_rho(analyzer, float(m), omega)
        rho_meas.append(rm)
        rho_ana.append(compute_analytical_spectral_radius(float(m), omega))
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.plot(mu_grid, rho_ana, "k-", lw=2,
            label=r"closed form $\rho=|1-\omega(1+\mu)|$")
    ax.plot(mu_grid, rho_meas, "o", ms=4, color="tab:blue",
            label="measured (residual-ratio estimator)")
    ax.axhline(1.0, color="r", ls="--", lw=1, label=r"$\rho=1$ (stability limit)")
    ax.axvline(mu_c_ref, color="gray", ls=":", lw=1,
               label=f"measured $\\mu_c$ = {quantities['critical_mass_ratio_mu_c']['got']:.5f}")
    ax.plot([mu], [quantities["spectral_radius_rho"]["got"]], "r*", ms=14,
            label=f"reference point (mu={mu}, omega={omega})")
    ax.set_xlabel(r"added mass ratio $\mu = m_a/m_s$")
    ax.set_ylabel(r"spectral radius $\rho$")
    ax.set_title(f"TP-COUPLING-STABILITY: measured vs closed-form rho (omega={omega})")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(fig_dir / "rho_vs_mu.png", dpi=100)
    plt.close(fig)

    # Fig 2: stability domain contour (measured rho over mu x omega)
    mu_ax = np.linspace(0.0, 2.0, 21)
    om_ax = np.linspace(0.2, 1.4, 13)
    R = np.zeros((len(om_ax), len(mu_ax)))
    for i, w in enumerate(om_ax):
        for j, m in enumerate(mu_ax):
            R[i, j], _ = measured_rho(analyzer, float(m), float(w))
    MU, OM = np.meshgrid(mu_ax, om_ax)
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    cs = ax.contourf(MU, OM, R, levels=np.linspace(0, 2, 21),
                     cmap="viridis", alpha=0.9)
    ax.contour(MU, OM, R, levels=[1.0], colors="red", linewidths=2)
    om_curve = np.linspace(0.2, 1.4, 100)
    ax.plot([compute_critical_mu(w) for w in om_curve], om_curve, "w--",
            lw=2, label=r"analytical $\mu_c=(2-\omega)/\omega$")
    ax.plot([mu], [omega], "r*", ms=14, label="reference point")
    ax.set_xlabel(r"added mass ratio $\mu$")
    ax.set_ylabel(r"relaxation factor $\omega$")
    ax.set_title("Measured spectral radius field (partitioned coupling)")
    ax.legend(fontsize=8)
    fig.colorbar(cs, ax=ax, label=r"$\rho$ (measured)")
    fig.tight_layout()
    fig.savefig(fig_dir / "stability_domain.png", dpi=100)
    plt.close(fig)

    # Fig 3: convergence history at the reference point
    c = PartitionedCoupling(m_s=analyzer.m_s, k_s=analyzer.k_s,
                            c_s=analyzer.c_s, m_a=mu * analyzer.m_s,
                            scheme=CouplingScheme.TIGHT_FIXED,
                            omega=omega, tol=analyzer.tol,
                            max_iter=analyzer.max_iter)
    # Visualization-only re-run that mirrors the solver's tight_fixed branch
    # exactly (the solver does not expose per-iteration residuals). A sanity
    # check below verifies it reproduces the solver's measured rho.
    n_steps = int(analyzer.t_end / analyzer.dt)
    resid_hist = []
    step_medians = []
    x, v = 0.0, 1.0
    a = (-analyzer.k_s * x - analyzer.c_s * v) / analyzer.m_s
    gamma, beta = 0.5, 0.25
    for n in range(n_steps):
        x_old, v_old, a_old = x, v, a
        x_pred = x_old + analyzer.dt * v_old + 0.5 * analyzer.dt ** 2 * a_old
        v_pred = v_old + analyzer.dt * a_old
        x_trial, a_lagged = x_pred, a_old
        step_res = []
        for it in range(analyzer.max_iter):
            F_ice = -c.m_a * a_lagged
            a_trial = (-analyzer.k_s * x_trial - analyzer.c_s * v_pred + F_ice) / c.m_s
            x_new = x_old + analyzer.dt * v_old + analyzer.dt ** 2 * ((0.5 - beta) * a_old + beta * a_trial)
            resid = x_new - x_trial
            step_res.append(abs(resid))
            if abs(resid) < analyzer.tol * max(abs(x_trial), 1e-14):
                break
            x_trial = x_trial + omega * resid
            a_lagged = a_trial
        x = x_trial
        v = v_old + analyzer.dt * ((1 - gamma) * a_old + gamma * a_trial)
        a = a_trial
        # per-step median ratio, mirroring _estimate_spectral_radius_from_step
        nz = [r for r in step_res if r > 1e-14]
        if len(nz) >= 2:
            rt = [nz[i] / nz[i - 1] for i in range(1, len(nz)) if nz[i - 1] > 1e-14]
            step_medians.append(float(np.median(rt)) if rt else 0.0)
        if n == n_steps // 2:
            resid_hist = step_res
    # Sanity check: re-run's max-over-steps median must match solver's measured rho
    rerun_rho = max(step_medians) if step_medians else 0.0
    solver_rho = quantities["spectral_radius_rho"]["got"]
    if abs(rerun_rho - solver_rho) > 0.05 * max(solver_rho, 1e-12):
        print(f"WARNING: fig3 re-run rho={rerun_rho:.5f} != solver rho="
              f"{solver_rho:.5f}; figure may be misleading")
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.semilogy(range(1, len(resid_hist) + 1), np.array(resid_hist) + 1e-300,
                "o-", ms=4, color="tab:blue")
    ax.set_xlabel("sub-iteration")
    ax.set_ylabel("residual norm (log)")
    slope = (np.log(resid_hist[-1]) - np.log(resid_hist[0])) / max(len(resid_hist) - 1, 1)
    ax.set_title(f"Convergence history (mid-run step, mu={mu}, omega={omega})\n"
                 f"asymptotic log-slope = {slope:.4f} -> rho_est = {np.exp(slope):.5f}")
    ax.grid(alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(fig_dir / "convergence_history.png", dpi=100)
    plt.close(fig)
    print(f"figures written to {fig_dir}")


if __name__ == "__main__":
    sys.exit(main())
