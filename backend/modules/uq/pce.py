"""
TensorPlatform UQ - Polynomial Chaos Expansion (PCE).
Zero domain semantics.
"""
import numpy as np
from scipy import stats
from typing import List, Tuple, Dict, Any, Optional
from .distributions import RandomVariable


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
        """Standardize inputs to [-1, 1] for uniform, [0, 1] for normal."""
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
                       basis_types: List[str], order: int = None):
        """Fit the complete total-degree basis including the intercept."""
        if order is None:
            order = self.max_order
        X = np.asarray(X, dtype=float)
        Y = np.asarray(Y, dtype=float)
        if (X.ndim != 2 or X.shape[1] != self.n_params or X.shape[0] == 0
                or Y.shape != (X.shape[0],) or len(basis_types) != self.n_params
                or not np.isfinite(X).all() or not np.isfinite(Y).all()
                or self.n_params < 1 or order < 0):
            raise ValueError("Invalid PCE regression inputs")
        self.max_order = order
        self.basis_types = basis_types
        self.locs = np.mean(X, axis=0)
        self.scales = np.std(X, axis=0)
        self.scales[self.scales == 0] = 1.0
        self.n_samples = X.shape[0]
        self._train_X = X
        self._train_Y = Y

        multi_indices = self._get_multinomial_indices(order, self.n_params)
        self.total_terms = len(multi_indices)
        Phi = np.column_stack([self._evaluate_basis(X, alpha) for alpha in multi_indices])
        norms = np.linalg.norm(Phi, axis=0)
        norms[norms == 0] = 1.0
        self.basis_norms = norms
        # Do not center the design and discard a coefficient: the first
        # column is now the actual constant basis function.
        coefficients, _, _, _ = np.linalg.lstsq(Phi / norms, Y, rcond=None)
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
        """Return empirical training-output moments, not PCE quadrature moments."""
        if self.coefficients is None:
            raise ValueError("Model not fitted yet.")
        # Preserve the empirical statistics API after correcting the intercept.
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
        total_variance = 0.0
        for k, alpha in enumerate(multi_indices):
            if any(a > 0 for a in alpha):
                total_variance += (self.coefficients[k])**2 * (self.basis_norms[k]**2 / self.n_samples)
                
        if total_variance == 0:
            return {f'param_{i}': {'S_i': 0.0, 'S_Ti': 0.0} for i in range(self.n_params)}
            
        first_order = {}
        for i in range(self.n_params):
            var_i = 0.0
            for k, alpha in enumerate(multi_indices):
                if alpha[i] > 0 and all(alpha[j] == 0 for j in range(self.n_params) if j != i):
                    var_i += (self.coefficients[k])**2 * (self.basis_norms[k]**2 / self.n_samples)
            first_order[f'param_{i}'] = var_i / total_variance
            
        total_order = {}
        for i in range(self.n_params):
            var_Ti = 0.0
            for k, alpha in enumerate(multi_indices):
                if alpha[i] > 0:
                    var_Ti += (self.coefficients[k])**2 * (self.basis_norms[k]**2 / self.n_samples)
            total_order[f'param_{i}'] = var_Ti / total_variance
            
        return {
            'first_order': first_order,
            'total_order': total_order,
        }


def fit_pce(X: np.ndarray, Y: np.ndarray, basis_types: List[str], 
            order: int = 3, method: str = 'regression') -> PCEModel:
    """Fit PCE model."""
    n_params = X.shape[1]
    model = PCEModel(n_params, max_order=order)
    model.fit_regression(X, Y, basis_types, order)
    return model


def adaptive_pce_order(X: np.ndarray, Y: np.ndarray, basis_types: List[str],
                       max_order: int = 5, n_folds: int = 5) -> Tuple[PCEModel, int]:
    """Find optimal PCE order using cross-validation."""
    best_order = 1
    best_error = float('inf')
    best_model = None
    
    for order in range(1, max_order + 1):
        errors = []
        for i in range(len(Y)):
            X_train = np.delete(X, i, axis=0)
            Y_train = np.delete(Y, i)
            X_test = X[i:i+1]
            Y_test = Y[i]
            
            model = fit_pce(X_train, Y_train, basis_types, order=order)
            pred = model.predict(X_test)
            errors.append((pred - Y_test)**2)
            
        mean_error = np.mean(errors)
        if mean_error < best_error:
            best_error = mean_error
            best_order = order
            best_model = model
            
    return best_model, best_order
