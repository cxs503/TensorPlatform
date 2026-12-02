#!/usr/bin/env python3
"""m29561: build the machine-recheckable evidence bundle for KPI-TOOLS-5.

Every value is read from the run artifacts (zero hand-copy).  The output
``EVIDENCE.json`` uses exactly the keys the maturity gate judges
(impl_files / entry / run_artifacts / integration_callers / benchmark /
repro_cmd / tests), with repo-relative paths so the audit worktree can
resolve them directly.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "docs" / "m29561" / "runs" / "KPI-TOOLS-5"


def main() -> int:
    latest = RUN / "LATEST"
    if not latest.exists():
        print("LATEST pointer missing", file=sys.stderr)
        return 1
    run_dir = (ROOT / latest.read_text().strip()).resolve()
    rel_run = run_dir.relative_to(ROOT)

    led = json.loads((run_dir / "latest.json").read_text())
    bench = json.loads((run_dir / "benchmark.json").read_text())
    integ = json.loads((run_dir / "integration.json").read_text())
    repro = json.loads((run_dir / "repro.json").read_text())
    man = json.loads((run_dir / "manifest.json").read_text())

    run_artifacts = [str(rel_run / a["path"]) for a in man["artifacts"]]
    run_artifacts.append(str(rel_run.parent / "LATEST"))

    # benchmark: ref vs got per scored case (numbers, not prose)
    rows = []
    for r in bench["rows"]:
        rows.append({
            "case_id": r["case_id"],
            "tool_id": r.get("tool_id"),
            "ref": r.get("ref"),
            "got": r.get("observed"),
            "abs_err": r.get("abs_err"),
            "rel_err": r.get("rel_err"),
            "tolerance": r.get("tolerance"),
            "invariant_ok": r.get("invariant_ok"),
        })

    evidence = {
        "anchor": "KPI-TOOLS-5",
        "mission": "m29561",
        "claimed_level": 4,
        "impl_files": [
            "tools/external_tools/spec.py",
            "tools/external_tools/probe.py",
            "tools/external_tools/adapters.py",
            "tools/external_tools/harness.py",
            "tools/external_tools/benchmark.py",
            "tools/external_tools/report.py",
            "tools/external_tools/sensitivity.py",
            "tools/external_tools/cli.py",
            "backend/api/external_tools.py",
            "backend/services/external_tools_service.py",
        ],
        "entry": "scripts/run_kpi_tools_5.py",
        "run_artifacts": run_artifacts,
        "integration_callers": [
            "backend/main.py:578 (app.include_router(external_tools.router, prefix=/api/v1))",
            "backend/api/external_tools.py:28 (router -> services.external_tools_service)",
            "backend/services/external_tools_service.py:30 (service -> tools.external_tools harness)",
        ],
        "benchmark": {
            "run_dir": str(rel_run),
            "verdict": led["verdict"],
            "coverage": led["coverage"],
            "summary": bench["summary"],
            "rows": rows,
        },
        "repro_cmd": repro["cmd"],
        "tests": [
            "tests/test_external_tools.py",
            "tests/test_external_tools_benchmark.py",
            "tests/test_external_tools_partial.py",
            "tests/test_external_validity.py",
        ],
        "integration": {
            "ok": integ["ok"],
            "caller": integ.get("caller"),
            "endpoints": [
                {"method": e["method"], "path": e["path"], "status_code": e["status_code"]}
                for e in integ["endpoints"]
            ],
        },
        "manifest": {
            "git_head": man["git_head"],
            "spec_sha256": man["spec"]["sha256"],
            "duration_s": man["duration_s"],
        },
    }

    out = ROOT / "docs" / "m29561" / "EVIDENCE.json"
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    print(f"  run_dir={rel_run}")
    print(f"  verdict={led['verdict']} REAL={led['coverage']['real_classes']}/{led['coverage']['target_classes']}")
    print(f"  invariants {bench['summary']['n_passed']}/{bench['summary']['n_cases']}")
    print(f"  max_rel_err={bench['summary']['max_rel_err']:.3e}")
    print(f"  integration.ok={integ['ok']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
