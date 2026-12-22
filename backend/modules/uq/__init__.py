"""
TensorPlatform UQ - Uncertainty Quantification Framework.

Supports:
- Random variables (Uniform, Normal, Triangular, Lognormal)
- Sampling methods (Monte Carlo, LHS, Sobol)
- Polynomial Chaos Expansion (PCE) with regression
- Sensitivity analysis (Sobol indices)
- Convergence diagnostics

Zero domain semantics.
"""
from .distributions import RandomVariable, UniformRV, NormalRV, TriangularRV, LogNormalRV, create_rv
from .samplers import MonteCarloSampler, LHSamplerUQ, SobolSampler, get_sampler
from .pce import PCEBasis, PCEModel, fit_pce, adaptive_pce_order
from .sensitivity import SensitivityAnalyzer
from .engine import UQEngine

__all__ = [
    'RandomVariable',
    'UniformRV',
    'NormalRV',
    'TriangularRV',
    'LogNormalRV',
    'create_rv',
    'MonteCarloSampler',
    'LHSamplerUQ',
    'SobolSampler',
    'get_sampler',
    'PCEBasis',
    'PCEModel',
    'fit_pce',
    'adaptive_pce_order',
    'SensitivityAnalyzer',
    'UQEngine',
]
