"""
TensorPlatform UQ - Polynomial Chaos Expansion (PCE).
Zero domain semantics.
"""
import numpy as np
from scipy import stats
from typing import List, Tuple, Dict, Any, Optional
from .distributions import RandomVariable
from .pce_measure import population_energies


class PCEBasis:
    """Orthogonal polynomial basis for PCE."""
    
    @staticmethod
    def legendre(x: np.ndarray, n: int) -> np.ndarray:
        """Legendre polynomial of degree n. P_0=1, P_1=x, P_2=(3x^2-1)/2, ..."""
        if n == 0:
            return np.ones_like(x)
        elif n == 1:
            return x.copy()
        else:
            p_prev2 = np.ones_like(x)
            p_prev1 = x.copy()
            for k in range(2, n + 1):
                p_curr = ((2 * k - 1) * x * p_prev1 - (k - 1) * p_prev2) / k
                p_prev2 = p_prev1
                p_prev1 = p_curr
            return p_curr

    @staticmethod
    def hermite(x: np.ndarray, n: int) -> np.ndarray:
        """Probabilist's Hermite polynomial. He_0=1, He_1=x, He_2=x^2-1, ..."""
        if n == 0:
            return np.ones_like(x)
        elif n == 1:
            return x.copy()
        else:
            p_prev2 = np.ones_like(x)
            p_prev1 = x.copy()
            for k in range(2, n + 1):
                p_curr = x * p_prev1 - (k - 1) * p_prev2
                p_prev2 = p_prev1
                p_prev1 = p_curr
            return p_curr

    @staticmethod
    def get_polynomial(dist_type: str, x: np.ndarray, n: int) -> np.ndarray:
        """Get orthogonal polynomial for given distribution type."""
        if dist_type == 'uniform':
            return PCEBasis.legendre(x, n)
        elif dist_type == 'normal':
            return PCEBasis.hermite(x, n)
        else:
            raise ValueError(f"Unsupported distribution type for PCE: {dist_type}")


class PCEModel:
    """Polynomial Chaos Expansion model."""
    
    def __init__(self, n_params: int, max_order: int = 3):
        self.n_params = n_params
        self.max_order = max_order
        self.coefficients = None
        self.basis_types = None
        self.total_terms = 0
        self.locs = None
        self.scales = None
        self.n_samples = None
        self.basis_norms = None
        self.measure_is_explicit = False
        self._train_X = None
        self._train_Y = None
        
    def _get_multinomial_indices(self, max_order: int, n_params: int) -> List[Tuple[int, ...]]:
        """Generate multi-index tuples for PCE basis."""
        indices = []
        self._generate_indices(max_order, n_params, 0, [], indices)
        return indices
    
    def _generate_indices(self, max_order: int, n_params: int,
                          current_param: int, current_index: List[int],
                          result: List[Tuple[int, ...]]):
        """Enumerate all degrees <= max_order, including the constant."""
        remaining = max_order - sum(current_index)
        if current_param == n_params - 1:
            for degree in range(remaining + 1):
                result.append(tuple(current_index + [degree]))
        else:
            for degree in range(remaining + 1):
                self._generate_indices(max_order, n_params, current_param + 1,
                                       current_index + [degree], result)

    def _standardize(self, X: np.ndarray) -> np.ndarray:
        """Standardize inputs to [-1, 1] for uniform, standard normal for normal."""
        X_std = np.zeros_like(X, dtype=float)
        for j in range(self.n_params):
            if self.basis_types[j] == 'uniform':
                X_std[:, j] = (X[:, j] - self.locs[j]) / self.scales[j]
            else:
                X_std[:, j] = (X[:, j] - self.locs[j]) / self.scales[j]
        return X_std
    
    def _evaluate_basis(self, X: np.ndarray, multi_index: Tuple[int, ...]) -> np.ndarray:
        """Evaluate PCE basis function at given points."""
        X_std = self._standardize(X)
        result = np.ones(X.shape[0])
        for j, alpha_j in enumerate(multi_index):
            if alpha_j > 0:
                result *= PCEBasis.get_polynomial(self.basis_types[j], X_std[:, j], alpha_j)
        return result
    
    def fit_regression(self, X: np.ndarray, Y: np.ndarray,
                       basis_types: List[str], order: int = None, *, measure=None):
        """Fit total-degree PCE. Optional measure gives (location, scale) per axis.

        With explicit measure, uniform scale is the half-width and normal
        scale the population standard deviation. Without it, preserve the
        legacy sample-scaled prediction and empirical statistics API.
        """
        if order is None:
            order = self.max_order
        X = np.asarray(X, dtype=float)
        Y = np.asarray(Y, dtype=float)
        if (X.ndim != 2 or X.shape[1] != self.n_params or X.shape[0] == 0
                or Y.shape != (X.shape[0],) or len(basis_types) != self.n_params
                or not np.isfinite(X).all() or not np.isfinite(Y).all()
                or self.n_params < 1 or order < 0):
            raise ValueError("Invalid PCE regression inputs")
        # Invalidate any prior fit before changing the basis or training state.
        self.coefficients = None
        self.max_order = order
        self.basis_types = list(basis_types)
        self.measure_is_explicit = measure is not None
        if measure is None:
            self.locs = np.mean(X, axis=0)
            self.scales = np.std(X, axis=0)
            self.scales[self.scales == 0] = 1.0
        else:
            parameters = np.asarray(measure, dtype=float)
            if (parameters.shape != (self.n_params, 2)
                    or not np.isfinite(parameters).all()
                    or np.any(parameters[:, 1] <= 0)
                    or any(t not in ('uniform', 'normal') for t in basis_types)):
                raise ValueError("Invalid explicit PCE probability measure")
            self.locs = parameters[:, 0].copy()
            self.scales = parameters[:, 1].copy()
        self.n_samples = X.shape[0]
        self._train_X = X
        self._train_Y = Y

        multi_indices = self._get_multinomial_indices(order, self.n_params)
        self.total_terms = len(multi_indices)
        if self.n_samples < self.total_terms:
            raise ValueError("Insufficient samples for PCE basis")
        Phi = np.column_stack([self._evaluate_basis(X, alpha) for alpha in multi_indices])
        norms = np.linalg.norm(Phi, axis=0)
        norms[norms == 0] = 1.0
        self.basis_norms = norms
        # Do not center the design and discard a coefficient: the first
        # column is now the actual constant basis function.
        coefficients, _, rank, _ = np.linalg.lstsq(Phi / norms, Y, rcond=None)
        if rank != self.total_terms:
            raise ValueError("Rank-deficient PCE design; coefficients are not identifiable")
        self.coefficients = coefficients / norms
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict Y values using fitted PCE."""
        if self.coefficients is None:
            raise ValueError("Model not fitted yet.")
            
        predictions = np.zeros(X.shape[0])
        for k, alpha in enumerate(self._get_multinomial_indices(self.max_order, self.n_params)):
            predictions += self.coefficients[k] * self._evaluate_basis(X, alpha)
        return predictions
    
    def get_statistics(self) -> Dict[str, float]:
        """Return population surrogate moments when the input measure is known."""
        if self.coefficients is None:
            raise ValueError("Model not fitted yet.")
        if self.measure_is_explicit:
            indices = self._get_multinomial_indices(self.max_order, self.n_params)
            mean = float(self.coefficients[0])
            variance = float(population_energies(
                self.coefficients, indices, self.basis_types)[1:].sum())
        else:
            mean = float(np.mean(self._train_Y))
            variance = float(np.var(self._train_Y))
        return {
            'mean': mean,
            'variance': variance,
            'std': np.sqrt(variance),
        }

    def get_sobol_indices(self) -> Dict[str, Dict[str, float]]:
        """Compute Sobol sensitivity indices from PCE coefficients."""
        if self.coefficients is None:
            raise ValueError("Model not fitted yet.")
            
        multi_indices = self._get_multinomial_indices(self.max_order, self.n_params)
        energies = (population_energies(self.coefficients, multi_indices, self.basis_types)
                    if self.measure_is_explicit else
                    np.square(self.coefficients) * self.basis_norms**2 / self.n_samples)
        total_variance = float(energies[1:].sum())
        first_order, total_order = {}, {}
        for i in range(self.n_params):
            key = f'param_{i}'
            first = sum(energies[k] for k, alpha in enumerate(multi_indices)
                        if alpha[i] > 0 and sum(a > 0 for a in alpha) == 1)
            total = sum(energies[k] for k, alpha in enumerate(multi_indices) if alpha[i] > 0)
            first_order[key] = float(first / total_variance) if total_variance else 0.0
            total_order[key] = float(total / total_variance) if total_variance else 0.0
        return {'first_order': first_order, 'total_order': total_order}



def fit_pce(X: np.ndarray, Y: np.ndarray, basis_types: List[str], 
            order: int = 3, method: str = 'regression', *, measure=None) -> PCEModel:
    """Fit PCE model."""
    n_params = X.shape[1]
    model = PCEModel(n_params, max_order=order)
    model.fit_regression(X, Y, basis_types, order, measure=measure)
    return model


def adaptive_pce_order(X: np.ndarray, Y: np.ndarray, basis_types: List[str],
                       max_order: int = 5, n_folds: int = 5, *, measure=None) -> Tuple[PCEModel, int]:
    """Select order by held-out K-fold error and refit with the same measure.

    With declared marginals, keep the population coordinate map fixed across
    all folds and the final model; the legacy no-measure API is unchanged.
    """
    from math import comb

    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    if (X.ndim != 2 or X.shape[1] < 1 or Y.shape != (X.shape[0],)
            or len(basis_types) != X.shape[1] or not np.isfinite(X).all()
            or not np.isfinite(Y).all() or isinstance(n_folds, bool)
            or not isinstance(n_folds, (int, np.integer))
            or not 2 <= n_folds <= X.shape[0] or isinstance(max_order, bool)
            or not isinstance(max_order, (int, np.integer)) or max_order < 1):
        raise ValueError("Invalid PCE cross-validation inputs")

    n_samples, n_params = X.shape
    folds = np.array_split(np.random.default_rng(0).permutation(n_samples), n_folds)
    best_order = None
    best_error = float('inf')
    min_train = n_samples - max(len(fold) for fold in folds)
    for order in range(1, max_order + 1):
        if comb(n_params + order, order) > min_train:
            break  # Higher degrees cannot have enough training rows either.
        squared_error = 0.0
        for held_out in folds:
            train = np.ones(n_samples, dtype=bool)
            train[held_out] = False
            model = fit_pce(X[train], Y[train], basis_types, order=order, measure=measure)
            residual = model.predict(X[held_out]) - Y[held_out]
            squared_error += float(residual @ residual)
        mean_error = squared_error / n_samples
        if mean_error < best_error:
            best_error = mean_error
            best_order = order

    if best_order is None:
        raise ValueError("No PCE order has enough cross-validation training samples")
    return fit_pce(X, Y, basis_types, order=best_order, measure=measure), best_order
