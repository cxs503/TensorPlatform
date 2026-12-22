"""Environment fingerprint for capability evidence (m34605).

A fingerprint is a JSON-serializable dict describing *the world in which a
capability was verified*:

    {
      "python": "3.11.6",
      "platform": "linux-x86_64",
      "deps": {"numpy": "1.26.0", ...},
      "code_sha256": "<sha256 over the verification case source files>",
    }

The engine never trusts a capability's self-reported freshness. At scan time
it recomputes the fingerprint from the *current* world and diffs it against
the one recorded at verification time. Any mismatch is a decay trigger:

- ``code_sha256`` mismatch      -> ``code_change``
- ``deps`` version mismatch     -> ``dependency_update``
- ``python``/``platform`` diff  -> ``environment_drift``

The code part is per-capability (each record lists its own ``code_files``);
the environment part is global and supplied by an injectable provider so
tests can simulate dependency upgrades / environment drift deterministically.
"""
from __future__ import annotations

import hashlib
import importlib.metadata as _md
import platform
import sys
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Union

Fingerprint = Dict[str, object]
EnvProvider = Callable[[], Fingerprint]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Union[str, Path]) -> str:
    return sha256_bytes(Path(path).read_bytes())


def code_hash(code_files: Iterable[Union[str, Path]]) -> str:
    """Stable sha256 over an ordered set of source files (name + content).

    Missing files hash as ``<missing>`` so a deleted case file is detectable
    instead of silently changing the hash basis.
    """
    h = hashlib.sha256()
    for f in sorted(str(p) for p in code_files):
        p = Path(f)
        h.update(p.name.encode("utf-8"))
        h.update(b"\x00")
        if p.exists():
            h.update(p.read_bytes())
        else:
            h.update(b"<missing>")
        h.update(b"\x00")
    return h.hexdigest()


def dep_versions(names: Iterable[str]) -> Dict[str, str]:
    """Installed versions of the declared dependencies (``unknown`` if absent)."""
    out: Dict[str, str] = {}
    for n in names:
        try:
            out[n] = _md.version(n)
        except Exception:
            out[n] = "unknown"
    return out


def default_env_provider(
    deps: Iterable[str] = (),
) -> EnvProvider:
    """Provider reading the *real* environment (python / platform / deps).

    ``code_sha256`` is intentionally NOT part of the provider output — it is
    per-capability and merged in by the engine at scan time.
    """
    dep_names = list(deps)

    def _provider() -> Fingerprint:
        return {
            "python": sys.version.split()[0],
            "platform": f"{sys.platform}-{platform.machine()}",
            "deps": dep_versions(dep_names),
        }

    return _provider


def diff_fingerprints(
    registered: Mapping[str, object],
    current: Mapping[str, object],
) -> Dict[str, List[str]]:
    """Classify registered-vs-current fingerprint mismatches into trigger buckets.

    Returns ``{"code_change": [...], "dependency_update": [...],
    "environment_drift": [...]}`` where each value is a list of human-readable
    diff strings (empty list = no mismatch in that bucket).
    """
    out: Dict[str, List[str]] = {
        "code_change": [],
        "dependency_update": [],
        "environment_drift": [],
    }

    reg_code = registered.get("code_sha256")
    cur_code = current.get("code_sha256")
    if reg_code is not None and cur_code is not None and reg_code != cur_code:
        out["code_change"].append(
            f"code_sha256 {str(reg_code)[:12]}... -> {str(cur_code)[:12]}..."
        )

    reg_deps = dict(registered.get("deps") or {})
    cur_deps = dict(current.get("deps") or {})
    for name in sorted(set(reg_deps) | set(cur_deps)):
        r, c = reg_deps.get(name), cur_deps.get(name)
        if r != c:
            out["dependency_update"].append(f"dep {name}: {r} -> {c}")

    for key in ("python", "platform"):
        r, c = registered.get(key), current.get(key)
        if r is not None and c is not None and r != c:
            out["environment_drift"].append(f"{key}: {r} -> {c}")

    return out


def merge_code_hash(env_fp: Mapping[str, object], code_sha256: Optional[str]) -> Fingerprint:
    """Merge the per-capability code hash into an environment fingerprint."""
    fp: Fingerprint = dict(env_fp)
    fp["code_sha256"] = code_sha256
    return fp
