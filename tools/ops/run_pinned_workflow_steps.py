"""Run named literal shell steps from a reviewed, pinned checkout.

Used by isolated cross-repository CI experiments. This is an execution
adapter, not an interpreter of arbitrary GitHub Actions expressions, and
not a replacement for the upstream repository's required CI. The caller
must approve the repository/ref, workflow blob and explicit step names.
"""
from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

import yaml


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--workflow", required=True)
    parser.add_argument("--blob", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--step", action="append", required=True)
    args = parser.parse_args()
    root = args.checkout.resolve(strict=True)
    workflow = (root / args.workflow).resolve(strict=True)
    relative = workflow.relative_to(root).as_posix()
    if git(root, "rev-parse", "HEAD") != args.head:
        raise SystemExit("pinned source HEAD differs")
    if git(root, "rev-parse", f"HEAD:{relative}") != args.blob:
        raise SystemExit("pinned workflow blob differs")
    if git(root, "hash-object", str(workflow)) != args.blob:
        raise SystemExit("working workflow bytes differ")
    data = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    steps = data["jobs"][args.job]["steps"]
    selected = []
    for name in args.step:
        rows = [s for s in steps if s.get("name") == name and isinstance(s.get("run"), str)]
        if len(rows) != 1:
            raise SystemExit(f"missing or ambiguous literal step: {name}")
        row = rows[0]
        if "${{" in row["run"] or "if" in row or "env" in row or "working-directory" in row:
            raise SystemExit(f"unsupported step execution semantics: {name}")
        selected.append((name, row["run"]))
    # Deliberately do not forward GitHub credentials, secret-bearing custom
    # environment variables, or arbitrary runner settings to the checkout.
    allowed = (
        "PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "VIRTUAL_ENV", "PYTHONPATH",
        "OMP_NUM_THREADS", "MKL_NUM_THREADS", "TORCH_DEVICE_BACKEND_AUTOLOAD",
        "CASE", "DTYPE", "POLICY", "ROUNDING", "CI",
    )
    env = {k: os.environ[k] for k in allowed if k in os.environ}
    for name, command in selected:
        print(f"execute {args.job}: {name}", flush=True)
        subprocess.run(
            ["bash", "-e", "-o", "pipefail", "-c", command],
            cwd=root, env=env, check=True,
        )


if __name__ == "__main__":
    main()
