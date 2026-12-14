#!/usr/bin/env python3
"""C18 SDAA runner (start-only): upload source + benchmark, start detached
container on real SDAA, print container id. Poll separately with
sdaa_poll.py. Each SSH < 120s."""
import subprocess, sys, os, time, json

CRED = os.environ.get("SDAA_CRED_FILE", "")  # read from approved sdaa_fs_probe channel
HOST = "<host-user>@10.71.12.REDACTED"
IMG = "lbm_test:snap_1114"
PIN = "1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c"
WORKDIR = "/root/tp-agent/work/m32034/docs/adnum_sdaa/c18_bem_shape"

def ssh(cmd, stdin=None, timeout=120):
    r = subprocess.run(
        ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
         "-o", "StrictHostKeyChecking=no", HOST, cmd],
        input=stdin, capture_output=True, timeout=timeout+10)
    return r

def git_show(path):
    r = subprocess.run(["git", "-C", "/root/tensor-ecosystem/TensorBEM", "show",
                        f"{PIN}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None

# --- lock a free card ---
r = ssh("for c in 0 1 2 3 4 5 6 7; do mkdir /tmp/sdaa_locks/card$c 2>/dev/null && echo $c && break; done")
card = r.stdout.decode().strip()
print("card:", card, flush=True)
if not card:
    print("NO FREE CARD"); sys.exit(1)

cname = "sdaa_c18_bench"
try:
    # --- prepare host workdir ---
    ssh("rm -rf /tmp/adnum_sdaa_c18b && mkdir -p /tmp/adnum_sdaa_c18b/src/tensorbem")

    # --- upload pinned source files ---
    for path in ("src/tensorbem/shape_directional_ad.py",
                 "src/tensorbem/geometry3d.py",
                 "src/tensorbem/shape_gradient.py"):
        data = git_show(path)
        if data is None:
            print(f"  {path}: git show FAILED", flush=True)
            continue
        r = ssh(f"cat > /tmp/adnum_sdaa_c18b/{path}", stdin=data, timeout=60)
        print(f"  {path}: {len(data)}B rc={r.returncode}", flush=True)

    # --- minimal __init__.py ---
    init_py = (
        "from .geometry3d import TriangleMesh, icosphere\n"
        "from .shape_gradient import added_mass_value, line_rule, unit_triangle_rule\n"
        "from .shape_directional_ad import added_mass_directional\n"
    )
    r = ssh("cat > /tmp/adnum_sdaa_c18b/src/tensorbem/__init__.py",
            stdin=init_py.encode(), timeout=60)

    # --- upload the benchmark script ---
    bench_src = open(f"{WORKDIR}/run_c18_sdaa.py").read()
    bench_src = bench_src.replace('SRC_DIR = os.environ.get("C18_SRC", "/work/src")',
                                  'SRC_DIR = "/work/src"')
    r = ssh("cat > /tmp/adnum_sdaa_c18b/run_c18_sdaa.py", stdin=bench_src.encode(), timeout=60)
    print("bench upload rc:", r.returncode, flush=True)

    # --- write the runner (runs benchmark inside container) ---
    runner = (
        "import sys, json, time\n"
        "sys.path.insert(0, '/work')\n"
        "sys.path.insert(0, '/work/src')\n"
        "import numpy as np, torch\n"
        "import torch_sdaa\n"
        "torch_sdaa._autoload()\n"
        "import run_c18_sdaa as B\n"
        "dev = str(B.pick_device())\n"
        "print('device:', dev, flush=True)\n"
        "# FP64 acceptance line\n"
        "rows64, compat64 = B.run_benchmark(dev, torch.float64, (0,1,2,3), 'FP64')\n"
        "# FP32 comparison group\n"
        "rows32, compat32 = B.run_benchmark(dev, torch.float32, (0,1,2,3), 'FP32')\n"
        "results = {\n"
        "    'schema': 'adnum-sdaa-e2-c18/1',\n"
        "    'pinned_sha': B.PINNED_SHA,\n"
        "    'device': dev,\n"
        "    'python': __import__('platform').python_version(),\n"
        "    'torch': torch.__version__,\n"
        "    'numpy': np.__version__,\n"
        "    'machine': __import__('platform').machine(),\n"
        "    'quadrature_order': B.QUAD_ORDER,\n"
        "    'seed': B.SEED,\n"
        "    'axes': list(map(float, B.AXES)),\n"
        "    'n_runs': B.N_RUNS,\n"
        "    'n_warmup': B.N_WARMUP,\n"
        "    'block_orig': B.BLOCK_ORIG,\n"
        "    'block_opt': B.BLOCK_OPT,\n"
        "    'levels': [0,1,2,3],\n"
        "    'fp64': {'rows': rows64, 'compat': compat64},\n"
        "    'fp32': {'rows': rows32, 'compat': compat32},\n"
        "}\n"
        "json.dump(results, open('/work/results.json', 'w'), indent=2, allow_nan=False)\n"
        "# timings.csv\n"
        "import csv\n"
        "csv_rows = []\n"
        "for grp, label in ((rows64,'fp64'), (rows32,'fp32')):\n"
        "    for r in grp:\n"
        "        if r.get('status') == 'OK':\n"
        "            for i, s in enumerate(r.get('raw', [])):\n"
        "                csv_rows.append({'group': label, 'panels': r['panels'],\n"
        "                                 'backend': r['backend'], 'sample': i, 'seconds': s})\n"
        "with open('/work/timings.csv', 'w', newline='') as fh:\n"
        "    w = csv.DictWriter(fh, fieldnames=['group','panels','backend','sample','seconds'])\n"
        "    w.writeheader(); w.writerows(csv_rows)\n"
        "print('BENCH_DONE', flush=True)\n"
    )
    r = ssh("cat > /tmp/adnum_sdaa_c18b/runner.py", stdin=runner.encode(), timeout=60)
    print("runner upload rc:", r.returncode, flush=True)

    # --- start container (detached) ---
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v /tmp/adnum_sdaa_c18b:/work {IMG} bash -c "
            f"'source /opt/tecoai/setvars.sh >/dev/null 2>&1; python3 /work/runner.py'",
            timeout=60)
    print("docker start rc:", r.returncode, flush=True)
    print("docker id:", r.stdout.decode()[:80], flush=True)
    print(f"CONTAINER={cname} CARD={card}", flush=True)
finally:
    # do NOT clean up here - the poll script will do it
    print("started (poll separately)", flush=True)
