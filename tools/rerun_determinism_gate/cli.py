"""CLI for the rerun determinism gate.

``run`` executes the synthetic suite (or any config) through the gate and writes
two artefacts into ``--out``:

* ``gate_results.json``  -- per-test verdicts + the AC1/AC2/AC3 summary
  (the single source of truth the report injects numbers from, zero hand-copy);
* ``quarantine.json``    -- the durable quarantine registry snapshot.

Zero domain semantics: everything arrives through the JSON config.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict

from .core import (
    DEFAULT_K,
    DEFAULT_THRESHOLD,
    QuarantineRegistry,
    build_gate_chain,
    run_gate,
    validate_gate_chain,
)
from .synth import make_synthetic_test


def _runner_source_sha256(spec: Dict[str, Any]) -> str:
    """Content-address the *spec* of a synthetic test (its definition)."""
    return hashlib.sha256(
        json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def run_suite(config_path: str, out_dir: str, mission_id: int = 0) -> Dict[str, Any]:
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    meta = cfg.get("meta", {})
    k = int(meta.get("k", DEFAULT_K))
    threshold = float(meta.get("threshold", DEFAULT_THRESHOLD))
    mode = meta.get("mode", "exact")
    prior_level = meta.get("prior_level")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    quarantine = QuarantineRegistry(path=out / "quarantine.json")

    verdicts = []
    chains = []
    for spec in cfg["tests"]:
        test_id = spec["test_id"]
        runner = make_synthetic_test(spec)
        v = run_gate(
            runner, test_id=test_id, k=k, threshold=threshold, mode=mode,
            prior_level=prior_level, quarantine=quarantine,
        )
        verdicts.append(v.to_dict())
        chain = build_gate_chain(
            v, mission_id=mission_id, runner_source_sha256=_runner_source_sha256(spec)
        )
        chains.append(chain)

    # ---- AC summary (machine-computable, no hand-written numbers) ----------
    det = [v for v in verdicts if v["deterministic"]]
    flk = [v for v in verdicts if not v["deterministic"]]
    det_ids = {v["test_id"] for v in det}
    flk_ids = {v["test_id"] for v in flk}
    quar_ids = set(quarantine.entries().keys())

    # AC1: every deterministic test has consistency > threshold; every flaky
    #      test has consistency <= threshold.
    ac1_det_ok = all(v["consistency"] > threshold for v in det)
    ac1_flk_ok = all(v["consistency"] <= threshold for v in flk)
    ac1 = bool(ac1_det_ok and ac1_flk_ok)

    # AC2: quarantine set == flaky set (precision + recall = 100%).
    ac2 = bool(quar_ids == flk_ids)

    # AC3: every flaky test downgraded to UNSTABLE_LEVEL; no deterministic test
    #      downgraded.
    from .core import UNSTABLE_LEVEL
    ac3_flk_ok = all(
        v["decided_level"] == UNSTABLE_LEVEL and v["downgraded"] for v in flk
    )
    ac3_det_ok = all(
        (not v["downgraded"]) and v["decided_level"] == prior_level for v in det
    )
    ac3 = bool(ac3_flk_ok and ac3_det_ok)

    # chain integrity (tamper detection) must hold for every chain
    chain_valid = all(validate_gate_chain(c)["valid"] for c in chains)

    summary = {
        "suite": meta.get("suite"),
        "k": k,
        "threshold": threshold,
        "mode": mode,
        "prior_level": prior_level,
        "n_tests": len(verdicts),
        "n_deterministic": len(det),
        "n_flaky": len(flk),
        "deterministic_ids": sorted(det_ids),
        "flaky_ids": sorted(flk_ids),
        "quarantined_ids": sorted(quar_ids),
        "ac1_consistency": {
            "pass": ac1,
            "deterministic_min_consistency": min((v["consistency"] for v in det), default=None),
            "flaky_max_consistency": max((v["consistency"] for v in flk), default=None),
            "threshold": threshold,
        },
        "ac2_quarantine": {
            "pass": ac2,
            "quarantined": sorted(quar_ids),
            "expected_flaky": sorted(flk_ids),
            "false_positives": sorted(quar_ids - flk_ids),
            "false_negatives": sorted(flk_ids - quar_ids),
        },
        "ac3_downgrade": {
            "pass": ac3,
            "flaky_downgraded": sorted(v["test_id"] for v in flk if v["downgraded"]),
            "deterministic_downgraded": sorted(v["test_id"] for v in det if v["downgraded"]),
            "unstable_level": UNSTABLE_LEVEL,
        },
        "chain_integrity": {"pass": chain_valid},
        "all_pass": bool(ac1 and ac2 and ac3 and chain_valid),
    }

    results = {"meta": meta, "summary": summary, "verdicts": verdicts, "chains": chains}
    (out / "gate_results.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    quarantine.save()
    return results


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rerun_determinism_gate")
    sub = p.add_subparsers(dest="cmd", required=True)
    run_p = sub.add_parser("run", help="run the gate over a synthetic suite")
    run_p.add_argument("--config", required=True)
    run_p.add_argument("--out", required=True)
    run_p.add_argument("--mission-id", type=int, default=0)
    args = p.parse_args(argv)

    if args.cmd == "run":
        res = run_suite(args.config, args.out, mission_id=args.mission_id)
        s = res["summary"]
        print(json.dumps(s, indent=2, sort_keys=True))
        return 0 if s["all_pass"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
