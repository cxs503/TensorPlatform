"""
Tests for KPI Anti-Gaming Calibration Module
"""

import sys
import os
import numpy as np
import pytest

# Add the tools directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))

from antigaming.calibrate import (
    generate_normal_data,
    apply_manipulation,
    get_statistic,
    compute_roc_curve,
    compute_arl
)

class TestManipulationModes:
    """Test 8 manipulation modes."""
    
    def test_mean_shift(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "mean_shift", {"shift": 2.0})
        # Check that the second half has a higher mean
        assert np.mean(manipulated[500:]) > np.mean(manipulated[:500])
    
    def test_variance_inflation(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "variance_inflation", {"factor": 2.0})
        # Check that the second half has higher variance
        assert np.var(manipulated[500:]) > np.var(manipulated[:500])
    
    def test_trend_injection(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "trend_injection", {"slope": 0.05})
        # Check that there is a positive trend
        assert np.corrcoef(np.arange(1000), manipulated)[0, 1] > 0
    
    def test_periodic_masking(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "periodic_masking", {"freq": 0.1, "amplitude": 1.5})
        # Check that there is a periodic component
        # Simple check: autocorrelation at lag 1 should be positive
        assert np.corrcoef(manipulated[:-1], manipulated[1:])[0, 1] > 0
    
    def test_random_walk_drift(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "random_walk_drift", {})
        # Random walk should have increasing variance
        assert np.var(manipulated) > np.var(data)
    
    def test_outlier_injection(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "outlier_injection", {"n_outliers": 10, "magnitude": 5.0})
        # Check that there are outliers (values > 3 std)
        std = np.std(data)
        mean = np.mean(data)
        outliers = np.sum(np.abs(manipulated - mean) > 3 * std)
        assert outliers > 0
    
    def test_correlation_break(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "correlation_break", {"noise_std": 0.5})
        # Should have higher variance
        assert np.var(manipulated) > np.var(data)
    
    def test_autocorrelation_change(self):
        data = generate_normal_data(1000)
        manipulated = apply_manipulation(data, "autocorrelation_change", {"ar1": 0.8})
        # Should have some autocorrelation
        corr = np.corrcoef(manipulated[:-1], manipulated[1:])[0, 1]
        assert corr > 0

class TestDetectors:
    """Test detection statistics."""
    
    def test_shewhart_statistic(self):
        data = generate_normal_data(1000)
        scores = get_statistic(data, "shewhart", {"k": 3.0})
        # Scores should be non-negative
        assert np.all(scores >= 0)
        # Most scores should be small (within 3 sigma)
        assert np.mean(scores < 3.0) > 0.95
    
    def test_cusum_statistic(self):
        data = generate_normal_data(1000)
        scores = get_statistic(data, "cusum", {"k": 0.5})
        # Scores should be non-negative
        assert np.all(scores >= 0)
    
    def test_ewma_statistic(self):
        data = generate_normal_data(1000)
        scores = get_statistic(data, "ewma", {"lambda": 0.2})
        # Scores should be non-negative
        assert np.all(scores >= 0)

class TestROC:
    """Test ROC curve computation."""
    
    def test_roc_curve_shape(self):
        data_clean = generate_normal_data(1000)
        data_manipulated = apply_manipulation(data_clean, "mean_shift", {"shift": 2.0})
        
        fpr, tpr = compute_roc_curve(data_clean, data_manipulated, "shewhart", {"k": 3.0})
        
        # ROC curve should have same length
        assert len(fpr) == len(tpr)
        # TPR should be non-decreasing with FPR
        for i in range(1, len(tpr)):
            assert tpr[i] >= tpr[i-1]
        # AUC should be > 0.5 (better than random)
        # Sort by FPR for AUC calculation
        sorted_indices = np.argsort(fpr)
        sorted_fpr = np.array(fpr)[sorted_indices]
        sorted_tpr = np.array(tpr)[sorted_indices]
        auc = np.trapezoid(sorted_tpr, sorted_fpr)
        assert auc > 0.5

class TestARL:
    """Test ARL computation."""
    
    def test_arl0_reasonable(self):
        data_clean = generate_normal_data(1000)
        arl0 = compute_arl(data_clean, "shewhart", {"k": 3.0})
        # ARL0 for 3-sigma Shewhart should be around 370 (1/0.0027)
        # We allow a range due to randomness
        assert 100 < arl0 < 10000

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
