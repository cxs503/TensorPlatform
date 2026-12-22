"""repro_framework CLI.

Subcommands
-----------
fingerprint          write environment_fingerprint.json
run-once             run the deterministic workload once (one artifact)
local-trio           3 independent fresh processes, compare sha256 (A1)
reconcile            field-level ledger vs guide caliber table (A6)
third-party-repro    true third-party reproduction of historical artifacts (A6)
report               aggregate all evidence into reproducibility_report.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from repro_framework import __version__  # noqa: E402
from repro_framework.artifacts import register_artifacts  # noqa: E402
from repro_framework.deterministic import run_once  # noqa: E402
from repro_framework.fingerprint import write_fingerprint  # noqa: E402
from repro_framework.reconcile import reconcile_calibers, third_party_repro  # noqa: E402

EXPERIMENT_ID = "KPI-REPRO-95-m34463"


def _dump(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"wrote {path}")


def _run_fresh_process(out_path: Path, seed: int) -> Dict[str, Any]:
    """Run the workload in a fresh interpreter (independent process)."""
    proc = subprocess.run(
        [
            sys.executable, "-m", "repro_framework", "run-once",
            "--seed", str(seed), "--out", str(out_path),
        ],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[2]),
    )
    if proc.returncode != 0:
        raise RuntimeError(f"fresh process failed: {proc.stderr[-500:]}")
    with open(out_path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def cmd_local_trio(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts: List[Dict[str, Any]] = []
    for i in range(3):
        p = out_dir / f"local_run_{i + 1}.json"
        artifacts.append(_run_fresh_process(p, seed=args.seed))

    digests = [a["sha256"] for a in artifacts]
    all_match = len(set(digests)) == 1
    report = {
        "schema": "repro_framework.local_trio/v1",
        "acceptance": "A1",
        "n_runs": 3,
        "sha256": digests,
        "all_bit_identical": all_match,
        "mismatch_count": 0 if all_match else len(set(digests)) - 1,
        "artifacts": [str(Path(f"local_run_{i+1}.json")) for i in range(3)],
        "seed": args.seed,
    }
    _dump(out_dir / "local_trio_report.json", report)
    print(json.dumps({"all_bit_identical": all_match, "sha256": digests[0]}))
    return 0 if all_match else 1


def cmd_report(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    report: Dict[str, Any] = {
        "schema": "repro_framework.reproducibility_report/v1",
        "experiment_id": EXPERIMENT_ID,
        "framework_version": __version__,
        "acceptance": {},
    }

    # A1 — local trio
    trio_path = out_dir / "local_trio_report.json"
    if trio_path.exists():
        trio = json.loads(trio_path.read_text())
        report["acceptance"]["A1_local_trio"] = {
            "all_bit_identical": trio["all_bit_identical"],
            "mismatch_count": trio["mismatch_count"],
            "sha256": trio["sha256"],
        }

    # A2 — cross-machine (cluster) runs
    cluster_dir = out_dir / "cluster"
    cluster_runs: List[Dict[str, Any]] = []
    if cluster_dir.is_dir():
        for p in sorted(cluster_dir.glob("*.json")):
            if p.name.endswith("_fingerprint.json"):
                continue
            try:
                cluster_runs.append(json.loads(p.read_text()))
            except json.JSONDecodeError:
                continue
    if cluster_runs:
        local_art = None
        local_run1 = out_dir / "local_run_1.json"
        if local_run1.exists():
            local_art = json.loads(local_run1.read_text())
        local_digest = local_art.get("sha256") if local_art else None
        a2_items = []
        for cr in cluster_runs:
            match_sha = local_digest is not None and cr.get("sha256") == local_digest
            a2_items.append({
                "node": cr.get("meta", {}).get("node", "unknown"),
                "sha256": cr.get("sha256"),
                "sha256_match": match_sha,
                "allclose_rtol_1e-12": _allclose(local_art, cr),
            })
        report["acceptance"]["A2_cross_machine"] = {
            "n_cluster_runs": len(cluster_runs),
            "items": a2_items,
            "mismatch_count": sum(
                1 for it in a2_items
                if not (it["sha256_match"] or it["allclose_rtol_1e-12"])
            ),
        }

    # A4 — fingerprint
    fp_path = out_dir / "environment_fingerprint.json"
    if fp_path.exists():
        fp = json.loads(fp_path.read_text())
        required = ["python_version", "numpy_version", "cpu_arch", "compile_flags"]
        missing = [k for k in required if k not in fp or fp[k] in (None, "", {})]
        report["acceptance"]["A4_fingerprint"] = {
            "required_fields": required,
            "missing_fields": missing,
            "missing_count": len(missing),
        }

    # A5 — artifact ledger
    ledger_path = out_dir / "artifact_ledger.json"
    if ledger_path.exists():
        ledger = json.loads(ledger_path.read_text())
        missing_sha = [r for r in ledger if not r.get("sha256")]
        report["acceptance"]["A5_artifact_ledger"] = {
            "n_records": len(ledger),
            "missing_sha256": len(missing_sha),
            "missing_rate": (len(missing_sha) / len(ledger)) if ledger else 0.0,
        }

    # A6 — caliber reconciliation + third-party repro
    rec_path = out_dir / "caliber_reconciliation.json"
    if rec_path.exists():
        rec = json.loads(rec_path.read_text())
        report["acceptance"]["A6_caliber_reconciliation"] = {
            "n_fields": len(rec.get("field_table", [])),
            "root_cause": rec.get("root_cause", "")[:200],
        }
    tpr_path = out_dir / "third_party_repro.json"
    if tpr_path.exists():
        tpr = json.loads(tpr_path.read_text())
        report["acceptance"]["A6_third_party_repro"] = {
            "n_samples": tpr.get("n_samples"),
            "success": tpr.get("success"),
            "success_rate": tpr.get("success_rate"),
            "target": tpr.get("target"),
            "counts": tpr.get("counts"),
        }

    _dump(out_dir / "reproducibility_report.json", report)
    print(json.dumps(report["acceptance"], indent=2))
    return 0


def _allclose(local_artifact: Dict[str, Any] | None, cluster_artifact: Dict[str, Any]) -> bool:
    """numpy.allclose(rtol=1e-12) over all numeric leaves of ``result``."""
    if local_artifact is None:
        return False
    import numpy as np

    def leaves(d: Dict[str, Any], prefix: str = "") -> Dict[str, float]:
        out: Dict[str, float] = {}
        for k, v in d.items():
            if isinstance(v, dict):
                out.update(leaves(v, f"{prefix}{k}."))
            elif isinstance(v, list):
                for i, x in enumerate(v):
                    if isinstance(x, (int, float)) and not isinstance(x, bool):
                        out[f"{prefix}{k}[{i}]"] = float(x)
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                out[f"{prefix}{k}"] = float(v)
        return out

    a = leaves(local_artifact["result"])
    b = leaves(cluster_artifact.get("result", {}))
    if set(a) != set(b):
        return False
    for k in a:
        if not np.allclose(a[k], b[k], rtol=1e-12, atol=0.0):
            return False
    return True


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="repro_framework")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("fingerprint")
    p.add_argument("--out", default="runs/m34463/environment_fingerprint.json")

    p = sub.add_parser("run-once")
    p.add_argument("--seed", type=int, default=20261222)
    p.add_argument("--out", default=None)
    p.add_argument("--no-processes", action="store_true")

    p = sub.add_parser("local-trio")
    p.add_argument("--seed", type=int, default=20261222)
    p.add_argument("--out-dir", default="runs/m34463")

    p = sub.add_parser("reconcile")
    p.add_argument("--out", default="runs/m34463/caliber_reconciliation.json")
    p.add_argument("--dsn", default=None)

    p = sub.add_parser("third-party-repro")
    p.add_argument("--n", type=int, default=24)
    p.add_argument("--out", default="runs/m34463/third_party_repro.json")
    p.add_argument("--dsn", default=None)
    p.add_argument("--timeout", type=int, default=120)

    p = sub.add_parser("report")
    p.add_argument("--out-dir", default="runs/m34463")

    args = ap.parse_args(argv)

    if args.cmd == "fingerprint":
        fp = write_fingerprint(args.out)
        print(json.dumps({k: fp[k] for k in
                          ("python_version", "numpy_version", "cpu_arch")}))
        return 0
    if args.cmd == "run-once":
        art = run_once(seed=args.seed, use_processes=not args.no_processes,
                       out_path=args.out)
        print(art["sha256"])
        return 0
    if args.cmd == "local-trio":
        return cmd_local_trio(args)
    if args.cmd == "reconcile":
        rec = reconcile_calibers(dsn=args.dsn)
        _dump(Path(args.out), rec)
        return 0
    if args.cmd == "third-party-repro":
        tpr = third_party_repro(dsn=args.dsn, n_samples=args.n,
                                timeout=args.timeout)
        _dump(Path(args.out), tpr)
        print(json.dumps({"n": tpr["n_samples"], "success": tpr["success"],
                          "rate": tpr["success_rate"]}))
        return 0
    if args.cmd == "report":
        return cmd_report(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
