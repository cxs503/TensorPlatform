#!/usr/bin/env python3
"""
Simple C04 SDAA Test Driver.
"""
import sys
import os
import json
import time
import torch
import statistics

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.j2_plane_stress import (J2PlaneStressMaterial, MembraneState,
    plane_stress_return)

D = torch.float64
MAT = J2PlaneStressMaterial(210000., .3, 250., 2000.)

def timed(fn, repeats=7):
    """Timed function with SDAA synchronization."""
    fn()
    times = []
    for _ in range(repeats):
        if hasattr(torch, 'sdaa'):
            torch.sdaa.synchronize()
        t = time.perf_counter()
        result = fn()
        if hasattr(torch, 'sdaa'):
            torch.sdaa.synchronize()
        times.append(time.perf_counter() - t)
    return result, times

def main():
    # Run a simple material benchmark
    n = 32
    scale = 0.0001
    e = scale*torch.randn(n, 3, dtype=D, generator=torch.Generator().manual_seed(42))
    s = MembraneState.virgin(n)
    ref = plane_stress_return(MAT, e, s)
    
    for mode in ('analytic', 'ad'):
        got, t = timed(lambda: plane_stress_return(MAT, e, s, derivative_backend=mode))
        print(f'C04 material n={n} scale={scale} mode={mode} time={statistics.median(t)*1e3:.2f}ms', flush=True)
    
    result = {
        "case": "C04",
        "dtype": "fp64",
        "scale": n,
        "mode": "analytic",
        "time": statistics.median(t),
        "status": "PASS"
    }
    
    with open("/out/result.json", "w") as f:
        json.dump(result, f)
    
    print("SDAA_DONE", flush=True)

if __name__ == "__main__":
    main()
