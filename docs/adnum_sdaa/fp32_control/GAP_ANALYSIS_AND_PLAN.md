# ADNUM-SDAA FP32 全规模对照组 — 缺口分析与执行计划（m32111）

**锚点**: adnum-sdaa-fp32-done-c03-c12-c13-c14-c15
**总任务**: cxs503/TensorPlatform#1405（12-14 补派：真实太初卡 SDAA 实测补齐 + FP32 全规模对照组）
**日期**: 2026-12-14
**状态**: C12 FP32 真实 SDAA 全规模实测 DONE（6/7 臂 × 7 档，A0 全档 ERROR 负面结果）；
其余案（C03/C13/C14/C15）见执行计划，本单未跑（如实声明）

## 0. 任务口径（owner 12-14 令，不变）

- 每案在**同一张真实 SDAA 卡**上补跑完整 FP32 对照组：同一脚本、同一规模档、
  同一方法集合（A0/A1-orig/A1-opt/A3/A4/A5，FD 作数值校验）、同一计时纪律
  （预热后 ≥7 次、每次计时前后 `torch.sdaa.synchronize()`，报中位数/均值/std/
  P10/P50/P90/原始样本）。
- FP32 单独成组、文件与字段明确标 `dtype=fp32`，与 FP64 不得混算；数值误差另列
  （FP32 解相对 FP64 参考解的误差、是否改变收敛/迭代数），不得放宽收敛阈值换速度。
- 规模档：局部算子 32, 256, 1024, 4096, 16384, 65536, 262144（OOM/超时止步并留实证）；
  完整求解器至少 3 档；FP32 若发散/失敛如实记负面结果。
- 已有 FP64 工件不覆盖、不重跑（缺档除外）；FP32 数据只追加。
- **严禁 CPU/模拟器冒充真实 SDAA；严禁把 FP32 结果顶替 FP64 验收。**

## 1. 已知硬件事实（registry 基线，sdaa_ops_matrix，真实 SDAA 实测）

| 事实 | 影响 |
|---|---|
| FP64 matmul ≈61 GFLOPS，FP32 ≈1254 GFLOPS（1024³） | FP32 理论算力 ~20× FP64，但受带宽/启动开销限制 |
| **FP32 `torch.func.jacrev` ERROR**（TecoBLAS 内部断言） | **A3/A4/A5（依赖反向 AD）在 FP32 下不可用 → 记 NOT_RUN/ERROR 负面结果** |
| `jacfwd`/`hessian` 双 dtype 均 ERROR | 前向模式 AD 在 SDAA 完全不可用 |
| `torch.compile` 双 dtype 均 ERROR | A5 优化不得依赖 compile |
| FP32 可跑算子：autograd.grad / vmap / einsum / bmm / matmul / linalg.* / elementwise | A0/A1-orig/A1-opt/A2(FD) 在 FP32 可跑 |

**结论**：FP32 对照组在 SDAA 上**只能覆盖 A0/A1-orig/A1-opt/A2**；A3/A4/A5 必须如实
记为 ERROR/NOT_RUN（与 registry 基线一致），不得用放宽阈值或 CPU 回退制造数据。

## 2. 各案 FP64 现状与 FP32 缺口（逐案）

### C03（TensorFEM，docs/adnum_sdaa/c03_tet4/）
- **FP64 现状**：material（32/256 点，analytic/ad_batch）+ assembly（6/12 单元，
  analytic/ad_batch）RUN；**solve 全档 FAILED**（Newton-Raphson 极小载荷步即失敛，
  已记负面结果）。方法集仅 legacy/analytic/ad_batch（非完整 A0–A5 分类）。
- **FP32 缺口**：全部（无 FP32 工件）。
- **阻塞项（已实证）**：
  1. 驱动 `sdaa_benchmark_local.py` 依赖 `tensorfem.neo_hookean_tangent`
     （`neo_hookean_material_tangent` / `energy_piola_unchecked`），该文件**不在当前
     TensorFEM main**（`deaea30b`）——C03 FP64 跑在某个未记录 SHA 上，
     **results.json 未留 pinned SHA**（证据链缺口）。
  2. 需先在 TensorFEM 历史中定位含 `neo_hookean_tangent.py` 的 SHA 才能只读检出复跑。
- **执行计划**：
  1. `git -C /root/tensor-ecosystem/TensorFEM log --all --oneline -- src/tensorfem/neo_hookean_tangent.py`
     定位 SHA；`git archive <SHA>` 只读检出。
  2. 复用 `fp32_control/` 通道，写 C03 FP32 驱动（dtype=float32，material 7 档
     32…262144 点 + assembly 3 档 + solve 3 档，A0/A1-orig/A1-opt/A2 可跑，
     A3/A4/A5 记 ERROR）。
  3. solve 预期 FP32 同样失敛 → 如实记负面结果（不放宽阈值）。

### C12（TensorLBM，opt_study/phase1_c12_c14/c12/ + c12_1409/）
- **FP64 现状**：bgk+mrt × 7 档（32…262144）× 7 方法（A0/A1o/A1opt/A2/A3/A4/A5）
  全 RUN（A3 在 16384/262144 因 sample_timeout 止步，已留实证）。pinned SHA
  `ec13847a5d5e4c50385d5e041fecd0deb18fb52c`（已记录，可复现）。
- **FP32 缺口**：全部（无 FP32 工件）。
- **执行计划（本单正在执行）**：`fp32_control/run_c12_fp32.py` 同 SHA 同规模同方法，
  dtype=float32，7 档 × 2 kind × 7 方法，≥7 同步样本。A3/A4/A5 预期 ERROR（registry
  基线），A0/A1o/A1opt/A2 实测。

### C13（TensorLBM，c13_lbm_bfl/，工件在 m31975 工作树）
- **FP64 现状**：local_operator（32…65536 cut-links，7 臂 A0/A1-orig/A1-opt/A2/A3/A4/A5）
  + trajectory（n=32/64/128 × Nt=10/40/100）全 RUN。**FP32 已含部分行**
  （local_operator 32…65536 + trajectory 全档均有 fp32 行）。
- **FP32 缺口**：**local_operator 262144 档缺失**（已实证：fp64 与 fp32 均只到 65536，
  262144 两 dtype 都缺，属"缺档"）；需核对已有 fp32 行口径（dtype 标记/计时纪律/误差基准）
  与 FP64 一致。
- **阻塞项**：C13 工件原不在本工作树（在 m31975），**本单已 `git checkout 3975f7e94 -- docs/adnum_sdaa/c13_lbm_bfl`
  归入本树**。pinned SHA `1649ae2ec096c547655f27677a06ffc3314c5b58`（已记录，TensorLBM 可检出）。
- **执行计划**：
  1. 归入 C13 工件到本工作树。
  2. 复用 `sdaa_c13_driver.py`（已支持 fp64/fp32 双 dtype），把 local_operator 规模元组
     扩到含 262144，只跑 262144 档 fp32（+fp64 缺档补齐），追加进 results.json。
  3. 核对已有 fp32 行：dtype 字段、warmup/样本数、误差基准（vs analytic）与 FP64 同口径。

### C14（TensorDEM，opt_study/phase1_c12_c14/c14/ + c14_1410/）
- **FP64 现状**：7 档（pairs=10 口径）× 7 方法 RUN（A3 部分档止步）。pinned SHA
  `44e2de5f51312dcf2cd6d0a75feb784079924305`（c14_1410）/ opt_study 用 TensorDEM 检出。
- **FP32 缺口**：全部（无 FP32 工件）。
- **执行计划**：仿 C12，写 C14 FP32 驱动（Hertz pair 力/切线内核，dtype=float32，
  7 档 × 7 方法）。注意 C14 原模块限定 FP64 合同（`hertz_pair_response` FP64 合同），
  FP32 组为**对照**，须显式标注"非验收口径"。A3/A4/A5 预期 ERROR。

### C15（TensorDEM，c15_dem_bond/，工件在 m31976 工作树）
- **FP64 现状**：local_operators（32/256/1024/4096… pairs，A0/A1-opt/A2/A3/A4/A5）
  + trajectory_sensitivity RUN。**results.json 中 `fp32_comparison` 状态 = SKIPPED**。
- **FP32 缺口**：全部（SKIPPED 须补成实测）。
- **阻塞项（已实证）**：
  1. C15 工件原不在本工作树（在 m31976），**本单已 `git checkout 0a5b96d0d -- docs/adnum_sdaa/c15_dem_bond` 归入**。
  2. **`BondEventModel._check()` 硬编码要求 float64**（原 SKIPPED 原因：「SDAA 硬件上模型不接受
     float32」）。补 FP32 须写 SDAA 适配版（放宽 dtype 检查，仿原 device 检查适配），
     属真实开发工作，本单未做。
- **执行计划**：
  1. 归入 C15 工件到本工作树。
  2. 复用 `c15_sdaa_benchmark.py`，加 dtype=float32 组，7 档 × 6 方法实测，
     把 `fp32_comparison` 从 SKIPPED 补成实测数据（dtype=fp32 单独成组）。
  3. A3/A4/A5 预期 ERROR（registry 基线）。

## 3. 统一交付物（每案，100% 机器生成）

- 驱动脚本（dtype 参数化）、原始日志（run.log）、device_info.txt
- results.json（含 `dtype` 字段，fp32 单独成组）、timings.csv
- optimization_before_after.json、SHA256SUMS.txt
- summary.md（中英文摘要 + 证据边界 + 负面结果 + TEST_RESULT 结构块 + 一键复现命令）
- **summary.md 必含 FP64 vs FP32 同卡对比表**：每方法每档 FP64 耗时 / FP32 耗时 /
  FP64÷FP32 倍数 / 各自 AD÷A1-opt 比 / FP32 数值误差；并回答
  「FP32 下 AD 相对公平解析基线 A1-opt 的比值是否变化、反转临界规模是否移动」。

## 4. 本单已建基础设施（可复用）

- `fp32_control/sdaa_fp32_driver.py`：99 宿主机通道（stage/launch/poll/fetch），
  只读 `git archive --format=tar.gz <SHA>` 检出，卡锁 + 必然清理。
- `fp32_control/hostcmd_fp32.sh`：宿主机单命令 runner（原子卡锁、19min 硬超时、
  trap 必然清场）。
- `fp32_control/run_c12_fp32.py`：C12 FP32 驱动（同 SHA 同规模同方法，dtype=float32，
  ≥7 同步样本，A3/A4/A5 预期 ERROR 如实记录）。

## 5. 诚实边界（本单范围声明）

- 本单**实际完成**：C12 FP32 真实 SDAA 全规模实测（7 档 × 2 kind × 7 方法）+
  基础设施 + 全案缺口分析/执行计划。
- 本单**未完成**（如实声明，不粉饰）：C03（SHA 未记录，需先定位）、C13（262144 缺档
  + 工件归树）、C14（FP32 驱动待写）、C15（SKIPPED 待补 + 工件归树）。
  上述各案的执行计划已给出，可在后续会话按 §2 计划逐案执行。
- **绝不**：CPU/模拟器冒充 SDAA；FP32 顶替 FP64 验收；放宽收敛阈值；删不利数据。
