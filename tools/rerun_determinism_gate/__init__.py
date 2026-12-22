"""Rerun determinism gate (p9033w3-n05): stability gate for the evidence chain.

Any execution evidence used to grant/maintain a capability level must be stable
under ``K=5`` independent reruns.  A flaky test is auto-quarantined and the
level it supports is downgraded to ``WITHHELD(UNSTABLE_TEST)``.

Public API
----------
``run_gate``                rerun a runner K times and grade determinism
``GateVerdict``             the per-evidence decision
``QuarantineRegistry``      durable registry of quarantined (flaky) tests
``build_gate_chain``        content-addressed evidence-chain artefact
``validate_gate_chain``     structural + content validation (tamper detection)
``make_synthetic_test``     zero-domain-semantics synthetic test factory

CLI::

    python3 -m tools.rerun_determinism_gate.cli run \
        --config tools/rerun_determinism_gate/configs/synthetic.json \
        --out runs/m34501

Design constraint: **zero domain semantics** -- every physical word, margin and
test identity arrives through the JSON config; the tests use synthetic
identities (``synth_det_*`` / ``synth_flaky_*``) only.
"""
from __future__ import annotations

from .core import (
    DEFAULT_K,
    DEFAULT_THRESHOLD,
    SCHEMA,
    UNSTABLE_LEVEL,
    GateVerdict,
    QuarantineRegistry,
    build_gate_chain,
    digest_of,
    run_gate,
    signature_of,
    validate_gate_chain,
)
from .synth import make_synthetic_test

__all__ = [
    "DEFAULT_K",
    "DEFAULT_THRESHOLD",
    "SCHEMA",
    "UNSTABLE_LEVEL",
    "GateVerdict",
    "QuarantineRegistry",
    "build_gate_chain",
    "digest_of",
    "run_gate",
    "signature_of",
    "validate_gate_chain",
    "make_synthetic_test",
]

__version__ = "1.0.0"
