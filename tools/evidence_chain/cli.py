"""CLI for the evidence-chain pipeline.

Usage:
    python3 -m tools.evidence_chain.cli run --spec SPEC.json --artifact ARTIFACT.json \
        --clock 2026-12-22T00:00:00Z --out runs/evidence_chain/<slug> [--dry-run]
    python3 -m tools.evidence_chain.cli lexicon --lexicon LEX.json --paths tools/evidence_chain tests/evidence_chain
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import lexicon as _lex
from .pipeline import RegistrationRejected, load_json, run_pipeline


def _cmd_run(args: argparse.Namespace) -> int:
    spec = load_json(args.spec)
    artifact = load_json(args.artifact)
    try:
        result = run_pipeline(
            spec=spec,
            artifact=artifact,
            clock=args.clock,
            out_dir=Path(args.out),
            register=not args.dry_run,
        )
    except RegistrationRejected as exc:
        print(json.dumps({"registered": False, "rejection_reason": str(exc)}, ensure_ascii=False, indent=2))
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result.get("registered") or args.dry_run else 1


def _cmd_lexicon(args: argparse.Namespace) -> int:
    terms = _lex.load_lexicon(args.lexicon)
    hits = _lex.scan_paths(terms, [Path(p) for p in args.paths])
    print(json.dumps({"n_terms": len(terms), "n_hits": len(hits), "hits": hits}, ensure_ascii=False, indent=2))
    return 0 if not hits else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="evidence-chain pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="run the evidence chain")
    p_run.add_argument("--spec", required=True)
    p_run.add_argument("--artifact", required=True)
    p_run.add_argument("--clock", required=True, help="injected UTC timestamp (C6 idempotency)")
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--dry-run", action="store_true", help="gates only, no registration")
    p_run.set_defaults(fn=_cmd_run)

    p_lex = sub.add_parser("lexicon", help="C7 domain-lexicon scan")
    p_lex.add_argument("--lexicon", required=True)
    p_lex.add_argument("--paths", nargs="+", required=True)
    p_lex.set_defaults(fn=_cmd_lexicon)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
