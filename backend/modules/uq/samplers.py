"""
TensorPlatform UQ - Sampling Methods.
Zero domain semantics.
"""
import numpy as np
from scipy.stats.qmc import LatinHypercube, Sobol
from typing import List, Tuple, Dict, Any


class MonteCarloSampler:
    """Simple Monte Carlo Sampling."""
    def generate(self, n_params: int, n_samples: int, 
                 distributions: List, seed: int = None) -> np.ndarray:
        """Generate MC samples from given distributions."""
        samples = np.zeros((n_samples, n_params))
        # Spawn independent streams; reusing the same seed per dimension
        # makes equal marginals perfectly correlated.
        children = np.random.SeedSequence(seed).spawn(n_params)
        for i, dist in enumerate(distributions):
            samples[:, i] = dist.sample(n_samples, seed=children[i])
        return samples


class LHSamplerUQ:
    """Latin Hypercube Sampling for UQ."""
    def generate(self, n_params: int, n_samples: int, 
                 distributions: List, seed: int = None) -> np.ndarray:
        """Generate LHS samples and transform to target distributions."""
        if n_samples < 2:
            return MonteCarloSampler().generate(n_params, n_samples, distributions, seed=seed)
        
        # Generate LHS in unit hypercube
        lhc = LatinHypercube(d=n_params, seed=seed)
        samples_unit = lhc.random(n=n_samples)
        
        # Transform to target distributions using inverse CDF (PPF)
        samples = np.zeros_like(samples_unit)
        for i, dist in enumerate(distributions):
            samples[:, i] = dist.ppf(samples_unit[:, i])
        
        return samples


class SobolSampler:
    """Sobol quasi-random sequence generator."""
    def generate(self, n_params: int, n_samples: int, 
                 distributions: List, seed: int = None) -> np.ndarray:
        """Generate Sobol sequence samples and transform to target distributions."""
        if n_samples < 2:
            return MonteCarloSampler().generate(n_params, n_samples, distributions, seed=seed)
        
        # Sobol sequence requires n_samples to be a power of 2 for optimal performance
        # but we can just generate what we need
        sobol = Sobol(d=n_params, seed=seed)
        samples_unit = sobol.random(n=n_samples)
        
        # Transform to target distributions
        samples = np.zeros_like(samples_unit)
        for i, dist in enumerate(distributions):
            samples[:, i] = dist.ppf(samples_unit[:, i])
        
        return samples


def get_sampler(method: str):
    """Factory function to get sampler."""
    if method == 'mc':
        return MonteCarloSampler()
    elif method == 'lhs':
        return LHSamplerUQ()
    elif method == 'sobol':
        return SobolSampler()
    else:
        raise ValueError(f"Unknown sampling method: {method}")
