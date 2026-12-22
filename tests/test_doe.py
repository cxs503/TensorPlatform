"""
DOE Engine Tests - Verification of C1-C7 criteria.
Zero domain semantics.
"""
import pytest
import numpy as np
import json
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from modules.doe.samplers import LHSampler, OrthogonalSampler, FullFactorialSampler
from modules.doe.gci import richardson_extrapolation, compute_gci
from modules.doe.engine import DOEEngine


# Synthetic target function: f(x, y) = x^2 + y^2
def synthetic_func_2d(params):
    x, y = params
    return x**2 + y**2

def synthetic_func_1d(params):
    x = params[0]
    return x**2

def synthetic_func_3d(params):
    x, y, z = params
    return x**2 + y**2 + z**2


class TestDOESamplers:
    """Test DOE samplers."""
    
    def test_lhs_uniformity(self):
        """C2: LHS uniformity - max-min distance >= 95% theoretical lower bound."""
        sampler = LHSampler()
        n_params = 3
        n_samples = 100
        bounds = [(0, 1), (0, 1), (0, 1)]
        
        samples = sampler.generate(n_params, n_samples, bounds)
        
        # Compute max-min distance for each dimension
        max_min_distances = []
        for i in range(n_params):
            col = samples[:, i]
            max_min = np.max(col) - np.min(col)
            max_min_distances.append(max_min)
        
        # Theoretical lower bound for LHS max-min distance is 1 - 1/n
        theoretical_lower_bound = 1 - 1/n_samples
        
        # Check that all dimensions satisfy the condition
        for dim, dist in enumerate(max_min_distances):
            assert dist >= 0.95 * theoretical_lower_bound, \
                f"LHS dimension {dim} max-min distance {dist} < 95% of theoretical lower bound {theoretical_lower_bound}"
    
    def test_orthogonal_L9(self):
        """C1: Orthogonality - L9(3^4) inner product = 0 (centered levels)."""
        sampler = OrthogonalSampler()
        n_params = 4
        n_samples = 9
        bounds = [(0, 1), (0, 1), (0, 1), (0, 1)]
        
        samples = sampler.generate(n_params, n_samples, bounds)
        
        # Center the levels (subtract mean)
        centered_samples = samples - np.mean(samples, axis=0)
        
        # Check orthogonality: inner product of any two columns should be 0
        for i in range(n_params):
            for j in range(i + 1, n_params):
                inner_product = np.dot(centered_samples[:, i], centered_samples[:, j])
                # For L9(3^4), centered levels should have inner product close to 0
                assert abs(inner_product) <= 1e-12, \
                    f"L9(3^4) columns {i} and {j} inner product {inner_product} != 0"
    
    def test_full_factorial(self):
        """Test full factorial generation."""
        sampler = FullFactorialSampler()
        n_params = 2
        n_samples = 9  # 3^2
        bounds = [(0, 1), (0, 1)]
        
        samples = sampler.generate(n_params, n_samples, bounds)
        
        assert samples.shape == (9, 2), f"Expected shape (9, 2), got {samples.shape}"
        
        # Check that all combinations are present
        unique_x = np.unique(samples[:, 0])
        unique_y = np.unique(samples[:, 1])
        
        assert len(unique_x) == 3, f"Expected 3 unique x values, got {len(unique_x)}"
        assert len(unique_y) == 3, f"Expected 3 unique y values, got {len(unique_y)}"


class TestGCI:
    """Test Grid Convergence Index."""
    
    def test_richardson_extrapolation(self):
        """C3: GCI convergence - Richardson extrapolation accuracy.
        
        Use f(h) = 1 + h^2, which converges to 1 as h -> 0.
        """
        # For f(h) = 1 + h^2, exact solution at h=0 is 1
        # Use grid sizes h, h/2, h/4
        h = 1.0
        f_h = 1 + h**2  # 2.0
        f_h2 = 1 + (h/2)**2  # 1.25
        f_h4 = 1 + (h/4)**2  # 1.0625
        
        f_exact, p = richardson_extrapolation(f_h, f_h2, f_h4, r=2.0)
        
        # For f(h) = 1 + h^2, p should be 2
        assert abs(p - 2.0) <= 0.1, f"Estimated p={p} != 2.0"
        
        # Extrapolated value should be close to 1
        assert abs(f_exact - 1.0) <= 0.01, f"Extrapolated value {f_exact} != 1.0"
    
    def test_gci_convergence(self):
        """C3: GCI convergence - GCI < 1% for fine grid.
        
        Use f(h) = 1 + h^2, which converges to 1 as h -> 0.
        Use finer grids to achieve GCI < 1%.
        """
        # Use finer grids: h=0.1, h/2=0.05, h/4=0.025
        h = 0.1
        f_h = 1 + h**2  # 1.01
        f_h2 = 1 + (h/2)**2  # 1.0025
        f_h4 = 1 + (h/4)**2  # 1.000625
        
        gci_result = compute_gci(f_h, f_h2, f_h4, r=2.0)
        
        # GCI should be < 1%
        assert gci_result['gci_fine'] < 1.0, f"GCI fine={gci_result['gci_fine']} >= 1.0"
        
        # Should be monotonic
        assert gci_result['monotonic'], "Expected monotonic convergence"


class TestDOEEngine:
    """Test DOE Engine."""
    
    def test_run_sequential(self):
        """Test sequential execution."""
        engine = DOEEngine()
        sampler = LHSampler()
        samples = sampler.generate(2, 5, [(0, 1), (0, 1)])
        
        results = engine.run(synthetic_func_2d, samples, n_workers=1)
        
        assert len(results) == 5, f"Expected 5 results, got {len(results)}"
        
        # Verify results
        for i, r in enumerate(results):
            expected = synthetic_func_2d(samples[i])
            assert abs(r['result'] - expected) <= 1e-10, \
                f"Result {i}: {r['result']} != {expected}"
    
    def test_run_parallel(self):
        """C4: Parallel consistency - N-core vs single-core, error <= 1e-12."""
        engine = DOEEngine()
        sampler = LHSampler()
        samples = sampler.generate(2, 10, [(0, 1), (0, 1)])
        
        # Sequential
        results_seq = engine.run(synthetic_func_2d, samples, n_workers=1)
        
        # Parallel (4 workers)
        results_par = engine.run(synthetic_func_2d, samples, n_workers=4)
        
        # Compare
        for r_seq, r_par in zip(results_seq, results_par):
            assert abs(r_seq['result'] - r_par['result']) <= 1e-12, \
                f"Parallel result {r_par['result']} != Sequential {r_seq['result']}"
    
    def test_aggregation(self):
        """C5: Result format - JSON schema validation."""
        engine = DOEEngine()
        sampler = LHSampler()
        samples = sampler.generate(2, 5, [(0, 1), (0, 1)])
        results = engine.run(synthetic_func_2d, samples, n_workers=1)
        
        aggregated = engine.aggregate(results, ['x', 'y'], uncertainty_method='std')
        
        # Check schema
        assert 'n_samples' in aggregated
        assert 'n_params' in aggregated
        assert 'param_names' in aggregated
        assert 'results' in aggregated
        assert 'summary' in aggregated
        assert 'uncertainty' in aggregated
        
        assert aggregated['n_samples'] == 5
        assert aggregated['n_params'] == 2
        assert aggregated['param_names'] == ['x', 'y']
        
        # Check uncertainty
        assert 'std' in aggregated['uncertainty']
        assert 'mean' in aggregated['uncertainty']
    
    def test_degradation(self):
        """C6: Degradation - single parameter single level = single point."""
        engine = DOEEngine()
        sampler = LHSampler()
        samples = sampler.generate(1, 1, [(0.5, 0.5)])  # Single point
        
        results = engine.run(synthetic_func_1d, samples, n_workers=1)
        
        assert len(results) == 1, f"Expected 1 result, got {len(results)}"
        assert abs(results[0]['result'] - 0.25) <= 1e-10, \
            f"Expected 0.25, got {results[0]['result']}"
    
    def test_zero_domain_semantics(self):
        """C7: Zero domain semantics - no domain keywords in code."""
        import inspect
        
        # Check source code for domain keywords
        domain_keywords = ['ship', 'hull', 'resistance', 'propulsion', 'wave', 'ice', 'marine']
        
        for module in [LHSampler, OrthogonalSampler, FullFactorialSampler, 
                       DOEEngine, richardson_extrapolation, compute_gci]:
            source = inspect.getsource(module)
            for keyword in domain_keywords:
                assert keyword.lower() not in source.lower(), \
                    f"Domain keyword '{keyword}' found in {module.__name__}"


class TestGCIStudy:
    """Test GCI study functionality."""
    
    def test_gci_study(self):
        """Test GCI study execution.
        
        Use f(h) = 1 + h^2, which converges to 1 as h -> 0.
        Use finer grids to achieve GCI < 1%.
        """
        engine = DOEEngine()
        
        # Define function that depends on grid size
        def func_h(h):
            return 1 + h**2
        
        # Use finer grids
        result = engine.run_gci_study(func_h, base_h=0.1, refinement_ratio=2.0, n_levels=3)
        
        assert 'grid_sizes' in result
        assert 'results' in result
        assert 'gci' in result
        
        assert len(result['grid_sizes']) == 3
        assert len(result['results']) == 3
        
        # Check GCI
        assert result['gci']['gci_fine'] < 1.0, f"GCI fine={result['gci']['gci_fine']} >= 1.0"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
