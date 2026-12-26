"""Population energies for the existing unnormalized Legendre/Hermite basis."""
from math import factorial, prod

import numpy as np


def population_energies(coefficients, indices, basis_types):
    """Return c_alpha**2 E[psi_alpha**2] under independent known marginals.

    Legendre uses uniform probability on [-1,1]; probabilists' Hermite
    uses standard normal probability. These are not sample-column norms.
    """
    weights = []
    for alpha in indices:
        factors = []
        for degree, family in zip(alpha, basis_types):
            if family == 'uniform':
                factors.append(1.0 / (2 * degree + 1))
            elif family == 'normal':
                factors.append(float(factorial(degree)))
            else:
                raise ValueError(f"Unsupported PCE measure: {family}")
        weights.append(prod(factors))
    return np.square(coefficients) * np.asarray(weights)
