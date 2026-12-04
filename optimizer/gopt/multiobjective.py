"""Multi-objective optimization support for G-OPT (domain-free).

Generic multi-objective optimization interface:

* :class:`MultiObjectiveProblem` -- what a problem must provide
  (``n_var`` / ``n_obj`` / ``evaluate`` / ``lower`` / ``upper``).
* :class:`MultiObjectiveResult` -- what an optimizer returns (standardised
  Pareto front / set + convergence history + reproducibility hash).
* :class:`MultiObjectiveOptimizer` -- the abstract optimizer contract.
* :class:`NSGA2Optimizer` -- NSGA-II (Deb et al. 2002) implementation of the
  contract, wrapping the platform's existing ``optimizer/multiobjective``
  kernel so the interface stays thin and the kernel stays verified.
* :func:`get_multiobjective_optimizer` -- algorithm registry (by name).

The module is deliberately *domain free*: it only speaks about objective
vectors, box bounds and Pareto fronts.  Concrete physics is injected by
callers (see ``optimizer/gopt/cases/``), never hardcoded here.

Reference problems (ZDT family, Zitzler, Deb & Thiele 2000) are included so
the interface can be verified against closed-form Pareto fronts without any
domain content.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

import numpy as np

__all__ = [
    "MultiObjectiveProblem",
    "MultiObjectiveResult",
    "MultiObjectiveOptimizer",
    "NSGA2Optimizer",
    "get_multiobjective_optimizer",
    "MULTI_OBJECTIVE_ALGORITHMS",
    "ZDT1",
    "ZDT2",
    "ZDT3",
]


# ---------------------------------------------------------------------------
# Problem / result contracts
# ---------------------------------------------------------------------------
class MultiObjectiveProblem:
    """Generic multi-objective problem interface (domain-free).

    A problem is defined by:

    * ``n_var`` -- number of design variables,
    * ``n_obj`` -- number of objectives (all *minimised*),
    * ``evaluate(x)`` -- objective vector for a single solution ``x``,
    * ``lower`` / ``upper`` -- box bounds for each variable.

    Subclasses (or duck-typed objects) must provide these.  The interface is
    deliberately free of domain vocabulary; a domain layer injects its own
    objectives through the same protocol.
    """

    n_var: int = 0
    n_obj: int = 0
    name: str = "multiobjective_problem"

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        """Evaluate objectives for a single solution (1D -> 1D)."""
        raise NotImplementedError

    @property
    def lower(self) -> np.ndarray:
        """Lower bounds for each variable."""
        raise NotImplementedError

    @property
    def upper(self) -> np.ndarray:
        """Upper bounds for each variable."""
        raise NotImplementedError

    def constraints(self, x: np.ndarray) -> np.ndarray:
        """Return constraint values (``<= 0`` means satisfied).  Default: none."""
        return np.zeros(0)

    def __call__(self, x: np.ndarray) -> np.ndarray:
        return self.evaluate(x)


@dataclass
class MultiObjectiveResult:
    """Standardised result of a multi-objective optimisation.

    ``pareto_front`` / ``pareto_set`` are the non-dominated solutions in
    objective / decision space; ``history`` carries the per-generation
    convergence metrics (GD / IGD / hypervolume / spread); ``input_hash`` is
    the reproducibility anchor (same config + seed -> same hash).
    """

    pareto_front: np.ndarray
    pareto_set: np.ndarray
    n_evaluations: int
    wall_time_s: float
    history: Dict[str, List[float]]
    config: Dict[str, object]
    input_hash: str
    constraint_violation: Optional[np.ndarray] = None
    n_feasible: int = 0

    def to_dict(self) -> Dict[str, object]:
        """JSON-ready serialisation (for reports / audit chains)."""
        return {
            "pareto_front": self.pareto_front.tolist(),
            "pareto_set": self.pareto_set.tolist(),
            "n_evaluations": self.n_evaluations,
            "wall_time_s": self.wall_time_s,
            "history": {
                k: [
                    float(v)
                    if isinstance(v, (int, float, np.number))
                    else (v.tolist() if isinstance(v, np.ndarray) else v)
                    for v in vals
                ]
                for k, vals in self.history.items()
            },
            "config": self.config,
            "input_hash": self.input_hash,
            "constraint_violation": (
                self.constraint_violation.tolist()
                if self.constraint_violation is not None
                else None
            ),
            "n_feasible": self.n_feasible,
        }


# ---------------------------------------------------------------------------
# Optimizer contract
# ---------------------------------------------------------------------------
class MultiObjectiveOptimizer:
    """Abstract multi-objective optimizer interface (domain-free)."""

    name: str = "multiobjective_optimizer"

    def optimize(
        self, problem: MultiObjectiveProblem, **kwargs
    ) -> MultiObjectiveResult:
        """Run the optimizer on a problem and return a standardised result."""
        raise NotImplementedError


class NSGA2Optimizer(MultiObjectiveOptimizer):
    """NSGA-II multi-objective optimizer (Deb et al. 2002).

    Generic interface: works with any :class:`MultiObjectiveProblem`.  The
    kernel is the platform's existing ``optimizer/multiobjective/nsga2``
    implementation (fast non-dominated sort + crowding distance + SBX +
    polynomial mutation + ``(mu+lambda)`` elitist survival); this class only
    adapts the problem/result contracts so the interface stays uniform.
    """

    name = "nsga2"

    def __init__(
        self,
        pop_size: int = 100,
        n_gen: int = 200,
        crossover_prob: float = 0.9,
        crossover_eta: float = 20.0,
        mutation_prob: Optional[float] = None,
        mutation_eta: float = 20.0,
        seed: int = 42,
    ) -> None:
        self.pop_size = pop_size
        self.n_gen = n_gen
        self.crossover_prob = crossover_prob
        self.crossover_eta = crossover_eta
        self.mutation_prob = mutation_prob
        self.mutation_eta = mutation_eta
        self.seed = seed

    def optimize(
        self,
        problem: MultiObjectiveProblem,
        reference_point: Optional[np.ndarray] = None,
        true_pareto: Optional[np.ndarray] = None,
        verbose: bool = False,
        constraint_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None,
    ) -> MultiObjectiveResult:
        """Run NSGA-II on a multi-objective problem.

        ``reference_point`` / ``true_pareto`` are optional and only used for
        the convergence metrics (hypervolume / GD / IGD); ``constraint_fn``
        (``g(x) <= 0``) enables Deb's feasibility rule when the problem is
        constrained.
        """
        from optimizer.multiobjective.nsga2 import NSGA2

        n_var = int(problem.n_var)
        n_obj = int(problem.n_obj)
        lb = np.asarray(problem.lower, dtype=float)
        ub = np.asarray(problem.upper, dtype=float)

        nsga2 = NSGA2(
            n_var=n_var,
            n_obj=n_obj,
            pop_size=self.pop_size,
            n_gen=self.n_gen,
            crossover_prob=self.crossover_prob,
            crossover_eta=self.crossover_eta,
            mutation_prob=self.mutation_prob,
            mutation_eta=self.mutation_eta,
            seed=self.seed,
        )

        result = nsga2.optimize(
            objective_fn=problem.evaluate,
            lb=lb,
            ub=ub,
            reference_point=reference_point,
            true_pareto=true_pareto,
            verbose=verbose,
            constraint_fn=constraint_fn,
        )

        return MultiObjectiveResult(
            pareto_front=result["pareto_front"],
            pareto_set=result["pareto_set"],
            n_evaluations=self.pop_size * (self.n_gen + 1),
            wall_time_s=result["elapsed_seconds"],
            history=result["history"],
            config=result["config"],
            input_hash=result["input_hash"],
            constraint_violation=result["constraint_violation"],
            n_feasible=result["n_feasible"],
        )


# ---------------------------------------------------------------------------
# Algorithm registry
# ---------------------------------------------------------------------------
MULTI_OBJECTIVE_ALGORITHMS: Dict[str, Callable[..., MultiObjectiveOptimizer]] = {
    "nsga2": NSGA2Optimizer,
}


def get_multiobjective_optimizer(
    name: str, **kwargs
) -> MultiObjectiveOptimizer:
    """Look up a multi-objective optimizer by name (case-insensitive)."""
    key = name.lower()
    if key not in MULTI_OBJECTIVE_ALGORITHMS:
        raise KeyError(
            f"unknown multi-objective optimizer {name!r}; "
            f"known: {sorted(MULTI_OBJECTIVE_ALGORITHMS)}"
        )
    return MULTI_OBJECTIVE_ALGORITHMS[key](**kwargs)


# ---------------------------------------------------------------------------
# Reference problems (ZDT family, Zitzler, Deb & Thiele 2000)
# ---------------------------------------------------------------------------
class ZDT1(MultiObjectiveProblem):
    """ZDT1: convex Pareto front ``f2 = 1 - sqrt(f1)``."""

    def __init__(self, n_var: int = 30) -> None:
        self.n_var = n_var
        self.n_obj = 2
        self.name = "ZDT1"
        self._lower = np.zeros(n_var)
        self._upper = np.ones(n_var)

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        f1 = x[0]
        g = 1.0 + 9.0 * np.sum(x[1:]) / (self.n_var - 1)
        f2 = g * (1.0 - np.sqrt(f1 / g))
        return np.array([f1, f2])

    @property
    def lower(self) -> np.ndarray:
        return self._lower

    @property
    def upper(self) -> np.ndarray:
        return self._upper

    def true_pareto_front(self, n_points: int = 500) -> np.ndarray:
        f1 = np.linspace(0.0, 1.0, n_points)
        return np.column_stack([f1, 1.0 - np.sqrt(f1)])


class ZDT2(MultiObjectiveProblem):
    """ZDT2: concave Pareto front ``f2 = 1 - f1^2``."""

    def __init__(self, n_var: int = 30) -> None:
        self.n_var = n_var
        self.n_obj = 2
        self.name = "ZDT2"
        self._lower = np.zeros(n_var)
        self._upper = np.ones(n_var)

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        f1 = x[0]
        g = 1.0 + 9.0 * np.sum(x[1:]) / (self.n_var - 1)
        f2 = g * (1.0 - (f1 / g) ** 2)
        return np.array([f1, f2])

    @property
    def lower(self) -> np.ndarray:
        return self._lower

    @property
    def upper(self) -> np.ndarray:
        return self._upper

    def true_pareto_front(self, n_points: int = 500) -> np.ndarray:
        f1 = np.linspace(0.0, 1.0, n_points)
        return np.column_stack([f1, 1.0 - f1 ** 2])


class ZDT3(MultiObjectiveProblem):
    """ZDT3: disconnected Pareto front (5 arcs)."""

    def __init__(self, n_var: int = 30) -> None:
        self.n_var = n_var
        self.n_obj = 2
        self.name = "ZDT3"
        self._lower = np.zeros(n_var)
        self._upper = np.ones(n_var)

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        f1 = x[0]
        g = 1.0 + 9.0 * np.sum(x[1:]) / (self.n_var - 1)
        f2 = g * (
            1.0 - np.sqrt(f1 / g) - (f1 / g) * np.sin(10.0 * np.pi * f1)
        )
        return np.array([f1, f2])

    @property
    def lower(self) -> np.ndarray:
        return self._lower

    @property
    def upper(self) -> np.ndarray:
        return self._upper

    def true_pareto_front(self, n_points: int = 500) -> np.ndarray:
        """Generate the true (disconnected) Pareto front."""
        regions = [
            (0.0000, 0.0830),
            (0.1822, 0.2577),
            (0.4093, 0.4538),
            (0.6183, 0.6525),
            (0.8250, 0.8518),
        ]
        points = []
        for a, b in regions:
            f1 = np.linspace(a, b, n_points // len(regions))
            f2 = 1.0 - np.sqrt(f1) - f1 * np.sin(10.0 * np.pi * f1)
            points.append(np.column_stack([f1, f2]))
        return np.vstack(points)
