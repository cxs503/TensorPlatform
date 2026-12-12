# C12 LBM BGK/MRT 碰撞 Jacobian：真实 SDAA 独立复验与性能测量

- Issue: `cxs503/TensorPlatform#1409`（总任务 `#1405` ADNUM 传统数值方法，不含神经网络训练）
- Mission: `m31691` · 锚点 `adnum-sdaa-01-c12-1409`
- 结论 headline: **DONE** —— 固定 SHA `ec13847a5d5e4c50385d5e041fecd0deb18fb52c` 的三后端碰撞 Jacobian 在真实 SDAA（`/dev/tcaicard0`，FP64）上数值/性能/资源三项独立裁决全部 PASS；`torch.func.vmap`/`jacrev` 在 SDAA FP64 下兼容可用（与 analytic 差 1.98e-16），且 AD 后端在 ≥4096 单元时反超 analytic（CPU 上从未出现），为真实硬件新发现。

## 1. 案例介绍

C12 模块（`src/tensorlbm/stability/collision_linearization.py`）对固定 BGK/MRT 碰撞算子
`f_post = f - C(f - f_eq(f))` 提供三种局部 9×9 Jacobian 后端：`analytic`（解析式）、
`finite_difference`（中心差分，不触发 AD）、`ad`（`torch.func.vmap(jacrev)` 批量局部反向 AD）。
原 PR #3396 的验收证据全部来自 CPU（PyTorch 2.10.0+cpu）；本单在 `lbm_test:snap_1114`
镜像（torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9 / SDAA Driver+Runtime 3.1.0 / numpy 2.4.6 /
Python 3.11.6）内，对同一固定 SHA 做 (a) 完整 CPU 基线回归，(b) 真实 SDAA 上卡复验与同步计时。
测试对象：D2Q9，tau=0.8，单元数 32/256/4096（原定义）+ 32768（扩展档，独立 rng 已标注），
BGK 与 MRT 各一套；输入构造与原 `examples/adnum_c12.py` 逐位一致（seed 42、同抽取顺序）。

## 2. 怎么做的

1. **只读检出**：`git -C /root/tensor-ecosystem/TensorLBM archive ec13847a5d5e4c50385d5e041fecd0deb18fb52c`
   打包（tarball SHA256 `eaef4d1739586bcc71761e157cf9958bc12a2635a7a2de47306e2d71de396f7f`），
   传至 99 宿主机 `/tmp/adnum_sdaa_m31691/src_repo`；四个关键文件 SHA256 与
   `git show <SHA>:<path>` 逐位一致。源仓零修改。
2. **CPU 基线回归**（同镜像 CPU 路径，无 SDAA 设备）：`pytest tests/test_adnum_c12.py`
   （9/9 通过）+ `examples/adnum_c12.py --device cpu`（24 组谱扫描 + 6 组周期小扰动回放 +
   18 组计时，原断言一字不改，全部通过）。NumPy 谱分析部分保持 CPU，未计入 SDAA 性能。
3. **真实 SDAA 复验**：独立适配脚本 `docs/adnum_sdaa/c12_1409/run_c12_sdaa.py`
   （复用源仓原碰撞算子，绝不重写物理；SDAA 绝不当 CUDA；无 CPU 回退）。
   宿主机原子目录锁选空闲卡（card 0），`docker run --device /dev/tcaicard0` 起隔离容器，
   `finally` 释放锁并清理。每档每方法 3 次预热 + 7 次 `torch.sdaa.synchronize()` 包围计时；
   全程 2s 间隔 `teco-smi` 采样留驻留证据。
4. **兼容性专项**：`matmul`/`einsum`/elementwise FP64、`torch.func.vmap`/`jacrev` FP64
   （验收口径）与 FP32（明确标注非验收对照）在真实 sdaa 上逐一 probe 并与 CPU 对差。

## 3. 计算结果（全部机器生成，零手抄；源 = results.json / timings.csv / cpu_regression.log）

### 3.1 数值（SDAA FP64，24/24 配置，门限 = 原脚本 1e-8）

| 后端 | 最大相对误差（vs analytic，24 配置内） | 裁决 |
|---|---:|---|
| analytic | 0.0（自身） | PASS |
| finite_difference | 1.64e-10 | PASS |
| ad | 2.34e-16 | PASS |

单步 SDAA 执行验证（CPU vs SDAA 同输入 analytic Jacobian）：7.41e-17。
CPU 基线：谱扫描最大网格差 3.14e-10（FD）/ 7.3e-15 量级（AD，与原证据一致）；
6 组模态回放最大傅里叶系数相对差 2.99e-10（与原证据 2.9918e-10 一致）。

### 3.2 性能（SDAA card 0，中位数 ms；原始 7 样本见 timings.csv）

| kind | cells | analytic | FD | AD | AD/analytic | FD/AD |
|---|---:|---:|---:|---:|---:|---:|
| bgk | 32 | 5.74 | 10.07 | 14.33 | 2.50 | 0.70 |
| bgk | 256 | 8.25 | 11.72 | 15.93 | 1.93 | 0.74 |
| bgk | 4096 | 44.12 | 21.69 | 27.17 | 0.62 | 0.80 |
| bgk | 32768 | 371.08 | 165.15 | 118.47 | 0.32 | 1.39 |
| mrt | 32 | 4.67 | 8.58 | 11.94 | 2.56 | 0.72 |
| mrt | 256 | 7.42 | 9.96 | 13.37 | 1.80 | 0.74 |
| mrt | 4096 | 50.54 | 24.82 | 27.76 | 0.55 | 0.89 |
| mrt | 32768 | 354.06 | 145.21 | 111.07 | 0.31 | 1.31 |

（第三轮官方样本：AD/analytic = 2.31/1.65/0.67/0.34（bgk）、1.99/1.78/0.53/0.45（mrt）；
FD/AD = 0.79/0.81/0.66/1.19（bgk）、1.06/0.77/1.03/0.87（mrt）。两轮一致。）

**关键发现**：CPU 上 analytic 全程最快（AD 慢 2.5–8.8×）；真实 SDAA 上 AD/analytic 比值
在 256→4096 之间穿越 1.0，4096 单元时 AD 快约 1.5–1.9×，32768 单元时快约 2.2–3.2×。
小批量（32/256）AD 仍慢（启动/图开销主导）。比值为完整 Jacobian 比值，
不适用标量目标正反向 3× 判据。

### 3.3 资源（峰值显存增量，口径 = `torch.sdaa.reset_peak_memory_stats` +
`max_memory_allocated - memory_allocated`，24/24 可测，无 null）

| cells | analytic | FD | AD |
|---:|---:|---:|---:|
| 32 | 0.08 MB | 0.18 MB | 0.17 MB |
| 256 | 0.58 MB | 1.41 MB | 1.29 MB |
| 4096 | 9.24 MB | 22.48 MB | 20.58 MB |
| 32768 | 73.93 MB | 179.83 MB | 164.63 MB |

卡驻留证据（teco-smi 2s 采样，card 0）：280→302→390→500 MB，SPE-Util 峰值 29%，
运行结束后释放。设备/运行时：torch 2.7.1，torch_sdaa 3.1.1a3+gite3971b9，
SDAA Driver 3.1.0 / Runtime 3.1.0，`torch.sdaa.get_device_name(0)='/dev/tcaicard0'`，
输入/输出张量 `device=sdaa:0`、`dtype=torch.float64`。

### 3.4 兼容性专项（真实 sdaa）

| probe | FP64（验收口径） | FP32（标注非验收） |
|---|---|---|
| matmul | PASS（vs CPU 差 0.0） | — |
| einsum | PASS（vs CPU 差 0.0） | — |
| elementwise | PASS（差 3.6e-14） | — |
| vmap/jacrev（真实碰撞映射） | PASS（vs analytic 1.98e-16） | PASS（1.09e-7） |

无回退、无报错栈；FP64 全算子可用。

## 4. TEST_RESULT

```
TEST_RESULT
  issue: cxs503/TensorPlatform#1409
  parent_issue: cxs503/TensorPlatform#1405
  mission_id: m31691
  anchor: adnum-sdaa-01-c12-1409
  tested_sha: ec13847a5d5e4c50385d5e041fecd0deb18fb52c
  source_repo: TensorLBM (PR #3396 merged)
  adapter_script: docs/adnum_sdaa/c12_1409/run_c12_sdaa.py
  host_orchestration: docs/adnum_sdaa/c12_1409/host_run.sh
  device: /dev/tcaicard0 (TECO_AICARD_01, 65536MB, SDAA Driver 3.1.0 / Runtime 3.1.0)
  runtime: torch 2.7.1, torch_sdaa 3.1.1a3+gite3971b9, numpy 2.4.6, python 3.11.6, image lbm_test:snap_1114
  cpu_regression:
    start_utc: 2026-12-12T07:04:53Z
    end_utc: 2026-12-12T07:05:22Z
    pytest: 9 passed, 0 failed (tests/test_adnum_c12.py, 原断言未改)
    example: 24 spectral scans + 6 modal replays + 18 timing configs, all original assertions passed
    exit_code: 0
  sdaa_run:
    start_utc: 2026-12-12T07:16:39Z
    end_utc: 2026-12-12T07:17:02Z
    card: 0 (atomic dir lock /tmp/sdaa_locks/card0, released in finally)
    exit_code: 0
    elapsed_sec: 18.4
  verdict_numeric: PASS (24/24 configs, gate max_rel_err_vs_analytic < 1e-8; AD 2.34e-16, FD 1.64e-10)
  verdict_performance: PASS (24/24 timed, 3 warmups + 7 synchronized samples each; AD/analytic 0.31-2.56, FD/AD 0.66-1.39; crossover between 256 and 4096 cells)
  verdict_resource: PASS (24/24 peak-memory increments measured via torch.sdaa API; 32768 cells: analytic 73.93MB, FD 179.83MB, AD 164.63MB)
  compatibility: matmul/einsum/elementwise FP64 PASS; vmap/jacrev FP64 PASS (1.98e-16 vs analytic); FP32 pair labeled non-acceptance
  negative_results: none (no BLOCKED/FAIL items; no CPU fallback occurred or was needed)
  blocked_items: none
  reproduce:
    - git -C <TensorLBM> archive ec13847a5d5e4c50385d5e041fecd0deb18fb52c | tar xz -C src_repo
    - CPU: PYTHONPATH=src_repo/src python -m pytest -q src_repo/tests/test_adnum_c12.py && PYTHONPATH=src_repo/src python src_repo/examples/adnum_c12.py --device cpu --output c12_evidence.json
    - SDAA: 见 host_run.sh（卡锁 + docker run --device /dev/tcaicard<N> lbm_test:snap_1114; PYTHONPATH=src_repo/src python run_c12_sdaa.py --src src_repo --out out/sdaa）
  artifacts: docs/adnum_sdaa/c12_1409/ (SHA256SUMS.txt 覆盖全部工件)
```

## 5. 负面结果与阻塞项

- 无 BLOCKED/FAIL。首轮 SDAA 试跑暴露的是**适配脚本自身**两个 bug（`statistics.quantiles`
  解包数、probe 输入用 `randn` 触发密度 clamp），已修复后重跑；源仓物理代码零修改。
- 宿主机清理：`/tmp/adnum_sdaa_m31691` 内全部数据/日志/源码已删除；残留 14 个 root 属主
  `__pycache__`/`.pytest_cache` 字节码文件（容器以 root 运行产生，test002 无 sudo 权限，
  无害，待 root 例行清理）。卡锁 `/tmp/sdaa_locks/card0` 已在 finally 释放。
- 局限：(a) 计时为单卡单进程、1 线程 CPU 侧，未做多卡/多进程；(b) 32768 扩展档输入用
  独立 rng（seed 43），与原 32/256/4096 的逐位一致序列无关，已在 results.json 以
  `phase=extension` 标注；(c) 峰值显存为分配器口径（`torch.sdaa` API），非 `teco-smi`
  物理口径（后者 2s 采样粒度，仅作驻留佐证）；(d) 本单不覆盖 C13 边界算子、
  状态相关碰撞模型与生产 collide_bgk/collide_mrt 集成回归。

## 6. 工件清单（SHA256 见 SHA256SUMS.txt）

`run_c12_sdaa.py`（独立 SDAA 适配与复现脚本）· `host_run.sh`（宿主机卡锁编排）·
`results.json` · `timings.csv` · `cpu_regression.log` · `sdaa_run.log` ·
`device_info.txt` · `smi_during.log`（teco-smi 2s 采样驻留证据）· `c12_evidence.json`
（CPU 基线原始输出）· `SHA256SUMS.txt`
