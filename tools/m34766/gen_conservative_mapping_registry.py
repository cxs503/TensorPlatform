"""Generate the ``platform.conservative_mapping`` capability bit (criterion C7).

The cross-solver conservative mapping (``tools.field_mapper`` +
``tools.cross_library_mapping``) was matured by an earlier node; this generator
is the *evidence chain* that records it at level REAL -- and only then.  It
derives the level from two independent, machine-checkable gates (zero
hand-copying):

1. the conservative-mapping pytest suite (identity / first-order / conservation
   / cross-scale), and
2. the verified benchmark verdict (``benchmarks/verified/cross_library_mapping``).

Both must be green for the bit to be REAL; a regression in either flips it back
to STUB (fail-closed).  The bit lives in the platform registry
(``artifacts/capability_ledger/platform_capability_registry.json``), separate
from the ship capability ledger so the ship ledger's id-invariant is never
polluted by a platform capability.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

OUT = REPO_ROOT / "artifacts" / "capability_ledger" / "platform_capability_registry.json"
BENCH_VERDICT = REPO_ROOT / "benchmarks" / "verified" / "cross_library_mapping" / "verdict.json"
TEST_FILES = [
    REPO_ROOT / "tests" / "test_cross_library_mapping.py",
    REPO_ROOT / "tests" / "test_solver_adapter" / "test_conservation_mapping.py",
]


def _pytest_green() -> tuple[bool, int]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *[str(t) for t in TEST_FILES],
         "-p", "no:cacheprovider", "-q"],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )
    m = re.search(r"(\d+) passed", proc.stdout)
    passed = int(m.group(1)) if m else 0
    return proc.returncode == 0, passed


def _benchmark_green() -> tuple[bool, dict]:
    if not BENCH_VERDICT.is_file():
        return False, {}
    verdict = json.loads(BENCH_VERDICT.read_text(encoding="utf-8"))
    return bool(verdict.get("all_passed")), verdict


def main() -> None:
    green, passed = _pytest_green()
    bench_green, bench = _benchmark_green()
    all_pass = green and bench_green
    level = "REAL" if all_pass else "STUB"

    registry = {
        "schema": "platform_capability_registry.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "capabilities": {
            "platform.conservative_mapping": {
                "level": level,
                "description": ("Conservative (GCL-style) field mapping between "
                                "non-matching grids: overlap-volume redistribution "
                                "that preserves the declared conserved total to "
                                "round-off, first-order on linear fields, identity "
                                "on a coincident mesh."),
                "evidence": {
                    "pytest_gate": {"green": green, "passed": passed,
                                    "files": [str(t.relative_to(REPO_ROOT)) for t in TEST_FILES]},
                    "benchmark": {"all_passed": bench_green,
                                  "case_id": bench.get("case_id"),
                                  "criteria": bench.get("criteria")},
                },
                "validated_by": "this generator + the conservative-mapping pytest suite",
            }
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(registry, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(json.dumps({"level": level, "pytest_green": green, "passed": passed,
                      "benchmark_green": bench_green}, indent=2))


if __name__ == "__main__":
    main()
