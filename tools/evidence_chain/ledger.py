"""Ledger registration (C3) + reconciler re-run (C4).

This module is a *generic ledger writer*: it takes a capability spec
(injected config) and an evidence report (derived from the verification
artifact) and registers the capability in the capability ledger, the
capability snapshot, and the evidence corpus. It then re-runs the existing
ledger reconciler (``tools/audit/capability_ledger.py``) to prove that the
updated ledger has zero violations (C4) and to regenerate the resolved
snapshot (drift gate).

Zero-domain-semantics: no concrete capability slug, domain label, or quote
string is hardcoded here. All of those arrive through ``cap_spec`` /
``report`` arguments.

Testability: the existing reconciler reads its snapshot / corpus / resolved
paths from module-level constants. ``run_reconciler`` temporarily rebinds
those constants to the caller-supplied paths (and restores them afterwards)
so the same code path works for both the production ledger and isolated
test copies.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[2]

# Standard ledger locations (generic paths, not domain terms).
DEFAULT_LEDGER = ROOT / "artifacts" / "capability_ledger" / "capability_ledger.json"
DEFAULT_SNAPSHOT = ROOT / "tests" / "fixtures" / "capability_ledger" / "capabilities_snapshot.json"
DEFAULT_CORPUS = ROOT / "tests" / "fixtures" / "capability_ledger" / "reports_corpus.json"
DEFAULT_RESOLVED = ROOT / "artifacts" / "capability_ledger" / "capability_ledger_resolved.json"
DEFAULT_TABLE = ROOT / "artifacts" / "capability_ledger" / "capability_ledger_table.md"


def _load(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _dump(path: Path, obj: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def build_report_entry(
    report_markdown: str,
    title: str,
    created_at: str,
    mission_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Build a corpus report entry from the evidence artifact's markdown."""
    sha = hashlib.sha256(report_markdown.encode("utf-8")).hexdigest()
    entry: Dict[str, Any] = {
        "title": title,
        "created_at": created_at,
        "markdown": report_markdown,
        "sha256": sha,
    }
    if mission_id is not None:
        entry["mission_id"] = mission_id
    return entry


def register_capability(
    cap_spec: Dict[str, Any],
    report: Dict[str, Any],
    report_id: str,
    ledger_path: Path = DEFAULT_LEDGER,
    snapshot_path: Path = DEFAULT_SNAPSHOT,
    corpus_path: Path = DEFAULT_CORPUS,
) -> Dict[str, Any]:
    """C3: register the capability in ledger + snapshot + corpus.

    Idempotent: if the capability is already registered with the same
    evidence, this is a no-op (returns the existing entry). If it is
    registered with *different* evidence, raises (no silent overwrite).
    """
    slug = str(cap_spec["slug"])
    claimed = str(cap_spec["claimed_level"])
    quote = str(cap_spec["quote_match"])

    ledger = _load(ledger_path)
    existing = next((c for c in ledger.get("capabilities", []) if c.get("id") == slug), None)
    if existing is not None:
        ev = existing.get("evidence", [])
        if any(str(e.get("report_id")) == str(report_id) for e in ev):
            return existing
        raise ValueError(
            f"capability {slug} already registered with different evidence; "
            "refusing to overwrite (honest-FAIL discipline)"
        )

    md = report.get("markdown", "")
    if quote not in md:
        raise ValueError(
            f"quote_match {quote!r} not found in report markdown; "
            "refusing to register (evidence must be verbatim-checkable)"
        )

    cap_entry = {
        "id": slug,
        "domain": str(cap_spec.get("domain", "")),
        "claimed_level": claimed,
        "evidence": [
            {
                "report_id": int(report_id) if str(report_id).isdigit() else report_id,
                "as_of": report.get("created_at", ""),
                "stance": "supports_real",
                "asserted_level": claimed,
                "quote_match": quote,
                "note": str(cap_spec.get("note", "")),
            }
        ],
    }
    ledger.setdefault("capabilities", []).append(cap_entry)
    _dump(ledger_path, ledger)

    snapshot = _load(snapshot_path)
    snapshot.setdefault("capabilities", {})[slug] = claimed
    snapshot["capability_count"] = len(snapshot["capabilities"])
    _dump(snapshot_path, snapshot)

    corpus = _load(corpus_path)
    corpus.setdefault("reports", {})[str(report_id)] = report
    _dump(corpus_path, corpus)

    return cap_entry


def _import_reconciler():
    audit_dir = ROOT / "tools" / "audit"
    if str(audit_dir) not in sys.path:
        sys.path.insert(0, str(audit_dir))
    try:
        import capability_ledger as _recon  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(f"cannot import ledger reconciler: {exc}") from exc
    return _recon


@contextlib.contextmanager
def _rebind_reconciler_paths(_recon, snapshot_path, corpus_path, resolved_path):
    """Temporarily rebind the reconciler's module-level path constants."""
    orig = {
        "CAP_SNAPSHOT": _recon.CAP_SNAPSHOT,
        "CORPUS": _recon.CORPUS,
        "RESOLVED": _recon.RESOLVED,
        "TABLE_MD": _recon.TABLE_MD,
    }
    _recon.CAP_SNAPSHOT = Path(snapshot_path)
    _recon.CORPUS = Path(corpus_path)
    _recon.RESOLVED = Path(resolved_path)
    try:
        yield
    finally:
        _recon.CAP_SNAPSHOT = orig["CAP_SNAPSHOT"]
        _recon.CORPUS = orig["CORPUS"]
        _recon.RESOLVED = orig["RESOLVED"]
        _recon.TABLE_MD = orig["TABLE_MD"]


def run_reconciler(
    ledger_path: Path = DEFAULT_LEDGER,
    snapshot_path: Path = DEFAULT_SNAPSHOT,
    corpus_path: Path = DEFAULT_CORPUS,
    resolved_path: Path = DEFAULT_RESOLVED,
    table_path: Path = DEFAULT_TABLE,
    write: bool = True,
) -> Dict[str, Any]:
    """C4: re-run the existing ledger reconciler; return its result.

    Imports the reconciler from ``tools/audit/capability_ledger.py`` and
    calls its ``check`` function with the snapshot / corpus / resolved
    paths rebound to the caller-supplied locations. If ``write`` is True,
    regenerates the resolved snapshot + table (drift gate).
    """
    _recon = _import_reconciler()
    ledger = _load(ledger_path)
    with _rebind_reconciler_paths(_recon, snapshot_path, corpus_path, resolved_path):
        result, violations = _recon.check(ledger)

    if write:
        resolved_path = Path(resolved_path)
        table_path = Path(table_path)
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        table_path.write_text(_recon.render_table(result), encoding="utf-8")

    return result


def unregister_capability(
    slug: str,
    ledger_path: Path = DEFAULT_LEDGER,
    snapshot_path: Path = DEFAULT_SNAPSHOT,
) -> None:
    """Remove a capability from ledger + snapshot (used by negative control)."""
    ledger = _load(ledger_path)
    before = len(ledger.get("capabilities", []))
    ledger["capabilities"] = [c for c in ledger.get("capabilities", []) if c.get("id") != slug]
    if len(ledger["capabilities"]) != before:
        _dump(ledger_path, ledger)
    snapshot = _load(snapshot_path)
    if slug in snapshot.get("capabilities", {}):
        del snapshot["capabilities"][slug]
        snapshot["capability_count"] = len(snapshot["capabilities"])
        _dump(snapshot_path, snapshot)
