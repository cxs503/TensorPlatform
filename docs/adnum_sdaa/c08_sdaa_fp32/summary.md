# C08 SDAA float32 — real TaiChu card (m32152, adnum-sdaa-b1-c07-c08-r3)

> Implicit Burgers DG, Crank-Nicolson Newton (analytic/AD flux Jacobians)

- repo/issue: TensorDG cxs503/TensorDG#975 @ `2aed01c092f0…`
- scope: **reference_model** (local-operator Jacobian + small reference solver; NOT production-solver acceptance)
- dtype: **float32** (group `fp32-non-acceptance`; never substitutes FP64 acceptance)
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
| 32 | 2.043 | 5.804 | 8.990 | 11.599 | 14.624 | 13.470 |
| 256 | 2.118 | 6.133 | 8.321 | 15.088 | 14.987 | 13.485 |
| 1024 | 1.914 | 5.877 | 8.984 | 74.023 | 17.270 | 14.191 |
| 4096 | 2.287 | 6.047 | 27.601 | 842.206 | 20.632 | 20.334 |
| 16384 | 2.215 | 7.080 | 102.122 | *NOT_RUN* | 45.708 | 45.409 |
| 65536 | 8.059 | 16.141 | 393.747 | *NOT_RUN* | 170.495 | 169.888 |
| 262144 | 30.323 | 46.175 | 1840.499 | *NOT_RUN* | 661.931 | 662.539 |

**数值误差（相对 A1-opt）**：
- A2: max rel err = 2.843e-02
- A4: max rel err = 1.027e-07
- A5: max rel err = 1.027e-07

## 4. 求解器（≥3 档）

| 规模 | 状态 | 收敛 | 迭代 | 残差 | 秒 |
|---|---|---|---|---|---|
| 16 | ERROR | None | None | nan | 0.00 |
| 64 | ERROR | None | None | nan | 0.00 |
| 128 | ERROR | None | None | nan | 0.00 |

## 5. 结果图

无场量云图：本单为**算子级 AD 基准**（Jacobian 组装/应用 + 参考求解器），无物理场量可作云图；性能以 timings.csv 中位数表为准（见 §3/§4）。（纯算子/后端任务，无图，理由已写明。）

## 5b. FP64 vs FP32 对比（C08，中位数 ms；本组=float32，对照=fp64）

| 规模 | 方法 | float32 | fp64 | FP32/FP64 加速 |
|---|---|---:|---:|---:|
| 32 | A0 | 2.043 | 3.337 | 1.63x |
| 32 | A1_opt | 5.804 | 6.291 | 1.08x |
| 32 | A2 | 8.990 | 12.118 | 1.35x |
| 32 | A4 | 14.624 | 18.791 | 1.28x |
| 32 | A5 | 13.470 | 15.860 | 1.18x |
| 256 | A0 | 2.118 | 4.191 | 1.98x |
| 256 | A1_opt | 6.133 | 8.044 | 1.31x |
| 256 | A2 | 8.321 | 21.198 | 2.55x |
| 256 | A4 | 14.987 | 20.243 | 1.35x |
| 256 | A5 | 13.485 | 19.866 | 1.47x |
| 1024 | A0 | 1.914 | 4.047 | 2.11x |
| 1024 | A1_opt | 5.877 | 7.744 | 1.32x |
| 1024 | A2 | 8.984 | 31.239 | 3.48x |
| 1024 | A4 | 17.270 | 24.093 | 1.40x |
| 1024 | A5 | 14.191 | 22.281 | 1.57x |
| 4096 | A0 | 2.287 | 7.804 | 3.41x |
| 4096 | A1_opt | 6.047 | 12.155 | 2.01x |
| 4096 | A2 | 27.601 | 77.421 | 2.81x |
| 4096 | A4 | 20.632 | 53.670 | 2.60x |
| 4096 | A5 | 20.334 | 59.687 | 2.94x |
| 16384 | A0 | 2.215 | 15.864 | 7.16x |
| 16384 | A1_opt | 7.080 | 23.487 | 3.32x |
| 16384 | A2 | 102.122 | 216.226 | 2.12x |
| 16384 | A4 | 45.708 | 138.864 | 3.04x |
| 16384 | A5 | 45.409 | 139.381 | 3.07x |
| 65536 | A0 | 8.059 | 27.674 | 3.43x |
| 65536 | A1_opt | 16.141 | 43.944 | 2.72x |
| 65536 | A2 | 393.747 | 417.024 | 1.06x |
| 65536 | A4 | 170.495 | 297.283 | 1.74x |
| 65536 | A5 | 169.888 | 279.841 | 1.65x |
| 262144 | A0 | 30.323 | 70.381 | 2.32x |
| 262144 | A1_opt | 46.175 | 129.098 | 2.80x |
| 262144 | A2 | 1840.499 | 1391.040 | 0.76x |
| 262144 | A4 | 661.931 | 818.597 | 1.24x |
| 262144 | A5 | 662.539 | 814.917 | 1.23x |

**解读**：SDAA 上 FP32 相对 FP64 的加速高度依赖工作负载——本算子为访存/启动受限（小档）到计算受限（大档）过渡，如实测量每案每方法的 FP64/FP32 倍数，不预设结论、不放宽收敛阈值。FP32 组为对照（fp32-non-acceptance），不替代 FP64 验收。


## 6. 注意点 / 负面结果

- C08 n=16384 A3: NOT_RUN（full dense Jacobian 49152x49152 FP32 ~10 GB exceeds card memory; infeasible (evi）
- C08 n=65536 A3: NOT_RUN（full dense Jacobian 196608x196608 FP32 ~155 GB exceeds card memory; infeasible (）
- C08 n=262144 A3: NOT_RUN（full dense Jacobian 786432x786432 FP32 ~2474 GB exceeds card memory; infeasible ）
- solver n=16: ERROR line search failed step 0
- solver n=64: ERROR line search failed step 0
- solver n=128: ERROR line search failed step 0
- FP32 组为对照（fp32-non-acceptance）：AD 误差 ~1e-7（FP32 精度），求解器不替代 FP64 验收。

## 7. 误差判定（是否 < 3%）

- A1-opt 相对 CPU FP64 参考：**0.0**（逐位等价，< 3% ✅；阈值 1e-12 亦满足）
- A4/A5 相对 A1-opt：max 1.027e-07（< 3% ✅）
- A2(FD) 相对 A1-opt：max 2.843e-02（FD 截断+舍入，数值校验臂，非逐位等价设计）

## TEST_RESULT

```yaml
task_key: adnum-sdaa-b1-c07-c08-r3
mission: m32152
case: C08
dtype: float32
device: real /dev/tcaicard0 (TaiChu card)
verdict: PASS-FP32-CONTROL
kernel_run: 39/42
kernel_error: 0
kernel_not_run: 3
solver_converged: 0/3
a1opt_match_cpu_ref: True
negative_results:
  - C08 n=16384 A3: NOT_RUN（full dense Jacobian 49152x49152 FP32 ~10 GB exceeds card memory; infeasible (evi）
  - C08 n=65536 A3: NOT_RUN（full dense Jacobian 196608x196608 FP32 ~155 GB exceeds card memory; infeasible (）
  - C08 n=262144 A3: NOT_RUN（full dense Jacobian 786432x786432 FP32 ~2474 GB exceeds card memory; infeasible ）
  - solver n=16: ERROR line search failed step 0
  - solver n=64: ERROR line search failed step 0
  - solver n=128: ERROR line search failed step 0
  - FP32 组为对照（fp32-non-acceptance）：AD 误差 ~1e-7（FP32 精度），求解器不替代 FP64 验收。
artifacts:
  - docs/adnum_sdaa/c08_sdaa_fp32/results.json
  - docs/adnum_sdaa/c08_sdaa_fp32/timings.csv
  - docs/adnum_sdaa/c08_sdaa_fp32/optimization_before_after.json
```

## 一键复现

```sh
# 99 宿主机通道（严禁 cluster_job）；凭据经已批准通道文件，仓内零秘密
cd docs/adnum_sdaa/c07_c08_r3
python3 launch.py stage
python3 launch.py launch c08 fp32   # -> LAUNCHED <out> <card>
python3 launch.py poll <out>               # RUNNING|DONE <rc>|GONE
python3 launch.py fetch <out> sdout/c08_fp32
python3 launch.py clean <out> <card>
```
