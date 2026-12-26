"""Analytic probability-measure checks for the legacy UQ entrypoint."""
import numpy as np
import pytest
from scipy.special import eval_legendre, eval_hermitenorm, roots_hermitenorm

from modules.uq import UQEngine, UniformRV, NormalRV
from modules.uq.pce import fit_pce, adaptive_pce_order
from modules.uq.pce_measure import population_energies


def test_quadrature_independent_mixed_basis():
    indices = [(0,0),(1,0),(0,1),(2,0),(0,2),(1,1),(3,2)]
    c = np.array([4.,2.,-3.,.5,1.,-2.,.75])
    u, wu = np.polynomial.legendre.leggauss(10)
    z, wz = roots_hermitenorm(10)
    wu /= 2
    wz /= wz.sum()
    terms = np.array([a * eval_legendre(i,u)[:,None] * eval_hermitenorm(j,z)[None,:]
                      for a,(i,j) in zip(c,indices)])
    quadrature = np.einsum('kij,i,j->k',terms**2,wu,wz)
    e = population_energies(c,indices,['uniform','normal'])
    np.testing.assert_allclose(e,quadrature,rtol=1e-13,atol=1e-13)
    y = terms.sum(axis=0)
    mean = np.einsum('ij,i,j->',y,wu,wz)
    var = np.einsum('ij,i,j->',(y-mean)**2,wu,wz)
    np.testing.assert_allclose([mean,var],[c[0],e[1:].sum()],rtol=1e-13)


def test_biased_design_does_not_define_uniform_law():
    x = np.linspace(.7,1,30)[:,None]
    model = fit_pce(x, x[:,0]**2, ['uniform'], order=2, measure=[(.5,.5)])
    stats = model.get_statistics()
    assert stats['mean'] == pytest.approx(1/3, abs=1e-12)
    assert stats['variance'] == pytest.approx(4/45, abs=1e-12)
    np.testing.assert_allclose(model.predict(np.array([[0.],[.2],[1.]])),
                               [0.,.04,1.], atol=1e-12)
    legacy = fit_pce(x, x[:,0]**2, ['uniform'], order=2)
    assert legacy.get_statistics()['mean'] == pytest.approx(np.mean(x[:,0]**2))


def test_engine_population_mixed_interactions():
    def response(x):
        u = (x[0]-3)/2
        z = (x[1]-2.5)/.1
        return 3 + 2*u + 4*z + 5*u*z
    result = UQEngine().run_uq_study(response,
        [UniformRV('u',1,5),NormalRV('z',2.5,.1)], 120,
        method='lhs', pce_order=2, seed=42)
    variance = 4/3 + 16 + 25/3
    assert result['statistics_source'] == 'population_surrogate'
    assert result['sensitivity_source'] == 'population_surrogate'
    assert result['statistics']['mean'] == pytest.approx(3, abs=1e-12)
    assert result['statistics']['variance'] == pytest.approx(variance, rel=1e-12)
    for kind, expected in [('first_order', [4/3,16]), ('total_order',[29/3,16+25/3])]:
        np.testing.assert_allclose(list(result['sensitivity'][kind].values()),
                                   np.array(expected)/variance, rtol=1e-12, atol=1e-12)


def test_constant_sobol_schema_and_invalid_measure():
    x = np.linspace(0,1,10)[:,None]
    model = fit_pce(x, np.full(10,4.), ['uniform'], order=0, measure=[(.5,.5)])
    assert model.get_sobol_indices() == {'first_order':{'param_0':0.},'total_order':{'param_0':0.}}
    with pytest.raises(ValueError, match='Invalid explicit PCE probability measure'):
        fit_pce(x, x[:,0], ['uniform'], order=1, measure=[(.5,0.)])


def test_adaptive_order_preserves_declared_population():
    x = np.linspace(.7, 1., 60)[:, None]
    y = x[:, 0]**2
    model, order = adaptive_pce_order(x, y, ['uniform'], max_order=4,
                                      measure=[(.5, .5)])
    assert order >= 2
    assert model.measure_is_explicit
    assert model.get_statistics()['mean'] == pytest.approx(1/3, abs=1e-10)
    assert model.get_statistics()['variance'] == pytest.approx(4/45, abs=1e-10)
    np.testing.assert_allclose(model.predict(np.array([[0.], [.2], [1.]])),
                               [0., .04, 1.], atol=1e-9)
