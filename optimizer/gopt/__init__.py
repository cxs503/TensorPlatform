"""G-OPT — optimization library for the TensorPlatform ecosystem.

Domain-free optimization kernels + solver/gradient protocols:

``cmaes``       derivative-free CMA-ES (restarts, noise resampling, full
                termination-criterion set)
``neldermead``  simplex-based Nelder-Mead (gradient-free, bounded)
``slsqp``       own SLSQP (gradient callback + dense convex QP with active-set
                polish), for smooth constrained problems
``interfaces``  the standard "solver -> gradient function -> optimizer" adjoint
                protocol plus finite-difference / Taylor consistency audits
``multiobjective``  generic multi-objective interface (problem / result /
                optimizer contracts) with NSGA-II as the first implementation
``benchmarks``  reference problems with closed-form optima

Concrete physics is *injected*: see ``optimizer/gopt/cases/`` for a worked
example that plugs a resistance model into both optimizers through the same
protocol.
"""
from .cmaes import CMAESOptimizer, CMAESResult, minimize_cmaes
from .interfaces import (
    AdjointSolver,
    ConstraintSet,
    FunctionObjective,
    InjectedAdjointObjective,
    Objective,
    PrimalResult,
    adjoint_consistency_check,
    finite_difference_gradient,
)
from .multiobjective import (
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
from .neldermead import NelderMeadOptimizer, NelderMeadResult, minimize_neldermead
from .slsqp import SLSQPOptimizer, SLSQPResult, minimize_slsqp, solve_qp

__all__ = [
    "CMAESOptimizer",
    "CMAESResult",
    "minimize_cmaes",
    "NelderMeadOptimizer",
    "NelderMeadResult",
    "minimize_neldermead",
    "SLSQPOptimizer",
    "SLSQPResult",
    "minimize_slsqp",
    "solve_qp",
    "Objective",
    "FunctionObjective",
    "ConstraintSet",
    "AdjointSolver",
    "PrimalResult",
    "InjectedAdjointObjective",
    "finite_difference_gradient",
    "adjoint_consistency_check",
    # multi-objective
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

__version__ = "1.1.0"
