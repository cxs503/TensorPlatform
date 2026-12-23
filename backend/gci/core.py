"""
TensorPlatform GCI Module - Grid Convergence Index Calculation
"""

import numpy as np
from typing import List, Dict, Tuple, Optional, Union
import json

def compute_gci(
    grids: List[float],
    quantities: List[float],
    fs: float = 1.25,
    verbose: bool = False
) -> Dict:
    """
    Compute Grid Convergence Index (GCI) using Richardson Extrapolation.
    
    Args:
        grids: List of grid sizes (e.g., cell counts or characteristic lengths). 
               Must be at least 3, sorted descending (coarsest to finest).
        quantities: List of computed quantities corresponding to each grid.
        fs: Safety factor (1.25 for 3 grids, 3.0 for 2 grids).
        verbose: If True, print detailed steps.
        
    Returns:
        Dictionary containing:
        - p: Estimated order of accuracy
        - f_ext: Richardson extrapolated value
        - gci_12: GCI between grid 1 and 2
        - gci_23: GCI between grid 2 and 3
        - gci_avg: Average GCI
        - u: Uncertainty U = f_ext * GCI_avg
        - details: Detailed calculation steps
        
    Raises:
        ValueError: If less than 2 grids provided, or if grids/quantities length mismatch.
    """
    if len(grids) < 2:
        raise ValueError("At least 2 grids are required for convergence study.")
    if len(grids) != len(quantities):
        raise ValueError("Length of grids and quantities must match.")
    
    # Sort grids descending (coarsest first)
    paired = sorted(zip(grids, quantities), key=lambda x: x[0], reverse=True)
    grids_sorted = [p[0] for p in paired]
    quantities_sorted = [p[1] for p in paired]
    
    n = len(grids_sorted)
    details = {
        "n_grids": n,
        "grids": grids_sorted,
        "quantities": quantities_sorted,
        "ratios": [],
        "orders": [],
        "gci_values": []
    }
    
    if n >= 3:
        # 3-grid case (standard GCI)
        h1, h2, h3 = grids_sorted[0], grids_sorted[1], grids_sorted[2]
        f1, f2, f3 = quantities_sorted[0], quantities_sorted[1], quantities_sorted[2]
        
        r12 = h1 / h2
        r23 = h2 / h3
        
        if r12 <= 1 or r23 <= 1:
            raise ValueError("Grid ratio must be > 1 (coarser grid first).")
            
        details["ratios"] = [r12, r23]
        
        # Calculate p using 3 grids
        denom = f2 - f3
        if abs(denom) < 1e-15:
            # If f2 ~ f3, convergence is achieved, p is high or undefined.
            p = 10.0 # Assume high convergence
            details["warning"] = "f2 and f3 are nearly identical. p assumed high."
        else:
            # Generalized p for non-uniform grids
            r_avg = np.sqrt(r12 * r23)
            if abs(f1 - f2) < 1e-15:
                p = 10.0
            else:
                p = np.log(abs(f1 - f2) / abs(f2 - f3)) / np.log(r_avg)
                
        details["p"] = p
        
        # Richardson Extrapolation
        # f_ext = f3 + (f3 - f2) / (r^p - 1)
        r = r_avg
        if abs(r**p - 1) < 1e-15:
            f_ext = f3
            details["warning"] = "r^p - 1 is near zero. f_ext = f3."
        else:
            f_ext = f3 + (f3 - f2) / (r**p - 1)
            
        details["f_ext"] = f_ext
        
        # GCI calculations
        # GCI_23 = Fs / (r^p - 1) * |(f3 - f2) / f3|
        gci_23 = (fs / (r**p - 1)) * abs((f3 - f2) / f3) if abs(r**p - 1) > 1e-15 else 0.0
        
        # GCI_12 = Fs / (r^p - 1) * |(f1 - f2) / f2|
        gci_12 = (fs / (r**p - 1)) * abs((f1 - f2) / f2) if abs(r**p - 1) > 1e-15 else 0.0
        
        details["gci_12"] = gci_12
        details["gci_23"] = gci_23
        
        gci_avg = (gci_12 + gci_23) / 2
        details["gci_avg"] = gci_avg
        
        u = f_ext * gci_avg
        details["u"] = u
        
        if verbose:
            print(f"Grid sizes: {grids_sorted}")
            print(f"Quantities: {quantities_sorted}")
            print(f"Order p: {p:.4f}")
            print(f"Extrapolated f_ext: {f_ext:.6f}")
            print(f"GCI_12: {gci_12:.4f}%")
            print(f"GCI_23: {gci_23:.4f}%")
            print(f"GCI_avg: {gci_avg:.4f}%")
            print(f"Uncertainty U: {u:.6f}")
            
        return {
            "p": p,
            "f_ext": f_ext,
            "gci_12": gci_12,
            "gci_23": gci_23,
            "gci_avg": gci_avg,
            "u": u,
            "details": details
        }
    
    # Fallback for 2 grids (assume p=1 or p=2? Let's assume p=1 for robustness or raise error)
    # Prompt says "2 grids" -> Fs=3.0. But p cannot be calculated.
    # We will assume p=1 for 2-grid case or require 3.
    # Let's allow 2 grids with assumed p=1.
    if n == 2:
        h1, h2 = grids_sorted[0], grids_sorted[1]
        f1, f2 = quantities_sorted[0], quantities_sorted[1]
        
        if h1 <= h2:
            raise ValueError("Grid ratio must be > 1 (coarser grid first).")
            
        r = h1 / h2
        p = 1.0 # Assumed
        details["p"] = p
        details["warning"] = "Only 2 grids provided. Assuming p=1."
        
        if abs(r**p - 1) < 1e-15:
            f_ext = f2
        else:
            f_ext = f2 + (f1 - f2) / (r**p - 1)
            
        details["f_ext"] = f_ext
        
        # GCI for 2 grids
        gci = (fs / (r**p - 1)) * abs((f1 - f2) / f2)
        details["gci"] = gci
        
        return {
            "p": p,
            "f_ext": f_ext,
            "gci": gci,
            "details": details
        }
