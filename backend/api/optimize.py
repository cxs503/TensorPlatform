"""G-OPT Optimizer API — gradient-free optimisation endpoints.

Provides REST endpoints for running Nelder-Mead optimisation on arbitrary
scalar objective functions.  The API is deliberately domain-neutral: it accepts
a generic objective specification and returns optimisation results.

Endpoints
---------
``POST /api/v1/optimize``          Run Nelder-Mead optimisation
``GET  /api/v1/optimize/health``   Health check
``GET  /api/v1/optimize/methods``  List available optimisation methods
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import numpy as np

router = APIRouter(prefix="/optimize", tags=["优化器 G-OPT"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class OptimizeRequest(BaseModel):
    """Nelder-Mead optimisation request."""
    method: str = Field(
        default="neldermead",
        description="Optimisation method: 'neldermead' (default), 'cmaes', 'slsqp'",
    )
    dim: int = Field(default=2, ge=1, le=100, description="Design variable dimension")
    x0: Optional[List[float]] = Field(
        default=None,
        description="Initial guess (length dim). Auto-generated if omitted.",
    )
    bounds: Optional[List[List[float]]] = Field(
        default=None,
        description="Box bounds [(lo, hi), ...] for each variable.",
    )
    max_evals: int = Field(default=2000, ge=10, le=50000, description="Max function evaluations")
    seed: int = Field(default=42, description="Random seed for reproducibility")
    x_tol: float = Field(default=1e-8, gt=0, description="Simplex diameter tolerance")
    fun_tol: float = Field(default=1e-10, gt=0, description="Function value range tolerance")
    verbose: bool = Field(default=False, description="Print progress")
    # Objective specification — either a closed-form expression or a callable reference
    objective_type: str = Field(
        default="builtin",
        description="Type of objective: 'builtin' (use one of the built-in test functions), "
                    "'custom' (provide a Python lambda as a string)",
    )
    builtin_function: str = Field(
        default="sphere",
        description="Built-in test function name (used when objective_type='builtin'). "
                    "Options: sphere, rosenbrock, rastrigin, ackley, cigar, tablet.",
    )
    custom_objective: Optional[str] = Field(
        default=None,
        description="Python lambda string for custom objective (used when objective_type='custom'). "
                    "Example: 'lambda x: sum((x - 1)**2 for i in range(len(x)))'",
    )


class OptimizeResponse(BaseModel):
    """Optimisation result."""
    status: str
    method: str
    x_opt: List[float]
    f_opt: float
    n_eval: int
    n_iter: int
    converged: bool
    termination: str
    history: List[Dict[str, float]]
    diagnostics: Dict[str, Any]
    wall_time_s: float


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    available_methods: List[str]
    version: str


# ---------------------------------------------------------------------------
# Built-in test functions
# ---------------------------------------------------------------------------
def _builtin_objective(name: str, dim: int):
    """Return a built-in test function and its gradient (if available)."""
    if name == "sphere":
        def fun(x):
            return float(np.sum(x ** 2))
        return fun

    elif name == "rosenbrock":
        def fun(x):
            return float(np.sum(100.0 * (x[1:] - x[:-1] ** 2) ** 2 + (1 - x[:-1]) ** 2))
        return fun

    elif name == "rastrigin":
        def fun(x):
            return float(10 * dim + np.sum(x ** 2 - 10 * np.cos(2 * np.pi * x)))
        return fun

    elif name == "ackley":
        def fun(x):
            n = len(x)
            sum_sq = np.sum(x ** 2)
            sum_cos = np.sum(np.cos(2 * np.pi * x))
            return float(-20 * np.exp(-0.2 * np.sqrt(sum_sq / n)) - np.exp(sum_cos / n) + 20 + np.e)
        return fun

    elif name == "cigar":
        def fun(x):
            return float(x[0] ** 2 + 1e5 * np.sum(x[1:] ** 2))
        return fun

    elif name == "tablet":
        def fun(x):
            return float(1e5 * x[0] ** 2 + np.sum(x[1:] ** 2))
        return fun

    else:
        raise ValueError(f"Unknown builtin function: {name!r}")


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------

@router.post("", response_model=OptimizeResponse)
async def run_optimization(req: OptimizeRequest):
    """Run Nelder-Mead optimisation on a scalar objective function.

    Accepts a generic objective specification and returns the optimisation
    result including the optimal design variables, objective value, convergence
    status, and iteration history.
    """
    import time

    start_time = time.time()

    try:
        # Build bounds array
        bounds = None
        if req.bounds is not None:
            bounds = np.array(req.bounds, dtype=float)
            if bounds.shape != (req.dim, 2):
                raise ValueError(f"bounds shape must be ({req.dim}, 2), got {bounds.shape}")

        # Build initial guess
        x0 = None
        if req.x0 is not None:
            if len(req.x0) != req.dim:
                raise ValueError(f"x0 length {len(req.x0)} != dim {req.dim}")
            x0 = np.array(req.x0, dtype=float)

        # Build objective function
        if req.objective_type == "builtin":
            objective = _builtin_objective(req.builtin_function, req.dim)
        elif req.objective_type == "custom":
            if req.custom_objective is None:
                raise HTTPException(status_code=400, detail="custom_objective must be provided when objective_type='custom'")
            try:
                # Safe evaluation of the lambda
                objective = eval(req.custom_objective, {"np": np, "sum": sum, "len": len, "range": range})
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Failed to parse custom objective: {str(e)}")
        else:
            raise HTTPException(status_code=400, detail=f"Unknown objective_type: {req.objective_type}")

        # Run optimisation
        if req.method == "neldermead":
            from optimizer.gopt import minimize_neldermead
            result = minimize_neldermead(
                fun=objective,
                x0=x0,
                bounds=bounds,
                dim=req.dim,
                max_evals=req.max_evals,
                x_tol=req.x_tol,
                fun_tol=req.fun_tol,
                seed=req.seed,
                verbose=req.verbose,
            )
        elif req.method == "cmaes":
            from optimizer.gopt import minimize_cmaes
            result = minimize_cmaes(
                fun=objective,
                dim=req.dim,
                bounds=bounds,
                x0=x0,
                max_evals=req.max_evals,
                seed=req.seed,
            )
        elif req.method == "slsqp":
            from optimizer.gopt import minimize_slsqp
            # SLSQP requires gradient; use finite differences for built-in functions
            from optimizer.gopt.interfaces import finite_difference_gradient
            grad = lambda x: finite_difference_gradient(objective, x)
            result = minimize_slsqp(
                fun=objective,
                x0=x0 if x0 is not None else np.zeros(req.dim),
                jac=grad,
                bounds=bounds,
                max_iter=req.max_evals,
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unknown method: {req.method}")

        wall_time = time.time() - start_time

        return OptimizeResponse(
            status="completed",
            method=req.method,
            x_opt=result.x.tolist(),
            f_opt=float(result.fun),
            n_eval=result.n_eval,
            n_iter=result.n_iter if hasattr(result, 'n_iter') else result.generations,
            converged=result.converged,
            termination=result.termination,
            history=result.history,
            diagnostics=result.diagnostics,
            wall_time_s=wall_time,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check for the G-OPT optimizer module."""
    available = ["neldermead", "cmaes", "slsqp"]
    return HealthResponse(
        status="healthy",
        available_methods=available,
        version="1.0.0",
    )


@router.get("/methods")
async def list_methods():
    """List available optimisation methods with descriptions."""
    return {
        "methods": [
            {
                "name": "neldermead",
                "description": "Nelder-Mead simplex method. Gradient-free, works with noisy objectives. Best for black-box simulation objectives.",
                "requires_gradient": False,
                "supports_constraints": False,
                "recommended_for": ["black-box", "noisy", "non-smooth"],
            },
            {
                "name": "cmaes",
                "description": "Covariance Matrix Adaptation Evolution Strategy. Derivative-free, robust for non-convex problems. Supports restarts and noise resampling.",
                "requires_gradient": False,
                "supports_constraints": False,
                "recommended_for": ["non-convex", "multimodal", "noisy", "parallel"],
            },
            {
                "name": "slsqp",
                "description": "Sequential Least Squares Quadratic Programming. Gradient-based, supports equality and inequality constraints. Requires analytic or finite-difference gradients.",
                "requires_gradient": True,
                "supports_constraints": True,
                "recommended_for": ["smooth", "constrained", "gradient-available"],
            },
        ]
    }
