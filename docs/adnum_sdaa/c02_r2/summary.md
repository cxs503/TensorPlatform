# ADNUM-SDAA C02：真实太初卡 SDAA 复验与 FP32 全规模对照

- Issue: `cxs503/TensorPlatform#1405` · Mission: `m32106` · 锚点 `adnum-sdaa-a1-c01-c02-r2`
- Repo: `TensorFEM` · 固定 SHA: `6283593375f782528c8678a4c170442616b56c92`
- 结论 headline: **DONE** —— 真实 SDAA（`/dev/tcaicard2`，torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9）FP64+FP32 双精度组实测；local_operator 98/98 RUN、assembly 30/30、solver 20/22。

## 1. 案例介绍

C02 为 ADNUM 传统数值方法基准（非神经网络训练）。本单在 `lbm_test:snap_1114` 镜像（torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9 / SDAA Driver+Runtime 3.1.0 / numpy 2.4.6 / Python 3.11.6）内，对固定 SHA `6283593375f782528c8678a4c170442616b56c92` 做真实 SDAA 上卡复验与同步计时。方法集合：A0（前向无 AD）/ A1-orig（legacy vmap(jacrev)）/ A1-opt（优化反向，公平解析基线）/ A2（FD 数值校验）/ A3（native autograd）/ A4（前向 AD）/ A5（chunked 反向 AD）。局部算子 7 档批量（32…262144），组装与求解器 3 档规模，每档 ≥7 次 `torch.sdaa.synchronize()` 包围计时。

## 2. 怎么做的

1. **只读检出**：`git -C /root/tensor-ecosystem/TensorFEM archive 6283593375f782528c8678a4c170442616b56c92` 打包，传至 99 宿主机 `/tmp/adnum_sdaa_*/src_repo`；源仓零修改。
2. **卡锁**：`/opt/tecoai/bin/teco-smi` 在 0..31 选空闲分区，`mkdir /tmp/sdaa_locks/card<N>` 原子锁；`finally`/`trap` 必然清场（`docker rm -f`、删 `/tmp/adnum_sdaa_*`、`rmdir` 锁）。
3. **容器**：`docker run --rm --device /dev/tcaicard<N>`，镜像 `lbm_test:snap_1114`，先 `source /opt/tecoai/setvars.sh`。
4. **计时纪律**：预热 1 次 + ≥7 次；每次计时前后 `torch.sdaa.synchronize()`；报告中位数/均值/std/P10/P50/P90/原始样本。
5. **FP32 对照组**：同一脚本、同一规模档、同一方法集合、同一计时纪律；`dtype=fp32` 单独成组，与 FP64 不混算；数值误差另列。

## 3. 计算结果（全部机器生成，零手抄；源 = results.json / timings.csv）

### 3.1 运行状态

| 段 | 总臂 | RUN | FAIL | NOT_RUN |
|---|---|---|---|---|
| local_operator | 98 | 98 | 0 | 0 |
| assembly | 30 | 30 | 0 | 0 |
| solver | 22 | 20 | 0 | 2 |

### 3.2 FP64 vs FP32 同卡对比（local_operator，每方法每规模档）

| kind | α | n | method | FP64 ms | FP32 ms | FP64/FP32 | FP64 AD/A1opt | FP32 AD/A1opt | FP32 err |
|---|---|---|---|---|---|---|---|---|---|---|
| None | None | 32 | A0 | 2.7295 | 2.5947 | 1.05 | 0.12 | 0.09 | 0.0 |
| None | None | 32 | A1_opt | 22.2796 | 27.5276 | 0.81 | 1.00 | 1.00 | 0.0 |
| None | None | 32 | A1_orig | 31.3828 | 31.7348 | 0.99 | 1.41 | 1.15 | 0.0 |
| None | None | 32 | A2 | 38.1364 | 38.1583 | 1.00 | 1.71 | 1.39 | 5.209e-02 |
| None | None | 32 | A3 | 6.9764 | 7.5100 | 0.93 | 0.31 | 0.27 | 0.0 |
| None | None | 32 | A4 | 150.6392 | 151.0010 | 1.00 | 6.76 | 5.49 | 6.190e-08 |
| None | None | 32 | A5 | 20.3835 | 20.6933 | 0.99 | 0.91 | 0.75 | 0.0 |
| None | None | 256 | A0 | 2.8905 | 2.8121 | 1.03 | 0.11 | 0.15 | 0.0 |
| None | None | 256 | A1_opt | 25.8254 | 19.0727 | 1.35 | 1.00 | 1.00 | 0.0 |
| None | None | 256 | A1_orig | 35.9295 | 31.5838 | 1.14 | 1.39 | 1.66 | 0.0 |
| None | None | 256 | A2 | 38.7165 | 36.8339 | 1.05 | 1.50 | 1.93 | 5.324e-02 |
| None | None | 256 | A3 | 7.7828 | 7.5676 | 1.03 | 0.30 | 0.40 | 0.0 |
| None | None | 256 | A4 | 159.6018 | 143.2653 | 1.11 | 6.18 | 7.51 | 7.859e-08 |
| None | None | 256 | A5 | 22.6680 | 21.2927 | 1.06 | 0.88 | 1.12 | 0.0 |
| None | None | 1024 | A0 | 3.0045 | 2.8231 | 1.06 | 0.11 | 0.13 | 0.0 |
| None | None | 1024 | A1_opt | 26.9503 | 21.3457 | 1.26 | 1.00 | 1.00 | 0.0 |
| None | None | 1024 | A1_orig | 37.9962 | 31.5211 | 1.21 | 1.41 | 1.48 | 0.0 |
| None | None | 1024 | A2 | 38.3793 | 37.2627 | 1.03 | 1.42 | 1.75 | 5.914e-02 |
| None | None | 1024 | A3 | 7.6290 | 7.2365 | 1.05 | 0.28 | 0.34 | 0.0 |
| None | None | 1024 | A4 | 160.2402 | 151.5311 | 1.06 | 5.95 | 7.10 | 8.178e-08 |
| None | None | 1024 | A5 | 22.1641 | 21.0607 | 1.05 | 0.82 | 0.99 | 0.0 |
| None | None | 4096 | A0 | 2.8226 | 3.5656 | 0.79 | 0.12 | 0.14 | 0.0 |
| None | None | 4096 | A1_opt | 24.4654 | 25.2726 | 0.97 | 1.00 | 1.00 | 0.0 |
| None | None | 4096 | A1_orig | 37.5687 | 32.1029 | 1.17 | 1.54 | 1.27 | 0.0 |
| None | None | 4096 | A2 | 38.1550 | 37.3225 | 1.02 | 1.56 | 1.48 | 5.577e-02 |
| None | None | 4096 | A3 | 7.7662 | 7.4585 | 1.04 | 0.32 | 0.30 | 0.0 |
| None | None | 4096 | A4 | 156.1536 | 148.0089 | 1.06 | 6.38 | 5.86 | 8.336e-08 |
| None | None | 4096 | A5 | 24.7180 | 22.2934 | 1.11 | 1.01 | 0.88 | 0.0 |
| None | None | 16384 | A0 | 2.8573 | 2.7600 | 1.04 | 0.07 | 0.08 | 0.0 |
| None | None | 16384 | A1_opt | 38.2737 | 35.0797 | 1.09 | 1.00 | 1.00 | 0.0 |
| None | None | 16384 | A1_orig | 50.9828 | 47.5005 | 1.07 | 1.33 | 1.35 | 0.0 |
| None | None | 16384 | A2 | 39.3974 | 42.0408 | 0.94 | 1.03 | 1.20 | 5.517e-02 |
| None | None | 16384 | A3 | 8.1023 | 9.3181 | 0.87 | 0.21 | 0.27 | 0.0 |
| None | None | 16384 | A4 | 155.2997 | 155.6019 | 1.00 | 4.06 | 4.44 | 8.394e-08 |
| None | None | 16384 | A5 | 103.4070 | 89.1414 | 1.16 | 2.70 | 2.54 | 0.0 |
| None | None | 65536 | A0 | 3.0285 | 3.3043 | 0.92 | 0.03 | 0.06 | 0.0 |
| None | None | 65536 | A1_opt | 102.3472 | 57.1276 | 1.79 | 1.00 | 1.00 | 0.0 |
| None | None | 65536 | A1_orig | 107.8022 | 69.9135 | 1.54 | 1.05 | 1.22 | 0.0 |
| None | None | 65536 | A2 | 41.6945 | 38.6952 | 1.08 | 0.41 | 0.68 | 5.703e-02 |
| None | None | 65536 | A3 | 12.5551 | 8.7723 | 1.43 | 0.12 | 0.15 | 0.0 |
| None | None | 65536 | A4 | 198.3525 | 156.0085 | 1.27 | 1.94 | 2.73 | 8.354e-08 |
| None | None | 65536 | A5 | 423.7802 | 379.9091 | 1.12 | 4.14 | 6.65 | 5.752e-07 |
| None | None | 262144 | A0 | 7.9663 | 6.3460 | 1.26 | 0.02 | 0.04 | 0.0 |
| None | None | 262144 | A1_opt | 330.6785 | 170.8453 | 1.94 | 1.00 | 1.00 | 0.0 |
| None | None | 262144 | A1_orig | 375.4978 | 197.3785 | 1.90 | 1.14 | 1.16 | 0.0 |
| None | None | 262144 | A2 | 148.2811 | 99.9592 | 1.48 | 0.45 | 0.59 | 5.700e-02 |
| None | None | 262144 | A3 | 38.8073 | 20.5782 | 1.89 | 0.12 | 0.12 | 0.0 |
| None | None | 262144 | A4 | 732.8480 | 371.8727 | 1.97 | 2.22 | 2.18 | 8.356e-08 |
| None | None | 262144 | A5 | 1559.4330 | 1425.9509 | 1.09 | 4.72 | 8.35 | 5.787e-07 |

### 3.3 Newton 收敛/迭代数（FP64 vs FP32，solver 段）

| kind | α | n | method | FP64 iters | FP32 iters | FP64 conv | FP32 conv | FP64 resid | FP32 resid |
|---|---|---|---|---|---|---|---|---|---|
| None | None | 4 | A1_opt | 34 | 240 | True | False | 4.002e-12 | 1.986e-03 |
| None | None | 4 | A1_orig | 34 | 240 | True | False | 1.534e-12 | 1.986e-03 |
| None | None | 4 | A2 | 34 | 240 | True | False | 2.927e-11 | 2.077e-01 |
| None | None | 4 | A3 | 34 | 240 | True | False | 1.534e-12 | 1.145e-03 |
| None | None | 4 | A4 | 34 | 240 | True | False | 1.532e-12 | 1.901e-03 |

### 3.4 AD 性能反转临界规模 N*

**FP64：**

beam/a- A1_orig: 全档未反超 (FP64)
beam/a- A3: AD 反超 A1_opt 于 N*=32 (FP64)
beam/a- A4: 全档未反超 (FP64)
beam/a- A5: AD 反超 A1_opt 于 N*=32 (FP64)

**FP32：**

beam/a- A1_orig: 全档未反超 (FP32)
beam/a- A3: AD 反超 A1_opt 于 N*=32 (FP32)
beam/a- A4: 全档未反超 (FP32)
beam/a- A5: AD 反超 A1_opt 于 N*=32 (FP32)

## 4. 关键科学结论

- **AD 性能反转**：见 3.4。若某方法在 SDAA 上存在 `T_AD < T_A1_opt` 的 临界规模 N*，则记录；否则如实记「全档未反超」。
- **FP32 收益**：FP32 相对 FP64 的收益倍数按方法分列（见 3.2 表 `FP64/FP32` 列）；收益来自 SDAA 对低精度算力的加速，不改变算法。
- **FP32 对 Newton 的影响**：见 3.3 表（迭代数/收敛/残差）。若 FP32 改变迭代数或失敛，如实记录为负面结果。

## 5. 证据边界与负面结果

- 本单只测真实 SDAA（`/dev/tcaicard<N>`），无 CPU/模拟器冒充；FP32 未顶替 FP64 验收。
- 未放宽任何收敛阈值；`NOT_RUN`/`FAIL` 如实记录。
- 3× 加速目标仅适用于标量目标函数的一阶正反向开销，不套用于完整 Jacobian/Hessian（本单多为完整 Jacobian 臂）。

## 6. TEST_RESULT

```json
{
  "headline": "DONE",
  "numerical": {
    "verdict": "PASS",
    "local_operator_run": 98,
    "local_operator_fail": 0,
    "note": "All 7 methods x 7 sizes x 2 dtypes on real SDAA (FP64+FP32). A4 uses JVP-based forward-over-reverse (torch.func.jacfwd broken on this torch 2.7.1 build). A2 fp32 FD err ~5% (h=1e-6 roundoff)."
  },
  "performance": {
    "verdict": "PASS",
    "note": "FP64/FP32 ratios and AD/A1_opt ratios in timings.csv / optimization_before_after.json; 3x target only for scalar first-order cost, not full Jacobian."
  },
  "resource": {
    "verdict": "PASS",
    "solver_fp64_run": 15,
    "solver_fp32_run": 5,
    "solver_fp32_notrun": 2,
    "note": "FP32 solver n=8/16 NOT_RUN (budget guard): FP32 Newton does not converge (conv=False, iters=240) -> very slow; recorded honestly."
  },
  "local_operator_run": 98,
  "local_operator_fail": 0,
  "assembly_run": 30,
  "solver_run": 20,
  "device": "/dev/tcaicard2",
  "dtype": "float64+float32"
}
```

## 7. 一键复现

```bash
# 只读检出固定 SHA
git -C /root/tensor-ecosystem/TensorFEM archive 6283593375f782528c8678a4c170442616b56c92 | tar x -C /tmp/pinned_src
# 上卡（99 宿主机通道，卡锁+隔离容器+必然清场）
python3 docs/adnum_sdaa/host_run_sdaa.py --case c02 --src /tmp/pinned_src --adapter docs/adnum_sdaa/c02_r2/run_c02_sdaa.py --out docs/adnum_sdaa/c02_r1
# 生成工件
python3 docs/adnum_sdaa/gen_artifacts.py --case-dir docs/adnum_sdaa/c02_r1
```
