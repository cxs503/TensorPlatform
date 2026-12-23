"""CLI orchestrator for the bootstrap consistency audit (read-only flow).

Usage::

    python3 -m tools.bootstrap_consistency.audit \
        --bootstrap /path/to/AGENT_BOOTSTRAP.md \
        --out runs/m34687/audit_real.json \
        --diff-out runs/m34687/diff_suggestions.md \
        [--health-url http://127.0.0.1:8010/health] \
        [--api-base http://127.0.0.1:8010/api/v1] \
        [--token-file /path/to/token] \
        [--ledger /path/to/ledger.json] \
        [--repo-root /path/to/repo] \
        [--probe-registry /path/to/registry.json] \
        [--now 2026-12-20T08:00:00+00:00] \
        [--health-json /path/to/synthetic_health.json] \
        [--db-state-json /path/to/synthetic_db_state.json]

Read-only guarantees: the bootstrap file, the ledger file and the platform
API are only read (GET). The only writes are ``--out`` and ``--diff-out``.

Exit codes: 0 = no drift, 1 = drift found, 2 = input error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import SCHEMA_VERSION
from .probes import compute_sha256, probe_campaign_state, probe_health
from .trap_audit import audit_traps, parse_traps
from .triangulate import triangulate
from .worldline import parse_bootstrap_world


def _load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _suggested_world_line(db_state: dict, health: dict) -> str:
    """Machine-synthesized replacement line (same grammar as bootstrap_ledger)."""
    ts = (db_state or {}).get("db_heartbeat") or (health or {}).get("fetched_at")
    if not ts:
        return ""
    dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    status = (health or {}).get("status") or "unknown"
    return (
        f"WORLD: {dt.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}Z "
        f"health={status} src=GET /health"
    )


def build_diff_suggestions(findings: list[dict], trap_rows: list[dict],
                           world: dict | None, db_state: dict | None,
                           health: dict | None) -> list[dict]:
    """Human-readable, per-finding diff suggestions (suggestions only)."""
    suggestions = []
    replacement = _suggested_world_line(db_state, health)
    for f in findings:
        rule = f["rule"]
        if rule in ("R1_world_date_vs_db_heartbeat", "R2b_claimed_dispatcher_alive"):
            suggestions.append({
                "rule": rule,
                "target": "bootstrap WORLD line",
                "current": (world or {}).get("raw", ""),
                "suggested": replacement,
                "reason": f["detail"],
            })
        elif rule == "R2a_claimed_running_nodes":
            fixed = (world or {}).get("raw", "")
            if fixed:
                fixed = fixed.replace(
                    f"running_nodes={f['world_value']}",
                    f"running_nodes={f['live_value']}",
                )
            suggestions.append({
                "rule": rule,
                "target": "bootstrap WORLD line",
                "current": (world or {}).get("raw", ""),
                "suggested": fixed,
                "reason": f["detail"],
            })
        elif rule == "R3_ledger_sha256":
            suggestions.append({
                "rule": rule,
                "target": "capability ledger file / health endpoint",
                "current": f"advertised sha256 = {f['world_value']}",
                "suggested": (
                    "re-sync the ledger file served by the API with the local "
                    f"copy (recomputed sha256 = {f['live_value']}) or regenerate "
                    "the health payload from the served file"
                ),
                "reason": f["detail"],
            })
    for row in trap_rows:
        if row["status"] == "STALE":
            suggestions.append({
                "rule": "trap_resolved",
                "target": f"KNOWN_TRAPS entry {row['key']} ({row['date']})",
                "current": f"- {row['date']} {row['text']}",
                "suggested": (
                    "append-only: do not edit or delete the entry; in the next "
                    "maintenance pass append a supersession note citing this "
                    "audit artefact (probe passed)"
                ),
                "reason": "resolution probe passed; trap condition no longer holds",
            })
    return suggestions


def run_audit(args) -> dict:
    bootstrap_path = Path(args.bootstrap)
    if not bootstrap_path.is_file():
        raise FileNotFoundError(f"bootstrap file not found: {bootstrap_path}")
    bootstrap_text = bootstrap_path.read_text(encoding="utf-8")
    bootstrap_sha = hashlib.sha256(bootstrap_text.encode("utf-8")).hexdigest()

    world = parse_bootstrap_world(bootstrap_text)

    # P2: health (live GET or injected synthetic payload)
    if args.health_json:
        raw = _load_json(args.health_json)
        ledger = raw.get("capability_ledger") or {}
        health = {
            "status": raw.get("status"),
            "version": raw.get("version"),
            "ledger_path": ledger.get("path"),
            "ledger_sha256": ledger.get("sha256"),
            "fetched_at": raw.get("fetched_at", "injected"),
        }
    else:
        health = probe_health(args.health_url)

    # R3 input: recompute the ledger digest from the file bytes
    ledger_path = args.ledger or (
        str(Path(args.repo_root) / health["ledger_path"])
        if health.get("ledger_path") else None
    )
    ledger_sha_actual = compute_sha256(ledger_path) if ledger_path else None

    # P3: live campaign state (API GETs or injected synthetic state)
    if args.db_state_json:
        db_state = _load_json(args.db_state_json)
    else:
        token = None
        if args.token_file:
            token = Path(args.token_file).read_text(encoding="utf-8").strip()
        db_state = probe_campaign_state(args.api_base, token=token)

    now = None
    if args.now:
        now = datetime.fromisoformat(args.now.replace("Z", "+00:00"))
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

    findings = triangulate(world, health, db_state, ledger_sha_actual, now=now)

    # Trap validity audit
    traps = parse_traps(bootstrap_text)
    registry = _load_json(args.probe_registry) if args.probe_registry else {}
    trap_rows = audit_traps(traps, registry)

    suggestions = build_diff_suggestions(findings, trap_rows, world, db_state, health)

    trap_counts = {"STALE": 0, "VALID": 0, "PROBE_MISSING": 0}
    for row in trap_rows:
        trap_counts[row["status"]] += 1

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "bootstrap": {
            "path": str(bootstrap_path),
            "sha256": bootstrap_sha,
            "world_line": (world or {}).get("raw"),
            "world_lineno": (world or {}).get("lineno"),
            "world_ts": (world or {}).get("ts").isoformat() if world and world.get("ts") else None,
            "claims": (world or {}).get("claims"),
        },
        "probes": {
            "health": health,
            "db_state": db_state,
            "ledger_path": ledger_path,
            "ledger_sha256_actual": ledger_sha_actual,
        },
        "findings": findings,
        "trap_audit": {
            "traps_total": len(traps),
            "counts": trap_counts,
            "rows": trap_rows,
        },
        "diff_suggestions": suggestions,
        "summary": {
            "drift_count": len(findings),
            "drift_rules": sorted({f["rule"] for f in findings}),
            "traps_stale": trap_counts["STALE"],
            "traps_valid": trap_counts["VALID"],
            "traps_probe_missing": trap_counts["PROBE_MISSING"],
        },
    }


def render_diff_markdown(report: dict) -> str:
    lines = [
        "# Bootstrap consistency audit - suggested diffs",
        "",
        f"Generated: {report['generated_at']}  ",
        f"Bootstrap: `{report['bootstrap']['path']}` (sha256 `{report['bootstrap']['sha256']}`)  ",
        f"Drift findings: **{report['summary']['drift_count']}**  ",
        "Trap audit: "
        f"STALE {report['summary']['traps_stale']} / "
        f"VALID {report['summary']['traps_valid']} / "
        f"PROBE_MISSING {report['summary']['traps_probe_missing']}",
        "",
        "> Suggestions only. The audit flow is read-only and never writes to the",
        "> bootstrap file or the platform database.",
        "",
    ]
    if not report["diff_suggestions"]:
        lines.append("_No drift and no resolved traps: nothing to suggest._")
    for i, s in enumerate(report["diff_suggestions"], start=1):
        lines += [
            f"## {i}. {s['rule']} - {s['target']}",
            "",
            f"- reason: {s['reason']}",
            f"- current: `{s['current']}`",
            f"- suggested: `{s['suggested']}`",
            "",
        ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bootstrap_consistency.audit", description=__doc__)
    ap.add_argument("--bootstrap", required=True, help="cold-start package file (read-only)")
    ap.add_argument("--out", required=True, help="audit JSON artefact path")
    ap.add_argument("--diff-out", default=None, help="human-readable diff suggestions (markdown)")
    ap.add_argument("--health-url", default="http://127.0.0.1:8010/health")
    ap.add_argument("--health-json", default=None, help="inject synthetic health payload (experiments)")
    ap.add_argument("--api-base", default="http://127.0.0.1:8010/api/v1")
    ap.add_argument("--token-file", default=None, help="file containing the API bearer token")
    ap.add_argument("--db-state-json", default=None, help="inject synthetic DB state (experiments)")
    ap.add_argument("--ledger", default=None, help="ledger file path (default: from health payload, relative to --repo-root)")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--probe-registry", default=None, help="trap probe registry JSON")
    ap.add_argument("--now", default=None, help="audit time ISO-8601 (default: current UTC)")
    args = ap.parse_args(argv)

    try:
        report = run_audit(args)
    except (FileNotFoundError, OSError, ValueError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.diff_out:
        d = Path(args.diff_out)
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_text(render_diff_markdown(report), encoding="utf-8")

    s = report["summary"]
    print(
        f"audit: drift={s['drift_count']} rules={s['drift_rules']} "
        f"traps(stale/valid/missing)={s['traps_stale']}/{s['traps_valid']}/{s['traps_probe_missing']} "
        f"-> {out}"
    )
    return 1 if s["drift_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
