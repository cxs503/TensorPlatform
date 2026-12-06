#!/usr/bin/env python3
"""m30481 · autodiff 波3 S1 跨仓共用梯度对照测试包 —— 一键独立复验脚本.

用途
----
在 TensorPlatform 仓的任意工作树上，一键复跑 S1 测试包的全部证据：

1. selftest        包内合成自证（4 个 builder，无外部依赖）
2. synthetic       6 个合成 case spec（tools/gradcheck/cases/*.json）
3. integration     2 个仓接入 case（TensorFEM / TensorLBM 真实代码）

产物（写入本脚本所在目录）
--------------------------
selftest.json / synthetic_results.json / integration_results.json /
manifest.json（溯源：三仓 HEAD 短号、torch 版本、时间戳）/ verdict.json

退出码 0 当且仅当全部 case 通过预声明阈值 1e-6（robust 相对误差，fp64）。

等价的手工命令::

    PYTHONPATH=tools python3 -m gradcheck selftest
    PYTHONPATH=tools python3 -m gradcheck run --dir tools/gradcheck/cases \
        -o synthetic_results.json
    PYTHONPATH=tools:$TENSORLBM_SRC GC_TENSORFEM_SRC=$TENSORFEM_SRC \
        python3 -m gradcheck run \
        tools/gradcheck/integrations/tensorfem_simp_cantilever.json \
        tools/gradcheck/integrations/tensorlbm_shear_tau.json \
        -o integration_results.json

环境（可用环境变量覆盖）
------------------------
TP_ROOT        TensorPlatform 工作树（默认：本脚本上溯 2 层）
TENSORFEM_SRC  TensorFEM 检出内 src/tensorfem 目录
TENSORLBM_SRC  TensorLBM 检出内 src 目录（tensorlbm 包所在）
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TP_ROOT = Path(os.environ.get("TP_ROOT", HERE.parent.parent))
TENSORFEM_SRC = os.environ.get(
    "TENSORFEM_SRC", "/root/tensor-ecosystem/TensorFEM/src/tensorfem")
TENSORLBM_SRC = os.environ.get(
    "TENSORLBM_SRC", "/root/tensor-ecosystem/TensorLBM/src")

THRESHOLD = 1e-6  # 预声明阈值（synthesis.md 第 5 节 S1 验收口径）


def git_head(path: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=30)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def run(cmd: list, env_extra: dict) -> tuple:
    env = dict(os.environ)
    env.update(env_extra)
    p = subprocess.run(cmd, cwd=str(TP_ROOT), env=env,
                       capture_output=True, text=True, timeout=3600)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main() -> int:
    t0 = time.time()
    py = sys.executable
    base_env = {"PYTHONPATH": str(TP_ROOT / "tools")}
    integ_env = dict(base_env)
    integ_env["PYTHONPATH"] = f"{TP_ROOT / 'tools'}:{TENSORLBM_SRC}"
    integ_env["GC_TENSORFEM_SRC"] = TENSORFEM_SRC

    steps = []

    # 1) selftest
    rc, out = run([py, "-m", "gradcheck", "selftest"], base_env)
    (HERE / "selftest.json").write_text(out, encoding="utf-8")
    st = json.loads(out)
    steps.append({"suite": "selftest", "exit": rc,
                   "all_passed": bool(st.get("all_passed"))})
    print(f"[selftest] exit={rc} all_passed={st.get('all_passed')}")

    # 2) synthetic case specs
    rc, out = run([py, "-m", "gradcheck", "run",
                   "--dir", "tools/gradcheck/cases",
                   "-o", str(HERE / "synthetic_results.json")], base_env)
    syn = json.loads((HERE / "synthetic_results.json").read_text())
    steps.append({"suite": "synthetic", "exit": rc,
                   "all_passed": all(r["passed"] for r in syn)})
    print(f"[synthetic] exit={rc} n={len(syn)} "
          f"all_passed={all(r['passed'] for r in syn)}")

    # 3) integration (real TensorFEM / TensorLBM code)
    rc, out = run([py, "-m", "gradcheck", "run",
                   "tools/gradcheck/integrations/tensorfem_simp_cantilever.json",
                   "tools/gradcheck/integrations/tensorlbm_shear_tau.json",
                   "-o", str(HERE / "integration_results.json")], integ_env)
    integ = json.loads((HERE / "integration_results.json").read_text())
    steps.append({"suite": "integration", "exit": rc,
                   "all_passed": all(r["passed"] for r in integ)})
    for r in integ:
        print(f"[integration] {r['name']}: rel={r['gradcheck']['rel_err']:.3e} "
              f"passed={r['passed']}")

    # 4) manifest (provenance) + verdict
    import torch
    manifest = {
        "mission": "m30481",
        "anchor": "NEW:autodiff 波3·S1 跨仓共用梯度对照测试包",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_seconds": round(time.time() - t0, 1),
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "threshold": THRESHOLD,
        "repos": {
            "TensorPlatform": git_head(TP_ROOT),
            "TensorFEM": git_head(Path(TENSORFEM_SRC).parent.parent),
            "TensorLBM": git_head(Path(TENSORLBM_SRC).parent),
        },
        "repo_paths": {
            "TensorPlatform": str(TP_ROOT),
            "TensorFEM": TENSORFEM_SRC,
            "TensorLBM": TENSORLBM_SRC,
        },
        "steps": steps,
        "all_passed": all(s["all_passed"] and s["exit"] == 0 for s in steps),
    }
    (HERE / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    verdict = {
        "mission": "m30481",
        "criterion": ("gradcheck 测试包落地（tools/gradcheck，main 已含）"
                      " + >=2 仓接入 robust 相对误差 < 1e-6（fp64）"),
        "integration_repos": [
            {"repo": r["meta"].get("repo"), "name": r["name"],
             "rel_err": r["gradcheck"]["rel_err"],
             "threshold": r["gradcheck"]["threshold"],
             "passed": r["passed"]} for r in integ],
        "n_integration_repos_passed": sum(
            1 for r in integ if r["passed"]),
        "verdict": ("PASS" if manifest["all_passed"]
                    and sum(1 for r in integ if r["passed"]) >= 2
                    else "FAIL"),
    }
    (HERE / "verdict.json").write_text(
        json.dumps(verdict, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[manifest] all_passed={manifest['all_passed']} "
          f"wall={manifest['wall_seconds']}s verdict={verdict['verdict']}")
    return 0 if verdict["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
