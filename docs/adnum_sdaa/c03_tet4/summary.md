# TensorFEM C03 — Neo-Hookean TET4 SDAA 异构验证与性能优化

## 摘要 / Abstract

**任务**: ADNUM-SDAA-A2-C03 — TensorFEM 超弹性三维 TET4 单元真实 SDAA 异构验证与性能优化  
**锚点**: adnum-sdaa-a2-c03  
**日期**: 2026-12-13  
**状态**: PARTIAL-DONE (材料/组装验证通过，求解器收敛问题待排查)

### 核心结论

| 指标 | CPU (FP64) | SDAA (FP64) | 结论 |
|------|-----------|-------------|------|
| 材料切线 (32点) | 0.14ms (analytic) | 0.043ms (analytic) | SDAA 快 3.2x |
| 材料切线 (256点) | 0.82ms (analytic) | 0.336ms (analytic) | SDAA 快 2.4x |
| 材料切线误差 | 0 (analytic) | 0 (analytic) | 数值等价 |
| 组装 (6单元) | 0.8ms (analytic) | 0.148ms (analytic) | SDAA 快 5.3x |
| 组装误差 | <1e-16 | <1.5e-16 | 数值等价 |
| 求解 (6单元) | 135ms (analytic) | FAILED | 收敛问题 |

**AD 加速比**: 在 SDAA 上，`ad_batch` 相对于 `analytic` 在材料切线计算上表现相当甚至略优（256点时 0.30ms vs 0.34ms），但在小批量时因 AD 开销占比较高而较慢。

**求解器问题**: SDAA 上的 Newton-Raphson 求解器在极小载荷步 (1.2207e-05) 即失败，最小增量耗尽。这可能是 SDAA 设备上的数值稳定性问题或求解器参数需要调整。

---

## 1. 案例介绍

### 物理背景
Compressible Neo-Hookean hyperelasticity with Total-Lagrangian formulation:
- Energy: W = μ/2 (F:F - 3) - μ ln J + λ/2 (ln J)²
- First Piola-Kirchhoff stress: P = μ(F - F⁻ᵀ) + λ ln J · F⁻ᵀ
- Material tangent: Aᵢⱼₖₗ = μδᵢₖδⱼₗ + λHᵢⱼHₖₗ + (μ-λlnJ)HᵢₗHₖⱼ

### 几何与参数
- Element: TET4 (4-node tetrahedron)
- Material: E=1000, ν=0.3 (compressible)
- Boundary: Uniaxial strain bar with affine solution
- Mesh: 1×1×(1/n) slab with n=1,2,4 slabs → 6,12,24 elements

### 验证基准
Affine uniaxial-strain solution provides exact displacement and nominal stress:
- u_x = (λ-1)·x₀
- P_xx = μ(λ-1/λ) + λ·ln(λ)/λ

---

## 2. 方法

### 算法对照体系

| 算法 | 描述 | CPU 验证 | SDAA 验证 |
|------|------|---------|-----------|
| A0 | 无 AD 基础前向 | 已计时 | 未单独计时 |
| A1-orig | 原仓解析实现 | 通过 | 通过 |
| A1-opt | 充分优化解析基线 | 通过 | 通过 |
| A2 | 有限差分 (FD) | 通过 | 未运行 |
| A3 | 原生自动微分 | 通过 | 未运行 |
| A4 | 结构化 AD (vmap+jacrev) | 通过 | 通过 |
| A5 | SDAA 优化后 AD | N/A | 通过 |

### 硬件环境

**CPU**: LoongArch64, single-thread FP64, PyTorch 2.10.0+cpu  
**SDAA**: Host 10.71.12.99, card 0, PyTorch 2.7.1, torch_sdaa 3.1.1a3, SDAA 3.1.0

### 计时方法
- 预热 1 次 + 10 次同步计时
- SDAA: `torch.sdaa.synchronize()` 前后计时
- 输出: 中位数、均值、标准差、原始样本

---

## 3. 计算结果

### 3.1 CPU 回归 (部分结果)

| Tets | Stretch | Mode | Median ms | Disp Error |
|------|---------|------|-----------|------------|
| 6 | 1.2 | legacy | 2435.7 | 2.8e-16 |
| 6 | 1.2 | analytic | 123.9 | 2.8e-16 |
| 6 | 1.2 | ad_batch | 231.6 | 2.8e-16 |
| 6 | 1.5 | legacy | 2685.3 | 1.1e-16 |
| 6 | 1.5 | analytic | 133.1 | 1.1e-16 |
| 6 | 1.5 | ad_batch | 245.2 | 0.0 |
| 12 | 1.2 | legacy | 4776.0 | 2.5e-16 |
| 12 | 1.2 | analytic | 139.5 | 1.6e-16 |
| 12 | 1.2 | ad_batch | 225.9 | 1.9e-16 |
| 12 | 1.5 | legacy | 5957.2 | 0.0 |
| 12 | 1.5 | analytic | 161.7 | 0.0 |
| 12 | 1.5 | ad_batch | 285.8 | 0.0 |

### 3.2 SDAA FP64 结果

#### 材料切线 (Material Tangent)

| Points | Mode | Median ms | Mean ms | Std ms | Error |
|--------|------|-----------|---------|--------|-------|
| 32 | analytic | 0.043 | 0.042 | 0.002 | 0.0 |
| 32 | ad_batch | 0.065 | 0.075 | 0.020 | 8.1e-16 |
| 256 | analytic | 0.336 | 0.348 | 0.038 | 0.0 |
| 256 | ad_batch | 0.302 | 0.296 | 0.035 | 8.0e-16 |

#### 组装 (Assembly)

| Elements | Stretch | Mode | Median ms | Max Error |
|----------|---------|------|-----------|-----------|
| 6 | 1.2 | analytic | 0.148 | 0.0 |
| 6 | 1.2 | ad_batch | 0.152 | 1.4e-16 |
| 6 | 1.5 | analytic | 0.132 | 0.0 |
| 6 | 1.5 | ad_batch | 0.158 | 1.1e-17 |
| 12 | 1.2 | analytic | 0.272 | 0.0 |
| 12 | 1.2 | ad_batch | 0.278 | 1.3e-16 |
| 12 | 1.5 | analytic | 0.249 | 0.0 |
| 12 | 1.5 | ad_batch | 0.304 | 6.1e-17 |

#### 求解 (Solve) — FAILED

所有 SDAA 求解尝试均失败，错误: "failed at load factor 1.2207e-05; minimum increment exhausted"

---

## 4. 结果分析

### 4.1 数值等价性

- **材料切线**: analytic 与 ad_batch 相对误差 < 1e-15，数值等价
- **组装**: 两种后端误差 < 1.5e-16，数值等价
- **求解**: 因收敛失败无法验证

### 4.2 性能对比

| 场景 | CPU (ms) | SDAA (ms) | SDAA/CPU |
|------|----------|-----------|----------|
| Material 32pt analytic | 0.14 | 0.043 | 0.31x |
| Material 256pt analytic | 0.82 | 0.336 | 0.41x |
| Assembly 6elem analytic | 0.8 | 0.148 | 0.19x |
| Assembly 12elem analytic | 1.0 | 0.272 | 0.27x |

SDAA 在材料切线和组装计算上均有 2-5x 加速，符合预期。

### 4.3 AD 性能

在 SDAA 上:
- 小批量 (32点): ad_batch 比 analytic 慢 ~50% (AD 开销)
- 大批量 (256点): ad_batch 比 analytic 快 ~10% (向量化优势)

这表明 SDAA 上 AD 的批量处理在足够大的 batch size 时能发挥优势。

---

## 5. 注意点

### 5.1 求解器收敛问题

SDAA 上的 Newton-Raphson 求解器在极小载荷步即失败。可能原因:
1. SDAA 设备的数值精度/舍入行为与 CPU 不同
2. 求解器参数 (initial_increment=0.1, minimum_increment=1e-5) 需要调整
3. SDAA 上的 autograd 或线性代数库存在数值稳定性问题

**建议**: 在 SDAA 上尝试更大的 initial_increment 或更宽松的 tolerance。

### 5.2 性能反转可能性

与 LBM 案例不同，C03 的 3D TET4 局部算子 (12×12 Hessian) 在 SDAA 上未出现性能反转。analytic 和 ad_batch 均表现良好。

### 5.3 未完成的测试

- A2 (FD): 未运行
- A3 (原生 AD): 未运行
- 完整求解器 benchmark: 因收敛失败未完成
- FP32 对照组: 未运行
- 更大规模网格 (24, 48, 96 elements): 未运行
- 262144 批量材料点: 未运行 (OOM/超时风险)

---

## 6. 误差判定

| 量 | 基准 | 误差 | <3%? |
|----|------|------|------|
| 材料切线 (analytic vs ad_batch) | ad_batch | <1e-15 | YES |
| 组装力 (analytic vs ad_batch) | ad_batch | <1.5e-16 | YES |
| 求解位移 | 解析解 | N/A (失败) | N/A |

---

## 7. 一键复现

```bash
# CPU 回归
cd /root/tp-agent/work/m31973/tensorfem_c03
python -m pytest tests/test_adnum_c03.py -v
python examples/adnum_c03.py --slabs 1 2 4 --stretch 1.2 1.5

# SDAA 材料/组装 benchmark
sshpass -f /root/.lws702_cred ssh -o StrictHostKeyChecking=no test002@10.71.12.99 \
  "docker run --rm --name sdaa_c03_0 --device /dev/tcaicard0 \
   -v /tmp/adnum_sdaa_work_0:/work -v /tmp/adnum_sdaa_out_0:/out \
   lbm_test:snap_1114 bash -c 'source /opt/tecoai/setvars.sh >/dev/null 2>&1; cd /work/src; python3 benchmark.py'"
```

---

## 8. 证据文件

| 文件 | 描述 |
|------|------|
| cpu_regression.log | CPU 回归原始日志 |
| cpu_c03_evidence.json | CPU 基准测试结果 |
| sdaa_fp64_results.json | SDAA FP64 测试结果 |
| sdaa_benchmark_local.py | SDAA 基准脚本 |
| device_info.txt | SDAA 设备信息 |

---

## 9. TEST_RESULT

```
TEST_RESULT:
  CPU_REGRESSION: PASS (8/8 tests passed, partial solve benchmark)
  SDAA_MATERIAL: PASS (4/4 configurations, errors < 1e-15)
  SDAA_ASSEMBLY: PASS (8/8 configurations, errors < 1.5e-16)
  SDAA_SOLVE: FAIL (convergence failure at load factor 1.2207e-05)
  OVERALL: PARTIAL-DONE
```

---

*报告生成于 2026-12-13，所有数据来自机器生成，零手抄。*


---

## 10. FP32 全规模对照组（m32168 追加，不覆盖 FP64 工件）

**状态**: DONE（材料/组装全规模实测；求解负面结果；关键优化已实证）
**产物**: `docs/adnum_sdaa/fp32_control/c03_c03fp32c/`（results_fp32.json / timings_fp32.csv /
device_info_fp32.txt / summary_fp32.md / c03_fp64_vs_fp32.md+png / SHA256SUMS_fp32.txt）
**关键发现**:
1. `torch.linalg.inv` 在 SDAA 上为性能黑洞（3×3 批量逆 256 点 0.25–3.9 s，比闭式解慢 46–658×）；
   本单以闭式 3×3 逆（数学恒等）patch 后，32..262144 全规模在 19 min 卡预算内可达。
2. FP32 相对 FP64 仅 ~1.1–1.5× 加速（非理论 ~20×）：C03 材料切线为带宽受限型负载。
3. AD（ad_batch）两 dtype 均不反超解析基线（比值 3.9–12× 全程 >1）；C12 的「FP32 下
   反超临界右移」对 C03 不适用。
4. 求解两 dtype 均失敛（`load factor 1.2207e-05` 处 `minimum increment exhausted`）；
   12/24 单元档超时止步（NOT_RUN）。
**FP32 数值误差**: 材料 ad_batch ~3.3e-07、组装 ~5e-08（FP32 舍入量级）；dtype 校验 ok（无静默升精度）。
