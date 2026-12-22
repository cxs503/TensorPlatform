"""
DOE Engine: Orchestrates sampling, execution, and aggregation.
Zero domain semantics.
"""
import json
import time
import numpy as np
from typing import Callable, List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from .samplers import LHSampler, OrthogonalSampler, FullFactorialSampler
from .gci import compute_gci


class DOEEngine:
    """Design of Experiments Engine."""
    
    def __init__(self):
        self.samplers = {
            'lhs': LHSampler(),
            'orthogonal': OrthogonalSampler(),
            'full_factorial': FullFactorialSampler(),
        }
    
    def design(self, method: str, n_params: int, n_samples: int, bounds: List[tuple]) -> np.ndarray:
        """Generate DOE sample matrix."""
        if method not in self.samplers:
            raise ValueError(f"Unknown method: {method}. Available: {list(self.samplers.keys())}")
        
        return self.samplers[method].generate(n_params, n_samples, bounds)
    
    def run(self, func: Callable, samples: np.ndarray, n_workers: int = 1, **kwargs) -> List[Dict[str, Any]]:
        """
        Execute function on each sample.
        
        Args:
            func: Target function to evaluate
            samples: Parameter matrix (n_samples x n_params)
            n_workers: Number of parallel workers
            **kwargs: Additional arguments to pass to func
        
        Returns:
            List of result dictionaries
        """
        results = [None] * len(samples)
        
        if n_workers == 1 or len(samples) <= 1:
            # Sequential execution
            for i in range(len(samples)):
                params = samples[i]
                result = func(params, **kwargs)
                results[i] = {
                    'index': i,
                    'params': params.tolist(),
                    'result': result,
                    'worker': 0,
                }
        else:
            # Parallel execution
            with ThreadPoolExecutor(max_workers=n_workers) as executor:
                futures = {}
                for i in range(len(samples)):
                    params = samples[i]
                    future = executor.submit(func, params, **kwargs)
                    futures[future] = i
                
                for future in as_completed(futures):
                    i = futures[future]
                    result = future.result()
                    results[i] = {
                        'index': i,
                        'params': samples[i].tolist(),
                        'result': result,
                        'worker': 0,
                    }
        
        return results
    
    def aggregate(self, results: List[Dict[str, Any]], param_names: List[str], 
                  uncertainty_method: str = 'none', **kwargs) -> Dict[str, Any]:
        """
        Aggregate results and compute uncertainties.
        
        Args:
            results: List of result dictionaries
            param_names: Names of parameters
            uncertainty_method: 'none', 'std', 'ci'
            **kwargs: Additional arguments
        
        Returns:
            Aggregated result dictionary
        """
        n_samples = len(results)
        n_params = len(param_names)
        
        # Extract parameters and results
        params_matrix = np.array([r['params'] for r in results])
        results_values = np.array([r['result'] for r in results])
        
        # Compute uncertainties
        uncertainty = None
        if uncertainty_method == 'std':
            uncertainty = {
                'std': float(np.std(results_values)),
                'mean': float(np.mean(results_values)),
            }
        elif uncertainty_method == 'ci':
            # 95% confidence interval
            se = np.std(results_values) / np.sqrt(n_samples)
            uncertainty = {
                'ci_lower': float(np.mean(results_values) - 1.96 * se),
                'ci_upper': float(np.mean(results_values) + 1.96 * se),
                'mean': float(np.mean(results_values)),
            }
        
        # Build output
        output = {
            'n_samples': n_samples,
            'n_params': n_params,
            'param_names': param_names,
            'results': [],
            'summary': {
                'mean': float(np.mean(results_values)),
                'std': float(np.std(results_values)),
                'min': float(np.min(results_values)),
                'max': float(np.max(results_values)),
            },
            'uncertainty': uncertainty,
        }
        
        for i, r in enumerate(results):
            output['results'].append({
                'index': i,
                'params': {param_names[j]: float(params_matrix[i, j]) for j in range(n_params)},
                'result': float(results_values[i]),
            })
        
        return output
    
    def run_gci_study(self, func: Callable, base_h: float, refinement_ratio: float = 2.0, 
                      n_levels: int = 3, **kwargs) -> Dict[str, Any]:
        """
        Run Grid Convergence Index study.
        
        Args:
            func: Target function
            base_h: Base grid size (fine)
            refinement_ratio: Grid refinement ratio
            n_levels: Number of grid levels
            **kwargs: Additional arguments
        
        Returns:
            GCI study results
        """
        # Generate grid sizes: fine to coarse
        # h_values = [base_h, base_h * r, base_h * r^2, ...]
        h_values = [base_h * (refinement_ratio ** i) for i in range(n_levels)]
        
        # Run on each grid
        results = []
        for h in h_values:
            result = func(h, **kwargs)
            results.append({
                'h': h,
                'result': result,
            })
        
        # Compute GCI
        # f_h is fine (smallest h), f_h2 is medium, f_h4 is coarse
        f_h = results[0]['result']
        f_h2 = results[1]['result']
        f_h4 = results[2]['result']
        
        gci_result = compute_gci(f_h, f_h2, f_h4, refinement_ratio)
        
        return {
            'grid_sizes': [r['h'] for r in results],
            'results': [r['result'] for r in results],
            'gci': gci_result,
        }
