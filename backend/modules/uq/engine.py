"""
TensorPlatform UQ Engine - Orchestrates UQ workflows.
Zero domain semantics.
"""
import numpy as np
from typing import Callable, List, Dict, Any, Optional
from .distributions import RandomVariable, UniformRV, NormalRV, create_rv
from .samplers import get_sampler
from .pce import PCEModel, fit_pce, adaptive_pce_order
from .sensitivity import SensitivityAnalyzer


class UQEngine:
    """Uncertainty Quantification Engine."""
    
    def __init__(self):
        self.sampler_methods = ['mc', 'lhs', 'sobol']
        
    def define_random_variables(self, params: List[Dict[str, Any]]) -> List[RandomVariable]:
        """Define random variables from specification."""
        rvs = []
        for p in params:
            rv = create_rv(p['name'], p['distribution'], **p['params'])
            rvs.append(rv)
        return rvs
    
    def sample(self, rvs: List[RandomVariable], n_samples: int, 
               method: str = 'mc', seed: int = None) -> np.ndarray:
        """Generate samples using specified method."""
        if method not in self.sampler_methods:
            raise ValueError(f"Unknown method: {method}. Available: {self.sampler_methods}")
            
        sampler = get_sampler(method)
        return sampler.generate(len(rvs), n_samples, rvs, seed=seed)
    
    @staticmethod
    def _known_pce_measure(rvs):
        """Use the declared laws, not the observed training design."""
        if not all(isinstance(rv, (UniformRV, NormalRV)) for rv in rvs):
            return None  # Preserve legacy prediction for other families.
        return [(rv.mean(), (rv.high-rv.low)/2 if isinstance(rv, UniformRV)
                 else rv.sigma) for rv in rvs]

    def run_uq_study(self, func: Callable, rvs: List[RandomVariable], 
                     n_samples: int, method: str = 'mc', 
                     pce_order: int = 3, **kwargs) -> Dict[str, Any]:
        """
        Run complete UQ study.
        
        Args:
            func: Target function f(X) -> Y
            rvs: List of random variables
            n_samples: Number of samples
            method: Sampling method
            pce_order: PCE order
            **kwargs: Additional arguments
            
        Returns:
            UQ study results
        """
        # Generate samples
        X = self.sample(rvs, n_samples, method=method, seed=kwargs.get('seed'))
        
        # Evaluate function
        Y = np.array([func(X[i], **kwargs.get('func_kwargs', {})) for i in range(n_samples)])
        
        # Get basis types
        basis_types = [rv.__class__.__name__.lower().replace('rv', '') for rv in rvs]
        # Map to standard names
        basis_types = ['uniform' if 'uniform' in bt else 'normal' for bt in basis_types]
        
        # Fit PCE
        measure = self._known_pce_measure(rvs)
        pce_model = fit_pce(X, Y, basis_types, order=pce_order, measure=measure)
        
        # Compute statistics
        stats = pce_model.get_statistics()
        
        # Compute Sobol indices
        sensitivity = SensitivityAnalyzer(pce_model)
        sobol_indices = sensitivity.compute_sobol_indices()
        
        return {
            'samples': X,
            'outputs': Y,
            'pce_model': pce_model,
            'statistics': stats,
            'statistics_source': 'population_surrogate' if measure is not None else 'empirical_training',
            'sensitivity_source': 'population_surrogate' if measure is not None else 'empirical_approximation',
            'sensitivity': sobol_indices,
            'n_samples': n_samples,
            'method': method,
        }
    
    def monte_carlo_convergence(self, func: Callable, rvs: List[RandomVariable],
                                max_samples: int = 10000, step: int = 100,
                                **kwargs) -> Dict[str, Any]:
        """Nested MC estimates; output spread and mean standard error are distinct."""
        if (any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer))
                for v in (max_samples, step)) or not 1 <= step <= max_samples or not rvs):
            raise ValueError("Invalid MC convergence inputs")
        sample_sizes = list(range(step, max_samples + 1, step))
        if sample_sizes[-1] != max_samples:
            sample_sizes.append(max_samples)
        X = self.sample(rvs, max_samples, method='mc', seed=kwargs.get('seed'))
        Y = np.asarray([func(x, **kwargs.get('func_kwargs', {})) for x in X], dtype=float)
        if Y.shape != (max_samples,) or not np.isfinite(Y).all():
            raise ValueError("MC convergence requires finite scalar outputs")
        means, stds, standard_errors = [], [], []
        for n in sample_sizes:
            prefix = Y[:n]
            means.append(float(np.mean(prefix)))
            stds.append(float(np.std(prefix)))
            standard_errors.append(float(np.std(prefix, ddof=1) / np.sqrt(n)) if n > 1 else None)
        return {
            'sample_sizes': sample_sizes,
            'means': means,
            'stds': stds,
            'standard_errors': standard_errors,
        }

    def pce_cross_validation_error(self, func: Callable, rvs: List[RandomVariable],
                                   max_order: int = 5, **kwargs) -> Dict[str, Any]:
        """Compute pooled held-out K-fold mean squared error for each order."""
        from math import comb

        n_samples = kwargs.get('n_samples', 200)
        n_folds = kwargs.get('n_folds', 5)
        if (any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer))
                for v in (n_samples, n_folds, max_order))
                or not 2 <= n_folds <= n_samples or max_order < 1 or not rvs):
            raise ValueError("Invalid PCE cross-validation inputs")
        folds = np.array_split(np.random.default_rng(0).permutation(n_samples), n_folds)
        min_train = n_samples - max(len(fold) for fold in folds)
        if comb(len(rvs) + max_order, max_order) > min_train:
            raise ValueError("Insufficient training samples for requested PCE order")

        X = self.sample(rvs, n_samples, method='lhs', seed=kwargs.get('seed'))
        Y = np.array([func(X[i], **kwargs.get('func_kwargs', {})) for i in range(n_samples)])
        if Y.shape != (n_samples,) or not np.isfinite(Y).all():
            raise ValueError("PCE cross-validation requires finite scalar outputs")
        basis_types = ['uniform' if 'uniform' in rv.__class__.__name__.lower() else 'normal' for rv in rvs]

        measure = self._known_pce_measure(rvs)
        errors = []
        for order in range(1, max_order + 1):
            squared_error = 0.0
            for held_out in folds:
                train = np.ones(n_samples, dtype=bool)
                train[held_out] = False
                model = fit_pce(X[train], Y[train], basis_types, order=order, measure=measure)
                residual = model.predict(X[held_out]) - Y[held_out]
                squared_error += float(residual @ residual)
            errors.append(squared_error / n_samples)
        return {
            'orders': list(range(1, max_order + 1)),
            'errors': errors,
        }
