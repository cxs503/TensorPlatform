# C14 — Hertz Contact Pair Implicit Midpoint & Tangent Stiffness (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorDEM` @ `44e2de5f5131`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：590（OK=488, 异常/负面=82）
- FP64 全方法相对解析参考最大误差：`7.300e-07`

## 摘要 / Abstract
本目录记录 `C14` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C14` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op`（size=`B=` 接触对批量，默认 32..524288）：沿用 `examples/adnum_c14.py` 参数 `(R=0.1, E*=1e6, R_eff=0.025)` 与 seed=23，50% 有效接触 (`r∈[0.097,0.0985]`) / 50% 分离 (`r∈[0.1015,0.103]`)；避开 `|r-R|<1.5e-3` 的 $C^1$ 接触起裂尖点（$\delta^{3/2}$ 三阶导发散，中心差分 `h=7.3e-6` 会失阶）。
- `A0`：无校验/无主机同步的批量 Hertz 法向力 `F(q)`；`A1-orig`：原仓 `hertz_pair_response(..., backend='analytic')`（含 `_validate` 主机同步与 FP64-only 校验，FP32 诚实报 UNSUPPORTED）；`A1-opt`：去校验/去同步的闭式切线刚度 `-k(n⊗n)+(mag/r)(I-n⊗n)`；`A3-orig`：原仓 `backend='ad'`（`vmap(jacrev)` 含 `_validate`）；`A4-rev/fwd`：`vmap(jacrev/jacfwd)`；`A5`：CUDA `torch.compile` 候选自动择优。
- `local_op_scalar`：自然标量接触势能 `U(q)=(8/15)E*√R_eff δ^(5/2)` 及其解析梯度 `∇U=-F`（`A1g-opt`），与 `autograd.grad`（`A4g-rev`/`A5g-rev`）对标正反向开销比。
- `step`（size=`B=` 批量接触对，默认 32..16384，`dt=TC/40`）与 `solver`（对心弹性碰撞完整轨迹，`div=20/40/80`，`steps=ceil(1.2*div)`，单接触对 `(1,3)`）：设备端薄适配器 `midpoint_step_dev` 绕过 `_validate` 并支持 FP32/CUDA，保持与原仓 `hertz_midpoint_step` 完全一致的残差定义、max-norm 收敛判据（FP64 `tol=1e-12`，FP32 单独放宽至 `tol=1e-6` 以匹配 `dt·v≈3.6e-5` 步长量级并高于 FP32 舍入底噪）、`max_iterations=20` 与 12 步回溯；参考解均为原仓 `backend='analytic'` 在 CPU FP64 的解。
- 已知边界：单接触对轨迹 `solver` 在 CUDA 上受核启动开销主导，易出现 GPU 慢于 CPU 的性能反转；原仓 `A1-orig`/`A3-orig` 在 FP32 上因 FP64-only 校验返回 UNSUPPORTED。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op | cpu/fp32 | B=32 | 62.7µs | — | 0.110ms (A1-opt) | — | 27.269ms | 1.064ms (A4-rev) | — (—) | 9.69x | 9.69x | 25.6x | — |
| local_op | cpu/fp32 | B=256 | 92.5µs | — | 5.988ms (A1-opt) | — | 0.223s | 6.000ms (A4-rev) | — (—) | 1.00x | 1.00x | 37.1x | — |
| local_op | cpu/fp32 | B=1024 | 5.937ms | — | 5.994ms (A1-opt) | — | 0.898s | 5.984ms (A4-fwd) | — (—) | 1.00x | 1.00x | 150.1x | — |
| local_op | cpu/fp32 | B=4096 | 8.529ms | — | 36.004ms (A1-opt) | — | 3.572s | 60.005ms (A4-fwd) | — (—) | 1.67x | 1.67x | 59.5x | — |
| local_op | cpu/fp32 | B=16384 | 24.003ms | — | 49.990ms (A1-opt) | — | 14.375s | 0.168s (A4-fwd) | — (—) | 3.35x | 3.35x | 85.8x | — |
| local_op | cpu/fp32 | B=65536 | 81.812ms | — | 99.975ms (A1-opt) | — | 57.436s | 0.224s (A4-fwd) | — (—) | 2.24x | 2.24x | 256.4x | — |
| local_op | cpu/fp32 | B=262144 | 77.040ms | — | 0.110s (A1-opt) | — | 235.703s | 0.254s (A4-fwd) | — (—) | 2.31x | 2.31x | 927.5x | — |
| local_op | cpu/fp64 | B=32 | 50.9µs | 0.255ms | 97.0µs (A1-opt) | 0.634ms | 26.384ms | 1.047ms (A4-rev) | — (—) | 10.79x | 10.79x | 25.2x | — |
| local_op | cpu/fp64 | B=256 | 6.002ms | 5.972ms | 7.479ms (A1-opt) | 38.005ms | 0.219s | 1.971ms (A4-fwd) | — (—) | 0.26x | 0.26x | 111.3x | — |
| local_op | cpu/fp64 | B=1024 | 0.115ms | 5.997ms | 5.999ms (A1-opt) | 35.995ms | 0.874s | 5.985ms (A4-rev) | — (—) | 1.00x | 1.00x | 146.1x | — |
| local_op | cpu/fp64 | B=4096 | 5.997ms | 44.048ms | 38.007ms (A1-opt) | 40.986ms | 3.503s | 67.077ms (A4-fwd) | — (—) | 1.76x | 1.76x | 52.2x | — |
| local_op | cpu/fp64 | B=16384 | 23.995ms | 0.103s | 57.405ms (A1-opt) | 0.256s | 14.066s | 0.160s (A4-fwd) | — (—) | 2.79x | 2.79x | 87.9x | — |
| local_op | cpu/fp64 | B=65536 | 80.940ms | 0.196s | 0.113s (A1-opt) | 0.698s | 75.264s | 0.250s (A4-fwd) | — (—) | 2.21x | 2.21x | 300.7x | — |
| local_op | cpu/fp64 | B=262144 | 74.987ms | 0.195s | 0.103s (A1-opt) | 0.725s | 225.010s | 0.241s (A4-fwd) | — (—) | 2.34x | 2.34x | 932.5x | — |
| local_op | cuda/fp32 | B=32 | 0.174ms | — | 46.8µs (A1-opt-c) | — | 94.927ms | 2.077ms (A4-fwd) | 72.1µs (A5) | 1.54x | 0.24x | 45.7x | 28.82x |
| local_op | cuda/fp32 | B=256 | 0.179ms | — | 47.4µs (A1-opt-c) | — | 0.653s | 2.098ms (A4-fwd) | 76.4µs (A5) | 1.61x | 0.29x | 311.4x | 27.47x |
| local_op | cuda/fp32 | B=1024 | 0.178ms | — | 48.5µs (A1-opt-c) | — | 1.708s | 1.703ms (A4-rev) | 75.3µs (A5) | 1.55x | 0.29x | 1002.7x | 22.63x |
| local_op | cuda/fp32 | B=4096 | 0.180ms | — | 52.9µs (A1-opt-c) | — | 7.721s | 2.088ms (A4-fwd) | 76.4µs (A5) | 1.45x | 0.29x | 3697.9x | 27.32x |
| local_op | cuda/fp32 | B=16384 | 0.180ms | — | 51.5µs (A1-opt-c) | — | 45.128s | 2.012ms (A4-rev) | 83.2µs (A5) | 1.62x | 0.31x | 22424.9x | 24.19x |
| local_op | cuda/fp32 | B=65536 | 0.176ms | — | 71.9µs (A1-opt-c) | — | 187.928s | 1.895ms (A4-rev) | 0.126ms (A5) | 1.75x | 0.47x | 99178.2x | 15.08x |
| local_op | cuda/fp32 | B=262144 | 0.177ms | — | 92.1µs (A1-opt-c) | — | 837.185s | 2.022ms (A4-fwd) | 0.183ms (A5) | 1.98x | 0.58x | 414032.5x | 11.08x |
| local_op | cuda/fp64 | B=32 | 0.422ms | 0.774ms | 49.2µs (A1-opt-c) | 1.589ms | 0.103s | 1.906ms (A4-fwd) | 81.2µs (A5) | 1.65x | 0.32x | 54.3x | 23.46x |
| local_op | cuda/fp64 | B=256 | 0.177ms | 0.496ms | 58.1µs (A1-opt-c) | 1.652ms | 0.641s | 2.020ms (A4-fwd) | 88.2µs (A5) | 1.52x | 0.34x | 317.4x | 22.91x |
| local_op | cuda/fp64 | B=1024 | 0.171ms | 0.497ms | 57.2µs (A1-opt-c) | 1.606ms | 1.882s | 1.979ms (A4-fwd) | 90.6µs (A5) | 1.58x | 0.34x | 951.0x | 21.85x |
| local_op | cuda/fp64 | B=4096 | 0.172ms | 0.674ms | 58.9µs (A1-opt-c) | 1.671ms | 8.471s | 1.799ms (A4-rev) | 92.6µs (A5) | 1.57x | 0.34x | 4708.3x | 19.43x |
| local_op | cuda/fp64 | B=16384 | 0.179ms | 0.498ms | 63.1µs (A1-opt-c) | 1.602ms | 52.473s | 1.997ms (A4-fwd) | 0.115ms (A5) | 1.83x | 0.44x | 26278.8x | 17.33x |
| local_op | cuda/fp64 | B=65536 | 0.173ms | 0.545ms | 0.141ms (A1-opt-c) | 1.640ms | 106.304s | 1.498ms (A4-rev) | 0.258ms (A5) | 1.83x | 0.63x | 70952.3x | 5.81x |
| local_op | cuda/fp64 | B=262144 | 0.175ms | 0.868ms | 0.419ms (A1-opt) | 1.716ms | 841.295s | 2.030ms (A4-fwd) | 0.951ms (A5) | 2.27x | 2.27x | 414334.1x | 2.13x |
| local_op_scalar | cpu/fp32 | B=32 | 62.1µs | — | 65.3µs (A1g-opt) | — | — | 0.281ms (A4g-rev) | — (—) | 4.31x | 4.31x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 6.819ms | — | 5.999ms (A1g-opt) | — | — | 5.997ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 5.982ms | — | 7.691ms (A1g-opt) | — | — | 8.999ms (A4g-rev) | — (—) | 1.17x | 1.17x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 5.998ms | — | 5.996ms (A1g-opt) | — | — | 5.997ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 12.987ms | — | 30.997ms (A1g-opt) | — | — | 31.994ms (A4g-rev) | — (—) | 1.03x | 1.03x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 76.277ms | — | 86.422ms (A1g-opt) | — | — | 0.179s (A4g-rev) | — (—) | 2.07x | 2.07x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 83.645ms | — | 90.020ms (A1g-opt) | — | — | 0.183s (A4g-rev) | — (—) | 2.03x | 2.03x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 52.1µs | — | 54.2µs (A1g-opt) | — | — | 0.266ms (A4g-rev) | — (—) | 4.91x | 4.91x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 76.4µs | — | 85.9µs (A1g-opt) | — | — | 0.348ms (A4g-rev) | — (—) | 4.06x | 4.06x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 5.998ms | — | 5.999ms (A1g-opt) | — | — | 5.999ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 8.094ms | — | 5.997ms (A1g-opt) | — | — | 5.997ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 11.997ms | — | 29.999ms (A1g-opt) | — | — | 30.022ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 77.342ms | — | 84.010ms (A1g-opt) | — | — | 0.190s (A4g-rev) | — (—) | 2.26x | 2.26x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 79.980ms | — | 85.009ms (A1g-opt) | — | — | 0.184s (A4g-rev) | — (—) | 2.16x | 2.16x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.175ms | — | 46.6µs (A1g-opt-c) | — | — | 0.787ms (A4g-rev) | 61.7µs (A5g-rev) | 1.33x | 0.33x | — | 12.76x |
| local_op_scalar | cuda/fp32 | B=256 | 0.178ms | — | 46.4µs (A1g-opt-c) | — | — | 0.661ms (A4g-rev) | 66.0µs (A5g-rev) | 1.42x | 0.35x | — | 10.00x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.175ms | — | 46.8µs (A1g-opt-c) | — | — | 1.072ms (A4g-rev) | 63.7µs (A5g-rev) | 1.36x | 0.34x | — | 16.83x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.179ms | — | 47.0µs (A1g-opt-c) | — | — | 0.662ms (A4g-rev) | 65.0µs (A5g-rev) | 1.38x | 0.35x | — | 10.19x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.177ms | — | 47.2µs (A1g-opt-c) | — | — | 1.102ms (A4g-rev) | 67.5µs (A5g-rev) | 1.43x | 0.36x | — | 16.33x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.227ms | — | 46.9µs (A1g-opt-c) | — | — | 1.127ms (A4g-rev) | 79.5µs (A5g-rev) | 1.70x | 0.41x | — | 14.17x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.187ms | — | 73.8µs (A1g-opt-c) | — | — | 0.668ms (A4g-rev) | 0.119ms (A5g-rev) | 1.62x | 0.64x | — | 5.60x |
| local_op_scalar | cuda/fp64 | B=32 | 0.178ms | — | 46.1µs (A1g-opt-c) | — | — | 0.940ms (A4g-rev) | 65.9µs (A5g-rev) | 1.43x | 0.35x | — | 14.26x |
| local_op_scalar | cuda/fp64 | B=256 | 0.176ms | — | 46.8µs (A1g-opt-c) | — | — | 0.610ms (A4g-rev) | 74.0µs (A5g-rev) | 1.58x | 0.39x | — | 8.24x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.176ms | — | 49.7µs (A1g-opt-c) | — | — | 0.821ms (A4g-rev) | 80.7µs (A5g-rev) | 1.62x | 0.43x | — | 10.18x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.182ms | — | 48.1µs (A1g-opt-c) | — | — | 1.113ms (A4g-rev) | 85.6µs (A5g-rev) | 1.78x | 0.46x | — | 13.01x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.178ms | — | 50.2µs (A1g-opt-c) | — | — | 1.067ms (A4g-rev) | 93.0µs (A5g-rev) | 1.85x | 0.49x | — | 11.47x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.186ms | — | 69.4µs (A1g-opt-c) | — | — | 0.595ms (A4g-rev) | 0.132ms (A5g-rev) | 1.90x | 0.69x | — | 4.50x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.185ms | — | 0.176ms (A1g-opt-c) | — | — | 1.144ms (A4g-rev) | 0.281ms (A5g-rev) | 1.59x | 1.50x | — | 4.07x |
| solver | cpu/fp32 | div=20(steps=24) | — | — | 10.338ms (A1-opt) | — | — | 30.869ms (A4-rev) | — (—) | 2.99x | 2.99x | — | — |
| solver | cpu/fp32 | div=40(steps=48) | — | — | 18.440ms (A1-opt) | — | — | 53.086ms (A4-rev) | — (—) | 2.88x | 2.88x | — | — |
| solver | cpu/fp32 | div=80(steps=96) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | div=20(steps=24) | — | 27.682ms | 15.699ms (A1-opt) | — | 0.187s | 57.062ms (A4-rev) | — (—) | 3.63x | 3.63x | 3.3x | — |
| solver | cpu/fp64 | div=40(steps=48) | — | 50.614ms | 28.852ms (A1-opt) | — | 0.332s | 0.101s (A4-rev) | — (—) | 3.48x | 3.48x | 3.3x | — |
| solver | cpu/fp64 | div=80(steps=96) | — | 74.889ms | 39.895ms (A1-opt) | — | 0.472s | 0.126s (A4-rev) | — (—) | 3.15x | 3.15x | 3.8x | — |
| solver | cuda/fp32 | div=20(steps=24) | — | — | 26.416ms (A1-opt-c) | — | — | 61.203ms (A4-fwd) | 27.144ms (A5) | 1.03x | 1.02x | — | 2.25x |
| solver | cuda/fp32 | div=40(steps=48) | — | — | 46.724ms (A1-opt) | — | — | 0.104s (A4-fwd) | 47.448ms (A5) | 1.02x | 1.02x | — | 2.19x |
| solver | cuda/fp32 | div=80(steps=96) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | div=20(steps=24) | — | 75.805ms | 45.736ms (A1-opt-c) | — | 0.493s | 0.117s (A4-fwd) | 47.812ms (A5) | 1.05x | 0.97x | 4.2x | 2.44x |
| solver | cuda/fp64 | div=40(steps=48) | — | 0.141s | 81.002ms (A1-opt-c) | — | 0.970s | 0.200s (A4-fwd) | 84.304ms (A5) | 1.04x | 1.00x | 4.8x | 2.37x |
| solver | cuda/fp64 | div=80(steps=96) | — | 0.203s | 0.112s (A1-opt) | — | 1.495s | 0.259s (A4-fwd) | 0.116s (A5) | 1.03x | 1.03x | 5.8x | 2.24x |
| step | cpu/fp32 | B=32 | — | — | 6.002ms (A1-opt) | 5.991ms | — | 6.050ms (A4-fwd) | — (—) | 1.01x | 1.01x | — | — |
| step | cpu/fp32 | B=256 | — | — | 30.997ms (A1-opt) | 63.995ms | — | 36.982ms (A4-fwd) | — (—) | 1.19x | 1.19x | — | — |
| step | cpu/fp32 | B=1024 | — | — | 13.935ms (A1-opt) | 71.274ms | — | 30.933ms (A4-rev) | — (—) | 2.22x | 2.22x | — | — |
| step | cpu/fp32 | B=4096 | — | — | 2.568ms (A1-opt) | 4.790ms | — | 4.415ms (A4-rev) | — (—) | 1.72x | 1.72x | — | — |
| step | cpu/fp32 | B=16384 | — | — | 0.382s (A1-opt) | 0.583s | — | 0.491s (A4-rev) | — (—) | 1.29x | 1.29x | — | — |
| step | cpu/fp64 | B=32 | — | 15.873ms | 12.020ms (A1-opt) | 12.995ms | 18.833ms | 13.425ms (A4-rev) | — (—) | 1.12x | 1.12x | 1.4x | — |
| step | cpu/fp64 | B=256 | — | 33.513ms | 46.007ms (A1-opt) | 0.124s | 47.755ms | 54.983ms (A4-rev) | — (—) | 1.20x | 1.20x | 0.9x | — |
| step | cpu/fp64 | B=1024 | — | 45.939ms | 54.007ms (A1-opt) | 0.118s | 47.007ms | 56.744ms (A4-rev) | — (—) | 1.05x | 1.05x | 0.8x | — |
| step | cpu/fp64 | B=4096 | — | 0.243s | 0.155s (A1-opt) | 0.158s | 0.498s | 11.061ms (A4-rev) | — (—) | 0.07x | 0.07x | 45.0x | — |
| step | cpu/fp64 | B=16384 | — | 21.474ms | 16.462ms (A1-opt) | 26.858ms | 58.944ms | 31.568ms (A4-fwd) | — (—) | 1.92x | 1.92x | 1.9x | — |
| step | cuda/fp32 | B=32 | — | — | 1.398ms (A1-opt) | 2.851ms | — | 3.622ms (A4-fwd) | 1.479ms (A5) | 1.06x | 1.06x | — | 2.45x |
| step | cuda/fp32 | B=256 | — | — | 1.406ms (A1-opt) | 2.811ms | — | 3.271ms (A4-fwd) | 1.457ms (A5) | 1.04x | 1.04x | — | 2.24x |
| step | cuda/fp32 | B=1024 | — | — | 1.419ms (A1-opt-c) | 2.950ms | — | 3.329ms (A4-fwd) | 1.503ms (A5) | 1.06x | 1.05x | — | 2.22x |
| step | cuda/fp32 | B=4096 | — | — | 1.415ms (A1-opt-c) | 2.865ms | — | 2.715ms (A4-rev) | 1.452ms (A5) | 1.03x | 1.02x | — | 1.87x |
| step | cuda/fp32 | B=16384 | — | — | 1.408ms (A1-opt) | 2.758ms | — | 3.217ms (A4-fwd) | 1.450ms (A5) | 1.03x | 1.03x | — | 2.22x |
| step | cuda/fp64 | B=32 | — | 5.774ms | 2.363ms (A1-opt) | 5.099ms | 22.941ms | 6.280ms (A4-fwd) | 2.410ms (A5) | 1.02x | 1.02x | 3.7x | 2.61x |
| step | cuda/fp64 | B=256 | — | 3.843ms | 2.410ms (A1-opt-c) | 6.778ms | 35.006ms | 6.224ms (A4-fwd) | 2.468ms (A5) | 1.02x | 1.02x | 5.6x | 2.52x |
| step | cuda/fp64 | B=1024 | — | 3.885ms | 2.383ms (A1-opt) | 5.099ms | 34.690ms | 6.375ms (A4-fwd) | 2.493ms (A5) | 1.05x | 1.05x | 5.4x | 2.56x |
| step | cuda/fp64 | B=4096 | — | 7.047ms | 2.404ms (A1-opt) | 5.358ms | 31.362ms | 6.048ms (A4-fwd) | 2.637ms (A5) | 1.10x | 1.10x | 5.2x | 2.29x |
| step | cuda/fp64 | B=16384 | — | 3.989ms | 2.458ms (A1-opt-c) | 5.273ms | 15.773ms | 6.145ms (A4-fwd) | 4.116ms (A5) | 1.67x | 1.66x | 2.6x | 1.49x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 62.1µs | 0.281ms | 4.53x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 6.819ms | 5.997ms | 0.88x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 5.982ms | 8.999ms | 1.50x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 5.998ms | 5.997ms | 1.00x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 12.987ms | 31.994ms | 2.46x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 76.277ms | 0.179s | 2.35x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 83.645ms | 0.183s | 2.19x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 52.1µs | 0.266ms | 5.10x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 76.4µs | 0.348ms | 4.56x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 5.998ms | 5.999ms | 1.00x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 8.094ms | 5.997ms | 0.74x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 11.997ms | 30.022ms | 2.50x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 77.342ms | 0.190s | 2.45x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 79.980ms | 0.184s | 2.30x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.175ms | 0.787ms | 4.51x | 46.1µs | 61.7µs | 1.34x |
| local_op_scalar | cuda/fp32 | B=256 | 0.178ms | 0.661ms | 3.72x | 45.9µs | 66.0µs | 1.44x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.175ms | 1.072ms | 6.11x | 45.7µs | 63.7µs | 1.39x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.179ms | 0.662ms | 3.70x | 46.4µs | 65.0µs | 1.40x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.177ms | 1.102ms | 6.22x | 46.6µs | 67.5µs | 1.45x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.227ms | 1.127ms | 4.97x | 48.2µs | 79.5µs | 1.65x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.187ms | 0.668ms | 3.58x | 59.3µs | 0.119ms | 2.01x |
| local_op_scalar | cuda/fp64 | B=32 | 0.178ms | 0.940ms | 5.27x | 47.1µs | 65.9µs | 1.40x |
| local_op_scalar | cuda/fp64 | B=256 | 0.176ms | 0.610ms | 3.46x | 46.8µs | 74.0µs | 1.58x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.176ms | 0.821ms | 4.66x | 46.5µs | 80.7µs | 1.74x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.182ms | 1.113ms | 6.13x | 49.3µs | 85.6µs | 1.74x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.178ms | 1.067ms | 6.00x | 53.7µs | 93.0µs | 1.73x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.186ms | 0.595ms | 3.20x | 81.3µs | 0.132ms | 1.63x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.185ms | 1.144ms | 6.19x | 0.129ms | 0.281ms | 2.17x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_op | fp32 | B=32 | 0.110ms | 46.8µs | 2.35x | 1.064ms | 72.1µs | 14.77x | 1.52x | no |
| local_op | fp32 | B=256 | 5.988ms | 47.4µs | 126.44x | 6.000ms | 76.4µs | 78.55x | 78.39x | no |
| local_op | fp32 | B=1024 | 5.994ms | 48.5µs | 123.71x | 5.984ms | 75.3µs | 79.52x | 79.65x | no |
| local_op | fp32 | B=4096 | 36.004ms | 52.9µs | 681.11x | 60.005ms | 76.4µs | 785.23x | 471.16x | no |
| local_op | fp32 | B=16384 | 49.990ms | 51.5µs | 970.95x | 0.168s | 83.2µs | 2013.63x | 600.83x | no |
| local_op | fp32 | B=65536 | 99.975ms | 71.9µs | 1389.62x | 0.224s | 0.126ms | 1782.02x | 795.41x | no |
| local_op | fp32 | B=262144 | 0.110s | 92.1µs | 1196.52x | 0.254s | 0.183ms | 1392.17x | 603.52x | no |
| local_op | fp64 | B=32 | 97.0µs | 49.2µs | 1.97x | 1.047ms | 81.2µs | 12.89x | 1.19x | no |
| local_op | fp64 | B=256 | 7.479ms | 58.1µs | 128.70x | 1.971ms | 88.2µs | 22.34x | 84.80x | no |
| local_op | fp64 | B=1024 | 5.999ms | 57.2µs | 104.80x | 5.985ms | 90.6µs | 66.06x | 66.21x | no |
| local_op | fp64 | B=4096 | 38.007ms | 58.9µs | 645.30x | 67.077ms | 92.6µs | 724.53x | 410.53x | no |
| local_op | fp64 | B=16384 | 57.405ms | 63.1µs | 909.27x | 0.160s | 0.115ms | 1388.22x | 498.10x | no |
| local_op | fp64 | B=65536 | 0.113s | 0.141ms | 803.54x | 0.250s | 0.258ms | 969.97x | 438.47x | no |
| local_op | fp64 | B=262144 | 0.103s | 0.419ms | 246.70x | 0.241s | 0.951ms | 253.71x | 108.60x | no |
| local_op_scalar | fp32 | B=32 | 65.3µs | 46.6µs | 1.40x | 0.281ms | 61.7µs | 4.56x | 1.06x | no |
| local_op_scalar | fp32 | B=256 | 5.999ms | 46.4µs | 129.18x | 5.997ms | 66.0µs | 90.82x | 90.84x | no |
| local_op_scalar | fp32 | B=1024 | 7.691ms | 46.8µs | 164.33x | 8.999ms | 63.7µs | 141.30x | 120.76x | no |
| local_op_scalar | fp32 | B=4096 | 5.996ms | 47.0µs | 127.52x | 5.997ms | 65.0µs | 92.28x | 92.26x | no |
| local_op_scalar | fp32 | B=16384 | 30.997ms | 47.2µs | 656.79x | 31.994ms | 67.5µs | 474.07x | 459.30x | no |
| local_op_scalar | fp32 | B=65536 | 86.422ms | 46.9µs | 1843.90x | 0.179s | 79.5µs | 2250.48x | 1086.60x | no |
| local_op_scalar | fp32 | B=262144 | 90.020ms | 73.8µs | 1220.28x | 0.183s | 0.119ms | 1534.14x | 754.80x | no |
| local_op_scalar | fp64 | B=32 | 54.2µs | 46.1µs | 1.18x | 0.266ms | 65.9µs | 4.03x | 0.82x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=256 | 85.9µs | 46.8µs | 1.83x | 0.348ms | 74.0µs | 4.71x | 1.16x | no |
| local_op_scalar | fp64 | B=1024 | 5.999ms | 49.7µs | 120.64x | 5.999ms | 80.7µs | 74.36x | 74.35x | no |
| local_op_scalar | fp64 | B=4096 | 5.997ms | 48.1µs | 124.74x | 5.997ms | 85.6µs | 70.10x | 70.09x | no |
| local_op_scalar | fp64 | B=16384 | 29.999ms | 50.2µs | 597.96x | 30.022ms | 93.0µs | 322.85x | 322.60x | no |
| local_op_scalar | fp64 | B=65536 | 84.010ms | 69.4µs | 1209.80x | 0.190s | 0.132ms | 1435.03x | 635.29x | no |
| local_op_scalar | fp64 | B=262144 | 85.009ms | 0.176ms | 482.75x | 0.184s | 0.281ms | 655.01x | 302.83x | no |
| solver | fp32 | div=20(steps=24) | 10.338ms | 26.416ms | 0.39x | 30.869ms | 27.144ms | 1.14x | 0.38x | YES(GPU更慢) |
| solver | fp32 | div=40(steps=48) | 18.440ms | 46.724ms | 0.39x | 53.086ms | 47.448ms | 1.12x | 0.39x | YES(GPU更慢) |
| solver | fp32 | div=80(steps=96) | — | — | — | — | — | — | — | no |
| solver | fp64 | div=20(steps=24) | 15.699ms | 45.736ms | 0.34x | 57.062ms | 47.812ms | 1.19x | 0.33x | YES(GPU更慢) |
| solver | fp64 | div=40(steps=48) | 28.852ms | 81.002ms | 0.36x | 0.101s | 84.304ms | 1.19x | 0.34x | YES(GPU更慢) |
| solver | fp64 | div=80(steps=96) | 39.895ms | 0.112s | 0.36x | 0.126s | 0.116s | 1.09x | 0.35x | YES(GPU更慢) |
| step | fp32 | B=32 | 6.002ms | 1.398ms | 4.29x | 6.050ms | 1.479ms | 4.09x | 4.06x | no |
| step | fp32 | B=256 | 30.997ms | 1.406ms | 22.04x | 36.982ms | 1.457ms | 25.37x | 21.27x | no |
| step | fp32 | B=1024 | 13.935ms | 1.419ms | 9.82x | 30.933ms | 1.503ms | 20.59x | 9.27x | no |
| step | fp32 | B=4096 | 2.568ms | 1.415ms | 1.81x | 4.415ms | 1.452ms | 3.04x | 1.77x | no |
| step | fp32 | B=16384 | 0.382s | 1.408ms | 271.21x | 0.491s | 1.450ms | 338.63x | 263.45x | no |
| step | fp64 | B=32 | 12.020ms | 2.363ms | 5.09x | 13.425ms | 2.410ms | 5.57x | 4.99x | no |
| step | fp64 | B=256 | 46.007ms | 2.410ms | 19.09x | 54.983ms | 2.468ms | 22.28x | 18.64x | no |
| step | fp64 | B=1024 | 54.007ms | 2.383ms | 22.66x | 56.744ms | 2.493ms | 22.76x | 21.66x | no |
| step | fp64 | B=4096 | 0.155s | 2.404ms | 64.46x | 11.061ms | 2.637ms | 4.19x | 58.77x | no |
| step | fp64 | B=16384 | 16.462ms | 2.458ms | 6.70x | 31.568ms | 4.116ms | 7.67x | 4.00x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：15 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 80.6µs | 0.1s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 44.9µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 81.5µs | 0.1s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.216ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.162ms | 0.3s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 73.9µs | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 70.3µs | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.173ms | 0.4s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 0.448ms | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.422ms | 0.0s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.139ms | 8.4s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 47.2µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.458ms | 0.1s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.435ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.156ms | 0.5s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 95.4µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 76.6µs | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 1.007ms | 0.4s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 1.161ms | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.951ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 80.0µs | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 55.1µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.111ms | 0.1s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 57.9µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 79.2µs | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 38.3µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 78.4µs | 0.1s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 72.5µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.591ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 60.3µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.535ms | 0.1s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.125ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.145ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 38.9µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.114ms | 0.1s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.119ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 79.2µs | 0.1s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 40.0µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.179ms | 0.1s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.176ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.633ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 64.9µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.857ms | 0.1s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.279ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 15 条）：
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=32 A2`: **FAIL_ACC** — rel_err=3.924e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=3.924e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=256 A2`: **FAIL_ACC** — rel_err=5.053e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=5.053e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=4.669e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=4.669e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=4.552e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=4.552e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=4.589e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=16384 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=4.589e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=16384 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=4.564e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=65536 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=4.564e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=65536 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cpu/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=4.583e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=262144 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- （其余 42 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c14.py --out results/C14 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C14
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 590
  rows_ok: 488
  rows_negative: 82
  compile_failures: 15
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 7.300e-07
```
