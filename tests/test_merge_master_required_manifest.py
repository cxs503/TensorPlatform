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
