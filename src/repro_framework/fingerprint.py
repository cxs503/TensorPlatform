"""Environment fingerprint collection (acceptance A4).

Produces ``environment_fingerprint.json`` with at least the four required
fields:

* ``python_version`` — interpreter version
* ``numpy_version`` — numpy version
* ``cpu_arch`` — machine architecture (e.g. x86_64 / loongarch64)
* ``compile_flags`` — interpreter build/compile flags

plus supporting context (OS, CPU model, endianness, float format, thread
pins) so that cross-machine differences can be attributed.
"""
from __future__ import annotations

import json
import platform
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from .deterministic import THREAD_ENV


def _cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                key, _, value = line.partition(":")
                if key.strip() in ("model name", "Model", "model"):
                    return value.strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def _cpu_features() -> str:
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.lower().startswith("flags"):
                    return line.split(":", 1)[1].strip()[:4000]
    except OSError:
        pass
    return ""


def collect_fingerprint() -> Dict[str, Any]:
    """Collect the environment fingerprint for the current process."""
    import numpy as np

    compile_flags = {
        "sys_version": sys.version,
        "python_build": platform.python_build(),
        "platform_version": platform.version(),
        "sys_flags": {
            "debug": bool(sys.flags.debug),
            "optimize": int(sys.flags.optimize),
            "isolated": bool(sys.flags.isolated),
            "hash_randomization": bool(sys.flags.hash_randomization),
            "bytes_warning": bool(sys.flags.bytes_warning),
        },
        "float_format": struct.calcsize("<d"),
        "byteorder": sys.byteorder,
        "unicode_kind": getattr(sys, "unicode_kind", "unknown"),
    }
    return {
        "schema": "repro_framework.fingerprint/v1",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "hostname": platform.node(),
        # ── the four required fields (A4) ──
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "cpu_arch": platform.machine(),
        "compile_flags": compile_flags,
        # ── supporting context ──
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "cpu": {
            "model": _cpu_model(),
            "count": __import__("os").cpu_count(),
            "features": _cpu_features(),
        },
        "thread_pins": dict(THREAD_ENV),
        "platform_string": platform.platform(),
    }


def write_fingerprint(out_path: str | Path) -> Dict[str, Any]:
    """Collect and persist the fingerprint; returns the fingerprint dict."""
    fp = collect_fingerprint()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(fp, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return fp
