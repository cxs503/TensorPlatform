"""
Tests for GCI Module
"""
import pytest
import numpy as np
from backend.gci.core import compute_gci

# Helper to generate synthetic data
def generate_synthetic_data(f_exact, p, h_values, noise=0.0):
    """Generate f(h) = f_exact + C * h^p + noise"""
    # Determine C such that f(h) is reasonable
    # Let's say f(h) ranges from f_exact * 1.1 to f_exact * 1.01
    # C * h_max^p = f_exact * 0.1 => C = f_exact * 0.1 / h_max^p
    h_max = max(h_values)
    C = f_exact * 0.1 / (h_max ** p)
    
    f_values = []
    for h in h_values:
        f = f_exact + C * (h ** p)
        if noise > 0:
            f += np.random.normal(0, noise * f)
        f_values.append(f)
    return f_values

class TestGCI3Grid:
    """Test 3-grid GCI calculation"""
    
    def test_lbm_cavity(self):
        """LBM cavity re1000: u_max convergence"""
        # Synthetic data for u_max with uniform grids
        # h = 1/100, 1/200, 1/400
        h = [1.0/100, 1.0/200, 1.0/400]
        f_exact = 0.1
        f_values = generate_synthetic_data(f_exact, 2.0, h)
        
        result = compute_gci(h, f_values, fs=1.25)
        
        assert "p" in result
        assert "f_ext" in result
        assert "gci_avg" in result
        
        # Check p is close to 2
        assert abs(result["p"] - 2.0) < 0.1, f"p={result['p']}, expected ~2.0"
        
        # Check f_ext is close to f_exact
        assert abs(result["f_ext"] - f_exact) / f_exact < 0.01, f"f_ext={result['f_ext']}, exact={f_exact}"
        
    def test_fem_beam(self):
        """FEM beam bending: max deflection"""
        # h = 1, 0.5, 0.25 (uniform)
        h = [1.0, 0.5, 0.25]
        f_exact = 1.0
        f_values = generate_synthetic_data(f_exact, 2.0, h)
        
        result = compute_gci(h, f_values, fs=1.25)
        
        assert abs(result["p"] - 2.0) < 0.1
        assert abs(result["f_ext"] - f_exact) / f_exact < 0.01
        
    def test_dem_oedometer(self):
        """DEM oedometer: porosity"""
        # N = 1000, 2000, 4000 (inverse grid size)
        # h ~ 1/N
        h = [1/1000, 1/2000, 1/4000]
        f_exact = 0.4
        f_values = generate_synthetic_data(f_exact, 1.0, h)
        
        result = compute_gci(h, f_values, fs=1.25)
        
        assert abs(result["p"] - 1.0) < 0.1
        assert abs(result["f_ext"] - f_exact) / f_exact < 0.01

class TestGCI2Grid:
    """Test 2-grid GCI calculation"""
    
    def test_2grid_assumed_p(self):
        """2-grid case with assumed p=1"""
        h = [1.0, 0.5]
        f_exact = 1.0
        f_values = generate_synthetic_data(f_exact, 1.0, h)
        
        result = compute_gci(h, f_values, fs=3.0)
        
        assert result["p"] == 1.0
        assert "gci" in result

class TestGCIErrorHandling:
    """Test error handling"""
    
    def test_single_grid(self):
        """Single grid should raise error"""
        with pytest.raises(ValueError):
            compute_gci([1.0], [1.0])
            
    def test_mismatched_lengths(self):
        """Mismatched lengths should raise error"""
        with pytest.raises(ValueError):
            compute_gci([1.0, 0.5], [1.0])
            
    def test_identical_grids(self):
        """Identical grids should raise error"""
        with pytest.raises(ValueError):
            compute_gci([1.0, 1.0], [1.0, 2.0])

class TestGCIReproducibility:
    """Test reproducibility"""
    
    def test_bitwise_consistency(self):
        """Same input should produce same output"""
        h = [1.0, 0.5, 0.25]
        f = [1.0, 0.75, 0.625]
        
        r1 = compute_gci(h, f)
        r2 = compute_gci(h, f)
        
        assert r1["p"] == r2["p"]
        assert r1["f_ext"] == r2["f_ext"]
        assert r1["gci_avg"] == r2["gci_avg"]
