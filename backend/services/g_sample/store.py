"""G-SAMPLE persistent store: idempotent load + audit of ``g_samples``.

Backend-agnostic (SQLAlchemy Core): PostgreSQL in production, SQLite in CI.
Loading skips records whose content digest is already present, so re-runs of
the backfill are idempotent.  The audit reads its numbers back from the
store, never from the loader.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

from .backfill import record_digest


def _table():
    from models.g_sample import GSample  # local import: standalone-importable
    return GSample.__table__


def load_records(engine, records: Iterable[Mapping[str, Any]],
                 *, batch_size: int = 500) -> Dict[str, Any]:
    """Insert accepted records, skipping digests already present.  Idempotent."""
    from sqlalchemy import func, select

    table = _table()
    table.metadata.create_all(engine, tables=[table])
    with engine.connect() as conn:
        existing = {r[0] for r in conn.execute(select(table.c.record_digest))}
    inserted = 0
    skipped = 0
    batch: list[Dict[str, Any]] = []
    with engine.begin() as conn:
        for rec in records:
            digest = record_digest(rec)
            if digest in existing:
                skipped += 1
                continue
            existing.add(digest)
            batch.append({
                "sample_id": rec["sample_id"],
                "domain": rec["domain"],
                "case_id": rec["case_id"],
                "source_ref": rec["source_ref"],
                "inputs": rec["inputs"],
                "outputs": rec["outputs"],
                "reference": rec.get("reference"),
                "error_pct": rec.get("error_pct"),
                "validation_status": rec["validation_status"],
                "evidence_level": rec.get("evidence_level"),
                "tags": rec.get("tags"),
                "provenance": rec["provenance"],
                "record_digest": digest,
            })
            if len(batch) >= batch_size:
                conn.execute(table.insert(), batch)
                inserted += len(batch)
                batch = []
        if batch:
            conn.execute(table.insert(), batch)
            inserted += len(batch)
    with engine.connect() as conn:
        total_after = int(conn.execute(
            select(func.count()).select_from(table)).scalar() or 0)
    return {"inserted": inserted, "skipped_existing": skipped,
            "total_after": total_after}


def audit(engine) -> Dict[str, Any]:
    """Compute the corpus acceptance numbers from the rows as stored."""
    from sqlalchemy import select

    table = _table()
    with engine.connect() as conn:
        rows = list(conn.execute(select(
            table.c.domain, table.c.validation_status,
            table.c.evidence_level, table.c.record_digest)))
    total = len(rows)
    by_domain: Dict[str, int] = {}
    by_status: Dict[str, int] = {}
    by_level: Dict[str, int] = {}
    digests: set[str] = set()
    for domain, status, level, digest in rows:
        by_domain[domain] = by_domain.get(domain, 0) + 1
        by_status[status] = by_status.get(status, 0) + 1
        if level:
            by_level[level] = by_level.get(level, 0) + 1
        digests.add(digest)
    return {
        "total": total,
        "unique_digests": len(digests),
        "duplicate_free_rate": (len(digests) / total) if total else 1.0,
        "by_domain": dict(sorted(by_domain.items())),
        "by_validation_status": dict(sorted(by_status.items())),
        "by_evidence_level": dict(sorted(by_level.items())),
    }
