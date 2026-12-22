"""Metric caliber reconciliation and true third-party reproduction (A6).

Two mechanisms, both domain-neutral:

1. :func:`reconcile_calibers` — field-level comparison between the
   ``feature_ledger`` row for KPI-REPRO-95 and the
   ``tensor_guide_tracker`` ``repro_rate`` snapshots. Explains *why* the two
   surfaces disagree (different populations, success definitions and
   denominators) instead of asserting which one is "right".

2. :func:`third_party_repro` — true third-party reproduction of historical
   successful artifacts: a deterministic sample of succeeded repro tasks is
   re-executed in fresh, independent processes (never the original session)
   and a success rate is computed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .artifacts import DEFAULT_DSN

#: Official KPI-REPRO-95 repro-task population filter (same as m15121).
REPRO_TASK_SQL = (
    "(task_key ~ '(^|-)audit2?(-|$)' OR task_key LIKE '%repro-%')"
)
TERMINAL_STATUSES = ("succeeded", "failed", "stopped", "revoked")

WORKTREE_BASE = Path(os.environ.get("REPRO_FRAMEWORK_WORKTREE_BASE",
                                    "/root/tp-agent/work"))


def _dsn_parts(dsn: Optional[str]) -> Dict[str, str]:
    """Parse postgresql://user@/dbname?host=SOCKET into psql arguments."""
    dsn = dsn or os.environ.get("REPRO_FRAMEWORK_DSN", DEFAULT_DSN)
    import re as _re

    m = _re.match(r"postgresql://([^@]*)@/([^?\s]+)(?:\?(.*))?$", dsn)
    if not m:
        raise ValueError(f"unsupported dsn: {dsn}")
    user, db, query = m.group(1) or "postgres", m.group(2), m.group(3) or ""
    host = "localhost"
    for part in query.split("&"):
        if part.startswith("host="):
            host = part[5:]
    return {"user": user, "db": db, "host": host}


def _query(dsn: Optional[str], sql: str) -> List[List[str]]:
    """Run a SELECT; returns rows of strings.

    Tries psycopg2 first (production driver); falls back to the ``psql``
    client over the unix socket (sandbox environments bundle a psycopg2 stub).
    All SQL here is built from internal constants only — no user input.
    """
    try:
        import psycopg2

        conn = psycopg2.connect(dsn or os.environ.get("REPRO_FRAMEWORK_DSN",
                                                      DEFAULT_DSN))
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [[("" if v is None else str(v)) for v in row]
                        for row in cur.fetchall()]
        finally:
            conn.close()
    except (ImportError, RuntimeError):
        parts = _dsn_parts(dsn)
        proc = subprocess.run(
            ["psql", "-h", parts["host"], "-U", parts["user"], "-d",
             parts["db"], "-tA", "-F", "\t", "-v", "ON_ERROR_STOP=1",
             "-c", sql],
            capture_output=True, text=True, timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"psql failed: {proc.stderr[-300:]}")
        return [line.split("\t") for line in proc.stdout.splitlines()
                if line.strip()]


def _fetch_ledger_row(dsn: Optional[str], slug: str) -> Optional[Dict[str, Any]]:
    rows = _query(dsn,
                  "SELECT id, slug, title, domain, source, acceptance, "
                  "ledger_group, status, evidence, mission_id, created_at, "
                  "done_at FROM feature_ledger WHERE slug = '" + slug + "'")
    if not rows:
        return None
    r = rows[0]
    cols = ["id", "slug", "title", "domain", "source", "acceptance",
            "ledger_group", "status", "evidence", "mission_id",
            "created_at", "done_at"]
    out = dict(zip(cols, r))
    out["id"] = int(out["id"])
    out["mission_id"] = int(out["mission_id"]) if out["mission_id"] else None
    return out


def _fetch_guide_snapshots(dsn: Optional[str], org_id: int,
                           limit: int = 5) -> List[Dict[str, Any]]:
    rows = _query(dsn,
                  "SELECT id, metric_key, metric_value, target_value, "
                  "snapshot_at, notes FROM tensor_guide_tracker "
                  "WHERE organization_id = " + str(int(org_id)) +
                  " AND metric_key = 'repro_rate' "
                  "ORDER BY snapshot_at DESC LIMIT " + str(int(limit)))
    return [
        {
            "id": int(r[0]),
            "metric_key": r[1],
            "metric_value": float(r[2]),
            "target_value": float(r[3]) if r[3] else None,
            "snapshot_at": r[4] or None,
            "notes": r[5],
        }
        for r in rows
    ]


def _fetch_verdict_stats(dsn: Optional[str], org_id: int) -> Dict[str, Any]:
    rows = _query(dsn,
                  "SELECT verdict, count(*) FROM tensor_repro_verdicts "
                  "WHERE organization_id = " + str(int(org_id)) +
                  " GROUP BY verdict")
    by_verdict = {r[0]: int(r[1]) for r in rows}
    total = sum(by_verdict.values())
    pass_partial = by_verdict.get("pass", 0) + by_verdict.get("partial", 0)
    return {
        "by_verdict": by_verdict,
        "total": total,
        "pass_partial": pass_partial,
        "recomputed_rate": (pass_partial / total) if total else None,
    }


def _fetch_repro_population(dsn: Optional[str]) -> Dict[str, int]:
    statuses = ",".join("'" + s + "'" for s in TERMINAL_STATUSES)
    rows = _query(dsn,
                  "SELECT status, count(*) FROM tensor_dev_missions "
                  f"WHERE {REPRO_TASK_SQL} AND status IN ({statuses}) "
                  "GROUP BY status")
    by_status = {r[0]: int(r[1]) for r in rows}
    return {
        "by_status": by_status,
        "total": sum(by_status.values()),
        "succeeded": by_status.get("succeeded", 0),
    }


def build_field_table(
    ledger: Optional[Dict[str, Any]],
    guide: List[Dict[str, Any]],
    verdicts: Dict[str, Any],
    population: Dict[str, int],
    ledger_slug: str = "KPI-REPRO-95",
) -> List[Dict[str, Any]]:
    """Pure field-level comparison builder (unit-testable without a DB)."""
    latest = guide[0] if guide else None
    field_table: List[Dict[str, Any]] = []

    def row(field: str, ledger_val: Any, guide_val: Any, note: str = "") -> None:
        field_table.append(
            {
                "field": field,
                "feature_ledger": ledger_val,
                "tensor_guide_tracker": guide_val,
                "identical": ledger_val == guide_val,
                "note": note,
            }
        )

    row("identifier",
        f"slug={ledger_slug} (id={ledger['id'] if ledger else None})",
        "metric_key='repro_rate'",
        "different registries, no shared key")
    row("metric_name",
        ledger["title"] if ledger else None,
        "repro_rate", "")
    row("population",
        "repro tasks: task_key ~ audit/repro pattern, terminal status",
        "rows of tensor_repro_verdicts (model-level repro verdicts)",
        "DIFFERENT populations")
    row("population_size",
        population["total"],
        verdicts["total"],
        "denominator mismatch is the core of the contradiction")
    row("success_definition",
        "status=succeeded AND artifact present (strong/medium)",
        "verdict IN ('pass','partial')",
        "guide counts 'partial' as success; ledger requires artifact proof")
    row("latest_value",
        "0.7439 (m15121 measurement @ 2026-11-11 snapshot)",
        latest["metric_value"] if latest else None,
        "guide value comes from a single 'partial' verdict row (degenerate n=1)")
    row("value_snapshot_at",
        "2026-11-11 (m15121 frozen snapshot)",
        latest["snapshot_at"] if latest else None, "")
    row("target", 0.95, latest["target_value"] if latest else None, "")
    row("status",
        ledger["status"] if ledger else None,
        ("achieved" if (latest and latest["metric_value"] is not None
                        and latest["target_value"] is not None
                        and latest["metric_value"] >= latest["target_value"])
        else "unknown"),
        "ledger=open vs guide=achieved — the reported contradiction")
    row("data_source_tables",
        "tensor_dev_missions + worktree artifact checks",
        "tensor_repro_verdicts", "")
    row("update_mechanism",
        "coordinator reconciliation (manual)",
        "backend/api/tensor_repro.py auto-snapshot", "")
    return field_table


def reconcile_calibers(
    dsn: Optional[str] = None,
    org_id: int = 1,
    ledger_slug: str = "KPI-REPRO-95",
) -> Dict[str, Any]:
    """Field-level caliber comparison: feature_ledger vs tensor_guide_tracker."""
    ledger = _fetch_ledger_row(dsn, ledger_slug)
    guide = _fetch_guide_snapshots(dsn, org_id)
    verdicts = _fetch_verdict_stats(dsn, org_id)
    population = _fetch_repro_population(dsn)

    field_table = build_field_table(ledger, guide, verdicts, population,
                                    ledger_slug)
    return {
        "schema": "repro_framework.caliber_reconciliation/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ledger_row": ledger,
        "guide_snapshots": guide,
        "verdict_stats": verdicts,
        "repro_task_population": population,
        "field_table": field_table,
        "root_cause": (
            "The two surfaces measure different quantities. "
            "tensor_guide_tracker.repro_rate = pass_partial/total over "
            "tensor_repro_verdicts (currently n=1, a single 'partial' row -> "
            "1.0, a degenerate denominator). feature_ledger KPI-REPRO-95 "
            "requires third-party reproduction success >=95% over the repro "
            f"task population (n={population['total']} terminal tasks; "
            "m15121 measured 74.39% at the 11-11 snapshot). The guide metric "
            "is therefore NOT a valid proxy for the ledger KPI; the ledger "
            "status 'open' is the consistent one."
        ),
    }


# ─────────────────────────── A6: true third-party repro ───────────────────


def _find_repro_entries(worktree: Path) -> List[Path]:
    """Locate executable repro entries inside a mission worktree."""
    entries: List[Path] = []
    for sub in ("docs", "artifacts", "runs", "scripts"):
        base = worktree / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.py")):
            if p.stat().st_size > 0:
                entries.append(p)

    def score(p: Path) -> int:
        name = p.name.lower()
        s = 0
        if any(k in name for k in ("repro", "verify", "measure", "run")):
            s += 2
        if p.parent.name.startswith("m"):
            s += 1
        return -s

    entries.sort(key=score)
    return entries


def _attempt_repro(worktree: Path, timeout: int = 120) -> Dict[str, Any]:
    """Run the best repro entry in a fresh process; return the verdict."""
    entries = _find_repro_entries(worktree)
    if not entries:
        return {"verdict": "no_repro_entry", "entry": None}
    entry = entries[0]
    env = dict(os.environ)
    from .deterministic import THREAD_ENV

    env.update(THREAD_ENV)
    try:
        proc = subprocess.run(
            [sys.executable, str(entry)],
            cwd=str(worktree),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"verdict": "run_failed", "entry": str(entry),
                "detail": "timeout"}
    except Exception as exc:  # noqa: BLE001
        return {"verdict": "run_failed", "entry": str(entry),
                "detail": f"exception: {exc}"}
    if proc.returncode == 0:
        return {"verdict": "reproducible", "entry": str(entry),
                "detail": "exit=0 in fresh process"}
    return {"verdict": "run_failed", "entry": str(entry),
            "detail": f"exit={proc.returncode}",
            "stderr_tail": (proc.stderr or "")[-400:]}


def third_party_repro(
    dsn: Optional[str] = None,
    n_samples: int = 24,
    worktree_base: Optional[Path] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    """True third-party reproduction of historical successful artifacts.

    Sample: the ``n_samples`` most recent succeeded repro tasks (deterministic
    selection by id desc — no randomness). Each is re-executed in a fresh,
    independent process. Verdicts:

    * ``reproducible``    — entry ran to exit 0 in the fresh process
    * ``no_worktree``     — worktree no longer retained
    * ``no_repro_entry``  — worktree exists but no executable entry found
    * ``run_failed``      — entry exists but execution failed
    """
    base = Path(worktree_base or WORKTREE_BASE)
    rows = _query(dsn,
                  "SELECT id, task_key, repo, status FROM tensor_dev_missions "
                  f"WHERE {REPRO_TASK_SQL} AND status = 'succeeded' "
                  "ORDER BY id DESC LIMIT " + str(int(n_samples)))

    items: List[Dict[str, Any]] = []
    for mid, task_key, repo, status in rows:
        mid = int(mid)
        worktree = base / f"m{mid}"
        item: Dict[str, Any] = {
            "mission_id": mid,
            "task_key": task_key,
            "repo": repo,
            "status": status,
            "worktree": str(worktree),
            "worktree_exists": worktree.is_dir(),
        }
        if not worktree.is_dir():
            item["verdict"] = "no_worktree"
        else:
            item.update(_attempt_repro(worktree, timeout=timeout))
        items.append(item)

    counts: Dict[str, int] = {}
    for it in items:
        counts[it["verdict"]] = counts.get(it["verdict"], 0) + 1
    n = len(items)
    success = counts.get("reproducible", 0)
    return {
        "schema": "repro_framework.third_party_repro/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol": (
            "deterministic sample of the most recent succeeded repro tasks; "
            "each re-executed in a fresh independent process (third party = "
            "not the original session); exit 0 => reproducible"
        ),
        "n_samples": n,
        "success": success,
        "success_rate": (success / n) if n else None,
        "target": 0.95,
        "counts": counts,
        "items": items,
    }
