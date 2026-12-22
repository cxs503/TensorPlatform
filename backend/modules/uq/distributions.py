"""
TensorPlatform UQ - Random Variable Distributions.
Zero domain semantics.
"""
import numpy as np
from scipy import stats
from typing import Tuple, List, Dict, Any


class RandomVariable:
    """Base class for random variables."""
    def __init__(self, name: str):
        self.name = name

    def sample(self, n: int, seed: int = None) -> np.ndarray:
        raise NotImplementedError

    def pdf(self, x: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def cdf(self, x: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def mean(self) -> float:
        raise NotImplementedError

    def std(self) -> float:
        raise NotImplementedError

    def ppf(self, q: np.ndarray) -> np.ndarray:
        raise NotImplementedError


class UniformRV(RandomVariable):
    """Uniform distribution U(a, b)."""
    def __init__(self, name: str, low: float, high: float):
        super().__init__(name)
        self.low = low
        self.high = high

    def sample(self, n: int, seed: int = None) -> np.ndarray:
        rng = np.random.default_rng(seed)
        return rng.uniform(self.low, self.high, size=n)

    def pdf(self, x: np.ndarray) -> np.ndarray:
        return np.where((x >= self.low) & (x <= self.high), 1.0 / (self.high - self.low), 0.0)

    def cdf(self, x: np.ndarray) -> np.ndarray:
        return np.clip((x - self.low) / (self.high - self.low), 0.0, 1.0)

    def mean(self) -> float:
        return (self.low + self.high) / 2.0

    def std(self) -> float:
        return (self.high - self.low) / np.sqrt(12.0)

    def ppf(self, q: np.ndarray) -> np.ndarray:
        return self.low + q * (self.high - self.low)


class NormalRV(RandomVariable):
    """Normal distribution N(mu, sigma)."""
    def __init__(self, name: str, mu: float, sigma: float):
        super().__init__(name)
        self.mu = mu
        self.sigma = sigma

    def sample(self, n: int, seed: int = None) -> np.ndarray:
        rng = np.random.default_rng(seed)
        return rng.normal(self.mu, self.sigma, size=n)

    def pdf(self, x: np.ndarray) -> np.ndarray:
        return stats.norm.pdf(x, self.mu, self.sigma)

    def cdf(self, x: np.ndarray) -> np.ndarray:
        return stats.norm.cdf(x, self.mu, self.sigma)

    def mean(self) -> float:
        return self.mu

    def std(self) -> float:
        return self.sigma

    def ppf(self, q: np.ndarray) -> np.ndarray:
        return stats.norm.ppf(q, self.mu, self.sigma)


class TriangularRV(RandomVariable):
    """Triangular distribution [a, b, c] (c is mode)."""
    def __init__(self, name: str, a: float, b: float, c: float):
        super().__init__(name)
        self.a = a
        self.b = b
        self.c = c

    def sample(self, n: int, seed: int = None) -> np.ndarray:
        rng = np.random.default_rng(seed)
        u = rng.uniform(0, 1, size=n)
        fc = (self.c - self.a) / (self.b - self.a)
        x = np.where(u < fc,
                     self.a + np.sqrt(u * (self.c - self.a) * (self.b - self.a)),
                     self.b - np.sqrt((1 - u) * (self.b - self.a) * (self.c - self.a)))
        return x

    def pdf(self, x: np.ndarray) -> np.ndarray:
        fc = (self.c - self.a) / (self.b - self.a)
        return np.where(x < self.a, 0.0,
                np.where(x <= self.c, 2 * (x - self.a) / ((self.b - self.a) * (self.c - self.a)),
                np.where(x <= self.b, 2 * (self.b - x) / ((self.b - self.a) * (self.b - self.c)),
                0.0)))

    def cdf(self, x: np.ndarray) -> np.ndarray:
        fc = (self.c - self.a) / (self.b - self.a)
        return np.where(x < self.a, 0.0,
                np.where(x <= self.c, (x - self.a)**2 / ((self.b - self.a) * (self.c - self.a)),
                np.where(x <= self.b, 1 - (self.b - x)**2 / ((self.b - self.a) * (self.b - self.c)),
                1.0)))

    def mean(self) -> float:
        return (self.a + self.b + self.c) / 3.0

    def std(self) -> float:
        return np.sqrt((self.a**2 + self.b**2 + self.c**2 - self.a * self.b - self.a * self.c - self.b * self.c) / 18.0)

    def ppf(self, q: np.ndarray) -> np.ndarray:
        fc = (self.c - self.a) / (self.b - self.a)
        return np.where(q < fc,
                     self.a + np.sqrt(q * (self.c - self.a) * (self.b - self.a)),
                     self.b - np.sqrt((1 - q) * (self.b - self.a) * (self.c - self.a)))


class LogNormalRV(RandomVariable):
    """Log-normal distribution."""
    def __init__(self, name: str, mu: float, sigma: float):
        super().__init__(name)
        self.mu = mu
        self.sigma = sigma

    def sample(self, n: int, seed: int = None) -> np.ndarray:
        rng = np.random.default_rng(seed)
        return rng.lognormal(self.mu, self.sigma, size=n)

    def pdf(self, x: np.ndarray) -> np.ndarray:
        return stats.lognorm.pdf(x, s=self.sigma, scale=np.exp(self.mu))

    def cdf(self, x: np.ndarray) -> np.ndarray:
        return stats.lognorm.cdf(x, s=self.sigma, scale=np.exp(self.mu))

    def mean(self) -> float:
        return np.exp(self.mu + self.sigma**2 / 2.0)

    def std(self) -> float:
        return np.sqrt((np.exp(self.sigma**2) - 1) * np.exp(2 * self.mu + self.sigma**2))

    def ppf(self, q: np.ndarray) -> np.ndarray:
        return stats.lognorm.ppf(q, s=self.sigma, scale=np.exp(self.mu))


def create_rv(name: str, dist_type: str, **kwargs) -> RandomVariable:
    """Factory function to create random variables."""
    if dist_type == 'uniform':
        return UniformRV(name, kwargs['low'], kwargs['high'])
    elif dist_type == 'normal':
        return NormalRV(name, kwargs['mu'], kwargs['sigma'])
    elif dist_type == 'triangular':
        return TriangularRV(name, kwargs['a'], kwargs['b'], kwargs['c'])
    elif dist_type == 'lognormal':
        return LogNormalRV(name, kwargs['mu'], kwargs['sigma'])
    else:
        raise ValueError(f"Unknown distribution type: {dist_type}")
