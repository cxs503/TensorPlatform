"""Rerun determinism gate for the capability evidence chain.

A gate that *any* execution evidence used to grant or maintain a capability
level must pass: the underlying test is rerun ``K=5`` times independently and
the results must be stable.  A test whose reruns are not stable is **flaky**;
it is automatically quarantined and the capability level it supports is
downgraded to ``WITHHELD(UNSTABLE_TEST)``.

Design constraints
------------------
* **Zero domain semantics.**  The gate knows nothing about ships, physics or any
  specific solver.  It operates on opaque, JSON-serialisable result payloads and
  a pluggable *runner* callable (a zero-arg function that performs one
  independent run).  Every test identity is a synthetic string.
* **Content-addressed.**  The gate verdict is hashed (``gate_digest``) exactly
  like the sibling evidence chain in
  :mod:`backend.services.capability_governance.grading`, so a tampered verdict
  is detectable by :func:`validate_gate_chain`.
* **Deterministic gate.**  The gate itself never uses wall-clock randomness; the
  only time field is an injectable ``produced_at`` (defaults to UTC now).  This
  is what lets the *test suite of the gate* be reproducible even though it
  exercises flaky behaviour.

Machine-verifiable criteria (asserted in ``tests/test_gate.py``)
-----------------------------------------------------------------
* **AC1**  K=5 rerun result consistency ``> 95%`` for deterministic evidence.
* **AC2**  flaky-test auto-quarantine accuracy ``= 100%`` (every flaky test is
  quarantined, no deterministic test is).
* **AC3**  ``WITHHELD(UNSTABLE_TEST)`` downgrade accuracy ``= 100%`` (every
  flaky test's supported level is downgraded, no deterministic test's is).

Consistency metric
------------------
Each of the ``K`` runs is reduced to a *signature* (a sha256 of the canonical
JSON of the payload in ``exact`` mode, or of a tolerance-bucketed payload in
``tolerance`` mode).  ``consistency`` is the fraction of runs that share the
most frequent signature (the *mode*).  With ``K=5`` the attainable values are
``{1.0, 0.8, 0.6, 0.4, 0.2}``, so the ``> 0.95`` threshold is equivalent to
"all five reruns must agree" -- the strict, physically meaningful reading of a
*determinism* gate.  A run that raises is signed ``ERROR::<type>: <msg>`` and
therefore counts as a deviation from any passing run.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

SCHEMA = "rerun-determinism-gate/1.0"
UNSTABLE_LEVEL = "WITHHELD(UNSTABLE_TEST)"
DEFAULT_K = 5
DEFAULT_THRESHOLD = 0.95
LEVELS = ("REAL", "WITHHELD", "MOCK", "STUB", "NOT_SUPPORTED", UNSTABLE_LEVEL)


# ---------------------------------------------------------------------------
# digests / canonicalisation
# ---------------------------------------------------------------------------


def canonical_json(obj: Any) -> str:
    """Canonical JSON (sorted keys, compact separators) -- stable across runs."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest_of(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def _is_sha256(value: Any) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value)
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# signatures
# ---------------------------------------------------------------------------


def _round_significant(v: float, rel_tol: float) -> float:
    """Round ``v`` to the number of significant digits implied by ``rel_tol``.

    ``rel_tol=1e-3`` keeps 3 significant digits.  Values that differ by less
    than the tolerance land in the same bucket, so they share a signature.
    """
    if v == 0.0:
        return 0.0
    digits = max(0, int(-math.floor(math.log10(rel_tol))))
    if digits <= 0:
        return round(v)
    mag = math.floor(math.log10(abs(v)))
    return round(v, digits - int(mag) - 1)


def _bucket_payload(value: Any, rel_tol: float) -> Any:
    def walk(x: Any) -> Any:
        if isinstance(x, bool):
            return x
        if isinstance(x, (int, float)):
            return _round_significant(float(x), rel_tol)
        if isinstance(x, Mapping):
            return {k: walk(x[k]) for k in sorted(x)}
        if isinstance(x, (list, tuple)):
            return [walk(v) for v in x]
        return x

    return walk(value)


def signature_of(payload: Any, mode: str = "exact", rel_tol: float = 1e-9) -> str:
    """Reduce one result payload to a stable signature string.

    ``exact`` mode: two payloads are consistent iff they are bit-identical
    (canonical-JSON sha256).  ``tolerance`` mode: numeric leaves are first
    bucketed to the significant digits implied by ``rel_tol``.
    """
    if mode == "exact":
        return digest_of(payload)
    if mode == "tolerance":
        return digest_of(_bucket_payload(payload, rel_tol))
    raise ValueError(f"unknown signature mode '{mode}' (expected 'exact'|'tolerance')")


# ---------------------------------------------------------------------------
# verdict model
# ---------------------------------------------------------------------------


@dataclass
class GateVerdict:
    """The gate's decision for one piece of execution evidence."""

    test_id: str
    k: int
    threshold: float
    mode: str
    runs: List[Dict[str, Any]] = field(default_factory=list)
    n_consistent: int = 0
    consistency: float = 0.0
    deterministic: bool = False
    quarantined: bool = False
    prior_level: Optional[str] = None
    decided_level: Optional[str] = None
    downgraded: bool = False
    reason: str = ""
    produced_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "test_id": self.test_id,
            "k": self.k,
            "threshold": self.threshold,
            "mode": self.mode,
            "runs": self.runs,
            "n_consistent": self.n_consistent,
            "consistency": self.consistency,
            "deterministic": self.deterministic,
            "quarantined": self.quarantined,
            "prior_level": self.prior_level,
            "decided_level": self.decided_level,
            "downgraded": self.downgraded,
            "reason": self.reason,
            "produced_at": self.produced_at,
        }


# ---------------------------------------------------------------------------
# quarantine registry
# ---------------------------------------------------------------------------


class QuarantineRegistry:
    """Persistent registry of quarantined (flaky) tests.

    In-memory by default; when constructed with a ``path`` the registry is
    loaded on start and saved on every mutation, so the quarantine survives
    across gate invocations (the "auto-quarantine" is durable, not advisory).
    """

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = Path(path) if path is not None else None
        self._entries: Dict[str, Dict[str, Any]] = {}
        if self._path is not None and self._path.is_file():
            self.load()

    # -- mutation ----------------------------------------------------------
    def add(self, test_id: str, *, reason: str, consistency: float, k: int,
            produced_at: Optional[str] = None) -> None:
        self._entries[test_id] = {
            "test_id": test_id,
            "quarantined_at": produced_at or _now(),
            "reason": reason,
            "consistency": consistency,
            "k": k,
            "level": UNSTABLE_LEVEL,
        }
        self._save()

    def remove(self, test_id: str) -> bool:
        if test_id in self._entries:
            del self._entries[test_id]
            self._save()
            return True
        return False

    # -- query -------------------------------------------------------------
    def is_quarantined(self, test_id: str) -> bool:
        return test_id in self._entries

    def entries(self) -> Dict[str, Dict[str, Any]]:
        return dict(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    # -- persistence -------------------------------------------------------
    def save(self) -> None:
        self._save()

    def load(self) -> None:
        if self._path is None or not self._path.is_file():
            return
        with open(self._path, "r", encoding="utf-8") as fh:
            self._entries = json.load(fh)

    def _save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as fh:
            json.dump(self._entries, fh, indent=2, sort_keys=True)
            fh.write("\n")


# ---------------------------------------------------------------------------
# the gate
# ---------------------------------------------------------------------------


def run_gate(
    runner: Callable[[], Any],
    *,
    test_id: str,
    k: int = DEFAULT_K,
    threshold: float = DEFAULT_THRESHOLD,
    mode: str = "exact",
    rel_tol: float = 1e-9,
    prior_level: Optional[str] = None,
    quarantine: Optional[QuarantineRegistry] = None,
    produced_at: Optional[str] = None,
) -> GateVerdict:
    """Rerun ``runner`` ``k`` times independently and grade determinism.

    Parameters
    ----------
    runner:
        Zero-arg callable performing ONE independent run; returns a
        JSON-serialisable payload.  Raising marks that run as a deviation.
    test_id:
        Synthetic identity of the evidence (no domain words).
    k:
        Number of independent reruns (default 5).
    threshold:
        Minimum consistency fraction to be considered deterministic (default
        0.95).  The gate passes only when ``consistency > threshold``.
    mode:
        ``exact`` (bit-identical) or ``tolerance`` (numeric bucketing).
    prior_level:
        The capability level this evidence currently supports.  Maintained when
        the test is deterministic; downgraded to ``UNSTABLE_LEVEL`` when flaky.
    quarantine:
        Optional registry; flaky tests are added, deterministic tests removed.
    """
    if k < 1:
        raise ValueError("k must be >= 1")
    if not (0.0 < threshold <= 1.0):
        raise ValueError("threshold must be in (0, 1]")

    runs: List[Dict[str, Any]] = []
    for i in range(k):
        try:
            payload = runner()
            ok, err = True, None
        except Exception as exc:  # noqa: BLE001 - a failing run is a deviation
            payload, ok, err = None, False, f"{type(exc).__name__}: {exc}"
        sig = (
            signature_of(payload, mode=mode, rel_tol=rel_tol)
            if ok
            else f"ERROR::{err}"
        )
        runs.append({"index": i, "ok": ok, "error": err, "signature": sig})

    counts = Counter(r["signature"] for r in runs)
    # deterministic tie-break: highest count, then lexicographically smallest sig
    mode_sig = min(counts, key=lambda s: (-counts[s], s))
    n_consistent = counts[mode_sig]
    consistency = n_consistent / k
    deterministic = consistency > threshold
    produced = produced_at or _now()

    if deterministic:
        quarantined = False
        downgraded = False
        decided_level = prior_level
        reason = (
            f"K={k} reruns stable: consistency={consistency:.4f} > "
            f"threshold={threshold}; level maintained"
        )
        if quarantine is not None:
            quarantine.remove(test_id)  # reinstate if previously quarantined
    else:
        quarantined = True
        downgraded = prior_level is not None and prior_level != UNSTABLE_LEVEL
        decided_level = UNSTABLE_LEVEL
        reason = (
            f"K={k} reruns unstable: consistency={consistency:.4f} <= "
            f"threshold={threshold}; quarantined, level -> {UNSTABLE_LEVEL}"
        )
        if quarantine is not None:
            quarantine.add(
                test_id, reason=reason, consistency=consistency, k=k,
                produced_at=produced,
            )

    return GateVerdict(
        test_id=test_id,
        k=k,
        threshold=threshold,
        mode=mode,
        runs=runs,
        n_consistent=n_consistent,
        consistency=consistency,
        deterministic=deterministic,
        quarantined=quarantined,
        prior_level=prior_level,
        decided_level=decided_level,
        downgraded=downgraded,
        reason=reason,
        produced_at=produced,
    )


# ---------------------------------------------------------------------------
# evidence-chain artefact (content-addressed, like grading.build_chain)
# ---------------------------------------------------------------------------


def build_gate_chain(
    verdict: GateVerdict,
    *,
    mission_id: int,
    runner_source_sha256: str,
    produced_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble (and content-address) the gate verdict as an evidence chain."""
    body: Dict[str, Any] = {
        "schema": SCHEMA,
        "test_id": verdict.test_id,
        "mission_id": mission_id,
        "k": verdict.k,
        "threshold": verdict.threshold,
        "mode": verdict.mode,
        "runs": verdict.runs,
        "n_consistent": verdict.n_consistent,
        "consistency": verdict.consistency,
        "deterministic": verdict.deterministic,
        "quarantined": verdict.quarantined,
        "prior_level": verdict.prior_level,
        "decided_level": verdict.decided_level,
        "downgraded": verdict.downgraded,
        "reason": verdict.reason,
        "provenance": {"runner_source_sha256": runner_source_sha256},
        "produced_at": produced_at or verdict.produced_at,
    }
    body["gate_digest"] = digest_of(body)
    return body


def validate_gate_chain(chain: Mapping[str, Any]) -> Dict[str, Any]:
    """Structural + content validation.  Never mutates, never repairs."""
    problems: List[str] = []
    required = (
        "schema", "test_id", "mission_id", "k", "threshold", "mode", "runs",
        "consistency", "deterministic", "quarantined", "decided_level",
        "downgraded", "reason", "produced_at", "gate_digest",
    )
    for f in required:
        if f not in chain:
            problems.append(f"missing field '{f}'")
    if problems:
        return {"valid": False, "problems": problems, "digest_recomputed": None}

    if chain["schema"] != SCHEMA:
        problems.append(f"unexpected schema '{chain['schema']}'")
    if not isinstance(chain["runs"], list) or not chain["runs"]:
        problems.append("runs must be a non-empty list")
    else:
        if len(chain["runs"]) != chain["k"]:
            problems.append("len(runs) != k")
        for r in chain["runs"]:
            for key in ("index", "ok", "signature"):
                if key not in r:
                    problems.append(f"run missing '{key}'")
                    break
    if not (0.0 <= chain["consistency"] <= 1.0):
        problems.append("consistency out of [0,1]")
    # internal consistency of the decision
    if chain["deterministic"] != (chain["consistency"] > chain["threshold"]):
        problems.append("deterministic flag inconsistent with consistency/threshold")
    if chain["deterministic"]:
        if chain["quarantined"]:
            problems.append("deterministic but quarantined")
        if chain["downgraded"]:
            problems.append("deterministic but downgraded")
    else:
        if not chain["quarantined"]:
            problems.append("flaky but not quarantined")
        if chain["decided_level"] != UNSTABLE_LEVEL:
            problems.append(f"flaky but decided_level != {UNSTABLE_LEVEL}")
    if chain["decided_level"] not in LEVELS:
        problems.append(f"invalid decided_level '{chain['decided_level']}'")
    prov = chain.get("provenance") or {}
    if not _is_sha256(prov.get("runner_source_sha256")):
        problems.append("provenance.runner_source_sha256 missing/not sha256")

    body = {k: v for k, v in chain.items() if k != "gate_digest"}
    recomputed = digest_of(body)
    if recomputed != chain.get("gate_digest"):
        problems.append("gate_digest does not match the chain content")

    return {"valid": not problems, "problems": problems, "digest_recomputed": recomputed}
