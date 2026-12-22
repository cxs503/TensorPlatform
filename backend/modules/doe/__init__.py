"""
TensorPlatform DOE Engine - Design of Experiments & Parameter Scanning.

Zero domain semantics. Supports:
- LHS (Latin Hypercube Sampling)
- Orthogonal Arrays (Taguchi L9, L16)
- Full Factorial
- Grid Convergence Index (GCI)
- Result Aggregation & Uncertainty Propagation
"""
from .engine import DOEEngine
from .samplers import LHSampler, OrthogonalSampler, FullFactorialSampler
from .gci import richardson_extrapolation, compute_gci

__all__ = [
    'DOEEngine',
    'LHSampler',
    'OrthogonalSampler',
    'FullFactorialSampler',
    'richardson_extrapolation',
    'compute_gci',
]
