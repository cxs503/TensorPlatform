# C07 SDAA float64 — real TaiChu card (m32152, adnum-sdaa-b1-c07-c08-r3)

> Nonlinear conservative diffusion, Newton-Krylov (sensitivity/memory arms)

- repo/issue: TensorBench cxs503/TensorBench#33 @ `ed1c2e52cfa7…`
- scope: **reference_model** (local-operator Jacobian + small reference solver; NOT production-solver acceptance)
- dtype: **float64**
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
| 32 | 0.869 | 1.174 | 23.311 | 4.053 | 20.886 | 15.235 |
| 256 | 0.858 | 1.158 | 17.466 | 4.793 | 21.166 | 15.644 |
| 1024 | 0.855 | 1.155 | 17.499 | 18.474 | 24.133 | 18.400 |
| 4096 | 1.019 | 1.380 | 22.063 | 162.598 | 22.091 | 16.234 |
| 16384 | 0.880 | 1.193 | 19.638 | 1727.321 | 24.883 | 22.941 |
| 65536 | 0.895 | 1.195 | 27.347 | *NOT_RUN* | 32.927 | 26.244 |
| 262144 | 0.986 | 1.286 | 69.322 | *NOT_RUN* | 72.264 | 65.194 |

**数值误差（相对 A1-opt）**：
- A2: max rel err = 7.310e-11
- A4: max rel err = 1.705e-16
- A5: max rel err = 1.705e-16

## 4. 求解器（≥3 档）

| 规模 | 状态 | 收敛 | 迭代 | 残差 | 秒 |
|---|---|---|---|---|---|
| 127 | RUN | True | 5 | 9.81e-11 | 0.56 |
| 1024 | RUN | True | 5 | 1.54e-10 | 4.35 |
| 4096 | RUN | True | 5 | 1.89e-09 | 17.48 |

## 5. 结果图

无场量云图：本单为**算子级 AD 基准**（Jacobian 组装/应用 + 参考求解器），无物理场量可作云图；性能以 timings.csv 中位数表为准（见 §3/§4）。（纯算子/后端任务，无图，理由已写明。）

## 5b. FP64 vs FP32 对比（C07，中位数 ms；本组=float64，对照=fp32）

| 规模 | 方法 | float64 | fp32 | FP32/FP64 加速 |
|---|---|---:|---:|---:|
| 32 | A0 | 0.869 | 0.915 | 0.95x |
| 32 | A1_opt | 1.174 | 1.177 | 1.00x |
| 32 | A2 | 23.311 | 20.659 | 1.13x |
| 32 | A4 | 20.886 | 27.262 | 0.77x |
| 32 | A5 | 15.235 | 15.141 | 1.01x |
| 256 | A0 | 0.858 | 1.147 | 0.75x |
| 256 | A1_opt | 1.158 | 1.547 | 0.75x |
| 256 | A2 | 17.466 | 20.695 | 0.84x |
| 256 | A4 | 21.166 | 20.395 | 1.04x |
| 256 | A5 | 15.644 | 17.570 | 0.89x |
| 1024 | A0 | 0.855 | 1.074 | 0.80x |
| 1024 | A1_opt | 1.155 | 1.401 | 0.82x |
| 1024 | A2 | 17.499 | 20.571 | 0.85x |
| 1024 | A4 | 24.133 | 25.607 | 0.94x |
| 1024 | A5 | 18.400 | 18.848 | 0.98x |
| 4096 | A0 | 1.019 | 1.048 | 0.97x |
| 4096 | A1_opt | 1.380 | 1.462 | 0.94x |
| 4096 | A2 | 22.063 | 17.949 | 1.23x |
| 4096 | A4 | 22.091 | 28.459 | 0.78x |
| 4096 | A5 | 16.234 | 18.885 | 0.86x |
| 16384 | A0 | 0.880 | 1.081 | 0.81x |
| 16384 | A1_opt | 1.193 | 1.435 | 0.83x |
| 16384 | A2 | 19.638 | 23.530 | 0.83x |
| 16384 | A4 | 24.883 | 25.819 | 0.96x |
| 16384 | A5 | 22.941 | 21.635 | 1.06x |
| 65536 | A0 | 0.895 | 1.026 | 0.87x |
| 65536 | A1_opt | 1.195 | 1.418 | 0.84x |
| 65536 | A2 | 27.347 | 22.333 | 1.22x |
| 65536 | A4 | 32.927 | 27.488 | 1.20x |
| 65536 | A5 | 26.244 | 20.289 | 1.29x |
| 262144 | A0 | 0.986 | 1.080 | 0.91x |
| 262144 | A1_opt | 1.286 | 1.415 | 0.91x |
| 262144 | A2 | 69.322 | 39.653 | 1.75x |
| 262144 | A4 | 72.264 | 43.723 | 1.65x |
| 262144 | A5 | 65.194 | 35.103 | 1.86x |

**解读**：SDAA 上 FP32 相对 FP64 的加速高度依赖工作负载——本算子为访存/启动受限（小档）到计算受限（大档）过渡，如实测量每案每方法的 FP64/FP32 倍数，不预设结论、不放宽收敛阈值。FP32 组为对照（fp32-non-acceptance），不替代 FP64 验收。


## 6. 注意点 / 负面结果

- C07 n=65536 A3: NOT_RUN（full dense Jacobian 65536x65536 FP64 ~34 GB exceeds card memory; infeasible (evi）
- C07 n=262144 A3: NOT_RUN（full dense Jacobian 262144x262144 FP64 ~550 GB exceeds card memory; infeasible (）
- A1-orig/A3-orig（源仓 scipy/NumPy）在 SDAA 记 UNSUPPORTED，CPU FP64 参考保留并用于 A1-opt 逐位等价校验（err 0.0）。

## 7. 误差判定（是否 < 3%）

- A1-opt 相对 CPU FP64 参考：**0.0**（逐位等价，< 3% ✅；阈值 1e-12 亦满足）
- A4/A5 相对 A1-opt：max 1.705e-16（< 3% ✅）
- A2(FD) 相对 A1-opt：max 7.310e-11（FD 截断+舍入，数值校验臂，非逐位等价设计）

## TEST_RESULT

```yaml
task_key: adnum-sdaa-b1-c07-c08-r3
mission: m32152
case: C07
dtype: float64
device: real /dev/tcaicard2 (TaiChu card)
verdict: PASS
kernel_run: 40/42
kernel_error: 0
kernel_not_run: 2
solver_converged: 3/3
a1opt_match_cpu_ref: True
negative_results:
  - C07 n=65536 A3: NOT_RUN（full dense Jacobian 65536x65536 FP64 ~34 GB exceeds card memory; infeasible (evi）
  - C07 n=262144 A3: NOT_RUN（full dense Jacobian 262144x262144 FP64 ~550 GB exceeds card memory; infeasible (）
  - A1-orig/A3-orig（源仓 scipy/NumPy）在 SDAA 记 UNSUPPORTED，CPU FP64 参考保留并用于 A1-opt 逐位等价校验（err 0.0）。
artifacts:
  - docs/adnum_sdaa/c07_sdaa_fp64/results.json
  - docs/adnum_sdaa/c07_sdaa_fp64/timings.csv
  - docs/adnum_sdaa/c07_sdaa_fp64/optimization_before_after.json
```

## 一键复现

```sh
# 99 宿主机通道（严禁 cluster_job）；凭据经已批准通道文件，仓内零秘密
cd docs/adnum_sdaa/c07_c08_r3
python3 launch.py stage
python3 launch.py launch c07 fp64   # -> LAUNCHED <out> <card>
python3 launch.py poll <out>               # RUNNING|DONE <rc>|GONE
python3 launch.py fetch <out> sdout/c07_fp64
python3 launch.py clean <out> <card>
```
