"""CLI entry point for the conflict arbiter.

Usage::

    python -m tools.conflict_arbiter.cli \
        --reports tensor_reports \
        --artifacts artifacts \
        --out artifacts/conflict_arbiter/ledger.json \
        --log artifacts/conflict_arbiter/extract_log.json

Runs the full pipeline: extract -> normalize -> classify -> ledger, and
writes an extraction log (every record with its line fingerprint) plus the
conflict ledger.  Idempotent: same inputs -> byte-identical ledger (C5).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .extractor import scan_directory
from .vocab import load_condition_vocab, load_quantity_aliases
from .classifier import build_ledger


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description="cross-node conflict arbiter")
    ap.add_argument("--reports", default="tensor_reports", help="report JSON dir")
    ap.add_argument("--artifacts", default="artifacts", help="artifact JSON dir")
    ap.add_argument("--out", default="artifacts/conflict_arbiter/ledger.json")
    ap.add_argument("--log", default="artifacts/conflict_arbiter/extract_log.json")
    ap.add_argument("--vocab", default=None, help="condition vocab YAML (override)")
    ap.add_argument("--aliases", default=None, help="quantity alias YAML (override)")
    args = ap.parse_args(argv)

    cond_vocab = load_condition_vocab(Path(args.vocab) if args.vocab else None)
    alias_map = load_quantity_aliases(Path(args.aliases) if args.aliases else None)

    records = []
    # exclude the arbiter's own output dir from re-ingestion (feedback loop)
    for root in (args.reports, args.artifacts):
        p = Path(root)
        if p.exists():
            records.extend(
                scan_directory(
                    p,
                    condition_vocab=cond_vocab,
                    exclude_dirs=("conflict_arbiter",),
                )
            )

    # deterministic ledger: no run-specific timestamp in the conflict content
    # (C5 idempotency — same input twice -> byte-identical ledger)
    now = datetime.now(timezone.utc).isoformat()
    ledger = build_ledger(records, alias_map=alias_map, generated_at="")

    out_dir = Path(args.out).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # extraction log (every record, line fingerprint)
    log = {
        "generated_at": now,
        "records_total": len(records),
        "records": [r.to_dict() for r in records],
    }
    with open(args.log, "w", encoding="utf-8") as fh:
        json.dump(log, fh, ensure_ascii=False, indent=1)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(ledger.to_dict(), fh, ensure_ascii=False, indent=1)

    print(f"records={len(records)} conflicts={len(ledger.conflicts)}")
    for g, n in sorted(ledger.by_grade.items()):
        print(f"  {g}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
