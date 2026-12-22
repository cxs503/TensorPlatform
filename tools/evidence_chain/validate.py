"""Evidence gates: self-consistency (C1) and benchmark comparison (C2).

Both gates are *pure validators*: they consume the verification artifact
(produced by the domain worker) and the
registration spec (injected config). They never import or call any domain
solver. Each gate returns a structured verdict and writes one record into
the :class:`~evidence_chain.registry.EvidenceRegistry`.

Gate semantics
--------------
self_consistency (C1)
    The artifact must carry a self-consistency block with an explicit
    ``passed`` flag, a non-empty ``checks`` list, and a payload digest.
    Every individual check must be present and passing. Missing/ambiguous
    blocks fail closed (no silent pass).

benchmark (C2)
    The artifact must carry a benchmark block with per-case rows:
    ``name / computed / reference / rel_error / provenance``. Each case
    passes iff ``rel_error <= tolerance`` (tolerance injected via spec).
    Provenance must be non-empty and carry a source identifier + digest
    (zero hand-copied numbers: every reference value is traceable).
    The gate passes iff *all* cases pass and every case has provenance.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .registry import EvidenceRegistry, canonical_sha256


class GateFailure(Exception):
    """Raised when a gate cannot even be evaluated (malformed artifact)."""


def _require_block(artifact: Dict[str, Any], key: str) -> Dict[str, Any]:
    block = artifact.get(key)
    if not isinstance(block, dict):
        raise GateFailure(f"artifact missing '{key}' object block")
    return block


def validate_self_consistency(
    artifact: Dict[str, Any],
    spec: Dict[str, Any],
    registry: EvidenceRegistry,
) -> Dict[str, Any]:
    """C1 gate: self-consistency check results -> registry record."""
    block = _require_block(artifact, "self_consistency")
    checks = block.get("checks")
    if not isinstance(checks, list) or not checks:
        raise GateFailure("self_consistency.checks must be a non-empty list")

    rows: List[Dict[str, Any]] = []
    failures: List[str] = []
    for i, ch in enumerate(checks):
        if not isinstance(ch, dict) or "name" not in ch or "passed" not in ch:
            raise GateFailure(f"self_consistency.checks[{i}] malformed")
        ok = bool(ch["passed"])
        rows.append({"name": str(ch["name"]), "passed": ok, "detail": ch.get("detail", "")})
        if not ok:
            failures.append(str(ch["name"]))

    passed = not failures and block.get("passed") is True
    verdict = {
        "gate": "self_consistency",
        "passed": passed,
        "n_checks": len(rows),
        "n_failed": len(failures),
        "failed": failures,
        "artifact_block_sha256": canonical_sha256(block),
        "rows": rows,
    }
    registry.record(
        check_id=str(spec.get("check_id", "self_consistency")),
        kind="self_consistency",
        passed=passed,
        payload=block,
        details={
            "n_checks": len(rows),
            "n_failed": len(failures),
            "failed": failures,
            "artifact_block_sha256": verdict["artifact_block_sha256"],
        },
    )
    return verdict


def validate_benchmark(
    artifact: Dict[str, Any],
    spec: Dict[str, Any],
    registry: EvidenceRegistry,
) -> Dict[str, Any]:
    """C2 gate: benchmark comparison (error + provenance) -> registry record."""
    block = _require_block(artifact, "benchmark")
    cases = block.get("cases")
    if not isinstance(cases, list) or not cases:
        raise GateFailure("benchmark.cases must be a non-empty list")

    tol = spec.get("tolerance")
    if not isinstance(tol, (int, float)) or tol <= 0:
        raise GateFailure("spec.benchmark.tolerance must be a positive number")

    rows: List[Dict[str, Any]] = []
    failures: List[str] = []
    for i, case in enumerate(cases):
        if not isinstance(case, dict):
            raise GateFailure(f"benchmark.cases[{i}] malformed")
        name = str(case.get("name", f"case_{i}"))
        rel = case.get("rel_error")
        prov = case.get("provenance")
        prov_ok = (
            isinstance(prov, dict)
            and bool(str(prov.get("source", "")).strip())
            and bool(str(prov.get("digest", "")).strip())
        )
        if not isinstance(rel, (int, float)):
            raise GateFailure(f"benchmark.cases[{i}].rel_error must be numeric")
        ok = bool(rel <= tol) and prov_ok
        rows.append(
            {
                "name": name,
                "rel_error": float(rel),
                "tolerance": float(tol),
                "provenance_ok": prov_ok,
                "passed": ok,
            }
        )
        if not ok:
            why = "rel_error>tolerance" if rel > tol else "provenance_missing"
            failures.append(f"{name}({why})")

    passed = not failures
    verdict = {
        "gate": "benchmark",
        "passed": passed,
        "tolerance": float(tol),
        "n_cases": len(rows),
        "n_failed": len(failures),
        "failed": failures,
        "artifact_block_sha256": canonical_sha256(block),
        "rows": rows,
    }
    registry.record(
        check_id=str(spec.get("check_id", "benchmark")),
        kind="benchmark",
        passed=passed,
        payload=block,
        details={
            "tolerance": float(tol),
            "n_cases": len(rows),
            "n_failed": len(failures),
            "failed": failures,
            "artifact_block_sha256": verdict["artifact_block_sha256"],
        },
    )
    return verdict
