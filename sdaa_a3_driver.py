#!/usr/bin/env python3
"""SDAA A3 Driver for C04 (J2 Plasticity), C05 (Buckling), C06 (Phase-field).

This driver launches SDAA benchmarks on the 99 host via the sdaa_fs_probe.py channel.
It supports FP64 and FP32 modes, multiple scales, and collects timing/accuracy results.

Usage:
  python3 sdaa_a3_driver.py run [--case C04|C05|C06] [--dtype fp64|fp32] [--shard N/M]
  python3 sdaa_a3_driver.py status
  python3 sdaa_a3_driver.py fetch
"""
import sys
import os
import json
import time
import subprocess
import statistics
import argparse
import hashlib
from pathlib import Path

# Configuration
HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
IMG = "lbm_test:snap_1114"
BASE_DIR = Path("/tmp/adnum_sdaa_m32108")
LOCK_DIR = Path("/tmp/sdaa_locks")
WORK_DIR = BASE_DIR / "work"
OUT_DIR = BASE_DIR / "out"
RESULTS_DIR = Path("docs/adnum_sdaa/a3_results")
LOG_FILE = Path("runs/sdaa_run.log")

# TensorFEM source SHA (fixed)
TENSORFEM_SHA = "deaea30b219f441e9e57135aa9b85a9b0612db1e"
TENSORFEM_SRC = "/root/tensor-ecosystem/TensorFEM"

# Benchmark configurations
CASES = {
    "C04": {
        "name": "J2 Plasticity Return Mapping",
        "script": "c04_j2_plasticity.py",
        "scales": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "modes": ["analytic", "ad_batch", "fd"],
    },
    "C05": {
        "name": "Plate/Shel Buckling",
        "script": "c05_buckling.py",
        "scales": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "modes": ["analytic", "ad_batch"],
    },
    "C06": {
        "name": "Phase-field Fracture",
        "script": "c06_phase_field.py",
        "scales": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "modes": ["analytic", "ad_batch"],
    },
}

def log(msg):
    """Log message to both stdout and log file."""
    print(msg, flush=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(msg + "\n")

def ssh(args, timeout=60):
    """Execute SSH command on the 99 host."""
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, capture_output=True, timeout=timeout + 10)

def ssh_with_input(args, input_data, timeout=60):
    """Execute SSH command on the 99 host with input data."""
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, input=input_data, capture_output=True, timeout=timeout + 10)

def acquire_card():
    """Acquire an available SDAA card (0-31)."""
    for card in range(32):
        lock_path = LOCK_DIR / f"card{card}"
        if not lock_path.exists():
            try:
                lock_path.mkdir(parents=True)
                return card
            except Exception:
                continue
    return None

def release_card(card):
    """Release the SDAA card lock."""
    lock_path = LOCK_DIR / f"card{card}"
    if lock_path.exists():
        try:
            lock_path.rmdir()
        except Exception:
            pass

def get_tensorfem_archive():
    """Get TensorFEM source archive."""
    archive_path = BASE_DIR / "tensorfem_src.tar.gz"
    if not archive_path.exists():
        log(f"Creating TensorFEM source archive...")
        cmd = ["tar", "czf", str(archive_path), "-C", os.path.dirname(TENSORFEM_SRC), os.path.basename(TENSORFEM_SRC)]
        r = subprocess.run(cmd, capture_output=True, timeout=300)
        if r.returncode != 0:
            log(f"Failed to create TensorFEM archive: {r.stderr.decode()}")
            return None
        log(f"Archive created: {archive_path} ({os.path.getsize(archive_path)} bytes)")
    return archive_path

def upload_tensorfem_to_host(archive_path, wt):
    """Upload TensorFEM source to the 99 host."""
    remote_archive = f"{wt}/tensorfem_src.tar.gz"
    log(f"Uploading TensorFEM source to {HOST}:{remote_archive}...")
    cmd = ["sshpass", "-f", CRED, "scp", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           str(archive_path), f"{HOST}:{remote_archive}"]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if r.returncode != 0:
        log(f"Failed to upload TensorFEM source: {r.stderr.decode()}")
        return False
    
    # Extract on remote host
    r = ssh(f"cd {wt} && tar xzf tensorfem_src.tar.gz && mv TensorFEM src")
    if r.returncode != 0:
        log(f"Failed to extract TensorFEM on remote host: {r.stderr.decode()}")
        return False
    
    # Clean up archive on remote host
    ssh(f"rm -f {remote_archive}")
    return True

def create_driver_script(case, dtype, scale, mode):
    """Create the benchmark driver script for the SDAA container."""
    
    if case == "C04":
        script = f'''
import sys
import os
import json
import time
import torch
import statistics
from pathlib import Path

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.j2_plane_stress import (J2PlaneStressMaterial, MembraneState,
    plane_stress_return, MembraneProblem, solve_step)

D = torch.float64
MAT = J2PlaneStressMaterial(210000., .3, 250., 2000.)
MODES = ('analytic', 'ad')

def relative(a, b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b).clamp_min(1e-30))

def timed(fn, repeats=7):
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

def patch(n, mode, steps=8):
    nodes = torch.tensor([(i/n, j/n) for j in range(n+1) for i in range(n+1)], dtype=D)
    elements = torch.tensor([(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(n) for i in range(n)])
    left = torch.nonzero(nodes[:,0]==0).flatten()
    right = torch.nonzero(nodes[:,0]==1).flatten()
    fixed = torch.cat((2*left, torch.tensor([1])))
    prescribed = torch.cat((fixed, 2*right))
    problem = MembraneProblem(nodes, elements, 1., MAT, fixed)
    state = MembraneState.virgin(problem.n_gauss)
    u = torch.zeros(problem.n_dofs, dtype=D)
    peak = .012
    hist = []
    alpha_peak = (MAT.young*peak - MAT.yield_stress)/(MAT.young + MAT.hardening)
    peak_stress = MAT.yield_stress + MAT.hardening*alpha_peak
    path = torch.linspace(peak/steps, peak, steps, dtype=D).tolist() + [peak-peak_stress/(4*MAT.young), peak-peak_stress/(2*MAT.young)]
    
    for x in path:
        vals = torch.cat((torch.zeros(len(fixed), dtype=D), torch.full((len(right),), x, dtype=D)))
        before = state.alpha.clone()
        u, r, ok = solve_step(problem, state, u, prescribed=prescribed, values=vals, derivative_backend=mode)
        if not ok:
            raise RuntimeError(f'nonconverged n={{n}} mode={{mode}} strain={{x}}')
        assert torch.equal(before, state.alpha)
        state = r.state
        if x >= peak or len(hist) < steps:
            alpha = max(0., (MAT.young*x - MAT.yield_stress)/(MAT.young + MAT.hardening))
            stress = MAT.yield_stress + MAT.hardening*alpha if alpha else MAT.young*x
        else:
            alpha = alpha_peak
            stress = peak_stress + MAT.young*(x-peak)
        lat = -MAT.poisson*stress/MAT.young - .5*alpha
        expected = torch.stack((x*nodes[:,0], lat*nodes[:,1]), dim=1).reshape(-1)
        row = dict(strain=x, stress=float(r.stress[...,0].mean()), stress_ref=stress,
                   stress_rel_error=float((r.stress[...,0]-stress).abs().max()/abs(stress)),
                   displacement_rel_error=relative(u, expected), alpha=float(state.alpha.mean()),
                   alpha_ref=alpha, plastic_work_increment=float((r.dWp*problem.kinematics.weight).sum()),
                   residual=r.residual_norm, reaction=float(r.fint[2*right].sum()))
        assert row['stress_rel_error'] < 1e-8 and row['displacement_rel_error'] < 1e-8
        assert abs(row['alpha'] - alpha) < 1e-10 and row['plastic_work_increment'] >= -1e-12
        assert abs(row['reaction'] - stress)/abs(stress) < 1e-8
        hist.append(row)
    return hist

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='/out/result.json')
    p.add_argument('--patch-size', type=int, nargs='+', default=[{scale}])
    p.add_argument('--skip-material', action='store_true')
    args = p.parse_args()
    
    data = dict(schema='adnum-c04/1-sdaa', scope='SDAA isolated replay',
                python=sys.version, torch=torch.__version__, machine='sdaa',
                threads=4, dtype='{dtype}', material=[], patch=[])
    
    # Material benchmarks
    for n in (() if args.skip_material else (32, 256, 2048)):
        for scale_val in (.0001, .008):
            e = scale_val*torch.randn(n, 3, dtype=D, generator=torch.Generator().manual_seed(42))
            s = MembraneState.virgin(n)
            ref = plane_stress_return(MAT, e, s)
            for mode_val in MODES:
                got, t = timed(lambda: plane_stress_return(MAT, e, s, derivative_backend=mode_val))
                err = relative(got[3], ref[3])
                assert err < 1e-10
                assert got[4]['sigma_zz_max_abs'] < 1e-9*MAT.yield_stress
                row = dict(points=n, scale=scale_val, mode=mode_val, seconds=t, tangent_rel_error=err,
                           stress_rel_error=relative(got[0], ref[0]), iterations=got[4]['newton_iterations'],
                           sigma_zz_max_abs=got[4]['sigma_zz_max_abs'])
                data['material'].append(row)
                print('material', n, scale_val, mode_val, statistics.median(t)*1e3, flush=True)
    
    # Patch benchmarks
    for n in args.patch_size:
        for mode_val in MODES:
            hist, t = timed(lambda: patch(n, mode_val))
            data['patch'].append(dict(elements=n*n, mode=mode_val, seconds=t, history=hist))
            print('patch', n*n, mode_val, statistics.median(t)*1e3, flush=True)
    
    Path(args.output).write_text(json.dumps(data, indent=2, allow_nan=False) + '\\n')

if __name__ == '__main__':
    main()
'''
    elif case == "C05":
        script = f'''
import sys
import os
import json
import time
import math
import torch
import statistics
from pathlib import Path

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.shallow_shell_postbuckling import ShallowShellStrip

MODES = ('analytic', 'fd', 'ad')

def relative(a, b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b).clamp_min(1e-30))

def timed(fn, repeats=7):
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

def path(model, backend):
    crit, mode = model.continuous_critical()
    q = torch.zeros(len(model.free), dtype=torch.float64)
    rows = []
    for factor in (0., .5, .9, 1.2, 1.4, 1.6, 1.8, 2.):
        shortening = factor*crit*model.length/model.A
        amplitude = 2*math.sqrt(max(0.,shortening/model.length-crit/model.A))*model.length/(mode*math.pi)
        exact = model.sine(mode, amplitude)
        if factor == 1.2:
            q = model.sine(mode, 1.25*amplitude)
        q, info = model.solve(shortening, q, backend=backend)
        exact_reaction = min(factor, 1.)*crit
        field_error = relative(model.displacement(q), model.displacement(exact))
        reaction_error = abs(info['reaction']-exact_reaction)/max(crit,1e-30)
        assert field_error < .01 and reaction_error < .001 and info['residual'] <= 1e-10
        assert info['minimum_eigenvalue'] > 0
        rows.append(dict(factor=factor,shortening=shortening,field_error=field_error,
                         reaction_error=reaction_error,reference_reaction=exact_reaction,
                         peak_deflection=float(model.displacement(q).abs().max()),
                         reference_amplitude=amplitude,**info))
    return dict(rows=rows, iterations=sum(r['iterations'] for r in rows), state=q.tolist())

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='/out/result.json')
    p.add_argument('--curvature', type=float, nargs='+', default=[0., .1])
    p.add_argument('--elements', type=int, nargs='+', default=[{scale}])
    args = p.parse_args()
    
    data = dict(schema='adnum-c05/1-sdaa', scope='SDAA isolated replay',
                python=sys.version, torch=torch.__version__, machine='sdaa',
                threads=4, dtype='{dtype}', critical=[], local=[], paths=[])
    
    for curvature in args.curvature:
        for n in args.elements:
            model = ShallowShellStrip(n, curvature=curvature)
            truth, mode = model.continuous_critical()
            for backend in MODES:
                got = model.critical(backend=backend)
                assert abs(got/truth-1) < .001
                data['critical'].append(dict(curvature=curvature,elements=n,backend=backend,
                                             critical=got,reference=truth,mode=mode,error=abs(got/truth-1)))
            q = model.sine(mode,.01)+.001*torch.randn(len(model.free),dtype=torch.float64,
                                                       generator=torch.Generator().manual_seed(42))
            shortening = 1.5*truth*model.length/model.A
            base = model.response(q,shortening)
            for backend in MODES:
                model.response(q,shortening,backend=backend)
                times=[]
                for _ in range(7):
                    start=time.perf_counter_ns()
                    e,f,K=model.response(q,shortening,backend=backend)
                    times.append(time.perf_counter_ns()-start)
                err=relative(K,base[2]); ferr=relative(f,base[1])
                assert err<1e-6 and ferr<1e-10
                data['local'].append(dict(curvature=curvature,elements=n,backend=backend,
                                         ns=times,tangent_error=err,force_error=ferr))
            for backend in MODES:
                path(model,backend)
                samples=[]
                for _ in range(5):
                    start=time.perf_counter_ns()
                    try:
                        row=path(model,backend)
                        row['status']='PASS'
                    except (RuntimeError,AssertionError) as exc:
                        row=dict(status='FAIL',reason=str(exc))
                    row['ns']=time.perf_counter_ns()-start
                    samples.append(row)
                data['paths'].append(dict(curvature=curvature,elements=n,backend=backend,samples=samples))
                print(curvature,n,backend,statistics.median([r['ns'] for r in samples])/1e6,
                      [r['status'] for r in samples],flush=True)
    
    Path(args.output).write_text(json.dumps(data, indent=2, allow_nan=False) + '\\n')

if __name__ == '__main__':
    main()
'''
    elif case == "C06":
        script = f'''
import sys
import os
import json
import time
import numpy as np
import torch
import statistics
from pathlib import Path

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.phase_field_fracture import PhaseFieldProblem, PhaseFieldSolver, assemble, structured_quad_mesh

def relative(a, b):
    return float(np.linalg.norm(a-b)/max(np.linalg.norm(b), 1e-30))

def timed(fn, repeats):
    fn()
    rows=[]
    for _ in range(repeats):
        t=time.perf_counter()
        result=fn()
        if hasattr(torch, 'sdaa'):
            torch.sdaa.synchronize()
        rows.append(time.perf_counter()-t)
    return result,rows

def mixed_state(n, void=False):
    nodes, conn = structured_quad_mesh(0, 1, 0, 1, n, n)
    p = PhaseFieldProblem(nodes, conn, 1000., .3, .001, .1,
                          void_elements=np.arange(0, len(conn), 7) if void else None)
    rng = np.random.default_rng(42)
    u = .002*rng.standard_normal(2*p.n_nodes)/n
    d = .2+.05*rng.standard_normal(p.n_nodes)
    h = p.split(p.strain(u))[0].numpy()*np.array([.5, 1.5, .5, 1.5])
    return p, u, d, h

def trajectory(n, mode, *, predictor=True, check=True):
    nodes, conn = structured_quad_mesh(0, 1, 0, 1, n, n)
    p = PhaseFieldProblem(nodes, conn, 1000., .3, .001, .1)
    edge = np.flatnonzero(((nodes == 0) | (nodes == 1)).any(1))
    fixed = {2*i+j: 0. for i in edge for j in (0,1)}
    solver = PhaseFieldSolver(p, fixed=fixed, derivative_backend=mode)
    peak = 0.
    previous_amplitude = 0.
    history = []
    for amplitude in (.0004, .0008, .0012, .0016, .001, .0005, .0018):
        for i in edge:
            for j in (0,1):
                solver.fixed_values[2*i+j] = amplitude*nodes[i,j]
        if predictor:
            solver.u += ((amplitude-previous_amplitude)*nodes).ravel()
        solver._apply_fixed()
        previous = solver.d.copy()
        rec = solver.newton_step(max_iter=30,tol=1e-9)
        if not rec.converged:
            raise RuntimeError(f'nonconverged at {{amplitude}}: {{rec.residual_norms}}')
        residual, _, _ = assemble(p,solver.u,solver.d,solver.history,derivative_backend=mode)
        peak = max(peak,amplitude)
        bulk = p.E/(3*(1-2*p.nu)); shear = p.E/(2*(1+p.nu))
        H = (2*bulk+2*shear/3)*peak**2
        damage = 2*H/(p.Gc/p.l+2*H)
        stress = ((1-damage)**2+p.k_res)*(2*bulk+2*shear/3)*amplitude
        right = np.flatnonzero(nodes[:,0]==1)
        reaction = float(residual[2*right].sum())
        row = dict(amplitude=amplitude,damage=float(solver.d.mean()),damage_ref=damage,
                   damage_error=float(np.max(np.abs(solver.d-damage))),
                   displacement_error=relative(solver.u,(amplitude*nodes).ravel()),
                   reaction=reaction,reaction_ref=stress,
                   reaction_relative_error=abs(reaction-stress)/abs(stress),
                   damage_drop=float(max(0.,np.max(previous-solver.d))),
                   residual=float(np.linalg.norm(residual[~solver.fixed])),
                   iterations=rec.iterations,newton_history=rec.residual_norms)
        if check:
            assert row['damage_error']<1e-8 and row['displacement_error']<1e-8, row
            assert row['reaction_relative_error']<1e-8 and row['damage_drop']<1e-10, row
            assert row['residual']<1e-8, row
        history.append(row)
        solver.update_history()
    return history

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='/out/result.json')
    p.add_argument('--mesh', type=int, nargs='+', default=[{scale}])
    p.add_argument('--skip-local', action='store_true')
    p.add_argument('--cold', action='store_true')
    args = p.parse_args()
    
    data = dict(schema='adnum-c06/1-sdaa', scope='SDAA isolated replay',
                python=sys.version, torch=torch.__version__, machine='sdaa',
                threads=4, dtype='{dtype}', predictor=not args.cold, assembly=[], paths=[])
    
    if not args.skip_local:
        for n in (8, 16, 32):
            prob, u, d, h = mixed_state(n, void=True)
            r0, k0, _ = assemble(prob, u, d, h)
            nu = 2*prob.n_nodes
            for mode_val in ('analytic', 'fd', 'ad'):
                (r, k, _), samples = timed(lambda: assemble(prob, u, d, h, derivative_backend=mode_val), 7)
                block = []
                for rr in (slice(None, nu), slice(nu, None)):
                    for cc in (slice(None, nu), slice(nu, None)):
                        a0 = k0[rr, cc]; a1 = k[rr, cc]
                        block.append(float(np.linalg.norm((a0-a1).data)/max(np.linalg.norm(a0.data), 1e-30)))
                status = 'PASS' if max(block) < 1e-5 else 'FAIL'
                data['assembly'].append(dict(elements=prob.n_elem, mode=mode_val, status=status,
                                            seconds=samples, block_errors=block,
                                            residual_difference=relative(r, r0),
                                            csr_bytes=k.data.nbytes+k.indices.nbytes+k.indptr.nbytes))
                print('assembly', prob.n_elem, mode_val, 1000*statistics.median(samples), max(block), flush=True)
    
    for n in args.mesh:
        for mode_val in ('analytic', 'fd', 'ad'):
            rows = []
            for i in range(6):
                t = time.perf_counter()
                try:
                    hist = trajectory(n, mode_val, predictor=not args.cold)
                    r = dict(status='PASS', seconds=time.perf_counter()-t, history=hist)
                except (RuntimeError, AssertionError) as exc:
                    r = dict(status='FAIL', seconds=time.perf_counter()-t, reason=str(exc))
                if i: rows.append(r)
            data['paths'].append(dict(elements=n*n, mode=mode_val, samples=rows))
            print('path', n*n, mode_val, 1000*statistics.median(x['seconds'] for x in rows),
                  [x['status'] for x in rows], flush=True)
    
    Path(args.output).write_text(json.dumps(data, indent=2, allow_nan=False) + '\\n')

if __name__ == '__main__':
    main()
'''
    else:
        raise ValueError(f"Unknown case: {case}")
    
    return script


def run_benchmark(case, dtype, scale, mode, card):
    """Run a single benchmark on the SDAA card."""
    tag = f"{case}_{dtype}_{scale}_{mode}"
    wt = WORK_DIR / tag
    out = OUT_DIR / tag
    
    # Create directories on remote host
    r = ssh(f"mkdir -p {wt} {out}")
    if r.returncode != 0:
        log(f"Failed to create directories: {r.stderr.decode()}")
        return None

    # Create driver script
    driver_script = create_driver_script(case, dtype, scale, mode)
    r = ssh_with_input(f"cat > {wt}/driver.py", driver_script.encode())
    if r.returncode != 0:
        log(f"Failed to write driver script: {r.stderr.decode()}")
        return None

    # Get TensorFEM archive
    archive = get_tensorfem_archive()
    if archive is None:
        return None

    # Upload TensorFEM to host
    if not upload_tensorfem_to_host(archive, wt):
        return None

    # Run container
    env = f"-e CASE={case} -e DTYPE={dtype} -e SCALE={scale} -e MODE={mode}"
    cname = f"sdaa_{tag}"
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v {wt}:/work -v {out}:/out {env} {IMG} bash -c 'source /opt/tecoai/setvars.sh 2>/dev/null; python3 /work/driver.py'")
    if r.returncode != 0:
        log(f"Failed to start container: {r.stderr.decode()}")
        return None

    # Poll for completion
    t0 = time.time()
    while True:
        r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}'")
        status = r.stdout.decode().strip()
        if "Exited" in status:
            break
        if time.time() - t0 > 1200:  # 20 min timeout
            log(f"[{tag}] TIMEOUT, killing")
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
    result_file = RESULTS_DIR / f"{tag}_result.json"
    result_file.parent.mkdir(parents=True, exist_ok=True)
    with open(result_file, "w") as f:
        json.dump(result or {"status": "FAILED"}, f, indent=2)
    
    log_file = RESULTS_DIR / f"{tag}_log.txt"
    with open(log_file, "w") as f:
        f.write(rlog.stdout.decode(errors="ignore"))

    log(f"[{tag}] DONE result={'OK' if result else 'MISSING'}")
    return result

def main():
    parser = argparse.ArgumentParser(description="SDAA A3 Driver")
    parser.add_argument("action", choices=["run", "status", "fetch"])
    parser.add_argument("--case", choices=["C04", "C05", "C06"])
    parser.add_argument("--dtype", choices=["fp64", "fp32"], default="fp64")
    parser.add_argument("--shard", type=str, default=None)
    args = parser.parse_args()

    # Clear log file
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "w") as f:
        f.write("")

    if args.action == "run":
        # Acquire card
        card = acquire_card()
        if card is None:
            log("No SDAA card available")
            sys.exit(1)
        
        try:
            # Determine cases to run
            cases = [args.case] if args.case else list(CASES.keys())
            
            for case_name in cases:
                case_config = CASES[case_name]
                scales = case_config["scales"]
                modes = case_config["modes"]
                
                # Apply shard filter if specified
                if args.shard:
                    shard_idx, shard_total = map(int, args.shard.split("/"))
                    all_tasks = [(c, d, s, m) for c in cases for d in [args.dtype] for s in scales for m in modes]
                    tasks = [t for i, t in enumerate(all_tasks) if i % shard_total == shard_idx]
                else:
                    tasks = [(case_name, args.dtype, s, m) for s in scales for m in modes]
                
                for task in tasks:
                    case, dtype, scale, mode = task
                    log(f"Running {case} {dtype} scale={scale} mode={mode} on card {card}")
                    result = run_benchmark(case, dtype, scale, mode, card)
                    if result is None:
                        log(f"Failed to run {case} {dtype} scale={scale} mode={mode}")
        finally:
            release_card(card)
    
    elif args.action == "status":
        # Check status of running jobs
        log("SDAA jobs status:")
        r = ssh(f"docker ps --filter 'name=sdaa_' --format '{{{{.Names}}}} {{{{.Status}}}}'")
        log(r.stdout.decode())
    
    elif args.action == "fetch":
        # Fetch results
        log("Fetching results...")
        if RESULTS_DIR.exists():
            for f in RESULTS_DIR.glob("*_result.json"):
                log(f"  {f.name}")
        else:
            log("  No results found")

if __name__ == "__main__":
    main()
