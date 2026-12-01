"""注册表模型 + 触发机制单元测试。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.capability_drift import model, sandbox, trigger


def test_load_bundle_resolves_gates_and_repo_root(sandbox2):
    bundle = model.load_bundle(sandbox2.registry_dir)
    assert bundle.repo_root == sandbox2.repo.resolve()
    assert len(bundle.capabilities) == 2
    cap = bundle.capability(sandbox2.capabilities[0].id)
    assert cap is not None
    assert cap.gates, "gates must be attached from gates.json"
    assert cap.gate(cap.metrics[0]).rel_tol == pytest.approx(0.05)
    assert bundle.baseline == {}
    assert set(bundle.file_sha256) >= {"registry.json", "gates.json", "baseline.json"}


def test_duplicate_capability_id_rejected(sandbox2):
    reg = json.loads((sandbox2.registry_dir / "registry.json").read_text())
    reg["capabilities"].append(dict(reg["capabilities"][0]))
    (sandbox2.registry_dir / "registry.json").write_text(json.dumps(reg))
    with pytest.raises(model.RegistryError):
        model.load_bundle(sandbox2.registry_dir)


def test_gate_for_undeclared_metric_rejected(sandbox2):
    gates = json.loads((sandbox2.registry_dir / "gates.json").read_text())
    gates["capabilities"][sandbox2.capabilities[0].id]["bogus_metric"] = {"rel_tol": 0.1}
    (sandbox2.registry_dir / "gates.json").write_text(json.dumps(gates))
    with pytest.raises(model.RegistryError):
        model.load_bundle(sandbox2.registry_dir)


def test_capability_without_cases_rejected(sandbox2):
    reg = json.loads((sandbox2.registry_dir / "registry.json").read_text())
    reg["capabilities"][0]["cases"] = []
    (sandbox2.registry_dir / "registry.json").write_text(json.dumps(reg))
    with pytest.raises(model.RegistryError):
        model.load_bundle(sandbox2.registry_dir)


def test_missing_registry_file_raises(tmp_path):
    with pytest.raises(model.RegistryError):
        model.load_bundle(tmp_path)


def test_trigger_matches_exact_prefix_and_glob():
    cap = model.Capability(
        id="synth.x", solver="synth",
        cases=(model.Case(id="c", node="verif/test_x.py::test_x"),),
        metrics=("m",), gates=(model.Gate("m"),),
        paths=("solver/", "shared/*.h"),
    )
    assert model.affected_capabilities([cap], ["solver/kernel.py"]) == ("synth.x",)
    assert model.affected_capabilities([cap], ["shared/core.h"]) == ("synth.x",)
    assert model.affected_capabilities([cap], ["verif/test_x.py"]) == ("synth.x",)
    assert model.affected_capabilities([cap], ["docs/README.md"]) == ()
    assert model.affected_capabilities([cap], ["solver_other/kernel.py"]) == ()


def test_file_sha256_is_content_addressed(sandbox2):
    p = sandbox2.registry_dir / "gates.json"
    before = model.sha256_file(p)
    assert model.sha256_file(p) == before
    p.write_text(p.read_text() + "\n")
    assert model.sha256_file(p) != before


def test_waiver_parse_keeps_signature(sandbox2):
    sandbox.write_registry_bundle(
        sandbox2,
        waivers=[{"capability": sandbox2.capabilities[0].id, "metric": "energy_00",
                  "max_rel_err": 0.5, "reason": "r", "approver": "owner",
                  "approved_at": "2026-01-01T00:00:00+00:00", "signature": "deadbeef"}],
    )
    bundle = model.load_bundle(sandbox2.registry_dir)
    assert len(bundle.whitelist) == 1
    assert bundle.whitelist[0].capability == sandbox2.capabilities[0].id
    assert bundle.whitelist[0].signature == "deadbeef"


def test_changed_files_rejects_invalid_base_instead_of_last_commit(sandbox2):
    # A successful git show(HEAD) would hide changes in earlier push commits.
    with pytest.raises(RuntimeError, match="rev-parse"):
        trigger.changed_files(sandbox2.repo, "missing-base", "HEAD")


def test_changed_files_keeps_entire_range_and_both_rename_paths(sandbox2):
    base = trigger.git(sandbox2.repo, "rev-parse", "HEAD").strip()
    old = sandbox2.repo / "old path.py"
    old.write_text("x = 1\n", encoding="utf-8")
    sandbox.git_commit(sandbox2.repo, "add implementation")
    before_move = trigger.git(sandbox2.repo, "rev-parse", "HEAD").strip()
    old.rename(sandbox2.repo / "new path.py")
    sandbox.git_commit(sandbox2.repo, "rename implementation")
    (sandbox2.repo / "README.md").write_text("documentation\n", encoding="utf-8")
    sandbox.git_commit(sandbox2.repo, "documentation after implementation")
    assert set(trigger.changed_files(sandbox2.repo, base)) >= {"new path.py", "README.md"}
    assert set(trigger.changed_files(sandbox2.repo, before_move)) >= {
        "old path.py", "new path.py", "README.md"
    }


@pytest.mark.parametrize("path", [
    "tools/capability_drift/detector.py",
    "tools/capability_drift/requirements-ci.txt",
    ".github/workflows/capability-drift.yml",
    "registry.json", "gates.json", "baseline.json", "whitelist.json",
])
def test_shared_monitor_and_active_registry_changes_trigger_all(sandbox2, path):
    bundle = model.load_bundle(sandbox2.registry_dir)
    if "/" not in path:
        path = (sandbox2.registry_dir / path).relative_to(sandbox2.repo).as_posix()
    assert trigger.bundle_scope(bundle, [path], sandbox2.repo) == bundle.ids


def test_unrelated_paths_do_not_expand_scope(sandbox2):
    bundle = model.load_bundle(sandbox2.registry_dir)
    assert trigger.bundle_scope(bundle, ["docs/README.md", "other/config.json"], sandbox2.repo) == ()


def test_registry_at_repository_root_is_triggered_without_matching_unrelated_docs(sandbox2):
    for name in model.REGISTRY_FILES:
        source = sandbox2.registry_dir / name
        if source.exists():
            (sandbox2.repo / name).write_bytes(source.read_bytes())
    bundle = model.load_bundle(sandbox2.repo, repo_root=sandbox2.repo)
    assert trigger.bundle_scope(bundle, ["gates.json"], sandbox2.repo) == bundle.ids
    assert trigger.bundle_scope(bundle, ["docs/README.md"], sandbox2.repo) == ()
