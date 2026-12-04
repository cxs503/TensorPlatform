"""G-SAMPLE backfill pipeline: ingest -> validate -> dedupe -> corpus + report.

The pipeline is mechanical and domain-neutral: it reads sample records from
JSONL/JSON artifacts, validates them against the (optionally profile-merged)
schema, dedupes on a content digest of the canonical record, and writes the
accepted corpus, the rejected records (with reasons) and a machine-readable
report.  Every number in the report is computed from the records as read —
nothing is hand-entered, and no domain label is interpreted.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Sequence, Tuple

from .schema import (SCHEMA_VERSION, load_schema, merge_profile,
                     validate_record)

GENERATOR = "g_sample.backfill/1.0"


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))


def record_digest(record: Mapping[str, Any]) -> str:
    """Dedupe key: sha256 of the canonical record."""
    return hashlib.sha256(canonical_json(dict(record)).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_records(paths: Sequence[Path]) -> Iterator[Tuple[Path, int, Dict[str, Any]]]:
    """Yield ``(source_path, line_no, record)`` from JSONL or JSON files.

    A file whose first non-blank character is ``[`` is parsed as a JSON
    array (line_no = array index); otherwise it is parsed line-by-line as
    JSONL.
    """
    for raw in paths:
        path = Path(raw)
        stripped = path.read_text(encoding="utf-8").strip()
        if not stripped:
            continue
        if stripped.startswith("["):
            for idx, rec in enumerate(json.loads(stripped), start=1):
                yield path, idx, rec
            continue
        for line_no, line in enumerate(stripped.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            yield path, line_no, json.loads(line)


def _count_by(records: Sequence[Mapping[str, Any]], key: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for rec in records:
        value = rec.get(key)
        if value is None:
            continue
        value = str(value)
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def backfill(input_paths: Sequence[Path],
             schema: Optional[Mapping[str, Any]] = None,
             *,
             profile: Optional[Mapping[str, Any]] = None,
             out_dir: Optional[Path] = None,
             run_id: Optional[str] = None) -> Dict[str, Any]:
    """Run the backfill pipeline and return the report (also written to disk).

    Args:
        input_paths: sample artifact files (JSONL or JSON array).
        schema: base schema document; loaded from the default path if None.
        profile: optional profile fragment merged into the base schema.
        out_dir: directory for ``accepted.jsonl`` / ``rejected.jsonl`` /
            ``report.json``; if None only the in-memory report is returned.
        run_id: stable run identifier for the report.

    Returns:
        The report mapping.  ``totals`` and every distribution are computed
        from the records as read.
    """
    base = schema if schema is not None else load_schema()
    effective = merge_profile(base, profile)
    run = run_id or f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    seen: set[str] = set()
    inputs_meta: List[Dict[str, Any]] = []
    n_read = 0

    for path, line_no, record in iter_records(list(input_paths)):
        n_read += 1
        if str(path) not in {p["path"] for p in inputs_meta}:
            inputs_meta.append({
                "path": str(path),
                "sha256": file_sha256(Path(path)),
                "records": 0,
            })
        inputs_meta[-1]["records"] += 1
        where = f"{path}:{line_no}"
        sample_id = record.get("sample_id") if isinstance(record, dict) else None
        if not isinstance(record, dict):
            rejected.append({"where": where, "sample_id": None,
                             "errors": ["record is not a JSON object"]})
            continue
        errors = validate_record(record, effective)
        if errors:
            rejected.append({"where": where, "sample_id": sample_id,
                             "errors": errors})
            continue
        digest = record_digest(record)
        if digest in seen:
            rejected.append({"where": where, "sample_id": sample_id,
                             "errors": [f"duplicate of earlier record (digest {digest[:16]}…)"]})
            continue
        seen.add(digest)
        accepted.append(record)

    report: Dict[str, Any] = {
        "generator": GENERATOR,
        "run_id": run,
        "schema_version": SCHEMA_VERSION,
        "profile_applied": bool(profile),
        "inputs": inputs_meta,
        "totals": {
            "read": n_read,
            "accepted": len(accepted),
            "rejected": len(rejected),
            "invalid_schema": sum(
                1 for r in rejected if not r["errors"][0].startswith("duplicate")),
            "duplicates": sum(
                1 for r in rejected if r["errors"][0].startswith("duplicate")),
        },
        "by_domain": _count_by(accepted, "domain"),
        "by_validation_status": _count_by(accepted, "validation_status"),
        "by_evidence_level": _count_by(accepted, "evidence_level"),
        "rejected": rejected,
    }

    if out_dir is not None:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "accepted.jsonl", "w", encoding="utf-8") as fh:
            for rec in accepted:
                fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        with open(out / "rejected.jsonl", "w", encoding="utf-8") as fh:
            for rec in rejected:
                fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        with open(out / "report.json", "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
    return report
