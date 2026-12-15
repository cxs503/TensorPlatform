"""Offline dry-run is an inventory, not acceptance or a migration."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ops" / "taskplane" / "migrate_reopen_state.py"


@pytest.mark.parametrize("flags", [[], ["--dry-run"], ["--apply", "--dry-run"]])
def test_dry_run_never_contacts_database_or_changes_state(tmp_path, flags):
    state = tmp_path / "state.json"
    legacy = "main_red" + "_hold"
    original = json.dumps({"13": {"ci": legacy}, "11": {"ci": legacy, "pr": "x"},
                           "12": {"ci": "green"}}, indent=2).encode()
    state.write_bytes(original)
    out = tmp_path / "report.json"
    backup = tmp_path / "backup.json"
    # A sentinel executable, not a simulated database: any attempt is a failure.
    marker = tmp_path / "psql-called"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    psql = bin_dir / "psql"
    psql.write_text('#!/bin/sh\nprintf called > "$PSQL_MARKER"\nexit 91\n')
    psql.chmod(0o755)
    env = dict(os.environ, PATH=str(bin_dir), PSQL_MARKER=str(marker))
    proc = subprocess.run([sys.executable, str(SCRIPT), *flags,
                           "--state-file", str(state), "--json-out", str(out),
                           "--backup", str(backup)], capture_output=True, text=True,
                          env=env, timeout=30)
    assert not marker.exists(), "dry-run attempted to invoke psql"
    assert proc.returncode == 0, proc.stderr
    report = json.loads(out.read_text())
    assert report["mode"] == "dry-run"
    assert report["to_state"] == "reopened"
    assert report["candidates"] == 2
    assert report["applied"] == report["refused"] == 0
    assert [r["id"] for r in report["results"]] == [11, 13]
    for row in report["results"]:
        assert row["code"] == "dry_run"
        assert row["applied"] is False
        assert row["acceptance_ref"] is None
        assert row["acceptance_ref_status"] == "unresolved_dry_run"
    assert state.read_bytes() == original
    assert not backup.exists()
