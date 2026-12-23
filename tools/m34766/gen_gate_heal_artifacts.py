"""Generate the P219-N06 self-healing artifacts (zero domain semantics).

Produces, under ``artifacts/consistency_gate_heal/``:

* ``registry.json``    -- the sha256-anchored arm contracts for the case
* ``diagnosis.json``   -- the classified gap list for a withheld gate report
* ``drafts.json``      -- the hash-stable mission drafts for each real gap
* ``unlock_log.jsonl`` -- the withheld -> pass transition audit event

Every name is synthetic (``solver_alpha`` / ``q_scalar_1`` / ``input_sha256``);
the driver is the single place that wires the registry, the diagnoser, the
draft generator and the unlock trigger into one reproducible run.  Re-running it
reproduces byte-identical digests (the G3 idempotency property, exercised here
for real, not just in the test suite).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.consistency_gate_heal import (  # noqa: E402
    ArmsRegistry, DraftWriter, default_registry, diagnose, generate_drafts,
    make_report, re_adjudicate, summarize,
)

OUT = REPO_ROOT / "artifacts" / "consistency_gate_heal"
CASE_ID = "case-synth-001"
FAMILIES = ("solver_alpha", "solver_beta")
QUANTITIES = ("q_scalar_1", "q_scalar_2")
PROV = ("input_sha256", "git_commit")


def _gate_config() -> dict:
    return {
        "schema_version": "1.0.0",
        "case_id": CASE_ID,
        "title": "synthetic cross-solver consistency case",
        "quantities": [{"name": q} for q in QUANTITIES],
        "verdict": {"consistent": 0.05, "acceptable": 0.15},
        "arms": {"required": list(FAMILIES), "minimum": 2},
    }


def _arm(fam: str, qty: str, value: float) -> dict:
    return {
        "arm_id": f"arm_{fam}_{qty}",
        "solver_family": fam,
        "case_id": CASE_ID,
        "quantities": {qty: value},
        "provenance": {f: f"v_{fam}_{qty}_{f}" for f in PROV},
        "declarations": [f"tolerance declared for {qty}"],
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = _gate_config()

    # 1) registry -----------------------------------------------------------
    registry = ArmsRegistry(default_registry(families=FAMILIES, quantities=QUANTITIES,
                                              prov=PROV))
    (OUT / "registry.json").write_text(
        json.dumps(registry.to_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")

    # 2) diagnosis of a withheld report (solver_beta absent) ----------------
    withheld_report = {
        "case_id": CASE_ID,
        "verdict": "withheld",
        "arms": [_arm("solver_alpha", q, 1.0) for q in QUANTITIES],
    }
    gaps = diagnose(withheld_report, registry)
    diagnosis = {
        "case_id": CASE_ID,
        "gate_verdict": withheld_report["verdict"],
        "registry_sha256": registry.sha256,
        "summary": summarize(gaps),
        "gaps": [g.to_dict() for g in gaps],
    }
    (OUT / "diagnosis.json").write_text(
        json.dumps(diagnosis, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")

    # 3) drafts for the real gaps ------------------------------------------
    drafts = generate_drafts(gaps, CASE_ID, track="proposal")
    (OUT / "drafts.json").write_text(
        json.dumps({"case_id": CASE_ID, "n_drafts": len(drafts), "drafts": drafts},
                   indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    writer = DraftWriter(OUT / "drafts")
    writer.write_all(drafts)

    # 4) unlock: the missing family's arms land -> re-adjudicate ------------
    arms_before = withheld_report["arms"]
    arms_after = arms_before + [_arm("solver_beta", q, 1.0) for q in QUANTITIES]
    event = re_adjudicate(cfg, arms_before, arms_after, registry,
                          log_path=OUT / "unlock_log.jsonl")
    (OUT / "unlock_summary.json").write_text(
        json.dumps(event, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")

    print(json.dumps({
        "registry_sha256": registry.sha256,
        "n_gaps": diagnosis["summary"]["n_gaps"],
        "n_drafts": len(drafts),
        "unlocked": event["unlocked"],
        "before": event["before_verdict"],
        "after": event["after_verdict"],
    }, indent=2))


if __name__ == "__main__":
    main()
