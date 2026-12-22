"""Generate the TensorPlatform capability registry (platform.* namespace).

The ship capability ledger (``artifacts/capability_ledger/capability_ledger.json``)
is tightly coupled to its 21-capability snapshot and tracks *ship* capabilities.
TensorPlatform's own capability bits (``platform.*``) live in a separate,
self-contained registry so the ship ledger's C1 (ledger ids == snapshot ids) is
never polluted by a platform capability.

This generator derives every number from the on-disk formal-verification
artifacts (zero hand-copying): the capability ``platform.mission_lsm`` is
recorded at level REAL iff the LSM verdict is all-green AND the pytest gate is
green.  Re-running after a regression flips it back to STUB (fail-closed).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LSM_DIR = REPO_ROOT / "tools" / "m34564" / "lsm"
OUT = REPO_ROOT / "artifacts" / "capability_ledger" / "platform_capability_registry.json"


def _pytest_green() -> tuple[bool, int]:
    """Run the LSM formal-verification pytest gate; return (green, passed_count)."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest",
         str(REPO_ROOT / "backend" / "tests" / "test_mission_lsm_formal.py"),
         "-p", "no:cacheprovider"],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )
    m = re.search(r"(\d+) passed", proc.stdout)
    passed = int(m.group(1)) if m else 0
    return proc.returncode == 0, passed


def main() -> None:
    verdict = json.loads((LSM_DIR / "verdict.json").read_text(encoding="utf-8"))
    table = json.loads((LSM_DIR / "table.json").read_text(encoding="utf-8"))
    cov = json.loads((LSM_DIR / "coverage.json").read_text(encoding="utf-8"))
    green, passed = _pytest_green()

    all_pass = bool(verdict.get("all_pass")) and green
    level = "REAL" if all_pass else "STUB"

    registry = {
        "schema_version": 1,
        "namespace": "platform",
        "title": "TensorPlatform capability registry (platform.* capability bits)",
        "purpose": ("Self-contained registry for TensorPlatform (agent-platform) "
                    "capability bits, kept separate from the ship capability "
                    "ledger so its snapshot coupling (C1) is untouched."),
        "level_rank": {"NOT_SUPPORTED": 0, "STUB": 1, "MOCK": 2,
                       "WITHHELD": 3, "REAL": 4},
        "as_of": datetime.now(timezone.utc).isoformat(),
        "capabilities": [
            {
                "id": "platform.mission_lsm",
                "domain": "平台",
                "name": "mission-lifecycle state machine formal verification",
                "claimed_level": level,
                "previous_level": "STUB",
                "level_rule": ("REAL iff tools/m34564/lsm/verdict.json all_pass "
                               "AND backend/tests/test_mission_lsm_formal.py is "
                               "green; otherwise STUB (fail-closed)."),
                "evidence": [
                    {
                        "kind": "artifact",
                        "path": "tools/m34564/lsm/verdict.json",
                        "fact": "all_pass",
                        "value": verdict.get("all_pass"),
                    },
                    {
                        "kind": "artifact",
                        "path": "tools/m34564/lsm/table.json",
                        "fact": "edge_count",
                        "value": table.get("edge_count"),
                    },
                    {
                        "kind": "artifact",
                        "path": "tools/m34564/lsm/coverage.json",
                        "fact": "coverage",
                        "value": cov.get("coverage"),
                    },
                    {
                        "kind": "test_gate",
                        "path": "backend/tests/test_mission_lsm_formal.py",
                        "fact": "pytest_passed",
                        "value": passed,
                        "green": green,
                    },
                ],
                "criteria": {
                    "C1_deadlock_free": verdict["c1_deadlock_free"]["pass"],
                    "C2_illegal_transition_interception":
                        verdict["c2_illegal_transition_interception"]["pass"],
                    "C3_budget_exhaustion_safe_termination":
                        verdict["c3_budget_exhaustion_safe_termination"]["pass"],
                    "C4_table_completeness": cov["pass"],
                    "C5_counterexample_generation":
                        verdict["c5_counterexample_generation"]["pass"],
                    "C6_pytest_green": green,
                },
                "note": ("Formal (BFS model-checking) verification of the "
                         "mission-lifecycle state machine: deadlock-free, "
                         "illegal-transition interception, budget-exhaustion "
                         "safe termination, >=95% code-path coverage, and "
                         "minimal counterexample generation. Zero domain "
                         "semantics (synthetic task IDs / vocabulary only)."),
            }
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(json.dumps({
        "capability": "platform.mission_lsm",
        "level": level,
        "verdict_all_pass": verdict.get("all_pass"),
        "pytest_green": green,
        "pytest_passed": passed,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
