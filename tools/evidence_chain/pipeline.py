"""Pipeline orchestrator: evidence artifact -> gates -> registration -> check.

Flow (all gates fail closed):

    1. C1 self-consistency gate  -> registry record (timestamp+sha256+pass/fail)
    2. C2 benchmark gate         -> registry record (error+provenance+pass/fail)
    3. C3 registration          -> ledger+snapshot+corpus (only if 1&2 pass)
    4. C4 reconciler re-run     -> violations must be 0

C5 (negative control) is exercised by feeding an artifact whose benchmark
exceeds tolerance: the pipeline must *refuse* registration (no new ledger
entry) and report the rejection. C6 (idempotency) holds because every
timestamp is injected (``clock``) and all serialization is canonical
(sorted keys); two runs over the same inputs yield byte-identical outputs.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from . import ledger as _ledger
from .registry import EvidenceRegistry
from .validate import GateFailure, validate_benchmark, validate_self_consistency


class RegistrationRejected(Exception):
    """Raised when a gate fails and registration must be refused (C5)."""


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_pipeline(
    spec: Dict[str, Any],
    artifact: Dict[str, Any],
    clock: str,
    out_dir: Path,
    register: bool = True,
    ledger_path: Optional[Path] = None,
    snapshot_path: Optional[Path] = None,
    corpus_path: Optional[Path] = None,
    resolved_path: Optional[Path] = None,
    table_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run the full evidence chain. Returns a machine-readable verdict.

    ``register=False`` runs the gates only (dry-run / negative control).
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    registry = EvidenceRegistry(clock=clock)

    sc_spec = spec.get("self_consistency", {})
    bm_spec = spec.get("benchmark", {})

    sc_verdict = validate_self_consistency(artifact, sc_spec, registry)
    bm_verdict = validate_benchmark(artifact, bm_spec, registry)

    gates_passed = sc_verdict["passed"] and bm_verdict["passed"]

    result: Dict[str, Any] = {
        "schema_version": "1.0",
        "capability": spec.get("capability", {}),
        "clock": clock,
        "gates": {
            "self_consistency": sc_verdict,
            "benchmark": bm_verdict,
        },
        "gates_passed": gates_passed,
        "registered": False,
        "rejection_reason": None,
        "registry_sha256": None,
        "ledger_violations": None,
    }

    if not gates_passed:
        reasons = []
        if not sc_verdict["passed"]:
            reasons.append("self_consistency_failed:" + ",".join(sc_verdict["failed"]))
        if not bm_verdict["passed"]:
            reasons.append("benchmark_failed:" + ",".join(bm_verdict["failed"]))
        result["rejection_reason"] = "; ".join(reasons)
        reg_path = out_dir / "evidence_registry.json"
        result["registry_sha256"] = registry.dump(reg_path)
        _dump_verdict(out_dir / "verdict.json", result)
        raise RegistrationRejected(result["rejection_reason"])

    reg_path = out_dir / "evidence_registry.json"
    result["registry_sha256"] = registry.dump(reg_path)

    if register:
        cap = spec["capability"]
        report = _build_report(artifact, spec)
        report_id = str(spec.get("report_id", "0"))
        entry = _ledger.register_capability(
            cap_spec=cap,
            report=report,
            report_id=report_id,
            ledger_path=ledger_path or _ledger.DEFAULT_LEDGER,
            snapshot_path=snapshot_path or _ledger.DEFAULT_SNAPSHOT,
            corpus_path=corpus_path or _ledger.DEFAULT_CORPUS,
        )
        result["registered"] = True
        result["capability_entry"] = entry

        recon = _ledger.run_reconciler(
            ledger_path=ledger_path or _ledger.DEFAULT_LEDGER,
            snapshot_path=snapshot_path or _ledger.DEFAULT_SNAPSHOT,
            corpus_path=corpus_path or _ledger.DEFAULT_CORPUS,
            resolved_path=resolved_path or _ledger.DEFAULT_RESOLVED,
            table_path=table_path or _ledger.DEFAULT_TABLE,
            write=True,
        )
        result["ledger_violations"] = len(recon.get("violations", []))
        result["ledger_violation_list"] = recon.get("violations", [])
        if result["ledger_violations"] != 0:
            result["registered"] = False
            result["rejection_reason"] = "ledger_check_violations_nonzero"

    _dump_verdict(out_dir / "verdict.json", result)
    return result


def _build_report(artifact: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
    """Derive the corpus report entry from the artifact (zero hand-copy)."""
    md = artifact.get("report_markdown")
    if not isinstance(md, str) or not md.strip():
        raise GateFailure("artifact.report_markdown missing/empty")
    meta = artifact.get("report_meta", {})
    if not meta.get("title") or not meta.get("created_at"):
        raise GateFailure("artifact.report_meta must carry title + created_at")
    return _ledger.build_report_entry(
        report_markdown=md,
        title=str(meta["title"]),
        created_at=str(meta["created_at"]),
        mission_id=meta.get("mission_id"),
    )


def _dump_verdict(path: Path, obj: Dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
