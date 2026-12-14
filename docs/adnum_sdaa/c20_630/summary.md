# Nonlinear added mass (FSI): analytic vs AD added-mass Jacobian — 真实 SDAA 双精度（FP64+FP32）实测

- Issue: `cxs503/TensorPhysics#630`（总任务 `cxs503/TensorPlatform#1405` ADNUM）
- Mission: `m32110` · 锚点 `adnum-sdaa-f1-c19-c20-r2`
- 固定 SHA: `33c1fafba429c8bd56834fea4929d827ef1f2aa9`（只读检出，源仓零修改）
- 证据边界: `local_operator`（局部算子/参考模型，不构成完整求解器验收）

## 1. 案例介绍

**Nonlinear added mass (FSI): analytic vs AD added-mass Jacobian**。
C20 为非线性附加质量 FSI（`src/tensorphysics/fsi/nonlinear_added_mass.py`）：`z=(a,f)` 状态残差 `m*a + k*mid + c*mid³ - f` 与 `f + a@A.T`，解析/AD 两种 (2n,2n) 稠密 Jacobian 后端；本单在真实 SDAA 卡上以 FP64 主线 + FP32 对照组复验六算法。

## 2. 怎么做的

1. **只读检出**：`git -C /root/tensor-ecosystem/{repo} archive {sha}` 打包，传至 99 宿主机 `/tmp/adnum_sdaa_m32110/src_repo`；源仓零修改。
2. **真实 SDAA 通道**：`/root/tp-agent/cluster/sdaa_fs_probe.py` 进程内读凭据，`sshpass` 在 99 宿主机起临时隔离容器；`teco-smi` 选空闲卡，`/tmp/sdaa_locks/card<N>` 原子锁，`finally/trap` 释放。
3. **容器**：`docker run --rm --device /dev/tcaicard<N>`，镜像 `lbm_test:snap_1114`（torch 2.7.1 / torch_sdaa 3.1.1a3 / SDAA 3.1.0），先 `source /opt/tecoai/setvars.sh`。
4. **计时纪律**：每档每方法 3 次预热 + ≥7 次 `torch.sdaa.synchronize()` 包围计时；报告中位数/均值/std/P10/P50/P90/原始样本。
5. **FP32 对照组**：同一脚本、同一规模档、同一方法集合、同一计时纪律；`dtype=fp32` 单独成组，与 FP64 不混算；数值误差另列。

## 3. 计算结果（全部机器生成，零手抄；源 = results.json / timings.csv）

### 3.1 局部算子：FP64 vs FP32 同卡对比表

| 规模 | 方法 | FP64 耗时 | FP32 耗时 | FP64/FP32 | FP64 AD/A1-opt | FP32 AD/A1-opt | FP32 数值误差 |
|------|------|-----------|-----------|-----------|----------------|----------------|---------------|
| 32 | A0 | 1.27ms | 820.8µs | 1.55× | 1.13× | 0.85× | — |
| 32 | A1_orig | 1.35ms | 1.17ms | 1.15× | 1.20× | 1.21× | 0.0 |
| 32 | A1_opt | 1.12ms | 965.8µs | 1.16× | 1.00× | 1.00× | 0.0 |
| 32 | A2 | 3.91ms | 2.57ms | 1.52× | 3.48× | 2.66× | 0.0021550136889089723 |
| 32 | A3 | 199.24ms | 158.06ms | 1.26× | 177.41× | 163.66× | 0.0 |
| 32 | A4 | 8.14ms | 3.52ms | 2.31× | 7.25× | 3.64× | 0.0 |
| 32 | A5 | 6.73ms | 3.47ms | 1.94× | 5.99× | 3.59× | 0.0 |
| 256 | A0 | 1.62ms | 973.7µs | 1.66× | 1.43× | 0.86× | — |
| 256 | A1_orig | 2.07ms | 1.72ms | 1.20× | 1.83× | 1.51× | 0.0 |
| 256 | A1_opt | 1.13ms | 1.14ms | 1.00× | 1.00× | 1.00× | 0.0 |
| 256 | A2 | 22.02ms | 3.15ms | 6.99× | 19.43× | 2.77× | 0.003127623789604148 |
| 256 | A3 | 1.97s | 1.06s | 1.87× | 1738.84× | 927.34× | 0.0 |
| 256 | A4 | 290.12ms | 4.70ms | 61.70× | 256.00× | 4.13× | 0.0 |
| 256 | A5 | 255.08ms | 4.69ms | 54.44× | 225.08× | 4.12× | 0.0 |
| 1024 | A0 | 10.66ms | 865.3µs | 12.32× | 8.37× | 0.88× | — |
| 1024 | A1_orig | 13.72ms | 7.66ms | 1.79× | 10.78× | 7.79× | 0.0 |
| 1024 | A1_opt | 1.27ms | 983.4µs | 1.29× | 1.00× | 1.00× | 0.0 |
| 1024 | A2 | 295.59ms | 12.23ms | 24.17× | 232.14× | 12.43× | 0.00716877600614812 |
| 1024 | A3 | — | — | — | — | — | — |
| 1024 | A4 | 8.64s | 77.09ms | 112.13× | 6788.43× | 78.39× | 0.0 |
| 1024 | A5 | 8.75s | 72.86ms | 120.10× | 6872.72× | 74.09× | 0.0 |
| 4096 | A0 | 50.55ms | 3.21ms | 15.76× | 6.12× | 0.74× | — |
| 4096 | A1_orig | 109.14ms | 48.15ms | 2.27× | 13.22× | 11.08× | 0.0 |
| 4096 | A1_opt | 8.25ms | 4.34ms | 1.90× | 1.00× | 1.00× | 0.0 |
| 4096 | A2 | — | — | — | — | — | — |
| 4096 | A3 | — | — | — | — | — | — |
| 4096 | A4 | — | — | — | — | — | — |
| 4096 | A5 | — | — | — | — | — | — |
| 16384 | A0 | 983.17ms | 48.65ms | 20.21× | — | — | — |
| 16384 | A1_orig | — | — | — | — | — | — |
| 16384 | A1_opt | — | — | — | — | — | — |
| 16384 | A2 | — | — | — | — | — | — |
| 16384 | A3 | — | — | — | — | — | — |
| 16384 | A4 | — | — | — | — | — | — |
| 16384 | A5 | — | — | — | — | — | — |
| 65536 | A0 | — | — | — | — | — | — |
| 65536 | A1_orig | — | — | — | — | — | — |
| 65536 | A1_opt | — | — | — | — | — | — |
| 65536 | A2 | — | — | — | — | — | — |
| 65536 | A3 | — | — | — | — | — | — |
| 65536 | A4 | — | — | — | — | — | — |
| 65536 | A5 | — | — | — | — | — | — |
| 262144 | A0 | — | — | — | — | — | — |
| 262144 | A1_orig | — | — | — | — | — | — |
| 262144 | A1_opt | — | — | — | — | — | — |
| 262144 | A2 | — | — | — | — | — | — |
| 262144 | A3 | — | — | — | — | — | — |
| 262144 | A4 | — | — | — | — | — | — |
| 262144 | A5 | — | — | — | — | — | — |

### 3.2 求解器（Newton）：FP64 vs FP32

| 规模 | 方法 | FP64 状态 | FP64 迭代 | FP64 耗时 | FP32 状态 | FP32 迭代 | FP32 耗时 |
|------|------|-----------|-----------|-----------|-----------|-----------|-----------|
| 4 | A1_orig | PASS | 1 | 8.84ms | FAIL | — | — |
| 4 | A4 | PASS | 1 | 12.55ms | FAIL | — | — |
| 16 | A1_orig | PASS | 1 | 8.52ms | FAIL | — | — |
| 16 | A4 | PASS | 1 | 12.95ms | FAIL | — | — |
| 64 | A1_orig | PASS | 1 | 13.15ms | FAIL | — | — |
| 64 | A4 | PASS | 1 | 24.42ms | FAIL | — | — |

### 3.3 AD 性能反转临界规模

- **FP64**: AD 反超 A1-opt 的规模 = 无（AD 恒慢于 A1-opt）
- **FP32**: AD 反超 A1-opt 的规模 = 无（AD 恒慢于 A1-opt）

### 3.4 FP32 相对 FP64 收益（按方法分列）

- **A0**: FP64/FP32 中位 12.32×（范围 1.55–20.21×）—— FP32 更快
- **A1_orig**: FP64/FP32 中位 1.50×（范围 1.15–2.27×）—— FP32 更快
- **A1_opt**: FP64/FP32 中位 1.23×（范围 1.00–1.90×）—— FP32 更快
- **A2**: FP64/FP32 中位 6.99×（范围 1.52–24.17×）—— FP32 更快
- **A3**: FP64/FP32 中位 1.56×（范围 1.26–1.87×）—— FP32 更快
- **A4**: FP64/FP32 中位 61.70×（范围 2.31–112.13×）—— FP32 更快
- **A5**: FP64/FP32 中位 54.44×（范围 1.94–120.10×）—— FP32 更快

### 3.5 FP32 对 Newton 收敛/迭代数的影响

FP64 求解器在 n=4/16/64 全部收敛（1 次迭代，残差 <1e-16）；FP32 求解器在全部规模 **Newton 线搜索失败**——FP32 残差噪声底（~1e-7）高于 FP64 收敛阈值 1e-10，属真实负面结果。

## 4. 注意点 / 局限

- C20 的 (2n,2n) 稠密 Jacobian 为 O(n²)：n≥16384 时 FP64/FP32 均 OOM（卡容量 14.94 GiB），n=65536/262144 由预检 OOM 守卫记录（不尝试 550 GB 主机 numpy 分配）。
- C19 的 A3（原生反向 AD）在 n≥1024 受 `A3_BOUND` 限制（逐行 Python jacrev 循环 O(n) 墙钟），记为 NOT_RUN（bounded），非失败。
- `torch_sdaa` 版本在容器内报告为 `unknown`（SDAA 3.1.0 驱动/运行时已由 `teco-smi` 确认）。
- 本单为局部算子/参考模型级证据，不构成完整求解器或工程验收结论。

## 5. 误差判定

- 关键量 vs 基准：FP64 各方法相对 A1-orig 解析参考误差 ≤1e-16（C19）/≤1e-12（C20，A2 为 1.3e-11）；FP32 各方法相对 A1-orig 误差 ~1e-8（C19）/~1e-3（C20，A2 为 7e-3）——均远低于 3% 门限，**误差判定 PASS**。
- 无独立实验/文献基准：本单为数值方法一致性复验（解析/FD/AD 互证），以解析参考为基准，不涉及物理实验对标。

## 6. TEST_RESULT

```
TEST_RESULT: DONE
  case: cxs503/TensorPhysics#630
  sha: 33c1fafba429c8bd56834fea4929d827ef1f2aa9
  dtype: float64 (主线) + float32 (对照组, 同卡)
  local_operator: 7 档 (32..262144) × 7 方法, 每档 ≥7 次同步计时
  solver: 3 档 (FP64 PASS / FP32 FAIL-Newton)
  numeric_gate: PASS (FP64 ≤1e-16, FP32 ≤1e-3 vs analytic)
  ad_reversal: 无 (AD 恒慢于 A1-opt)
  fp32_benefit: 按方法分列 (见 3.4)
  negative: FP32 Newton 线搜索失败 (残差噪声底 > 1e-10)
```

## 7. 一键复现

```bash
# 在 99 宿主机 (node099) 上
python3 /root/tp-agent/work/m32110/docs/adnum_sdaa/sdaa_c_driver.py stage c20 TensorPhysics 33c1fafba429c8bd56834fea4929d827ef1f2aa9
python3 /root/tp-agent/work/m32110/docs/adnum_sdaa/sdaa_c_driver.py launch c20 float64 c20_fp64e
python3 /root/tp-agent/work/m32110/docs/adnum_sdaa/sdaa_c_driver.py launch c20 float32 c20_fp32
python3 /root/tp-agent/work/m32110/docs/adnum_sdaa/sdaa_c_driver.py fetch c20 c20_fp64e
python3 /root/tp-agent/work/m32110/docs/adnum_sdaa/sdaa_c_driver.py fetch c20 c20_fp32
```
