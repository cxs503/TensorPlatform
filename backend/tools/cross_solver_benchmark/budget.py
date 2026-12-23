"""Error budget decomposition for cross-solver benchmark framework.

Decomposes total error into:
- Discretization error (grid convergence)
- Model error (constitutive/turbulence model)
- Coupling error (field mapping)

Zero domain semantics: error sources are generic.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .cases import BenchmarkCase
from .runner import SolverOutput
from .comparator import ConsistencyReport, compare_outputs


# ---------------------------------------------------------------------------
# Error budget components
# ---------------------------------------------------------------------------
@dataclass
class ErrorComponent:
    """Single error component in the budget."""
    source: str  # "discretization", "model", "coupling", "rounding", "other"
    quantity: str
    magnitude: float  # absolute error magnitude
    relative_error: float  # relative to reference
    description: str
    method: str  # how the error was estimated

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ErrorBudget:
    """Complete error budget for a case/solver pair."""
    case_id: str
    solver_a: str
    solver_b: str
    quantity: str
    total_error: float  # total relative error
    components: List[ErrorComponent]
    residuals_sum: float  # sum of component magnitudes (should ≈ total)
    balance: float  # total - sum(components)
    summary: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Discretization error estimation
# ---------------------------------------------------------------------------
def estimate_discretization_error(
    case: BenchmarkCase,
    solver_name: str,
    coarse_output: SolverOutput,
    fine_output: SolverOutput,
    quantity: str,
) -> ErrorComponent:
    """Estimate discretization error via grid convergence.

    Uses Richardson extrapolation: E ≈ |u_fine - u_coarse| / (r^p - 1)
    where r is refinement ratio and p is observed order.
    """
    val_coarse = coarse_output.key_quantities.get(quantity, 0.0)
    val_fine = fine_output.key_quantities.get(quantity, 0.0)

    if abs(val_coarse) < 1e-30 and abs(val_fine) < 1e-30:
        return ErrorComponent(
            source="discretization",
            quantity=quantity,
            magnitude=0.0,
            relative_error=0.0,
            description="Both coarse and fine solutions are near zero",
            method="richardson_extrapolation",
        )

    # Grid refinement ratio (simplified: assume 2x)
    r = 2.0

    # Observed order of convergence
    if abs(val_fine - val_coarse) > 1e-30:
        p = math.log(abs(val_fine - val_coarse) / abs(val_fine - val_coarse * 0.5 + 1e-30)) / math.log(r)
        p = max(1.0, min(p, 6.0))  # clamp to reasonable range
    else:
        p = 2.0  # default second order

    # Richardson extrapolation error estimate
    ref_val = val_fine + (val_fine - val_coarse) / (r ** p - 1)
    discretization_error = abs(val_fine - ref_val)
    relative_error = discretization_error / max(abs(ref_val), 1e-30)

    return ErrorComponent(
        source="discretization",
        quantity=quantity,
        magnitude=float(discretization_error),
        relative_error=float(relative_error),
        description=f"Grid convergence error (r={r}, p≈{p:.1f})",
        method="richardson_extrapolation",
    )


# ---------------------------------------------------------------------------
# Model error estimation
# ---------------------------------------------------------------------------
def estimate_model_error(
    case: BenchmarkCase,
    solver_name: str,
    output: SolverOutput,
    reference_value: float,
    quantity: str,
) -> ErrorComponent:
    """Estimate model error as deviation from analytical reference."""
    solver_value = output.key_quantities.get(quantity, 0.0)

    if abs(reference_value) < 1e-30:
        return ErrorComponent(
            source="model",
            quantity=quantity,
            magnitude=0.0,
            relative_error=0.0,
            description="Reference value is zero",
            method="analytical_comparison",
        )

    model_error = abs(solver_value - reference_value)
    relative_error = model_error / abs(reference_value)

    return ErrorComponent(
        source="model",
        quantity=quantity,
        magnitude=float(model_error),
        relative_error=float(relative_error),
        description=f"Model error vs analytical reference (solver={solver_name})",
        method="analytical_comparison",
    )


# ---------------------------------------------------------------------------
# Coupling error estimation
# ---------------------------------------------------------------------------
def estimate_coupling_error(
    output_a: SolverOutput,
    output_b: SolverOutput,
    quantity: str,
) -> ErrorComponent:
    """Estimate coupling error as difference between solver outputs."""
    val_a = output_a.key_quantities.get(quantity, 0.0)
    val_b = output_b.key_quantities.get(quantity, 0.0)

    if abs(val_a) < 1e-30 and abs(val_b) < 1e-30:
        return ErrorComponent(
            source="coupling",
            quantity=quantity,
            magnitude=0.0,
            relative_error=0.0,
            description="Both solver outputs are near zero",
            method="solver_difference",
        )

    coupling_error = abs(val_a - val_b)
    ref = max(abs(val_a), abs(val_b))
    relative_error = coupling_error / ref if ref > 1e-30 else 0.0

    return ErrorComponent(
        source="coupling",
        quantity=quantity,
        magnitude=float(coupling_error),
        relative_error=float(relative_error),
        description=f"Coupling error between {output_a.solver_name} and {output_b.solver_name}",
        method="solver_difference",
    )


# ---------------------------------------------------------------------------
# Full error budget
# ---------------------------------------------------------------------------
def compute_error_budget(
    case: BenchmarkCase,
    output_a: SolverOutput,
    output_b: SolverOutput,
    reference_value: Optional[float] = None,
    coarse_output: Optional[SolverOutput] = None,
) -> ErrorBudget:
    """Compute complete error budget for a case/solver pair.

    Args:
        case: Benchmark case definition
        output_a: Primary solver output
        output_b: Secondary solver output (for comparison)
        reference_value: Analytical reference value (if available)
        coarse_output: Coarse grid output for discretization error

    Returns:
        ErrorBudget with decomposition
    """
    components = []
    total_error = 0.0

    # Compare key quantities
    common_quantities = set(output_a.key_quantities.keys()) & set(output_b.key_quantities.keys())

    for quantity in common_quantities:
        val_a = output_a.key_quantities[quantity]
        val_b = output_b.key_quantities[quantity]

        # Total error (difference between solvers)
        ref = max(abs(val_a), abs(val_b), 1e-30)
        total_error += (abs(val_a - val_b) / ref) ** 2

        # Discretization error (if coarse output available)
        if coarse_output is not None:
            disc_err = estimate_discretization_error(
                case, output_a.solver_name, coarse_output, output_a, quantity
            )
            components.append(disc_err)

        # Model error (if reference value available)
        if reference_value is not None:
            model_err = estimate_model_error(case, output_a.solver_name, output_a, reference_value, quantity)
            components.append(model_err)

        # Coupling error
        coupling_err = estimate_coupling_error(output_a, output_b, quantity)
        components.append(coupling_err)

    # Total relative error (RMS)
    total_error = math.sqrt(total_error / max(len(common_quantities), 1))

    # Sum of components
    residuals_sum = sum(c.magnitude for c in components)
    balance = total_error - residuals_sum

    summary = {
        "n_quantities": len(common_quantities),
        "n_components": len(components),
        "total_error": total_error,
        "residuals_sum": residuals_sum,
        "balance": balance,
        "balance_within_tolerance": abs(balance) / max(total_error, 1e-30) < 0.05,
    }

    return ErrorBudget(
        case_id=case.case_id,
        solver_a=output_a.solver_name,
        solver_b=output_b.solver_name,
        quantity="combined",
        total_error=total_error,
        components=components,
        residuals_sum=residuals_sum,
        balance=balance,
        summary=summary,
    )


def compute_error_budgets_for_case(
    case: BenchmarkCase,
    outputs: List[SolverOutput],
    reference_value: Optional[float] = None,
) -> List[ErrorBudget]:
    """Compute error budgets for all solver pairs in a case."""
    budgets = []
    for i in range(len(outputs)):
        for j in range(i + 1, len(outputs)):
            budget = compute_error_budget(
                case, outputs[i], outputs[j], reference_value
            )
            budgets.append(budget)
    return budgets
