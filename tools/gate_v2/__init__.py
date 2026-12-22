"""Gate v2 engine: non-scalar criteria support (domain-neutral).

Three non-scalar criterion families:
  (a) pointwise_band: ref/meas curves + per-point tolerance + pass_ratio threshold
  (b) spectral_envelope: spectrum within [lower(ω), upper(ω)] envelope
  (c) field_fingerprint: multi-order moments + grid hash comparison

v1→v2 compatibility: v1 scalar criteria map losslessly via select=absmax.
"""
from __future__ import annotations

import hashlib
import re
import json
import math
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Verdicts & reasons
# ---------------------------------------------------------------------------

class GateVerdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WITHHELD = "WITHHELD"

REASON_DOC_MISSING = "evidence_doc_missing"
REASON_DOC_UNREADABLE = "evidence_doc_unreadable"
REASON_POINTER_MISSING = "pointer_missing"
REASON_NOT_NUMERIC = "value_not_numeric"
REASON_INTEGRITY = "evidence_integrity_mismatch"
REASON_BAD_TYPE = "criterion_type_unsupported"
REASON_OPERATOR_MISMATCH = "operator_mismatch"
REASON_THRESHOLD_MISMATCH = "threshold_mismatch"
REASON_PASS_RATIO_LOW = "pass_ratio_below_threshold"
REASON_LINF_HIGH = "Linf_above_threshold"
REASON_PEAK_FREQ_ERR = "peak_freq_error_exceeded"
REASON_PEAMP_AMP_ERR = "peak_amp_error_exceeded"
REASON_SPECTRAL_MOMENT_RATIO = "spectral_moment_ratio_exceeded"
REASON_MOMENT_MISMATCH = "moment_mismatch"
REASON_HASH_MISMATCH = "grid_hash_mismatch"
REASON_NO_CHECKS = "no_checks_declared"
REASON_CLAIM_MISMATCH = "claim_mismatch"
REASON_BAD_COMPARATOR = "bad_comparator"

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class CheckResult:
    pointer: str
    verdict: str
    criterion_type: str
    selector: str
    threshold: Any
    unit: str = "-"
    measured: Any = None
    reason: Optional[str] = None
    evidence_doc: Optional[str] = None
    evidence_sha256: Optional[str] = None
    claim: Any = None
    claim_mismatch: bool = False
    # Non-scalar specific fields
    fail_intervals: List[Tuple[float, float]] = field(default_factory=list)  # pointwise_band
    peak_freq: float = 0.0
    peak_amp: float = 0.0
    spectral_moments: List[float] = field(default_factory=list)
    grid_hash: str = ""
    moment_values: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "pointer": self.pointer,
            "verdict": self.verdict,
            "criterion_type": self.criterion_type,
            "selector": self.selector,
            "threshold": self.threshold,
            "unit": self.unit,
            "measured": self.measured,
            "reason": self.reason,
            "evidence": {"doc": self.evidence_doc, "sha256": self.evidence_sha256},
            "claim": self.claim,
            "claim_mismatch": self.claim_mismatch,
        }
        if self.fail_intervals:
            d["fail_intervals"] = self.fail_intervals
        if self.peak_freq or self.peak_amp:
            d["peak_freq"] = self.peak_freq
            d["peak_amp"] = self.peak_amp
        if self.spectral_moments:
            d["spectral_moments"] = self.spectral_moments
        if self.grid_hash:
            d["grid_hash"] = self.grid_hash
        if self.moment_values:
            d["moment_values"] = self.moment_values
        return d


@dataclass
class CriterionResult:
    criterion_id: str
    statement: str
    verdict: str
    checks: List[CheckResult] = field(default_factory=list)
    reason: Optional[str] = None
    claim_mismatch: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "criterion_id": self.criterion_id,
            "statement": self.statement,
            "verdict": self.verdict,
            "reason": self.reason,
            "claim_mismatch": self.claim_mismatch,
            "checks": [c.to_dict() for c in self.checks],
        }


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def payload_digest(payload: Any) -> str:
    """Canonical JSON fingerprint."""
    canon = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def get_pointer(doc: Any, pointer: str) -> Any:
    """Navigate JSON Pointer / separated path; raises KeyError on missing."""
    if pointer in ("", "."):
        return doc
    cur = doc
    parts = [p for p in pointer.strip("/").split("/") if p]
    for part in parts:
        m = _INDEX_RE.match(part)
        idx: Optional[int] = None
        if m:
            part, idx = m.group(1), int(m.group(2))
        else:
            try:
                idx = int(part)
                part = ""
            except ValueError:
                pass
        if part:
            if not isinstance(cur, Mapping) or part not in cur:
                raise KeyError(f"{pointer}: missing key {part!r}")
            cur = cur[part]
        if idx is not None:
            if not isinstance(cur, (list, tuple)) or not cur:
                raise KeyError(f"{pointer}: not a sequence or empty")
            try:
                cur = cur[idx]
            except IndexError:
                raise KeyError(f"{pointer}: index out of range [{idx}]")
    return cur


_INDEX_RE = re.compile(r"^(.*?)\[(-?\d+)\]$")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------------------
# Scalar comparison (v1 compatible)
# ---------------------------------------------------------------------------

def compare_scalar(value: Any, comparator: str, threshold: Any,
                   tolerance: float = 0.0) -> bool:
    """Pure predicate for scalar criteria (v1 compatible)."""
    if comparator == "nonempty":
        if isinstance(value, (str, list, tuple, dict)):
            return len(value) > 0
        return value is not None
    if comparator == "eq" and isinstance(threshold, bool):
        return value is threshold or value == threshold
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"non-numeric {value!r} for comparator {comparator}")
    v = float(value)
    if comparator == "le":
        return v <= float(threshold)
    if comparator == "lt":
        return v < float(threshold)
    if comparator == "ge":
        return v >= float(threshold)
    if comparator == "gt":
        return v > float(threshold)
    if comparator == "eq":
        t = float(threshold)
        return abs(v - t) <= abs(t) * tolerance if t else v == t
    if comparator == "between":
        lo, hi = float(threshold[0]), float(threshold[1])
        return lo <= v <= hi
    raise ValueError(f"unknown comparator {comparator}")


# ---------------------------------------------------------------------------
# Pointwise band comparison
# ---------------------------------------------------------------------------

def compare_pointwise_band(
    ref_curve: Sequence[Tuple[float, float]],  # (x, y) pairs
    meas_curve: Sequence[Tuple[float, float]],  # (x, y) pairs
    tol_relative: float,
    tol_absolute: float,
    pass_ratio_threshold: float,
) -> Tuple[bool, float, List[Tuple[float, float]]]:
    """Compare two curves pointwise.

    Returns (pass, pass_ratio, fail_intervals).
    Each point in meas_curve is interpolated to ref_curve x-coordinates.
    """
    if not ref_curve or not meas_curve:
        return False, 0.0, []

    # Build ref lookup
    ref_x = [p[0] for p in ref_curve]
    ref_y = [p[1] for p in ref_curve]

    # Interpolate meas onto ref x-grid
    total = len(ref_x)
    passed = 0
    fail_intervals: List[Tuple[float, float]] = []
    current_fail_start: Optional[float] = None

    for i, x in enumerate(ref_x):
        # Find nearest meas point
        if meas_curve:
            # Simple nearest neighbor interpolation
            best_idx = min(range(len(meas_curve)),
                          key=lambda j: abs(meas_curve[j][0] - x))
            y_meas = meas_curve[best_idx][1]
        else:
            y_meas = 0.0

        y_ref = ref_y[i]
        tol = max(abs(y_ref) * tol_relative, tol_absolute)

        if abs(y_meas - y_ref) <= tol:
            if current_fail_start is not None:
                fail_intervals.append((current_fail_start, x))
                current_fail_start = None
            passed += 1
        else:
            if current_fail_start is None:
                current_fail_start = x

    if current_fail_start is not None:
        fail_intervals.append((current_fail_start, ref_x[-1]))

    pass_ratio = passed / total if total > 0 else 0.0
    return pass_ratio >= pass_ratio_threshold, pass_ratio, fail_intervals


# ---------------------------------------------------------------------------
# Spectral envelope comparison
# ---------------------------------------------------------------------------

def compare_spectral_envelope(
    freqs: Sequence[float],
    meas_spectrum: Sequence[float],
    lower_envelope: Sequence[float],
    upper_envelope: Sequence[float],
    peak_freq_tol: float,
    peak_amp_tol: float,
    spectral_moment_ratio_tol: float,
) -> Tuple[bool, Dict[str, float], List[str]]:
    """Check spectrum within envelope + peak/spectral moment constraints.

    Returns (pass, metrics, reasons).
    """
    if not freqs or not meas_spectrum:
        return False, {}, ["empty_spectrum"]

    reasons: List[str] = []
    metrics: Dict[str, float] = {}

    # Check envelope
    envelope_ok = True
    for i, (f, s) in enumerate(zip(freqs, meas_spectrum)):
        lo = lower_envelope[i] if i < len(lower_envelope) else lower_envelope[-1]
        hi = upper_envelope[i] if i < len(upper_envelope) else upper_envelope[-1]
        if s < lo or s > hi:
            envelope_ok = False
            reasons.append(f"envelope_violation_at_freq_{f}")

    # Peak frequency
    if meas_spectrum:
        peak_idx = meas_spectrum.index(max(meas_spectrum))
        peak_freq = freqs[peak_idx]
        peak_amp = meas_spectrum[peak_idx]
        metrics["peak_freq"] = peak_freq
        metrics["peak_amp"] = peak_amp

        # Find reference peak (from upper envelope)
        ref_peak_idx = upper_envelope.index(max(upper_envelope))
        ref_peak_freq = freqs[ref_peak_idx]
        freq_err = abs(peak_freq - ref_peak_freq)
        metrics["peak_freq_err"] = freq_err
        if freq_err > peak_freq_tol:
            reasons.append("peak_freq_error_exceeded")

        # Peak amplitude
        ref_peak_amp = upper_envelope[ref_peak_idx]
        amp_err = abs(peak_amp - ref_peak_amp)
        metrics["peak_amp_err"] = amp_err
        if amp_err > peak_amp_tol:
            reasons.append("peak_amp_error_exceeded")

    # Spectral moment ratio (M2/M0)
    if len(freqs) >= 2 and meas_spectrum:
        m0 = sum(meas_spectrum)
        m2 = sum(f * f * s for f, s in zip(freqs, meas_spectrum))
        ratio = m2 / m0 if m0 > 0 else 0.0
        metrics["spectral_moment_ratio"] = ratio

        # Reference ratio from upper envelope
        ref_m0 = sum(upper_envelope)
        ref_m2 = sum(f * f * s for f, s in zip(freqs, upper_envelope))
        ref_ratio = ref_m2 / ref_m0 if ref_m0 > 0 else 0.0
        ratio_err = abs(ratio - ref_ratio) / ref_ratio if ref_ratio > 0 else 0.0
        metrics["spectral_moment_ratio_err"] = ratio_err
        if ratio_err > spectral_moment_ratio_tol:
            reasons.append("spectral_moment_ratio_exceeded")

    return (not reasons), metrics, reasons


# ---------------------------------------------------------------------------
# Field fingerprint comparison
# ---------------------------------------------------------------------------

def compute_moments(data: Sequence[float], order: int = 4) -> List[float]:
    """Compute raw moments up to given order."""
    if not data:
        return [0.0] * (order + 1)
    n = len(data)
    mean = sum(data) / n
    moments = [mean]  # 0th moment = mean
    for k in range(1, order + 1):
        mk = sum((x - mean) ** k for x in data) / n
        moments.append(mk)
    return moments


def grid_hash_2d(field_data: Sequence[Sequence[float]],
                 hash_algo: str = "sha256") -> str:
    """Compute hash of 2D field data (canonical JSON)."""
    canon = json.dumps(field_data, sort_keys=True, separators=(",", ":"))
    h = hashlib.new(hash_algo)
    h.update(canon.encode("utf-8"))
    return h.hexdigest()


def compare_field_fingerprint(
    ref_moments: Sequence[float],
    meas_moments: Sequence[float],
    ref_grid_hash: str,
    meas_grid_hash: str,
    moment_tol: float = 1e-6,
) -> Tuple[bool, Dict[str, float], List[str]]:
    """Compare field fingerprints via moments + grid hash.

    Returns (pass, metrics, reasons).
    """
    reasons: List[str] = []
    metrics: Dict[str, float] = {}

    # Moment comparison
    max_order = max(len(ref_moments), len(meas_moments))
    for i in range(max_order):
        rm = ref_moments[i] if i < len(ref_moments) else 0.0
        mm = meas_moments[i] if i < len(meas_moments) else 0.0
        diff = abs(rm - mm)
        metrics[f"moment_{i}_diff"] = diff
        if diff > moment_tol:
            reasons.append(f"moment_{i}_mismatch")

    # Grid hash comparison
    if ref_grid_hash and meas_grid_hash:
        metrics["grid_hash_match"] = 1.0 if ref_grid_hash == meas_grid_hash else 0.0
        if ref_grid_hash != meas_grid_hash:
            reasons.append("grid_hash_mismatch")

    return (not reasons), metrics, reasons


# ---------------------------------------------------------------------------
# v1→v2 compatibility layer
# ---------------------------------------------------------------------------

def v1_to_v2_criterion(v1_crit: Dict[str, Any]) -> Dict[str, Any]:
    """Convert v1 scalar criterion to v2 format (lossless via select=absmax)."""
    v2 = {
        "id": v1_crit.get("id", v1_crit.get("criterion_id", "")),
        "type": "scalar",
        "selector": v1_crit.get("select", "absmax"),
        "unit": v1_crit.get("unit", "-"),
        "threshold": v1_crit.get("threshold"),
        "pointer": v1_crit.get("pointer", ""),
        "artifact": v1_crit.get("artifact", {}),
        "measured": v1_crit.get("measured"),
        "tolerance": v1_crit.get("tolerance", 0.0),
        "claim": v1_crit.get("claim"),
        "op": v1_crit.get("op", "le"),
    }
    if "statement" in v1_crit:
        v2["statement"] = v1_crit["statement"]
    return v2


# ---------------------------------------------------------------------------
# Main evaluation engine
# ---------------------------------------------------------------------------

def evaluate_criterion_v2(crit: Dict[str, Any], doc: Any,
                          resolver: Optional[Any] = None) -> CriterionResult:
    """Evaluate a v2 criterion against a document payload.

    Supports: scalar, pointwise_band, spectral_envelope, field_fingerprint.
    """
    crit_type = crit.get("type", "scalar")
    selector = crit.get("selector", "absmax")
    threshold = crit.get("threshold")
    unit = crit.get("unit", "-")
    pointer = crit.get("pointer", "")
    artifact = crit.get("artifact", {})
    claim_path = crit.get("claim")

    # Check artifact integrity
    artifact_path = artifact.get("path", "")
    artifact_sha256 = artifact.get("sha256")

    actual_sha = None
    if artifact_sha256:
        if resolver and hasattr(resolver, 'digest'):
            actual_sha = resolver.digest(artifact_path)
        else:
            # Compute sha256 of doc payload directly
            actual_sha = hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
        if actual_sha and actual_sha != artifact_sha256:
            return CriterionResult(
                criterion_id=crit.get("id", ""),
                statement=crit.get("statement", ""),
                verdict=GateVerdict.FAIL.value,
                reason=REASON_INTEGRITY,
                checks=[CheckResult(
                    pointer=pointer, verdict=GateVerdict.FAIL.value,
                    criterion_type=crit_type, selector=selector,
                    threshold=threshold, unit=unit,
                    reason=REASON_INTEGRITY,
                    evidence_doc=artifact_path,
                    evidence_sha256=actual_sha,
                )],
            )

    # Check if document is missing/empty
    if not doc:
        return CriterionResult(
            criterion_id=crit.get("id", ""),
            statement=crit.get("statement", ""),
            verdict=GateVerdict.WITHHELD.value,
            reason=REASON_DOC_MISSING,
            checks=[CheckResult(
                pointer=pointer, verdict=GateVerdict.WITHHELD.value,
                criterion_type=crit_type, selector=selector,
                threshold=threshold, unit=unit,
                reason=REASON_DOC_MISSING,
            )],
        )

    # Get value from document
    try:
        value = get_pointer(doc, pointer) if pointer else doc
    except KeyError:
        return CriterionResult(
            criterion_id=crit.get("id", ""),
            statement=crit.get("statement", ""),
            verdict=GateVerdict.WITHHELD.value,
            reason=REASON_POINTER_MISSING,
            checks=[CheckResult(
                pointer=pointer, verdict=GateVerdict.WITHHELD.value,
                criterion_type=crit_type, selector=selector,
                threshold=threshold, unit=unit,
                reason=REASON_POINTER_MISSING,
            )],
        )

    # Evaluate based on type
    verdict = GateVerdict.PASS.value
    reason = None
    check_result = CheckResult(
        pointer=pointer, verdict=verdict,
        criterion_type=crit_type, selector=selector,
        threshold=threshold, unit=unit,
        measured=value,
    )

    try:
        if crit_type == "scalar":
            comparator = crit.get("op", crit.get("comparator", "le"))
            ok = compare_scalar(value, comparator, threshold,
                               crit.get("tolerance", 0.0))
            verdict = GateVerdict.PASS.value if ok else GateVerdict.FAIL.value
            if not ok:
                reason = REASON_THRESHOLD_MISMATCH

        elif crit_type == "pointwise_band":
            ref_curve = value if isinstance(value, list) else []
            meas_curve = crit.get("measured", [])
            if not ref_curve or not meas_curve:
                verdict = GateVerdict.WITHHELD.value
                reason = REASON_NOT_NUMERIC
            else:
                tol_rel = threshold.get("tolerance", {}).get("relative", 0.05)
                tol_abs = threshold.get("tolerance", {}).get("absolute", 0.0)
                pass_ratio_thr = threshold.get("pass_ratio", 0.9)
                ok, pass_ratio, fail_intervals = compare_pointwise_band(
                    ref_curve, meas_curve, tol_rel, tol_abs, pass_ratio_thr
                )
                check_result.pass_ratio = pass_ratio
                check_result.fail_intervals = fail_intervals
                verdict = GateVerdict.PASS.value if ok else GateVerdict.FAIL.value
                reason = REASON_PASS_RATIO_LOW if not ok else None

        elif crit_type == "spectral_envelope":
            freqs = value if isinstance(value, list) else []
            meas_spec = crit.get("measured", [])
            lower_env = threshold.get("lower", [])
            upper_env = threshold.get("upper", [])
            if not freqs or not meas_spec:
                verdict = GateVerdict.WITHHELD.value
                reason = REASON_NOT_NUMERIC
            else:
                ok, metrics, reasons = compare_spectral_envelope(
                    freqs, meas_spec, lower_env, upper_env,
                    threshold.get("peak_freq_tol", 0.05),
                    threshold.get("peak_amp_tol", 0.1),
                    threshold.get("spectral_moment_ratio_tol", 0.1),
                )
                check_result.peak_freq = metrics.get("peak_freq", 0.0)
                check_result.peak_amp = metrics.get("peak_amp", 0.0)
                check_result.spectral_moments = [metrics.get("spectral_moment_ratio", 0.0)]
                verdict = GateVerdict.PASS.value if ok else GateVerdict.FAIL.value
                reason = reasons[0] if reasons else None

        elif crit_type == "field_fingerprint":
            field_data = value if isinstance(value, list) else []
            ref_moments = threshold.get("moments", [])
            ref_hash = threshold.get("grid_hash", "")
            if not field_data:
                verdict = GateVerdict.WITHHELD.value
                reason = REASON_NOT_NUMERIC
            else:
                meas_moments = compute_moments([x for row in field_data for x in row], order=len(ref_moments) - 1)
                meas_hash = grid_hash_2d(field_data)
                check_result.moment_values = meas_moments
                check_result.grid_hash = meas_hash
                ok, metrics, reasons = compare_field_fingerprint(
                    ref_moments, meas_moments, ref_hash, meas_hash
                )
                verdict = GateVerdict.PASS.value if ok else GateVerdict.FAIL.value
                reason = reasons[0] if reasons else None
        else:
            verdict = GateVerdict.WITHHELD.value
            reason = REASON_BAD_TYPE

    except (TypeError, ValueError) as e:
        verdict = GateVerdict.WITHHELD.value
        reason = REASON_NOT_NUMERIC if "non-numeric" in str(e) else REASON_BAD_COMPARATOR

    check_result.verdict = verdict
    check_result.reason = reason

    # Check claim mismatch
    claim = None
    if claim_path:
        try:
            claim = get_pointer(doc, claim_path)
            if isinstance(claim, bool):
                check_result.claim_mismatch = claim != (verdict == GateVerdict.PASS.value)
        except KeyError:
            claim = None

    return CriterionResult(
        criterion_id=crit.get("id", ""),
        statement=crit.get("statement", ""),
        verdict=verdict,
        checks=[check_result],
        reason=reason,
        claim_mismatch=check_result.claim_mismatch,
    )


def combine_criteria(results: List[CriterionResult]) -> GateVerdict:
    """Combine criterion results: FAIL > WITHHELD > PASS."""
    if not results:
        return GateVerdict.WITHHELD
    if any(r.verdict == GateVerdict.FAIL.value for r in results):
        return GateVerdict.FAIL
    if any(r.verdict == GateVerdict.WITHHELD.value for r in results):
        return GateVerdict.WITHHELD
    return GateVerdict.PASS


def evaluate_campaign_v2(spec: Dict[str, Any], docs: Mapping[str, Any]) -> Dict[str, Any]:
    """Evaluate a v2 campaign spec against evidence documents.

    Returns verdict body compatible with v1 response format.
    """
    from .evidence import EvidenceResolver, evaluate_node as evaluate_node_v1

    # Determine schema version
    schema_ver = spec.get("schema_version", "2.0")

    # For v2, use inline resolver
    resolver = EvidenceResolver()

    # Process each node
    nodes_out = []
    summaries = []

    for node_raw in spec.get("nodes", []):
        node_key = node_raw.get("node_key", "")
        criteria_raw = node_raw.get("criteria", [])

        crit_results = []
        for crit_raw in criteria_raw:
            # Find evidence doc
            doc_name = crit_raw.get("doc", "")
            doc = docs.get(doc_name, {})

            # Get artifact path for integrity check
            artifact = crit_raw.get("artifact", {})
            if artifact.get("path"):
                # Try to load from resolver
                try:
                    doc = resolver.payload(None, artifact["path"])
                except (FileNotFoundError, OSError):
                    pass  # Use inline doc

            result = evaluate_criterion_v2(crit_raw, doc, resolver)
            crit_results.append(result)

        # Node verdict
        node_verdict = combine_criteria(crit_results)
        n = len(crit_results)
        passed = sum(1 for r in crit_results if r.verdict == GateVerdict.PASS.value)
        failed = sum(1 for r in crit_results if r.verdict == GateVerdict.FAIL.value)
        withheld = sum(1 for r in crit_results if r.verdict == GateVerdict.WITHHELD.value)

        summary = {
            "node_key": node_key,
            "criteria_total": n,
            "passed": passed,
            "failed": failed,
            "withheld": withheld,
            "pass_ratio": passed / n if n else 0.0,
            "evaluable_ratio": (passed + failed) / n if n else 0.0,
            "claim_mismatches": [r.criterion_id for r in crit_results if r.claim_mismatch],
        }
        summaries.append(summary)

        nodes_out.append({
            "node_key": node_key,
            "criteria": [r.to_dict() for r in crit_results],
        })

    # Campaign verdict
    threshold = spec.get("criteria_pass_threshold", 0.8)
    total = len(summaries)
    delivered = [s for s in summaries if s["evaluable_ratio"] > 0.0]
    absent = [s["node_key"] for s in summaries if s["evaluable_ratio"] == 0.0]
    passed = [s["node_key"] for s in delivered if s["pass_ratio"] >= threshold]
    red = [s for s in delivered if s["pass_ratio"] < threshold]
    ratios = [s["pass_ratio"] for s in delivered]
    criterion_a = bool(total) and not absent and len(passed) == total

    mismatch_total = sum(len(s["claim_mismatches"]) for s in summaries)

    if red or mismatch_total:
        verdict = GateVerdict.FAIL.value
    elif criterion_a:
        verdict = GateVerdict.PASS.value
    else:
        verdict = GateVerdict.WITHHELD.value

    return {
        "gate_schema_version": "2.0",
        "spec_id": spec.get("spec_id", ""),
        "input_digest": payload_digest(spec),
        "nodes": nodes_out,
        "node_summaries": summaries,
        "campaign": {
            "verdict": verdict,
            "nodes_total": total,
            "nodes_delivered": len(delivered),
            "nodes_absent": absent,
            "nodes_passed": passed,
            "nodes_red": [s["node_key"] for s in red],
            "min_pass_ratio": min(ratios) if ratios else None,
            "mean_pass_ratio": (sum(ratios) / len(ratios)) if ratios else None,
            "criteria_pass_threshold": threshold,
            "criterion_a_all_nodes_ge_threshold": criterion_a,
            "claim_mismatch_total": mismatch_total,
            "blocking": (
                [{"node_key": k, "reason": "no_evaluable_evidence"} for k in absent]
                + [{"node_key": s["node_key"], "reason": "pass_ratio_below_threshold",
                    "pass_ratio": s["pass_ratio"]} for s in red]
                + [{"node_key": s["node_key"], "reason": "claim_mismatch",
                    "criteria": s["claim_mismatches"]}
                   for s in summaries if s["claim_mismatches"]]
            ),
        },
    }
