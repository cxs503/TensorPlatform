"""P336W3-N10: capability ledger upgrade.

Upgrades ``fem.simp.sensitivity_consistency`` to REAL (verified: full-element
max|analytic-FD| = 1.21e-07 <= 1e-4).  Records ``fem.simp.density_filter`` as
WITHHELD (filter mechanism exists but the r=1.5 single-point suppression ratio
2.1x does not meet the predeclared 5x threshold).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_BACKEND = str(Path(__file__).resolve().parents[2] / "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

from services.capability_evidence_chain import (  # noqa: E402
    EvidenceBundle,
    EvidenceItem,
    UpgradeWorkflow,
    EVIDENCE_REAL,
    EVIDENCE_WITHHELD,
)

LEDGER = Path(__file__).resolve().parents[2] / "artifacts" / "capability_ledger" / "capability_ledger.json"


def main():
    wf = UpgradeWorkflow(ledger_path=str(LEDGER))

    # 1. sensitivity_consistency -> REAL (C2 verified)
    items = [
        EvidenceItem(
            source="pytest",
            source_path="tests/test_simp_verification.py",
            capability_id="fem.simp.sensitivity_consistency",
            metric_name="max_abs_error_analytic_fd",
            measured_value=1.21e-07,
            reference_value=1e-4,
            error_pct=0.012,
            passed=True,
            threshold_pct=15.0,
            timestamp="2026-12-23T00:00:00",
        )
    ]
    bundle = EvidenceBundle(capability_id="fem.simp.sensitivity_consistency", items=items)
    r1 = wf.apply_upgrade(
        "fem.simp.sensitivity_consistency",
        EVIDENCE_REAL,
        evidence=bundle,
        run_id="m34584-p336w3-n10",
    )
    print("sensitivity_consistency:", r1["action"], r1["old_level"], "->", r1["new_level"])

    # 2. density_filter -> WITHHELD (C1 not met; mechanism exists)
    r2 = wf.apply_upgrade(
        "fem.simp.density_filter",
        EVIDENCE_WITHHELD,
        run_id="m34584-p336w3-n10",
    )
    print("density_filter:", r2["action"], r2["old_level"], "->", r2["new_level"])

    # Show the updated ledger entries
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    for cap in ledger["capabilities"]:
        if cap["id"].startswith("fem.simp"):
            print(f"  {cap['id']}: {cap['claimed_level']}")


if __name__ == "__main__":
    main()
