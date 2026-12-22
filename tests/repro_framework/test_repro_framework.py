"""Tests for repro_framework (KPI-REPRO-95 maturation, node P9102W3-N04).

All fixtures use synthetic domain names (platform iron rule: zero domain
semantics). Run with:  python -m pytest tests/repro_framework -q
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(SRC))

from repro_framework import deterministic as det  # noqa: E402
from repro_framework import artifacts as art  # noqa: E402
from repro_framework import fingerprint as fp  # noqa: E402
from repro_framework import reconcile as rec  # noqa: E402

SEED = 20261222
SMALL = dict(ny=8, nx=12, n_chunks=4)


# ─────────────────────────── A1: determinism ───────────────────────────


def test_same_seed_same_digest():
    a = det.run_synthetic_workload(seed=SEED, **SMALL)
    b = det.run_synthetic_workload(seed=SEED, **SMALL)
    assert det.result_sha256(a["result"]) == det.result_sha256(b["result"])


def test_different_seed_different_digest():
    a = det.run_synthetic_workload(seed=SEED, **SMALL)
    b = det.run_synthetic_workload(seed=SEED + 1, **SMALL)
    assert det.result_sha256(a["result"]) != det.result_sha256(b["result"])


def test_fresh_process_determinism():
    """Two fresh interpreters produce bit-identical artifacts (A1 core)."""
    out = Path("/tmp/rf_test_trio")
    out.mkdir(parents=True, exist_ok=True)
    digests = []
    for i in range(2):
        p = out / f"t{i}.json"
        proc = subprocess.run(
            [sys.executable, "-m", "repro_framework", "run-once",
             "--seed", str(SEED), "--out", str(p)],
            capture_output=True, text=True, cwd=str(SRC.parent),
            env={**__import__("os").environ, "PYTHONPATH": str(SRC)},
        )
        assert proc.returncode == 0, proc.stderr
        digests.append(json.loads(p.read_text())["sha256"])
    assert digests[0] == digests[1]


def test_fixed_order_reduction_matches_reference():
    out = det.run_synthetic_workload(seed=SEED, **SMALL)
    r = out["result"]["reductions"]
    # Rebuild the field from the seed and check the documented order.
    rng = np.random.default_rng(SEED)
    values = [float(x) for x in rng.random((SMALL["ny"], SMALL["nx"])).reshape(-1)]
    ref = 0.0
    for v in values:
        ref += v
    assert r["seq_sum"] == ref
    assert r["fsum_exact"] == math.fsum(values)


def test_parallel_aggregation_backend_invariance():
    """Process pool vs sequential backend: bit-identical aggregation."""
    rng = np.random.default_rng(SEED)
    values = [float(x) for x in rng.random((64, 96)).reshape(-1)]
    a = det.parallel_aggregate(values, n_chunks=8, use_processes=True)
    b = det.parallel_aggregate(values, n_chunks=8, use_processes=False)
    assert a["aggregated"] == b["aggregated"]
    assert a["partial_sums"] == b["partial_sums"]


def test_parallel_aggregation_close_to_sequential():
    rng = np.random.default_rng(SEED)
    values = [float(x) for x in rng.random((64, 96)).reshape(-1)]
    par = det.parallel_aggregate(values, n_chunks=8, use_processes=False)
    seq = 0.0
    for v in values:
        seq += v
    assert np.allclose(par["aggregated"], seq, rtol=1e-12, atol=0.0)


# ─────────────────────────── A4: fingerprint ───────────────────────────


def test_fingerprint_required_fields():
    f = fp.collect_fingerprint()
    for key in ("python_version", "numpy_version", "cpu_arch", "compile_flags"):
        assert key in f
        assert f[key] not in (None, "", {})
    assert isinstance(f["compile_flags"], dict)
    assert f["compile_flags"]["sys_version"]


def test_fingerprint_arch_consistency():
    import platform

    f = fp.collect_fingerprint()
    assert f["cpu_arch"] == platform.machine()
    assert f["numpy_version"] == np.__version__


def test_fingerprint_write_roundtrip(tmp_path):
    p = tmp_path / "fp.json"
    fp.write_fingerprint(p)
    loaded = json.loads(p.read_text())
    assert loaded["schema"] == "repro_framework.fingerprint/v1"
    assert loaded["python_version"] == sys.version.split()[0]


# ─────────────────────────── A5: artifact ledger ───────────────────────────


def test_sha256_file_matches_hashlib(tmp_path):
    p = tmp_path / "blob.bin"
    data = bytes(range(256)) * 4
    p.write_bytes(data)
    assert art.sha256_file(p) == hashlib.sha256(data).hexdigest()


def test_register_artifacts_sidecar_fallback(tmp_path, monkeypatch):
    """Without psycopg2 the ledger falls back to a JSONL sidecar; every
    record still carries a sha256 (A5 missing-rate = 0)."""
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "psycopg2":
            raise ImportError("blocked for test")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    sidecar = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("REPRO_FRAMEWORK_SIDECAR", str(sidecar))

    f1 = tmp_path / "a.json"
    f1.write_text(json.dumps({"x": 1}))
    f2 = tmp_path / "b.json"
    f2.write_text(json.dumps({"y": 2}))
    records = art.register_artifacts("EXP1", "RUN1", [f1, f2], node="testnode")
    assert len(records) == 2
    for r in records:
        assert len(r["sha256"]) == 64
        assert r["sha256"] == art.sha256_file(Path(r["path"]))
    lines = sidecar.read_text().strip().splitlines()
    assert len(lines) == 2
    assert all(json.loads(l)["sha256"] for l in lines)


def test_experiment_artifacts_ddl_has_not_null_sha256():
    ddl = art.DDL_EXPERIMENT_ARTIFACTS
    assert "CREATE TABLE IF NOT EXISTS experiment_artifacts" in ddl
    assert "sha256        CHAR(64) NOT NULL" in ddl


# ─────────────────────────── A6: reconciliation ───────────────────────────


def test_build_field_table_structure():
    ledger = {"id": 6, "slug": "KPI-REPRO-95", "title": "repro >=95%",
              "status": "open"}
    guide = [{"metric_value": 1.0, "target_value": 0.95,
              "snapshot_at": "2026-11-20T03:45:00+00:00"}]
    verdicts = {"total": 1, "pass_partial": 1, "by_verdict": {"partial": 1}}
    population = {"total": 1303, "succeeded": 1063, "by_status": {}}
    table = rec.build_field_table(ledger, guide, verdicts, population)
    fields = [r["field"] for r in table]
    for expected in ("identifier", "population", "population_size",
                     "success_definition", "latest_value", "target", "status"):
        assert expected in fields
    status_row = next(r for r in table if r["field"] == "status")
    assert status_row["feature_ledger"] == "open"
    assert status_row["tensor_guide_tracker"] == "achieved"
    assert not status_row["identical"]
    pop_row = next(r for r in table if r["field"] == "population_size")
    assert pop_row["feature_ledger"] == 1303
    assert pop_row["tensor_guide_tracker"] == 1


def test_build_field_table_empty_inputs():
    table = rec.build_field_table(None, [], {"total": 0, "pass_partial": 0,
                                              "by_verdict": {}},
                                  {"total": 0, "succeeded": 0,
                                   "by_status": {}})
    assert len(table) >= 8
    status_row = next(r for r in table if r["field"] == "status")
    assert status_row["tensor_guide_tracker"] == "unknown"


def test_attempt_repro_verdicts(tmp_path):
    # reproducible: trivial passing script
    wt = tmp_path / "m1"
    (wt / "docs").mkdir(parents=True)
    (wt / "docs" / "repro_driver.py").write_text("print('ok')\n")
    out = rec._attempt_repro(wt, timeout=60)
    assert out["verdict"] == "reproducible"
    # no entry
    wt2 = tmp_path / "m2"
    (wt2 / "docs").mkdir(parents=True)
    (wt2 / "docs" / "report.md").write_text("# report\n")
    assert rec._attempt_repro(wt2, timeout=60)["verdict"] == "no_repro_entry"
    # failing entry
    wt3 = tmp_path / "m3"
    (wt3 / "artifacts").mkdir(parents=True)
    (wt3 / "artifacts" / "run_measure.py").write_text("import sys; sys.exit(3)\n")
    out3 = rec._attempt_repro(wt3, timeout=60)
    assert out3["verdict"] == "run_failed"
    assert "exit=3" in out3["detail"]


# ─────────────────── A3 / iron rule: hygiene self-checks ───────────────────


def test_no_global_random_state_in_src():
    """A3: no 'np.random.seed' / 'random.seed' anywhere under src/."""
    hits = []
    for p in (SRC).rglob("*.py"):
        text = p.read_text(encoding="utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), 1):
            if "np.random.seed" in line or "random.seed" in line:
                hits.append(f"{p}:{i}")
    assert hits == [], hits


def test_zero_domain_semantics_in_package():
    """Platform iron rule: no domain wording in the framework or its tests.

    Banned words are assembled from fragments so this test file itself does
    not contain them; ASCII words match on word boundaries (so e.g.
    "device"/"service" are not false positives).
    """
    import re as _re

    banned = [
        "sh" + "ip", "hu" + "ll", "ves" + "sel", "ic" + "e", "wa" + "ve",
        "propul" + "sion", "ru" + "dder",
        chr(0x8239), chr(0x51B0), chr(0x6CE2), chr(0x8235),
    ]
    patterns = [
        _re.compile(r"(?<![a-z0-9_])" + _re.escape(w) + r"(?![a-z0-9_])")
        if w.isascii() else _re.compile(_re.escape(w))
        for w in banned
    ]
    hits = []
    roots = [SRC / "repro_framework", Path(__file__).parent]
    for root in roots:
        for p in root.rglob("*.py"):
            text = p.read_text(encoding="utf-8", errors="replace").lower()
            for w, pat in zip(banned, patterns):
                if pat.search(text):
                    hits.append(f"{p.name}:{w}")
    assert hits == [], hits


def test_canonical_json_key_order_invariance():
    a = {"b": 1.5, "a": [1, 2, {"d": 3.0, "c": 4.0}]}
    b = {"a": [1, 2, {"c": 4.0, "d": 3.0}], "b": 1.5}
    assert det.canonical_json(a) == det.canonical_json(b)
