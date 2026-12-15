#!/usr/bin/env python3
"""
SDAA A3 Campaign Runner for C04, C05, C06.
Runs TensorFEM benchmarks on real SDAA cards via SSH/Docker.
"""
import os
import sys
import json
import time
import subprocess
import argparse
import shutil
from pathlib import Path

# Configuration
HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
IMG = "lbm_test:snap_1114"
WORK_DIR = "/tmp/adnum_sdaa_work"
OUT_DIR = "/tmp/adnum_sdaa_out"
LOCK_DIR = "/tmp/sdaa_locks"

# Cases from registry
CASES = {
    "C04": {
        "repo": "TensorFEM",
        "sha": "7d401fb3b42eb523ca8daeb0c48986262487e813",
        "driver": "examples/adnum_c04.py",
        "scales": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "modes": ["analytic", "ad"],
        "dtype": "fp64"
    },
    "C05": {
        "repo": "TensorFEM",
        "sha": "6af55760b5311ed39e5d994130e108bbd78de7df",
        "driver": "examples/adnum_c05.py",
        "scales": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "modes": ["analytic", "fd", "ad"],
        "dtype": "fp64"
    },
    "C06": {
        "repo": "TensorFEM",
        "sha": "2346ecd0755476f3412bdd4087bc6ab4cf821111",
        "driver": "examples/adnum_c06.py",
        "scales": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "modes": ["analytic", "fd", "ad"],
        "dtype": "fp64"
    }
}

def ssh(args, stdin=None, timeout=120):
    """Execute command on remote host via sshpass."""
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout + 10)

def acquire_card():
    """Acquire an available SDAA card."""
    for c in range(32):
        r = ssh(f"mkdir {LOCK_DIR}/card{c} 2>/dev/null && echo OK")
        if r.returncode == 0 and b"OK" in r.stdout:
            return c
    return None

def release_card(card):
    """Release SDAA card."""
    ssh(f"rmdir {LOCK_DIR}/card{card} 2>/dev/null; true")

def archive_repo(repo, sha):
    """Archive a repo at a specific SHA."""
    repo_path = f"/root/tensor-ecosystem/{repo}"
    if not os.path.exists(repo_path):
        print(f"Repo {repo} not found at {repo_path}")
        return None
    tar_cmd = ["git", "-C", repo_path, "archive", sha]
    result = subprocess.run(tar_cmd, capture_output=True)
    if result.returncode != 0:
        print(f"Failed to archive {repo} at {sha}")
        return None
    return result.stdout

def run_case(case_name, dtype, scale, mode, card):
    """Run a single case on the SDAA card."""
    case_config = CASES[case_name]
    tag = f"{case_name}_{dtype}_{scale}_{mode}"
    wt = f"{WORK_DIR}/{tag}"
    out = f"{OUT_DIR}/{tag}"
    
    # Create directories on remote host
    r = ssh(f"mkdir -p {wt} {out}")
    if r.returncode != 0:
        print(f"Failed to create directories for {tag}")
        return None

    # Archive and upload repo
    archive = archive_repo(case_config["repo"], case_config["sha"])
    if archive is None:
        return None
    
    r = ssh(f"tar xzf - -C {wt} && mkdir -p {LOCK_DIR}", stdin=archive, timeout=180)
    if r.returncode != 0:
        print(f"Failed to upload archive for {tag}")
        return None

    # Create wrapper driver script
    # The wrapper imports the original driver and runs it on SDAA
    driver_script = f'''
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

# Import the original driver module
import {case_config["driver"].replace("/", ".").replace(".py", "")}

# Override timed function to use SDAA synchronization
original_timed = {case_config["driver"].replace("/", ".").replace(".py", "")}.timed

def timed_sdaa(fn, repeats=7):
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

{case_config["driver"].replace("/", ".").replace(".py", "")}.timed = timed_sdaa

# Run the original driver
if __name__ == "__main__":
    # Modify sys.argv to pass the correct arguments
    sys.argv = ["driver.py", "--output", "/out/result.json"]
    # Add scale and mode arguments if needed
    # This depends on the specific driver implementation
    {case_config["driver"].replace("/", ".").replace(".py", "")}.main()
'''
    
    r = ssh(f"cat > {wt}/driver.py", stdin=driver_script.encode())
    if r.returncode != 0:
        print(f"Failed to write driver for {tag}")
        return None

    # Run container
    env = f"-e CASE={case_name} -e DTYPE={dtype} -e SCALE={scale} -e MODE={mode}"
    cname = f"sdaa_{tag}"
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v {wt}:/work -v {out}:/out {env} {IMG} bash -c 'source /opt/tecoai/setvars.sh 2>/dev/null; python3 /work/driver.py'")
    if r.returncode != 0:
        print(f"Failed to start container for {tag}")
        return None

    # Poll for completion
    t0 = time.time()
    while True:
        r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}'")
        status = r.stdout.decode().strip()
        if "Exited" in status:
            break
        if time.time() - t0 > 1200:  # 20 min timeout
            print(f"[{tag}] TIMEOUT, killing")
            ssh(f"docker rm -f {cname}")
            break
        time.sleep(10)

    # Collect results
    rlog = ssh(f"docker logs {cname} 2>&1 | tail -50")
    rj = ssh(f"cat {out}/result.json 2>/dev/null")
    
    result = None
    try:
        result = json.loads(rj.stdout.decode().strip())
    except Exception:
        pass

    # Cleanup
    ssh(f"docker rm -f {cname} >/dev/null 2>&1; rm -rf {wt} {out}")

    # Save result
    result_file = Path(f"/root/tp-agent/work/m32108/docs/adnum_sdaa/{case_name}/{tag}_result.json")
    result_file.parent.mkdir(parents=True, exist_ok=True)
    with open(result_file, "w") as f:
        json.dump(result or {"status": "FAILED"}, f, indent=2)
    
    log_file = Path(f"/root/tp-agent/work/m32108/docs/adnum_sdaa/{case_name}/{tag}_log.txt")
    with open(log_file, "w") as f:
        f.write(rlog.stdout.decode(errors="ignore"))

    print(f"[{tag}] DONE result={'OK' if result else 'MISSING'}")
    return result

def main():
    parser = argparse.ArgumentParser(description="SDAA A3 Campaign")
    parser.add_argument("--case", choices=["C04", "C05", "C06"])
    parser.add_argument("--dtype", choices=["fp64", "fp32"], default="fp64")
    parser.add_argument("--shard", type=str, default=None)
    args = parser.parse_args()

    card = acquire_card()
    if card is None:
        print("No SDAA card available")
        sys.exit(1)
    
    try:
        cases = [args.case] if args.case else list(CASES.keys())
        
        for case_name in cases:
            case_config = CASES[case_name]
            scales = case_config["scales"]
            modes = case_config["modes"]
            
            for scale in scales:
                for mode in modes:
                    print(f"Running {case_name} {args.dtype} scale={scale} mode={mode} on card {card}")
                    result = run_case(case_name, args.dtype, scale, mode, card)
                    if result is None:
                        print(f"Failed to run {case_name} {args.dtype} scale={scale} mode={mode}")
    finally:
        release_card(card)

if __name__ == "__main__":
    main()
