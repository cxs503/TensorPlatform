"""Bootstrap consistency audit (campaign node P34153W3-N06, mission m34687).

Three-way consistency between the cold-start package header (WORLD line),
the live platform health endpoint, and the campaign plan/node aggregates,
plus a trap-entry validity audit with resolution probes.

Complements ``tools/bootstrap_ledger`` (which *synthesizes* the WORLD line
and probes entry refs) by *cross-checking* three independent sources and
downgrading resolved trap entries (VALID -> STALE) without ever deleting
or rewriting them (append-only discipline).

The audit flow is strictly read-only: GET requests and file reads only;
the only writes are the audit's own output artefacts.
"""

SCHEMA_VERSION = "bootstrap-consistency/1.0"

__all__ = ["SCHEMA_VERSION"]
