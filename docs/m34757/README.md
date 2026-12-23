# TensorPlatform GCI Module

## Overview
The GCI (Grid Convergence Index) module provides automated grid convergence study capabilities for the TensorPlatform. It supports GCI calculation, Richardson extrapolation, and multi-solver adaptation.

## Features
- **GCI Calculation**: Automatically computes GCI for 2 or 3 grid families.
- **Richardson Extrapolation**: Estimates the exact solution $f_{ext}$ and convergence order $p$.
- **Multi-Solver Support**: Works with LBM, FEM, DEM, FVM, BEM, etc.
- **CLI Interface**: Easy-to-use command-line tool.

## Installation
The module is part of the TensorPlatform backend. No additional installation is required.

## Usage

### Python API
```python
from backend.gci.core import compute_gci

grids = [1.0, 0.5, 0.25]
quantities = [1.0, 0.75, 0.625]

result = compute_gci(grids, quantities, fs=1.25, verbose=True)
print(result)
```

### CLI
```bash
tensor-gci --grids 1.0,0.5,0.25 --quantities 1.0,0.75,0.625 --output result.json
```

## Verification Cases
1. **LBM Cavity Re1000**: $u_{max}$ convergence with $p \approx 2$.
2. **FEM Beam Bending**: Max deflection with $p \approx 2$.
3. **DEM Oedometer**: Porosity $\phi$ with $p \approx 1$.

## References
- Roache, P. J. (1998). *Verification and Validation in Computational Science and Engineering*.
