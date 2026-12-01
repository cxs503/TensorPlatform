"""Archive and trust-boundary regressions; all evidence here is temporary test data."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pytest

from tools.evidence_collection import artifacts, cli, snapshot, spec as spec_mod
from tools.evidence_collection.grade import grade
from test_gate_and_e2e import _Handler, _stub_spec, stub_server  # noqa: F401


@pytest.fixture()
def bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ref.json").write_text('{"values": [0.25, 0.5]}', encoding="utf-8")
    (tmp_path / "ledger.json").write_text('{"capabilities": []}', encoding="utf-8")
    doc = {"schema": spec_mod.SCHEMA,
           "thresholds": {"real_tolerance_pct": 3.0, "accept_tolerance_pct": 15.0},
           "sources": {"ledger": "ledger.json", "out_dir": "artifacts/evidence_collection",
                       "runtime": {}},
           "capabilities": {"syn.alpha": {"reference": {"path": "ref.json", "value_path": "values.*"}},
                            "syn.beta": {"surface": ["/beta"]}}}
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    args = argparse.Namespace(spec=str(path), out=None, no_runtime=True, base_url=None,
                              no_tests=True, timeout=1, test_timeout=1)
    assert cli.cmd_collect(args) == 0
    out = tmp_path / doc["sources"]["out_dir"]
    return tmp_path, doc, out


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, doc):
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify(bundle):
    root, doc, out = bundle
    return snapshot.verify_snapshot(doc, out / "summary.json", root=root)


def archive(bundle):
    root, doc, out = bundle
    target = root / snapshot.DEFAULT_ARCHIVE
    snapshot.archive_snapshot(out / "summary.json", doc, target,
                              root=root, source_commit="a" * 40)
    return target


def test_archive_roundtrip_preserves_every_evidence_byte(bundle):
    root, doc, out = bundle
    before = {name: (out / name).read_bytes() for name in snapshot.required_files(doc)}
    assert verify(bundle)["pass"]
    target = archive(bundle)
    manifest = read(target / "manifest.json")
    assert manifest["collected_at"] == read(out / "summary.json")["generated_at"]
    assert set(manifest["files"]) == set(before)
    assert snapshot.validate_archive(target, doc, root=root)["pass"]
    shutil.rmtree(out)
    assert snapshot.restore_archive(target, doc, root=root)["pass"]
    assert {name: (out / name).read_bytes() for name in before} == before
    assert verify(bundle)["verified"] == 2
    assert read(out / "archive_manifest.json") == manifest


def test_online_probe_replay_and_archive_preserve_original_bytes(tmp_path, monkeypatch, stub_server):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    doc = _stub_spec(tmp_path)
    _Handler.payloads["/api/v1/beta"] = lambda request: {"double": request["value"] * 2}
    doc["capabilities"]["syn.beta"]["probes"] = [{
        "id": "sweep", "method": "POST", "path": "/api/v1/beta", "body": {"value": 1},
        "sweep": {"field": "value", "values": [1, 2, 3]},
        "criteria": [{"id": "increasing", "kind": "monotonic", "path": "double",
                      "direction": "increasing", "class": "invariant"}]}]
    spec_path = tmp_path / "spec.json"
    write(spec_path, doc)
    write(tmp_path / "ledger.json", {"capabilities": []})
    args = argparse.Namespace(spec=str(spec_path), out=None, no_runtime=False,
        base_url=stub_server, no_tests=True, timeout=2, test_timeout=2)
    assert cli.cmd_collect(args) == 0
    out = tmp_path / "out"
    report = snapshot.verify_snapshot(doc, out / "summary.json", root=tmp_path)
    assert report["pass"] and report["verified"] == 3, report
    before = {name: (out / name).read_bytes() for name in snapshot.required_files(doc)}
    target = tmp_path / "archive"
    snapshot.archive_snapshot(out / "summary.json", doc, target,
                              root=tmp_path, source_commit="a" * 40)
    shutil.rmtree(out)
    assert snapshot.restore_archive(target, doc, root=tmp_path)["pass"]
    assert {name: (out / name).read_bytes() for name in before} == before


def test_archive_uses_exact_bytes_frozen_before_validation(bundle, monkeypatch):
    root, doc, out = bundle
    original = (out / "summary.json").read_bytes()
    real_verify = snapshot.verify_snapshot
    def mutate_after_verifying(*args, **kwargs):
        result = real_verify(*args, **kwargs)
        (out / "summary.json").write_text("{}", encoding="utf-8")
        return result
    monkeypatch.setattr(snapshot, "verify_snapshot", mutate_after_verifying)
    target = archive(bundle)
    manifest = read(target / "manifest.json")
    assert (target / manifest["files"]["summary.json"]["object"]).read_bytes() == original


def test_restore_uses_exact_validated_buffers_if_archive_changes(bundle, monkeypatch):
    root, doc, out = bundle
    original = (out / "summary.json").read_bytes()
    target = archive(bundle)
    manifest = read(target / "manifest.json")
    real_validate = snapshot._validated_contents
    def mutate_after_validation(*args, **kwargs):
        result = real_validate(*args, **kwargs)
        (target / manifest["files"]["summary.json"]["object"]).write_text("{}", encoding="utf-8")
        return result
    monkeypatch.setattr(snapshot, "_validated_contents", mutate_after_validation)
    shutil.rmtree(out)
    assert snapshot.restore_archive(target, doc, root=root)["pass"]
    assert (out / "summary.json").read_bytes() == original


@pytest.mark.parametrize("relative", ["summary.json", "ledger_view.json",
    "syn.alpha/acceptance.json", "syn.beta/criteria_table.md"])
def test_missing_part_never_becomes_a_valid_archive(bundle, relative):
    root, doc, out = bundle
    (out / relative).unlink()
    assert not verify(bundle)["pass"]
    target = root / "archive"
    with pytest.raises(snapshot.SnapshotError):
        snapshot.archive_snapshot(out / "summary.json", doc, target,
                                  root=root, source_commit="a" * 40)
    assert not target.exists()


@pytest.mark.parametrize("mutation", ["empty", "truncated", "extra", "spec", "coverage", "level"])
def test_summary_tampering_fails_closed(bundle, mutation):
    _, _, out = bundle
    summary = read(out / "summary.json")
    if mutation == "empty":
        summary["capabilities"] = {}
    elif mutation == "truncated":
        del summary["capabilities"]["syn.beta"]
    elif mutation == "extra":
        summary["capabilities"]["syn.extra"] = summary["capabilities"]["syn.alpha"]
    elif mutation == "spec":
        summary["spec_sha256"] = "0" * 64
    elif mutation == "coverage":
        summary["coverage"]["covered"] = 999
    else:
        summary["capabilities"]["syn.beta"]["level"] = "REAL"
    write(out / "summary.json", summary)
    assert not verify(bundle)["pass"]


@pytest.mark.parametrize("mutation", ["digest", "identity", "resealed_level", "table", "path", "invalid_json"])
def test_acceptance_and_ledger_cannot_diverge(bundle, mutation):
    _, _, out = bundle
    ap = out / "syn.alpha/acceptance.json"
    payload = read(ap)
    if mutation == "digest":
        payload["acceptance_sha256"] = "0" * 64
        write(ap, payload)
    elif mutation == "identity":
        payload["capability"] = "syn.beta"
        write(ap, artifacts.seal(payload))
    elif mutation == "resealed_level":
        payload["level"] = "MOCK"
        write(ap, artifacts.seal(payload))
    elif mutation == "table":
        (out / "syn.alpha/criteria_table.md").write_text("tampered", encoding="utf-8")
    elif mutation == "path":
        view = read(out / "ledger_view.json")
        view["records"]["syn.alpha"]["acceptance_path"] = "../../outside.json"
        write(out / "ledger_view.json", view)
    else:
        ap.write_text("{", encoding="utf-8")
    assert not verify(bundle)["pass"]


@pytest.mark.parametrize("mutation", ["object", "missing", "unlisted", "traversal", "provenance", "spec", "timestamp"])
def test_archive_corruption_is_rejected_before_any_restore(bundle, mutation):
    root, doc, out = bundle
    target = archive(bundle)
    manifest = read(target / "manifest.json")
    obj = target / manifest["files"]["summary.json"]["object"]
    if mutation == "object":
        obj.write_text("{}", encoding="utf-8")
    elif mutation == "missing":
        obj.unlink()
    elif mutation == "unlisted":
        (target / "extra.txt").write_text("unexpected", encoding="utf-8")
    elif mutation == "traversal":
        manifest["files"]["summary.json"]["object"] = "../outside"
    elif mutation == "provenance":
        manifest["source_commit"] = "unknown"
    elif mutation == "spec":
        manifest["spec_sha256"] = "0" * 64
    else:
        manifest["collected_at"] = "1970-01-01T00:00:00Z"
    write(target / "manifest.json", manifest)
    shutil.rmtree(out)
    assert not snapshot.restore_archive(target, doc, root=root)["pass"]
    assert not out.exists()


def test_symlink_object_is_rejected_even_if_target_bytes_are_correct(bundle):
    root, doc, _ = bundle
    target = archive(bundle)
    manifest = read(target / "manifest.json")
    obj = target / manifest["files"]["summary.json"]["object"]
    outside = root / "outside.txt"
    obj.rename(outside)
    obj.symlink_to(outside)
    assert not snapshot.validate_archive(target, doc, root=root)["pass"]


def test_changed_spec_cannot_reuse_old_archive(bundle):
    root, doc, _ = bundle
    target = archive(bundle)
    doc["capabilities"]["syn.gamma"] = {"surface": ["/gamma"]}
    assert not snapshot.validate_archive(target, doc, root=root)["pass"]


@pytest.mark.parametrize("field", ["ledger_path", "ledger_sha256", "openapi_sha256", "runtime_base_url"])
def test_resealed_metadata_must_match_recorded_sources(bundle, field):
    _, _, out = bundle
    ap = out / "syn.alpha/acceptance.json"
    payload = read(ap)
    payload["inputs"][field] = "unrelated"
    payload = artifacts.seal(payload)
    write(ap, payload)
    (out / "syn.alpha/criteria_table.md").write_text(
        artifacts.table_document("syn.alpha", payload, payload["signals"], payload["inputs"]), encoding="utf-8")
    view = read(out / "ledger_view.json")
    view["records"]["syn.alpha"]["acceptance_sha256"] = payload["acceptance_sha256"]
    write(out / "ledger_view.json", view)
    assert "ACCEPTANCE_INPUTS_MISMATCH" in {f["code"] for f in verify(bundle)["failures"]}


def test_resealed_reference_from_wrong_source_is_rejected(bundle):
    _, _, out = bundle
    ap = out / "syn.alpha/acceptance.json"
    payload = read(ap)
    payload["signals"]["reference"]["path"] = "unrelated.json"
    payload = artifacts.seal(payload)
    write(ap, payload)
    view = read(out / "ledger_view.json")
    view["records"]["syn.alpha"]["acceptance_sha256"] = payload["acceptance_sha256"]
    write(out / "ledger_view.json", view)
    assert "REFERENCE_SPEC_MISMATCH" in {f["code"] for f in verify(bundle)["failures"]}


def test_acceptance_cannot_swap_ledger_after_integrity_check(bundle, monkeypatch):
    root, _, out = bundle
    alternate = root / "alternate.json"
    shutil.copyfile(out / "ledger_view.json", alternate)
    def must_not_run(*args, **kwargs):
        raise AssertionError("the unchecked ledger must not reach acceptance")
    monkeypatch.setattr(cli.gate, "evaluate", must_not_run)
    assert cli.main(["acceptance", "--spec", str(root / "spec.json"),
        "--summary", str(out / "summary.json"), "--ledger-view", str(alternate)]) == 1
    result = read(out / "acceptance_checks.json")
    assert result["checks"]["C0_snapshot_integrity"]["detail"]["failures"][-1]["code"] == "NONCANONICAL_LEDGER_VIEW"


def test_acceptance_cannot_verify_external_bundle_then_consume_canonical_one(bundle, monkeypatch):
    root, _, out = bundle
    alternate = root / "other"
    shutil.copytree(out, alternate)
    def must_not_run(*args, **kwargs):
        raise AssertionError("different bundles must not be mixed")
    monkeypatch.setattr(cli.gate, "evaluate", must_not_run)
    assert cli.main(["acceptance", "--spec", str(root / "spec.json"),
        "--summary", str(alternate / "summary.json")]) == 1
    result = read(alternate / "acceptance_checks.json")
    assert "NONCANONICAL_SUMMARY_PATH" in {f["code"] for f in
        result["checks"]["C0_snapshot_integrity"]["detail"]["failures"]}


def test_restore_never_writes_diagnostics_through_rejected_symlink(bundle):
    root, _, out = bundle
    target = archive(bundle)
    external = root / "external"
    external.mkdir()
    shutil.rmtree(out)
    out.symlink_to(external, target_is_directory=True)
    assert cli.main(["restore", "--spec", str(root / "spec.json"), "--archive", str(target)]) == 1
    assert not list(external.iterdir())


def test_missing_snapshot_cli_returns_failure_and_machine_readable_diagnostics(bundle):
    root, _, out = bundle
    shutil.rmtree(out)
    common = ["--spec", str(root / "spec.json"), "--summary", str(out / "summary.json")]
    assert cli.main(["verify", *common]) == 1
    assert read(out / "verify.json")["pass"] is False
    assert cli.main(["acceptance", *common]) == 1
    assert read(out / "acceptance_checks.json")["all_pass"] is False
    assert cli.main(["restore", "--spec", str(root / "spec.json")]) == 1
    assert read(out / "restore.json")["pass"] is False


def test_disabled_tests_do_not_count_as_executed_evidence():
    result = grade({"surface": None, "probes": [], "reference": None,
                    "tests": {"status": "SKIPPED", "totals": {}}},
                   {"real_tolerance_pct": 3.0, "accept_tolerance_pct": 15.0})
    assert result["executed_evidence_items"] == 0
    assert result["level"] == "WITHHELD"


def test_workflow_restores_then_checks_and_uploads_complete_bundle():
    repo = Path(__file__).resolve().parents[2]
    workflow = (repo / ".github/workflows/capability-audit.yml").read_text(encoding="utf-8")
    body = workflow.split("  evidence-collection:", 1)[1]
    assert body.index("cli restore") < body.index("cli verify") < body.index("cli acceptance")
    assert "artifacts/evidence_collection/\n" in body
    assert "data/evidence_collection/snapshot/\n" in body
    assert "if-no-files-found: error" in body
    assert "continue-on-error" not in body
    assert "--no-fail" not in body
