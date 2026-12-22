"""CLI for the bootstrap ledger.

Usage::

    python3 -m tools.bootstrap_ledger build \
        --ledger data/bootstrap_ledger.json \
        --root . \
        --out docs/m34291/ledger.md \
        --report docs/m34291/ledger_report.json \
        [--health-url http://127.0.0.1:8010/health] [--offline] \
        [--apply-merge]

* ``build`` loads the ledger, runs duplicate clustering (report only unless
  ``--apply-merge``), the staleness probe, and the WORLD-line synthesis, then
  writes the budgeted markdown plus a machine-readable report JSON.
* ``--offline`` skips the health fetch and stamps the WORLD line with the
  local clock (status=offline).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .dedup import THRESHOLD, cluster, merge
from .entry import load_ledger, save_ledger
from .render import BODY_BUDGET, body_line_count, render_markdown
from .stale import mark_stale
from .world import fetch_health, synthesize_world_line

DEFAULT_HEALTH_URL = "http://127.0.0.1:8010/health"


def build(args) -> int:
    entries = load_ledger(args.ledger)
    now = datetime.now(timezone.utc)

    clusters = cluster(entries, THRESHOLD)
    merged, merge_report = merge(entries, clusters, THRESHOLD)
    if args.apply_merge:
        save_ledger(args.ledger, merged)
        entries = merged

    stale_map = mark_stale(entries, args.root, now)

    if args.offline:
        world_line, world_meta = synthesize_world_line({"status": "offline"}, now)
    else:
        payload, fetched_at = fetch_health(args.health_url, timeout=args.timeout)
        world_line, world_meta = synthesize_world_line(payload, fetched_at)

    md = render_markdown(entries, world_line, stale_map, max_body_lines=args.max_body_lines)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")

    report = {
        "generated_at": now.isoformat(),
        "world": world_meta,
        "counts": {
            "entries": len(entries),
            "clusters": len(clusters),
            "multi_clusters": sum(1 for c in clusters if len(c) > 1),
            "stale": len(stale_map),
            "superseded": sum(1 for e in entries if not e.is_active()),
        },
        "merge_report": merge_report,
        "stale_map": stale_map,
        "body_line_count": body_line_count(md),
        "body_budget": args.max_body_lines,
        "threshold": THRESHOLD,
    }
    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} (body {report['body_line_count']}/{args.max_body_lines} lines)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bootstrap_ledger", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the rendered ledger + report")
    b.add_argument("--ledger", required=True, help="ledger JSON path")
    b.add_argument("--root", default=".", help="root for ref existence probes")
    b.add_argument("--out", required=True, help="output markdown path")
    b.add_argument("--report", default=None, help="output report JSON path")
    b.add_argument("--health-url", default=DEFAULT_HEALTH_URL)
    b.add_argument("--offline", action="store_true")
    b.add_argument("--timeout", type=float, default=5.0)
    b.add_argument("--max-body-lines", type=int, default=BODY_BUDGET)
    b.add_argument("--apply-merge", action="store_true", help="write supersession merges back to the ledger")
    b.set_defaults(func=build)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
