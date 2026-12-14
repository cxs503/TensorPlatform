# C07 — Conservative Nonlinear Diffusion & Matrix-Free Newton-Krylov (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorBench` @ `ed1c2e52cfa7`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：336（OK=278, 异常/负面=48）
- FP64 全方法相对解析参考最大误差：`8.858e-10`

## 摘要 / Abstract
本目录记录 `C07` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C07` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理问题与原仓 `TensorBench@ed1c2e52cfa7` `benchmarks/reference/adnum_wave1/benchmark.py`（`kind='diffusion', alpha=10.0`）完全一致：`-d[(1+alpha*u^2)du/dx]/dx=f`，制造解 `u*(x)=sin(pi*x)`，`u(0)=u(1)=0`，GMRES `rtol=1e-7, atol=1e-10, restart=30, maxiter=10`，冻结系数三对角预条件，Armijo 回溯线搜索，外迭代收敛判据 `RMS < 1e-8`（上限 150 步）。
- 三层规模含义：`local_jvp` / `local_jvp_scalar` 中 `B` 为面通量单元批大小（默认 `32..524288`）；`assembly` 中 `n` 为网格内部节点数（默认 `31,127,1023,4095,32767`，覆盖原仓 `memory_probe.py` 4095/32767 档）；`solver` 中 `n` 为完整非线性求解自由度数（默认 `31,63,127,511,2047`）。
- 方法定义：`A0` 为无 AD 面通量/全局残差；`A1-orig` 为原仓 `scipy` CSC 构造+`splu`/`gmres` 路径（CPU FP64 only，CUDA/FP32 记 `UNSUPPORTED`）；`A1-opt` 为纯 PyTorch 无矩阵解析 JVP（求解器走同框架 Newton-Krylov，保证与 A4/A5 公平对比；另附 `A1-direct` 显式三对角直接求解对照）；`A2` 为方向归一化中心差分 FD-JVP（沿用原仓 `sensitivity.py` 归一化公式，规避未归一化 FD-JVP 在 GMRES 下不收敛的已知缺陷）；`A3`/`A3-orig` 为显式三色 AD 雅可比组装/直接求解（3 次 JVP + 显式三对角存储）；`A4` 为矩阵无关单次 `torch.func.jvp`（零计算图滞留）；`A4-mixed` 为 CUDA JVP + CPU `splu` 混布路径对照；`A5` 为 `torch.compile(jvp)` + 纯 GPU GMRES（含批量内积+二次正交化+小矩阵 CPU Givens 旋转，预条件 `n<=512` 用设备内 LU、`n>512` 用 PCR 三对角求解）。
- FP32 单独成组：面通量层沿用 harness 容差；完整求解器因 `1/h^2` 放大与 GMRES 舍入，外层阈值放宽至 `1e-3`（GMRES `rtol=1e-4, atol=1e-6`）并单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | n=31 | 0.147ms | — | 0.204ms (A1-opt-c) | 0.414ms | 5.860ms | 1.417ms (A4) | 0.189ms (A5) | 0.93x | 0.86x | 4.1x | 7.49x |
| assembly | cuda/fp32 | n=127 | 0.147ms | — | 0.202ms (A1-opt-c) | 0.419ms | 5.855ms | 1.406ms (A4) | 0.191ms (A5) | 0.95x | 0.88x | 4.2x | 7.35x |
| assembly | cuda/fp32 | n=1023 | — | — | 0.205ms (A1-opt-c) | 0.413ms | 5.877ms | 1.418ms (A4) | 0.186ms (A5) | 0.91x | 0.85x | 4.1x | 7.61x |
| assembly | cuda/fp32 | n=4095 | — | — | 0.210ms (A1-opt-c) | 0.428ms | 5.966ms | 1.448ms (A4) | 0.191ms (A5) | 0.91x | 0.87x | 4.1x | 7.58x |
| assembly | cuda/fp32 | n=32767 | — | — | 0.210ms (A1-opt-c) | 0.446ms | 6.041ms | 1.448ms (A4) | 0.193ms (A5) | 0.92x | 0.88x | 4.2x | 7.49x |
| assembly | cuda/fp64 | n=31 | 0.145ms | — | 0.203ms (A1-opt-c) | 0.408ms | 5.742ms | 1.380ms (A4) | 0.186ms (A5) | 0.92x | 0.87x | 4.2x | 7.43x |
| assembly | cuda/fp64 | n=127 | 0.153ms | — | 0.205ms (A1-opt-c) | 0.416ms | 5.771ms | 1.639ms (A4) | 0.189ms (A5) | 0.92x | 0.85x | 3.5x | 8.69x |
| assembly | cuda/fp64 | n=1023 | 0.146ms | — | 0.208ms (A1-opt-c) | 0.417ms | 5.786ms | 1.394ms (A4) | 0.191ms (A5) | 0.92x | 0.87x | 4.2x | 7.30x |
| assembly | cuda/fp64 | n=4095 | 0.147ms | — | 0.201ms (A1-opt-c) | 0.429ms | 5.829ms | 1.397ms (A4) | 0.190ms (A5) | 0.94x | 0.88x | 4.2x | 7.36x |
| assembly | cuda/fp64 | n=32767 | 0.151ms | — | 0.210ms (A1-opt-c) | 0.444ms | 5.927ms | 1.428ms (A4) | 0.188ms (A5) | 0.90x | 0.85x | 4.2x | 7.58x |
| local_jvp | cuda/fp32 | B=32 | 87.5µs | — | 63.4µs (A1-opt-c) | 0.437ms | 37.460ms | 1.466ms (A4) | 91.3µs (A5-Jrev) | 1.44x | 0.62x | 25.5x | 16.07x |
| local_jvp | cuda/fp32 | B=256 | 85.9µs | — | 68.3µs (A1-opt-c) | 0.446ms | 0.300s | 1.138ms (A4-Jrev) | 94.1µs (A5-Jrev) | 1.38x | 0.63x | 263.4x | 12.10x |
| local_jvp | cuda/fp32 | B=1024 | 89.1µs | — | 69.6µs (A1-opt-c) | 0.442ms | 1.192s | 1.462ms (A4) | 79.6µs (A5) | 1.14x | 0.52x | 815.3x | 18.38x |
| local_jvp | cuda/fp32 | B=4096 | 89.5µs | — | 71.8µs (A1-opt-c) | 0.449ms | 4.839s | 1.487ms (A4) | 0.108ms (A5-Jrev) | 1.50x | 0.72x | 3254.2x | 13.77x |
| local_jvp | cuda/fp32 | B=16384 | 88.9µs | — | 73.2µs (A1-opt-c) | 0.450ms | 19.288s | 1.494ms (A4) | 0.128ms (A5-Jrev) | 1.75x | 0.85x | 12905.8x | 11.64x |
| local_jvp | cuda/fp32 | B=65536 | 89.9µs | — | 75.9µs (A1-opt-c) | 0.453ms | 78.742s | 1.497ms (A4) | 0.136ms (A5) | 1.79x | 0.90x | 52600.7x | 10.99x |
| local_jvp | cuda/fp32 | B=262144 | 88.8µs | — | 95.7µs (A1-opt-c) | 1.230ms | 311.222s | 1.499ms (A4) | 0.137ms (A5) | 1.43x | 0.90x | 207652.2x | 10.93x |
| local_jvp | cuda/fp64 | B=32 | 87.2µs | — | 65.3µs (A1-opt-c) | 0.454ms | 36.447ms | 1.187ms (A4-Jrev) | 62.0µs (A5-Jrev) | 0.95x | 0.41x | 30.7x | 19.14x |
| local_jvp | cuda/fp64 | B=256 | 87.1µs | — | 70.2µs (A1-opt-c) | 0.439ms | 0.289s | 1.405ms (A4) | 88.6µs (A5) | 1.26x | 0.59x | 205.9x | 15.86x |
| local_jvp | cuda/fp64 | B=1024 | 88.5µs | — | 51.0µs (A1-opt-c) | 0.438ms | 1.159s | 1.410ms (A4) | 92.8µs (A5) | 1.82x | 0.62x | 821.7x | 15.20x |
| local_jvp | cuda/fp64 | B=4096 | 88.8µs | — | 91.8µs (A1-opt-c) | 0.441ms | 4.628s | 1.418ms (A4) | 63.6µs (A5) | 0.69x | 0.42x | 3264.0x | 22.31x |
| local_jvp | cuda/fp64 | B=16384 | 88.9µs | — | 76.9µs (A1-opt-c) | 0.446ms | 18.731s | 1.412ms (A4) | 99.6µs (A5) | 1.29x | 0.66x | 13263.0x | 14.18x |
| local_jvp | cuda/fp64 | B=65536 | 87.6µs | — | 90.9µs (A1-opt-c) | 0.452ms | 74.353s | 1.536ms (A4-Jrev) | 0.106ms (A5) | 1.17x | 0.67x | 48418.6x | 14.45x |
| local_jvp | cuda/fp64 | B=262144 | 87.6µs | — | 99.2µs (A1-opt-c) | 0.446ms | 303.323s | 1.427ms (A4) | 89.2µs (A5) | 0.90x | 0.59x | 212531.6x | 15.99x |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.140ms | — | — | — | — | 0.967ms (A4g-rev) | 68.7µs (A5g-rev) | — | — | — | 14.09x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.138ms | — | — | — | — | 0.963ms (A4g-rev) | 0.105ms (A5g-rev) | — | — | — | 9.19x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.140ms | — | — | — | — | 0.959ms (A4g-rev) | 0.114ms (A5g-rev) | — | — | — | 8.44x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.141ms | — | — | — | — | 0.971ms (A4g-rev) | 0.115ms (A5g-rev) | — | — | — | 8.47x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.139ms | — | — | — | — | 0.964ms (A4g-rev) | 0.120ms (A5g-rev) | — | — | — | 8.02x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.174ms | — | — | — | — | 0.969ms (A4g-rev) | 0.141ms (A5g-rev) | — | — | — | 6.86x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.148ms | — | — | — | — | 0.553ms (A4g-rev) | 0.169ms (A5g-rev) | — | — | — | 3.27x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.133ms | — | — | — | — | 0.955ms (A4g-rev) | 0.104ms (A5g-rev) | — | — | — | 9.14x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.138ms | — | — | — | — | 0.959ms (A4g-rev) | 0.113ms (A5g-rev) | — | — | — | 8.50x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.138ms | — | — | — | — | 0.956ms (A4g-rev) | 0.121ms (A5g-rev) | — | — | — | 7.92x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.140ms | — | — | — | — | 0.959ms (A4g-rev) | 0.124ms (A5g-rev) | — | — | — | 7.72x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.128ms | — | — | — | — | 0.961ms (A4g-rev) | 83.9µs (A5g-rev) | — | — | — | 11.46x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.151ms | — | — | — | — | 0.978ms (A4g-rev) | 0.157ms (A5g-rev) | — | — | — | 6.22x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.147ms | — | — | — | — | 0.981ms (A4g-rev) | 0.215ms (A5g-rev) | — | — | — | 4.55x |
| solver | cuda/fp32 | n=31 | — | — | 28.404ms (A1-opt) | — | 42.099ms | 0.107s (A4) | 27.901ms (A5) | 0.98x | 0.98x | 0.4x | 3.83x |
| solver | cuda/fp32 | n=63 | — | — | — | — | — | — (—) | 29.395ms (A5) | — | — | — | — |
| solver | cuda/fp32 | n=127 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=511 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=31 | — | — | 38.114ms (A1-opt) | 46.388ms | 48.181ms | 0.149s (A4) | 38.895ms (A5) | 1.02x | 1.02x | 0.3x | 3.82x |
| solver | cuda/fp64 | n=63 | — | — | 38.528ms (A1-opt) | 50.595ms | 48.665ms | 0.154s (A4) | 40.812ms (A5) | 1.06x | 1.06x | 0.3x | 3.77x |
| solver | cuda/fp64 | n=127 | — | — | 40.887ms (A1-opt) | 52.218ms | 50.844ms | 0.159s (A4) | 41.287ms (A5) | 1.01x | 1.01x | 0.3x | 3.85x |
| solver | cuda/fp64 | n=511 | — | — | 50.656ms (A1-opt) | 66.174ms | 57.085ms | 0.164s (A4-mixed) | 52.145ms (A5) | 1.03x | 1.03x | 0.3x | 3.14x |
| solver | cuda/fp64 | n=2047 | — | — | 0.205s (A1-opt) | — | 66.979ms | 0.322s (A4) | 0.205s (A5) | 1.00x | 1.00x | 0.2x | 1.57x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | B=32 | 0.140ms | 0.967ms | 6.92x | 60.6µs | 68.7µs | 1.13x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.138ms | 0.963ms | 6.96x | 57.5µs | 0.105ms | 1.82x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.140ms | 0.959ms | 6.86x | 59.4µs | 0.114ms | 1.91x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.141ms | 0.971ms | 6.88x | 61.0µs | 0.115ms | 1.88x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.139ms | 0.964ms | 6.94x | 64.1µs | 0.120ms | 1.87x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.174ms | 0.969ms | 5.58x | 80.1µs | 0.141ms | 1.76x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.148ms | 0.553ms | 3.75x | 87.8µs | 0.169ms | 1.92x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.133ms | 0.955ms | 7.19x | 56.4µs | 0.104ms | 1.85x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.138ms | 0.959ms | 6.97x | 60.5µs | 0.113ms | 1.86x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.138ms | 0.956ms | 6.93x | 61.3µs | 0.121ms | 1.97x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.140ms | 0.959ms | 6.83x | 63.8µs | 0.124ms | 1.95x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.128ms | 0.961ms | 7.50x | 68.7µs | 83.9µs | 1.22x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.151ms | 0.978ms | 6.47x | 87.2µs | 0.157ms | 1.80x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.147ms | 0.981ms | 6.69x | 0.104ms | 0.215ms | 2.07x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：17 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 83.5µs | 0.3s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 61.6µs | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 83.4µs | 0.4s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 87.9µs | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.124ms | 0.5s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 89.1µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.123ms | 0.6s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 0.159ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.186ms | 0.8s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 89.9µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 0.602ms | 1.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 0.565ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 78.3µs | 2.6s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 62.8µs | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 82.9µs | 0.4s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.112ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.125ms | 0.8s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 80.2µs | 0.1s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.133ms | 1.4s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 87.8µs | 0.0s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.192ms | 0.7s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 60.5µs | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 0.590ms | 0.8s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 0.634ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 75.9µs | 0.3s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 55.9µs | 0.2s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.107ms | 0.9s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 86.7µs | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.499ms | 0.6s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 67.3µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.840ms | 0.7s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.166ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 75.5µs | 0.5s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 55.1µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.108ms | 1.2s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.103ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.457ms | 0.6s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.103ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.840ms | 0.7s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.214ms | 0.0s |  |

- `assembly cuda/fp64 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=1023 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=1023 A0`: **FAIL_ACC** — rel_err=5.107e-03 > tol=1.0e-03
- `assembly cuda/fp32 n=1023 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=4095 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=4095 A0`: **FAIL_ACC** — rel_err=9.013e-02 > tol=1.0e-03
- `assembly cuda/fp32 n=4095 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=32767 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=32767 A0`: **FAIL_ACC** — rel_err=5.998e+00 > tol=1.0e-03
- `assembly cuda/fp32 n=32767 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `solver cuda/fp64 n=31 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=31 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=16 rms=4.23e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.16e-01); solver did not converge under the common criterion
- `solver cuda/fp64 n=63 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=63 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=63 A1-opt`: **NO_CONVERGE** — matrix-free analytic JVP Newton-Krylov; iters=7 krylov=40 rms=1.45e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A1-direct`: **NO_CONVERGE** — explicit analytic tridiag direct Newton contrast; iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=17 rms=4.19e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.63e+00); solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A3`: **NO_CONVERGE** — explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A4`: **NO_CONVERGE** — matrix-free torch.func.jvp Newton-Krylov; iters=7 krylov=40 rms=1.45e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp64 n=127 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=127 A1-opt`: **NO_CONVERGE** — matrix-free analytic JVP Newton-Krylov; iters=8 krylov=42 rms=5.76e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=127 A1-direct`: **NO_CONVERGE** — explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=127 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.80e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=9.58e-02); solver did not converge under the common criterion
- `solver cuda/fp32 n=127 A3`: **NO_CONVERGE** — explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=127 A4`: **NO_CONVERGE** — matrix-free torch.func.jvp Newton-Krylov; iters=7 krylov=39 rms=5.73e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=127 A5`: **NO_CONVERGE** — A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=7 krylov=39 rms=5.72e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp64 n=511 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=511 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=511 A1-opt`: **NO_CONVERGE** — matrix-free analytic JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not converge under the common criterion
- `solver cuda/fp32 n=511 A1-direct`: **NO_CONVERGE** — explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=7.40e-02 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=511 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.52e+00); solver did not converge under the common criterion
- `solver cuda/fp32 n=511 A3`: **NO_CONVERGE** — explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=7.40e-02 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=511 A4`: **NO_CONVERGE** — matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not converge under the common criterion
- `solver cuda/fp32 n=511 A5`: **NO_CONVERGE** — A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not converge under the common criterion
- `solver cuda/fp64 n=2047 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- （其余 8 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c07.py --out results/C07 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C07
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 336
  rows_ok: 278
  rows_negative: 48
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 8.858e-10
```
