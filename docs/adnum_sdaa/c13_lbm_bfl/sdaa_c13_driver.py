#!/usr/bin/env python3
"""ADNUM C13 real-SDAA driver.

Evaluates the TensorLBM BFL surface-boundary operator (PR #3439, 1649ae2ec096) and
fixed-topology D2Q9 trajectory sensitivity on a real SDAA device.

Phases (each a separate <20 min docker command):
  info   device info + AD-mechanism smoke test (jvp / autograd / vmap on SDAA)
  local  Part (a): local BFL operator batch differentiation, N cut-links
  traj   Part (b): fixed-topology trajectory sensitivity, grid x Nt
  opt    Part (3): A5 optimization before/after (checkpointing + precomputed idx)

Machine-generated only. Writes /out/results.json and /out/timings.csv.
"""
import json, math, os, sys, time, traceback
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import torch_jvp_shim  # torch 2.7.1 jvp-defect workaround (no-op if torch healthy)
except Exception:  # noqa: BLE001
    pass
try:
    import torch_sdaa  # noqa: F401  registers the SDAA privateuse1 backend -> torch.sdaa
except Exception:  # noqa: BLE001
    pass
from bfl_sdaa import BFL, BFOptimized, stream, collision, rollout  # noqa: E402

OUT = os.environ.get('C13_OUT', '/out')
os.makedirs(OUT, exist_ok=True)
RESULTS = {'schema': 'adnum-c13-sdaa/1', 'phases': {}}
TIMINGS = []


def _emit():
    with open(os.path.join(OUT, 'results.json'), 'w') as f:
        json.dump(RESULTS, f, indent=1, default=float)
    with open(os.path.join(OUT, 'timings.csv'), 'w') as f:
        f.write('phase,part,config,arm,dtype,metric,unit,value\n')
        for r in TIMINGS:
            f.write(','.join(str(x) for x in r) + '\n')


def stat(samples):
    a = np.asarray(samples, dtype=float)
    return dict(n=int(a.size), median=float(np.median(a)), mean=float(a.mean()),
                std=float(a.std(ddof=0)), p10=float(np.percentile(a, 10)),
                p50=float(np.percentile(a, 50)), p90=float(np.percentile(a, 90)),
                raw=[float(x) for x in a])


# ---------------- device ----------------
DEV = None


def pick_device():
    global DEV
    for cand in ('sdaa',):
        try:
            mod = getattr(torch, cand, None)
            if mod is None:
                continue
            if not bool(mod.is_available()):
                continue
            t = torch.tensor([1.0, 2.0], device=cand)
            r = float((t * t).sum())
            mod.synchronize()
            if r == 5.0:
                DEV = cand
                return
        except Exception as e:  # noqa: BLE001
            RESULTS['phases'].setdefault('device_probe', {})[cand] = repr(e)
    raise SystemExit('NO_SDAA_DEVICE')


def sync():
    getattr(torch, DEV).synchronize()


def mem_reset():
    getattr(torch, DEV).reset_peak_memory_stats()


def mem_peak_mb():
    try:
        return float(getattr(torch, DEV).max_memory_allocated()) / 1e6
    except Exception:
        return None


def timeit(fn, warmup=3, reps=10):
    for _ in range(warmup):
        fn()
    sync()
    samples = []
    out = None
    for _ in range(reps):
        sync()
        t0 = time.perf_counter()
        out = fn()
        sync()
        samples.append((time.perf_counter() - t0) * 1e3)
    return samples, out


def rel(a, b):
    return float((a - b).norm() / b.norm().clamp_min(1e-30))


def rec(phase, part, config, arm, dtype, metric, value, unit=''):
    TIMINGS.append([phase, part, config, arm, dtype, metric, unit, value])


# ---------------- geometry ----------------
def wall_geometry(nlinks, dtype, dev):
    """Straight vertical wall, offset SDF -> exactly nlinks cut links, uniform q=0.7."""
    ny = nlinks // 2
    nx = 8
    c = 4
    x = torch.arange(nx, dtype=dtype, device=dev)
    s = ((c - 0.3) - x)[None, :].expand(ny, nx).contiguous()
    solid = s < 0
    return s, solid


def circle_geometry(n, dtype, dev):
    y, x = torch.meshgrid(torch.arange(n, dtype=dtype, device=dev),
                          torch.arange(n, dtype=dtype, device=dev), indexing='ij')
    s = ((x - n * .5 - .173) ** 2 + (y - n * .5 + .231) ** 2).sqrt() - (n * .22 + .117)
    solid = s < 0
    return s, solid


def local_fields(op, dtype, dev, seed=42):
    g = torch.Generator(device='cpu').manual_seed(seed)
    a = torch.randn(9, *op.shape, dtype=dtype, device='cpu', generator=g).to(dev)
    b = torch.randn(9, *op.shape, dtype=dtype, device='cpu', generator=g).to(dev)
    b = b + 1.0  # keep positive-ish
    s = torch.full(op.shape, 1.0, dtype=dtype, device=dev)
    s[op.solid] = -1.0
    # rebuild a consistent SDF matching the mask (wall/circle)
    w = torch.randn(*op.shape, 2, dtype=dtype, device='cpu', generator=g).to(dev) * 0.01
    d = tuple(torch.randn(x.shape, dtype=dtype, device='cpu', generator=g).to(dev) * 0.01
              for x in (a, b, s, w))
    return a, b, s, w, d


def link_val(op, a, b, s, w):
    sf, ss, raw, bad, q, alpha, fi, fd, fs, wall = op._terms(a, b, s, w)
    return (-1 + alpha * (.5 + q)) * fi + (1 - .5 * alpha) * fd + (1 - alpha * q) * fs - alpha * wall


# ---------------- Part (a): local operator ----------------
def phase_local():
    dev = DEV
    data = {'links': []}
    for nlinks in (32, 256, 1024, 4096, 16384, 65536):
        for dtype, dtag in ((torch.float64, 'fp64'), (torch.float32, 'fp32')):
            row = {'nlinks': nlinks, 'dtype': dtag, 'arms': {}}
            try:
                s, solid = wall_geometry(nlinks, dtype, dev)
                op = BFL(solid)
                opo = BFOptimized(solid)
                a, b, s2, w, d = local_fields(op, dtype, dev)
                # use the geometry SDF (consistent with mask)
                s = s2 if False else s
                args = (a, b, s, w)
                ref = link_val(op, *args)
                dref = op.action(*args, *d, backend='analytic').flatten()[op.target]

                def a0():
                    return link_val(op, *args)

                def a1o():
                    return op.action(*args, *d, backend='analytic').flatten()[op.target]

                def a1p():
                    return opo.action(*args, *d, backend='analytic').flatten()[opo.target]

                def a2():
                    return op.action(*args, *d, backend='fd', fd_step=1e-6).flatten()[op.target]

                def a3():
                    return op.action(*args, *d, backend='ad').flatten()[op.target]

                def a5():
                    return opo.action(*args, *d, backend='ad').flatten()[opo.target]

                arms = {'A0': a0, 'A1-orig': a1o, 'A1-opt': a1p, 'A2': a2, 'A3': a3, 'A5': a5}
                # A4: vmap structured per-link graph
                def single(sf, ss, fi, fd, fs, wall, behind):
                    q = sf / (sf - ss)
                    bad = (q < .5) & ~(behind > 0.5)
                    q = torch.where(bad, .5, q).clamp(.05, .95)
                    alpha = torch.where(q <= .5, torch.full_like(q, 2.0), 1.0 / q.clamp_min(.5))
                    return (-1 + alpha * (.5 + q)) * fi + (1 - .5 * alpha) * fd + (1 - alpha * q) * fs - alpha * wall
                try:
                    sf, ss, raw, bad, q, alpha, fi, fd, fs, wall = op._terms(*args)
                    behind = op.behind.to(dtype)
                    Wt = torch.tensor([4/9,1/9,1/9,1/9,1/9,1/36,1/36,1/36,1/36], device=dev)
                    Ct = torch.tensor([[0,0],[1,0],[0,1],[-1,0],[0,-1],[1,1],[-1,1],[-1,-1],[1,-1]], device=dev)
                    idx_i = op.i * op.size + op.x
                    idx_d = op.d * op.size + op.x
                    dwall = (3 * Wt[op.i] * (d[3].reshape(-1, 2)[op.x] * Ct[op.i]).sum(-1))
                    batch = (sf, ss, fi, fd, fs, wall, behind)
                    dirs = (d[2].flatten()[op.x], d[2].flatten()[op.y],
                            d[1].flatten()[idx_i], d[1].flatten()[idx_d],
                            d[0].flatten()[idx_i], dwall, torch.zeros_like(behind))
                    vm = torch.vmap(single)
                    a4 = lambda: torch.func.jvp(vm, batch, dirs)[1]
                    arms['A4'] = a4
                except Exception as e:  # noqa: BLE001
                    row['A4_error'] = repr(e)

                for name, fn in arms.items():
                    try:
                        mem_reset()
                        samples, out = timeit(fn, warmup=3, reps=10)
                        peak = mem_peak_mb()
                        err = rel(out, dref) if name != 'A0' else None
                        row['arms'][name] = dict(stat=stat(samples), peak_mem_mb=peak,
                                                 err_vs_analytic=err)
                        rec('local', 'a', f'N{nlinks}', name, dtag, 'ms_median', stat(samples)['median'])
                        rec('local', 'a', f'N{nlinks}', name, dtag, 'peak_mem_mb', peak)
                    except Exception as e:  # noqa: BLE001
                        row['arms'][name] = dict(status='BLOCKED', error=repr(e))
                        rec('local', 'a', f'N{nlinks}', name, dtag, 'status', 'BLOCKED')
                data['links'].append(row)
                _emit()
                print(f'local N={nlinks} {dtag} done', flush=True)
            except Exception as e:  # noqa: BLE001
                data['links'].append({'nlinks': nlinks, 'dtype': dtag, 'status': 'BLOCKED',
                                      'error': repr(e), 'tb': traceback.format_exc()[-1500:]})
                _emit()
                print(f'local N={nlinks} {dtag} BLOCKED {e!r}', flush=True)
    RESULTS['phases']['local'] = data
    _emit()


# ---------------- Part (b): trajectory ----------------
def _traj_setup(n, Nt, dtype, dev, seed=7):
    from tensorlbm.d2q9 import equilibrium, macroscopic
    s, solid = circle_geometry(n, dtype, dev)
    op = BFL(solid)
    opo = BFOptimized(solid)
    g = torch.Generator(device='cpu').manual_seed(seed)
    u = torch.where(op.solid, 0., .025).to(dev)
    f0 = equilibrium(torch.ones_like(s), u, torch.zeros_like(s))
    f0 = f0 + 0.001 * torch.randn(f0.shape, dtype=dtype, device='cpu', generator=g).to(dev)
    w = 0.001 * torch.randn(*s.shape, 2, dtype=dtype, device='cpu', generator=g).to(dev)
    c = torch.randn(9, *s.shape, dtype=dtype, device='cpu', generator=g).to(dev)
    df0 = torch.randn(f0.shape, dtype=dtype, device='cpu', generator=g).to(dev) * 0.01
    dw = torch.randn(w.shape, dtype=dtype, device='cpu', generator=g).to(dev) * 0.01
    return op, opo, f0, s, w, c, df0, dw


def _fwd(q, op, s, w, Nt, tau=.8):
    for _ in range(Nt):
        post = collision(q, op.solid, tau)
        q = op._value(stream(post), post, s, w)
    return q


def phase_traj():
    dev = DEV
    data = {'traj': []}
    for n in (32, 64, 128):
        for Nt in (10, 40, 100):
            for dtype, dtag in ((torch.float64, 'fp64'), (torch.float32, 'fp32')):
                cfg = f'n{n}_Nt{Nt}'
                row = {'n': n, 'Nt': Nt, 'dtype': dtag, 'arms': {}}
                try:
                    op, opo, f0, s, w, c, df0, dw = _traj_setup(n, Nt, dtype, dev)
                    # A0 forward
                    mem_reset()
                    s0, _ = timeit(lambda: _fwd(f0, op, s, w, Nt), warmup=2, reps=10)
                    row['arms']['A0'] = dict(stat=stat(s0), peak_mem_mb=mem_peak_mb())
                    rec('traj', 'b', cfg, 'A0', dtag, 'ms_median', stat(s0)['median'])
                    T0 = stat(s0)['median']

                    # A1-orig / A1-opt analytic directional JVP
                    direction = (df0, torch.zeros_like(s), dw)
                    for name, opx in (('A1-orig', op), ('A1-opt', opo)):
                        try:
                            mem_reset()
                            s1, out = timeit(lambda: rollout(opx, f0, s, w, Nt, direction=direction,
                                                             backend='analytic'), warmup=2, reps=10)
                            row['arms'][name] = dict(stat=stat(s1), peak_mem_mb=mem_peak_mb())
                            rec('traj', 'b', cfg, name, dtag, 'ms_median', stat(s1)['median'])
                        except Exception as e:  # noqa: BLE001
                            row['arms'][name] = dict(status='BLOCKED', error=repr(e))

                    # A2 FD directional (2 forwards)
                    try:
                        h = 1e-5
                        mem_reset()

                        def a2():
                            a = _fwd(f0 + h * df0, op, s + h * 0, w + h * dw, Nt)
                            b = _fwd(f0 - h * df0, op, s - h * 0, w - h * dw, Nt)
                            return ((a - b) / (2 * h) * c).sum()

                        s2, _ = timeit(a2, warmup=1, reps=7)
                        row['arms']['A2'] = dict(stat=stat(s2), peak_mem_mb=mem_peak_mb())
                        rec('traj', 'b', cfg, 'A2', dtag, 'ms_median', stat(s2)['median'])
                    except Exception as e:  # noqa: BLE001
                        row['arms']['A2'] = dict(status='BLOCKED', error=repr(e))

                    # A3 native reverse AD (no checkpoint)
                    for name, opx, ckpt in (('A3', op, 0), ('A4', op, 4), ('A5', opo, 4)):
                        try:
                            def run_ad(opx, ckpt):
                                fg = f0.clone().requires_grad_(True)
                                wg = w.clone().requires_grad_(True)
                                q = _run_traj(fg, opx, s, wg, Nt, ckpt)
                                J = (q * c).sum()
                                t0 = time.perf_counter()
                                sync()
                                g = torch.autograd.grad(J, (fg, wg))
                                sync()
                                tb = (time.perf_counter() - t0) * 1e3
                                return g, tb
                            # time forward separately
                            def fwd_only(opx, ckpt):
                                fg = f0.clone().requires_grad_(True)
                                wg = w.clone().requires_grad_(True)
                                q = _run_traj(fg, opx, s, wg, Nt, ckpt)
                                return (q * c).sum()
                            mem_reset()
                            sf, _ = timeit(lambda: fwd_only(opx, ckpt), warmup=2, reps=10)
                            g, tb = run_ad(opx, ckpt)
                            peak = mem_peak_mb()
                            dJ = float((g[0] * df0).sum() + (g[1] * dw).sum())
                            row['arms'][name] = dict(stat=stat(sf), tb_ms=tb, peak_mem_mb=peak,
                                                     dJ_dir=dJ,
                                                     overhead=(stat(sf)['median'] + tb) / T0)
                            rec('traj', 'b', cfg, name, dtag, 'ms_median', stat(sf)['median'])
                            rec('traj', 'b', cfg, name, dtag, 'tb_ms', tb)
                            rec('traj', 'b', cfg, name, dtag, 'overhead_ratio',
                                (stat(sf)['median'] + tb) / T0)
                        except Exception as e:  # noqa: BLE001
                            row['arms'][name] = dict(status='BLOCKED', error=repr(e),
                                                     tb=traceback.format_exc()[-800:])
                except Exception as e:  # noqa: BLE001
                    row['status'] = 'BLOCKED'
                    row['error'] = repr(e)
                    row['tb'] = traceback.format_exc()[-1500:]
                data['traj'].append(row)
                _emit()
                print(f'traj {cfg} {dtag} done', flush=True)
    RESULTS['phases']['traj'] = data
    _emit()


def _ckpt_seg(q, op, s, w, k):
    def seg(q0):
        for _ in range(k):
            post = collision(q0, op.solid, .8)
            q0 = op._value(stream(post), post, s, w)
        return q0
    from torch.utils.checkpoint import checkpoint
    return checkpoint(seg, q, use_reentrant=False)


def _run_traj(q, op, s, w, Nt, ckpt, tau=.8):
    """Run exactly Nt steps; when ckpt>0 group every ckpt steps into a checkpoint."""
    k = 0
    while k < Nt:
        if ckpt and k % ckpt == 0:
            seglen = min(ckpt, Nt - k)
            q = _ckpt_seg(q, op, s, w, seglen)
            k += seglen
        else:
            post = collision(q, op.solid, tau)
            q = op._value(stream(post), post, s, w)
            k += 1
    return q


# ---------------- Part (3): A5 optimization before/after ----------------
def phase_opt():
    dev = DEV
    data = {'opt': []}
    n, Nt = 64, 40
    for dtype, dtag in ((torch.float64, 'fp64'), (torch.float32, 'fp32')):
        row = {'n': n, 'Nt': Nt, 'dtype': dtag}
        try:
            op, opo, f0, s, w, c, df0, dw = _traj_setup(n, Nt, dtype, dev)
            # before: BFL (per-call index) + no checkpoint
            # after:  BFOptimized (precomputed idx) + checkpoint k=4
            for name, opx, ckpt in (('before', op, 0), ('after', opo, 4)):
                def fwd(opx, ckpt):
                    fg = f0.clone().requires_grad_(True)
                    wg = w.clone().requires_grad_(True)
                    q = _run_traj(fg, opx, s, wg, Nt, ckpt)
                    return (q * c).sum()
                mem_reset()
                sf, _ = timeit(lambda: fwd(opx, ckpt), warmup=2, reps=10)
                # backward
                fg = f0.clone().requires_grad_(True)
                wg = w.clone().requires_grad_(True)
                q = _run_traj(fg, opx, s, wg, Nt, ckpt)
                J = (q * c).sum()
                sync()
                t0 = time.perf_counter()
                g = torch.autograd.grad(J, (fg, wg))
                sync()
                tb = (time.perf_counter() - t0) * 1e3
                row[name] = dict(stat=stat(sf), tb_ms=tb, peak_mem_mb=mem_peak_mb(),
                                 dJ_dir=float((g[0] * df0).sum() + (g[1] * dw).sum()))
                rec('opt', '3', f'n{n}_Nt{Nt}', name, dtag, 'ms_median', stat(sf)['median'])
        except Exception as e:  # noqa: BLE001
            row['status'] = 'BLOCKED'
            row['error'] = repr(e)
            row['tb'] = traceback.format_exc()[-1500:]
        data['opt'].append(row)
        _emit()
        print(f'opt {dtag} done', flush=True)
    RESULTS['phases']['opt'] = data
    _emit()


# ---------------- info ----------------
def phase_info():
    dev = DEV
    info = {'device': dev, 'torch': torch.__version__,
            'sdaa_version': getattr(getattr(torch, dev, None), '__version__', None),
            'device_count': int(getattr(torch, dev).device_count()),
            'name': str(getattr(torch, dev).get_device_name(0)),
            'total_mem_gb': float(getattr(torch, dev).get_device_properties(0).total_memory) / 1e9}
    smoke = {}
    try:
        x = torch.randn(64, 64, device=dev)
        y, j = torch.func.jvp(lambda t: (t * t).sum(), (x,), (torch.ones_like(x),))
        sync()
        smoke['jvp'] = 'OK'
    except Exception as e:  # noqa: BLE001
        smoke['jvp'] = 'BLOCKED: ' + repr(e)
    try:
        x = torch.randn(64, 64, device=dev, requires_grad=True)
        (x * x).sum().backward()
        sync()
        smoke['autograd_backward'] = 'OK'
    except Exception as e:  # noqa: BLE001
        smoke['autograd_backward'] = 'BLOCKED: ' + repr(e)
    try:
        f = lambda t: (t * t).sum(-1)
        out = torch.vmap(f)(torch.randn(8, 16, device=dev))
        sync()
        smoke['vmap'] = 'OK'
    except Exception as e:  # noqa: BLE001
        smoke['vmap'] = 'BLOCKED: ' + repr(e)
    info['smoke'] = smoke
    RESULTS['phases']['info'] = info
    _emit()
    print(json.dumps(info, indent=1, default=str), flush=True)



# ---------------- probe (device API discovery) ----------------
def phase_probe():
    info = {'torch': torch.__version__, 'attrs': []}
    for name in dir(torch):
        if 'sdaa' in name.lower() or 'tcai' in name.lower():
            info['attrs'].append(name)
    try:
        import torch_sdaa
        info['torch_sdaa'] = getattr(torch_sdaa, '__version__', 'n/a')
        info['torch_sdaa_dir'] = [x for x in dir(torch_sdaa) if not x.startswith('__')][:40]
    except Exception as e:  # noqa: BLE001
        info['torch_sdaa_import'] = repr(e)
    # how is synchronize / memory exposed?
    exp = {}
    try:
        import torch_sdaa as ts
        exp['ts_has_synchronize'] = hasattr(ts, 'synchronize')
        exp['ts_backend'] = repr(getattr(ts, 'backend', None))[:200]
        for attr in ('synchronize', 'synchronize_all', 'is_available', 'device_count',
                     'get_device_name', 'get_device_properties', 'max_memory_allocated',
                     'reset_peak_memory_stats', 'memory_allocated', 'current_stream'):
            exp['ts.' + attr] = hasattr(ts, attr)
        # after import, does torch.sdaa appear?
        exp['torch.sdaa_after_import'] = hasattr(torch, 'sdaa')
        if hasattr(torch, 'sdaa'):
            need = ['synchronize', 'is_available', 'device_count', 'get_device_name',
                    'get_device_properties', 'max_memory_allocated', 'reset_peak_memory_stats',
                    'memory_allocated', 'current_stream', 'Stream', 'Event']
            exp['torch.sdaa_need'] = {k: hasattr(torch.sdaa, k) for k in need}
            exp['torch.sdaa_all'] = [a for a in dir(torch.sdaa) if not a.startswith('_')]
    except Exception as e:  # noqa: BLE001
        exp['err'] = repr(e)
    info['exposure'] = exp
    devs = []
    for cand in ('sdaa', 'tcaicard', 'tcai', 'cuda'):
        try:
            d = torch.device(cand, 0)
            t = torch.tensor([1.0, 2.0], device=d)
            r = float((t * t).sum())
            getattr(torch, cand).synchronize()
            devs.append({'cand': cand, 'ok': True, 'sum': r})
        except Exception as e:  # noqa: BLE001
            devs.append({'cand': cand, 'ok': False, 'err': repr(e)[:150]})
    info['device_candidates'] = devs
    RESULTS['phases']['probe'] = info
    _emit()
    print(json.dumps(info, indent=1, default=str), flush=True)

if __name__ == '__main__':
    phase = sys.argv[1] if len(sys.argv) > 1 else 'info'
    if phase != 'probe':
        pick_device()
    {'info': phase_info, 'probe': phase_probe, 'local': phase_local, 'traj': phase_traj, 'opt': phase_opt}[phase]()
    print('PHASE_DONE', phase, flush=True)
