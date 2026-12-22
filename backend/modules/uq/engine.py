"""
TensorPlatform UQ Engine - Orchestrates UQ workflows.
Zero domain semantics.
"""
import numpy as np
from typing import Callable, List, Dict, Any, Optional
from .distributions import RandomVariable, create_rv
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
        pce_model = fit_pce(X, Y, basis_types, order=pce_order)
        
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
            'sensitivity': sobol_indices,
            'n_samples': n_samples,
            'method': method,
        }
    
    def monte_carlo_convergence(self, func: Callable, rvs: List[RandomVariable],
                                max_samples: int = 10000, step: int = 100,
                                **kwargs) -> Dict[str, Any]:
        """Compute MC convergence curve."""
        n_params = len(rvs)
        sample_sizes = list(range(step, max_samples + 1, step))
        
        means = []
        stds = []
        
        for n in sample_sizes:
            X = self.sample(rvs, n, method='mc', seed=kwargs.get('seed'))
            Y = np.array([func(X[i], **kwargs.get('func_kwargs', {})) for i in range(n)])
            means.append(float(np.mean(Y)))
            stds.append(float(np.std(Y)))
            
        return {
            'sample_sizes': sample_sizes,
            'means': means,
            'stds': stds,
        }
    
    def pce_cross_validation_error(self, func: Callable, rvs: List[RandomVariable],
                                   max_order: int = 5, **kwargs) -> Dict[str, Any]:
        """Compute PCE cross-validation error vs order."""
        n_samples = kwargs.get('n_samples', 200)
        X = self.sample(rvs, n_samples, method='lhs', seed=kwargs.get('seed'))
        Y = np.array([func(X[i], **kwargs.get('func_kwargs', {})) for i in range(n_samples)])
        
        basis_types = ['uniform' if 'uniform' in rv.__class__.__name__.lower() else 'normal' for rv in rvs]
        
        errors = []
        for order in range(1, max_order + 1):
            model = fit_pce(X, Y, basis_types, order=order)
            pred = model.predict(X)
            error = float(np.mean((pred - Y)**2))
            errors.append(error)
            
        return {
            'orders': list(range(1, max_order + 1)),
            'errors': errors,
        }
