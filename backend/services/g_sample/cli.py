"""G-SAMPLE command line interface.

Usage::

    python -m backend.services.g_sample.cli backfill \
        --input corpus_a.jsonl --input corpus_b.json \
        [--profile profile.json] [--schema schemas/g_sample.schema.json] \
        --out runs/mXXXX/gsample [--run-id mXXXX-r1]

Prints the machine-readable report to stdout and writes
``accepted.jsonl`` / ``rejected.jsonl`` / ``report.json`` into ``--out``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .backfill import backfill
from .schema import load_schema, merge_profile


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="g_sample",
                                      description="G-SAMPLE backfill pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)
    bf = sub.add_parser("backfill", help="validate + dedupe + report")
    bf.add_argument("--input", action="append", required=True,
                    help="sample artifact file (JSONL or JSON array); repeatable")
    bf.add_argument("--schema", default=None,
                    help="base schema path (default: schemas/g_sample.schema.json)")
    bf.add_argument("--profile", default=None,
                    help="optional profile fragment (JSON Schema) merged into the base")
    bf.add_argument("--out", required=True, help="output directory")
    bf.add_argument("--run-id", default=None, help="stable run identifier")
    args = parser.parse_args(argv)

    if args.cmd == "backfill":
        base = load_schema(args.schema) if args.schema else load_schema()
        profile = None
        if args.profile:
            profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
            base = merge_profile(base, profile)
        report = backfill([Path(p) for p in args.input], base,
                          out_dir=Path(args.out), run_id=args.run_id)
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
