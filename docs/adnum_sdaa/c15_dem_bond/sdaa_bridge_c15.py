#!/usr/bin/env python3
"""
SDAA Bridge for TensorDEM C15 Benchmark.
Uses SSH to run TensorDEM C15 benchmark on SDAA hardware.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

CRED = "/root/.lws702_cred"
IMG = "lbm_test:snap_1114"
HOST = "test002@10.71.12.99"
WORK_DIR = "/root/tp-agent/work/m31976"
BOND_DIR = f"{WORK_DIR}/docs/adnum_sdaa/c15_dem_bond"


def ssh(cmd, timeout=120):
    """Execute SSH command."""
    result = subprocess.run(
        ["sshpass", "-f", CRED, "ssh", "-o", "StrictHostKeyChecking=no", HOST, cmd],
        capture_output=True, text=True, timeout=timeout + 10
    )
    return result


def scp_put(local_path, remote_path, timeout=60):
    """Copy file to remote host."""
    result = subprocess.run(
        ["sshpass", "-f", CRED, "scp", "-o", "StrictHostKeyChecking=no", local_path, remote_path],
        capture_output=True, text=True, timeout=timeout + 10
    )
    return result


def tar_copy(local_dir, remote_path, timeout=120):
    """Copy directory to remote host via tar pipe."""
    parent = os.path.dirname(local_dir)
    name = os.path.basename(local_dir)
    cmd = f"cd {parent} && tar czf - {name} | sshpass -f {CRED} ssh -o StrictHostKeyChecking=no {HOST} 'mkdir -p {remote_path} && tar xzf - -C {remote_path} --strip-components=1'"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout + 10)
    return result


def main():
    print("=== TensorDEM C15 SDAA Benchmark Bridge ===", flush=True)
    
    # Create temp directories on host
    host_work = "/tmp/adnum_sdaa_c15_work"
    host_out = "/tmp/adnum_sdaa_c15_out"
    
    # Clean up any existing locks
    ssh("rm -rf /tmp/sdaa_locks/card* 2>/dev/null; true")
    
    # Find an available card
    card = None
    for i in range(32):
        lock_dir = f"/tmp/sdaa_locks/card{i}"
        r = ssh(f"test -d {lock_dir} && echo locked || echo free")
        if "free" in r.stdout:
            card = i
            break
    
    if card is None:
        print("ERROR: No available SDAA card", flush=True)
        return 1
    
    print(f"Selected card: {card}", flush=True)
    
    # Create lock
    r = ssh(f"mkdir -p /tmp/sdaa_locks/card{card}")
    if r.returncode != 0:
        print(f"ERROR: Failed to create lock: {r.stderr}", flush=True)
        return 1
    
    cname = None  # Will be set before docker run
    try:
        # Prepare work directory on host
        r = ssh(f"mkdir -p {host_work} {host_out}")
        if r.returncode != 0:
            print(f"ERROR: Failed to create work dir: {r.stderr}", flush=True)
            return 1
        
        # Copy benchmark files to host
        files_to_copy = [
            'bond_event_sensitivity_sdaa.py',
            'c15_sdaa_container_runner.py',
            'bond_event_sensitivity.py',
        ]
        
        for fname in files_to_copy:
            src = f"{BOND_DIR}/{fname}"
            if not os.path.exists(src):
                print(f"WARNING: {src} not found, skipping", flush=True)
                continue
            r = scp_put(src, f"{HOST}:{host_work}/{fname}")
            if r.returncode != 0:
                print(f"ERROR: Failed to copy {fname}: {r.stderr}", flush=True)
                return 1
            print(f"Copied {fname}", flush=True)
        
        # Copy TensorDEM source (minimal: just the bond_event_sensitivity module)
        tensor_dem_src = "/root/tensor-ecosystem/TensorDEM/src/tensordem"
        r = tar_copy(tensor_dem_src, f"{host_work}/tensordem")
        if r.returncode != 0:
            print(f"ERROR: Failed to copy TensorDEM src: {r.stderr}", flush=True)
            return 1
        print("Copied TensorDEM source", flush=True)
        
        # Create container name
        cname = f"sdaa_c15_{card}_{int(time.time())}"
        
        # Run container
        print(f"Starting SDAA container on card {card}...", flush=True)
        cmd = (
            f"docker run --rm --name {cname} "
            f"--device /dev/tcaicard{card} "
            f"-v {host_work}:/work "
            f"-v {host_out}:/out "
            f"{IMG} "
            f"bash -c 'source /opt/tecoai/setvars.sh >/dev/null 2>&1; "
            f"cd /work && PYTHONPATH=/work python c15_sdaa_container_runner.py'"
        )
        
        r = ssh(cmd, timeout=1200)  # 20 min timeout
        print(r.stdout, flush=True)
        if r.stderr:
            print(f"STDERR: {r.stderr}", flush=True)
        
        if r.returncode != 0:
            print(f"Container exited with code {r.returncode}", flush=True)
            # Try to fetch partial results
            r = ssh(f"cat {host_out}/c15_sdaa_results.json 2>/dev/null")
            if r.returncode == 0 and r.stdout:
                with open(f"{WORK_DIR}/c15_sdaa_partial_results.json", "w") as f:
                    f.write(r.stdout)
                print("Partial results saved", flush=True)
            return r.returncode
        
        # Fetch results
        r = ssh(f"cat {host_out}/c15_sdaa_results.json 2>/dev/null")
        if r.returncode == 0 and r.stdout:
            with open(f"{WORK_DIR}/c15_sdaa_results.json", "w") as f:
                f.write(r.stdout)
            print("Results fetched successfully", flush=True)
        else:
            print("WARNING: Failed to fetch results", flush=True)
        
        # Save device info
        r = ssh("/opt/tecoai/bin/teco-smi 2>/dev/null | head -30")
        if r.returncode == 0:
            with open(f"{WORK_DIR}/docs/adnum_sdaa/c15_dem_bond/sdaa_device_info.txt", "w") as f:
                f.write(f"Card {card} info:\n")
                f.write(r.stdout)
            print("Device info saved", flush=True)
        
        return 0
        
    finally:
        # Cleanup
        print("Cleaning up...", flush=True)
        if cname:
            ssh(f"docker rm -f {cname} >/dev/null 2>&1")
        ssh(f"rm -rf {host_work} {host_out}; rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
        print("Cleanup complete", flush=True)


if __name__ == '__main__':
    sys.exit(main())
