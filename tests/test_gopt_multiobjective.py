"""Tests for the G-OPT multi-objective optimization interface (NSGA-II).

Verification surfaces:

1. **Problem contract** -- ``MultiObjectiveProblem`` protocol: ``n_var`` /
   ``n_obj`` / ``evaluate`` / ``lower`` / ``upper``, plus the ZDT reference
   problems against their closed-form Pareto fronts.
2. **Optimizer contract** -- ``NSGA2Optimizer`` returns a standardised
   ``MultiObjectiveResult`` (Pareto front / set + convergence history +
   reproducibility hash) for any problem implementing the protocol.
3. **Convergence** -- NSGA-II on ZDT1-3 reaches the analytic front
   (GD <= 0.01, IGD <= 0.05) with the same settings the platform's
   ``optimizer/multiobjective`` suite already pins.
4. **Registry** -- ``get_multiobjective_optimizer`` by name, honest
   ``KeyError`` for unknown algorithms.
5. **Domain-freeness** -- the interface source carries no domain vocabulary;
   a synthetic (non-ship) problem runs through the same path.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest

from optimizer.gopt import (
    MULTI_OBJECTIVE_ALGORITHMS,
    MultiObjectiveOptimizer,
    MultiObjectiveProblem,
    MultiObjectiveResult,
    NSGA2Optimizer,
    ZDT1,
    ZDT2,
    ZDT3,
    get_multiobjective_optimizer,
)


# ---------------------------------------------------------------------------
# Problem contract
# ---------------------------------------------------------------------------
class TestMultiObjectiveProblem:
    def test_zdt1_implements_protocol(self):
        zdt1 = ZDT1(n_var=10)
        assert zdt1.n_var == 10
        assert zdt1.n_obj == 2
        assert zdt1.lower.shape == (10,)
        assert zdt1.upper.shape == (10,)
        assert np.all(zdt1.lower == 0.0)
        assert np.all(zdt1.upper == 1.0)

    def test_zdt1_evaluate_matches_closed_form(self):
        zdt1 = ZDT1(n_var=10)
        x = np.zeros(10)
        x[0] = 0.5
        obj = zdt1.evaluate(x)
        assert obj.shape == (2,)
        assert obj[0] == pytest.approx(0.5)
        # g = 1 (x_2..x_n = 0) -> f2 = 1 - sqrt(f1)
        assert obj[1] == pytest.approx(1.0 - np.sqrt(0.5), abs=1e-12)

    def test_zdt1_true_pareto_front_is_closed_form(self):
        zdt1 = ZDT1(n_var=10)
        pf = zdt1.true_pareto_front(200)
        assert pf.shape == (200, 2)
        assert np.allclose(pf[:, 1], 1.0 - np.sqrt(pf[:, 0]), atol=1e-12)

    def test_zdt2_true_pareto_front_is_closed_form(self):
        zdt2 = ZDT2(n_var=10)
        pf = zdt2.true_pareto_front(200)
        assert np.allclose(pf[:, 1], 1.0 - pf[:, 0] ** 2, atol=1e-12)

    def test_zdt3_front_is_disconnected(self):
        zdt3 = ZDT3(n_var=10)
        pf = zdt3.true_pareto_front(500)
        # 5 disjoint arcs -> 4 gaps in f1
        gaps = np.flatnonzero(np.diff(pf[:, 0]) > 0.01)
        assert len(gaps) == 4


# ---------------------------------------------------------------------------
# Optimizer contract
# ---------------------------------------------------------------------------
class TestNSGA2Optimizer:
    def test_is_a_multiobjective_optimizer(self):
        opt = NSGA2Optimizer()
        assert isinstance(opt, MultiObjectiveOptimizer)
        assert opt.name == "nsga2"

    def test_optimize_returns_standardised_result(self):
        zdt1 = ZDT1(n_var=10)
        opt = NSGA2Optimizer(pop_size=50, n_gen=100, seed=42)
        result = opt.optimize(zdt1)
        assert isinstance(result, MultiObjectiveResult)
        assert result.pareto_front.shape[1] == 2
        assert result.pareto_set.shape[1] == 10
        assert result.n_evaluations == 50 * 101
        assert result.wall_time_s > 0.0
        assert len(result.input_hash) == 16  # sha256 prefix

    def test_result_to_dict_is_json_ready(self):
        zdt1 = ZDT1(n_var=10)
        opt = NSGA2Optimizer(pop_size=50, n_gen=100, seed=42)
        result = opt.optimize(zdt1)
        d = result.to_dict()
        for key in (
            "pareto_front",
            "pareto_set",
            "n_evaluations",
            "wall_time_s",
            "history",
            "config",
            "input_hash",
        ):
            assert key in d
        assert isinstance(d["pareto_front"], list)
        assert isinstance(d["n_evaluations"], int)

    def test_reproducible_same_seed(self):
        zdt1 = ZDT1(n_var=5)
        opt1 = NSGA2Optimizer(pop_size=20, n_gen=10, seed=123)
        opt2 = NSGA2Optimizer(pop_size=20, n_gen=10, seed=123)
        r1 = opt1.optimize(zdt1)
        r2 = opt2.optimize(zdt1)
        np.testing.assert_array_almost_equal(r1.pareto_front, r2.pareto_front)
        assert r1.input_hash == r2.input_hash


# ---------------------------------------------------------------------------
# Convergence (interface end-to-end)
# ---------------------------------------------------------------------------
class TestConvergence:
    @pytest.mark.parametrize("problem_cls", [ZDT1, ZDT2, ZDT3])
    def test_nsga2_reaches_analytic_front(self, problem_cls):
        """NSGA-II (via the generic interface) reaches the analytic front."""
        problem = problem_cls(n_var=10)
        opt = NSGA2Optimizer(pop_size=80, n_gen=150, seed=42)
        result = opt.optimize(
            problem,
            reference_point=np.array([1.1, 1.1]),
            true_pareto=problem.true_pareto_front(100),
        )
        gd = result.history["gd"][-1]
        igd = result.history["igd"][-1]
        assert gd < 0.01, f"{problem.name}: GD={gd} >= 0.01"
        assert igd < 0.05, f"{problem.name}: IGD={igd} >= 0.05"
        # the returned front is non-empty and spans the trade-off
        front = result.pareto_front
        assert front.shape[0] >= 1
        assert np.ptp(front[:, 0]) > 0.1  # f1 spans a meaningful range


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
class TestRegistry:
    def test_get_optimizer_by_name(self):
        opt = get_multiobjective_optimizer("nsga2")
        assert isinstance(opt, NSGA2Optimizer)

    def test_get_optimizer_case_insensitive(self):
        opt = get_multiobjective_optimizer("NSGA2")
        assert isinstance(opt, NSGA2Optimizer)

    def test_get_optimizer_with_kwargs(self):
        opt = get_multiobjective_optimizer("nsga2", pop_size=50, n_gen=100)
        assert opt.pop_size == 50
        assert opt.n_gen == 100

    def test_unknown_optimizer_raises(self):
        with pytest.raises(KeyError):
            get_multiobjective_optimizer("does-not-exist")

    def test_registry_has_nsga2(self):
        assert "nsga2" in MULTI_OBJECTIVE_ALGORITHMS


# ---------------------------------------------------------------------------
# Domain-freeness
# ---------------------------------------------------------------------------
class TestDomainFree:
    def test_interface_source_has_no_domain_vocabulary(self):
        """The interface must not hardcode any domain term."""
        source = inspect.getsource(MultiObjectiveProblem)
        for term in ("ship", "hull", "resistance", "ice", "propeller"):
            assert term not in source.lower(), f"domain term {term!r} leaked"

    def test_synthetic_problem_runs_through_interface(self):
        """A synthetic (non-ship) problem uses the same generic path."""

        class MyProblem(MultiObjectiveProblem):
            def __init__(self):
                self.n_var = 2
                self.n_obj = 2
                self.name = "my_problem"
                self._lower = np.array([-5.0, -5.0])
                self._upper = np.array([5.0, 5.0])

            def evaluate(self, x):
                return np.array([x[0] ** 2, (x[1] - 1.0) ** 2])

            @property
            def lower(self):
                return self._lower

            @property
            def upper(self):
                return self._upper

        problem = MyProblem()
        opt = NSGA2Optimizer(pop_size=50, n_gen=100, seed=42)
        result = opt.optimize(problem)
        assert isinstance(result, MultiObjectiveResult)
        assert result.pareto_front.shape[1] == 2
        # both objectives are minimised -> front should approach (0, 0)
        assert np.min(np.linalg.norm(result.pareto_front, axis=1)) < 1.0
