#!/usr/bin/env python3
"""C18 SDAA probe v6: _operators (local op) timing at large N on real SDAA."""
import subprocess, sys, os, time

CRED = os.environ.get("SDAA_CRED_FILE", "")  # read from approved sdaa_fs_probe channel
HOST = "<host-user>@10.71.12.REDACTED"
IMG = "lbm_test:snap_1114"
PIN = "1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c"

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

r = ssh("for c in 0 1 2 3 4 5 6 7; do mkdir /tmp/sdaa_locks/card$c 2>/dev/null && echo $c && break; done")
card = r.stdout.decode().strip()
print("card:", card, flush=True)
if not card:
    print("NO FREE CARD"); sys.exit(1)

cname = "sdaa_c18p5"
try:
    ssh("rm -rf /tmp/adnum_sdaa_c18p && mkdir -p /tmp/adnum_sdaa_c18p/src/tensorbem")
    for path in ("src/tensorbem/shape_directional_ad.py",
                 "src/tensorbem/geometry3d.py",
                 "src/tensorbem/shape_gradient.py"):
        data = git_show(path)
        r = ssh(f"cat > /tmp/adnum_sdaa_c18p/{path}", stdin=data, timeout=60)
    init_py = (
        "from .geometry3d import TriangleMesh, icosphere\n"
        "from .shape_gradient import added_mass_value, line_rule, unit_triangle_rule\n"
        "from .shape_directional_ad import added_mass_directional\n"
    )
    r = ssh("cat > /tmp/adnum_sdaa_c18p/src/tensorbem/__init__.py",
            stdin=init_py.encode(), timeout=60)

    probe = (
        "import sys, time, json\n"
        "sys.path.insert(0, '/work/src')\n"
        "import numpy as np, torch\n"
        "import torch_sdaa\n"
        "torch_sdaa._autoload()\n"
        "from tensorbem.geometry3d import TriangleMesh, icosphere\n"
        "from tensorbem.shape_directional_ad import _operators, _rules\n"
        "dev = torch.device('sdaa:0')\n"
        "out = {}\n"
        "for level in (0, 1, 2, 3, 4, 5):\n"
        "    m = icosphere(level)\n"
        "    mesh = TriangleMesh(m.vertices*np.array([1.6,1.,.7]), m.faces)\n"
        "    rng = np.random.default_rng(42)\n"
        "    d = rng.normal(size=mesh.vertices.shape)*.1\n"
        "    v = torch.tensor(mesh.vertices, dtype=torch.float64, device=dev)\n"
        "    f = torch.tensor(mesh.faces, dtype=torch.long, device=dev)\n"
        "    dt = torch.as_tensor(d, dtype=v.dtype, device=dev)\n"
        "    rules = _rules(v, 6)\n"
        "    N = mesh.panel_count\n"
        "    row = {'panels': N}\n"
        "    try:\n"
        "        # warmup\n"
        "        _operators(v, f, rules, 16)\n"
        "        torch.sdaa.synchronize()\n"
        "        t0 = time.perf_counter()\n"
        "        S, D, n, area = _operators(v, f, rules, 16)\n"
        "        torch.sdaa.synchronize()\n"
        "        row['fwd_s'] = time.perf_counter() - t0\n"
        "        t0 = time.perf_counter()\n"
        "        (S2, D2, n2, a2), (dS, dD, dn, da) = _operators(v, f, rules, 16, dt)\n"
        "        torch.sdaa.synchronize()\n"
        "        row['dir_s'] = time.perf_counter() - t0\n"
        "        row['S_shape'] = list(S.shape)\n"
        "        print(f'N={N} fwd={row[\"fwd_s\"]:.3f}s dir={row[\"dir_s\"]:.3f}s', flush=True)\n"
        "    except Exception as e:\n"
        "        row['error'] = f'{type(e).__name__}: {str(e)[:200]}'\n"
        "        print(f'N={N} FAIL: {row[\"error\"]}', flush=True)\n"
        "        torch.sdaa.synchronize()\n"
        "    out[str(N)] = row\n"
        "json.dump(out, open('/work/timing.json', 'w'))\n"
        "print('DONE', flush=True)\n"
    )
    r = ssh("cat > /tmp/adnum_sdaa_c18p/probe4.py", stdin=probe.encode(), timeout=60)

    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v /tmp/adnum_sdaa_c18p:/work {IMG} bash -c "
            f"'source /opt/tecoai/setvars.sh >/dev/null 2>&1; python3 /work/probe4.py'",
            timeout=60)
    print("docker start rc:", r.returncode, flush=True)

    t0 = time.time()
    while time.time() - t0 < 900:
        r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}'")
        status = r.stdout.decode().strip()
        print(f"  poll {int(time.time()-t0)}s: {status}", flush=True)
        if "Exited" in status:
            break
        time.sleep(10)

    r = ssh(f"docker logs {cname} 2>&1 | tail -40")
    print("=== CONTAINER LOGS ===", flush=True)
    print(r.stdout.decode(errors="ignore"), flush=True)
    r = ssh("cat /tmp/adnum_sdaa_c18p/timing.json 2>/dev/null")
    if r.stdout:
        print("=== TIMING JSON ===", flush=True)
        print(r.stdout.decode(), flush=True)
finally:
    ssh(f"docker rm -f {cname} >/dev/null 2>&1; rm -rf /tmp/adnum_sdaa_c18p; "
        f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
    print("cleaned", flush=True)
