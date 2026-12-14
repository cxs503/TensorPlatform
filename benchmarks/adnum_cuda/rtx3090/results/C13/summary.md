# C13 — D2Q9 BFL Cut-Cell Boundary Linearization & Rollout (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorLBM` @ `1649ae2ec096`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：502（OK=434, 异常/负面=48）
- FP64 全方法相对解析参考最大误差：`1.040e-07`

## 摘要 / Abstract
本目录记录 `C13` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C13` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`：`size=B` 为独立切割连杆样本数，输入状态 `(fi, fd, fs, sf, ss, wall_proj)` 覆盖 `q<0.5` 与 `q>0.5` 两支（避开 `q=0.05/0.5/0.95` 折点），同时评测矩阵无关 `A4`（`vmap(jvp)`）、矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||F||^2` 正反向开销比；
- `field_jvp`：`size=N^2` 为圆柱切割网格格点数（`N=16/32/64/128`，与 `examples/adnum_c13.py` 一致）；原仓 `BFLLinearization.action` / `rollout` 按设计要求 CPU FP64，CUDA 与 FP32 下调用 `A1-orig`/`A4-orig` 如实得到 `UNSUPPORTED`；
- 薄设备端适配器说明（`A1-opt`/`A4`/`A5`）：把 `BFLLinearization` 预计算的 CPU 索引张量 `(solid, x, y, i, d, behind, target)` 与 `D2Q9 C/W` 搬移至目标设备，去除每步主机同步校检（`isfinite` 与 SDF 拓扑校验），并沿用与原仓 `BFLLinearization._value`/`action`/`collision_action` 完全一致的代数公式；已在 CPU FP64 上核验薄适配器与原仓 `op.action` 相对误差及 `op.value` 对 `interpolated_bounce_back_2d` 误差；
- `rollout`：`size=9*N^2` 为 12 步碰撞-迁移-BFL 固定拓扑轨迹灵敏度（`direction=(0, -1, 0)`，`tau=0.8`）；FP32 组单列，不替代 FP64 验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| field_jvp | cpu/fp32 | N=16(cuts=70) | 0.214ms | — | 0.422ms (A1-opt) | 0.539ms | — | 2.538ms (A4) | — (—) | 6.02x | 6.02x | — | — |
| field_jvp | cpu/fp32 | N=32(cuts=138) | 0.226ms | — | 0.441ms (A1-opt) | 0.587ms | — | 2.462ms (A4) | — (—) | 5.59x | 5.59x | — | — |
| field_jvp | cpu/fp32 | N=64(cuts=276) | 5.999ms | — | 5.999ms (A1-opt) | 72.991ms | — | 13.001ms (A4) | — (—) | 2.17x | 2.17x | — | — |
| field_jvp | cpu/fp32 | N=128(cuts=548) | 11.518ms | — | 8.989ms (A1-opt) | 96.054ms | — | 29.026ms (A4) | — (—) | 3.23x | 3.23x | — | — |
| field_jvp | cpu/fp64 | N=16(cuts=70) | 0.200ms | 0.822ms | 0.399ms (A1-opt) | 0.488ms | — | 2.525ms (A4) | — (—) | 6.33x | 6.33x | — | — |
| field_jvp | cpu/fp64 | N=32(cuts=138) | 0.222ms | 1.009ms | 0.428ms (A1-opt) | 0.603ms | — | 2.548ms (A4) | — (—) | 5.95x | 5.95x | — | — |
| field_jvp | cpu/fp64 | N=64(cuts=276) | 6.912ms | 0.134s | 5.996ms (A1-opt) | 85.980ms | — | 13.628ms (A4) | — (—) | 2.27x | 2.27x | — | — |
| field_jvp | cpu/fp64 | N=128(cuts=548) | 12.978ms | 0.290s | 17.903ms (A1-opt) | 0.176s | — | 24.787ms (A4) | — (—) | 1.38x | 1.38x | — | — |
| field_jvp | cuda/fp32 | N=16(cuts=70) | 0.524ms | — | 1.012ms (A1-opt) | 1.203ms | — | 3.442ms (A4) | 0.212ms (A5) | 0.21x | 0.21x | — | 16.24x |
| field_jvp | cuda/fp32 | N=32(cuts=138) | 0.543ms | — | 1.026ms (A1-opt) | 1.227ms | — | 3.464ms (A4) | 0.293ms (A5) | 0.29x | 0.29x | — | 11.83x |
| field_jvp | cuda/fp32 | N=64(cuts=276) | 0.545ms | — | 1.093ms (A1-opt) | 1.243ms | — | 3.513ms (A4) | 0.263ms (A5) | 0.24x | 0.24x | — | 13.36x |
| field_jvp | cuda/fp32 | N=128(cuts=548) | 0.609ms | — | 1.293ms (A1-opt) | 1.385ms | — | 7.531ms (A4) | 0.298ms (A5) | 0.23x | 0.23x | — | 25.24x |
| field_jvp | cuda/fp64 | N=16(cuts=70) | 0.529ms | — | 1.015ms (A1-opt) | 1.209ms | — | 3.350ms (A4) | 0.206ms (A5) | 0.20x | 0.20x | — | 16.25x |
| field_jvp | cuda/fp64 | N=32(cuts=138) | 0.704ms | — | 1.034ms (A1-opt) | 1.216ms | — | 3.417ms (A4) | 0.269ms (A5) | 0.26x | 0.26x | — | 12.71x |
| field_jvp | cuda/fp64 | N=64(cuts=276) | 0.558ms | — | 1.121ms (A1-opt) | 1.222ms | — | 3.582ms (A4) | 0.274ms (A5) | 0.24x | 0.24x | — | 13.09x |
| field_jvp | cuda/fp64 | N=128(cuts=548) | 0.722ms | — | 1.351ms (A1-opt) | 2.551ms | — | 6.626ms (A4) | 0.311ms (A5) | 0.23x | 0.23x | — | 21.28x |
| local_jvp | cpu/fp32 | B=32 | 0.133ms | — | 0.258ms (A1-opt) | 0.416ms | 42.491ms | 1.483ms (A4-Jrev) | — (—) | 5.76x | 5.76x | 28.7x | — |
| local_jvp | cpu/fp32 | B=256 | 0.135ms | — | 0.503ms (A1-opt) | 0.440ms | 0.340s | 1.619ms (A4-Jrev) | — (—) | 3.22x | 3.22x | 210.1x | — |
| local_jvp | cpu/fp32 | B=1024 | 0.146ms | — | 0.420ms (A1-opt) | 0.526ms | 1.387s | 1.723ms (A4-Jrev) | — (—) | 4.10x | 4.10x | 805.4x | — |
| local_jvp | cpu/fp32 | B=4096 | 0.182ms | — | 0.544ms (A1-opt) | 0.738ms | 6.415s | 1.992ms (A4-Jrev) | — (—) | 3.66x | 3.66x | 3221.0x | — |
| local_jvp | cpu/fp32 | B=16384 | 0.355ms | — | 1.045ms (A1-opt) | 53.017ms | 23.814s | 3.201ms (A4) | — (—) | 3.06x | 3.06x | 7439.0x | — |
| local_jvp | cpu/fp32 | B=65536 | 0.161s | — | 0.361s (A1-opt) | 0.447s | 91.872s | 0.474s (A4-Jrev) | — (—) | 1.31x | 1.31x | 193.8x | — |
| local_jvp | cpu/fp32 | B=262144 | 0.150s | — | 0.410s (A1-opt) | 0.481s | 380.226s | 0.417s (A4-Jrev) | — (—) | 1.01x | 1.01x | 912.9x | — |
| local_jvp | cpu/fp64 | B=32 | 0.108ms | — | 0.221ms (A1-opt) | 0.360ms | 39.022ms | 1.441ms (A4-Jrev) | — (—) | 6.53x | 6.53x | 27.1x | — |
| local_jvp | cpu/fp64 | B=256 | 0.119ms | — | 0.350ms (A1-opt) | 0.413ms | 0.317s | 1.578ms (A4-Jrev) | — (—) | 4.50x | 4.50x | 201.2x | — |
| local_jvp | cpu/fp64 | B=1024 | 0.127ms | — | 0.384ms (A1-opt) | 0.473ms | 1.272s | 1.683ms (A4-Jrev) | — (—) | 4.38x | 4.38x | 755.6x | — |
| local_jvp | cpu/fp64 | B=4096 | 0.169ms | — | 0.550ms (A1-opt) | 1.162ms | 5.296s | 1.963ms (A4-Jrev) | — (—) | 3.57x | 3.57x | 2698.2x | — |
| local_jvp | cpu/fp64 | B=16384 | 0.459ms | — | 1.406ms (A1-opt) | 51.032ms | 21.268s | 3.232ms (A4) | — (—) | 2.30x | 2.30x | 6581.2x | — |
| local_jvp | cpu/fp64 | B=65536 | 0.142s | — | 0.352s (A1-opt) | 0.434s | 84.827s | 0.413s (A4-Jrev) | — (—) | 1.17x | 1.17x | 205.6x | — |
| local_jvp | cpu/fp64 | B=262144 | 0.156s | — | 0.347s (A1-opt) | 0.454s | 343.247s | 0.410s (A4) | — (—) | 1.18x | 1.18x | 837.5x | — |
| local_jvp | cuda/fp32 | B=32 | 0.306ms | — | 93.5µs (A1-opt-c) | 0.927ms | 62.146ms | 2.389ms (A4) | 0.104ms (A5-Jrev) | 1.12x | 0.16x | 26.0x | 22.86x |
| local_jvp | cuda/fp32 | B=256 | 0.317ms | — | 0.128ms (A1-opt-c) | 0.935ms | 0.501s | 2.435ms (A4) | 0.112ms (A5-Jrev) | 0.88x | 0.17x | 205.7x | 21.71x |
| local_jvp | cuda/fp32 | B=1024 | 0.317ms | — | 0.101ms (A1-opt-c) | 0.935ms | 2.048s | 2.466ms (A4) | 0.111ms (A5-Jrev) | 1.10x | 0.17x | 830.5x | 22.17x |
| local_jvp | cuda/fp32 | B=4096 | 0.317ms | — | 95.4µs (A1-opt-c) | 0.940ms | 8.520s | 2.513ms (A4) | 0.116ms (A5-Jrev) | 1.22x | 0.18x | 3389.6x | 21.62x |
| local_jvp | cuda/fp32 | B=16384 | 0.325ms | — | 99.9µs (A1-opt-c) | 0.951ms | 33.254s | 2.822ms (A4) | 0.133ms (A5-Jrev) | 1.33x | 0.21x | 11782.4x | 21.19x |
| local_jvp | cuda/fp32 | B=65536 | 0.324ms | — | 95.9µs (A1-opt-c) | 0.938ms | 135.322s | 2.546ms (A4-Jrev) | 0.145ms (A5) | 1.51x | 0.21x | 53160.3x | 17.61x |
| local_jvp | cuda/fp32 | B=262144 | 0.325ms | — | 97.5µs (A1-opt-c) | 0.972ms | 561.778s | 2.781ms (A4) | 0.146ms (A5) | 1.49x | 0.22x | 201982.3x | 19.09x |
| local_jvp | cuda/fp64 | B=32 | 0.302ms | — | 94.3µs (A1-opt-c) | 0.911ms | 60.725ms | 2.298ms (A4) | 0.115ms (A5-Jrev) | 1.22x | 0.18x | 26.4x | 19.91x |
| local_jvp | cuda/fp64 | B=256 | 0.317ms | — | 93.2µs (A1-opt-c) | 0.924ms | 0.490s | 2.320ms (A4) | 0.128ms (A5-Jrev) | 1.38x | 0.20x | 211.0x | 18.08x |
| local_jvp | cuda/fp64 | B=1024 | 0.322ms | — | 0.122ms (A1-opt-c) | 0.947ms | 2.087s | 2.478ms (A4) | 0.130ms (A5) | 1.07x | 0.20x | 842.5x | 18.99x |
| local_jvp | cuda/fp64 | B=4096 | 0.466ms | — | 99.7µs (A1-opt-c) | 0.930ms | 8.005s | 2.371ms (A4) | 0.142ms (A5-Jrev) | 1.42x | 0.22x | 3376.7x | 16.72x |
| local_jvp | cuda/fp64 | B=16384 | 0.317ms | — | 96.9µs (A1-opt-c) | 0.925ms | 32.080s | 2.380ms (A4) | 0.146ms (A5) | 1.51x | 0.23x | 13479.6x | 16.29x |
| local_jvp | cuda/fp64 | B=65536 | 0.315ms | — | 0.101ms (A1-opt-c) | 0.937ms | 128.397s | 2.288ms (A4-Jrev) | 0.142ms (A5) | 1.41x | 0.16x | 56107.2x | 16.07x |
| local_jvp | cuda/fp64 | B=262144 | 0.333ms | — | 0.147ms (A1-opt-c) | 0.972ms | 545.742s | 2.657ms (A4) | 0.200ms (A5) | 1.37x | 0.30x | 205371.0x | 13.26x |
| local_jvp_scalar | cpu/fp32 | B=32 | 0.158ms | — | — | — | — | 0.625ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 0.162ms | — | — | — | — | 0.651ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.277ms | — | — | — | — | 0.929ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.310ms | — | — | — | — | 1.179ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 0.579ms | — | — | — | — | 1.645ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 0.183s | — | — | — | — | 0.481s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 0.185s | — | — | — | — | 0.558s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 0.131ms | — | — | — | — | 0.566ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 0.200ms | — | — | — | — | 0.618ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 0.216ms | — | — | — | — | 0.914ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 0.288ms | — | — | — | — | 1.106ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 0.551ms | — | — | — | — | 2.078ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 0.180s | — | — | — | — | 0.537s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 0.171s | — | — | — | — | 0.488s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.378ms | — | — | — | — | 1.663ms (A4g-rev) | 0.113ms (A5g-rev) | — | — | — | 14.76x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.382ms | — | — | — | — | 2.547ms (A4g-rev) | 0.122ms (A5g-rev) | — | — | — | 20.96x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.391ms | — | — | — | — | 2.658ms (A4g-rev) | 0.120ms (A5g-rev) | — | — | — | 22.13x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.405ms | — | — | — | — | 1.663ms (A4g-rev) | 0.121ms (A5g-rev) | — | — | — | 13.69x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.393ms | — | — | — | — | 2.577ms (A4g-rev) | 0.127ms (A5g-rev) | — | — | — | 20.23x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.415ms | — | — | — | — | 2.734ms (A4g-rev) | 0.159ms (A5g-rev) | — | — | — | 17.21x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.407ms | — | — | — | — | 2.879ms (A4g-rev) | 0.381ms (A5g-rev) | — | — | — | 7.56x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.374ms | — | — | — | — | 1.532ms (A4g-rev) | 0.137ms (A5g-rev) | — | — | — | 11.17x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.381ms | — | — | — | — | 2.524ms (A4g-rev) | 0.141ms (A5g-rev) | — | — | — | 17.88x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.392ms | — | — | — | — | 1.631ms (A4g-rev) | 0.148ms (A5g-rev) | — | — | — | 11.00x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.383ms | — | — | — | — | 2.493ms (A4g-rev) | 0.152ms (A5g-rev) | — | — | — | 16.41x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.389ms | — | — | — | — | 2.483ms (A4g-rev) | 0.165ms (A5g-rev) | — | — | — | 15.03x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.387ms | — | — | — | — | 1.574ms (A4g-rev) | 0.239ms (A5g-rev) | — | — | — | 6.58x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.398ms | — | — | — | — | 1.945ms (A4g-rev) | 0.676ms (A5g-rev) | — | — | — | 2.88x |
| rollout | cpu/fp32 | N=16(dof=2304) | 8.099ms | — | 20.957ms (A1-opt) | 24.389ms | — | 0.100s (A4) | — (—) | 4.78x | 4.78x | — | — |
| rollout | cpu/fp32 | N=32(dof=9216) | 8.830ms | — | 22.611ms (A1-opt) | 26.830ms | — | 0.108s (A4) | — (—) | 4.77x | 4.77x | — | — |
| rollout | cpu/fp32 | N=64(dof=36864) | 1.621s | — | 4.479s (A1-opt) | 5.880s | — | 8.309s (A4) | — (—) | 1.86x | 1.86x | — | — |
| rollout | cpu/fp32 | N=128(dof=147456) | 2.199s | — | 6.792s (A1-opt) | 6.730s | — | 5.632s (A4) | — (—) | 0.83x | 0.83x | — | — |
| rollout | cpu/fp64 | N=16(dof=2304) | 7.896ms | 28.139ms | 20.055ms (A1-opt) | 23.616ms | — | 0.101s (A4) | — (—) | 5.05x | 5.05x | — | — |
| rollout | cpu/fp64 | N=32(dof=9216) | 9.114ms | 35.297ms | 23.746ms (A1-opt) | 27.346ms | — | 0.109s (A4) | — (—) | 4.58x | 4.58x | — | — |
| rollout | cpu/fp64 | N=64(dof=36864) | 1.610s | 6.595s | 4.303s (A1-opt) | 4.928s | — | 4.154s (A4) | — (—) | 0.97x | 0.97x | — | — |
| rollout | cpu/fp64 | N=128(dof=147456) | 2.757s | 8.842s | 5.755s (A1-opt) | 8.008s | — | 7.533s (A4) | — (—) | 1.31x | 1.31x | — | — |
| rollout | cuda/fp32 | N=16(dof=2304) | 12.714ms | — | 33.552ms (A1-opt) | 38.286ms | — | 0.126s (A4) | 5.400ms (A5) | 0.16x | 0.16x | — | 23.37x |
| rollout | cuda/fp32 | N=32(dof=9216) | 12.903ms | — | 34.557ms (A1-opt) | 39.240ms | — | 0.128s (A4) | 5.919ms (A5) | 0.17x | 0.17x | — | 21.68x |
| rollout | cuda/fp32 | N=64(dof=36864) | 34.165ms | — | 76.444ms (A1-opt) | 87.053ms | — | 0.199s (A4) | 7.333ms (A5) | 0.10x | 0.10x | — | 27.11x |
| rollout | cuda/fp32 | N=128(dof=147456) | 19.417ms | — | 59.403ms (A1-opt) | 55.929ms | — | 0.193s (A4) | 7.690ms (A5) | 0.13x | 0.13x | — | 25.15x |
| rollout | cuda/fp64 | N=16(dof=2304) | 12.871ms | — | 33.922ms (A1-opt) | 41.025ms | — | 0.123s (A4) | 5.271ms (A5) | 0.16x | 0.16x | — | 23.36x |
| rollout | cuda/fp64 | N=32(dof=9216) | 13.096ms | — | 34.884ms (A1-opt) | 40.413ms | — | 0.127s (A4) | 5.977ms (A5) | 0.17x | 0.17x | — | 21.17x |
| rollout | cuda/fp64 | N=64(dof=36864) | 15.070ms | — | 42.271ms (A1-opt) | 47.953ms | — | 0.184s (A4) | 11.211ms (A5) | 0.27x | 0.27x | — | 16.38x |
| rollout | cuda/fp64 | N=128(dof=147456) | 21.022ms | — | 89.085ms (A1-opt) | 47.085ms | — | 0.166s (A4) | 9.055ms (A5) | 0.10x | 0.10x | — | 18.29x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | B=32 | 0.158ms | 0.625ms | 3.95x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 0.162ms | 0.651ms | 4.02x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.277ms | 0.929ms | 3.36x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.310ms | 1.179ms | 3.80x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 0.579ms | 1.645ms | 2.84x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 0.183s | 0.481s | 2.63x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 0.185s | 0.558s | 3.02x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 0.131ms | 0.566ms | 4.31x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 0.200ms | 0.618ms | 3.10x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 0.216ms | 0.914ms | 4.24x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 0.288ms | 1.106ms | 3.84x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 0.551ms | 2.078ms | 3.77x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 0.180s | 0.537s | 2.98x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 0.171s | 0.488s | 2.85x | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.378ms | 1.663ms | 4.40x | 57.2µs | 0.113ms | 1.97x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.382ms | 2.547ms | 6.66x | 60.0µs | 0.122ms | 2.03x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.391ms | 2.658ms | 6.80x | 59.0µs | 0.120ms | 2.04x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.405ms | 1.663ms | 4.10x | 59.8µs | 0.121ms | 2.03x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.393ms | 2.577ms | 6.56x | 62.1µs | 0.127ms | 2.05x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.415ms | 2.734ms | 6.59x | 83.9µs | 0.159ms | 1.89x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.407ms | 2.879ms | 7.07x | 0.130ms | 0.381ms | 2.94x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.374ms | 1.532ms | 4.09x | 64.8µs | 0.137ms | 2.12x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.381ms | 2.524ms | 6.62x | 69.0µs | 0.141ms | 2.04x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.392ms | 1.631ms | 4.16x | 72.0µs | 0.148ms | 2.06x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.383ms | 2.493ms | 6.50x | 74.3µs | 0.152ms | 2.04x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.389ms | 2.483ms | 6.39x | 81.2µs | 0.165ms | 2.03x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.387ms | 1.574ms | 4.06x | 0.128ms | 0.239ms | 1.87x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.398ms | 1.945ms | 4.88x | 0.128ms | 0.676ms | 5.27x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| field_jvp | fp32 | N=16(cuts=70) | 0.422ms | 1.012ms | 0.42x | 2.538ms | 0.212ms | 11.98x | 1.99x | no |
| field_jvp | fp32 | N=32(cuts=138) | 0.441ms | 1.026ms | 0.43x | 2.462ms | 0.293ms | 8.41x | 1.51x | no |
| field_jvp | fp32 | N=64(cuts=276) | 5.999ms | 1.093ms | 5.49x | 13.001ms | 0.263ms | 49.46x | 22.82x | no |
| field_jvp | fp32 | N=128(cuts=548) | 8.989ms | 1.293ms | 6.95x | 29.026ms | 0.298ms | 97.27x | 30.12x | no |
| field_jvp | fp64 | N=16(cuts=70) | 0.399ms | 1.015ms | 0.39x | 2.525ms | 0.206ms | 12.25x | 1.94x | no |
| field_jvp | fp64 | N=32(cuts=138) | 0.428ms | 1.034ms | 0.41x | 2.548ms | 0.269ms | 9.48x | 1.59x | no |
| field_jvp | fp64 | N=64(cuts=276) | 5.996ms | 1.121ms | 5.35x | 13.628ms | 0.274ms | 49.79x | 21.91x | no |
| field_jvp | fp64 | N=128(cuts=548) | 17.903ms | 1.351ms | 13.25x | 24.787ms | 0.311ms | 79.62x | 57.50x | no |
| local_jvp | fp32 | B=32 | 0.258ms | 93.5µs | 2.76x | 1.483ms | 0.104ms | 14.20x | 2.47x | no |
| local_jvp | fp32 | B=256 | 0.503ms | 0.128ms | 3.94x | 1.619ms | 0.112ms | 14.44x | 4.48x | no |
| local_jvp | fp32 | B=1024 | 0.420ms | 0.101ms | 4.18x | 1.723ms | 0.111ms | 15.49x | 3.78x | no |
| local_jvp | fp32 | B=4096 | 0.544ms | 95.4µs | 5.70x | 1.992ms | 0.116ms | 17.14x | 4.68x | no |
| local_jvp | fp32 | B=16384 | 1.045ms | 99.9µs | 10.46x | 3.201ms | 0.133ms | 24.04x | 7.84x | no |
| local_jvp | fp32 | B=65536 | 0.361s | 95.9µs | 3764.27x | 0.474s | 0.145ms | 3280.48x | 2498.54x | no |
| local_jvp | fp32 | B=262144 | 0.410s | 97.5µs | 4208.37x | 0.417s | 0.146ms | 2858.37x | 2816.88x | no |
| local_jvp | fp64 | B=32 | 0.221ms | 94.3µs | 2.34x | 1.441ms | 0.115ms | 12.48x | 1.91x | no |
| local_jvp | fp64 | B=256 | 0.350ms | 93.2µs | 3.76x | 1.578ms | 0.128ms | 12.29x | 2.73x | no |
| local_jvp | fp64 | B=1024 | 0.384ms | 0.122ms | 3.15x | 1.683ms | 0.130ms | 12.90x | 2.94x | no |
| local_jvp | fp64 | B=4096 | 0.550ms | 99.7µs | 5.52x | 1.963ms | 0.142ms | 13.84x | 3.88x | no |
| local_jvp | fp64 | B=16384 | 1.406ms | 96.9µs | 14.51x | 3.232ms | 0.146ms | 22.12x | 9.62x | no |
| local_jvp | fp64 | B=65536 | 0.352s | 0.101ms | 3491.07x | 0.413s | 0.142ms | 2897.03x | 2471.09x | no |
| local_jvp | fp64 | B=262144 | 0.347s | 0.147ms | 2369.70x | 0.410s | 0.200ms | 2045.50x | 1733.66x | no |
| local_jvp_scalar | fp32 | B=32 | — | — | — | 0.625ms | 0.113ms | 5.54x | — | no |
| local_jvp_scalar | fp32 | B=256 | — | — | — | 0.651ms | 0.122ms | 5.36x | — | no |
| local_jvp_scalar | fp32 | B=1024 | — | — | — | 0.929ms | 0.120ms | 7.73x | — | no |
| local_jvp_scalar | fp32 | B=4096 | — | — | — | 1.179ms | 0.121ms | 9.71x | — | no |
| local_jvp_scalar | fp32 | B=16384 | — | — | — | 1.645ms | 0.127ms | 12.92x | — | no |
| local_jvp_scalar | fp32 | B=65536 | — | — | — | 0.481s | 0.159ms | 3027.22x | — | no |
| local_jvp_scalar | fp32 | B=262144 | — | — | — | 0.558s | 0.381ms | 1465.47x | — | no |
| local_jvp_scalar | fp64 | B=32 | — | — | — | 0.566ms | 0.137ms | 4.12x | — | no |
| local_jvp_scalar | fp64 | B=256 | — | — | — | 0.618ms | 0.141ms | 4.38x | — | no |
| local_jvp_scalar | fp64 | B=1024 | — | — | — | 0.914ms | 0.148ms | 6.17x | — | no |
| local_jvp_scalar | fp64 | B=4096 | — | — | — | 1.106ms | 0.152ms | 7.28x | — | no |
| local_jvp_scalar | fp64 | B=16384 | — | — | — | 2.078ms | 0.165ms | 12.58x | — | no |
| local_jvp_scalar | fp64 | B=65536 | — | — | — | 0.537s | 0.239ms | 2246.13x | — | no |
| local_jvp_scalar | fp64 | B=262144 | — | — | — | 0.488s | 0.676ms | 720.88x | — | no |
| rollout | fp32 | N=16(dof=2304) | 20.957ms | 33.552ms | 0.62x | 0.100s | 5.400ms | 18.55x | 3.88x | no |
| rollout | fp32 | N=32(dof=9216) | 22.611ms | 34.557ms | 0.65x | 0.108s | 5.919ms | 18.23x | 3.82x | no |
| rollout | fp32 | N=64(dof=36864) | 4.479s | 76.444ms | 58.59x | 8.309s | 7.333ms | 1133.01x | 610.76x | no |
| rollout | fp32 | N=128(dof=147456) | 6.792s | 59.403ms | 114.34x | 5.632s | 7.690ms | 732.33x | 883.16x | no |
| rollout | fp64 | N=16(dof=2304) | 20.055ms | 33.922ms | 0.59x | 0.101s | 5.271ms | 19.23x | 3.80x | no |
| rollout | fp64 | N=32(dof=9216) | 23.746ms | 34.884ms | 0.68x | 0.109s | 5.977ms | 18.21x | 3.97x | no |
| rollout | fp64 | N=64(dof=36864) | 4.303s | 42.271ms | 101.81x | 4.154s | 11.211ms | 370.51x | 383.85x | no |
| rollout | fp64 | N=128(dof=147456) | 5.755s | 89.085ms | 64.60x | 7.533s | 9.055ms | 831.89x | 635.50x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：11 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 84.0µs | 0.1s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 92.4µs | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 88.1µs | 1.3s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.312ms | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.130ms | 0.3s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 0.109ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.132ms | 1.7s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 0.406ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.202ms | 0.4s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 0.103ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 0.509ms | 2.3s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 0.673ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 80.6µs | 2.7s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.101ms | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.142ms | 1.3s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.540ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.131ms | 0.4s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 0.112ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.178ms | 1.6s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 0.621ms | 0.0s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.198ms | 0.5s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 0.114ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 2.208ms | 2.5s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 1.076ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 78.3µs | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 55.4µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.117ms | 2.1s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.146ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.865ms | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.112ms | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.539ms | 2.9s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.380ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 78.8µs | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 61.1µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.117ms | 2.4s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.255ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.614ms | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.124ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.733ms | 4.6s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.678ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 1 条）：
  - cuda [local_jvp/fp64/B=1024/A1-opt-c] torch.compile(static): InductorError: TimeoutError: wall limit 600s exceeded
- `field_jvp cpu/fp32 N=16(cuts=70) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=16(cuts=70) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=16(cuts=70) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=16(cuts=70) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=16(cuts=70) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=16(cuts=70) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cpu/fp32 N=16(dof=2304) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cpu/fp32 N=16(dof=2304) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=16(dof=2304) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=16(dof=2304) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=16(dof=2304) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=16(dof=2304) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=32(cuts=138) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=32(cuts=138) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=32(cuts=138) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=32(cuts=138) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=32(cuts=138) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=32(cuts=138) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cpu/fp32 N=32(dof=9216) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cpu/fp32 N=32(dof=9216) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=32(dof=9216) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=32(dof=9216) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=32(dof=9216) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=32(dof=9216) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=64(cuts=276) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=64(cuts=276) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=64(cuts=276) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=64(cuts=276) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=64(cuts=276) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=64(cuts=276) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cpu/fp32 N=64(dof=36864) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cpu/fp32 N=64(dof=36864) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=64(dof=36864) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=64(dof=36864) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=64(dof=36864) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=64(dof=36864) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=128(cuts=548) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cpu/fp32 N=128(cuts=548) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=128(cuts=548) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=128(cuts=548) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- （其余 8 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c13.py --out results/C13 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C13
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 502
  rows_ok: 434
  rows_negative: 48
  compile_failures: 1
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 1.040e-07
```
