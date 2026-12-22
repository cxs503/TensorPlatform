"""
Grid Convergence Index (GCI) and Richardson Extrapolation.
Zero domain semantics.
"""
import numpy as np
from typing import List, Tuple, Dict, Any


def richardson_extrapolation(f_h: float, f_h2: float, f_h4: float, r: float = 2.0, p: float = None) -> Tuple[float, float]:
    """
    Perform Richardson Extrapolation using 3 grid levels.
    
    Args:
        f_h: Result on fine grid (h)
        f_h2: Result on medium grid (2h)
        f_h4: Result on coarse grid (4h)
        r: Grid refinement ratio (default 2.0)
        p: Order of convergence (default None, will be estimated)
    
    Returns:
        (extrapolated_value, estimated_order_p)
    """
    # Estimate order of convergence p if not provided
    if p is None:
        # For a method with order p: f(h) = f_exact + C * h^p
        # (f_h - f_h2) / (f_h2 - f_h4) = r^p
        # p = ln((f_h - f_h2) / (f_h2 - f_h4)) / ln(r)
        diff_fine = f_h - f_h2
        diff_coarse = f_h2 - f_h4
        
        if abs(diff_fine) < 1e-15 or abs(diff_coarse) < 1e-15 or diff_fine * diff_coarse <= 0:
            p = 1.0  # Fallback
        else:
            p = np.log(abs(diff_fine / diff_coarse)) / np.log(r)
    
    # Richardson extrapolation
    # f(h) = f_exact + C * h^p
    # f_h - f_h2 = C * h^p * (1 - 1/r^p)
    # C * h^p = (f_h - f_h2) * r^p / (r^p - 1)
    # f_exact = f_h - C * h^p = f_h - (f_h - f_h2) * r^p / (r^p - 1)
    r_p = r ** p
    f_exact = f_h - (f_h - f_h2) * r_p / (r_p - 1)
    
    return f_exact, p


def compute_gci(f_h: float, f_h2: float, f_h4: float, r: float = 2.0, p: float = None, safety_factor: float = 1.25) -> Dict[str, float]:
    """
    Compute Grid Convergence Index (GCI).
    
    Args:
        f_h: Result on fine grid
        f_h2: Result on medium grid
        f_h4: Result on coarse grid
        r: Grid refinement ratio
        p: Order of convergence
        safety_factor: Safety factor for GCI (default 1.25 for 3 grids)
    
    Returns:
        Dictionary with GCI values and convergence status
    """
    f_exact, p_est = richardson_extrapolation(f_h, f_h2, f_h4, r, p)
    
    # GCI fine/coarse
    e_fine = abs(f_h - f_h2)
    e_medium = abs(f_h2 - f_h4)
    
    gci_fine = safety_factor * e_fine / (r ** p_est - 1) * 100  # Percentage
    gci_medium = safety_factor * e_medium / (r ** p_est - 1) * 100
    
    # Check monotonic convergence
    monotonic = (f_h - f_h2) * (f_h2 - f_h4) > 0
    
    # Check oscillatory convergence
    oscillatory = (f_h - f_h2) * (f_h2 - f_h4) < 0
    
    return {
        'gci_fine': gci_fine,
        'gci_medium': gci_medium,
        'p_estimated': p_est,
        'f_exact': f_exact,
        'monotonic': monotonic,
        'oscillatory': oscillatory,
        'converged': gci_fine < 1.0,  # Threshold: 1%
    }
