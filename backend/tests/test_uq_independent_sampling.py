import numpy as np
import pytest

from modules.uq.distributions import UniformRV, NormalRV
from modules.uq.samplers import get_sampler


@pytest.mark.parametrize("distribution,variance", [("uniform", 1 / 3), ("normal", 1.0)])
def test_seeded_mc_joint_distribution(distribution, variance):
    if distribution == "uniform":
        rvs = [UniformRV("x", -1, 1), UniformRV("y", -1, 1)]
    else:
        rvs = [NormalRV("x", 0, 1), NormalRV("y", 0, 1)]
    x = get_sampler("mc").generate(2, 20000, rvs, seed=42)
    assert abs(np.corrcoef(x.T)[0, 1]) < 0.04
    assert abs(np.var(x.sum(axis=1)) / (2 * variance) - 1) < 0.05
    assert np.allclose(x.var(axis=0), variance, rtol=0.05)


def test_seeded_mc_reproducible():
    rvs = [UniformRV("x", -1, 1), UniformRV("y", -1, 1)]
    sampler = get_sampler("mc")
    x = sampler.generate(2, 64, rvs, seed=42)
    np.testing.assert_array_equal(x, sampler.generate(2, 64, rvs, seed=42))
    assert not np.array_equal(x, sampler.generate(2, 64, rvs, seed=43))


@pytest.mark.parametrize("method", ["lhs", "sobol"])
def test_one_sample_fallback_has_distinct_streams(method):
    rvs = [UniformRV("x", -1, 1), UniformRV("y", -1, 1)]
    sampler = get_sampler(method)
    x = sampler.generate(2, 1, rvs, seed=42)
    assert x.shape == (1, 2)
    assert x[0, 0] != x[0, 1]
    np.testing.assert_array_equal(x, sampler.generate(2, 1, rvs, seed=42))
