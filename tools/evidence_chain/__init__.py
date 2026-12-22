"""Evidence-chain -> capability-registration pipeline (generic, zero domain semantics).

This package implements a *platform mechanism*: it consumes a verification
evidence artifact (produced by a domain worker) plus a registration spec
(injected via config), validates the evidence, and — only when every gate
passes — registers the capability in the capability ledger and re-runs the
ledger reconciler to prove zero violations.

Zero-domain-semantics rule: nothing in this package (or its tests) may name a
concrete domain, solver, or benchmark body. All domain-specific
values (capability slug, domain label, tolerance, reference provenance,
quote strings) are injected through the config / evidence artifacts.
"""

__all__ = [
    "registry",
    "validate",
    "ledger",
    "pipeline",
    "lexicon",
    "cli",
]
