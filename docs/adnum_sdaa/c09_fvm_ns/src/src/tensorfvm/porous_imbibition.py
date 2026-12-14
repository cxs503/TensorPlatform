"""Conservative finite volumes for two-phase counter-current capillary imbibition.

The incompressible, horizontal, homogeneous, zero-total-flux limit of the two
Darcy equations is ``phi S_t = (D(S) S_x)_x`` with
``D = -k lambda_w lambda_n/(lambda_w + lambda_n) dp_c/dS``.  Both fluid
inventories are tracked, but pressure is eliminated analytically in this limit.
This module is not a general two-pressure or compressible soil-air solver.

The solver uses cell averages, a half-cell inlet distance, shared face fluxes,
backward Euler, and a damped Newton solve.  A tabulated Kirchhoff potential
``P(S) = integral D(s) ds`` supplies the flux ``-delta P/delta x``.  In
particular, averaging the zero endpoint diffusivities must not make a dry
column remain stationary.  No post-step saturation clipping or mass repair is
performed.  The independent similarity reference lives in verification, never
in this solver.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math

import torch


@dataclass(frozen=True)
class BrooksCoreyParameters:
    """SI parameters; defaults match the documented DuMux McWhorter example.

    ``krw = se**(3 + 2/lambda)`` and
    ``krn = (1-se)**2 * (1-se**(1 + 2/lambda))``.
    Equal phase densities/viscosities are an artificial verification fixture,
    not the physical properties of water and air.
    """

    permeability_m2: float = 1e-13
    porosity: float = 0.2
    entry_pressure_pa: float = 8000.0
    pore_size_index: float = 3.0
    residual_wetting: float = 0.2
    residual_nonwetting: float = 0.2
    wetting_viscosity_pa_s: float = 1e-3
    nonwetting_viscosity_pa_s: float = 1e-3
    wetting_density_kg_m3: float = 1000.0
    nonwetting_density_kg_m3: float = 1000.0

    def __post_init__(self):
        for name, value in vars(self).items():
            if not math.isfinite(value):
                raise ValueError(f"{name} must be finite")
        for name in ("permeability_m2", "entry_pressure_pa", "pore_size_index",
                     "wetting_viscosity_pa_s", "nonwetting_viscosity_pa_s",
                     "wetting_density_kg_m3", "nonwetting_density_kg_m3"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if not 0 < self.porosity < 1:
            raise ValueError("porosity must lie strictly between zero and one")
        if (self.residual_wetting < 0 or self.residual_nonwetting < 0
                or self.residual_wetting + self.residual_nonwetting >= 1):
            raise ValueError("residual saturations must be nonnegative and sum to < 1")

    @property
    def saturation_span(self) -> float:
        return 1.0 - self.residual_wetting - self.residual_nonwetting


def capillary_diffusivity(saturation: torch.Tensor,
                          parameters: BrooksCoreyParameters) -> torch.Tensor:
    """Two-phase diffusivity [m2/s], including intrinsic permeability.

    The endpoint-continuous expression analytically cancels the singular
    capillary derivative at residual wetting saturation.  No artificial floor
    is added to relative permeabilities or diffusivity.
    """
    p = parameters
    se = (saturation - p.residual_wetting) / p.saturation_span
    if (not bool(torch.isfinite(se).all()) or float(se.min()) < -1e-12
            or float(se.max()) > 1 + 1e-12):
        raise ValueError("saturation lies outside the physical Brooks--Corey interval")
    # Accommodate roundoff from the endpoint coordinate transformation only.
    se = se.clamp(0.0, 1.0)
    krw = se.pow(3.0 + 2.0 / p.pore_size_index)
    krn = (1.0 - se).square() * (1.0 - se.pow(1.0 + 2.0 / p.pore_size_index))
    return (p.permeability_m2 * p.entry_pressure_pa
            / (p.pore_size_index * p.saturation_span)
            * se.pow(2.0 + 1.0 / p.pore_size_index) * krn
            / (p.nonwetting_viscosity_pa_s * krw
               + p.wetting_viscosity_pa_s * krn))


@dataclass(frozen=True)
class ImbibitionConfig:
    cells: int = 200
    length_m: float = 2.0
    final_time_s: float = 3e6
    max_dt_s: float = 1000.0
    potential_points: int = 16385
    newton_tolerance: float = 1e-11
    newton_max_iterations: int = 35
    max_steps: int = 200000
    device: str = "cpu"

    def __post_init__(self):
        for name in ("cells", "potential_points", "newton_max_iterations", "max_steps"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.cells < 3 or self.potential_points < 257:
            raise ValueError("at least three cells and 257 potential points are required")
        for name in ("length_m", "final_time_s", "max_dt_s", "newton_tolerance"):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")


@dataclass
class ImbibitionResult:
    config: ImbibitionConfig
    parameters: BrooksCoreyParameters
    x_m: torch.Tensor
    wetting_saturation: torch.Tensor
    wetting_flux_m_s: torch.Tensor
    cumulative_wetting_inflow_m: float
    cumulative_nonwetting_inflow_m: float
    history: list[dict] = field(default_factory=list)
    rejected_steps: int = 0

    @property
    def nonwetting_saturation(self) -> torch.Tensor:
        return 1.0 - self.wetting_saturation

    @property
    def nonwetting_flux_m_s(self) -> torch.Tensor:
        return -self.wetting_flux_m_s


class _KirchhoffPotential:
    def __init__(self, parameters, points, device):
        self.p = parameters
        self.ds = parameters.saturation_span / (points - 1)
        s = torch.linspace(parameters.residual_wetting,
                           1 - parameters.residual_nonwetting, points,
                           dtype=torch.float64, device=device)
        d = capillary_diffusivity(s, parameters)
        self.max_diffusivity = float(d.max())
        self.potential = torch.cat((torch.zeros(1, dtype=s.dtype, device=s.device),
                                   torch.cumsum((d[:-1] + d[1:]) * (self.ds / 2), 0)))
        self.slopes = (self.potential[1:] - self.potential[:-1]) / self.ds

    def value_and_derivative(self, saturation):
        coordinate = (saturation - self.p.residual_wetting) / self.ds
        indices = coordinate.floor().long().clamp(0, len(self.slopes) - 1)
        value = self.potential[indices] + self.slopes[indices] * (
            saturation - self.p.residual_wetting - indices * self.ds)
        return value, self.slopes[indices]


def _tridiagonal(lower, diagonal, upper, rhs):
    """Parallel cyclic reduction in torch; zero lower[0] and upper[-1]."""
    a, b, c, d = lower.clone(), diagonal.clone(), upper.clone(), rhs.clone()
    stride, size = 1, len(b)
    while stride < size:
        alpha, beta = torch.zeros_like(b), torch.zeros_like(b)
        alpha[stride:] = -a[stride:] / b[:-stride]
        beta[:-stride] = -c[:-stride] / b[stride:]
        new_b, new_d = b.clone(), d.clone()
        new_a, new_c = torch.zeros_like(a), torch.zeros_like(c)
        new_b[stride:] += alpha[stride:] * c[:-stride]
        new_d[stride:] += alpha[stride:] * d[:-stride]
        new_a[stride:] = alpha[stride:] * a[:-stride]
        new_b[:-stride] += beta[:-stride] * a[stride:]
        new_d[:-stride] += beta[:-stride] * d[stride:]
        new_c[:-stride] = beta[:-stride] * c[stride:]
        a, b, c, d = new_a, new_b, new_c, new_d
        stride *= 2
    solution = d / b
    if not bool(torch.isfinite(solution).all()):
        raise RuntimeError("nonfinite tridiagonal Newton correction")
    return solution


def _fluxes(saturation, potential, dx):
    value, derivative = potential.value_and_derivative(saturation)
    faces = torch.zeros(len(saturation) + 1, dtype=saturation.dtype,
                        device=saturation.device)
    faces[0] = (potential.potential[-1] - value[0]) / (0.5 * dx)
    faces[1:-1] = (value[:-1] - value[1:]) / dx
    # The far boundary is sealed for each phase.  The non-wetting phase exits
    # through the inlet, with flux exactly -faces in this reduced formulation.
    return faces, derivative


def _implicit_step(old, dt, dx, potential, config):
    p = potential.p
    factor = dt / (p.porosity * dx)

    def residual(s):
        faces, derivative = _fluxes(s, potential, dx)
        return s - old + factor * (faces[1:] - faces[:-1]), faces, derivative

    s = old.clone()
    for iteration in range(config.newton_max_iterations):
        r, faces, derivative = residual(s)
        norm = float(r.abs().max())
        if norm <= config.newton_tolerance:
            return s, faces, iteration, norm
        scale = factor / dx
        diagonal = 1.0 + 2.0 * scale * derivative
        diagonal[0] = 1.0 + 3.0 * scale * derivative[0]
        diagonal[-1] = 1.0 + scale * derivative[-1]
        lower, upper = torch.zeros_like(s), torch.zeros_like(s)
        lower[1:] = -scale * derivative[:-1]
        upper[:-1] = -scale * derivative[1:]
        delta = _tridiagonal(lower, diagonal, upper, -r)
        # Bound the Newton search, not the accepted solution.  Corrections
        # below roundoff are ignored in the line-search step-length bound.
        significant = 32 * torch.finfo(s.dtype).eps * p.saturation_span
        positive, negative = delta > significant, delta < -significant
        alpha = 1.0
        if bool(positive.any()):
            alpha = min(alpha, 0.99 * float(((1 - p.residual_nonwetting
                                             - s[positive]) / delta[positive]).min()))
        if bool(negative.any()):
            alpha = min(alpha, 0.99 * float(((p.residual_wetting
                                             - s[negative]) / delta[negative]).min()))
        if not math.isfinite(alpha) or alpha <= 0:
            raise RuntimeError("Newton search cannot remain inside saturation bounds")
        for _ in range(45):
            trial = s + alpha * delta
            trial_norm = float(residual(trial)[0].abs().max())
            if (trial_norm <= config.newton_tolerance
                    or trial_norm <= (1 - 1e-4 * alpha) * norm):
                s = trial
                break
            alpha *= 0.5
        else:
            raise RuntimeError("capillary Newton line search did not converge")
    raise RuntimeError("capillary Newton iteration budget exhausted")


@torch.no_grad()
def solve_countercurrent(config: ImbibitionConfig | None = None,
                         parameters: BrooksCoreyParameters | None = None) -> ImbibitionResult:
    """Integrate the FV equations from uniform residual wetting saturation.

    All lengths and times use SI units.  Inlet wetting saturation is
    ``1 - residual_nonwetting``; both far-boundary fluxes are zero.
    A failed nonlinear step is retried at half dt without accepting or clipping
    its state.  History contains both phase inventories and boundary ledgers.
    """
    config = config or ImbibitionConfig()
    p = parameters or BrooksCoreyParameters()
    dx = config.length_m / config.cells
    potential = _KirchhoffPotential(p, config.potential_points, config.device)
    s = torch.full((config.cells,), p.residual_wetting,
                   dtype=torch.float64, device=config.device)
    x = (torch.arange(config.cells, dtype=s.dtype, device=s.device) + 0.5) * dx
    time_s = cumulative_w = cumulative_n = 0.0
    dt = min(config.max_dt_s, 0.05 * p.porosity * dx ** 2 / potential.max_diffusivity)
    rejected = 0
    history = []
    for _ in range(config.max_steps):
        dt = min(dt, config.final_time_s - time_s)
        if dt <= 1e-14 * config.final_time_s:
            break
        for _ in range(50):
            try:
                new, faces, iterations, nonlinear_residual = _implicit_step(
                    s, dt, dx, potential, config)
                break
            except RuntimeError:
                dt *= 0.5
                rejected += 1
                if dt < 1e-14 * config.final_time_s:
                    raise RuntimeError("capillary solve reached minimum time step") from None
        else:
            raise RuntimeError("capillary solve exhausted time-step retries")
        s = new
        time_s += dt
        cumulative_w += dt * float(faces[0] - faces[-1])
        cumulative_n += dt * float(-faces[0] + faces[-1])
        delta_w = float(p.porosity * dx * (s - p.residual_wetting).sum())
        delta_n = float(p.porosity * dx * ((1 - s) - (1 - p.residual_wetting)).sum())
        history.append(dict(time_s=time_s, dt_s=dt, newton_iterations=iterations,
                            nonlinear_residual=nonlinear_residual,
                            wetting_inventory_change_m=delta_w,
                            nonwetting_inventory_change_m=delta_n,
                            cumulative_wetting_inflow_m=cumulative_w,
                            cumulative_nonwetting_inflow_m=cumulative_n,
                            wetting_balance_error_m=delta_w - cumulative_w,
                            nonwetting_balance_error_m=delta_n - cumulative_n,
                            inlet_wetting_flux_m_s=float(faces[0]),
                            inlet_nonwetting_flux_m_s=float(-faces[0]),
                            saturation_min=float(s.min()), saturation_max=float(s.max())))
        dt = min(config.max_dt_s, dt * 1.4)
    if not history or abs(time_s - config.final_time_s) > 1e-12 * config.final_time_s:
        raise RuntimeError("capillary solve exhausted accepted-step budget")
    if (not bool(torch.isfinite(s).all()) or float(s.min()) < p.residual_wetting - 1e-12
            or float(s.max()) > 1 - p.residual_nonwetting + 1e-12):
        raise RuntimeError("accepted saturation is nonfinite or outside physical bounds")
    return ImbibitionResult(config, p, x, s, faces, cumulative_w, cumulative_n,
                            history, rejected)
