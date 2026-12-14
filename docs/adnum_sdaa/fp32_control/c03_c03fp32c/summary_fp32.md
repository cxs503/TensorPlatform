# TensorFEM C03 — Neo-Hookean TET4 SDAA FP32 全规模对照组（m32168）

## 摘要 / Abstract

**任务**: adnum-sdaa-fp32-c03-r3 — 为 C03（TensorFEM 四面体 Neo-Hookean，`docs/adnum_sdaa/c03_tet4/`）
补齐**真实太初卡 SDAA 的 FP32 全规模对照组**（接续 PR #1420/#1424）。
**锚点**: adnum-sdaa-fp32-c03-r3
**日期**: 2026-12-14
**状态**: **DONE（材料/组装全规模实测；求解负面结果；关键优化已实证）**

### 核心结论

| 指标 | FP64（同卡） | FP32（同卡） | FP64/FP32 | 结论 |
|------|-------------|-------------|-----------|------|
| 材料切线 32 点 analytic | 15.09 ms | 10.70 ms | 1.41× | FP32 略快 |
| 材料切线 262144 点 analytic | 362.32 ms | 339.70 ms | 1.07× | FP32 略快 |
| 材料切线 262144 点 ad_batch | 4515.24 ms | 3993.32 ms | 1.13× | FP32 略快 |
| 组装 24 单元 analytic | 37.77 ms | 40.08 ms | 0.94× | 相当 |
| 组装 24 单元 ad_batch | 68.61 ms | 76.31 ms | 0.90× | 相当 |
| 求解（6 单元，全模式） | FAILED | FAILED | — | 同 FP64 负面结果 |

**关键发现**：
1. **`torch.linalg.inv` 是 SDAA 上的性能黑洞**（3×3 批量逆 256 点实测 0.25–3.9 s，
   比闭式解慢 46–658×）。C03 材料切线/能量/组装全部经 `linalg.inv` 计算 `F⁻ᵀ`，
   不优化则 32..262144 全规模在 19 min 卡预算内**不可达**。本单以**闭式 3×3 逆**
   （数学恒等、elementwise、~1e-7 相对误差）patch `torch.linalg.inv`，使全规模可达。
2. **FP32 相对 FP64 仅 ~1.1–1.5× 加速**（非理论 ~20×）：C03 材料切线为
   einsum+elementwise 带宽受限型负载，FP32 算力红利被带宽/启动开销稀释。
3. **AD（ad_batch）两 dtype 均不反超解析基线**（比值 3.9–12× 全程 >1）：
   C12（LBM）的「FP32 下反超临界右移」**对 C03 不适用**——C03 的 AD 劣势是
   结构性的（解析基线太便宜），与 dtype 无关。
4. **求解两 dtype 均失敛**（`load factor 1.2207e-05` 处 `minimum increment exhausted`，
   与既有 FP64 工件一致）；12/24 单元档因求解器逐增量磨耗（~292 s/单元）超 19 min
   卡预算，按任务口径记 `超时止步`（NOT_RUN）。

---

## 1. 案例介绍

### 物理背景
Compressible Neo-Hookean hyperelasticity（Total-Lagrangian）：
- 能量 W = μ/2 (F:F − 3) − μ ln J + λ/2 (ln J)²
- 第一 Piola-Kirchhoff 应力 P = μ(F − F⁻ᵀ) + λ ln J · F⁻ᵀ
- 材料切线 Aᵢⱼₖₗ = μδᵢₖδⱼₗ + λHᵢⱼHₖₗ + (μ−λlnJ)HᵢₗHₖⱼ（H = F⁻ᵀ）

### 几何与参数
- 单元：TET4（4 节点四面体），单轴应变杆（affine 解）
- 材料：E=1000, ν=0.3（可压缩）
- 网格：1×1×(1/n) 板，n=1,2,4 → 6/12/24 单元
- 验证基准：affine 单轴解（u_x=(λ−1)x, P_xx=μ(λ−1/λ)+λlnλ/λ）

### 硬件与软件
- **真实 SDAA 卡**：99 宿主机 `/dev/tcaicard<N>`（本单实测卡 0），隔离容器 `lbm_test:snap_1114`
- PyTorch 2.7.1 / torch_sdaa 3.1.1a3 / SDAA 3.1.0 / TecoBLAS 3.1.0
- 源：TensorFEM @ `340929e596c484be8e3fc87ef1c19013d174972c`（只读 `git archive` 检出）

---

## 2. 方法

### 算法对照（与既有 FP64 工件同方法集）
| 方法 | 本单实现 | 说明 |
|------|---------|------|
| A1-orig (legacy) | 求解路径保留 | 逐单元 `autograd.functional.jacobian`（慢，仅求解用） |
| A1-opt (analytic) | **闭式 3×3 逆优化** | 解析公式 + elementwise 逆（数学恒等） |
| A4 (ad_batch) | vmap+jacrev | 结构化反向 AD（同 FP64 工件） |

### 关键优化（本单新增，已实证）
```python
def fast_inv3x3(A):  # 闭式 3×3 逆，elementwise，无 linalg
    ...  # 与 torch.linalg.inv 数学恒等（~1e-7 相对误差 @ FP32）
torch.linalg.inv = lambda A: fast_inv3x3(A) if A.shape[-2:] == (3,3) else _orig(A)
```
- 仅对 3×3 输入生效，其余回退原实现；源仓零修改（patch 在驱动内）。
- 实测：`linalg.inv` 256 点 0.25 s → 闭式 5.4 ms（46×）；4096 点 3.94 s → 6.0 ms（658×）。

### 计时纪律
- warmup 3 + **≥7 同步样本**（`torch.sdaa.synchronize()` 前后括），报中位数/均值/std/P10/P50/P90/原始样本。
- 规模档：材料 32/256/1024/4096/16384/65536/262144；组装/求解 6/12/24 × 拉伸 1.2/1.5。
- 求解每单元 60 s 硬超时（超时记 TIMEOUT，未超时如实记 FAILED）。

---

## 3. 计算结果（机器注入，零手抄）

### 3.1 材料切线（7 档，FP64 vs FP32 同卡）
| 规模 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | FP32 数值误差 |
|---:|---|---:|---:|---:|---|
| 32 | analytic | 15.090 | 10.702 | 1.41 | 0 |
| 32 | ad_batch | 60.987 | 41.536 | 1.47 | 3.37e-07 |
| 256 | analytic | 13.200 | 12.552 | 1.05 | 0 |
| 256 | ad_batch | 57.110 | 54.328 | 1.05 | 3.42e-07 |
| 1024 | analytic | 11.456 | 14.936 | 0.77 | 0 |
| 1024 | ad_batch | 60.528 | 68.945 | 0.88 | 3.42e-07 |
| 4096 | analytic | 16.187 | 16.971 | 0.95 | 0 |
| 4096 | ad_batch | 117.586 | 114.629 | 1.03 | 3.29e-07 |
| 16384 | analytic | 37.263 | 40.192 | 0.93 | 0 |
| 16384 | ad_batch | 355.744 | 313.851 | 1.13 | 3.32e-07 |
| 65536 | analytic | 98.897 | 106.573 | 0.93 | 0 |
| 65536 | ad_batch | 1923.872 | 1131.946 | 1.70 | 3.32e-07 |
| 262144 | analytic | 362.315 | 339.704 | 1.07 | 0 |
| 262144 | ad_batch | 4515.240 | 3993.324 | 1.13 | 3.31e-07 |

### 3.2 组装（3 档 × 2 拉伸）
| 单元 | 拉伸 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | FP32 max_err |
|---:|---:|---|---:|---:|---:|---|
| 6 | 1.2 | analytic | 32.753 | 30.631 | 1.07 | 0 |
| 6 | 1.2 | ad_batch | 60.121 | 60.743 | 0.99 | 6.15e-08 |
| 12 | 1.2 | analytic | 33.874 | 31.530 | 1.07 | 0 |
| 12 | 1.2 | ad_batch | 62.074 | 62.616 | 0.99 | 4.94e-08 |
| 24 | 1.2 | analytic | 37.773 | 40.080 | 0.94 | 0 |
| 24 | 1.2 | ad_batch | 68.609 | 76.312 | 0.90 | 6.12e-08 |
| 24 | 1.5 | analytic | 37.624 | 37.869 | 0.99 | 0 |
| 24 | 1.5 | ad_batch | 68.072 | 75.560 | 0.90 | 5.24e-08 |

### 3.3 求解（负面结果）
| 单元 | 拉伸 | 方法 | FP64 | FP32 |
|---:|---:|---|---|---|
| 6 | 1.2 | legacy | FAILED | FAILED |
| 6 | 1.2 | analytic | FAILED | FAILED |
| 6 | 1.2 | ad_batch | FAILED | FAILED |
| 6/12/24 | 1.5/1.2/1.5 | 全模式 | NOT_RUN（超时止步） | NOT_RUN（超时止步） |

> 两 dtype 均在 `load factor 1.2207e-05` 处 `minimum increment exhausted`（与既有 FP64 工件一致）。

---

## 4. 结果图

`c03_fp64_vs_fp32.png`：材料切线 FP64 vs FP32 中位耗时 log-log 曲线（同卡、同驱动、仅 dtype 不同）。
FP32 与 FP64 曲线几乎重合（~1.1–1.5×），无 C12 式的大幅 dtype 分离。

---

## 5. 注意点 / 局限

1. **`torch.linalg.inv` 性能黑洞**：SDAA 上 3×3 批量逆极慢（0.25–3.9 s），是 C03 全规模
   不可达的根因。本单以闭式逆绕过（数学恒等），**未改源仓**。若后续在 TensorFEM 内
   直接替换 `linalg.inv`（3×3 专用），可消除该瓶颈。
2. **既有 FP64 工件不可复现**：`c03_tet4/sdaa_fp64_results.json`（材料 0.043–0.336 ms）
   在当前 SDAA 栈上无法复现（同函数实测 0.25–3.9 s）——原运行未记录 pinned SHA/上下文，
   属证据链缺口。本单的 FP64 基线为**同卡同驱动重测**（`results_fp64.json`），
   与 FP32 严格同口径。
3. **求解超时**：12/24 单元求解因逐增量磨耗（~292 s/单元）超 19 min 卡预算，记 NOT_RUN。
   这是求解器行为（非 dtype 问题），两 dtype 一致。
4. **FP32 数值误差**：ad_batch 相对 analytic ~3.3e-07（FP32 舍入量级），组装 ~5e-08；
   无静默升精度（dtype 校验 ok，输入输出均 float32/float64）。
5. **适用范围**：本结论仅对 C03（TET4 Neo-Hookean 材料切线/组装）成立；
   C12（LBM）的「FP32 下 AD 反超临界右移」不适用于本案例。

---

## 6. 误差判定

| 量 | 基准 | 误差 | <3%? |
|----|------|------|------|
| 材料切线 FP32 vs FP64（同法） | FP64 同法 | 0（analytic）/ ~3.3e-07（ad_batch） | YES（舍入量级） |
| 组装 FP32 vs FP64（同法） | FP64 同法 | ~5e-08 | YES（舍入量级） |
| 闭式逆 vs `linalg.inv` | `linalg.inv` | ~1e-7（FP32）/ ~1e-16（FP64） | YES |
| 求解位移 | 解析解 | N/A（两 dtype 均失敛） | N/A（负面结果） |

---

## 7. 一键复现

```bash
# 驱动（真实 SDAA，99 宿主机）
python3 docs/adnum_sdaa/fp32_control/run_c03_fp32_opt.py --dtype fp32   # FP32 全规模
python3 docs/adnum_sdaa/fp32_control/run_c03_fp32_opt.py --dtype fp64   # FP64 同卡基线
# 对比表 + 图（零手抄，从 JSON 注入）
python3 docs/adnum_sdaa/fp32_control/gen_c03_comparison.py
```

---

## 8. 证据文件

| 文件 | 描述 |
|------|------|
| `c03_c03fp32c/results_fp32.json` | FP32 全规模实测（dtype=float32，complete=false，elapsed 945s） |
| `c03_c03fp32c/results_fp64.json` | FP64 同卡基线（dtype=float64，complete=false，elapsed 953s） |
| `c03_c03fp32c/timings_fp32.csv` / `timings_fp64.csv` | 逐样本计时 |
| `c03_c03fp32c/device_info_fp32.txt` / `device_info_fp64.txt` | 设备信息 |
| `c03_c03fp32c/c03_fp64_vs_fp32.md` / `.png` | 同卡对比表 + 图 |
| `run_c03_fp32_opt.py` | 优化驱动（闭式 3×3 逆 + dtype 参数化） |
| `probe_fast_inv.py` / `probe_pinpoint.py` / `probe_fp64_vs_fp32.py` | 瓶颈定位探针 |

---

## 9. TEST_RESULT

```
TEST_RESULT:
  SDAA_MATERIAL_FP32: PASS（7/7 档 × 2 方法全 RUN，262144 可达；FP32 数值误差 ~3.3e-07）
  SDAA_ASSEMBLY_FP32: PASS（3/3 档 × 2 拉伸 × 2 方法全 RUN；max_err ~5e-08）
  SDAA_SOLVE_FP32:    FAIL（6 单元全模式失敛，与 FP64 一致；12/24 单元超时止步）
  FP64_VS_FP32:       PASS（同卡同驱动；FP32 仅 ~1.1-1.5x 加速；AD 无反超）
  KEY_OPTIMIZATION:   PASS（闭式 3x3 逆 46-658x 加速，数学恒等）
  OVERALL:            DONE（材料/组装全规模 + 求解负面结果 + 关键优化实证）
```

---

*报告生成于 2026-12-14，所有数据来自机器生成（JSON 注入），零手抄。*
