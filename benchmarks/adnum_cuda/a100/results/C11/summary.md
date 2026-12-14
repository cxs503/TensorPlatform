# C11 — 1D ADER-DG Burgers Cauchy-Kowalewski Time-Jet & High-Order Solver (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorDG` @ `09d1cd250498`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：252（OK=200, 异常/负面=42）
- FP64 全方法相对解析参考最大误差：`4.961e-09`

## 摘要 / Abstract
本目录记录 `C11` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C11` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jet`：`size=B` 为独立空间 jet 点数 `(u, u_x, u_xx, u_xxx)`（标准正态采样，与 `benchmarks/adnum_c11.py` 一致）；原仓 `time_jet` 按设计强制 FP64，FP32 下调用 `A1-orig`/`A4-orig` 如实得到 `UNSUPPORTED`；`A1-opt` 为无主机同步的闭式三阶 CK 公式；`A4` 为批量嵌套 `jvp(jvp)`；`A2` 为沿 CK 向量场的两级中心差分（`first` 为二次式，内层无截断误差）；`local_jet_scalar` 使用代理目标 `J=0.5*||time_jet(z)||^2` 评正反向开销比；
- `solver`：`size=N*(p+1)` 为模态自由度数，档位覆盖 `benchmarks/adnum_c11.py` 全部 `p∈{2,3}×N∈{12,24,48}` 及 `P3_N=192`，统一固定 `final_time=0.05, cfl=0.18`（各方法步数完全一致）；
- 薄设备端适配器说明（`A1-opt`/`A2`/`A4`/`A5`）：原仓 `AderBurgers.step` 写死 `u.device.type=='cpu'` 且报错不含设备关键词，因此 CUDA 与 FP32 下 `A1-orig`/`A4-orig` 显式记 `UNSUPPORTED`；设备端适配器将预计算的 `jet_basis/weights/dphi/left/right/scale/tw` 搬移至目标设备，预计算定步长 `powers`，去除每步 `isfinite` 主机同步，执行与原仓完全一致的 einsum/Rusanov 更新；
- FP32 组单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jet | cuda/fp32 | B=32 | 0.133ms | — | 99.9µs (A1-opt-c) | 1.097ms | 63.915ms | 1.939ms (A4) | 0.147ms (A5) | 1.47x | 0.76x | 33.0x | 13.20x |
| local_jet | cuda/fp32 | B=256 | 0.134ms | — | 91.3µs (A1-opt-c) | 1.108ms | 0.511s | 1.964ms (A4) | 0.151ms (A5) | 1.66x | 0.78x | 260.1x | 12.97x |
| local_jet | cuda/fp32 | B=1024 | 0.135ms | — | 93.0µs (A1-opt-c) | 1.119ms | 2.058s | 1.968ms (A4) | 0.155ms (A5) | 1.67x | 0.80x | 1046.0x | 12.66x |
| local_jet | cuda/fp32 | B=4096 | 0.132ms | — | 87.2µs (A1-opt-c) | 1.118ms | 8.141s | 1.931ms (A4) | 0.152ms (A5) | 1.75x | 0.78x | 4215.1x | 12.67x |
| local_jet | cuda/fp32 | B=16384 | 0.136ms | — | 91.5µs (A1-opt-c) | 1.128ms | 32.612s | 1.951ms (A4) | 0.160ms (A5) | 1.75x | 0.80x | 16712.6x | 12.20x |
| local_jet | cuda/fp32 | B=65536 | 0.134ms | — | 95.3µs (A1-opt-c) | 1.127ms | 132.242s | 1.978ms (A4) | 0.151ms (A5) | 1.59x | 0.76x | 66868.7x | 13.08x |
| local_jet | cuda/fp32 | B=262144 | 0.165ms | — | 95.4µs (A1-opt-c) | 1.133ms | 522.900s | 1.942ms (A4) | 0.151ms (A5) | 1.59x | 0.52x | 269220.0x | 12.84x |
| local_jet | cuda/fp64 | B=32 | 0.139ms | 0.289ms | 90.5µs (A1-opt-c) | 1.093ms | 61.984ms | 1.927ms (A4) | 0.149ms (A5) | 1.64x | 0.76x | 32.2x | 12.97x |
| local_jet | cuda/fp64 | B=256 | 0.132ms | 0.284ms | 90.3µs (A1-opt-c) | 1.101ms | 0.498s | 1.975ms (A4) | 0.150ms (A5) | 1.66x | 0.77x | 252.1x | 13.21x |
| local_jet | cuda/fp64 | B=1024 | 0.132ms | 0.292ms | 91.6µs (A1-opt-c) | 1.094ms | 1.986s | 1.939ms (A4) | 0.149ms (A5) | 1.63x | 0.76x | 1023.8x | 12.98x |
| local_jet | cuda/fp64 | B=4096 | 0.133ms | 0.295ms | 88.9µs (A1-opt-c) | 1.103ms | 7.961s | 1.933ms (A4) | 0.149ms (A5) | 1.68x | 0.77x | 4118.4x | 12.94x |
| local_jet | cuda/fp64 | B=16384 | 0.135ms | 0.304ms | 89.1µs (A1-opt-c) | 1.108ms | 40.954s | 1.925ms (A4) | 0.150ms (A5) | 1.69x | 0.76x | 21273.0x | 12.80x |
| local_jet | cuda/fp64 | B=65536 | 0.137ms | 0.310ms | 95.3µs (A1-opt-c) | 1.117ms | 128.120s | 5.128ms (A4) | 0.164ms (A5) | 1.72x | 0.83x | 24983.1x | 31.31x |
| local_jet | cuda/fp64 | B=262144 | 0.170ms | 0.341ms | 94.8µs (A1-opt-c) | 1.392ms | 514.345s | 5.428ms (A4) | 0.178ms (A5) | 1.88x | 0.72x | 94749.1x | 30.52x |
| local_jet_scalar | cuda/fp32 | B=32 | 0.246ms | — | — | — | — | 2.161ms (A4g-rev) | 0.516ms (A5g-rev) | — | — | — | 4.18x |
| local_jet_scalar | cuda/fp32 | B=256 | 0.251ms | — | — | — | — | 2.025ms (A4g-rev) | 0.753ms (A5g-rev) | — | — | — | 2.69x |
| local_jet_scalar | cuda/fp32 | B=1024 | 0.247ms | — | — | — | — | 2.015ms (A4g-rev) | 0.769ms (A5g-rev) | — | — | — | 2.62x |
| local_jet_scalar | cuda/fp32 | B=4096 | 0.244ms | — | — | — | — | 2.021ms (A4g-rev) | 0.766ms (A5g-rev) | — | — | — | 2.64x |
| local_jet_scalar | cuda/fp32 | B=16384 | 0.243ms | — | — | — | — | 2.025ms (A4g-rev) | 0.767ms (A5g-rev) | — | — | — | 2.64x |
| local_jet_scalar | cuda/fp32 | B=65536 | 0.699ms | — | — | — | — | 2.393ms (A4g-rev) | 0.781ms (A5g-rev) | — | — | — | 3.06x |
| local_jet_scalar | cuda/fp32 | B=262144 | 0.265ms | — | — | — | — | 2.064ms (A4g-rev) | 0.791ms (A5g-rev) | — | — | — | 2.61x |
| local_jet_scalar | cuda/fp64 | B=32 | 0.231ms | — | — | — | — | 1.132ms (A4g-rev) | 0.801ms (A5g-rev) | — | — | — | 1.41x |
| local_jet_scalar | cuda/fp64 | B=256 | 0.244ms | — | — | — | — | 2.017ms (A4g-rev) | 0.765ms (A5g-rev) | — | — | — | 2.64x |
| local_jet_scalar | cuda/fp64 | B=1024 | 0.243ms | — | — | — | — | 2.005ms (A4g-rev) | 0.764ms (A5g-rev) | — | — | — | 2.62x |
| local_jet_scalar | cuda/fp64 | B=4096 | 0.239ms | — | — | — | — | 2.011ms (A4g-rev) | 0.762ms (A5g-rev) | — | — | — | 2.64x |
| local_jet_scalar | cuda/fp64 | B=16384 | 0.243ms | — | — | — | — | 2.160ms (A4g-rev) | 0.773ms (A5g-rev) | — | — | — | 2.79x |
| local_jet_scalar | cuda/fp64 | B=65536 | 0.251ms | — | — | — | — | 1.992ms (A4g-rev) | 0.778ms (A5g-rev) | — | — | — | 2.56x |
| local_jet_scalar | cuda/fp64 | B=262144 | 0.316ms | — | — | — | — | 2.122ms (A4g-rev) | 0.826ms (A5g-rev) | — | — | — | 2.57x |
| solver | cuda/fp32 | P2_N=12(dof=36,steps=17) | — | — | 11.157ms (A1-opt) | 26.972ms | — | 43.180ms (A4) | 5.565ms (A5) | 0.50x | 0.50x | — | 7.76x |
| solver | cuda/fp32 | P3_N=12(dof=48,steps=24) | — | — | 15.798ms (A1-opt) | 38.648ms | — | 60.994ms (A4) | 7.684ms (A5) | 0.49x | 0.49x | — | 7.94x |
| solver | cuda/fp32 | P2_N=24(dof=72,steps=34) | — | — | 22.255ms (A1-opt) | 54.821ms | — | 87.762ms (A4) | 11.030ms (A5) | 0.50x | 0.50x | — | 7.96x |
| solver | cuda/fp32 | P3_N=24(dof=96,steps=47) | — | — | 30.671ms (A1-opt) | 75.392ms | — | 0.120s (A4) | 14.945ms (A5) | 0.49x | 0.49x | — | 8.02x |
| solver | cuda/fp32 | P2_N=48(dof=144,steps=67) | — | — | 44.866ms (A1-opt) | 0.109s | — | 0.172s (A4) | 21.846ms (A5) | 0.49x | 0.49x | — | 7.89x |
| solver | cuda/fp32 | P3_N=48(dof=192,steps=94) | — | — | 62.778ms (A1-opt) | 0.151s | — | 0.241s (A4) | 30.765ms (A5) | 0.49x | 0.49x | — | 7.82x |
| solver | cuda/fp32 | P3_N=192(dof=768,steps=374) | — | — | 0.251s (A1-opt) | 0.605s | — | 0.961s (A4) | 0.123s (A5) | 0.49x | 0.49x | — | 7.79x |
| solver | cuda/fp64 | P2_N=12(dof=36,steps=17) | — | — | 11.275ms (A1-opt) | 27.171ms | — | 42.977ms (A4) | 5.598ms (A5) | 0.50x | 0.50x | — | 7.68x |
| solver | cuda/fp64 | P3_N=12(dof=48,steps=24) | — | — | 15.964ms (A1-opt) | 38.641ms | — | 61.735ms (A4) | 7.846ms (A5) | 0.49x | 0.49x | — | 7.87x |
| solver | cuda/fp64 | P2_N=24(dof=72,steps=34) | — | — | 22.704ms (A1-opt) | 54.948ms | — | 86.643ms (A4) | 11.213ms (A5) | 0.49x | 0.49x | — | 7.73x |
| solver | cuda/fp64 | P3_N=24(dof=96,steps=47) | — | — | 31.265ms (A1-opt) | 75.366ms | — | 0.120s (A4) | 15.097ms (A5) | 0.48x | 0.48x | — | 7.92x |
| solver | cuda/fp64 | P2_N=48(dof=144,steps=67) | — | — | 44.588ms (A1-opt) | 0.107s | — | 0.170s (A4) | 21.664ms (A5) | 0.49x | 0.49x | — | 7.86x |
| solver | cuda/fp64 | P3_N=48(dof=192,steps=94) | — | — | 62.565ms (A1-opt) | 0.151s | — | 0.238s (A4) | 30.900ms (A5) | 0.49x | 0.49x | — | 7.72x |
| solver | cuda/fp64 | P3_N=192(dof=768,steps=374) | — | — | 0.249s (A1-opt) | 0.599s | — | 0.952s (A4) | 0.121s (A5) | 0.49x | 0.49x | — | 7.86x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jet_scalar | cuda/fp32 | B=32 | 0.246ms | 2.161ms | 8.79x | — | 0.516ms | — |
| local_jet_scalar | cuda/fp32 | B=256 | 0.251ms | 2.025ms | 8.08x | — | 0.753ms | — |
| local_jet_scalar | cuda/fp32 | B=1024 | 0.247ms | 2.015ms | 8.16x | — | 0.769ms | — |
| local_jet_scalar | cuda/fp32 | B=4096 | 0.244ms | 2.021ms | 8.28x | — | 0.766ms | — |
| local_jet_scalar | cuda/fp32 | B=16384 | 0.243ms | 2.025ms | 8.34x | — | 0.767ms | — |
| local_jet_scalar | cuda/fp32 | B=65536 | 0.699ms | 2.393ms | 3.42x | — | 0.781ms | — |
| local_jet_scalar | cuda/fp32 | B=262144 | 0.265ms | 2.064ms | 7.79x | — | 0.791ms | — |
| local_jet_scalar | cuda/fp64 | B=32 | 0.231ms | 1.132ms | 4.89x | — | 0.801ms | — |
| local_jet_scalar | cuda/fp64 | B=256 | 0.244ms | 2.017ms | 8.27x | — | 0.765ms | — |
| local_jet_scalar | cuda/fp64 | B=1024 | 0.243ms | 2.005ms | 8.24x | — | 0.764ms | — |
| local_jet_scalar | cuda/fp64 | B=4096 | 0.239ms | 2.011ms | 8.40x | — | 0.762ms | — |
| local_jet_scalar | cuda/fp64 | B=16384 | 0.243ms | 2.160ms | 8.89x | — | 0.773ms | — |
| local_jet_scalar | cuda/fp64 | B=65536 | 0.251ms | 1.992ms | 7.94x | — | 0.778ms | — |
| local_jet_scalar | cuda/fp64 | B=262144 | 0.316ms | 2.122ms | 6.71x | — | 0.826ms | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- `local_jet cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=32 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=256 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=1024 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=4096 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=16384 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=65536 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=262144 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `solver cuda/fp64 P2_N=12(dof=36,steps=17) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=12(dof=36,steps=17) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=12(dof=36,steps=17) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=12(dof=36,steps=17) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=24(dof=72,steps=34) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=24(dof=72,steps=34) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=24(dof=72,steps=34) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=24(dof=72,steps=34) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=48(dof=144,steps=67) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=48(dof=144,steps=67) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=48(dof=144,steps=67) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=48(dof=144,steps=67) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=12(dof=48,steps=24) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=12(dof=48,steps=24) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P3_N=12(dof=48,steps=24) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P3_N=12(dof=48,steps=24) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=24(dof=96,steps=47) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=24(dof=96,steps=47) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P3_N=24(dof=96,steps=47) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P3_N=24(dof=96,steps=47) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=48(dof=192,steps=94) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=48(dof=192,steps=94) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P3_N=48(dof=192,steps=94) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P3_N=48(dof=192,steps=94) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=192(dof=768,steps=374) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P3_N=192(dof=768,steps=374) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- （其余 2 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c11.py --out results/C11 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C11
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 252
  rows_ok: 200
  rows_negative: 42
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 4.961e-09
```
