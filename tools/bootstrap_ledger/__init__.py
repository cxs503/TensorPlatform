"""Bootstrap ledger: structured, machine-maintained freshness mechanism for the
cold-start package (agent bootstrap document).

The cold-start package used to be a hand-maintained append-only text file.
This module upgrades it to:

* a structured JSON entry ledger (``{id, date, scope, trigger, text, refs,
  half_life_days, sup}``),
* normalized duplicate detection with clustering (threshold 0.82),
* a staleness probe (missing ``refs`` / expired ``half_life_days``),
* a machine-synthesized WORLD line from ``GET /health``,
* a budgeted markdown render (body <= 90 lines) with a per-entry
  id + sha256 audit appendix.

Zero domain semantics: the mechanism is generic; all test fixtures use
synthetic domain names (Foobar / Quux).
"""
from .entry import Entry, entry_sha256, load_ledger, save_ledger, SCHEMA_VERSION
from .dedup import THRESHOLD, cluster, merge, normalize, similarity
from .stale import is_expired, mark_stale, probe_refs
from .world import fetch_health, synthesize_world_line
from .render import BODY_BUDGET, render_markdown

__all__ = [
    "Entry",
    "entry_sha256",
    "load_ledger",
    "save_ledger",
    "SCHEMA_VERSION",
    "THRESHOLD",
    "cluster",
    "merge",
    "normalize",
    "similarity",
    "is_expired",
    "mark_stale",
    "probe_refs",
    "fetch_health",
    "synthesize_world_line",
    "BODY_BUDGET",
    "render_markdown",
]
