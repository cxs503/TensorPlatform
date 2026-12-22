"""Design of Experiments (DoE) & Parameter Scanning Engine — platform-level, zero domain semantics.

Supports:
  - DOE Designers: full-factorial, fractional-factorial, orthogonal (Taguchi), LHS, Sobol
  - Scanning Executor: local or cluster-parallel execution of target functions
  - Convergence Study: Richardson extrapolation + GCI (Grid Convergence Index)
  - Result Aggregation: standardized JSON output with schema validation
  - Uncertainty Propagation: Monte Carlo from input uncertainty to output confidence intervals

All parameter names, ranges, and constraints are generic; no domain-specific terminology.
"""
from __future__ import annotations

import json
import math
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ParameterSpec:
    """A single experimental parameter."""
    name: str
    low: float
    high: float
    discrete_values: Optional[List[float]] = None

    def __post_init__(self):
        if self.discrete_values is not None:
            if len(self.discrete_values) < 2:
                raise ValueError(f"Parameter {self.name}: discrete_values needs ≥2 entries")
        elif self.high < self.low:
            raise ValueError(f"Parameter {self.name}: high ({self.high}) must be >= low ({self.low})")


@dataclass
class DesignResult:
    """Output of a DoE generator."""
    design_name: str
    points: np.ndarray  # shape (n_runs, n_params), physical units
    parameter_names: List[str]
    specs: List[ParameterSpec] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ScanResult:
    """Result of scanning a design against a target function."""
    design_name: str
    points: np.ndarray
    results: np.ndarray  # shape (n_runs,)
    parameter_names: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GCIResult:
    """Grid Convergence Index result."""
    param_name: str
    grid_ratios: List[float]
    p_values: List[float]
    order_of_convergence: float
    extrapolated_value: float
    gci_values: List[float]
    is_converged: bool
    gci_threshold: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UQResult:
    """Uncertainty Quantification result."""
    method: str
    mean: float
    std: float
    ci_lower: float
    ci_upper: float
    samples: int
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AggregatedReport:
    """Standardized output for DOE scan."""
    design_name: str
    parameter_names: List[str]
    n_runs: int
    results: List[Dict[str, Any]]
    gci_info: Optional[Dict[str, Any]] = None
    uq_info: Optional[Dict[str, Any]] = None
    schema_version: str = "1.0"


# ---------------------------------------------------------------------------
# Utility: coding / decoding
# ---------------------------------------------------------------------------

def _code_value(value: float, low: float, high: float) -> float:
    return 2.0 * (value - low) / (high - low) - 1.0


def _decode_value(coded: float, low: float, high: float) -> float:
    return low + 0.5 * (coded + 1.0) * (high - low)


# ---------------------------------------------------------------------------
# DOE Design Generators
# ---------------------------------------------------------------------------

def _generate_full_factorial(specs: List[ParameterSpec], n_levels: int = 2) -> np.ndarray:
    grids = []
    for sp in specs:
        if sp.discrete_values is not None:
            grids.append(sp.discrete_values)
        else:
            grids.append(np.linspace(sp.low, sp.high, n_levels).tolist())
    from itertools import product
    return np.array(list(product(*grids)), dtype=float)


def _generate_lhs(specs: List[ParameterSpec], n_samples: int = 10, seed: int = 42) -> np.ndarray:
    """Latin Hypercube Sampling."""
    rng = np.random.RandomState(seed)
    n_params = len(specs)
    points = np.zeros((n_samples, n_params))
    for j, sp in enumerate(specs):
        if sp.discrete_values is not None:
            vals = list(sp.discrete_values)
            if len(vals) >= n_samples:
                points[:, j] = rng.choice(vals, size=n_samples, replace=False)
            else:
                points[:, j] = rng.choice(vals, size=n_samples, replace=True)
        else:
            intervals = np.linspace(sp.low, sp.high, n_samples + 1)
            for i in range(n_samples):
                points[i, j] = rng.uniform(intervals[i], intervals[i + 1])
            rng.shuffle(points[:, j])
    return points


def _generate_sobol(specs: List[ParameterSpec], n_samples: int = 10, seed: int = 42) -> np.ndarray:
    """Sobol quasi-random sequence."""
    try:
        from scipy.stats import qmc
        rng = np.random.RandomState(seed)
        sampler = qmc.Sobol(d=len(specs), seed=rng)
        raw = sampler.random(n=n_samples)
        points = np.zeros((n_samples, len(specs)))
        for j, sp in enumerate(specs):
            if sp.discrete_values is not None:
                vals = list(sp.discrete_values)
                points[:, j] = np.interp(raw[:, j], [0, 1], [vals[0], vals[-1]])
                points[:, j] = np.round(points[:, j], decimals=6)
            else:
                points[:, j] = np.interp(raw[:, j], [0, 1], [sp.low, sp.high])
        return points
    except ImportError:
        return _generate_lhs(specs, n_samples, seed)


def _generate_orthogonal_taguchi(specs: List[ParameterSpec], seed: int = 42) -> np.ndarray:
    """Generate Taguchi orthogonal array L9(3^4).
    Uses coded values [-1, 0, +1] for orthogonality check.
    """
    k = len(specs)
    rng = np.random.RandomState(seed)
    
    if k <= 4:
        # L9(3^4) orthogonal array in coded space [-1, 0, +1]
        L9_coded = np.array([
            [-1, -1, -1, -1],
            [-1,  0,  0,  0],
            [-1,  1,  1,  1],
            [ 0, -1,  0,  1],
            [ 0,  0,  1, -1],
            [ 0,  1, -1,  0],
            [ 1, -1,  1,  0],
            [ 1,  0, -1,  1],
            [ 1,  1,  0, -1],
        ], dtype=float)
        
        points = np.zeros((9, k))
        for j in range(k):
            sp = specs[j]
            if sp.discrete_values is not None:
                vals = sp.discrete_values
                for i in range(9):
                    level = int(L9_coded[i, j] + 1)  # map -1,0,1 -> 0,1,2
                    points[i, j] = vals[level]
            else:
                levels = np.linspace(sp.low, sp.high, 4)[1:]  # 3 levels
                for i in range(9):
                    level = int(L9_coded[i, j] + 1)
                    points[i, j] = levels[level]
        return points
    else:
        return _generate_full_factorial(specs, n_levels=3)


def generate_design(design_type: str, specs: List[ParameterSpec],
                    n_samples: int = 10, n_levels: int = 2, seed: int = 42) -> DesignResult:
    """Generate a DOE design matrix."""
    design_type = design_type.lower().replace(" ", "_")
    
    if design_type in ("full_factorial", "full_factorial_2level", "full_factorial_3level"):
        points = _generate_full_factorial(specs, n_levels)
        name = f"full_factorial_{n_levels}level"
    elif design_type in ("fractional_factorial", "ff", "frac_factorial"):
        full = _generate_full_factorial(specs, n_levels)
        target = max(2, len(full) // 2)
        rng = np.random.RandomState(seed)
        indices = rng.choice(len(full), size=target, replace=False)
        points = full[indices]
        name = "fractional_factorial"
    elif design_type in ("orthogonal", "taguchi", "orthogonal_taguchi"):
        points = _generate_orthogonal_taguchi(specs, seed)
        name = "orthogonal_taguchi"
    elif design_type in ("lhs", "latin_hypercube", "latin"):
        points = _generate_lhs(specs, n_samples, seed)
        name = "lhs"
    elif design_type in ("sobol", "sobol_sequence", "quasi_random"):
        points = _generate_sobol(specs, n_samples, seed)
        name = "sobol"
    else:
        raise ValueError(f"Unknown design type: {design_type}")
    
    return DesignResult(
        design_name=name,
        points=points,
        parameter_names=[s.name for s in specs],
        specs=specs,
        metadata={"n_runs": len(points), "n_params": len(specs), "design_type": design_type}
    )


# ---------------------------------------------------------------------------
# Scanning Executor
# ---------------------------------------------------------------------------

def run_scan(design: DesignResult, target_func: Callable[[np.ndarray], float],
             parallel: bool = True, n_workers: int = 4) -> ScanResult:
    """Execute target function on each design point."""
    n_runs = len(design.points)
    results = np.zeros(n_runs)
    
    if parallel and n_runs > 1:
        with ThreadPoolExecutor(max_workers=n_workers) as executor:
            futures = {executor.submit(target_func, design.points[i]): i for i in range(n_runs)}
            for future in as_completed(futures):
                idx = futures[future]
                results[idx] = future.result()
    else:
        for i in range(n_runs):
            results[i] = target_func(design.points[i])
    
    return ScanResult(
        design_name=design.design_name,
        points=design.points,
        results=results,
        parameter_names=design.parameter_names,
        metadata={"n_runs": n_runs, "parallel": parallel, "n_workers": n_workers}
    )


# ---------------------------------------------------------------------------
# Convergence Study (GCI)
# ---------------------------------------------------------------------------

def compute_gci(scan_results: List[ScanResult], param_name: str,
                gci_threshold: float = 0.01, verbose: bool = False) -> GCIResult:
    """Compute Grid Convergence Index using Richardson extrapolation."""
    if len(scan_results) < 3:
        raise ValueError("GCI requires at least 3 grid levels")
    
    sorted_results = sorted(scan_results, key=lambda r: r.metadata.get("grid_size", len(r.points)))
    
    # Extract scalar outputs
    values = [float(np.mean(r.results)) for r in sorted_results]
    n_grids = len(sorted_results)
    
    h_ratios = [2.0] * (n_grids - 1)
    
    p_values = []
    for i in range(n_grids - 2):
        e21 = abs(values[i+1] - values[i])
        e32 = abs(values[i+2] - values[i+1])
        if e32 > 1e-15:
            p = np.log(e21 / e32) / np.log(h_ratios[i])
            p_values.append(max(0.1, p))
        else:
            p_values.append(2.0)
    
    p_avg = np.mean(p_values) if p_values else 2.0
    
    r = h_ratios[0]
    f_ext = (r**p_avg * values[-1] - values[-2]) / (r**p_avg - 1)
    
    gci_values = []
    for i in range(n_grids - 1):
        s = 1.25
        denom = abs(values[i]) * (r**p_avg - 1)
        gci = s * abs(values[i+1] - values[i]) / denom if denom > 1e-15 else 0.0
        gci_values.append(gci)
    
    is_converged = all(g < gci_threshold for g in gci_values)
    
    return GCIResult(
        param_name=param_name,
        grid_ratios=h_ratios,
        p_values=p_values,
        order_of_convergence=p_avg,
        extrapolated_value=f_ext,
        gci_values=gci_values,
        is_converged=is_converged,
        gci_threshold=gci_threshold,
        metadata={"n_grids": n_grids, "values": values}
    )


# ---------------------------------------------------------------------------
# Uncertainty Propagation
# ---------------------------------------------------------------------------

def propagate_uncertainty(design: DesignResult, scan_results: ScanResult,
                          method: str = "mc", n_samples: int = 1000,
                          input_std: Optional[Dict[str, float]] = None) -> UQResult:
    """Propagate input uncertainty to output using Monte Carlo."""
    if input_std is None:
        input_std = {sp.name: (sp.high - sp.low) * 0.05 for sp in design.specs}
    
    rng = np.random.RandomState(42)
    n_params = len(design.parameter_names)
    
    if method == "mc":
        samples = np.zeros((n_samples, n_params))
        for j, name in enumerate(design.parameter_names):
            samples[:, j] = rng.normal(design.points[:, j].mean(), input_std.get(name, 0.1), n_samples)
        
        output_samples = np.zeros(n_samples)
        for i in range(n_samples):
            dists = np.linalg.norm(design.points - samples[i], axis=1)
            idx = np.argmin(dists)
            output_samples[i] = scan_results.results[idx]
        
        mean = float(np.mean(output_samples))
        std = float(np.std(output_samples))
        ci_lower = float(np.percentile(output_samples, 2.5))
        ci_upper = float(np.percentile(output_samples, 97.5))
        
        return UQResult(
            method="mc",
            mean=mean,
            std=std,
            ci_lower=ci_lower,
            ci_upper=ci_upper,
            samples=n_samples,
            metadata={"input_std": input_std}
        )
    else:
        raise ValueError(f"Unsupported UQ method: {method}")


# ---------------------------------------------------------------------------
# Result Aggregation & Schema Validation
# ---------------------------------------------------------------------------

def _validate_schema(report: AggregatedReport) -> bool:
    """Validate report against required schema."""
    required_fields = ["design_name", "parameter_names", "n_runs", "results"]
    for field in required_fields:
        if not hasattr(report, field) or getattr(report, field) is None:
            return False
    
    if not isinstance(report.results, list) or len(report.results) == 0:
        return False
    
    for res in report.results:
        if not all(k in res for k in ["param_values", "result", "uncertainty"]):
            return False
    
    return True


def aggregate_results(design: DesignResult, scan: ScanResult,
                      gci: Optional[GCIResult] = None,
                      uq: Optional[UQResult] = None) -> AggregatedReport:
    """Aggregate DOE scan results into standardized JSON-compatible format."""
    results_list = []
    for i in range(len(scan.points)):
        param_vals = {name: float(scan.points[i, j]) for j, name in enumerate(design.parameter_names)}
        results_list.append({
            "param_values": param_vals,
            "result": float(scan.results[i]),
            "uncertainty": {"mean": float(uq.mean) if uq else None,
                           "std": float(uq.std) if uq else None,
                           "ci": [float(uq.ci_lower), float(uq.ci_upper)] if uq else None}
        })
    
    gci_dict = None
    if gci:
        gci_dict = {
            "param_name": gci.param_name,
            "order_of_convergence": float(gci.order_of_convergence),
            "extrapolated_value": float(gci.extrapolated_value),
            "gci_values": [float(g) for g in gci.gci_values],
            "is_converged": gci.is_converged,
            "gci_threshold": gci.gci_threshold
        }
    
    uq_dict = None
    if uq:
        uq_dict = {
            "method": uq.method,
            "mean": float(uq.mean),
            "std": float(uq.std),
            "ci_lower": float(uq.ci_lower),
            "ci_upper": float(uq.ci_upper),
            "samples": uq.samples
        }
    
    report = AggregatedReport(
        design_name=design.design_name,
        parameter_names=design.parameter_names,
        n_runs=len(scan.points),
        results=results_list,
        gci_info=gci_dict,
        uq_info=uq_dict
    )
    
    if not _validate_schema(report):
        raise ValueError("Aggregated report failed schema validation")
    
    return report


def to_json(report: AggregatedReport) -> str:
    """Convert report to JSON string."""
    def default_serializer(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return str(obj)
    return json.dumps(asdict(report), indent=2, default=default_serializer)
