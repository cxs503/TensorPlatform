"""
TensorPlatform UQ Verification Tests.
Tests UQ framework against analytical benchmarks.
"""
import pytest
import numpy as np
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'backend'))

from modules.uq import UQEngine, NormalRV, UniformRV, create_rv
from modules.uq.pce import fit_pce


# ============================================================================
# Test 1: Ishigami Function
# ============================================================================
def ishigami_function(x):
    """Ishigami function: f(x) = sin(x1) + a*sin(x2)^2 + b*x3^4*sin(x1)"""
    a = 7.0
    b = 0.1
    return np.sin(x[0]) + a * np.sin(x[1])**2 + b * x[2]**4 * np.sin(x[0])


def ishigami_analytical_mean():
    """Mean for independent uniform inputs on [-pi, pi]."""
    return 7.0 / 2.0


def ishigami_analytical_variance():
    """Variance including the x1/x3 covariance contribution."""
    a, b = 7.0, 0.1
    return 0.5 + a**2 / 8 + b * np.pi**4 / 5 + b**2 * np.pi**8 / 18


def ishigami_analytical_sobol():
    """Exact first/total effects from the orthogonal ANOVA decomposition."""
    a, b = 7.0, 0.1
    v = ishigami_analytical_variance()
    v1 = 0.5 * (1 + b * np.pi**4 / 5)**2
    v2 = a**2 / 8
    v13 = 0.5 * b**2 * np.pi**8 * (1/9 - 1/25)
    return (v1/v, v2/v, 0.0), ((v1+v13)/v, v2/v, v13/v)


@pytest.fixture(scope='module')
def ishigami_quadrature():
    # Independent tensor-product quadrature over the uniform probability measure.
    nodes, weights = np.polynomial.legendre.leggauss(32)
    x, w = np.pi * nodes, weights / 2
    y = ishigami_function(np.meshgrid(x, x, x, indexing='ij'))
    mu = np.einsum('ijk,i,j,k->', y, w, w, w)
    var = np.einsum('ijk,i,j,k->', (y-mu)**2, w, w, w)
    first, total = [], []
    for axis in range(3):
        z = np.moveaxis(y, axis, 0)
        conditional = np.einsum('ijk,j,k->i', z, w, w)
        complement = np.einsum('ijk,i->jk', z, w)
        first.append(np.dot(w, (conditional-mu)**2)/var)
        total.append(1-np.einsum('jk,j,k->', (complement-mu)**2, w, w)/var)
    return mu, var, first, total


@pytest.mark.uq
def test_ishigami_reference_mean(ishigami_quadrature):
    assert ishigami_analytical_mean() == pytest.approx(ishigami_quadrature[0], abs=1e-11, rel=0)


@pytest.mark.uq
def test_ishigami_reference_variance(ishigami_quadrature):
    assert ishigami_analytical_variance() == pytest.approx(ishigami_quadrature[1], abs=1e-11, rel=0)


@pytest.mark.uq
def test_ishigami_reference_first_effects(ishigami_quadrature):
    assert ishigami_analytical_sobol()[0] == pytest.approx(ishigami_quadrature[2], abs=1e-11, rel=0)


@pytest.mark.uq
def test_ishigami_reference_total_effects(ishigami_quadrature):
    assert ishigami_analytical_sobol()[1] == pytest.approx(ishigami_quadrature[3], abs=1e-11, rel=0)


@pytest.mark.uq
def test_uq_pce_ishigami():
    """Test PCE on Ishigami function. Mean/variance error < 1%."""
    engine = UQEngine()
    
    # Define inputs: x1, x2, x3 ~ Uniform[-pi, pi]
    rvs = [
        UniformRV('x1', -np.pi, np.pi),
        UniformRV('x2', -np.pi, np.pi),
        UniformRV('x3', -np.pi, np.pi),
    ]
    
    # Degree four cannot represent the x3^4*sin(x1) interaction.
    # Use a converged total-degree budget (165 terms, 1024 evaluations).
    n_samples = 1024
    result = engine.run_uq_study(
        ishigami_function, rvs, n_samples, 
        method='lhs', pce_order=8, seed=42
    )
    
    pce_mean = result['statistics']['mean']
    pce_var = result['statistics']['variance']
    
    # Analytical values
    ana_mean = ishigami_analytical_mean()
    ana_var = ishigami_analytical_variance()
    
    mean_error = abs(pce_mean - ana_mean) / ana_mean
    var_error = abs(pce_var - ana_var) / ana_var
    
    print(f"Ishigami PCE Mean: {pce_mean:.6f} (Analytical: {ana_mean:.6f}, Error: {mean_error:.4%})")
    print(f"Ishigami PCE Var: {pce_var:.6f} (Analytical: {ana_var:.6f}, Error: {var_error:.4%})")
    
    assert mean_error < 0.01, f"Mean error {mean_error:.4%} > 1%"
    assert var_error < 0.01, f"Variance error {var_error:.4%} > 1%"


# ============================================================================
# Test 2: Resistance Prediction UQ
# ============================================================================
def resistance_model(params):
    """Simplified resistance model: R = C * L * B * T * Cb^2 * V^2"""
    L, B, T, Cb = params
    C = 0.5  # Simplified coefficient
    V = 10.0  # Speed
    return C * L * B * T * Cb**2 * V**2


@pytest.mark.uq
def test_uq_mc_vs_pce_resistance():
    """Compare exact moments, MC 10^4 and a degree-five PCE (256 samples)."""
    engine = UQEngine()
    
    # Define inputs: L/B/T/Cb ±1% uniform
    L_mean, L_std = 100.0, 1.0
    B_mean, B_std = 20.0, 0.2
    T_mean, T_std = 5.0, 0.05
    Cb_mean, Cb_std = 0.7, 0.007
    
    rvs = [
        UniformRV('L', L_mean * 0.99, L_mean * 1.01),
        UniformRV('B', B_mean * 0.99, B_mean * 1.01),
        UniformRV('T', T_mean * 0.99, T_mean * 1.01),
        UniformRV('Cb', Cb_mean * 0.99, Cb_mean * 1.01),
    ]
    
    # MC with 10^4 samples
    n_mc = 10000
    X_mc = engine.sample(rvs, n_mc, method='mc', seed=42)
    Y_mc = np.array([resistance_model(X_mc[i]) for i in range(n_mc)])
    mc_mean = np.mean(Y_mc)
    mc_var = np.var(Y_mc)
    
    # The response is a total-degree-five polynomial. Fit all 126 terms
    # with an explicit independent uniform population measure.
    n_pce = 256
    X_pce = engine.sample(rvs, n_pce, method='lhs', seed=42)
    Y_pce = np.array([resistance_model(X_pce[i]) for i in range(n_pce)])
    
    basis_types = ['uniform'] * 4
    centers = np.array([L_mean, B_mean, T_mean, Cb_mean])
    pce_model = fit_pce(X_pce, Y_pce, basis_types, order=5,
                        measure=list(zip(centers, .01*centers)))
    pce_stats = pce_model.get_statistics()
    pce_mean = pce_stats['mean']
    pce_var = pce_stats['variance']

    # Independent exact uniform moments: factor the product response.
    lo, hi = .99*centers, 1.01*centers
    def moments(k):
        return (hi**(k+1)-lo**(k+1))/((k+1)*(hi-lo))
    exact_mean = 50*np.prod(moments(1)[:3])*moments(2)[3]
    exact_var = 2500*np.prod(moments(2)[:3])*moments(4)[3] - exact_mean**2
    assert pce_mean == pytest.approx(exact_mean, rel=1e-9)
    assert pce_var == pytest.approx(exact_var, rel=1e-9)
    assert abs(mc_mean-exact_mean)/exact_mean < .05
    assert abs(mc_var-exact_var)/exact_var < .05
    
    mean_error = abs(pce_mean - mc_mean) / mc_mean
    var_error = abs(pce_var - mc_var) / mc_var
    
    print(f"Resistance MC Mean: {mc_mean:.6f}, PCE Mean: {pce_mean:.6f}, Error: {mean_error:.4%}")
    print(f"Resistance MC Var: {mc_var:.6f}, PCE Var: {pce_var:.6f}, Error: {var_error:.4%}")
    
    assert mean_error < 0.05, f"Mean error {mean_error:.4%} > 5%"
    assert var_error < 0.05, f"Variance error {var_error:.4%} > 5%"


# ============================================================================
# Test 3: GM Value UQ
# ============================================================================
def gm_model(params):
    """Simplified GM model: GM = KM - KG - FM"""
    KG = params[0]
    KM = 3.5  # Metacentric height from keel (simplified constant)
    FM = 0.5  # Metacentric radius (simplified constant)
    return KM - KG - FM


@pytest.mark.uq
def test_uq_confidence_interval_gm():
    """Test GM UQ: KG ±0.1m normal, 95% CI vs MC 10^5 error < 2%."""
    engine = UQEngine()
    
    # Define input: KG ~ N(2.5, 0.1)
    rvs = [NormalRV('KG', 2.5, 0.1)]
    
    # MC with 10^5 samples
    n_mc = 100000
    X_mc = engine.sample(rvs, n_mc, method='mc', seed=42)
    Y_mc = np.array([gm_model(X_mc[i]) for i in range(n_mc)])
    mc_mean = np.mean(Y_mc)
    mc_std = np.std(Y_mc)
    mc_ci_lower = mc_mean - 1.96 * mc_std
    mc_ci_upper = mc_mean + 1.96 * mc_std
    
    # PCE with 50 samples
    n_pce = 50
    X_pce = engine.sample(rvs, n_pce, method='lhs', seed=42)
    Y_pce = np.array([gm_model(X_pce[i]) for i in range(n_pce)])
    
    basis_types = ['normal']
    pce_model = fit_pce(X_pce, Y_pce, basis_types, order=2)
    pce_stats = pce_model.get_statistics()
    pce_mean = pce_stats['mean']
    pce_std = pce_stats['std']
    pce_ci_lower = pce_mean - 1.96 * pce_std
    pce_ci_upper = pce_mean + 1.96 * pce_std
    
    mean_error = abs(pce_mean - mc_mean) / mc_mean
    ci_lower_error = abs(pce_ci_lower - mc_ci_lower) / abs(mc_ci_lower)
    ci_upper_error = abs(pce_ci_upper - mc_ci_upper) / abs(mc_ci_upper)
    
    print(f"GM MC Mean: {mc_mean:.6f}, PCE Mean: {pce_mean:.6f}, Error: {mean_error:.4%}")
    print(f"GM MC 95% CI: [{mc_ci_lower:.6f}, {mc_ci_upper:.6f}]")
    print(f"GM PCE 95% CI: [{pce_ci_lower:.6f}, {pce_ci_upper:.6f}]")
    
    assert mean_error < 0.02, f"Mean error {mean_error:.4%} > 2%"
    assert ci_lower_error < 0.02, f"CI lower error {ci_lower_error:.4%} > 2%"
    assert ci_upper_error < 0.02, f"CI upper error {ci_upper_error:.4%} > 2%"


# ============================================================================
# Test 4: Sobol Indices
# ============================================================================
@pytest.mark.uq
def test_uq_sobol_indices():
    """Test Sobol indices against analytical values for Ishigami."""
    engine = UQEngine()
    
    rvs = [
        UniformRV('x1', -np.pi, np.pi),
        UniformRV('x2', -np.pi, np.pi),
        UniformRV('x3', -np.pi, np.pi),
    ]
    
    # Run UQ study
    result = engine.run_uq_study(
        ishigami_function, rvs, 1024, 
        method='lhs', pce_order=8, seed=42
    )
    
    sobol = result['sensitivity']
    
    # Exact reference, independently checked by tensor-product quadrature.
    (ana_s1, ana_s2, ana_s3), (ana_st1, ana_st2, ana_st3) = ishigami_analytical_sobol()

    s1 = sobol['first_order']['param_0']
    s2 = sobol['first_order']['param_1']
    s3 = sobol['first_order']['param_2']
    st1 = sobol['total_order']['param_0']
    st2 = sobol['total_order']['param_1']
    st3 = sobol['total_order']['param_2']
    
    errors = [
        abs(s1 - ana_s1) / ana_s1 if ana_s1 > 0 else abs(s1),
        abs(s2 - ana_s2) / ana_s2 if ana_s2 > 0 else abs(s2),
        abs(s3 - ana_s3),
        abs(st1 - ana_st1) / ana_st1 if ana_st1 > 0 else abs(st1),
        abs(st2 - ana_st2) / ana_st2 if ana_st2 > 0 else abs(st2),
        abs(st3 - ana_st3) / ana_st3 if ana_st3 > 0 else abs(st3),
    ]
    
    max_error = max(errors)
    print(f"Sobol S1: {s1:.4f} (Ana: {ana_s1:.4f}), S2: {s2:.4f} (Ana: {ana_s2:.4f}), S3: {s3:.4f} (Ana: {ana_s3:.4f})")
    print(f"Sobol ST1: {st1:.4f} (Ana: {ana_st1:.4f}), ST2: {st2:.4f} (Ana: {ana_st2:.4f}), ST3: {st3:.4f} (Ana: {ana_st3:.4f})")
    print(f"Max Sobol error: {max_error:.4%}")
    
    assert max_error < 0.05, f"Sobol index error {max_error:.4%} > 5%"


# ============================================================================
# Test 5: Convergence
# ============================================================================
@pytest.mark.uq
def test_uq_convergence():
    """Check MC against exact moments and PCE against exact polynomial degree."""
    engine = UQEngine()
    rvs = [UniformRV('x', 0, 1)]
    result = engine.monte_carlo_convergence(
        lambda x: x[0]**2, rvs, max_samples=1000, step=100, seed=42
    )
    n = np.asarray(result['sample_sizes'])
    means = np.asarray(result['means'])
    stds = np.asarray(result['stds'])
    se = np.asarray(result['standard_errors'])
    # For U(0,1), E[X^2]=1/3 and Var[X^2]=4/45.
    # Output spread does not decrease to zero with sample count.
    exact_std = np.sqrt(4/45)
    np.testing.assert_allclose(se, stds / np.sqrt(n-1), rtol=1e-14)
    assert abs(stds[-1]-exact_std) < 0.02
    assert np.all(np.abs(means-1/3) < 4*exact_std/np.sqrt(n))
    assert se[-1] < se[0]/2

    cv = engine.pce_cross_validation_error(
        lambda x: x[0]**2, rvs, max_order=5, n_samples=100, seed=42
    )
    assert cv['orders'] == [1, 2, 3, 4, 5]
    # A linear fit cannot represent a quadratic. All sufficiently sampled
    # higher degrees can; roundoff need not produce a unimodal error curve.
    assert cv['errors'][0] > 1e-3
    assert all(0 <= v < 1e-24 for v in cv['errors'][1:])


@pytest.mark.uq
def test_mc_nested_prefix_and_evaluation_budget():
    engine = UQEngine()
    rvs = [UniformRV('x', 0, 1)]
    seen = []
    def f(x):
        seen.append(x[0])
        return x[0]**2
    result = engine.monte_carlo_convergence(f, rvs, max_samples=23, step=10, seed=42)
    assert len(seen) == 23
    assert result['sample_sizes'] == [10, 20, 23]
    for i, n in enumerate(result['sample_sizes']):
        y = np.asarray(seen[:n])**2
        assert result['means'][i] == pytest.approx(y.mean())
        assert result['stds'][i] == pytest.approx(y.std())
        assert result['standard_errors'][i] == pytest.approx(y.std(ddof=1)/np.sqrt(n))


@pytest.mark.uq
@pytest.mark.parametrize('max_samples,step', [(0,1),(10,0),(10,11),(True,2),(10,2.5)])
def test_mc_invalid_convergence_budget(max_samples, step):
    with pytest.raises(ValueError):
        UQEngine().monte_carlo_convergence(
            lambda x: x[0], [UniformRV('x', 0, 1)],
            max_samples=max_samples, step=step, seed=42
        )


@pytest.mark.uq
def test_mc_single_sample_standard_error_undefined():
    result = UQEngine().monte_carlo_convergence(
        lambda x: x[0], [UniformRV('x', 0, 1)], max_samples=1, step=1, seed=42
    )
    assert result['standard_errors'] == [None]
    assert result['stds'] == [0.0]


# ============================================================================
# Test 6: Efficiency
# ============================================================================
@pytest.mark.uq
def test_uq_efficiency():
    """Test PCE 100 vs MC 10^4, error < 5%."""
    engine = UQEngine()
    
    rvs = [UniformRV('x', 0, 1)]
    
    # MC 10^4
    n_mc = 10000
    X_mc = engine.sample(rvs, n_mc, method='mc', seed=42)
    Y_mc = np.array([x[0]**2 for x in X_mc])
    mc_mean = np.mean(Y_mc)
    mc_var = np.var(Y_mc)
    
    # PCE 100
    n_pce = 100
    X_pce = engine.sample(rvs, n_pce, method='lhs', seed=42)
    Y_pce = np.array([x[0]**2 for x in X_pce])
    
    basis_types = ['uniform']
    pce_model = fit_pce(X_pce, Y_pce, basis_types, order=3)
    pce_stats = pce_model.get_statistics()
    pce_mean = pce_stats['mean']
    pce_var = pce_stats['variance']
    
    mean_error = abs(pce_mean - mc_mean) / mc_mean
    var_error = abs(pce_var - mc_var) / mc_var
    
    print(f"Efficiency MC Mean: {mc_mean:.6f}, PCE Mean: {pce_mean:.6f}, Error: {mean_error:.4%}")
    print(f"Efficiency MC Var: {mc_var:.6f}, PCE Var: {pce_var:.6f}, Error: {var_error:.4%}")
    
    assert mean_error < 0.05, f"Mean error {mean_error:.4%} > 5%"
    assert var_error < 0.05, f"Variance error {var_error:.4%} > 5%"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
