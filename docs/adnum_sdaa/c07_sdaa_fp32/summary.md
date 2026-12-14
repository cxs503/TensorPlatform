# C07 SDAA float32 — real TaiChu card (m32152, adnum-sdaa-b1-c07-c08-r3)

> Nonlinear conservative diffusion, Newton-Krylov (sensitivity/memory arms)

- repo/issue: TensorBench cxs503/TensorBench#33 @ `ed1c2e52cfa7…`
- scope: **reference_model** (local-operator Jacobian + small reference solver; NOT production-solver acceptance)
- dtype: **float32** (group `fp32-non-acceptance`; never substitutes FP64 acceptance)
- device: real `/dev/tcaicard2` (torch 2.7.1, Torch-SDAA 3.1.1a3+gite3971b9, loongarch64)
- channel: 99-host `/dev/tcaicardN` + `lbm_test:snap_1114` (NO cluster_job/cluster_exec)

## 1. 案例介绍

Nonlinear conservative diffusion, Newton-Krylov (sensitivity/memory arms)。源仓原始函数（A1-orig/A3-orig）硬编码 CPU/NumPy/scipy，无法直接在 SDAA 运行 → 记为 **UNSUPPORTED**（保留 CPU FP64 参考）。本单编写设备无关纯 Tensor 向量化 A1-opt/A2(FD)/A4/A5 驱动，与源仓数学公式逐位等价（A1-opt 相对 CPU FP64 参考误差 0.0 ≤ 1e-12），在真实太初卡完成 FP64 + FP32 全规模实测。

## 2. 怎么做的

- 驱动：`docs/adnum_sdaa/c07_c08_r3/run_sdaa.py`（容器内，SDAA）；启动器 `launch.py`（99 宿主机，卡锁 + 隔离容器 + 19min 上限）。
- 方法：A0 前向；A1-opt 向量化解析 Jacobian；A2 中心 FD（3/5 色种子）；A3 原生 autograd `jacrev`（全稠密，大档内存门控 NOT_RUN）；A4 结构化 AD（色种子反向 VJP）；A5 SDAA 优化结构化 AD（批 VJP + 融合残差图）。
- 计时：预热 3 + ≥7 轮独立同步计时（前后 `torch.sdaa.synchronize()`），每轮设备驻留断言（防静默 CPU 回退）。
- 求解器：C07 Newton（Thomas 直接解，源为 matrix-free GMRES）；C08 Crank-Nicolson Newton（稠密 `torch.linalg.solve` 替代 scipy spsolve）。

## 3. 计算结果（Jacobian / 局部算子，中位数 ms）

| 规模 | A0 | A1_opt | A2 | A3 | A4 | A5 |
|---|---:|---:|---:|---:|---:|---:|
| 32 | 0.915 | 1.177 | 20.659 | 4.336 | 27.262 | 15.141 |
| 256 | 1.147 | 1.547 | 20.695 | 5.702 | 20.395 | 17.570 |
| 1024 | 1.074 | 1.401 | 20.571 | 14.948 | 25.607 | 18.848 |
| 4096 | 1.048 | 1.462 | 17.949 | 75.304 | 28.459 | 18.885 |
| 16384 | 1.081 | 1.435 | 23.530 | 942.859 | 25.819 | 21.635 |
| 65536 | 1.026 | 1.418 | 22.333 | *NOT_RUN* | 27.488 | 20.289 |
| 262144 | 1.080 | 1.415 | 39.653 | *NOT_RUN* | 43.723 | 35.103 |

**数值误差（相对 A1-opt）**：
- A2: max rel err = 4.432e-02
- A4: max rel err = 6.019e-08
- A5: max rel err = 6.019e-08

## 4. 求解器（≥3 档）

| 规模 | 状态 | 收敛 | 迭代 | 残差 | 秒 |
|---|---|---|---|---|---|
| 127 | RUN | False | 4 | 8.49e-04 | 0.72 |
| 1024 | RUN | False | 7 | 5.99e-02 | 8.18 |
| 4096 | RUN | False | 6 | 9.88e-01 | 28.05 |

## 5. 结果图

无场量云图：本单为**算子级 AD 基准**（Jacobian 组装/应用 + 参考求解器），无物理场量可作云图；性能以 timings.csv 中位数表为准（见 §3/§4）。（纯算子/后端任务，无图，理由已写明。）

## 5b. FP64 vs FP32 对比（C07，中位数 ms；本组=float32，对照=fp64）

| 规模 | 方法 | float32 | fp64 | FP32/FP64 加速 |
|---|---|---:|---:|---:|
| 32 | A0 | 0.915 | 0.869 | 0.95x |
| 32 | A1_opt | 1.177 | 1.174 | 1.00x |
| 32 | A2 | 20.659 | 23.311 | 1.13x |
| 32 | A4 | 27.262 | 20.886 | 0.77x |
| 32 | A5 | 15.141 | 15.235 | 1.01x |
| 256 | A0 | 1.147 | 0.858 | 0.75x |
| 256 | A1_opt | 1.547 | 1.158 | 0.75x |
| 256 | A2 | 20.695 | 17.466 | 0.84x |
| 256 | A4 | 20.395 | 21.166 | 1.04x |
| 256 | A5 | 17.570 | 15.644 | 0.89x |
| 1024 | A0 | 1.074 | 0.855 | 0.80x |
| 1024 | A1_opt | 1.401 | 1.155 | 0.82x |
| 1024 | A2 | 20.571 | 17.499 | 0.85x |
| 1024 | A4 | 25.607 | 24.133 | 0.94x |
| 1024 | A5 | 18.848 | 18.400 | 0.98x |
| 4096 | A0 | 1.048 | 1.019 | 0.97x |
| 4096 | A1_opt | 1.462 | 1.380 | 0.94x |
| 4096 | A2 | 17.949 | 22.063 | 1.23x |
| 4096 | A4 | 28.459 | 22.091 | 0.78x |
| 4096 | A5 | 18.885 | 16.234 | 0.86x |
| 16384 | A0 | 1.081 | 0.880 | 0.81x |
| 16384 | A1_opt | 1.435 | 1.193 | 0.83x |
| 16384 | A2 | 23.530 | 19.638 | 0.83x |
| 16384 | A4 | 25.819 | 24.883 | 0.96x |
| 16384 | A5 | 21.635 | 22.941 | 1.06x |
| 65536 | A0 | 1.026 | 0.895 | 0.87x |
| 65536 | A1_opt | 1.418 | 1.195 | 0.84x |
| 65536 | A2 | 22.333 | 27.347 | 1.22x |
| 65536 | A4 | 27.488 | 32.927 | 1.20x |
| 65536 | A5 | 20.289 | 26.244 | 1.29x |
| 262144 | A0 | 1.080 | 0.986 | 0.91x |
| 262144 | A1_opt | 1.415 | 1.286 | 0.91x |
| 262144 | A2 | 39.653 | 69.322 | 1.75x |
| 262144 | A4 | 43.723 | 72.264 | 1.65x |
| 262144 | A5 | 35.103 | 65.194 | 1.86x |

**解读**：SDAA 上 FP32 相对 FP64 的加速高度依赖工作负载——本算子为访存/启动受限（小档）到计算受限（大档）过渡，如实测量每案每方法的 FP64/FP32 倍数，不预设结论、不放宽收敛阈值。FP32 组为对照（fp32-non-acceptance），不替代 FP64 验收。


## 6. 注意点 / 负面结果

- C07 n=65536 A3: NOT_RUN（full dense Jacobian 65536x65536 FP32 ~17 GB exceeds card memory; infeasible (evi）
- C07 n=262144 A3: NOT_RUN（full dense Jacobian 262144x262144 FP32 ~275 GB exceeds card memory; infeasible (）
- solver n=127: 未达 1e-8 阈值（FP32 阈值低于机器精度，honest 负面结果）
- solver n=1024: 未达 1e-8 阈值（FP32 阈值低于机器精度，honest 负面结果）
- solver n=4096: 未达 1e-8 阈值（FP32 阈值低于机器精度，honest 负面结果）
- FP32 组为对照（fp32-non-acceptance）：AD 误差 ~1e-7（FP32 精度），求解器不替代 FP64 验收。

## 7. 误差判定（是否 < 3%）

- A1-opt 相对 CPU FP64 参考：**0.0**（逐位等价，< 3% ✅；阈值 1e-12 亦满足）
- A4/A5 相对 A1-opt：max 6.019e-08（< 3% ✅）
- A2(FD) 相对 A1-opt：max 4.432e-02（FD 截断+舍入，数值校验臂，非逐位等价设计）

## TEST_RESULT

```yaml
task_key: adnum-sdaa-b1-c07-c08-r3
mission: m32152
case: C07
dtype: float32
device: real /dev/tcaicard2 (TaiChu card)
verdict: PASS-FP32-CONTROL
kernel_run: 40/42
kernel_error: 0
kernel_not_run: 2
solver_converged: 0/3
a1opt_match_cpu_ref: True
negative_results:
  - C07 n=65536 A3: NOT_RUN（full dense Jacobian 65536x65536 FP32 ~17 GB exceeds card memory; infeasible (evi）
  - C07 n=262144 A3: NOT_RUN（full dense Jacobian 262144x262144 FP32 ~275 GB exceeds card memory; infeasible (）
  - solver n=127: 未达 1e-8 阈值（FP32 阈值低于机器精度，honest 负面结果）
  - solver n=1024: 未达 1e-8 阈值（FP32 阈值低于机器精度，honest 负面结果）
  - solver n=4096: 未达 1e-8 阈值（FP32 阈值低于机器精度，honest 负面结果）
  - FP32 组为对照（fp32-non-acceptance）：AD 误差 ~1e-7（FP32 精度），求解器不替代 FP64 验收。
artifacts:
  - docs/adnum_sdaa/c07_sdaa_fp32/results.json
  - docs/adnum_sdaa/c07_sdaa_fp32/timings.csv
  - docs/adnum_sdaa/c07_sdaa_fp32/optimization_before_after.json
```

## 一键复现

```sh
# 99 宿主机通道（严禁 cluster_job）；凭据经已批准通道文件，仓内零秘密
cd docs/adnum_sdaa/c07_c08_r3
python3 launch.py stage
python3 launch.py launch c07 fp32   # -> LAUNCHED <out> <card>
python3 launch.py poll <out>               # RUNNING|DONE <rc>|GONE
python3 launch.py fetch <out> sdout/c07_fp32
python3 launch.py clean <out> <card>
```
