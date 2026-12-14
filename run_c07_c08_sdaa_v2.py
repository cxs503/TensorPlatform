#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Driver for C07/C08 SDAA benchmark (m32107) - v2.

Writes artifacts to repo directory for fetch compatibility.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import time
import tempfile
import hashlib

# Reuse channel logic from run_probe_sdaa.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "docs", "adnum_sdaa", "registry"))
import run_probe_sdaa as probe_mod

TAG = "m32107"
WT = f"/tmp/adnum_sdaa_{TAG}"
OUT = f"/tmp/adnum_sdaa_{TAG}_out"
IMG = "lbm_test:snap_1114"
PROBE_TIMEOUT_S = 1800  # 30 min for large scale runs
REPO_DIR = "/root/tensor-ecosystem/TensorPlatform"

def get_channel():
    return probe_mod._channel()

def cmd_run(a):
    ssh, img = get_channel()
    card = a.card
    
    # Lock card
    if card < 0:
        r = ssh("mkdir /tmp/sdaa_locks/card0 2>/dev/null && echo OK", timeout=30)
        if r.returncode == 0 and b"OK" in r.stdout:
            card = 0
        else:
            raise SystemExit("No card available")
    else:
        r = ssh(f"mkdir /tmp/sdaa_locks/card{card} 2>/dev/null && echo OK", timeout=30)
        if r.returncode != 0 or b"OK" not in r.stdout:
            raise SystemExit(f"Card {card} busy")

    try:
        # Create temp dir for scripts
        with tempfile.TemporaryDirectory() as tmpdir:
            # Extract TensorBench C07
            tb_sha = "ed1c2e52cfa70df48d615d6bfdac25a56ed9e078"
            tb_dir = os.path.join(tmpdir, "TensorBench")
            os.makedirs(tb_dir, exist_ok=True)
            subprocess.run(["git", "-C", "/root/tensor-ecosystem/TensorBench", "archive", tb_sha, "--", "benchmarks/reference/adnum_wave1/"],
                           stdout=subprocess.PIPE, check=True).stdout | subprocess.run(["tar", "-C", tb_dir, "-x"], input=subprocess.PIPE, check=True)
            
            # Extract TensorDG C08
            td_sha = "2aed01c092f0e8d1a1e3970128f74f999c900822"
            td_dir = os.path.join(tmpdir, "TensorDG")
            os.makedirs(td_dir, exist_ok=True)
            subprocess.run(["git", "-C", "/root/tensor-ecosystem/TensorDG", "archive", td_sha, "--", "tensordg/", "benchmarks/adnum_c08.py"],
                           stdout=subprocess.PIPE, check=True).stdout | subprocess.run(["tar", "-C", td_dir, "-x"], input=subprocess.PIPE, check=True)
            
            # Create benchmark script
            bench_script = os.path.join(tmpdir, "c07_c08_bench.py")
            with open(bench_script, "w") as f:
                f.write(f'''
import sys, os, json, time, math, statistics
import numpy as np
import torch

# Add extracted repos to path
sys.path.insert(0, "{tb_dir}")
sys.path.insert(0, "{td_dir}")

from benchmarks.reference.adnum_wave1.benchmark import problem
from tensordg.burgers_implicit import BurgersImplicitOperator, solve_burgers_implicit
from tensordg.burgers_1d import burgers_error

# Import AD utilities
from torch.func import vmap, jvp

dtype_str = "{a.dtype}"
dtype = torch.float64 if dtype_str == "fp64" else torch.float32
device = "sdaa:0"

torch.set_default_dtype(dtype)
torch.set_default_device(device)

scales = [32, 256, 1024, 4096, 16384, 65536, 262144]
methods = ["analytic", "fd", "ad"]  # A0, A2, A1

results = dict(schema="adnum-c07-c08-sdaa/1", dtype=dtype_str, device=device,
               torch_version=torch.__version__, python_version=sys.version.split()[0],
               c07=dict(), c08=dict())

print(f"Running C07/C08 benchmark on {device} ({dtype_str})", flush=True)

# C07: Nonlinear Diffusion Sensitivity (FD-based)
# The original script runs solve(n, a, h). We adapt it for SDAA.
print("Running C07...", flush=True)
c07_results = []
for n in [31, 63, 127]:  # Original scales from C07 script
    for a in [1., 10.]:
        for h in [1e-3, 1e-4, 1e-5, 1e-6]:
            try:
                # Warmup
                R, J, _, _, truth = problem(n, a, 'diffusion')
                u = torch.zeros(n, dtype=dtype)
                for _ in range(3):
                    R(u)
                
                # Timed runs
                times = []
                for _ in range(7):
                    t0 = time.perf_counter()
                    # Run one solve step (Jacobian eval + solve)
                    r = R(u)
                    J_mat = J(u, True)
                    # Simple iteration for timing
                    for _ in range(10):
                        du = torch.linalg.solve(J_mat, -r)
                        u = u + du
                    torch.sdaa.synchronize()
                    times.append(time.perf_counter() - t0)
                
                c07_results.append(dict(n=n, alpha=a, h=h, times=times,
                                        median=statistics.median(times),
                                        method="fd_solve"))
                print(f"C07 n={n} a={a} h={h} median={statistics.median(times)*1000:.3f}ms", flush=True)
            except Exception as e:
                print(f"C07 n={n} a={a} h={h} ERROR: {e}", flush=True)
                c07_results.append(dict(n=n, alpha=a, h=h, error=str(e)))

results["c07"]["runs"] = c07_results

# C08: Implicit Burgers DG
print("Running C08...", flush=True)
c08_results = []
for n in scales:
    for mode in methods:
        try:
            op = BurgersImplicitOperator(n)
            u = torch.randn(n, 3, dtype=dtype, generator=torch.Generator().manual_seed(23))
            
            # Warmup
            for _ in range(3):
                op.jacobian(u, backend=mode)
            
            # Timed runs
            times = []
            for _ in range(7):
                t0 = time.perf_counter()
                J_mat = op.jacobian(u, backend=mode)
                torch.sdaa.synchronize()
                times.append(time.perf_counter() - t0)
            
            c08_results.append(dict(cells=n, backend=mode, times=times,
                                    median=statistics.median(times),
                                    dtype=dtype_str))
            print(f"C08 n={n} mode={mode} median={statistics.median(times)*1000:.3f}ms", flush=True)
        except Exception as e:
            print(f"C08 n={n} mode={mode} ERROR: {e}", flush=True)
            c08_results.append(dict(cells=n, backend=mode, error=str(e)))

results["c08"]["runs"] = c08_results

# Save results to repo directory
import pathlib
Path = pathlib.Path
out_dir = Path("{REPO_DIR}") / "artifacts" / f"c07_c08_card{card}_{a.dtype}"
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "c07_c08_results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\\n")
print(f"Results saved to {out_dir}", flush=True)
print("DONE", flush=True)
''')
            
            # Stage scripts to remote
            r = ssh(f"mkdir -p {WT} {OUT} && rm -rf {WT}/* && rm -rf {OUT}/*", timeout=60)
            assert r.returncode == 0, r.stderr.decode()[-300:]
            
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as tf:
                for root, dirs, files in os.walk(tmpdir):
                    for file in files:
                        filepath = os.path.join(root, file)
                        arcname = os.path.relpath(filepath, tmpdir)
                        tf.add(filepath, arcname=arcname)
            r = ssh(f"tar xzf - -C {WT}", stdin=buf.getvalue(), timeout=300)
            assert r.returncode == 0, r.stderr.decode()[-300:]
            
            # Launch
            cname = f"adnum_sdaa_{TAG}_card{card}"
            inner = (f"source /opt/tecoai/setvars.sh >/dev/null 2>&1; cd {WT}; "
                     f"timeout {PROBE_TIMEOUT_S} python3 c07_c08_bench.py > {OUT}/bench.log 2>&1; "
                     f"echo \$? > {OUT}/BENCH_RC")
            cmd = (f"docker run --rm --name {cname} --device /dev/tcaicard{card} "
                   f"-v {WT}:/work -v {OUT}:/out {img} bash -c '{inner}'")
            r = ssh(f"nohup bash -c \"{cmd}\" > {OUT}/docker.log 2>&1 & echo LAUNCHED", timeout=60)
            assert r.returncode == 0 and b"LAUNCHED" in r.stdout, r.stderr.decode()[-300:]
            print(f"Launched on card {card}", flush=True)
            
            # Poll
            poll_cmd = f"if [ -f {OUT}/BENCH_RC ]; then echo DONE; " \
                       f"elif docker ps --format '{{{{.Names}}}}' | grep -q ^{cname}$; then echo RUNNING; else echo GONE; fi"
            for _ in range(60):  # Poll for 10 min
                time.sleep(10)
                r = ssh(poll_cmd, timeout=30)
                status = r.stdout.decode().strip()
                print(f"Poll: {status}", flush=True)
                if status == "DONE":
                    break
                elif status == "GONE":
                    print("Job gone, checking log...", flush=True)
                    r = ssh(f"cat {OUT}/bench.log 2>/dev/null | tail -20", timeout=30)
                    print(r.stdout.decode(), flush=True)
                    break
            
            # Fetch results from repo (via ssh)
            r = ssh(f"tar czf - -C {REPO_DIR} artifacts/c07_c08_card{card}_{a.dtype}", timeout=180)
            assert r.returncode == 0, r.stderr.decode()[-300:]
            dest = os.path.join(os.path.dirname(__file__), "artifacts", f"c07_c08_card{card}_{a.dtype}")
            os.makedirs(dest, exist_ok=True)
            with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:gz") as tf:
                tf.extractall(dest)
            print(f"Fetched to {dest}", flush=True)
            
    finally:
        # Cleanup
        ssh(f"docker rm -f {cname} 2>/dev/null; rm -rf {WT} {OUT}", timeout=90)
        ssh(f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null", timeout=30)
        print("Cleaned", flush=True)

def cmd_status(a):
    ssh, _ = get_channel()
    r = ssh(f"if [ -f {OUT}/BENCH_RC ]; then echo DONE; "
            f"elif docker ps --format '{{{{.Names}}}}' | grep -q ^adnum_sdaa_{TAG}_card{a.card}$; then echo RUNNING; else echo GONE; fi",
            timeout=60)
    print(r.stdout.decode().strip() or "GONE")

def cmd_fetch(a):
    ssh, _ = get_channel()
    r = ssh(f"tar czf - -C {REPO_DIR} artifacts/c07_c08_card{a.card}", timeout=180)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    dest = os.path.join(os.path.dirname(__file__), "artifacts", f"c07_c08_card{a.card}")
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:gz") as tf:
        tf.extractall(dest)
    print(f"Fetched to {dest}")

def cmd_cleanup(a):
    ssh, _ = get_channel()
    cname = f"adnum_sdaa_{TAG}_card{a.card}"
    ssh(f"docker rm -f {cname} 2>/dev/null; rm -rf {WT} {OUT}", timeout=90)
    ssh(f"rmdir /tmp/sdaa_locks/card{a.card} 2>/dev/null", timeout=30)
    print("Cleaned")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--card", type=int, default=-1)
    p.add_argument("--dtype", type=str, default="fp64", choices=["fp64", "fp32"])
    for name in ("status", "fetch", "cleanup"):
        sp = sub.add_parser(name)
        sp.add_argument("card", type=int)
    a = ap.parse_args()
    {"run": cmd_run, "status": cmd_status, "fetch": cmd_fetch, "cleanup": cmd_cleanup}[a.cmd](a)

if __name__ == "__main__":
    main()
