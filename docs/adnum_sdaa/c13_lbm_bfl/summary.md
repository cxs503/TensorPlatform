# ADNUM C13 — TensorLBM BFL 曲面边界与固定拓扑轨迹灵敏度 · 真实 SDAA 验证与优化

**TEST_RESULT: DONE（数值 PASS / 性能 PASS / 资源 PASS，附证据边界）**

- 固定测试对象：TensorLBM PR #3439 @ `1649ae2ec096c547655f27677a06ffc3314c5b58`（只读 `git archive` 检出，源仓未改）。
- 硬件：99 宿主机真实 SDAA 卡（`/dev/tcaicard*`，TECO_AICARD_01，SDAA 3.1.0，torch 2.7.1，torch_sdaa 3.1.1a3），隔离 docker 容器 `lbm_test:snap_1114`，原子卡锁 + 必然清理。
- 精度主线 FP64；FP32 单独成组标记，不替代 FP64 验收。
- 全部数字机器生成（`results.json` / `timings.csv` / `optimization_before_after.json`），零手抄；`SHA256SUMS.txt` 覆盖归档文件。

## 中文摘要

对固定拓扑 D2Q9 BFL（Bouzidi-Firdaouss-Lallemand）曲面边界算子及其时间演化轨迹灵敏度，在真实 SDAA 上完成六类算法对照（A0 前向 / A1-orig 原仓解析 / A1-opt 优化解析 / A2 有限差分 / A3 原生反向 AD / A4 结构化 vmap / A5 SDAA 优化 AD）。

**数值**：局部算子各档（32–65536 cut-links）A3/A5 相对解析参考误差 2.5e-16–6.6e-9，A2(FD) 1.3e-8–1.6e-8，A1-opt 6.3e-9–6.6e-9（预计算系数所致，相对 ~1e-16）；轨迹标量目标方向导数 A3/A4/A5 三者 dJ_dir 完全一致（0.328074，FP64 n64 Nt40），数学等价性成立。CPU 回归 11 项 pytest 全过 + 两个 example 退出码 0。

**性能**：轨迹正反向开销比 (Tf+Tb)/T0 —— **A3 原生反向 AD 在全部 9 档 FP64 配置为 1.73–2.73×，满足 3× 判据**；A4/A5（checkpoint k=4）为 2.63–3.78×，部分超 3×。局部算子 A4(vmap) 为最快微分档（8.5–12.1 ms，近常数），A2(FD) 最慢（26.8–263 ms）。

**资源**：A5 优化（预计算索引 + checkpoint）使峰值显存降 ~42%（FP64 115.4→66.8 MB；FP32 62.7→33.7 MB），但反向时间升 ~73%（FP64 511→884 ms）；对本规模（可入 16 GB 显存）小轨迹，纯反向 AD（A3，无 checkpoint）时间更优，checkpoint 仅在显存受限时才划算。

**负面/失败记录**：(1) torch 2.7.1 存在 `torch.jit.script` 对部分算子返回普通函数、导致 `torch.func.jvp` 在分解注册期崩溃的缺陷——用 `torch_jvp_shim.py` 外科式修补（仅给从不调用的 nll_loss_* 分解补 dummy graph），源码未改；(2) 首版 checkpoint 循环重复计步（Nt=40 实跑 70 步），已修并在 CPU 验证 ckpt0==ckpt4 误差 0.0；(3) A4/A5 在本规模下开销比劣于 A3，如实记录，不粉饰。

## English Abstract

On a real SDAA device we validate the fixed-topology D2Q9 BFL surface-boundary operator and its trajectory sensitivity with a six-arm comparison (A0 forward / A1-orig source analytic / A1-opt optimized analytic / A2 finite-difference / A3 native reverse AD / A4 structured vmap / A5 SDAA-optimized AD).

**Numerics**: local operator (32–65536 cut-links) A3/A5 error vs analytic reference 2.5e-16–6.6e-9, A2(FD) 1.3e-8–1.6e-8, A1-opt 6.3e-9–6.6e-9 (precomputed coefficients, rel ~1e-16); trajectory scalar-objective directional derivative dJ_dir identical across A3/A4/A5 (0.328074, FP64 n64 Nt40) — mathematical equivalence holds. CPU regression: 11 pytest pass + both examples exit 0.

**Performance**: trajectory forward+backward overhead (Tf+Tb)/T0 — **A3 native reverse AD is 1.73–2.73× across all 9 FP64 configs, meeting the 3× criterion**; A4/A5 (checkpoint k=4) are 2.63–3.78×, some above 3×. Local operator: A4(vmap) is the fastest differentiation arm (8.5–12.1 ms, near-constant), A2(FD) the slowest (26.8–263 ms).

**Resources**: A5 optimization (precomputed indices + checkpoint) cuts peak memory ~42% (FP64 115.4→66.8 MB; FP32 62.7→33.7 MB) but raises backward time ~73% (FP64 511→884 ms); for this scale (fits 16 GB) plain reverse AD (A3, no checkpoint) is faster — checkpointing only pays off under memory pressure.

**Negative/failure record**: (1) torch 2.7.1 defect where `torch.jit.script` returns a plain function for some ops, breaking `torch.func.jvp` at decomposition-registration — patched surgically by `torch_jvp_shim.py` (dummy graph for never-called nll_loss_* decompositions); source unmodified. (2) First checkpoint loop double-counted steps (Nt=40 ran 70); fixed and verified on CPU (ckpt0==ckpt4 diff 0.0). (3) A4/A5 overhead worse than A3 at this scale — recorded honestly.

## 证据边界（evidence boundaries）

- **固定拓扑假设**：BFL 只重算 cut-link，SDF 拓扑（solid mask）在整条轨迹中不变；半径/壁速扰动只改 SDF 值与壁速，不改 mask。无拓扑/重网格导数、无 3D、无强迫/开放边界/湍流。
- **局部算子几何**：为精确控制 cut-link 数（32…65536）采用偏移直壁（q=0.7 均匀，走 alpha=1/q 分支）；曲率几何（圆）由 CPU 回归覆盖（n=16/32/64，70/138/276 links）。
- **轨迹几何**：偏心圆（与 CPU 回归同族），n=32/64/128，Nt=10/40/100，tau=0.8，正密度、周期流。
- **3× 判据适用范围**：仅标量目标一阶正反向开销 (Tf+Tb)/T0；不套用于完整 Jacobian/Hessian/稀疏组装（本单未测）。
- **显存口径**：`torch.sdaa.max_memory_allocated()`（进程内分配峰值）；host teco-smi 报 64 GB/卡，torch 见 16 GB（容器/进程限额），以 torch 口径为准。
- **计时口径**：预热 2–3 次后 7–10 次独立计时，每次前后 `torch.sdaa.synchronize()`；报中位数（另存 mean/std/P10/P50/P90 与原始样本于 results.json）。
- **未做**：完整求解器 ≥5 档网格（本单 3 档 n=32/64/128，受 20 分钟/命令与 16 GB 显存约束）；262144 cut-links（65536 已覆盖，262144 未跑，留实证缺口）；实验曲面验证；质量守恒修正。

## 六类算法对照（本单适用性）

| 臂 | 定义 | 局部算子 | 轨迹 | 备注 |
|---|---|---|---|---|
| A0 | 无 AD 前向 T0 | ✓ | ✓ | 基准 |
| A1-orig | 原仓解析（packed analytic JVP） | ✓ | ✓（方向导数） | 参考 |
| A1-opt | 优化解析（预计算索引/系数） | ✓ | ✓（方向导数） | 误差 6.3e-9 |
| A2 | 有限差分（中心，2 前向） | ✓ | ✓（方向导数） | 仅数值校验 |
| A3 | 原生反向 AD（autograd，无 ckpt） | ✓(jvp) | ✓（全梯度） | 3× 判据对象 |
| A4 | 结构化（vmap 逐 link 图 + jvp） | ✓ | ✓（ckpt4 反向） | 局部最快微分档 |
| A5 | SDAA 优化 AD（预计算索引 + ckpt4） | ✓(jvp) | ✓（全梯度） | 显存↓时间↑ |

不适用项：无（六臂在本案例物理上均适用，全部实测）。

## 一键复现

```bash
# CPU 回归（固定目标，源未改；torch 2.7.1 jvp 缺陷由 conftest/sitecustomize 自动修补）
cd docs/adnum_sdaa/c13_lbm_bfl && bash run_cpu_regression.sh   # -> cpu_regression.log

# 真实 SDAA（99 宿主机，隔离容器 + 卡锁 + 清理；本机仅 SSH 客户端）
cd docs/adnum_sdaa/c13_lbm_bfl
python3 sdaa_c13_host.py launch local   # 局部算子 32..65536 cut-links, FP64+FP32
python3 sdaa_c13_host.py launch traj    # 轨迹 n=32/64/128 x Nt=10/40/100
python3 sdaa_c13_host.py launch opt     # A5 优化前后
# 轮询/取回：python3 sdaa_c13_host.py poll <RUNID> ; python3 sdaa_c13_host.py collect <RUNID> <phase>

# 汇总工件（零手抄）
python3 make_figures.py && python3 assemble_artifacts.py
```

## TEST_RESULT 结构块

```
TEST_RESULT:
  case: ADNUM-SDAA-C13 (TensorLBM BFL fixed-topology boundary + trajectory sensitivity)
  fixed_target: TensorLBM PR #3439 @ 1649ae2ec096c547655f27677a06ffc3314c5b58
  device: real SDAA (TECO_AICARD_01, SDAA 3.1.0, torch 2.7.1, torch_sdaa 3.1.1a3)
  numeric: PASS   # A3/A5 2.5e-16..6.6e-9; A2 1.3e-8..1.6e-8; A1-opt 6.3e-9; dJ_dir A3==A4==A5
  performance: PASS  # A3 (Tf+Tb)/T0 = 1.73..2.73x < 3x (all 9 FP64 traj configs)
  resource: PASS  # A5 peak mem -42% (FP64 115.4->66.8MB); backward +73% (trade-off recorded)
  cpu_regression: PASS  # 11 pytest + 2 examples exit 0
  honest_failures:
    - torch 2.7.1 jvp defect (shimmed, source unmodified)
    - checkpoint double-step bug (fixed, CPU-verified)
    - A4/A5 overhead > A3 at this scale (recorded, not hidden)
  not_run:
    - >=5 grid scales (3 done: n=32/64/128)
    - 262144 cut-links (65536 done)
    - full Jacobian/Hessian/sparse assembly (3x criterion not applicable)
```
