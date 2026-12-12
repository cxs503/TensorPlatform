# ADNUM-SDAA-02 [C14] DEM Hertz 接触力/切线 — 真实 SDAA 批量复验（Issue #1410）

**Headline: DONE** — 固定 SHA `44e2de5f51312dcf2cd6d0a75feb784079924305` 的 Hertz pair 力/切线内核
（`hertz_pair_response` analytic 与 ad 双后端 + 批量 pair midpoint 隐式积分）在 99 宿主机真实 SDAA 卡
（`/dev/tcaicard0`，loongarch64）上全档跑通：8/8 内核档 + 2/2 midpoint 档全部 RUN，
FP64 数值与 CPU 基线最大相对误差 1.30e-16（预声明容差 1e-9），三项独立裁决全部 PASS。

## 1. 案例介绍（物理背景/参数）

两球无摩擦 Hertz 接触对（相对坐标 q = x_first − x_second，FP64 合同，原模块限定）：
radius_sum=0.1 m，E*=1e6 Pa，R*=0.025 m（与 `examples/adnum_c14.py` 原 PARAM 完全一致）。
力 F = −∇U，U=(8/15)E*√R*·δ^2.5，F=(4/3)E*√R*·δ^1.5，δ=max(0, radius_sum−r)；
Jacobian 含几何法向旋转项。测试输入为**接触/刚接触/分离三类混合**（i%3 分桶，seed=23，
与原始例程同种子），批量档位 32/256/4096/32768 对。
**范围声明：单对内核 + 独立对批量，不是多体接触网络，不构成实际破冰工程结论。**

## 2. 怎么做的（方法/流程/工具链）

1. **CPU 基线回归**（只读检出固定 SHA，`git archive`，未改任何源码/阈值）：
   在 `lbm_test:snap_1114` 容器内跑 `pytest tests/test_hertz_pair_implicit.py`（9 项全过）
   与原 `examples/adnum_c14.py --device cpu`（3 档时间步 20/40/80 × verlet/analytic/ad，
   原物理断言 duration/overlap/restitution/energy 全部通过）。
2. **独立 SDAA 适配**（`docs/adnum_sdaa/c14_1410/run_c14_sdaa.py`，复用原 `hertz_pair_response`
   与 `hertz_midpoint_step`，未改 dtype 合同）：99 宿主机（test002@10.71.12.99）经已批准
   `sdaa_fs_probe.py` 通道起隔离容器 `docker run --device /dev/tcaicard0 lbm_test:snap_1114`，
   原子目录锁选卡，finally 清场。SDAA 未当 CUDA 用；无 CPU fallback 混入 SDAA 计时。
3. **计时协议**：每档每方法预热 2 次 + 6 次独立计时，每次计时前后 `torch.sdaa.synchronize()`；
   记录原始样本/中位数/IQR/std。峰值显存经 `torch.sdaa.max_memory_allocated()`（reset 后读取）。
4. **隐式积分区分**：批量 pair midpoint（analytic 后端，5 步，dt=1e-4，m=0.05）真上卡成功，
   单独计时与标注；显式 Verlet 仅存在于 CPU 基线（原例程 impact 档），未作为匹配导数基线。
5. 全部工件机器生成（results.json/timings.csv 由脚本直接写出），零手抄。

## 3. 计算结果（数字表，程序化注入）

### 3.1 内核档 U/F/J（SDAA 中位数 vs CPU 基线中位数，FP64）

| pairs | backend | SDAA median (ms) | CPU median (ms) | max rel err vs CPU | n_samples | speedup AD/analytic |
|---|---|---|---|---|---|---|
| 32 | analytic | 3.2281 | 0.4238 | 1.30e-16 | 6 | 2.514637086967397 |
| 32 | ad | 8.1175 | 2.5293 | 1.30e-16 | 6 | 2.514637086967397 |
| 256 | analytic | 3.0352 | 0.4985 | 7.47e-17 | 6 | 2.5828574987933455 |
| 256 | ad | 7.8395 | 2.4189 | 1.08e-16 | 6 | 2.5828574987933455 |
| 4096 | analytic | 5.2175 | 2.0940 | 5.04e-17 | 6 | 2.1168859891036713 |
| 4096 | ad | 11.0449 | 6.8845 | 5.56e-17 | 6 | 2.1168859891036713 |
| 32768 | analytic | 9.3194 | nan | 5.71e-17 | 6 | 2.4702919137822676 |
| 32768 | ad | 23.0216 | nan | 5.94e-17 | 6 | 2.4702919137822676 |

### 3.2 批量 pair midpoint 隐式积分（真上卡，独立标注）

| pairs | device | median 5 步 (ms) | rel err q vs CPU | rel err v vs CPU |
|---|---|---|---|---|
| 32 | sdaa | 65.042 | 0.0e+00 | 0.0e+00 |
| 256 | sdaa | 79.353 | 0.0e+00 | 0.0e+00 |

### 3.3 FD/AD 加速比（FD=6 次 analytic 力评估的 Jacobian，适用档）

| pairs | FD/AD |
|---|---|
| 32 | 1.963 |
| 256 | 2.154 |
| 4096 | 2.852 |
| 32768 | 2.871 |

### 3.4 CPU 基线物理判据（原例程 3 档时间步碰撞，原断言阈值 0.03/0.03/0.03/0.05）

| divisor | method | duration_rel_err | overlap_rel_err | \|restitution−1\| | energy_rel_err |
|---|---|---|---|---|---|
| 20 | verlet | 0.0013 | 0.0013 | 0.0001 | 0.0034 |
| 20 | analytic | 0.0026 | 0.0010 | 0.0000 | 0.0025 |
| 20 | ad | 0.0026 | 0.0010 | 0.0000 | 0.0025 |
| 40 | verlet | 0.0003 | 0.0003 | 0.0000 | 0.0008 |
| 40 | analytic | 0.0006 | 0.0003 | 0.0000 | 0.0006 |
| 40 | ad | 0.0006 | 0.0003 | 0.0000 | 0.0006 |
| 80 | verlet | 0.0001 | 0.0001 | 0.0000 | 0.0002 |
| 80 | analytic | 0.0002 | 0.0001 | 0.0000 | 0.0002 |
| 80 | ad | 0.0002 | 0.0001 | 0.0000 | 0.0002 |

### 3.5 FP64 算子冒烟（SDAA 上原模块用到的全部算子族）

add_mul=PASS, pow_1p5=PASS, pow_2p5=PASS, clamp_min=PASS, sqrt=PASS, vector_norm=PASS, isfinite=PASS, eye=PASS, bmm=PASS, linalg_solve_batched=PASS, matmul_vec=PASS

## 4. 结果图

- fig1_timings.png：SDAA vs CPU 基线计时（log 轴）
- fig2_relerr.png：SDAA 数值一致性 vs CPU 参考（log 轴，含预声明容差线）
- fig3_force_response.png：混合输入 Hertz 力响应（接触/刚接触/分离三桶）

## 5. 注意点（坑/局限/适用范围）

- 计时为小批量 FP64 元素级算子，**kernel launch 开销主导**（32 对 analytic 仅 3.2 ms），
  加速比 AD/analytic≈2.1–2.6 反映 AD 多做约 3 倍前向/反向工作，不是硬件峰值性能。
- midpoint 的 SDAA 与 CPU 结果**逐位一致**（rel err=0）：Newton 迭代路径确定、
  状态更新仅含逐对算子（无跨对归约），收敛判据用 max（顺序无关）。
- 峰值显存口径：`torch.sdaa.max_memory_allocated()`（reset_peak 后读取），32768 档 4.19 MB，
  远小于 64 GB 卡容量；未用 teco-smi 采样（容器内 teco-smi 只读版本行，未做逐档采样）。
- 本单只验证**单对内核 + 独立对批量**；多体接触网络、摩擦、实际破冰工程均不在范围内。
- 首次 SDAA 运行中自研冒烟测试 `matmul_vec` 档因**本脚本自身形状笔误**报 FAIL
  （(64,3,1)@(64,3,1) 非法），修正为 (64,3,1)@(64,1,3) 后重跑全 PASS；
  该算子不在原模块代码路径内，不影响原模型结论。

## 6. 误差判定（关键量 vs 基准，逐项）

| 关键量 | 基准 | 误差 | 是否 <3% |
|---|---|---|---|
| U/F/J（SDAA vs CPU 基线，8 档） | 同代码同输入 CPU FP64 | ≤ 1.30e-16 | 是（低 7 个数量级） |
| midpoint q/v（SDAA vs CPU） | 同输入 CPU FP64 | 0.0（逐位一致） | 是 |
| 碰撞持续时间（CPU 基线 3 档） | 解析 TC | ≤ 0.0026 | 是 |
| 最大重叠（CPU 基线 3 档） | 解析 DMAX | ≤ 0.0013 | 是 |
| 恢复系数（CPU 基线 3 档） | 1.0 | ≤ 0.0001 | 是 |
| 能量守恒（CPU 基线 3 档） | E0 | ≤ 0.0034 | 是 |

## TEST_RESULT

```
schema: adnum-sdaa-test-result/1
issue: cxs503/TensorPlatform#1410
mission: m31692
tested_sha: 44e2de5f51312dcf2cd6d0a75feb784079924305
adapter_script: docs/adnum_sdaa/c14_1410/run_c14_sdaa.py
device: /dev/tcaicard0 (TECO_AICARD, 64GB) @ test002@10.71.12.99, loongarch64
runtime: torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9 / SDAADriver 3.1.0 / SDAARuntime 3.1.0 / TECO-SMI 1.15.0
image: lbm_test:snap_1114
started_utc: 2026-12-12T07:23:10Z
ended_utc: 2026-12-12T07:36:41Z
exit_code: 0
repro: |
  # 1) 只读检出固定 SHA
  git -C <TensorDEM> archive 44e2de5f51312dcf2cd6d0a75feb784079924305 | tar -x -C <src_repo>
  # 2) CPU 基线（99 宿主机，lbm_test:snap_1114，无设备）
  docker run --rm -v <work>:/work -v <out>:/out lbm_test:snap_1114 bash -c '
    source /opt/tecoai/setvars.sh; cd /work/src_repo &&
    python -m pytest tests/test_hertz_pair_implicit.py -v --tb=long &&
    PYTHONPATH=/work/src_repo/src python examples/adnum_c14.py --device cpu --output /out/c14_evidence.json'
  # 3) 真实 SDAA（原子卡锁 /tmp/sdaa_locks/card<N>，finally 清场）
  docker run --rm --device /dev/tcaicard<N> -v <work>:/work -v <out>:/out lbm_test:snap_1114 bash -c '
    source /opt/tecoai/setvars.sh; python3 /work/run_c14_sdaa.py'
verdict_numerical: PASS   # 8/8 内核档 + 2/2 midpoint 档 vs CPU 基线 max rel err <= 1.3e-16 <= 1e-9
verdict_performance: PASS  # 全部 RUN 档 6 次同步计时（>=5），warmup 2，原始样本/IQR/std 落盘
verdict_resource: PASS     # 峰值显存经 torch.sdaa.max_memory_allocated() 实测（32768 档 4194304 B）
negative_results: 无 BLOCKED/NOT_RUN 档；FP64 全算子冒烟 11/11 PASS（含 linalg_solve_batched、vector_norm、pow 1.5/2.5）
blocked_items: 无
scope_note: 单对内核 + 独立对批量；非多体接触网络，非破冰工程结论
```

## 工件清单（SHA256 见 SHA256SUMS.txt）

run_c14_sdaa.py · results.json · timings.csv · cpu_regression.log · sdaa_run.log ·
device_info.txt · cpu_pytest.log · cpu_example.log · cpu_evidence.json ·
fig1_timings.png · fig2_relerr.png · fig3_force_response.png · run_meta.json · SHA256SUMS.txt
