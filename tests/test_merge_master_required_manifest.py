"""Live merge entry point must have an explicit required-check manifest."""
import os
from pathlib import Path
import subprocess

import pytest

from tools.merge_master.cli import _guard, build_parser


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
@pytest.mark.parametrize("names", [[], [""], ["  "], ["backend suite", " "]])
def test_live_rejects_missing_or_blank_manifest(mode, names):
    args = build_parser().parse_args(
        [mode, "--execute"] + ["--required-check=" + n for n in names])
    with pytest.raises(SystemExit, match="requires explicit nonempty"):
        _guard(args)


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_live_accepts_explicit_names_at_entry(mode, tmp_path):
    manifest = tmp_path / "required.json"
    manifest.write_text('{"TensorPlatform":[123]}', encoding="utf-8")
    args = build_parser().parse_args(
        [mode, "--execute", "--required-check=backend suite",
         "--required-check=contract tests", "--workflow-manifest", str(manifest)])
    _guard(args)
    assert args.required_check == ["backend suite", "contract tests"]


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_live_rejects_missing_workflow_manifest_even_with_green_job_names(mode):
    args = build_parser().parse_args(
        [mode, "--execute", "--required-check=backend suite"])
    with pytest.raises(SystemExit, match="requires explicit --workflow-manifest"):
        _guard(args)


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_live_rejects_partial_workflow_manifest(mode, tmp_path):
    manifest = tmp_path / "required.json"
    manifest.write_text('{"TensorPlatform":[123]}', encoding="utf-8")
    args = build_parser().parse_args(
        [mode, "--execute", "--repos", "TensorPlatform", "TensorLBM",
         "--required-check=backend suite", "--workflow-manifest", str(manifest)])
    with pytest.raises(SystemExit, match="missing required workflow manifest for: TensorLBM"):
        _guard(args)


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_read_only_without_manifest_remains_available(mode):
    _guard(build_parser().parse_args([mode]))


def run_shell(tmp_path, names, manifest=None, mode="loop"):
    shim = tmp_path / "python3"
    shim.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("TP_MM_")}
    env.update(PATH=str(tmp_path) + os.pathsep + os.environ.get("PATH", ""),
               TP_REPO_ROOT=str(tmp_path), TP_MM_REQUIRED_CHECKS=names,
               TP_MM_ALLOW_EXECUTE="1")
    if manifest is not None:
        env["TP_MM_WORKFLOW_MANIFEST"] = manifest
    script = Path(__file__).resolve().parents[1] / "ops/merge_master/daemon.sh"
    return subprocess.run(["bash", str(script), mode], env=env,
                          capture_output=True, text=True, timeout=10)


def test_shell_preserves_exact_names_without_option_injection(tmp_path):
    result = run_shell(tmp_path, "backend suite\ncontract tests\n--disable-gate")
    assert result.returncode == 0
    args = result.stdout.splitlines()
    assert "--required-check=backend suite" in args
    assert "--required-check=contract tests" in args
    assert "--required-check=--disable-gate" in args
    assert "--disable-gate" not in args


@pytest.mark.parametrize("names", [" ", "backend suite\n\ncontract tests",
                                   "backend suite\r"])
def test_shell_rejects_blank_or_cr_names(tmp_path, names):
    result = run_shell(tmp_path, names)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "refused" in result.stderr


@pytest.mark.parametrize("mode", ["plan", "execute", "loop"])
def test_shell_forwards_workflow_manifest(tmp_path, mode):
    path = tmp_path / "required workflows.json"
    path.write_text('{"TensorPlatform":[123]}', encoding="utf-8")
    result = run_shell(tmp_path, "backend suite", str(path), mode)
    assert result.returncode == 0
    args = result.stdout.splitlines()
    assert "--workflow-manifest=" + str(path) in args
    assert "--required-check=backend suite" in args


def test_shell_manifest_path_cannot_inject_option(tmp_path):
    result = run_shell(tmp_path, "backend suite", "--disable-gate")
    assert result.returncode == 0
    args = result.stdout.splitlines()
    assert "--workflow-manifest=--disable-gate" in args
    assert "--disable-gate" not in args


@pytest.mark.parametrize("path", ["one\ntwo", "one\rtwo"])
def test_shell_rejects_multiline_manifest_path(tmp_path, path):
    result = run_shell(tmp_path, "backend suite", path)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "refused" in result.stderr


def test_shell_without_workflow_manifest_preserves_existing_mode(tmp_path):
    result = run_shell(tmp_path, "backend suite")
    assert result.returncode == 0
    assert not any(arg.startswith("--workflow-manifest")
                   for arg in result.stdout.splitlines())


@pytest.mark.parametrize("name,default", [
    ("TP_MM_REPOS", "TensorPlatform"),
    ("TP_MM_ALLOW_EXECUTE", "0"),
    ("TP_MM_REQUIRED_CHECKS", ""),
    ("TP_MM_WORKFLOW_MANIFEST", ""),
])
def test_compose_forwards_operator_config_with_safe_default(name, default):
    compose = Path(__file__).resolve().parents[1] / "deploy/merge_master/compose.yml"
    expected = '      ' + name + ': "${' + name + ':-' + default + '}"'
    assert expected in compose.read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_live_accepts_distinct_repo_job_names(mode, tmp_path):
    manifest = tmp_path / "required.json"
    manifest.write_text('{"TensorPlatform":{"workflow_ids":[123],"required_checks":["backend suite"]},'
                        '"TensorLBM":{"workflow_ids":[456],"required_checks":["Numerical integrity"]}}',
                        encoding="utf-8")
    args = build_parser().parse_args([mode, "--execute", "--repos", "TensorPlatform",
                                     "TensorLBM", "--workflow-manifest", str(manifest)])
    _guard(args)


def test_live_rejects_repo_without_job_names(tmp_path):
    manifest = tmp_path / "required.json"
    manifest.write_text('{"TensorPlatform":{"workflow_ids":[123],"required_checks":["backend suite"]},'
                        '"TensorLBM":[456]}', encoding="utf-8")
    args = build_parser().parse_args(["cycle", "--execute", "--repos", "TensorPlatform",
                                     "TensorLBM", "--workflow-manifest", str(manifest)])
    with pytest.raises(SystemExit, match="TensorLBM"):
        _guard(args)


@pytest.mark.parametrize("names", [[], [""], ["ok", "ok"], ["a\nb"], [1]])
def test_manifest_rejects_invalid_repo_job_names(tmp_path, names):
    import json
    from tools.merge_master.workflow_manifest import load_required_policy
    manifest = tmp_path / "required.json"
    manifest.write_text(json.dumps({"TensorPlatform": {
        "workflow_ids": [123], "required_checks": names}}), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid required check names"):
        load_required_policy(manifest, ["TensorPlatform"])


def test_gate_checks_only_target_repo_plus_global_names():
    from tools.merge_master.gates import GateSuite, G2
    from tools.merge_master.model import PullRequest
    gates = GateSuite(required_checks=["common"], required_checks_by_repo={
        "TensorPlatform": ["backend suite"], "TensorLBM": ["Numerical integrity"]})
    pr = PullRequest(repo="TensorLBM", number=1, head_sha="abc", state="closed")
    def check(name):
        return {"name": name, "head_sha": "abc", "status": "completed",
                "conclusion": "success"}
    def quality(names):
        return next(g for g in gates.evaluate(pr, None, [check(n) for n in names])
                    if g.gate == G2)
    assert quality(["common", "Numerical integrity"]).ok
    assert not quality(["common", "backend suite"]).ok
    assert not quality(["Numerical integrity"]).ok


from types import SimpleNamespace

import pytest

from tools.merge_master.cli import _guard_job_coverage


def args(repos, global_checks=()):
    return SimpleNamespace(repos=repos, required_check=global_checks)


@pytest.mark.parametrize("jobs,missing", [
    ({}, "TensorLBM,TensorPlatform"),
    ({"TensorPlatform": ["backend suite"]}, "TensorLBM"),
    ({"TensorLBM": ["Numerical integrity"]}, "TensorPlatform"),
    ({"TensorPlatform": ["backend suite"], "TensorLBM": []}, "TensorLBM"),
])
def test_multi_repo_global_names_cannot_replace_repository_jobs(jobs, missing):
    with pytest.raises(SystemExit, match=missing):
        _guard_job_coverage(args(["TensorPlatform", "TensorLBM"], ["common"]), jobs)


@pytest.mark.parametrize("global_checks", [[], ["common"]])
def test_multi_repo_explicit_jobs_allow_additive_global_names(global_checks):
    _guard_job_coverage(args(["TensorPlatform", "TensorLBM"], global_checks), {
        "TensorPlatform": ["backend suite"], "TensorLBM": ["Numerical integrity"],
    })


def test_single_repo_explicit_global_names_remain_compatible():
    _guard_job_coverage(args(["TensorPlatform"], ["backend suite"]), {})


def test_single_repo_without_any_required_names_is_refused():
    with pytest.raises(SystemExit, match="TensorPlatform"):
        _guard_job_coverage(args(["TensorPlatform"]), {})


def test_blank_global_name_still_refused():
    with pytest.raises(SystemExit, match="nonempty"):
        _guard_job_coverage(args(["TensorPlatform", "TensorLBM"], [" "]), {
            "TensorPlatform": ["backend suite"], "TensorLBM": ["Numerical integrity"],
        })

@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_live_guard_pins_reviewed_manifest(mode, tmp_path):
    import hashlib
    from tools.merge_master.workflow_manifest import load_required_policy
    path = tmp_path / "required.json"
    path.write_text('{"TensorPlatform":{"workflow_ids":[123,456],"required_checks":["backend suite","contract tests"]}}')
    args = build_parser().parse_args([mode, "--execute", "--workflow-manifest", str(path)])
    pin = _guard(args)
    assert pin == hashlib.sha256(path.read_bytes()).hexdigest()
    assert load_required_policy(path, args.repos, expected_sha256=pin)[0]["TensorPlatform"] == (123, 456)


@pytest.mark.parametrize("mode", ["plan", "cycle", "daemon"])
def test_guard_pin_rejects_policy_replacement(mode, tmp_path):
    from tools.merge_master.workflow_manifest import load_required_policy
    path = tmp_path / "required.json"
    path.write_text('{"TensorPlatform":{"workflow_ids":[123,456],"required_checks":["backend suite","contract tests"]}}')
    args = build_parser().parse_args([mode, "--execute", "--workflow-manifest", str(path)])
    pin = _guard(args)
    path.write_text('{"TensorPlatform":{"workflow_ids":[123],"required_checks":["backend suite"]}}')
    with pytest.raises(ValueError, match="workflow manifest changed"):
        load_required_policy(path, args.repos, expected_sha256=pin)
