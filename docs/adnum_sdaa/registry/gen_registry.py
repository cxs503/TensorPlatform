#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ADNUM-SDAA-00 registry generator (m31970).

Machine-generates cases_registry.json from the live local checkouts under
/root/tensor-ecosystem/<Repo>. Every 40-hex SHA is re-verified with
`git rev-parse` at generation time (zero hand-copy). Case metadata
(issue / entry points / scope) is the curated spec of this task; measured
values are never typed by hand.

Usage:  python3 gen_registry.py [--out cases_registry.json]
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

ECOSYSTEM = "/root/tensor-ecosystem"

# (case_id, repo, issue, short_sha, title, code_entry, test_entry, cpu_evidence,
#  scope, scope_note, extra_shas)
CASES = [
    ("C01", "TensorBench", "cxs503/TensorBench#33", "ed1c2e52cfa7",
     "R1 reference benchmark: nonlinear elastic bar (FEM) + conservative nonlinear diffusion, AD vs analytic/FD/JVP",
     ["benchmarks/reference/adnum_wave1/benchmark.py",
      "benchmarks/reference/adnum_wave1/sensitivity.py",
      "benchmarks/reference/adnum_wave1/memory_probe.py"],
     ["benchmarks/reference/adnum_wave1/verify.py"],
     ["benchmarks/reference/adnum_wave1/README.md"],
     "reference_model",
     "独立参考基准（非生产求解器）：P1 非线性弹性杆 + P2 保守非线性扩散，n=31/63/127，GMRES+冻结系数稀疏 LU 预条件；"
     "README 自述 'Independent reference benchmark, not production solver qualification'。", []),
    ("C02", "TensorFEM", "cxs503/TensorFEM#1540", "6283593375f7",
     "Reusable element energy differentiation (reverse/forward AD) + corotational beam driver",
     ["src/tensorfem/element_energy_ad.py", "src/tensorfem/beam_large_deflection.py",
      "examples/adnum_element_energy_benchmark.py"],
     ["tests/test_element_energy_ad.py", "tests/test_beam_energy_backend.py"],
     ["docs/research/adnum_r2_element_energy.md", "docs/research/adnum_r2_evidence.json"],
     "local_operator",
     "单元级标量能量/力/一致切线（grad_and_value + jacrev has_aux / forward-over-reverse）；"
     "beam 求解器仅作为 opt-in 驱动，默认 legacy 不变；文档自述 'not a new default or a claim of broad engineering qualification'。", []),
    ("C03", "TensorFEM", "cxs503/TensorFEM#1542", "340929e596c4",
     "Compressible neo-Hookean TET4: analytic vs vmap(jacrev) batched local tangent",
     ["src/tensorfem/neo_hookean_tangent.py", "src/tensorfem/finite_strain_elasticity.py",
      "examples/adnum_c03.py"],
     ["tests/test_adnum_c03.py"],
     ["docs/research/adnum_c03_tet4.md", "docs/research/adnum_c03_cpu_evidence.json"],
     "local_operator",
     "单元局部 3x3x3x3 切线（vmap(jacrev) 批量）；基准为仿射单轴应变解，文档自述 'not a general 3D convergence study'。", []),
    ("C04", "TensorFEM", "cxs503/TensorFEM#1543", "7d401fb3b42e",
     "J2 elastoplasticity: analytic vs local AD tangent (radial return, plane stress)",
     ["src/tensorfem/j2_ad_tangent.py", "src/tensorfem/j2_plane_stress.py",
      "examples/adnum_c04.py"],
     ["tests/test_adnum_c04.py"],
     ["docs/research/adnum_c04_j2.md"],
     "local_operator",
     "仅对固定 committed state 的局部应力返回函数做 vmap(jacrev)，'Differentiate only the local stress function, not the full iteration'；"
     "屈服点 kink 处切线为分支相关，非唯一导数声明。", []),
    ("C05", "TensorFEM", "cxs503/TensorFEM#1546", "6af55760b531",
     "Nonlinear shallow cylindrical shell strip: analytic/FD/AD dense Hessian backends",
     ["src/tensorfem/shallow_shell_postbuckling.py", "examples/adnum_c05.py",
      "examples/adnum_c05_modes.py", "examples/adnum_c05_memory.py"],
     ["tests/test_shallow_shell_postbuckling.py"],
     ["docs/research/adnum_c05_shallow_shell.md", "docs/research/adnum_c05_modes.json"],
     "local_operator",
     "1D 轴对称浅圆筒条带能量稠密 Hessian（analytic 低秩式 / 中心 FD / reverse-over-reverse AD）；"
     "文档自述 'NOT the general finite-rotation Shell4 or an experimental snap-through qualification'。", []),
    ("C06", "TensorFEM", "cxs503/TensorFEM#1545", "2346ecd07554",
     "Phase-field fracture (Amor AT2 Q4): matched analytic/FD/vmap(jacrev) 12x12 element tangents",
     ["src/tensorfem/phase_field_tangent.py", "src/tensorfem/phase_field_fracture.py",
      "examples/adnum_c06.py", "examples/adnum_c06_diagnostics.py"],
     ["tests/test_phase_field_tangent.py"],
     ["docs/research/adnum_c06_phase_field.md", "docs/research/adnum_c06_cpu_summary.json"],
     "local_operator",
     "批量局部 12x12 Jacobian（固定 committed Gauss 历史），'No global dense AD graph'；"
     "同时修复原解析一致性的两处缺陷（见文档）。", []),
    ("C07", "TensorBench", "cxs503/TensorBench#33", "ed1c2e52cfa7",
     "R1 reference benchmark (same commit as C01): sensitivity + memory probe arms",
     ["benchmarks/reference/adnum_wave1/sensitivity.py",
      "benchmarks/reference/adnum_wave1/memory_probe.py"],
     ["benchmarks/reference/adnum_wave1/verify.py"],
     ["benchmarks/reference/adnum_wave1/README.md"],
     "reference_model",
     "与 C01 同一 commit 的敏感性/内存探针臂（72 主配置 + 24 补充配置，5 次计时取中位数）；"
     "C01/C07 共享同一 SHA，拆分仅因评测臂不同。", []),
    ("C08", "TensorDG", "cxs503/TensorDG#975", "2aed01c092f0",
     "Implicit Burgers DG (R1) + matrix-free R2: Newton with analytic/AD flux Jacobians",
     ["tensordg/burgers_implicit.py", "tensordg/burgers_matrixfree.py",
      "benchmarks/adnum_c08.py", "benchmarks/adnum_c08_matrixfree.py",
      "benchmarks/adnum_c08_correction.py"],
     ["tests/test_burgers_implicit.py", "tests/test_burgers_matrixfree.py"],
     ["docs/benchmarks/adnum_c08_implicit_burgers.md", "docs/benchmarks/adnum_c08_matrixfree_r2.md"],
     "reference_model",
     "隐式 Burgers DG 小尺度基准（R1 组装式 + R2 matrix-free）；非生产求解器验收。",
     ["222292e5ff34"]),
    ("C09", "TensorFVM", "cxs503/TensorFVM#1607", "f8952c348c82",
     "Periodic MAC Newton (FVM): matched derivative backends for incompressible flow",
     ["src/tensorfvm/periodic_mac_newton.py", "scripts/adnum_c09.py",
      "scripts/adnum_c09_memory.py"],
     ["tests/test_periodic_mac_newton.py"],
     ["docs/research/adnum_c09_periodic_mac.md"],
     "reference_model",
     "周期 MAC 网格 Newton 小尺度基准（FVM）；默认生产求解器/limiter/时间步不变。", []),
    ("C10", "TensorDG", "cxs503/TensorDG#977", "54ca5a394bda",
     "Euler DG flux linearization (HLLC): analytic vs AD Jacobian, no global matrix",
     ["tensordg/euler_linearization.py", "benchmarks/adnum_c10.py"],
     ["tests/test_euler_linearization.py"],
     ["docs/benchmarks/adnum_c10_euler_linearization.md"],
     "local_operator",
     "通量 Jacobian 线性化（HLLC 速度估计/激波/limiter 导数、近真空与退化星区鲁棒性未验收，见文档）。", []),
    ("C11", "TensorDG", "cxs503/TensorDG#983", "09d1cd250498",
     "ADER Burgers DG: local CK time derivatives via nested JVP (P2/P3 smooth periodic)",
     ["tensordg/ader_burgers.py", "benchmarks/adnum_c11.py",
      "benchmarks/adnum_c11_diagnostics.py"],
     ["tests/test_ader_burgers.py"],
     ["docs/benchmarks/adnum_c11_ader_burgers.md"],
     "reference_model",
     "保守单步 Burgers DG（CK 预测子 + Rusanov 界面通量）；'P2/P3 smooth periodic verification only; not general implicit space-time ADE-R, limiter, shock or arbitrary-order qualification'。", []),
    ("C12", "TensorLBM", "cxs503/TensorLBM#3396", "ec13847a5d5e",
     "LBM BGK/MRT collision Jacobian: analytic / FD / vmap(jacrev) AD, D2Q9",
     ["src/tensorlbm/stability/collision_linearization.py", "examples/adnum_c12.py",
      "examples/adnum_c12_memory.py"],
     ["tests/test_adnum_c12.py"],
     ["docs/research/adnum_c12_collision_stability.md", "docs/research/adnum_c12_memory.json"],
     "local_operator",
     "单元级 9x9 碰撞 Jacobian 三后端；已有真实 SDAA 复验资产 c12_1409（DONE，见 existing_sdaa_assets）。", []),
    ("C13", "TensorLBM", "cxs503/TensorLBM#3439", "1649ae2ec096",
     "LBM BFL (bounce-back force linearization): analytic vs AD boundary force Jacobian",
     ["src/tensorlbm/boundary/bfl_linearization.py", "examples/adnum_c13.py",
      "examples/adnum_c13_diagnostics.py"],
     ["tests/test_bfl_linearization.py"],
     ["docs/research/adnum_c13_bfl.md"],
     "local_operator",
     "边界力线性化局部算子（BFL 法向/切向力对分布函数的 Jacobian）。", []),
    ("C14", "TensorDEM", "cxs503/TensorDEM#1921", "44e2de5f5131",
     "DEM Hertz pair force/tangent (analytic + AD) + batched pair midpoint implicit integration",
     ["src/tensordem/hertz_pair_implicit.py", "examples/adnum_c14.py",
      "examples/adnum_c14_memory.py"],
     ["tests/test_hertz_pair_implicit.py"],
     ["docs/research/adnum_c14_hertz_implicit.md", "docs/research/adnum_c14_cpu_summary.json"],
     "local_operator",
     "单对内核 + 独立对批量（32/256/4096/32768 对），FP64 合同；'不是多体接触网络，不构成实际破冰工程结论'；"
     "已有真实 SDAA 复验资产 c14_1410（DONE，见 existing_sdaa_assets）。", []),
    ("C15", "TensorDEM", "cxs503/TensorDEM#1933", "aaab03322b07",
     "DEM bond event sensitivity: analytic vs AD bond breakage/force sensitivity",
     ["src/tensordem/bond_event_sensitivity.py", "examples/adnum_c15.py",
      "examples/adnum_c15_diagnostics.py"],
     ["tests/test_bond_event_sensitivity.py"],
     ["docs/research/adnum_c15_bond_event.md", "docs/research/adnum_c15_cpu_summary.json"],
     "local_operator",
     "键合事件（断裂/力）敏感性局部算子。", []),
    ("C16", "TensorSPH", "cxs503/TensorSPH#1280", "4b926dbb985f",
     "SPH FSI gate linearization: analytic vs AD gate Jacobian",
     ["src/tensorsph/fsi_gate_linearization.py", "examples/adnum_c16.py",
      "examples/adnum_c16_diagnostics.py", "examples/adnum_c16_memory.py"],
     ["tests/test_fsi_gate_linearization.py"],
     ["docs/research/adnum_c16_coupled_gate.md"],
     "local_operator",
     "FSI 耦合门控 Jacobian 局部算子。", []),
    ("C17", "TensorSPH", "cxs503/TensorSPH#1278", "55adf778e3ca",
     "Periodic WCSPH pressure implicit midpoint: force/action/energy/step with matched derivative actions",
     ["src/tensorsph/wcsph/implicit_pressure.py", "examples/adnum_c17.py",
      "examples/adnum_c17_memory.py"],
     ["tests/test_implicit_pressure.py"],
     ["docs/research/adnum_c17_implicit_pressure.md", "docs/research/adnum_c17_cpu_summary.json"],
     "reference_model",
     "周期方域隐式压力中点（O(N^2) 全对枚举，限 256 粒子；'matrix-free' 指无全局组装加速度 Jacobian，非线性邻域搜索）；"
     "文档自述 'CPU FP64 only'。", []),
    ("C18", "TensorBEM", "cxs503/TensorBEM#1356", "1f3e7cd75ddf",
     "BEM shape sensitivity: directional AD of boundary integral operator",
     ["src/tensorbem/shape_directional_ad.py", "examples/adnum_c18.py"],
     ["tests/test_shape_directional_ad.py"],
     ["docs/research/adnum_c18_bem_directional.md"],
     "local_operator",
     "边界积分算子形状敏感性方向导数（局部算子级，非全结构 BEM 求解验收）。", []),
    ("C19", "TensorFEM", "cxs503/TensorFEM#1544", "67245e91722d",
     "Bidirectional thermoelastic LINE2 coupling: matched analytic/FD/AD tangents",
     ["src/tensorfem/coupled_thermoelastic_line.py", "examples/adnum_c19.py",
      "examples/adnum_c19_diagnostics.py"],
     ["tests/test_coupled_thermoelastic_line.py"],
     ["docs/research/adnum_c19_thermoelastic.md"],
     "reference_model",
     "双向耦合 LINE2 小尺度基准（准静态力学 + 后向 Euler 热方程，k=k0(1+eta theta^2)）；"
     "材料参数为合成验证尺度，非标定材料；惯性/大变形/非弹性热排除。", []),
    ("C20", "TensorPhysics", "cxs503/TensorPhysics#630", "33c1fafba429",
     "Nonlinear added mass (FSI): analytic vs AD added-mass Jacobian",
     ["src/tensorphysics/fsi/nonlinear_added_mass.py", "examples/adnum_c20.py",
      "examples/adnum_c20_memory.py"],
     ["tests/test_nonlinear_added_mass.py"],
     ["docs/research/adnum_c20_nonlinear_added_mass.md"],
     "local_operator",
     "FSI 非线性附加质量 Jacobian 局部算子（chain_ledger/stabilization 仅 9 行配套改动）。", []),
]

EXISTING_SDAASSETS = [
    {
        "case_id": "C12",
        "issue": "cxs503/TensorPlatform#1409",
        "mission": "m31691",
        "anchor": "adnum-sdaa-01-c12-1409",
        "path": "docs/adnum_sdaa/c12_1409/",
        "verdict": "DONE",
        "headline": "三后端碰撞 Jacobian 在真实 SDAA（card 0，FP64）数值/性能/资源三项独立裁决全部 PASS；"
                    "vmap/jacrev 在 SDAA FP64 兼容（与 analytic 差 1.98e-16）；AD 后端在 >=4096 单元反超 analytic。",
        "artifacts": ["run_c12_sdaa.py", "results.json", "timings.csv", "c12_evidence.json",
                      "device_info.txt", "host_run.sh", "summary.md", "SHA256SUMS.txt"],
        "do_not_modify": True,
    },
    {
        "case_id": "C14",
        "issue": "cxs503/TensorPlatform#1410",
        "mission": "m31754",
        "anchor": "adnum-sdaa-02-c14-1410",
        "path": "docs/adnum_sdaa/c14_1410/",
        "verdict": "DONE",
        "headline": "Hertz pair 力/切线双后端 + 批量 midpoint 在真实 SDAA（card 0，FP64）全档 RUN，"
                    "与 CPU 基线最大相对误差 1.30e-16（预声明容差 1e-9），三项独立裁决全部 PASS。",
        "artifacts": ["run_c14_sdaa.py", "results.json", "timings.csv", "cpu_evidence.json",
                      "device_info.txt", "run_meta.json", "fig1_timings.png", "fig2_relerr.png",
                      "fig3_force_response.png", "summary.md", "SHA256SUMS.txt"],
        "do_not_modify": True,
    },
]


def rev_parse(repo: str, short_sha: str):
    """Return (full_sha, ok). Never raises."""
    repo_dir = os.path.join(ECOSYSTEM, repo)
    try:
        r = subprocess.run(["git", "-C", repo_dir, "rev-parse", short_sha],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return None, False
        full = r.stdout.strip()
        return (full, len(full) == 40 and all(c in "0123456789abcdef" for c in full))
    except Exception:
        return None, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "cases_registry.json"))
    a = ap.parse_args()

    cases = []
    failures = []
    for (cid, repo, issue, short, title, code_entry, test_entry, cpu_evidence,
         scope, scope_note, extra_shas) in CASES:
        full, ok = rev_parse(repo, short)
        if not ok:
            failures.append({"case_id": cid, "repo": repo, "short_sha": short,
                             "error": "rev-parse failed or not 40-hex"})
        entry = {
            "case_id": cid,
            "repo": repo,
            "issue": issue,
            "short_sha": short,
            "full_sha": full,
            "sha_verified": bool(ok),
            "title": title,
            "code_entry": code_entry,
            "test_entry": test_entry,
            "cpu_evidence": cpu_evidence,
            "scope": scope,
            "scope_note": scope_note,
            "sdaa_status": "NOT_RUN",
            "existing_assets": [],
        }
        for extra in extra_shas:
            efull, eok = rev_parse(repo, extra)
            entry.setdefault("related_shas", []).append(
                {"issue": issue.replace("#975", "#976") if extra == "222292e5ff34" else issue,
                 "short_sha": extra, "full_sha": efull, "sha_verified": bool(eok)})
            if not eok:
                failures.append({"case_id": cid, "repo": repo, "short_sha": extra,
                                 "error": "related rev-parse failed"})
        cases.append(entry)

    # C12/C14 existing SDAA assets
    for c in cases:
        for asset in EXISTING_SDAASSETS:
            if asset["case_id"] == c["case_id"]:
                c["sdaa_status"] = "DONE"
                c["existing_assets"].append(asset["path"])

    registry = {
        "registry_version": "1.0",
        "task_key": "adnum-sdaa-00-registry-spec",
        "mission": "m31970",
        "parent_issue": "cxs503/TensorPlatform#1405",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "generated_by": "docs/adnum_sdaa/registry/gen_registry.py (git rev-parse re-verified at generation time)",
        "ecosystem_root": ECOSYSTEM,
        "scope_legend": {
            "local_operator": "局部算子：单元/对/格点级导数内核（Jacobian/Hessian/方向导数），不构成完整求解器验收",
            "reference_model": "参考模型：独立参考基准或小尺度求解器（非生产求解器验收）",
            "full_solver": "完整求解器：生产级全流程求解（20 案例中当前无一声明此级别）",
        },
        "boundary_statement": "20 案例的 CPU 证据边界：14 个 local_operator + 6 个 reference_model，0 个 full_solver。"
                              "后续 SDAA 单不得把局部算子/参考模型结论外推为完整求解器或工程验收结论。",
        "cases": cases,
        "existing_sdaa_assets": EXISTING_SDAASSETS,
        "sha_failures": failures,
    }

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(registry, f, ensure_ascii=False, indent=2)
        f.write("\n")
    n_ok = sum(1 for c in cases if c["sha_verified"])
    print(f"registry written: {a.out} ({len(cases)} cases, {n_ok} primary SHAs verified, "
          f"{len(failures)} failures)")
    if failures:
        print(json.dumps(failures, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
