#!/usr/bin/env python3
"""C18 SDAA FD probe: check FD accuracy on real SDAA at various steps."""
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

cname = "sdaa_c18_fd"
try:
    ssh("rm -rf /tmp/adnum_sdaa_c18f && mkdir -p /tmp/adnum_sdaa_c18f/src/tensorbem")
    for path in ("src/tensorbem/shape_directional_ad.py",
                 "src/tensorbem/geometry3d.py",
                 "src/tensorbem/shape_gradient.py"):
        data = git_show(path)
        r = ssh(f"cat > /tmp/adnum_sdaa_c18f/{path}", stdin=data, timeout=60)
    init_py = (
        "from .geometry3d import TriangleMesh, icosphere\n"
        "from .shape_gradient import added_mass_value, line_rule, unit_triangle_rule\n"
        "from .shape_directional_ad import added_mass_directional\n"
    )
    r = ssh("cat > /tmp/adnum_sdaa_c18f/src/tensorbem/__init__.py",
            stdin=init_py.encode(), timeout=60)

    probe = (
        "import sys, json\n"
        "sys.path.insert(0, '/work/src')\n"
        "import numpy as np, torch\n"
        "import torch_sdaa\n"
        "torch_sdaa._autoload()\n"
        "from tensorbem.geometry3d import TriangleMesh, icosphere\n"
        "from tensorbem.shape_directional_ad import _value, _analytic, _rules\n"
        "dev = torch.device('sdaa:0')\n"
        "out = {}\n"
        "for level in (0, 1, 2, 3):\n"
        "    m = icosphere(level)\n"
        "    mesh = TriangleMesh(m.vertices*1.6, m.faces)\n"
        "    rng = np.random.default_rng(42)\n"
        "    d = rng.normal(size=mesh.vertices.shape)*.1\n"
        "    v = torch.tensor(mesh.vertices, dtype=torch.float64, device=dev)\n"
        "    f = torch.tensor(mesh.faces, dtype=torch.long, device=dev)\n"
        "    dt = torch.as_tensor(d, dtype=v.dtype, device=dev)\n"
        "    rules = _rules(v, 6)\n"
        "    N = mesh.panel_count\n"
        "    a_ref, g_ref = _analytic(v, dt, f, rules, 16, 0, 1.0)\n"
        "    torch.sdaa.synchronize()\n"
        "    row = {'panels': N, 'g_ref': float(g_ref)}\n"
        "    for h in (1e-3, 1e-4, 1e-5, 1e-6, 1e-7):\n"
        "        vp = v + h*dt\n"
        "        vm = v - h*dt\n"
        "        valp = _value(vp, f, rules, 16, 0, 1.0)\n"
        "        valm = _value(vm, f, rules, 16, 0, 1.0)\n"
        "        torch.sdaa.synchronize()\n"
        "        g_fd = float((valp - valm) / (2*h))\n"
        "        err = abs(g_fd - float(g_ref)) / abs(float(g_ref))\n"
        "        row[f'h={h}'] = {'g_fd': g_fd, 'err': err}\n"
        "        print(f'N={N} h={h} g_fd={g_fd:.10e} err={err:.3e}', flush=True)\n"
        "    out[str(N)] = row\n"
        "json.dump(out, open('/work/fd.json', 'w'))\n"
        "print('DONE', flush=True)\n"
    )
    r = ssh("cat > /tmp/adnum_sdaa_c18f/probe.py", stdin=probe.encode(), timeout=60)

    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v /tmp/adnum_sdaa_c18f:/work {IMG} bash -c "
            f"'source /opt/tecoai/setvars.sh >/dev/null 2>&1; python3 /work/probe.py'",
            timeout=60)
    print("docker start rc:", r.returncode, flush=True)

    t0 = time.time()
    while time.time() - t0 < 600:
        r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}'")
        status = r.stdout.decode().strip()
        if "Exited" in status:
            break
        time.sleep(10)

    r = ssh(f"docker logs {cname} 2>&1 | tail -40")
    print("=== LOGS ===", flush=True)
    print(r.stdout.decode(errors="ignore"), flush=True)
    r = ssh("cat /tmp/adnum_sdaa_c18f/fd.json 2>/dev/null")
    if r.stdout:
        print("=== FD JSON ===", flush=True)
        print(r.stdout.decode(), flush=True)
finally:
    ssh(f"docker rm -f {cname} >/dev/null 2>&1; "
        f"find /tmp/adnum_sdaa_c18f -type f -delete 2>/dev/null; "
        f"find /tmp/adnum_sdaa_c18f -type d -empty -delete 2>/dev/null; "
        f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
    print("cleaned", flush=True)
