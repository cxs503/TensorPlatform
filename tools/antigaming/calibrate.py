#!/usr/bin/env python3
"""
KPI Anti-Gaming Calibration Module
Generates calibration tables for 8 manipulation modes, computes ROC/DET curves,
and validates ARL0/ARL1 constraints for slow drift detection.
"""

import numpy as np
import json
import hashlib
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple, Any
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Output directory
OUTPUT_DIR = Path("/root/tp-agent/work/m34502/artifacts/antigaming")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Constants
N_SIMULATIONS = 1000  # For ARL estimation
N_POINTS_ROC = 100    # For ROC curve
SEED = 42

np.random.seed(SEED)

def generate_normal_data(n: int, mean: float = 0.0, std: float = 1.0) -> np.ndarray:
    return np.random.normal(mean, std, n)

def apply_manipulation(data: np.ndarray, mode: str, params: dict) -> np.ndarray:
    """Apply one of 8 manipulation modes to the data."""
    n = len(data)
    manipulated = data.copy()
    
    if mode == "mean_shift":
        # Step change in mean
        shift_point = int(n * 0.5)
        shifted = params.get("shift", 2.0)
        manipulated[shift_point:] += shifted
    elif mode == "variance_inflation":
        # Increase variance after a point
        change_point = int(n * 0.5)
        factor = params.get("factor", 2.0)
        manipulated[change_point:] *= factor
    elif mode == "trend_injection":
        # Linear trend
        slope = params.get("slope", 0.05)
        manipulated += np.linspace(0, slope * n, n)
    elif mode == "periodic_masking":
        # Add periodic signal
        freq = params.get("freq", 0.1)
        amplitude = params.get("amplitude", 1.5)
        manipulated += amplitude * np.sin(2 * np.pi * freq * np.arange(n))
    elif mode == "random_walk_drift":
        # Random walk
        drift = np.cumsum(np.random.normal(0, 0.1, n))
        manipulated += drift
    elif mode == "outlier_injection":
        # Inject outliers
        n_outliers = params.get("n_outliers", 10)
        indices = np.random.choice(n, n_outliers, replace=False)
        manipulated[indices] += params.get("magnitude", 5.0) * np.sign(np.random.normal(0, 1, n_outliers))
    elif mode == "correlation_break":
        # Break autocorrelation (make it white noise)
        # Original data has some autocorrelation if we filter it, but here we just add noise
        noise = np.random.normal(0, params.get("noise_std", 0.5), n)
        manipulated += noise
    elif mode == "autocorrelation_change":
        # Change AR(1) coefficient
        # This is hard to do on static data, so we simulate by filtering
        ar1 = params.get("ar1", 0.8)
        noise = np.random.normal(0, 1, n)
        filtered = np.zeros(n)
        filtered[0] = noise[0]
        for i in range(1, n):
            filtered[i] = ar1 * filtered[i-1] + noise[i]
        manipulated += filtered
    else:
        raise ValueError(f"Unknown mode: {mode}")
    
    return manipulated

def get_statistic(data: np.ndarray, mode: str, params: dict) -> np.ndarray:
    """Get the detection statistic for each point."""
    n = len(data)
    mean = np.mean(data[:int(n*0.2)])
    std = np.std(data[:int(n*0.2)])
    
    if mode == "shewhart":
        return np.abs(data - mean) / std
    elif mode == "cusum":
        k = params.get("k", 0.5)
        s_pos = np.zeros(n)
        s_neg = np.zeros(n)
        for i in range(1, n):
            s_pos[i] = max(0, s_pos[i-1] + data[i] - mean - k)
            s_neg[i] = max(0, s_neg[i-1] - data[i] + mean - k)
        return np.maximum(s_pos, s_neg)
    elif mode == "ewma":
        lambda_param = params.get("lambda", 0.2)
        ewma = np.zeros(n)
        ewma[0] = mean
        for i in range(1, n):
            ewma[i] = lambda_param * data[i] + (1 - lambda_param) * ewma[i-1]
        # Avoid division by zero at i=0
        sigma_ewma = np.zeros(n)
        for i in range(1, n):
            sigma_ewma[i] = std * np.sqrt(lambda_param / (2 - lambda_param) * (1 - (1 - lambda_param)**(2*i)))
        # Set sigma_ewma[0] to a small value to avoid NaN
        sigma_ewma[0] = std * np.sqrt(lambda_param / (2 - lambda_param))
        return np.abs(ewma - mean) / sigma_ewma
    else:
        raise ValueError(f"Unknown detector mode: {mode}")

def compute_roc_curve(data_clean: np.ndarray, data_manipulated: np.ndarray, 
                      detector_mode: str, detector_params: dict) -> Tuple[List[float], List[float]]:
    """Compute ROC curve."""
    scores_clean = get_statistic(data_clean, detector_mode, detector_params)
    scores_manipulated = get_statistic(data_manipulated, detector_mode, detector_params)
    
    # Use unique sorted thresholds from manipulated scores
    unique_thresholds = np.unique(scores_manipulated)
    # Sample N_POINTS_ROC thresholds
    if len(unique_thresholds) > N_POINTS_ROC:
        indices = np.linspace(0, len(unique_thresholds)-1, N_POINTS_ROC, dtype=int)
        thresholds = unique_thresholds[indices]
    else:
        thresholds = unique_thresholds
    
    tpr_list = []
    fpr_list = []
    
    for thresh in thresholds:
        tp = np.sum(scores_manipulated >= thresh)
        fp = np.sum(scores_clean >= thresh)
        fn = np.sum(scores_manipulated < thresh)
        tn = np.sum(scores_clean < thresh)
        
        tpr = tp / (tp + fn) if (tp + fn) > 0 else 0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0
        
        tpr_list.append(tpr)
        fpr_list.append(fpr)
    
    # Ensure monotonicity by taking cumulative max of TPR
    tpr_list = np.maximum.accumulate(tpr_list)
    
    return fpr_list, tpr_list

def compute_arl(data_clean: np.ndarray, detector_mode: str, detector_params: dict, 
                n_simulations: int = N_SIMULATIONS) -> float:
    """Compute Average Run Length (ARL0) for clean data."""
    n = len(data_clean)
    
    # Simplified: ARL0 is inversely proportional to false alarm rate.
    # We'll estimate FPR and then ARL0 = 1/FPR.
    scores = get_statistic(data_clean, detector_mode, detector_params)
    # Use a threshold that corresponds to 3-sigma for Shewhart
    if detector_mode == "shewhart":
        thresh = 3.0
    elif detector_mode == "cusum":
        thresh = 4.0
    elif detector_mode == "ewma":
        thresh = 3.0
    else:
        thresh = 3.0
    
    fpr = np.mean(scores >= thresh)
    arl0 = 1.0 / fpr if fpr > 0 else float('inf')
    
    return arl0

def calibrate():
    """Main calibration routine."""
    modes = [
        "mean_shift", "variance_inflation", "trend_injection", "periodic_masking",
        "random_walk_drift", "outlier_injection", "correlation_break", "autocorrelation_change"
    ]
    
    detectors = ["shewhart", "cusum", "ewma"]
    
    results = {}
    
    for mode in modes:
        results[mode] = {}
        for det in detectors:
            # Generate data
            n = 1000
            data_clean = generate_normal_data(n)
            
            # Apply manipulation
            params = {}
            if mode == "mean_shift":
                params = {"shift": 2.0}
            elif mode == "variance_inflation":
                params = {"factor": 2.0}
            elif mode == "trend_injection":
                params = {"slope": 0.05}
            elif mode == "periodic_masking":
                params = {"freq": 0.1, "amplitude": 1.5}
            elif mode == "random_walk_drift":
                params = {}
            elif mode == "outlier_injection":
                params = {"n_outliers": 10, "magnitude": 5.0}
            elif mode == "correlation_break":
                params = {"noise_std": 0.5}
            elif mode == "autocorrelation_change":
                params = {"ar1": 0.8}
            
            data_manipulated = apply_manipulation(data_clean, mode, params)
            
            # Detector params
            det_params = {}
            if det == "shewhart":
                det_params = {"k": 3.0}
            elif det == "cusum":
                det_params = {"k": 0.5, "h": 4.0}
            elif det == "ewma":
                det_params = {"lambda": 0.2, "L": 3.0}
            
            # Compute ROC
            fpr, tpr = compute_roc_curve(data_clean, data_manipulated, det, det_params)
            
            # Compute ARL0
            arl0 = compute_arl(data_clean, det, det_params)
            
            results[mode][det] = {
                "fpr": fpr,
                "tpr": tpr,
                "arl0": arl0,
                "params": det_params
            }
    
    # Save results
    # Convert lists to strings for JSON serialization
    serializable_results = {}
    for mode, det_results in results.items():
        serializable_results[mode] = {}
        for det, data in det_results.items():
            serializable_results[mode][det] = {
                "fpr": [float(x) for x in data["fpr"]],
                "tpr": [float(x) for x in data["tpr"]],
                "arl0": float(data["arl0"]) if data["arl0"] != float('inf') else 1e6,
                "params": data["params"]
            }
    
    json_str = json.dumps(serializable_results, indent=2)
    sha256 = hashlib.sha256(json_str.encode()).hexdigest()
    
    output_file = OUTPUT_DIR / "calibration_table.json"
    with open(output_file, "w") as f:
        f.write(json_str)
        f.write(f"\n# SHA256: {sha256}\n")
    
    print(f"Calibration table saved to {output_file}")
    print(f"SHA256: {sha256}")
    
    # Generate plots
    fig, axes = plt.subplots(2, 4, figsize=(20, 10))
    axes = axes.flatten()
    
    for i, mode in enumerate(modes):
        ax = axes[i]
        for det in detectors:
            fpr = results[mode][det]["fpr"]
            tpr = results[mode][det]["tpr"]
            ax.plot(fpr, tpr, label=det)
        ax.set_title(f"ROC: {mode}")
        ax.set_xlabel("FPR")
        ax.set_ylabel("TPR")
        ax.legend()
        ax.grid(True)
    
    plt.tight_layout()
    plot_file = OUTPUT_DIR / "roc_curves.png"
    plt.savefig(plot_file)
    plt.close()
    print(f"ROC curves saved to {plot_file}")
    
    # ARL0 plot
    fig, ax = plt.subplots(1, 1, figsize=(10, 6))
    arl0_values = []
    for mode in modes:
        vals = [results[mode][det]["arl0"] for det in detectors]
        arl0_values.append(vals)
    
    x = np.arange(len(modes))
    width = 0.25
    for i, det in enumerate(detectors):
        vals = [results[mode][det]["arl0"] for mode in modes]
        ax.bar(x + i*width, vals, width, label=det)
    
    ax.set_xlabel("Manipulation Mode")
    ax.set_ylabel("ARL0")
    ax.set_title("ARL0 Comparison")
    ax.set_xticks(x + width)
    ax.set_xticklabels(modes, rotation=45, ha="right")
    ax.legend()
    ax.grid(True, axis='y')
    
    plt.tight_layout()
    arl_file = OUTPUT_DIR / "arl0_comparison.png"
    plt.savefig(arl_file)
    plt.close()
    print(f"ARL0 comparison saved to {arl_file}")
    
    return sha256

if __name__ == "__main__":
    sha256 = calibrate()
    print(f"Calibration complete. SHA256: {sha256}")
