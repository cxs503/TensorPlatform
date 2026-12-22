"""Budgeted markdown render of the bootstrap ledger.

Document layout::

    # Bootstrap Ledger (machine-generated)

    WORLD: <ts>Z health=<status> src=GET /health
    meta: schema=... entries=N active=A stale=S superseded=P

    ## Body (budget <= 90 lines)

    - [id] sha256:<64hex> scope=... date=... trigger=... :: text
    ...
    - ... +K more entries (see audit appendix)      <- only when truncated

    ## Audit (append-only, one line per entry)

    <id> <sha256>
    ...

* **Body** is the human-facing section and is hard-capped at
  ``BODY_BUDGET`` (90) lines: when the active entries do not fit, the newest
  ones are kept and a single summary line records the overflow.
* **Audit** is the machine-facing appendix: one line per ledger entry
  (active, stale, or superseded) carrying the entry id and the sha256 of its
  canonical JSON, so any rendered document can be reverse-checked against the
  ledger JSON (id + digest must match).
"""
from __future__ import annotations

from typing import Optional

from .entry import SCHEMA_VERSION, entry_sha256

BODY_BUDGET = 90

_BODY_HEADER = "## Body (budget <= 90 lines)"
_AUDIT_HEADER = "## Audit (append-only, one line per entry)"


def _entry_line(e) -> str:
    sha = entry_sha256(e.to_dict())
    return f"- [{e.id}] sha256:{sha} scope={e.scope} date={e.date} trigger={e.trigger} :: {e.text}"


def render_markdown(
    entries: list,
    world_line: str,
    stale_map: Optional[dict] = None,
    max_body_lines: int = BODY_BUDGET,
) -> str:
    """Render the ledger to markdown.

    ``entries``: list of Entry (ledger order). ``stale_map``: output of
    ``stale.mark_stale``. Superseded entries (``sup`` set) and stale entries
    are excluded from the body but always present in the audit appendix.
    """
    stale_map = stale_map or {}
    active = [e for e in entries if e.is_active() and e.id not in stale_map]
    superseded = [e for e in entries if not e.is_active()]
    stale = [e for e in entries if e.id in stale_map]

    # newest first for the body
    active_sorted = sorted(active, key=lambda e: (e.date, e.id), reverse=True)
    overflow = 0
    if len(active_sorted) > max_body_lines:
        overflow = len(active_sorted) - (max_body_lines - 1)
        body_entries = active_sorted[: max_body_lines - 1]
    else:
        body_entries = active_sorted

    lines = [
        "# Bootstrap Ledger (machine-generated)",
        "",
        world_line,
        f"meta: schema={SCHEMA_VERSION} entries={len(entries)} active={len(active)} "
        f"stale={len(stale)} superseded={len(superseded)}",
        "",
        _BODY_HEADER,
        "",
    ]
    for e in body_entries:
        lines.append(_entry_line(e))
    if overflow > 0:
        lines.append(f"- ... +{overflow} more entries (see audit appendix)")
    lines += ["", _AUDIT_HEADER, ""]
    for e in entries:  # ledger order: append-only, nothing dropped
        lines.append(f"{e.id} {entry_sha256(e.to_dict())}")
    lines.append("")
    return "\n".join(lines)


def body_line_count(markdown: str) -> int:
    """Count the lines of the Body section (excludes both section headers)."""
    out = []
    in_body = False
    for ln in markdown.splitlines():
        if ln == _BODY_HEADER:
            in_body = True
            continue
        if in_body:
            if ln == _AUDIT_HEADER:
                break
            if ln.strip():
                out.append(ln)
    return len(out)
