"""Consistency comparison module for cross-solver benchmark framework.

Computes L2/L∞ norms, key quantity relative errors, and generates
consistency reports between solver outputs.

Zero domain semantics: all comparisons use generic field names.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .runner import SolverOutput


# ---------------------------------------------------------------------------
# Comparison metrics
# ---------------------------------------------------------------------------
@dataclass
class FieldComparison:
    """Comparison result for a single field."""
    field_name: str
    solver_a: str
    solver_b: str
    l2_error: float
    linf_error: float
    relative_l2_error: float  # L2 error normalized by field norm
    correlation: float  # Pearson correlation coefficient
    mean_a: float
    mean_b: float
    std_a: float
    std_b: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class QuantityComparison:
    """Comparison result for a key physical quantity."""
    quantity_name: str
    solver_a: str
    solver_b: str
    value_a: float
    value_b: float
    absolute_error: float
    relative_error: float  # |a - b| / max(|a|, |b|, 1e-30)
    within_tolerance: bool
    tolerance: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConservationComparison:
    """Comparison of conservation residuals."""
    law: str
    solver_a_residual: float
    solver_b_residual: float
    ratio: float  # a / b (or a if b is zero)
    both_pass: bool
    tolerance: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConsistencyReport:
    """Full consistency comparison report."""
    case_id: str
    solver_a: str
    solver_b: str
    field_comparisons: List[FieldComparison]
    quantity_comparisons: List[QuantityComparison]
    conservation_comparisons: List[ConservationComparison]
    overall_l2_error: float
    overall_linf_error: float
    overall_relative_error: float
    consensus: str  # "consistent", "marginally_consistent", "inconsistent"
    summary: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Comparison functions
# ---------------------------------------------------------------------------
def compare_fields(
    field_a: np.ndarray,
    field_b: np.ndarray,
    solver_a_name: str,
    solver_b_name: str,
    field_name: str,
) -> FieldComparison:
    """Compare two fields and compute error metrics."""
    # Ensure same shape
    if field_a.shape != field_b.shape:
        # Interpolate to common grid (simplified: use min shape)
        min_shape = tuple(min(a, b) for a, b in zip(field_a.shape, field_b.shape))
        field_a = field_a[tuple(slice(0, s) for s in min_shape)]
        field_b = field_b[tuple(slice(0, s) for s in min_shape)]

    # Compute norms
    l2_a = np.linalg.norm(field_a)
    l2_b = np.linalg.norm(field_b)
    l2_diff = np.linalg.norm(field_a - field_b)
    linf_diff = np.max(np.abs(field_a - field_b))

    # Relative L2 error
    norm_ref = max(l2_a, l2_b)
    relative_l2 = l2_diff / norm_ref if norm_ref > 1e-30 else 0.0

    # Pearson correlation
    if np.std(field_a) > 1e-30 and np.std(field_b) > 1e-30:
        correlation = float(np.corrcoef(field_a.flatten(), field_b.flatten())[0, 1])
    else:
        correlation = 1.0 if np.allclose(field_a, field_b) else 0.0

    return FieldComparison(
        field_name=field_name,
        solver_a=solver_a_name,
        solver_b=solver_b_name,
        l2_error=float(l2_diff),
        linf_error=float(linf_diff),
        relative_l2_error=float(relative_l2),
        correlation=correlation,
        mean_a=float(np.mean(field_a)),
        mean_b=float(np.mean(field_b)),
        std_a=float(np.std(field_a)),
        std_b=float(np.std(field_b)),
    )


def compare_quantities(
    value_a: float,
    value_b: float,
    solver_a_name: str,
    solver_b_name: str,
    quantity_name: str,
    tolerance: float = 0.05,  # 5% default tolerance
) -> QuantityComparison:
    """Compare two scalar quantities."""
    ref = max(abs(value_a), abs(value_b), 1e-30)
    abs_error = abs(value_a - value_b)
    rel_error = abs_error / ref

    return QuantityComparison(
        quantity_name=quantity_name,
        solver_a=solver_a_name,
        solver_b=solver_b_name,
        value_a=value_a,
        value_b=value_b,
        absolute_error=abs_error,
        relative_error=rel_error,
        within_tolerance=rel_error < tolerance,
        tolerance=tolerance,
    )


def compare_conservation(
    residual_a: float,
    residual_b: float,
    law: str,
    tolerance: float = 1e-4,
) -> ConservationComparison:
    """Compare conservation residuals."""
    ratio = residual_a / residual_b if residual_b > 1e-30 else (residual_a if residual_a > 1e-30 else 1.0)

    return ConservationComparison(
        law=law,
        solver_a_residual=residual_a,
        solver_b_residual=residual_b,
        ratio=ratio,
        both_pass=(abs(residual_a) <= tolerance) and (abs(residual_b) <= tolerance),
        tolerance=tolerance,
    )


def compare_outputs(
    output_a: SolverOutput,
    output_b: SolverOutput,
    quantity_tolerance: float = 0.05,
) -> ConsistencyReport:
    """Compare two solver outputs and generate consistency report."""
    case_id = output_a.case_id

    # Compare fields
    field_comparisons = []
    common_fields = set(output_a.fields.keys()) & set(output_b.fields.keys())
    for field_name in common_fields:
        fc = compare_fields(
            output_a.fields[field_name],
            output_b.fields[field_name],
            output_a.solver_name,
            output_b.solver_name,
            field_name,
        )
        field_comparisons.append(fc)

    # Compare key quantities
    quantity_comparisons = []
    common_quantities = set(output_a.key_quantities.keys()) & set(output_b.key_quantities.keys())
    for qname in common_quantities:
        qc = compare_quantities(
            output_a.key_quantities[qname],
            output_b.key_quantities[qname],
            output_a.solver_name,
            output_b.solver_name,
            qname,
            quantity_tolerance,
        )
        quantity_comparisons.append(qc)

    # Compare conservation residuals
    conservation_comparisons = []
    common_laws = set(output_a.conservation_residuals.keys()) & set(output_b.conservation_residuals.keys())
    for law in common_laws:
        cc = compare_conservation(
            output_a.conservation_residuals[law],
            output_b.conservation_residuals[law],
            law,
        )
        conservation_comparisons.append(cc)

    # Overall metrics
    all_l2 = [fc.l2_error for fc in field_comparisons]
    all_linf = [fc.linf_error for fc in field_comparisons]
    all_rel = [fc.relative_l2_error for fc in field_comparisons]

    overall_l2 = max(all_l2) if all_l2 else 0.0
    overall_linf = max(all_linf) if all_linf else 0.0
    overall_rel = max(all_rel) if all_rel else 0.0

    # Consensus determination
    n_consistent = sum(1 for qc in quantity_comparisons if qc.within_tolerance)
    n_total = len(quantity_comparisons) if quantity_comparisons else 1
    consistency_ratio = n_consistent / n_total

    if consistency_ratio >= 0.9 and overall_rel < 0.1:
        consensus = "consistent"
    elif consistency_ratio >= 0.7 and overall_rel < 0.2:
        consensus = "marginally_consistent"
    else:
        consensus = "inconsistent"

    summary = {
        "n_fields_compared": len(field_comparisons),
        "n_quantities_compared": len(quantity_comparisons),
        "n_conservation_laws": len(conservation_comparisons),
        "quantity_consistency_ratio": consistency_ratio,
        "overall_l2_error": overall_l2,
        "overall_linf_error": overall_linf,
        "overall_relative_error": overall_rel,
    }

    return ConsistencyReport(
        case_id=case_id,
        solver_a=output_a.solver_name,
        solver_b=output_b.solver_name,
        field_comparisons=field_comparisons,
        quantity_comparisons=quantity_comparisons,
        conservation_comparisons=conservation_comparisons,
        overall_l2_error=overall_l2,
        overall_linf_error=overall_linf,
        overall_relative_error=overall_rel,
        consensus=consensus,
        summary=summary,
    )


def compare_all_pairs(outputs: List[SolverOutput]) -> List[ConsistencyReport]:
    """Compare all pairs of solver outputs."""
    reports = []
    for i in range(len(outputs)):
        for j in range(i + 1, len(outputs)):
            report = compare_outputs(outputs[i], outputs[j])
            reports.append(report)
    return reports
