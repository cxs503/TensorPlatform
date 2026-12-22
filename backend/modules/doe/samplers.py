"""
DOE Samplers: LHS, Orthogonal (Taguchi), Full Factorial.
Zero domain semantics.
"""
import numpy as np
from typing import List, Tuple, Dict, Any
from scipy.stats.qmc import LatinHypercube


class Sampler:
    """Base class for DOE samplers."""
    def generate(self, n_params: int, n_samples: int, bounds: List[Tuple[float, float]]) -> np.ndarray:
        raise NotImplementedError


class LHSampler(Sampler):
    """Latin Hypercube Sampling."""
    def generate(self, n_params: int, n_samples: int, bounds: List[Tuple[float, float]]) -> np.ndarray:
        if n_samples < 2:
            return np.array(bounds[:n_params]).reshape(1, -1) if n_params > 0 else np.array([]).reshape(0, 0)
        
        # Use scipy's QMC LHS
        lhc = LatinHypercube(d=n_params, seed=42)
        samples = lhc.random(n=n_samples)
        
        # Scale to bounds
        scaled_samples = np.zeros_like(samples)
        for i, (low, high) in enumerate(bounds):
            scaled_samples[:, i] = low + samples[:, i] * (high - low)
        
        return scaled_samples


class OrthogonalSampler(Sampler):
    """Orthogonal Array Sampler (Taguchi).
    Supports L9(3^4) and L16(4^5) by default.
    """
    def __init__(self):
        self.tables = {
            'L9_3_4': self._generate_L9(),
            'L16_4_5': self._generate_L16(),
        }

    def _generate_L9(self) -> np.ndarray:
        """Generate L9(3^4) orthogonal array.
        Levels: 1, 2, 3 -> mapped to 0, 1, 2 for internal use.
        """
        # Standard L9(3^4) array (1-indexed)
        l9 = np.array([
            [1, 1, 1, 1],
            [1, 2, 2, 2],
            [1, 3, 3, 3],
            [2, 1, 2, 3],
            [2, 2, 3, 1],
            [2, 3, 1, 2],
            [3, 1, 3, 2],
            [3, 2, 1, 3],
            [3, 3, 2, 1],
        ])
        # Convert to 0-indexed
        return l9 - 1

    def _generate_L16(self) -> np.ndarray:
        """Generate L16(4^5) orthogonal array."""
        # Standard L16(4^5) array (1-indexed)
        l16 = np.array([
            [1, 1, 1, 1, 1],
            [1, 2, 2, 2, 2],
            [1, 3, 3, 3, 3],
            [1, 4, 4, 4, 4],
            [2, 1, 1, 2, 2],
            [2, 2, 2, 1, 1],
            [2, 3, 3, 4, 4],
            [2, 4, 4, 3, 3],
            [3, 1, 2, 1, 3],
            [3, 2, 3, 4, 2],
            [3, 3, 4, 2, 1],
            [3, 4, 1, 3, 4],
            [4, 1, 2, 4, 4],
            [4, 2, 3, 3, 3],
            [4, 3, 4, 1, 2],
            [4, 4, 1, 2, 1],
        ])
        return l16 - 1

    def generate(self, n_params: int, n_samples: int, bounds: List[Tuple[float, float]]) -> np.ndarray:
        if n_params <= 4:
            table = self.tables['L9_3_4']
            n_levels = 3
        elif n_params <= 5:
            table = self.tables['L16_4_5']
            n_levels = 4
        else:
            raise ValueError(f"Orthogonal sampler only supports up to 5 parameters. Got {n_params}.")
        
        # Select rows
        if n_samples <= len(table):
            selected = table[:n_samples]
        else:
            # Repeat if needed
            repeats = (n_samples + len(table) - 1) // len(table)
            selected = np.tile(table, (repeats, 1))[:n_samples]
        
        # Scale to bounds
        scaled_samples = np.zeros_like(selected, dtype=float)
        for i, (low, high) in enumerate(bounds):
            # Map level to continuous value (center of level)
            level_width = (high - low) / n_levels
            for j, level in enumerate(selected[:, i]):
                scaled_samples[j, i] = low + (level + 0.5) * level_width
        
        return scaled_samples


class FullFactorialSampler(Sampler):
    """Full Factorial Sampler."""
    def generate(self, n_params: int, n_samples: int, bounds: List[Tuple[float, float]]) -> np.ndarray:
        if n_params == 0:
            return np.array([]).reshape(0, 0)
        
        # For full factorial, n_samples determines the resolution
        # e.g., n_samples=27 for 3 levels per param, n_params=3
        levels_per_param = int(round(n_samples ** (1.0 / n_params)))
        if levels_per_param ** n_params != n_samples:
            # If not a perfect power, just use n_samples as the number of points
            # and distribute them evenly
            points = []
            for i in range(n_samples):
                point = []
                for j in range(n_params):
                    low, high = bounds[j]
                    point.append(low + (i / (n_samples - 1)) * (high - low) if n_samples > 1 else (low + high) / 2)
                points.append(point)
            return np.array(points)
        
        # Generate cartesian product
        levels = np.linspace(0, 1, levels_per_param)
        grids = np.meshgrid(*[levels] * n_params)
        cartesian = np.stack([g.ravel() for g in grids], axis=-1)
        
        # Scale to bounds
        scaled = np.zeros_like(cartesian)
        for i, (low, high) in enumerate(bounds):
            scaled[:, i] = low + cartesian[:, i] * (high - low)
        
        return scaled
