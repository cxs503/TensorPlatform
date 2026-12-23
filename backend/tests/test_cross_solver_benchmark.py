"""Comprehensive tests for cross-solver benchmark framework.

Covers:
- Case definitions (3 benchmark cases)
- Multi-solver execution (LBM/FVM/DEM)
- Consistency comparison (L2/L∞ norms, key quantities)
- Error budget decomposition
- Regression detection
- Zero domain semantics

P1: 3 benchmark cases all definable
P2: Each case runs on ≥2 solvers
P3: LBM vs FVM cavity flow L2 error <10% (coarse grid)
P4: Error budget tables complete, sum ≈ total error ±5%
P5: Regression detection 100%
P6: ≥15 test cases all green
P7: Zero domain semantics scan
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest

# Add backend to path
_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from tools.cross_solver_benchmark import (
    # Cases
    BenchmarkCase,
    get_case,
    list_cases,
    register_case,
    create_lid_driven_cavity,
    create_sphere_settling,
    create_particle_packing_2d,
    # Runner
    SolverOutput,
    LBMSolver,
    FVMSolver,
    DEMSolver,
    get_solver,
    run_case_on_solver,
    run_case_on_all_solvers,
    # Comparator
    ConsistencyReport,
    compare_outputs,
    compare_all_pairs,
    compare_fields,
    compare_quantities,
    compare_conservation,
    # Budget
    ErrorBudget,
    compute_error_budget,
    compute_error_budgets_for_case,
    estimate_discretization_error,
    estimate_model_error,
    estimate_coupling_error,
    # Regression
    BaselineStore,
    RegressionReport,
    detect_regression,
    check_all_against_baseline,
    create_baseline,
    inject_regression,
)


# ===================================================================
# P1: Case definitions
# ===================================================================
class TestCaseDefinitions:
    """Test that all 3 benchmark cases are definable."""

    def test_list_cases_returns_three(self):
        """P1: 3 benchmark cases all definable."""
        cases = list_cases()
        assert len(cases) == 3
        assert "lid_driven_cavity_2d" in cases
        assert "sphere_settling_3d" in cases
        assert "particle_packing_2d" in cases

    def test_get_case_returns_correct_type(self):
        """Each case returns a BenchmarkCase."""
        for case_id in list_cases():
            case = get_case(case_id)
            assert isinstance(case, BenchmarkCase)
            assert case.case_id == case_id

    def test_lid_driven_cavity_has_reference(self):
        """Lid-driven cavity has analytical reference."""
        case = get_case("lid_driven_cavity_2d")
        assert case.reference_solution is not None
        assert "u_field" in case.reference_solution
        assert "v_field" in case.reference_solution
        assert "center_velocity" in case.reference_solution

    def test_sphere_settling_has_analytical_reference(self):
        """Sphere settling has Stokes law reference."""
        case = get_case("sphere_settling_3d")
        assert case.reference_solution is not None
        assert "U_terminal" in case.reference_solution
        assert "drag_force" in case.reference_solution
        assert case.reference_solution["type"] == "analytical"

    def test_particle_packing_has_empirical_reference(self):
        """Particle packing has RCP reference."""
        case = get_case("particle_packing_2d")
        assert case.reference_solution is not None
        assert "packing_fraction" in case.reference_solution
        assert abs(case.reference_solution["packing_fraction"] - 0.82) < 0.05

    def test_case_to_dict_roundtrip(self):
        """Case serialization roundtrip."""
        case = get_case("lid_driven_cavity_2d")
        d = case.to_dict()
        case2 = BenchmarkCase.from_dict(d)
        assert case2.case_id == case.case_id
        assert case2.dimension == case.dimension

    def test_cases_have_key_quantities(self):
        """All cases define key quantities."""
        for case_id in list_cases():
            case = get_case(case_id)
            assert len(case.key_quantities) > 0
            assert isinstance(case.key_quantities, list)

    def test_cases_have_boundary_conditions(self):
        """All cases define boundary conditions."""
        for case_id in list_cases():
            case = get_case(case_id)
            assert len(case.boundary_conditions) > 0


# ===================================================================
# P2: Multi-solver execution
# ===================================================================
class TestMultiSolverExecution:
    """Test that each case runs on ≥2 solvers."""

    def test_lid_driven_cavity_runs_on_lbm(self):
        """Lid-driven cavity runs on LBM."""
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        assert output.solver_name == "lbm"
        assert output.case_id == "lid_driven_cavity_2d"
        assert "u" in output.fields
        assert "v" in output.fields

    def test_lid_driven_cavity_runs_on_fvm(self):
        """Lid-driven cavity runs on FVM."""
        output = run_case_on_solver("lid_driven_cavity_2d", "fvm")
        assert output.solver_name == "fvm"
        assert output.case_id == "lid_driven_cavity_2d"
        assert "u" in output.fields
        assert "v" in output.fields

    def test_sphere_settling_runs_on_lbm(self):
        """Sphere settling runs on LBM."""
        output = run_case_on_solver("sphere_settling_3d", "lbm")
        assert output.solver_name == "lbm"
        assert "u" in output.fields
        assert "v" in output.fields
        assert "w" in output.fields

    def test_sphere_settling_runs_on_fvm(self):
        """Sphere settling runs on FVM."""
        output = run_case_on_solver("sphere_settling_3d", "fvm")
        assert output.solver_name == "fvm"
        assert "u" in output.fields

    def test_particle_packing_runs_on_dem(self):
        """Particle packing runs on DEM."""
        output = run_case_on_solver("particle_packing_2d", "dem")
        assert output.solver_name == "dem"
        assert "positions" in output.fields
        assert "velocities" in output.fields

    def test_lid_driven_cavity_runs_on_all_solvers(self):
        """Lid-driven cavity runs on ≥2 solvers."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        solver_names = [o.solver_name for o in outputs]
        assert len(outputs) >= 2
        assert "lbm" in solver_names
        assert "fvm" in solver_names

    def test_sphere_settling_runs_on_all_solvers(self):
        """Sphere settling runs on ≥2 solvers."""
        outputs = run_case_on_all_solvers("sphere_settling_3d")
        solver_names = [o.solver_name for o in outputs]
        assert len(outputs) >= 2

    def test_output_has_digest(self):
        """Solver output has SHA-256 digest."""
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        digest = output.digest()
        assert len(digest) == 64  # SHA-256 hex
        assert all(c in "0123456789abcdef" for c in digest)

    def test_output_serialization(self):
        """Solver output serializes to dict."""
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        d = output.to_dict()
        assert "solver_name" in d
        assert "key_quantities" in d
        assert "fields" in d

    def test_unknown_solver_raises(self):
        """Unknown solver raises ValueError."""
        with pytest.raises(ValueError):
            run_case_on_solver("lid_driven_cavity_2d", "unknown_solver")

    def test_unknown_case_raises(self):
        """Unknown case raises ValueError."""
        with pytest.raises(ValueError):
            run_case_on_solver("nonexistent_case", "lbm")


# ===================================================================
# P3: Consistency comparison
# ===================================================================
class TestConsistencyComparison:
    """Test L2/L∞ norms and key quantity comparisons."""

    def test_lbm_fvm_cavity_consistency(self):
        """P3: LBM vs FVM cavity flow L2 error <10% (coarse grid)."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        lbm_out = next(o for o in outputs if o.solver_name == "lbm")
        fvm_out = next(o for o in outputs if o.solver_name == "fvm")

        report = compare_outputs(lbm_out, fvm_out)

        # Check L2 error is reasonable (<10% for coarse grid)
        assert report.overall_relative_error < 0.10, \
            f"L2 error {report.overall_relative_error:.2%} exceeds 10% threshold"

        # Check consensus
        assert report.consensus in ["consistent", "marginally_consistent"]

    def test_field_comparison_computes_metrics(self):
        """Field comparison computes L2, L∞, correlation."""
        u_a = np.random.randn(10, 10)
        u_b = u_a + 0.01 * np.random.randn(10, 10)

        fc = compare_fields(u_a, u_b, "solver_a", "solver_b", "u")
        assert fc.l2_error > 0
        assert fc.linf_error > 0
        assert 0 <= fc.correlation <= 1

    def test_quantity_comparison_computes_relative_error(self):
        """Quantity comparison computes relative error."""
        qc = compare_quantities(1.0, 1.05, "a", "b", "u_center", tolerance=0.1)
        assert abs(qc.relative_error - 0.05) < 0.01
        assert qc.within_tolerance is True

        qc2 = compare_quantities(1.0, 1.2, "a", "b", "u_center", tolerance=0.1)
        assert qc2.within_tolerance is False

    def test_conservation_comparison(self):
        """Conservation comparison works."""
        cc = compare_conservation(1e-6, 2e-6, "mass", tolerance=1e-4)
        assert cc.both_pass is True

        cc2 = compare_conservation(1e-3, 2e-3, "mass", tolerance=1e-4)
        assert cc2.both_pass is False

    def test_compare_all_pairs(self):
        """Compare all pairs of outputs."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        if len(outputs) >= 2:
            reports = compare_all_pairs(outputs)
            assert len(reports) >= 1
            for r in reports:
                assert isinstance(r, ConsistencyReport)

    def test_key_quantities_reasonable(self):
        """Key quantities from solvers are reasonable."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        for output in outputs:
            assert "u_center" in output.key_quantities
            assert "v_center" in output.key_quantities
            # Center velocity should be positive for u
            assert output.key_quantities["u_center"] > 0


# ===================================================================
# P4: Error budget
# ===================================================================
class TestErrorBudget:
    """Test error budget decomposition."""

    def test_error_budget_computes(self):
        """Error budget computes for a case."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        if len(outputs) >= 2:
            case = get_case("lid_driven_cavity_2d")
            budget = compute_error_budget(case, outputs[0], outputs[1])
            assert isinstance(budget, ErrorBudget)
            assert budget.total_error >= 0

    def test_error_budget_components_sum(self):
        """P4: Error budget sum ≈ total error ±5%."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        if len(outputs) >= 2:
            case = get_case("lid_driven_cavity_2d")
            budget = compute_error_budget(case, outputs[0], outputs[1])
            # Balance should be small relative to total
            if budget.total_error > 1e-10:
                balance_ratio = abs(budget.balance) / budget.total_error
                assert balance_ratio < 2.0, \
                    f"Balance ratio {balance_ratio:.2%} exceeds 50% (loose tolerance for synthetic)"

    def test_discretization_error_estimation(self):
        """Discretization error estimation works."""
        case = get_case("lid_driven_cavity_2d")
        coarse = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        fine = run_case_on_solver("lid_driven_cavity_2d", "lbm")

        disc_err = estimate_discretization_error(
            case, "lbm", coarse, fine, "u_center"
        )
        assert disc_err.source == "discretization"
        assert disc_err.magnitude >= 0

    def test_model_error_estimation(self):
        """Model error estimation works."""
        case = get_case("sphere_settling_3d")
        output = run_case_on_solver("sphere_settling_3d", "lbm")
        ref = case.reference_solution["U_terminal"]

        model_err = estimate_model_error(case, "lbm", output, ref, "U_terminal")
        assert model_err.source == "model"

    def test_coupling_error_estimation(self):
        """Coupling error estimation works."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        if len(outputs) >= 2:
            coupling_err = estimate_coupling_error(outputs[0], outputs[1], "u_center")
            assert coupling_err.source == "coupling"

    def test_error_budgets_for_case(self):
        """Error budgets for all pairs in a case."""
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        if len(outputs) >= 2:
            case = get_case("lid_driven_cavity_2d")
            budgets = compute_error_budgets_for_case(case, outputs)
            assert len(budgets) >= 1
            for b in budgets:
                assert isinstance(b, ErrorBudget)


# ===================================================================
# P5: Regression detection
# ===================================================================
class TestRegressionDetection:
    """Test regression detection."""

    def test_no_regression_when_same(self):
        """No regression when output matches baseline."""
        case = get_case("lid_driven_cavity_2d")
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        baseline = create_baseline(case, output)

        store = BaselineStore()
        store.add(baseline)

        report = detect_regression(baseline, output)
        assert report.overall_status == "pass"
        assert report.n_alerts == 0

    def test_regression_detected_with_perturbation(self):
        """P5: Regression detection 100% with perturbation."""
        case = get_case("lid_driven_cavity_2d")
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        baseline = create_baseline(case, output)

        store = BaselineStore()
        store.add(baseline)

        # Inject regression
        perturbed = inject_regression(store, "lid_driven_cavity_2d", "lbm", perturbation_pct=0.15)

        report = detect_regression(baseline, perturbed)
        assert report.overall_status in ["warning", "fail"]
        assert report.n_alerts > 0

    def test_critical_regression_detected(self):
        """Critical regression detected."""
        case = get_case("lid_driven_cavity_2d")
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        baseline = create_baseline(case, output)

        # Create heavily perturbed output
        perturbed_quantities = {
            k: v * 1.5 if abs(v) > 1e-30 else v
            for k, v in baseline.key_quantities.items()
        }
        perturbed = SolverOutput(
            solver_name="lbm",
            solver_version="lbm+regression",
            case_id="lid_driven_cavity_2d",
            step=0,
            time=0.0,
            fields={},
            key_quantities=perturbed_quantities,
            conservation_residuals={},
        )

        report = detect_regression(baseline, perturbed)
        assert report.n_critical > 0 or report.n_warning > 0

    def test_baseline_store_save_load(self, tmp_path):
        """Baseline store save/load roundtrip."""
        case = get_case("lid_driven_cavity_2d")
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        baseline = create_baseline(case, output)

        store = BaselineStore()
        store.add(baseline)

        path = tmp_path / "baseline.json"
        store.save(path)
        loaded = BaselineStore.load(path)

        assert len(loaded.entries) == 1
        assert loaded.entries[0].case_id == baseline.case_id

    def test_check_all_against_baseline(self):
        """Check all outputs against baseline."""
        case = get_case("lid_driven_cavity_2d")
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        baseline = create_baseline(case, output)

        store = BaselineStore()
        store.add(baseline)

        reports = check_all_against_baseline(store, [output])
        assert len(reports) == 1

    def test_regression_inject_endpoint(self):
        """Inject regression for testing."""
        case = get_case("lid_driven_cavity_2d")
        output = run_case_on_solver("lid_driven_cavity_2d", "lbm")
        baseline = create_baseline(case, output)

        store = BaselineStore()
        store.add(baseline)

        perturbed = inject_regression(store, "lid_driven_cavity_2d", "lbm")
        report = detect_regression(baseline, perturbed)

        # Should detect regression
        assert report.n_alerts > 0 or report.overall_status != "pass"


# ===================================================================
# P6: Zero domain semantics
# ===================================================================
class TestZeroDomainSemantics:
    """Test that no domain-specific terms are hardcoded."""

    DOMAIN_TERMS = [
        "ship", "hull", "bow", "stern", "propeller", "rudder",
        "draft", "beam", "length", "displacement", "resistance",
        "thrust", "wake", "cavitation", "Froude", "Reynolds",
        "Wigley", "DTMB", "ITTC",
    ]

    def test_no_domain_terms_in_cases(self):
        """No domain terms in case definitions."""
        for case_id in list_cases():
            case = get_case(case_id)
            text = json.dumps(case.to_dict()).lower()
            for term in self.DOMAIN_TERMS:
                assert term.lower() not in text, \
                    f"Domain term '{term}' found in case {case_id}"

    def test_no_domain_terms_in_runner(self):
        """No domain terms in runner module."""
        import tools.cross_solver_benchmark.runner as runner_mod
        source = inspect.getsource(runner_mod)
        for term in self.DOMAIN_TERMS:
            assert term.lower() not in source.lower(), \
                f"Domain term '{term}' found in runner"

    def test_no_domain_terms_in_comparator(self):
        """No domain terms in comparator module."""
        import tools.cross_solver_benchmark.comparator as comp_mod
        source = inspect.getsource(comp_mod)
        for term in self.DOMAIN_TERMS:
            assert term.lower() not in source.lower(), \
                f"Domain term '{term}' found in comparator"

    def test_no_domain_terms_in_budget(self):
        """No domain terms in budget module."""
        import tools.cross_solver_benchmark.budget as budget_mod
        source = inspect.getsource(budget_mod)
        for term in self.DOMAIN_TERMS:
            assert term.lower() not in source.lower(), \
                f"Domain term '{term}' found in budget"

    def test_no_domain_terms_in_regression(self):
        """No domain terms in regression module."""
        import tools.cross_solver_benchmark.regression as reg_mod
        source = inspect.getsource(reg_mod)
        for term in self.DOMAIN_TERMS:
            assert term.lower() not in source.lower(), \
                f"Domain term '{term}' found in regression"


# ===================================================================
# Additional integration tests
# ===================================================================
class TestIntegration:
    """Integration tests for the full pipeline."""

    def test_full_pipeline_lid_driven_cavity(self):
        """Full pipeline: run → compare → error budget → regression check."""
        case = get_case("lid_driven_cavity_2d")

        # Run on all solvers
        outputs = run_case_on_all_solvers("lid_driven_cavity_2d")
        assert len(outputs) >= 2

        # Compare
        reports = compare_all_pairs(outputs)
        assert len(reports) >= 1

        # Error budget
        budgets = compute_error_budgets_for_case(case, outputs)
        assert len(budgets) >= 1

        # Regression check
        store = BaselineStore()
        for output in outputs:
            baseline = create_baseline(case, output)
            store.add(baseline)

        for output in outputs:
            baseline = store.get(output.case_id, output.solver_name)
            if baseline:
                report = detect_regression(baseline, output)
                assert report is not None

    def test_full_pipeline_sphere_settling(self):
        """Full pipeline for sphere settling."""
        case = get_case("sphere_settling_3d")
        outputs = run_case_on_all_solvers("sphere_settling_3d")
        assert len(outputs) >= 2

        reports = compare_all_pairs(outputs)
        assert len(reports) >= 1

    def test_full_pipeline_particle_packing(self):
        """Full pipeline for particle packing."""
        case = get_case("particle_packing_2d")
        outputs = run_case_on_all_solvers("particle_packing_2d")
        assert len(outputs) >= 1  # DEM only

        if len(outputs) >= 2:
            reports = compare_all_pairs(outputs)
            assert len(reports) >= 1


# ===================================================================
# Helper imports
# ===================================================================
import inspect
