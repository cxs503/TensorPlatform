"""Numerical API compatibility for the supported NumPy 1.x and 2.x runtimes."""
import numpy as np

# NumPy 1.24 (backend lock) calls this trapz; 2.x exposes trapezoid.
# Resolve lazily on the fallback side: newer NumPy can remove trapz.
trapezoid = getattr(np, "trapezoid", None) or np.trapz
