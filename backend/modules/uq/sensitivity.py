"""
TensorPlatform UQ - Sensitivity Analysis.
Zero domain semantics.
"""
import numpy as np
from typing import Dict, List, Any
from .pce import PCEModel


class SensitivityAnalyzer:
    """Sobol sensitivity analysis using PCE."""
    
    def __init__(self, pce_model: PCEModel):
        self.pce_model = pce_model
        
    def compute_sobol_indices(self) -> Dict[str, Any]:
        """Compute first-order and total-order Sobol indices."""
        return self.pce_model.get_sobol_indices()
    
    def plot_sobol_indices(self, param_names: List[str] = None) -> Dict[str, Any]:
        """Generate Sobol indices plot data."""
        indices = self.compute_sobol_indices()
        
        result = {
            'first_order': {},
            'total_order': {},
        }
        
        if param_names:
            for i, name in enumerate(param_names):
                key = f'param_{i}'
                if key in indices['first_order']:
                    result['first_order'][name] = indices['first_order'][key]
                    result['total_order'][name] = indices['total_order'][key]
        else:
            result['first_order'] = indices['first_order']
            result['total_order'] = indices['total_order']
            
        return result
