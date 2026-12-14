"""ADNUM CUDA benchmark harness v2 (CPU + CUDA lane; hardware labels come from device_info.json).

统一计时 / 数值误差 / 峰值显存 / 失败记录 / 自动汇总口径，供 20 个案例的 run_cXX.py 复用。
指标与 SDAA 线完全对齐：
  - AD 耗时比 = T_AD / T_A1_opt
  - AD 加速比 = T_A1_opt / T_AD
  - 正反向开销比 = (T_f + T_b) / T_0（仅标量目标一阶正反向）
"""
import csv
import datetime
import gc
import hashlib
import json
import math
import os
import platform
import resource
import signal
import statistics
import subprocess
import sys
import time
import traceback

import torch

HARNESS_VERSION = "adbench-v2.3"
SIZES_DEFAULT = (32, 256, 1024, 4096, 16384, 65536, 262144, 524288)
DT_NAME = {torch.float64: "fp64", torch.float32: "fp32"}
NAME_DT = {"fp64": torch.float64, "fp32": torch.float32}

# 精度判据仅用于标注 PASS / FAIL_ACC；实测误差数值一律如实记录
TOL = {
    ("primal", "fp64"): 1e-10,
    ("primal", "fp32"): 1e-3,
    ("analytic", "fp64"): 1e-9,
    ("analytic", "fp32"): 1e-2,
    ("ad", "fp64"): 1e-9,
    ("ad", "fp32"): 1e-2,
    ("fd", "fp64"): 1e-6,
    ("fd", "fp32"): 1e-1,
}

CLS_OF = {
    "A0": "primal",
    "A1-orig": "analytic",
    "A1-opt": "analytic",
    "A1-opt-c": "analytic",
    "A2": "fd",
    "A3-orig": "ad",
    "A3": "ad",
    "A4-rev": "ad",
    "A4-fwd": "ad",
    "A5": "ad",
    "A5-rev": "ad",
    "A5-fwd": "ad",
    "A0g": "primal",
    "A0g-c": "primal",
    "A1g-opt": "analytic",
    "A1g-opt-c": "analytic",
    "A4g-rev": "ad",
    "A5g-rev": "ad",
    "A4": "ad",
    "A4-Jrev": "ad",
    "A5-Jrev": "ad",
}


def _fix_python_headers():
    """无 root 主机缺系统 Python 开发头文件：Inductor/Triton 的 host 编译从解包的 sysroot 取头文件。
    Triton 启动器认 C_INCLUDE_PATH；Inductor 的 C++ 封装按 sysconfig 的 include 路径查找且带 -nostdinc，故同时改写该路径。"""
    import shutil
    import sysconfig

    roots = os.environ.get("ADNUM_PYINC", "").split(":")
    incs = []
    for r in roots:
        pdir = os.path.join(r, "python3.12")
        if not os.path.isfile(os.path.join(pdir, "Python.h")):
            continue
        # pyconfig.h 以 <x86_64-linux-gnu/python3.12/pyconfig.h> 形式被包含：两个根目录都要进搜索路径；
        # sysconfig 指向的目录只认 -I，故把转发用的桩文件换成真实 pyconfig.h。
        incs += [r, pdir]
        stub, real = os.path.join(pdir, "pyconfig.h"), os.path.join(r, "x86_64-linux-gnu", "python3.12", "pyconfig.h")
        try:
            with open(stub) as f:
                is_stub = "#include" in f.read(400)
            if is_stub and os.path.isfile(real):
                shutil.copyfile(real, stub)
        except OSError:
            pass
        if sysconfig.get_path("include") != pdir:
            orig = sysconfig.get_path
            sysconfig.get_path = (lambda o, d: lambda name, *a, **k: d if name == "include" else o(name, *a, **k))(orig, pdir)
        break
    if incs:
        cur = [q for q in os.environ.get("C_INCLUDE_PATH", "").split(":") if q]
        for d in incs:
            if d not in cur:
                cur.insert(0, d)
        os.environ["C_INCLUDE_PATH"] = ":".join(cur)
    libdir = os.path.join(os.path.dirname(os.path.dirname(roots[0])), "lib")
    libpy = os.path.join(libdir, "libpython3.12.so")
    if not os.path.exists(libpy):
        try:
            os.makedirs(libdir, exist_ok=True)
            os.symlink("/usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0", libpy)
        except OSError:
            pass
    if os.path.exists(libpy):
        os.environ["LIBRARY_PATH"] = libdir + ":" + os.environ.get("LIBRARY_PATH", "")


def setup(threads=None):
    """锁定确定性高精度环境：关闭 TF32，设全核或指定 CPU 线程数，限制 Inductor 编译进程数防内存膨胀。"""
    os.environ["TORCHINDUCTOR_COMPILE_THREADS"] = "2"
    n_threads = int(threads) if threads else (os.cpu_count() or 1)
    torch.set_num_threads(n_threads)
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    try:
        import torch._dynamo as dyn
        dyn.config.cache_size_limit = 256
        dyn.config.accumulated_cache_size_limit = 4096
        import torch._inductor.config as ind_cfg
        ind_cfg.compile_threads = 2
        ind_cfg.max_autotune = False
    except Exception:
        pass
    _fix_python_headers()
    return n_threads


def looks_unsupported(exc):
    """区分“内核按设计不支持该设备/精度”与真实运行错误。"""
    if isinstance(exc, NotImplementedError):
        return True
    if isinstance(exc, (ValueError, TypeError)):
        msg = str(exc).lower()
        return any(k in msg for k in ("cpu", "fp64", "float64", "cuda", "device", "dtype",
                                      "not supported", "unsupported", "not implemented"))
    if isinstance(exc, RuntimeError):
        msg = str(exc).lower()
        return any(k in msg for k in ("not supported", "unsupported", "not implemented", "no kernel image"))
    return False


class CompileCache:
    """按 key 只编译一次（dynamic=True），跨批量复用；返回 (compiled, label, compile_s, first)。"""

    def __init__(self, rec=None):
        self.cache = {}
        self.done = set()
        self.rec = rec

    def get(self, key, candidates, probe_args, dev=None):
        if key not in self.cache:
            self.cache[key] = ad_compile(candidates, probe_args, rec=self.rec, dev=dev)
        first = key not in self.done
        self.done.add(key)
        return self.cache[key] + (first,)


def gpu_lock(devices):
    """仅当设备列表含 cuda 时持有 GPU 互斥锁，纯 CPU 冒烟可并行。"""
    import contextlib
    return GpuLock() if "cuda" in devices else contextlib.nullcontext()


class Watchdog:
    """单条计时的墙钟上限（主线程 SIGALRM）；超时记 TIMEOUT，绝不挂死整轮。"""

    def __init__(self, seconds):
        self.seconds = float(seconds)

    def _fire(self, *_):
        raise TimeoutError(f"wall limit {self.seconds:.0f}s exceeded")

    def __enter__(self):
        self.old = signal.signal(signal.SIGALRM, self._fire)
        signal.setitimer(signal.ITIMER_REAL, self.seconds)
        return self

    def __exit__(self, *a):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.old)


def dev_of(name):
    return torch.device(name)


def sync(dev):
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)


def clear_mem(dev):
    gc.collect()
    if dev.type == "cuda":
        torch.cuda.empty_cache()


def is_oom(exc):
    if isinstance(exc, (MemoryError, torch.OutOfMemoryError)):
        return True
    msg = str(exc).lower()
    return "out of memory" in msg or "cuda error: out of memory" in msg


def stats_of(xs):
    xs = sorted(float(x) for x in xs)
    n = len(xs)

    def q(p):
        return xs[min(n - 1, max(0, int(round(p * (n - 1)))))]

    return {
        "n": n,
        "median": statistics.median(xs),
        "mean": statistics.fmean(xs),
        "std": statistics.pstdev(xs) if n > 1 else 0.0,
        "min": xs[0],
        "max": xs[-1],
        "p10": q(0.1),
        "p50": q(0.5),
        "p90": q(0.9),
        "samples": xs,
    }


def scale_stats(st, factor):
    out = dict(st)
    for k in ("median", "mean", "std", "min", "max", "p10", "p50", "p90"):
        out[k] = st[k] * factor
    out["samples"] = [x * factor for x in st["samples"]]
    return out


def measure(fn, dev, *, reps=10, budget=60.0, max_single=60.0, return_out=False):
    """预热后独立计时。返回 (stats, last_out) 或 stats。"""
    if dev.type == "cpu":
        budget = min(budget, 15.0)
        max_single = min(max_single, 15.0)
    sync(dev)
    t0 = time.perf_counter()
    out = fn()
    sync(dev)
    first = time.perf_counter() - t0
    if first > max_single:
        st = stats_of([first])
        st["note"] = f"single probe {first:.2f}s > max_single={max_single:.0f}s"
        return (st, out) if return_out else st

    if dev.type == "cpu" and first >= 2.0:
        single = first
    else:
        warmup = 2 if first < 1.0 else 1
        for _ in range(warmup):
            out = fn()
        sync(dev)
        t0 = time.perf_counter()
        out = fn()
        sync(dev)
        single = time.perf_counter() - t0

    note = None
    use = reps
    if single * reps > budget:
        min_reps = 1 if (dev.type == "cpu" and single >= 5.0) else (2 if (dev.type == "cpu" and single >= 2.0) else 3)
        use = max(min_reps, int(budget // max(single, 1e-9)))
        note = f"reps reduced {reps}->{use} (single={single:.3f}s)"
    samples = []
    for _ in range(use):
        sync(dev)
        t0 = time.perf_counter()
        out = fn()
        sync(dev)
        samples.append(time.perf_counter() - t0)
    st = stats_of(samples)
    st["first_call_s"] = first
    if note:
        st["note"] = note
    return (st, out) if return_out else st


def peak_mem_bytes(fn, dev):
    if dev.type == "cuda":
        clear_mem(dev)
        sync(dev)
        torch.cuda.reset_peak_memory_stats(dev)
        base = torch.cuda.memory_allocated(dev)
        fn()
        sync(dev)
        peak = int(torch.cuda.max_memory_allocated(dev) - base)
        clear_mem(dev)
        return max(0, peak)
    return None


def _flat_tensors(x):
    if torch.is_tensor(x):
        yield x
    elif isinstance(x, (list, tuple)):
        for y in x:
            yield from _flat_tensors(y)
    elif isinstance(x, dict):
        for k in sorted(x):
            yield from _flat_tensors(x[k])


def rel_err(a, ref):
    """相对 CPU FP64 参考的最大相对误差；遇 NaN/Inf 或形状不符返回 nan。"""
    fa, fr = list(_flat_tensors(a)), list(_flat_tensors(ref))
    if len(fa) != len(fr) or not fa:
        return float("nan")
    worst = 0.0
    for x, y in zip(fa, fr):
        x = x.detach().to(dtype=torch.float64, device="cpu")
        y = y.detach().to(dtype=torch.float64, device="cpu")
        if x.shape != y.shape:
            return float("nan")
        if x.numel() == 0:
            continue
        if not torch.isfinite(x).all() or not torch.isfinite(y).all():
            return float("nan")
        d = (x - y).abs().max().item()
        s = y.abs().max().item()
        worst = max(worst, d / s if s > 0.0 else d)
    return worst


def safe_rel_err(a, ref):
    """仓内交叉核验行的保护壳：被核验的仓内 AD 路径在某些 torch 版本上会抛（如 2.12 的 vmap+grad
    "doesn't have storage" 回归）；这类失败不应中止整案，而是记成可追溯的标注字符串。"""
    try:
        return rel_err(a, ref)
    except Exception as e:  # noqa: BLE001
        return f"TORCH_REGRESS:{type(e).__name__}"


def to_dev(x, dev, dtype=None):
    if torch.is_tensor(x):
        t = x.to(dev)
        return t.to(dtype) if dtype is not None and t.is_floating_point() else t
    if isinstance(x, (list, tuple)):
        return type(x)(to_dev(y, dev, dtype) for y in x)
    if isinstance(x, dict):
        return {k: to_dev(v, dev, dtype) for k, v in x.items()}
    return x


def slice_batch(inputs, k):
    return tuple(t[:k].contiguous() if torch.is_tensor(t) and t.ndim > 0 else t for t in inputs)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def nvidia_smi():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,compute_cap,clocks.max.sm,power.limit",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20).stdout.strip()
        return out or None
    except Exception:
        return None


def cpu_model():
    try:
        for ln in open("/proc/cpuinfo"):
            if ln.startswith("model name"):
                return ln.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or None


def triton_version():
    try:
        import triton
        return getattr(triton, "__version__", "unknown")
    except Exception:
        return None


def env_info(dev_names=("cpu", "cuda")):
    info = {
        "harness": HARNESS_VERSION,
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "torch": torch.__version__,
        "torch_cuda_build": torch.version.cuda,
        "triton": triton_version(),
        "cudnn": getattr(torch.backends.cudnn, "version", lambda: None)() if torch.cuda.is_available() else None,
        "tf32_matmul": bool(torch.backends.cuda.matmul.allow_tf32) if torch.cuda.is_available() else None,
        "tf32_cudnn": bool(torch.backends.cudnn.allow_tf32) if torch.cuda.is_available() else None,
        "fp32_matmul_precision": torch.get_float32_matmul_precision(),
        "torch_num_threads": torch.get_num_threads(),
        "cpu_model": cpu_model(),
        "cpu_count": os.cpu_count(),
        "loadavg": list(os.getloadavg()) if hasattr(os, "getloadavg") else None,
        "nvidia_smi": nvidia_smi(),
        "mem_total_gb": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9, 2),
        "devices": {},
    }
    for n in dev_names:
        d = torch.device(n)
        entry = {"type": d.type}
        if d.type == "cuda":
            if not torch.cuda.is_available():
                entry["available"] = False
            else:
                props = torch.cuda.get_device_properties(d)
                entry.update({
                    "available": True,
                    "name": torch.cuda.get_device_name(d),
                    "capability": list(torch.cuda.get_device_capability(d)),
                    "total_memory_gb": round(props.total_memory / 1e9, 3),
                    "sm_count": props.multi_processor_count,
                })
        info["devices"][n] = entry
    return info


class Recorder:
    def __init__(self, outdir, meta):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.meta = meta
        self.rows = []
        self.t_start = time.time()

    def add(self, **row):
        row.setdefault("peak_mem_bytes", None)
        row.setdefault("compile_s", None)
        row.setdefault("phases", None)
        self.rows.append(row)

    def write_checksums(self):
        sums = []
        for name in sorted(os.listdir(self.outdir)):
            p = os.path.join(self.outdir, name)
            if os.path.isfile(p) and name != "SHA256SUMS.txt":
                sums.append(f"{sha256_file(p)}  {name}")
        with open(os.path.join(self.outdir, "SHA256SUMS.txt"), "w") as f:
            f.write("\n".join(sums) + "\n")

    def save(self):
        ru = resource.getrusage(resource.RUSAGE_SELF)
        doc = {
            "meta": self.meta,
            "env": env_info(),
            "wall_seconds": round(time.time() - self.t_start, 2),
            "ru_maxrss_kb": ru.ru_maxrss,
            "rows": self.rows,
        }
        with open(os.path.join(self.outdir, "results.json"), "w") as f:
            json.dump(doc, f, indent=1, ensure_ascii=False)
        cols = [
            "case", "kind", "device", "dtype", "size_label", "size", "method", "cls", "status",
            "median_s", "mean_s", "std_s", "min_s", "max_s", "p10_s", "p90_s", "n",
            "compile_s", "peak_mem_bytes", "rel_err", "note",
        ]
        with open(os.path.join(self.outdir, "timings.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            for r in self.rows:
                st = r.get("t") or {}
                w.writerow([
                    r.get("case"), r.get("kind"), r.get("device"), r.get("dtype"), r.get("size_label"),
                    r.get("size"), r.get("method"), r.get("cls"), r.get("status"),
                    st.get("median"), st.get("mean"), st.get("std"), st.get("min"), st.get("max"),
                    st.get("p10"), st.get("p90"), st.get("n"),
                    r.get("compile_s"), r.get("peak_mem_bytes"), r.get("rel_err"),
                    r.get("note") or st.get("note") or "",
                ])
        with open(os.path.join(self.outdir, "device_info.json"), "w") as f:
            json.dump(doc["env"], f, indent=1, ensure_ascii=False)
        self.write_checksums()
        return len(self.rows)


class GpuLock:
    """单卡串行锁（目录原子创建），支持同进程/祖先进程可重入。"""

    def __init__(self, path="locks/gpu0", wait_s=3600):
        self.path, self.wait_s = path, wait_s
        self._owned = False

    @staticmethod
    def _ancestor_pids():
        anc = {os.getpid()}
        pid = os.getppid()
        while pid > 1 and pid not in anc:
            anc.add(pid)
            try:
                stat = open(f"/proc/{pid}/stat").read()
                pid = int(stat.rsplit(")", 1)[1].split()[1])
            except Exception:
                break
        return anc

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        anc = self._ancestor_pids()
        t0 = time.time()
        while True:
            try:
                os.mkdir(self.path)
                with open(os.path.join(self.path, "owner"), "w") as f:
                    f.write(f"{os.getpid()} {time.time():.0f}\n")
                self._owned = True
                return self
            except FileExistsError:
                pid = None
                try:
                    pid = int(open(os.path.join(self.path, "owner")).read().split()[0])
                    if pid in anc:
                        self._owned = False
                        return self
                    os.kill(pid, 0)
                    alive = True
                except Exception:
                    alive = False
                if not alive:
                    try:
                        os.remove(os.path.join(self.path, "owner"))
                        os.rmdir(self.path)
                    except OSError:
                        pass
                    continue
                if time.time() - t0 > self.wait_s:
                    raise TimeoutError(f"GPU lock busy > {self.wait_s}s")
                time.sleep(5)

    def __exit__(self, *a):
        if not self._owned:
            return
        try:
            os.remove(os.path.join(self.path, "owner"))
            os.rmdir(self.path)
        except OSError:
            pass


def source_sha(repo):
    try:
        with open(os.path.join(repo, ".adnum_source_sha")) as f:
            return f.read().strip()
    except OSError:
        return None


def use_source(case, src_repo, expected_sha):
    root = os.environ.get("ADNUM_SRC", "sources")
    repo = os.path.join(root, src_repo)
    sha = source_sha(repo)
    if sha is None or not sha.startswith(expected_sha):
        raise SystemExit(f"[{case}] source SHA mismatch: {sha} != {expected_sha}")
    for p in (repo, os.path.join(repo, "src")):
        if os.path.isdir(p) and p not in sys.path:
            sys.path.insert(0, p)
    return repo


def log(*a):
    print(datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"), *a, flush=True)


def make_fd_jac(f_batch):
    """通用向量化中心差分（相对扰动按样本尺度缩放，输出形状 (B, *out_shape, *in_shape)）。"""

    def fd_fn(*inputs):
        x0 = inputs[0]
        rest = inputs[1:]
        B = x0.shape[0]
        in_shape = x0.shape[1:]
        m = int(math.prod(in_shape))
        h_rel = 7.3e-6 if x0.dtype == torch.float64 else 9.5e-3
        xf = x0.reshape(B, m)
        cols = []
        with torch.no_grad():
            for j in range(m):
                h = h_rel * torch.clamp(xf[:, j].abs(), min=1.0)
                xp = xf.clone()
                xm = xf.clone()
                xp[:, j] = xf[:, j] + h
                xm[:, j] = xf[:, j] - h
                fp = f_batch(xp.reshape(B, *in_shape), *rest)
                fm = f_batch(xm.reshape(B, *in_shape), *rest)
                denom = (2.0 * h).reshape((B,) + (1,) * (fp.ndim - 1))
                cols.append((fp - fm) / denom)
        jac = torch.stack(cols, dim=-1)
        return jac.reshape(B, *fp.shape[1:], *in_shape)

    return fd_fn


def make_single_wrapper(f_batch):
    def f_single(*args):
        return f_batch(*(a.unsqueeze(0) for a in args)).squeeze(0)
    return f_single


def make_a3_naive(f_single):
    jac_one = torch.func.jacrev(f_single, argnums=0)

    def a3_fn(*inputs):
        B = inputs[0].shape[0]
        return torch.stack([jac_one(*(t[i] for t in inputs)) for i in range(B)], dim=0)

    return a3_fn


def make_a4(f_single, mode="rev", chunk_size=None, compile_inner=False):
    jac = torch.func.jacrev if mode == "rev" else torch.func.jacfwd
    fn = jac(f_single, argnums=0)
    # compile_inner 已废弃：torch 2.11 下 vmap(compile(单样本)) 不产生编译帧（静默回退 eager），保留参数只为兼容调用方。

    def a4_fn(*inputs):
        return torch.func.vmap(fn, in_dims=(0,) * len(inputs), chunk_size=chunk_size)(*inputs)

    return a4_fn


def ad_compile(candidates, probe_args, rec=None, dev=None, dynamic=True):
    """依次尝试候选实现：torch.compile 的追踪/编译失败要到首次调用才暴露，故实际调用一次探测。
    candidates=[(label, fn, how)]：how='outer' → torch.compile(fn, dynamic=dynamic)；'outer_static' → dynamic=False；
    'graph' → CUDA Graph 捕获（只对探测时的输入形状有效）；'none' → fn 自带编译。
    返回 (compiled, label, compile_s)；全部失败返回 (None, None, None)，失败原因写入 rec.meta['compile_failures']。"""
    if dev is None:
        dev = probe_args[0].device if probe_args and torch.is_tensor(probe_args[0]) else torch.device("cpu")
    for label, fn, how in candidates:
        try:
            sync(dev)
            tc0 = time.perf_counter()
            if how == "outer":
                c = torch.compile(fn, dynamic=dynamic, fullgraph=False)
            elif how == "outer_static":
                c = torch.compile(fn, dynamic=False, fullgraph=False)
            elif how == "graph":
                c = graph_capture(fn, probe_args)
            else:
                c = fn
            c(*probe_args)
            sync(dev)
            return c, label, time.perf_counter() - tc0
        except Exception as exc:
            reason = f"{label}: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
            log(f"compile failed [{dev.type}] {reason}")
            if rec is not None:
                rec.meta.setdefault("compile_failures", []).append(f"{dev.type}: {reason}")
            clear_mem(dev)
    return None, None, None


def record_unsupported(rec, *, case, kind, dev, dt_name, size_label, size, method, note, cls="ad"):
    """为无法执行的对照补一条 UNSUPPORTED 记录，保证负面结果不缺席。"""
    rec.add(case=case, kind=kind, device=dev.type, dtype=dt_name, size_label=size_label, size=size,
            method=method, cls=cls, status="UNSUPPORTED", t=None, compile_s=None,
            peak_mem_bytes=None, rel_err=None, note=note)
    log(f"{case} {kind} {dev.type}/{dt_name} {size_label} {method}: UNSUPPORTED ({note[:100]})")


def _jac_contrast_skip(dev, B, d_in, d_out, jac_bytes):
    """vmap(jacrev) 完整 Jacobian 对照的内存门禁：jacrev 的中间激活是裸 Jacobian 的数十倍，
    超限时 CUDA 侧会把 caching allocator 打到 C++ 层 abort（Python 捕获不到、进程被杀），CPU 侧则 SIGKILL。
    返回 None 表示可跑，否则返回跳过原因（记为 OOM）。"""
    if d_in < 32:
        return None
    if dev.type == "cpu":
        if jac_bytes > 64 * 1024 * 1024:
            return f"host RAM OOM guard: vmap(jacrev) B={B} d_in={d_in} d_out={d_out} bare_jac={jac_bytes/1e6:.1f}MB"
        return None
    try:
        free_b, _total_b = torch.cuda.mem_get_info(dev)
    except Exception:  # noqa: BLE001
        return None
    # 经验系数：jacrev 峰值 ≈ 32× 裸 Jacobian（含前向激活 + 反向逐列梯度 + vmap 批维）
    if jac_bytes * 32 > free_b * 0.6:
        return (f"VRAM OOM guard: vmap(jacrev) B={B} d_in={d_in} d_out={d_out} bare_jac={jac_bytes/1e6:.1f}MB "
                f"est_peak={jac_bytes*32/1e9:.1f}GB free={free_b/1e9:.1f}GB")
    return None


def record_method(rec, *, case, kind, dev, dt_name, size_label, size, method, cls,
                  fn, ref, reps=10, budget=60.0, max_single=60.0, check_tol=True,
                  extra_note=None, record_compile=False, compile_s=None, wall_limit=240.0,
                  phases=None, converged=None):
    """统一执行单条 (method, size, device, dtype) 的精度检验、峰值显存与计时。"""
    clear_mem(dev)
    try:
        with Watchdog(wall_limit):
            if record_compile and compile_s is None:
                sync(dev)
                tc0 = time.perf_counter()
                fn()
                sync(dev)
                compile_s = time.perf_counter() - tc0
            st, out = measure(fn, dev, reps=reps, budget=budget, max_single=max_single, return_out=True)
            err = rel_err(out, ref) if ref is not None else 0.0
        tol = TOL.get((cls, dt_name), 1e-6)
        status = "OK"
        note = extra_note or st.get("note")
        if st.get("note") and "max_single" in st["note"]:
            status = "TIMEOUT"
        elif check_tol and (math.isnan(err) or err > tol):
            status = "FAIL_ACC"
            note = f"rel_err={err:.3e} > tol={tol:.1e}" + (f"; {note}" if note else "")
        if converged is False and status == "OK":
            status = "NO_CONVERGE"
            note = (note + "; " if note else "") + "solver did not converge under the common criterion"
        pmem = None
        if status in ("OK", "FAIL_ACC", "NO_CONVERGE"):
            try:
                pmem = peak_mem_bytes(fn, dev)
            except Exception as me:
                if is_oom(me):
                    note = (note + "; " if note else "") + "peak_mem probe OOM"
        rec.add(
            case=case, kind=kind, device=dev.type, dtype=dt_name, size_label=size_label, size=size,
            method=method, cls=cls, status=status, t=st, compile_s=compile_s, phases=phases,
            peak_mem_bytes=pmem, rel_err=None if math.isnan(err) else err, note=note,
        )
        log(f"{case} {kind} {dev.type}/{dt_name} {size_label} {method}: {status} "
            f"med={st['median']*1e3:.3f}ms err={err:.2e}"
            + (f" compile={compile_s:.2f}s" if compile_s is not None else ""))
        return status, st
    except Exception as exc:
        if isinstance(exc, TimeoutError):
            status = "TIMEOUT"
            note = str(exc)[:180]
        elif is_oom(exc):
            status = "OOM"
            note = str(exc).splitlines()[0][:180]
        elif "converge" in type(exc).__name__.lower() or "converge" in str(exc).lower():
            status = "NO_CONVERGE"
            note = f"{type(exc).__name__}: {str(exc).splitlines()[0][:180]}"
        else:
            status = "UNSUPPORTED" if looks_unsupported(exc) else "ERROR"
            note = f"{type(exc).__name__}: {str(exc).splitlines()[0][:180]}"
        clear_mem(dev)
        rec.add(
            case=case, kind=kind, device=dev.type, dtype=dt_name, size_label=size_label, size=size,
            method=method, cls=cls, status=status, t=None, compile_s=compile_s,
            peak_mem_bytes=None, rel_err=None, note=note,
        )
        log(f"{case} {kind} {dev.type}/{dt_name} {size_label} {method}: {status} ({note[:100]})")
        return status, None


def _clone_out(out):
    if torch.is_tensor(out):
        return out.clone()
    if isinstance(out, tuple):
        return tuple(_clone_out(o) for o in out)
    if isinstance(out, list):
        return [_clone_out(o) for o in out]
    if isinstance(out, dict):
        return {k: _clone_out(v) for k, v in out.items()}
    return out


def graph_capture(fn, args, warmup=3):
    """把 fn(*args) 捕获为 CUDA Graph（形状固定）。返回的 runner：输入拷入静态缓冲→回放→克隆输出，计时含这两次拷贝；
    图的私有显存池随 runner 回收，不计入 peak_mem。"""
    if not args or not torch.is_tensor(args[0]) or args[0].device.type != "cuda":
        raise RuntimeError("graph capture requires cuda tensor inputs")
    static = [a.detach().clone() if torch.is_tensor(a) else a for a in args]
    stream = torch.cuda.Stream()
    stream.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(stream):
        for _ in range(warmup):
            static_out = fn(*static)
    torch.cuda.current_stream().wait_stream(stream)
    g = torch.cuda.CUDAGraph()
    with torch.cuda.graph(g):
        static_out = fn(*static)

    def runner(*new_args):
        for sa, a in zip(static, new_args):
            if torch.is_tensor(sa):
                sa.copy_(a)
        g.replay()
        return _clone_out(static_out)

    runner.graph = g
    return runner


def _accel_select(cands, order, args, *, ref=None, tol=1e-6, rec=None, tag=""):
    """在固定输入形状上依次构建加速卡优化实现并各跑通一次：校验精度 + 快速计时，返回最快者。
    cands={key: (label, thunk)}，thunk() 返回可调用；order 给出尝试顺序。返回 {fn,label,key,setup_s,probe_s} 或 None。
    每个候选的结果与失败原因写入 rec.meta['accel_candidates'][tag]，失败原因另计入 compile_failures（去重）。"""
    dev = args[0].device if args and torch.is_tensor(args[0]) else torch.device("cpu")
    outcomes, best = [], None
    for key in order:
        label, thunk = cands[key]
        oc = {"key": key, "label": label, "status": None, "setup_s": None, "probe_s": None, "rel_err": None, "reason": None}
        obj = None
        try:
            with Watchdog(600.0):
                sync(dev)
                t0 = time.perf_counter()
                obj = thunk()
                obj(*args)
                sync(dev)
                oc["setup_s"] = time.perf_counter() - t0
                st, out = measure(lambda: obj(*args), dev, reps=3, budget=30.0, max_single=30.0, return_out=True)
                if ref is not None:
                    err = rel_err(out, ref)
                    oc["rel_err"] = None if math.isnan(err) else err
                    if math.isnan(err) or err > tol:
                        raise RuntimeError(f"accelerated output mismatch rel_err={err:.3e} > tol={tol:.1e}")
                oc["status"] = "OK"
                oc["probe_s"] = st["median"]
                if best is None or st["median"] < best["probe_s"]:
                    best = {"fn": obj, "label": label, "key": key, "setup_s": oc["setup_s"], "probe_s": st["median"]}
        except Exception as exc:
            oc["status"] = "TIMEOUT" if isinstance(exc, TimeoutError) else ("OOM" if is_oom(exc) else "FAIL")
            oc["reason"] = f"{type(exc).__name__}: {str(exc).splitlines()[0][:220]}"
            if rec is not None:
                cf = rec.meta.setdefault("compile_failures", [])
                line = f"{dev.type} [{tag}] {label}: {oc['reason']}"
                if line not in cf:
                    cf.append(line)
            log(f"accel candidate failed [{dev.type}] {tag} {label}: {oc['reason'][:160]}")
        finally:
            obj = None
            clear_mem(dev)
        outcomes.append(oc)
    if rec is not None:
        rec.meta.setdefault("accel_candidates", {}).setdefault(tag, []).extend(outcomes)
    return best


ACCEL_LABEL = {"compile_static": "torch.compile(static)", "graph": "cuda_graph", "compile_dynamic": "torch.compile(dynamic)"}


def accel_build(fn, args, *, ref=None, tol=1e-6, rec=None, tag="", modes=(("compile_static", "graph"), ("compile_dynamic",))):
    """单个函数的加速卡优化择优：torch.compile 静态形状 / CUDA Graph 捕获 / 动态形状编译（后一组仅在前一组全失败时尝试）。"""
    cands = {
        "compile_static": (ACCEL_LABEL["compile_static"], lambda: torch.compile(fn, dynamic=False, fullgraph=False)),
        "graph": (ACCEL_LABEL["graph"], lambda: graph_capture(fn, args)),
        "compile_dynamic": (ACCEL_LABEL["compile_dynamic"], lambda: torch.compile(fn, dynamic=True, fullgraph=False)),
    }
    best = None
    for group in modes:
        best = _accel_select(cands, [k for k in group if k in cands], args, ref=ref, tol=tol, rec=rec, tag=tag)
        if best is not None:
            break
    return best


def accel_build_rev_scalar(scalar_fn, args, *, ref, tol, rec=None, tag=""):
    """标量目标一阶正反向的加速卡择优：编译后的原函数 + autograd.grad（AOT 编译反传），或整个正反向捕获为一张 CUDA Graph。"""

    def grad_of(call):
        def grad_fn(*inp):
            with torch.enable_grad():
                x = inp[0].detach().requires_grad_(True)
                s = call(x, *inp[1:]).sum()
                return torch.autograd.grad(s, x)[0]

        return grad_fn

    cands = {
        "compile_static": (f"{ACCEL_LABEL['compile_static']}+autograd.grad",
                           lambda: grad_of(torch.compile(scalar_fn, dynamic=False, fullgraph=False))),
        "graph": (f"{ACCEL_LABEL['graph']}(fwd+bwd)", lambda: graph_capture(grad_of(scalar_fn), args)),
        "compile_dynamic": (f"{ACCEL_LABEL['compile_dynamic']}+autograd.grad",
                            lambda: grad_of(torch.compile(scalar_fn, dynamic=True, fullgraph=False))),
    }
    best = None
    for group in (("compile_static", "graph"), ("compile_dynamic",)):
        best = _accel_select(cands, list(group), args, ref=ref, tol=tol, rec=rec, tag=tag)
        if best is not None:
            break
    return best


def bench_local(
    rec,
    *,
    case,
    sample,
    f_batch,
    a1_opt,
    a1_orig=None,
    a3_orig=None,
    f_single=None,
    scalar_fn=None,
    scalar_grad_analytic=None,
    a5_custom=None,
    sizes=SIZES_DEFAULT,
    devices=("cpu", "cuda"),
    dtypes=(torch.float64, torch.float32),
    kind="local_op",
    size_prefix="B=",
    seed=42,
    reps=10,
    budget=45.0,
    max_single=45.0,
    include_a3_naive=True,
    include_a4_fwd=True,
    include_a5_compile=True,
    a3_max_full_B=256,
):
    """通用局部算子批量评测驱动（A0 / A1-orig / A1-opt / A2 / A3 / A4-rev / A4-fwd / A5 + 标量一阶正反向）。"""
    f_one = f_single or make_single_wrapper(f_batch)
    fd_fn = make_fd_jac(f_batch)
    a3_fn = make_a3_naive(f_one)
    a4_rev_fn = make_a4(f_one, mode="rev")
    a4_fwd_fn = make_a4(f_one, mode="fwd")

    # 预先按每个 size 在 CPU FP64 生成参考值（固定随机种子，确保不同设备/精度同一输入）
    for B in sizes:
        size_label = f"{size_prefix}{B}"
        try:
            in_cpu64 = sample(B, torch.float64, torch.device("cpu"), seed)
            if not isinstance(in_cpu64, tuple):
                in_cpu64 = (in_cpu64,)
            with torch.no_grad():
                ref_primal = f_batch(*in_cpu64).detach().cpu()
                ref_jac = a1_opt(*in_cpu64).detach().cpu()
            # 参考值自检：优化解析基线必须与原仓解析实现一致，并与有限差分吻合
            chk = {}
            if a1_orig is not None:
                chk["a1_opt_vs_a1_orig"] = rel_err(a1_orig(*in_cpu64).detach().cpu(), ref_jac)
            if B <= 256:
                chk["a1_opt_vs_fd"] = rel_err(fd_fn(*in_cpu64).detach().cpu(), ref_jac)
            rec.meta.setdefault("ref_check", {})[f"{case}:{kind}:{size_label}"] = chk
            bad = [k for k, v in chk.items()
                   if math.isnan(v) or v > (1e-5 if "fd" in k else 1e-9)]
            if bad:
                log(f"REFERENCE-CHECK FAILED {case} {kind} {size_label}: "
                    + ", ".join(f"{k}={chk[k]:.3e}" for k in chk))
            else:
                log(f"ref-check {case} {kind} {size_label}: "
                    + ", ".join(f"{k}={v:.2e}" for k, v in chk.items()))
            ref_sval = None
            ref_sgrad = None
            if scalar_fn is not None:
                with torch.no_grad():
                    ref_sval = scalar_fn(*in_cpu64).sum().detach().cpu()
                if scalar_grad_analytic is not None:
                    with torch.no_grad():
                        ref_sgrad = scalar_grad_analytic(*in_cpu64).detach().cpu()
                else:
                    x_req = in_cpu64[0].detach().clone().requires_grad_(True)
                    val = scalar_fn(x_req, *in_cpu64[1:]).sum()
                    ref_sgrad = torch.autograd.grad(val, x_req)[0].detach().cpu()
        except Exception as exc:
            log(f"{case} {kind} {size_label} ref build failed: {type(exc).__name__}: {exc}")
            for dname in devices:
                for dt in dtypes:
                    rec.add(case=case, kind=kind, device=dname, dtype=DT_NAME[dt],
                            size_label=size_label, size=B, method="REF", cls="analytic",
                            status="OOM" if is_oom(exc) else "ERROR", t=None,
                            rel_err=None, note=str(exc)[:180])
            continue

        for dname in devices:
            dev = dev_of(dname)
            if dev.type == "cuda" and not torch.cuda.is_available():
                continue
            for dt in dtypes:
                dt_name = DT_NAME[dt]
                try:
                    inputs = to_dev(in_cpu64, dev, dt)
                except Exception as exc:
                    rec.add(case=case, kind=kind, device=dname, dtype=dt_name,
                            size_label=size_label, size=B, method="INPUT", cls="primal",
                            status="OOM" if is_oom(exc) else "ERROR", t=None,
                            rel_err=None, note=str(exc)[:180])
                    clear_mem(dev)
                    continue

                # A0: 无 AD 原始前向
                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A0", cls="primal",
                    fn=lambda: f_batch(*inputs), ref=ref_primal,
                    reps=reps, budget=budget, max_single=max_single,
                )

                # A1-orig: 原仓解析实现（若提供）
                if a1_orig is not None:
                    record_method(
                        rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A1-orig", cls="analytic",
                        fn=lambda: a1_orig(*inputs), ref=ref_jac,
                        reps=reps, budget=budget, max_single=max_single,
                    )

                # A1-opt: 充分优化解析公平基线
                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A1-opt", cls="analytic",
                    fn=lambda: a1_opt(*inputs), ref=ref_jac,
                    reps=reps, budget=budget, max_single=max_single,
                )

                # A1-opt-c: 同等加速卡优化的解析公平基线（静态编译 / CUDA Graph 择优）
                if include_a5_compile and dev.type == "cuda":
                    a1_best = accel_build(a1_opt, inputs, ref=ref_jac, tol=TOL[("analytic", dt_name)],
                                          rec=rec, tag=f"{kind}/{dt_name}/{size_label}/A1-opt-c")
                    if a1_best is not None:
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A1-opt-c", cls="analytic",
                            fn=lambda f=a1_best["fn"]: f(*inputs), ref=ref_jac,
                            reps=reps, budget=budget, max_single=max_single,
                            compile_s=a1_best["setup_s"],
                            extra_note=f"A1-opt-c={a1_best['label']}",
                        )
                        del a1_best
                        clear_mem(dev)
                    else:
                        record_unsupported(rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                                           size_label=size_label, size=B, method="A1-opt-c", cls="analytic",
                                           note="all A1-opt-c accelerator candidates failed (see accel_candidates)")

                # A2: 向量化中心有限差分
                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A2", cls="fd",
                    fn=lambda: fd_fn(*inputs), ref=ref_jac,
                    reps=reps, budget=budget, max_single=max_single,
                )

                # A3-orig: 原仓原生 AD（若提供）
                if a3_orig is not None:
                    record_method(
                        rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A3-orig", cls="ad",
                        fn=lambda: a3_orig(*inputs), ref=ref_jac,
                        reps=reps, budget=budget, max_single=max_single,
                    )

                # A3: 逐样本原生 AD（大批量按子集实测外推并显式标注 EXTRAPOLATED，绝不伪造全量计时）
                if include_a3_naive:
                    if B <= a3_max_full_B:
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A3", cls="ad",
                            fn=lambda: a3_fn(*inputs), ref=ref_jac,
                            reps=reps, budget=budget, max_single=max_single,
                        )
                    else:
                        k = min(32, B)
                        sub_in = slice_batch(inputs, k)
                        sub_ref = ref_jac[:k]
                        clear_mem(dev)
                        try:
                            st_k, out_k = measure(lambda: a3_fn(*sub_in), dev, reps=5, budget=20.0,
                                                  max_single=20.0, return_out=True)
                            err_k = rel_err(out_k, sub_ref)
                            st_ext = scale_stats(st_k, B / float(k))
                            rec.add(
                                case=case, kind=kind, device=dname, dtype=dt_name,
                                size_label=size_label, size=B, method="A3", cls="ad",
                                status="EXTRAPOLATED", t=st_ext, compile_s=None,
                                peak_mem_bytes=None,
                                rel_err=None if math.isnan(err_k) else err_k,
                                note=f"extrapolated linearly from k={k} samples (k_med={st_k['median']*1e3:.2f}ms)",
                            )
                            log(f"{case} {kind} {dname}/{dt_name} {size_label} A3: EXTRAPOLATED "
                                f"med~={st_ext['median']*1e3:.1f}ms (from k={k}) err_k={err_k:.2e}")
                        except Exception as exc:
                            rec.add(
                                case=case, kind=kind, device=dname, dtype=dt_name,
                                size_label=size_label, size=B, method="A3", cls="ad",
                                status="OOM" if is_oom(exc) else "ERROR", t=None,
                                rel_err=None, note=f"subset k={k} failed: {type(exc).__name__}: {str(exc)[:140]}",
                            )

                # A4-rev: 结构化反向 vmap(jacrev)
                st_r_status, st_r = record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A4-rev", cls="ad",
                    fn=lambda: a4_rev_fn(*inputs), ref=ref_jac,
                    reps=reps, budget=budget, max_single=max_single,
                )

                # A4-fwd: 结构化前向 vmap(jacfwd)
                st_f_status, st_f = ("SKIP", None)
                if include_a4_fwd:
                    st_f_status, st_f = record_method(
                        rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A4-fwd", cls="ad",
                        fn=lambda: a4_fwd_fn(*inputs), ref=ref_jac,
                        reps=reps, budget=budget, max_single=max_single,
                    )

                # A5: 加速卡优化（静态编译 / CUDA Graph 择优，全失败再试动态编译；逐模式记录失败边界）
                if include_a5_compile and dev.type == "cuda":
                    modes = [m for m, st in (("rev", st_r_status), ("fwd", st_f_status if include_a4_fwd else "SKIP"))
                             if st == "OK"]
                    if not modes:
                        modes = ["rev"] + (["fwd"] if include_a4_fwd else [])
                    a4_map = {"rev": a4_rev_fn, "fwd": a4_fwd_fn}
                    cands, grp1, grp2 = {}, [], []
                    for m in modes:
                        fn_m = a4_map[m]
                        k_cs, k_g, k_cd = f"{m}_compile_static", f"{m}_graph", f"{m}_compile_dynamic"
                        cands[k_cs] = (f"compile(vmap(jac{m}), static)",
                                       lambda f=fn_m: torch.compile(f, dynamic=False, fullgraph=False))
                        cands[k_g] = (f"cuda_graph(vmap(jac{m}))", lambda f=fn_m: graph_capture(f, inputs))
                        cands[k_cd] = (f"compile(vmap(jac{m}), dynamic)",
                                       lambda f=fn_m: torch.compile(f, dynamic=True, fullgraph=False))
                        grp1 += [k_cs, k_g]
                        grp2 += [k_cd]
                    a5_tag = f"{kind}/{dt_name}/{size_label}/A5"
                    a5_best = _accel_select(cands, grp1, inputs, ref=ref_jac, tol=TOL[("ad", dt_name)],
                                            rec=rec, tag=a5_tag)
                    if a5_best is None:
                        a5_best = _accel_select(cands, grp2, inputs, ref=ref_jac, tol=TOL[("ad", dt_name)],
                                                rec=rec, tag=a5_tag)
                    if a5_best is not None:
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A5", cls="ad",
                            fn=lambda f=a5_best["fn"]: f(*inputs), ref=ref_jac,
                            reps=reps, budget=budget, max_single=max_single,
                            compile_s=a5_best["setup_s"], extra_note=f"A5={a5_best['label']}",
                        )
                        del a5_best
                        clear_mem(dev)
                    else:
                        record_unsupported(rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                                           size_label=size_label, size=B, method="A5",
                                           note="all A5 accelerator candidates failed (see accel_candidates)")

                if a5_custom is not None:
                    for mname, mfn in a5_custom.items():
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method=mname, cls="ad",
                            fn=lambda f=mfn: f(*inputs), ref=ref_jac,
                            reps=reps, budget=budget, max_single=max_single,
                        )

                # 标量目标一阶正反向（用于 3 倍正反向开销比 (T_f+T_b)/T_0）
                if scalar_fn is not None and ref_sgrad is not None:
                    s_sum = lambda *a: scalar_fn(*a).sum()  # noqa: E731
                    record_method(
                        rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A0g", cls="primal",
                        fn=lambda: s_sum(*inputs), ref=ref_sval,
                        reps=reps, budget=budget, max_single=max_single,
                    )
                    if include_a5_compile and dev.type == "cuda":
                        a0g_best = accel_build(s_sum, inputs, ref=ref_sval, tol=TOL[("primal", dt_name)],
                                               rec=rec, tag=f"{kind}_scalar/{dt_name}/{size_label}/A0g-c")
                        if a0g_best is not None:
                            record_method(
                                rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=B, method="A0g-c", cls="primal",
                                fn=lambda f=a0g_best["fn"]: f(*inputs), ref=ref_sval,
                                reps=reps, budget=budget, max_single=max_single,
                                compile_s=a0g_best["setup_s"], extra_note=f"A0g-c={a0g_best['label']}",
                            )
                            del a0g_best
                            clear_mem(dev)
                    if scalar_grad_analytic is not None:
                        record_method(
                            rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A1g-opt", cls="analytic",
                            fn=lambda: scalar_grad_analytic(*inputs), ref=ref_sgrad,
                            reps=reps, budget=budget, max_single=max_single,
                        )
                        if include_a5_compile and dev.type == "cuda":
                            a1g_best = accel_build(scalar_grad_analytic, inputs, ref=ref_sgrad,
                                                   tol=TOL[("analytic", dt_name)], rec=rec,
                                                   tag=f"{kind}_scalar/{dt_name}/{size_label}/A1g-opt-c")
                            if a1g_best is not None:
                                record_method(
                                    rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                                    size_label=size_label, size=B, method="A1g-opt-c", cls="analytic",
                                    fn=lambda f=a1g_best["fn"]: f(*inputs), ref=ref_sgrad,
                                    reps=reps, budget=budget, max_single=max_single,
                                    compile_s=a1g_best["setup_s"], extra_note=f"A1g-opt-c={a1g_best['label']}",
                                )
                                del a1g_best
                                clear_mem(dev)

                    def rev_scalar():
                        x = inputs[0].detach().requires_grad_(True)
                        s = scalar_fn(x, *inputs[1:]).sum()
                        return torch.autograd.grad(s, x)[0]

                    record_method(
                        rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A4g-rev", cls="ad",
                        fn=rev_scalar, ref=ref_sgrad,
                        reps=reps, budget=budget, max_single=max_single,
                    )

                    if include_a5_compile and dev.type == "cuda":
                        a5g_best = accel_build_rev_scalar(scalar_fn, inputs, ref=ref_sgrad,
                                                          tol=TOL[("ad", dt_name)], rec=rec,
                                                          tag=f"{kind}_scalar/{dt_name}/{size_label}/A5g-rev")
                        if a5g_best is not None:
                            record_method(
                                rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=B, method="A5g-rev", cls="ad",
                                fn=lambda f=a5g_best["fn"]: f(*inputs), ref=ref_sgrad,
                                reps=reps, budget=budget, max_single=max_single,
                                compile_s=a5g_best["setup_s"],
                                extra_note=f"A5g-rev={a5g_best['label']}",
                            )
                            del a5g_best
                            clear_mem(dev)
                        else:
                            record_unsupported(rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                                               size_label=size_label, size=B, method="A5g-rev",
                                               note="all A5g-rev accelerator candidates failed (see accel_candidates)")

                del inputs
                clear_mem(dev)


FD_HREL_JVP = {torch.float64: 1e-5, torch.float32: 2e-3}


def make_fd_jvp(primal_batch, n_in):
    """向量化中心差分方向导数：输入 (x_1..x_n, v_1..v_n)，每个样本按方向相对尺度取步长。"""

    def fd_fn(*args):
        xs, vs = args[:n_in], args[n_in:]
        with torch.no_grad():
            rel = [v.abs().reshape(v.shape[0], -1).amax(dim=1)
                   / x.abs().reshape(x.shape[0], -1).amax(dim=1).clamp_min(1.0) for x, v in zip(xs, vs)]
            rmax = torch.stack(rel).amax(dim=0)
            h = FD_HREL_JVP[xs[0].dtype] / torch.where(rmax > 0, rmax, torch.ones_like(rmax))
            hh = [h.reshape((h.shape[0],) + (1,) * (x.ndim - 1)) for x in xs]
            fp = primal_batch(*[x + a * v for x, a, v in zip(xs, hh, vs)])
            fm = primal_batch(*[x - a * v for x, a, v in zip(xs, hh, vs)])
            den = (2.0 * h).reshape((h.shape[0],) + (1,) * (fp.ndim - 1))
            return (fp - fm) / den

    return fd_fn


def contract_jac(J, v):
    """(B, *out, *in) 雅可比与 (B, *in) 方向缩并 -> (B, *out)。"""
    B = v.shape[0]
    m = v[0].numel()
    out_shape = J.shape[1:-v[0].ndim]
    return (J.reshape(B, -1, m) @ v.reshape(B, m, 1)).squeeze(-1).reshape((B,) + tuple(out_shape))


def bench_jvp(
    rec,
    *,
    case,
    sample,
    primal_batch,
    jvp_single,
    a1_opt,
    a1_orig=None,
    primal_single=None,
    fd_fn=None,
    a5_custom=None,
    sizes=SIZES_DEFAULT,
    devices=("cpu", "cuda"),
    dtypes=(torch.float64, torch.float32),
    kind="local_jvp",
    size_prefix="B=",
    seed=42,
    reps=10,
    budget=45.0,
    max_single=45.0,
    include_jac_contrast=True,
    include_a5_compile=True,
    a3_max_full_B=256,
    scalar_fn=None,
    scalar_grad_analytic=None,
):
    """方向导数（JVP）类局部算子的 A0–A5 评测；sample 返回 (x…, v…)，前半为状态、后半为方向。
    scalar_fn / scalar_grad_analytic：自然标量目标及其解析梯度（可选）；缺省用代理目标 J=½‖F(x)‖² 评正反向开销比。"""
    fd_cache = {}
    a4_fn = torch.func.vmap(jvp_single)
    for B in sizes:
        size_label = f"{size_prefix}{B}"
        try:
            in64 = sample(B, torch.float64, torch.device("cpu"), seed)
            if not isinstance(in64, tuple):
                in64 = (in64,)
            n_in = len(in64) // 2
            with torch.no_grad():
                ref_primal = primal_batch(*in64[:n_in]).detach().cpu()
                ref_jvp = a1_opt(*in64).detach().cpu()
            if n_in not in fd_cache:
                fd_cache[n_in] = fd_fn or make_fd_jvp(primal_batch, n_in)
            f_fd = fd_cache[n_in]
            if scalar_fn is None:
                def scalar_fn(*xs):
                    return primal_batch(*xs).pow(2).flatten(1).mul(0.5).sum(1)
            with torch.no_grad():
                ref_sval = scalar_fn(*in64[:n_in]).sum().detach().cpu()
            if scalar_grad_analytic is not None:
                with torch.no_grad():
                    ref_sgrad = scalar_grad_analytic(*in64[:n_in]).detach().cpu()
            else:
                x_req = in64[0].detach().clone().requires_grad_(True)
                ref_sgrad = torch.autograd.grad(scalar_fn(x_req, *in64[1:n_in]).sum(), x_req)[0].detach().cpu()
            chk = {}
            if a1_orig is not None:
                chk["a1_opt_vs_a1_orig"] = rel_err(a1_orig(*in64).detach().cpu(), ref_jvp)
            if B <= 256:
                chk["a1_opt_vs_fd"] = rel_err(f_fd(*in64).detach().cpu(), ref_jvp)
            rec.meta.setdefault("ref_check", {})[f"{case}:{kind}:{size_label}"] = chk
            bad = [k for k, v in chk.items()
                   if math.isnan(v) or v > (1e-5 if "fd" in k else 1e-9)]
            if bad:
                log(f"REFERENCE-CHECK FAILED {case} {kind} {size_label}: "
                    + ", ".join(f"{k}={chk[k]:.3e}" for k in chk))
            else:
                log(f"ref-check {case} {kind} {size_label}: "
                    + ", ".join(f"{k}={v:.2e}" for k, v in chk.items()))
        except Exception as exc:
            log(f"{case} {kind} {size_label} ref build failed: {type(exc).__name__}: {exc}")
            for dname in devices:
                for dt in dtypes:
                    rec.add(case=case, kind=kind, device=dname, dtype=DT_NAME[dt],
                            size_label=size_label, size=B, method="REF", cls="analytic",
                            status="OOM" if is_oom(exc) else "ERROR", t=None,
                            rel_err=None, note=str(exc)[:180])
            continue

        for dname in devices:
            dev = dev_of(dname)
            if dev.type == "cuda" and not torch.cuda.is_available():
                continue
            for dt in dtypes:
                dt_name = DT_NAME[dt]
                try:
                    inputs = to_dev(in64, dev, dt)
                except Exception as exc:
                    rec.add(case=case, kind=kind, device=dname, dtype=dt_name,
                            size_label=size_label, size=B, method="INPUT", cls="primal",
                            status="OOM" if is_oom(exc) else "ERROR", t=None,
                            rel_err=None, note=str(exc)[:180])
                    clear_mem(dev)
                    continue
                xs, vs = inputs[:n_in], inputs[n_in:]

                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A0", cls="primal",
                    fn=lambda: primal_batch(*xs), ref=ref_primal,
                    reps=reps, budget=budget, max_single=max_single,
                )
                if a1_orig is not None:
                    record_method(
                        rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A1-orig", cls="analytic",
                        fn=lambda: a1_orig(*inputs), ref=ref_jvp,
                        reps=reps, budget=budget, max_single=max_single,
                    )
                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A1-opt", cls="analytic",
                    fn=lambda: a1_opt(*inputs), ref=ref_jvp,
                    reps=reps, budget=budget, max_single=max_single,
                )
                if include_a5_compile and dev.type == "cuda":
                    a1_best = accel_build(a1_opt, inputs, ref=ref_jvp, tol=TOL[("analytic", dt_name)],
                                          rec=rec, tag=f"{kind}/{dt_name}/{size_label}/A1-opt-c")
                    if a1_best is not None:
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A1-opt-c", cls="analytic",
                            fn=lambda f=a1_best["fn"]: f(*inputs), ref=ref_jvp,
                            reps=reps, budget=budget, max_single=max_single,
                            compile_s=a1_best["setup_s"],
                            extra_note=f"A1-opt-c={a1_best['label']}",
                        )
                        del a1_best
                        clear_mem(dev)
                    else:
                        record_unsupported(rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                                           size_label=size_label, size=B, method="A1-opt-c", cls="analytic",
                                           note="all A1-opt-c accelerator candidates failed (see accel_candidates)")
                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A2", cls="fd",
                    fn=lambda: f_fd(*inputs), ref=ref_jvp,
                    reps=reps, budget=budget, max_single=max_single,
                )

                # A3: 逐样本 jvp 循环（大批量按 k=32 子集线性外推并标注）
                if B <= a3_max_full_B:
                    record_method(
                        rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A3", cls="ad",
                        fn=lambda: torch.stack([jvp_single(*(t[i] for t in inputs)) for i in range(B)]),
                        ref=ref_jvp, reps=reps, budget=budget, max_single=max_single,
                    )
                else:
                    k = min(32, B)
                    sub_in = tuple(t[:k] for t in inputs)
                    sub_ref = ref_jvp[:k]
                    clear_mem(dev)
                    try:
                        st_k, out_k = measure(lambda: torch.stack([jvp_single(*(t[i] for t in sub_in)) for i in range(k)]),
                                              dev, reps=5, budget=20.0, max_single=20.0, return_out=True)
                        err_k = rel_err(out_k, sub_ref)
                        st_ext = scale_stats(st_k, B / float(k))
                        rec.add(
                            case=case, kind=kind, device=dname, dtype=dt_name,
                            size_label=size_label, size=B, method="A3", cls="ad",
                            status="EXTRAPOLATED", t=st_ext, compile_s=None, peak_mem_bytes=None,
                            rel_err=None if math.isnan(err_k) else err_k,
                            note=f"extrapolated linearly from k={k} samples (k_med={st_k['median']*1e3:.2f}ms)",
                        )
                        log(f"{case} {kind} {dname}/{dt_name} {size_label} A3: EXTRAPOLATED "
                            f"med~={st_ext['median']*1e3:.1f}ms (from k={k}) err_k={err_k:.2e}")
                    except Exception as exc:
                        rec.add(
                            case=case, kind=kind, device=dname, dtype=dt_name,
                            size_label=size_label, size=B, method="A3", cls="ad",
                            status="OOM" if is_oom(exc) else "ERROR", t=None,
                            rel_err=None, note=f"subset k={k} failed: {type(exc).__name__}: {str(exc)[:140]}",
                        )

                record_method(
                    rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A4", cls="ad",
                    fn=lambda: a4_fn(*inputs), ref=ref_jvp,
                    reps=reps, budget=budget, max_single=max_single,
                )
                use_contrast = include_jac_contrast and primal_single is not None and n_in == 1
                jac_skip = None
                if use_contrast:
                    d_in = int(xs[0][0].numel())
                    d_out = sum(int(t[0].numel()) for t in _flat_tensors(ref_jvp))
                    jac_bytes = B * d_in * d_out * xs[0].element_size()
                    jac_skip = _jac_contrast_skip(dev, B, d_in, d_out, jac_bytes)
                    if jac_skip:
                        rec.add(
                            case=case, kind=kind, device=dname, dtype=dt_name,
                            size_label=size_label, size=B, method="A4-Jrev", cls="ad",
                            status="OOM", t=None, rel_err=None, note=jac_skip,
                        )
                        log(f"{case} {kind} {dname}/{dt_name} {size_label} A4-Jrev: OOM ({jac_skip})")
                    else:
                        jac_batch = torch.func.vmap(torch.func.jacrev(primal_single))
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A4-Jrev", cls="ad",
                            fn=lambda: contract_jac(jac_batch(xs[0]), vs[0]), ref=ref_jvp,
                            reps=reps, budget=budget, max_single=max_single,
                            extra_note="full Jacobian vmap(jacrev) then matvec (matrix-form contrast)",
                        )
                if include_a5_compile and dev.type == "cuda":
                    a5_best = accel_build(a4_fn, inputs, ref=ref_jvp, tol=TOL[("ad", dt_name)],
                                          rec=rec, tag=f"{kind}/{dt_name}/{size_label}/A5")
                    if a5_best is not None:
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A5", cls="ad",
                            fn=lambda f=a5_best["fn"]: f(*inputs), ref=ref_jvp,
                            reps=reps, budget=budget, max_single=max_single,
                            compile_s=a5_best["setup_s"], extra_note=f"A5=vmap(jvp):{a5_best['label']}",
                        )
                        del a5_best
                        clear_mem(dev)
                    else:
                        record_unsupported(rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                                           size_label=size_label, size=B, method="A5",
                                           note="all A5 accelerator candidates failed (see accel_candidates)")
                    if use_contrast:
                        if jac_skip:
                            rec.add(
                                case=case, kind=kind, device=dname, dtype=dt_name,
                                size_label=size_label, size=B, method="A5-Jrev", cls="ad",
                                status="OOM", t=None, rel_err=None, note=jac_skip,
                            )
                            log(f"{case} {kind} {dname}/{dt_name} {size_label} A5-Jrev: OOM ({jac_skip})")
                            use_contrast = False
                    if use_contrast:
                        jrev_fn = lambda x, v: contract_jac(jac_batch(x), v)  # noqa: E731
                        a5j_best = accel_build(jrev_fn, (xs[0], vs[0]), ref=ref_jvp, tol=TOL[("ad", dt_name)],
                                               rec=rec, tag=f"{kind}/{dt_name}/{size_label}/A5-Jrev")
                        if a5j_best is not None:
                            record_method(
                                rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                                size_label=size_label, size=B, method="A5-Jrev", cls="ad",
                                fn=lambda f=a5j_best["fn"]: f(xs[0], vs[0]), ref=ref_jvp,
                                reps=reps, budget=budget, max_single=max_single,
                                compile_s=a5j_best["setup_s"],
                                extra_note=f"A5-Jrev={a5j_best['label']}",
                            )
                            del a5j_best
                            clear_mem(dev)
                # 标量目标一阶正反向（正反向开销比 (T_f+T_b)/T_0）
                s_note = None if scalar_grad_analytic is not None else "surrogate J=0.5*||F(x)||^2"
                s_sum = lambda *a: scalar_fn(*a).sum()  # noqa: E731
                xs_in = tuple(xs[:n_in])
                record_method(
                    rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A0g", cls="primal",
                    fn=lambda: s_sum(*xs_in), ref=ref_sval,
                    reps=reps, budget=budget, max_single=max_single, extra_note=s_note,
                )
                if include_a5_compile and dev.type == "cuda":
                    a0g_best = accel_build(s_sum, xs_in, ref=ref_sval, tol=TOL[("primal", dt_name)],
                                           rec=rec, tag=f"{kind}_scalar/{dt_name}/{size_label}/A0g-c")
                    if a0g_best is not None:
                        record_method(
                            rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A0g-c", cls="primal",
                            fn=lambda f=a0g_best["fn"]: f(*xs_in), ref=ref_sval,
                            reps=reps, budget=budget, max_single=max_single,
                            compile_s=a0g_best["setup_s"],
                            extra_note=f"A0g-c={a0g_best['label']}" + (f"; {s_note}" if s_note else ""),
                        )
                        del a0g_best
                        clear_mem(dev)
                if scalar_grad_analytic is not None:
                    record_method(
                        rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                        size_label=size_label, size=B, method="A1g-opt", cls="analytic",
                        fn=lambda: scalar_grad_analytic(*xs_in), ref=ref_sgrad,
                        reps=reps, budget=budget, max_single=max_single,
                    )
                    if include_a5_compile and dev.type == "cuda":
                        a1g_best = accel_build(scalar_grad_analytic, xs_in, ref=ref_sgrad,
                                               tol=TOL[("analytic", dt_name)], rec=rec,
                                               tag=f"{kind}_scalar/{dt_name}/{size_label}/A1g-opt-c")
                        if a1g_best is not None:
                            record_method(
                                rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                                size_label=size_label, size=B, method="A1g-opt-c", cls="analytic",
                                fn=lambda f=a1g_best["fn"]: f(*xs_in), ref=ref_sgrad,
                                reps=reps, budget=budget, max_single=max_single,
                                compile_s=a1g_best["setup_s"], extra_note=f"A1g-opt-c={a1g_best['label']}",
                            )
                            del a1g_best
                            clear_mem(dev)

                def rev_scalar():
                    x = xs_in[0].detach().requires_grad_(True)
                    return torch.autograd.grad(scalar_fn(x, *xs_in[1:]).sum(), x)[0]

                record_method(
                    rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                    size_label=size_label, size=B, method="A4g-rev", cls="ad",
                    fn=rev_scalar, ref=ref_sgrad,
                    reps=reps, budget=budget, max_single=max_single, extra_note=s_note,
                )
                if include_a5_compile and dev.type == "cuda":
                    a5g_best = accel_build_rev_scalar(scalar_fn, xs_in, ref=ref_sgrad,
                                                      tol=TOL[("ad", dt_name)], rec=rec,
                                                      tag=f"{kind}_scalar/{dt_name}/{size_label}/A5g-rev")
                    if a5g_best is not None:
                        record_method(
                            rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method="A5g-rev", cls="ad",
                            fn=lambda f=a5g_best["fn"]: f(*xs_in), ref=ref_sgrad,
                            reps=reps, budget=budget, max_single=max_single,
                            compile_s=a5g_best["setup_s"],
                            extra_note=f"A5g-rev={a5g_best['label']}" + (f"; {s_note}" if s_note else ""),
                        )
                        del a5g_best
                        clear_mem(dev)
                    else:
                        record_unsupported(rec, case=case, kind=f"{kind}_scalar", dev=dev, dt_name=dt_name,
                                           size_label=size_label, size=B, method="A5g-rev",
                                           note="all A5g-rev accelerator candidates failed (see accel_candidates)")
                if a5_custom is not None and dev.type == "cuda":
                    for mname, mfn in a5_custom.items():
                        record_method(
                            rec, case=case, kind=kind, dev=dev, dt_name=dt_name,
                            size_label=size_label, size=B, method=mname, cls="ad",
                            fn=lambda f=mfn: f(*inputs), ref=ref_jvp,
                            reps=reps, budget=budget, max_single=max_single,
                        )

                del inputs
                clear_mem(dev)


def dense_assemble(n_dof, elem_dofs, elem_f, elem_k=None):
    """纯 PyTorch 向量化有限元组装（CPU/CUDA 同路径），elem_dofs:(E,d), elem_f:(E,d), elem_k:(E,d,d)。"""
    dev, dt = elem_f.device, elem_f.dtype
    f_glob = torch.zeros(n_dof, dtype=dt, device=dev)
    f_glob.index_add_(0, elem_dofs.reshape(-1), elem_f.reshape(-1))
    if elem_k is None:
        return f_glob
    d = elem_dofs.shape[1]
    rows = elem_dofs.unsqueeze(2).expand(-1, d, d).reshape(-1)
    cols = elem_dofs.unsqueeze(1).expand(-1, d, d).reshape(-1)
    flat_idx = rows * n_dof + cols
    k_glob = torch.zeros(n_dof * n_dof, dtype=dt, device=dev)
    k_glob.index_add_(0, flat_idx, elem_k.reshape(-1))
    return f_glob, k_glob.reshape(n_dof, n_dof)


def newton_direct(res_and_jac_fn, u0, *, free_idx=None, rtol=1e-10, atol=1e-12, maxit=25):
    """稠密 Newton 求解器（CPU/CUDA 同路径），记录残差历史与逐相位耗时。"""
    u = u0.clone()
    dev = u.device
    t_res_jac = 0.0
    t_solve = 0.0
    history = []
    converged = False
    r0_norm = None
    for it in range(maxit):
        sync(dev)
        t0 = time.perf_counter()
        r, K = res_and_jac_fn(u)
        sync(dev)
        t_res_jac += time.perf_counter() - t0

        rf = r[free_idx] if free_idx is not None else r
        rn = float(torch.linalg.vector_norm(rf).item())
        history.append(rn)
        if r0_norm is None:
            r0_norm = max(rn, 1.0)
        if rn <= max(atol, rtol * r0_norm):
            converged = True
            break
        if not math.isfinite(rn):
            break

        sync(dev)
        t0 = time.perf_counter()
        Kf = K[free_idx][:, free_idx] if free_idx is not None else K
        du = torch.linalg.solve(Kf, -rf)
        sync(dev)
        t_solve += time.perf_counter() - t0

        if free_idx is not None:
            u = u.clone()
            u[free_idx] = u[free_idx] + du
        else:
            u = u + du
    return u, {
        "converged": converged,
        "iterations": len(history) - (1 if converged else 0),
        "final_residual": history[-1] if history else float("nan"),
        "history": history,
        "t_res_jac_s": t_res_jac,
        "t_linear_solve_s": t_solve,
    }


def gmres_torch(matvec, b, *, x0=None, rtol=1e-10, atol=1e-12, restart=40, maxit=200, precond=None):
    """纯 PyTorch GMRES(m)，CPU/CUDA 无拷贝运行。"""
    dev, dt = b.device, b.dtype
    n = b.numel()
    x = torch.zeros_like(b) if x0 is None else x0.clone()
    bn = float(torch.linalg.vector_norm(b).item())
    tol = max(atol, rtol * max(bn, 1.0))
    total_it = 0
    M = precond if precond is not None else (lambda v: v)

    while total_it < maxit:
        r = b - matvec(x)
        beta = float(torch.linalg.vector_norm(r).item())
        if beta <= tol or not math.isfinite(beta):
            return x, {"converged": beta <= tol, "iterations": total_it, "residual": beta}
        m = min(restart, maxit - total_it, n)
        V = torch.zeros((m + 1, n), dtype=dt, device=dev)
        H = torch.zeros((m + 1, m), dtype=dt, device=dev)
        V[0] = r / beta
        e1 = torch.zeros(m + 1, dtype=dt, device=dev)
        e1[0] = beta
        k_done = 0
        for j in range(m):
            z = M(V[j])
            w = matvec(z)
            # 修正 Gram-Schmidt
            for i in range(j + 1):
                h_ij = torch.dot(V[i], w)
                H[i, j] = h_ij
                w = w - h_ij * V[i]
            h_next = torch.linalg.vector_norm(w)
            H[j + 1, j] = h_next
            k_done = j + 1
            total_it += 1
            if float(h_next.item()) < 1e-15:
                break
            V[j + 1] = w / h_next
        y = torch.linalg.lstsq(H[:k_done + 1, :k_done], e1[:k_done + 1]).solution
        dx = torch.mv(V[:k_done].T, y)
        x = x + M(dx)
    r = b - matvec(x)
    res = float(torch.linalg.vector_norm(r).item())
    return x, {"converged": res <= tol, "iterations": total_it, "residual": res}


def _fmt_ms(v):
    if v is None:
        return "—"
    ms = v * 1e3
    if ms < 0.1:
        return f"{ms*1e3:.1f}µs"
    if ms < 100:
        return f"{ms:.3f}ms"
    return f"{v:.3f}s"


def _fmt_ratio(num, den):
    if num is None or den is None or den <= 0:
        return "—"
    return f"{num / den:.2f}x"


def _ref_bad(v, k):
    """参考值自检判定：数值超阈或 NaN 才算坏；字符串是 safe_rel_err 记下的 torch 版本回归，不计入。"""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and (math.isnan(v) or v > (1e-5 if "fd" in k else 1e-9))


_GPU_PEAK_TFLOPS = {"RTX 3090": (0.56, 35.6), "A100": (9.7, 19.5)}  # NVIDIA 数据手册稠密非张量峰值 (FP64, FP32)


def hw_labels(outdir, rows):
    """按 device_info.json 与实际出现的设备行生成硬件文案，不把某台机器写死进报告。"""
    try:
        with open(os.path.join(outdir, "device_info.json"), encoding="utf-8") as f:
            hw = json.load(f)
    except (OSError, ValueError):
        hw = {}
    dev = (hw.get("devices") or {}).get("cuda") or {}
    name = str(dev.get("name") or "CUDA GPU").replace("NVIDIA ", "").replace("GeForce ", "")
    cap = dev.get("capability") or []
    sm = f"sm_{cap[0]}{cap[1]}" if len(cap) == 2 else "sm_??"
    peak = next((v for k, v in _GPU_PEAK_TFLOPS.items() if k in name), None)
    perf = f"FP64 峰值约 {peak[0]:.2g} TFLOP/s，FP32 约 {peak[1]:.3g} TFLOP/s，" if peak else ""
    perf_en = f"FP64 peak ≈ {peak[0]:.2g} TFLOP/s, FP32 ≈ {peak[1]:.3g} TFLOP/s, " if peak else ""
    ncpu = hw.get("cpu_count")
    has_cpu = any(r.get("device") == "cpu" for r in rows)
    if has_cpu:
        zh = f"在真实 {name}（{sm}，{perf}TF32 已关闭）与同机 {ncpu} 核 CPU 上的 A0–A5 全对照实测"
        en = f"on an NVIDIA {name} ({sm}, {perf_en}TF32 disabled) and the host {ncpu}-core CPU"
        cross = "## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）"
        hw_id = f"{name.replace(' ', '_')}_CUDA_and_CPU{ncpu}"
    else:
        zh = f"在真实 {name}（{sm}，{perf}TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）"
        en = f"on an NVIDIA {name} ({sm}, {perf_en}TF32 disabled); this lane is CUDA-only (no CPU baseline)"
        cross = "## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）"
        hw_id = f"{name.replace(' ', '_')}_CUDA"
    return {"name": name, "zh": zh, "en": en, "cross": cross, "hw_id": hw_id,
            "has_cpu": has_cpu, "harness": hw.get("harness") or HARNESS_VERSION}


def summarize(rec, outdir, *, repro_cmd, title=None, notes=None):
    """生成 optimization_before_after.json、summary.md，并刷新 SHA256SUMS.txt。"""
    rec.save()
    rows = rec.rows
    case = rec.meta.get("case", "CXX")
    repo = rec.meta.get("repo", "")
    sha = rec.meta.get("sha", "")
    lb = hw_labels(outdir, rows)

    # 按 (kind, device, dtype, size) 建索引
    by_group = {}
    for r in rows:
        key = (r["kind"], r["device"], r["dtype"], r["size"], r["size_label"])
        by_group.setdefault(key, {})[r["method"]] = r

    def med(d, m):
        return t_of(d.get(m))

    def t_of(r):
        if not r or not r.get("t") or r["status"] not in ("OK", "EXTRAPOLATED"):
            return None
        return r["t"]["median"]

    def pick(d, pred):
        cands = [(t_of(r), m) for m, r in d.items() if t_of(r) is not None and pred(m, r)]
        return min(cands, key=lambda x: x[0]) if cands else (None, None)

    def p_a1opt(m, r):
        return m in ("A1-opt", "A1-opt-c", "A1g-opt", "A1g-opt-c")

    def p_a4(m, r):
        return m.startswith("A4")

    def p_a5(m, r):
        return m.startswith("A5")

    def p_ad(m, r):
        return r["cls"] == "ad" and not m.startswith("A3")

    opt_records = []
    for (kind, dev, dt, sz, slabel), d in sorted(by_group.items()):
        t0 = t_of(d.get("A0")) or t_of(d.get("A0g"))
        t0_c = t_of(d.get("A0g-c"))
        t_a1o = t_of(d.get("A1-orig"))
        t_a1_eager = t_of(d.get("A1-opt")) or t_of(d.get("A1g-opt"))
        t_a1, m_a1 = pick(d, p_a1opt)
        t_a2 = t_of(d.get("A2"))
        t_a3 = t_of(d.get("A3")) or t_of(d.get("A3-orig"))
        t_a4, m_a4 = pick(d, p_a4)
        t_a5, m_a5 = pick(d, p_a5)
        t_ad_best, m_ad_best = pick(d, p_ad)
        fb_eager = (t_of(d.get("A4g-rev")) / t0) if (kind.endswith("_scalar") and t_of(d.get("A4g-rev")) and t0) else None
        fb_comp = (t_of(d.get("A5g-rev")) / t0_c) if (kind.endswith("_scalar") and t_of(d.get("A5g-rev")) and t0_c) else None
        fb_best = fb_comp if fb_comp is not None else fb_eager
        opt_records.append({
            "case": case, "kind": kind, "device": dev, "dtype": dt, "size": sz, "size_label": slabel,
            "T0_s": t0, "T0_c_s": t0_c, "T_A1_orig_s": t_a1o,
            "T_A1_opt_eager_s": t_a1_eager,
            "T_A1_opt_s": t_a1, "A1_opt_method": m_a1,
            "A1_opt_strategy": (d[m_a1].get("note") if m_a1 and m_a1 in d else None),
            "T_A2_s": t_a2, "T_A3_s": t_a3,
            "T_A4_best_s": t_a4, "A4_best_method": m_a4,
            "T_A5_best_s": t_a5, "A5_best_method": m_a5,
            "A5_strategy": (d[m_a5].get("note") if m_a5 and m_a5 in d else None),
            "T_AD_best_s": t_ad_best, "AD_best_method": m_ad_best,
            "ad_time_ratio_vs_A1_opt": (t_ad_best / t_a1) if (t_ad_best and t_a1) else None,
            "ad_time_ratio_vs_A1_opt_eager": (t_ad_best / t_a1_eager) if (t_ad_best and t_a1_eager) else None,
            "ad_speedup_vs_A1_opt": (t_a1 / t_ad_best) if (t_ad_best and t_a1) else None,
            "a1_opt_gain": (t_a1o / t_a1) if (t_a1o and t_a1) else None,
            "a4_over_a3_gain": (t_a3 / t_a4) if (t_a3 and t_a4) else None,
            "a5_over_a4_gain": (t_a4 / t_a5) if (t_a4 and t_a5) else None,
            "fwd_bwd_overhead_eager": fb_eager,
            "fwd_bwd_overhead_compiled": fb_comp,
            "fwd_bwd_overhead_vs_T0": fb_best,
        })

    # 跨设备对照（同 kind, dtype, size 下 CPU vs CUDA）
    cross = []
    kinds_dt_sz = sorted({(r["kind"], r["dtype"], r["size"], r["size_label"]) for r in rows})
    for kind, dt, sz, slabel in kinds_dt_sz:
        dc = by_group.get((kind, "cpu", dt, sz, slabel), {})
        dg = by_group.get((kind, "cuda", dt, sz, slabel), {})
        if not dc or not dg:
            continue
        cpu_a1, _ = pick(dc, p_a1opt)
        gpu_a1, _ = pick(dg, p_a1opt)
        cpu_ad, cpu_adm = pick(dc, lambda m, r: m.startswith("A4") or m == "A4g-rev")
        gpu_ad, gpu_adm = pick(dg, p_ad)
        cross.append({
            "kind": kind, "dtype": dt, "size": sz, "size_label": slabel,
            "cpu_A1_opt_s": cpu_a1, "cuda_A1_opt_s": gpu_a1,
            "cpu_AD_best_s": cpu_ad, "cpu_AD_method": cpu_adm,
            "cuda_AD_best_s": gpu_ad, "cuda_AD_method": gpu_adm,
            "cuda_vs_cpu_A1_speedup": (cpu_a1 / gpu_a1) if (cpu_a1 and gpu_a1) else None,
            "cuda_AD_vs_cpu_AD_speedup": (cpu_ad / gpu_ad) if (cpu_ad and gpu_ad) else None,
            "cuda_AD_vs_cpu_A1_speedup": (cpu_a1 / gpu_ad) if (cpu_a1 and gpu_ad) else None,
            "reversal_gpu_slower_than_cpu_A1": bool(cpu_a1 and gpu_ad and gpu_ad > cpu_a1),
        })

    with open(os.path.join(outdir, "optimization_before_after.json"), "w") as f:
        json.dump({"case": case, "repo": repo, "sha": sha, "per_device": opt_records, "cross_device": cross},
                  f, indent=1, ensure_ascii=False)

    # 负面结果 / 异常统计
    neg = [r for r in rows if r["status"] not in ("OK", "EXTRAPOLATED")]
    ok_rows = [r for r in rows if r["status"] == "OK"]
    err_vals = [r["rel_err"] for r in ok_rows if r.get("rel_err") is not None and r["dtype"] == "fp64"]
    max_fp64_err = max(err_vals) if err_vals else None
    ref_bad = any(_ref_bad(v, k) for chk in (rec.meta.get("ref_check") or {}).values() for k, v in chk.items())
    fail64 = [r for r in rows if r["status"] == "FAIL_ACC" and r["dtype"] == "fp64"]
    core_fail = [r for r in fail64 if r["cls"] in ("primal", "analytic")]
    if ref_bad or not ok_rows or core_fail:
        headline = "HONEST-FAIL"
    elif fail64:
        headline = "DONE-WITH-NEGATIVE"
    else:
        headline = "DONE"

    # 生成 summary.md
    lines = [
        f"# {case} — {title or repo} ({lb['name']} {'CUDA / CPU' if lb['has_cpu'] else 'CUDA'} 实测)",
        "",
        f"- 仓库与固定提交：`{repo}` @ `{sha}`",
        f"- 评测框架：`{lb['harness']}` | 结论：`{headline}` | 总记录数：{len(rows)}（OK={len(ok_rows)}, 异常/负面={len(neg)}）",
        f"- FP64 全方法相对解析参考最大误差：`{max_fp64_err:.3e}`" if max_fp64_err is not None else "- FP64 最大误差：无 OK 记录",
        "",
        "## 摘要 / Abstract",
        f"本目录记录 `{case}` {lb['zh']}。"
        f"FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。",
        "",
        f"This directory contains hardware-measured A0–A5 benchmarks for `{case}` {lb['en']}. "
        f"FP64 is the primary verification line; FP32 is reported separately.",
        "",
    ]
    if notes:
        lines += ["## 案例说明", notes, ""]

    lines += ["## 1. 同设备 A0–A5 耗时与优化倍率", ""]
    lines += ["| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for o in opt_records:
        ad_r = f"{o['ad_time_ratio_vs_A1_opt']:.2f}x" if o["ad_time_ratio_vs_A1_opt"] else "—"
        ad_re = f"{o['ad_time_ratio_vs_A1_opt_eager']:.2f}x" if o["ad_time_ratio_vs_A1_opt_eager"] else "—"
        g43 = f"{o['a4_over_a3_gain']:.1f}x" if o["a4_over_a3_gain"] else "—"
        g54 = f"{o['a5_over_a4_gain']:.2f}x" if o["a5_over_a4_gain"] else "—"
        a1_tag = f" ({o['A1_opt_method']})" if o["A1_opt_method"] else ""
        lines.append(
            f"| {o['kind']} | {o['device']}/{o['dtype']} | {o['size_label']} | {_fmt_ms(o['T0_s'])} | "
            f"{_fmt_ms(o['T_A1_orig_s'])} | {_fmt_ms(o['T_A1_opt_s'])}{a1_tag} | {_fmt_ms(o['T_A2_s'])} | "
            f"{_fmt_ms(o['T_A3_s'])} | {_fmt_ms(o['T_A4_best_s'])} ({o['A4_best_method'] or '—'}) | "
            f"{_fmt_ms(o['T_A5_best_s'])} ({o['A5_best_method'] or '—'}) | {ad_r} | {ad_re} | {g43} | {g54} |"
        )

    scalar_recs = [o for o in opt_records if o["kind"].endswith("_scalar")]
    if scalar_recs:
        lines += ["", "### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`", ""]
        lines += ["| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for o in scalar_recs:
            fe = f"{o['fwd_bwd_overhead_eager']:.2f}x" if o["fwd_bwd_overhead_eager"] else "—"
            fc = f"{o['fwd_bwd_overhead_compiled']:.2f}x" if o["fwd_bwd_overhead_compiled"] else "—"
            lines.append(
                f"| {o['kind']} | {o['device']}/{o['dtype']} | {o['size_label']} | {_fmt_ms(o['T0_s'])} | "
                f"{_fmt_ms(o['T_A4_best_s'])} | {fe} | {_fmt_ms(o['T0_c_s'])} | "
                f"{_fmt_ms(o['T_A5_best_s'])} | {fc} |"
            )

    lines += ["", lb["cross"], ""]
    lines += ["| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in cross:
        lines.append(
            f"| {c['kind']} | {c['dtype']} | {c['size_label']} | {_fmt_ms(c['cpu_A1_opt_s'])} | "
            f"{_fmt_ms(c['cuda_A1_opt_s'])} | {_fmt_ratio(c['cpu_A1_opt_s'], c['cuda_A1_opt_s'])} | "
            f"{_fmt_ms(c['cpu_AD_best_s'])} | {_fmt_ms(c['cuda_AD_best_s'])} | "
            f"{_fmt_ratio(c['cpu_AD_best_s'], c['cuda_AD_best_s'])} | "
            f"{_fmt_ratio(c['cpu_A1_opt_s'], c['cuda_AD_best_s'])} | "
            f"{'YES(GPU更慢)' if c['reversal_gpu_slower_than_cpu_A1'] else 'no'} |"
        )

    lines += ["", "## 3. 数值一致性与负面结果边界", ""]
    ref_ck = rec.meta.get("ref_check") or {}
    n_ref_bad = sum(1 for chk in ref_ck.values() for k, v in chk.items() if _ref_bad(v, k))
    n_ref_regress = sum(1 for chk in ref_ck.values() for v in chk.values() if isinstance(v, str))
    lines.append(
        f"- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：{len(ref_ck)} 组，不合格 {n_ref_bad} 组"
        + ("（**不合格，结论不可用于该组**）" if n_ref_bad else "")
        + (f"；另 {n_ref_regress} 项仓内 AD 交叉核验因 torch 版本回归未能求值（`TORCH_REGRESS:*`，不计入不合格）" if n_ref_regress else "")
    )
    ac = rec.meta.get("accel_candidates") or {}
    if ac:
        lines.append(f"- 加速卡候选择优实测记录（共 {len(ac)} 组，按末档与首档展示，全量见 `results.json`）：")
        # 按 (kind, dtype, method) 分组，取首档与末档展示
        grouped = {}
        for tag, outs in ac.items():
            parts = tag.split("/")
            gk = (parts[0], parts[1], parts[-1]) if len(parts) >= 4 else (tag, "", "")
            grouped.setdefault(gk, []).append((tag, outs))
        lines += ["", "| slot | candidate | status | probe | setup | note |",
                  "|---|---|---|---:|---:|---|"]
        for gk, items in sorted(grouped.items()):
            picks = [items[0]] if len(items) == 1 else [items[0], items[-1]]
            for tag, outs in picks:
                for o in outs:
                    su = f"{o['setup_s']:.1f}s" if o.get("setup_s") is not None else "—"
                    lines.append(
                        f"| {tag} | {o['label']} | {o['status']} | {_fmt_ms(o.get('probe_s'))} | "
                        f"{su} | {(o.get('reason') or '')[:90]} |"
                    )
        lines.append("")
    cf = rec.meta.get("compile_failures") or []
    if cf:
        lines.append(f"- `torch.compile` 追踪/编译失败（工具链边界，去重后 {len(set(cf))} 条）：")
        for c in sorted(set(cf))[:30]:
            lines.append(f"  - {c}")
    if neg:
        for r in neg[:40]:
            lines.append(f"- `{r['kind']} {r['device']}/{r['dtype']} {r['size_label']} {r['method']}`: **{r['status']}** — {r.get('note') or ''}")
        if len(neg) > 40:
            lines.append(f"- （其余 {len(neg) - 40} 条见 `results.json`）")
    else:
        lines.append("- 本轮无 OOM / FAIL_ACC / UNSUPPORTED / TIMEOUT 记录。")

    lines += [
        "",
        "## 4. 一键复现命令",
        "```bash",
        repro_cmd,
        "```",
        "",
        "```text",
        "TEST_RESULT:",
        f"  case: {case}",
        f"  hardware: {lb['hw_id']}",
        f"  status: {headline}",
        f"  rows_total: {len(rows)}",
        f"  rows_ok: {len(ok_rows)}",
        f"  rows_negative: {len(neg)}",
        f"  compile_failures: {len(set(cf))}",
        f"  ref_check_failed: {n_ref_bad}",
        f"  fp64_fail_acc_rows: {len(fail64)}",
        f"  fp64_fail_acc_methods: {sorted({r['method'] for r in fail64}) if fail64 else 'none'}",
        f"  max_fp64_rel_err: {f'{max_fp64_err:.3e}' if max_fp64_err is not None else 'NA'}",
        "```",
        "",
    ]
    with open(os.path.join(outdir, "summary.md"), "w") as f:
        f.write("\n".join(lines))
    rec.write_checksums()
    return headline
