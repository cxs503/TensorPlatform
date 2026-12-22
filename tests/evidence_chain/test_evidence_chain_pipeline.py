"""Tests for the evidence-chain pipeline (C1-C7).

All fixtures use synthetic domain names (zero domain semantics). The C3/C4
tests run against *copies* of the real ledger in a temp dir so the
production ledger is never mutated by the test suite.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.evidence_chain import ledger as ec_ledger  # noqa: E402
from tools.evidence_chain import lexicon as ec_lex  # noqa: E402
from tools.evidence_chain.pipeline import (  # noqa: E402
    RegistrationRejected,
    load_json,
    run_pipeline,
)

FIX = Path(__file__).parent / "fixtures"
CLOCK = "2026-12-22T00:00:00+00:00"


def _copy_ledger(tmp_path: Path) -> dict:
    """Copy the 4 ledger files into tmp_path; return their paths."""
    paths = {
        "ledger": tmp_path / "capability_ledger.json",
        "snapshot": tmp_path / "capabilities_snapshot.json",
        "corpus": tmp_path / "reports_corpus.json",
        "resolved": tmp_path / "capability_ledger_resolved.json",
        "table": tmp_path / "capability_ledger_table.md",
    }
    shutil.copy(ec_ledger.DEFAULT_LEDGER, paths["ledger"])
    shutil.copy(ec_ledger.DEFAULT_SNAPSHOT, paths["snapshot"])
    shutil.copy(ec_ledger.DEFAULT_CORPUS, paths["corpus"])
    # Do NOT copy resolved: leaves the C7 drift gate disarmed for the
    # first (registration) run; the pipeline rewrites it via write=True.
    return paths


def _run(tmp_path: Path, spec_file: Path, artifact_file: Path, register: bool = True):
    paths = _copy_ledger(tmp_path)
    spec = load_json(spec_file)
    artifact = load_json(artifact_file)
    out = tmp_path / "out"
    result = run_pipeline(
        spec=spec,
        artifact=artifact,
        clock=CLOCK,
        out_dir=out,
        register=register,
        ledger_path=paths["ledger"],
        snapshot_path=paths["snapshot"],
        corpus_path=paths["corpus"],
        resolved_path=paths["resolved"],
        table_path=paths["table"],
    )
    return result, paths, out


# ── C1: self-consistency gate -> registry record ──────────────────────
def test_c1_self_consistency_registry(tmp_path):
    result, paths, out = _run(tmp_path, FIX / "synthetic_spec.json", FIX / "synthetic_artifact_pass.json", register=False)
    reg = json.loads((out / "evidence_registry.json").read_text())
    sc = [r for r in reg["records"] if r["kind"] == "self_consistency"]
    assert len(sc) == 1
    rec = sc[0]
    assert rec["passed"] is True
    assert rec["timestamp"] == CLOCK  # injected clock
    assert len(rec["payload_sha256"]) == 64  # sha256
    assert rec["details"]["n_checks"] == 2
    assert rec["details"]["n_failed"] == 0


# ── C2: benchmark gate -> registry record (error + provenance) ───────
def test_c2_benchmark_registry(tmp_path):
    result, paths, out = _run(tmp_path, FIX / "synthetic_spec.json", FIX / "synthetic_artifact_pass.json", register=False)
    reg = json.loads((out / "evidence_registry.json").read_text())
    bm = [r for r in reg["records"] if r["kind"] == "benchmark"]
    assert len(bm) == 1
    rec = bm[0]
    assert rec["passed"] is True
    assert rec["details"]["tolerance"] == 0.15
    assert rec["details"]["n_cases"] == 2
    assert rec["details"]["n_failed"] == 0
    # each row carries rel_error + provenance_ok
    for row in result["gates"]["benchmark"]["rows"]:
        assert "rel_error" in row
        assert row["provenance_ok"] is True


# ── C3: both gates pass -> capability registered in ledger ───────────
def test_c3_registration(tmp_path):
    result, paths, out = _run(tmp_path, FIX / "synthetic_spec.json", FIX / "synthetic_artifact_pass.json", register=True)
    assert result["registered"] is True
    ledger = json.loads(paths["ledger"].read_text())
    caps = {c["id"]: c for c in ledger["capabilities"]}
    slug = "synthetic_domain.alpha_metric"
    assert slug in caps
    assert caps[slug]["claimed_level"] == "REAL"
    # snapshot parity
    snap = json.loads(paths["snapshot"].read_text())
    assert snap["capabilities"][slug] == "REAL"
    # corpus has the report
    corpus = json.loads(paths["corpus"].read_text())
    assert "90001" in corpus["reports"]


# ── C4: ledger check -> violations == 0 ───────────────────────────────
def test_c4_ledger_check_zero_violations(tmp_path):
    result, paths, out = _run(tmp_path, FIX / "synthetic_spec.json", FIX / "synthetic_artifact_pass.json", register=True)
    assert result["ledger_violations"] == 0, result.get("ledger_violation_list")
    assert result["registered"] is True


# ── C5: negative control -> benchmark fail -> registration refused ────
def test_c5_negative_control_refuses_registration(tmp_path):
    paths = _copy_ledger(tmp_path)
    spec = load_json(FIX / "synthetic_spec.json")
    artifact = load_json(FIX / "synthetic_artifact_fail.json")
    out = tmp_path / "out"
    with pytest.raises(RegistrationRejected):
        run_pipeline(
            spec=spec,
            artifact=artifact,
            clock=CLOCK,
            out_dir=out,
            register=True,
            ledger_path=paths["ledger"],
            snapshot_path=paths["snapshot"],
            corpus_path=paths["corpus"],
            resolved_path=paths["resolved"],
            table_path=paths["table"],
        )
    # no new capability entry
    ledger = json.loads(paths["ledger"].read_text())
    caps = {c["id"] for c in ledger["capabilities"]}
    assert "synthetic_domain.alpha_metric" not in caps
    # verdict records the rejection
    verdict = json.loads((out / "verdict.json").read_text())
    assert verdict["registered"] is False
    assert "benchmark_failed" in verdict["rejection_reason"]


# ── C6: idempotency -> two runs, same sha256 ──────────────────────────
def test_c6_idempotency(tmp_path):
    import hashlib
    spec = load_json(FIX / "synthetic_spec.json")
    artifact = load_json(FIX / "synthetic_artifact_pass.json")

    def _dry(out_dir: Path) -> tuple:
        result = run_pipeline(
            spec=spec,
            artifact=artifact,
            clock=CLOCK,
            out_dir=out_dir,
            register=False,
        )
        reg_bytes = (out_dir / "evidence_registry.json").read_bytes()
        ver_bytes = (out_dir / "verdict.json").read_bytes()
        return result["registry_sha256"], hashlib.sha256(reg_bytes).hexdigest(), hashlib.sha256(ver_bytes).hexdigest()

    h1 = _dry(tmp_path / "run1")
    h2 = _dry(tmp_path / "run2")
    # registry sha256 identical (criterion: two runs, timestamp externalized)
    assert h1[0] == h2[0]
    # registry + verdict files byte-identical
    assert h1[1] == h2[1]
    assert h1[2] == h2[2]


# ── C7: zero domain semantics -> lexicon scan hits == 0 ───────────────
def test_c7_zero_domain_semantics():
    terms = ec_lex.load_lexicon(ROOT / "config" / "evidence_chain" / "domain_lexicon.json")
    assert len(terms) > 0
    code_paths = list((ROOT / "tools" / "evidence_chain").glob("*.py"))
    test_paths = list((ROOT / "tests" / "evidence_chain").glob("*.py"))
    hits = ec_lex.scan_paths(terms, code_paths + test_paths)
    assert hits == [], f"domain-lexicon hits in pipeline code/tests: {hits}"
