"""Capability decay monitoring & auto-revalidation engine (m34605 / P9013W3-N02).

Platform-generic (zero domain semantics): a *capability* is any registered
unit of claimed functionality with an evidence record (verification artifact,
baseline metrics, acceptance criteria, environment fingerprint). The engine
watches for *decay* — the registered evidence no longer matches the current
world — and automatically revalidates.

Decay triggers
--------------
- ``code_change``        : source files of the verification case changed (sha256)
- ``dependency_update``  : declared dependency versions changed
- ``environment_drift``  : python version / platform changed
- ``periodic``           : verification older than the interval (default 30 d)

Lifecycle
---------
VERIFIED --(trigger)--> revalidation --pass--> VERIFIED (timestamp refreshed)
                                  \\--fail--> DECAYED + auto repair task

Public surface
--------------
- :class:`DecayEngine` — orchestrator (registry + triggers + revalidator + dashboard)
- :class:`DecayEvent`, :class:`RevalidationResult`
- :func:`default_env_provider`, :func:`diff_fingerprints`
- :data:`LEVELS`, :data:`STATUSES`
"""
from __future__ import annotations

from .dashboard import build_snapshot
from .engine import DecayEngine
from .fingerprint import (
    code_hash,
    default_env_provider,
    dep_versions,
    diff_fingerprints,
    sha256_file,
)
from .revalidator import (
    DecayEvent,
    RevalidationResult,
    compare_metrics,
    run_command_case,
)
from .registry import LEVELS, STATUSES, CapabilityRegistry, PERIODIC_INTERVAL_DAYS, utcnow

__all__ = [
    "DecayEngine",
    "DecayEvent",
    "RevalidationResult",
    "CapabilityRegistry",
    "LEVELS",
    "STATUSES",
    "PERIODIC_INTERVAL_DAYS",
    "build_snapshot",
    "code_hash",
    "default_env_provider",
    "dep_versions",
    "diff_fingerprints",
    "sha256_file",
    "compare_metrics",
    "run_command_case",
    "utcnow",
]
