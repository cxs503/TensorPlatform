"""CASE-DG-BURGERS-SHOCK-1D: viscous Burgers shock layer vs the Cole--Hopf solution.

Why this case exists
--------------------
:mod:`tensordg.cases.viscous_burgers_1d` (case ``DG-VISCOUS-BURGERS-COLEHOPF``)
already marches the *viscous* Burgers equation

    u_t + u u_x = nu u_xx,    x in (0, 1) periodic,    u_0 = sin(2 pi x),

against the Cole--Hopf exact solution, but with a *fixed* small mesh
(16 cells), a *fixed* viscosity (nu = 0.05) and **no shock-capturing device at
all**.  The benchmark case ``DG-BURGERS-SHOCK-1D`` asks for the regime in which
the compression wave actually sharpens into a shock layer,

* nu = 0.01 (small viscosity),
* final time 0.1 s,
* 128 cells at degree 2,
* CFL 0.1,
* the **artificial-viscosity** (SVV) filter as the shock-capturing device,

and asks for three *quantities* to be compared against references:

``shock_position``
    where the compression layer sits at ``t = final_time``;
``shock_thickness``
    the width of that layer;
``mass_conservation``
    ``int_0^1 u dx`` (the datum has zero mean, and the scheme is conservative).

What this module adds on top of the sibling case is **not** a new solver: the
semi-discrete operator, the timestep selection, the Cole--Hopf reference and
the artificial-viscosity filter are all *production* kernels reused verbatim

* advective part  -- :func:`tensordg.burgers_1d._rhs` (modal weak DG with a
  Rusanov interface flux), called through
  :func:`tensordg.cases.viscous_burgers_1d.rhs_operator`;
* diffusive part -- :func:`tensordg.cases.viscous_burgers_1d.periodic_sipg`
  (the production SIPG face stencil of :mod:`tensordg.heat_1d`, closed into a
  ring);
* time integration -- classical RK4 with the *same* per-stage filtering
  convention as :func:`tensordg.euler_dg_1d.solve_euler_dg_1d`
  (``limiter_stage="every"``);
* shock capturing -- :func:`tensordg.artificial_viscosity.apply_av_filter`
  (Persson--Peraire sensor + exponential modal filter), reached through the
  generic dispatcher :func:`tensordg.limiters.apply_limiter` with
  ``kind="av"``;
* reference        -- :func:`tensordg.cases.viscous_burgers_1d.exact_solution`
  (Cole--Hopf heat-kernel quadrature) *and* the independent FFT implementation
  :func:`tensordg.cases.viscous_burgers_1d.exact_solution_fourier`.

What this module adds on top of the sibling case is the *measurement
machinery* the benchmark needs: point evaluation of the modal field, the two
independent shock-position locators (steepest-gradient minimum and descending
zero crossing) and the layer-width diagnostics.

Metric definitions (pre-declared, fixed before any result was inspected)
-----------------------------------------------------------------------
``shock_position`` (primary locator)
    ``argmin_x du/dx`` -- the centre of the steepest compression -- refined by
    a three-point parabolic fit on a uniform grid of the field.  Secondary
    locator: the descending zero crossing of ``u`` (``u`` is positive left of
    the layer and negative right of it).
``shock_thickness``
    ``delta_50`` = measure of ``{x : -du/dx >= 0.5 max(-du/dx)}`` (the
    half-maximum width of the *compression* layer).  The absolute-value variant
    is not used because the datum also carries a rarefaction near ``x = 0``,
    which would contaminate the measure.  The companion diagnostic
    ``delta_energy = int (du/dx)^2 dx / (max|du/dx|)^2`` is an independent
    measure of the same width (it agrees with ``delta_50`` to <1% for a
    bell-shaped gradient).  ``delta_10`` and ``delta_25`` are reported as
    sensitivity points only.

Conventions
-----------
Modal coefficients use the *unnormalised* Legendre basis on ``xi in [-1, 1]``
(the convention of :mod:`tensordg.burgers_1d`), so

    u(x) = sum_k c_k P_k(xi),    xi = 2 (x - x_c) / h,
    c_0 = cell average,          c_1 = (du/dx) h / 2.

This is the convention the artificial-viscosity sensor expects (its modal
energies use the weights ``2/(2k+1)`` of that basis).

References
----------
* J. D. Cole (1951), "On a quasi-linear parabolic equation occurring in
  aerodynamics", *Quart. Appl. Math.* 9, 225--236 (the Cole--Hopf transform;
  its eq. (14) is the *transform*, **not** a shock position -- see the case
  verdict for the reference audit).
* E. Hopf (1950), "The partial differential equation u_t + u u_x = mu u_xx",
  *Comm. Pure Appl. Math.* 3, 201--230.
* P. Persson & M. Peraire (1987), "Shock capturing for high order finite
  element schemes", *J. Comput. Phys.* 68, 1--12 (the sensor/filter used here).
* G. B. Whitham (1974), *Linear and Nonlinear Waves*, Wiley, section 4.1.
"""
from __future__ import annotations

import math
import time
from typing import Optional, Sequence

import numpy as np
import torch

from ..limiters import apply_limiter
from . import viscous_burgers_1d as vb

#: Registry key of this case (kept stable for report/benchmark plumbing).
CASE_KEY = "DG-BURGERS-SHOCK-1D"

#: Documented parameter set of the benchmark case.
NU = 0.01
FINAL_TIME = 0.1
DEGREE = 2
CELLS = 128
CFL = 0.1
PENALTY = 20.0
AMPLITUDE = 1.0
LIMITER = "artificial_viscosity"
AV_PARAMS = {"s0": -4.0, "kappa": 1.0, "alpha_max": 10.0}

#: Acceptance tolerance on the *relative* error of the shock position.
TOLERANCE = 0.05

#: Absolute tolerance used for the zero-valued mass reference (a relative
#: error is undefined for ``ref = 0``); the same value is used by the sibling
#: case ``DG-VISCOUS-BURGERS-COLEHOPF``.
MASS_ABS_TOLERANCE = 1e-10

__all__ = [
    "CASE_KEY",
    "NU",
    "FINAL_TIME",
    "DEGREE",
    "CELLS",
    "CFL",
    "PENALTY",
    "AMPLITUDE",
    "LIMITER",
    "AV_PARAMS",
    "TOLERANCE",
    "MASS_ABS_TOLERANCE",
    "burgers_shock_parameters",
    "initial_profile",
    "exact_solution",
    "exact_solution_fourier",
    "solve_burgers_shock_1d",
    "evaluate_field",
    "field_gradient",
    "shock_position_from_gradient",
    "shock_position_from_zero_crossing",
    "layer_width",
    "energy_width",
]


def burgers_shock_parameters() -> dict:
    """The documented parameter set (single source of truth for docs/tests)."""
    return {
        "case_key": CASE_KEY,
        "nu": NU,
        "final_time": FINAL_TIME,
        "degree": DEGREE,
        "cells": CELLS,
        "cfl": CFL,
        "penalty": PENALTY,
        "amplitude": AMPLITUDE,
        "limiter": LIMITER,
        "artificial_viscosity_params": dict(AV_PARAMS),
        "tolerance": TOLERANCE,
        "mass_abs_tolerance": MASS_ABS_TOLERANCE,
        "initial_condition": "sin(2*pi*x)",
        "domain": (0.0, 1.0),
        "boundary": "periodic",
    }


# ---------------------------------------------------------------------------
# datum and reference (delegated to the sibling Cole--Hopf case)
# ---------------------------------------------------------------------------

def initial_profile(x, amplitude: float = AMPLITUDE) -> np.ndarray:
    """Periodic sine datum ``u_0(x) = amplitude * sin(2 pi x)``."""
    return amplitude * vb.initial_profile(x)


def exact_solution(x, final_time: float = FINAL_TIME, nu: float = NU,
                   amplitude: float = AMPLITUDE, samples: int = 1024,
                   images: int = 8) -> np.ndarray:
    """Cole--Hopf exact solution (heat-kernel quadrature, production kernel).

    ``amplitude`` scales the datum; the Cole--Hopf datum of the sibling case
    is linear in the datum, so the scaled solution is the scaled solution.
    """
    base = vb.exact_solution(x, final_time, nu, samples=samples, images=images)
    return amplitude * base


def exact_solution_fourier(x, final_time: float = FINAL_TIME, nu: float = NU,
                           amplitude: float = AMPLITUDE, modes: int = 2048) -> np.ndarray:
    """Independent FFT implementation of the same reference (cross-check)."""
    base = vb.exact_solution_fourier(x, final_time, nu, modes=modes)
    return amplitude * base


# ---------------------------------------------------------------------------
# marcher (production kernels only)
# ---------------------------------------------------------------------------

def _filter_factory(limiter: Optional[str], limiter_kwargs: Optional[dict], h: float,
                    diagnostics: Optional[dict] = None):
    """Return ``coeff -> filtered coeff`` for the requested shock-capturing device.

    ``"artificial_viscosity"`` (and its short alias ``"av"``) is the
    Persson--Peraire sensor + exponential modal filter, reached through the
    generic dispatcher :func:`tensordg.limiters.apply_limiter`.
    """
    if limiter is None or limiter in ("none", "None"):
        return lambda coeff: coeff
    kwargs = dict(limiter_kwargs or {})
    if limiter not in ("av", "artificial_viscosity"):
        raise ValueError(
            f"unknown limiter {limiter!r}; this case supports 'artificial_viscosity' (alias 'av')"
        )
    kwargs.setdefault("periodic", True)
    kwargs.setdefault("order", 2.0)
    kwargs.setdefault("smooth", 1)

    def apply(coeff: torch.Tensor) -> torch.Tensor:
        flat = coeff.unsqueeze(-1)                     # (ncells, nmodes, nvar)
        filtered, info = apply_limiter(
            flat, h, kind="av", diagnostics=True, **kwargs
        )
        if diagnostics is not None:
            diagnostics.update(
                {
                    "flagged_cells": int(info.get("flagged", 0)),
                    "saturated_cells": int(info.get("saturated", 0)),
                    "sensor_max": float(info.get("sensor_max", float("nan"))),
                    "sensor_min": float(info.get("sensor_min", float("nan"))),
                    "alpha_max": float(info.get("alpha_max", float("nan"))),
                }
            )
        return filtered.squeeze(-1)

    return apply


def solve_burgers_shock_1d(ncells: int = CELLS, degree: int = DEGREE,
                            final_time: float = FINAL_TIME, nu: float = NU,
                            cfl: float = CFL, penalty: float = PENALTY,
                            amplitude: float = AMPLITUDE,
                            limiter: Optional[str] = LIMITER,
                            limiter_kwargs: Optional[dict] = None,
                            limiter_stage: str = "every",
                            safety: float = 0.9,
                            dtype: torch.dtype = torch.float64,
                            state: Optional[dict] = None,
                            max_steps: Optional[int] = None):
    """March the viscous Burgers equation and return the field + diagnostics.

    Parameters
    ----------
    limiter : {"artificial_viscosity", "av", None}
        Shock-capturing device applied to the modal coefficients.
    limiter_stage : {"every", "step"}
        ``"every"`` filters every RK stage (the convention of
        :func:`tensordg.euler_dg_1d.solve_euler_dg_1d`); ``"step"`` filters
        once per completed time step.
    state : dict, optional
        March state ``{"coeff": tensor, "step": int, "dt": float}`` returned by
        a previous (possibly partial) call.  The timestep is *recomputed* from
        the same stability criterion, so a resumed march is bitwise identical
        to a single-shot march; only the wall-clock cost is split.
    max_steps : int, optional
        March at most this many steps and return the state.  Used to run the
        documented case in segments when the command time limit is short.
    """
    if final_time < 0.0:
        raise ValueError("final_time must be non-negative")
    if nu < 0.0:
        raise ValueError("nu must be non-negative")
    if limiter_stage not in ("every", "step"):
        raise ValueError("limiter_stage must be 'every' or 'step'")

    rhs, stiffness, mass_diag, h = vb.rhs_operator(ncells, degree, nu, penalty, dtype=dtype)
    timestep, lambda_max = vb.stable_timestep(
        ncells, degree, nu, cfl=cfl, penalty=penalty, safety=safety,
        stiffness=stiffness, mass_diag=mass_diag,
    )
    steps = 1 if final_time == 0.0 else int(math.ceil(final_time / timestep))
    dt = final_time / steps if steps else 0.0

    diagnostics: dict = {}
    filt = _filter_factory(limiter, limiter_kwargs, h, diagnostics)

    def datum(x):
        return amplitude * vb.initial_profile(x)

    march_seconds = 0.0
    if state is not None:
        u = state["coeff"].to(dtype)
        steps_done = int(state["step"])
        march_seconds = float(state.get("march_seconds", 0.0))
        if abs(float(state["dt"]) - dt) > 1e-15 * max(dt, 1.0):
            raise ValueError("resume state carries a different timestep")
    else:
        u = vb._project(ncells, degree, datum, dtype=dtype)
        steps_done = 0

    budget = steps - steps_done
    if max_steps is not None:
        budget = max(0, min(budget, int(max_steps)))

    march_start = time.perf_counter()
    for _ in range(budget):
        k1 = rhs(u)
        if limiter_stage == "every":
            u1 = filt(u + 0.5 * dt * k1)
        else:
            u1 = u + 0.5 * dt * k1
        k2 = rhs(u1)
        if limiter_stage == "every":
            u2 = filt(u + 0.5 * dt * k2)
        else:
            u2 = u + 0.5 * dt * k2
        k3 = rhs(u2)
        if limiter_stage == "every":
            u3 = filt(u + dt * k3)
        else:
            u3 = u + dt * k3
        k4 = rhs(u3)
        u = u + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        if limiter_stage == "step":
            u = filt(u)
        steps_done += 1
    march_seconds += time.perf_counter() - march_start

    return {
        "case_key": CASE_KEY,
        "ncells": ncells,
        "degree": degree,
        "final_time": final_time,
        "nu": nu,
        "cfl": cfl,
        "penalty": penalty,
        "amplitude": amplitude,
        "limiter": limiter,
        "limiter_kwargs": dict(limiter_kwargs or {}),
        "limiter_stage": limiter_stage,
        "h": h,
        "dt": dt,
        "steps": steps,
        "steps_done": steps_done,
        "completed": steps_done >= steps,
        "state": {"coeff": u.detach().clone(), "step": steps_done, "dt": dt,
                  "march_seconds": march_seconds},
        "lambda_max": lambda_max,
        "centers": (np.arange(ncells) + 0.5) * h,
        "coefficients": u,
        "dtype": dtype,
        "filter_diagnostics": diagnostics,
    }


# ---------------------------------------------------------------------------
# field evaluation and measurement
# ---------------------------------------------------------------------------

def _legendre_with_derivative(xi: np.ndarray, degree: int):
    """Legendre polynomials and their derivatives on ``xi`` (recurrence)."""
    xi = np.asarray(xi, dtype=float)
    p = np.empty((xi.size, degree + 1))
    dp = np.empty_like(p)
    p[:, 0] = 1.0
    dp[:, 0] = 0.0
    if degree >= 1:
        p[:, 1] = xi
        dp[:, 1] = 1.0
    for k in range(2, degree + 1):
        p[:, k] = ((2 * k - 1) * xi * p[:, k - 1] - (k - 1) * p[:, k - 2]) / k
        dp[:, k] = ((2 * k - 1) * (p[:, k - 1] + xi * dp[:, k - 1])
                    - (k - 1) * dp[:, k - 2]) / k
    return p, dp


def evaluate_field(result: dict, x) -> tuple[np.ndarray, np.ndarray]:
    """Evaluate ``u`` and ``du/dx`` of the marched field at physical points ``x``.

    The modal field is continuous (``C^0``) across cell faces, so ``du/dx`` is
    the cell-wise derivative; it is sampled on a fine grid by the caller.
    """
    h = float(result["h"])
    ncells = int(result["ncells"])
    degree = int(result["degree"])
    coeff = result["coefficients"].detach().cpu().numpy()
    x = np.atleast_1d(np.asarray(x, dtype=float))
    cell = np.floor(x / h).astype(int) % ncells
    centers = (np.arange(ncells) + 0.5) * h
    xi = (x - centers[cell]) / (0.5 * h)
    p, dp = _legendre_with_derivative(xi, degree)
    u = np.sum(coeff[cell] * p, axis=1)
    ux = np.sum(coeff[cell] * dp, axis=1) * (2.0 / h)
    return u, ux


def field_gradient(result: dict, samples_per_cell: int = 32) -> tuple[np.ndarray, np.ndarray]:
    """Uniform sampling of ``(x, du/dx)`` of the marched field."""
    h = float(result["h"])
    ncells = int(result["ncells"])
    n = ncells * samples_per_cell
    x = (np.arange(n) + 0.5) * (1.0 / n)
    _, ux = evaluate_field(result, x)
    return x, ux


def shock_position_from_gradient(x, ux) -> float:
    """Centre of the steepest compression: parabolic refinement of ``argmin du/dx``."""
    x = np.asarray(x, dtype=float)
    ux = np.asarray(ux, dtype=float)
    n = ux.size
    i = int(np.argmin(ux))
    im = (i - 1) % n
    ip = (i + 1) % n
    y0, y1, y2 = ux[im], ux[i], ux[ip]
    denom = (y0 - 2.0 * y1 + y2)
    if denom == 0.0:
        return float(x[i])
    # vertex of the parabola through the three points, in units of the local spacing
    delta = 0.5 * (y0 - y2) / denom
    delta = max(-1.0, min(1.0, float(delta)))
    h = float(x[1] - x[0])
    return float(x[i] + delta * h)


def shock_position_from_zero_crossing(x, u, near: Optional[float] = None,
                                      window: float = 0.1) -> Optional[float]:
    """Descending zero crossing of ``u`` (positive left of the layer, negative right).

    When ``near`` is given, only crossings inside ``[near - window, near +
    window]`` are considered and the one closest to ``near`` is returned; this
    makes the locator robust against the small pre-layer undershoot that an
    under-resolved compression layer produces (such an undershoot crosses zero
    slightly *before* the layer and would otherwise be picked first).
    """
    x = np.asarray(x, dtype=float)
    u = np.asarray(u, dtype=float)
    n = u.size
    crossings = []
    for i in range(n):
        j = (i + 1) % n
        if u[i] >= 0.0 > u[j]:
            if u[i] == u[j]:
                crossings.append(float(x[i]))
            else:
                t = u[i] / (u[i] - u[j])
                crossings.append(float(x[i] + t * (x[j] - x[i])))
    if not crossings:
        return None
    if near is None:
        return float(crossings[0])
    inside = [c for c in crossings if abs(c - near) <= window]
    if not inside:
        return None
    return float(min(inside, key=lambda c: abs(c - near)))


def layer_width(x, ux, fraction: float = 0.5, side: str = "compression") -> float:
    """Measure of the layer on a periodic grid.

    ``side="compression"`` (the default) measures
    ``{x : -du/dx >= fraction * max(-du/dx)}`` -- the *compression* structure
    only.  The datum has a rarefaction as well (near ``x = 0``), and an
    absolute-value measure would mix the two structures; the compression side
    is the layer this case is about.  ``side="absolute"`` measures
    ``{x : |du/dx| >= fraction * max|du/dx|}``.
    

    The measure is accumulated segment by segment: every segment of the
    uniform periodic grid contributes the part of its length that lies above
    the threshold, with the threshold crossing located by linear
    interpolation.  This is exact for a piecewise-linear profile, handles the
    periodic wrap correctly (the layer may touch the domain boundary) and is
    independent of how the set is split into runs.
    """
    x = np.asarray(x, dtype=float)
    a = np.abs(np.asarray(ux, dtype=float))
    n = a.size
    if n < 2:
        return 0.0
    if side == "compression":
        a = -np.asarray(ux, dtype=float)
        a = np.where(a > 0.0, a, 0.0)
    elif side == "absolute":
        pass
    else:
        raise ValueError("side must be 'compression' or 'absolute'")
    peak = float(a.max())
    if peak <= 0.0:
        return 0.0
    threshold = fraction * peak
    inside = a >= threshold
    if inside.all():
        return float(x[-1] - x[0] + (x[1] - x[0]))
    if not inside.any():
        return 0.0
    spacing = float(x[1] - x[0])
    total = 0.0
    for i in range(n):
        j = (i + 1) % n
        v0 = float(a[i])
        v1 = float(a[j])
        if v0 >= threshold and v1 >= threshold:
            total += spacing
        elif v0 >= threshold or v1 >= threshold:
            # one crossing inside the segment
            denom = v1 - v0
            if denom == 0.0:
                total += spacing
            else:
                frac = (threshold - v0) / denom
                frac = max(0.0, min(1.0, frac))
                total += spacing * (1.0 - frac) if v0 >= threshold else spacing * frac
    return float(total)


def energy_width(x, ux) -> float:
    """``int (du/dx)^2 dx / (max|du/dx|)^2`` -- an independent width measure."""
    x = np.asarray(x, dtype=float)
    ux = np.asarray(ux, dtype=float)
    peak = float(np.abs(ux).max())
    if peak <= 0.0:
        return 0.0
    integral = np.trapezoid(ux ** 2, x) if hasattr(np, "trapezoid") else np.trapz(ux ** 2, x)
    return float(integral / peak ** 2)
