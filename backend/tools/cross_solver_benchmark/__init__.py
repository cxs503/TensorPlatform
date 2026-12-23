"""Cross-solver benchmark framework for TensorPlatform.

Provides:
- Benchmark case definitions (cases.py)
- Multi-solver execution (runner.py)
- Consistency comparison (comparator.py)
- Error budget decomposition (budget.py)
- Regression detection (regression.py)

Zero domain semantics: all cases use synthetic geometry, no ship-specific terms.
"""
from __future__ import annotations

from .cases import (
    BenchmarkCase,
    get_case,
    list_cases,
    register_case,
    create_lid_driven_cavity,
    create_sphere_settling,
    create_particle_packing_2d,
)
from .runner import (
    SolverOutput,
    SolverAdapter,
    LBMSolver,
    FVMSolver,
    DEMSolver,
    get_solver,
    run_case_on_solver,
    run_case_on_all_solvers,
)
from .comparator import (
    FieldComparison,
    QuantityComparison,
    ConservationComparison,
    ConsistencyReport,
    compare_fields,
    compare_quantities,
    compare_conservation,
    compare_outputs,
    compare_all_pairs,
)
from .budget import (
    ErrorComponent,
    ErrorBudget,
    estimate_discretization_error,
    estimate_model_error,
    estimate_coupling_error,
    compute_error_budget,
    compute_error_budgets_for_case,
)
from .regression import (
    BaselineEntry,
    BaselineStore,
    RegressionAlert,
    RegressionReport,
    detect_regression,
    check_all_against_baseline,
    create_baseline,
    inject_regression,
)

__all__ = [
    # Cases
    "BenchmarkCase",
    "get_case",
    "list_cases",
    "register_case",
    "create_lid_driven_cavity",
    "create_sphere_settling",
    "create_particle_packing_2d",
    # Runner
    "SolverOutput",
    "SolverAdapter",
    "LBMSolver",
    "FVMSolver",
    "DEMSolver",
    "get_solver",
    "run_case_on_solver",
    "run_case_on_all_solvers",
    # Comparator
    "FieldComparison",
    "QuantityComparison",
    "ConservationComparison",
    "ConsistencyReport",
    "compare_fields",
    "compare_quantities",
    "compare_conservation",
    "compare_outputs",
    "compare_all_pairs",
    # Budget
    "ErrorComponent",
    "ErrorBudget",
    "estimate_discretization_error",
    "estimate_model_error",
    "estimate_coupling_error",
    "compute_error_budget",
    "compute_error_budgets_for_case",
    # Regression
    "BaselineEntry",
    "BaselineStore",
    "RegressionAlert",
    "RegressionReport",
    "detect_regression",
    "check_all_against_baseline",
    "create_baseline",
    "inject_regression",
]
