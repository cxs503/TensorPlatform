#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA unified evaluation harness (registry-level shared module, m31970).

Zero domain semantics: this module provides ONLY timing / device / memory /
metric / checksum infrastructure. No physics, no case-specific formulas, no
hard-coded domain names. Case adapters import this module and supply their own
workloads.

Disciplines enforced here (per ADNUM-SDAA-00 spec):
  * SDAA timing is always bracketed by torch.sdaa.synchronize() (no-op on CPU).
  * warmup + >=7 (recommended 10) independent timed rounds; reports median /
    mean / std / P10 / P50 / P90 + raw samples.
  * device-residency assertion: every measured output must live on the
    declared device; silent CPU fallback is detected and flagged, never
    silently accepted.
  * peak memory via torch.sdaa.max_memory_allocated() when available, else
    (None, caliber note) -- never a fabricated number.
  * A0-A5 metric definitions:
        AD time ratio      = T_AD / T_A1_opt
        AD speedup         = T_A1_opt / T_AD
        fwd/bwd overhead   = (T_f + T_b) / T_0   (scalar objective, 1st order)
    The 3x target applies ONLY to first-order fwd/bwd overhead of a scalar
    objective -- never to full local Jacobian/Hessian or sparse assembly.
  * SHA256SUMS.txt is generated, never hand-written.

Works on CPU (unit tests) and real SDAA (production runs). SDAA is never
treated as CUDA; no CPU fallback is mixed into SDAA timings.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import statistics
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "1.0"
METHODS = ("A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5")
MIN_ROUNDS = 7          # spec floor
RECOMMENDED_ROUNDS = 10
DEFAULT_WARMUP = 3


class DeviceResidencyError(RuntimeError):
    """Raised when a measured output is not on the declared device
    (silent CPU fallback or wrong device)."""


# ---------------------------------------------------------------------------
# device / synchronize
# ---------------------------------------------------------------------------

def device_type_of(device: str) -> str:
    """Normalize a device string to 'sdaa' / 'cpu' / other torch type."""
    d = str(device).lower()
    if d.startswith("sdaa"):
        return "sdaa"
    if d.startswith("cpu"):
        return "cpu"
    return d.split(":")[0]


def synchronize(device: str) -> None:
    """Synchronize the target device before/after each timed round.

    SDAA: torch.sdaa.synchronize(). CPU: no-op (host timing is already
    synchronous). Never substitutes a CPU sync for an SDAA sync.
    """
    t = device_type_of(device)
    if t == "sdaa":
        import torch
        torch.sdaa.synchronize()
    # cpu: nothing to do


def assert_sdaa_real(device: str = "sdaa:0") -> Dict[str, Any]:
    """Hard gate: the declared SDAA device must be a real, available device.

    Returns an info dict for provenance. Raises RuntimeError when the device
    is unavailable so that a CPU/simulator can never masquerade as SDAA.
    """
    import torch
    if not torch.sdaa.is_available():
        raise RuntimeError("torch.sdaa.is_available() is False -- refusing to "
                           "run an SDAA-labelled benchmark on a non-SDAA device")
    n = torch.sdaa.device_count()
    if n < 1:
        raise RuntimeError("torch.sdaa.device_count() == 0 -- no real SDAA card")
    idx = 0
    if ":" in str(device):
        idx = int(str(device).split(":", 1)[1])
    if idx >= n:
        raise RuntimeError(f"SDAA card index {idx} out of range (count={n})")
    return {
        "type": "sdaa",
        "card": idx,
        "device_count": n,
        "torch_version": torch.__version__,
        "torch_sdaa_version": getattr(torch.sdaa, "__version__", None),
    }


def assert_device_resident(tensors: Sequence[Any], expected_device: str,
                           label: str = "output") -> None:
    """Assert every tensor lives on the expected device type.

    Catches silent CPU fallback: if an op 'succeeds' but returns a CPU tensor
    while we declared SDAA, that is a residency violation, not a pass.
    """
    expected = device_type_of(expected_device)
    for i, t in enumerate(tensors):
        try:
            dev = str(t.device)
        except AttributeError:
            continue  # non-tensor payload (e.g. python float) -- not a residency claim
        if device_type_of(dev) != expected:
            raise DeviceResidencyError(
                f"{label}[{i}] device={dev} but declared device={expected_device} "
                f"(silent fallback suspected)")


# ---------------------------------------------------------------------------
# timing
# ---------------------------------------------------------------------------

@dataclass
class TimingStats:
    n: int
    warmup: int
    samples_ms: List[float]
    median_ms: float
    mean_ms: float
    std_ms: float
    p10_ms: float
    p50_ms: float
    p90_ms: float
    synchronize: str = "torch.sdaa.synchronize()"

    @classmethod
    def from_samples(cls, samples_ms: List[float], warmup: int,
                     synchronize: str = "torch.sdaa.synchronize()") -> "TimingStats":
        if len(samples_ms) < MIN_ROUNDS:
            raise ValueError(f"need >= {MIN_ROUNDS} timed rounds, got {len(samples_ms)}")
        s = sorted(samples_ms)
        return cls(
            n=len(s), warmup=warmup, samples_ms=list(samples_ms),
            median_ms=float(statistics.median(s)),
            mean_ms=float(statistics.fmean(s)),
            std_ms=float(statistics.stdev(s)) if len(s) > 1 else 0.0,
            p10_ms=_percentile(s, 10.0),
            p50_ms=_percentile(s, 50.0),
            p90_ms=_percentile(s, 90.0),
            synchronize=synchronize,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _percentile(sorted_vals: List[float], q: float) -> float:
    """Linear-interpolation percentile (numpy 'linear' method), pure python."""
    if not sorted_vals:
        raise ValueError("empty sample list")
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * (q / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def timed(fn: Callable[[], Any], device: str, warmup: int = DEFAULT_WARMUP,
          rounds: int = RECOMMENDED_ROUNDS,
          check_outputs: Optional[Sequence[Any]] = None) -> Tuple[TimingStats, Any]:
    """Time fn() on `device` with warmup + independent synchronized rounds.

    Each round: synchronize -> t0 -> fn() -> synchronize -> t1.
    If check_outputs is a callable returning the tensors to verify, residency
    is asserted every round (silent fallback cannot hide in one lucky round).
    Returns (stats, last_result).
    """
    if rounds < MIN_ROUNDS:
        raise ValueError(f"rounds must be >= {MIN_ROUNDS} (spec floor), got {rounds}")
    sync_name = "torch.sdaa.synchronize()" if device_type_of(device) == "sdaa" else "cpu(no-op)"
    synchronize(device)
    last = None
    for _ in range(max(0, warmup)):
        last = fn()
    samples: List[float] = []
    for _ in range(rounds):
        synchronize(device)
        t0 = time.perf_counter()
        last = fn()
        synchronize(device)
        samples.append((time.perf_counter() - t0) * 1000.0)
        if check_outputs is not None:
            outs = check_outputs()
            if outs is not None:
                assert_device_resident(outs, device, label="timed-output")
    return TimingStats.from_samples(samples, warmup=warmup, synchronize=sync_name), last


# ---------------------------------------------------------------------------
# memory
# ---------------------------------------------------------------------------

def peak_memory(device: str) -> Tuple[Optional[int], str]:
    """Peak memory for the device.

    SDAA: torch.sdaa.max_memory_allocated() after reset_peak_memory_stats().
    CPU:  not reliably measurable here -> (None, caliber note).
    Never fabricates a number.
    """
    t = device_type_of(device)
    if t == "sdaa":
        import torch
        try:
            torch.sdaa.reset_peak_memory_stats()
            return None, "call peak_memory_after(fn) to capture; pre-reset value is None"
        except Exception as e:  # pragma: no cover - depends on runtime build
            return None, f"torch.sdaa peak-memory API unavailable: {e!r}"
    return None, "CPU peak RSS not captured by harness (use /proc or resource module in adapter)"


def peak_memory_after(fn: Callable[[], Any], device: str) -> Tuple[Any, Optional[int], str]:
    """Run fn() once on device, return (result, peak_bytes, caliber)."""
    t = device_type_of(device)
    if t != "sdaa":
        return fn(), None, "CPU: peak memory not captured by harness"
    import torch
    torch.sdaa.reset_peak_memory_stats()
    synchronize(device)
    out = fn()
    synchronize(device)
    try:
        peak = int(torch.sdaa.max_memory_allocated())
        return out, peak, "torch.sdaa.max_memory_allocated() after reset, post-sync"
    except Exception as e:  # pragma: no cover
        return out, None, f"peak memory API failed: {e!r}"


# ---------------------------------------------------------------------------
# A0-A5 metrics
# ---------------------------------------------------------------------------

def _med(stats) -> Optional[float]:
    """Accept TimingStats or its .to_dict() form."""
    if stats is None:
        return None
    if isinstance(stats, dict):
        return stats.get("median_ms")
    return stats.median_ms


def compute_metrics(t_a1_opt: Optional[TimingStats],
                   t_ad: Optional[TimingStats],
                   t_f: Optional[TimingStats] = None,
                   t_b: Optional[TimingStats] = None,
                   t0: Optional[TimingStats] = None) -> Dict[str, Optional[float]]:
    """Compute the three strictly-separated metrics (median basis).

    ad_time_ratio        = T_AD / T_A1_opt
    ad_speedup           = T_A1_opt / T_AD
    fwd_bwd_overhead     = (T_f + T_b) / T_0   (scalar objective, 1st order only)

    Any missing input -> None (never 0.0, never a fabricated ratio).
    """
    m_ad, m_opt = _med(t_ad), _med(t_a1_opt)
    ad_time_ratio = (m_ad / m_opt) if (m_ad is not None and m_opt) else None
    ad_speedup = (m_opt / m_ad) if (m_opt is not None and m_ad) else None
    mf, mb, m0 = _med(t_f), _med(t_b), _med(t0)
    if mf is not None and mb is not None and m0:
        fwd_bwd = (mf + mb) / m0
    else:
        fwd_bwd = None
    return {
        "ad_time_ratio": ad_time_ratio,
        "ad_speedup": ad_speedup,
        "fwd_bwd_overhead_ratio": fwd_bwd,
    }


# ---------------------------------------------------------------------------
# results assembly + minimal schema validation
# ---------------------------------------------------------------------------

def build_results(case_id: str, repo: str, issue: str, sha: str, scope: str,
                  device: Dict[str, Any], methods: List[Dict[str, Any]],
                  metrics: Dict[str, Optional[float]], numerical: Dict[str, Any],
                  verdict: str, provenance: Dict[str, Any],
                  scope_note: str = "", workload: Optional[Dict[str, Any]] = None,
                  negative_results: Optional[List[str]] = None,
                  performance: Optional[Dict[str, Any]] = None,
                  resources: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Assemble a results dict conforming to schema_results.json."""
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("sha must be 40 lowercase hex chars")
    if scope not in ("local_operator", "reference_model", "full_solver"):
        raise ValueError(f"scope must be one of the legend values, got {scope!r}")
    if verdict not in ("PASS", "FAIL", "BLOCKED", "NOT_RUN"):
        raise ValueError(f"verdict must be PASS/FAIL/BLOCKED/NOT_RUN, got {verdict!r}")
    for m in methods:
        if m.get("method") not in METHODS:
            raise ValueError(f"unknown method {m.get('method')!r}; allowed {METHODS}")
        if not m.get("applicable", True) and not m.get("not_applicable_reason"):
            raise ValueError("non-applicable method must carry not_applicable_reason")
        m.setdefault("timing", None)
    return {
        "schema_version": SCHEMA_VERSION,
        "case_id": case_id,
        "repo": repo,
        "issue": issue,
        "sha": sha,
        "scope": scope,
        "scope_note": scope_note,
        "device": device,
        "workload": workload,
        "methods": methods,
        "metrics": metrics,
        "numerical": numerical,
        "performance": performance or {},
        "resources": resources or {},
        "verdict": verdict,
        "negative_results": negative_results or [],
        "provenance": provenance,
    }


def _check_type(value: Any, spec: Any) -> List[str]:
    """Minimal type check for our schema subset (type / const / enum)."""
    errs: List[str] = []
    if isinstance(spec, list):
        if not any(_check_type(value, s) == [] for s in spec):
            errs.append(f"value {value!r} matches none of {spec}")
        return errs
    if spec == "object":
        if not isinstance(value, dict):
            errs.append(f"expected object, got {type(value).__name__}")
    elif spec == "array":
        if not isinstance(value, list):
            errs.append(f"expected array, got {type(value).__name__}")
    elif spec == "string":
        if not isinstance(value, str):
            errs.append(f"expected string, got {type(value).__name__}")
    elif spec == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            errs.append(f"expected number, got {value!r}")
    elif spec == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            errs.append(f"expected integer, got {value!r}")
    elif spec == "boolean":
        if not isinstance(value, bool):
            errs.append(f"expected boolean, got {value!r}")
    elif spec == "null":
        if value is not None:
            errs.append(f"expected null, got {value!r}")
    return errs


def validate_results(results: Dict[str, Any],
                     schema_path: Optional[str] = None) -> List[str]:
    """Validate a results dict against schema_results.json.

    Implements the subset of JSON Schema used by our schema: required,
    properties, type (incl. unions), const, enum, pattern, minimum,
    minItems, items, minProperties-free. Returns a list of error strings
    (empty = valid). No third-party dependency.
    """
    if schema_path is None:
        schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "schema_results.json")
    with open(schema_path, "r", encoding="utf-8") as f:
        schema = json.load(f)
    return _validate_node(results, schema, "$")


def _validate_node(value: Any, schema: Dict[str, Any], path: str) -> List[str]:
    errs: List[str] = []
    if "const" in schema:
        if value != schema["const"]:
            errs.append(f"{path}: expected const {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} not in enum {schema['enum']}")
    if "type" in schema:
        errs += [f"{path}: {e}" for e in _check_type(value, schema["type"])]
        if errs:
            return errs  # type mismatch makes deeper checks meaningless
    if isinstance(value, str) and "pattern" in schema:
        import re
        if not re.search(schema["pattern"], value):
            errs.append(f"{path}: {value!r} does not match pattern {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{path}: {value} > maximum {schema['maximum']}")
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errs.append(f"{path}: missing required property {req!r}")
        props = schema.get("properties", {})
        for k, sub in props.items():
            if k in value and value[k] is not None:
                errs += _validate_node(value[k], sub, f"{path}.{k}")
        if isinstance(value.get("methods"), list):
            pass  # handled below via items
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errs.append(f"{path}: {len(value)} items < minItems {schema['minItems']}")
        items = schema.get("items")
        if isinstance(items, dict):
            for i, v in enumerate(value):
                errs += _validate_node(v, items, f"{path}[{i}]")
    return errs


# ---------------------------------------------------------------------------
# SHA256SUMS
# ---------------------------------------------------------------------------

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_sha256sums(directory: str, out_name: str = "SHA256SUMS.txt",
                     exclude: Sequence[str] = ("SHA256SUMS.txt",)) -> str:
    """Generate SHA256SUMS.txt for all regular files in `directory`
    (recursive, sorted, relative paths). Returns the output path."""
    out_path = os.path.join(directory, out_name)
    lines: List[str] = []
    for root, dirs, files in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            if name in exclude:
                continue
            full = os.path.join(root, name)
            if not os.path.isfile(full) or os.path.islink(full):
                continue
            rel = os.path.relpath(full, directory)
            lines.append(f"{sha256_file(full)}  {rel}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out_path


# ---------------------------------------------------------------------------
# operator probe helper (used by probe_sdaa_ad_ops.py)
# ---------------------------------------------------------------------------

def _tensors_of(out: Any) -> List[Any]:
    if isinstance(out, (tuple, list)):
        return [x for x in out if hasattr(x, "device")]
    if hasattr(out, "device"):
        return [out]
    return []


def probe_op(name: str, fn: Callable[[], Any], device: str,
             rounds: int = RECOMMENDED_ROUNDS,
             warmup: int = 2) -> Dict[str, Any]:
    """Probe one operator on `device`: availability, residency, latency, errors.

    Residency mismatches are DATA, not exceptions: a 'successful' op that
    returns a CPU tensor while SDAA was declared is recorded as
    silent_cpu_fallback=True (status stays RUN with timing), so the ops
    matrix can show exactly which ops silently fall back.

    Record fields:
      status: RUN | ERROR
      out_device: device of first tensor output (None if no tensor output)
      device_mismatch: output device type != declared device type
      silent_cpu_fallback: declared sdaa but output on cpu
      timing: TimingStats dict (only when status == RUN)
      error / error_head: truncated traceback (only when status == ERROR)
    """
    import traceback
    rec: Dict[str, Any] = {"op": name, "status": "RUN", "out_device": None,
                           "device_mismatch": False, "silent_cpu_fallback": False,
                           "timing": None, "error": None}
    try:
        sync_name = ("torch.sdaa.synchronize()" if device_type_of(device) == "sdaa"
                     else "cpu(no-op)")
        declared = device_type_of(device)
        synchronize(device)
        out: Any = None
        for _ in range(max(0, warmup)):
            out = fn()
        samples: List[float] = []
        for _ in range(rounds):
            synchronize(device)
            t0 = time.perf_counter()
            out = fn()
            synchronize(device)
            samples.append((time.perf_counter() - t0) * 1000.0)
            for t in _tensors_of(out):
                if device_type_of(str(t.device)) != declared:
                    rec["device_mismatch"] = True
                    if declared == "sdaa" and device_type_of(str(t.device)) == "cpu":
                        rec["silent_cpu_fallback"] = True
        rec["timing"] = TimingStats.from_samples(
            samples, warmup=warmup, synchronize=sync_name).to_dict()
        tensors = _tensors_of(out)
        if tensors:
            rec["out_device"] = str(tensors[0].device)
        return rec
    except Exception as e:  # noqa: BLE001 - probe must record, not crash
        rec["status"] = "ERROR"
        rec["error"] = traceback.format_exc(limit=8)[-4000:]
        rec["error_head"] = repr(e)[:500]
        return rec


def env_baseline(device: str = "sdaa:0") -> Dict[str, Any]:
    """Collect environment baseline for sdaa_env_baseline.json."""
    import platform
    import torch
    info: Dict[str, Any] = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "torch_version": torch.__version__,
    }
    try:
        import torch_sdaa  # type: ignore
        info["torch_sdaa_version"] = getattr(torch_sdaa, "__version__", None)
    except Exception as e:
        info["torch_sdaa_version"] = None
        info["torch_sdaa_import_error"] = repr(e)
    try:
        info["sdaa_available"] = bool(torch.sdaa.is_available())
        info["sdaa_device_count"] = int(torch.sdaa.device_count())
        info["sdaa_name"] = torch.sdaa.get_device_name(0)
    except Exception as e:
        info["sdaa_available"] = False
        info["sdaa_probe_error"] = repr(e)
    try:
        import numpy
        info["numpy_version"] = numpy.__version__
    except Exception:
        info["numpy_version"] = None
    try:
        import scipy
        info["scipy_version"] = scipy.__version__
    except Exception:
        info["scipy_version"] = None
    # FP64/FP32 native support: allocate on device and round-trip
    for dt, key in ((torch.float64, "fp64"), (torch.float32, "fp32")):
        try:
            x = torch.arange(8, dtype=dt, device=device)
            y = (x * 2.0 + 1.0).cpu()
            ok = bool(torch.allclose(y, torch.arange(8, dtype=dt) * 2.0 + 1.0))
            info[f"{key}_native"] = ok
            info[f"{key}_out_device"] = str((x * 2.0).device)
        except Exception as e:
            info[f"{key}_native"] = False
            info[f"{key}_error"] = repr(e)[:300]
    return info
