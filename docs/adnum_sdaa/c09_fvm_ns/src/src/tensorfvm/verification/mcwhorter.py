"""McWhorter--Sunada integral reference and FV verification campaign.

Reference: McWhorter & Sunada (1990), Water Resources Research 26, 399--413,
doi:10.1029/WR026i003p00399.  The zero-total-flux integral solution is evaluated
independently of the PyTorch time-dependent finite-volume solver.  It uses the
same physical parameters but neither its diffusivity implementation, potential
table, time integration, face fluxes, nor computed saturation field.

Default physical parameters and endpoint definitions follow the documented
DuMux counter-current example.  This is equation/discretization verification,
not experimental soil validation or a physical compressible-air test.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass
import math
from pathlib import Path
import platform
import subprocess
import time

import numpy as np
import scipy
from scipy.integrate import cumulative_trapezoid, trapezoid
import torch

from ..porous_imbibition import (BrooksCoreyParameters, ImbibitionConfig,
                                solve_countercurrent)
from .core import Metric, artifact_manifest, evaluate, sha, write_json

REFERENCES = [
    "https://doi.org/10.1029/WR026i003p00399",
    "https://dumux.org/docs/doxygen/master/benchmark-mcwhorter-sunada.html",
    "https://www.opengeosys.org/stable/docs/benchmarks/th2m/mcwhorter_interactive/",
]
ERROR_LIMIT = 0.03
BALANCE_LIMIT = 1e-8
TIME_SENSITIVITY_LIMIT = 0.005
REFERENCE_SENSITIVITY_LIMIT = 0.0005


def _reference_diffusivity(s, p):
    """Independent direct Brooks--Corey mobility/pressure expression."""
    se = (s - p.residual_wetting) / p.saturation_span
    out = np.zeros_like(s)
    interior = (se > 0) & (se < 1)
    e = se[interior]
    wet_mobility = e ** (3 + 2 / p.pore_size_index) / p.wetting_viscosity_pa_s
    nonwet_mobility = ((1 - e) ** 2 * (1 - e ** (1 + 2 / p.pore_size_index))
                      / p.nonwetting_viscosity_pa_s)
    pressure_derivative = (-p.entry_pressure_pa / (p.pore_size_index * p.saturation_span)
                           * e ** (-1 / p.pore_size_index - 1))
    out[interior] = (-p.permeability_m2 * wet_mobility * nonwet_mobility
                     / (wet_mobility + nonwet_mobility) * pressure_derivative)
    return out


def _reverse_integral(values, coordinates):
    return -cumulative_trapezoid(values[::-1], coordinates[::-1], initial=0)[::-1]


@dataclass
class SimilarityReference:
    parameters: BrooksCoreyParameters
    saturation: np.ndarray
    similarity_coordinate: np.ndarray
    flux_coefficient_m_sqrt_s: float
    iterations: int
    integral_residual: float

    def front_m(self, time_s):
        return float(self.similarity_coordinate[0] * math.sqrt(time_s))

    def imbibed_volume_m(self, time_s):
        return float(2 * self.flux_coefficient_m_sqrt_s * math.sqrt(time_s))

    def centroid_m(self, time_s):
        # Integration by parts: int xi (S-Si) dxi = 1/2 int xi(S)^2 dS.
        numerator = 0.5 * trapezoid(self.similarity_coordinate ** 2, self.saturation)
        denominator = 2 * self.flux_coefficient_m_sqrt_s / self.parameters.porosity
        return float(numerator / denominator * math.sqrt(time_s))

    def cell_averages(self, edges_m, time_s):
        """Integrate the piecewise-linear similarity profile over FV cells.

        A cell average is compared with a cell average, not a point sample of
        the sharply varying continuum profile at the inlet or wetting front.
        """
        edges = np.asarray(edges_m, dtype=float)
        if (edges.ndim != 1 or not np.isfinite(edges).all() or len(edges) < 2 or edges[0] < 0
                or np.any(np.diff(edges) <= 0) or not math.isfinite(time_s) or time_s <= 0):
            raise ValueError("positive time and increasing nonnegative edges are required")
        x = self.similarity_coordinate[::-1] * math.sqrt(time_s)
        excess = self.saturation[::-1] - self.parameters.residual_wetting
        # Repeated x values can arise only below floating-point resolution at
        # an endpoint; retain one value to keep interpolation well defined.
        unique = np.r_[True, np.diff(x) > 0]
        x, excess = x[unique], excess[unique]
        primitive = cumulative_trapezoid(excess, x, initial=0)
        indices = np.searchsorted(x, edges, side="right") - 1
        indices = np.clip(indices, 0, len(x) - 2)
        delta = np.minimum(edges, x[-1]) - x[indices]
        slope = np.diff(excess)[indices] / np.diff(x)[indices]
        integrated = primitive[indices] + excess[indices] * delta + 0.5 * slope * delta ** 2
        integrated[edges >= x[-1]] = primitive[-1]
        return self.parameters.residual_wetting + np.diff(integrated) / np.diff(edges)


def similarity_reference(parameters=None, points=8193, tolerance=1e-12,
                         max_iterations=2000):
    """Solve the independent, semi-infinite, zero-total-flux integral equation.

    With q_w = A F(S)/sqrt(t), F(Si)=0 and F(S0)=1,
    I(S)=int_S^S0 (v-S) D(v)/F(v) dv,
    F=1-I(S)/I(Si), A^2=phi I(Si)/2, xi=int_S^S0 D/F dv / A.
    The degenerating Brooks--Corey diffusivity makes D/F integrable at Si.
    No spatial finite-volume mesh or time stepping enters the reference.
    """
    p = parameters or BrooksCoreyParameters()
    if not isinstance(points, int) or points < 257:
        raise ValueError("reference requires at least 257 saturation quadrature points")
    if not math.isfinite(tolerance) or tolerance <= 0 or max_iterations < 1:
        raise ValueError("positive reference tolerance and iteration budget required")
    s = np.linspace(p.residual_wetting, 1 - p.residual_nonwetting, points)
    diffusivity = _reference_diffusivity(s, p)
    fractional_flux = (s - s[0]) / (s[-1] - s[0])
    for iteration in range(1, max_iterations + 1):
        if np.any(fractional_flux[1:] <= 0):
            raise RuntimeError("reference fractional flux lost positivity")
        integrand = np.zeros_like(s)
        integrand[1:] = diffusivity[1:] / fractional_flux[1:]
        j0 = _reverse_integral(integrand, s)
        integral = _reverse_integral(s * integrand, s) - s * j0
        if not np.isfinite(integral[0]) or integral[0] <= 0:
            raise RuntimeError("reference integral is not positive and finite")
        updated = 1 - integral / integral[0]
        updated[0], updated[-1] = 0.0, 1.0
        residual = float(np.max(np.abs(updated - fractional_flux)))
        fractional_flux = updated
        if residual < tolerance:
            break
    else:
        raise RuntimeError("McWhorter integral iteration did not converge")
    integrand = np.zeros_like(s)
    integrand[1:] = diffusivity[1:] / fractional_flux[1:]
    j0 = _reverse_integral(integrand, s)
    integral = _reverse_integral(s * integrand, s) - s * j0
    coefficient = math.sqrt(p.porosity * integral[0] / 2)
    xi = j0 / coefficient
    if np.any(np.diff(xi) > 1e-14) or not np.isfinite(xi).all():
        raise RuntimeError("reference profile is not monotone and finite")
    return SimilarityReference(p, s, xi, coefficient, iteration, residual)


def assess_solution(result, reference):
    """Physical comparisons normalized by newly imbibed fluid, not initial water."""
    c, p = result.config, result.parameters
    if p != reference.parameters:
        raise ValueError("solver and reference physical parameters must match")
    # Python max() can hide a NaN after its first item.  Validate every numeric
    # field used as evidence before reducing histories or computing any gates.
    fields = {"wetting_saturation": (result.wetting_saturation, c.cells),
              "x_m": (result.x_m, c.cells),
              "wetting_flux_m_s": (result.wetting_flux_m_s, c.cells + 1),
              "nonwetting_flux_m_s": (result.nonwetting_flux_m_s, c.cells + 1)}
    for name, (values, size) in fields.items():
        if values.shape != (size,) or not bool(torch.isfinite(values).all()):
            raise ValueError(f"nonfinite or malformed solution field: {name}")
    for name in ("cumulative_wetting_inflow_m", "cumulative_nonwetting_inflow_m"):
        if not math.isfinite(getattr(result, name)):
            raise ValueError(f"nonfinite boundary ledger: {name}")
    history_keys = ("time_s", "dt_s", "newton_iterations", "nonlinear_residual",
                    "wetting_inventory_change_m", "nonwetting_inventory_change_m",
                    "cumulative_wetting_inflow_m", "cumulative_nonwetting_inflow_m",
                    "wetting_balance_error_m", "nonwetting_balance_error_m",
                    "inlet_wetting_flux_m_s", "inlet_nonwetting_flux_m_s",
                    "saturation_min", "saturation_max")
    if not result.history:
        raise ValueError("nonempty finite solution history is required")
    previous_time = 0.0
    for index, record in enumerate(result.history):
        for name in history_keys:
            if name not in record or not math.isfinite(record[name]):
                raise ValueError(f"nonfinite or missing history[{index}].{name}")
        if (record["time_s"] <= previous_time or record["dt_s"] <= 0
                or record["dt_s"] > c.max_dt_s * (1 + 1e-12)
                or abs(record["time_s"] - previous_time - record["dt_s"])
                > 1e-12 * max(1.0, record["time_s"])):
            raise ValueError("history time steps are inconsistent or not increasing")
        previous_time = record["time_s"]
    if abs(previous_time - c.final_time_s) > 1e-12 * c.final_time_s:
        raise ValueError("history final time does not match the configured final time")
    dx = c.length_m / c.cells
    s = result.wetting_saturation.detach().cpu().numpy()
    x = result.x_m.detach().cpu().numpy()
    expected_x = (np.arange(c.cells) + 0.5) * dx
    if not np.allclose(x, expected_x, rtol=1e-12, atol=1e-14 * c.length_m):
        raise ValueError("solution coordinates do not match the configured uniform grid")
    expected = reference.cell_averages(np.linspace(0, c.length_m, c.cells + 1), c.final_time_s)
    excess_volume = p.porosity * dx * (s - p.residual_wetting)
    actual_volume = float(excess_volume.sum())
    actual_nonwetting_volume = float(p.porosity * dx
                                    * ((1 - s) - (1 - p.residual_wetting)).sum())
    reference_volume = reference.imbibed_volume_m(c.final_time_s)
    center = float(np.dot(x, excess_volume) / actual_volume)
    reference_center = reference.centroid_m(c.final_time_s)
    def balance(phase, inventory, cumulative):
        errors = [abs(inventory - cumulative),
                  abs(inventory - result.history[-1][f"{phase}_inventory_change_m"]),
                  abs(cumulative - result.history[-1][f"cumulative_{phase}_inflow_m"])]
        for h in result.history:
            errors.extend((abs(h[f"{phase}_balance_error_m"]),
                           abs(h[f"{phase}_inventory_change_m"]
                               - h[f"cumulative_{phase}_inflow_m"])))
        return max(errors) / reference_volume
    balance_w = balance("wetting", actual_volume, result.cumulative_wetting_inflow_m)
    balance_n = balance("nonwetting", actual_nonwetting_volume, result.cumulative_nonwetting_inflow_m)
    raw = dict(cells=c.cells, max_dt_s=c.max_dt_s, spacing_m=dx,
               accepted_steps=len(result.history), rejected_steps=result.rejected_steps,
               final_time_s=c.final_time_s, imbibed_volume_m=actual_volume,
               reference_imbibed_volume_m=reference_volume,
               centroid_m=center, reference_centroid_m=reference_center,
               reference_front_m=reference.front_m(c.final_time_s),
               profile_l1=float(p.porosity * dx * np.abs(s - expected).sum() / reference_volume),
               mass_relative_error=abs(actual_volume - reference_volume) / reference_volume,
               centroid_relative_error=abs(center - reference_center) / reference_center,
               wetting_balance_relative=balance_w, nonwetting_balance_relative=balance_n,
               wetting_mass_change_kg_m2=actual_volume * p.wetting_density_kg_m3,
               nonwetting_mass_change_kg_m2=actual_nonwetting_volume * p.nonwetting_density_kg_m3,
               wetting_boundary_mass_kg_m2=result.cumulative_wetting_inflow_m * p.wetting_density_kg_m3,
               nonwetting_boundary_mass_kg_m2=result.cumulative_nonwetting_inflow_m * p.nonwetting_density_kg_m3,
               total_flux_max_m_s=float((result.wetting_flux_m_s + result.nonwetting_flux_m_s).abs().max()),
               saturation_min=float(s.min()), saturation_max=float(s.max()),
               far_boundary_saturation_change=float(abs(s[-1] - p.residual_wetting)),
               nonlinear_residual_max=max(h["nonlinear_residual"] for h in result.history))
    metrics = [Metric(key, raw[key], ERROR_LIMIT, "relative to independent similarity reference")
               for key in ("profile_l1", "mass_relative_error", "centroid_relative_error")]
    metrics += [Metric(key, raw[key], BALANCE_LIMIT,
                       "phase inventory minus integrated signed boundary flux / reference imbibed volume")
                for key in ("wetting_balance_relative", "nonwetting_balance_relative")]
    metrics += [Metric("reference_front_fraction", raw["reference_front_m"] / c.length_m,
                       0.95, "semi-infinite reference must retain a margin to the sealed boundary"),
                Metric("far_boundary_saturation_change", raw["far_boundary_saturation_change"],
                       1e-8, "finite-domain solution must not reach the sealed boundary"),
                Metric("saturation_bound_violation", max(0, p.residual_wetting - float(s.min()),
                       float(s.max()) - (1 - p.residual_nonwetting)), 1e-12,
                       "no post-step clipping or mass repair"),
                Metric("nonlinear_residual_max", raw["nonlinear_residual_max"],
                       1e-9, "backward-Euler FV saturation residual")]
    raw["metrics"], raw["passed"] = evaluate(metrics)
    return raw, expected


def _source_provenance():
    package = Path(__file__).resolve().parents[1]
    root = package.parent.parent
    sources = {"src/tensorfvm/porous_imbibition.py": package / "porous_imbibition.py",
               "src/tensorfvm/verification/mcwhorter.py": Path(__file__),
               "src/tensorfvm/verification/core.py": package / "verification/core.py"}
    if (root / "pyproject.toml").is_file():
        sources["pyproject.toml"] = root / "pyproject.toml"
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, text=True,
                          capture_output=True, check=False)
    base_file = root / ".git/remote-base-sha"
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=root, text=True,
                           capture_output=True, check=False)
    return dict(python=platform.python_version(), torch=torch.__version__, numpy=np.__version__,
                scipy=scipy.__version__, git_dirty=bool(dirty.stdout.strip()),
                device="cpu", torch_threads=torch.get_num_threads(),
                local_git_head=head.stdout.strip() if head.returncode == 0 else None,
                remote_base_sha=base_file.read_text().strip() if base_file.is_file() else None,
                source_sha256={name: sha(path) for name, path in sources.items()})


def run_study(output, cells=(100, 200, 400), max_dt_s=1000.0,
              final_time_s=3e6, length_m=2.0, reference_points=8193):
    """Run three grids, an independent reference refinement and dt halving."""
    if len(cells) < 3 or any(a >= b for a, b in zip(cells, cells[1:])):
        raise ValueError("at least three strictly increasing cell counts are required")
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output directory must be empty to prevent stale benchmark evidence")
    output.mkdir(parents=True, exist_ok=True)
    p = BrooksCoreyParameters()
    reference = similarity_reference(p, points=reference_points)
    reference_fine = similarity_reference(p, points=2 * reference_points - 1)
    rows, solutions, reference_profiles = [], [], []
    for n in cells:
        started = time.perf_counter()
        result = solve_countercurrent(ImbibitionConfig(cells=n, max_dt_s=max_dt_s,
            final_time_s=final_time_s, length_m=length_m), p)
        row, expected = assess_solution(result, reference_fine)
        row["wall_time_s"] = time.perf_counter() - started
        rows.append(row)
        solutions.append(result)
        reference_profiles.append(expected)
        write_json(output / f"history_n{n}.json", result.history)
        np.savetxt(output / f"profile_n{n}.csv", np.column_stack((
            result.x_m.cpu().numpy(), result.wetting_saturation.cpu().numpy(), expected)),
            delimiter=",", header="x_m,finite_volume_cell_average,reference_cell_average", comments="")
    finest = solutions[-1]
    started = time.perf_counter()
    smaller_dt = solve_countercurrent(ImbibitionConfig(cells=cells[-1], max_dt_s=max_dt_s / 2,
        final_time_s=final_time_s, length_m=length_m), p)
    time_row, time_expected = assess_solution(smaller_dt, reference_fine)
    time_row["wall_time_s"] = time.perf_counter() - started
    write_json(output / "history_dt_half.json", smaller_dt.history)
    np.savetxt(output / "profile_dt_half.csv", np.column_stack((
        smaller_dt.x_m.cpu().numpy(), smaller_dt.wetting_saturation.cpu().numpy(), time_expected)),
        delimiter=",", header="x_m,finite_volume_cell_average,reference_cell_average", comments="")
    ref_volume = reference_fine.imbibed_volume_m(final_time_s)
    fine_dx = length_m / cells[-1]
    time_difference = float(p.porosity * fine_dx * (finest.wetting_saturation
                             - smaller_dt.wetting_saturation).abs().sum() / ref_volume)
    edges = np.linspace(0, length_m, cells[-1] + 1)
    reference_difference = float(p.porosity * fine_dx * np.abs(
        reference.cell_averages(edges, final_time_s)
        - reference_fine.cell_averages(edges, final_time_s)).sum() / ref_volume)
    grid_improves = all(a["profile_l1"] > b["profile_l1"] for a, b in zip(rows, rows[1:]))
    campaign_metrics, campaign_passed = evaluate([
        Metric("dt_halving_profile_change", time_difference, TIME_SENSITIVITY_LIMIT,
               "same finest mesh; halve the maximum accepted time step"),
        Metric("reference_refinement_change", reference_difference, REFERENCE_SENSITIVITY_LIMIT,
               "double saturation quadrature resolution independently of FV grids"),
        Metric("grid_nonmonotonic", float(not grid_improves), 0.5,
               "profile L1 error must decrease on all three fixed-dt meshes")])
    report = dict(schema="tensorfvm.mcwhorter.v1", evidence_level="equation_discretization_verification",
        passed=bool(rows[-1]["passed"] and time_row["passed"] and campaign_passed),
        parameters=asdict(p), length_m=length_m, final_time_s=final_time_s,
        reference=dict(kind="independent semi-analytical integral solution", urls=REFERENCES,
                       points=2 * reference_points - 1, iterations=reference_fine.iterations,
                       residual=reference_fine.integral_residual,
                       flux_coefficient_m_sqrt_s=reference_fine.flux_coefficient_m_sqrt_s),
        solver="PyTorch cell-average FV, Kirchhoff flux, backward Euler, damped Newton",
        solver_configs=[asdict(result.config) for result in solutions],
        time_refinement_config=asdict(smaller_dt.config),
        provenance=_source_provenance(), rows=rows, time_refinement=time_row,
        campaign_metrics=campaign_metrics,
        limitations=["Incompressible, horizontal, homogeneous, isothermal, zero total Darcy flux.",
                     "Phase pressures are eliminated; this is not a general two-pressure solver.",
                     "Artificial equal-density/equal-viscosity fluids, not physical water-air properties.",
                     "No gas equation of state, entrapped-air dynamics, hysteresis, evaporation, or deformation.",
                     "Agreement with this mathematical reference is not soil experimental validation."])
    write_json(output / "summary.json", report)
    with (output / "convergence.csv").open("w", newline="") as stream:
        fields = ["cells", "max_dt_s", "profile_l1", "mass_relative_error",
                  "centroid_relative_error", "wetting_balance_relative", "nonwetting_balance_relative"]
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows + [time_row])
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.1), constrained_layout=True)
    for result, row, expected in zip(solutions, rows, reference_profiles):
        axes[0].plot(result.x_m.cpu(), result.wetting_saturation.cpu(), label=f"FV {row['cells']} cells")
    xx = reference_fine.similarity_coordinate[::-1] * math.sqrt(final_time_s)
    axes[0].plot(xx, reference_fine.saturation[::-1], "k--", lw=1.4, label="Integral reference")
    axes[0].set(xlabel="Distance [m]", ylabel="Wetting saturation", xlim=(0, length_m))
    axes[0].legend(fontsize=8)
    for key, label in [("profile_l1", "Profile L1"), ("mass_relative_error", "Imbibed volume"),
                       ("centroid_relative_error", "Centroid")]:
        axes[1].loglog(cells, [r[key] for r in rows], "o-", label=label)
    axes[1].axhline(ERROR_LIMIT, color="grey", ls=":", label="3% verification gate")
    axes[1].set(xlabel="Cell count (fixed maximum dt)", ylabel="Relative error")
    axes[1].legend(fontsize=8)
    fig.savefig(output / "mcwhorter_verification.png", dpi=180)
    plt.close(fig)
    write_json(output / "manifest.json", artifact_manifest(output))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/mcwhorter"))
    parser.add_argument("--cells", type=int, nargs="+", default=[100, 200, 400])
    parser.add_argument("--max-dt-s", type=float, default=1000.0)
    parser.add_argument("--final-time-s", type=float, default=3e6)
    parser.add_argument("--length-m", type=float, default=2.0)
    parser.add_argument("--reference-points", type=int, default=8193)
    args = parser.parse_args(argv)
    torch.set_num_threads(1)
    report = run_study(args.output, tuple(args.cells), args.max_dt_s,
                       args.final_time_s, args.length_m, args.reference_points)
    for row in report["rows"] + [report["time_refinement"]]:
        print(f"N={row['cells']:4d} dt<={row['max_dt_s']:g} s "
              f"L1={row['profile_l1']:.6g} mass={row['mass_relative_error']:.6g} "
              f"centroid={row['centroid_relative_error']:.6g} "
              f"balance={row['wetting_balance_relative']:.3e}")
    print(f"Verification {'PASS' if report['passed'] else 'FAIL'}: {args.output / 'summary.json'}")
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
