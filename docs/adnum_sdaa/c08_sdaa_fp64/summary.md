# C08 SDAA float64 — real TaiChu card (m32152, adnum-sdaa-b1-c07-c08-r3)

> Implicit Burgers DG, Crank-Nicolson Newton (analytic/AD flux Jacobians)

- repo/issue: TensorDG cxs503/TensorDG#975 @ `2aed01c092f0…`
- scope: **reference_model** (local-operator Jacobian + small reference solver; NOT production-solver acceptance)
- dtype: **float64**
- device: real `/dev/tcaicard0` (torch 2.7.1, Torch-SDAA 3.1.1a3+gite3971b9, loongarch64)
- channel: 99-host `/dev/tcaicardN` + `lbm_test:snap_1114` (NO cluster_job/cluster_exec)

## 1. 案例介绍

Implicit Burgers DG, Crank-Nicolson Newton (analytic/AD flux Jacobians)。源仓原始函数（A1-orig/A3-orig）硬编码 CPU/NumPy/scipy，无法直接在 SDAA 运行 → 记为 **UNSUPPORTED**（保留 CPU FP64 参考）。本单编写设备无关纯 Tensor 向量化 A1-opt/A2(FD)/A4/A5 驱动，与源仓数学公式逐位等价（A1-opt 相对 CPU FP64 参考误差 0.0 ≤ 1e-12），在真实太初卡完成 FP64 + FP32 全规模实测。

## 2. 怎么做的

- 驱动：`docs/adnum_sdaa/c07_c08_r3/run_sdaa.py`（容器内，SDAA）；启动器 `launch.py`（99 宿主机，卡锁 + 隔离容器 + 19min 上限）。
- 方法：A0 前向；A1-opt 向量化解析 Jacobian；A2 中心 FD（3/5 色种子）；A3 原生 autograd `jacrev`（全稠密，大档内存门控 NOT_RUN）；A4 结构化 AD（色种子反向 VJP）；A5 SDAA 优化结构化 AD（批 VJP + 融合残差图）。
- 计时：预热 3 + ≥7 轮独立同步计时（前后 `torch.sdaa.synchronize()`），每轮设备驻留断言（防静默 CPU 回退）。
- 求解器：C07 Newton（Thomas 直接解，源为 matrix-free GMRES）；C08 Crank-Nicolson Newton（稠密 `torch.linalg.solve` 替代 scipy spsolve）。

## 3. 计算结果（Jacobian / 局部算子，中位数 ms）

| 规模 | A0 | A1_opt | A2 | A3 | A4 | A5 |
|---|---:|---:|---:|---:|---:|---:|
| 32 | 3.337 | 6.291 | 12.118 | 16.216 | 18.791 | 15.860 |
| 256 | 4.191 | 8.044 | 21.198 | 73.708 | 20.243 | 19.866 |
| 1024 | 4.047 | 7.744 | 31.239 | 539.460 | 24.093 | 22.281 |
| 4096 | 7.804 | 12.155 | 77.421 | 8648.252 | 53.670 | 59.687 |
| 16384 | 15.864 | 23.487 | 216.226 | *NOT_RUN* | 138.864 | 139.381 |
| 65536 | 27.674 | 43.944 | 417.024 | *NOT_RUN* | 297.283 | 279.841 |
| 262144 | 70.381 | 129.098 | 1391.040 | *NOT_RUN* | 818.597 | 814.917 |

**数值误差（相对 A1-opt）**：
- A2: max rel err = 1.571e-05
- A4: max rel err = 1.747e-16
- A5: max rel err = 1.747e-16

## 4. 求解器（≥3 档）

| 规模 | 状态 | 收敛 | 迭代 | 残差 | 秒 |
|---|---|---|---|---|---|
| 16 | RUN | True | None | 6.61e-13 | 1.22 |
| 64 | RUN | True | None | 5.87e-17 | 15.25 |
| 128 | RUN | True | None | 5.88e-17 | 70.42 |

## 5. 结果图

无场量云图：本单为**算子级 AD 基准**（Jacobian 组装/应用 + 参考求解器），无物理场量可作云图；性能以 timings.csv 中位数表为准（见 §3/§4）。（纯算子/后端任务，无图，理由已写明。）

## 5b. FP64 vs FP32 对比（C08，中位数 ms；本组=float64，对照=fp32）

| 规模 | 方法 | float64 | fp32 | FP32/FP64 加速 |
|---|---|---:|---:|---:|
| 32 | A0 | 3.337 | 2.043 | 1.63x |
| 32 | A1_opt | 6.291 | 5.804 | 1.08x |
| 32 | A2 | 12.118 | 8.990 | 1.35x |
| 32 | A4 | 18.791 | 14.624 | 1.28x |
| 32 | A5 | 15.860 | 13.470 | 1.18x |
| 256 | A0 | 4.191 | 2.118 | 1.98x |
| 256 | A1_opt | 8.044 | 6.133 | 1.31x |
| 256 | A2 | 21.198 | 8.321 | 2.55x |
| 256 | A4 | 20.243 | 14.987 | 1.35x |
| 256 | A5 | 19.866 | 13.485 | 1.47x |
| 1024 | A0 | 4.047 | 1.914 | 2.11x |
| 1024 | A1_opt | 7.744 | 5.877 | 1.32x |
| 1024 | A2 | 31.239 | 8.984 | 3.48x |
| 1024 | A4 | 24.093 | 17.270 | 1.40x |
| 1024 | A5 | 22.281 | 14.191 | 1.57x |
| 4096 | A0 | 7.804 | 2.287 | 3.41x |
| 4096 | A1_opt | 12.155 | 6.047 | 2.01x |
| 4096 | A2 | 77.421 | 27.601 | 2.81x |
| 4096 | A4 | 53.670 | 20.632 | 2.60x |
| 4096 | A5 | 59.687 | 20.334 | 2.94x |
| 16384 | A0 | 15.864 | 2.215 | 7.16x |
| 16384 | A1_opt | 23.487 | 7.080 | 3.32x |
| 16384 | A2 | 216.226 | 102.122 | 2.12x |
| 16384 | A4 | 138.864 | 45.708 | 3.04x |
| 16384 | A5 | 139.381 | 45.409 | 3.07x |
| 65536 | A0 | 27.674 | 8.059 | 3.43x |
| 65536 | A1_opt | 43.944 | 16.141 | 2.72x |
| 65536 | A2 | 417.024 | 393.747 | 1.06x |
| 65536 | A4 | 297.283 | 170.495 | 1.74x |
| 65536 | A5 | 279.841 | 169.888 | 1.65x |
| 262144 | A0 | 70.381 | 30.323 | 2.32x |
| 262144 | A1_opt | 129.098 | 46.175 | 2.80x |
| 262144 | A2 | 1391.040 | 1840.499 | 0.76x |
| 262144 | A4 | 818.597 | 661.931 | 1.24x |
| 262144 | A5 | 814.917 | 662.539 | 1.23x |

**解读**：SDAA 上 FP32 相对 FP64 的加速高度依赖工作负载——本算子为访存/启动受限（小档）到计算受限（大档）过渡，如实测量每案每方法的 FP64/FP32 倍数，不预设结论、不放宽收敛阈值。FP32 组为对照（fp32-non-acceptance），不替代 FP64 验收。


## 6. 注意点 / 负面结果

- C08 n=16384 A3: NOT_RUN（full dense Jacobian 49152x49152 FP64 ~19 GB exceeds card memory; infeasible (evi）
- C08 n=65536 A3: NOT_RUN（full dense Jacobian 196608x196608 FP64 ~309 GB exceeds card memory; infeasible (）
- C08 n=262144 A3: NOT_RUN（full dense Jacobian 786432x786432 FP64 ~4948 GB exceeds card memory; infeasible ）
- A1-orig/A3-orig（源仓 scipy/NumPy）在 SDAA 记 UNSUPPORTED，CPU FP64 参考保留并用于 A1-opt 逐位等价校验（err 0.0）。

## 7. 误差判定（是否 < 3%）

- A1-opt 相对 CPU FP64 参考：**0.0**（逐位等价，< 3% ✅；阈值 1e-12 亦满足）
- A4/A5 相对 A1-opt：max 1.747e-16（< 3% ✅）
- A2(FD) 相对 A1-opt：max 1.571e-05（FD 截断+舍入，数值校验臂，非逐位等价设计）

## TEST_RESULT

```yaml
task_key: adnum-sdaa-b1-c07-c08-r3
mission: m32152
case: C08
dtype: float64
device: real /dev/tcaicard0 (TaiChu card)
verdict: PASS
kernel_run: 39/42
kernel_error: 0
kernel_not_run: 3
solver_converged: 3/3
a1opt_match_cpu_ref: True
negative_results:
  - C08 n=16384 A3: NOT_RUN（full dense Jacobian 49152x49152 FP64 ~19 GB exceeds card memory; infeasible (evi）
  - C08 n=65536 A3: NOT_RUN（full dense Jacobian 196608x196608 FP64 ~309 GB exceeds card memory; infeasible (）
  - C08 n=262144 A3: NOT_RUN（full dense Jacobian 786432x786432 FP64 ~4948 GB exceeds card memory; infeasible ）
  - A1-orig/A3-orig（源仓 scipy/NumPy）在 SDAA 记 UNSUPPORTED，CPU FP64 参考保留并用于 A1-opt 逐位等价校验（err 0.0）。
artifacts:
  - docs/adnum_sdaa/c08_sdaa_fp64/results.json
  - docs/adnum_sdaa/c08_sdaa_fp64/timings.csv
  - docs/adnum_sdaa/c08_sdaa_fp64/optimization_before_after.json
```

## 一键复现

```sh
# 99 宿主机通道（严禁 cluster_job）；凭据经已批准通道文件，仓内零秘密
cd docs/adnum_sdaa/c07_c08_r3
python3 launch.py stage
python3 launch.py launch c08 fp64   # -> LAUNCHED <out> <card>
python3 launch.py poll <out>               # RUNNING|DONE <rc>|GONE
python3 launch.py fetch <out> sdout/c08_fp64
python3 launch.py clean <out> <card>
```
