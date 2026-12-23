"""Trap-entry validity audit with resolution probes.

A trap entry is a dated bullet inside the KNOWN_TRAPS section of the
cold-start package::

    - 2026-11-03 <text>

Validity is *re-derived on every run* (computed state, never a stored
mutation): a registered resolution probe that PASSES means the condition
that made the trap dangerous no longer holds, so the entry is downgraded
VALID -> STALE. The entry text itself is never deleted or rewritten
(append-only discipline); the downgrade lives in the audit artefact and in
suggested diff notes only.

Probe types (all read-only):

* ``endpoint_exists``  GET url returns 2xx/3xx
* ``file_exists``      path exists
* ``file_absent``      path does not exist
* ``command_ok``       subprocess exits 0 (bounded timeout)
* ``pattern_absent``   regex absent from every file matching a glob
                       (the glob must match at least ``min_files`` files,
                       otherwise the probe is inconclusive and fails)

Registry: a JSON object mapping trap key -> probe spec. The trap key is
``sha256("<date>|<text>")[:12]`` so lookups are stable across re-wraps of
the bullet text layout but not across text edits (an edited trap is a new
trap and must be re-audited).
"""
from __future__ import annotations

import glob as _glob
import hashlib
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

TRAP_RE = re.compile(r"^-\s+(\d{4}-\d{2}-\d{2})\s+(.+)$")
SECTION_RE = re.compile(r"^##\s+KNOWN_TRAPS", re.I)
HEADING_RE = re.compile(r"^##\s+")


def trap_key(date: str, text: str) -> str:
    """Stable 12-hex key of a trap entry."""
    return hashlib.sha256(f"{date}|{text}".encode("utf-8")).hexdigest()[:12]


def parse_traps(bootstrap_text: str) -> list[dict]:
    """Parse trap bullets from the KNOWN_TRAPS section (or [] if absent)."""
    lines = bootstrap_text.splitlines()
    traps: list[dict] = []
    in_section = False
    for line in lines:
        if SECTION_RE.match(line.strip()):
            in_section = True
            continue
        if in_section and HEADING_RE.match(line.strip()):
            break
        if not in_section:
            continue
        m = TRAP_RE.match(line.strip())
        if m:
            date, text = m.group(1), m.group(2).strip()
            traps.append({"key": trap_key(date, text), "date": date, "text": text})
    return traps


def run_probe(spec: dict, timeout: float = 15.0) -> bool:
    """Execute one resolution probe; True = trap condition resolved."""
    ptype = spec.get("type")
    try:
        if ptype == "endpoint_exists":
            req = urllib.request.Request(spec["url"], method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return 200 <= resp.status < 400
        if ptype == "file_exists":
            return Path(spec["path"]).exists()
        if ptype == "file_absent":
            return not Path(spec["path"]).exists()
        if ptype == "command_ok":
            proc = subprocess.run(
                spec["cmd"], shell=True, capture_output=True,
                timeout=spec.get("timeout", timeout),
            )
            return proc.returncode == 0
        if ptype == "pattern_absent":
            files = _glob.glob(spec["glob"], recursive=True)
            if len(files) < int(spec.get("min_files", 1)):
                return False  # inconclusive: nothing to scan
            rx = re.compile(spec["pattern"])
            for f in files:
                try:
                    if rx.search(Path(f).read_text(encoding="utf-8", errors="replace")):
                        return False
                except OSError:
                    return False
            return True
    except (urllib.error.URLError, OSError, subprocess.TimeoutExpired,
            ValueError, KeyError) as exc:
        return False
    return False  # unknown probe type: never claim resolution


def audit_traps(traps: list[dict], registry: Optional[dict]) -> list[dict]:
    """Audit every trap against the probe registry.

    Statuses:

    * ``STALE``         probe registered and passed (downgrade; text kept)
    * ``VALID``         probe registered and failed (trap still live)
    * ``PROBE_MISSING`` no probe registered (audit gap; no downgrade)
    """
    registry = registry or {}
    out = []
    for trap in traps:
        spec = registry.get(trap["key"])
        if spec is None:
            status, result = "PROBE_MISSING", None
        else:
            result = run_probe(spec)
            status = "STALE" if result else "VALID"
        out.append({
            "key": trap["key"],
            "date": trap["date"],
            "text": trap["text"],
            "probe": spec,
            "probe_result": result,
            "status": status,
        })
    return out
