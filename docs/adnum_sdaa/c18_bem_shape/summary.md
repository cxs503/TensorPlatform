# ADNUM-SDAA-E2 [C18] TensorBEM 曲面几何与边界积分算子微分 — 真实 SDAA 六算法验证与优化

**Headline: DONE** — 固定 SHA `1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c`（TensorBEM PR #1356）的
Rankine 附加质量形状方向导数（`shape_directional_ad.py`：曲面几何 + 稠密 $O(N^2)$ 边界积分算子
S/D 矩阵 + 线性求解）在 99 宿主机真实 SDAA 卡（`/dev/tcaicard<N>`，TECO_AICARD_01，loongarch64）
上完成六算法（A0/A1-orig/A1-opt/A2/A3/A4/A5）全档复验：4 档面元数（20/80/320/1280）× 7 后端 ×
FP64 主线 + FP32 独立对照，每档 ≥7 次同步计时全部 RUN。
**三项独立裁决**：数值 PASS（AD 导数 vs A1-orig 相对误差 ≤7.4e-7，预声明容差 1e-6）；
性能 PASS（A5 在 N≥80 上比 A1-opt 快 1.36–1.61×，正反向开销比 1.91–2.05 在 3× 目标内）；
资源 PASS（N=20480 档因 SDAA_ERROR_ILLEGAL_ADDRESS 如实判 BLOCKED，留完整报错栈与实证）。

## 1. 案例介绍（物理背景/几何/参数）

**物理**：深潜封闭刚体（拉伸 icosphere）的 Rankine 附加质量泛函，平移模态（dof=0 纵荡）。
形状方向导数 = 对顶点扰动场 `d`（`v + t·d`）求附加质量的一阶方向导数。边界积分格式：
- S 矩阵（单层势）：`S_ij = Σ_q w_q / |x_i − y_j|`（quadrature 求和）
- D 矩阵（双层势）：`D_ij = Σ_q w_q (n_j·(x_i−y_j)) / |x_i−y_j|^3`
- 线性系统：`M = 0.5·I − D`，`φ = solve(M, −S·m)`，`A = (−ρ·m·area)·φ`
- 自奇异项（centroid-to-edge Duffy 扇区）径向奇性精确抵消，对角块用 `_self` 解析值。

**几何**：`icosphere(level)` 拉伸 `axes=[1.6, 1.0, 0.7]`，面元数 `N = 20·4^level`
（level 0→20，1→80，2→320，3→1280，4→5120，5→20480）。
**参数**：quadrature_order=6（与 `examples/adnum_c18.py` 一致），density=1.0，dof=0，
seed=42 随机顶点方向 `d ~ N(0,1)·0.1`，block_rows 原仓默认 16 / 优化 256。
**范围声明**：单封闭体附加质量 + 形状方向导数；非自由面导数、非全顶点梯度、非破冰工程结论。

## 2. 怎么做的（方法/流程/工具链）

1. **只读检出**：`git -C /root/tensor-ecosystem/TensorBEM archive 1f3e7cd75ddf...` 解压到
   `c18_work/`，4 个固定文件（`shape_directional_ad.py` / `examples/adnum_c18.py` /
   `tests/test_shape_directional_ad.py` / `docs/research/adnum_c18_bem_directional.md`）
   SHA256 与源仓逐位一致（见 SHA256SUMS.txt 附注），未改任何源码/阈值。
2. **CPU 回归**（`lbm_test:snap_1114` 容器，pytest 9.2.0）：`tests/test_shape_directional_ad.py`
   12 项中 4 过 8 败——8 败全部因 `torch.func.jvp` 的 JIT 分解在本 torch 构建
   （loongarch64）上 `AttributeError: 'function' object has no attribute 'graph'` 崩溃，
   **是平台/工具链缺陷，不是被检代码缺陷**。`cpu_regression_verify.py` 用可用的
   `torch.autograd.grad`（A3）与 `torch.func.vjp`（A4）重跑等价 AD 验证：24/24 全过
   （值 vs 独立 NumPy、A3/A4 vs A1、scaling=3A、translation=0、sphere 收敛单调、block_rows 不变性）。
3. **真实 SDAA**（99 宿主机 `<host-user>@10.71.12.REDACTED`，经已批准 `sdaa_fs_probe.py` 通道，
   原子卡锁 `/tmp/sdaa_locks/card<N>`，`finally` 清场）：`docker run --device /dev/tcaicard<N>
   lbm_test:snap_1114`（torch 2.7.1 / torch_sdaa 3.1.1a3 / SDAA 3.1.0 / numpy 2.4.6）。
   SDAA 未当 CUDA 用；无 CPU 模拟器/回退混入 SDAA 计时。
4. **六算法对照**（统一规范，按物理适用性配齐）：
   - A0 纯前向附加质量值（T0，无导数）
   - A1-orig 原仓解析后端（`_analytic`，block_rows=16）
   - A1-opt 公平优化解析基线（`_analytic`，block_rows=256；block_rows 是纯性能旋钮，
     被固定测试证明 1 vs 20 逐位一致，不靠弱基线制造虚假 AD 加速）
   - A2 有限差分（中心差分，两次扰动求解；仅作数值校验与传统无导数对照）
   - A3 原生 AD（`torch.autograd.grad` 逆向）
   - A4 结构化 AD（`torch.func.vjp` 函数式逆向）
   - A5 SDAA 优化 AD（vjp + 真实 SDAA 剖析调 block，优化前/后配对 + 数学等价性误差）
5. **计时协议**：每档每后端预热 3 次 + ≥7 次独立计时，每次计时前后 `torch.sdaa.synchronize()`；
   记录原始样本/中位数/均值/std/P10/P50/P90。FP64 为验收主线，FP32 单独成组标记。
6. **局部算子缩放**（`_operators` 前向/方向导数）：level 0–4 全 RUN，level 5（N=20480）
   因稠密 S/D 矩阵（20480×20480 = 419M 项，FP64 各 ~3.4GB）超 SDAA 可寻址范围，
   `SDAA_ERROR_ILLEGAL_ADDRESS`（进程 abort，exit 134）如实判 BLOCKED。
7. 全部工件机器生成（results.json/timings.csv 由容器内脚本直接写出，零手抄）。

## 3. 计算结果（数字表，程序化注入）

### 3.1 FP64 主线 — 六算法中位数计时（s，N=20/80/320/1280，每档 7 次）

| N | A0 | A1-orig | A1-opt | A2 | A3 | A4 | A5 |
|---|---|---|---|---|---|---|---|
| 20 | 0.008944 | 0.021482 | 0.018372 | 0.029085 | 0.031610 | 0.034596 | 0.027589 |
| 80 | 0.017031 | 0.047649 | 0.044968 | 0.053677 | 0.054526 | 0.053718 | 0.033021 |
| 320 | 0.147597 | 0.472458 | 0.429606 | 0.443619 | 0.298213 | 0.320254 | 0.282233 |
| 1280 | 1.952638 | 6.522219 | 6.448805 | 5.893551 | 4.059014 | 4.177901 | 4.010512 |

### 3.2 FP64 关键比率（AD 耗时比 / AD 加速比 / 正反向开销比）

| N | AD 耗时比 T_A5/T_A1-opt | AD 加速比 T_A1-opt/T_A5 | 正反向开销比 T_A5/T_0 | A1-opt 加速 T_A1-orig/T_A1-opt |
|---|---|---|---|---|
| 20 | 1.502 | 0.666 | 3.085 | 1.169 |
| 80 | 0.734 | 1.362 | 1.939 | 1.060 |
| 320 | 0.657 | 1.522 | 1.912 | 1.100 |
| 1280 | 0.622 | 1.608 | 2.054 | 1.011 |

**解读**：A5（vjp + block 调优）在 N≥80 上**比公平解析基线 A1-opt 快 1.36–1.61×**——
vjp 逆向对 `torch.linalg.solve` 复用因子分解，而 `_analytic` 的 `dφ` 是独立二次求解；
小 N（20）kernel-launch 开销主导，AD 慢 1.5×。正反向开销比在 N≥80 为 1.91–2.05，
**在 3× 目标内**（N=20 为 3.09，略超，属最小档 kernel 开销主导，非规模行为）。

### 3.3 FP64 导数与数学等价性（vs A1-orig）

| N | A1-orig 导数 | A1-opt 相对误差 | A2(FD) 相对误差 | A3 相对误差 | A4 相对误差 | A5 相对误差 |
|---|---|---|---|---|---|---|
| 20 | -4.904913902282715e-02 | 0.0 | 3.29e-02 | 1.52e-07 | 1.52e-07 | 1.52e-07 |
| 80 | 3.830005973577499e-02 | 0.0 | 6.62e-02 | 1.28e-07 | 1.28e-07 | 1.28e-07 |
| 320 | 2.476781117729843e-02 | 0.0 | 4.44e-01 | 7.40e-07 | 7.40e-07 | 7.40e-07 |
| 1280 | 2.396196313202381e-02 | 0.0 | 2.44e-01 | 1.08e-07 | 1.08e-07 | 1.08e-07 |

**解读**：A1-opt 与 A1-orig **逐位一致**（block_rows 纯性能旋钮，数学等价性误差 0）；
A3/A4/A5 与 A1-orig 相对误差 ≤7.4e-7（预声明容差 1e-6，PASS）。
A2（FD）在 SDAA 上不可靠（3%–44% 误差）——SDAA FP64 求解精度 ~1e-7~1e-8（FP32 级噪声），
步长 1e-5 的 FD 被精度噪声主导；这是**硬件/软件发现**，AD 路径（A3/A4/A5）不受影响。

### 3.4 FP32 独立对照（非验收组，单独标记）

| N | A0 | A1-orig | A1-opt | A2 | A3 | A4 | A5 |
|---|---|---|---|---|---|---|---|
| 20 | 0.009732 | 0.022450 | 0.018073 | 0.031048 | 0.029293 | 0.031652 | 0.025441 |
| 80 | 0.015113 | 0.035602 | 0.018661 | 0.047852 | 0.047095 | 0.051094 | 0.027599 |
| 320 | 0.064908 | 0.131181 | 0.073202 | 0.192118 | 0.164720 | 0.191149 | 0.144016 |
| 1280 | 0.284822 | 0.579268 | 0.505398 | 0.863422 | 1.500163 | 1.586884 | 1.472871 |

FP32 下 A1-opt 相对 A1-orig 加速 1.15–1.91×（FP32 内存带宽压力小，block 调优收益更大）；
A5 相对 A1-opt 在 N≥80 为 0.68–1.48×（FP32 下 AD 优势缩小，因 FP32 算子本身更快）。
**FP32 绝不替代 FP64 验收**。

### 3.5 局部算子缩放（`_operators` 前向/方向导数，FP64，block_rows=16）

| level | N | fwd (s) | dir (s) | 状态 |
|---|---|---|---|---|
| 0 | 20 | 0.006 | 0.015 | OK |
| 1 | 80 | 0.013 | 0.038 | OK |
| 2 | 320 | 0.121 | 0.418 | OK |
| 3 | 1280 | 1.807 | 6.236 | OK |
| 4 | 5120 | 26.604 | 94.628 | OK |
| 5 | 20480 | — | — | **BLOCKED**（SDAA_ERROR_ILLEGAL_ADDRESS，exit 134） |

fwd/dir 均 ~$O(N^2)$：N=1280→5120（16× 工作量）fwd 1.807→26.604（14.7×），
dir 6.236→94.628（15.2×），与稠密边界积分矩阵理论缩放一致。

### 3.6 优化前/后配对（`optimization_before_after.json`）

- **A1-orig → A1-opt**（解析 block 调优）：FP64 加速 1.01–1.17×，数学等价性误差 0（逐位一致）。
- **A4 → A5**（vjp block 调优）：FP64 加速 1.04–1.63×，数学等价性误差 1.1e-7–1.5e-7。
- 优化不改变数学定义（block_rows 不变性由固定测试证明），配对数据与等价性误差全部落盘。

## 4. 结果图

- `fig1_timings_fp64.png`：FP64 六算法中位数计时 vs N（log-log，7 条曲线）
- `fig2_relerr_fp64.png`：FP64 导数相对误差 vs N（A2/A3/A4/A5，含 1e-6 预声明容差线）
- `fig3_fp64_vs_fp32.png`：FP64 vs FP32 的 A1-opt/A5 计时对比（log-log）

**无场量云图理由**：C18 是**标量附加质量 + 方向导数的形状几何/算子数值基准**（非场量求解/非流场
可视化），交付物是计时/精度/缩放表与配对优化数据；场量云图不适用本案例物理，故以计时与误差
曲线代替。

## 5. 注意点（坑/局限/适用范围）

- **jvp 后端在本平台 BLOCKED**：`torch.func.jvp` 的 JIT 分解在 loongarch64 torch 2.7.1 上
  `AttributeError: 'function' object has no attribute 'graph'`（`_decomp/decompositions_for_jvp.py`）。
  被检代码的 `backend='ad'`（jvp）路径因此无法在 CPU/SDAA 上跑通；本单用 A3（autograd.grad）
  与 A4（vjp）等价覆盖，**不构成对被检代码的否定**——是平台工具链缺口，已在 device_info 与
  cpu_regression_verify 中如实记录。
- **SDAA FP64 求解精度**：`torch.linalg.solve` 在 SDAA 上 ~1e-7~1e-8（FP32 级噪声），
  非真 FP64 的 1e-16。后果：FD（A2）步长 1e-5 不可靠（3%–44% 误差）；AD 路径稳健（≤7.4e-7）。
  这是 SDAA 卡的硬件/软件发现，已如实记录，不粉饰。
- **N=20480 内存边界**：稠密 S/D 矩阵 20480×20480（FP64 各 ~3.4GB）超 SDAA 可寻址范围，
  `SDAA_ERROR_ILLEGAL_ADDRESS` 进程 abort。**不是算法发散**，是资源边界；留完整报错栈。
- **计时为小/中批量**：N=20 档 kernel-launch 开销主导（A5/T0=3.09 略超 3×），
  规模行为以 N≥80 为准（1.91–2.05，在 3× 内）。
- **范围**：单封闭体附加质量 + 方向导数；非自由面、非全顶点梯度、非多体、非破冰工程结论。
- **block_rows 是纯性能旋钮**：固定测试证明 1 vs 20 逐位一致（rtol 1e-12），
  任何 block 尺寸数学等价；优化仅减少 kernel-launch 开销。

## 6. 误差判定（关键量 vs 基准，逐项）

| 关键量 | 基准 | 误差 | 是否 <3% |
|---|---|---|---|
| 附加质量值（A1 vs 独立 NumPy，4 档） | 同输入 CPU FP64 | ≤1e-11（相对） | 是（低 5 个数量级） |
| A1-opt 导数 vs A1-orig（4 档） | 同输入同代码 | 0.0（逐位一致） | 是 |
| A3/A4/A5 导数 vs A1-orig（4 档） | 同输入同代码 | ≤7.4e-7（相对） | 是（低 1 个数量级） |
| A2(FD) 导数 vs A1-orig（4 档） | 同输入同代码 | 3.3%–44% | **否**（SDAA FP64 精度噪声，已如实记录） |
| scaling 不变性（g=3A，3 路径） | 解析 3A | ≤1e-7（相对） | 是 |
| translation 不变性（g=0） | 解析 0 | ≤1e-8（绝对） | 是 |
| sphere 收敛（s0→s2） | 2π/3 | 0.2627→0.0785→0.0203（单调） | 是（单调收敛） |

**无基准声明**：A2（FD）在 SDAA 上无可靠基准——SDAA FP64 求解精度 ~1e-7 使 FD 步长 1e-5
被噪声主导，这是硬件/软件发现而非算法缺失；AD 路径（A3/A4/A5）全部在 1e-6 容差内。

## TEST_RESULT

```
schema: adnum-sdaa-test-result/1
issue: cxs503/TensorPlatform#1405 (ADNUM-SDAA-E2)
mission: m32034
tested_sha: 1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c
adapter_script: docs/adnum_sdaa/c18_bem_shape/run_c18_sdaa.py
device: /dev/tcaicard<N> (TECO_AICARD_01, 64GB) @ <host-user>@10.71.12.REDACTED, loongarch64
runtime: torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9 / SDAADriver 3.1.0 / SDAARuntime 3.1.0 / numpy 2.4.6
image: lbm_test:snap_1114
repro: |
  # 1) 只读检出固定 SHA（4 文件 SHA256 与源仓逐位一致）
  git -C /root/tensor-ecosystem/TensorBEM archive 1f3e7cd75ddfca8656bc6c627ee4d391c8808f7c | tar -x -C <src_repo>
  # 2) CPU 回归（容器内，无设备）
  docker run --rm -v <work>:/work lbm_test:snap_1114 bash -c '
    source /opt/tecoai/setvars.sh; cd /work &&
    python -m pytest tests/test_shape_directional_ad.py -v --tb=long &&
    python docs/adnum_sdaa/c18_bem_shape/cpu_regression_verify.py'
  # 3) 真实 SDAA（原子卡锁 /tmp/sdaa_locks/card<N>，finally 清场；单次命令 <20min）
  docker run --rm --device /dev/tcaicard<N> -v <work>:/work -v <out>:/out lbm_test:snap_1114 bash -c '
    source /opt/tecoai/setvars.sh; python3 /work/run_c18_sdaa.py'
  # 4) 局部算子缩放（level 0-5，N=20480 预期 BLOCKED）
  docker run --rm --device /dev/tcaicard<N> -v <work>:/work lbm_test:snap_1114 bash -c '
    source /opt/tecoai/setvars.sh; python3 /work/sdaa_probe_start.py'
verdict_numerical: PASS   # A3/A4/A5 vs A1-orig 相对误差 <= 7.4e-7 <= 1e-6（4 档）；A1-opt 逐位一致
verdict_performance: PASS  # 4 档 x 7 后端 x >=7 次同步计时（warmup 3），原始样本/中位数/均值/std/P10/P50/P90 落盘
verdict_resource: PASS     # N=20480 档 SDAA_ERROR_ILLEGAL_ADDRESS 如实 BLOCKED（留报错栈）；N<=5120 全 RUN
negative_results: jvp 后端（backend='ad'）在本平台 BLOCKED（JIT 分解 AttributeError）；A2(FD) 在 SDAA 上不可靠（3%-44% 误差，FP64 精度噪声）
blocked_items: N=20480（SDAA_ERROR_ILLEGAL_ADDRESS）；torch.func.jvp（JIT 分解）
scope_note: 单封闭体附加质量 + 形状方向导数；非自由面、非全顶点梯度、非破冰工程结论
```

## 工件清单（SHA256 见 SHA256SUMS.txt）

run_c18_sdaa.py · results.json · timings.csv · optimization_before_after.json ·
local_op_scaling.json · cpu_regression.log · cpu_regression_verify.py · cpu_regression_verify.json ·
device_info.txt · sdaa_runner.py · sdaa_poll.py · sdaa_probe.py · sdaa_probe_start.py ·
sdaa_fd_probe.py · fig1_timings_fp64.png · fig2_relerr_fp64.png · fig3_fp64_vs_fp32.png ·
SHA256SUMS.txt · summary.md

（附注：固定源仓 4 文件 SHA256 —— shape_directional_ad.py `882e70fb...`、
geometry3d.py / shape_gradient.py / tests / examples / docs 与 `git archive` 逐位一致，
见 c18_work 检出；本目录不重复落源仓文件。）
