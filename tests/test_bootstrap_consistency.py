"""Acceptance tests for the bootstrap consistency audit (m34687 / P34153W3-N06).

Criteria under test (thresholds frozen in prereg/p34153w3_n06_prereg.json):

* (a) synthetic injection experiment: 3 drift kinds injected into a
  bootstrap copy (WORLD date +30 d / claimed running_nodes=5 vs DB 0 /
  ledger sha256 one hex digit flipped) -> recall 3/3, false-positive 0
  (the unmutated baseline yields exactly 0 findings, each single
  injection yields exactly 1 finding of the injected rule)
* (b) real-repo run: one live audit, artefact sha256 recorded (executed
  out-of-band by the mission; here the CLI end-to-end path is exercised
  on synthetic inputs)
* (c) trap auditor on 5 synthetic traps (2 probes pass = resolved,
  3 probes fail) -> 5/5 correct judgements
* (d) zero domain semantics: the module, this test file and the fixtures
  contain no denylisted domain tokens (scanned with the in-repo
  word-level gate tools/audit/domain_leak_scan.py)
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.bootstrap_consistency import SCHEMA_VERSION  # noqa: E402
from tools.bootstrap_consistency.audit import (  # noqa: E402
    render_diff_markdown,
    run_audit,
)
from tools.bootstrap_consistency.trap_audit import (  # noqa: E402
    audit_traps,
    parse_traps,
    run_probe,
)
from tools.bootstrap_consistency.triangulate import triangulate  # noqa: E402
from tools.bootstrap_consistency.worldline import (  # noqa: E402
    parse_bootstrap_world,
    parse_world_line,
)

FIX = Path(ROOT) / "tests" / "fixtures" / "bootstrap_consistency"
BOOTSTRAP = FIX / "synthetic_bootstrap.md"
HEALTH = FIX / "synthetic_health.json"
DB_STATE = FIX / "synthetic_db_state.json"
REGISTRY = FIX / "probe_registry_synthetic.json"
NOW = datetime(2026, 12, 20, 8, 0, 0, tzinfo=timezone.utc)


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _baseline_inputs() -> tuple[dict, dict, dict, str]:
    """Baseline inputs with the health payload normalized (as the CLI does)."""
    world = parse_bootstrap_world(BOOTSTRAP.read_text(encoding="utf-8"))
    raw = _load(HEALTH)
    ledger = raw.get("capability_ledger") or {}
    health = {
        "status": raw.get("status"),
        "version": raw.get("version"),
        "ledger_path": ledger.get("path"),
        "ledger_sha256": ledger.get("sha256"),
        "fetched_at": raw.get("fetched_at", "injected"),
    }
    ledger_sha = hashlib.sha256(
        (Path(ROOT) / ledger["path"]).read_bytes()
    ).hexdigest()
    assert ledger_sha == health["ledger_sha256"]  # fixture self-consistency
    db_state = _load(DB_STATE)
    return world, health, db_state, ledger_sha


def _flip_hex(sha: str) -> str:
    ch = "0" if sha[0] != "0" else "1"
    return ch + sha[1:]


# ---------------------------------------------------------------- worldline


def test_worldline_parse_legacy_format():
    world = parse_bootstrap_world(BOOTSTRAP.read_text(encoding="utf-8"))
    assert world is not None
    assert world["ts"] == NOW
    assert world["claims"]["dispatcher_alive"] is True
    assert world["claims"]["running_nodes"] is None
    assert world["claims"]["active_plans"] is None
    assert world["lineno"] == 6


def test_worldline_parse_machine_format():
    line = "WORLD: 2026-12-23 01:49:07Z health=healthy src=GET /health"
    parsed = parse_world_line(line)
    assert parsed is not None
    assert parsed["ts"] == datetime(2026, 12, 23, 1, 49, 7, tzinfo=timezone.utc)
    assert parsed["status"] == "healthy"
    assert parsed["claims"]["dispatcher_alive"] is False


def test_worldline_claims_extraction():
    line = ("WORLD: 2026-12-20 08:00:00 dispatcher heartbeat ok "
            "running_nodes=5 active_plans=3")
    parsed = parse_world_line(line)
    assert parsed["claims"]["running_nodes"] == 5
    assert parsed["claims"]["active_plans"] == 3
    assert parsed["claims"]["dispatcher_alive"] is True


def test_worldline_missing_or_garbled():
    assert parse_world_line("no world line here") is None
    assert parse_world_line("WORLD: not-a-date 08:00:00 text") is None
    assert parse_bootstrap_world("# doc without world line\n") is None


# ------------------------------------------------- (a) injection experiment


def test_baseline_zero_findings():
    """Unmutated synthetic world: exactly 0 findings (false-positive = 0)."""
    world, health, db_state, ledger_sha = _baseline_inputs()
    findings = triangulate(world, health, db_state, ledger_sha, now=NOW)
    assert findings == []


def test_injection_date_plus_30_days():
    text = BOOTSTRAP.read_text(encoding="utf-8")
    shifted = (NOW + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    mutated = text.replace("2026-12-20 08:00:00", shifted)
    assert mutated != text
    world = parse_bootstrap_world(mutated)
    _, health, db_state, ledger_sha = _baseline_inputs()
    findings = triangulate(world, health, db_state, ledger_sha, now=NOW)
    assert len(findings) == 1
    assert findings[0]["rule"] == "R1_world_date_vs_db_heartbeat"


def test_injection_claimed_running_nodes():
    text = BOOTSTRAP.read_text(encoding="utf-8")
    mutated = text.replace(
        "dispatcher heartbeat ok", "dispatcher heartbeat ok running_nodes=5"
    )
    assert mutated != text
    world = parse_bootstrap_world(mutated)
    _, health, db_state, ledger_sha = _baseline_inputs()
    findings = triangulate(world, health, db_state, ledger_sha, now=NOW)
    assert len(findings) == 1
    assert findings[0]["rule"] == "R2a_claimed_running_nodes"
    assert findings[0]["world_value"] == 5
    assert findings[0]["live_value"] == 0


def test_injection_ledger_sha_one_digit():
    world, health, db_state, ledger_sha = _baseline_inputs()
    mutated_health = dict(health)
    mutated_health["ledger_sha256"] = _flip_hex(health["ledger_sha256"])
    findings = triangulate(world, mutated_health, db_state, ledger_sha, now=NOW)
    assert len(findings) == 1
    assert findings[0]["rule"] == "R3_ledger_sha256"


def test_injection_recall_3_of_3_and_fp_0():
    """Aggregate (a): recall 3/3, false-positive 0."""
    detected = set()
    world, health, db_state, ledger_sha = _baseline_inputs()
    assert triangulate(world, health, db_state, ledger_sha, now=NOW) == []

    text = BOOTSTRAP.read_text(encoding="utf-8")
    shifted = (NOW + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    w1 = parse_bootstrap_world(text.replace("2026-12-20 08:00:00", shifted))
    f1 = triangulate(w1, health, db_state, ledger_sha, now=NOW)
    assert [f["rule"] for f in f1] == ["R1_world_date_vs_db_heartbeat"]
    detected.add("R1_world_date_vs_db_heartbeat")

    w2 = parse_bootstrap_world(
        text.replace("dispatcher heartbeat ok",
                     "dispatcher heartbeat ok running_nodes=5")
    )
    f2 = triangulate(w2, health, db_state, ledger_sha, now=NOW)
    assert [f["rule"] for f in f2] == ["R2a_claimed_running_nodes"]
    detected.add("R2a_claimed_running_nodes")

    h3 = dict(health)
    h3["ledger_sha256"] = _flip_hex(health["ledger_sha256"])
    f3 = triangulate(world, h3, db_state, ledger_sha, now=NOW)
    assert [f["rule"] for f in f3] == ["R3_ledger_sha256"]
    detected.add("R3_ledger_sha256")

    assert len(detected) == 3  # recall 3/3
    # no injection produced more findings than the injected rule (fp = 0)


# ------------------------------------------------------- (c) trap auditor


def test_trap_audit_5_of_5():
    traps = parse_traps(BOOTSTRAP.read_text(encoding="utf-8"))
    assert len(traps) == 5
    rows = audit_traps(traps, _load(REGISTRY))
    expected = ["STALE", "STALE", "VALID", "VALID", "VALID"]
    assert [r["status"] for r in rows] == expected
    assert [r["probe_result"] for r in rows] == [True, True, False, False, False]


def test_trap_append_only_preserved():
    """Downgrade never deletes or rewrites the entry text."""
    traps = parse_traps(BOOTSTRAP.read_text(encoding="utf-8"))
    rows = audit_traps(traps, _load(REGISTRY))
    for trap, row in zip(traps, rows):
        assert row["text"] == trap["text"]
        assert row["date"] == trap["date"]
    stale = [r for r in rows if r["status"] == "STALE"]
    assert len(stale) == 2


def test_trap_probe_missing_no_downgrade():
    traps = parse_traps(BOOTSTRAP.read_text(encoding="utf-8"))
    rows = audit_traps(traps, {})
    assert all(r["status"] == "PROBE_MISSING" for r in rows)
    assert all(r["probe_result"] is None for r in rows)


def test_probe_endpoint_exists_hermetic():
    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert run_probe({"type": "endpoint_exists",
                          "url": f"http://127.0.0.1:{port}/ping"}) is True
    finally:
        server.shutdown()
        server.server_close()
    # after shutdown the same probe must fail (connection refused)
    assert run_probe({"type": "endpoint_exists",
                      "url": f"http://127.0.0.1:{port}/ping"}) is False


def test_probe_pattern_absent(tmp_path):
    (tmp_path / "a.txt").write_text("clean content", encoding="utf-8")
    (tmp_path / "b.txt").write_text("also clean", encoding="utf-8")
    glob = str(tmp_path / "*.txt")
    assert run_probe({"type": "pattern_absent", "glob": glob,
                      "pattern": "forbidden_token", "min_files": 2}) is True
    (tmp_path / "c.txt").write_text("has forbidden_token here", encoding="utf-8")
    assert run_probe({"type": "pattern_absent", "glob": glob,
                      "pattern": "forbidden_token", "min_files": 2}) is False
    # inconclusive: glob matches fewer files than min_files -> fail
    assert run_probe({"type": "pattern_absent", "glob": str(tmp_path / "zzz*"),
                      "pattern": "forbidden_token", "min_files": 1}) is False


# ------------------------------------------------- (d) zero domain semantics


def test_zero_domain_scan():
    proc = subprocess.run(
        [sys.executable, str(Path(ROOT) / "tools" / "audit" / "domain_leak_scan.py"),
         "--paths",
         "tools/bootstrap_consistency",
         "tests/test_bootstrap_consistency.py",
         "tests/fixtures/bootstrap_consistency",
         "--quiet"],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )
    assert proc.returncode == 0, (
        f"domain leak scan failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
    )


# ------------------------------------------------------- CLI end-to-end (b)


def _run_cli(tmp_path: Path, extra: list[str]) -> subprocess.CompletedProcess:
    out = tmp_path / "audit.json"
    diff = tmp_path / "diff.md"
    return subprocess.run(
        [sys.executable, "-m", "tools.bootstrap_consistency.audit",
         "--bootstrap", str(BOOTSTRAP),
         "--health-json", str(HEALTH),
         "--db-state-json", str(DB_STATE),
         "--probe-registry", str(REGISTRY),
         "--repo-root", str(ROOT),
         "--now", "2026-12-20T08:00:00+00:00",
         "--out", str(out),
         "--diff-out", str(diff)],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )


def test_audit_cli_end_to_end_clean(tmp_path):
    proc = _run_cli(tmp_path, [])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads((tmp_path / "audit.json").read_text(encoding="utf-8"))
    assert report["schema_version"] == SCHEMA_VERSION
    assert report["summary"]["drift_count"] == 0
    assert report["summary"]["traps_stale"] == 2
    assert report["summary"]["traps_valid"] == 3
    assert report["summary"]["traps_probe_missing"] == 0
    expected_sha = hashlib.sha256(BOOTSTRAP.read_bytes()).hexdigest()
    assert report["bootstrap"]["sha256"] == expected_sha
    diff_md = (tmp_path / "diff.md").read_text(encoding="utf-8")
    assert "suggested diffs" in diff_md.lower()
    # STALE traps produce append-only supersession suggestions
    assert "append-only" in diff_md


def test_audit_cli_end_to_end_drift(tmp_path):
    mutated = tmp_path / "bootstrap_drift.md"
    text = BOOTSTRAP.read_text(encoding="utf-8")
    shifted = (NOW + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    mutated.write_text(text.replace("2026-12-20 08:00:00", shifted),
                       encoding="utf-8")
    out = tmp_path / "audit_drift.json"
    diff = tmp_path / "diff_drift.md"
    proc = subprocess.run(
        [sys.executable, "-m", "tools.bootstrap_consistency.audit",
         "--bootstrap", str(mutated),
         "--health-json", str(HEALTH),
         "--db-state-json", str(DB_STATE),
         "--repo-root", str(ROOT),
         "--now", "2026-12-20T08:00:00+00:00",
         "--out", str(out), "--diff-out", str(diff)],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["summary"]["drift_count"] == 1
    assert report["summary"]["drift_rules"] == ["R1_world_date_vs_db_heartbeat"]
    assert report["diff_suggestions"][0]["suggested"].startswith("WORLD: ")


def test_render_diff_markdown_empty():
    report = {
        "generated_at": "2026-12-20T08:00:00+00:00",
        "bootstrap": {"path": "x", "sha256": "y"},
        "summary": {"drift_count": 0, "traps_stale": 0,
                    "traps_valid": 0, "traps_probe_missing": 0},
        "diff_suggestions": [],
    }
    md = render_diff_markdown(report)
    assert "nothing to suggest" in md


def test_run_audit_missing_bootstrap(tmp_path):
    class _Args:
        bootstrap = str(tmp_path / "nope.md")
        health_json = str(HEALTH)
        db_state_json = str(DB_STATE)
        ledger = None
        repo_root = str(ROOT)
        probe_registry = None
        now = None
        health_url = "http://127.0.0.1:1/health"
        api_base = "http://127.0.0.1:1/api/v1"
        token_file = None

    with pytest.raises(FileNotFoundError):
        run_audit(_Args())
